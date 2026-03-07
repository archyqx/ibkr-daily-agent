#!/bin/bash
# IB Gateway 停止脚本

set -e

echo "=========================================="
echo "停止 IB Gateway"
echo "=========================================="

IBG_DIR="${IBG_DIR:-/home/coral/ibgateway}"
PROC_PATTERN="${IBG_DIR}/ibgateway"

# 查找 IB Gateway 进程
IBG_PIDS=$(pgrep -f "${PROC_PATTERN}" || true)

if [ -z "${IBG_PIDS}" ]; then
    echo "ℹ️  IB Gateway 未运行"
    exit 0
fi

echo "找到以下 IB Gateway 进程："
echo "${IBG_PIDS}"
echo ""

# 发送 SIGTERM 信号
echo "正在停止 IB Gateway..."
for pid in ${IBG_PIDS}; do
    echo "  停止进程 ${pid}..."
    kill -15 "${pid}" 2>/dev/null || true
done

# 等待进程结束
echo "等待进程退出..."
sleep 5

# 检查是否还有进程在运行
REMAINING_PIDS=$(pgrep -f "${PROC_PATTERN}" || true)
if [ -n "${REMAINING_PIDS}" ]; then
    echo "⚠️  以下进程仍未停止，强制终止..."
    for pid in ${REMAINING_PIDS}; do
        echo "  强制终止 ${pid}..."
        kill -9 "${pid}" 2>/dev/null || true
    done
fi

echo ""
echo "✅ IB Gateway 已停止"
