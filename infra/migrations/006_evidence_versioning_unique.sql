CREATE UNIQUE INDEX IF NOT EXISTS idx_evidence_url_canonical_content_hash
ON evidence (url_canonical, content_hash);
