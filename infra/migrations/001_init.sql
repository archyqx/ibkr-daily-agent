CREATE TABLE IF NOT EXISTS events (
    event_id UUID PRIMARY KEY,
    event_time TIMESTAMPTZ NOT NULL,
    ingested_at TIMESTAMPTZ NOT NULL,
    title TEXT NOT NULL,
    summary TEXT,
    content_text TEXT,
    language VARCHAR(32),
    country VARCHAR(32),
    tickers TEXT[] DEFAULT ARRAY[]::TEXT[],
    asset_class VARCHAR(32) NOT NULL,
    event_type VARCHAR(64) NOT NULL,
    severity INT NOT NULL,
    dedup_key TEXT NOT NULL,
    canonical_url TEXT,
    source_primary TEXT NOT NULL,
    raw_ref TEXT
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_events_dedup_key ON events (dedup_key);

CREATE TABLE IF NOT EXISTS evidence (
    evidence_id UUID PRIMARY KEY,
    event_id UUID NOT NULL REFERENCES events (event_id) ON DELETE CASCADE,
    source_name TEXT NOT NULL,
    source_type VARCHAR(32) NOT NULL,
    cred_tier VARCHAR(4) NOT NULL,
    url TEXT NOT NULL,
    url_canonical TEXT,
    domain TEXT NOT NULL,
    title TEXT,
    snippet TEXT,
    published_at TIMESTAMPTZ,
    retrieved_at TIMESTAMPTZ NOT NULL,
    content_hash TEXT NOT NULL,
    http_status INT,
    etag TEXT,
    last_modified TEXT,
    quote_spans JSONB
);

CREATE INDEX IF NOT EXISTS idx_evidence_content_hash ON evidence (content_hash);
CREATE INDEX IF NOT EXISTS idx_evidence_domain ON evidence (domain);

CREATE TABLE IF NOT EXISTS event_evidence (
    id UUID PRIMARY KEY,
    event_id UUID NOT NULL REFERENCES events (event_id) ON DELETE CASCADE,
    evidence_id UUID NOT NULL REFERENCES evidence (evidence_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS odds (
    odds_id UUID PRIMARY KEY,
    event_id UUID NOT NULL REFERENCES events (event_id) ON DELETE CASCADE,
    model_version VARCHAR(32) NOT NULL,
    horizon VARCHAR(8) NOT NULL,
    direction VARCHAR(16) NOT NULL,
    p_up DOUBLE PRECISION NOT NULL,
    p_down DOUBLE PRECISION NOT NULL,
    p_neutral DOUBLE PRECISION NOT NULL,
    impact_score INT NOT NULL,
    confidence DOUBLE PRECISION NOT NULL,
    drivers JSONB,
    used_evidence_ids UUID[] NOT NULL,
    created_at TIMESTAMPTZ NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_odds_event_created ON odds (event_id, created_at);

CREATE TABLE IF NOT EXISTS reports (
    report_id UUID PRIMARY KEY,
    report_date DATE NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    sections JSONB NOT NULL,
    md_path TEXT,
    stats JSONB
);

CREATE TABLE IF NOT EXISTS report_items (
    item_id UUID PRIMARY KEY,
    report_id UUID NOT NULL REFERENCES reports (report_id) ON DELETE CASCADE,
    section VARCHAR(32) NOT NULL,
    title TEXT NOT NULL,
    claim TEXT NOT NULL,
    why TEXT,
    tickers TEXT[] DEFAULT ARRAY[]::TEXT[],
    impact_score INT,
    confidence DOUBLE PRECISION,
    evidence_ids UUID[] NOT NULL,
    created_at TIMESTAMPTZ NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_report_items_report_section ON report_items (report_id, section);
