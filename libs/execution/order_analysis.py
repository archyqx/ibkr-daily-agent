"""订单分析提醒服务 - 提交时自动触发 TradingAgents 分析。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Literal, Optional
from uuid import UUID, uuid4

from libs.db.analysis_repo import save_analysis
from libs.schemas.analysis import AnalysisResult
from libs.task_tracker.redis_store import RedisTaskStore


@dataclass
class OrderSubmission:
    """订单提交信息。"""

    order_id: UUID
    symbol: str
    side: Literal["buy", "sell"]
    quantity: float
    limit_price: float
    account_type: Optional[str] = None
    submitted_by: str = "user"


@dataclass
class AnalysisReminder:
    """分析提醒结果。"""

    order_id: UUID
    symbol: str
    analysis_required: bool
    existing_analysis: Optional[AnalysisResult] = None
    message: str = ""


def check_analysis_before_order(
    symbol: str,
    account_type: Optional[str] = None,
    max_age_minutes: int = 60,
) -> AnalysisReminder:
    """检查订单提交前是否需要分析。

    Returns:
        AnalysisReminder: 包含是否需要新分析、现有分析结果、提示信息
    """
    from libs.db.analysis_repo import get_latest_analysis

    # 查询该标的最新有效分析
    existing = get_latest_analysis(symbol=symbol, account_type=account_type)

    if existing is None:
        return AnalysisReminder(
            order_id=uuid4(),  # 临时ID
            symbol=symbol,
            analysis_required=True,
            existing_analysis=None,
            message=f"⚠️ {symbol} 尚无 AI 分析记录，建议先进行分析",
        )

    # 检查是否过期
    if existing.is_expired():
        return AnalysisReminder(
            order_id=uuid4(),
            symbol=symbol,
            analysis_required=True,
            existing_analysis=existing,
            message=f"⚠️ {symbol} 分析已过期（{existing.analysis_time.strftime('%H:%M')}），建议重新分析",
        )

    # 有有效分析，返回决策建议
    decision_icon = {
        "buy": "🟢",
        "sell": "🔴",
        "hold": "🟡",
    }.get(existing.decision, "⚪")

    return AnalysisReminder(
        order_id=uuid4(),
        symbol=symbol,
        analysis_required=False,
        existing_analysis=existing,
        message=f"{decision_icon} {symbol} 已有分析: {existing.decision.upper()} ({existing.confidence:.0%}置信度)",
    )


def submit_order_with_analysis(
    order: OrderSubmission,
    force_analysis: bool = False,
    auto_analyze: bool = True,
) -> dict:
    """提交订单并自动触发分析（如需要）。

    Args:
        order: 订单信息
        force_analysis: 强制重新分析（即使已有有效分析）
        auto_analyze: 无分析时是否自动触发

    Returns:
        dict: 包含订单状态、分析结果、提醒信息
    """
    result = {
        "order_id": str(order.order_id),
        "symbol": order.symbol,
        "analysis_triggered": False,
        "analysis_result": None,
        "reminder": None,
        "warnings": [],
    }

    # 1. 检查现有分析
    reminder = check_analysis_before_order(
        symbol=order.symbol,
        account_type=order.account_type,
    )
    result["reminder"] = reminder.message

    # 2. 判断是否需要新分析
    need_analysis = force_analysis or reminder.analysis_required

    if need_analysis and auto_analyze:
        # 3. 自动触发分析（异步）
        try:
            task_store = RedisTaskStore()
            task = task_store.create_task(
                task_type="analysis",
                symbol=order.symbol,
                account_type=order.account_type,
                triggered_by=f"order_{order.order_id}",
            )

            # 启动后台分析任务
            from concurrent.futures import ThreadPoolExecutor

            def run_analysis():
                try:
                    from libs.tradingagents_adapter.analyzer import (
                        TradingAgentsAnalyzer,
                    )

                    analyzer = TradingAgentsAnalyzer(llm_provider="openai")
                    raw_result = analyzer.analyze(
                        ticker=order.symbol,
                        date=datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                    )

                    # 转换为标准格式并保存
                    analysis = AnalysisResult.from_raw_analysis(
                        symbol=order.symbol,
                        raw_result=raw_result,
                        triggered_by=f"auto_order_{order.order_id}",
                        account_type=order.account_type,
                    )
                    analysis_id = save_analysis(analysis)

                    # 关联到订单
                    from libs.db.analysis_repo import link_analysis_to_order

                    link_analysis_to_order(analysis_id, order.order_id)

                    # 更新任务状态
                    task_store.update_task(
                        task_id=task.task_id,
                        status="completed",
                        progress_pct=100.0,
                        result_summary={
                            "decision": analysis.decision,
                            "confidence": analysis.confidence,
                        },
                    )

                except Exception as e:
                    task_store.update_task(
                        task_id=task.task_id,
                        status="failed",
                        error_message=str(e),
                    )

            # 在后台线程执行
            executor = ThreadPoolExecutor(max_workers=1)
            executor.submit(run_analysis)
            executor.shutdown(wait=False)

            result["analysis_triggered"] = True
            result["message"] = (
                f"✅ 订单已提交，AI 分析任务已创建（任务ID: {task.task_id}）"
            )

        except Exception as e:
            result["warnings"].append(f"自动分析启动失败: {e}")
            result["message"] = "⚠️ 订单已提交，但自动分析启动失败"

    elif reminder.existing_analysis:
        # 4. 使用现有分析
        result["analysis_result"] = {
            "decision": reminder.existing_analysis.decision,
            "confidence": reminder.existing_analysis.confidence,
            "risk_level": reminder.existing_analysis.risk_level,
            "summary": reminder.existing_analysis.summary,
        }
        result["message"] = (
            f"✅ 订单已提交，基于现有 AI 分析: {reminder.existing_analysis.decision.upper()}"
        )

    else:
        result["message"] = "✅ 订单已提交（无 AI 分析）"

    return result


def get_order_analysis_status(order_id: UUID) -> Optional[dict]:
    """获取订单关联的分析状态。"""
    from libs.db.analysis_repo import get_analysis_history

    # 查询与该订单关联的分析
    analyses = get_analysis_history(limit=100)

    for analysis in analyses:
        if analysis.related_order_id == order_id:
            return {
                "analysis_id": str(analysis.id),
                "symbol": analysis.symbol,
                "decision": analysis.decision,
                "confidence": analysis.confidence,
                "status": "completed",
                "analyzed_at": analysis.analysis_time.isoformat(),
            }

    return None


def render_analysis_badge(analysis: Optional[AnalysisResult]) -> str:
    """渲染分析状态徽章。"""
    if analysis is None:
        return "⚠️ 未分析"

    if analysis.is_expired():
        return f"🟡 {analysis.decision.upper()} (已过期)"

    icons = {
        "buy": "🟢",
        "sell": "🔴",
        "hold": "🟡",
    }
    icon = icons.get(analysis.decision, "⚪")

    return f"{icon} {analysis.decision.upper()} ({analysis.confidence:.0%})"
