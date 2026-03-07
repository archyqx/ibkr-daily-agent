#!/bin/bash
# IB Gateway 启动脚本

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
IBG_DIR="${IBG_DIR:-/home/coral/ibgateway}"
LOG_DIR="${IBG_DIR}/logs"
CONFIG_FILE="${PROJECT_ROOT}/configs/ibg.env"
ENV_FILE="${PROJECT_ROOT}/.env"
PROC_PATTERN="${IBG_DIR}/ibgateway"

# 创建必要目录
mkdir -p "${LOG_DIR}"

if [ -f "${ENV_FILE}" ]; then
    set -a
    source <(tr -d '\r' < "${ENV_FILE}")
    set +a
fi

if [ -f "${CONFIG_FILE}" ]; then
    echo "加载配置文件：${CONFIG_FILE}"
    set -a
    source <(tr -d '\r' < "${CONFIG_FILE}")
    set +a
fi

IBG_USER="${IBG_USER:-}"
IBG_PASSWORD="${IBG_PASSWORD:-}"
IBG_TRADING_MODE="${IBG_TRADING_MODE:-${IBKR_MODE:-paper}}"
if [ -z "${IBG_API_PORT:-}" ]; then
    if [ "${IBG_TRADING_MODE}" = "paper" ]; then
        IBG_API_PORT="4001"
    else
        IBG_API_PORT="4002"
    fi
fi
IBG_API_HOST="${IBG_API_HOST:-${IBKR_GATEWAY_HOST:-127.0.0.1}}"

echo "=========================================="
echo "IB Gateway 启动脚本"
echo "=========================================="
echo "交易模式：${IBG_TRADING_MODE}"
echo "API 端口：${IBG_API_PORT}"
echo "API 主机：${IBG_API_HOST}"
echo "=========================================="

if [ ! -x "${IBG_DIR}/ibgateway" ]; then
    echo "❌ 未找到可执行文件：${IBG_DIR}/ibgateway"
    echo "请先安装 IB Gateway，或通过 IBG_DIR 指定安装目录。"
    exit 1
fi

if pgrep -f "${PROC_PATTERN}" >/dev/null 2>&1; then
    echo "ℹ️  IB Gateway 已在运行。"
    echo "如需重启，请先执行：./scripts/ibgateway-stop.sh"
    exit 0
fi

if [ -z "${IBG_USER}" ] || [ -z "${IBG_PASSWORD}" ]; then
    echo ""
    echo "⚠️  未配置 IBKR 账号信息，后续需要在登录窗口手动输入"
    echo ""
    echo "请设置以下环境变量："
    echo "  export IBG_USER='你的 IBKR 用户名'"
    echo "  export IBG_PASSWORD='你的 IBKR 密码'"
    echo ""
    echo "或者编辑配置文件："
    echo "  ${CONFIG_FILE}"
    echo ""
    echo "加载配置文件："
    echo "  source ${CONFIG_FILE}"
    echo ""
fi

# 启动 IB Gateway
echo ""
echo "🚀 启动 IB Gateway..."
echo ""

# 使用 nohup 后台运行
nohup "${IBG_DIR}/ibgateway" > "${LOG_DIR}/ibgateway.log" 2>&1 &

IBG_PID=$!
echo "IB Gateway 已启动 (PID: ${IBG_PID})"
echo "日志文件：${LOG_DIR}/ibgateway.log"
echo ""

# 等待启动完成
echo "等待 IB Gateway 启动..."
sleep 10

# 检查进程是否还在运行
if ps -p ${IBG_PID} > /dev/null; then
    echo "✅ IB Gateway 启动成功！"
    echo ""
    echo "连接信息："
    echo "  主机：${IBG_API_HOST}"
    echo "  端口：${IBG_API_PORT}"
    echo ""
    echo "停止命令："
    echo "  ./scripts/ibgateway-stop.sh"
    echo ""
    echo "状态检查："
    echo "  ./scripts/ibgateway-status.sh"
else
    echo "❌ IB Gateway 启动失败，请查看日志："
    tail -50 "${LOG_DIR}/ibgateway.log"
    exit 1
fi
