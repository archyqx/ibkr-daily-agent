CREATE TABLE IF NOT EXISTS auto_invest_plans (
    plan_id UUID PRIMARY KEY,
    name TEXT NOT NULL,
    symbol TEXT NOT NULL,
    amount_usd NUMERIC NOT NULL,
    frequency TEXT NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE,
    status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL,
    max_executions INT,
    executed_count INT NOT NULL DEFAULT 0,
    total_invested NUMERIC NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_auto_invest_plans_symbol_status
ON auto_invest_plans (symbol, status);

CREATE TABLE IF NOT EXISTS auto_invest_executions (
    execution_id UUID PRIMARY KEY,
    plan_id UUID NOT NULL REFERENCES auto_invest_plans (plan_id) ON DELETE CASCADE,
    symbol TEXT NOT NULL,
    target_amount NUMERIC NOT NULL,
    executed_shares NUMERIC NOT NULL,
    executed_price NUMERIC NOT NULL,
    executed_amount NUMERIC NOT NULL,
    executed_at TIMESTAMPTZ NOT NULL,
    status TEXT NOT NULL,
    error_message TEXT
);

CREATE INDEX IF NOT EXISTS idx_auto_invest_executions_plan_time
ON auto_invest_executions (plan_id, executed_at DESC);

CREATE TABLE IF NOT EXISTS alert_events (
    alert_id UUID PRIMARY KEY,
    level TEXT NOT NULL,
    title TEXT NOT NULL,
    message TEXT NOT NULL,
    channel_in_app BOOLEAN NOT NULL,
    channel_email BOOLEAN NOT NULL,
    channel_webhook BOOLEAN NOT NULL,
    created_at TIMESTAMPTZ NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_alert_events_created_at
ON alert_events (created_at DESC);
