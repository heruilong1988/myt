"""
配置模块测试
"""
import pytest
import tempfile
import os
from src.config import (
    load_config, validate_config, _read_properties_file,
    Config, ExchangeConfig, ArbitrageConfig,
    RiskConfig, ProxyConfig
)


class TestProxyConfig:
    """代理配置测试"""

    def test_proxy_config_defaults(self):
        """测试默认代理配置"""
        proxy = ProxyConfig()
        assert proxy.enabled is False
        assert proxy.http_proxy == ""
        assert proxy.ws_proxy == ""

    def test_proxy_config_with_values(self):
        """测试带值的代理配置"""
        proxy = ProxyConfig(
            enabled=True,
            http_proxy="http://127.0.0.1:7890",
            ws_proxy="http://127.0.0.1:7890"
        )
        assert proxy.enabled is True
        assert proxy.http_proxy == "http://127.0.0.1:7890"
        assert proxy.ws_proxy == "http://127.0.0.1:7890"


class TestExchangeConfig:
    """交易所配置测试"""

    def test_exchange_config_defaults(self):
        """测试默认交易所配置"""
        exc = ExchangeConfig()
        assert exc.api_key == ""
        assert exc.secret == ""
        assert exc.password is None
        assert exc.sandbox is False

    def test_exchange_config_with_values(self):
        """测试带值的交易所配置"""
        exc = ExchangeConfig(
            api_key="test_key",
            secret="test_secret",
            password="test_password",
            sandbox=True
        )
        assert exc.api_key == "test_key"
        assert exc.secret == "test_secret"
        assert exc.password == "test_password"
        assert exc.sandbox is True


class TestArbitrageConfig:
    """套利配置测试"""

    def test_arbitrage_config_defaults(self):
        """测试默认套利配置"""
        arb = ArbitrageConfig()
        assert arb.min_profit_rate == 0.003
        assert arb.trade_amount == 100
        assert arb.fee_rate == 0.001
        assert arb.slippage == 0.0005
        assert arb.stop_loss_percent == 0.005

    def test_arbitrage_config_custom_values(self):
        """测试自定义套利配置"""
        arb = ArbitrageConfig(
            min_profit_rate=0.005,
            trade_amount=200,  # 200 USDT
            fee_rate=0.002
        )
        assert arb.min_profit_rate == 0.005
        assert arb.trade_amount == 200
        assert arb.fee_rate == 0.002


class TestReadPropertiesFile:
    """Properties 文件读取测试"""

    def test_read_properties_file(self):
        """测试读取 properties 文件"""
        content = """# comment line
api_key=test_key
secret_key=test_secret
password=test_password
"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.properties', delete=False, encoding='utf-8') as f:
            f.write(content)
            f.flush()
            temp_path = f.name

        try:
            props = _read_properties_file(temp_path)
            assert props['api_key'] == 'test_key'
            assert props['secret_key'] == 'test_secret'
            assert props['password'] == 'test_password'
        finally:
            os.unlink(temp_path)

    def test_read_properties_with_colon(self):
        """测试冒号分隔格式"""
        content = "api_key:test_key\nsecret_key:test_secret"
        with tempfile.NamedTemporaryFile(mode='w', suffix='.properties', delete=False, encoding='utf-8') as f:
            f.write(content)
            f.flush()
            temp_path = f.name

        try:
            props = _read_properties_file(temp_path)
            assert props['api_key'] == 'test_key'
            assert props['secret_key'] == 'test_secret'
        finally:
            os.unlink(temp_path)

    def test_read_properties_file_not_found(self):
        """测试文件不存在"""
        with pytest.raises(FileNotFoundError):
            _read_properties_file("nonexistent.properties")


class TestLoadConfig:
    """配置加载测试"""

    def test_load_config_file_not_found(self):
        """测试配置文件不存在"""
        with pytest.raises(FileNotFoundError):
            load_config("nonexistent_config.yaml")

    def test_load_valid_config(self):
        """测试加载有效配置文件"""
        # 创建临时目录
        with tempfile.TemporaryDirectory() as temp_dir:
            # 创建 properties 文件
            binance_props = os.path.join(temp_dir, 'binance.properties')
            with open(binance_props, 'w') as f:
                f.write("api_key=binance_key\nsecret_key=binance_secret\n")

            okx_props = os.path.join(temp_dir, 'okx.properties')
            with open(okx_props, 'w') as f:
                f.write("api_key=okx_key\nsecret_key=okx_secret\npassword=okx_password\n")

            db_props = os.path.join(temp_dir, 'database.properties')
            with open(db_props, 'w') as f:
                f.write("password=db_pass\n")

            # 使用正斜杠路径避免 YAML 转义问题
            binance_props_yaml = binance_props.replace('\\', '/')
            okx_props_yaml = okx_props.replace('\\', '/')
            db_props_yaml = db_props.replace('\\', '/')

            # 创建配置文件
            config_content = f"""
exchanges:
  binance:
    api_file: "{binance_props_yaml}"
  okx:
    api_file: "{okx_props_yaml}"

database:
  config_file: "{db_props_yaml}"

symbols:
  - BTC/USDT
  - ETH/USDT

arbitrage:
  min_profit_rate: 0.005
  trade_amount: 200

risk:
  max_daily_loss: 200
  max_trades_per_day: 100

proxy:
  enabled: true
  http_proxy: "http://127.0.0.1:7890"
  ws_proxy: "http://127.0.0.1:7890"
"""
            config_path = os.path.join(temp_dir, 'config.yaml')
            with open(config_path, 'w') as f:
                f.write(config_content)

            config = load_config(config_path)

            assert 'binance' in config.exchanges
            assert 'okx' in config.exchanges
            assert config.exchanges['binance'].api_key == "binance_key"
            assert config.exchanges['okx'].password == "okx_password"
            assert config.database.password == "db_pass"

            assert 'BTC/USDT' in config.symbols
            assert 'ETH/USDT' in config.symbols

            assert config.arbitrage.min_profit_rate == 0.005
            assert config.arbitrage.trade_amount == 200

            assert config.risk.max_daily_loss == 200
            assert config.risk.max_trades_per_day == 100

            assert config.proxy.enabled is True
            assert config.proxy.http_proxy == "http://127.0.0.1:7890"

    def test_load_config_missing_api_file(self):
        """测试缺少 api_file 配置"""
        with tempfile.TemporaryDirectory() as temp_dir:
            config_content = """
exchanges:
  binance:
    sandbox: true
"""
            config_path = os.path.join(temp_dir, 'config.yaml')
            with open(config_path, 'w') as f:
                f.write(config_content)

            with pytest.raises(ValueError, match="缺少 api_file 配置"):
                load_config(config_path)


class TestValidateConfig:
    """配置验证测试"""

    def test_validate_no_exchanges(self, sample_config):
        """测试没有交易所配置"""
        sample_config.exchanges = {}
        with pytest.raises(ValueError, match="至少需要配置一个交易所"):
            validate_config(sample_config)

    def test_validate_single_exchange(self, sample_config):
        """测试只有一个交易所"""
        sample_config.exchanges = {'binance': sample_config.exchanges['binance']}
        with pytest.raises(ValueError, match="至少需要配置两个交易所"):
            validate_config(sample_config)

    def test_validate_no_symbols(self, sample_config):
        """测试没有交易对"""
        sample_config.symbols = []
        with pytest.raises(ValueError, match="至少需要配置一个交易对"):
            validate_config(sample_config)

    def test_validate_missing_api_key(self, sample_config):
        """测试缺少 API 密钥"""
        sample_config.exchanges['binance'].api_key = ""
        with pytest.raises(ValueError, match="缺少 API 密钥配置"):
            validate_config(sample_config)

    def test_validate_valid_config(self, sample_config):
        """测试有效配置"""
        assert validate_config(sample_config) is True
