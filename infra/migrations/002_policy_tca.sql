CREATE TABLE IF NOT EXISTS policies (
    policy_id UUID PRIMARY KEY,
    account_id TEXT NOT NULL,
    version TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    yaml_path TEXT NOT NULL,
    policy_hash TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS gate_evaluations (
    gate_result_id UUID PRIMARY KEY,
    policy_id UUID REFERENCES policies (policy_id) ON DELETE CASCADE,
    ts TIMESTAMPTZ NOT NULL,
    symbol TEXT NOT NULL,
    side TEXT NOT NULL,
    allowed BOOLEAN NOT NULL,
    mode TEXT NOT NULL,
    hard_blocks JSONB,
    soft_blocks JSONB,
    requires_ack JSONB,
    reason TEXT
);

CREATE TABLE IF NOT EXISTS order_intents (
    intent_id UUID PRIMARY KEY,
    account_id TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    symbol TEXT NOT NULL,
    side TEXT NOT NULL CHECK (side IN ('buy', 'sell')),
    order_type TEXT NOT NULL CHECK (order_type IN ('LMT', 'MKT')),
    tif TEXT NOT NULL CHECK (tif IN ('DAY', 'GTC')),
    limit_price NUMERIC,
    quantity NUMERIC,
    notional NUMERIC,
    portfolio_pct NUMERIC,
    strategy_tag TEXT,
    playbook_id TEXT,
    gate_result_id UUID REFERENCES gate_evaluations (gate_result_id) ON DELETE SET NULL,
    status TEXT NOT NULL CHECK (status IN ('proposed', 'approved', 'sent', 'cancelled', 'rejected', 'filled')),
    reason_text TEXT
);

CREATE INDEX IF NOT EXISTS idx_order_intents_created ON order_intents (created_at DESC);

CREATE TABLE IF NOT EXISTS order_events (
    event_id UUID PRIMARY KEY,
    intent_id UUID NOT NULL REFERENCES order_intents (intent_id) ON DELETE CASCADE,
    ts TIMESTAMPTZ NOT NULL,
    event_type TEXT NOT NULL CHECK (event_type IN ('submitted', 'modified', 'cancelled', 'rejected')),
    payload JSONB
);

CREATE TABLE IF NOT EXISTS fills (
    fill_id UUID PRIMARY KEY,
    intent_id UUID NOT NULL REFERENCES order_intents (intent_id) ON DELETE CASCADE,
    ts TIMESTAMPTZ NOT NULL,
    fill_qty NUMERIC NOT NULL,
    fill_price NUMERIC NOT NULL,
    venue TEXT,
    commission NUMERIC,
    liquidity_flag TEXT
);

CREATE INDEX IF NOT EXISTS idx_fills_intent_ts ON fills (intent_id, ts);

CREATE TABLE IF NOT EXISTS tca_metrics (
    tca_id UUID PRIMARY KEY,
    intent_id UUID NOT NULL REFERENCES order_intents (intent_id) ON DELETE CASCADE,
    ts TIMESTAMPTZ NOT NULL,
    signal_price NUMERIC,
    decision_price NUMERIC,
    arrival_price NUMERIC,
    mid_price NUMERIC,
    vwap_price NUMERIC,
    benchmark_type TEXT NOT NULL CHECK (benchmark_type IN ('mid', 'vwap', 'close', 'open', 'custom')),
    slippage_bps NUMERIC CHECK (slippage_bps BETWEEN -10000 AND 10000),
    implementation_shortfall_bps NUMERIC CHECK (implementation_shortfall_bps BETWEEN -10000 AND 10000),
    notes TEXT
);

CREATE INDEX IF NOT EXISTS idx_tca_intent_ts ON tca_metrics (intent_id, ts DESC);

CREATE TABLE IF NOT EXISTS trade_audits (
    audit_id UUID PRIMARY KEY,
    intent_id UUID NOT NULL REFERENCES order_intents (intent_id) ON DELETE CASCADE,
    ts TIMESTAMPTZ NOT NULL,
    gate_result_id UUID REFERENCES gate_evaluations (gate_result_id) ON DELETE SET NULL,
    emotion_tag TEXT,
    rule_violations JSONB,
    score NUMERIC,
    notes TEXT
);

CREATE INDEX IF NOT EXISTS idx_gate_evaluations_ts ON gate_evaluations (ts DESC);
CREATE INDEX IF NOT EXISTS idx_trade_audits_ts ON trade_audits (ts DESC);
