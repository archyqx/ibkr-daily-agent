CREATE TABLE IF NOT EXISTS broker_sessions (
    session_id UUID PRIMARY KEY,
    broker_name TEXT NOT NULL,
    account_id TEXT NOT NULL,
    mode TEXT NOT NULL,
    gateway_host TEXT NOT NULL,
    gateway_port INT NOT NULL,
    client_id INT NOT NULL,
    connected BOOLEAN NOT NULL,
    started_at TIMESTAMPTZ NOT NULL,
    last_heartbeat_at TIMESTAMPTZ,
    raw_json JSONB
);

CREATE TABLE IF NOT EXISTS account_snapshots (
    snapshot_id UUID PRIMARY KEY,
    account_id TEXT NOT NULL,
    ts TIMESTAMPTZ NOT NULL,
    base_currency TEXT NOT NULL,
    net_liquidation NUMERIC,
    total_cash NUMERIC,
    buying_power NUMERIC,
    equity_with_loan NUMERIC,
    init_margin_req NUMERIC,
    maint_margin_req NUMERIC,
    available_funds NUMERIC,
    unrealized_pnl NUMERIC,
    realized_pnl NUMERIC,
    gross_position_value NUMERIC,
    sma NUMERIC,
    raw_json JSONB
);

CREATE INDEX IF NOT EXISTS idx_account_snapshots_account_ts ON account_snapshots (account_id, ts DESC);

CREATE TABLE IF NOT EXISTS position_snapshots (
    pos_id UUID PRIMARY KEY,
    account_id TEXT NOT NULL,
    ts TIMESTAMPTZ NOT NULL,
    symbol TEXT NOT NULL,
    conid INT,
    asset_class TEXT NOT NULL,
    exchange TEXT,
    currency TEXT,
    quantity NUMERIC NOT NULL,
    avg_cost NUMERIC,
    market_price NUMERIC,
    market_value NUMERIC,
    unrealized_pnl NUMERIC,
    realized_pnl NUMERIC,
    sector TEXT,
    beta NUMERIC,
    raw_json JSONB
);

CREATE INDEX IF NOT EXISTS idx_position_snapshots_account_ts ON position_snapshots (account_id, ts DESC);

CREATE TABLE IF NOT EXISTS order_snapshots (
    order_id UUID PRIMARY KEY,
    account_id TEXT NOT NULL,
    ts TIMESTAMPTZ NOT NULL,
    broker_order_id TEXT,
    symbol TEXT NOT NULL,
    side TEXT NOT NULL CHECK (side IN ('buy', 'sell')),
    order_type TEXT NOT NULL,
    tif TEXT NOT NULL,
    limit_price NUMERIC,
    stop_price NUMERIC,
    quantity NUMERIC,
    status TEXT NOT NULL,
    submitted_at TIMESTAMPTZ,
    raw_json JSONB
);

CREATE INDEX IF NOT EXISTS idx_order_snapshots_account_ts ON order_snapshots (account_id, ts DESC);

CREATE TABLE IF NOT EXISTS execution_fills (
    fill_id UUID PRIMARY KEY,
    account_id TEXT NOT NULL,
    ts TIMESTAMPTZ NOT NULL,
    broker_order_id TEXT,
    symbol TEXT NOT NULL,
    side TEXT NOT NULL,
    fill_qty NUMERIC NOT NULL,
    fill_price NUMERIC NOT NULL,
    commission NUMERIC,
    exchange TEXT,
    liquidity_flag TEXT,
    raw_json JSONB
);

CREATE INDEX IF NOT EXISTS idx_execution_fills_account_ts ON execution_fills (account_id, ts DESC);

CREATE TABLE IF NOT EXISTS market_data_meta (
    id UUID PRIMARY KEY,
    symbol TEXT NOT NULL,
    ts TIMESTAMPTZ NOT NULL,
    is_realtime BOOLEAN NOT NULL,
    is_delayed BOOLEAN NOT NULL,
    delayed_seconds INT,
    source TEXT,
    raw_json JSONB
);

CREATE INDEX IF NOT EXISTS idx_market_data_meta_symbol_ts ON market_data_meta (symbol, ts DESC);
