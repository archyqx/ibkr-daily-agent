from __future__ import annotations

import uuid
from datetime import datetime
from typing import Iterable, List, Optional
from uuid import UUID

from psycopg.rows import dict_row

from libs.db.connection import get_connection
from libs.schemas import (
    AccountSnapshot,
    BrokerSession,
    Event,
    Evidence,
    OrderIntent,
    OrderSnapshot,
    PositionSnapshot,
)
from libs.schemas.broker import ExecutionFill, MarketDataMeta
from libs.schemas.tca import TCAMetrics


def _to_db_str(v):
    if v is None:
        return None
    # Pydantic HttpUrl / AnyUrl 都可以 str()
    return str(v)


def _db_dump(model):
    # Pydantic v2: mode="json" 会把 HttpUrl/UUID 等变成可序列化类型
    return model.model_dump(mode="json")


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
                _db_dump(event),
            )
        conn.commit()


def upsert_event(event: Event) -> bool:
    data = event.model_dump()  # 保留 datetime/uuid 原生
    if data.get("canonical_url") is not None:
        data["canonical_url"] = str(data["canonical_url"])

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
                ON CONFLICT (dedup_key) DO NOTHING
                """,
                _db_dump(event),
            )
            conn.commit()
            return cur.rowcount > 0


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
                _db_dump(evidence),
            )
        conn.commit()


def upsert_evidence(evidence: Evidence) -> tuple[bool, UUID]:
    data = _db_dump(evidence)
    for k in ("url", "url_canonical"):
        if data.get(k) is not None:
            data[k] = str(data[k])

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
                ON CONFLICT (url_canonical, content_hash) DO NOTHING
                RETURNING evidence_id
                """,
                data,
            )
            if cur.rowcount:
                conn.commit()
                return True, evidence.evidence_id

            cur.execute(
                """
                SELECT evidence_id FROM evidence
                WHERE url_canonical = %s AND content_hash = %s
                LIMIT 1
                """,
                (data.get("url_canonical"), data.get("content_hash")),
            )
            row = cur.fetchone()
            conn.commit()
            if row and row[0]:
                return False, row[0]
            raise RuntimeError(
                "Evidence conflict detected but existing evidence_id not found"
            )


def link_event_evidence(
    event_id: UUID, evidence_id: UUID, link_id: Optional[UUID] = None
) -> bool:
    link_uuid = link_id or uuid.uuid4()
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO event_evidence (id, event_id, evidence_id)
                VALUES (%s, %s, %s)
                ON CONFLICT (event_id, evidence_id) DO NOTHING
                """,
                (link_uuid, event_id, evidence_id),
            )
        conn.commit()
        return cur.rowcount > 0


def insert_gate_evaluation_legacy(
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


def list_gate_evaluations(
    symbol: Optional[str] = None,
    allowed: Optional[bool] = None,
    limit: int = 50,
) -> List[dict[str, object]]:
    clauses = []
    params: List[object] = []
    if symbol is not None:
        clauses.append("symbol = %s")
        params.append(symbol)
    if allowed is not None:
        clauses.append("allowed = %s")
        params.append(allowed)
    where_clause = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                f"""
                SELECT * FROM gate_evaluations
                {where_clause}
                ORDER BY ts DESC
                LIMIT %s
                """,
                params + [limit],
            )
            return cur.fetchall()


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
                _db_dump(intent),
            )
        conn.commit()


def list_order_intents(
    account_id: Optional[str] = None,
    status: Optional[str] = None,
    symbol: Optional[str] = None,
    limit: int = 50,
) -> List[dict[str, object]]:
    clauses = []
    params: List[object] = []
    if account_id is not None:
        clauses.append("account_id = %s")
        params.append(account_id)
    if status is not None:
        clauses.append("status = %s")
        params.append(status)
    if symbol is not None:
        clauses.append("symbol = %s")
        params.append(symbol)
    where_clause = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                f"""
                SELECT * FROM order_intents
                {where_clause}
                ORDER BY created_at DESC
                LIMIT %s
                """,
                params + [limit],
            )
            return cur.fetchall()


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
                (
                    fill_id,
                    intent_id,
                    ts,
                    fill_qty,
                    fill_price,
                    venue,
                    commission,
                    liquidity_flag,
                ),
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
                _db_dump(tca),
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
                (
                    audit_id,
                    intent_id,
                    ts,
                    gate_result_id,
                    emotion_tag,
                    rule_violations,
                    score,
                    notes,
                ),
            )
        conn.commit()


def insert_broker_session(session: BrokerSession) -> None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO broker_sessions (
                    session_id, broker_name, account_id, mode, gateway_host, gateway_port,
                    client_id, connected, started_at, last_heartbeat_at, raw_json
                ) VALUES (
                    %(session_id)s, %(broker_name)s, %(account_id)s, %(mode)s, %(gateway_host)s,
                    %(gateway_port)s, %(client_id)s, %(connected)s, %(started_at)s,
                    %(last_heartbeat_at)s, %(raw_json)s
                )
                ON CONFLICT (session_id) DO NOTHING
                """,
                _db_dump(session),
            )
        conn.commit()


def insert_account_snapshot(snap: AccountSnapshot) -> None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO account_snapshots (
                    snapshot_id, account_id, ts, base_currency, net_liquidation, total_cash,
                    buying_power, equity_with_loan, init_margin_req, maint_margin_req,
                    available_funds, unrealized_pnl, realized_pnl, gross_position_value, sma, raw_json
                ) VALUES (
                    %(snapshot_id)s, %(account_id)s, %(ts)s, %(base_currency)s, %(net_liquidation)s,
                    %(total_cash)s, %(buying_power)s, %(equity_with_loan)s, %(init_margin_req)s,
                    %(maint_margin_req)s, %(available_funds)s, %(unrealized_pnl)s, %(realized_pnl)s,
                    %(gross_position_value)s, %(sma)s, %(raw_json)s
                )
                """,
                _db_dump(snap),
            )
        conn.commit()


def insert_position_snapshots(snaps: List[PositionSnapshot]) -> None:
    if not snaps:
        return
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.executemany(
                """
                INSERT INTO position_snapshots (
                    pos_id, account_id, ts, symbol, conid, asset_class, exchange, currency,
                    quantity, avg_cost, market_price, market_value, unrealized_pnl, realized_pnl,
                    sector, beta, raw_json
                ) VALUES (
                    %(pos_id)s, %(account_id)s, %(ts)s, %(symbol)s, %(conid)s, %(asset_class)s,
                    %(exchange)s, %(currency)s, %(quantity)s, %(avg_cost)s, %(market_price)s,
                    %(market_value)s, %(unrealized_pnl)s, %(realized_pnl)s, %(sector)s,
                    %(beta)s, %(raw_json)s
                )
                """,
                [_db_dump(snap) for snap in snaps],
            )
        conn.commit()


def insert_order_snapshots(snaps: List[OrderSnapshot]) -> None:
    if not snaps:
        return
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.executemany(
                """
                INSERT INTO order_snapshots (
                    order_id, account_id, ts, broker_order_id, symbol, side, order_type, tif,
                    limit_price, stop_price, quantity, status, submitted_at, raw_json
                ) VALUES (
                    %(order_id)s, %(account_id)s, %(ts)s, %(broker_order_id)s, %(symbol)s, %(side)s,
                    %(order_type)s, %(tif)s, %(limit_price)s, %(stop_price)s, %(quantity)s,
                    %(status)s, %(submitted_at)s, %(raw_json)s
                )
                """,
                [_db_dump(snap) for snap in snaps],
            )
        conn.commit()


def insert_execution_fills(fills: List[ExecutionFill]) -> None:
    if not fills:
        return
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.executemany(
                """
                INSERT INTO execution_fills (
                    fill_id, account_id, ts, broker_order_id, symbol, side, fill_qty, fill_price,
                    commission, exchange, liquidity_flag, raw_json
                ) VALUES (
                    %(fill_id)s, %(account_id)s, %(ts)s, %(broker_order_id)s, %(symbol)s, %(side)s,
                    %(fill_qty)s, %(fill_price)s, %(commission)s, %(exchange)s, %(liquidity_flag)s,
                    %(raw_json)s
                )
                """,
                [_db_dump(fill) for fill in fills],
            )
        conn.commit()


def insert_marketdata_meta(items: List[MarketDataMeta]) -> None:
    if not items:
        return
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.executemany(
                """
                INSERT INTO market_data_meta (
                    id, symbol, ts, is_realtime, is_delayed, delayed_seconds, source, raw_json
                ) VALUES (
                    %(id)s, %(symbol)s, %(ts)s, %(is_realtime)s, %(is_delayed)s,
                    %(delayed_seconds)s, %(source)s, %(raw_json)s
                )
                """,
                [_db_dump(item) for item in items],
            )
        conn.commit()


def latest_account_snapshot(account_id: str) -> Optional[AccountSnapshot]:
    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                """
                SELECT * FROM account_snapshots
                WHERE account_id = %s
                ORDER BY ts DESC
                LIMIT 1
                """,
                (account_id,),
            )
            row = cur.fetchone()
            return AccountSnapshot.model_validate(row) if row else None


def latest_positions_snapshot(account_id: str) -> List[PositionSnapshot]:
    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                """
                SELECT * FROM position_snapshots
                WHERE account_id = %s
                ORDER BY ts DESC
                """,
                (account_id,),
            )
            rows = cur.fetchall()
            return [PositionSnapshot.model_validate(r) for r in rows] if rows else []


def query_events(filters: dict[str, object]) -> List[dict[str, object]]:
    clauses = []
    params: List[object] = []
    if "dedup_key" in filters:
        clauses.append("dedup_key = %s")
        params.append(filters["dedup_key"])
    if "start_time" in filters:
        clauses.append("event_time >= %s")
        params.append(filters["start_time"])
    if "end_time" in filters:
        clauses.append("event_time <= %s")
        params.append(filters["end_time"])
    if "source_primary" in filters:
        clauses.append("source_primary = %s")
        params.append(filters["source_primary"])
    if "event_type" in filters:
        clauses.append("event_type = %s")
        params.append(filters["event_type"])
    if "ticker" in filters:
        clauses.append("%s = ANY(tickers)")
        params.append(filters["ticker"])

    where_clause = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                f"""
                SELECT * FROM events
                {where_clause}
                ORDER BY event_time DESC
                """,
                params,
            )
            return cur.fetchall()


def query_evidence_for_event(event_id: UUID) -> List[dict[str, object]]:
    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                """
                SELECT e.*, l.id as link_id
                FROM event_evidence l
                JOIN evidence e ON e.evidence_id = l.evidence_id
                WHERE l.event_id = %s
                ORDER BY e.retrieved_at DESC
                """,
                (event_id,),
            )
            return cur.fetchall()


def get_event_by_id(event_id: UUID) -> Optional[dict[str, object]]:
    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SELECT * FROM events WHERE event_id = %s", (event_id,))
            return cur.fetchone()


def list_events(
    filters: dict[str, object],
    limit: int,
    cursor: Optional[tuple[object, object]],
    order: str = "desc",
) -> List[dict[str, object]]:
    clauses = []
    params: List[object] = []
    if "ticker" in filters:
        clauses.append("%s = ANY(tickers)")
        params.append(filters["ticker"])
    if "start_time" in filters:
        clauses.append("event_time >= %s")
        params.append(filters["start_time"])
    if "end_time" in filters:
        clauses.append("event_time <= %s")
        params.append(filters["end_time"])
    where_clause = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    cursor_clause = ""
    if cursor:
        op = "<" if order == "desc" else ">"
        cursor_clause = (
            f" AND (event_time, event_id) {op} (%s, %s)"
            if where_clause
            else f"WHERE (event_time, event_id) {op} (%s, %s)"
        )
        params.extend(cursor)
        where_clause = where_clause or ""

    order_clause = "DESC" if order == "desc" else "ASC"
    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                f"""
                SELECT * FROM events
                {where_clause} {cursor_clause}
                ORDER BY event_time {order_clause}, event_id {order_clause}
                LIMIT %s
                """,
                params + [limit],
            )
            return cur.fetchall()


def get_evidence_by_id(evidence_id: UUID) -> Optional[dict[str, object]]:
    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SELECT * FROM evidence WHERE evidence_id = %s", (evidence_id,))
            return cur.fetchone()


def list_evidence(
    filters: dict[str, object],
    limit: int,
    cursor: Optional[tuple[object, object]],
    order: str = "desc",
) -> List[dict[str, object]]:
    clauses = []
    params: List[object] = []
    if "url" in filters:
        clauses.append("url = %s")
        params.append(filters["url"])
    if "url_canonical" in filters:
        clauses.append("url_canonical = %s")
        params.append(filters["url_canonical"])
    if "content_hash" in filters:
        clauses.append("content_hash = %s")
        params.append(filters["content_hash"])
    if "source_name" in filters:
        clauses.append("source_name = %s")
        params.append(filters["source_name"])
    if "start_time" in filters:
        clauses.append("retrieved_at >= %s")
        params.append(filters["start_time"])
    if "end_time" in filters:
        clauses.append("retrieved_at <= %s")
        params.append(filters["end_time"])
    where_clause = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    cursor_clause = ""
    if cursor:
        op = "<" if order == "desc" else ">"
        cursor_clause = (
            f" AND (retrieved_at, evidence_id) {op} (%s, %s)"
            if where_clause
            else f"WHERE (retrieved_at, evidence_id) {op} (%s, %s)"
        )
        params.extend(cursor)

    order_clause = "DESC" if order == "desc" else "ASC"
    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                f"""
                SELECT * FROM evidence
                {where_clause} {cursor_clause}
                ORDER BY retrieved_at {order_clause}, evidence_id {order_clause}
                LIMIT %s
                """,
                params + [limit],
            )
            return cur.fetchall()


def list_evidence_for_event(
    event_id: UUID,
    limit: int,
    cursor: Optional[tuple[object, object]],
    order: str = "desc",
) -> List[dict[str, object]]:
    params: List[object] = [event_id]
    cursor_clause = ""
    if cursor:
        op = "<" if order == "desc" else ">"
        cursor_clause = f" AND (e.retrieved_at, e.evidence_id) {op} (%s, %s)"
        params.extend(cursor)
    order_clause = "DESC" if order == "desc" else "ASC"
    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                f"""
                SELECT e.*, l.id as link_id
                FROM event_evidence l
                JOIN evidence e ON e.evidence_id = l.evidence_id
                WHERE l.event_id = %s
                {cursor_clause}
                ORDER BY e.retrieved_at {order_clause}, e.evidence_id {order_clause}
                LIMIT %s
                """,
                params + [limit],
            )
            return cur.fetchall()


def list_events_for_ticker(
    ticker: str,
    limit: int,
    cursor: Optional[tuple[object, object]],
    order: str = "desc",
) -> List[dict[str, object]]:
    params: List[object] = [ticker]
    cursor_clause = ""
    if cursor:
        op = "<" if order == "desc" else ">"
        cursor_clause = f" AND (event_time, event_id) {op} (%s, %s)"
        params.extend(cursor)
    order_clause = "DESC" if order == "desc" else "ASC"
    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                f"""
                SELECT * FROM events
                WHERE %s = ANY(tickers)
                {cursor_clause}
                ORDER BY event_time {order_clause}, event_id {order_clause}
                LIMIT %s
                """,
                params + [limit],
            )
            return cur.fetchall()


def upsert_auto_invest_plan(plan: dict[str, object]) -> None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO auto_invest_plans (
                    plan_id, name, symbol, amount_usd, frequency, start_date, end_date,
                    status, created_at, updated_at, max_executions, executed_count, total_invested
                ) VALUES (
                    %(plan_id)s, %(name)s, %(symbol)s, %(amount_usd)s, %(frequency)s,
                    %(start_date)s, %(end_date)s, %(status)s, %(created_at)s, %(updated_at)s,
                    %(max_executions)s, %(executed_count)s, %(total_invested)s
                )
                ON CONFLICT (plan_id) DO UPDATE SET
                    name = EXCLUDED.name,
                    symbol = EXCLUDED.symbol,
                    amount_usd = EXCLUDED.amount_usd,
                    frequency = EXCLUDED.frequency,
                    start_date = EXCLUDED.start_date,
                    end_date = EXCLUDED.end_date,
                    status = EXCLUDED.status,
                    updated_at = EXCLUDED.updated_at,
                    max_executions = EXCLUDED.max_executions,
                    executed_count = EXCLUDED.executed_count,
                    total_invested = EXCLUDED.total_invested
                """,
                plan,
            )
        conn.commit()


def list_auto_invest_plans(
    status: Optional[str] = None,
    symbol: Optional[str] = None,
    limit: int = 500,
) -> List[dict[str, object]]:
    clauses = []
    params: List[object] = []
    if status is not None:
        clauses.append("status = %s")
        params.append(status)
    if symbol is not None:
        clauses.append("symbol = %s")
        params.append(symbol)
    where_clause = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                f"""
                SELECT * FROM auto_invest_plans
                {where_clause}
                ORDER BY created_at DESC
                LIMIT %s
                """,
                params + [limit],
            )
            return cur.fetchall()


def insert_auto_invest_execution(execution: dict[str, object]) -> None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO auto_invest_executions (
                    execution_id, plan_id, symbol, target_amount, executed_shares,
                    executed_price, executed_amount, executed_at, status, error_message
                ) VALUES (
                    %(execution_id)s, %(plan_id)s, %(symbol)s, %(target_amount)s,
                    %(executed_shares)s, %(executed_price)s, %(executed_amount)s,
                    %(executed_at)s, %(status)s, %(error_message)s
                )
                """,
                execution,
            )
        conn.commit()


def insert_alert_event(event: dict[str, object]) -> None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO alert_events (
                    alert_id, level, title, message,
                    channel_in_app, channel_email, channel_webhook, created_at
                ) VALUES (
                    %(alert_id)s, %(level)s, %(title)s, %(message)s,
                    %(channel_in_app)s, %(channel_email)s, %(channel_webhook)s, %(created_at)s
                )
                """,
                event,
            )
        conn.commit()


def insert_gate_evaluation(gate: dict[str, object]) -> None:
    """插入 Gate 评估记录。"""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO gate_evaluations (
                    gate_id, policy_version, account_id, symbol, side,
                    quantity, notional, passed, hard_blocks, soft_blocks,
                    mode, triggered_at
                ) VALUES (
                    %(gate_id)s, %(policy_version)s, %(account_id)s, %(symbol)s,
                    %(side)s, %(quantity)s, %(notional)s, %(passed)s,
                    %(hard_blocks)s, %(soft_blocks)s, %(mode)s, %(triggered_at)s
                )
                """,
                gate,
            )
        conn.commit()


def insert_trade_audit(audit: dict[str, object]) -> None:
    """Insert trade audit record."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO trade_audits (
                    audit_id, plan_id, symbol, side, quantity, price, amount_usd,
                    executed_at, status, error_message, created_at
                ) VALUES (
                    %(audit_id)s, %(plan_id)s, %(symbol)s, %(side)s, %(quantity)s,
                    %(price)s, %(amount_usd)s, %(executed_at)s, %(status)s,
                    %(error_message)s, %(created_at)s
                )
                """,
                audit,
            )
        conn.commit()


def soft_delete_invest_plan(plan_id: UUID, deleted_at: Optional[datetime] = None) -> bool:
    """逻辑删除定投计划（软删除）。
    
    Args:
        plan_id: 计划 ID
        deleted_at: 删除时间（默认当前时间）
    
    Returns:
        bool: 是否删除成功
    """
    if deleted_at is None:
        deleted_at = datetime.now()
    
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE invest_plans
                SET 
                    status = 'cancelled',
                    deleted_at = %(deleted_at)s,
                    updated_at = %(deleted_at)s
                WHERE plan_id = %(plan_id)s
                  AND deleted_at IS NULL
                """,
                {"plan_id": plan_id, "deleted_at": deleted_at},
            )
            conn.commit()
            return cur.rowcount > 0


def insert_nav_record(
    account_id: str,
    nav: float,
    peak_nav: float,
    drawdown: float,
    timestamp: Optional[datetime] = None,
) -> str:
    """插入净值记录（组合追踪器持久化）。
    
    Args:
        account_id: 账户 ID
        nav: 当前净值
        peak_nav: 峰值净值
        drawdown: 回撤（0~1 体系）
        timestamp: 时间戳（默认当前时间）
    
    Returns:
        str: 记录 ID
    """
    import uuid
    from datetime import timezone
    
    if timestamp is None:
        timestamp = datetime.now(timezone.utc)
    
    record_id = str(uuid.uuid4())
    
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO nav_records (
                    record_id, account_id, nav, peak_nav, drawdown, timestamp, created_at
                ) VALUES (
                    %(record_id)s, %(account_id)s, %(nav)s, %(peak_nav)s,
                    %(drawdown)s, %(timestamp)s, %(created_at)s
                )
                """,
                {
                    "record_id": record_id,
                    "account_id": account_id,
                    "nav": nav,
                    "peak_nav": peak_nav,
                    "drawdown": drawdown,
                    "timestamp": timestamp,
                    "created_at": datetime.now(timezone.utc),
                },
            )
            conn.commit()
            return record_id


def get_latest_nav_record(account_id: str) -> Optional[dict]:
    """获取最新的净值记录。
    
    Args:
        account_id: 账户 ID
    
    Returns:
        Optional[dict]: 最新记录，不存在则返回 None
    """
    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                """
                SELECT record_id, account_id, nav, peak_nav, drawdown, timestamp
                FROM nav_records
                WHERE account_id = %(account_id)s
                ORDER BY timestamp DESC
                LIMIT 1
                """,
                {"account_id": account_id},
            )
            row = cur.fetchone()
            return dict(row) if row else None


def get_nav_history(
    account_id: str,
    days: int = 30,
    limit: int = 1000,
) -> List[dict]:
    """获取净值历史记录。
    
    Args:
        account_id: 账户 ID
        days: 天数（默认 30 天）
        limit: 最大记录数（默认 1000）
    
    Returns:
        List[dict]: 历史记录列表
    """
    from datetime import timedelta
    
    cutoff = datetime.now() - timedelta(days=days)
    
    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                """
                SELECT record_id, account_id, nav, peak_nav, drawdown, timestamp
                FROM nav_records
                WHERE account_id = %(account_id)s
                  AND timestamp >= %(cutoff)s
                ORDER BY timestamp DESC
                LIMIT %(limit)s
                """,
                {"account_id": account_id, "cutoff": cutoff, "limit": limit},
            )
            return [dict(row) for row in cur.fetchall()]


def get_recent_fills(hours: int = 24) -> List[dict[str, object]]:
    """获取最近 N 小时的成交记录。"""
    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                """
                SELECT * FROM execution_fills
                WHERE executed_at >= NOW() - INTERVAL '%s hours'
                ORDER BY executed_at DESC
                """,
                (hours,),
            )
            rows = cur.fetchall()
            return [dict(row) for row in rows]


def list_alert_events(limit: int = 200) -> List[dict[str, object]]:
    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                """
                SELECT * FROM alert_events
                ORDER BY created_at DESC
                LIMIT %s
                """,
                (limit,),
            )
            return cur.fetchall()
