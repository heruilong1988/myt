"""
交易所管理模块
使用 ccxt.pro 管理 WebSocket 连接和实时行情数据
"""
import asyncio
from datetime import datetime
from typing import Dict, List, Optional, Any
import ccxt.pro as ccxtpro
import ccxt.async_support as ccxt
from .config import ExchangeConfig, ProxyConfig


class ExchangeManager:
    """交易所管理器 - 使用 WebSocket 实时数据流"""

    def __init__(self, proxy: ProxyConfig = None):
        self.exchanges: Dict[str, ccxtpro.Exchange] = {}
        self.orderbooks: Dict[str, Dict[str, Any]] = {}  # {symbol: {exchange: orderbook}}
        self.balances: Dict[str, Dict[str, float]] = {}  # {exchange: {currency: amount}}
        self._watch_tasks: Dict[str, asyncio.Task] = {}  # WebSocket 订阅任务
        self._running: bool = False
        self._proxy: Optional[ProxyConfig] = proxy
        self._lock: asyncio.Lock = asyncio.Lock()  # 用于保护 orderbooks 更新

    async def init_exchange(self, name: str, config: ExchangeConfig) -> ccxtpro.Exchange:
        """初始化单个交易所"""
        exchange_class = getattr(ccxtpro, name, None)
        if not exchange_class:
            raise ValueError(f"不支持的交易所: {name}")

        exchange_config = {
            'apiKey': config.api_key,
            'secret': config.secret,
            'enableRateLimit': True,
            'options': {
                'defaultType': 'spot'
            }
        }

        if config.password:
            exchange_config['password'] = config.password

        if config.sandbox:
            exchange_config['sandbox'] = True

        # 配置代理
        if self._proxy and self._proxy.enabled:
            # HTTP 代理用于 REST 请求
            if self._proxy.http_proxy:
                exchange_config['httpProxy'] = self._proxy.http_proxy
            # WebSocket 代理
            if self._proxy.ws_proxy:
                exchange_config['wsProxy'] = self._proxy.ws_proxy

        exchange = exchange_class(exchange_config)
        self.exchanges[name] = exchange

        return exchange

    async def init_all(self, configs: Dict[str, ExchangeConfig]) -> None:
        """初始化所有交易所"""
        tasks = [self.init_exchange(name, config) for name, config in configs.items()]
        await asyncio.gather(*tasks)

    async def close(self) -> None:
        """关闭所有交易所连接"""
        self._running = False

        # 取消所有 watch 任务
        for task in self._watch_tasks.values():
            task.cancel()
        self._watch_tasks.clear()

        # 关闭 WebSocket 连接
        for exchange in self.exchanges.values():
            await exchange.close()

    async def subscribe_orderbook(self, exchange_name: str, symbol: str) -> None:
        """
        订阅订单簿 WebSocket 流
        首次调用建立连接，后续数据通过 get_orderbook 获取
        """
        exchange = self.exchanges.get(exchange_name)
        if not exchange:
            raise ValueError(f"交易所未初始化: {exchange_name}")

        key = f"{exchange_name}:{symbol}"
        if key in self._watch_tasks:
            return  # 已经在订阅

        async def watch_loop():
            """持续订阅订单簿更新"""
            while self._running:
                try:
                    orderbook = await exchange.watch_order_book(symbol, limit=5)
                    # 使用锁保护字典更新，防止竞态条件
                    async with self._lock:
                        if symbol not in self.orderbooks:
                            self.orderbooks[symbol] = {}
                        self.orderbooks[symbol][exchange_name] = orderbook
                except asyncio.CancelledError:
                    break
                except Exception as e:
                    print(f"[{exchange_name}] watch_order_book error: {e}")
                    await asyncio.sleep(1)  # 出错后等待重试

        # 确保 _running 标志只设置一次
        if not self._running:
            self._running = True
        self._watch_tasks[key] = asyncio.create_task(watch_loop())

    async def subscribe_balance(self, exchange_name: str) -> None:
        """
        订阅账户余额 WebSocket 流
        实时更新账户余额变化
        """
        exchange = self.exchanges.get(exchange_name)
        if not exchange:
            raise ValueError(f"交易所未初始化: {exchange_name}")

        key = f"{exchange_name}:balance"
        if key in self._watch_tasks:
            return  # 已经在订阅

        async def watch_loop():
            """持续监听余额变化"""
            while self._running:
                try:
                    balance = await exchange.watch_balance()
                    # 提取可用余额
                    self.balances[exchange_name] = {
                        currency: data.get('free', 0)
                        for currency, data in balance.items()
                        if isinstance(data, dict) and data.get('free', 0) > 0
                    }
                except asyncio.CancelledError:
                    break
                except Exception as e:
                    print(f"[{exchange_name}] watch_balance error: {e}")
                    await asyncio.sleep(1)

        # 确保 _running 标志只设置一次
        if not self._running:
            self._running = True
        self._watch_tasks[key] = asyncio.create_task(watch_loop())

    async def init_balance(self, exchange_name: str, timeout: float = 10.0) -> bool:
        """
        初始化余额数据（使用 REST 接口获取初始数据）
        在启动时调用，确保余额数据可用

        参数:
            exchange_name: 交易所名称
            timeout: 超时时间（秒）

        返回:
            True 表示成功获取余额，False 表示失败
        """
        exchange = self.exchanges.get(exchange_name)
        if not exchange:
            raise ValueError(f"交易所未初始化: {exchange_name}")

        try:
            # 使用 REST 接口 fetch_balance 获取初始余额
            balance = await asyncio.wait_for(
                exchange.fetch_balance(),
                timeout=timeout
            )

            # 提取可用余额并缓存
            self.balances[exchange_name] = {
                currency: data.get('free', 0)
                for currency, data in balance.items()
                if isinstance(data, dict) and data.get('free', 0) > 0
            }

            # 启动 WebSocket 后台订阅任务
            key = f"{exchange_name}:balance"
            if key not in self._watch_tasks:
                await self.subscribe_balance(exchange_name)

            return True

        except asyncio.TimeoutError:
            print(f"[{exchange_name}] 初始化余额超时")
            return False
        except Exception as e:
            print(f"[{exchange_name}] 初始化余额失败: {e}")
            return False

    async def subscribe_all(self, symbols: List[str]) -> None:
        """订阅所有交易所的订单簿和余额"""
        # 确保 _running 标志只设置一次
        if not self._running:
            self._running = True

        for exchange_name in self.exchanges:
            # 订阅余额
            await self.subscribe_balance(exchange_name)
            # 订阅订单簿
            for symbol in symbols:
                await self.subscribe_orderbook(exchange_name, symbol)

    async def init_all_data(self, symbols: List[str], timeout: float = 10.0) -> Dict[str, bool]:
        """
        初始化所有数据（使用 REST 接口获取初始数据）
        在启动时调用，确保所有数据都已准备好

        参数:
            symbols: 交易对列表
            timeout: 每个数据的超时时间（秒）

        返回:
            {数据类型: 是否成功} 字典
        """
        results = {'balance': True, 'orderbook': True}

        for exchange_name in self.exchanges:
            # 初始化余额（REST 接口）
            if not await self.init_balance(exchange_name, timeout):
                results['balance'] = False
                print(f"[警告] {exchange_name} 余额初始化失败")

            # 初始化订单簿（REST 接口）
            for symbol in symbols:
                try:
                    orderbook = await asyncio.wait_for(
                        self._fetch_initial_orderbook(exchange_name, symbol),
                        timeout=timeout
                    )
                    if not orderbook:
                        results['orderbook'] = False
                        print(f"[警告] {exchange_name} {symbol} 订单簿初始化失败")
                except asyncio.TimeoutError:
                    results['orderbook'] = False
                    print(f"[警告] {exchange_name} {symbol} 订单簿初始化超时")

        # 启动 WebSocket 订阅（在后台持续更新数据）
        await self.subscribe_all(symbols)

        return results

    async def _fetch_initial_orderbook(self, exchange_name: str, symbol: str) -> Optional[Dict]:
        """使用 REST 接口获取初始订单簿数据"""
        exchange = self.exchanges.get(exchange_name)
        if not exchange:
            return None

        try:
            # 使用 REST 接口 fetch_order_book 获取初始订单簿
            orderbook = await exchange.fetch_order_book(symbol, limit=5)

            # 缓存数据
            if symbol not in self.orderbooks:
                self.orderbooks[symbol] = {}
            self.orderbooks[symbol][exchange_name] = orderbook

            return orderbook
        except Exception as e:
            print(f"获取 {exchange_name} {symbol} 订单簿失败: {e}")
            return None

    def get_orderbook(self, exchange_name: str, symbol: str) -> Optional[Dict[str, Any]]:
        """
        获取缓存的订单簿数据 (WebSocket 推送的最新数据)
        返回: {'bids': [[price, amount], ...], 'asks': [[price, amount], ...], 'timestamp': ...}
        """
        if symbol not in self.orderbooks:
            return None
        return self.orderbooks[symbol].get(exchange_name)

    def get_balance(self, exchange_name: str, currency: str = None) -> Optional[Dict[str, float]]:
        """
        获取缓存的账户余额 (WebSocket 推送的最新数据)
        currency: 可选，指定币种则返回该币种余额，否则返回全部
        """
        balance = self.balances.get(exchange_name)
        if not balance:
            return None
        if currency:
            return balance.get(currency, 0)
        return balance

    async def fetch_ticker(self, exchange_name: str, symbol: str) -> Dict[str, Any]:
        """获取行情 (REST)"""
        exchange = self.exchanges.get(exchange_name)
        if not exchange:
            raise ValueError(f"交易所未初始化: {exchange_name}")

        return await exchange.fetch_ticker(symbol)

    async def fetch_balance(self, exchange_name: str, use_cache: bool = True) -> Dict[str, float]:
        """
        获取账户余额
        use_cache: 优先从 WebSocket 缓存读取，无缓存则用 REST
        """
        # 优先使用 WebSocket 缓存
        if use_cache and exchange_name in self.balances:
            return self.balances[exchange_name]

        # 回退到 REST 请求
        exchange = self.exchanges.get(exchange_name)
        if not exchange:
            raise ValueError(f"交易所未初始化: {exchange_name}")

        balance = await exchange.fetch_balance()
        result = {
            currency: data['free']
            for currency, data in balance.items()
            if data.get('free', 0) > 0
        }
        # 更新缓存
        self.balances[exchange_name] = result
        return result

    def get_best_prices(self, exchange_name: str, symbol: str) -> tuple:
        """
        获取最优买卖价格 (从 WebSocket 缓存读取，零延迟)
        返回: (bid_price, bid_amount, ask_price, ask_amount)

        注意: 需要先调用 subscribe_orderbook 订阅，否则返回 None
        """
        orderbook = self.get_orderbook(exchange_name, symbol)

        if not orderbook:
            return (None, None, None, None)

        bids = orderbook.get('bids', [])
        asks = orderbook.get('asks', [])

        if not bids or not asks:
            return (None, None, None, None)

        bid = bids[0]  # 最高买价
        ask = asks[0]  # 最低卖价

        return (bid[0], bid[1], ask[0], ask[1])

    async def get_best_prices_async(self, exchange_name: str, symbol: str) -> tuple:
        """
        异步获取最优买卖价格 (等待 WebSocket 数据到达)
        用于首次订阅后等待初始数据
        """
        exchange = self.exchanges.get(exchange_name)
        if not exchange:
            raise ValueError(f"交易所未初始化: {exchange_name}")

        try:
            # watch_order_book 首次调用会阻塞直到收到初始快照
            orderbook = await exchange.watch_order_book(symbol, limit=5)

            bids = orderbook.get('bids', [])
            asks = orderbook.get('asks', [])

            if not bids or not asks:
                return (None, None, None, None)

            # 缓存数据
            if symbol not in self.orderbooks:
                self.orderbooks[symbol] = {}
            self.orderbooks[symbol][exchange_name] = orderbook

            return (bids[0][0], bids[0][1], asks[0][0], asks[0][1])
        except Exception as e:
            print(f"获取 {exchange_name} {symbol} 价格失败: {e}")
            return (None, None, None, None)

    async def create_order(self, exchange_name: str, symbol: str,
                          order_type: str, side: str, amount: float,
                          price: Optional[float] = None) -> Dict[str, Any]:
        """创建订单"""
        exchange = self.exchanges.get(exchange_name)
        if not exchange:
            raise ValueError(f"交易所未初始化: {exchange_name}")

        order = await exchange.create_order(
            symbol=symbol,
            type=order_type,
            side=side,
            amount=amount,
            price=price
        )
        return order

    async def create_market_order(self, exchange_name: str, symbol: str,
                                  side: str, amount: float) -> Dict[str, Any]:
        """创建市价单"""
        return await self.create_order(
            exchange_name=exchange_name,
            symbol=symbol,
            order_type='market',
            side=side,
            amount=amount
        )

    async def create_limit_order(self, exchange_name: str, symbol: str,
                                side: str, amount: float, price: float) -> Dict[str, Any]:
        """创建限价单"""
        return await self.create_order(
            exchange_name=exchange_name,
            symbol=symbol,
            order_type='limit',
            side=side,
            amount=amount,
            price=price
        )

    async def create_stop_limit_order(self, exchange_name: str, symbol: str,
                                       side: str, amount: float, price: float,
                                       stop_price: float) -> Dict[str, Any]:
        """
        创建止损限价单
        当市场价格触及 stop_price 时，以 limit price 挂单
        """
        exchange = self.exchanges.get(exchange_name)
        if not exchange:
            raise ValueError(f"交易所未初始化: {exchange_name}")

        # ccxt 统一的止损限价单参数
        params = {
            'stopPrice': stop_price,
            'stopLossPrice': stop_price,  # 部分交易所使用
        }

        order = await exchange.create_order(
            symbol=symbol,
            type='limit',
            side=side,
            amount=amount,
            price=price,
            params=params
        )
        return order

    async def create_stop_loss_order(self, exchange_name: str, symbol: str,
                                      side: str, amount: float,
                                      stop_price: float,
                                      limit_price: Optional[float] = None) -> Dict[str, Any]:
        """
        创建止损单 (Stop Loss)
        side: 'sell' 用于多头止损, 'buy' 用于空头止损
        stop_price: 触发价格
        limit_price: 限价单价格，不指定则使用市价
        """
        exchange = self.exchanges.get(exchange_name)
        if not exchange:
            raise ValueError(f"交易所未初始化: {exchange_name}")

        if limit_price:
            # 止损限价单
            return await self.create_stop_limit_order(
                exchange_name, symbol, side, amount, limit_price, stop_price
            )
        else:
            # 止损市价单
            params = {
                'stopPrice': stop_price,
            }
            order = await exchange.create_order(
                symbol=symbol,
                type='market',
                side=side,
                amount=amount,
                params=params
            )
            return order

    async def create_oco_order(self, exchange_name: str, symbol: str,
                               side: str, amount: float,
                               take_profit_price: float,
                               stop_loss_price: float,
                               take_profit_type: str = 'limit',
                               stop_loss_type: str = 'limit') -> Dict[str, Any]:
        """
        创建 OCO (One-Cancels-the-Other) 订单
        同时设置止盈和止损，当其中一个触发时，另一个自动取消

        参数:
            exchange_name: 交易所名称
            symbol: 交易对
            side: 'sell' 卖出止盈止损
            amount: 数量
            take_profit_price: 止盈价格
            stop_loss_price: 止损价格
            take_profit_type: 'limit' 或 'market'
            stop_loss_type: 'limit' 或 'market'

        返回:
            OCO 订单信息
        """
        exchange = self.exchanges.get(exchange_name)
        if not exchange:
            raise ValueError(f"交易所未初始化: {exchange_name}")

        # 不同交易所的 OCO 参数格式不同
        exchange_id = exchange.id.lower()

        if exchange_id == 'binance':
            # Binance OCO 订单
            params = {
                'stopPrice': stop_loss_price,
                'stopLimitPrice': stop_loss_price,
                'stopLimitTimeInForce': 'GTC',
            }
            order = await exchange.create_order(
                symbol=symbol,
                type='TAKE_PROFIT_LIMIT' if take_profit_type == 'limit' else 'TAKE_PROFIT',
                side=side,
                amount=amount,
                price=take_profit_price,
                params=params
            )
            return order

        elif exchange_id == 'okx':
            # OKX 策略订单
            params = {
                'tdMode': 'cash',  # 现货模式
                'attachAlgoOrds': [
                    {
                        'attachAlgoClOrdId': f'tp_{datetime.now().timestamp()}',
                        'tpTriggerPx': str(take_profit_price),
                        'tpOrdPx': str(take_profit_price) if take_profit_type == 'limit' else '-1',
                        'tpOrdKind': 'tp',
                    },
                    {
                        'attachAlgoClOrdId': f'sl_{datetime.now().timestamp()}',
                        'slTriggerPx': str(stop_loss_price),
                        'slOrdPx': str(stop_loss_price) if stop_loss_type == 'limit' else '-1',
                    }
                ]
            }
            order = await exchange.create_order(
                symbol=symbol,
                type='market',
                side=side,
                amount=amount,
                params=params
            )
            return order

        else:
            # 不支持 OCO 的交易所，分别创建止盈和止损单
            raise NotImplementedError(
                f"交易所 {exchange_name} 暂不支持 OCO 订单，"
                f"请使用独立的止盈止损监控任务"
            )

    async def create_take_profit_order(self, exchange_name: str, symbol: str,
                                       side: str, amount: float,
                                       trigger_price: float,
                                       order_type: str = 'limit',
                                       limit_price: Optional[float] = None) -> Dict[str, Any]:
        """
        创建止盈单
        当价格达到 trigger_price 时触发

        参数:
            exchange_name: 交易所名称
            symbol: 交易对
            side: 'sell' 卖出止盈
            amount: 数量
            trigger_price: 触发价格
            order_type: 'limit' 或 'market'
            limit_price: 限价（仅限价单需要）
        """
        exchange = self.exchanges.get(exchange_name)
        if not exchange:
            raise ValueError(f"交易所未初始化: {exchange_name}")

        exchange_id = exchange.id.lower()

        if exchange_id == 'binance':
            params = {
                'stopPrice': trigger_price,
            }
            order_type_str = 'TAKE_PROFIT_LIMIT' if order_type == 'limit' else 'TAKE_PROFIT'
            order = await exchange.create_order(
                symbol=symbol,
                type=order_type_str,
                side=side,
                amount=amount,
                price=limit_price or trigger_price,
                params=params
            )
            return order

        elif exchange_id == 'okx':
            params = {
                'tdMode': 'cash',
                'attachAlgoOrds': [
                    {
                        'tpTriggerPx': str(trigger_price),
                        'tpOrdPx': str(limit_price or trigger_price),
                    }
                ]
            }
            order = await exchange.create_order(
                symbol=symbol,
                type='market',
                side=side,
                amount=amount,
                params=params
            )
            return order

        else:
            # 通用止损单实现
            params = {
                'stopPrice': trigger_price,
            }
            order = await exchange.create_order(
                symbol=symbol,
                type='limit' if order_type == 'limit' else 'market',
                side=side,
                amount=amount,
                price=limit_price or trigger_price if order_type == 'limit' else None,
                params=params
            )
            return order

    async def fetch_order(self, exchange_name: str, order_id: str,
                         symbol: str) -> Dict[str, Any]:
        """查询订单"""
        exchange = self.exchanges.get(exchange_name)
        if not exchange:
            raise ValueError(f"交易所未初始化: {exchange_name}")

        return await exchange.fetch_order(order_id, symbol)

    async def cancel_order(self, exchange_name: str, order_id: str,
                          symbol: str) -> None:
        """取消订单"""
        exchange = self.exchanges.get(exchange_name)
        if not exchange:
            raise ValueError(f"交易所未初始化: {exchange_name}")

        await exchange.cancel_order(order_id, symbol)

    def get_exchange_names(self) -> List[str]:
        """获取所有交易所名称"""
        return list(self.exchanges.keys())
