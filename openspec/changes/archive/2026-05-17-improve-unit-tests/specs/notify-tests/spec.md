## ADDED Requirements

### Requirement: Log messages at different levels
The NotifyManager SHALL support logging at DEBUG, INFO, WARNING, and ERROR levels.

#### Scenario: Debug message
- **WHEN** notify.debug("message") is called
- **THEN** message SHALL be logged at DEBUG level
- **AND** message SHALL appear in log file if enable_log is True

#### Scenario: Info message
- **WHEN** notify.info("message") is called
- **THEN** message SHALL be logged at INFO level
- **AND** message SHALL appear in console

#### Scenario: Warning message
- **WHEN** notify.warning("message") is called
- **THEN** message SHALL be logged at WARNING level

#### Scenario: Error message
- **WHEN** notify.error("message") is called
- **THEN** message SHALL be logged at ERROR level

### Requirement: Format trade result
The NotifyManager SHALL format and log trade execution results.

#### Scenario: Successful trade result
- **WHEN** trade_result is called with TradeResult(success=True)
- **THEN** log SHALL contain "✓ 交易成功"
- **AND** log SHALL contain symbol
- **AND** log SHALL contain buy_exchange and buy_price
- **AND** log SHALL contain sell_exchange and sell_price
- **AND** log SHALL contain profit amount

#### Scenario: Failed trade result
- **WHEN** trade_result is called with TradeResult(success=False)
- **THEN** log SHALL contain "✗ 交易失败"
- **AND** log SHALL contain error message

#### Scenario: Trade result with take profit and stop loss
- **WHEN** trade_result is called with TradeResult containing take_profit_price and stop_loss_price
- **THEN** log SHALL contain "止盈: <price>"
- **AND** log SHALL contain "止损: <price>"

### Requirement: Format arbitrage opportunity
The NotifyManager SHALL format and log discovered arbitrage opportunities.

#### Scenario: Opportunity found
- **WHEN** opportunity_found is called with valid opportunity
- **THEN** log SHALL contain "★ 套利机会"
- **AND** log SHALL contain symbol
- **AND** log SHALL contain buy_exchange and buy_price
- **AND** log SHALL contain sell_exchange and sell_price
- **AND** log SHALL contain profit_rate percentage
- **AND** log SHALL contain expected profit

### Requirement: Format price update
The NotifyManager SHALL format and log price updates for debugging.

#### Scenario: Price update with multiple exchanges
- **WHEN** price_update is called with prices dict
- **THEN** log SHALL contain each exchange's bid and ask prices
- **AND** log SHALL be at DEBUG level

### Requirement: Format daily summary
The NotifyManager SHALL format and log daily trading statistics.

#### Scenario: Daily summary
- **WHEN** daily_summary is called with stats dict
- **THEN** log SHALL contain "📊 日统计"
- **AND** log SHALL contain date
- **AND** log SHALL contain daily_pnl
- **AND** log SHALL contain daily_trades count
- **AND** log SHALL contain emergency_stopped status

### Requirement: Setup log file
The NotifyManager SHALL create log files when enable_log is True.

#### Scenario: Log file creation
- **WHEN** NotifyManager is initialized with enable_log=True
- **THEN** log file SHALL be created in logs/ directory
- **AND** log file name SHALL follow pattern "arbitrage_YYYYMMDD.log"

#### Scenario: Log directory creation
- **WHEN** logs/ directory does not exist
- **AND** enable_log is True
- **THEN** logs/ directory SHALL be created