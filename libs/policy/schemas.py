from __future__ import annotations

from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class BrokerIBKR(BaseModel):
    gateway_host: str
    gateway_port: int


class BrokerConfig(BaseModel):
    paper: bool = True
    ibkr: Optional[BrokerIBKR] = None


class Account(BaseModel):
    id: str
    base_currency: str
    timezone: str
    broker: BrokerConfig


class DrawdownLimits(BaseModel):
    max_daily_pct: float
    max_weekly_pct: float
    hard_stop_pct: float


class Constraints(BaseModel):
    max_single_position_pct: float
    max_gross_exposure_pct: float
    max_net_exposure_pct: float


class BehavioralProfile(BaseModel):
    tendencies: List[str] = Field(default_factory=list)
    reminders: List[str] = Field(default_factory=list)


class DNA(BaseModel):
    horizon: str
    objectives: List[str] = Field(default_factory=list)
    drawdown_limits: DrawdownLimits
    constraints: Constraints
    behavioral_profile: BehavioralProfile


class RegimeRules(BaseModel):
    max_new_positions: Optional[int] = None
    reduce_gross_pct: Optional[float] = None
    liquidate_to_net_pct: Optional[float] = None


class RegimeMode(BaseModel):
    triggers: List[str] = Field(default_factory=list)
    rules: RegimeRules


class RiskPolicy(BaseModel):
    regime_modes: Dict[str, RegimeMode] = Field(default_factory=dict)


class TopupRule(BaseModel):
    """补仓限制规则 - 按资产类别设置频率和条件。"""

    asset_group: Literal["small_cap", "large_cap", "index", "etf", "crypto"]
    min_interval_days: int = 7  # 最小间隔天数
    max_times_per_week: Optional[int] = None  # 每周最多次数
    max_times_per_month: Optional[int] = None  # 每月最多次数
    min_deviation_pct: float = 5.0  # 最小偏离百分比才允许补仓
    max_position_multiple: float = 2.0  # 补仓后最大为原仓位的倍数


class AssetClassTopupRules(BaseModel):
    """资产类别补仓限制规则集合。"""

    enabled: bool = True
    rules: List[TopupRule] = Field(default_factory=list)
    symbol_to_asset_group: Dict[
        str, Literal["small_cap", "large_cap", "index", "etf", "crypto"]
    ] = Field(default_factory=dict)


class PretradeGate(BaseModel):
    required_inputs: List[str] = Field(default_factory=list)
    hard_blocks: List[str] = Field(default_factory=list)
    soft_blocks: List[str] = Field(default_factory=list)
    confirmations: List[str] = Field(default_factory=list)
    asset_class_topup_rules: Optional[AssetClassTopupRules] = None


class ExecutionSizing(BaseModel):
    base_pct: float
    max_pct: float


class ExecutionPlaybook(BaseModel):
    id: str
    mode: Literal["auto", "semi_auto", "suggest"]
    steps: List[str] = Field(default_factory=list)
    sizing: Optional[ExecutionSizing] = None
    notes: Optional[str] = None


class ExecutionPolicy(BaseModel):
    default_order_type: Literal["LMT", "MKT"]
    default_tif: Literal["DAY", "GTC"]
    max_slippage_bps: float
    allow_outside_rth: bool = False


class AuditScoring(BaseModel):
    weights: Dict[str, float] = Field(default_factory=dict)
    penalties: Dict[str, float] = Field(default_factory=dict)


class PosttradeAudit(BaseModel):
    log_fields: List[str] = Field(default_factory=list)
    scoring: AuditScoring


class LLMPolicy(BaseModel):
    preferred_provider: Optional[str] = None
    fallback_providers: List[str] = Field(default_factory=list)
    max_daily_usd: Optional[float] = None
    max_per_request_usd: Optional[float] = None
    min_cred_tier_for_llm: Optional[str] = None


class Policy(BaseModel):
    account: Account
    dna: DNA
    risk_policy: RiskPolicy
    pretrade_gate: PretradeGate
    execution_playbooks: Dict[str, ExecutionPlaybook] = Field(default_factory=dict)
    execution_policy: ExecutionPolicy
    posttrade_audit: PosttradeAudit
    llm_policy: Optional[LLMPolicy] = None
