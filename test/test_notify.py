"""
通知模块测试
"""
import pytest
import os
import tempfile
import logging
from unittest.mock import Mock, patch
from src.notify import NotifyManager
from src.config import NotifyConfig
from src.executor import TradeResult
from datetime import datetime


class TestNotifyManagerInit:
    """通知管理器初始化测试"""

    def test_init_with_log_enabled(self):
        """测试启用日志初始化"""
        config = NotifyConfig(enable_log=True, log_level='INFO')
        notify = NotifyManager(config)

        assert notify.config == config
        assert notify.logger is not None
        assert notify.logger.name == 'arbitrage'

    def test_init_with_log_disabled(self):
        """测试禁用日志初始化"""
        config = NotifyConfig(enable_log=False, log_level='DEBUG')
        notify = NotifyManager(config)

        assert notify.config == config
        assert notify.logger is not None

    def test_init_with_different_log_levels(self):
        """测试不同日志级别"""
        for level in ['DEBUG', 'INFO', 'WARNING', 'ERROR']:
            config = NotifyConfig(enable_log=False, log_level=level)
            notify = NotifyManager(config)
            assert notify.logger.level == getattr(logging, level)


class TestLogLevels:
    """日志级别测试"""

    @pytest.fixture
    def notify(self):
        """创建通知管理器"""
        config = NotifyConfig(enable_log=False, log_level='DEBUG')
        return NotifyManager(config)

    def test_debug_message(self, notify):
        """测试调试消息"""
        with patch.object(notify.logger, 'debug') as mock_debug:
            notify.debug("test debug message")
            mock_debug.assert_called_once_with("test debug message")

    def test_info_message(self, notify):
        """测试信息消息"""
        with patch.object(notify.logger, 'info') as mock_info:
            notify.info("test info message")
            mock_info.assert_called_once_with("test info message")

    def test_warning_message(self, notify):
        """测试警告消息"""
        with patch.object(notify.logger, 'warning') as mock_warning:
            notify.warning("test warning message")
            mock_warning.assert_called_once_with("test warning message")

    def test_error_message(self, notify):
        """测试错误消息"""
        with patch.object(notify.logger, 'error') as mock_error:
            notify.error("test error message")
            mock_error.assert_called_once_with("test error message")


class TestTradeResultFormatting:
    """交易结果格式化测试"""

    @pytest.fixture
    def notify(self):
        """创建通知管理器"""
        config = NotifyConfig(enable_log=False, log_level='INFO')
        return NotifyManager(config)

    def test_successful_trade_result(self, notify):
        """测试成功交易结果格式化"""
        result = TradeResult(
            success=True,
            symbol='BTC/USDT',
            buy_exchange='binance',
            sell_exchange='okx',
            buy_price=50000.0,
            sell_price=50200.0,
            amount=0.1,
            profit=15.0,
            timestamp="2024-01-01 12:00:00"
        )

        with patch.object(notify.logger, 'info') as mock_info:
            notify.trade_result(result)
            call_args = mock_info.call_args[0][0]
            assert "✓ 交易成功" in call_args
            assert "BTC/USDT" in call_args
            assert "binance" in call_args
            assert "okx" in call_args
            assert "50000" in call_args
            assert "50200" in call_args
            assert "15" in call_args

    def test_failed_trade_result(self, notify):
        """测试失败交易结果格式化"""
        result = TradeResult(
            success=False,
            symbol='BTC/USDT',
            buy_exchange='binance',
            sell_exchange='okx',
            error="风控检查未通过",
            timestamp="2024-01-01 12:00:00"
        )

        with patch.object(notify.logger, 'error') as mock_error:
            notify.trade_result(result)
            call_args = mock_error.call_args[0][0]
            assert "✗ 交易失败" in call_args
            assert "BTC/USDT" in call_args
            assert "风控检查未通过" in call_args

    def test_trade_result_with_take_profit(self, notify):
        """测试带止盈的交易结果"""
        result = TradeResult(
            success=True,
            symbol='BTC/USDT',
            buy_exchange='binance',
            sell_exchange='okx',
            buy_price=50000.0,
            sell_price=50200.0,
            amount=0.1,
            profit=15.0,
            take_profit_price=50500.0,
            timestamp="2024-01-01 12:00:00"
        )

        with patch.object(notify.logger, 'info') as mock_info:
            notify.trade_result(result)
            call_args = mock_info.call_args[0][0]
            assert "止盈" in call_args
            assert "50500" in call_args

    def test_trade_result_with_stop_loss(self, notify):
        """测试带止损的交易结果"""
        result = TradeResult(
            success=True,
            symbol='BTC/USDT',
            buy_exchange='binance',
            sell_exchange='okx',
            buy_price=50000.0,
            sell_price=50200.0,
            amount=0.1,
            profit=15.0,
            stop_loss_price=49750.0,
            timestamp="2024-01-01 12:00:00"
        )

        with patch.object(notify.logger, 'info') as mock_info:
            notify.trade_result(result)
            call_args = mock_info.call_args[0][0]
            assert "止损" in call_args
            assert "49750" in call_args


class TestOpportunityFormatting:
    """套利机会格式化测试"""

    @pytest.fixture
    def notify(self):
        """创建通知管理器"""
        config = NotifyConfig(enable_log=False, log_level='INFO')
        return NotifyManager(config)

    def test_opportunity_found(self, notify):
        """测试发现套利机会格式化"""
        with patch.object(notify.logger, 'info') as mock_info:
            notify.opportunity_found(
                symbol='BTC/USDT',
                buy_exchange='binance',
                buy_price=50000.0,
                sell_exchange='okx',
                sell_price=50200.0,
                profit_rate=0.004,
                profit=20.0,
                buy_cost=5000.0
            )
            call_args = mock_info.call_args[0][0]
            assert "★ 套利机会" in call_args
            assert "BTC/USDT" in call_args
            assert "binance" in call_args
            assert "okx" in call_args
            assert "50000" in call_args
            assert "50200" in call_args
            assert "0.40" in call_args or "0.4" in call_args  # 百分比
            assert "20" in call_args


class TestPriceUpdateFormatting:
    """价格更新格式化测试"""

    @pytest.fixture
    def notify(self):
        """创建通知管理器"""
        config = NotifyConfig(enable_log=False, log_level='DEBUG')
        return NotifyManager(config)

    def test_price_update(self, notify):
        """测试价格更新格式化"""
        from src.arbitrage import PriceInfo

        prices = {
            'binance': PriceInfo(
                exchange='binance',
                symbol='BTC/USDT',
                bid_price=50000.0,
                bid_amount=1.0,
                ask_price=50001.0,
                ask_amount=1.0
            ),
            'okx': PriceInfo(
                exchange='okx',
                symbol='BTC/USDT',
                bid_price=50002.0,
                bid_amount=1.0,
                ask_price=50003.0,
                ask_amount=1.0
            )
        }

        with patch.object(notify.logger, 'debug') as mock_debug:
            notify.price_update('BTC/USDT', prices)
            mock_debug.assert_called_once()
            call_args = mock_debug.call_args[0][0]
            assert "BTC/USDT" in call_args
            assert "binance" in call_args
            assert "okx" in call_args


class TestDailySummaryFormatting:
    """日统计格式化测试"""

    @pytest.fixture
    def notify(self):
        """创建通知管理器"""
        config = NotifyConfig(enable_log=False, log_level='INFO')
        return NotifyManager(config)

    def test_daily_summary(self, notify):
        """测试日统计格式化"""
        stats = {
            'date': '2024-01-01',
            'daily_pnl': 50.0,
            'daily_trades': 10,
            'emergency_stopped': False
        }

        with patch.object(notify.logger, 'info') as mock_info:
            notify.daily_summary(stats)
            call_args = mock_info.call_args[0][0]
            assert "📊 日统计" in call_args
            assert "2024-01-01" in call_args
            assert "50" in call_args
            assert "10" in call_args

    def test_daily_summary_with_emergency_stop(self, notify):
        """测试带紧急停止的日统计"""
        stats = {
            'date': '2024-01-01',
            'daily_pnl': -100.0,
            'daily_trades': 20,
            'emergency_stopped': True
        }

        with patch.object(notify.logger, 'info') as mock_info:
            notify.daily_summary(stats)
            call_args = mock_info.call_args[0][0]
            assert "📊 日统计" in call_args


class TestLogFileCreation:
    """日志文件创建测试"""

    def test_log_file_created(self):
        """测试日志文件创建"""
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch('os.path.exists', return_value=False):
                with patch('os.makedirs') as mock_makedirs:
                    config = NotifyConfig(enable_log=True, log_level='INFO')
                    notify = NotifyManager(config)
                    # logs 目录应该被创建
                    mock_makedirs.assert_called_with('logs')

    def test_log_file_name_format(self):
        """测试日志文件名格式"""
        config = NotifyConfig(enable_log=True, log_level='INFO')
        notify = NotifyManager(config)

        # 检查是否有文件处理器
        file_handlers = [h for h in notify.logger.handlers
                        if isinstance(h, logging.FileHandler)]

        if file_handlers:
            # 文件名应该包含日期
            handler = file_handlers[0]
            assert 'arbitrage_' in handler.baseFilename
            # 日期格式 YYYYMMDD
            date_part = datetime.now().strftime('%Y%m%d')
            assert date_part in handler.baseFilename

    def test_no_file_handler_when_disabled(self):
        """测试禁用日志时无文件处理器"""
        config = NotifyConfig(enable_log=False, log_level='INFO')
        notify = NotifyManager(config)

        # 不应该有文件处理器
        file_handlers = [h for h in notify.logger.handlers
                        if isinstance(h, logging.FileHandler)]
        assert len(file_handlers) == 0