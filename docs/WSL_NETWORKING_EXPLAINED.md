# WSL + Docker Desktop + Windows 网络架构详解

## 📖 你的三个核心问题（附官方研究结论）

### 问题 1: 为什么 Windows 能访问 localhost:8501？

**答案**：Docker Desktop 的 `com.docker.backend.exe` 在 Windows 侧监听了端口。

**研究依据**（Docker 官方文档）：
- Docker Engine 运行在轻量级 VM 中
- Windows 侧的 `com.docker.backend.exe` 充当网络代理和端口转发控制面
- 端口映射 `-p 8501:8501` 的实际路径：
  ```
  Windows localhost:8501 → com.docker.backend → VM → 容器:8501
  ```

**来源**：
- [Docker Desktop Networking](https://github.com/docker/docs/blob/1b0973acc5b08b724ede2d4a7c9fa2a9af6b9399/content/manuals/desktop/features/networking/_index.md#L13-L33)
- [Port Mapping Implementation](https://github.com/docker/docs/blob/1b0973acc5b08b724ede2d4a7c9fa2a9af6b9399/content/manuals/desktop/features/networking/_index.md#L53-L63)

```
┌─────────────────────────────────────────────────────┐
│                  Windows 主机                         │
│                                                       │
│  浏览器访问 localhost:8501                           │
│       ↓                                               │
│  Docker Desktop (监听 0.0.0.0:8501)                  │
│       ↓ 端口映射                                      │
│  WSL 2 网络 (172.19.208.1)                           │
│       ↓                                               │
│  Dashboard 容器 (172.19.208.x:8501)                  │
└─────────────────────────────────────────────────────┘
```

**关键点**：
- Docker Desktop 在 **Windows 侧** 监听了 8501 端口
- 所有到 `localhost:8501` 的流量被转发到 WSL 中的容器
- 这是 Docker 的行为，不是 WSL 的能力

---

### 问题 2: 为什么 WSL 连接 Docker Desktop 的 PG/Redis 需要指定 IP？

**答案**：WSL 2 默认是 NAT 模式，有自己的网络命名空间。

**研究依据**（Microsoft 官方 WSL 文档）：
- WSL 2 使用虚拟化网络架构（NAT 模式）
- WSL 有独立的网络命名空间和 IP 地址（`172.19.208.x/24`）
- WSL 的 `127.0.0.1` 指向 WSL 自己，不是 Windows 主机
- 访问 Windows 主机需要通过默认网关（`172.19.208.1`）或 `host.docker.internal`

**例外**：开启 `networkingMode=mirrored` 后可用 `127.0.0.1` 访问 Windows。

**来源**：
- [WSL Networking Architecture](https://github.com/MicrosoftDocs/WSL/blob/33db75e3ef72b796e2be6b81c2b9cba4ad8c3391/WSL/networking.md#L58-L67)
- [Accessing Windows Services from WSL](https://github.com/MicrosoftDocs/WSL/blob/33db75e3ef72b796e2be6b81c2b9cba4ad8c3391/WSL/networking.md#L90-L90)
- [Mirrored Network Mode](https://github.com/MicrosoftDocs/WSL/blob/33db75e3ef72b796e2be6b81c2b9cba4ad8c3391/WSL/networking.md#L125-L131)

#### 网络隔离原理

```
┌─────────────────────────────────────────────────────┐
│              WSL 2 虚拟机 (172.19.208.x/24)          │
│  127.0.0.1 = WSL 自己 (localhost)                    │
│  默认网关 172.19.208.1 = Windows 主机                │
└───────────────────┬─────────────────────────────────┘
                    │ 虚拟交换机
                    │
┌───────────────────┴─────────────────────────────────┐
│              Windows 主机                            │
│  127.0.0.1 = Windows 自己 (localhost)                │
│  Docker Desktop 监听 0.0.0.0:5432                    │
│  (所有网络接口，包括 WSL 可访问的 172.19.208.1)       │
└─────────────────────────────────────────────────────┘
```

#### 为什么需要指定 IP？

| 场景 | WSL 视角 | 能否访问 |
|------|----------|----------|
| WSL 容器访问 WSL 的 PG | `127.0.0.1:5432` | ✅ 可以 |
| WSL 容器访问 Windows 的 PG | `127.0.0.1:5432` | ❌ **不行**（指向 WSL 自己） |
| WSL 容器访问 Windows 的 PG | `172.19.208.1:5432` | ✅ **可以** |

**Docker Desktop 配置的作用**：
```yaml
# docker-compose.yml
ports:
  - "5432:5432"
```
- 这让 Docker 在 **Windows 侧** 监听 5432 端口
- 绑定到 `0.0.0.0`（所有网络接口）
- WSL 可以通过 `172.19.208.1:5432` 访问

---

### 问题 3: IB Gateway 端口 4002 未监听怎么办？

**答案**：需要在 **IB Gateway 窗口** 中手动配置 API 端口，并确认监听。

**研究依据**（ib_async 官方文档 + 社区实证）：

**端口配置规则**：
- TWS 默认：`7496` (Live) / `7497` (Paper)
- IB Gateway 默认：`4001` (Paper) / `4002` (Live)
- **关键**：客户端配置的端口必须与 IB Gateway/TWS UI 中的设置完全一致

**确认监听步骤**：
1. **在 Windows PowerShell 执行**：
   ```powershell
   netstat -an | grep 4002
   # 期望输出：TCP  0.0.0.0:4002  0.0.0.0:0  LISTENING
   ```

2. **在 WSL 中测试连通性**：
   ```bash
   nc -zv 172.19.208.1 4002
   # 或
   telnet 172.19.208.1 4002
   ```

3. **检查 IB Gateway 设置**：
   - Edit → Global Configuration → API → Settings
   - ✅ Enable "ActiveX and Socket Clients"
   - Socket Port: `4002`
   - ✅ 添加 `127.0.0.1` 到 "Trusted IP Addresses"

**常见 Connection Refused 原因**（ib_async 维护者确认）：
1. API 未启用
2. 端口配置不一致
3. ClientId 冲突
4. 旧 Java 进程残留占用端口
5. IB Gateway 版本问题或弹窗阻塞

**来源**：
- [ib_async README - Connection Setup](https://github.com/ib-api-reloaded/ib_async/blob/ab629f34c1823ea4c1542f32f07377208a86bdfd/README.md#L108-L125)
- [ib_async Basics Notebook](https://github.com/ib-api-reloaded/ib_async/blob/ab629f34c1823ea4c1542f32f07377208a86bdfd/notebooks/basics.ipynb#L93)
- [IBKR API Initial Setup](https://interactivebrokers.github.io/tws-api/initial_setup.html)
- [Community Troubleshooting - Port Conflict](https://github.com/erdewit/ib_insync/issues/386#issuecomment-1001161053)

#### IB Gateway 启动流程

1. **第一次启动**（必须人工干预）：
   ```
   启动 IB Gateway → 弹出登录窗口 → 人工输入账号密码 + 2FA → 登录成功
   → Edit → Global Configuration → API → Settings
   → 勾选 "Enable ActiveX and Socket Clients"
   → 设置 Socket Port: 4002 (Paper) / 4001 (Live)
   → 取消勾选 "Allow connections from localhost only" (WSL 场景)
   → 保存并重启 IB Gateway
   ```

2. **后续启动**（可脚本自动化）：
   ```bash
   ./scripts/ibgateway-start.sh
   ```

#### 为什么端口未监听？

| 原因 | 症状 | 解决方案 |
|------|------|----------|
| IB Gateway 未登录 | 进程在但无端口 | 人工登录窗口完成认证 |
| API 未启用 | 进程在但无端口 | Edit → Global Configuration → API → Enable |
| 端口配置错误 | 监听在其他端口 | 检查 Socket Port 设置 |
| 正在启动中 | 等待 1-3 分钟 | Java 应用启动慢，等待即可 |

#### 检查步骤

```bash
# 1. 检查 IB Gateway 进程
ps aux | grep ibgateway

# 2. 检查日志
tail -f /home/coral/ibgateway/logs/ibgateway.log

# 3. 检查端口监听（Windows 侧执行）
netstat -an | grep 4002

# 4. 检查端口监听（WSL 视角，应该看不到，因为在 Windows 侧）
ss -ltnp | grep 4002  # 可能显示为空，正常
```

---

## 🔧 Dashboard 配置指南

### 场景 A: IB Gateway 在 Windows 上运行

**Dashboard 在 WSL 中**：
```yaml
# configs/account_dna.yaml
account:
  broker:
    ibkr:
      gateway_host: "172.19.208.1"  # Windows 主机在 WSL 网络中的 IP
      gateway_port: 4002
```

**为什么不是 127.0.0.1？**
- Dashboard 在 WSL 中运行
- `127.0.0.1` 指向 WSL 自己
- IB Gateway 在 Windows 上
- 必须使用 Windows 主机 IP：`172.19.208.1`

### 场景 B: IB Gateway 在 WSL 中运行

**Dashboard 在 WSL 中**：
```yaml
# configs/account_dna.yaml
account:
  broker:
    ibkr:
      gateway_host: "127.0.0.1"  # 都在 WSL，可以用 localhost
      gateway_port: 4002
```

---

## 🎯 你的当前配置建议

### 立即修复 Dashboard 连接

在 Dashboard 页面（`http://localhost:8501`）：

1. 进入 `⚙️ 账户配置`
2. 找到 `IBKR Gateway 配置`
3. 修改：
   - **Gateway Host**: `172.19.208.1`（不是 `127.0.0.1`）
   - **Gateway Port**: `4002`
   - **Client ID**: `1`
4. 点击 `💾 保存配置`
5. 点击 `🔗 测试连接`

### 验证 IB Gateway 已就绪

```bash
# 等待 2 分钟让 IB Gateway 完成启动
sleep 120

# 在 Windows PowerShell 中执行（不是 WSL）
netstat -an | grep 4002
# 应该看到：TCP  0.0.0.0:4002  0.0.0.0:0  LISTENING

# 在 WSL 中测试连通性
telnet 172.19.208.1 4002
# 或者
nc -zv 172.19.208.1 4002
```

---

## 📊 网络架构总览

```
┌──────────────────────────────────────────────────────────────┐
│                        Windows 主机                           │
│  IP: 172.19.208.1 (WSL 视角)                                 │
│  IP: 192.168.x.x (局域网视角)                                │
│                                                               │
│  ┌────────────────────────────────────────────────────────┐ │
│  │              Docker Desktop                            │ │
│  │  监听：0.0.0.0:5432 (Postgres)                         │ │
│  │  监听：0.0.0.0:6379 (Redis)                            │ │
│  │  监听：0.0.0.0:8501 (Dashboard 映射)                    │ │
│  └────────────────────────────────────────────────────────┘ │
│                                                               │
│  ┌────────────────────────────────────────────────────────┐ │
│  │              IB Gateway (Java 应用)                     │ │
│  │  监听：127.0.0.1:4002 (或 0.0.0.0:4002)                │ │
│  │  需要手动配置：Edit → API → Settings                   │ │
│  └────────────────────────────────────────────────────────┘ │
└───────────────────┬──────────────────────────────────────────┘
                    │ 虚拟交换机 (vEthernet (WSL))
                    │
┌───────────────────┴──────────────────────────────────────────┐
│                    WSL 2 虚拟机                               │
│  IP: 172.19.208.x/24                                         │
│  默认网关：172.19.208.1 → Windows 主机                        │
│                                                               │
│  ┌────────────────────────────────────────────────────────┐ │
│  │              Dashboard (Streamlit)                      │ │
│  │  监听：0.0.0.0:8501                                     │ │
│  │  连接 IB Gateway: 172.19.208.1:4002                    │ │
│  └────────────────────────────────────────────────────────┘ │
└──────────────────────────────────────────────────────────────┘
```

---

## 🔗 参考资源

- [Docker Desktop WSL 2 网络架构](https://docs.docker.com/desktop/wsl/)
- [WSL 2 网络配置详解](https://learn.microsoft.com/en-us/windows/wsl/networking)
- [ib_async 连接文档](https://ib-insync.readthedocs.io/api.html#ib_insync.ib.IB.connect)
- [IBKR API 配置指南](https://www.interactivebrokers.com/campus/traders-insight/technology/api/api-technical-specifications/)

---

**最后更新**: 2026-03-05
**版本**: v0.2.1
