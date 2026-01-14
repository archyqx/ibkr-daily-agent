from __future__ import annotations

import uuid
from datetime import datetime
from typing import Iterable, Optional
from uuid import UUID

from psycopg.rows import dict_row

from libs.db.connection import get_connection
from libs.schemas import Event, Evidence, OrderIntent
from libs.schemas.tca import TCAMetrics


def insert_event(event: Event) -> None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO events (
                    event_id, event_time, ingested_at, title, summary, content_text, language, country,
                    tickers, asset_class, event_type, severity, dedup_key, canonical_url,
                    source_primary, raw_ref
                ) VALUES (
                    %(event_id)s, %(event_time)s, %(ingested_at)s, %(title)s, %(summary)s, %(content_text)s,
                    %(language)s, %(country)s, %(tickers)s, %(asset_class)s, %(event_type)s, %(severity)s,
                    %(dedup_key)s, %(canonical_url)s, %(source_primary)s, %(raw_ref)s
                )
                ON CONFLICT (event_id) DO NOTHING
                """,
                event.model_dump(),
            )
        conn.commit()


def insert_evidence(evidence: Evidence) -> None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO evidence (
                    evidence_id, event_id, source_name, source_type, cred_tier, url, url_canonical,
                    domain, title, snippet, published_at, retrieved_at, content_hash, http_status,
                    etag, last_modified, quote_spans
                ) VALUES (
                    %(evidence_id)s, %(event_id)s, %(source_name)s, %(source_type)s, %(cred_tier)s,
                    %(url)s, %(url_canonical)s, %(domain)s, %(title)s, %(snippet)s, %(published_at)s,
                    %(retrieved_at)s, %(content_hash)s, %(http_status)s, %(etag)s, %(last_modified)s,
                    %(quote_spans)s
                )
                ON CONFLICT (evidence_id) DO NOTHING
                """,
                evidence.model_dump(),
            )
        conn.commit()


def link_event_evidence(event_id: UUID, evidence_id: UUID, link_id: Optional[UUID] = None) -> None:
    link_uuid = link_id or uuid.uuid4()
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO event_evidence (id, event_id, evidence_id)
                VALUES (%s, %s, %s)
                ON CONFLICT (id) DO NOTHING
                """,
                (link_uuid, event_id, evidence_id),
            )
        conn.commit()


def insert_gate_evaluation(
    gate_result_id: UUID,
    policy_id: Optional[UUID],
    ts: datetime,
    symbol: str,
    side: str,
    allowed: bool,
    mode: str,
    hard_blocks: Optional[Iterable[str]] = None,
    soft_blocks: Optional[Iterable[str]] = None,
    requires_ack: Optional[Iterable[str]] = None,
    reason: Optional[str] = None,
) -> None:
    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                """
                INSERT INTO gate_evaluations (
                    gate_result_id, policy_id, ts, symbol, side, allowed, mode,
                    hard_blocks, soft_blocks, requires_ack, reason
                ) VALUES (
                    %s, %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s
                )
                """,
                (
                    gate_result_id,
                    policy_id,
                    ts,
                    symbol,
                    side,
                    allowed,
                    mode,
                    list(hard_blocks or []),
                    list(soft_blocks or []),
                    list(requires_ack or []),
                    reason,
                ),
            )
        conn.commit()


def insert_order_intent(intent: OrderIntent) -> None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO order_intents (
                    intent_id, account_id, created_at, symbol, side, order_type, tif,
                    limit_price, quantity, notional, portfolio_pct, strategy_tag,
                    playbook_id, gate_result_id, status, reason_text
                ) VALUES (
                    %(intent_id)s, %(account_id)s, %(created_at)s, %(symbol)s, %(side)s, %(order_type)s,
                    %(tif)s, %(limit_price)s, %(quantity)s, %(notional)s, %(portfolio_pct)s,
                    %(strategy_tag)s, %(playbook_id)s, %(gate_result_id)s, %(status)s, %(reason_text)s
                )
                """,
                intent.model_dump(),
            )
        conn.commit()


def insert_fill(
    fill_id: UUID,
    intent_id: UUID,
    ts: datetime,
    fill_qty: float,
    fill_price: float,
    venue: Optional[str] = None,
    commission: Optional[float] = None,
    liquidity_flag: Optional[str] = None,
) -> None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO fills (
                    fill_id, intent_id, ts, fill_qty, fill_price, venue, commission, liquidity_flag
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (fill_id, intent_id, ts, fill_qty, fill_price, venue, commission, liquidity_flag),
            )
        conn.commit()


def insert_tca(tca: TCAMetrics) -> None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO tca_metrics (
                    tca_id, intent_id, ts, signal_price, decision_price, arrival_price,
                    mid_price, vwap_price, benchmark_type, slippage_bps, implementation_shortfall_bps, notes
                ) VALUES (
                    %(tca_id)s, %(intent_id)s, %(ts)s, %(signal_price)s, %(decision_price)s,
                    %(arrival_price)s, %(mid_price)s, %(vwap_price)s, %(benchmark_type)s,
                    %(slippage_bps)s, %(implementation_shortfall_bps)s, %(notes)s
                )
                """,
                tca.model_dump(),
            )
        conn.commit()


def insert_audit(
    audit_id: UUID,
    intent_id: UUID,
    ts: datetime,
    gate_result_id: Optional[UUID],
    emotion_tag: Optional[str],
    rule_violations,
    score: Optional[float],
    notes: Optional[str],
) -> None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO trade_audits (
                    audit_id, intent_id, ts, gate_result_id, emotion_tag, rule_violations, score, notes
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (audit_id, intent_id, ts, gate_result_id, emotion_tag, rule_violations, score, notes),
            )
        conn.commit()
