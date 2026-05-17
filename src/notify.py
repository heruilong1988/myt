"""
通知模块
处理日志和消息通知
"""
import os
import logging
from datetime import datetime
from typing import Optional, TYPE_CHECKING
from .config import NotifyConfig

if TYPE_CHECKING:
    from .executor import TradeResult


class NotifyManager:
    """通知管理器"""

    def __init__(self, config: NotifyConfig):
        self.config = config
        self.logger = self._setup_logger()

    def _setup_logger(self) -> logging.Logger:
        """设置日志记录器"""
        logger = logging.getLogger('arbitrage')
        logger.setLevel(getattr(logging, self.config.log_level, logging.INFO))

        # 清除已有的处理器
        logger.handlers.clear()

        # 控制台处理器
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)
        console_format = logging.Formatter(
            '%(asctime)s | %(levelname)-8s | %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        console_handler.setFormatter(console_format)
        logger.addHandler(console_handler)

        # 文件处理器
        if self.config.enable_log:
            log_dir = 'logs'
            if not os.path.exists(log_dir):
                os.makedirs(log_dir)

            log_file = os.path.join(
                log_dir,
                f"arbitrage_{datetime.now().strftime('%Y%m%d')}.log"
            )
            file_handler = logging.FileHandler(log_file, encoding='utf-8')
            file_handler.setLevel(logging.DEBUG)
            file_format = logging.Formatter(
                '%(asctime)s | %(levelname)-8s | %(message)s',
                datefmt='%Y-%m-%d %H:%M:%S'
            )
            file_handler.setFormatter(file_format)
            logger.addHandler(file_handler)

        return logger

    def debug(self, msg: str) -> None:
        """调试信息"""
        self.logger.debug(msg)

    def info(self, msg: str) -> None:
        """普通信息"""
        self.logger.info(msg)

    def warning(self, msg: str) -> None:
        """警告信息"""
        self.logger.warning(msg)

    def error(self, msg: str) -> None:
        """错误信息"""
        self.logger.error(msg)

    def trade_result(self, result: "TradeResult") -> None:
        """记录交易结果"""
        if result.success:
            # 构建止盈止损信息
            tp_sl_info = ""
            if result.take_profit_price:
                tp_sl_info += f" | 止盈: {result.take_profit_price:.4f}"
            if result.stop_loss_price:
                tp_sl_info += f" | 止损: {result.stop_loss_price:.4f}"

            self.info(
                f"✓ 交易成功 | {result.symbol} | "
                f"买入: {result.buy_exchange}@{result.buy_price:.4f} | "
                f"卖出: {result.sell_exchange}@{result.sell_price:.4f} | "
                f"数量: {result.amount:.6f} | "
                f"利润: {result.profit:.4f} USDT{tp_sl_info}"
            )
        else:
            self.error(
                f"✗ 交易失败 | {result.symbol} | "
                f"买入: {result.buy_exchange} | "
                f"卖出: {result.sell_exchange} | "
                f"错误: {result.error}"
            )

    def opportunity_found(self, symbol: str, buy_exchange: str,
                         buy_price: float, sell_exchange: str,
                         sell_price: float, profit_rate: float,
                         profit: float, buy_cost: float) -> None:
        """发现套利机会"""
        self.info(
            f"★ 套利机会 | {symbol} | "
            f"买: {buy_exchange}@{buy_price:.4f} → "
            f"卖: {sell_exchange}@{sell_price:.4f} | "
            f"收益率: {profit_rate*100:.2f}% | "
            f"预期利润: {profit:.4f} USDT | "
            f"交易金额: {buy_cost:.2f} USDT"
        )

    def price_update(self, symbol: str, prices: dict) -> None:
        """价格更新"""
        price_str = " | ".join([
            f"{ex}: 买{p.bid_price:.4f}/卖{p.ask_price:.4f}"
            for ex, p in prices.items()
        ])
        self.debug(f"价格 | {symbol} | {price_str}")

    def daily_summary(self, stats: dict) -> None:
        """日统计汇总"""
        self.info(
            f"📊 日统计 | {stats['date']} | "
            f"盈亏: {stats['daily_pnl']:.2f} USDT | "
            f"交易: {stats['daily_trades']}次 | "
            f"紧急停止: {'是' if stats['emergency_stopped'] else '否'}"
        )
