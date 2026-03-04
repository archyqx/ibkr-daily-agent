# IBKR Daily Agent 运维指南

## 🚀 部署架构

```
┌─────────────────────────────────────────────────────────────┐
│                        Docker Compose                        │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────┐  │
│  │   Dashboard  │  │Data Services │  │  IBKR Gateway    │  │
│  │  (Streamlit) │  │  (FastAPI)   │  │   (TWS/IBGW)     │  │
│  │   Port 8501  │  │  Port 8001   │  │   Port 4002      │  │
│  └──────┬───────┘  └──────┬───────┘  └──────────────────┘  │
│         │                 │                                  │
│         └────────┬────────┘                                  │
│                  │                                           │
│  ┌───────────────┴───────────────┐  ┌──────────────────┐   │
│  │        PostgreSQL 14          │  │   Redis 7.2      │   │
│  │       Port 5432               │  │   Port 6379      │   │
│  │  - positions_snapshots        │  │  - task_queue    │   │
│  │  - orders_history             │  │  - cache         │   │
│  │  - alert_events               │  │  - session_store │   │
│  └───────────────────────────────┘  └──────────────────┘   │
└─────────────────────────────────────────────────────────────┘
```

---

## 📋 日常运维清单

### 每日检查

```bash
# 1. 检查服务状态
docker compose ps

# 2. 查看 Dashboard 日志
docker logs ibkr_dashboard --tail 100

# 3. 检查 IBKR 连接
python -c "from libs.broker.ibkr_adapter import IBKRAdapter; ..."

# 4. 查看活跃任务
redis-cli SMEMBERS ibkr:active_tasks

# 5. 检查磁盘空间
df -h | grep ibkr-daily-agent-data
```

### 每周维护

```bash
# 1. 数据库备份
pg_dump -h localhost -U root ibkr_agent > backup_$(date +%Y%m%d).sql

# 2. 清理过期报告
find out/ -name "*.md" -mtime +30 -delete

# 3. Redis 内存检查
redis-cli INFO memory

# 4. 更新依赖（测试环境先验证）
pip list --outdated
```

### 每月维护

- 审查 DNA 合规通过率报告
- 优化 LLM API 成本分配
- 更新账户类型映射规则
- 归档历史交易数据

---

## 🔧 配置管理

### 修改配置流程

1. **编辑配置文件**
   ```bash
   vim configs/account_dna.yaml
   ```

2. **验证配置格式**
   ```bash
   python -c "import yaml; yaml.safe_load(open('configs/account_dna.yaml'))"
   ```

3. **热加载（支持的部分）**
   - Dashboard 页面会自动读取最新配置
   - 部分服务需重启：`docker restart ibkr_dashboard`

4. **敏感信息处理**
   - API Key 必须放 `.env` 文件
   - 禁止提交到 Git：`echo ".env" >> .gitignore`

### 环境变量优先级

```
运行时传入 > .env 文件 > 默认值
```

---

## 🚨 故障排查

### 场景 1: Dashboard 无法访问

**症状**：浏览器访问 `localhost:8501` 无响应

**排查步骤**：
```bash
# 1. 检查容器运行状态
docker ps | grep dashboard

# 2. 查看容器日志
docker logs ibkr_dashboard --tail 50

# 3. 检查端口占用
netstat -tlnp | grep 8501

# 4. 重启服务
docker restart ibkr_dashboard
```

### 场景 2: IBKR 连接失败

**症状**：持仓显示"IBKR 持仓获取失败"

**排查步骤**：
```bash
# 1. 确认 TWS/IB Gateway 已启动
# 2. 检查 API 设置（Edit > Global Configuration > API）
#    - Enable "ActiveX and Socket Clients" ✓
#    - Socket port: 4002 (或你配置的端口)
#    - Allow connections from localhost only: 取消勾选 (如果用Docker)

# 3. 测试连接
python -m apps.console.test_ibkr_connection

# 4. 检查防火墙
iptables -L | grep 4002
```

### 场景 3: TradingAgents 分析超时

**症状**：AI 分析一直转圈或报错

**解决方案**：
1. 检查网络连接（需要访问 OpenAI/Gemini API）
2. 增加超时时间：`configs/account_dna.yaml` → `tradingagents.timeout_seconds`
3. 切换到本地模式（如果有自建 API）
4. 查看详细错误：`docker logs ibkr_dashboard | grep -i error`

### 场景 4: Redis 连接失败

**症状**：任务状态不更新、缓存失效

**排查**：
```bash
# 1. 检查 Redis 容器
docker ps | grep redis

# 2. 测试连接
redis-cli ping

# 3. 检查内存使用
redis-cli INFO memory | grep used_memory_human

# 4. 如需清空（谨慎！）
redis-cli FLUSHDB
```

### 场景 5: DNA 合规误拦截

**症状**：正常交易被阻断

**处理**：
1. 查看具体违规项：Dashboard → 交易记录 → 合规详情
2. 临时调整阈值（仅紧急情况下）：
   ```yaml
   # configs/account_dna.yaml
   dna:
     constraints:
       max_single_position_pct: 10.0  # 临时提高上限
   ```
3. 重新评估 DNA 规则合理性

---

## 💾 备份与恢复

### 自动备份脚本

```bash
#!/bin/bash
# backup.sh - 添加到 crontab 每日执行

BACKUP_DIR="/backup/ibkr-daily-agent/$(date +%Y%m%d)"
mkdir -p $BACKUP_DIR

# 1. 数据库备份
docker exec ibkr_postgres pg_dump -U root ibkr_agent > $BACKUP_DIR/db.sql

# 2. 配置文件备份
cp configs/account_dna.yaml $BACKUP_DIR/
cp .env $BACKUP_DIR/  # 注意权限

# 3. Redis 数据备份 (如启用持久化)
cp -r ../ibkr-daily-agent-data/redis/data $BACKUP_DIR/redis/

# 4. 压缩
tar czf $BACKUP_DIR.tar.gz $BACKUP_DIR
rm -rf $BACKUP_DIR

# 5. 清理旧备份 (保留30天)
find /backup/ibkr-daily-agent -name "*.tar.gz" -mtime +30 -delete
```

### 灾难恢复

```bash
# 1. 停止服务
docker compose down

# 2. 恢复数据库
docker exec -i ibkr_postgres psql -U root ibkr_agent < backup_20260304/db.sql

# 3. 恢复配置
cp backup_20260304/account_dna.yaml configs/

# 4. 重启服务
docker compose up -d

# 5. 验证
python -m apps.console.health_check
```

---

## 📊 性能优化

### 数据库优化

```sql
-- 添加常用查询索引
CREATE INDEX idx_positions_account_ts ON position_snapshots(account_id, ts DESC);
CREATE INDEX idx_orders_status ON orders(status, created_at DESC);
CREATE INDEX idx_alerts_created ON alert_events(created_at DESC);

-- 定期清理（可配置为定时任务）
DELETE FROM position_snapshots WHERE ts < NOW() - INTERVAL '90 days';
VACUUM ANALYZE;
```

### Redis 优化

```bash
# 查看慢查询
redis-cli SLOWLOG get 10

# 内存优化配置 (redis.conf)
maxmemory 256mb
maxmemory-policy allkeys-lru
```

### Streamlit 优化

```python
# 使用缓存减少重复计算
@st.cache_data(ttl=300)
def get_expensive_data():
    pass

# 控制并发连接数
# .streamlit/config.toml
[server]
maxUploadSize = 200
enableCORS = false
```

---

## 🔐 安全加固

### 生产环境检查清单

- [ ] 所有默认密码已修改
- [ ] `.env` 文件权限设置为 600
- [ ] IBKR 使用 Paper 账户测试通过后再切 Live
- [ ] 开启 IBKR 双因素认证
- [ ] 限制 Dashboard 访问 IP（如有公网暴露）
- [ ] 启用 PostgreSQL SSL
- [ ] Redis 绑定 127.0.0.1（非 0.0.0.0）
- [ ] 定期轮换 API Key
- [ ] 审计日志开启并定期检查

### 网络安全

```bash
# 限制 Docker 端口暴露
# docker-compose.yml
services:
  dashboard:
    ports:
      - "127.0.0.1:8501:8501"  # 仅本机访问
```

---

## 📞 升级指南

### 版本升级流程

1. **备份当前环境**
2. **拉取新版本代码**
   ```bash
   git pull origin main
   ```
3. **检查迁移脚本**
   ```bash
   ls infra/migrations/
   python -m apps.console.migrate_db
   ```
4. **更新依赖**
   ```bash
   pip install -r requirements.txt
   ```
5. **冒烟测试**
   ```bash
   pytest tests/smoke/
   ```
6. **滚动重启**
   ```bash
   docker compose up -d --no-deps --build dashboard
   ```

### 回滚方案

```bash
# 紧急回滚到上一版本
git log --oneline -5  # 找到上一版本 commit
git checkout <commit_hash>
docker compose restart
```
