## MODIFIED Requirements

### Requirement: ArbitrageConfig uses min_profit_rate
The ArbitrageConfig SHALL use min_profit_rate field name for minimum profit rate threshold.

#### Scenario: Default min_profit_rate value
- **WHEN** ArbitrageConfig is created without arguments
- **THEN** min_profit_rate SHALL default to 0.003 (0.3%)

#### Scenario: Custom min_profit_rate value
- **WHEN** ArbitrageConfig is created with min_profit_rate=0.005
- **THEN** min_profit_rate SHALL be 0.005

#### Scenario: Test fixture uses correct field name
- **WHEN** sample_arbitrage_config fixture is used
- **THEN** fixture SHALL use min_profit_rate (NOT min_spread)

## ADDED Requirements

### Requirement: Calculate opportunity with profit_rate
The ArbitrageEngine SHALL calculate and compare profit_rate (net profit / buy cost).

#### Scenario: Opportunity with sufficient profit_rate
- **WHEN** calculated profit_rate >= min_profit_rate
- **THEN** opportunity SHALL be included in results

#### Scenario: Opportunity with insufficient profit_rate
- **WHEN** calculated profit_rate < min_profit_rate
- **THEN** opportunity SHALL NOT be included in results

### Requirement: Handle zero buy cost
The ArbitrageEngine SHALL handle division by zero when calculating profit_rate.

#### Scenario: Zero buy cost protection
- **WHEN** buy_cost is zero
- **THEN** profit_rate SHALL be set to 0
- **AND** no division by zero error SHALL occur
