from enum import Enum


class QualityFlag(str, Enum):
    WEAK_EVIDENCE = "weak_evidence"
    CONFLICTING_SOURCES = "conflicting_sources"
    DELAYED_MARKETDATA = "delayed_marketdata"
    MISSING_BENCHMARK = "missing_benchmark"
    LOW_LIQUIDITY = "low_liquidity"
    STALE_SNAPSHOT = "stale_snapshot"
    INSUFFICIENT_CRED_TIER = "insufficient_cred_tier"
    HIGH_VOL_REGIME = "high_vol_regime"
