#!/bin/bash
# IB Gateway 启动脚本

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
IBG_DIR="${SCRIPT_DIR}/ibgateway"
LOG_DIR="${IBG_DIR}/logs"
CONFIG_DIR="${IBG_DIR}/config"

# 创建必要目录
mkdir -p "${LOG_DIR}" "${CONFIG_DIR}"

# 默认配置
IBG_USER="${IBG_USER:-}"
IBG_PASSWORD="${IBG_PASSWORD:-}"
IBG_TRADING_MODE="${IBG_TRADING_MODE:-paper}"  # paper 或 live
IBG_API_PORT="${IBG_API_PORT:-4002}"
IBG_API_HOST="${IBG_API_HOST:-127.0.0.1}"

echo "=========================================="
echo "IB Gateway 启动脚本"
echo "=========================================="
echo "交易模式：${IBG_TRADING_MODE}"
echo "API 端口：${IBG_API_PORT}"
echo "API 主机：${IBG_API_HOST}"
echo "=========================================="

# 检查是否已配置账号
if [ -z "${IBG_USER}" ] || [ -z "${IBG_PASSWORD}" ]; then
    echo ""
    echo "⚠️  未配置 IBKR 账号信息"
    echo ""
    echo "请设置以下环境变量："
    echo "  export IBG_USER='你的 IBKR 用户名'"
    echo "  export IBG_PASSWORD='你的 IBKR 密码'"
    echo ""
    echo "或者编辑配置文件："
    echo "  ${CONFIG_DIR}/ibg.env"
    echo ""
    echo "加载配置文件："
    echo "  source ${CONFIG_DIR}/ibg.env"
    echo ""
fi

# 检查是否有配置文件，有则加载
if [ -f "${CONFIG_DIR}/ibg.env" ]; then
    echo "加载配置文件：${CONFIG_DIR}/ibg.env"
    source "${CONFIG_DIR}/ibg.env"
fi

# 启动 IB Gateway
echo ""
echo "🚀 启动 IB Gateway..."
echo ""

cd "${IBG_DIR}"

# 使用 nohup 后台运行
nohup ./ibgateway \
    --trading-mode="${IBG_TRADING_MODE}" \
    --api-port="${IBG_API_PORT}" \
    --api-host="${IBG_API_HOST}" \
    > "${LOG_DIR}/ibgateway.log" 2>&1 &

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
