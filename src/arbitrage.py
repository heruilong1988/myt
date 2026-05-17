"""
套利策略引擎
监控价差并发现套利机会
"""
import asyncio
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple
from .exchanges import ExchangeManager
from .config import ArbitrageConfig
from .notify import NotifyManager


@dataclass
class PriceInfo:
    """价格信息"""
    exchange: str
    symbol: str
    bid_price: float  # 买一价（有人愿意买的价格）
    bid_amount: float
    ask_price: float  # 卖一价（有人愿意卖的价格）
    ask_amount: float


@dataclass
class ArbitrageOpportunity:
    """套利机会"""
    symbol: str
    buy_exchange: str   # 在这个交易所买入
    buy_price: float
    sell_exchange: str  # 在这个交易所卖出
    sell_price: float
    spread: float       # 原始价差 (sell_price - buy_price) / buy_price
    profit_rate: float  # 收益率 = 净利润 / 买入成本
    net_profit: float   # 净利润（扣除手续费和滑点）
    amount: float       # 交易数量
    buy_cost: float     # 买入成本 (USDT)


class ArbitrageEngine:
    """套利策略引擎"""

    def __init__(self, exchange_manager: ExchangeManager,
                 config: ArbitrageConfig,
                 notify: NotifyManager):
        self.exchange_manager = exchange_manager
        self.config = config
        self.notify = notify
        self.running = False

    async def init_subscriptions(self, symbols: List[str]) -> None:
        """初始化 WebSocket 订阅（启动时调用一次）"""
        self.notify.info("正在初始化数据订阅...")

        # 使用新的初始化方法，等待数据到达
        results = await self.exchange_manager.init_all_data(symbols, timeout=15.0)

        # 报告初始化结果
        if results['balance']:
            self.notify.info("✓ 余额数据初始化成功")
        else:
            self.notify.warning("✗ 部分交易所余额初始化失败")

        if results['orderbook']:
            self.notify.info("✓ 订单簿数据初始化成功")
        else:
            self.notify.warning("✗ 部分订单簿初始化失败")

        # 打印当前余额
        for exchange_name in self.exchange_manager.get_exchange_names():
            balance = self.exchange_manager.get_balance(exchange_name)
            if balance:
                balance_str = ", ".join([f"{k}: {v:.4f}" for k, v in balance.items()])
                self.notify.info(f"  {exchange_name} 余额: {balance_str}")

        self.notify.info("数据订阅完成")

    def get_prices(self, symbol: str) -> Dict[str, PriceInfo]:
        """
        获取所有交易所的价格信息（从 WebSocket 缓存读取，零延迟）
        注意：需先调用 init_subscriptions 订阅
        """
        prices = {}
        exchanges = self.exchange_manager.get_exchange_names()

        for exchange in exchanges:
            result = self._get_cached_price(exchange, symbol)
            if result:
                prices[exchange] = result

        return prices

    def _get_cached_price(self, exchange: str, symbol: str) -> Optional[PriceInfo]:
        """从缓存获取单个交易所价格"""
        try:
            bid_price, bid_amount, ask_price, ask_amount = \
                self.exchange_manager.get_best_prices(exchange, symbol)

            if bid_price and ask_price:
                return PriceInfo(
                    exchange=exchange,
                    symbol=symbol,
                    bid_price=bid_price,
                    bid_amount=bid_amount,
                    ask_price=ask_price,
                    ask_amount=ask_amount
                )
        except Exception as e:
            self.notify.error(f"获取 {exchange} {symbol} 价格失败: {e}")

        return None

    def calculate_opportunity(self, symbol: str,
                             buy_info: PriceInfo,
                             sell_info: PriceInfo) -> Optional[ArbitrageOpportunity]:
        """
        计算套利机会
        buy_info: 买入交易所的价格信息
        sell_info: 卖出交易所的价格信息
        """
        # 在buy_exchange以ask_price买入
        # 在sell_exchange以bid_price卖出
        buy_price = buy_info.ask_price
        sell_price = sell_info.bid_price

        # 原始价差
        spread = (sell_price - buy_price) / buy_price

        # 计算交易数量 (trade_amount 为 USDT 金额上限，转换为币数量)
        amount_from_usdt = self.config.trade_amount / buy_price
        amount = min(amount_from_usdt, buy_info.ask_amount, sell_info.bid_amount)

        if amount <= 0:
            return None

        # 买入成本
        buy_cost = buy_price * amount
        buy_fee = buy_cost * self.config.fee_rate
        buy_slippage = buy_cost * self.config.slippage

        # 卖出收入
        sell_revenue = sell_price * amount
        sell_fee = sell_revenue * self.config.fee_rate
        sell_slippage = sell_revenue * self.config.slippage

        # 净利润
        net_profit = sell_revenue - buy_cost - buy_fee - sell_fee - buy_slippage - sell_slippage

        # 收益率 = 净利润 / 买入成本
        profit_rate = net_profit / buy_cost if buy_cost > 0 else 0

        return ArbitrageOpportunity(
            symbol=symbol,
            buy_exchange=buy_info.exchange,
            buy_price=buy_price,
            sell_exchange=sell_info.exchange,
            sell_price=sell_price,
            spread=spread,
            profit_rate=profit_rate,
            net_profit=net_profit,
            amount=amount,
            buy_cost=buy_cost
        )

    def find_opportunities(self, symbol: str) -> List[ArbitrageOpportunity]:
        """发现套利机会（同步，从 WebSocket 缓存读取）"""
        opportunities = []
        prices = self.get_prices(symbol)

        if len(prices) < 2:
            return opportunities

        exchanges = list(prices.keys())

        # 两两比较
        for i, ex1 in enumerate(exchanges):
            for ex2 in exchanges[i+1:]:
                info1 = prices[ex1]
                info2 = prices[ex2]

                # 方向1: 在ex1买入，在ex2卖出
                if info1.ask_price < info2.bid_price:
                    opp = self.calculate_opportunity(symbol, info1, info2)
                    # 触发条件：收益率达到阈值
                    if opp and opp.profit_rate >= self.config.min_profit_rate:
                        opportunities.append(opp)

                # 方向2: 在ex2买入，在ex1卖出
                if info2.ask_price < info1.bid_price:
                    opp = self.calculate_opportunity(symbol, info2, info1)
                    # 触发条件：收益率达到阈值
                    if opp and opp.profit_rate >= self.config.min_profit_rate:
                        opportunities.append(opp)

        return opportunities

    async def monitor(self, symbols: List[str], callback) -> None:
        """
        持续监控套利机会
        callback: 发现机会时的回调函数
        """
        # 初始化 WebSocket 订阅
        await self.init_subscriptions(symbols)

        self.running = True
        self.notify.info("开始监控套利机会...")

        while self.running:
            try:
                for symbol in symbols:
                    opportunities = self.find_opportunities(symbol)

                    for opp in opportunities:
                        await callback(opp)

                await asyncio.sleep(self.config.check_interval)

            except Exception as e:
                self.notify.error(f"监控异常: {e}")
                await asyncio.sleep(1)

    def stop(self) -> None:
        """停止监控"""
        self.running = False
        self.notify.info("停止监控")
