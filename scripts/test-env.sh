#!/bin/bash
# 环境验证测试脚本

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "${SCRIPT_DIR}")"

echo "=========================================="
echo "IBKR Daily Agent 环境验证"
echo "=========================================="
echo ""

# 颜色定义
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# 测试函数
test_command() {
    local name=$1
    local cmd=$2
    
    echo -n "测试 ${name}... "
    if eval $cmd > /dev/null 2>&1; then
        echo -e "${GREEN}✅ 通过${NC}"
        return 0
    else
        echo -e "${RED}❌ 失败${NC}"
        return 1
    fi
}

# 计数器
PASSED=0
FAILED=0

# 1. 检查 IB Gateway
echo "1️⃣  IB Gateway 检查"
echo "----------------------------------------"

if [ -f "/home/coral/ibgateway/ibgateway" ]; then
    echo -e "${GREEN}✅ IB Gateway 已安装 (/home/coral/ibgateway)${NC}"
    PASSED=$((PASSED + 1))
else
    echo -e "${RED}❌ IB Gateway 未找到${NC}"
    FAILED=$((FAILED + 1))
fi

if [ -f "${PROJECT_ROOT}/configs/ibg.env" ]; then
    echo -e "${GREEN}✅ IB Gateway 配置文件存在${NC}"
    PASSED=$((PASSED + 1))
else
    echo -e "${YELLOW}⚠️  IB Gateway 配置文件不存在（请复制 configs/ibg.env.example）${NC}"
fi

if pgrep -f "ibgateway" > /dev/null; then
    echo -e "${GREEN}✅ IB Gateway 正在运行${NC}"
    PASSED=$((PASSED + 1))
else
    echo -e "${YELLOW}⚠️  IB Gateway 未运行${NC}"
fi

echo ""

# 2. 检查 OpenBB 环境
echo "2️⃣  OpenBB 环境检查"
echo "----------------------------------------"

OPENBB_VENV="${PROJECT_ROOT}/.venvs/openbb/.venv/bin/python"

if [ -f "${OPENBB_VENV}" ]; then
    echo -e "${GREEN}✅ OpenBB 虚拟环境存在${NC}"
    PASSED=$((PASSED + 1))
    
    if test_command "OpenBB 导入" "${OPENBB_VENV} -c 'import openbb'"; then
        PASSED=$((PASSED + 1))
    else
        FAILED=$((FAILED + 1))
    fi
    
    if test_command "OpenBB 版本检查" "${OPENBB_VENV} -c 'import openbb; print(openbb.__version__ if hasattr(openbb, \"__version__\") else \"installed\")'"; then
        PASSED=$((PASSED + 1))
    else
        FAILED=$((FAILED + 1))
    fi
else
    echo -e "${RED}❌ OpenBB 虚拟环境不存在${NC}"
    FAILED=$((FAILED + 1))
fi

echo ""

# 3. 检查 TradingAgents 环境
echo "3️⃣  TradingAgents 环境检查"
echo "----------------------------------------"

TA_VENV="${PROJECT_ROOT}/.venvs/tradingagents/.venv/bin/python"

if [ -f "${TA_VENV}" ]; then
    echo -e "${GREEN}✅ TradingAgents 虚拟环境存在${NC}"
    PASSED=$((PASSED + 1))
    
    if test_command "TradingAgents 导入" "${TA_VENV} -c 'import tradingagents'"; then
        PASSED=$((PASSED + 1))
    else
        FAILED=$((FAILED + 1))
    fi
else
    echo -e "${RED}❌ TradingAgents 虚拟环境不存在${NC}"
    FAILED=$((FAILED + 1))
fi

echo ""

# 4. 检查项目主环境
echo "4️⃣  项目主环境检查"
echo "----------------------------------------"

MAIN_VENV="${PROJECT_ROOT}/.venvs/ibkr-daily/.venv/bin/python"

if [ -f "${MAIN_VENV}" ]; then
    echo -e "${GREEN}✅ 项目主虚拟环境存在${NC}"
    PASSED=$((PASSED + 1))
else
    echo -e "${RED}❌ 项目主虚拟环境不存在${NC}"
    FAILED=$((FAILED + 1))
fi

echo ""

# 5. 检查基础设施
echo "5️⃣  基础设施检查"
echo "----------------------------------------"

if command -v docker &> /dev/null; then
    echo -e "${GREEN}✅ Docker 已安装${NC}"
    PASSED=$((PASSED + 1))
else
    echo -e "${YELLOW}⚠️  Docker 未安装${NC}"
fi

if command -v redis-cli &> /dev/null && redis-cli ping &> /dev/null; then
    echo -e "${GREEN}✅ Redis 可连接${NC}"
    PASSED=$((PASSED + 1))
else
    echo -e "${YELLOW}⚠️  Redis 不可用${NC}"
fi

echo ""

# 6. 检查配置文件
echo "6️⃣  配置文件检查"
echo "----------------------------------------"

if [ -f "${PROJECT_ROOT}/.env" ]; then
    echo -e "${GREEN}✅ .env 文件存在${NC}"
    PASSED=$((PASSED + 1))
else
    echo -e "${YELLOW}⚠️  .env 文件不存在（请复制 .env.example）${NC}"
fi

if [ -f "${PROJECT_ROOT}/configs/account_dna.yaml" ]; then
    echo -e "${GREEN}✅ account_dna.yaml 存在${NC}"
    PASSED=$((PASSED + 1))
else
    echo -e "${RED}❌ account_dna.yaml 不存在${NC}"
    FAILED=$((FAILED + 1))
fi

echo ""

# 总结
echo "=========================================="
echo "测试结果汇总"
echo "=========================================="
echo -e "通过：${GREEN}${PASSED}${NC}"
echo -e "失败：${RED}${FAILED}${NC}"
echo ""

if [ ${FAILED} -eq 0 ]; then
    echo -e "${GREEN}🎉 所有检查通过！${NC}"
    echo ""
    echo "下一步："
    echo "1. 配置 IB Gateway 账号：vim configs/ibg.env"
    echo "2. 启动 IB Gateway: ./scripts/ibgateway-start.sh"
    echo "3. 启动 Dashboard: streamlit run services/dashboard/app.py"
    exit 0
else
    echo -e "${RED}⚠️  部分检查失败，请查看上方输出${NC}"
    echo ""
    echo "修复建议："
    echo "- IB Gateway 未安装：已从 /home/coral/ibgateway/ 安装"
    echo "- 配置文件缺失：cp configs/ibg.env.example configs/ibg.env"
    echo "- 环境未激活：source .venvs/<env>/.venv/bin/activate"
    exit 1
fi
