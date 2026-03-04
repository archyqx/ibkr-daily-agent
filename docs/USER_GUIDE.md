# IBKR Daily Agent 完整使用指南

> 📖 从配置到生产环境的完整操作手册

---

## 📋 目录

1. [快速开始（5分钟启动）](#-快速开始)
2. [详细配置说明](#-详细配置说明)
3. [功能测试清单](#-功能测试清单)
4. [模拟盘 vs 实盘](#-模拟盘-vs-实盘)
5. [IBKR Gateway 保活指南](#-ibkr-gateway-保活指南)
6. [常见问题排查](#-常见问题排查)

---

## 🚀 快速开始

### 第一步：安装依赖软件

| 软件 | 下载链接 | 说明 |
|------|---------|------|
| Docker Desktop | https://www.docker.com/products/docker-desktop/ | 运行数据库和服务 |
| IB Gateway | https://www.interactivebrokers.com/en/index.php?f=16457 | **推荐**，比 TWS 更轻量 |
| Git | https://git-scm.com/downloads | 克隆代码仓库 |

### 第二步：获取代码并启动

```bash
# 克隆仓库
git clone https://github.com/archyqx/ibkr-daily-agent.git
cd ibkr-daily-agent

# 复制环境配置模板
cp .env.example .env

# 启动基础设施（PostgreSQL + Redis）
docker compose -f docker-compose-data.yml up -d

# 等待 30 秒初始化
sleep 30

# 运行数据库迁移
python -m apps.console.migrate_db

# 启动 Dashboard
source .venv/bin/activate
streamlit run services/dashboard/app.py --server.port=8501
```

### 第三步：访问 Dashboard

打开浏览器访问：http://localhost:8501

---

## ⚙️ 详细配置说明

### 1. IBKR 连接配置

**文件**：`.env`

```bash
# IBKR 模式（先用 paper 测试！）
IBKR_MODE=paper                    # paper 或 live
IBKR_ACCOUNT_ID=your_account_id    # 你的账户ID，如 DU1234567
IBKR_GATEWAY_HOST=127.0.0.1       # Gateway 地址
IBKR_GATEWAY_PORT=4002            # Gateway 端口
IBKR_CLIENT_ID=1                  # 客户端ID（多个客户端需不同）
```

**IB Gateway 设置步骤**：

1. 启动 IB Gateway，登录 Paper Trading 账户
2. 点击菜单：`Edit` → `Global Configuration`
3. 左侧选择：`API` → `Settings`
4. 勾选：✅ `Enable ActiveX and Socket Clients`
5. 设置：`Socket port` = `4002`
6. **取消勾选**：❌ `Allow connections from localhost only`（如果用 Docker）
7. 点击 `Apply` 保存

### 2. LLM Provider 配置

**文件**：`configs/account_dna.yaml`

```yaml
tradingagents:
  enabled: true
  llm_provider: openai              # openai / anthropic / gemini / deepseek
  timeout_seconds: 240
  
api_services:
  tradingagents:
    providers:
      - name: "openai_primary"
        provider: "openai"
        model: "gpt-4o"
        api_key_ref: "OPENAI_API_KEY"   # 环境变量名
        weight: 0.5
        enabled: true
```

**环境变量**（`.env`）：

```bash
# OpenAI（推荐）
OPENAI_API_KEY=sk-your-key-here

# Anthropic Claude（备选）
ANTHROPIC_API_KEY=sk-ant-your-key

# Google Gemini（备选）
GEMINI_API_KEY=your-gemini-key
```

**获取 API Key**：
- OpenAI: https://platform.openai.com/api-keys
- Anthropic: https://console.anthropic.com/settings/keys
- Google: https://makersuite.google.com/app/apikey

### 3. 邮件通知配置（可选）

**文件**：`configs/account_dna.yaml`

```yaml
scheduled_email:
  enabled: true
  recipients:
    - your-email@example.com
  format: HTML
  smtp_host: smtp.gmail.com         # Gmail 示例
  smtp_port: 587
  smtp_secure: true
  smtp_user: your-email@gmail.com
  smtp_password: your-app-password   # Gmail 应用专用密码
```

**Gmail 设置**：
1. 开启两步验证：https://myaccount.google.com/security
2. 生成应用专用密码：https://myaccount.google.com/apppasswords
3. 选择应用：Mail → 设备：Other → 生成密码
4. 将生成的 16 位密码填入配置

### 4. FRED 宏观数据（可选）

**文件**：`configs/account_dna.yaml`

```yaml
api_services:
  fred:
    enabled: true
    api_key: your-fred-api-key
    series:
      - DGS10      # 10年期国债收益率
      - UNRATE     # 失业率
      - VIXCLS     # VIX 波动率指数
```

**获取 FRED API Key**：https://fred.stlouisfed.org/docs/api/api_key.html

---

## ✅ 功能测试清单

### 基础连接测试

```bash
# 1. 检查 Docker 容器
docker ps
# 应该看到 ibkr_postgres 和 ibkr_redis

# 2. 检查数据库连接
python -c "from libs.db.connection import get_connection; conn = get_connection(); print('✅ DB OK')"

# 3. 检查 Redis 连接
python -c "import redis; r = redis.Redis(); r.ping(); print('✅ Redis OK')"

# 4. 检查 IBKR 连接（需先启动 Gateway）
python -c "
from libs.broker.ibkr_adapter import IBKRAdapter
adapter = IBKRAdapter('127.0.0.1', 4002, 1)
adapter.connect()
print('✅ IBKR Connected')
adapter.disconnect()
"

# 5. 检查 TradingAgents
python -c "from libs.tradingagents_adapter.analyzer import TradingAgentsAnalyzer; print('✅ TradingAgents OK')"

# 6. 检查 OpenBB
python -c "
from libs.data_services_domain.openbb_adapter import OpenBBAdapter
adapter = OpenBBAdapter()
data = adapter.get_historical_price('SPY', '2026-02-01')
print(f'✅ OpenBB OK, got {len(data)} rows')
"
```

### Dashboard 功能测试

| 功能 | 操作路径 | 预期结果 |
|------|---------|---------|
| 系统状态 | 首页顶部 | 🟢 IBKR / 🟢 OpenBB / 🟢 TradingAgents |
| IBKR 连接 | `⚙️ 账户配置` → 测试连接 | ✅ 连接成功 |
| 查看持仓 | `📊 持仓分析` | 显示持仓列表、盈亏、图表 |
| AI 分析 | 持仓页 → 选择标的 → 运行分析 | 显示 Buy/Sell/Hold 建议 |
| 创建定投 | `🤖 自动交易` → 定投计划 | 计划创建成功，显示在列表 |
| 设置定时任务 | `📅 定期分析` | Cron 表达式保存成功 |

---

## 🎮 模拟盘 vs 实盘

### 关键区别

| 维度 | Paper Trading（模拟盘） | Live Trading（实盘） |
|------|------------------------|---------------------|
| **资金** | 虚拟资金（默认 $100万） | 真实资金 |
| **成交** | 模拟市场成交 | 真实市场成交 |
| **滑点** | 无或固定 | 真实市场滑点 |
| **API** | 完全相同 | 完全相同 |
| **风险** | 零风险 | 可能亏损 |

### 切换步骤

**模拟盘 → 实盘**：

```bash
# 1. 确认策略在模拟盘运行稳定（至少 2 周）
# 2. 修改配置
vim .env
```

```bash
# 修改以下配置
IBKR_MODE=live
IBKR_ACCOUNT_ID=your_live_account_id    # 实盘账户ID，如 U1234567
```

```bash
# 3. 重启 Dashboard
pkill -f streamlit
streamlit run services/dashboard/app.py --server.port=8501

# 4. 在账户配置页重新测试连接
# 5. 首次交易前，手动在 IB Gateway 确认订单
```

**⚠️ 实盘注意事项**：
- 首次使用实盘，建议先用小金额测试（如 $100）
- 开启 "需要确认" 开关，避免程序自动下单
- 定期检查交易日志：`out/` 目录

---

## 🔌 IBKR Gateway 保活指南

### 为什么 Gateway 会断开？

| 原因 | 解决方案 |
|------|---------|
| 网络波动 | 自动重连（已实现） |
| Gateway 自动退出 | 配置保活脚本 |
| 每日清算 | 设置自动重启 |
| 长时间无活动 | 心跳检测 |

### 方案一：Docker 运行 Gateway（推荐）

```bash
# 使用社区镜像
docker run -d \
  --name ibkr_gateway \
  --restart unless-stopped \
  -p 4002:4002 \
  -e USERNAME=your_ibkr_username \
  -e PASSWORD=your_ibkr_password \
  -e TRADING_MODE=paper \
  ghcr.io/unusualalpha/ib-gateway:latest
```

**优点**：
- 自动重启
- 不依赖本地 GUI
- 可在服务器运行

### 方案二：本地 Gateway + 保活脚本

创建 `scripts/keep_gateway_alive.sh`：

```bash
#!/bin/bash
# Gateway 保活脚本

LOG_FILE="$HOME/logs/ibkr_gateway.log"
mkdir -p "$(dirname $LOG_FILE)"

while true; do
    # 检查 Gateway 是否运行
    if ! pgrep -f "IB Gateway" > /dev/null; then
        echo "$(date): Gateway not running, starting..." >> "$LOG_FILE"
        
        # 启动 Gateway（根据你的安装路径调整）
        /Applications/IB\ Gateway\ 10.19/IB\ Gateway.app/Contents/MacOS/IB\ Gateway &
        
        sleep 30  # 等待启动
    fi
    
    # 每分钟检查一次
    sleep 60
done
```

使用：
```bash
chmod +x scripts/keep_gateway_alive.sh
nohup ./scripts/keep_gateway_alive.sh &
```

### 方案三：每日自动重启（应对清算）

```bash
# 添加到 crontab（每天 6:00 重启）
0 6 * * * /path/to/restart_gateway.sh
```

`restart_gateway.sh`：
```bash
#!/bin/bash
pkill -f "IB Gateway"
sleep 5
/Applications/IB\ Gateway\ 10.19/IB\ Gateway.app/Contents/MacOS/IB\ Gateway &
```

### 本项目已实现的自动重连

```python
# libs/broker/ibkr_adapter.py
class IBKRAdapter:
    def __init__(self, ...):
        self._auto_reconnect = True
        self._max_reconnect_attempts = 3
    
    def _ensure_connected(self):
        if not self.is_connected and self._auto_reconnect:
            # 自动重连逻辑
            self.connect()
```

**Dashboard 会自动处理断线重连**，你只需确保 Gateway 进程存活。

---

## ❓ 常见问题排查

### Q1: Dashboard 打不开（localhost:8501 无法访问）

```bash
# 检查端口占用
lsof -i :8501

# 检查 Streamlit 进程
ps aux | grep streamlit

# 重启 Dashboard
pkill -f streamlit
streamlit run services/dashboard/app.py --server.port=8501
```

### Q2: IBKR 连接失败

**排查步骤**：
1. Gateway/TWS 是否已启动？
2. 是否已登录？
3. API 设置中端口是否为 4002？
4. "Allow connections from localhost only" 是否已取消勾选？
5. 防火墙是否允许 4002 端口？

```bash
# 测试端口连通性
telnet 127.0.0.1 4002

# 或使用 Python
python -c "
import socket
sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
result = sock.connect_ex(('127.0.0.1', 4002))
print('Port open' if result == 0 else 'Port closed')
"
```

### Q3: TradingAgents 分析超时

**解决方案**：
1. 增加超时时间：`configs/account_dna.yaml` → `timeout_seconds: 300`
2. 检查网络是否能访问 OpenAI API
3. 尝试切换 LLM provider（如切换到 Gemini）

```bash
# 测试 OpenAI 连接
curl https://api.openai.com/v1/models \
  -H "Authorization: Bearer $OPENAI_API_KEY"
```

### Q4: 邮件发送失败

**排查步骤**：
1. SMTP 配置是否正确？
2. 密码是否为「应用专用密码」而非登录密码？
3. 邮箱是否开启了 SMTP 服务？

```python
# 测试邮件配置
python -c "
from libs.notifications.email_sender import EmailSender, EmailConfig
config = EmailConfig(
    host='smtp.gmail.com',
    port=587,
    username='your-email@gmail.com',
    password='your-app-password',
)
sender = EmailSender(config)
success, msg = sender.test_connection()
print(f'Test result: {success}, {msg}')
"
```

### Q5: 如何完全重置系统？

```bash
# 1. 停止所有服务
pkill -f streamlit
docker compose -f docker-compose-data.yml down

# 2. 删除数据（谨慎！）
rm -rf ../ibkr-daily-agent-data/postgres/*
rm -rf ../ibkr-daily-agent-data/redis/*

# 3. 重新初始化
docker compose -f docker-compose-data.yml up -d
sleep 30
python -m apps.console.migrate_db

# 4. 重启 Dashboard
streamlit run services/dashboard/app.py --server.port=8501
```

---

## 📞 获取帮助

- **GitHub Issues**: https://github.com/archyqx/ibkr-daily-agent/issues
- **Discussions**: https://github.com/archyqx/ibkr-daily-agent/discussions
- **文档中心**: 见 README 一键跳转导航

---

## 🎯 最佳实践建议

1. **先用模拟盘跑 2 周**，熟悉所有功能再切实盘
2. **从小金额开始**，实盘首单建议不超过 $100
3. **定期检查日志**，关注 `out/` 目录下的报告
4. **备份配置文件**，特别是自定义的账户映射规则
5. **保持 Gateway 在线**，可使用 Docker 方案确保稳定性

---

**祝你投资顺利！🚀**
