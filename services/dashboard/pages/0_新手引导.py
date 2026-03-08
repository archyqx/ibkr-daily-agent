"""新手引导问卷 v2 - 交互式投资计划配置（带动态预览）。"""

# pyright: reportMissingImports=false

import streamlit as st
import yaml
from pathlib import Path
from datetime import datetime


def calculate_max_drawdown(stock_pct, risk_type):
    """根据股票仓位和风险类型计算合理的最大回撤。
    
    逻辑：
    - 股票历史最大回撤约 50-60%
    - 根据股票仓位比例计算基础回撤
    - 根据风险类型调整（保守型风控更好）
    """
    # 股票仓位决定基础回撤（股票历史最大回撤约 50-60%）
    base_drawdown = stock_pct * 0.55
    
    # 风险类型调整
    if "保守" in risk_type:
        base_drawdown *= 0.7  # 保守型有更好的风控，回撤减少
    elif "稳健" in risk_type:
        base_drawdown *= 0.85
    # 进取/激进型不调整
    
    # 转换为百分比范围
    max_dd = base_drawdown * 100 + 5
    
    return f"< {max_dd:.0f}%"


def calculate_allocation(goal, risk, preferences, cash_ratio):
    """根据问卷答案动态计算资产配置。"""

    base_configs = {
        "保守型": {"stock": 0.3, "bond": 0.5, "cash": 0.2},
        "稳健型": {"stock": 0.5, "bond": 0.3, "cash": 0.2},
        "进取型": {"stock": 0.7, "bond": 0.2, "cash": 0.1},
        "激进型": {"stock": 0.9, "bond": 0.05, "cash": 0.05},
    }

    risk_type = next((k for k in base_configs if k in risk), "稳健型")
    base = base_configs[risk_type].copy()

    if cash_ratio:
        base["cash"] = cash_ratio / 100
        remaining = 1 - base["cash"]
        base["stock"] = remaining * (base["stock"] / (base["stock"] + base["bond"]))
        base["bond"] = remaining * (base["bond"] / (base["stock"] + base["bond"]))

    if "定投" in goal:
        base["cash"] = max(base["cash"], 0.1)

    stock_allocation = {}
    if "指数基金" in preferences:
        stock_allocation["SPY"] = base["stock"] * 0.5
        stock_allocation["QQQ"] = base["stock"] * 0.3
        stock_allocation["VTI"] = base["stock"] * 0.2
    if "个股" in preferences:
        stock_allocation["AAPL"] = base["stock"] * 0.1
        stock_allocation["MSFT"] = base["stock"] * 0.1
    if "债券" in preferences:
        base["bond"] *= 1.2
    if "黄金" in preferences:
        base["bond"] *= 0.8
        stock_allocation["GLD"] = base["stock"] * 0.1

    return {
        "stock": base["stock"],
        "bond": base["bond"],
        "cash": base["cash"],
        "stock_details": stock_allocation,
    }


def generate_recommendation_v2(
    goal, risk, preferences, frequency, cash_ratio, rebalance_threshold
):
    """生成推荐配置（v2 版本）。"""

    allocation = calculate_allocation(goal, risk, preferences, cash_ratio)
    stock_details = allocation["stock_details"]
    stock_str = (
        " + ".join([f"{k}({v * 100:.1f}%)" for k, v in stock_details.items()])
        if stock_details
        else "股票基金"
    )

    rec = {
        "account_type": "长线账户",
        "allocation_str": f"股票 ({allocation['stock'] * 100:.0f}%) + 债券 ({allocation['bond'] * 100:.0f}%) + 现金 ({allocation['cash'] * 100:.0f}%)",
        "stock_details": stock_details,
        "bond_allocation": {
            "BND": allocation["bond"] * 0.7,
            "TLT": allocation["bond"] * 0.3,
        },
        "cash_ratio": allocation["cash"],
        "rebalance_freq": "monthly"
        if "每月" in frequency
        else "quarterly"
        if "每季度" in frequency
        else "semi-annually",
        "rebalance_threshold": rebalance_threshold,
        "max_beta": 0.8 if "保守" in risk else 1.0 if "稳健" in risk else 1.3,
        "expected_return": "5-7%"
        if "保守" in risk
        else "8-10%"
        if "稳健" in risk
        else "12-15%",
        "max_drawdown": calculate_max_drawdown(allocation["stock"], risk),
    }

    rec["details"] = {
        "account_type": rec["account_type"],
        "asset_allocation": {
            "stock_pct": f"{allocation['stock'] * 100:.1f}%",
            "bond_pct": f"{allocation['bond'] * 100:.1f}%",
            "cash_pct": f"{allocation['cash'] * 100:.1f}%",
        },
        "stock_details": {k: f"{v * 100:.1f}%" for k, v in stock_details.items()}
        if stock_details
        else "系统自动配置",
        "rebalance": {
            "frequency": rec["rebalance_freq"],
            "threshold": f"±{rec['rebalance_threshold']}%",
        },
        "risk_control": {
            "max_beta": rec["max_beta"],
            "max_drawdown": rec["max_drawdown"],
        },
    }

    return rec


def save_configuration_v2(recommendation, account_name):
    """保存配置到 account_dna.yaml（v2 版本）。"""
    config_path = Path("configs/account_dna.yaml")

    if config_path.exists():
        with open(config_path, "r", encoding="utf-8") as f:
            config = yaml.safe_load(f) or {}
    else:
        config = {}

    if "accounts" not in config:
        config["accounts"] = {}

    config["accounts"][account_name] = {
        "enabled": True,
        "asset_allocation": {
            "stock_target": recommendation["stock_details"],
            "bond_target": recommendation["bond_allocation"],
            "cash_target": recommendation["cash_ratio"],
        },
        "rebalance": {
            "frequency": recommendation["rebalance_freq"],
            "threshold_type": "relative",  # relative=相对比例，absolute=绝对比例
            "threshold_pct": recommendation["rebalance_threshold"],  # 相对当前仓位的±%
            "alert_threshold_pct": recommendation["rebalance_threshold"] * 0.7,
            "description": f"各标的仓位偏离目标值±{recommendation['rebalance_threshold']}%时触发（相对比例）",
        },
        "risk_control": {
            "max_beta": recommendation["max_beta"],
        },
    }

    config_path.parent.mkdir(parents=True, exist_ok=True)
    with open(config_path, "w", encoding="utf-8") as f:
        yaml.dump(config, f, allow_unicode=True, default_flow_style=False)

    from libs.settings import get_settings

    env_file = Path(".env")
    if env_file.exists():
        lines = env_file.read_text(encoding="utf-8").splitlines()
        if not any(line.startswith("IBKR_MODE=") for line in lines):
            lines.append("IBKR_MODE=paper")
        env_file.write_text("\n".join(lines) + "\n", encoding="utf-8")

    get_settings.cache_clear()


st.set_page_config(page_title="新手引导", page_icon="🎯", layout="wide")
st.title("🎯 投资计划向导")
st.markdown("**完成以下问卷，系统将为您生成个性化的投资配置方案**")
st.markdown("---")

if "step" not in st.session_state:
    st.session_state.step = 1
if "answers" not in st.session_state:
    st.session_state.answers = {}

total_steps = 5
progress = st.session_state.step / total_steps
st.progress(progress)
st.caption(f"步骤 {st.session_state.step}/{total_steps}")

if st.session_state.step == 1:
    st.subheader("第 1 步：投资目标")

    goal = st.radio(
        "您的投资目标是什么？",
        [
            "长期增值（持有周期 > 1 年，追求稳健增长）",
            "中期配置（持有周期 3-12 个月，平衡收益）",
            "短期交易（持有周期 < 3 个月，追求超额收益）",
            "定投策略（定期定额投资，分散风险）",
        ],
        index=3,
        help="投资目标决定了调仓频率和风险控制策略",
    )

    st.info("💡 **推荐**：定投策略适合大多数投资者，分散风险，长期受益")

    col1, col2 = st.columns([1, 4])
    with col1:
        if st.button("下一步 →", type="primary", use_container_width=True):
            st.session_state.answers["goal"] = goal
            st.session_state.step = 2
            st.rerun()

elif st.session_state.step == 2:
    st.subheader("第 2 步：风险承受能力")

    risk_col1, risk_col2 = st.columns(2)
    with risk_col1:
        risk_tolerance = st.radio(
            "您能接受的最大回撤是多少？",
            [
                "保守型（最大回撤 < 10%）",
                "稳健型（最大回撤 10-20%）",
                "进取型（最大回撤 20-30%）",
                "激进型（最大回撤 > 30%）",
            ],
            index=1,
        )
    with risk_col2:
        risk_map = {
            "保守型": {"股票": 30, "债券": 50, "现金": 20},
            "稳健型": {"股票": 50, "债券": 30, "现金": 20},
            "进取型": {"股票": 70, "债券": 20, "现金": 10},
            "激进型": {"股票": 90, "债券": 5, "现金": 5},
        }

        risk_key = next((k for k in risk_map if k in risk_tolerance), "稳健型")
        alloc = risk_map[risk_key]

        st.metric("建议股票比例", f"{alloc['股票']}%")
        st.metric("建议债券比例", f"{alloc['债券']}%")
        st.metric("建议现金比例", f"{alloc['现金']}%")

    col1, col2 = st.columns([1, 4])
    with col1:
        if st.button("← 上一步", use_container_width=True):
            st.session_state.step = 1
            st.rerun()
        if st.button("下一步 →", type="primary", use_container_width=True):
            st.session_state.answers["risk_tolerance"] = risk_tolerance
            st.session_state.step = 3
            st.rerun()

elif st.session_state.step == 3:
    st.subheader("第 3 步：投资偏好")

    st.markdown("请选择您感兴趣的投资方式（可多选）")

    preferences = st.multiselect(
        "投资偏好",
        [
            "指数基金定投（SPY/QQQ 等宽基指数）",
            "个股价值投资（AAPL/MSFT 等优质公司）",
            "行业轮动（科技/医疗/金融等行业 ETF）",
            "量化交易（AI 信号驱动交易）",
            "债券配置（TLT/BND 等固定收益）",
            "黄金/大宗商品（GLD 等避险资产）",
        ],
        default=["指数基金定投（SPY/QQQ 等宽基指数）"],
    )

    if preferences:
        st.markdown("#### 📊 当前配置预览")
        alloc = calculate_allocation(
            st.session_state.answers.get("goal", ""),
            st.session_state.answers.get("risk_tolerance", ""),
            preferences,
            st.session_state.answers.get("cash_ratio", 10),
        )

        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("股票", f"{alloc['stock'] * 100:.0f}%")
        with col2:
            st.metric("债券", f"{alloc['bond'] * 100:.0f}%")
        with col3:
            st.metric("现金", f"{alloc['cash'] * 100:.0f}%")

        if alloc["stock_details"]:
            st.markdown("**股票内部配置**:")
            stock_str = " + ".join(
                [f"{k}({v * 100:.1f}%)" for k, v in alloc["stock_details"].items()]
            )
            st.info(stock_str)

    col1, col2 = st.columns([1, 4])
    with col1:
        if st.button("← 上一步", use_container_width=True):
            st.session_state.step = 2
            st.rerun()
        if st.button("下一步 →", type="primary", use_container_width=True):
            if not preferences:
                st.error("请至少选择一项投资偏好")
            else:
                st.session_state.answers["preferences"] = preferences
                st.session_state.step = 4
                st.rerun()

elif st.session_state.step == 4:
    st.subheader("第 4 步：仓位与调仓设置")

    col1, col2 = st.columns(2)

    with col1:
        cash_ratio = st.slider(
            "现金仓位比例 (%)",
            min_value=0,
            max_value=50,
            value=10,
            step=5,
            help="保留多少现金用于抄底或应急",
        )

        rebalance_threshold = st.slider(
            "调仓阈值 (%)",
            min_value=3,
            max_value=20,
            value=5,
            step=1,
            help="仓位偏离目标多少时自动调仓",
        )

    with col2:
        alloc = calculate_allocation(
            st.session_state.answers.get("goal", ""),
            st.session_state.answers.get("risk_tolerance", ""),
            st.session_state.answers.get("preferences", []),
            cash_ratio,
        )

        st.markdown("#### 📊 实时配置")
        st.metric("股票比例", f"{alloc['stock'] * 100:.0f}%")
        st.metric("债券比例", f"{alloc['bond'] * 100:.0f}%")
        st.metric("现金比例", f"{alloc['cash'] * 100:.0f}%")

        st.info(f"""
        **调仓规则**:
        - 告警阈值：±{rebalance_threshold * 0.7:.0f}%（达到此值发送告警）
        - 调仓阈值：±{rebalance_threshold:.0f}%（达到此值自动调仓）
        - 示例：SPY 目标 30%，实际持仓 < 25% 或 > 35% 时触发调仓
        """)

    frequency = st.radio(
        "调仓频率",
        [
            "每月一次（适合定投策略）",
            "每季度一次（适合中长期配置）",
            "每半年一次（适合长期投资）",
            "根据市场信号（AI 智能决策）",
        ],
        index=0,
    )

    col1, col2 = st.columns([1, 4])
    with col1:
        if st.button("← 上一步", use_container_width=True):
            st.session_state.step = 3
            st.rerun()
        if st.button("下一步 →", type="primary", use_container_width=True):
            st.session_state.answers["cash_ratio"] = cash_ratio
            st.session_state.answers["rebalance_threshold"] = rebalance_threshold
            st.session_state.answers["frequency"] = frequency
            st.session_state.step = 5
            st.rerun()

elif st.session_state.step == 5:
    st.subheader("第 5 步：确认配置方案")

    answers = st.session_state.answers
    goal = answers.get("goal", "")
    risk = answers.get("risk_tolerance", "")
    preferences = answers.get("preferences", [])
    frequency = answers.get("frequency", "")
    cash_ratio = answers.get("cash_ratio", 10)
    rebalance_threshold = answers.get("rebalance_threshold", 5)

    recommendation = generate_recommendation_v2(
        goal, risk, preferences, frequency, cash_ratio, rebalance_threshold
    )

    st.markdown("### 📊 系统推荐配置")

    col1, col2 = st.columns(2)
    with col1:
        st.markdown(f"**账户类型**: {recommendation['account_type']}")
        st.markdown(f"**资产配置**: {recommendation['allocation_str']}")
        st.markdown(f"**调仓频率**: {recommendation['rebalance_freq']}")
        st.markdown(f"**调仓阈值**: ±{recommendation['rebalance_threshold']}%")
        st.markdown(f"**风险控制**: Beta ≤ {recommendation['max_beta']}")

    with col2:
        st.markdown(f"**预期年化**: {recommendation['expected_return']}")
        st.markdown(f"**最大回撤**: {recommendation['max_drawdown']}")

        if recommendation["stock_details"]:
            st.markdown("**股票配置明细**:")
            for symbol, pct in recommendation["stock_details"].items():
                st.text(f"  {symbol}: {pct * 100:.1f}%")

    st.markdown("---")

    st.markdown("### ⚙️ 手动调整配置（可选）")

    with st.expander("✏️ 调整股票配置", expanded=False):
        if recommendation["stock_details"]:
            stock_cols = st.columns(min(len(recommendation["stock_details"]), 5))
            new_stock_alloc = {}
            for idx, (symbol, pct) in enumerate(
                recommendation["stock_details"].items()
            ):
                with stock_cols[idx % len(stock_cols)]:
                    new_pct = st.number_input(
                        f"{symbol} (%)",
                        min_value=0.0,
                        max_value=100.0,
                        value=pct * 100,
                        step=1.0,
                    )
                    new_stock_alloc[symbol] = new_pct / 100

            total = sum(new_stock_alloc.values())
            if abs(total - 1.0) > 0.01:
                st.warning(f"⚠️ 股票配置总和为 {total * 100:.1f}%，应为 100%")
        else:
            st.info("""
            **暂无股票配置，系统将根据您的偏好自动配置**
            
            💡 **如何配置股票？**
            1. 保存当前配置后，前往 **⚙️ 账户配置** 页面
            2. 在 **自动交易配置** 区域设置具体标的
            3. 或重新完成问卷，在第 3 步选择更多投资偏好
            
            **系统自动配置规则**：
            - 选择"指数基金" → 配置 SPY/QQQ/VTI
            - 选择"个股" → 配置 AAPL/MSFT
            - 选择"债券" → 增加 BND/TLT 比例
            - 选择"黄金" → 配置 GLD
            """)

    st.markdown("### ⚙️ 详细配置参数")
    st.json(recommendation["details"])

    account_name = st.text_input("账户名称", value="主账户", help="给这个配置起个名字")

    col1, col2, col3 = st.columns([1, 1, 2])
    with col1:
        if st.button("← 上一步", use_container_width=True):
            st.session_state.step = 4
            st.rerun()
    with col2:
        if st.button("🔄 重新答题", use_container_width=True):
            st.session_state.step = 1
            st.session_state.answers = {}
            st.rerun()
    with col3:
        if st.button("✅ 接受并保存配置", type="primary", use_container_width=True):
            save_configuration_v2(recommendation, account_name)
            st.success(f"✅ 配置已保存到 '{account_name}'！即将跳转到首页...")
            st.balloons()
            import time

            time.sleep(2)
            st.switch_page("app.py")

with st.sidebar:
    st.markdown("### ℹ️ 使用说明")
    st.markdown("""
    **本问卷将帮助您：**
    - 明确投资目标和风险偏好
    - 生成个性化配置方案
    - 设置仓位波动范围
    - 配置自动调仓阈值
    
    **预计用时：** 3-5 分钟
    
    **配置灵活性：**
    - 第 5 步可手动调整最终配置
    - 支持多账户配置
    - 调仓阈值可自定义
    """)

    st.markdown("---")

    if st.button("📋 查看当前配置"):
        config_path = Path("configs/account_dna.yaml")
        if config_path.exists():
            with open(config_path, "r", encoding="utf-8") as f:
                config = yaml.safe_load(f)
            st.json(config)
        else:
            st.info("暂无配置")
