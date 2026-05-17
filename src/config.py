"""
配置加载模块
"""
import os
import yaml
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Literal


# 套利模式类型
ArbitrageMode = Literal["dual_sided"]  # 目前只支持双边资金模式


@dataclass
class ProxyConfig:
    """代理配置"""
    enabled: bool = False
    http_proxy: str = ""   # HTTP代理地址，如 http://127.0.0.1:7890
    ws_proxy: str = ""     # WebSocket代理地址，如 http://127.0.0.1:7890


@dataclass
class ExchangeConfig:
    """交易所配置"""
    api_key: str = ""
    secret: str = ""
    password: Optional[str] = None
    sandbox: bool = False


@dataclass
class ArbitrageConfig:
    """套利参数配置"""
    min_profit_rate: float = 0.003    # 最小收益率阈值 (0.3%)，净利润/买入成本
    trade_amount: float = 100        # 每次交易金额上限 (USDT)
    check_interval: int = 1
    fee_rate: float = 0.001          # 手续费率 (0.1%)
    slippage: float = 0.0005         # 预估滑点 (0.05%)
    stop_loss_percent: float = 0.005    # 止损百分比，默认 0.5%
    take_profit_percent: float = 0.01   # 止盈百分比，默认 1%（相对买入价）
    enable_take_profit: bool = True      # 是否启用止盈止损
    arbitrage_mode: ArbitrageMode = "dual_sided"  # 套利模式，默认双边资金


@dataclass
class RiskConfig:
    """风控配置"""
    max_daily_loss: float = 100
    max_trades_per_day: int = 50
    min_balance: float = 100
    emergency_stop: bool = True


@dataclass
class NotifyConfig:
    """通知配置"""
    enable_log: bool = True
    log_level: str = "INFO"


@dataclass
class DatabaseConfig:
    """数据库配置"""
    host: str = "localhost"
    port: int = 3306
    user: str = "root"
    password: str = ""
    database: str = "arbitrage"


@dataclass
class Config:
    """主配置"""
    exchanges: Dict[str, ExchangeConfig] = field(default_factory=dict)
    symbols: List[str] = field(default_factory=list)
    arbitrage: ArbitrageConfig = field(default_factory=ArbitrageConfig)
    risk: RiskConfig = field(default_factory=RiskConfig)
    notify: NotifyConfig = field(default_factory=NotifyConfig)
    database: DatabaseConfig = field(default_factory=DatabaseConfig)
    proxy: ProxyConfig = field(default_factory=ProxyConfig)


def _resolve_file_path(file_path: str, config_dir: str = None) -> str:
    """解析文件路径，处理相对路径"""
    if not file_path:
        return file_path
    if not os.path.isabs(file_path) and config_dir:
        return os.path.join(config_dir, file_path)
    return file_path


def _read_properties_file(file_path: str, config_dir: str = None) -> Dict[str, str]:
    """
    从 properties 文件读取配置
    支持格式: key=value 或 key:value
    忽略 # 注释行和空行

    参数:
        file_path: 文件路径（相对或绝对路径）
        config_dir: 配置文件所在目录，用于解析相对路径

    返回:
        {key: value} 字典
    """
    file_path = _resolve_file_path(file_path, config_dir)

    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Properties 文件不存在: {file_path}")

    result = {}
    with open(file_path, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            # 忽略空行和注释
            if not line or line.startswith('#'):
                continue
            # 支持 key=value 和 key:value 两种格式
            if '=' in line:
                key, value = line.split('=', 1)
            elif ':' in line:
                key, value = line.split(':', 1)
            else:
                continue
            result[key.strip()] = value.strip()

    return result


def load_config(config_path: str = "config.yaml") -> Config:
    """加载配置文件"""
    if not os.path.exists(config_path):
        raise FileNotFoundError(f"配置文件不存在: {config_path}")

    # 获取配置文件所在目录，用于解析相对路径
    config_dir = os.path.dirname(os.path.abspath(config_path))

    with open(config_path, 'r', encoding='utf-8') as f:
        data = yaml.safe_load(f)

    config = Config()

    # 加载交易所配置
    for name, exc_data in data.get('exchanges', {}).items():
        api_file = exc_data.get('api_file')
        if not api_file:
            raise ValueError(f"交易所 {name} 缺少 api_file 配置")

        props = _read_properties_file(api_file, config_dir)
        api_key = props.get('api_key', '')
        secret = props.get('secret_key', props.get('secret', ''))
        password = props.get('password')

        config.exchanges[name] = ExchangeConfig(
            api_key=api_key,
            secret=secret,
            password=password,
            sandbox=exc_data.get('sandbox', False)
        )

    # 加载交易对
    config.symbols = data.get('symbols', [])

    # 加载套利参数
    arb_data = data.get('arbitrage', {})
    config.arbitrage = ArbitrageConfig(
        min_profit_rate=arb_data.get('min_profit_rate', 0.003),
        trade_amount=arb_data.get('trade_amount', 100),
        check_interval=arb_data.get('check_interval', 1),
        fee_rate=arb_data.get('fee_rate', 0.001),
        slippage=arb_data.get('slippage', 0.0005),
        stop_loss_percent=arb_data.get('stop_loss_percent', 0.005),
        take_profit_percent=arb_data.get('take_profit_percent', 0.01),
        enable_take_profit=arb_data.get('enable_take_profit', True),
        arbitrage_mode=arb_data.get('arbitrage_mode', 'dual_sided')
    )

    # 加载风控参数
    risk_data = data.get('risk', {})
    config.risk = RiskConfig(
        max_daily_loss=risk_data.get('max_daily_loss', 100),
        max_trades_per_day=risk_data.get('max_trades_per_day', 50),
        min_balance=risk_data.get('min_balance', 100),
        emergency_stop=risk_data.get('emergency_stop', True)
    )

    # 加载通知配置
    notify_data = data.get('notify', {})
    config.notify = NotifyConfig(
        enable_log=notify_data.get('enable_log', True),
        log_level=notify_data.get('log_level', 'INFO')
    )

    # 加载数据库配置
    db_data = data.get('database', {})
    db_password = ""

    config_file = db_data.get('config_file')
    if config_file:
        props = _read_properties_file(config_file, config_dir)
        db_password = props.get('password', '')

    config.database = DatabaseConfig(
        host=db_data.get('host', 'localhost'),
        port=db_data.get('port', 3306),
        user=db_data.get('user', 'root'),
        password=db_password,
        database=db_data.get('database', 'arbitrage')
    )

    # 加载代理配置
    proxy_data = data.get('proxy', {})
    config.proxy = ProxyConfig(
        enabled=proxy_data.get('enabled', False),
        http_proxy=proxy_data.get('http_proxy', ''),
        ws_proxy=proxy_data.get('ws_proxy', '')
    )

    return config


def validate_config(config: Config) -> bool:
    """验证配置有效性"""
    if not config.exchanges:
        raise ValueError("至少需要配置一个交易所")

    if len(config.exchanges) < 2:
        raise ValueError("搬砖套利至少需要配置两个交易所")

    if not config.symbols:
        raise ValueError("至少需要配置一个交易对")

    for name, exc in config.exchanges.items():
        if not exc.api_key or not exc.secret:
            raise ValueError(f"交易所 {name} 缺少 API 密钥配置")

    return True
