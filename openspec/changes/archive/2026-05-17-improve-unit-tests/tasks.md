## 1. Fix Existing Tests

- [x] 1.1 Update `test/conftest.py` - change `min_spread` to `min_profit_rate` in all fixtures
- [x] 1.2 Fix `test/test_config.py` - update ArbitrageConfig tests to use correct field names
- [x] 1.3 Fix `test/test_arbitrage.py` - update tests to use `min_profit_rate` and `profit_rate`
- [x] 1.4 Run all tests and verify they pass

## 2. Add Executor Tests

- [x] 2.1 Create `test/test_executor.py` file structure
- [x] 2.2 Add `TestTradeResult` - test TradeResult dataclass creation and defaults
- [x] 2.3 Add `TestPendingOrder` - test PendingOrder dataclass creation
- [x] 2.4 Add `TestOrderExecutorInit` - test executor initialization
- [x] 2.5 Add `TestExecuteArbitrage` - test successful arbitrage execution scenario
- [x] 2.6 Add `TestExecuteArbitrageRiskCheckFailed` - test risk check failure scenario
- [x] 2.7 Add `TestExecuteArbitrageBuyFails` - test buy order failure scenario
- [x] 2.8 Add `TestExecuteArbitrageSellFails` - test sell order failure with position cleanup
- [x] 2.9 Add `TestExecuteWithRetry` - test retry mechanism scenarios
- [x] 2.10 Add `TestOrderMonitor` - test pending order monitoring scenarios
- [x] 2.11 Add `TestSaveToDatabase` - test database saving scenarios
- [x] 2.12 Add `TestExtractOrderData` - test order data extraction helper

## 3. Add Notify Tests

- [x] 3.1 Create `test/test_notify.py` file structure
- [x] 3.2 Add `TestNotifyManagerInit` - test initialization and logger setup
- [x] 3.3 Add `TestLogLevels` - test debug, info, warning, error methods
- [x] 3.4 Add `TestTradeResultFormatting` - test successful and failed trade result formatting
- [x] 3.5 Add `TestOpportunityFormatting` - test opportunity_found formatting
- [x] 3.6 Add `TestPriceUpdateFormatting` - test price_update formatting
- [x] 3.7 Add `TestDailySummaryFormatting` - test daily_summary formatting
- [x] 3.8 Add `TestLogFileCreation` - test log file and directory creation

## 4. Add BalanceChecker Tests

- [x] 4.1 Add `TestBalanceChecker` class in `test/test_risk.py`
- [x] 4.2 Add `TestCheckBalanceSufficient` - test sufficient balance scenario
- [x] 4.3 Add `TestCheckBalanceInsufficientUSDT` - test insufficient USDT balance
- [x] 4.4 Add `TestCheckBalanceInsufficientBase` - test insufficient base currency balance
- [x] 4.5 Add `TestParseTradingPair` - test symbol parsing for BTC/USDT, ETH/USDT
- [x] 4.6 Add `TestHandleMissingBalanceData` - test fallback to REST API
- [x] 4.7 Add `TestHandleMissingPriceData` - test missing price data handling
- [x] 4.8 Add `TestCalculateRequiredWithBuffer` - test slippage buffer calculation

## 5. Improve Test Fixtures

- [x] 5.1 Add `mock_exchange_manager` fixture in conftest.py
- [x] 5.2 Add `mock_notify` fixture with message capture
- [x] 5.3 Add `mock_db_manager` fixture
- [x] 5.4 Add `sample_opportunity` fixture
- [x] 5.5 Add `sample_trade_result` fixture
- [x] 5.6 Add helper functions for creating mock order responses

## 6. Add Coverage Configuration

- [x] 6.1 Add pytest-cov to requirements.txt
- [x] 6.2 Create pytest.ini with coverage configuration
- [x] 6.3 Run coverage report and verify minimum 80% coverage
- [x] 6.4 Document coverage exclusions for hard-to-test code paths

## 7. Final Verification

- [x] 7.1 Run full test suite: `pytest test/ -v`
- [x] 7.2 Run coverage report: `pytest test/ --cov=src --cov-report=html`
- [x] 7.3 Verify all tests pass
- [x] 7.4 Verify coverage meets 80% minimum target