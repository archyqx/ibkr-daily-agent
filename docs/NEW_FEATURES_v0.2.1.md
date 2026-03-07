# 新功能更新说明

**版本**: v0.2.1  
**更新日期**: 2026-03-07  
**更新类型**: 功能增强 + UI 优化

---

## 📋 更新概览

本次更新主要包含以下功能：

1. **定期分析页面优化** - 布局改进、联动逻辑增强
2. **数据与模型配置增强** - 高级 YAML 编辑器
3. **交易前审核页面** - 全新综合审核视图
4. **补仓限制功能** - 按资产类别的频率控制

---

## ✨ 功能详情

### 1. 定期分析页面优化 (页面 3)

#### 改进内容
- **Cron 语法速查框布局优化**
  - 从右侧窄列移到全宽区域
  - 更清晰易读，方便参考
  
- **全局开关联动增强**
  - 启用/禁用"定时分析"时，分析类型、输出格式、保留天数自动联动
  - 全局关闭时，所有配置项自动禁用
  
- **邮件配置位置调整**
  - 从任务列表上方移到下方
  - 更符合逻辑层级：任务配置 → 任务列表 → 邮件通知

#### 使用方式
```
Dashboard → 📅 定期分析
```

#### 联动逻辑
- 全局开关关闭 → 所有任务自动禁用
- 全局开关开启 → 任务保持上次状态
- 任务开关状态实时同步到配置

---

### 2. 数据与模型配置增强 (页面 6)

#### 新增功能
- **高级 YAML 编辑器标签页**
  - 第 5 个标签页："📝 高级 YAML"
  - 直接编辑完整的 `account_dna.yaml`
  - 保存前自动校验 YAML 格式
  - 支持一键保存并重新加载

#### 使用方式
```
Dashboard → 🧩 数据与模型配置 → 📝 高级 YAML
```

#### 功能特点
- ✅ 实时显示当前配置
- ✅ YAML 语法校验
- ✅ 错误提示
- ✅ 保存后自动刷新

---

### 3. 交易前审核页面 (全新页面 7)

#### 功能概述
整合三大审核源的综合视图：
- **预检查** (PreTradeCheck)
- **DNA 合规** (DNA Compliance)
- **TradingAgents 分析**

#### 使用方式
```
Dashboard → 🔍 交易前审核
```

#### 页面结构

**1. 审核输入区**
- 交易标的、方向、数量、价格
- 账户 ID、净值
- 高级选项（可用现金、标签）

**2. 审核总览**
- 4 个关键指标卡片：
  - 预检查结果
  - DNA 合规结果
  - TA 决策 + 置信度
  - 综合结果（可执行/阻断）

**3. 预检查详情**
- 5 项检查表格：
  - ✅ 账户余额检查
  - ✅ 持仓集中度检查
  - ✅ 风险限额检查
  - ✅ 市场环境检查
  - ✅ 订单合理性检查

**4. DNA 合规详情**
- 硬阻断/软阻断/警告展示
- 建议操作（允许/阻断/需审核）
- 持仓影响分析

**5. TradingAgents 深度分析**
- 决策（BUY/SELL/HOLD）
- 置信度百分比
- 风险等级
- 完整分析报告（Markdown 格式）

#### 后端模块
- `libs/execution/pre_trade_check.py`
- `libs/execution/dna_compliance.py`
- `libs/tradingagents_adapter/analyzer.py`

---

### 4. 补仓限制功能

#### 功能概述
按资产类别设置补仓频率和条件限制，防止过度交易。

#### 配置位置
```yaml
# configs/account_dna.yaml
pretrade_gate:
  asset_class_topup_rules:
    enabled: true
    symbol_to_asset_group:
      AAPL: "large_cap"
      TSLA: "large_cap"
      IWM: "small_cap"
      SPY: "index"
      QQQ: "index"
    rules:
      - asset_group: "large_cap"
        min_interval_days: 7
        max_times_per_week: 1
        max_times_per_month: 4
        min_deviation_pct: 5.0
        max_position_multiple: 2.0
      
      - asset_group: "small_cap"
        min_interval_days: 14
        max_times_per_week: 0
        max_times_per_month: 2
        min_deviation_pct: 10.0
        max_position_multiple: 1.5
      
      - asset_group: "index"
        min_interval_days: 3
        max_times_per_week: 2
        max_times_per_month: 8
        min_deviation_pct: 3.0
        max_position_multiple: 3.0
```

#### 规则说明

**资产类别分类**:
- `large_cap` - 大盘股（如 AAPL, MSFT）
- `small_cap` - 小盘股（如 IWM 成分股）
- `index` - 指数 ETF（如 SPY, QQQ）
- `etf` - 行业 ETF
- `crypto` - 加密货币相关

**限制参数**:
- `min_interval_days` - 最小补仓间隔天数
- `max_times_per_week` - 每周最多补仓次数
- `max_times_per_month` - 每月最多补仓次数
- `min_deviation_pct` - 最小偏离百分比（低于此值不触发补仓）
- `max_position_multiple` - 补仓后最大为原仓位的倍数

#### 检查逻辑
```python
# libs/policy/gates.py
check_topup_frequency_by_asset_class(
    policy, proposal, snapshot, last_trades
)
```

**检查项**:
1. 最小间隔检查 - 上次买入至今的天数
2. 每周次数检查 - 过去 7 天买入次数
3. 每月次数检查 - 过去 30 天买入次数
4. 卖出操作自动豁免

#### 违规处理
- 默认作为 **软阻断** (soft_blocks)
- 可在配置中升级为硬阻断：
```yaml
pretrade_gate:
  hard_blocks:
    - "check_topup_frequency_by_asset_class"
```

#### 实现模块
- `libs/policy/schemas.py` - `TopupRule`, `AssetClassTopupRules`
- `libs/policy/gates.py` - `check_topup_frequency_by_asset_class()`

---

## 🔧 技术细节

### 文件变更

#### 新增文件
- `services/dashboard/pages/7_交易前审核.py` (全新页面)

#### 修改文件
- `services/dashboard/pages/3_定期分析.py` - 布局优化
- `services/dashboard/pages/6_数据与模型配置.py` - YAML 编辑器
- `libs/policy/schemas.py` - 补仓规则 Schema
- `libs/policy/gates.py` - 补仓频率检查函数

### 依赖关系
- 无新增外部依赖
- 所有功能基于现有模块扩展

### 兼容性
- ✅ 向后兼容现有配置
- ✅ 补仓规则默认关闭（需手动启用）
- ✅ 不影响现有交易流程

---

## 📖 使用指南

### 快速开始

#### 1. 体验交易前审核
```bash
# 启动 Dashboard
streamlit run services/dashboard/app.py --server.port=8501

# 浏览器访问
http://localhost:8501

# 导航到
🔍 交易前审核 → 输入交易参数 → 执行交易前审核
```

#### 2. 配置补仓限制
```bash
# 编辑配置文件
vim configs/account_dna.yaml

# 添加资产类别映射和规则
# (参考上方配置示例)

# 保存后重启 Dashboard
```

#### 3. 使用高级 YAML 编辑器
```bash
# 导航到
🧩 数据与模型配置 → 📝 高级 YAML

# 直接编辑配置
# 点击"校验 YAML"验证格式
# 点击"保存 YAML 配置"应用
```

---

## ⚠️ 注意事项

### 交易前审核
- 当前为演示模式（`use_db=False`）
- 实际交易前请确保：
  - IBKR 连接正常
  - 账户数据权限正确
  - DNA 配置已加载

### 补仓限制
- 首次使用需配置 `symbol_to_asset_group` 映射
- 建议从宽松规则开始，逐步收紧
- 定期检查审计日志确认规则生效

### 高级 YAML 编辑器
- 保存前务必备份原配置
- 校验通过后再保存
- 格式错误会导致配置加载失败

---

## 🧪 测试验证

### 已通过测试
- ✅ 所有页面语法检查 (`py_compile`)
- ✅ AST 结构验证
- ✅ 核心模块导入测试
- ✅ 补仓频率函数集成验证

### 待测试项
- [ ] 实际 IBKR 连接下的交易前审核
- [ ] 补仓限制在生产环境的阻断效果
- [ ] 高级 YAML 编辑器的保存/加载循环

---

## 📝 后续计划

### 短期 (v0.2.2)
- [ ] 历史审核记录页面
- [ ] 补仓限制 Dashboard 配置 UI
- [ ] 审计日志可视化

### 中期 (v0.3.0)
- [ ] 实际数据库集成的交易审计
- [ ] 多账户补仓限制同步
- [ ] 智能补仓建议生成

---

## 📞 问题反馈

如有问题或建议，请通过以下方式反馈：
- GitHub Issues: [提交 Issue](https://github.com/archyqx/ibkr-daily-agent/issues)
- 文档位置：`docs/audit/NEW_FEATURES_TEST_REPORT.md`

---

**更新完成时间**: 2026-03-07  
**测试状态**: ✅ 语法检查通过 | ⏳ 运行时测试待验证  
**文档状态**: ✅ 已更新
