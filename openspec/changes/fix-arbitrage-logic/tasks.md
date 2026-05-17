## 1. Fix Executor Logic

- [x] 1.1 Fix take profit/stop loss overselling - cancel limit order before creating TP/SL orders
- [x] 1.2 Fix risk stats update - move record_trade to order fill callback
- [x] 1.3 Fix _handle_failed_order - check filled > 0 before close position
- [x] 1.4 Add pending order expected profit tracking (for reference only)
- [x] 1.5 Update _monitor_pending_orders to call record_trade with actual profit
- [x] 1.6 Handle cancelled order - record zero profit

## 2. Fix Risk Manager Logic

- [x] 2.1 Implement asyncio.Lock in RiskManager.__init__
- [x] 2.2 Add lock protection to record_trade method
- [x] 2.3 Add lock protection to _check_new_day method
- [x] 2.4 Remove duplicate daily loss check in check_before_trade
- [x] 2.5 Update BalanceChecker for dual-sided mode (verify both sides have funds)

## 3. Add Arbitrage Mode Configuration

- [x] 3.1 Add ArbitrageMode enum or constants in config.py
- [x] 3.2 Add arbitrage_mode field to ArbitrageConfig
- [x] 3.3 Update config.yaml loading to handle arbitrage_mode
- [x] 3.4 Add default value "dual_sided" for arbitrage_mode
- [x] 3.5 Update CLAUDE.md documentation with arbitrage mode explanation

## 4. Update Tests

- [x] 4.1 Update test_executor.py - add test for TP/SL overselling fix
- [x] 4.2 Update test_executor.py - add test for actual profit update
- [x] 4.3 Update test_executor.py - add test for partial fill close
- [x] 4.4 Update test_risk.py - add test for asyncio.Lock
- [x] 4.5 Update test_risk.py - add test for dual-sided balance check
- [x] 4.6 Add test for cancelled order handling

## 5. Final Verification

- [x] 5.1 Run all tests: `pytest test/ -v`
- [x] 5.2 Run coverage report
- [x] 5.3 Manual review of fixed code paths
- [x] 5.4 Update documentation with fixed behavior