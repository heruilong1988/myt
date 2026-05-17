"""
套利引擎测试
"""
import pytest
from unittest.mock import Mock, MagicMock
from src.arbitrage import (
    ArbitrageEngine, PriceInfo, ArbitrageOpportunity
)
from src.config import ArbitrageConfig


class TestPriceInfo:
    """价格信息数据类测试"""

    def test_price_info_creation(self):
        """测试创建价格信息"""
        price = PriceInfo(
            exchange='binance',
            symbol='BTC/USDT',
            bid_price=50000.0,
            bid_amount=1.0,
            ask_price=50001.0,
            ask_amount=2.0
        )
        assert price.exchange == 'binance'
        assert price.symbol == 'BTC/USDT'
        assert price.bid_price == 50000.0
        assert price.ask_price == 50001.0


class TestArbitrageOpportunity:
    """套利机会数据类测试"""

    def test_opportunity_creation(self):
        """测试创建套利机会"""
        opp = ArbitrageOpportunity(
            symbol='BTC/USDT',
            buy_exchange='binance',
            buy_price=50000.0,
            sell_exchange='okx',
            sell_price=50100.0,
            spread=0.002,
            profit_rate=0.002,
            net_profit=50.0,
            amount=0.1,
            buy_cost=5000.0
        )
        assert opp.symbol == 'BTC/USDT'
        assert opp.buy_exchange == 'binance'
        assert opp.sell_exchange == 'okx'
        assert opp.spread == 0.002
        assert opp.profit_rate == 0.002
        assert opp.net_profit == 50.0
        assert opp.buy_cost == 5000.0


class TestArbitrageEngine:
    """套利引擎测试"""

    @pytest.fixture
    def mock_exchange_manager(self):
        """创建模拟交易所管理器"""
        manager = Mock()
        manager.get_exchange_names.return_value = ['binance', 'okx']
        return manager

    @pytest.fixture
    def mock_notify(self):
        """创建模拟通知器"""
        return Mock()

    @pytest.fixture
    def engine(self, mock_exchange_manager, sample_arbitrage_config, mock_notify):
        """创建套利引擎实例"""
        return ArbitrageEngine(
            exchange_manager=mock_exchange_manager,
            config=sample_arbitrage_config,
            notify=mock_notify
        )

    def test_calculate_opportunity_positive_spread(self, engine):
        """测试正价差的套利机会计算"""
        buy_info = PriceInfo(
            exchange='binance',
            symbol='BTC/USDT',
            bid_price=50000.0,
            bid_amount=1.0,
            ask_price=49900.0,  # 买入价
            ask_amount=0.5
        )
        sell_info = PriceInfo(
            exchange='okx',
            symbol='BTC/USDT',
            bid_price=50050.0,  # 卖出价
            bid_amount=0.3,
            ask_price=50100.0,
            ask_amount=1.0
        )

        opp = engine.calculate_opportunity('BTC/USDT', buy_info, sell_info)

        assert opp is not None
        assert opp.symbol == 'BTC/USDT'
        assert opp.buy_exchange == 'binance'
        assert opp.sell_exchange == 'okx'
        assert opp.buy_price == 49900.0
        assert opp.sell_price == 50050.0
        # 价差 = (50050 - 49900) / 49900 ≈ 0.003
        assert opp.spread > 0

    def test_calculate_opportunity_negative_spread(self, engine):
        """测试负价差（无套利机会）"""
        buy_info = PriceInfo(
            exchange='binance',
            symbol='BTC/USDT',
            bid_price=50000.0,
            bid_amount=1.0,
            ask_price=50100.0,  # 高买入价
            ask_amount=0.5
        )
        sell_info = PriceInfo(
            exchange='okx',
            symbol='BTC/USDT',
            bid_price=49900.0,  # 低卖出价
            bid_amount=0.3,
            ask_price=50000.0,
            ask_amount=1.0
        )

        # 虽然价差为负，但函数仍会返回机会对象
        opp = engine.calculate_opportunity('BTC/USDT', buy_info, sell_info)

        assert opp is not None
        # 价差应为负
        assert opp.spread < 0

    def test_calculate_net_profit(self, engine):
        """测试净利润计算（扣除手续费和滑点）"""
        # trade_amount 为 USDT 金额，买入价格 50000，可买 0.1 BTC
        engine.config.trade_amount = 5000  # 5000 USDT

        buy_info = PriceInfo(
            exchange='binance',
            symbol='BTC/USDT',
            bid_price=50000.0,
            bid_amount=1.0,
            ask_price=50000.0,
            ask_amount=0.1
        )
        sell_info = PriceInfo(
            exchange='okx',
            symbol='BTC/USDT',
            bid_price=50200.0,
            bid_amount=0.1,
            ask_price=50300.0,
            ask_amount=1.0
        )

        opp = engine.calculate_opportunity('BTC/USDT', buy_info, sell_info)

        # 验证利润计算（扣除手续费和滑点）
        # 买入成本 = 50000 * 0.1 = 5000
        # 卖出收入 = 50200 * 0.1 = 5020
        # 手续费 = (5000 + 5020) * 0.001 = 10.02
        # 滑点 = (5000 + 5020) * 0.0005 = 5.01
        # 净利润 ≈ 5020 - 5000 - 10.02 - 5.01 ≈ 4.97
        assert opp.net_profit > 0
        # amount = min(trade_amount/buy_price, ask_amount, bid_amount)
        assert opp.amount == 0.1

    def test_calculate_net_profit_includes_fees(self, engine):
        """测试净利润已扣除手续费"""
        engine.config.trade_amount = 50000  # 50000 USDT，可买 1 BTC
        engine.config.fee_rate = 0.001  # 0.1%
        engine.config.slippage = 0  # 忽略滑点以便验证手续费

        buy_info = PriceInfo(
            exchange='binance',
            symbol='BTC/USDT',
            bid_price=50000.0,
            bid_amount=2.0,
            ask_price=50000.0,
            ask_amount=1.0
        )
        sell_info = PriceInfo(
            exchange='okx',
            symbol='BTC/USDT',
            bid_price=50200.0,  # 价差 0.4%
            bid_amount=1.0,
            ask_price=50300.0,
            ask_amount=2.0
        )

        opp = engine.calculate_opportunity('BTC/USDT', buy_info, sell_info)

        # 手动计算验证
        # 买入成本 = 50000 * 1.0 = 50000
        # 卖出收入 = 50200 * 1.0 = 50200
        # 买入手续费 = 50000 * 0.001 = 50
        # 卖出手续费 = 50200 * 0.001 = 50.2
        # 净利润 = 50200 - 50000 - 50 - 50.2 = 99.8
        expected_profit = 50200 - 50000 - 50 - 50.2
        assert abs(opp.net_profit - expected_profit) < 0.01

    def test_get_prices_no_data(self, engine, mock_exchange_manager):
        """测试无价格数据情况"""
        mock_exchange_manager.get_best_prices.return_value = (None, None, None, None)

        prices = engine.get_prices('BTC/USDT')

        assert prices == {}

    def test_get_prices_with_data(self, engine, mock_exchange_manager):
        """测试有价格数据情况"""
        # 模拟返回价格数据
        def mock_get_prices(exchange, symbol):
            if exchange == 'binance':
                return (50000.0, 1.0, 50001.0, 2.0)
            elif exchange == 'okx':
                return (50002.0, 1.5, 50003.0, 2.5)
            return (None, None, None, None)

        mock_exchange_manager.get_best_prices.side_effect = mock_get_prices

        prices = engine.get_prices('BTC/USDT')

        assert 'binance' in prices
        assert 'okx' in prices
        assert prices['binance'].bid_price == 50000.0
        assert prices['okx'].ask_price == 50003.0

    def test_find_opportunities_below_threshold(self, engine, mock_exchange_manager):
        """测试价差低于阈值"""
        engine.config.min_profit_rate = 0.01  # 设置高阈值 1%

        def mock_get_prices(exchange, symbol):
            # 价差很小，不满足阈值
            if exchange == 'binance':
                return (50000.0, 1.0, 50000.0, 1.0)
            elif exchange == 'okx':
                return (50010.0, 1.0, 50010.0, 1.0)
            return (None, None, None, None)

        mock_exchange_manager.get_best_prices.side_effect = mock_get_prices

        opportunities = engine.find_opportunities('BTC/USDT')

        # 价差很小，不应有机会
        assert len(opportunities) == 0

    def test_find_opportunities_above_threshold(self, engine, mock_exchange_manager):
        """测试价差满足阈值"""
        engine.config.min_profit_rate = 0.001  # 设置低阈值 0.1%

        def mock_get_prices(exchange, symbol):
            # 创建明显价差
            if exchange == 'binance':
                return (50100.0, 0.5, 49900.0, 0.5)  # 低价买入
            elif exchange == 'okx':
                return (50200.0, 0.5, 50300.0, 0.5)  # 高价卖出
            return (None, None, None, None)

        mock_exchange_manager.get_best_prices.side_effect = mock_get_prices

        opportunities = engine.find_opportunities('BTC/USDT')

        # 应该发现套利机会
        assert len(opportunities) > 0
        assert opportunities[0].profit_rate >= engine.config.min_profit_rate

    def test_find_opportunities_zero_net_profit(self, engine, mock_exchange_manager):
        """测试净利润为零或负时不返回机会"""
        engine.config.min_profit_rate = 0.0001  # 设置极低阈值

        def mock_get_prices(exchange, symbol):
            # 价差刚好被手续费抵消
            if exchange == 'binance':
                return (50000.0, 1.0, 50000.0, 1.0)
            elif exchange == 'okx':
                # 价差约 0.1%，手续费约 0.2%，净利润为负
                return (50050.0, 1.0, 50050.0, 1.0)
            return (None, None, None, None)

        mock_exchange_manager.get_best_prices.side_effect = mock_get_prices

        opportunities = engine.find_opportunities('BTC/USDT')

        # 净利润为负，不应该返回机会
        assert len(opportunities) == 0

    def test_stop_monitoring(self, engine):
        """测试停止监控"""
        engine.running = True
        engine.stop()
        assert engine.running is False


class TestArbitrageEngineEdgeCases:
    """套利引擎边界条件测试"""

    @pytest.fixture
    def mock_exchange_manager(self):
        """创建模拟交易所管理器"""
        manager = Mock()
        manager.get_exchange_names.return_value = ['binance', 'okx']
        return manager

    @pytest.fixture
    def mock_notify(self):
        """创建模拟通知器"""
        return Mock()

    @pytest.fixture
    def engine(self, mock_exchange_manager, sample_arbitrage_config, mock_notify):
        """创建套利引擎实例"""
        return ArbitrageEngine(
            exchange_manager=mock_exchange_manager,
            config=sample_arbitrage_config,
            notify=mock_notify
        )

    def test_calculate_opportunity_zero_amount(self, engine):
        """测试交易数量为零"""
        buy_info = PriceInfo(
            exchange='binance',
            symbol='BTC/USDT',
            bid_price=50000.0,
            bid_amount=0.0,  # 无深度
            ask_price=50000.0,
            ask_amount=0.0
        )
        sell_info = PriceInfo(
            exchange='okx',
            symbol='BTC/USDT',
            bid_price=50200.0,
            bid_amount=0.0,
            ask_price=50300.0,
            ask_amount=1.0
        )

        opp = engine.calculate_opportunity('BTC/USDT', buy_info, sell_info)
        assert opp is None

    def test_calculate_opportunity_zero_buy_cost(self, engine):
        """测试买入成本为零"""
        engine.config.trade_amount = 0  # 交易金额为零

        buy_info = PriceInfo(
            exchange='binance',
            symbol='BTC/USDT',
            bid_price=50000.0,
            bid_amount=1.0,
            ask_price=50000.0,
            ask_amount=1.0
        )
        sell_info = PriceInfo(
            exchange='okx',
            symbol='BTC/USDT',
            bid_price=50200.0,
            bid_amount=1.0,
            ask_price=50300.0,
            ask_amount=1.0
        )

        opp = engine.calculate_opportunity('BTC/USDT', buy_info, sell_info)
        # 当 buy_cost 为 0 时，profit_rate 应该是 0
        if opp:
            assert opp.profit_rate == 0

    def test_find_opportunities_single_exchange(self, engine, mock_exchange_manager):
        """测试只有一个交易所数据"""
        def mock_get_prices(exchange, symbol):
            if exchange == 'binance':
                return (50000.0, 1.0, 50001.0, 1.0)
            return (None, None, None, None)  # okx 无数据

        mock_exchange_manager.get_best_prices.side_effect = mock_get_prices

        opportunities = engine.find_opportunities('BTC/USDT')
        assert len(opportunities) == 0  # 需要至少两个交易所

    def test_get_cached_price_exception(self, engine, mock_exchange_manager, mock_notify):
        """测试获取缓存价格时异常"""
        mock_exchange_manager.get_best_prices.side_effect = Exception("Connection error")

        result = engine._get_cached_price('binance', 'BTC/USDT')
        assert result is None
        mock_notify.error.assert_called()
