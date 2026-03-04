# IBKR Daily Agent 快速上手指南

## 🎯 5分钟启动你的交易助手

### 步骤1：环境准备（1分钟）

**检查依赖**：
```bash
# 确认已安装
python --version  # 需要 3.11+
docker --version   # 需要 20.10+
git --version      # 需要 2.30+
```

**克隆仓库**：
```bash
git clone <your-repo-url>
cd ibkr-daily-agent
```

---

### 步骤2：一键启动（2分钟）

```bash
# 复制环境配置模板
cp .env.example .env

# 编辑必要配置（最少仅需改这3项）
vim .env
```

**.env 最小配置**：
```bash
# IBKR 账户（先用模拟盘测试！）
IBKR_MODE=paper
IBKR_ACCOUNT_ID=your_paper_account_id

# 数据库密码（生产环境请修改）
POSTGRES_PASSWORD=root

# OpenAI API Key（用于AI分析，可选）
OPENAI_API_KEY=sk-...
```

**启动服务**：
```bash
# 启动 PostgreSQL + Redis + Dashboard
docker compose -f docker-compose-data.yml -f docker-compose.yml up -d

# 等待30秒初始化...
sleep 30

# 运行数据库迁移
python -m apps.console.migrate_db
```

✅ **成功标志**：
```bash
$ docker ps
CONTAINER ID   STATUS         PORTS                    NAMES
xxxxx          Up 30 seconds  0.0.0.0:8501->8501/tcp   ibkr_dashboard
xxxxx          Up 30 seconds  0.0.0.0:5432->5432/tcp   ibkr_postgres
xxxxx          Up 30 seconds  0.0.0.0:6379->6379/tcp   ibkr_redis
```

---

### 步骤3：首次登录（1分钟）

**打开浏览器**：
```
http://localhost:8501
```

**你会看到**：
1. **📊 持仓分析** - 当前持仓和盈亏概览
2. **⚙️ 账户配置** - 连接 IBKR Gateway
3. **🔧 系统设置** - LLM 和数据源配置

---

### 步骤4：连接 IBKR（1分钟）

**前提**：已安装 TWS 或 IB Gateway

1. **启动 TWS/Gateway**
   - 登录你的 Paper Trading 账户
   - Edit → Global Configuration → API → Settings
   - ✅ Enable "ActiveX and Socket Clients"
   - 🔢 Socket port: `4002`
   - ❌ Uncheck "Allow connections from localhost only"

2. **在 Dashboard 测试连接**
   - 进入页面：`⚙️ 账户配置`
   - 点击按钮：`🔄 测试连接`
   - 看到 `✅ 连接成功` 即可

---

## 🎮 核心功能体验

### 场景1：查看持仓分析

**路径**：`📊 持仓分析`

**你能看到**：
- 总持仓市值、未实现盈亏
- 个股明细（成本价、现价、盈亏%）
- 行业分布饼图
- 盈亏对比柱状图

**数据来源标识**：
- 持仓来源：`ibkr-positions` / `db-positions`
- 价格来源：`openbb-primary` / `ibkr-price-fallback`
- as-of 时间戳明确标注

---

### 场景2：运行 AI 分析

**路径**：`📊 持仓分析` → 底部 `🧠 TradingAgents 分析`

**操作**：
1. 从下拉框选择持仓标的（如 AAPL）
2. 点击 `运行 AI 分析`
3. 等待 30-120 秒（首次较慢）

**输出结果**：
- 📈 决策建议：BUY / SELL / HOLD
- 🎯 置信度百分比
- ⚠️ 风险等级评估
- 📄 完整分析报告

---

### 场景3：设置定投计划

**路径**：`🤖 自动交易控制` → `📆 自动定投调仓`

**创建计划**：
1. 输入计划名称：`每周定投QQQM`
2. 搜索并选择标的：`QQQM`
3. 设置金额：`$1000`
4. 选择频率：`每周`
5. 点击 `➕ 创建定投计划`

**查看执行**：
- 今日待执行计划会高亮显示
- 点击 `模拟执行` 测试流程
- 实际执行需开启自动化开关

---

### 场景4：配置定期分析

**路径**：`📅 定期分析`

**快速设置**：
1. 选择预设频率：`每日 (09:00)` 或 `美股开盘`
2. 勾选分析类型：`市场概览` + `持仓分析` + `风险评估`
3. 启用邮件通知（可选）
4. 保存配置

**Cron 语法**：支持自定义，如 `0 9 * * 1-5` 表示工作日9点

---

## ⚡ 进阶配置

### 配置1：多 LLM Provider（提升分析质量）

**路径**：`🔧 系统设置` → `数据与模型配置` → `TradingAgents`

**操作**：
1. 启用多个 provider（OpenAI + Gemini）
2. 分配权重（OpenAI 60%，Gemini 40%）
3. 点击 `🧪 测试` 验证每个 provider
4. 保存配置

**效果**：AI 分析将综合多个模型意见，提高可靠性

---

### 配置2：账户类型映射

**适用场景**：你有多个 IBKR 子账户（长线/短线分离）

**配置文件**：`configs/account_dna.yaml`

```yaml
account_type_mapping:
  rules:
    - name: "我的长线账户"
      account_id_pattern: "U1234567*LT*"  # 匹配包含 LT 的账户ID
      account_type: "long_term"
      priority: 10
    - name: "我的短线账户"
      account_id_pattern: "U1234567*ST*"
      account_type: "short_term"
      priority: 10
```

**效果**：持仓页可切换 `长线账户` / `短线账户` / `总账户` 视图

---

### 配置3：DNA 风控规则

**示例：限制单票仓位不超过 8%**

```yaml
# configs/account_dna.yaml
dna:
  constraints:
    max_single_position_pct: 8.0
    max_gross_exposure_pct: 120.0
    max_net_exposure_pct: 70.0
```

**生效方式**：
- 手动下单前自动检查
- 自动化交易时强制阻断超限订单
- Dashboard 显示合规检查结果

---

## 🐛 常见问题速查

### Q1: Dashboard 打不开？
```bash
# 检查容器状态
docker ps

# 重启 Dashboard
docker restart ibkr_dashboard

# 查看日志找错误
docker logs ibkr_dashboard --tail 50
```

### Q2: 持仓显示为空？
- 确认 IBKR Gateway 已启动且登录成功
- 检查 `⚙️ 账户配置` 中的连接测试
- 查看是否有防火墙阻止 4002 端口

### Q3: AI 分析报错"未安装 tradingagents"？
```bash
# 安装 TradingAgents（在项目根目录执行）
pip install git+https://github.com/TauricResearch/TradingAgents.git

# 重启 Dashboard
docker restart ibkr_dashboard
```

### Q4: 如何切换到真实账户？

⚠️ **警告：确保你已充分测试！**

1. 停止所有自动化交易
2. 修改 `.env`：
   ```bash
   IBKR_MODE=live
   IBKR_ACCOUNT_ID=your_live_account_id
   ```
3. 重启服务：
   ```bash
   docker compose restart
   ```
4. 重新连接测试

---

## 📚 下一步学习

| 你想做什么 | 查看文档 |
|-----------|---------|
| 了解所有功能细节 | [功能说明](./features.md) |
| 日常运维、故障排查 | [运维指南](./operations.md) |
| 深入理解架构设计 | [项目 README](../README.md) |
| 贡献代码 | [开发指南](./development.md) |

---

## 💡 最佳实践建议

1. **先用模拟盘跑1周**，熟悉所有功能再切实盘
2. **定期检查 DNA 合规报告**，优化你的风控规则
3. **开启邮件通知**，重要告警不错过
4. **每周 review AI 分析建议**，但不要盲目跟单
5. **备份配置文件**，特别是自定义的账户映射规则

---

**恭喜！你已经完成了 IBKR Daily Agent 的快速上手 🎉**

遇到问题？查看 [运维指南](./operations.md) 的故障排查章节。
