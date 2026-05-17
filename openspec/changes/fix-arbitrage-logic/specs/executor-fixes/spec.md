## ADDED Requirements

### Requirement: Prevent overselling with take profit orders
The system SHALL NOT create take profit orders that would result in selling more than the held position.

#### Scenario: Limit order only mode
- **WHEN** enable_take_profit is False
- **THEN** system SHALL create only limit sell order
- **AND** total sell amount SHALL equal buy_filled amount

#### Scenario: Take profit mode cancels limit order
- **WHEN** enable_take_profit is True
- **AND** limit sell order was created
- **THEN** system SHALL cancel limit sell order before creating take profit orders
- **AND** total sell amount SHALL equal buy_filled amount

#### Scenario: OCO order replaces limit order
- **WHEN** enable_take_profit is True
- **AND** exchange supports OCO orders
- **THEN** system SHALL cancel limit sell order
- **AND** create one OCO order with total amount equal to buy_filled

### Requirement: Update risk stats with actual profit
The system SHALL update risk statistics with actual profit only after order is filled.

#### Scenario: Pending order tracks expected profit
- **WHEN** limit sell order is created
- **THEN** pending order SHALL store expected profit for reference
- **AND** risk_manager.daily_pnl SHALL NOT be updated yet

#### Scenario: Order filled updates actual profit
- **WHEN** pending order is detected as filled
- **THEN** system SHALL calculate actual profit based on fill price
- **AND** risk_manager.record_trade SHALL be called with actual profit

#### Scenario: Order cancelled records zero profit
- **WHEN** pending order is detected as cancelled
- **THEN** risk_manager.record_trade SHALL be called with profit = 0
- **AND** warning SHALL be logged

### Requirement: Handle partial fill in close position
The system SHALL handle partial fills correctly when closing position.

#### Scenario: Partially filled buy order
- **WHEN** buy order fails after partial fill
- **AND** filled amount > 0
- **THEN** system SHALL sell only the filled amount to close position

#### Scenario: Unfilled buy order
- **WHEN** buy order fails with filled = 0
- **THEN** system SHALL NOT attempt to sell
- **AND** no close position order SHALL be created

### Requirement: Validate filled amount before close
The system SHALL validate filled amount before attempting to close position.

#### Scenario: Check filled amount
- **WHEN** _handle_failed_order is called
- **THEN** system SHALL check if order.get('filled', 0) > 0
- **AND** only create close order if filled > 0
