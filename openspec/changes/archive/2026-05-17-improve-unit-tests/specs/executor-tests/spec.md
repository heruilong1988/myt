## ADDED Requirements

### Requirement: Execute arbitrage trade
The OrderExecutor SHALL execute arbitrage trades by placing buy and sell orders on different exchanges.

#### Scenario: Successful arbitrage execution
- **WHEN** a valid arbitrage opportunity is provided
- **AND** risk check passes
- **AND** buy order succeeds
- **AND** sell order succeeds
- **THEN** TradeResult.success SHALL be True
- **AND** TradeResult.buy_order SHALL contain buy order details
- **AND** TradeResult.sell_order SHALL contain sell order details

#### Scenario: Risk check fails
- **WHEN** a valid arbitrage opportunity is provided
- **AND** risk check fails (daily loss limit reached)
- **THEN** TradeResult.success SHALL be False
- **AND** TradeResult.error SHALL contain "风控检查未通过"

#### Scenario: Buy order fails
- **WHEN** a valid arbitrage opportunity is provided
- **AND** risk check passes
- **AND** buy order fails
- **THEN** TradeResult.success SHALL be False
- **AND** TradeResult.error SHALL contain "买入订单失败"

#### Scenario: Sell order fails with position cleanup
- **WHEN** buy order succeeds
- **AND** sell order fails
- **THEN** system SHALL attempt to close the position with market sell order

### Requirement: Create take profit and stop loss orders
The OrderExecutor SHALL create take profit and stop loss orders when enabled.

#### Scenario: OCO order creation
- **WHEN** enable_take_profit is True
- **AND** exchange supports OCO orders
- **THEN** system SHALL create OCO order with take profit and stop loss prices

#### Scenario: Fallback to separate orders
- **WHEN** enable_take_profit is True
- **AND** exchange does not support OCO orders
- **THEN** system SHALL create separate take profit and stop loss orders

### Requirement: Execute with retry
The OrderExecutor SHALL support retry mechanism for failed executions.

#### Scenario: Retry on failure
- **WHEN** execute_with_retry is called with max_retries=3
- **AND** first two attempts fail
- **AND** third attempt succeeds
- **THEN** TradeResult.success SHALL be True

#### Scenario: Max retries exceeded
- **WHEN** execute_with_retry is called with max_retries=3
- **AND** all three attempts fail
- **THEN** TradeResult.success SHALL be False

### Requirement: Monitor pending orders
The OrderExecutor SHALL monitor pending limit orders for completion.

#### Scenario: Order filled
- **WHEN** pending limit order is filled
- **THEN** system SHALL calculate actual profit
- **AND** system SHALL remove order from pending list

#### Scenario: Order cancelled
- **WHEN** pending limit order is cancelled
- **THEN** system SHALL remove order from pending list
- **AND** system SHALL log warning message

### Requirement: Save trade to database
The OrderExecutor SHALL save trade records to database when db_manager is provided.

#### Scenario: Save successful trade
- **WHEN** trade execution succeeds
- **AND** db_manager is configured
- **THEN** system SHALL save TradeRecord with success=True
- **AND** system SHALL save OrderRecord for buy order
- **AND** system SHALL save OrderRecord for sell order

#### Scenario: Save failed trade
- **WHEN** trade execution fails
- **AND** db_manager is configured
- **THEN** system SHALL save TradeRecord with success=False
- **AND** TradeRecord.error_msg SHALL contain error message
