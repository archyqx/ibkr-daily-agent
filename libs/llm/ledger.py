from __future__ import annotations

from datetime import datetime
from typing import Dict, Optional
from uuid import UUID, uuid4

from psycopg.rows import dict_row

from libs.db.connection import get_connection
from libs.db import insert_llm_usage as insert_llm_usage_repo


def insert_llm_usage(
    provider: str,
    model: str,
    task: Optional[str],
    input_tokens: Optional[int],
    output_tokens: Optional[int],
    estimated_cost_usd: Optional[float],
    actual_cost_usd: Optional[float],
    request_meta: Optional[Dict[str, object]] = None,
    response_meta: Optional[Dict[str, object]] = None,
    usage_id: Optional[UUID] = None,
    ts: Optional[datetime] = None,
) -> UUID:
    usage_uuid = usage_id or uuid4()
    insert_llm_usage_repo(
        usage_id=usage_uuid,
        ts=ts or datetime.utcnow(),
        provider=provider,
        model=model,
        task=task,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        estimated_cost_usd=estimated_cost_usd,
        actual_cost_usd=actual_cost_usd,
        request_meta=request_meta,
        response_meta=response_meta,
    )
    return usage_uuid


def _aggregate(provider: Optional[str], period_trunc: str) -> Dict[str, float]:
    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            query = f"""
                SELECT date_trunc('{period_trunc}', ts) AS bucket,
                       COALESCE(SUM(COALESCE(actual_cost_usd, estimated_cost_usd)), 0) AS total_cost
                FROM llm_usage
            """
            params = ()
            if provider:
                query += " WHERE provider = %s"
                params = (provider,)
            query += " GROUP BY bucket ORDER BY bucket DESC"
            cur.execute(query, params)
            rows = cur.fetchall()
            return {str(row["bucket"]): float(row["total_cost"] or 0) for row in rows}


def daily_spend(provider: Optional[str] = None) -> Dict[str, float]:
    return _aggregate(provider, "day")


def monthly_spend(provider: Optional[str] = None) -> Dict[str, float]:
    return _aggregate(provider, "month")
