# CEX 搬砖套利系统 - 项目设计文档

> **版本**: 1.0
> **最后更新**: 2026-05-17
> **源码参考**: 基于 `src/` 目录下的实际代码

---

## 目录

1. [项目概述](#1-项目概述)
2. [系统架构](#2-系统架构)
3. [核心模块设计](#3-核心模块设计)
4. [交易算法详解](#4-交易算法详解)
5. [数据库设计](#5-数据库设计)
6. [配置系统](#6-配置系统)
7. [异常处理](#7-异常处理)
8. [扩展性设计](#8-扩展性设计)
9. [部署与运维](#9-部署与运维)
10. [附录](#10-附录)

---

## 1. 项目概述

### 1.1 背景

中心化交易所（CEX）搬砖套利是一种经典的量化交易策略，通过监控多个交易所之间的价格差异，在低价交易所买入、高价交易所卖出，从中获取无风险利润。随着加密货币市场的发展，不同交易所之间仍存在短暂的价格差异，为自动化套利提供了机会。

### 1.2 目标

本项目旨在构建一个**自动化、低延迟、风控完善**的 CEX 搬砖套利系统：

- **自动化**: 无需人工干预，自动发现机会并执行交易
- **低延迟**: 使用 WebSocket 实时数据，毫秒级响应
- **风控完善**: 日亏损限制、交易次数限制、紧急停止机制

### 1.3 技术栈

| 层级 | 技术选型 | 说明 |
|-----|---------|------|
| 编程语言 | Python 3.10+ | 异步编程支持 |
| 交易所接口 | ccxt.pro | 支持 100+ 交易所，WebSocket 原生支持 |
| 异步框架 | asyncio | Python 原生异步 |
| 数据库 | MySQL 8.0 + SQLAlchemy | 异步 ORM |
| 配置管理 | YAML + Properties | 分层配置，密钥分离 |
| 日志系统 | logging | Python 标准库 |

### 1.4 核心功能

```
┌─────────────────────────────────────────────────────────────┐
│                     核心功能清单                             │
├─────────────────────────────────────────────────────────────┤
│  ✓ 实时监控多个交易所订单簿（WebSocket）                       │
│  ✓ 自动发现套利机会（两两比较价差）                           │
│  ✓ 自动执行套利交易（市价买入 + 限价卖出）                     │
│  ✓ 止盈止损管理（OCO 订单或独立止盈止损单）                    │
│  ✓ 风险控制（日亏损限制、交易次数限制、紧急停止）               │
│  ✓ 交易记录持久化（MySQL）                                    │
│  ✓ 日志输出和消息通知                                        │
│  ✓ 代理支持（HTTP/WebSocket 代理）                           │
└─────────────────────────────────────────────────────────────┘
```

---

## 2. 系统架构

### 2.1 整体架构图

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              CEX 搬砖套利系统                                 │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│   ┌─────────────┐     ┌─────────────┐     ┌─────────────┐                   │
│   │   Binance   │     │     OKX     │     │   更多...    │                   │
│   │  WebSocket  │     │  WebSocket  │     │             │                   │
│   └──────┬──────┘     └──────┬──────┘     └──────┬──────┘                   │
│          │                   │                   │                          │
│          └───────────────────┼───────────────────┘                          │
│                              │                                              │
│                              ▼                                              │
│   ┌─────────────────────────────────────────────────────────────────────┐   │
│   │                     ExchangeManager (exchanges.py)                  │   │
│   │  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────────────┐ │   │
│   │  │ orderbooks  │  │  balances   │  │     WebSocket Tasks         │ │   │
│   │  │   缓存      │  │    缓存     │  │  watch_order_book/balance   │ │   │
│   │  └─────────────┘  └─────────────┘  └─────────────────────────────┘ │   │
│   └─────────────────────────────────────────────────────────────────────┘   │
│                              │                                              │
│                              ▼                                              │
│   ┌─────────────────────────────────────────────────────────────────────┐   │
│   │                     ArbitrageEngine (arbitrage.py)                  │   │
│   │  ┌─────────────────────────────────────────────────────────────────┐│   │
│   │  │  find_opportunities() → 两两比较交易所价格 → 计算收益率          ││   │
│   │  └─────────────────────────────────────────────────────────────────┘│   │
│   └─────────────────────────────────────────────────────────────────────┘   │
│                              │                                              │
│                              ▼                                              │
│   ┌─────────────────────────────────────────────────────────────────────┐   │
│   │                      OrderExecutor (executor.py)                    │   │
│   │  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────────────┐ │   │
│   │  │ 风控检查    │→ │ 余额检查    │→ │ 执行交易 + 止盈止损          │ │   │
│   │  └─────────────┘  └─────────────┘  └─────────────────────────────┘ │   │
│   └─────────────────────────────────────────────────────────────────────┘   │
│                              │                                              │
│          ┌───────────────────┼───────────────────┐                         │
│          ▼                   ▼                   ▼                         │
│   ┌─────────────┐     ┌─────────────┐     ┌─────────────┐                   │
│   │ RiskManager │     │    MySQL    │     │ NotifyManager│                   │
│   │  (risk.py)  │     │   (db.py)   │     │ (notify.py) │                   │
│   └─────────────┘     └─────────────┘     └─────────────┘                   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 2.2 模块职责划分

| 模块 | 文件 | 职责 | 核心类/函数 |
|-----|------|------|------------|
| 配置加载 | `src/config.py` | 加载 YAML 配置和 API 密钥 | `Config`, `load_config()` |
| 交易所管理 | `src/exchanges.py` | WebSocket 连接、订单簿订阅、订单执行 | `ExchangeManager` |
| 套利引擎 | `src/arbitrage.py` | 价格监控、机会发现、收益率计算 | `ArbitrageEngine` |
| 订单执行 | `src/executor.py` | 套利交易执行、止盈止损管理 | `OrderExecutor` |
| 风控管理 | `src/risk.py` | 日亏损限制、交易次数限制、余额检查 | `RiskManager`, `BalanceChecker` |
| 数据库 | `src/db.py` | 交易记录持久化 | `DatabaseManager`, `TradeRecord`, `OrderRecord` |
| 通知 | `src/notify.py` | 日志输出和消息通知 | `NotifyManager` |

### 2.3 数据流图

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           WebSocket 数据流                                   │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Binance ────┬───► orderbooks[symbol][binance] ───┐                        │
│              │                                    │                        │
│  OKX ────────┼───► orderbooks[symbol][okx] ───────┼───► 套利引擎            │
│              │                                    │     计算价差            │
│              └───► balances[exchange] ────────────┘                        │
│                                    │                                        │
└────────────────────────────────────│────────────────────────────────────────┘
                                     ▼
                            ┌────────────────┐
                            │   发现机会?     │
                            │ spread >= 阈值  │
                            └───────┬────────┘
                                    │ 是
                                    ▼
                            ┌────────────────┐
                            │   风控检查     │
                            │ - 日亏损限制   │
                            │ - 日交易次数   │
                            │ - 紧急停止     │
                            └───────┬────────┘
                                    │ 通过
                                    ▼
                            ┌────────────────┐
                            │   余额检查     │
                            │ - 买入方USDT   │
                            │ - 卖出方币种   │
                            └───────┬────────┘
                                    │ 足够
                                    ▼
                            ┌────────────────┐
                            │   执行套利     │
                            │ 1. 市价买入    │
                            │ 2. 限价卖出    │
                            │ 3. 止盈止损    │
                            └───────┬────────┘
                                    │
                                    ▼
                            ┌────────────────┐
                            │   记录结果     │
                            │ - 数据库       │
                            │ - 风控统计     │
                            │ - 日志通知     │
                            └────────────────┘
```

---

## 3. 核心模块设计

### 3.1 config 模块

**源码位置**: `src/config.py`

#### 3.1.1 数据类定义

```python
# src/config.py:10-76

@dataclass
class ProxyConfig:
    """代理配置"""
    enabled: bool = False
    http_proxy: str = ""   # HTTP代理地址
    ws_proxy: str = ""     # WebSocket代理地址

@dataclass
class ExchangeConfig:
    """交易所配置"""
    api_key: str = ""
    secret: str = ""
    password: Optional[str] = None  # OKX等需要
    sandbox: bool = False

@dataclass
class ArbitrageConfig:
    """套利参数配置"""
    min_profit_rate: float = 0.003    # 最小收益率阈值 (0.3%)
    trade_amount: float = 100         # 每次交易金额上限 (USDT)
    check_interval: int = 1           # 检查间隔(秒)
    fee_rate: float = 0.001           # 手续费率 (0.1%)
    slippage: float = 0.0005          # 预估滑点 (0.05%)
    stop_loss_percent: float = 0.005  # 止损百分比 (0.5%)
    take_profit_percent: float = 0.01 # 止盈百分比 (1%)
    enable_take_profit: bool = True   # 是否启用止盈止损

@dataclass
class RiskConfig:
    """风控配置"""
    max_daily_loss: float = 100       # 日最大亏损 (USDT)
    max_trades_per_day: int = 50      # 日最大交易次数
    min_balance: float = 100          # 最小保留余额
    emergency_stop: bool = True       # 启用紧急停止

@dataclass
class Config:
    """主配置"""
    exchanges: Dict[str, ExchangeConfig]
    symbols: List[str]
    arbitrage: ArbitrageConfig
    risk: RiskConfig
    notify: NotifyConfig
    database: DatabaseConfig
    proxy: ProxyConfig
```

#### 3.1.2 配置加载流程

```
┌─────────────────────────────────────────────────────────────────┐
│                    load_config(config_path)                      │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  1. 读取 config.yaml                                            │
│     └─► yaml.safe_load() 解析 YAML                              │
│                                                                 │
│  2. 加载交易所配置                                               │
│     └─► 读取 api_file 指向的 properties 文件                     │
│     └─► 提取 api_key, secret_key, password                      │
│                                                                 │
│  3. 加载其他配置                                                 │
│     ├─► arbitrage: 套利参数                                     │
│     ├─► risk: 风控参数                                          │
│     ├─► notify: 通知配置                                        │
│     ├─► database: 数据库配置                                    │
│     └─► proxy: 代理配置                                          │
│                                                                 │
│  4. 返回 Config 对象                                             │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

#### 3.1.3 配置验证

```python
# src/config.py:215-230

def validate_config(config: Config) -> bool:
    """验证配置有效性"""
    if not config.exchanges:
        raise ValueError("至少需要配置一个交易所")

    if len(config.exchanges) < 2:
        raise ValueError("搬砖套利至少需要配置两个交易所")

    if not config.symbols:
        raise ValueError("至少需要配置一个交易对")

    for name, exc in config.exchanges.items():
        if not exc.api_key or not exc.secret:
            raise ValueError(f"交易所 {name} 缺少 API 密钥配置")

    return True
```

---

### 3.2 exchanges 模块

**源码位置**: `src/exchanges.py`

#### 3.2.1 ExchangeManager 类图

```
┌─────────────────────────────────────────────────────────────────┐
│                     ExchangeManager                              │
├─────────────────────────────────────────────────────────────────┤
│  - exchanges: Dict[str, ccxtpro.Exchange]                       │
│  - orderbooks: Dict[str, Dict[str, Any]]                        │
│  - balances: Dict[str, Dict[str, float]]                        │
│  - _watch_tasks: Dict[str, asyncio.Task]                        │
│  - _running: bool                                               │
│  - _proxy: Optional[ProxyConfig]                                 │
│  - _lock: asyncio.Lock                                          │
├─────────────────────────────────────────────────────────────────┤
│  + init_exchange(name, config) → Exchange                       │
│  + init_all(configs) → None                                     │
│  + subscribe_orderbook(exchange, symbol) → None                  │
│  + subscribe_balance(exchange) → None                           │
│  + get_orderbook(exchange, symbol) → Dict                       │
│  + get_balance(exchange, currency) → float                      │
│  + get_best_prices(exchange, symbol) → tuple                     │
│  + create_market_order(...) → Dict                              │
│  + create_limit_order(...) → Dict                               │
│  + create_stop_limit_order(...) → Dict                          │
│  + create_oco_order(...) → Dict                                 │
│  + close() → None                                               │
└─────────────────────────────────────────────────────────────────┘
```

#### 3.2.2 WebSocket 订阅机制

```python
# src/exchanges.py:78-110

async def subscribe_orderbook(self, exchange_name: str, symbol: str) -> None:
    """订阅订单簿 WebSocket 流"""
    exchange = self.exchanges.get(exchange_name)
    key = f"{exchange_name}:{symbol}"
    
    if key in self._watch_tasks:
        return  # 已经在订阅

    async def watch_loop():
        """持续订阅订单簿更新"""
        while self._running:
            try:
                orderbook = await exchange.watch_order_book(symbol, limit=5)
                async with self._lock:
                    if symbol not in self.orderbooks:
                        self.orderbooks[symbol] = {}
                    self.orderbooks[symbol][exchange_name] = orderbook
            except asyncio.CancelledError:
                break
            except Exception as e:
                print(f"[{exchange_name}] watch_order_book error: {e}")
                await asyncio.sleep(1)

    self._running = True
    self._watch_tasks[key] = asyncio.create_task(watch_loop())
```

#### 3.2.3 获取最优价格

```python
# src/exchanges.py:316-337

def get_best_prices(self, exchange_name: str, symbol: str) -> tuple:
    """
    获取最优买卖价格 (从 WebSocket 缓存读取，零延迟)
    返回: (bid_price, bid_amount, ask_price, ask_amount)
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
```

---

### 3.3 arbitrage 模块

**源码位置**: `src/arbitrage.py`

#### 3.3.1 数据类定义

```python
# src/arbitrage.py:14-37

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
    spread: float       # 原始价差
    profit_rate: float  # 收益率 = 净利润 / 买入成本
    net_profit: float   # 净利润（扣除手续费和滑点）
    amount: float       # 交易数量
    buy_cost: float     # 买入成本 (USDT)
```

#### 3.3.2 套利机会发现算法

```python
# src/arbitrage.py:164-194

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
                if opp and opp.profit_rate >= self.config.min_profit_rate:
                    opportunities.append(opp)

            # 方向2: 在ex2买入，在ex1卖出
            if info2.ask_price < info1.bid_price:
                opp = self.calculate_opportunity(symbol, info2, info1)
                if opp and opp.profit_rate >= self.config.min_profit_rate:
                    opportunities.append(opp)

    return opportunities
```

---

### 3.4 executor 模块

**源码位置**: `src/executor.py`

#### 3.4.1 TradeResult 数据类

```python
# src/executor.py:19-37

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
    take_profit_price: Optional[float] = None
    stop_loss_price: Optional[float] = None
    amount: float = 0
    profit: float = 0
    error: Optional[str] = None
    timestamp: str = ""
```

#### 3.4.2 执行流程

```
┌─────────────────────────────────────────────────────────────────┐
│                execute_arbitrage(opportunity)                    │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  Step 1: 风控检查                                               │
│  └─► risk_manager.check_before_trade()                         │
│      ├─ 检查紧急停止状态                                         │
│      ├─ 检查日亏损是否超限                                       │
│      └─ 检查日交易次数是否超限                                   │
│                                                                 │
│  Step 2: 执行买入（市价单）                                      │
│  └─► create_market_order(side='buy', amount=opportunity.amount) │
│      └─► 获取成交价格 buy_price 和成交数量 buy_filled           │
│                                                                 │
│  Step 3: 挂卖单（限价单）                                        │
│  └─► create_limit_order(side='sell', price=sell_price)          │
│      └─► 添加到 pending_orders 监控列表                         │
│                                                                 │
│  Step 4: 创建止盈止损单                                          │
│  ├─► take_profit_price = buy_price * (1 + take_profit_percent)  │
│  ├─► stop_loss_price = buy_price * (1 - stop_loss_percent)      │
│  └─► create_oco_order() 或分别创建止盈止损单                    │
│                                                                 │
│  Step 5: 更新状态                                               │
│  ├─► 计算预期利润                                               │
│  ├─► risk_manager.record_trade(expected_profit)                │
│  └─► 保存交易记录到数据库                                        │
│                                                                 │
│  Step 6: 发送通知                                               │
│  └─► notify.trade_result(result)                               │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

---

### 3.5 risk 模块

**源码位置**: `src/risk.py`

#### 3.5.1 RiskManager 类

```python
# src/risk.py:11-131

class RiskManager:
    """风险管理器"""

    def __init__(self, config: RiskConfig, notify: NotifyManager):
        self.config = config
        self.notify = notify
        
        # 日统计 - 使用 UTC 时间
        self.today: date = datetime.now(timezone.utc).date()
        self.daily_pnl: float = 0.0
        self.daily_trades: int = 0
        
        # 紧急停止标志
        self.emergency_stopped: bool = False

    async def check_before_trade(self) -> bool:
        """交易前风控检查"""
        self._check_new_day()
        
        # 检查紧急停止
        if self.emergency_stopped:
            return False
        
        # 检查日亏损
        if self.daily_pnl < -self.config.max_daily_loss:
            self.emergency_stopped = True
            return False
        
        # 检查日交易次数
        if self.daily_trades >= self.config.max_trades_per_day:
            return False
        
        return True

    def record_trade(self, profit: float) -> None:
        """记录交易结果"""
        self.daily_pnl += profit
        self.daily_trades += 1
        
        # 检查是否触发紧急停止
        if self.daily_pnl < -self.config.max_daily_loss:
            self.emergency_stopped = True
```

#### 3.5.2 BalanceChecker 类

```python
# src/risk.py:133-208

class BalanceChecker:
    """余额检查器"""

    async def check_balance(self, symbol: str, amount: float,
                           buy_exchange: str, sell_exchange: str) -> bool:
        """
        检查余额是否足够执行套利
        
        套利逻辑：
        - 在 buy_exchange 用 USDT 买入 BTC（需要足够 USDT）
        - 在 sell_exchange 卖出 BTC（需要足够 BTC）
        """
        base, quote = symbol.split('/')
        
        # 从 WebSocket 缓存获取余额
        buy_balance = self.exchange_manager.get_balance(buy_exchange)
        sell_balance = self.exchange_manager.get_balance(sell_exchange)
        
        # 获取买入价格
        buy_price_info = self.exchange_manager.get_best_prices(buy_exchange, symbol)
        ask_price = buy_price_info[2]
        
        # 检查 sell_exchange 的 BTC 是否足够
        base_balance_sell = sell_balance.get(base, 0)
        if base_balance_sell < amount:
            return False
        
        # 检查 buy_exchange 的 USDT 是否足够
        required_quote = ask_price * amount * 1.01  # 加1%余量
        quote_balance_buy = buy_balance.get(quote, 0)
        if quote_balance_buy < required_quote:
            return False
        
        return True
```

---

### 3.6 db 模块

**源码位置**: `src/db.py`

#### 3.6.1 数据表模型

```python
# src/db.py:21-116

class TradeRecord(Base):
    """交易记录表"""
    __tablename__ = "trade_records"

    id = Column(Integer, primary_key=True, autoincrement=True)
    
    # 交易基本信息
    symbol = Column(String(20), nullable=False)
    trade_time = Column(DateTime, nullable=False, default=datetime.now)
    
    # 买入信息
    buy_exchange = Column(String(20), nullable=False)
    buy_price = Column(Float, nullable=False)
    buy_amount = Column(Float, nullable=False)
    
    # 卖出信息
    sell_exchange = Column(String(20), nullable=False)
    sell_price = Column(Float, nullable=False)
    sell_amount = Column(Float, nullable=False)
    
    # 收益信息
    gross_profit = Column(Float, nullable=False, default=0)
    buy_fee = Column(Float, nullable=False, default=0)
    sell_fee = Column(Float, nullable=False, default=0)
    slippage_cost = Column(Float, nullable=False, default=0)
    net_profit = Column(Float, nullable=False, default=0)
    spread = Column(Float, nullable=False, default=0)
    
    # 交易状态
    success = Column(Boolean, nullable=False, default=False)
    error_msg = Column(Text, nullable=True)
    
    # 订单ID关联
    buy_order_id = Column(String(50), nullable=True)
    sell_order_id = Column(String(50), nullable=True)


class OrderRecord(Base):
    """订单记录表"""
    __tablename__ = "order_records"

    id = Column(Integer, primary_key=True, autoincrement=True)
    
    # 关联交易记录
    trade_record_id = Column(Integer, nullable=True)
    
    # 订单基本信息
    order_id = Column(String(50), nullable=True)
    client_order_id = Column(String(50), nullable=True)
    symbol = Column(String(20), nullable=False)
    exchange = Column(String(20), nullable=False)
    
    # 订单详情
    order_type = Column(String(10), nullable=False)  # market/limit
    side = Column(String(10), nullable=False)        # buy/sell
    price = Column(Float, nullable=True)
    amount = Column(Float, nullable=False)
    
    # 成交信息
    filled_amount = Column(Float, nullable=False, default=0)
    average_price = Column(Float, nullable=True)
    total_cost = Column(Float, nullable=True)
    fee = Column(Float, nullable=True)
    fee_currency = Column(String(10), nullable=True)
    
    # 订单状态
    status = Column(String(20), nullable=False, default="pending")
    
    # 时间戳
    create_time = Column(DateTime, nullable=False, default=datetime.now)
    update_time = Column(DateTime, nullable=False, default=datetime.now, onupdate=datetime.now)
    
    # 原始响应
    raw_response = Column(Text, nullable=True)
```

---

### 3.7 notify 模块

**源码位置**: `src/notify.py`

#### 3.7.1 NotifyManager 类

```python
# src/notify.py:15-132

class NotifyManager:
    """通知管理器"""

    def __init__(self, config: NotifyConfig):
        self.config = config
        self.logger = self._setup_logger()

    def _setup_logger(self) -> logging.Logger:
        """设置日志记录器"""
        logger = logging.getLogger('arbitrage')
        logger.setLevel(getattr(logging, self.config.log_level, logging.INFO))
        
        # 控制台处理器
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)
        
        # 文件处理器
        if self.config.enable_log:
            log_file = f"logs/arbitrage_{datetime.now().strftime('%Y%m%d')}.log"
            file_handler = logging.FileHandler(log_file, encoding='utf-8')
            file_handler.setLevel(logging.DEBUG)
            logger.addHandler(file_handler)
        
        return logger

    def trade_result(self, result: "TradeResult") -> None:
        """记录交易结果"""
        if result.success:
            self.info(
                f"✓ 交易成功 | {result.symbol} | "
                f"买入: {result.buy_exchange}@{result.buy_price:.4f} | "
                f"卖出: {result.sell_exchange}@{result.sell_price:.4f} | "
                f"数量: {result.amount:.6f} | "
                f"利润: {result.profit:.4f} USDT"
            )
        else:
            self.error(
                f"✗ 交易失败 | {result.symbol} | "
                f"错误: {result.error}"
            )
```

---

## 4. 交易算法详解

### 4.1 价格监控机制

系统通过 WebSocket 实时订阅各交易所的订单簿数据，实现毫秒级价格更新：

```
┌─────────────────────────────────────────────────────────────────┐
│                     价格监控机制                                 │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  1. 启动时订阅                                                   │
│     └─► 对每个交易所调用 subscribe_orderbook(exchange, symbol)  │
│                                                                 │
│  2. WebSocket 后台任务                                           │
│     └─► watch_order_book() 持续接收推送                          │
│     └─► 数据自动更新到 orderbooks 缓存                           │
│                                                                 │
│  3. 监控循环读取                                                 │
│     └─► get_best_prices() 从缓存读取（零延迟）                   │
│     └─► 返回 (bid_price, bid_amount, ask_price, ask_amount)    │
│                                                                 │
│  4. 检查间隔                                                     │
│     └─► 默认 1 秒（可配置）                                       │
│     └─► 每次循环检查所有交易对                                   │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

### 4.2 套利机会发现算法

采用**两两比较**策略，对所有交易所组合进行双向检查：

```
┌─────────────────────────────────────────────────────────────────┐
│                   套利机会发现算法                               │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  输入: symbol (如 BTC/USDT)                                     │
│                                                                 │
│  Step 1: 获取所有交易所价格                                      │
│  ┌─────────────────────────────────────────────────────────────┐│
│  │  prices = get_prices(symbol)                                ││
│  │  ├─ binance: PriceInfo(bid=50000, ask=50001, ...)           ││
│  │  └─ okx: PriceInfo(bid=50050, ask=50052, ...)               ││
│  └─────────────────────────────────────────────────────────────┘│
│                                                                 │
│  Step 2: 两两比较                                               │
│  ┌─────────────────────────────────────────────────────────────┐│
│  │  for ex1, ex2 in combinations(exchanges, 2):                ││
│  │                                                              ││
│  │    # 方向1: 在 ex1 买入，在 ex2 卖出                          ││
│  │    if ex1.ask_price < ex2.bid_price:                        ││
│  │      → 存在套利空间                                          ││
│  │      → 计算 profit_rate                                      ││
│  │      → 如果 profit_rate >= min_profit_rate，添加到结果       ││
│  │                                                              ││
│  │    # 方向2: 在 ex2 买入，在 ex1 卖出                          ││
│  │    if ex2.ask_price < ex1.bid_price:                        ││
│  │      → 存在套利空间                                          ││
│  │      → 计算 profit_rate                                      ││
│  │      → 如果 profit_rate >= min_profit_rate，添加到结果       ││
│  └─────────────────────────────────────────────────────────────┘│
│                                                                 │
│  输出: List[ArbitrageOpportunity]                               │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

### 4.3 收益率计算公式

```python
# src/arbitrage.py:112-162

def calculate_opportunity(self, symbol: str,
                         buy_info: PriceInfo,
                         sell_info: PriceInfo) -> ArbitrageOpportunity:
    """
    计算套利机会
    
    套利方向：在 buy_exchange 以 ask_price 买入，在 sell_exchange 以 bid_price 卖出
    """
    buy_price = buy_info.ask_price   # 买入价格（卖一价）
    sell_price = sell_info.bid_price  # 卖出价格（买一价）
    
    # 计算交易数量
    amount_from_usdt = self.config.trade_amount / buy_price
    amount = min(amount_from_usdt, buy_info.ask_amount, sell_info.bid_amount)
    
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
    
    # 收益率
    profit_rate = net_profit / buy_cost
    
    return ArbitrageOpportunity(...)
```

**计算示例**：

```
假设：
  - buy_exchange (Binance): ask_price = 50000 USDT, ask_amount = 0.5 BTC
  - sell_exchange (OKX): bid_price = 50200 USDT, bid_amount = 0.3 BTC
  - trade_amount = 10000 USDT
  - fee_rate = 0.001 (0.1%)
  - slippage = 0.0005 (0.05%)

计算：
  1. 交易数量
     amount_from_usdt = 10000 / 50000 = 0.2 BTC
     amount = min(0.2, 0.5, 0.3) = 0.2 BTC

  2. 买入成本
     buy_cost = 50000 × 0.2 = 10000 USDT
     buy_fee = 10000 × 0.1% = 10 USDT
     buy_slippage = 10000 × 0.05% = 5 USDT

  3. 卖出收入
     sell_revenue = 50200 × 0.2 = 10040 USDT
     sell_fee = 10040 × 0.1% = 10.04 USDT
     sell_slippage = 10040 × 0.05% = 5.02 USDT

  4. 净利润
     net_profit = 10040 - 10000 - 10 - 10.04 - 5 - 5.02 = 9.94 USDT

  5. 收益率
     profit_rate = 9.94 / 10000 = 0.0994% (低于 0.3% 阈值，不触发交易)
```

### 4.4 执行流程图

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           套利执行流程                                        │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─────────────────┐                                                        │
│  │  发现套利机会    │                                                        │
│  │ profit_rate >=   │                                                        │
│  │ min_profit_rate  │                                                        │
│  └────────┬────────┘                                                        │
│           │                                                                 │
│           ▼                                                                 │
│  ┌─────────────────┐     ┌─────────────────┐                               │
│  │   风控检查      │────►│   余额检查      │                               │
│  │ - 紧急停止?     │     │ - 买入方USDT    │                               │
│  │ - 日亏损超限?   │     │ - 卖出方币种    │                               │
│  │ - 日交易超限?   │     └────────┬────────┘                               │
│  └─────────────────┘              │                                         │
│                                   ▼                                         │
│                          ┌─────────────────┐                                │
│                          │  执行市价买入    │                                │
│                          │  side='buy'     │                                │
│                          │  type='market'  │                                │
│                          └────────┬────────┘                                │
│                                   │                                         │
│                                   ▼                                         │
│                          ┌─────────────────┐                                │
│                          │  挂限价卖单      │                                │
│                          │  side='sell'    │                                │
│                          │  type='limit'   │                                │
│                          │  price=sell_price│                               │
│                          └────────┬────────┘                                │
│                                   │                                         │
│                                   ▼                                         │
│                          ┌─────────────────┐                                │
│                          │ 创建止盈止损单   │                                │
│                          │ - OCO 订单 或   │                                │
│                          │ - 独立止盈单     │                                │
│                          │ - 独立止损单     │                                │
│                          └────────┬────────┘                                │
│                                   │                                         │
│                                   ▼                                         │
│                          ┌─────────────────┐                                │
│                          │  保存交易记录    │                                │
│                          │  - 数据库       │                                │
│                          │  - 风控统计     │                                │
│                          │  - 日志通知     │                                │
│                          └─────────────────┘                                │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 5. 数据库设计

### 5.1 ER 图

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              数据库 ER 图                                     │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│   ┌─────────────────────────────────┐      ┌─────────────────────────────┐ │
│   │         trade_records           │      │       order_records          │ │
│   ├─────────────────────────────────┤      ├─────────────────────────────┤ │
│   │ PK id (INT, AUTO_INCREMENT)    │      │ PK id (INT, AUTO_INCREMENT) │ │
│   │    symbol (VARCHAR(20))        │      │ FK trade_record_id (INT)    │ │
│   │    trade_time (DATETIME)       │      │    order_id (VARCHAR(50))   │ │
│   │    buy_exchange (VARCHAR(20))  │      │    client_order_id          │ │
│   │    buy_price (FLOAT)           │      │    symbol (VARCHAR(20))     │ │
│   │    buy_amount (FLOAT)          │      │    exchange (VARCHAR(20))  │ │
│   │    sell_exchange (VARCHAR(20)) │      │    order_type (VARCHAR(10)) │ │
│   │    sell_price (FLOAT)          │      │    side (VARCHAR(10))       │ │
│   │    sell_amount (FLOAT)         │      │    price (FLOAT)            │ │
│   │    gross_profit (FLOAT)        │      │    amount (FLOAT)           │ │
│   │    buy_fee (FLOAT)             │      │    filled_amount (FLOAT)    │ │
│   │    sell_fee (FLOAT)            │      │    average_price (FLOAT)    │ │
│   │    slippage_cost (FLOAT)       │      │    total_cost (FLOAT)      │ │
│   │    net_profit (FLOAT)          │      │    fee (FLOAT)              │ │
│   │    spread (FLOAT)              │      │    fee_currency (VARCHAR)  │ │
│   │    success (BOOLEAN)           │      │    status (VARCHAR(20))     │ │
│   │    error_msg (TEXT)            │      │    create_time (DATETIME)   │ │
│   │    buy_order_id (VARCHAR(50))  │      │    update_time (DATETIME)  │ │
│   │    sell_order_id (VARCHAR(50)) │      │    raw_response (TEXT)     │ │
│   └─────────────────────────────────┘      └─────────────────────────────┘ │
│              │                                         │                    │
│              │ 1                                       │ N                  │
│              └─────────────────────────────────────────┘                    │
│                          一对多关系                                          │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 5.2 TradeRecord 表结构

| 字段 | 类型 | 约束 | 说明 |
|-----|------|------|------|
| `id` | INT | PK, AUTO_INCREMENT | 主键 |
| `symbol` | VARCHAR(20) | NOT NULL | 交易对，如 BTC/USDT |
| `trade_time` | DATETIME | NOT NULL | 交易时间 |
| `buy_exchange` | VARCHAR(20) | NOT NULL | 买入交易所 |
| `buy_price` | FLOAT | NOT NULL | 买入价格 |
| `buy_amount` | FLOAT | NOT NULL | 买入数量 |
| `sell_exchange` | VARCHAR(20) | NOT NULL | 卖出交易所 |
| `sell_price` | FLOAT | NOT NULL | 卖出价格 |
| `sell_amount` | FLOAT | NOT NULL | 卖出数量 |
| `gross_profit` | FLOAT | NOT NULL, DEFAULT 0 | 毛利润 |
| `buy_fee` | FLOAT | NOT NULL, DEFAULT 0 | 买入手续费 |
| `sell_fee` | FLOAT | NOT NULL, DEFAULT 0 | 卖出手续费 |
| `slippage_cost` | FLOAT | NOT NULL, DEFAULT 0 | 滑点成本 |
| `net_profit` | FLOAT | NOT NULL, DEFAULT 0 | 净利润 |
| `spread` | FLOAT | NOT NULL, DEFAULT 0 | 价差比例 |
| `success` | BOOLEAN | NOT NULL, DEFAULT FALSE | 是否成功 |
| `error_msg` | TEXT | NULL | 错误信息 |
| `buy_order_id` | VARCHAR(50) | NULL | 买入订单ID |
| `sell_order_id` | VARCHAR(50) | NULL | 卖出订单ID |

### 5.3 OrderRecord 表结构

| 字段 | 类型 | 约束 | 说明 |
|-----|------|------|------|
| `id` | INT | PK, AUTO_INCREMENT | 主键 |
| `trade_record_id` | INT | NULL | 关联的交易记录ID |
| `order_id` | VARCHAR(50) | NULL | 交易所订单ID |
| `client_order_id` | VARCHAR(50) | NULL | 客户端订单ID |
| `symbol` | VARCHAR(20) | NOT NULL | 交易对 |
| `exchange` | VARCHAR(20) | NOT NULL | 交易所 |
| `order_type` | VARCHAR(10) | NOT NULL | 订单类型: market/limit |
| `side` | VARCHAR(10) | NOT NULL | 买卖方向: buy/sell |
| `price` | FLOAT | NULL | 委托价格 |
| `amount` | FLOAT | NOT NULL | 委托数量 |
| `filled_amount` | FLOAT | NOT NULL, DEFAULT 0 | 成交数量 |
| `average_price` | FLOAT | NULL | 成交均价 |
| `total_cost` | FLOAT | NULL | 总成本/收入 |
| `fee` | FLOAT | NULL | 手续费 |
| `fee_currency` | VARCHAR(10) | NULL | 手续费币种 |
| `status` | VARCHAR(20) | NOT NULL, DEFAULT 'pending' | 订单状态 |
| `create_time` | DATETIME | NOT NULL | 创建时间 |
| `update_time` | DATETIME | NOT NULL | 更新时间 |
| `raw_response` | TEXT | NULL | 交易所原始响应JSON |

### 5.4 索引设计

**TradeRecord 表索引**：

| 索引名 | 字段 | 用途 |
|-------|------|------|
| `idx_trade_symbol` | `symbol` | 按交易对查询 |
| `idx_trade_time` | `trade_time` | 按时间范围查询 |
| `idx_trade_success` | `success` | 按成功状态筛选 |

**OrderRecord 表索引**：

| 索引名 | 字段 | 用途 |
|-------|------|------|
| `idx_order_trade_record_id` | `trade_record_id` | 关联查询 |
| `idx_order_symbol` | `symbol` | 按交易对查询 |
| `idx_order_exchange` | `exchange` | 按交易所查询 |
| `idx_order_status` | `status` | 按订单状态筛选 |

---

## 6. 配置系统

### 6.1 配置文件结构

项目采用分层配置，主配置文件 `config.yaml` 结构如下：

```yaml
# config.yaml

# 代理配置
proxy:
  enabled: true
  http_proxy: "http://127.0.0.1:7890"
  ws_proxy: "http://127.0.0.1:7890"

# 交易所配置
exchanges:
  binance:
    api_file: "secrets/binance_api.properties"
    # sandbox: true  # 测试模式
  okx:
    api_file: "secrets/okx_api.properties"

# 交易对列表
symbols:
  - ETH/USDT

# 套利参数
arbitrage:
  min_profit_rate: 0.003
  trade_amount: 100
  check_interval: 1
  fee_rate: 0.002
  slippage: 0.0005
  stop_loss_percent: 0.005
  take_profit_percent: 0.01
  enable_take_profit: true

# 风控参数
risk:
  max_daily_loss: 100
  max_trades_per_day: 50
  min_balance: 100
  emergency_stop: true

# 数据库配置
database:
  host: "localhost"
  port: 3306
  user: "root"
  config_file: "secrets/database.properties"
  database: "claude_arbitrage"

# 通知配置
notify:
  enable_log: true
  log_level: DEBUG
```

### 6.2 密钥管理

API 密钥存储在独立的 properties 文件中，与主配置分离：

**secrets/binance_api.properties**:
```properties
api_key=your_binance_api_key
secret_key=your_binance_secret_key
```

**secrets/okx_api.properties**:
```properties
api_key=your_okx_api_key
secret_key=your_okx_secret_key
password=your_okx_password
```

**secrets/database.properties**:
```properties
password=your_database_password
```

### 6.3 配置参数详细说明

#### 套利参数 (arbitrage)

| 参数 | 类型 | 默认值 | 说明 | 调整建议 |
|-----|------|-------|------|---------|
| `min_profit_rate` | float | 0.003 | 最小收益率阈值 (0.3%) | 根据手续费和滑点调整，建议不低于 0.2% |
| `trade_amount` | float | 100 | 每次交易金额上限 (USDT) | 根据账户余额和风险承受能力调整 |
| `check_interval` | int | 1 | 价格检查间隔 (秒) | 网络延迟高时可适当增加 |
| `fee_rate` | float | 0.002 | 手续费率 (0.2%) | 根据交易所实际费率设置 |
| `slippage` | float | 0.0005 | 预估滑点 (0.05%) | 流动性差的交易对需调高 |
| `stop_loss_percent` | float | 0.005 | 止损百分比 (0.5%) | 风险偏好低可调低 |
| `take_profit_percent` | float | 0.01 | 止盈百分比 (1%) | 相对买入价计算 |
| `enable_take_profit` | bool | true | 是否启用止盈止损 | 建议启用 |

#### 风控参数 (risk)

| 参数 | 类型 | 默认值 | 说明 | 调整建议 |
|-----|------|-------|------|---------|
| `max_daily_loss` | float | 100 | 日最大亏损 (USDT) | 根据总资金比例设置 |
| `max_trades_per_day` | int | 50 | 日最大交易次数 | 防止过度交易 |
| `min_balance` | float | 100 | 最小保留余额 (USDT) | 保留安全垫 |
| `emergency_stop` | bool | true | 是否启用紧急停止 | 强烈建议启用 |

---

## 7. 异常处理

### 7.1 错误类型分类

```
┌─────────────────────────────────────────────────────────────────┐
│                        错误类型分类                              │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  1. 网络错误 (NetworkError)                                     │
│     ├─ 连接超时 (ConnectionTimeout)                             │
│     ├─ 请求超时 (RequestTimeout)                               │
│     └─ 代理错误 (ProxyError)                                    │
│                                                                 │
│  2. 交易所错误 (ExchangeError)                                  │
│     ├─ 余额不足 (InsufficientFunds)                             │
│     ├─ 订单不存在 (OrderNotFound)                               │
│     ├─ 交易对不支持 (InvalidSymbol)                             │
│     ├─ API 限制 (RateLimitExceeded)                             │
│     └─ 交易所维护 (ExchangeMaintenance)                          │
│                                                                 │
│  3. 认证错误 (AuthenticationError)                              │
│     ├─ API Key 无效 (InvalidAPIKey)                             │
│     ├─ 签名错误 (InvalidSignature)                              │
│     └─ 权限不足 (PermissionDenied)                              │
│                                                                 │
│  4. 业务错误 (BusinessError)                                    │
│     ├─ 风控拒绝 (RiskControlRejected)                           │
│     ├─ 余额不足 (InsufficientBalance)                           │
│     └─ 无套利机会 (NoArbitrageOpportunity)                      │
│                                                                 │
│  5. 系统错误 (SystemError)                                      │
│     ├─ 数据库连接失败 (DatabaseConnectionFailed)                 │
│     ├─ 配置错误 (ConfigurationError)                            │
│     └─ 内部错误 (InternalError)                                 │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

### 7.2 处理策略

| 错误类型 | 处理策略 | 说明 |
|---------|---------|------|
| 网络错误 | 自动重试 | 等待 1 秒后重试，最多 3 次 |
| 交易所错误 | 记录日志 | 记录错误详情，跳过本次机会 |
| 认证错误 | 立即停止 | 停止程序，提示检查 API 配置 |
| 业务错误 | 正常处理 | 记录日志，继续监控 |
| 系统错误 | 紧急停止 | 触发紧急停止，等待人工处理 |

### 7.3 WebSocket 重连机制

```python
# src/exchanges.py:91-106

async def watch_loop():
    """持续订阅订单簿更新"""
    while self._running:
        try:
            orderbook = await exchange.watch_order_book(symbol, limit=5)
            # 更新缓存...
        except asyncio.CancelledError:
            break
        except Exception as e:
            print(f"[{exchange_name}] watch_order_book error: {e}")
            await asyncio.sleep(1)  # 出错后等待重试
            # ccxt.pro 会自动重连
```

**重连机制说明**：

1. **自动重连**: ccxt.pro 内置重连机制，WebSocket 断开后自动尝试重新连接
2. **错误隔离**: 单个交易所的 WebSocket 错误不影响其他交易所
3. **状态保持**: 重连后自动恢复订阅，无需手动重新订阅
4. **指数退避**: 连续失败时采用指数退避策略，避免频繁重连

---

## 8. 扩展性设计

### 8.1 新增交易所支持

**步骤 1**: 添加 API 密钥配置文件

```properties
# secrets/bybit_api.properties
api_key=your_bybit_api_key
secret_key=your_bybit_secret_key
```

**步骤 2**: 在 `config.yaml` 中添加交易所配置

```yaml
exchanges:
  binance:
    api_file: "secrets/binance_api.properties"
  okx:
    api_file: "secrets/okx_api.properties"
  bybit:  # 新增交易所
    api_file: "secrets/bybit_api.properties"
```

**步骤 3**: 重启程序

ccxt.pro 自动支持新增的交易所，无需修改代码。

**注意事项**：
- 确保 API Key 有交易权限
- 部分交易所需要额外参数（如 OKX 需要 password）
- 测试模式需设置 `sandbox: true`

### 8.2 新增通知渠道

**扩展示例**: 添加钉钉通知

```python
# src/notify.py

import requests

class NotifyManager:
    def __init__(self, config: NotifyConfig):
        # ... 现有初始化代码
        self.dingtalk_webhook = config.dingtalk_webhook

    def send_dingtalk(self, message: str) -> None:
        """发送钉钉消息"""
        if not self.dingtalk_webhook:
            return
        
        payload = {
            "msgtype": "text",
            "text": {"content": message}
        }
        requests.post(self.dingtalk_webhook, json=payload)

    def trade_result(self, result: "TradeResult") -> None:
        """记录交易结果"""
        # ... 现有日志记录
        self.send_dingtalk(f"交易结果: {result.symbol} - {'成功' if result.success else '失败'}")
```

**配置更新**:

```yaml
notify:
  enable_log: true
  log_level: INFO
  dingtalk_webhook: "https://oapi.dingtalk.com/robot/send?access_token=xxx"
```

### 8.3 新增套利策略

**扩展示例**: 添加三角套利策略

```python
# src/arbitrage_triangle.py

@dataclass
class TriangleOpportunity:
    """三角套利机会"""
    symbol_a: str  # 如 BTC/USDT
    symbol_b: str  # 如 ETH/BTC
    symbol_c: str  # 如 ETH/USDT
    profit_rate: float
    amount: float

class TriangleArbitrageEngine:
    """三角套利引擎"""
    
    def find_triangle_opportunities(self, symbols: List[str]) -> List[TriangleOpportunity]:
        """
        发现三角套利机会
        
        例如: USDT → BTC → ETH → USDT
        1. 用 USDT 买入 BTC
        2. 用 BTC 买入 ETH
        3. 卖出 ETH 换回 USDT
        """
        opportunities = []
        
        # 找出所有可能的三角路径
        for base in ['USDT', 'BTC']:
            triangles = self._find_triangles(base, symbols)
            for triangle in triangles:
                profit_rate = self._calculate_triangle_profit(triangle)
                if profit_rate >= self.config.min_profit_rate:
                    opportunities.append(triangle)
        
        return opportunities
```

---

## 9. 部署与运维

### 9.1 环境要求

| 组件 | 版本要求 | 说明 |
|-----|---------|------|
| Python | 3.10+ | 异步特性支持 |
| MySQL | 8.0+ | 数据持久化 |
| 内存 | 512MB+ | WebSocket 连接占用 |
| 网络 | 稳定低延迟 | 套利对延迟敏感 |

### 9.2 部署步骤

```bash
# 1. 克隆项目
git clone <repository_url>
cd claude_trade

# 2. 创建虚拟环境
python -m venv .venv
source .venv/bin/activate  # Linux/Mac
# .venv\Scripts\activate   # Windows

# 3. 安装依赖
pip install -r requirements.txt

# 4. 配置 API 密钥
# 编辑 secrets/*.properties 文件

# 5. 配置参数
# 编辑 config.yaml

# 6. 创建数据库
mysql -u root -p -e "CREATE DATABASE claude_arbitrage;"

# 7. 运行程序
python main.py
```

### 9.3 监控与日志

**日志文件位置**: `logs/arbitrage_YYYYMMDD.log`

**日志级别**:
- `DEBUG`: 详细调试信息
- `INFO`: 正常运行信息
- `WARNING`: 警告信息（如余额不足）
- `ERROR`: 错误信息

**关键监控指标**:

| 指标 | 说明 | 告警阈值 |
|-----|------|---------|
| 日盈亏 | 当日累计盈亏 | 亏损超过 max_daily_loss 的 80% |
| 日交易次数 | 当日交易次数 | 接近 max_trades_per_day |
| WebSocket 连接状态 | 各交易所连接状态 | 任一连接断开超过 5 分钟 |
| 余额变化 | 各交易所余额 | 异常大幅变动 |

---

## 10. 附录

### 10.1 术语表

| 术语 | 英文 | 说明 |
|-----|------|------|
| 搬砖套利 | Cross-exchange arbitrage | 利用不同交易所价格差异获利的策略 |
| 订单簿 | Order book | 交易所的买卖挂单列表 |
| 买一价 | Bid price | 订单簿中最高买入价 |
| 卖一价 | Ask price | 订单簿中最低卖出价 |
| 滑点 | Slippage | 实际成交价与预期价格的差异 |
| OCO 订单 | One-Cancels-the-Other | 止盈止损联动订单，一个触发后另一个自动取消 |
| 紧急停止 | Emergency stop | 达到风控阈值后自动停止交易 |

### 10.2 参考链接

- [ccxt 官方文档](https://docs.ccxt.com/)
- [ccxt.pro WebSocket 文档](https://docs.ccxt.com/#/README?id=websocket)
- [Binance API 文档](https://binance-docs.github.io/apidocs/)
- [OKX API 文档](https://www.okx.com/docs-v5/)
- [SQLAlchemy 文档](https://docs.sqlalchemy.org/)

### 10.3 版本历史

| 版本 | 日期 | 变更说明 |
|-----|------|---------|
| 1.0 | 2026-05-17 | 初始版本，完整项目设计文档 |

---

> **文档维护**: 本文档应随代码变更同步更新。如有疑问，请参考最新源码或联系维护人员。
