"""
pytest 配置和共享 fixtures
"""
import pytest
import sys
import os
from unittest.mock import Mock, AsyncMock
from datetime import datetime

# 添加项目根目录到 Python 路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.config import (
    Config, ExchangeConfig, ArbitrageConfig,
    RiskConfig, NotifyConfig, DatabaseConfig, ProxyConfig
)
from src.arbitrage import ArbitrageOpportunity
from src.executor import TradeResult, PendingOrder


@pytest.fixture
def sample_config():
    """创建测试配置"""
    config = Config()
    config.exchanges = {
        'binance': ExchangeConfig(
            api_key='test_key',
            secret='test_secret'
        ),
        'okx': ExchangeConfig(
            api_key='test_key',
            secret='test_secret',
            password='test_password'
        )
    }
    config.symbols = ['BTC/USDT', 'ETH/USDT']
    config.arbitrage = ArbitrageConfig(
        min_profit_rate=0.003,
        trade_amount=100,  # 100 USDT
        check_interval=1,
        fee_rate=0.001,
        slippage=0.0005,
        stop_loss_percent=0.005
    )
    config.risk = RiskConfig(
        max_daily_loss=100,
        max_trades_per_day=50,
        min_balance=100,
        emergency_stop=True
    )
    config.notify = NotifyConfig(
        enable_log=True,
        log_level='DEBUG'
    )
    config.database = DatabaseConfig(
        host='localhost',
        port=3306,
        user='root',
        password='test',
        database='test_arbitrage'
    )
    config.proxy = ProxyConfig(
        enabled=False,
        http_proxy='',
        ws_proxy=''
    )
    return config


@pytest.fixture
def sample_arbitrage_config():
    """创建套利配置"""
    return ArbitrageConfig(
        min_profit_rate=0.003,
        trade_amount=100,  # 100 USDT
        check_interval=1,
        fee_rate=0.001,
        slippage=0.0005,
        stop_loss_percent=0.005
    )


@pytest.fixture
def sample_risk_config():
    """创建风控配置"""
    return RiskConfig(
        max_daily_loss=100,
        max_trades_per_day=50,
        min_balance=100,
        emergency_stop=True
    )


# ============ Mock Fixtures ============

class MockNotify:
    """Mock 通知管理器，捕获所有消息"""
    def __init__(self):
        self.messages = []

    def debug(self, msg):
        self.messages.append(('debug', msg))

    def info(self, msg):
        self.messages.append(('info', msg))

    def warning(self, msg):
        self.messages.append(('warning', msg))

    def error(self, msg):
        self.messages.append(('error', msg))

    def trade_result(self, result):
        self.messages.append(('trade_result', result))


@pytest.fixture
def mock_notify():
    """创建 mock 通知管理器"""
    return MockNotify()


@pytest.fixture
def mock_exchange_manager():
    """创建 mock 交易所管理器"""
    manager = Mock()
    manager.get_exchange_names.return_value = ['binance', 'okx']
    manager.get_best_prices.return_value = (50000.0, 1.0, 50001.0, 1.0)
    manager.get_balance.return_value = {'USDT': 10000.0, 'BTC': 0.5}
    manager.create_market_order = AsyncMock(return_value={
        'id': 'order_123',
        'symbol': 'BTC/USDT',
        'side': 'buy',
        'type': 'market',
        'amount': 0.1,
        'filled': 0.1,
        'average': 50000.0,
        'cost': 5000.0,
        'status': 'closed'
    })
    manager.create_limit_order = AsyncMock(return_value={
        'id': 'order_456',
        'symbol': 'BTC/USDT',
        'side': 'sell',
        'type': 'limit',
        'amount': 0.1,
        'price': 50200.0,
        'status': 'open'
    })
    manager.create_oco_order = AsyncMock(side_effect=NotImplementedError("OCO not supported"))
    manager.create_take_profit_order = AsyncMock(return_value={
        'id': 'order_tp',
        'status': 'open'
    })
    manager.create_stop_loss_order = AsyncMock(return_value={
        'id': 'order_sl',
        'status': 'open'
    })
    manager.fetch_order = AsyncMock(return_value={
        'id': 'order_456',
        'status': 'closed',
        'filled': 0.1,
        'average': 50200.0
    })
    return manager


@pytest.fixture
def mock_risk_manager():
    """创建 mock 控管理器"""
    manager = Mock()
    manager.check_before_trade = AsyncMock(return_value=True)
    manager.record_trade = AsyncMock()  # 改为 AsyncMock
    manager.daily_pnl = 0.0
    manager.daily_trades = 0
    manager.emergency_stopped = False
    return manager


@pytest.fixture
def mock_db_manager():
    """创建 mock 数据库管理器"""
    manager = Mock()
    manager.save_trade_record = AsyncMock(return_value=Mock(id=1))
    manager.save_order_record = AsyncMock(return_value=Mock(id=1))
    return manager


# ============ Sample Data Fixtures ============

@pytest.fixture
def sample_opportunity():
    """创建测试套利机会"""
    return ArbitrageOpportunity(
        symbol='BTC/USDT',
        buy_exchange='binance',
        buy_price=50000.0,
        sell_exchange='okx',
        sell_price=50200.0,
        spread=0.004,
        profit_rate=0.003,
        net_profit=15.0,
        amount=0.1,
        buy_cost=5000.0
    )


@pytest.fixture
def sample_trade_result():
    """创建测试交易结果"""
    return TradeResult(
        success=True,
        symbol='BTC/USDT',
        buy_exchange='binance',
        sell_exchange='okx',
        buy_order={'id': 'order_123', 'filled': 0.1, 'average': 50000.0},
        sell_order={'id': 'order_456', 'amount': 0.1, 'price': 50200.0},
        buy_price=50000.0,
        sell_price=50200.0,
        amount=0.1,
        profit=15.0,
        timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    )


@pytest.fixture
def sample_pending_order():
    """创建测试待成交订单"""
    return PendingOrder(
        exchange='okx',
        symbol='BTC/USDT',
        order_id='order_456',
        side='sell',
        amount=0.1,
        price=50200.0,
        buy_price=50000.0
    )


# ============ Helper Functions ============

def create_mock_order(order_id='order_123', side='buy', filled=0.1, average=50000.0, status='closed'):
    """创建 mock 订单响应"""
    return {
        'id': order_id,
        'symbol': 'BTC/USDT',
        'side': side,
        'type': 'market',
        'amount': filled,
        'filled': filled,
        'average': average,
        'cost': filled * average,
        'status': status,
        'fee': {'cost': filled * average * 0.001, 'currency': 'USDT'}
    }
