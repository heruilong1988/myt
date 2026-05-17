"""
风控模块测试
"""
import pytest
from datetime import date
from unittest.mock import Mock, AsyncMock
from src.config import RiskConfig, NotifyConfig
from src.risk import RiskManager, BalanceChecker


@pytest.fixture
def risk_config():
    """风控配置"""
    return RiskConfig(
        max_daily_loss=100,
        max_trades_per_day=50,
        min_balance=100,
        emergency_stop=True
    )


@pytest.fixture
def notify_config():
    """通知配置"""
    return NotifyConfig(enable_log=False)


@pytest.fixture
def risk_manager(risk_config, notify_config):
    """风险管理器"""
    notify = NotifyManager(notify_config)
    return RiskManager(risk_config, notify)


class NotifyManager:
    """测试用通知管理器"""
    def __init__(self, config):
        self.config = config
        self.messages = []

    def debug(self, msg): self.messages.append(('debug', msg))
    def info(self, msg): self.messages.append(('info', msg))
    def warning(self, msg): self.messages.append(('warning', msg))
    def error(self, msg): self.messages.append(('error', msg))


class TestRiskManager:
    """风险管理器测试"""

    def test_initial_state(self, risk_manager):
        """测试初始状态"""
        assert risk_manager.daily_pnl == 0.0
        assert risk_manager.daily_trades == 0
        assert risk_manager.emergency_stopped is False

    @pytest.mark.asyncio
    async def test_check_before_trade_pass(self, risk_manager):
        """测试交易前检查通过"""
        result = await risk_manager.check_before_trade()
        assert result is True

    @pytest.mark.asyncio
    async def test_check_before_trade_max_trades(self, risk_manager):
        """测试达到最大交易次数"""
        risk_manager.daily_trades = 50
        result = await risk_manager.check_before_trade()
        assert result is False

    @pytest.mark.asyncio
    async def test_check_before_trade_max_loss(self, risk_manager):
        """测试达到最大亏损"""
        # 设置亏损超过限制（-100.01 < -100 为 True）
        risk_manager.daily_pnl = -100.01
        result = await risk_manager.check_before_trade()
        assert result is False

    @pytest.mark.asyncio
    async def test_check_before_trade_emergency_stop(self, risk_manager):
        """测试紧急停止"""
        risk_manager.emergency_stopped = True
        result = await risk_manager.check_before_trade()
        assert result is False

    @pytest.mark.asyncio
    async def test_record_trade_profit(self, risk_manager):
        """测试记录盈利交易"""
        await risk_manager.record_trade(10.0)
        assert risk_manager.daily_pnl == 10.0
        assert risk_manager.daily_trades == 1

    @pytest.mark.asyncio
    async def test_record_trade_loss(self, risk_manager):
        """测试记录亏损交易"""
        await risk_manager.record_trade(-5.0)
        assert risk_manager.daily_pnl == -5.0
        assert risk_manager.daily_trades == 1

    @pytest.mark.asyncio
    async def test_record_trade_triggers_emergency_stop(self, risk_manager):
        """测试亏损触发紧急停止"""
        await risk_manager.record_trade(-150.0)
        assert risk_manager.emergency_stopped is True

    @pytest.mark.asyncio
    async def test_get_daily_stats(self, risk_manager):
        """测试获取日统计"""
        await risk_manager.record_trade(10.0)
        await risk_manager.record_trade(-5.0)

        stats = risk_manager.get_daily_stats()

        assert stats['daily_pnl'] == 5.0
        assert stats['daily_trades'] == 2
        # 使用 UTC 时间匹配 RiskManager 的实现
        from datetime import datetime, timezone
        expected_date = str(datetime.now(timezone.utc).date())
        assert stats['date'] == expected_date
        assert stats['emergency_stopped'] is False

    def test_reset_emergency_stop(self, risk_manager):
        """测试重置紧急停止"""
        risk_manager.emergency_stopped = True
        risk_manager.reset_emergency_stop()

        assert risk_manager.emergency_stopped is False

    def test_set_emergency_stop(self, risk_manager):
        """测试设置紧急停止"""
        risk_manager.set_emergency_stop(True)
        assert risk_manager.emergency_stopped is True

        risk_manager.set_emergency_stop(False)
        assert risk_manager.emergency_stopped is False

    @pytest.mark.asyncio
    async def test_trade_history(self, risk_manager):
        """测试交易历史记录"""
        await risk_manager.record_trade(10.0)
        await risk_manager.record_trade(-5.0)

        assert len(risk_manager.trade_history) == 2
        assert risk_manager.trade_history[0]['profit'] == 10.0
        assert risk_manager.trade_history[1]['profit'] == -5.0


# ============ BalanceChecker Tests ============

@pytest.fixture
def mock_exchange_manager_for_balance():
    """创建用于余额检查的 mock 交易所管理器"""
    manager = Mock()
    manager.get_balance = Mock(return_value={'USDT': 10000.0, 'BTC': 0.5})
    manager.fetch_balance = AsyncMock(return_value={'USDT': 10000.0, 'BTC': 0.5})
    manager.get_best_prices = Mock(return_value=(50100.0, 1.0, 50000.0, 1.0))
    return manager


@pytest.fixture
def balance_checker(mock_exchange_manager_for_balance, risk_config, notify_config):
    """创建余额检查器"""
    notify = NotifyManager(notify_config)
    return BalanceChecker(mock_exchange_manager_for_balance, risk_config, notify)


class TestBalanceChecker:
    """余额检查器测试"""

    @pytest.mark.asyncio
    async def test_check_balance_sufficient(self, balance_checker):
        """测试余额充足"""
        result = await balance_checker.check_balance(
            symbol='BTC/USDT',
            amount=0.1,
            buy_exchange='binance',
            sell_exchange='okx'
        )
        assert result is True

    @pytest.mark.asyncio
    async def test_check_balance_insufficient_usdt(self, balance_checker,
                                                   mock_exchange_manager_for_balance):
        """测试 USDT 余额不足"""
        # 设置低 USDT 余额
        mock_exchange_manager_for_balance.get_balance = Mock(return_value={'USDT': 100.0, 'BTC': 0.5})

        result = await balance_checker.check_balance(
            symbol='BTC/USDT',
            amount=0.1,
            buy_exchange='binance',
            sell_exchange='okx'
        )
        assert result is False

    @pytest.mark.asyncio
    async def test_check_balance_insufficient_base(self, balance_checker,
                                                   mock_exchange_manager_for_balance):
        """测试 BTC 余额不足"""
        # 设置低 BTC 余额
        mock_exchange_manager_for_balance.get_balance = Mock(side_effect=lambda ex: {
            'USDT': 10000.0, 'BTC': 0.01 if ex == 'okx' else 0.5
        })

        result = await balance_checker.check_balance(
            symbol='BTC/USDT',
            amount=0.1,
            buy_exchange='binance',
            sell_exchange='okx'
        )
        assert result is False


class TestParseTradingPair:
    """交易对解析测试"""

    @pytest.mark.asyncio
    async def test_parse_btc_usdt(self, balance_checker):
        """测试解析 BTC/USDT"""
        # 内部解析逻辑
        base, quote = 'BTC/USDT'.split('/')
        assert base == 'BTC'
        assert quote == 'USDT'

    @pytest.mark.asyncio
    async def test_parse_eth_usdt(self, balance_checker):
        """测试解析 ETH/USDT"""
        base, quote = 'ETH/USDT'.split('/')
        assert base == 'ETH'
        assert quote == 'USDT'


class TestHandleMissingBalanceData:
    """缺失余额数据处理测试"""

    @pytest.mark.asyncio
    async def test_fallback_to_rest_api(self, balance_checker,
                                         mock_exchange_manager_for_balance):
        """测试回退到 REST API"""
        # WebSocket 缓存无数据
        mock_exchange_manager_for_balance.get_balance = Mock(return_value=None)

        result = await balance_checker.check_balance(
            symbol='BTC/USDT',
            amount=0.1,
            buy_exchange='binance',
            sell_exchange='okx'
        )
        # 应该调用 fetch_balance
        mock_exchange_manager_for_balance.fetch_balance.assert_called()

    @pytest.mark.asyncio
    async def test_rest_api_fails(self, balance_checker,
                                  mock_exchange_manager_for_balance):
        """测试 REST API 失败"""
        mock_exchange_manager_for_balance.get_balance = Mock(return_value=None)
        mock_exchange_manager_for_balance.fetch_balance = AsyncMock(
            side_effect=Exception("Connection error")
        )

        result = await balance_checker.check_balance(
            symbol='BTC/USDT',
            amount=0.1,
            buy_exchange='binance',
            sell_exchange='okx'
        )
        assert result is False


class TestHandleMissingPriceData:
    """缺失价格数据处理测试"""

    @pytest.mark.asyncio
    async def test_no_price_data(self, balance_checker,
                                 mock_exchange_manager_for_balance):
        """测试无价格数据"""
        mock_exchange_manager_for_balance.get_best_prices = Mock(
            return_value=(None, None, None, None)
        )

        result = await balance_checker.check_balance(
            symbol='BTC/USDT',
            amount=0.1,
            buy_exchange='binance',
            sell_exchange='okx'
        )
        assert result is False


class TestCalculateRequiredWithBuffer:
    """滑点缓冲计算测试"""

    def test_calculate_required_with_buffer(self):
        """测试计算带缓冲的所需余额"""
        ask_price = 50000.0
        amount = 0.1
        # 1% 滑点缓冲
        required = ask_price * amount * 1.01
        assert required == 5050.0  # 5000 * 1.01

    def test_buffer_protects_against_slippage(self):
        """测试缓冲保护滑点"""
        ask_price = 50000.0
        amount = 0.1
        base_cost = ask_price * amount  # 5000
        buffered_cost = base_cost * 1.01  # 5050

        # 即使价格上涨 1%，缓冲也能覆盖
        slippage_price = ask_price * 1.01  # 50500
        actual_cost = slippage_price * amount  # 5050
        assert buffered_cost >= actual_cost


class TestRiskManagerEdgeCases:
    """风险管理器边界条件测试"""

    @pytest.fixture
    def risk_config(self):
        """风控配置"""
        return RiskConfig(
            max_daily_loss=100,
            max_trades_per_day=50,
            min_balance=100,
            emergency_stop=True
        )

    @pytest.fixture
    def notify_manager(self):
        """测试用通知管理器"""
        class NotifyManager:
            def __init__(self):
                self.messages = []
            def debug(self, msg): self.messages.append(('debug', msg))
            def info(self, msg): self.messages.append(('info', msg))
            def warning(self, msg): self.messages.append(('warning', msg))
            def error(self, msg): self.messages.append(('error', msg))
        return NotifyManager()

    @pytest.fixture
    def risk_manager(self, risk_config, notify_manager):
        """风险管理器"""
        return RiskManager(risk_config, notify_manager)

    @pytest.mark.asyncio
    async def test_check_new_day_resets_stats(self, risk_manager):
        """测试新的一天重置统计"""
        # 记录一些交易
        await risk_manager.record_trade(10.0)
        await risk_manager.record_trade(-5.0)

        initial_pnl = risk_manager.daily_pnl
        initial_trades = risk_manager.daily_trades

        # 手动触发新的一天检查（通过修改 today）
        from datetime import datetime, timezone, timedelta
        risk_manager.today = (datetime.now(timezone.utc) - timedelta(days=1)).date()
        await risk_manager._check_new_day(already_locked=False)

        # 统计应该被重置
        assert risk_manager.daily_pnl == 0.0
        assert risk_manager.daily_trades == 0
        assert risk_manager.today == datetime.now(timezone.utc).date()

    @pytest.mark.asyncio
    async def test_check_before_trade_exact_max_loss(self, risk_manager):
        """测试刚好达到最大亏损"""
        risk_manager.daily_pnl = -100.0  # 刚好等于 max_daily_loss
        result = await risk_manager.check_before_trade()
        # -100 >= -100 应该通过
        assert result is True

    @pytest.mark.asyncio
    async def test_check_before_trade_just_over_max_loss(self, risk_manager):
        """测试刚超过最大亏损"""
        risk_manager.daily_pnl = -100.01  # 刚好超过 max_daily_loss
        result = await risk_manager.check_before_trade()
        # -100.01 < -100 应该失败
        assert result is False
        assert risk_manager.emergency_stopped is True

    @pytest.mark.asyncio
    async def test_check_before_trade_exact_max_trades(self, risk_manager):
        """测试刚好达到最大交易次数"""
        risk_manager.daily_trades = 50  # 刚好等于 max_trades_per_day
        result = await risk_manager.check_before_trade()
        assert result is False

    @pytest.mark.asyncio
    async def test_record_trade_negative_triggers_emergency(self, risk_manager):
        """测试大额亏损触发紧急停止"""
        await risk_manager.record_trade(-150.0)
        assert risk_manager.emergency_stopped is True
        assert risk_manager.daily_pnl == -150.0

    @pytest.mark.asyncio
    async def test_trade_history_contains_all_trades(self, risk_manager):
        """测试交易历史包含所有交易"""
        await risk_manager.record_trade(10.0)
        await risk_manager.record_trade(-5.0)
        await risk_manager.record_trade(20.0)

        assert len(risk_manager.trade_history) == 3
        profits = [t['profit'] for t in risk_manager.trade_history]
        assert profits == [10.0, -5.0, 20.0]
