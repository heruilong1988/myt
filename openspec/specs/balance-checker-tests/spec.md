## ADDED Requirements

### Requirement: Check balance before trade
The BalanceChecker SHALL verify sufficient balance exists before executing arbitrage.

#### Scenario: Sufficient balance
- **WHEN** check_balance is called with valid symbol and amount
- **AND** buy_exchange has sufficient USDT balance
- **AND** sell_exchange has sufficient base currency balance
- **THEN** result SHALL be True

#### Scenario: Insufficient USDT balance
- **WHEN** check_balance is called
- **AND** buy_exchange USDT balance < required amount * buy_price * 1.01
- **THEN** result SHALL be False
- **AND** warning message SHALL contain "余额不足"

#### Scenario: Insufficient base currency balance
- **WHEN** check_balance is called
- **AND** sell_exchange base currency balance < amount
- **THEN** result SHALL be False
- **AND** warning message SHALL contain "余额不足"

### Requirement: Parse trading pair
The BalanceChecker SHALL correctly parse trading pair symbols.

#### Scenario: Parse BTC/USDT
- **WHEN** check_balance is called with symbol "BTC/USDT"
- **THEN** base SHALL be "BTC"
- **AND** quote SHALL be "USDT"

#### Scenario: Parse ETH/USDT
- **WHEN** check_balance is called with symbol "ETH/USDT"
- **THEN** base SHALL be "ETH"
- **AND** quote SHALL be "USDT"

### Requirement: Handle missing balance data
The BalanceChecker SHALL handle missing balance data gracefully.

#### Scenario: WebSocket cache unavailable
- **WHEN** get_balance returns None
- **THEN** system SHALL fallback to REST API fetch_balance

#### Scenario: REST API fails
- **WHEN** fetch_balance raises exception
- **THEN** result SHALL be False
- **AND** error message SHALL be logged

### Requirement: Handle missing price data
The BalanceChecker SHALL handle missing price data gracefully.

#### Scenario: No price data available
- **WHEN** get_best_prices returns (None, None, None, None)
- **THEN** result SHALL be False
- **AND** warning message SHALL contain "无法获取价格"

### Requirement: Calculate required balance with slippage buffer
The BalanceChecker SHALL include slippage buffer in balance calculation.

#### Scenario: Calculate required USDT with buffer
- **WHEN** calculating required quote balance
- **THEN** required amount SHALL be ask_price * amount * 1.01
- **AND** 1% buffer SHALL be added for slippage protection