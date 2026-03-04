# IB Gateway 完全指南

> 📘 从零开始配置 IB Gateway，连接你的 IBKR 账户

---

## 📖 目录

- [什么是 IB Gateway](#什么是-ib-gateway)
- [为什么选择 IB Gateway](#为什么选择-ib-gateway)
- [安装步骤](#安装步骤)
- [配置账号信息](#配置账号信息)
- [API 设置详解](#api-设置详解)
- [启动和管理](#启动和管理)
- [连接测试](#连接测试)
- [常见问题](#常见问题)
- [安全建议](#安全建议)

---

## 什么是 IB Gateway

**IB Gateway** 是 Interactive Brokers (盈透证券) 提供的轻量级 API 网关，用于：

- ✅ 连接 IBKR 交易服务器
- ✅ 获取实时行情数据
- ✅ 查询账户持仓和盈亏
- ✅ 提交和管理订单
- ✅ 接收账户更新通知

**与 TWS 的区别**：

| 特性 | IB Gateway | TWS (Trader Workstation) |
|------|-----------|--------------------------|
| 界面 | 最小化界面 | 完整交易界面 |
| 资源占用 | 低 (~500MB 内存) | 高 (~2GB 内存) |
| 功能 | 仅 API 连接 | 完整交易功能 |
| 适用场景 | 程序化交易 | 手动交易 + 程序化 |

**本项目使用 IB Gateway**，因为我们需要的是稳定的 API 连接，而非图形界面。

---

## 为什么选择 IB Gateway

### 优势

1. **轻量级**：只包含 API 连接必需组件，启动快，资源占用少
2. **稳定**：专为程序化交易设计，7x24 小时稳定运行
3. **安全**：支持双因素认证，连接加密
4. **官方支持**：IBKR 官方维护，与 API 版本同步更新

### 在本项目中的作用

```
┌─────────────────┐
│   Dashboard     │  ← 用户界面 (Streamlit)
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  IBKR Adapter   │  ← Python 适配器 (ib_async)
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  IB Gateway     │  ← API 网关 (端口 4002)
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  IBKR Server    │  ← 盈透交易服务器
└─────────────────┘
```

**数据流**：
- 持仓查询：Dashboard → IBKR Adapter → IB Gateway → IBKR Server
- 订单提交：Dashboard → IBKR Adapter → IB Gateway → IBKR Server
- 行情数据：IBKR Server → IB Gateway → IBKR Adapter → Dashboard

---

## 安装步骤

### 前置条件

- ✅ Linux x64 系统
- ✅ 至少 1GB 可用磁盘空间
- ✅ 至少 1GB 可用内存
- ✅ 网络可连接 IBKR 服务器

### 步骤 1：下载安装脚本

下载 `ibgateway-stable-standalone-linux-x64.sh` 到 `/home/coral/ibgateway/`

```bash
mkdir -p /home/coral/ibgateway
cd /home/coral/ibgateway
# 下载文件（如果还没有）
# wget https://www.interactivebrokers.com/download/ibgateway-stable-standalone-linux-x64.sh
```

### 步骤 2：运行安装

```bash
cd /home/coral/ibgateway
chmod +x ibgateway-stable-standalone-linux-x64.sh
bash ibgateway-stable-standalone-linux-x64.sh -q
```

**安装输出**：
```
Unpacking JRE ...
Starting Installer ...
The installation directory has been set to /home/coral/ibgateway.
Extracting files ...
Finishing installation ...
```

### 步骤 3：验证安装

```bash
ls -la /home/coral/ibgateway/
```

**应包含以下文件**：
```
ibgateway              - 主程序（可执行）
jars/                  - Java 库文件
data/                  - 配置和数据目录
.install4j/            - 安装器文件
uninstall              - 卸载程序
ibgateway.vmoptions    - JVM 配置
```

---

## 配置账号信息

### 步骤 1：创建配置文件

```bash
cd /home/coral/ibkr-daily-agent
cp configs/ibg.env.example configs/ibg.env
```

### 步骤 2：编辑配置

```bash
vim configs/ibg.env
```

**配置模板**：
```bash
# ==================== IBKR 账号信息（必填）====================

# IBKR 用户名（从 IBKR 官网获取）
# 模拟账户示例：DU1234567
# 真实账户示例：U1234567
IBG_USER='DU1234567'

# IBKR 密码（你的登录密码）
IBG_PASSWORD='YourPassword'

# ==================== 交易模式（必填）====================

# paper - 模拟账户（强烈推荐先用模拟账户测试）
# live  - 真实账户（实盘交易，谨慎使用）
IBG_TRADING_MODE='paper'

# ==================== API 配置（可选）====================

# API 监听端口（默认 4002）
# 注意：修改后需要在 Dashboard 配置中同步修改
IBG_API_PORT='4002'

# API 监听地址（默认本地回环）
# 如需远程访问，改为 0.0.0.0（需要防火墙配置）
IBG_API_HOST='127.0.0.1'

# 客户端 ID（默认 1）
# 多个客户端连接时需要不同的 ID
IBG_CLIENT_ID='1'
```

### 步骤 3：加载配置

```bash
source configs/ibg.env
```

**验证配置已加载**：
```bash
echo $IBG_USER
# 应输出你的 IBKR 用户名
```

---

## API 设置详解

### 首次启动后的 API 配置

**首次启动 IB Gateway 后**，会显示一个最小化窗口。需要进行 API 设置：

### 步骤 1：打开全局配置

在 IB Gateway 窗口中：
- 菜单栏：`File` → `Global Configuration`
- 或快捷键：`Alt + F`，然后按 `G`

### 步骤 2：配置 API 设置

展开左侧树形菜单：`API` → `Settings`

**关键配置项**：

| 配置项 | 推荐值 | 说明 |
|--------|--------|------|
| **Enable ActiveX and Socket Clients** | ✅ 勾选 | **必须开启**，否则无法连接 |
| **Socket port** | `4002` | API 监听端口 |
| **Socket host** | `127.0.0.1` | 监听地址 |
| **Allow connections from localhost only** | ✅ 勾选 | 仅允许本地连接（安全） |
| **Trusted IPs** | `127.0.0.1` | 信任的 IP 地址 |
| **Client ID** | `1` | 当前客户端 ID |
| **API message log** | 可选 | 用于调试，生产环境建议关闭 |

### 步骤 3：保存并重启

1. 点击 `Apply` 或 `OK`
2. 关闭 IB Gateway
3. 重新启动 IB Gateway

### 配置截图说明

```
┌─────────────────────────────────────────────────┐
│ Global Configuration                            │
├─────────────────────────────────────────────────┤
│                                                 │
│  API → Settings                                 │
│                                                 │
│  ☑ Enable ActiveX and Socket Clients           │
│                                                 │
│  Socket port: [4002]                            │
│  Socket host: [127.0.0.1]                       │
│                                                 │
│  ☑ Allow connections from localhost only        │
│                                                 │
│  Trusted IPs: [127.0.0.1]                       │
│                                                 │
│  Client ID: [1]                                 │
│                                                 │
│  ☐ Log API messages to: [...]                   │
│                                                 │
│           [OK]      [Cancel]      [Apply]       │
└─────────────────────────────────────────────────┘
```

---

## 启动和管理

### 启动 IB Gateway

```bash
cd /home/coral/ibkr-daily-agent
source configs/ibg.env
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

停止命令：
  ./scripts/ibgateway-stop.sh

状态检查：
  ./scripts/ibgateway-status.sh
```

### 检查状态

```bash
./scripts/ibgateway-status.sh
```

**输出示例**：
```
==========================================
IB Gateway 状态检查
==========================================

✅ IB Gateway 正在运行

进程 ID: 12345

检查 API 端口 4002...
✅ 端口 4002 正在监听

资源使用：
    PID %CPU %MEM     ELAPSED CMD
  12345  2.5  1.2 00:15:32 ./ibgateway

==========================================
连接信息
==========================================
主机：127.0.0.1
端口：4002

在 Dashboard 中配置：
  IBKR_GATEWAY_HOST=127.0.0.1
  IBKR_GATEWAY_PORT=4002
```

### 停止 IB Gateway

```bash
./scripts/ibgateway-stop.sh
```

**输出示例**：
```
==========================================
停止 IB Gateway
==========================================

找到以下 IB Gateway 进程：
12345

正在停止 IB Gateway...
  停止进程 12345...
等待进程退出...

✅ IB Gateway 已停止
```

### 查看日志

```bash
# 实时查看日志
tail -f /home/coral/ibgateway/logs/ibgateway.log

# 查看最近 100 行
tail -100 /home/coral/ibgateway/logs/ibgateway.log

# 搜索错误
grep -i error /home/coral/ibgateway/logs/ibgateway.log
```

---

## 连接测试

### 方式 1：Dashboard 测试（推荐）

1. **启动 Dashboard**
   ```bash
   cd /home/coral/ibkr-daily-agent
   streamlit run services/dashboard/app.py --server.port=8501
   ```

2. **打开浏览器**
   ```
   http://localhost:8501
   ```

3. **进入配置页面**
   - 点击左侧菜单：`⚙️ 账户配置`

4. **测试连接**
   - 点击按钮：`🔄 测试连接`
   - 看到 `✅ 连接成功` 即可

### 方式 2：命令行测试

```bash
cd /home/coral/ibkr-daily-agent
source .venvs/ibkr-daily/.venv/bin/activate

python -c "
from libs.broker.ibkr_adapter import IBKRAdapter

adapter = IBKRAdapter(host='127.0.0.1', port=4002, client_id=1)
adapter.connect()

print('✅ 连接成功！')
print('账户 ID:', adapter._account_id)

positions = adapter.fetch_positions_snapshot(account_id='DU1234567')
print('持仓数量:', len(positions))

adapter.disconnect()
"
```

### 方式 3：Python 测试脚本

创建测试文件 `test_ibkr.py`：

```python
#!/usr/bin/env python3
"""IB Gateway 连接测试脚本。"""

from libs.broker.ibkr_adapter import IBKRAdapter

def test_connection():
    """测试 IB Gateway 连接。"""
    adapter = IBKRAdapter(
        host='127.0.0.1',
        port=4002,
        client_id=1
    )
    
    try:
        # 连接
        print("正在连接 IB Gateway...")
        adapter.connect()
        print("✅ 连接成功！")
        
        # 获取账户信息
        print(f"账户 ID: {adapter._account_id}")
        
        # 获取持仓
        positions = adapter.fetch_positions_snapshot(account_id='DU1234567')
        print(f"持仓数量：{len(positions)}")
        
        for pos in positions[:5]:  # 显示前 5 个持仓
            print(f"  - {pos.symbol}: {pos.quantity} 股")
        
        return True
        
    except Exception as e:
        print(f"❌ 连接失败：{e}")
        return False
        
    finally:
        adapter.disconnect()

if __name__ == '__main__':
    test_connection()
```

运行测试：
```bash
python test_ibkr.py
```

---

## 常见问题

### Q1: IB Gateway 启动失败

**症状**：
```
❌ IB Gateway 启动失败，请查看日志
```

**排查步骤**：

1. **查看日志**
   ```bash
   tail -100 /home/coral/ibgateway/logs/ibgateway.log
   ```

2. **常见问题**：

   **问题 A**: 端口被占用
   ```
   java.net.BindException: Address already in use
   ```
   **解决**：
   ```bash
   # 查找占用端口的进程
   netstat -tuln | grep 4002
   # 停止旧进程
   ./scripts/ibgateway-stop.sh
   # 或修改端口
   vim configs/ibg.env  # 修改 IBG_API_PORT
   ```

   **问题 B**: Java 环境问题
   ```
   Exception in thread "main" java.lang.UnsupportedClassVersionError
   ```
   **解决**：IB Gateway 自带 JRE，无需单独安装。检查安装是否完整：
   ```bash
   ls -la /home/coral/ibgateway/jars/
   ```

   **问题 C**: 账号认证失败
   ```
   Authentication failed
   ```
   **解决**：
   - 检查 `IBG_USER` 和 `IBG_PASSWORD` 是否正确
   - 确认交易模式（paper/live）与账户类型匹配
   - 模拟账户需要用 `paper` 模式

### Q2: Dashboard 连接失败

**症状**：
```
连接 IBKR 失败：未连接到 IBKR Gateway/TWS
```

**排查步骤**：

1. **检查 IB Gateway 是否运行**
   ```bash
   ./scripts/ibgateway-status.sh
   ```

2. **检查端口是否监听**
   ```bash
   netstat -tuln | grep 4002
   # 或
   ss -tuln | grep 4002
   ```

3. **检查 API 设置**
   - 确认 IB Gateway 窗口中已勾选 `Enable ActiveX and Socket Clients`
   - 确认端口设置为 `4002`

4. **检查防火墙**
   ```bash
   # 临时关闭防火墙测试
   sudo ufw disable
   # 测试连接
   # 测试后重新开启
   sudo ufw enable
   ```

### Q3: 持仓数据为空

**症状**：
```
持仓数量：0
```

**可能原因**：

1. **账户无持仓**：确认账户确实有持仓
2. **账户 ID 错误**：检查 `IBKR_ACCOUNT_ID` 配置
3. **API 权限不足**：IBKR 账户需要开通 API 交易权限

**解决**：
```bash
# 检查配置的账户 ID
echo $IBG_USER

# 在 Dashboard 中确认账户 ID 配置
# ⚙️ 账户配置 → IBKR_ACCOUNT_ID
```

### Q4: 行情数据延迟

**症状**：
```
行情数据延迟 15 分钟
```

**原因**：IBKR 免费行情数据有 15 分钟延迟

**解决**：
1. 申请实时行情订阅（IBKR 官网）
2. 或使用其他数据源（如 OpenBB + yfinance）

本项目默认使用 **OpenBB + yfinance** 作为主行情源，IBKR 仅用于持仓事实。

---

## 安全建议

### 1. 使用模拟账户测试

**强烈建议**先在模拟账户测试所有功能：

```bash
# configs/ibg.env
IBG_TRADING_MODE='paper'
IBG_USER='DU1234567'  # 模拟账户以 D 开头
```

### 2. 不要提交敏感信息

```bash
# 将配置文件加入 .gitignore
echo "configs/ibg.env" >> .gitignore
echo ".env" >> .gitignore
echo ".env.*" >> .gitignore

# 验证
git status
# 不应显示 ibg.env 或 .env
```

### 3. 限制 API 访问

```bash
# configs/ibg.env
# 仅允许本地连接
IBG_API_HOST='127.0.0.1'

# 如需远程访问（不推荐），配置防火墙
# sudo ufw allow from 192.168.1.0/24 to any port 4002
```

### 4. 定期修改密码

- IBKR 官网定期修改密码
- 不要使用相同密码
- 启用双因素认证（2FA）

### 5. 监控异常活动

```bash
# 定期检查 IB Gateway 日志
grep -i "error\|failed\|reject" /home/coral/ibgateway/logs/ibgateway.log

# 检查异常连接
netstat -an | grep 4002
```

---

## 高级配置

### 多客户端连接

如果同时运行多个客户端（如 Dashboard + CLI 工具）：

```bash
# 客户端 1（Dashboard）
IBG_CLIENT_ID='1'

# 客户端 2（CLI 工具）
IBG_CLIENT_ID='2'

# 客户端 3（定时任务）
IBG_CLIENT_ID='3'
```

**注意**：每个客户端必须有唯一的 `Client ID`，否则会冲突。

### 远程访问配置

**不推荐**，如确需远程访问：

```bash
# 1. 修改 IB Gateway 配置
IBG_API_HOST='0.0.0.0'

# 2. 配置防火墙
sudo ufw allow from 192.168.1.0/24 to any port 4002

# 3. IB Gateway API 设置中：
#    - 取消勾选 "Allow connections from localhost only"
#    - 添加信任 IP 到 "Trusted IPs"
```

### 日志级别调整

```bash
# 编辑 JVM 配置
vim /home/coral/ibgateway/ibgateway.vmoptions

# 添加调试参数
-Dapi.log.level=FINE
-Dapi.log.file=/home/coral/ibgateway/logs/api.log
```

---

## 相关资源

### 官方文档

- [IBKR API 文档](https://interactivebrokers.github.io/tws-api/)
- [ib-insync 文档](https://ib-insync.readthedocs.io/)
- [IB Gateway 下载](https://www.interactivebrokers.com/en/index.php?f=16457)

### 本项目文档

- [环境配置指南](docs/SETUP_GUIDE.md)
- [快速入门](docs/quickstart.md)
- [运维指南](docs/operations.md)
- [架构设计](docs/architecture.md)

### 技术支持

- IBKR 客服：+1-203-618-4000
- 项目 Issues：https://github.com/archyqx/ibkr-daily-agent/issues

---

**最后更新**: 2026-03-05

**版本**: IB Gateway 10.37
