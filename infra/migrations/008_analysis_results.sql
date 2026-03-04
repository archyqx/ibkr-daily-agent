-- 008_analysis_results.sql
-- TradingAgents AI 分析结果持久化

CREATE TABLE IF NOT EXISTS analysis_results (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    symbol VARCHAR(20) NOT NULL,
    analysis_time TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    decision VARCHAR(10) NOT NULL CHECK (decision IN ('buy', 'sell', 'hold')),
    confidence NUMERIC(5,4) NOT NULL CHECK (confidence >= 0 AND confidence <= 1),
    risk_level VARCHAR(10) NOT NULL CHECK (risk_level IN ('low', 'medium', 'high')),
    provider_results JSONB NOT NULL DEFAULT '{}',
    consensus_method VARCHAR(50),
    summary TEXT,
    full_report TEXT,
    triggered_by VARCHAR(50) NOT NULL DEFAULT 'user',
    related_order_id UUID,
    account_type VARCHAR(20),
    expires_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 索引优化查询性能
CREATE INDEX idx_analysis_symbol_time ON analysis_results(symbol, analysis_time DESC);
CREATE INDEX idx_analysis_decision ON analysis_results(decision, analysis_time DESC);
CREATE INDEX idx_analysis_account ON analysis_results(account_type, analysis_time DESC);
CREATE INDEX idx_analysis_expires ON analysis_results(expires_at) WHERE expires_at IS NOT NULL;

-- 评论说明
COMMENT ON TABLE analysis_results IS 'TradingAgents AI 分析结果存储';
COMMENT ON COLUMN analysis_results.symbol IS '分析标的代码';
COMMENT ON COLUMN analysis_results.decision IS 'AI 决策建议: buy/sell/hold';
COMMENT ON COLUMN analysis_results.confidence IS '置信度 0-1';
COMMENT ON COLUMN analysis_results.provider_results IS '多 provider 原始结果 JSON';
COMMENT ON COLUMN analysis_results.related_order_id IS '关联的订单 ID（如有）';
