# IBKR Daily Agent - MVP Spec

## Goal
Produce a daily trading brief with strict evidence citations, compute scenario odds, run correlation/tail risk checks, and optionally execute a small set of auto playbooks via IBKR. Record TCA/slippage for any execution or simulated execution.

## Hard Constraints
- Every claim/conclusion in the report MUST cite >=1 evidence_id.
- Evidence sources have credibility tiers:
  Tier S (hard facts): regulator/gov domains, exchange notices, company IR/pressroom.
  Tier A: audited filings, official transcripts.
  Tier B: major reputable media.
  Tier C: social/others (never sufficient alone for trade execution).
- Auto execution allowed only for whitelisted playbooks and when:
  odds.confidence >= threshold AND risk_engine passes AND data_sources include Tier S/A.

## Services
1) data_services
- ingest: pull sources, normalize to Event + Evidence
- dedup: by (source_hash, canonical_url, content_hash)
- store: Postgres tables events, evidence, event_evidence

2) odds_engine
- input: event_id
- output: scenario odds object {directional probs, impact score, confidence, rationale evidence_ids}
- MVP: rule-based scoring using credibility + keyword tags

3) risk_engine
- input: signals/odds + universe/positions snapshot
- output: risk gates, correlation exposure summary, tail scenarios P/L shock
- MVP: correlation by simple sector map + rolling corr placeholder

4) report_service
- generate Markdown report with sections:
  Facts (Tier S/A), Watchlist, Odds Summary, Risk Notes, Playbook Suggestions
- Enforce citations at sentence level (or bullet level).

5) execution_engine
- playbooks with permission: auto (few), suggest (default)
- ibkr adapter stub in MVP (no real orders), record "intended" orders
- gates: confidence threshold + risk pass + evidence tier pass

6) tca_engine
- record: signal_time_price, order_time, fill_price, benchmark (mid/VWAP placeholder)
- MVP: compute slippage bps vs mid

7) orchestrator
- one command runs end-to-end and writes artifacts to /out/YYYY-MM-DD/

## Infra
- Postgres + Redis via docker-compose.
- Observability: /metrics (Prometheus format), structured logs JSON.

## Deliverables
- docker-compose up
- make bootstrap && make up && make test
- CLI: python -m apps.console.run_daily --date YYYY-MM-DD
