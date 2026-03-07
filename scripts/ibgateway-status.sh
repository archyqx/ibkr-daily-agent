#!/bin/bash
# IB Gateway 状态检查脚本

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
ENV_FILE="${PROJECT_ROOT}/.env"
CONFIG_FILE="${PROJECT_ROOT}/configs/ibg.env"

if [ -f "${ENV_FILE}" ]; then
    set -a
    source <(tr -d '\r' < "${ENV_FILE}")
    set +a
fi

if [ -f "${CONFIG_FILE}" ]; then
    set -a
    source <(tr -d '\r' < "${CONFIG_FILE}")
    set +a
fi

IBG_TRADING_MODE="${IBG_TRADING_MODE:-${IBKR_MODE:-paper}}"
if [ -z "${IBG_API_PORT:-}" ]; then
    if [ "${IBG_TRADING_MODE}" = "paper" ]; then
        IBG_API_PORT="4001"
    else
        IBG_API_PORT="4002"
    fi
fi
IBG_API_HOST="${IBG_API_HOST:-${IBKR_GATEWAY_HOST:-127.0.0.1}}"
IBG_DIR="${IBG_DIR:-/home/coral/ibgateway}"
PROC_PATTERN="${IBG_DIR}/ibgateway"

echo "=========================================="
echo "IB Gateway 状态检查"
echo "=========================================="
echo ""

# 检查进程
IBG_PIDS=$(pgrep -f "${PROC_PATTERN}" || true)

if [ -z "${IBG_PIDS}" ]; then
    echo "❌ IB Gateway 未运行"
    echo ""
    echo "启动命令："
    echo "  ./scripts/ibgateway-start.sh"
    exit 1
else
    echo "✅ IB Gateway 正在运行"
    echo ""
    echo "进程 ID: ${IBG_PIDS}"
fi

# 检查 API 端口
echo ""
echo "检查 API 端口 ${IBG_API_PORT}..."
if netstat -tuln 2>/dev/null | grep -q ":${IBG_API_PORT}" || ss -tuln 2>/dev/null | grep -q ":${IBG_API_PORT}"; then
    echo "✅ 端口 ${IBG_API_PORT} 正在监听"
else
    echo "⚠️  端口 ${IBG_API_PORT} 未监听（可能正在启动）"
fi

# 检查 CPU 和内存使用
echo ""
echo "资源使用："
ps -p ${IBG_PIDS} -o pid,pcpu,pmem,etime,cmd 2>/dev/null || true

echo ""
echo "=========================================="
echo "连接信息"
echo "=========================================="
echo "主机：${IBG_API_HOST}"
echo "端口：${IBG_API_PORT}"
echo ""
echo "在 Dashboard 中配置："
echo "  IBKR_GATEWAY_HOST=${IBG_API_HOST}"
echo "  IBKR_GATEWAY_PORT=${IBG_API_PORT}"
