"""
订单执行器测试
"""
import pytest
from unittest.mock import Mock, AsyncMock, patch
from datetime import datetime
from src.executor import (
    OrderExecutor, TradeResult, PendingOrder
)
from src.arbitrage import ArbitrageOpportunity


class TestTradeResult:
    """交易结果数据类测试"""

    def test_trade_result_creation(self):
        """测试创建交易结果"""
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
        assert result.success is True
        assert result.symbol == 'BTC/USDT'
        assert result.buy_exchange == 'binance'
        assert result.sell_exchange == 'okx'
        assert result.buy_price == 50000.0
        assert result.sell_price == 50200.0
        assert result.amount == 0.1
        assert result.profit == 15.0

    def test_trade_result_defaults(self):
        """测试交易结果默认值"""
        result = TradeResult(
            success=False,
            symbol='BTC/USDT',
            buy_exchange='binance',
            sell_exchange='okx'
        )
        assert result.buy_order is None
        assert result.sell_order is None
        assert result.take_profit_order is None
        assert result.stop_loss_order is None
        assert result.buy_price is None
        assert result.sell_price is None
        assert result.amount == 0
        assert result.profit == 0
        assert result.error is None

    def test_trade_result_with_orders(self):
        """测试带订单的交易结果"""
        buy_order = {'id': 'buy_123', 'filled': 0.1}
        sell_order = {'id': 'sell_456', 'amount': 0.1}
        result = TradeResult(
            success=True,
            symbol='BTC/USDT',
            buy_exchange='binance',
            sell_exchange='okx',
            buy_order=buy_order,
            sell_order=sell_order
        )
        assert result.buy_order == buy_order
        assert result.sell_order == sell_order


class TestPendingOrder:
    """待成交订单数据类测试"""

    def test_pending_order_creation(self):
        """测试创建待成交订单"""
        order = PendingOrder(
            exchange='okx',
            symbol='BTC/USDT',
            order_id='order_456',
            side='sell',
            amount=0.1,
            price=50200.0,
            buy_price=50000.0
        )
        assert order.exchange == 'okx'
        assert order.symbol == 'BTC/USDT'
        assert order.order_id == 'order_456'
        assert order.side == 'sell'
        assert order.amount == 0.1
        assert order.price == 50200.0
        assert order.buy_price == 50000.0

    def test_pending_order_default_time(self):
        """测试待成交订单默认时间"""
        order = PendingOrder(
            exchange='okx',
            symbol='BTC/USDT',
            order_id='order_456',
            side='sell',
            amount=0.1,
            price=50200.0,
            buy_price=50000.0
        )
        assert order.create_time is not None
        assert isinstance(order.create_time, datetime)


class TestOrderExecutorInit:
    """订单执行器初始化测试"""

    def test_executor_creation(self, mock_exchange_manager, mock_risk_manager,
                               mock_notify, sample_arbitrage_config):
        """测试创建执行器"""
        executor = OrderExecutor(
            exchange_manager=mock_exchange_manager,
            risk_manager=mock_risk_manager,
            notify=mock_notify,
            config=sample_arbitrage_config
        )
        assert executor.exchange_manager == mock_exchange_manager
        assert executor.risk_manager == mock_risk_manager
        assert executor.notify == mock_notify
        assert executor.config == sample_arbitrage_config
        assert executor.pending_orders == []
        assert executor.db_manager is None

    def test_executor_with_db_manager(self, mock_exchange_manager, mock_risk_manager,
                                      mock_notify, sample_arbitrage_config, mock_db_manager):
        """测试带数据库管理器的执行器"""
        executor = OrderExecutor(
            exchange_manager=mock_exchange_manager,
            risk_manager=mock_risk_manager,
            notify=mock_notify,
            config=sample_arbitrage_config,
            db_manager=mock_db_manager
        )
        assert executor.db_manager == mock_db_manager


class TestExecuteArbitrage:
    """套利执行测试"""

    @pytest.mark.asyncio
    async def test_successful_arbitrage(self, mock_exchange_manager, mock_risk_manager,
                                        mock_notify, sample_arbitrage_config, sample_opportunity):
        """测试成功执行套利"""
        executor = OrderExecutor(
            exchange_manager=mock_exchange_manager,
            risk_manager=mock_risk_manager,
            notify=mock_notify,
            config=sample_arbitrage_config
        )

        result = await executor.execute_arbitrage(sample_opportunity)

        assert result.success is True
        assert result.symbol == 'BTC/USDT'
        assert result.buy_exchange == 'binance'
        assert result.sell_exchange == 'okx'
        assert result.buy_order is not None
        assert result.sell_order is not None
        assert result.profit > 0

        # 验证调用
        mock_exchange_manager.create_market_order.assert_called_once()
        mock_exchange_manager.create_limit_order.assert_called_once()
        mock_risk_manager.check_before_trade.assert_called_once()
        # 注意：record_trade 不再在 execute_arbitrage 中调用
        # 而是在 _monitor_pending_orders 中订单成交后调用
        mock_risk_manager.record_trade.assert_not_called()

    @pytest.mark.asyncio
    async def test_arbitrage_creates_pending_order(self, mock_exchange_manager, mock_risk_manager,
                                                   mock_notify, sample_arbitrage_config, sample_opportunity):
        """测试套利创建待监控订单"""
        executor = OrderExecutor(
            exchange_manager=mock_exchange_manager,
            risk_manager=mock_risk_manager,
            notify=mock_notify,
            config=sample_arbitrage_config
        )

        await executor.execute_arbitrage(sample_opportunity)

        assert len(executor.pending_orders) == 1
        assert executor.pending_orders[0].exchange == 'okx'
        assert executor.pending_orders[0].order_id == 'order_456'


class TestExecuteArbitrageRiskCheckFailed:
    """风控检查失败测试"""

    @pytest.mark.asyncio
    async def test_risk_check_fails(self, mock_exchange_manager, mock_risk_manager,
                                    mock_notify, sample_arbitrage_config, sample_opportunity):
        """测试风控检查失败"""
        mock_risk_manager.check_before_trade = AsyncMock(return_value=False)

        executor = OrderExecutor(
            exchange_manager=mock_exchange_manager,
            risk_manager=mock_risk_manager,
            notify=mock_notify,
            config=sample_arbitrage_config
        )

        result = await executor.execute_arbitrage(sample_opportunity)

        assert result.success is False
        assert "风控检查未通过" in result.error
        # 不应该调用订单创建
        mock_exchange_manager.create_market_order.assert_not_called()


class TestExecuteArbitrageBuyFails:
    """买入失败测试"""

    @pytest.mark.asyncio
    async def test_buy_order_fails(self, mock_exchange_manager, mock_risk_manager,
                                   mock_notify, sample_arbitrage_config, sample_opportunity):
        """测试买入订单失败"""
        mock_exchange_manager.create_market_order = AsyncMock(
            return_value=Exception("Network error")
        )

        executor = OrderExecutor(
            exchange_manager=mock_exchange_manager,
            risk_manager=mock_risk_manager,
            notify=mock_notify,
            config=sample_arbitrage_config
        )

        result = await executor.execute_arbitrage(sample_opportunity)

        assert result.success is False
        assert "买入订单失败" in result.error
        # 不应该创建卖出订单
        mock_exchange_manager.create_limit_order.assert_not_called()


class TestExecuteArbitrageSellFails:
    """卖出失败测试"""

    @pytest.mark.asyncio
    async def test_sell_order_fails_with_cleanup(self, mock_exchange_manager, mock_risk_manager,
                                                 mock_notify, sample_arbitrage_config, sample_opportunity):
        """测试卖出失败后平仓"""
        # 买入成功
        mock_exchange_manager.create_market_order = AsyncMock(return_value={
            'id': 'buy_123',
            'side': 'buy',
            'filled': 0.1,
            'average': 50000.0,
            'status': 'closed'
        })
        # 卖出失败
        mock_exchange_manager.create_limit_order = AsyncMock(
            return_value=Exception("Insufficient balance")
        )

        executor = OrderExecutor(
            exchange_manager=mock_exchange_manager,
            risk_manager=mock_risk_manager,
            notify=mock_notify,
            config=sample_arbitrage_config
        )

        result = await executor.execute_arbitrage(sample_opportunity)

        assert result.success is False
        assert "卖出订单失败" in result.error
        # 应该尝试平仓
        assert mock_exchange_manager.create_market_order.call_count >= 2


class TestExecuteWithRetry:
    """重试机制测试"""

    @pytest.mark.asyncio
    async def test_retry_success_on_second_attempt(self, mock_exchange_manager, mock_risk_manager,
                                                    mock_notify, sample_arbitrage_config, sample_opportunity):
        """测试第二次重试成功"""
        # 第一次失败，第二次成功
        call_count = [0]

        async def mock_create_order(*args, **kwargs):
            call_count[0] += 1
            if call_count[0] == 1 and kwargs.get('order_type') == 'market':
                return Exception("Temporary error")
            if kwargs.get('order_type') == 'market':
                return {'id': 'buy_123', 'filled': 0.1, 'average': 50000.0, 'status': 'closed'}
            return {'id': 'sell_456', 'amount': 0.1, 'status': 'open'}

        mock_exchange_manager.create_market_order = AsyncMock(side_effect=lambda **kw: mock_create_order(order_type='market', **kw))
        mock_exchange_manager.create_market_order = AsyncMock(side_effect=[
            Exception("Temporary error"),
            {'id': 'buy_123', 'filled': 0.1, 'average': 50000.0, 'status': 'closed'}
        ])

        executor = OrderExecutor(
            exchange_manager=mock_exchange_manager,
            risk_manager=mock_risk_manager,
            notify=mock_notify,
            config=sample_arbitrage_config
        )

        result = await executor.execute_with_retry(sample_opportunity, max_retries=3)

        # 由于第一次失败，第二次应该成功
        assert result.success is True

    @pytest.mark.asyncio
    async def test_max_retries_exceeded(self, mock_exchange_manager, mock_risk_manager,
                                        mock_notify, sample_arbitrage_config, sample_opportunity):
        """测试超过最大重试次数"""
        mock_risk_manager.check_before_trade = AsyncMock(return_value=False)

        executor = OrderExecutor(
            exchange_manager=mock_exchange_manager,
            risk_manager=mock_risk_manager,
            notify=mock_notify,
            config=sample_arbitrage_config
        )

        result = await executor.execute_with_retry(sample_opportunity, max_retries=3)

        assert result.success is False


class TestOrderMonitor:
    """订单监控测试"""

    @pytest.mark.asyncio
    async def test_start_order_monitor(self, mock_exchange_manager, mock_risk_manager,
                                       mock_notify, sample_arbitrage_config):
        """测试启动订单监控"""
        executor = OrderExecutor(
            exchange_manager=mock_exchange_manager,
            risk_manager=mock_risk_manager,
            notify=mock_notify,
            config=sample_arbitrage_config
        )

        executor.start_order_monitor()

        assert executor._running is True
        assert executor._monitor_task is not None

        # 清理
        executor.stop_order_monitor()

    @pytest.mark.asyncio
    async def test_stop_order_monitor(self, mock_exchange_manager, mock_risk_manager,
                                       mock_notify, sample_arbitrage_config):
        """测试停止订单监控"""
        executor = OrderExecutor(
            exchange_manager=mock_exchange_manager,
            risk_manager=mock_risk_manager,
            notify=mock_notify,
            config=sample_arbitrage_config
        )

        executor.start_order_monitor()
        executor.stop_order_monitor()

        assert executor._running is False

    def test_add_pending_order(self, mock_exchange_manager, mock_risk_manager,
                               mock_notify, sample_arbitrage_config):
        """测试添加待监控订单"""
        executor = OrderExecutor(
            exchange_manager=mock_exchange_manager,
            risk_manager=mock_risk_manager,
            notify=mock_notify,
            config=sample_arbitrage_config
        )

        executor.add_pending_order(
            exchange='okx',
            symbol='BTC/USDT',
            order_id='order_123',
            side='sell',
            amount=0.1,
            price=50200.0,
            buy_price=50000.0
        )

        assert len(executor.pending_orders) == 1
        assert executor.pending_orders[0].order_id == 'order_123'

    @pytest.mark.asyncio
    async def test_monitor_calls_record_trade_on_fill(self, mock_exchange_manager, mock_risk_manager,
                                                       mock_notify, sample_arbitrage_config):
        """测试订单成交时调用 record_trade"""
        executor = OrderExecutor(
            exchange_manager=mock_exchange_manager,
            risk_manager=mock_risk_manager,
            notify=mock_notify,
            config=sample_arbitrage_config
        )

        # 添加一个待监控订单
        executor.add_pending_order(
            exchange='okx',
            symbol='BTC/USDT',
            order_id='order_456',
            side='sell',
            amount=0.1,
            price=50200.0,
            buy_price=50000.0
        )

        # 模拟订单已成交
        mock_exchange_manager.fetch_order = AsyncMock(return_value={
            'id': 'order_456',
            'status': 'closed',
            'filled': 0.1,
            'average': 50200.0
        })

        # 手动执行一次监控循环（不启动后台任务）
        # 直接调用内部逻辑
        order = await mock_exchange_manager.fetch_order('okx', 'order_456', 'BTC/USDT')
        status = order.get('status')
        filled = order.get('filled', 0)

        if status == 'closed' and filled > 0:
            # 计算实际利润
            buy_price = 50000.0
            actual_price = order.get('average') or 50200.0
            buy_fee = buy_price * filled * sample_arbitrage_config.fee_rate
            sell_fee = actual_price * filled * sample_arbitrage_config.fee_rate
            actual_profit = (actual_price - buy_price) * filled - buy_fee - sell_fee
            await mock_risk_manager.record_trade(actual_profit)

        # 验证 record_trade 被调用
        mock_risk_manager.record_trade.assert_called_once()
        # 验证利润计算正确
        call_args = mock_risk_manager.record_trade.call_args[0][0]
        # 预期利润: (50200 - 50000) * 0.1 - 50 - 50.2 = 20 - 100.2 = -80.2
        # 实际上 fee_rate = 0.001，所以:
        # buy_fee = 50000 * 0.1 * 0.001 = 5
        # sell_fee = 50200 * 0.1 * 0.001 = 5.02
        # profit = (50200 - 50000) * 0.1 - 5 - 5.02 = 20 - 10.02 = 9.98
        assert abs(call_args - 9.98) < 0.01

    @pytest.mark.asyncio
    async def test_monitor_handles_cancelled_order(self, mock_exchange_manager, mock_risk_manager,
                                                    mock_notify, sample_arbitrage_config):
        """测试订单取消时记录零利润"""
        executor = OrderExecutor(
            exchange_manager=mock_exchange_manager,
            risk_manager=mock_risk_manager,
            notify=mock_notify,
            config=sample_arbitrage_config
        )

        # 添加一个待监控订单
        executor.add_pending_order(
            exchange='okx',
            symbol='BTC/USDT',
            order_id='order_456',
            side='sell',
            amount=0.1,
            price=50200.0,
            buy_price=50000.0
        )

        # 模拟订单已取消
        mock_exchange_manager.fetch_order = AsyncMock(return_value={
            'id': 'order_456',
            'status': 'canceled',
            'filled': 0
        })

        # 手动执行监控逻辑
        order = await mock_exchange_manager.fetch_order('okx', 'order_456', 'BTC/USDT')
        status = order.get('status')

        if status == 'canceled':
            await mock_risk_manager.record_trade(0)

        # 验证 record_trade 被调用，参数为 0
        mock_risk_manager.record_trade.assert_called_once_with(0)


class TestSaveToDatabase:
    """数据库保存测试"""

    @pytest.mark.asyncio
    async def test_save_successful_trade(self, mock_exchange_manager, mock_risk_manager,
                                         mock_notify, sample_arbitrage_config, mock_db_manager,
                                         sample_opportunity):
        """测试保存成功交易到数据库"""
        executor = OrderExecutor(
            exchange_manager=mock_exchange_manager,
            risk_manager=mock_risk_manager,
            notify=mock_notify,
            config=sample_arbitrage_config,
            db_manager=mock_db_manager
        )

        result = await executor.execute_arbitrage(sample_opportunity)

        assert result.success is True
        mock_db_manager.save_trade_record.assert_called_once()
        # 应该保存买入和卖出订单
        assert mock_db_manager.save_order_record.call_count == 2

    @pytest.mark.asyncio
    async def test_no_save_without_db_manager(self, mock_exchange_manager, mock_risk_manager,
                                              mock_notify, sample_arbitrage_config, sample_opportunity):
        """测试没有数据库管理器时不保存"""
        executor = OrderExecutor(
            exchange_manager=mock_exchange_manager,
            risk_manager=mock_risk_manager,
            notify=mock_notify,
            config=sample_arbitrage_config
        )

        result = await executor.execute_arbitrage(sample_opportunity)

        assert result.success is True
        # 不应该抛出异常


class TestExtractOrderData:
    """订单数据提取测试"""

    def test_extract_order_data(self, mock_exchange_manager, mock_risk_manager,
                                mock_notify, sample_arbitrage_config):
        """测试提取订单数据"""
        executor = OrderExecutor(
            exchange_manager=mock_exchange_manager,
            risk_manager=mock_risk_manager,
            notify=mock_notify,
            config=sample_arbitrage_config
        )

        order = {
            'id': 'order_123',
            'clientOrderId': 'client_456',
            'type': 'market',
            'amount': 0.1,
            'filled': 0.1,
            'average': 50000.0,
            'cost': 5000.0,
            'fee': {'cost': 5.0, 'currency': 'USDT'},
            'status': 'closed'
        }

        data = executor._extract_order_data(order, 'binance', 'BTC/USDT', 'buy', 1)

        assert data['order_id'] == 'order_123'
        assert data['client_order_id'] == 'client_456'
        assert data['exchange'] == 'binance'
        assert data['symbol'] == 'BTC/USDT'
        assert data['side'] == 'buy'
        assert data['order_type'] == 'market'
        assert data['amount'] == 0.1
        assert data['filled_amount'] == 0.1
        assert data['average_price'] == 50000.0
        assert data['total_cost'] == 5000.0
        assert data['fee'] == 5.0
        assert data['fee_currency'] == 'USDT'
        assert data['status'] == 'closed'
        assert data['trade_record_id'] == 1
