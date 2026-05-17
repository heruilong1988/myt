"""
订单执行器
执行套利交易
"""
import asyncio
import json
from dataclasses import dataclass, field
from typing import Optional, Dict, Any, List
from datetime import datetime
from .exchanges import ExchangeManager
from .arbitrage import ArbitrageOpportunity
from .risk import RiskManager
from .notify import NotifyManager
from .db import DatabaseManager
from .config import ArbitrageConfig


@dataclass
class TradeResult:
    """交易结果"""
    success: bool
    symbol: str
    buy_exchange: str
    sell_exchange: str
    buy_order: Optional[Dict[str, Any]] = None
    sell_order: Optional[Dict[str, Any]] = None
    take_profit_order: Optional[Dict[str, Any]] = None  # 止盈单
    stop_loss_order: Optional[Dict[str, Any]] = None    # 止损单
    buy_price: Optional[float] = None
    sell_price: Optional[float] = None
    take_profit_price: Optional[float] = None  # 止盈触发价
    stop_loss_price: Optional[float] = None    # 止损触发价
    amount: float = 0
    profit: float = 0
    error: Optional[str] = None
    timestamp: str = ""


@dataclass
class PendingOrder:
    """待成交订单"""
    exchange: str
    symbol: str
    order_id: str
    side: str
    amount: float
    price: float
    buy_price: float  # 记录买入价用于计算真实利润
    expected_profit: float = 0.0  # 预期利润（仅供参考）
    create_time: datetime = field(default_factory=datetime.now)
    trade_record_id: Optional[int] = None


class OrderExecutor:
    """订单执行器"""

    def __init__(self, exchange_manager: ExchangeManager,
                 risk_manager: RiskManager,
                 notify: NotifyManager,
                 config: ArbitrageConfig,
                 db_manager: DatabaseManager = None):
        self.exchange_manager = exchange_manager
        self.risk_manager = risk_manager
        self.notify = notify
        self.config = config
        self.db_manager = db_manager

        # 待成交订单列表（限价卖单）
        self.pending_orders: List[PendingOrder] = []

        # 订单监控任务
        self._monitor_task: Optional[asyncio.Task] = None
        self._running: bool = False

    async def execute_arbitrage(self, opportunity: ArbitrageOpportunity) -> TradeResult:
        """
        执行套利交易
        同时在两个交易所下单
        """
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # 风控检查
        if not await self.risk_manager.check_before_trade():
            return TradeResult(
                success=False,
                symbol=opportunity.symbol,
                buy_exchange=opportunity.buy_exchange,
                sell_exchange=opportunity.sell_exchange,
                error="风控检查未通过",
                timestamp=timestamp
            )

        self.notify.info(
            f"发现套利机会: {opportunity.symbol} "
            f"在 {opportunity.buy_exchange} 买入 @{opportunity.buy_price:.4f}, "
            f"在 {opportunity.sell_exchange} 卖出 @{opportunity.sell_price:.4f}, "
            f"预期利润: {opportunity.net_profit:.4f} USDT"
        )

        try:
            # 先执行买入（市价单）
            self.notify.info(f"正在买入: {opportunity.buy_exchange} {opportunity.symbol}")
            buy_order = await self.exchange_manager.create_market_order(
                exchange_name=opportunity.buy_exchange,
                symbol=opportunity.symbol,
                side='buy',
                amount=opportunity.amount
            )

            # 检查买入结果
            if isinstance(buy_order, Exception):
                return TradeResult(
                    success=False,
                    symbol=opportunity.symbol,
                    buy_exchange=opportunity.buy_exchange,
                    sell_exchange=opportunity.sell_exchange,
                    error=f"买入订单失败: {buy_order}",
                    timestamp=timestamp
                )

            buy_price = buy_order.get('average') or buy_order.get('price') or opportunity.buy_price
            buy_filled = buy_order.get('filled', opportunity.amount)

            # 买入成功，再挂卖出限价单
            self.notify.info(f"正在挂卖单: {opportunity.sell_exchange} {opportunity.symbol} @{opportunity.sell_price:.4f}")
            sell_order = await self.exchange_manager.create_limit_order(
                exchange_name=opportunity.sell_exchange,
                symbol=opportunity.symbol,
                side='sell',
                amount=buy_filled,
                price=opportunity.sell_price
            )

            # 检查卖出订单
            if isinstance(sell_order, Exception):
                # 卖出失败，需要卖出平仓
                await self._handle_failed_order(
                    opportunity.buy_exchange,
                    buy_order,
                    opportunity.symbol
                )
                return TradeResult(
                    success=False,
                    symbol=opportunity.symbol,
                    buy_exchange=opportunity.buy_exchange,
                    sell_exchange=opportunity.sell_exchange,
                    buy_order=buy_order,
                    buy_price=buy_price,
                    error=f"卖出订单失败: {sell_order}",
                    timestamp=timestamp
                )

            # 将限价卖单添加到监控列表
            sell_order_id = sell_order.get('id')
            if sell_order_id:
                # 计算预期利润（用于参考）
                buy_fee = buy_price * buy_filled * self.config.fee_rate
                sell_fee = opportunity.sell_price * buy_filled * self.config.fee_rate
                expected_profit = (opportunity.sell_price - buy_price) * buy_filled - buy_fee - sell_fee

                self.add_pending_order(
                    exchange=opportunity.sell_exchange,
                    symbol=opportunity.symbol,
                    order_id=sell_order_id,
                    side='sell',
                    amount=buy_filled,
                    price=opportunity.sell_price,
                    buy_price=buy_price,
                    expected_profit=expected_profit
                )

            # 计算止盈止损价格
            take_profit_price = buy_price * (1 + self.config.take_profit_percent)
            stop_loss_price = buy_price * (1 - self.config.stop_loss_percent)

            take_profit_order = None
            stop_loss_order = None

            # 如果启用止盈止损，创建 OCO 订单或分别创建止盈止损单
            # 注意：止盈止损会替代限价卖单，防止超卖
            if self.config.enable_take_profit:
                # 先取消限价卖单，防止超卖
                if sell_order_id:
                    try:
                        await self.exchange_manager.cancel_order(
                            exchange_name=opportunity.sell_exchange,
                            order_id=sell_order_id,
                            symbol=opportunity.symbol
                        )
                        self.notify.info(f"已取消限价卖单: {sell_order_id}")
                        # 从监控列表移除
                        self.pending_orders = [p for p in self.pending_orders if p.order_id != sell_order_id]
                    except Exception as e:
                        self.notify.warning(f"取消限价卖单失败: {e}")

                try:
                    # 尝试创建 OCO 订单
                    take_profit_order = await self.exchange_manager.create_oco_order(
                        exchange_name=opportunity.sell_exchange,
                        symbol=opportunity.symbol,
                        side='sell',
                        amount=buy_filled,
                        take_profit_price=take_profit_price,
                        stop_loss_price=stop_loss_price
                    )
                    self.notify.info(
                        f"OCO 订单已创建: {opportunity.sell_exchange} {opportunity.symbol} "
                        f"止盈: {take_profit_price:.4f} | 止损: {stop_loss_price:.4f}"
                    )
                except NotImplementedError:
                    # 不支持 OCO，创建独立的止盈单
                    try:
                        take_profit_order = await self.exchange_manager.create_take_profit_order(
                            exchange_name=opportunity.sell_exchange,
                            symbol=opportunity.symbol,
                            side='sell',
                            amount=buy_filled,
                            trigger_price=take_profit_price,
                            order_type='limit',
                            limit_price=take_profit_price
                        )
                        self.notify.info(
                            f"止盈单已创建: {opportunity.sell_exchange} {opportunity.symbol} "
                            f"止盈价格: {take_profit_price:.4f} ({self.config.take_profit_percent*100:.2f}%)"
                        )
                    except Exception as e:
                        self.notify.warning(f"创建止盈单失败: {e}")

                    # 创建止损单
                    try:
                        stop_loss_order = await self.exchange_manager.create_stop_loss_order(
                            exchange_name=opportunity.sell_exchange,
                            symbol=opportunity.symbol,
                            side='sell',
                            amount=buy_filled,
                            stop_price=stop_loss_price
                        )
                        self.notify.info(
                            f"止损单已创建: {opportunity.sell_exchange} {opportunity.symbol} "
                            f"止损价格: {stop_loss_price:.4f} ({self.config.stop_loss_percent*100:.2f}%)"
                        )
                    except Exception as e:
                        self.notify.warning(f"创建止损单失败: {e}")

                except Exception as e:
                    self.notify.warning(f"创建止盈止损订单失败: {e}")
            else:
                self.notify.info(
                    f"限价卖单已挂出，等待成交: {opportunity.sell_exchange} {opportunity.symbol} "
                    f"挂单价格: {opportunity.sell_price:.4f}"
                )

            # 卖出限价单尚未成交，以挂单价格计算预期利润
            # 实际利润需要等限价单成交后才能确定
            sell_price = opportunity.sell_price  # 限价单价格

            # 计算手续费
            buy_fee = buy_price * buy_filled * self.config.fee_rate
            sell_fee = sell_price * buy_filled * self.config.fee_rate

            # 计算预期利润（限价单成交后，扣除手续费）
            expected_profit = (sell_price - buy_price) * buy_filled - buy_fee - sell_fee

            # 注意：风控统计在订单成交时更新，这里只记录预期利润到 pending_order
            # 不再调用 risk_manager.record_trade(expected_profit)

            result = TradeResult(
                success=True,
                symbol=opportunity.symbol,
                buy_exchange=opportunity.buy_exchange,
                sell_exchange=opportunity.sell_exchange,
                buy_order=buy_order,
                sell_order=sell_order,
                take_profit_order=take_profit_order,
                stop_loss_order=stop_loss_order,
                buy_price=buy_price,
                sell_price=sell_price,
                take_profit_price=take_profit_price,
                stop_loss_price=stop_loss_price,
                amount=buy_filled,
                profit=expected_profit,
                timestamp=timestamp
            )

            # 保存到数据库
            if self.db_manager:
                await self._save_to_database(
                    result=result,
                    opportunity=opportunity,
                    buy_fee=buy_fee,
                    sell_fee=sell_fee
                )

            self.notify.trade_result(result)

            return result

        except Exception as e:
            self.notify.error(f"执行套利异常: {e}")
            return TradeResult(
                success=False,
                symbol=opportunity.symbol,
                buy_exchange=opportunity.buy_exchange,
                sell_exchange=opportunity.sell_exchange,
                error=str(e),
                timestamp=timestamp
            )

    async def _handle_failed_order(self, exchange: str,
                                   order: Dict[str, Any],
                                   symbol: str) -> None:
        """处理失败的订单（尝试平仓）"""
        try:
            filled = order.get('filled', 0)

            # 如果没有成交，不需要平仓
            if filled <= 0:
                self.notify.info(f"订单未成交，无需平仓: {exchange} {symbol}")
                return

            # 如果是买入订单，需要卖出平仓
            # 如果是卖出订单，需要买入平仓
            if order.get('side') == 'buy':
                await self.exchange_manager.create_market_order(
                    exchange_name=exchange,
                    symbol=symbol,
                    side='sell',
                    amount=filled
                )
            else:
                await self.exchange_manager.create_market_order(
                    exchange_name=exchange,
                    symbol=symbol,
                    side='buy',
                    amount=filled
                )
            self.notify.warning(f"已自动平仓: {exchange} {symbol} 数量: {filled:.6f}")
        except Exception as e:
            self.notify.error(f"自动平仓失败: {e}")

    async def _save_to_database(self, result: TradeResult,
                                opportunity: ArbitrageOpportunity,
                                buy_fee: float,
                                sell_fee: float) -> None:
        """保存交易记录到数据库"""
        try:
            # 保存交易记录
            trade_data = {
                'symbol': result.symbol,
                'buy_exchange': result.buy_exchange,
                'buy_price': result.buy_price,
                'buy_amount': result.amount,
                'sell_exchange': result.sell_exchange,
                'sell_price': result.sell_price,
                'sell_amount': result.amount,
                'gross_profit': (result.sell_price - result.buy_price) * result.amount,
                'buy_fee': buy_fee,
                'sell_fee': sell_fee,
                'slippage_cost': 0,  # 滑点成本暂设为0
                'net_profit': result.profit,
                'spread': opportunity.spread,
                'success': result.success,
                'error_msg': result.error,
                'buy_order_id': result.buy_order.get('id') if result.buy_order else None,
                'sell_order_id': result.sell_order.get('id') if result.sell_order else None
            }
            trade_record = await self.db_manager.save_trade_record(trade_data)

            # 保存买入订单记录
            if result.buy_order:
                buy_order_data = self._extract_order_data(
                    result.buy_order,
                    result.buy_exchange,
                    result.symbol,
                    'buy',
                    trade_record.id
                )
                await self.db_manager.save_order_record(buy_order_data)

            # 保存卖出订单记录
            if result.sell_order:
                sell_order_data = self._extract_order_data(
                    result.sell_order,
                    result.sell_exchange,
                    result.symbol,
                    'sell',
                    trade_record.id
                )
                await self.db_manager.save_order_record(sell_order_data)

            self.notify.debug(f"交易记录已保存到数据库，ID: {trade_record.id}")

        except Exception as e:
            self.notify.error(f"保存数据库失败: {e}")

    def _extract_order_data(self, order: Dict[str, Any],
                            exchange: str,
                            symbol: str,
                            side: str,
                            trade_record_id: int) -> Dict[str, Any]:
        """从订单响应中提取数据"""
        return {
            'trade_record_id': trade_record_id,
            'order_id': order.get('id'),
            'client_order_id': order.get('clientOrderId'),
            'symbol': symbol,
            'exchange': exchange,
            'order_type': order.get('type', 'market'),
            'side': side,
            'price': order.get('price'),
            'amount': order.get('amount', 0),
            'filled_amount': order.get('filled', order.get('amount', 0)),
            'average_price': order.get('average'),
            'total_cost': order.get('cost'),
            'fee': order.get('fee', {}).get('cost') if order.get('fee') else None,
            'fee_currency': order.get('fee', {}).get('currency') if order.get('fee') else None,
            'status': order.get('status', 'unknown'),
            'raw_response': json.dumps(order, ensure_ascii=False)
        }

    async def execute_with_retry(self, opportunity: ArbitrageOpportunity,
                                 max_retries: int = 3) -> TradeResult:
        """带重试的执行"""
        for attempt in range(max_retries):
            result = await self.execute_arbitrage(opportunity)
            if result.success:
                return result

            if attempt < max_retries - 1:
                self.notify.warning(f"执行失败，重试 {attempt + 1}/{max_retries}")
                await asyncio.sleep(0.5)

        return result

    def start_order_monitor(self) -> None:
        """启动订单监控任务"""
        if self._monitor_task and not self._monitor_task.done():
            return  # 已经在运行

        self._running = True
        self._monitor_task = asyncio.create_task(self._monitor_pending_orders())

    def stop_order_monitor(self) -> None:
        """停止订单监控任务"""
        self._running = False
        if self._monitor_task:
            self._monitor_task.cancel()

    async def _monitor_pending_orders(self) -> None:
        """监控待成交订单"""
        while self._running:
            try:
                # 检查所有待成交订单
                filled_orders = []

                for pending in self.pending_orders:
                    try:
                        order = await self.exchange_manager.fetch_order(
                            exchange_name=pending.exchange,
                            order_id=pending.order_id,
                            symbol=pending.symbol
                        )

                        status = order.get('status')
                        filled = order.get('filled', 0)

                        if status == 'closed' and filled > 0:
                            # 订单已成交
                            filled_orders.append(pending)
                            actual_price = order.get('average') or pending.price

                            # 计算实际利润
                            buy_fee = pending.buy_price * filled * self.config.fee_rate
                            sell_fee = actual_price * filled * self.config.fee_rate
                            actual_profit = (actual_price - pending.buy_price) * filled - buy_fee - sell_fee

                            self.notify.info(
                                f"✓ 限价单成交 | {pending.symbol} | {pending.exchange} | "
                                f"价格: {actual_price:.4f} | 数量: {filled:.6f} | "
                                f"实际利润: {actual_profit:.4f} USDT"
                            )

                            # 更新风控统计（使用实际利润）
                            await self.risk_manager.record_trade(actual_profit)

                        elif status == 'canceled':
                            # 订单已取消
                            filled_orders.append(pending)
                            self.notify.warning(
                                f"限价单已取消: {pending.exchange} {pending.symbol} {pending.order_id}"
                            )
                            # 订单取消，记录 0 利润（或可根据情况记录小额亏损）
                            await self.risk_manager.record_trade(0)

                    except Exception as e:
                        self.notify.error(f"检查订单状态失败: {pending.order_id} - {e}")

                # 移除已处理的订单
                for order in filled_orders:
                    self.pending_orders.remove(order)

                # 每5秒检查一次
                await asyncio.sleep(5)

            except asyncio.CancelledError:
                break
            except Exception as e:
                self.notify.error(f"订单监控异常: {e}")
                await asyncio.sleep(1)

    def add_pending_order(self, exchange: str, symbol: str, order_id: str,
                         side: str, amount: float, price: float,
                         buy_price: float, expected_profit: float = 0.0,
                         trade_record_id: int = None) -> None:
        """添加待监控订单"""
        pending = PendingOrder(
            exchange=exchange,
            symbol=symbol,
            order_id=order_id,
            side=side,
            amount=amount,
            price=price,
            buy_price=buy_price,
            expected_profit=expected_profit,
            trade_record_id=trade_record_id
        )
        self.pending_orders.append(pending)
        self.notify.debug(f"添加待监控订单: {exchange} {symbol} {order_id}")
