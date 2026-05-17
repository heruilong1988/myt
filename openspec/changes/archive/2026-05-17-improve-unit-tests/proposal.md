## Why

当前项目缺少完善的单元测试体系，现有测试存在与源代码不同步的问题，核心模块（executor、notify）完全没有测试覆盖。这导致代码重构和功能修改时缺乏安全网，无法保证程序正常运行。

## What Changes

- **修复现有测试**: 更新 `test/conftest.py` 和相关测试文件，使测试与当前源代码字段名匹配
- **补充缺失测试**: 为 `executor.py`、`notify.py`、`BalanceChecker` 类添加完整的单元测试
- **提升测试质量**: 增加边界条件测试、异常路径测试、集成测试场景
- **测试覆盖率报告**: 配置 pytest-cov 生成覆盖率报告

## Capabilities

### New Capabilities

- `executor-tests`: 订单执行器测试 - 覆盖套利执行、订单管理、止盈止损、重试机制
- `notify-tests`: 通知模块测试 - 覆盖日志记录、交易结果通知、价格更新通知
- `balance-checker-tests`: 余额检查器测试 - 覆盖余额验证、币种解析、异常处理
- `test-fixtures`: 测试工具和 fixtures - 共享 mock 对象、测试数据工厂

### Modified Capabilities

- `arbitrage-tests`: 更新测试以匹配 `min_profit_rate` 字段名变更
- `config-tests`: 更新测试以匹配 `ArbitrageConfig` 字段变更

## Impact

- **受影响文件**:
  - `test/conftest.py` - 更新 fixtures
  - `test/test_arbitrage.py` - 修复字段名
  - `test/test_config.py` - 修复字段名
  - `test/test_executor.py` - 新增
  - `test/test_notify.py` - 新增
  - `test/test_risk.py` - 补充 BalanceChecker 测试
- **依赖**: pytest, pytest-asyncio, pytest-cov
- **CI/CD**: 可集成到持续集成流程
