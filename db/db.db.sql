-- 套利交易系统数据库表结构
-- 数据库: arbitrage

-- 交易记录表 - 存储每次套利交易的整体信息
CREATE TABLE IF NOT EXISTS trade_records (
    id INT AUTO_INCREMENT PRIMARY KEY,
    symbol VARCHAR(20) NOT NULL COMMENT '交易对',
    trade_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '交易时间',

    -- 买入信息
    buy_exchange VARCHAR(20) NOT NULL COMMENT '买入交易所',
    buy_price DOUBLE NOT NULL COMMENT '买入价格',
    buy_amount DOUBLE NOT NULL COMMENT '买入数量',

    -- 卖出信息
    sell_exchange VARCHAR(20) NOT NULL COMMENT '卖出交易所',
    sell_price DOUBLE NOT NULL COMMENT '卖出价格',
    sell_amount DOUBLE NOT NULL COMMENT '卖出数量',

    -- 收益信息
    gross_profit DOUBLE NOT NULL DEFAULT 0 COMMENT '毛利润',
    buy_fee DOUBLE NOT NULL DEFAULT 0 COMMENT '买入手续费',
    sell_fee DOUBLE NOT NULL DEFAULT 0 COMMENT '卖出手续费',
    slippage_cost DOUBLE NOT NULL DEFAULT 0 COMMENT '滑点成本',
    net_profit DOUBLE NOT NULL DEFAULT 0 COMMENT '净利润',
    spread DOUBLE NOT NULL DEFAULT 0 COMMENT '价差比例',

    -- 交易状态
    success TINYINT(1) NOT NULL DEFAULT 0 COMMENT '是否成功',
    error_msg TEXT COMMENT '错误信息',

    -- 订单ID关联
    buy_order_id VARCHAR(50) COMMENT '买入订单ID',
    sell_order_id VARCHAR(50) COMMENT '卖出订单ID',

    INDEX idx_symbol (symbol),
    INDEX idx_trade_time (trade_time),
    INDEX idx_success (success)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='交易记录表';


-- 订单记录表 - 存储每笔订单的详细信息
CREATE TABLE IF NOT EXISTS order_records (
    id INT AUTO_INCREMENT PRIMARY KEY,

    -- 关联交易记录
    trade_record_id INT COMMENT '关联的交易记录ID',

    -- 订单基本信息
    order_id VARCHAR(50) COMMENT '交易所订单ID',
    client_order_id VARCHAR(50) COMMENT '客户端订单ID',
    symbol VARCHAR(20) NOT NULL COMMENT '交易对',
    exchange VARCHAR(20) NOT NULL COMMENT '交易所',

    -- 订单详情
    order_type VARCHAR(10) NOT NULL COMMENT '订单类型: market/limit',
    side VARCHAR(10) NOT NULL COMMENT '买卖方向: buy/sell',
    price DOUBLE COMMENT '委托价格',
    amount DOUBLE NOT NULL COMMENT '委托数量',

    -- 成交信息
    filled_amount DOUBLE NOT NULL DEFAULT 0 COMMENT '成交数量',
    average_price DOUBLE COMMENT '成交均价',
    total_cost DOUBLE COMMENT '总成本/收入',
    fee DOUBLE COMMENT '手续费',
    fee_currency VARCHAR(10) COMMENT '手续费币种',

    -- 订单状态
    status VARCHAR(20) NOT NULL DEFAULT 'pending' COMMENT '订单状态',

    -- 时间戳
    create_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    update_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',

    -- 原始响应
    raw_response TEXT COMMENT '交易所原始响应JSON',

    INDEX idx_trade_record_id (trade_record_id),
    INDEX idx_order_id (order_id),
    INDEX idx_symbol (symbol),
    INDEX idx_exchange (exchange),
    INDEX idx_status (status),
    INDEX idx_create_time (create_time),

    FOREIGN KEY (trade_record_id) REFERENCES trade_records(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='订单记录表';
