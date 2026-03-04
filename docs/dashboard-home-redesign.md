# Dashboard 首页重设计方案

## 🎯 设计目标

让小白用户打开 Dashboard **第一眼**就能看到：
1. **我的账户状态**（净资产、现金、持仓）
2. **正在发生什么**（运行中的任务）
3. **即将发生什么**（待执行的计划）
4. **需要注意什么**（未分析的限价单）

---

## 📐 新首页布局

```mermaid
flowchart TB
    subgraph Header["🔝 顶部栏 - 全局控制"]
        AccountSelector["📁 账户选择器<br/>全部 | 长线 | 短线"]
        SystemStatus["🚦 系统状态<br/>🟢 IBKR 🟢 OpenBB 🟢 TradingAgents"]
        QuickRefresh["🔄 刷新数据"]
    end
    
    subgraph MetricsRow["💰 关键指标行"]
        M1["<b>净资产</b><br/>$100,000<br/><span style='color:green'>+2.3%</span>"]
        M2["<b>可用现金</b><br/>$40,000<br/>10%"]
        M3["<b>持仓市值</b><br/>$60,000<br/>60%"]
        M4["<b>今日盈亏</b><br/>+$500<br/><span style='color:green'>+0.5%</span>"]
    end
    
    subgraph MainContent["📊 主内容区"]
        subgraph LeftPanel["左侧面板 (60%)"]
            subgraph TaskBoard["▶️ 实时任务看板"]
                Running["🔥 运行中 (2)<br/>• AAPL 深度分析... 45%<br/>• QQQM 定投执行..."]
                Pending["⏳ 待执行 (3)<br/>• 09:30 开盘扫描<br/>• 14:00 再平衡检查<br/>• 16:00 日终报告"]
                Recent["✅ 最近完成<br/>• SPY 分析完成 - Buy 85%<br/>• TSLA 定投成功 $1000"]
            end
            
            subgraph OrdersPanel["📋 活跃订单面板"]
                Order1["🟡 AAPL BUY $150 x100<br/>状态: <b>未成交</b> | 已分析 ✅<br/><small>提交: 10:23 | 预计成交概率: 78%</small>"]
                Order2["🟠 TSLA SELL $250 x50<br/>状态: <b>部分成交 30/50</b> | 未分析 ⚠️<br/><button>立即分析</button>"]
            end
        end
        
        subgraph RightPanel["右侧面板 (40%)"]
            subgraph AccountTags["🏷️ 账户标签分布"]
                TagLT["长线账户<br/>3 标的 | $45K | +1.2%"]
                TagST["短线账户<br/>2 标的 | $15K | +3.8%"]
            end
            
            subgraph MarketOverview["📈 市场概览"]
                SPY["SPY: $450 ▲ +0.8%"]
                QQQ["QQQ: $380 ▲ +1.2%"]
                VIX["VIX: 18 ▼ -5%"]
            end
            
            subgraph Alerts["🔔 最新告警"]
                Alert1["⚠️ TSLA 波动率 > 30%"]
                Alert2["📧 日报已发送至邮箱"]
            end
        end
    end
    
    subgraph Sidebar["📌 侧边栏增强"]
        Nav["导航菜单"]
        ExternalLinks["📚 外部指南<br/>🔗 OpenBB 官方文档<br/>🔗 TradingAgents GitHub<br/>🔗 IBKR API 文档"]
        QuickActions["⚡ 快捷操作<br/>▶️ 运行今日分析<br/>🔄 执行调仓检查"]
    end
```

---

## 🔧 技术实现方案

### 1. 账户选择器组件

```python
# services/dashboard/components/account_selector.py
import streamlit as st
from libs.account.account_type_mapper import AccountTypeMapper

def render_account_selector():
    mapper = AccountTypeMapper()
    accounts = get_available_accounts()  # 从 DB 或 IBKR 获取
    
    cols = st.columns([2, 1, 1, 1])
    with cols[0]:
        selected = st.selectbox(
            "选择账户视图",
            ["全部账户", "长线账户", "短线账户"] + [f"账户: {a}" for a in accounts],
            key="account_selector"
        )
    
    # 显示当前选中账户的简要信息
    if "长线" in selected:
        st.caption("长线策略：低频交易，注重价值投资")
    elif "短线" in selected:
        st.caption("短线策略：高频监控，技术分析驱动")
```

### 2. 实时任务看板组件

```python
# services/dashboard/components/task_board.py
import streamlit as st
from libs.task_tracker.redis_store import RedisTaskStore

def render_task_board():
    store = RedisTaskStore()
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.markdown("#### 🔥 运行中")
        running_tasks = store.get_active_tasks()
        for task in running_tasks[:3]:  # 最多显示3个
            progress = task.progress_pct
            st.progress(progress / 100, text=f"{task.symbol} {task.task_type} {progress:.0f}%")
    
    with col2:
        st.markdown("#### ⏳ 待执行")
        pending = get_pending_schedules()  # 从定投计划、定时任务获取
        for item in pending[:3]:
            st.caption(f"• {item.time} {item.name}")
    
    with col3:
        st.markdown("#### ✅ 最近完成")
        recent = store.get_task_history(limit=3)
        for task in recent:
            status_icon = "✅" if task.status == "completed" else "❌"
            st.caption(f"{status_icon} {task.symbol} {task.task_type}")
```

### 3. 限价单面板组件

```python
# services/dashboard/components/orders_panel.py
import streamlit as st
from libs.db.repo import get_open_orders

def render_orders_panel():
    st.markdown("#### 📋 活跃限价单")
    
    orders = get_open_orders()
    
    for order in orders:
        col1, col2, col3 = st.columns([3, 1, 1])
        
        with col1:
            analysis_status = "✅" if has_analysis(order.symbol) else "⚠️ 未分析"
            st.markdown(f"""
            **{order.symbol}** {order.side} ${order.limit_price} x{order.quantity}
            <br><small>状态: {order.status} | 分析: {analysis_status}</small>
            """, unsafe_allow_html=True)
        
        with col2:
            if not has_analysis(order.symbol):
                if st.button(f"分析 {order.symbol}", key=f"analyze_{order.id}"):
                    run_analysis(order.symbol)
        
        with col3:
            if st.button(f"取消", key=f"cancel_{order.id}"):
                cancel_order(order.id)
```

### 4. 外部文档入口（侧边栏）

```python
# 在 app.py 的 sidebar 中添加
with st.sidebar:
    st.markdown("---")
    st.markdown("### 📚 外部指南")
    
    st.link_button(
        "📖 OpenBB 官方文档",
        "https://docs.openbb.co/platform",
        use_container_width=True
    )
    
    st.link_button(
        "🤖 TradingAgents GitHub",
        "https://github.com/TauricResearch/TradingAgents",
        use_container_width=True
    )
    
    st.link_button(
        "🏦 IBKR API 文档",
        "https://ib-insync.readthedocs.io/",
        use_container_width=True
    )
```

---

## 💾 TradingAgents 分析持久化方案

### 数据模型

```python
# libs/schemas/analysis.py
from pydantic import BaseModel
from datetime import datetime
from typing import Literal, Optional

class AnalysisResult(BaseModel):
    """AI 分析结果持久化模型。"""
    
    id: str  # UUID
    symbol: str
    analysis_time: datetime
    
    # 决策结果
    decision: Literal["buy", "sell", "hold"]
    confidence: float  # 0-1
    risk_level: Literal["low", "medium", "high"]
    
    # 多 provider 结果（用于交叉验证）
    provider_results: dict[str, dict]  # {"openai": {...}, "gemini": {...}}
    consensus_method: str  # "weighted_vote", "unanimous", etc.
    
    # 详细报告
    summary: str  # 一句话摘要
    full_report: str  # 完整分析报告
    
    # 关联
    triggered_by: str  # user/system/auto
    related_order_id: Optional[str] = None  # 关联的订单ID
    
    # 审计
    created_at: datetime
    expires_at: Optional[datetime] = None  # 分析结果有效期

class OrderAnalysisLink(BaseModel):
    """订单与分析结果的关联。"""
    
    order_id: str
    analysis_id: str
    is_validated: bool  # 是否经过人工确认
    validation_time: Optional[datetime] = None
    validator_notes: Optional[str] = None
```

### 数据库表结构

```sql
-- 007_analysis_results.sql
CREATE TABLE IF NOT EXISTS analysis_results (
    id UUID PRIMARY KEY,
    symbol VARCHAR(20) NOT NULL,
    analysis_time TIMESTAMPTZ NOT NULL,
    decision VARCHAR(10) NOT NULL,
    confidence NUMERIC(5,4) NOT NULL,
    risk_level VARCHAR(10) NOT NULL,
    provider_results JSONB NOT NULL DEFAULT '{}',
    consensus_method VARCHAR(50),
    summary TEXT,
    full_report TEXT,
    triggered_by VARCHAR(50) NOT NULL,
    related_order_id UUID REFERENCES orders(id),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    expires_at TIMESTAMPTZ
);

CREATE INDEX idx_analysis_symbol_time ON analysis_results(symbol, analysis_time DESC);
CREATE INDEX idx_analysis_order ON analysis_results(related_order_id);
```

---

## 📱 响应式设计考虑

| 屏幕尺寸 | 布局调整 |
|---------|---------|
| **桌面端** (>1200px) | 双列布局，左侧任务看板 + 右侧市场概览 |
| **平板端** (768-1200px) | 单列布局，堆叠显示 |
| **手机端** (<768px) | 隐藏部分详情，保留核心指标和紧急告警 |

---

## 🎨 UI 设计规范

### 颜色语义
- 🟢 绿色：盈利、成功、通过
- 🔴 红色：亏损、失败、阻断
- 🟡 黄色：警告、待确认、部分成交
- 🔵 蓝色：信息、进行中、系统正常

### 交互反馈
- 按钮点击后显示 spinner
- 长时间操作显示进度条
- 重要状态变化 toast 提示
