## MODIFIED Requirements

### Requirement: ArbitrageConfig field names
The ArbitrageConfig dataclass SHALL use the following field names matching source code.

#### Scenario: Field name validation
- **WHEN** ArbitrageConfig is tested
- **THEN** field names SHALL be:
  - min_profit_rate (NOT min_spread)
  - trade_amount
  - check_interval
  - fee_rate
  - slippage
  - stop_loss_percent
  - take_profit_percent
  - enable_take_profit

#### Scenario: Test fixture field names
- **WHEN** sample_arbitrage_config fixture is created
- **THEN** fixture SHALL use min_profit_rate field name
- **AND** fixture SHALL NOT use min_spread field name

## ADDED Requirements

### Requirement: Validate config file loading
The config module SHALL correctly load all configuration sections.

#### Scenario: Load arbitrage config from YAML
- **WHEN** config.yaml contains arbitrage section
- **THEN** loaded ArbitrageConfig SHALL use min_profit_rate field
- **AND** YAML key SHALL be min_profit_rate

#### Scenario: Load with missing optional fields
- **WHEN** config.yaml missing optional arbitrage fields
- **THEN** default values SHALL be used
- **AND** no error SHALL occur