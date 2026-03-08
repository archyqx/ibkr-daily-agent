"""系统健康检查服务。"""

from __future__ import annotations

import socket
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

import redis


@dataclass
class HealthStatus:
    """组件健康状态。"""

    name: str
    status: str  # healthy / degraded / unhealthy
    latency_ms: float
    message: str
    last_checked: datetime


@dataclass
class SystemHealth:
    """系统整体健康状态。"""

    overall: str  # healthy / degraded / unhealthy
    components: list[HealthStatus]
    checked_at: datetime


def check_ibkr_connection(
    host: str = "127.0.0.1", port: int = 4002, timeout: float = 2.0
) -> HealthStatus:
    """检查 IBKR Gateway/TWS 连接状态。"""
    start = datetime.now(timezone.utc)
    try:
        # 尝试建立 socket 连接
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        result = sock.connect_ex((host, port))
        sock.close()

        end = datetime.now(timezone.utc)
        latency = (end - start).total_seconds() * 1000

        if result == 0:
            return HealthStatus(
                name="IBKR Gateway",
                status="healthy",
                latency_ms=latency,
                message=f"Connected to {host}:{port}",
                last_checked=end,
            )
        else:
            return HealthStatus(
                name="IBKR Gateway",
                status="unhealthy",
                latency_ms=latency,
                message=f"Cannot connect to {host}:{port} (code: {result})",
                last_checked=end,
            )
    except Exception as e:
        end = datetime.now(timezone.utc)
        return HealthStatus(
            name="IBKR Gateway",
            status="unhealthy",
            latency_ms=(end - start).total_seconds() * 1000,
            message=f"Error: {str(e)}",
            last_checked=end,
        )


def check_openbb_connection() -> HealthStatus:
    """检查 OpenBB 平台可用性。"""
    start = datetime.now(timezone.utc)
    try:
        from libs.data_services_domain.openbb_adapter import OpenBBAdapter

        adapter = OpenBBAdapter()
        # 尝试获取 SPY 数据作为健康检查
        data = adapter.get_historical_price(symbol="SPY", start_date="2026-02-01")

        end = datetime.now(timezone.utc)
        latency = (end - start).total_seconds() * 1000

        if data and len(data) > 0:
            return HealthStatus(
                name="OpenBB Platform",
                status="healthy",
                latency_ms=latency,
                message=f"Data available, latest: ${data[-1].get('close', 'N/A')}",
                last_checked=end,
            )
        else:
            return HealthStatus(
                name="OpenBB Platform",
                status="degraded",
                latency_ms=latency,
                message="Connected but no data returned",
                last_checked=end,
            )
    except Exception as e:
        end = datetime.now(timezone.utc)
        return HealthStatus(
            name="OpenBB Platform",
            status="unhealthy",
            latency_ms=(end - start).total_seconds() * 1000,
            message=f"Error: {str(e)}",
            last_checked=end,
        )


def check_tradingagents_connection() -> HealthStatus:
    """检查 TradingAgents 可用性。"""
    start = datetime.now(timezone.utc)
    try:
        import importlib.util

        spec = importlib.util.find_spec("tradingagents")
        if spec is None:
            end = datetime.now(timezone.utc)
            return HealthStatus(
                name="TradingAgents",
                status="unhealthy",
                latency_ms=(end - start).total_seconds() * 1000,
                message="Package not installed",
                last_checked=end,
            )

        # 尝试导入并实例化 analyzer
        from libs.tradingagents_adapter.analyzer import TradingAgentsAnalyzer

        analyzer = TradingAgentsAnalyzer(llm_provider="openai")

        end = datetime.now(timezone.utc)
        latency = (end - start).total_seconds() * 1000

        return HealthStatus(
            name="TradingAgents",
            status="healthy",
            latency_ms=latency,
            message="Package loaded successfully",
            last_checked=end,
        )
    except Exception as e:
        end = datetime.now(timezone.utc)
        return HealthStatus(
            name="TradingAgents",
            status="unhealthy",
            latency_ms=(end - start).total_seconds() * 1000,
            message=f"Error: {str(e)}",
            last_checked=end,
        )


def check_redis_connection(host: str = "localhost", port: int = 6379) -> HealthStatus:
    """检查 Redis 连接状态（包括内存使用）。"""
    start = datetime.now(timezone.utc)
    try:
        r = redis.Redis(host=host, port=port, socket_connect_timeout=2)
        r.ping()

        # 获取内存使用信息
        info = r.info("memory")
        used_memory = info.get("used_memory_human", "N/A")
        used_memory_peak = info.get("used_memory_peak_human", "N/A")

        end = datetime.now(timezone.utc)
        latency = (end - start).total_seconds() * 1000

        return HealthStatus(
            name="Redis Cache",
            status="healthy",
            latency_ms=latency,
            message=f"Connected to {host}:{port} | Memory: {used_memory} (Peak: {used_memory_peak})",
            last_checked=end,
        )
    except Exception as e:
        end = datetime.now(timezone.utc)
        return HealthStatus(
            name="Redis Cache",
            status="unhealthy",
            latency_ms=(end - start).total_seconds() * 1000,
            message=f"Error: {str(e)}",
            last_checked=end,
        )


def check_postgres_connection() -> HealthStatus:
    """检查 PostgreSQL 连接状态（包括连接数）。"""
    start = datetime.now(timezone.utc)
    try:
        from libs.db.connection import get_connection

        with get_connection() as conn:
            with conn.cursor() as cur:
                # 检查连接并获取活跃连接数
                cur.execute("""
                    SELECT 
                        COUNT(*) as total_connections,
                        COUNT(*) FILTER (WHERE state = 'active') as active_connections
                    FROM pg_stat_activity
                    WHERE datname = current_database()
                """)
                row = cur.fetchone()
                total_connections = row[0] if row else 0
                active_connections = row[1] if row else 0

        end = datetime.now(timezone.utc)
        latency = (end - start).total_seconds() * 1000

        return HealthStatus(
            name="PostgreSQL",
            status="healthy",
            latency_ms=latency,
            message=f"Connected ({active_connections}/{total_connections} active)",
            last_checked=end,
            # 额外信息（通过 message 传递）
        )
    except Exception as e:
        end = datetime.now(timezone.utc)
        return HealthStatus(
            name="PostgreSQL",
            status="unhealthy",
            latency_ms=(end - start).total_seconds() * 1000,
            message=f"Error: {str(e)}",
            last_checked=end,
        )


def get_system_health() -> SystemHealth:
    """获取完整系统健康状态。"""
    from libs.settings import get_settings

    settings = get_settings()

    components = [
        check_ibkr_connection(
            host=settings.ibkr_gateway_host,
            port=settings.ibkr_gateway_port_auto,
        ),
        check_openbb_connection(),
        check_tradingagents_connection(),
        check_redis_connection(),
        check_postgres_connection(),
    ]

    # 计算总体状态
    unhealthy_count = sum(1 for c in components if c.status == "unhealthy")
    degraded_count = sum(1 for c in components if c.status == "degraded")

    if unhealthy_count > 0:
        overall = "unhealthy"
    elif degraded_count > 0:
        overall = "degraded"
    else:
        overall = "healthy"

    return SystemHealth(
        overall=overall,
        components=components,
        checked_at=datetime.now(timezone.utc),
    )


def format_health_for_display(health: SystemHealth) -> dict[str, str]:
    """格式化健康状态为 Dashboard 显示格式。"""
    icons = {
        "healthy": "🟢",
        "degraded": "🟡",
        "unhealthy": "🔴",
    }

    result = {}
    for comp in health.components:
        icon = icons.get(comp.status, "⚪")
        result[comp.name] = f"{icon} {comp.name.split()[0]}"

    return result
