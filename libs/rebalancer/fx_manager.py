"""外汇管理 — 换汇分批与区间判定。"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class FxCommission:
    """换汇手续费结果。"""

    amount_usd: float
    commission_rate: float
    commission_fixed: float
    rate_fee: float
    fixed_fee: float
    total_fee: float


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


def calculate_fx_commission(
    amount_usd: float,
    commission_rate: float = 0.001,
    commission_fixed: float = 2.0,
) -> FxCommission:
    """计算换汇手续费。

    Args:
        amount_usd: 换汇金额（USD）
        commission_rate: 手续费率（默认 0.1%）
        commission_fixed: 固定手续费（默认 2 USD）

    Returns:
        FxCommission 包含各项费用明细
    """
    rate_fee = amount_usd * commission_rate
    total_fee = rate_fee + commission_fixed
    return FxCommission(
        amount_usd=amount_usd,
        commission_rate=commission_rate,
        commission_fixed=commission_fixed,
        rate_fee=round(rate_fee, 4),
        fixed_fee=commission_fixed,
        total_fee=round(total_fee, 4),
    )
