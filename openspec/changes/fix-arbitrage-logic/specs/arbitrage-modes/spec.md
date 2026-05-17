## ADDED Requirements

### Requirement: Support dual-sided arbitrage mode
The system SHALL support dual-sided arbitrage mode where both exchanges must have initial funds.

#### Scenario: Dual-sided mode balance check
- **WHEN** arbitrage_mode is "dual_sided"
- **AND** buy_exchange has sufficient USDT balance
- **AND** sell_exchange has sufficient BTC balance
- **THEN** balance check SHALL pass

#### Scenario: Dual-sided mode insufficient BTC on sell side
- **WHEN** arbitrage_mode is "dual_sided"
- **AND** sell_exchange has insufficient BTC balance
- **THEN** balance check SHALL fail
- **AND** warning message SHALL be logged

#### Scenario: Dual-sided mode insufficient USDT on buy side
- **WHEN** arbitrage_mode is "dual_sided"
- **AND** buy_exchange has insufficient USDT balance
- **THEN** balance check SHALL fail
- **AND** warning message SHALL be logged

### Requirement: Configure arbitrage mode
The system SHALL allow configuration of arbitrage mode in config.yaml.

#### Scenario: Default arbitrage mode
- **WHEN** arbitrage_mode is not specified in config
- **THEN** system SHALL default to "dual_sided" mode

#### Scenario: Explicit dual-sided mode
- **WHEN** config contains arbitrage_mode: "dual_sided"
- **THEN** system SHALL use dual-sided balance checking logic

### Requirement: Track fund flow direction
The system SHALL track and log fund flow after each arbitrage trade.

#### Scenario: Log fund flow after trade
- **WHEN** an arbitrage trade completes
- **THEN** system SHALL log:
  - buy_exchange: USDT decreased, BTC increased
  - sell_exchange: BTC decreased, USDT increased

#### Scenario: Warn on fund imbalance
- **WHEN** one exchange runs low on required currency
- **THEN** system SHALL warn about need for fund rebalancing
