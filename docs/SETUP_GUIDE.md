# 环境配置指南

> 📋 完整的 IBKR Daily Agent 环境配置说明

---

## 📦 环境架构

本项目采用 **独立虚拟环境** 架构，使用 `uv` 包管理器：

```
ibkr-daily-agent/
├── .venvs/
│   ├── openbb/           # OpenBB 行情数据环境
│   ├── tradingagents/    # TradingAgents AI 分析环境
│   └── ibkr-daily/       # 项目主环境
├── ibgateway/            # IB Gateway 交易网关
└── scripts/              # 启动和管理脚本
```

**优势**：
- ✅ 依赖隔离，避免包冲突
- ✅ 可按需启动，节省资源
- ✅ 易于升级和维护

---

## 🔧 IB Gateway 配置

### 1. 安装状态

IB Gateway 已安装在 `/home/coral/ibgateway/`

```bash
ls -la /home/coral/ibgateway/
# ibgateway          - 主程序
# jars/              - Java 库文件
# data/              - 配置和数据目录
```

### 2. 配置账号信息

**步骤 1**：复制配置模板

```bash
cd /home/coral/ibkr-daily-agent
cp configs/ibg.env.example configs/ibg.env
```

**步骤 2**：编辑配置文件

```bash
vim configs/ibg.env
```

填入你的 IBKR 账号信息：

```bash
# IBKR 账号信息（必填）
IBG_USER='DU1234567'           # 替换为你的 IBKR 用户名
IBG_PASSWORD='YourPassword'    # 替换为你的 IBKR 密码

# 交易模式（必填）
# paper - 模拟账户（推荐先使用模拟账户测试）
# live  - 真实账户
IBG_TRADING_MODE='paper'

# API 配置（可选，默认值如下）
IBG_API_PORT='4002'
IBG_API_HOST='127.0.0.1'
IBG_CLIENT_ID='1'
```

**步骤 3**：加载配置

```bash
source configs/ibg.env
```

### 3. 启动 IB Gateway

```bash
cd /home/coral/ibkr-daily-agent
./scripts/ibgateway-start.sh
```

**输出示例**：
```
==========================================
IB Gateway 启动脚本
==========================================
交易模式：paper
API 端口：4002
API 主机：127.0.0.1
==========================================
加载配置文件：configs/ibg.env

🚀 启动 IB Gateway...

IB Gateway 已启动 (PID: 12345)
日志文件：ibgateway/logs/ibgateway.log

等待 IB Gateway 启动...
✅ IB Gateway 启动成功！

连接信息：
  主机：127.0.0.1
  端口：4002
```

### 4. 检查状态

```bash
./scripts/ibgateway-status.sh
```

### 5. 停止 IB Gateway

```bash
./scripts/ibgateway-stop.sh
```

### 6. 首次启动配置

**首次启动 IB Gateway 后**，需要进行 API 设置：

1. **打开 IB Gateway 窗口**（会显示在桌面）

2. **进入 API 设置**：
   - 菜单栏：`File` → `Global Configuration`
   - 或按快捷键：`Alt+F` → `G`

3. **配置 API**：
   ```
   API → Settings
   ✓ Enable ActiveX and Socket Clients
   Socket port: 4002
   Socket host: 127.0.0.1
   ✓ Allow connections from localhost only
   Trusted IPs: 127.0.0.1
   ```

4. **保存并重启 IB Gateway**

### 7. 测试连接

在 Dashboard 中测试连接：
- 打开浏览器访问：`http://localhost:8501`
- 进入页面：`⚙️ 账户配置`
- 点击按钮：`🔄 测试连接`
- 看到 `✅ 连接成功` 即可

---

## 📊 OpenBB 环境

### 1. 环境位置

```
/home/coral/ibkr-daily-agent/.venvs/openbb/
```

### 2. 激活环境

```bash
cd /home/coral/ibkr-daily-agent/.venvs/openbb
source .venv/bin/activate
```

### 3. 验证安装

```bash
python -c "import openbb; print('OpenBB 版本:', openbb.__version__)"
```

### 4. 配置数据源（可选）

OpenBB 默认使用 **yfinance**（免费数据源），无需 API Key。

如需使用商业数据源（Polygon、FMP 等）：

```bash
# 编辑 OpenBB 配置
vim ~/.openbb_platform/user_settings.json
```

添加 API Key：
```json
{
  "credentials": {
    "polygon_api_key": "your_polygon_key",
    "fmp_api_key": "your_fmp_key",
    "fred_api_key": "your_fred_key"
  }
}
```

### 5. 测试数据获取

```bash
python -c "
import openbb
obb = openbb
data = obb.equity.price.historical('AAPL', provider='yfinance')
print(data.tail())
"
```

---

## 🤖 TradingAgents 环境

### 1. 环境位置

```
/home/coral/ibkr-daily-agent/.venvs/tradingagents/
```

### 2. 激活环境

```bash
cd /home/coral/ibkr-daily-agent/.venvs/tradingagents
source .venv/bin/activate
```

### 3. 验证安装

```bash
python -c "import tradingagents; print('TradingAgents 已安装')"
```

### 4. 配置 LLM Provider

TradingAgents 需要配置 LLM API Key。

**方式 1**：环境变量

```bash
export OPENAI_API_KEY='sk-...'
export LLM_PROVIDER='openai'
```

**方式 2**：配置文件

```bash
vim configs/account_dna.yaml
```

```yaml
tradingagents:
  enabled: true
  llm_provider: openai
  model_hint: 'gpt-4o-mini'
  timeout_seconds: 240
```

### 5. 测试分析

```bash
python -c "
from tradingagents.graph.trading_graph import TradingAgentsGraph
from tradingagents import default_config

config = default_config.DEFAULT_CONFIG.copy()
config['llm_provider'] = 'openai'

ta = TradingAgentsGraph(debug=False, config=config)
_, result = ta.propagate('AAPL', '2026-03-05')

print('决策:', result.decision)
print('置信度:', result.confidence)
"
```

---

## 🏗️ 项目主环境

### 1. 环境位置

```
/home/coral/ibkr-daily-agent/.venvs/ibkr-daily/
```

### 2. 激活环境

```bash
cd /home/coral/ibkr-daily-agent
source .venvs/ibkr-daily/.venv/bin/activate
```

### 3. 安装项目依赖

```bash
cd /home/coral/ibkr-daily-agent
uv pip install -e .
```

或手动安装核心依赖：

```bash
uv pip install \
  ib_async \
  pandas \
  pydantic \
  redis \
  psycopg2-binary \
  streamlit \
  fastapi \
  uvicorn
```

---

## 🔗 环境集成

### Dashboard 启动

项目会自动检测并使用正确的环境：

```bash
cd /home/coral/ibkr-daily-agent
streamlit run services/dashboard/app.py --server.port=8501
```

### 环境变量配置

创建 `.env` 文件（基于 `.env.example`）：

```bash
cp .env.example .env
vim .env
```

关键配置：
```bash
# IBKR
IBKR_MODE=paper
IBKR_GATEWAY_HOST=127.0.0.1
IBKR_GATEWAY_PORT=4002
IBKR_CLIENT_ID=1
IBKR_ACCOUNT_ID=DU1234567

# OpenBB（自动使用 openbb 环境）
OPENBB_ENABLED=true

# TradingAgents（自动使用 tradingagents 环境）
TRADINGAGENTS_ENABLED=true
LLM_PROVIDER=openai
OPENAI_API_KEY=sk-...

# Redis
REDIS_HOST=localhost
REDIS_PORT=6379

# PostgreSQL
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_DB=ibkr_daily
POSTGRES_USER=ibkr
POSTGRES_PASSWORD=your_password
```

---

## 🚀 快速启动流程

### 1. 启动基础设施

```bash
# 启动 Redis 和 PostgreSQL
docker compose -f docker-compose-data.yml up -d

# 等待 30 秒初始化
sleep 30

# 运行数据库迁移
cd /home/coral/ibkr-daily-agent
source .venvs/ibkr-daily/.venv/bin/activate
python -m apps.console.migrate_db
```

### 2. 启动 IB Gateway

```bash
cd /home/coral/ibkr-daily-agent
source configs/ibg.env
./scripts/ibgateway-start.sh
```

### 3. 启动 Dashboard

```bash
cd /home/coral/ibkr-daily-agent
streamlit run services/dashboard/app.py --server.port=8501
```

### 4. 访问 Dashboard

打开浏览器：`http://localhost:8501`

---

## 📝 常见问题

### Q1: IB Gateway 启动失败？

**检查日志**：
```bash
tail -100 /home/coral/ibgateway/logs/ibgateway.log
```

**常见问题**：
- Java 未安装：IB Gateway 自带 JRE，无需单独安装
- 端口被占用：修改 `IBG_API_PORT`
- 账号错误：检查 `IBG_USER` 和 `IBG_PASSWORD`

### Q2: OpenBB 数据获取失败？

**测试连接**：
```bash
cd /home/coral/ibkr-daily-agent/.venvs/openbb
source .venv/bin/activate
python -c "import openbb; print(openbb.equity.price.historical('AAPL').tail())"
```

**解决方案**：
- yfinance 不需要 API Key，直接使用
- 如使用 Polygon 等商业源，需配置 API Key

### Q3: TradingAgents 分析失败？

**检查 LLM 配置**：
```bash
echo $OPENAI_API_KEY
# 应该输出你的 API Key
```

**测试分析**：
```bash
cd /home/coral/ibkr-daily-agent/.venvs/tradingagents
source .venv/bin/activate
python -c "
from tradingagents.graph.trading_graph import TradingAgentsGraph
from tradingagents import default_config
import os
os.environ['OPENAI_API_KEY'] = 'sk-...'
config = default_config.DEFAULT_CONFIG.copy()
config['llm_provider'] = 'openai'
ta = TradingAgentsGraph(debug=False, config=config)
_, result = ta.propagate('AAPL', '2026-03-05')
print(result.decision)
"
```

### Q4: Dashboard 连接失败？

**检查服务状态**：
```bash
./scripts/ibgateway-status.sh
docker ps | grep -E 'redis|postgres'
```

**检查端口**：
```bash
netstat -tuln | grep -E '4002|5432|6379|8501'
```

---

## 🔐 安全建议

1. **不要提交敏感信息**：
   ```bash
   # 将配置文件加入 .gitignore
   echo "configs/ibg.env" >> .gitignore
   echo ".env" >> .gitignore
   ```

2. **使用模拟账户测试**：
   ```bash
   IBG_TRADING_MODE='paper'
   ```

3. **定期备份配置**：
   ```bash
   cp configs/ibg.env ~/backup/ibg.env.$(date +%Y%m%d)
   ```

---

## 📚 相关文档

- [快速入门](docs/quickstart.md)
- [功能说明](docs/features.md)
- [运维指南](docs/operations.md)
- [架构设计](docs/architecture.md)

---

**最后更新**: 2026-03-05
