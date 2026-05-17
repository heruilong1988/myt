# CCXT/CCXT.Pro 知识库 - 套利项目相关

> 从官方手册提取的关键信息，适用于 CEX 搬砖套利项目。

---

## 一、初始化与订阅最佳实践

### REST 接口 vs WebSocket 接口

| 场景 | 使用接口 | 方法 |
|-----|---------|------|
| **初始化数据** | REST unified 接口 | `fetch_balance()`, `fetch_order_book()` |
| **持续更新** | WebSocket 接口 | `watch_balance()`, `watch_order_book()` |

### 正确的初始化流程

```python
# 1. 使用 REST 接口获取初始数据
balance = await exchange.fetch_balance()           # 获取初始余额
orderbook = await exchange.fetch_order_book(symbol) # 获取初始订单簿

# 2. 启动 WebSocket 订阅持续更新
await exchange.watch_balance()      # 后台任务持续更新余额
await exchange.watch_order_book(symbol)  # 后台任务持续更新订单簿
```

### 错误示范

```python
# 错误：使用 watch 接口初始化（会阻塞等待 WebSocket 连接）
balance = await exchange.watch_balance()  # 不推荐用于初始化
```

### 为什么这样设计

- **REST 接口**：同步请求，立即返回数据，适合初始化
- **WebSocket 接口**：异步推送，持续更新，适合实时监控
- 初始化时数据需要立即可用，使用 REST 接口更可靠
- 后续更新通过 WebSocket 实现，延迟更低

---

## 二、代理配置 (Proxy)

### 支持的代理类型

| 属性 | 用途 | 格式示例 |
|-----|------|---------|
| `httpProxy` | HTTP REST 请求代理 | `http://127.0.0.1:7890` |
| `httpsProxy` | HTTPS REST 请求代理 | `http://127.0.0.1:7890` |
| `socksProxy` | SOCKS5 代理 | `socks5://127.0.0.1:1080` |
| `wsProxy` | WebSocket 代理 (ws://) | `http://127.0.0.1:7890` |
| `wssProxy` | WebSocket 代理 (wss://) | `http://127.0.0.1:7890` |
| `wsSocksProxy` | WebSocket SOCKS5 代理 | `socks5://127.0.0.1:1080` |
| `proxyUrl` | URL 前缀代理 | `http://127.0.0.1:8080/` |

### Python 示例

```python
import ccxt.async_support as ccxt
import ccxt.pro as ccxtpro

# 方式1: HTTP 代理
exchange = ccxtpro.binance({
    'apiKey': 'YOUR_API_KEY',
    'secret': 'YOUR_SECRET',
    'httpProxy': 'http://127.0.0.1:7890',
    'wsProxy': 'http://127.0.0.1:7890',
})

# 方式2: SOCKS5 代理 (需要 aiohttp-socks)
exchange = ccxtpro.binance({
    'apiKey': 'YOUR_API_KEY',
    'secret': 'YOUR_SECRET',
    'socksProxy': 'socks5://127.0.0.1:1080',
    'wsSocksProxy': 'socks5://127.0.0.1:1080',
})

# 方式3: SOCKS5h (由代理服务器解析 DNS)
exchange = ccxtpro.binance({
    'socksProxy': 'socks5h://127.0.0.1:1080',  # h 后缀让代理解析 DNS
    'wsSocksProxy': 'socks5h://127.0.0.1:1080',
})
```

### 重要说明

- `httpProxy`/`httpsProxy` 只影响 **REST 请求**
- WebSocket 连接需要单独设置 `wsProxy`/`wssProxy` 或 `wsSocksProxy`
- `socks5h://` 协议让代理服务器解析 DNS，解决本地 DNS 无法访问的问题

---

## 三、订单创建 (createOrder)

### 统一订单方法

```python
order = await exchange.create_order(
    symbol='BTC/USDT',      # 交易对
    type='limit',           # 订单类型: 'market', 'limit'
    side='buy',             # 方向: 'buy', 'sell'
    amount=0.001,           # 数量
    price=50000.0,          # 价格 (限价单必需)
    params={}               # 交易所特定参数
)
```

### 市价单

```python
# 市价买入 (注意：部分交易所需要 price 参数计算成本)
order = await exchange.create_order(
    symbol='BTC/USDT',
    type='market',
    side='buy',
    amount=0.001
)

# 市价卖出
order = await exchange.create_order(
    symbol='BTC/USDT',
    type='market',
    side='sell',
    amount=0.001
)
```

### 限价单

```python
order = await exchange.create_order(
    symbol='BTC/USDT',
    type='limit',
    side='sell',
    amount=0.001,
    price=55000.0
)
```

### 止损止盈单 (Stop Loss / Take Profit)

```python
# Binance 止损限价单
order = await exchange.create_order(
    symbol='BTC/USDT',
    type='TAKE_PROFIT_LIMIT',  # 或 'STOP_LOSS_LIMIT'
    side='sell',
    amount=0.001,
    price=50000.0,           # 限价
    params={
        'stopPrice': 51000.0  # 触发价格
    }
)

# OKX 策略订单
order = await exchange.create_order(
    symbol='BTC/USDT',
    type='market',
    side='sell',
    amount=0.001,
    params={
        'tdMode': 'cash',
        'attachAlgoOrds': [
            {
                'tpTriggerPx': '55000',  # 止盈触发价
                'tpOrdPx': '55000',       # 止盈限价
            },
            {
                'slTriggerPx': '48000',  # 止损触发价
                'slOrdPx': '48000',       # 止损限价
            }
        ]
    }
)
```

### 订单结构

```python
{
    'id': '12345-67890:09876/54321',  # 订单ID
    'clientOrderId': 'abcdef-ghijklmnop-qrstuvwxyz',  # 客户端订单ID
    'datetime': '2017-08-17 12:42:48.000',  # ISO8601 时间
    'timestamp': 1502962946216,  # Unix 时间戳 (毫秒)
    'lastTradeTimestamp': 1502962956216,
    'status': 'open',  # 状态: 'open', 'closed', 'canceled'
    'symbol': 'BTC/USDT',
    'type': 'limit',
    'timeInForce': 'GTC',  # 'GTC', 'IOC', 'FOK', 'PO'
    'side': 'buy',
    'price': 50000.0,
    'average': 51000.0,  # 平均成交价
    'amount': 0.001,     # 委托数量
    'filled': 0.001,     # 成交数量
    'remaining': 0.0,    # 剩余数量
    'cost': 51.0,        # 总成本
    'trades': [...],     # 成交明细
    'fee': {             # 手续费
        'currency': 'USDT',
        'cost': 0.051,
        'rate': 0.001
    },
    'info': {...}        # 原始交易所响应
}
```

---

## 四、CCXT.Pro WebSocket 方法

### 核心方法对照表

| REST 方法 | WebSocket 方法 | 说明 |
|----------|---------------|------|
| `fetchOrderBook` | `watchOrderBook` | 订阅订单簿 |
| `fetchTicker` | `watchTicker` | 订阅行情 |
| `fetchTickers` | `watchTickers` | 订阅多个行情 |
| `fetchTrades` | `watchTrades` | 订阅成交记录 |
| `fetchOHLCV` | `watchOHLCV` | 订阅K线 |
| `fetchBalance` | `watchBalance` | 订阅余额 |
| `fetchOrders` | `watchOrders` | 订阅订单更新 |
| - | `watchMyTrades` | 订阅成交更新 |

### 订单簿订阅

```python
import ccxt.pro as ccxtpro

exchange = ccxtpro.binance({
    'apiKey': 'YOUR_KEY',
    'secret': 'YOUR_SECRET',
    'httpProxy': 'http://127.0.0.1:7890',
    'wsProxy': 'http://127.0.0.1:7890',
})

async def monitor_orderbook():
    while True:
        try:
            orderbook = await exchange.watch_order_book('BTC/USDT', limit=5)
            # orderbook 结构:
            # {
            #     'symbol': 'BTC/USDT',
            #     'bids': [[price, amount], ...],  # 买单 (价格降序)
            #     'asks': [[price, amount], ...],  # 卖单 (价格升序)
            #     'timestamp': 1234567890123,
            #     'datetime': '2024-01-01T00:00:00.000Z'
            # }
            bid = orderbook['bids'][0]  # 最高买价
            ask = orderbook['asks'][0]  # 最低卖价
            print(f"买一: {bid[0]} @ {bid[1]}, 卖一: {ask[0]} @ {ask[1]}")
        except Exception as e:
            print(f"Error: {e}")
            await asyncio.sleep(1)
```

### 余额订阅

```python
async def monitor_balance():
    while True:
        try:
            balance = await exchange.watch_balance()
            # balance 结构:
            # {
            #     'BTC': {'free': 1.0, 'used': 0.5, 'total': 1.5},
            #     'USDT': {'free': 50000, 'used': 10000, 'total': 60000},
            #     ...
            #     'info': {...}
            # }
            print(f"USDT 可用: {balance['USDT']['free']}")
        except Exception as e:
            print(f"Error: {e}")
            await asyncio.sleep(1)
```

### 订单状态订阅

```python
async def monitor_orders():
    while True:
        try:
            orders = await exchange.watch_orders()
            for order in orders:
                print(f"Order {order['id']}: {order['status']}")
        except Exception as e:
            print(f"Error: {e}")
```

---

## 五、交易所初始化

### 基本配置

```python
exchange = ccxtpro.binance({
    'apiKey': 'YOUR_API_KEY',
    'secret': 'YOUR_SECRET',
    'password': 'YOUR_PASSWORD',  # OKX 等需要
    'sandbox': True,              # 测试模式
    'enableRateLimit': True,      # 启用请求限速
    'options': {
        'defaultType': 'spot',    # 默认市场类型: spot, future, margin
    }
})
```

### 加载市场

```python
await exchange.load_markets()

# 获取可用交易对
symbols = exchange.symbols  # ['BTC/USDT', 'ETH/USDT', ...]

# 获取市场信息
market = exchange.market('BTC/USDT')
# {
#     'id': 'BTCUSDT',
#     'symbol': 'BTC/USDT',
#     'base': 'BTC',
#     'quote': 'USDT',
#     'baseId': 'BTC',
#     'quoteId': 'USDT',
#     'active': True,
#     'type': 'spot',
#     'spot': True,
#     'margin': False,
#     'future': False,
#     'precision': {'price': 2, 'amount': 6},
#     'limits': {
#         'amount': {'min': 0.00001, 'max': 9000},
#         'price': {'min': 0.01, 'max': 1000000},
#         'cost': {'min': 10, 'max': None}
#     }
# }
```

---

## 六、交易所能力检查

### features 属性

```python
# 检查交易所支持的功能
print(exchange.features)

# 输出示例:
{
    'spot': {
        'sandbox': True,
        'createOrder': {
            'triggerPrice': True,           # 触发订单
            'stopLossPrice': True,          # 止损单
            'takeProfitPrice': True,        # 止盈单
            'attachedStopLossTakeProfit': { # 附加止损止盈
                'triggerPriceType': {'last': True, 'mark': True, 'index': True},
            },
            'selfTradePrevention': True,    # 自成交预防
            'trailing': True,               # 追踪止损
            'iceberg': True,                # 冰山订单
        },
        'createOrders': {'max': 50},        # 批量订单
    }
}
```

### has 属性

```python
# 检查方法可用性
print(exchange.has)

# 关键能力:
{
    'createOrder': True,
    'createOrders': True,        # 批量创建订单
    'cancelOrder': True,
    'cancelAllOrders': True,
    'fetchOrder': True,
    'fetchOrders': True,
    'fetchOpenOrders': True,
    'fetchClosedOrders': True,
    'fetchBalance': True,
    'fetchMyTrades': True,
    'fetchOHLCV': True,
    'fetchOrderBook': True,
}
```

---

## 七、错误处理

### 常见异常

```python
from ccxt import (
    ExchangeError,
    NetworkError,
    RequestTimeout,
    ExchangeNotAvailable,
    InvalidNonce,
    InvalidOrder,
    InsufficientFunds,
    OrderNotFound,
    OrderNotCached,
    AuthenticationError,
)

try:
    order = await exchange.create_order(...)
except InsufficientFunds as e:
    print(f"余额不足: {e}")
except InvalidOrder as e:
    print(f"订单无效: {e}")
except NetworkError as e:
    print(f"网络错误: {e}")
except ExchangeError as e:
    print(f"交易所错误: {e}")
```

### 重试机制

```python
async def create_order_with_retry(exchange, symbol, type, side, amount, price=None, max_retries=3):
    for attempt in range(max_retries):
        try:
            return await exchange.create_order(symbol, type, side, amount, price)
        except NetworkError as e:
            if attempt < max_retries - 1:
                await asyncio.sleep(1)
                continue
            raise
```

---

## 八、精度和限制

### 价格和数量精度

```python
# 获取市场精度
market = exchange.market('BTC/USDT')
price_precision = market['precision']['price']    # 价格精度
amount_precision = market['precision']['amount']  # 数量精度

# 获取交易限制
min_amount = market['limits']['amount']['min']    # 最小数量
min_price = market['limits']['price']['min']      # 最小价格
min_cost = market['limits']['cost']['min']        # 最小交易额

# 精度处理
amount = exchange.amount_to_precision('BTC/USDT', 0.123456789)
price = exchange.price_to_precision('BTC/USDT', 50000.123456789)
```

---

## 九、关闭连接

```python
# 关闭所有连接
await exchange.close()
```

---

## 参考链接

- CCXT Manual: `docs/ccxt.manual.md`
- CCXT.Pro Manual: `docs/ccxt.pro.manual.md`
- GitHub: https://github.com/ccxt/ccxt
- 官方文档: https://docs.ccxt.com
