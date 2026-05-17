"""
交易所管理模块测试
"""
import pytest
from unittest.mock import Mock, AsyncMock, patch
from src.exchanges import ExchangeManager
from src.config import ExchangeConfig, ProxyConfig


class TestExchangeManager:
    """交易所管理器测试"""

    @pytest.fixture
    def proxy_config(self):
        """创建代理配置"""
        return ProxyConfig(
            enabled=True,
            http_proxy="http://127.0.0.1:7890",
            ws_proxy="http://127.0.0.1:7890"
        )

    @pytest.fixture
    def exchange_config(self):
        """创建交易所配置"""
        return ExchangeConfig(
            api_key='test_api_key',
            secret='test_secret',
            password='test_password',
            sandbox=True
        )

    def test_exchange_manager_creation_no_proxy(self):
        """测试无代理创建管理器"""
        manager = ExchangeManager()
        assert manager.exchanges == {}
        assert manager._proxy is None

    def test_exchange_manager_creation_with_proxy(self, proxy_config):
        """测试带代理创建管理器"""
        manager = ExchangeManager(proxy=proxy_config)
        assert manager._proxy == proxy_config
        assert manager._proxy.enabled is True

    @pytest.mark.asyncio
    async def test_init_exchange_config(self, proxy_config, exchange_config):
        """测试交易所初始化配置"""
        manager = ExchangeManager(proxy=proxy_config)

        with patch('ccxt.pro.binance') as mock_exchange:
            mock_instance = Mock()
            mock_exchange.return_value = mock_instance

            await manager.init_exchange('binance', exchange_config)

            # 验证配置参数
            call_args = mock_exchange.call_args[0][0]
            assert call_args['apiKey'] == 'test_api_key'
            assert call_args['secret'] == 'test_secret'
            assert call_args['password'] == 'test_password'
            assert call_args['sandbox'] is True
            assert call_args['httpProxy'] == "http://127.0.0.1:7890"
            assert call_args['wsProxy'] == "http://127.0.0.1:7890"

    @pytest.mark.asyncio
    async def test_init_exchange_unsupported(self):
        """测试不支持的交易所"""
        manager = ExchangeManager()

        with pytest.raises(ValueError, match="不支持的交易所"):
            await manager.init_exchange('nonexistent_exchange', ExchangeConfig())

    def test_get_exchange_names(self):
        """测试获取交易所名称列表"""
        manager = ExchangeManager()
        manager.exchanges = {'binance': Mock(), 'okx': Mock()}

        names = manager.get_exchange_names()

        assert 'binance' in names
        assert 'okx' in names
        assert len(names) == 2

    def test_get_orderbook_no_data(self):
        """测试获取不存在的订单簿"""
        manager = ExchangeManager()
        result = manager.get_orderbook('binance', 'BTC/USDT')
        assert result is None

    def test_get_orderbook_with_data(self):
        """测试获取订单簿数据"""
        manager = ExchangeManager()
        manager.orderbooks = {
            'BTC/USDT': {
                'binance': {
                    'bids': [[50000.0, 1.0]],
                    'asks': [[50001.0, 2.0]]
                }
            }
        }

        result = manager.get_orderbook('binance', 'BTC/USDT')
        assert result is not None
        assert result['bids'][0][0] == 50000.0

    def test_get_best_prices(self):
        """测试获取最优价格"""
        manager = ExchangeManager()
        manager.orderbooks = {
            'BTC/USDT': {
                'binance': {
                    'bids': [[50000.0, 1.0], [49999.0, 0.5]],
                    'asks': [[50001.0, 2.0], [50002.0, 1.0]]
                }
            }
        }

        bid_price, bid_amount, ask_price, ask_amount = \
            manager.get_best_prices('binance', 'BTC/USDT')

        assert bid_price == 50000.0
        assert bid_amount == 1.0
        assert ask_price == 50001.0
        assert ask_amount == 2.0

    def test_get_best_prices_no_data(self):
        """测试无数据时获取最优价格"""
        manager = ExchangeManager()

        result = manager.get_best_prices('binance', 'BTC/USDT')

        assert result == (None, None, None, None)

    def test_get_balance_no_data(self):
        """测试获取不存在的余额"""
        manager = ExchangeManager()
        result = manager.get_balance('binance')
        assert result is None

    def test_get_balance_with_data(self):
        """测试获取余额"""
        manager = ExchangeManager()
        manager.balances = {
            'binance': {'USDT': 1000.0, 'BTC': 0.5}
        }

        # 获取全部余额
        result = manager.get_balance('binance')
        assert result['USDT'] == 1000.0
        assert result['BTC'] == 0.5

        # 获取指定币种余额
        result = manager.get_balance('binance', 'USDT')
        assert result == 1000.0


class TestProxyConfiguration:
    """代理配置测试"""

    def test_no_proxy_config(self):
        """测试无代理配置"""
        manager = ExchangeManager(proxy=None)
        assert manager._proxy is None

    def test_disabled_proxy(self):
        """测试禁用代理"""
        proxy = ProxyConfig(enabled=False, http_proxy="http://127.0.0.1:7890")
        manager = ExchangeManager(proxy=proxy)
        assert manager._proxy.enabled is False

    def test_enabled_proxy(self):
        """测试启用代理"""
        proxy = ProxyConfig(
            enabled=True,
            http_proxy="http://127.0.0.1:7890",
            ws_proxy="http://127.0.0.1:7890"
        )
        manager = ExchangeManager(proxy=proxy)
        assert manager._proxy.enabled is True
        assert manager._proxy.http_proxy == "http://127.0.0.1:7890"
