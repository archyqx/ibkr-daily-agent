CREATE TABLE IF NOT EXISTS llm_usage (
    usage_id UUID PRIMARY KEY,
    ts TIMESTAMPTZ NOT NULL DEFAULT now(),
    provider TEXT NOT NULL,
    model TEXT NOT NULL,
    task TEXT,
    input_tokens INT,
    output_tokens INT,
    estimated_cost_usd NUMERIC,
    actual_cost_usd NUMERIC,
    request_meta JSONB,
    response_meta JSONB
);

CREATE INDEX IF NOT EXISTS idx_llm_usage_provider_ts ON llm_usage (provider, ts DESC);
CREATE INDEX IF NOT EXISTS idx_llm_usage_task_ts ON llm_usage (task, ts DESC);
CREATE INDEX IF NOT EXISTS idx_llm_usage_model_ts ON llm_usage (model, ts DESC);
