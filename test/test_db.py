"""
数据库模块测试
"""
import pytest
from datetime import datetime
from unittest.mock import Mock, AsyncMock, patch
from src.db import (
    TradeRecord, OrderRecord, DatabaseConfig,
    DatabaseManager
)


class TestTradeRecord:
    """交易记录模型测试"""

    def test_trade_record_creation(self):
        """测试创建交易记录"""
        record = TradeRecord(
            symbol='BTC/USDT',
            trade_time=datetime.now(),
            buy_exchange='binance',
            buy_price=50000.0,
            buy_amount=0.1,
            sell_exchange='okx',
            sell_price=50100.0,
            sell_amount=0.1,
            gross_profit=10.0,
            net_profit=8.0,
            spread=0.002,
            success=True
        )
        assert record.symbol == 'BTC/USDT'
        assert record.buy_exchange == 'binance'
        assert record.sell_exchange == 'okx'
        assert record.success is True

    def test_trade_record_defaults(self):
        """测试交易记录默认值定义"""
        # SQLAlchemy 的默认值在数据库层面应用，实例化时不会自动设置
        # 这里验证列定义中包含默认值
        from sqlalchemy import inspect
        mapper = inspect(TradeRecord)

        # 检查默认值定义
        gross_profit_col = mapper.columns['gross_profit']
        net_profit_col = mapper.columns['net_profit']
        success_col = mapper.columns['success']

        assert gross_profit_col.default is not None
        assert net_profit_col.default is not None
        assert success_col.default is not None


class TestOrderRecord:
    """订单记录模型测试"""

    def test_order_record_creation(self):
        """测试创建订单记录"""
        record = OrderRecord(
            trade_record_id=1,
            order_id='12345',
            symbol='BTC/USDT',
            exchange='binance',
            order_type='market',
            side='buy',
            amount=0.1,
            filled_amount=0.1,
            average_price=50000.0,
            status='closed'
        )
        assert record.order_id == '12345'
        assert record.exchange == 'binance'
        assert record.side == 'buy'
        assert record.status == 'closed'

    def test_order_record_defaults(self):
        """测试订单记录默认值定义"""
        # SQLAlchemy 的默认值在数据库层面应用，实例化时不会自动设置
        # 这里验证列定义中包含默认值
        from sqlalchemy import inspect
        mapper = inspect(OrderRecord)

        # 检查默认值定义
        filled_amount_col = mapper.columns['filled_amount']
        status_col = mapper.columns['status']

        assert filled_amount_col.default is not None
        assert status_col.default is not None
        assert status_col.default.arg == 'pending'


class TestDatabaseConfig:
    """数据库配置测试"""

    def test_database_config_defaults(self):
        """测试默认数据库配置"""
        config = DatabaseConfig()
        assert config.host == 'localhost'
        assert config.port == 3306
        assert config.user == 'root'
        assert config.password == ''
        assert config.database == 'arbitrage'

    def test_database_config_custom(self):
        """测试自定义数据库配置"""
        config = DatabaseConfig(
            host='192.168.1.1',
            port=3307,
            user='admin',
            password='secret',
            database='my_db'
        )
        assert config.host == '192.168.1.1'
        assert config.port == 3307
        assert config.user == 'admin'
        assert config.database == 'my_db'


class TestDatabaseManager:
    """数据库管理器测试"""

    @pytest.fixture
    def db_config(self):
        """创建测试数据库配置"""
        return DatabaseConfig(
            host='localhost',
            port=3306,
            user='root',
            password='root',
            database='test_arbitrage'
        )

    def test_get_async_url(self, db_config):
        """测试异步连接 URL"""
        manager = DatabaseManager(db_config)
        url = manager.get_async_url()

        assert 'mysql+aiomysql' in url
        assert 'root' in url
        assert 'localhost' in url
        assert 'test_arbitrage' in url

    def test_get_sync_url(self, db_config):
        """测试同步连接 URL"""
        manager = DatabaseManager(db_config)
        url = manager.get_sync_url()

        assert 'mysql+pymysql' in url
        assert 'root' in url
        assert 'localhost' in url

    @pytest.mark.asyncio
    async def test_save_trade_record(self, db_config):
        """测试保存交易记录"""
        manager = DatabaseManager(db_config)

        # 模拟会话
        mock_session = AsyncMock()
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=None)
        mock_session.add = Mock()
        mock_session.commit = AsyncMock()
        mock_session.refresh = AsyncMock()

        manager.async_session = Mock(return_value=mock_session)

        trade_data = {
            'symbol': 'BTC/USDT',
            'buy_exchange': 'binance',
            'buy_price': 50000.0,
            'buy_amount': 0.1,
            'sell_exchange': 'okx',
            'sell_price': 50100.0,
            'sell_amount': 0.1,
            'net_profit': 8.0,
            'success': True
        }

        result = await manager.save_trade_record(trade_data)

        mock_session.add.assert_called_once()
        mock_session.commit.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_daily_summary(self, db_config):
        """测试获取日统计"""
        manager = DatabaseManager(db_config)

        # 模拟会话和查询结果
        mock_session = AsyncMock()
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=None)

        mock_result = Mock()
        mock_scalars = Mock()
        mock_scalars.all.return_value = []  # 空记录
        mock_result.scalars.return_value = mock_scalars

        mock_session.execute = AsyncMock(return_value=mock_result)

        manager.async_session = Mock(return_value=mock_session)

        summary = await manager.get_daily_summary()

        assert summary['total_trades'] == 0
        assert summary['total_profit'] == 0
        assert summary['win_rate'] == 0
