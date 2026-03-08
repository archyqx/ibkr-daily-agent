-- 迁移 010: 添加调仓、NAV、健康检查表
-- 创建日期：2026-03-07
-- 说明：添加调仓管理、组合表现、健康监控所需的数据库表

-- ==================== 调仓记录表 ====================
CREATE TABLE IF NOT EXISTS rebalance_logs (
    rebalance_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    account_id VARCHAR(50) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'pending',  -- pending, completed, partially_completed, failed
    total_trades INTEGER NOT NULL DEFAULT 0,
    successful_trades INTEGER NOT NULL DEFAULT 0,
    failed_trades INTEGER NOT NULL DEFAULT 0,
    total_turnover DECIMAL(20, 2) NOT NULL DEFAULT 0,
    rebalance_type VARCHAR(50) NOT NULL DEFAULT 'scheduled',  -- scheduled, manual, threshold_triggered
    triggered_by VARCHAR(100),  -- 触发来源（用户 ID 或调度器）
    error_message TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    completed_at TIMESTAMP WITH TIME ZONE
);

-- 索引
CREATE INDEX IF NOT EXISTS idx_rebalance_account ON rebalance_logs (account_id);
CREATE INDEX IF NOT EXISTS idx_rebalance_status ON rebalance_logs (status);
CREATE INDEX IF NOT EXISTS idx_rebalance_created ON rebalance_logs (created_at);

-- ==================== NAV 记录表 ====================
CREATE TABLE IF NOT EXISTS nav_records (
    record_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    account_id VARCHAR(50) NOT NULL,
    nav DECIMAL(20, 2) NOT NULL,  -- 净值
    peak_nav DECIMAL(20, 2) NOT NULL,  -- 峰值净值
    drawdown DECIMAL(10, 8) NOT NULL,  -- 回撤 (0~1)
    cash DECIMAL(20, 2) NOT NULL DEFAULT 0,  -- 现金
    positions_value DECIMAL(20, 2) NOT NULL DEFAULT 0,  -- 持仓市值
    recorded_at TIMESTAMP WITH TIME ZONE NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- 索引
CREATE INDEX IF NOT EXISTS idx_nav_account ON nav_records (account_id);
CREATE INDEX IF NOT EXISTS idx_nav_recorded ON nav_records (recorded_at);
CREATE INDEX IF NOT EXISTS idx_nav_account_time ON nav_records (account_id, recorded_at);

-- ==================== 健康检查记录表 ====================
CREATE TABLE IF NOT EXISTS health_checks (
    check_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    component_name VARCHAR(50) NOT NULL,  -- ibkr, openbb, tradingagents, redis, postgres
    status VARCHAR(20) NOT NULL,  -- healthy, degraded, unhealthy
    response_time_ms DECIMAL(10, 3),  -- 响应时间 (毫秒)
    message TEXT,  -- 详细信息
    error_message TEXT,  -- 错误信息
    checked_at TIMESTAMP WITH TIME ZONE NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- 索引
CREATE INDEX IF NOT EXISTS idx_health_component ON health_checks (component_name);
CREATE INDEX IF NOT EXISTS idx_health_status ON health_checks (status);
CREATE INDEX IF NOT EXISTS idx_health_checked ON health_checks (checked_at);
CREATE INDEX IF NOT EXISTS idx_health_component_time ON health_checks (component_name, checked_at);

-- ==================== 调仓配置表 ====================
CREATE TABLE IF NOT EXISTS rebalance_configs (
    config_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    account_id VARCHAR(50) NOT NULL UNIQUE,
    threshold_pct DECIMAL(5, 2) NOT NULL DEFAULT 8.0,  -- 调仓阈值 (%)
    frequency VARCHAR(20) NOT NULL DEFAULT 'weekly',  -- weekly, monthly, quarterly
    execution_time VARCHAR(10) DEFAULT '16:00',  -- 执行时间 (HH:MM)
    timezone VARCHAR(50) DEFAULT 'America/New_York',
    enabled BOOLEAN NOT NULL DEFAULT TRUE,
    target_weights JSONB NOT NULL DEFAULT '{}',  -- 目标权重配置
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- 索引
CREATE INDEX IF NOT EXISTS idx_rebalance_config_account ON rebalance_configs (account_id);

-- ==================== 插入默认数据 ====================
-- 默认调仓配置（如果不存在）
INSERT INTO rebalance_configs (account_id, threshold_pct, frequency, target_weights)
SELECT 'DU1234567', 8.0, 'weekly', 
       '{"QQQM": 0.65, "SPY": 0.25, "SGOV": 0.10}'::jsonb
WHERE NOT EXISTS (SELECT 1 FROM rebalance_configs WHERE account_id = 'DU1234567');

-- ==================== 注释说明 ====================
COMMENT ON TABLE rebalance_logs IS '调仓执行记录表 - 记录每次调仓的执行结果';
COMMENT ON TABLE nav_records IS 'NAV 记录表 - 记录组合净值历史，用于回撤分析';
COMMENT ON TABLE health_checks IS '健康检查记录表 - 记录各组件的健康状态';
COMMENT ON TABLE rebalance_configs IS '调仓配置表 - 存储调仓参数和目标权重';

COMMENT ON COLUMN rebalance_logs.status IS '调仓状态：pending(待执行), completed(完成), partially_completed(部分完成), failed(失败)';
COMMENT ON COLUMN nav_records.drawdown IS '回撤比例 (0~1)，0 表示无回撤，1 表示归零';
COMMENT ON COLUMN health_checks.status IS '健康状态：healthy(健康), degraded(降级), unhealthy(不健康)';
COMMENT ON COLUMN rebalance_configs.target_weights IS '目标权重 JSONB 格式，如 {"QQQM": 0.65, "SPY": 0.25}';
