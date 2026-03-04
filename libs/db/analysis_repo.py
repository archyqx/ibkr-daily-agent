"""AI 分析结果数据库操作。"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import UUID

from libs.db.connection import get_connection
from libs.schemas.analysis import AnalysisResult


def save_analysis(result: AnalysisResult) -> UUID:
    """保存分析结果到数据库。"""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO analysis_results (
                    id, symbol, analysis_time, decision, confidence,
                    risk_level, provider_results, consensus_method,
                    summary, full_report, triggered_by, related_order_id,
                    account_type, expires_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (id) DO UPDATE SET
                    decision = EXCLUDED.decision,
                    confidence = EXCLUDED.confidence,
                    full_report = EXCLUDED.full_report,
                    updated_at = NOW()
                RETURNING id
                """,
                (
                    result.id,
                    result.symbol,
                    result.analysis_time,
                    result.decision,
                    result.confidence,
                    result.risk_level,
                    result.provider_results,
                    result.consensus_method,
                    result.summary,
                    result.full_report,
                    result.triggered_by,
                    result.related_order_id,
                    result.account_type,
                    result.expires_at,
                ),
            )
            row = cur.fetchone()
            conn.commit()
            return row[0] if row else result.id
    finally:
        conn.close()


def get_latest_analysis(
    symbol: str, account_type: Optional[str] = None
) -> Optional[AnalysisResult]:
    """获取标的最新分析结果。"""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            if account_type:
                cur.execute(
                    """
                    SELECT id, symbol, analysis_time, decision, confidence,
                           risk_level, provider_results, consensus_method,
                           summary, full_report, triggered_by, related_order_id,
                           account_type, expires_at
                    FROM analysis_results
                    WHERE symbol = %s AND account_type = %s
                      AND (expires_at IS NULL OR expires_at > NOW())
                    ORDER BY analysis_time DESC
                    LIMIT 1
                    """,
                    (symbol, account_type),
                )
            else:
                cur.execute(
                    """
                    SELECT id, symbol, analysis_time, decision, confidence,
                           risk_level, provider_results, consensus_method,
                           summary, full_report, triggered_by, related_order_id,
                           account_type, expires_at
                    FROM analysis_results
                    WHERE symbol = %s
                      AND (expires_at IS NULL OR expires_at > NOW())
                    ORDER BY analysis_time DESC
                    LIMIT 1
                    """,
                    (symbol,),
                )
            row = cur.fetchone()
            if row:
                return AnalysisResult(
                    id=row[0],
                    symbol=row[1],
                    analysis_time=row[2],
                    decision=row[3],
                    confidence=float(row[4]),
                    risk_level=row[5],
                    provider_results=row[6],
                    consensus_method=row[7],
                    summary=row[8],
                    full_report=row[9],
                    triggered_by=row[10],
                    related_order_id=row[11],
                    account_type=row[12],
                    expires_at=row[13],
                )
            return None
    finally:
        conn.close()


def get_analysis_history(
    symbol: Optional[str] = None,
    account_type: Optional[str] = None,
    decision: Optional[str] = None,
    limit: int = 100,
) -> list[AnalysisResult]:
    """获取分析历史记录。"""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            conditions = []
            params = []

            if symbol:
                conditions.append("symbol = %s")
                params.append(symbol)
            if account_type:
                conditions.append("account_type = %s")
                params.append(account_type)
            if decision:
                conditions.append("decision = %s")
                params.append(decision)

            where_clause = " AND ".join(conditions) if conditions else "TRUE"

            cur.execute(
                f"""
                SELECT id, symbol, analysis_time, decision, confidence,
                       risk_level, provider_results, consensus_method,
                       summary, full_report, triggered_by, related_order_id,
                       account_type, expires_at
                FROM analysis_results
                WHERE {where_clause}
                ORDER BY analysis_time DESC
                LIMIT %s
                """,
                params + [limit],
            )
            rows = cur.fetchall()
            return [
                AnalysisResult(
                    id=row[0],
                    symbol=row[1],
                    analysis_time=row[2],
                    decision=row[3],
                    confidence=float(row[4]),
                    risk_level=row[5],
                    provider_results=row[6],
                    consensus_method=row[7],
                    summary=row[8],
                    full_report=row[9],
                    triggered_by=row[10],
                    related_order_id=row[11],
                    account_type=row[12],
                    expires_at=row[13],
                )
                for row in rows
            ]
    finally:
        conn.close()


def link_analysis_to_order(analysis_id: UUID, order_id: UUID) -> bool:
    """关联分析结果与订单。"""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE analysis_results
                SET related_order_id = %s
                WHERE id = %s
                """,
                (order_id, analysis_id),
            )
            conn.commit()
            return cur.rowcount > 0
    finally:
        conn.close()


def cleanup_expired_analysis(days: int = 90) -> int:
    """清理过期分析记录，返回删除数量。"""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cutoff = datetime.now(timezone.utc) - timedelta(days=days)
            cur.execute(
                """
                DELETE FROM analysis_results
                WHERE analysis_time < %s
                """,
                (cutoff,),
            )
            conn.commit()
            return cur.rowcount
    finally:
        conn.close()
