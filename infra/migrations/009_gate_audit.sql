-- Migration: 009_gate_audit.sql
-- Gate 评估与 Post-Trade 审计表
-- 版本：v0.1.3
-- 日期：2026-03-05

-- Gate 评估表
CREATE TABLE IF NOT EXISTS gate_evaluations (
    gate_id UUID PRIMARY KEY,
    policy_version TEXT NOT NULL,
    account_id TEXT NOT NULL,
    symbol TEXT NOT NULL,
    side TEXT NOT NULL CHECK (side IN ('buy', 'sell')),
    quantity DOUBLE PRECISION NOT NULL,
    notional DOUBLE PRECISION NOT NULL,
    
    -- 检查结果
    passed BOOLEAN NOT NULL,
    hard_blocks JSONB NOT NULL DEFAULT '[]',
    soft_blocks JSONB NOT NULL DEFAULT '[]',
    
    -- 执行模式
    mode TEXT NOT NULL DEFAULT 'normal' CHECK (mode IN ('normal', 'defensive', 'de_risk')),
    
    -- 时间戳
    triggered_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    
    -- 索引
    created_at TIMESTAMPTZ GENERATED ALWAYS AS (triggered_at) STORED,
    INDEX idx_gate_account (account_id),
    INDEX idx_gate_symbol (symbol),
    INDEX idx_gate_time (triggered_at DESC),
    INDEX idx_gate_passed (passed)
);

-- Post-Trade 审计表
CREATE TABLE IF NOT EXISTS trade_audits (
    audit_id UUID PRIMARY KEY,
    order_id UUID NOT NULL,
    symbol TEXT NOT NULL,
    side TEXT NOT NULL CHECK (side IN ('buy', 'sell')),
    quantity DOUBLE PRECISION NOT NULL,
    price DOUBLE PRECISION NOT NULL,
    executed_at TIMESTAMPTZ NOT NULL,
    
    -- 复检项目
    gross_exposure_ok BOOLEAN NOT NULL DEFAULT TRUE,
    net_exposure_ok BOOLEAN NOT NULL DEFAULT TRUE,
    position_limit_ok BOOLEAN NOT NULL DEFAULT TRUE,
    earnings_window_ok BOOLEAN NOT NULL DEFAULT TRUE,
    
    -- 异常检测
    is_anomaly BOOLEAN NOT NULL DEFAULT FALSE,
    anomaly_reasons JSONB NOT NULL DEFAULT '[]',
    
    -- 纪律评分
    discipline_score DOUBLE PRECISION NOT NULL DEFAULT 1.0 CHECK (discipline_score >= 0.0 AND discipline_score <= 1.0),
    emotion_tag TEXT,
    
    -- 规则违反
    rule_violations JSONB NOT NULL DEFAULT '[]',
    
    -- 时间戳
    scanned_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    
    -- 索引
    created_at TIMESTAMPTZ GENERATED ALWAYS AS (scanned_at) STORED,
    INDEX idx_audit_order (order_id),
    INDEX idx_audit_symbol (symbol),
    INDEX idx_audit_time (scanned_at DESC),
    INDEX idx_audit_anomaly (is_anomaly)
);

-- 注释
COMMENT ON TABLE gate_evaluations IS 'Gate 评估记录 - 交易前合规检查结果';
COMMENT ON TABLE trade_audits IS 'Post-Trade 审计记录 - 交易后合规复检';

-- 权限（如果需要）
-- GRANT SELECT, INSERT, UPDATE ON gate_evaluations TO ibkr_user;
-- GRANT SELECT, INSERT, UPDATE ON trade_audits TO ibkr_user;
