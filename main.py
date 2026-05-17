#!/usr/bin/env python3
"""
CEX搬砖套利程序 - 主入口
"""
import asyncio
import signal
import sys
from typing import Optional

from src.config import load_config, validate_config
from src.exchanges import ExchangeManager
from src.arbitrage import ArbitrageEngine
from src.executor import OrderExecutor
from src.risk import RiskManager, BalanceChecker
from src.notify import NotifyManager
from src.db import DatabaseManager


class ArbitrageBot:
    """搬砖套利机器人"""

    def __init__(self, config_path: str = "config.yaml"):
        self.config_path = config_path
        self.config = None
        self.exchange_manager: Optional[ExchangeManager] = None
        self.arbitrage_engine: Optional[ArbitrageEngine] = None
        self.executor: Optional[OrderExecutor] = None
        self.risk_manager: Optional[RiskManager] = None
        self.balance_checker: Optional[BalanceChecker] = None
        self.notify: Optional[NotifyManager] = None
        self.db_manager: Optional[DatabaseManager] = None
        self.running = False

    async def initialize(self) -> None:
        """初始化所有组件"""
        # 加载配置
        self.config = load_config(self.config_path)
        validate_config(self.config)

        # 初始化通知
        self.notify = NotifyManager(self.config.notify)
        self.notify.info("=" * 50)
        self.notify.info("CEX搬砖套利程序启动")
        self.notify.info("=" * 50)

        # 初始化交易所管理器
        self.exchange_manager = ExchangeManager(proxy=self.config.proxy)
        await self.exchange_manager.init_all(self.config.exchanges)
        self.notify.info(f"已连接交易所: {self.exchange_manager.get_exchange_names()}")

        # 初始化风控
        self.risk_manager = RiskManager(self.config.risk, self.notify)

        # 初始化数据库
        self.db_manager = DatabaseManager(self.config.database)
        await self.db_manager.init()
        self.notify.info("数据库连接成功")

        # 初始化余额检查
        self.balance_checker = BalanceChecker(
            self.exchange_manager, self.config.risk, self.notify
        )

        # 初始化套利引擎
        self.arbitrage_engine = ArbitrageEngine(
            self.exchange_manager, self.config.arbitrage, self.notify
        )

        # 初始化订单执行器
        self.executor = OrderExecutor(
            exchange_manager=self.exchange_manager,
            risk_manager=self.risk_manager,
            notify=self.notify,
            config=self.config.arbitrage,
            db_manager=self.db_manager
        )

        # 启动限价单监控任务
        self.executor.start_order_monitor()
        self.notify.info("限价单监控任务已启动")

        self.notify.info(f"监控交易对: {self.config.symbols}")
        self.notify.info(f"最小收益率阈值: {self.config.arbitrage.min_profit_rate * 100:.2f}%")
        self.notify.info(f"单次交易金额上限: {self.config.arbitrage.trade_amount} USDT")

    async def handle_opportunity(self, opportunity) -> None:
        """处理套利机会"""
        # 检查余额
        has_balance = await self.balance_checker.check_balance(
            symbol=opportunity.symbol,
            amount=opportunity.amount,
            buy_exchange=opportunity.buy_exchange,
            sell_exchange=opportunity.sell_exchange
        )

        if not has_balance:
            self.notify.warning("余额不足，跳过此次机会")
            return

        # 执行套利
        result = await self.executor.execute_arbitrage(opportunity)

        # 打印日统计
        if result.success:
            stats = self.risk_manager.get_daily_stats()
            self.notify.daily_summary(stats)

    async def run(self) -> None:
        """运行套利机器人"""
        try:
            await self.initialize()

            self.running = True
            self.notify.info("开始监控套利机会... (Ctrl+C 停止)")

            # 启动监控
            await self.arbitrage_engine.monitor(
                symbols=self.config.symbols,
                callback=self.handle_opportunity
            )

        except KeyboardInterrupt:
            self.notify.info("收到停止信号...")
        except Exception as e:
            self.notify.error(f"运行异常: {e}")
            raise
        finally:
            await self.shutdown()

    async def shutdown(self) -> None:
        """关闭程序"""
        self.notify.info("正在关闭...")

        # 停止限价单监控
        if self.executor:
            self.executor.stop_order_monitor()

        if self.arbitrage_engine:
            self.arbitrage_engine.stop()

        if self.exchange_manager:
            await self.exchange_manager.close()

        if self.db_manager:
            await self.db_manager.close()

        # 打印最终统计
        if self.risk_manager:
            stats = self.risk_manager.get_daily_stats()
            self.notify.daily_summary(stats)

        self.notify.info("程序已退出")


async def main():
    """主函数"""
    # 创建机器人实例
    bot = ArbitrageBot(config_path="config.yaml")

    # 设置信号处理
    loop = asyncio.get_event_loop()

    def signal_handler():
        bot.running = False
        if bot.arbitrage_engine:
            bot.arbitrage_engine.stop()

    # Windows下使用不同的信号处理方式
    if sys.platform == 'win32':
        signal.signal(signal.SIGINT, lambda s, f: signal_handler())
    else:
        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(sig, signal_handler)

    # 运行机器人
    await bot.run()


if __name__ == "__main__":
    asyncio.run(main())
