"""
风控模块
控制交易风险
"""
import asyncio
from datetime import datetime, date, timezone
from typing import Dict, List
from .config import RiskConfig
from .notify import NotifyManager


class RiskManager:
    """风险管理器"""

    def __init__(self, config: RiskConfig, notify: NotifyManager):
        self.config = config
        self.notify = notify

        # 日统计 - 使用 UTC 时间避免时区问题
        self.today: date = datetime.now(timezone.utc).date()
        self.daily_pnl: float = 0.0
        self.daily_trades: int = 0

        # 交易历史
        self.trade_history: List[Dict] = []

        # 紧急停止标志
        self.emergency_stopped: bool = False

        # 用于防止竞态条件的异步锁
        self._lock = asyncio.Lock()

    async def _check_new_day(self, already_locked: bool = False) -> None:
        """检查是否新的一天（使用 UTC 时间），使用锁保护"""
        async def _do_check():
            today = datetime.now(timezone.utc).date()
            if today != self.today:
                # 保存前一天的统计
                prev_day = self.today
                prev_pnl = self.daily_pnl
                prev_trades = self.daily_trades

                # 重置统计
                self.today = today
                self.daily_pnl = 0.0
                self.daily_trades = 0

                self.notify.info(
                    f"新的一天开始 (UTC)，重置统计数据 | "
                    f"前日 {prev_day}: 盈亏 {prev_pnl:.2f} USDT, 交易 {prev_trades} 次"
                )

        if already_locked:
            await _do_check()
        else:
            async with self._lock:
                await _do_check()

    async def check_before_trade(self) -> bool:
        """交易前风控检查"""
        await self._check_new_day(already_locked=False)

        # 检查紧急停止
        if self.emergency_stopped:
            self.notify.warning("紧急停止已激活，禁止交易")
            return False

        # 检查日交易次数
        if self.daily_trades >= self.config.max_trades_per_day:
            self.notify.warning(
                f"达到日交易次数限制: {self.daily_trades}/{self.config.max_trades_per_day}"
            )
            return False

        # 检查日亏损（只检查一次，避免重复）
        if self.daily_pnl < -self.config.max_daily_loss:
            if self.config.emergency_stop:
                self.emergency_stopped = True
            self.notify.warning(
                f"达到日亏损限制: {self.daily_pnl:.2f} USDT "
                f"(限制: {self.config.max_daily_loss} USDT)"
            )
            return False

        return True

    async def record_trade(self, profit: float) -> None:
        """记录交易结果（使用锁保护）"""
        async with self._lock:
            await self._check_new_day(already_locked=True)

            self.daily_pnl += profit
            self.daily_trades += 1

            self.trade_history.append({
                'date': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                'profit': profit,
                'daily_pnl': self.daily_pnl,
                'daily_trades': self.daily_trades
            })

            # 检查是否需要触发紧急停止
            if self.daily_pnl < -self.config.max_daily_loss:
                self.emergency_stopped = True
                self.notify.warning(
                    f"触发紧急停止: 日亏损 {self.daily_pnl:.2f} USDT"
                )

    def get_daily_stats(self) -> Dict:
        """获取日统计"""
        return {
            'date': str(self.today),
            'daily_pnl': self.daily_pnl,
            'daily_trades': self.daily_trades,
            'max_daily_loss': self.config.max_daily_loss,
            'max_trades_per_day': self.config.max_trades_per_day,
            'emergency_stopped': self.emergency_stopped
        }

    def reset_emergency_stop(self) -> None:
        """重置紧急停止状态"""
        self.emergency_stopped = False
        self.notify.info("紧急停止已重置")

    def set_emergency_stop(self, stopped: bool = True) -> None:
        """设置紧急停止"""
        self.emergency_stopped = stopped
        if stopped:
            self.notify.warning("已手动触发紧急停止")
        else:
            self.notify.info("已解除紧急停止")


class BalanceChecker:
    """余额检查器"""

    def __init__(self, exchange_manager, config: RiskConfig, notify: NotifyManager):
        self.exchange_manager = exchange_manager
        self.config = config
        self.notify = notify

    async def check_balance(self, symbol: str, amount: float,
                           buy_exchange: str, sell_exchange: str) -> bool:
        """
        检查余额是否足够执行套利

        套利逻辑说明：
        - 在 buy_exchange 用 USDT 买入 BTC（需要足够 USDT）
        - 在 sell_exchange 卖出 BTC（需要足够 BTC）
        - 这是双向对冲套利，两个交易所独立操作

        symbol: 如 BTC/USDT
        amount: 计划交易数量
        """
        # 解析交易对
        base, quote = symbol.split('/')

        try:
            # 从 WebSocket 缓存获取余额（零延迟）
            buy_balance = self.exchange_manager.get_balance(buy_exchange)
            sell_balance = self.exchange_manager.get_balance(sell_exchange)

            # 如果缓存无数据，回退到 REST
            if buy_balance is None:
                buy_balance = await self.exchange_manager.fetch_balance(buy_exchange)
            if sell_balance is None:
                sell_balance = await self.exchange_manager.fetch_balance(sell_exchange)

            # 获取各交易所余额
            quote_balance_buy = buy_balance.get(quote, 0)  # buy_exchange 的 USDT
            base_balance_sell = sell_balance.get(base, 0)  # sell_exchange 的 BTC

            # 获取买入价格估算（从 WebSocket 缓存读取）
            buy_price_info = self.exchange_manager.get_best_prices(buy_exchange, symbol)

            if not buy_price_info[2]:  # ask_price
                self.notify.warning(f"无法获取 {buy_exchange} {symbol} 价格")
                return False

            ask_price = buy_price_info[2]

            # 检查 sell_exchange 的 BTC 是否足够
            # 需要在 sell_exchange 卖出 BTC，所以需要 BTC 余额
            if base_balance_sell < amount:
                self.notify.warning(
                    f"{sell_exchange} {base} 余额不足: "
                    f"{base_balance_sell:.6f} < {amount:.6f}"
                )
                return False

            # 检查 buy_exchange 的 USDT 是否足够
            # 需要在 buy_exchange 用 USDT 买入 BTC
            required_quote = ask_price * amount * 1.01  # 加1%余量应对滑点
            if quote_balance_buy < required_quote:
                self.notify.warning(
                    f"{buy_exchange} {quote} 余额不足: "
                    f"{quote_balance_buy:.2f} < {required_quote:.2f}"
                )
                return False

            self.notify.debug(
                f"余额检查通过 | {buy_exchange} {quote}: {quote_balance_buy:.2f} | "
                f"{sell_exchange} {base}: {base_balance_sell:.6f}"
            )
            return True

        except Exception as e:
            self.notify.error(f"检查余额失败: {e}")
            return False
