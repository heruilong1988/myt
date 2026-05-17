# CEX搬砖套利系统 - 实现细节文档

## 项目概述

本项目是一个中心化交易所(CEX)搬砖套利自动化交易系统，通过实时监控多个交易所的价格差异，在价差满足条件时自动执行套利交易。

### 核心功能
- 实时监控多个交易所订单簿（WebSocket）
- 自动发现套利机会
- 自动执行套利交易（买入+挂卖单）
- 风险控制和紧急停止
- 交易记录持久化
- 支持代理访问

---

## 项目结构

```
claude_trade/
├── main.py              # 程序入口，ArbitrageBot 主类
├── config.yaml          # 配置文件
├── requirements.txt     # 依赖列表
├── src/
│   ├── __init__.py
│   ├── config.py        # 配置加载和验证
│   ├── exchanges.py     # 交易所管理器（WebSocket + REST）
│   ├── arbitrage.py     # 套利引擎（机会发现）
│   ├── executor.py      # 订单执行器
│   ├── risk.py          # 风控管理器
│   ├── notify.py        # 通知管理器
│   └── db.py            # 数据库管理器
├── test/                # 测试目录
│   ├── conftest.py      # pytest 配置和 fixtures
│   ├── test_config.py
│   ├── test_arbitrage.py
│   ├── test_risk.py
│   ├── test_db.py
│   └── test_exchanges.py
├── logs/                # 日志目录
└── db/                  # 数据库文件（SQLite）
```

---

## 模块详解

### 1. config.py - 配置模块

#### 数据类定义

```python
@dataclass
class ProxyConfig:
    enabled: bool = False
    http_proxy: str = ""    # HTTP代理，用于REST请求
    ws_proxy: str = ""      # WebSocket代理

@dataclass
class ExchangeConfig:
    api_key: str = ""
    secret: str = ""
    password: Optional[str] = None   # OKX等需要
    sandbox: bool = False

@dataclass
class ArbitrageConfig:
    min_spread: float = 0.003      # 最小价差阈值 0.3%
    trade_amount: float = 0.001    # 每次交易数量
    max_position: float = 0.01     # 最大持仓限制
    check_interval: int = 1        # 检查间隔(秒)
    fee_rate: float = 0.001        # 手续费率 0.1%
    slippage: float = 0.0005       # 预估滑点 0.05%
    stop_loss_percent: float = 0.005  # 止损百分比 0.5%

@dataclass
class RiskConfig:
    max_daily_loss: float = 100      # 日最大亏损(USDT)
    max_trades_per_day: int = 50     # 日最大交易次数
    min_balance: float = 100         # 最小保留余额
    emergency_stop: bool = True      # 启用紧急停止

@dataclass
class Config:
    exchanges: Dict[str, ExchangeConfig]
    symbols: List[str]
    arbitrage: ArbitrageConfig
    risk: RiskConfig
    notify: NotifyConfig
    database: DatabaseConfig
    proxy: ProxyConfig
```

#### 核心函数
- `load_config(path)` - 从YAML文件加载配置
- `validate_config(config)` - 验证配置有效性（至少2个交易所、有API密钥等）

---

### 2. exchanges.py - 交易所管理模块

使用 `ccxt.pro` 库实现 WebSocket 实时数据流。

#### ExchangeManager 类

**属性：**
```python
exchanges: Dict[str, ccxtpro.Exchange]  # 交易所实例
orderbooks: Dict[str, Dict[str, Any]]   # 订单簿缓存 {symbol: {exchange: orderbook}}
balances: Dict[str, Dict[str, float]]   # 余额缓存 {exchange: {currency: amount}}
_watch_tasks: Dict[str, asyncio.Task]   # WebSocket订阅任务
_running: bool                          # 运行状态
_proxy: Optional[ProxyConfig]           # 代理配置
```

**核心方法：**

| 方法 | 说明 |
|-----|------|
| `init_exchange(name, config)` | 初始化单个交易所，配置API密钥和代理 |
| `init_all(configs)` | 并行初始化所有交易所 |
| `subscribe_orderbook(exchange, symbol)` | 订阅订单簿WebSocket流 |
| `subscribe_balance(exchange)` | 订阅余额WebSocket流 |
| `subscribe_all(symbols)` | 订阅所有交易所的订单簿和余额 |
| `get_orderbook(exchange, symbol)` | 从缓存获取订单簿（零延迟） |
| `get_balance(exchange, currency)` | 从缓存获取余额 |
| `get_best_prices(exchange, symbol)` | 获取最优买卖价格 `(bid_price, bid_amount, ask_price, ask_amount)` |
| `create_market_order(...)` | 创建市价单 |
| `create_limit_order(...)` | 创建限价单 |
| `create_stop_limit_order(...)` | 创建止损限价单 |
| `close()` | 关闭所有连接 |

**代理配置：**
```python
# 在 init_exchange 中配置
if proxy.enabled:
    exchange_config['httpProxy'] = proxy.http_proxy
    exchange_config['wsProxy'] = proxy.ws_proxy
```

---

### 3. arbitrage.py - 套利引擎模块

#### 数据类

```python
@dataclass
class PriceInfo:
    exchange: str
    symbol: str
    bid_price: float   # 买一价
    bid_amount: float
    ask_price: float   # 卖一价
    ask_amount: float

@dataclass
class ArbitrageOpportunity:
    symbol: str
    buy_exchange: str
    buy_price: float
    sell_exchange: str
    sell_price: float
    spread: float         # 原始价差比例
    net_profit: float     # 净利润（扣除手续费和滑点）
    amount: float         # 交易数量
```

#### ArbitrageEngine 类

**核心方法：**

| 方法 | 说明 |
|-----|------|
| `init_subscriptions(symbols)` | 初始化WebSocket订阅 |
| `get_prices(symbol)` | 从缓存获取所有交易所价格（同步，零延迟） |
| `calculate_opportunity(symbol, buy_info, sell_info)` | 计算套利机会的利润 |
| `find_opportunities(symbol)` | 发现套利机会（两两比较交易所） |
| `monitor(symbols, callback)` | 持续监控并回调 |

**价差计算逻辑：**
```python
# 在 buy_exchange 以 ask_price 买入
# 在 sell_exchange 以 bid_price 卖出
buy_price = buy_info.ask_price
sell_price = sell_info.bid_price
spread = (sell_price - buy_price) / buy_price

# 交易数量取最小值
amount = min(config.trade_amount, buy_info.ask_amount, sell_info.bid_amount, config.max_position)

# 净利润计算
buy_cost = buy_price * amount
buy_fee = buy_cost * fee_rate
buy_slippage = buy_cost * slippage
sell_revenue = sell_price * amount
sell_fee = sell_revenue * fee_rate
sell_slippage = sell_revenue * slippage
net_profit = sell_revenue - buy_cost - buy_fee - sell_fee - buy_slippage - sell_slippage
```

---

### 4. executor.py - 订单执行模块

#### TradeResult 数据类

```python
@dataclass
class TradeResult:
    success: bool
    symbol: str
    buy_exchange: str
    sell_exchange: str
    buy_order: Optional[Dict]
    sell_order: Optional[Dict]
    stop_order: Optional[Dict]   # 止损单
    buy_price: Optional[float]
    sell_price: Optional[float]
    stop_price: Optional[float]
    amount: float
    profit: float
    error: Optional[str]
    timestamp: str
```

#### OrderExecutor 类

**执行流程：**
```
1. 风控检查 (risk_manager.check_before_trade)
2. 计算止损价格 = sell_price * (1 - stop_loss_percent)
3. 执行买入市价单 (create_market_order, side='buy')
4. 检查买入结果，获取成交价格和数量
5. 挂卖出限价单 (create_limit_order, side='sell', price=sell_price)
6. 创建止损单 (create_stop_limit_order)
7. 更新风控统计
8. 保存交易记录到数据库
9. 发送通知
```

**错误处理：**
- 买入失败：直接返回错误
- 卖出失败：尝试市价平仓

---

### 5. risk.py - 风控模块

#### RiskManager 类

**属性：**
```python
today: date               # 当前日期
daily_pnl: float          # 日盈亏
daily_trades: int         # 日交易次数
trade_history: List[Dict] # 交易历史
emergency_stopped: bool   # 紧急停止标志
```

**风控检查流程：**
```python
async def check_before_trade() -> bool:
    1. 检查紧急停止状态
    2. 检查日亏损是否超限 → 触发紧急停止
    3. 检查日交易次数是否超限
    4. 返回是否允许交易
```

#### BalanceChecker 类

检查交易所余额是否足够执行套利：
- 买入交易所：需要足够的 quote 货币（如USDT）
- 卖出交易所：需要足够的 base 货币（如BTC）

---

### 6. db.py - 数据库模块

使用 SQLAlchemy ORM + 异步支持。

#### 数据表

**TradeRecord 表 - 交易记录**
```python
id              Integer (PK)
symbol          String(20)      # 交易对
trade_time      DateTime        # 交易时间
buy_exchange    String(20)      # 买入交易所
buy_price       Float           # 买入价格
buy_amount      Float           # 买入数量
sell_exchange   String(20)      # 卖出交易所
sell_price      Float           # 卖出价格
sell_amount     Float           # 卖出数量
gross_profit    Float           # 毛利润
buy_fee         Float           # 买入手续费
sell_fee        Float           # 卖出手续费
slippage_cost   Float           # 滑点成本
net_profit      Float           # 净利润
spread          Float           # 价差比例
success         Boolean         # 是否成功
error_msg       Text            # 错误信息
buy_order_id    String(50)      # 买入订单ID
sell_order_id   String(50)      # 卖出订单ID

# 索引
idx_trade_symbol, idx_trade_time, idx_trade_success
```

**OrderRecord 表 - 订单记录**
```python
id               Integer (PK)
trade_record_id  Integer        # 关联交易记录
order_id         String(50)     # 交易所订单ID
client_order_id  String(50)     # 客户端订单ID
symbol           String(20)
exchange         String(20)
order_type       String(10)     # market/limit
side             String(10)     # buy/sell
price            Float          # 委托价格
amount           Float          # 委托数量
filled_amount    Float          # 成交数量
average_price    Float          # 成交均价
total_cost       Float          # 总成本
fee              Float          # 手续费
fee_currency     String(10)     # 手续费币种
status           String(20)     # 订单状态
create_time      DateTime
update_time      DateTime
raw_response     Text           # 原始响应JSON

# 索引
idx_order_trade_record_id, idx_order_symbol, idx_order_exchange, idx_order_status
```

---

### 7. notify.py - 通知模块

#### NotifyManager 类

**日志级别：** DEBUG, INFO, WARNING, ERROR

**输出目标：**
- 控制台（INFO及以上）
- 日志文件 `logs/arbitrage_YYYYMMDD.log`（DEBUG及以上）

**格式化输出方法：**
- `trade_result(result)` - 交易结果
- `opportunity_found(...)` - 套利机会
- `daily_summary(stats)` - 日统计

---

## 主程序流程

```python
class ArbitrageBot:
    async def initialize():
        1. 加载配置
        2. 初始化通知管理器
        3. 初始化交易所管理器（连接所有交易所）
        4. 初始化风控管理器
        5. 初始化数据库管理器
        6. 初始化余额检查器
        7. 初始化套利引擎
        8. 初始化订单执行器

    async def run():
        1. 调用 initialize()
        2. 调用 arbitrage_engine.monitor(symbols, callback)
        3. 持续监控套利机会
        4. 发现机会时调用 handle_opportunity()
            - 检查余额
            - 执行套利
            - 更新统计

    async def shutdown():
        1. 停止套利引擎
        2. 关闭交易所连接
        3. 关闭数据库连接
        4. 打印最终统计
```

---

## 数据流

```
┌─────────────────────────────────────────────────────────────────┐
│                        WebSocket 数据流                          │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  Binance ──┬──► orderbooks[symbol][binance] ──┐                │
│            │                                  │                │
│  OKX ──────┼──► orderbooks[symbol][okx] ─────┼──► 套利引擎     │
│            │                                  │    计算价差     │
│            └──► balances[exchange] ──────────┘                │
│                                    │                           │
└────────────────────────────────────│───────────────────────────┘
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
                            │ - 卖出方BTC    │
                            └───────┬────────┘
                                    │ 足够
                                    ▼
                            ┌────────────────┐
                            │   执行套利     │
                            │ 1. 市价买入    │
                            │ 2. 限价卖出    │
                            │ 3. 止损单      │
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

## 配置示例

```yaml
# config.yaml

proxy:
  enabled: true
  http_proxy: "http://127.0.0.1:7890"
  ws_proxy: "http://127.0.0.1:7890"

exchanges:
  binance:
    api_key: "YOUR_API_KEY"
    secret: "YOUR_SECRET"
  okx:
    api_key: "YOUR_API_KEY"
    secret: "YOUR_SECRET"
    password: "YOUR_PASSWORD"

symbols:
  - BTC/USDT
  - ETH/USDT

arbitrage:
  min_spread: 0.003      # 0.3%
  trade_amount: 0.001    # BTC
  max_position: 0.01
  check_interval: 1
  fee_rate: 0.001
  slippage: 0.0005
  stop_loss_percent: 0.005

risk:
  max_daily_loss: 100
  max_trades_per_day: 50
  min_balance: 100
  emergency_stop: true

database:
  host: "localhost"
  port: 3306
  user: "root"
  password: "your_password"
  database: "arbitrage"

notify:
  enable_log: true
  log_level: INFO
```

---

## 依赖项

```
ccxt>=4.0.0              # 交易所API库
aiohttp>=3.8.0           # 异步HTTP客户端
pyyaml>=6.0              # YAML解析
python-dotenv>=1.0.0     # 环境变量
sqlalchemy>=2.0.36       # ORM
aiomysql>=0.2.0          # 异步MySQL驱动
pymysql>=1.1.0           # MySQL驱动
aiohttp-socks>=0.8.0     # SOCKS代理支持
pytest>=7.0.0            # 测试框架
pytest-asyncio>=0.21.0   # 异步测试支持
```

---

## 运行方式

```bash
# 安装依赖
pip install -r requirements.txt

# 运行程序
python main.py

# 运行测试
pytest test/ -v
```

---

## 注意事项

1. **代理配置**：使用 Clash 等代理时，确保代理支持 WebSocket
2. **API 权限**：交易所 API Key 需要交易权限
3. **资金安全**：建议先用小资金测试，确认策略正确后再放大
4. **风控设置**：根据实际情况调整止损和日亏损限制
5. **交易所差异**：不同交易所的手续费、滑点不同，需调整配置

---

## 扩展点

1. **新增交易所**：在 `config.yaml` 添加配置，ccxt 自动支持
2. **新增通知渠道**：在 `notify.py` 添加钉钉、Telegram 等
3. **新增策略**：在 `arbitrage.py` 扩展套利逻辑
4. **新增数据表**：在 `db.py` 添加模型类
