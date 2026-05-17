## ADDED Requirements

### Requirement: Implement async lock for thread safety
The RiskManager SHALL use asyncio.Lock to prevent race conditions.

#### Scenario: Concurrent record_trade calls
- **WHEN** multiple coroutines call record_trade simultaneously
- **THEN** lock SHALL ensure only one updates statistics at a time
- **AND** daily_pnl and daily_trades SHALL be updated atomically

#### Scenario: Lock initialization
- **WHEN** RiskManager is initialized
- **THEN** self._lock SHALL be an asyncio.Lock instance
- **AND** lock SHALL be used in record_trade method

### Requirement: Remove duplicate daily loss check
The check_before_trade method SHALL NOT check the same condition twice.

#### Scenario: Single daily loss check
- **WHEN** check_before_trade is called
- **THEN** daily loss check SHALL occur only once
- **AND** no redundant checks SHALL exist

### Requirement: Handle new day reset safely
The _check_new_day method SHALL be thread-safe.

#### Scenario: New day reset with lock
- **WHEN** _check_new_day detects a new day
- **THEN** reset operation SHALL be protected by lock
- **AND** statistics SHALL be reset atomically

### Requirement: Balance check matches arbitrage mode
The BalanceChecker SHALL check balances based on configured arbitrage mode.

#### Scenario: Dual-sided mode balance check
- **WHEN** arbitrage_mode is "dual_sided"
- **THEN** check SHALL verify:
  - buy_exchange has sufficient USDT
  - sell_exchange has sufficient BTC (base currency)

#### Scenario: Balance check returns detailed result
- **WHEN** balance check fails
- **THEN** result SHALL include which exchange and currency is insufficient
- **AND** warning message SHALL include specific amounts
