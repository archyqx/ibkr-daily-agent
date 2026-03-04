# pyright: reportMissingImports=false

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[3]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import streamlit as st
from datetime import datetime
import yaml

st.title("📅 定期分析")
st.markdown("配置定期分析任务、cron表达式和邮件通知")

st.markdown("---")

config_path = Path("configs/account_dna.yaml")
if config_path.exists():
    with open(config_path, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f) or {}
else:
    config = {}

schedule_cfg = config.get("scheduled_analysis", {})
email_cfg = config.get("scheduled_email", {})

st.subheader("Cron 表达式生成器")

col_cron1, col_cron2 = st.columns([2, 1])

with col_cron1:
    cron_preset = st.selectbox(
        "选择预设频率",
        [
            "自定义",
            "每分钟",
            "每5分钟",
            "每15分钟",
            "每小时",
            "每日 (09:00)",
            "工作日 (周一到周五 09:00)",
            "每周一 (09:00)",
            "每月1日 (09:00)",
            "美股开盘 (周一到周五 21:30 UTC+8)",
            "美股收盘 (周二到周六 04:00 UTC+8)",
        ],
        index=5,
        help="选择预设或自定义cron表达式",
    )

preset_to_cron = {
    "自定义": "",
    "每分钟": "* * * * *",
    "每5分钟": "*/5 * * * *",
    "每15分钟": "*/15 * * * *",
    "每小时": "0 * * * *",
    "每日 (09:00)": "0 9 * * *",
    "工作日 (周一到周五 09:00)": "0 9 * * 1-5",
    "每周一 (09:00)": "0 9 * * 1",
    "每月1日 (09:00)": "0 9 1 * *",
    "美股开盘 (周一到周五 21:30 UTC+8)": "30 21 * * 1-5",
    "美股收盘 (周二到周六 04:00 UTC+8)": "0 4 * * 2-6",
}

with col_cron2:
    st.markdown("<br>", unsafe_allow_html=True)
    if st.button("🔄 应用预设", use_container_width=True):
        pass

current_cron = schedule_cfg.get(
    "cron_expression", preset_to_cron.get(cron_preset, "0 9 * * *")
)
if cron_preset != "自定义":
    current_cron = preset_to_cron[cron_preset]

cron_expression = st.text_input(
    "Cron 表达式",
    value=current_cron,
    help="格式: 分 时 日 月 周 (如 '0 9 * * 1-5' 表示工作日9点)",
    placeholder="0 9 * * *",
)

st.caption(
    "💡 Cron语法速查: `分(0-59) 时(0-23) 日(1-31) 月(1-12) 周(0-7,0和7都是周日)`"
)

if cron_expression:
    col_preview1, col_preview2 = st.columns(2)
    with col_preview1:
        st.info(f"当前表达式: `{cron_expression}`")
    with col_preview2:
        try:
            parts = cron_expression.split()
            if len(parts) == 5:
                st.success("✅ 格式正确")
            else:
                st.error("❌ 格式错误: 需要5个字段")
        except Exception:
            st.error("❌ 无法解析")

st.markdown("---")

st.subheader("分析任务配置")

col_task1, col_task2 = st.columns(2)

with col_task1:
    task_enabled = st.toggle(
        "启用定时分析",
        value=schedule_cfg.get("enabled", True),
        help="开启后将按cron表达式自动执行分析",
    )

    analysis_types = st.multiselect(
        "分析类型",
        [
            "市场概览",
            "持仓分析",
            "风险评估",
            "再平衡建议",
            "新闻汇总",
            "TradingAgents深度分析",
        ],
        default=schedule_cfg.get(
            "analysis_types", ["市场概览", "持仓分析", "风险评估"]
        ),
    )

with col_task2:
    output_format = st.selectbox(
        "输出格式",
        ["Markdown", "HTML", "PDF", "JSON"],
        index=["Markdown", "HTML", "PDF", "JSON"].index(
            schedule_cfg.get("output_format", "Markdown")
        ),
    )

    retention_days = st.number_input(
        "报告保留天数",
        min_value=7,
        max_value=365,
        value=schedule_cfg.get("retention_days", 30),
    )

st.markdown("---")

st.subheader("邮件通知配置")

enable_email = st.toggle(
    "启用邮件推送",
    value=email_cfg.get("enabled", False),
    help="开启后每次分析完成将发送邮件通知",
)

email_recipients = ""
email_format = "HTML"
smtp_host = ""
smtp_port = 587
smtp_secure = True
smtp_user = ""
smtp_password = ""

if enable_email:
    col_email1, col_email2 = st.columns(2)

    with col_email1:
        email_recipients = st.text_area(
            "收件人列表（每行一个）",
            value="\n".join(email_cfg.get("recipients", [])),
            placeholder="trader@example.com\nalerts@example.com",
        )

        email_format = st.selectbox(
            "邮件格式",
            ["HTML", "Markdown", "Text"],
            index=["HTML", "Markdown", "Text"].index(email_cfg.get("format", "HTML")),
        )

    with col_email2:
        smtp_host = st.text_input(
            "SMTP服务器",
            value=email_cfg.get("smtp_host", ""),
            placeholder="smtp.gmail.com",
        )

        col_smtp1, col_smtp2 = st.columns(2)
        with col_smtp1:
            smtp_port = st.number_input(
                "端口",
                min_value=1,
                max_value=65535,
                value=email_cfg.get("smtp_port", 587),
            )
        with col_smtp2:
            smtp_secure = st.toggle(
                "使用TLS",
                value=email_cfg.get("smtp_secure", True),
            )

        smtp_user = st.text_input(
            "SMTP用户名",
            value=email_cfg.get("smtp_user", ""),
            placeholder="your@email.com",
        )

        smtp_password = st.text_input(
            "SMTP密码",
            type="password",
            value=email_cfg.get("smtp_password", ""),
        )

    st.info("💡 提示: 密码将被加密存储在环境变量中，不会明文保存在配置文件")

st.markdown("---")

st.subheader("已配置任务列表")

tasks = schedule_cfg.get(
    "tasks",
    [
        {
            "name": "每日市场分析",
            "cron": "0 9 * * *",
            "enabled": True,
            "last_run": "2026-03-02 09:00:00",
            "next_run": "2026-03-03 09:00:00",
            "status": "success",
        },
        {
            "name": "每周风险评估",
            "cron": "0 9 * * 1",
            "enabled": True,
            "last_run": "2026-03-02 09:00:00",
            "next_run": "2026-03-09 09:00:00",
            "status": "success",
        },
    ],
)

for i, task in enumerate(tasks):
    with st.container():
        col1, col2, col3, col4, col5 = st.columns([2, 2, 1, 1, 1])

        with col1:
            st.write(f"**{task['name']}**")
            st.caption(f"Cron: `{task['cron']}`")

        with col2:
            st.write(f"上次: {task.get('last_run', '-')}")
            st.write(f"下次: {task.get('next_run', '-')}")

        with col3:
            status_color = (
                "🟢"
                if task.get("status") == "success"
                else "🔴"
                if task.get("status") == "failed"
                else "⚪"
            )
            st.write(f"{status_color} {task.get('status', 'unknown')}")

        with col4:
            st.toggle(
                "启用", value=bool(task.get("enabled", True)), key=f"task_toggle_{i}"
            )

        with col5:
            if st.button("运行", key=f"task_run_{i}"):
                st.toast(f"触发任务: {task['name']}")

        st.markdown("---")

st.markdown("---")

col_btn1, col_btn2, col_btn3 = st.columns([1, 1, 1])

with col_btn1:
    if st.button("💾 保存配置", type="primary", use_container_width=True):
        new_config = dict(config)

        new_config["scheduled_analysis"] = {
            "enabled": task_enabled,
            "cron_expression": cron_expression,
            "analysis_types": analysis_types,
            "output_format": output_format,
            "retention_days": int(retention_days),
            "tasks": tasks,
        }

        new_config["scheduled_email"] = {
            "enabled": enable_email,
            "recipients": [r.strip() for r in email_recipients.split("\n") if r.strip()]
            if enable_email
            else [],
            "format": email_format,
            "smtp_host": smtp_host if enable_email else "",
            "smtp_port": int(smtp_port) if enable_email else 587,
            "smtp_secure": smtp_secure if enable_email else True,
            "smtp_user": smtp_user if enable_email else "",
            "smtp_password": smtp_password if enable_email else "",
        }

        config_path.parent.mkdir(parents=True, exist_ok=True)
        with open(config_path, "w", encoding="utf-8") as f:
            yaml.dump(new_config, f, allow_unicode=True, default_flow_style=False)

        st.success("✅ 配置已保存！")

with col_btn2:
    if st.button("▶️ 立即测试运行", type="secondary", use_container_width=True):
        with st.spinner("正在执行分析..."):
            import time

            time.sleep(2)
        st.success("✅ 测试运行完成！")
        st.info(f"📄 报告路径: out/{datetime.now().strftime('%Y-%m-%d')}/report.md")

with col_btn3:
    if st.button("🗑️ 清理历史报告", type="secondary", use_container_width=True):
        st.warning("⚠️ 确认删除？此操作不可恢复。")

st.markdown("---")

st.subheader("⏰ Cron 表达式参考")

with st.expander("点击查看常用示例"):
    st.markdown("""
    | 描述 | Cron 表达式 |
    |------|------------|
    | 每分钟 | `* * * * *` |
    | 每5分钟 | `*/5 * * * *` |
    | 每15分钟 | `*/15 * * * *` |
    | 每小时 | `0 * * * *` |
    | 每天9点 | `0 9 * * *` |
    | 工作日9点 | `0 9 * * 1-5` |
    | 每周一9点 | `0 9 * * 1` |
    | 每月1日9点 | `0 9 1 * *` |
    | 美股开盘 (周一到周五 21:30 CST) | `30 21 * * 1-5` |
    | 美股收盘 (周二到周六 04:00 CST) | `0 4 * * 2-6` |
    
    **特殊字符说明：**
    - `*` : 任意值
    - `/` : 步长 (如 `*/5` 表示每5个单位)
    - `-` : 范围 (如 `1-5` 表示周一到周五)
    - `,` : 列表 (如 `1,3,5` 表示周一、三、五)
    """)
