## ADDED Requirements

### Requirement: Provide sample configuration
The test fixtures SHALL provide valid sample configuration objects for testing.

#### Scenario: Sample config fixture
- **WHEN** sample_config fixture is used
- **THEN** Config object SHALL have valid exchanges dict
- **AND** Config.symbols SHALL contain at least one trading pair
- **AND** Config.arbitrage SHALL have valid ArbitrageConfig
- **AND** Config.risk SHALL have valid RiskConfig

#### Scenario: Sample arbitrage config fixture
- **WHEN** sample_arbitrage_config fixture is used
- **THEN** ArbitrageConfig SHALL have min_profit_rate field (NOT min_spread)
- **AND** ArbitrageConfig SHALL have valid fee_rate
- **AND** ArbitrageConfig SHALL have valid slippage

#### Scenario: Sample risk config fixture
- **WHEN** sample_risk_config fixture is used
- **THEN** RiskConfig SHALL have valid max_daily_loss
- **AND** RiskConfig SHALL have valid max_trades_per_day

### Requirement: Provide mock exchange manager
The test fixtures SHALL provide mock ExchangeManager for testing.

#### Scenario: Mock exchange manager fixture
- **WHEN** mock_exchange_manager fixture is used
- **THEN** get_exchange_names SHALL return list of exchange names
- **AND** get_best_prices SHALL return mock price data
- **AND** get_balance SHALL return mock balance data

### Requirement: Provide mock notify manager
The test fixtures SHALL provide mock NotifyManager for testing.

#### Scenario: Mock notify fixture
- **WHEN** mock_notify fixture is used
- **THEN** info, warning, error, debug methods SHALL be callable
- **AND** messages list SHALL capture all logged messages

### Requirement: Provide mock database manager
The test fixtures SHALL provide mock DatabaseManager for testing.

#### Scenario: Mock db_manager fixture
- **WHEN** mock_db_manager fixture is used
- **THEN** save_trade_record SHALL be async callable
- **AND** save_order_record SHALL be async callable
- **AND** get_daily_summary SHALL return mock summary data

### Requirement: Provide sample arbitrage opportunity
The test fixtures SHALL provide sample ArbitrageOpportunity for testing.

#### Scenario: Sample opportunity fixture
- **WHEN** sample_opportunity fixture is used
- **THEN** ArbitrageOpportunity SHALL have valid symbol
- **AND** buy_exchange and sell_exchange SHALL be different
- **AND** spread SHALL be positive
- **AND** net_profit SHALL be positive