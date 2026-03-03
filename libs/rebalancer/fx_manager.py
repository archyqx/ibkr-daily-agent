"""外汇管理 — 换汇分批与区间判定。"""

from __future__ import annotations


def plan_fx_tranches(
    total_usd: float, usdcny: float, low: float, high: float, tranche_ratio: float
) -> list[float]:
    """规划换汇批次。

    仅当汇率在 [low, high] 区间内才产生换汇计划，
    每批金额为 total_usd * tranche_ratio。
    """
    if total_usd <= 0:
        return []
    if not (low <= usdcny <= high):
        return []
    return [round(total_usd * tranche_ratio, 2)]
