# 端口配置统一化说明

## 📖 统一配置优先级（最终版）

### 核心原则
**单一事实来源（Single Source of Truth）**: `.env` 文件

### 配置优先级顺序
```
用户界面输入（临时） > .env（权威配置） > 自动推导默认值
```

---

## 🎯 各组件配置读取规则

### 1. Dashboard 页面

#### 账户配置页面（`pages/1_账户配置.py`）

**读取逻辑**：
```python
# 1. 从 .env 读取（通过 settings）
settings = get_settings()  # 读取 .env
env_paper_mode = settings.ibkr_mode.lower() == "paper"
env_port = 4001 if env_paper_mode else 4002

# 2. UI 显示默认值（来自 .env）
gateway_host = settings.ibkr_gateway_host
gateway_port = env_port  # 自动计算，禁用手动输入
```

**保存逻辑**：
```python
# 1. 保存到 account_dna.yaml（历史兼容）
yaml.dump(config, open("configs/account_dna.yaml"))

# 2. 同步回写 .env（权威配置）
_upsert_env_value(".env", "IBKR_MODE", "paper"|"live")
_upsert_env_value(".env", "IBKR_GATEWAY_HOST", host)
_upsert_env_value(".env", "IBKR_GATEWAY_PORT", port)
_upsert_env_value(".env", "IBKR_CLIENT_ID", client_id)
_upsert_env_value(".env", "IBKR_ACCOUNT_ID", account_id)

# 3. 清除 settings 缓存，确保下次读取最新值
get_settings.cache_clear()
```

#### 持仓分析页面（`pages/2_持仓分析.py`）

**连接逻辑**：
```python
settings = get_settings()  # 唯一配置源
host = settings.ibkr_gateway_host
port = settings.ibkr_gateway_port_auto  # 自动计算：paper=4001, live=4002
client_id = settings.ibkr_client_id
```

**不再从 `account_dna.yaml` 读取连接配置**。

---

### 2. 系统健康检查（`libs/monitoring/health_check.py`）

```python
settings = get_settings()
check_ibkr_connection(
    host=settings.ibkr_gateway_host,
    port=settings.ibkr_gateway_port_auto,  # 自动计算
)
```

**不再使用硬编码 `127.0.0.1:4002`**。

---

### 3. IB Gateway 启动脚本（`scripts/ibgateway-*.sh`）

**启动脚本（`ibgateway-start.sh`）**：
```bash
# 1. 优先读取 .env
if [ -f ".env" ]; then
    source .env  # 加载 IBKR_MODE, IBKR_GATEWAY_HOST, IBKR_GATEWAY_PORT
fi

# 2. 兼容 ibg.env（如果存在）
if [ -f "configs/ibg.env" ]; then
    source configs/ibg.env
fi

# 3. 自动计算端口（如果未设置）
if [ -z "${IBG_API_PORT:-}" ]; then
    if [ "${IBG_TRADING_MODE}" = "paper" ]; then
        IBG_API_PORT="4001"
    else
        IBG_API_PORT="4002"
    fi
fi
```

**状态脚本（`ibgateway-status.sh`）**：
```bash
# 同样读取 .env，确保与启动脚本一致
source .env
# 自动计算端口逻辑同上
```

---

## 📊 配置数据流

```
┌─────────────────────────────────────────────────────┐
│               用户界面（Dashboard）                   │
│  输入 → 保存到 account_dna.yaml + 回写 .env          │
└───────────────────┬─────────────────────────────────┘
                    │
                    ↓
┌─────────────────────────────────────────────────────┐
│                  .env（权威配置）                      │
│  IBKR_MODE=paper                                    │
│  IBKR_GATEWAY_HOST=127.0.0.1                        │
│  IBKR_GATEWAY_PORT=4001 (或自动计算)                 │
│  IBKR_CLIENT_ID=1                                   │
│  IBKR_ACCOUNT_ID=paper-001                          │
└───────────────────┬─────────────────────────────────┘
                    │
        ┌───────────┴───────────┬──────────────┐
        ↓                       ↓              ↓
┌──────────────┐    ┌──────────────┐  ┌──────────────┐
│ 持仓分析页面   │    │ 健康检查模块  │  │ IB Gateway   │
│ (直接读取)    │    │ (直接读取)    │  │ 启动脚本      │
└──────────────┘    └──────────────┘  └──────────────┘
```

---

## 🔧 端口自动计算规则

### Python 侧（`libs/settings.py`）
```python
@property
def ibkr_gateway_port_auto(self) -> int:
    if self.ibkr_gateway_port is not None:
        return self.ibkr_gateway_port
    return 4001 if self.ibkr_mode.lower() == "paper" else 4002
```

### Shell 脚本侧（`scripts/ibgateway-start.sh`）
```bash
if [ -z "${IBG_API_PORT:-}" ]; then
    if [ "${IBG_TRADING_MODE}" = "paper" ]; then
        IBG_API_PORT="4001"
    else
        IBG_API_PORT="4002"
    fi
fi
```

---

## ✅ 验证清单

### 1. Dashboard 可访问性
```bash
# Dashboard 已启动
pgrep -af "streamlit run services/dashboard/app.py"

# HTTP 可访问
curl -I http://localhost:8501
# 应返回 HTTP/1.1 200 OK
```

### 2. PostgreSQL 健康检查
```bash
.venv/bin/python -c "
from libs.monitoring.health_check import get_system_health
h = get_system_health()
pg = [c for c in h.components if c.name == 'PostgreSQL'][0]
print(f'{pg.status}: {pg.message}')
"
# 应输出：healthy: Database connected
```

### 3. IB Gateway 端口一致性
```bash
# 查看 .env 配置
grep IBKR_MODE .env
grep IBKR_GATEWAY_PORT .env

# 启动脚本读取的端口
./scripts/ibgateway-status.sh
# 应显示与 .env 一致的端口（paper=4001, live=4002）
```

### 4. 配置同步验证
```bash
# 1. 在 Dashboard 修改配置并保存
# 2. 检查 .env 是否更新
cat .env | grep IBKR_

# 3. 重启 Dashboard 后配置应保持不变
pkill -f "streamlit run services/dashboard/app.py"
# 重新启动后读取的应是最新配置
```

---

## 🚨 历史遗留问题处理

### account_dna.yaml
- **状态**：保留用于历史兼容
- **作用**：UI 保存时仍写入，但**不再作为运行时配置源**
- **建议**：未来可移除，完全迁移到 `.env`

### ibg.env
- **状态**：保留用于 IB Gateway 脚本
- **作用**：脚本启动时读取（在 `.env` 之后）
- **建议**：保持与 `.env` 一致，或直接删除（只用 `.env`）

### 硬编码默认值
- **已修复**：`health_check.py` 不再使用 `127.0.0.1:4002`
- **已修复**：`ibgateway-start.sh` 默认端口根据 mode 自动计算
- **已修复**：`ibgateway-status.sh` 读取 `.env` 而非硬编码

---

## 📚 相关文件

- `.env` / `.env.example` - 权威配置源
- `libs/settings.py` - Python 配置读取入口
- `libs/monitoring/health_check.py` - 健康检查配置读取
- `services/dashboard/pages/1_账户配置.py` - UI 配置保存与同步
- `services/dashboard/pages/2_持仓分析.py` - IBKR 连接配置读取
- `scripts/ibgateway-start.sh` - IB Gateway 启动脚本
- `scripts/ibgateway-status.sh` - IB Gateway 状态检查

---

**最后更新**: 2026-03-06  
**版本**: v0.2.2 (端口配置统一化)
