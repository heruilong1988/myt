"""
数据库模块
使用 SQLAlchemy ORM 实现数据持久化
"""
import asyncio
from datetime import datetime
from typing import Optional, List, Dict, Any
from dataclasses import dataclass

from sqlalchemy import Column, Integer, Float, String, DateTime, Text, Boolean, create_engine, Index
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from sqlalchemy import select


class Base(DeclarativeBase):
    """SQLAlchemy 基类"""
    pass


class TradeRecord(Base):
    """交易记录表 - 存储每次套利交易的整体信息"""
    __tablename__ = "trade_records"

    id = Column(Integer, primary_key=True, autoincrement=True)

    # 交易基本信息
    symbol = Column(String(20), nullable=False, comment="交易对")
    trade_time = Column(DateTime, nullable=False, default=datetime.now, comment="交易时间")

    # 买入信息
    buy_exchange = Column(String(20), nullable=False, comment="买入交易所")
    buy_price = Column(Float, nullable=False, comment="买入价格")
    buy_amount = Column(Float, nullable=False, comment="买入数量")

    # 卖出信息
    sell_exchange = Column(String(20), nullable=False, comment="卖出交易所")
    sell_price = Column(Float, nullable=False, comment="卖出价格")
    sell_amount = Column(Float, nullable=False, comment="卖出数量")

    # 收益信息
    gross_profit = Column(Float, nullable=False, default=0, comment="毛利润")
    buy_fee = Column(Float, nullable=False, default=0, comment="买入手续费")
    sell_fee = Column(Float, nullable=False, default=0, comment="卖出手续费")
    slippage_cost = Column(Float, nullable=False, default=0, comment="滑点成本")
    net_profit = Column(Float, nullable=False, default=0, comment="净利润")
    spread = Column(Float, nullable=False, default=0, comment="价差比例")

    # 交易状态
    success = Column(Boolean, nullable=False, default=False, comment="是否成功")
    error_msg = Column(Text, nullable=True, comment="错误信息")

    # 订单ID关联
    buy_order_id = Column(String(50), nullable=True, comment="买入订单ID")
    sell_order_id = Column(String(50), nullable=True, comment="卖出订单ID")

    # 索引定义
    __table_args__ = (
        Index('idx_trade_symbol', 'symbol'),
        Index('idx_trade_time', 'trade_time'),
        Index('idx_trade_success', 'success'),
    )

    def __repr__(self):
        return f"<TradeRecord(id={self.id}, symbol={self.symbol}, profit={self.net_profit})>"


class OrderRecord(Base):
    """订单记录表 - 存储每笔订单的详细信息"""
    __tablename__ = "order_records"

    id = Column(Integer, primary_key=True, autoincrement=True)

    # 关联交易记录
    trade_record_id = Column(Integer, nullable=True, comment="关联的交易记录ID")

    # 订单基本信息
    order_id = Column(String(50), nullable=True, comment="交易所订单ID")
    client_order_id = Column(String(50), nullable=True, comment="客户端订单ID")
    symbol = Column(String(20), nullable=False, comment="交易对")
    exchange = Column(String(20), nullable=False, comment="交易所")

    # 订单详情
    order_type = Column(String(10), nullable=False, comment="订单类型: market/limit")
    side = Column(String(10), nullable=False, comment="买卖方向: buy/sell")
    price = Column(Float, nullable=True, comment="委托价格")
    amount = Column(Float, nullable=False, comment="委托数量")

    # 成交信息
    filled_amount = Column(Float, nullable=False, default=0, comment="成交数量")
    average_price = Column(Float, nullable=True, comment="成交均价")
    total_cost = Column(Float, nullable=True, comment="总成本/收入")
    fee = Column(Float, nullable=True, comment="手续费")
    fee_currency = Column(String(10), nullable=True, comment="手续费币种")

    # 订单状态
    status = Column(String(20), nullable=False, default="pending", comment="订单状态")

    # 时间戳
    create_time = Column(DateTime, nullable=False, default=datetime.now, comment="创建时间")
    update_time = Column(DateTime, nullable=False, default=datetime.now, onupdate=datetime.now, comment="更新时间")

    # 原始响应
    raw_response = Column(Text, nullable=True, comment="交易所原始响应JSON")

    # 索引定义
    __table_args__ = (
        Index('idx_order_trade_record_id', 'trade_record_id'),
        Index('idx_order_symbol', 'symbol'),
        Index('idx_order_exchange', 'exchange'),
        Index('idx_order_status', 'status'),
    )

    def __repr__(self):
        return f"<OrderRecord(id={self.id}, order_id={self.order_id}, symbol={self.symbol}, side={self.side})>"


@dataclass
class DatabaseConfig:
    """数据库配置"""
    host: str = "localhost"
    port: int = 3306
    user: str = "root"
    password: str = ""
    database: str = "arbitrage"


class DatabaseManager:
    """数据库管理器"""

    def __init__(self, config: DatabaseConfig):
        self.config = config
        self.engine = None
        self.async_session = None

    def get_async_url(self) -> str:
        """获取异步数据库连接URL"""
        return (
            f"mysql+aiomysql://{self.config.user}:{self.config.password}"
            f"@{self.config.host}:{self.config.port}/{self.config.database}"
        )

    def get_sync_url(self) -> str:
        """获取同步数据库连接URL"""
        return (
            f"mysql+pymysql://{self.config.user}:{self.config.password}"
            f"@{self.config.host}:{self.config.port}/{self.config.database}"
        )

    async def init(self) -> None:
        """初始化数据库连接"""
        # 创建异步引擎
        self.engine = create_async_engine(
            self.get_async_url(),
            echo=False,
            pool_size=5,
            max_overflow=10,
            pool_recycle=3600
        )

        # 创建异步会话工厂
        self.async_session = sessionmaker(
            self.engine,
            class_=AsyncSession,
            expire_on_commit=False
        )

        # 创建表
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    async def close(self) -> None:
        """关闭数据库连接"""
        if self.engine:
            await self.engine.dispose()

    async def save_trade_record(self, trade_data: Dict[str, Any]) -> TradeRecord:
        """保存交易记录"""
        async with self.async_session() as session:
            record = TradeRecord(
                symbol=trade_data.get('symbol'),
                trade_time=datetime.now(),
                buy_exchange=trade_data.get('buy_exchange'),
                buy_price=trade_data.get('buy_price', 0),
                buy_amount=trade_data.get('buy_amount', 0),
                sell_exchange=trade_data.get('sell_exchange'),
                sell_price=trade_data.get('sell_price', 0),
                sell_amount=trade_data.get('sell_amount', 0),
                gross_profit=trade_data.get('gross_profit', 0),
                buy_fee=trade_data.get('buy_fee', 0),
                sell_fee=trade_data.get('sell_fee', 0),
                slippage_cost=trade_data.get('slippage_cost', 0),
                net_profit=trade_data.get('net_profit', 0),
                spread=trade_data.get('spread', 0),
                success=trade_data.get('success', False),
                error_msg=trade_data.get('error_msg'),
                buy_order_id=trade_data.get('buy_order_id'),
                sell_order_id=trade_data.get('sell_order_id')
            )
            session.add(record)
            await session.commit()
            await session.refresh(record)
            return record

    async def save_order_record(self, order_data: Dict[str, Any]) -> OrderRecord:
        """保存订单记录"""
        async with self.async_session() as session:
            record = OrderRecord(
                trade_record_id=order_data.get('trade_record_id'),
                order_id=order_data.get('order_id'),
                client_order_id=order_data.get('client_order_id'),
                symbol=order_data.get('symbol'),
                exchange=order_data.get('exchange'),
                order_type=order_data.get('order_type', 'market'),
                side=order_data.get('side'),
                price=order_data.get('price'),
                amount=order_data.get('amount'),
                filled_amount=order_data.get('filled_amount', 0),
                average_price=order_data.get('average_price'),
                total_cost=order_data.get('total_cost'),
                fee=order_data.get('fee'),
                fee_currency=order_data.get('fee_currency'),
                status=order_data.get('status', 'pending'),
                raw_response=order_data.get('raw_response')
            )
            session.add(record)
            await session.commit()
            await session.refresh(record)
            return record

    async def get_trade_records(self, limit: int = 100) -> List[TradeRecord]:
        """获取交易记录列表"""
        async with self.async_session() as session:
            stmt = select(TradeRecord).order_by(TradeRecord.id.desc()).limit(limit)
            result = await session.execute(stmt)
            return result.scalars().all()

    async def get_order_records(self, trade_record_id: int = None, limit: int = 100) -> List[OrderRecord]:
        """获取订单记录列表"""
        async with self.async_session() as session:
            if trade_record_id:
                stmt = select(OrderRecord).where(
                    OrderRecord.trade_record_id == trade_record_id
                ).order_by(OrderRecord.id.desc())
            else:
                stmt = select(OrderRecord).order_by(OrderRecord.id.desc()).limit(limit)
            result = await session.execute(stmt)
            return result.scalars().all()

    async def get_daily_summary(self, date: datetime = None) -> Dict[str, Any]:
        """获取日交易统计"""
        if date is None:
            date = datetime.now().date()

        start_time = datetime.combine(date, datetime.min.time())
        end_time = datetime.combine(date, datetime.max.time())

        async with self.async_session() as session:
            stmt = select(TradeRecord).where(
                TradeRecord.trade_time >= start_time,
                TradeRecord.trade_time <= end_time,
                TradeRecord.success == True
            )
            result = await session.execute(stmt)
            records = result.scalars().all()

            total_profit = sum(r.net_profit for r in records)
            total_trades = len(records)
            win_trades = len([r for r in records if r.net_profit > 0])
            loss_trades = len([r for r in records if r.net_profit <= 0])

            return {
                'date': str(date),
                'total_profit': total_profit,
                'total_trades': total_trades,
                'win_trades': win_trades,
                'loss_trades': loss_trades,
                'win_rate': win_trades / total_trades if total_trades > 0 else 0
            }
