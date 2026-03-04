"""Gate 评估与 Post-Trade 审计数据模型。"""

from datetime import datetime, timezone
from typing import Literal, Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class GateEvaluation(BaseModel):
    """Gate 评估记录 - 交易前合规检查结果。"""

    gate_id: UUID = Field(default_factory=uuid4)
    policy_version: str  # 策略版本（如 v0.1.2）
    account_id: str  # 账户 ID
    symbol: str  # 标的代码
    side: Literal["buy", "sell"]  # 买卖方向
    quantity: float  # 数量
    notional: float  # 名义金额

    # 检查结果
    passed: bool  # 是否通过
    hard_blocks: list[str] = Field(default_factory=list)  # 硬阻断
    soft_blocks: list[str] = Field(default_factory=list)  # 软阻断

    # 执行模式
    mode: Literal["normal", "defensive", "de_risk"] = "normal"

    # 时间戳
    triggered_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    class Config:
        arbitrary_types_allowed = True


class PostTradeAudit(BaseModel):
    """Post-Trade 审计记录 - 交易后合规复检。"""

    audit_id: UUID = Field(default_factory=uuid4)
    order_id: UUID  # 订单 ID
    symbol: str  # 标的代码
    side: Literal["buy", "sell"]  # 买卖方向
    quantity: float  # 数量
    price: float  # 成交价
    executed_at: datetime  # 成交时间

    # 复检项目
    gross_exposure_ok: bool = True  # 总暴露检查
    net_exposure_ok: bool = True  # 净暴露检查
    position_limit_ok: bool = True  # 持仓限制检查
    earnings_window_ok: bool = True  # 财报窗口检查

    # 异常检测
    is_anomaly: bool = False
    anomaly_reasons: list[str] = Field(default_factory=list)

    # 纪律评分
    discipline_score: float = Field(ge=0.0, le=1.0, default=1.0)
    emotion_tag: Optional[str] = None  # 情绪标签（如 chase_high, falling_knife）

    # 规则违反
    rule_violations: list[str] = Field(default_factory=list)

    # 时间戳
    scanned_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    class Config:
        arbitrary_types_allowed = True


class TradeAuditSummary(BaseModel):
    """交易审计摘要 - 用于报告生成。"""

    period_start: datetime
    period_end: datetime
    total_trades: int
    passed_trades: int
    failed_trades: int
    anomaly_trades: int

    # 平均纪律评分
    avg_discipline_score: float

    # 常见违规
    top_violations: list[tuple[str, int]]  # (违规类型，次数)

    # 账户维度
    account_id: str
