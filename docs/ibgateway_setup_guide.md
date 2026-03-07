# IB Gateway 完整使用指南

## 📖 目录

- [快速开始](#-快速开始)
- [WSL 与 Windows 交叉网络说明](#-wsl-与-windows-交叉网络说明)
- [2FA 自动化可行性分析](#-2fa-自动化可行性分析)
- [故障排查](#-故障排查)

---

## 🚀 快速开始

### 1. 下载 IB Gateway

**官方下载地址**：
```
https://www.interactivebrokers.com/en/trading/ibgateway-latest.php?p=stable
```

选择对应操作系统的版本：
- **Windows**: `ibgateway-stable-standalone-windows-x64.exe`
- **Linux**: `ibgateway-stable-standalone-linux-x64.sh`
- **macOS**: `ibgateway-stable-standalone-osx-x64.dmg`

### 2. 安装 IB Gateway

#### 端口规则（重要！）

| 交易模式 | 默认端口 | 说明 |
|----------|----------|------|
| **Paper** | `4001` | 模拟交易账户 |
| **Live** | `4002` | 真实交易账户 |

⚠️ **注意**：端口由 IB Gateway 根据账户类型自动决定，无需手动配置。

#### Windows 安装
1. 运行下载的安装程序
2. 选择安装目录（推荐：`C:\IBGateway`）
3. 完成安装

#### Linux 安装（WSL）
```bash
# 下载安装脚本
wget https://download2.interactivebrokers.com/installers/ibgateway/stable-standalone/ibgateway-stable-standalone-linux-x64.sh

# 赋予执行权限
chmod +x ibgateway-stable-standalone-linux-x64.sh

# 运行安装
./ibgateway-stable-standalone-linux-x64.sh
```

### 3. 配置 IB Gateway

#### 首次启动前配置
1. **启动 IB Gateway**（先手动运行一次完成初始化）
2. **登录 IBKR 账户**（需要人工完成 2FA）
3. **配置 API 设置**：
   - Edit → Global Configuration → API → Settings
   - ✅ Enable "ActiveX and Socket Clients"
   - 🔢 Socket port: `4002`（Live）或 `4001`（Paper）
   - ❌ 取消勾选 "Allow connections from localhost only"（如用 Docker）
   - ✅ 勾选 "Trust only clients connecting from localhost"（安全建议）

#### 配置文件（`configs/ibg.env`）
```bash
# IBKR 账号信息
IBG_USER='your_username'
IBG_PASSWORD='your_password'

# 交易模式：paper（模拟盘）或 live（实盘）
# Paper 账户默认端口 4001，Live 账户默认端口 4002
IBG_TRADING_MODE='paper'

# API 配置
# 端口会自动根据交易模式选择：
# - Paper: 4001
# - Live: 4002
IBG_API_PORT='4001'  # Paper 账户
# IBG_API_PORT='4002'  # Live 账户
IBG_API_HOST='127.0.0.1'
```

⚠️ **安全警告**：此文件包含明文凭据，请设置权限：
```bash
chmod 600 configs/ibg.env
```

### 4. 启动 IB Gateway

#### 使用脚本启动（推荐）
```bash
# 启动
./scripts/ibgateway-start.sh

# 查看状态
./scripts/ibgateway-status.sh

# 停止
./scripts/ibgateway-stop.sh
```

#### 手动启动
```bash
# Windows
cd C:\IBGateway
ibgateway.exe

# Linux
cd /path/to/ibgateway
./ibgateway
```

### 5. 验证连接

在 Dashboard 中：
1. 访问 `http://localhost:8501`
2. 进入 `⚙️ 账户配置`
3. 点击 `🔗 测试连接`
4. 看到 `✅ 连接成功！发现账户：[...]` 即可

---

## 🖥️ WSL 与 Windows 交叉网络说明

### 问题现象

如果你在 **WSL** 中运行 OpenCode/Dashboard，但 **IB Gateway 安装在 Windows** 上：
- 在 Dashboard 点击"测试连接"时报错：`[Errno 111] Connection refused`
- IB Gateway 明明在运行，但就是连不上

### 根本原因

**WSL 的网络隔离机制**：
- WSL 中的 `127.0.0.1` / `localhost` 指向 **WSL 虚拟机自身**
- IB Gateway 实际在 **Windows 主机** 上监听
- WSL 无法通过 `127.0.0.1` 访问 Windows 主机的服务

### 解决方案

#### 方案 1：自动检测（已集成到 Dashboard）

Dashboard 的"测试连接"按钮现在会自动：
1. 检测是否运行在 WSL 环境
2. 如果是，自动获取 Windows 主机地址（WSL 默认网关）
3. 使用该地址进行连接

**工作原理**：
```bash
# WSL 默认网关 = Windows 主机在 WSL 网络中的 IP
ip route | grep default | awk '{print $3}'
# 输出示例：172.19.208.1
```

#### 方案 2：手动配置 Windows 主机 IP

在 Dashboard 的 `⚙️ 账户配置` 页面：
1. 找到 `IBKR Gateway 配置` 区域
2. 将 `Gateway Host` 从 `127.0.0.1` 改为 **Windows 主机 IP**
3. 获取 Windows 主机 IP 的方法：
   ```bash
   # 在 WSL 中执行
   ip route | grep default | awk '{print $3}'
   # 或
   cat /etc/resolv.conf | grep nameserver | head -1 | awk '{print $2}'
   ```
4. 点击 `💾 保存配置`

#### 方案 3：在 Windows 上直接运行 Dashboard

如果你希望完全避免 WSL 网络问题：
```powershell
# Windows PowerShell
cd C:\path\to\ibkr-daily-agent
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run services/dashboard/app.py --server.port 8501
```

### 网络架构示意

```
┌─────────────────────────────────────────────────────┐
│                    Windows Host                      │
│  IB Gateway (监听 127.0.0.1:4002)                    │
│  IP: 172.19.208.1 (WSL 网络视角)                     │
└───────────────────┬─────────────────────────────────┘
                    │
                    │ 网络桥接
                    │
┌───────────────────┴─────────────────────────────────┐
│                    WSL 2 虚拟机                       │
│  Dashboard (127.0.0.1 指向 WSL 自身)                  │
│  正确配置：使用 172.19.208.1 连接 Windows             │
└─────────────────────────────────────────────────────┘
```

---

## 🔐 2FA 自动化可行性分析

### 结论先说

**对 IB Gateway（TWS/Gateway 登录），"完全无人值守且不做任何人工 2FA"在官方支持路径上基本不可行。**

### 官方立场

1. **IBKR Client Portal Gateway API** 明确说明：
   - 登录要求 2FA（two-factor authentication is mandatory）
   - 没有官方机制允许自动化 brokerage session 认证

2. **IBKR 用户指南** 指出：
   - 平台自动重启场景通常仍有**每周一次人工认证**（周日 token 失效后）
   - 长期常开平台存在未授权访问风险，建议保持 2FA

### 社区方案对比

| 方案 | 类型 | 2FA 处理 | 安全风险 | 生产可用性 |
|------|------|----------|----------|------------|
| **IBC** | Java | 自动填账号密码，2FA 需人工 | 中 | ⭐⭐⭐⭐⭐ |
| **IBAutomater** | C# | 仅支持 IBKR mobile seamless | 中 | ⭐⭐⭐⭐ |
| **IBeam** | Python/Selenium | 自动注入凭据 | 高（凭据落地） | ⭐⭐⭐ |
| **AutoHotkey 脚本** | 脚本 | 模拟键盘输入 | 高 | ⭐⭐ |

### 安全建议

**强烈建议保持 2FA**，原因：

1. **账户保障**：若绕过 2FA，账户被攻破后可能失去 IBKR 的安全保障
2. **风险控制**：2FA 是防止未授权访问的最后一道防线
3. **IBC 维护者警告**："If IBC automates entry of 2FA codes... there is no 2FA"

### 推荐的折中方案

**周认证值班窗口**：
1. 使用 IBC 自动填账号密码 + 自动重启
2. 设置每周日固定时间（如上午 10 点）人工完成 2FA
3. 配合监控告警，重启失败时通知
4. 凭据使用密码管理器托管，不落地明文

**运维编排建议**：
```yaml
# 示例：每周日 10:00 发送 2FA 提醒
cron: "0 10 * * 0"
task: "发送短信提醒：请完成 IB Gateway 2FA 认证"
```

---

## 🐛 故障排查

### 问题 1: Connection refused [Errno 111]

**症状**：Dashboard 测试连接报错

**排查步骤**：
```bash
# 1. 确认 IB Gateway 已启动
./scripts/ibgateway-status.sh

# 2. 检查端口监听（根据交易模式选择端口）
netstat -an | grep 4001  # Paper 账户
netstat -an | grep 4002  # Live 账户

# 3. 测试连通性
telnet 172.19.208.1 4001  # Paper 账户（WSL → Windows）
telnet 172.19.208.1 4002  # Live 账户（WSL → Windows）

# 4. 检查防火墙
# Windows: 确保对应端口入站允许
# WSL: 确保能访问 Windows 主机 IP (172.19.208.1)
```

**常见原因**：
- 端口配置错误：Paper 账户用了 4002（应该是 4001）
- IB Gateway 未完成首次登录认证
- API 未启用：Edit → Global Configuration → API → Enable

### 问题 2: IB Gateway 启动后自动退出

**可能原因**：
- 配置文件错误
- 端口被占用
- Java 环境问题

**排查**：
```bash
# 查看日志
tail -f /home/coral/ibgateway/logs/ibgateway.log

# 检查端口占用
netstat -ano | grep 4002

# 重新安装 Java（如需要）
sudo apt install openjdk-17-jre
```

### 问题 3: Dashboard 显示连接成功但无法获取持仓

**可能原因**：
- API 权限未开启
- 账户类型不匹配（paper/live）

**排查**：
1. IB Gateway 中确认：Edit → Global Configuration → API → Enable ActiveX and Socket Clients
2. 检查 `configs/ibg.env` 中 `IBG_TRADING_MODE` 与实际账户一致
3. Dashboard 中确认 `模拟交易模式` 开关状态

### 问题 4: 每周日认证后仍无法连接

**原因**：IBKR 要求每周完成一次完整认证

**解决**：
1. 手动登录 IB Gateway 完成 2FA
2. 等待 1-2 分钟让服务完全启动
3. 在 Dashboard 重新测试连接

---

## 🔒 安全机制

### 账户绑定二次确认

**自动交易控制页面**（`🤖 自动交易`）包含账户绑定检查：

| 状态 | 行为 | 说明 |
|------|------|------|
| **未绑定账户** | ❌ 禁用所有交易开关 | 防止误操作导致无账户交易 |
| **已绑定账户** | ✅ 允许配置自动交易 | 显示绑定的账户 ID |

**绑定流程**：
1. 前往 `⚙️ 账户配置` 页面
2. 填写 **账户 ID**（如 `DU123456` 或 `paper-001`）
3. 点击 `💾 保存配置`
4. 返回 `🤖 自动交易` 页面启用交易

---

## 📋 日常运维清单

### 每日检查
```bash
# 1. 检查 IB Gateway 状态
./scripts/ibgateway-status.sh

# 2. 检查 Dashboard 日志
docker logs ibkr_dashboard --tail 50

# 3. 测试连接
# 在 Dashboard 页面手动测试
```

### 每周维护
- 周日完成 2FA 认证（如使用 IBC）
- 检查磁盘空间
- 审查交易记录

### 每月维护
- 更新 IB Gateway 到最新版本
- 审查配置文件权限
- 备份配置和数据

---

## 🔗 参考资源

- [IBKR 官方下载](https://www.interactivebrokers.com/en/trading/ibgateway-latest.php?p=stable)
- [IBKR API 文档](https://www.interactivebrokers.com/campus/ibkr-api-page/)
- [IBC 自动化工具](https://github.com/IbcAlpha/IBC)
- [ib_async Python 库](https://ib-insync.readthedocs.io/)

---

**最后更新**: 2026-03-05
**版本**: v0.2.0
