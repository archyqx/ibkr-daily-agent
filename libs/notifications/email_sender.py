"""邮件发送服务 - 支持配置验证、模板、重试。"""

from __future__ import annotations

import logging
import smtplib
from dataclasses import dataclass
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

logger = logging.getLogger(__name__)


@dataclass
class EmailConfig:
    """邮件配置。"""

    host: str
    port: int
    username: str
    password: str
    use_tls: bool = True
    sender_name: str = "IBKR Daily Agent"
    sender_email: str | None = None

    def __post_init__(self):
        if self.sender_email is None:
            self.sender_email = self.username


@dataclass
class EmailMessage:
    """邮件内容。"""

    subject: str
    body_html: str
    body_text: str
    to_addresses: list[str]
    cc_addresses: list[str] | None = None


class EmailSender:
    """邮件发送器。"""

    def __init__(self, config: EmailConfig):
        self.config = config
        self._server: smtplib.SMTP | None = None

    def _connect(self) -> smtplib.SMTP:
        """建立 SMTP 连接。"""
        server = smtplib.SMTP(self.config.host, self.config.port, timeout=10)

        if self.config.use_tls:
            server.starttls()

        server.login(self.config.username, self.config.password)
        return server

    def _ensure_connection(self) -> smtplib.SMTP:
        """确保连接可用。"""
        if self._server is None:
            self._server = self._connect()
        else:
            try:
                # 检查连接是否还活跃
                status = self._server.noop()[0]
                if status != 250:
                    self._server = self._connect()
            except Exception:
                self._server = self._connect()
        return self._server

    def send(
        self,
        message: EmailMessage,
        max_retries: int = 3,
    ) -> tuple[bool, str]:
        """发送邮件，支持重试。

        Returns:
            (success: bool, message: str)
        """
        for attempt in range(max_retries):
            try:
                server = self._ensure_connection()

                msg = MIMEMultipart("alternative")
                msg["Subject"] = message.subject
                msg["From"] = f"{self.config.sender_name} <{self.config.sender_email}>"
                msg["To"] = ", ".join(message.to_addresses)

                if message.cc_addresses:
                    msg["Cc"] = ", ".join(message.cc_addresses)

                # 添加纯文本和 HTML 版本
                part1 = MIMEText(message.body_text, "plain", "utf-8")
                part2 = MIMEText(message.body_html, "html", "utf-8")
                msg.attach(part1)
                msg.attach(part2)

                all_recipients = message.to_addresses.copy()
                if message.cc_addresses:
                    all_recipients.extend(message.cc_addresses)

                server.sendmail(
                    from_addr=self.config.sender_email,
                    to_addrs=all_recipients,
                    msg=msg.as_string(),
                )

                logger.info(f"Email sent successfully to {message.to_addresses}")
                return True, "发送成功"

            except Exception as e:
                logger.warning(f"Email send attempt {attempt + 1} failed: {e}")
                self._server = None  # 重置连接，下次重试会重新建立

                if attempt < max_retries - 1:
                    import time

                    time.sleep(2**attempt)  # 指数退避
                else:
                    logger.error(f"Email send failed after {max_retries} attempts")
                    return False, f"发送失败: {str(e)}"

        return False, "未知错误"

    def test_connection(self) -> tuple[bool, str]:
        """测试邮件配置是否正确。

        Returns:
            (success: bool, message: str)
        """
        try:
            server = self._connect()
            server.quit()
            return True, "连接成功"
        except smtplib.SMTPAuthenticationError:
            return False, "认证失败：用户名或密码错误"
        except smtplib.SMTPConnectError:
            return False, "连接失败：无法连接到 SMTP 服务器"
        except Exception as e:
            return False, f"错误: {str(e)}"

    def close(self) -> None:
        """关闭连接。"""
        if self._server:
            try:
                self._server.quit()
            except Exception:
                pass
            self._server = None


def load_email_config_from_yaml() -> EmailConfig | None:
    """从 YAML 配置加载邮件设置。"""
    from pathlib import Path

    import yaml

    config_path = Path("configs/account_dna.yaml")
    if not config_path.exists():
        return None

    try:
        with open(config_path, encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}

        email_cfg = data.get("scheduled_email", {})
        if not email_cfg.get("enabled", False):
            return None

        return EmailConfig(
            host=email_cfg.get("smtp_host", ""),
            port=email_cfg.get("smtp_port", 587),
            username=email_cfg.get("smtp_user", ""),
            password=email_cfg.get("smtp_password", ""),
            use_tls=email_cfg.get("smtp_secure", True),
            sender_name="IBKR Daily Agent",
            sender_email=email_cfg.get("smtp_user"),
        )
    except Exception as e:
        logger.error(f"Failed to load email config: {e}")
        return None


# 邮件模板
ANALYSIS_REPORT_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <style>
        body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
        .header {{ background-color: #4CAF50; color: white; padding: 20px; text-align: center; }}
        .content {{ padding: 20px; }}
        .metric {{ background-color: #f5f5f5; padding: 15px; margin: 10px 0; border-radius: 5px; }}
        .buy {{ color: #4CAF50; font-weight: bold; }}
        .sell {{ color: #f44336; font-weight: bold; }}
        .hold {{ color: #ff9800; font-weight: bold; }}
        .footer {{ text-align: center; padding: 20px; color: #666; font-size: 12px; }}
    </style>
</head>
<body>
    <div class="header">
        <h1>📈 IBKR Daily Agent 分析报告</h1>
        <p>{date}</p>
    </div>

    <div class="content">
        <h2>标的分析: {symbol}</h2>

        <div class="metric">
            <h3>AI 决策建议</h3>
            <p class="{decision_class}">{decision} ({confidence}% 置信度)</p>
            <p>风险等级: {risk_level}</p>
        </div>

        <div class="metric">
            <h3>分析摘要</h3>
            <p>{summary}</p>
        </div>

        <div class="metric">
            <h3>详细报告</h3>
            <p>{details}</p>
        </div>
    </div>

    <div class="footer">
        <p>本报告由 TradingAgents AI 自动生成，仅供参考，不构成投资建议。</p>
    </div>

    <div class="content">
        <h2>标的分析: {symbol}</h2>

        <div class="metric">
            <h3>AI 决策建议</h3>
            <p class="{decision_class}">{decision} ({confidence}% 置信度)</p>
            <p>风险等级: {risk_level}</p>
        </div>

        <div class="metric">
            <h3>分析摘要</h3>
            <p>{summary}</p>
        </div>

        <div class="metric">
            <h3>详细报告</h3>
            <p>{details}</p>
        </div>
    </div>

    <div class="footer">
        <p>IBKR Daily Agent © 2026</p>
    </div>

    <div class="metric">
        <h3>分析摘要</h3>
            <p>{summary}</p>
        </div>

        <div class="metric">
            <h3>详细报告</h3>
            <pre>{full_report}</pre>
        </div>
    </div>

    <div class="footer">
        <p>本报告由 TradingAgents AI 自动生成，仅供参考，不构成投资建议。</p>
        <p>IBKR Daily Agent © 2026</p>
    </div>
</body>
</html>
"""

DAILY_SUMMARY_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <style>
        body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
        .header {{ background-color: #2196F3; color: white; padding: 20px; text-align: center; }}
        .content {{ padding: 20px; }}
        .metric {{ background-color: #f5f5f5; padding: 15px; margin: 10px 0; border-radius: 5px; }}
        .positive {{ color: #4CAF50; }}
        .negative {{ color: #f44336; }}
        .footer {{ text-align: center; padding: 20px; color: #666; font-size: 12px; }}
        table {{ width: 100%; border-collapse: collapse; margin: 15px 0; }}
        th, td {{ padding: 12px; text-align: left; border-bottom: 1px solid #ddd; }}
        th {{ background-color: #f5f5f5; }}
    </style>
</head>
<body>
    <div class="header">
        <h1>📊 每日投资摘要</h1>
        <p>{date}</p>
    </div>

    <div class="content">
        <div class="metric">
            <h2>账户概览</h2>
            <p><strong>净资产:</strong> ${nav:,.2f} <span class="{nav_class}">{nav_change:+.2f}%</span></p>
            <p><strong>今日盈亏:</strong> <span class="{pnl_class}">${daily_pnl:+,}</span></p>
            <p><strong>持仓市值:</strong> ${positions_value:,.2f}</p>
        </div>

        <h2>今日执行</h2>
        <table>
            <tr>
                <th>时间</th>
                <th>操作</th>
                <th>标的</th>
                <th>结果</th>
            </tr>
            {execution_rows}
        </table>

        <h2>明日计划</h2>
        <ul>
            {upcoming_items}
        </ul>
    </div>

    <div class="footer">
        <p>IBKR Daily Agent © 2026</p>
    </div>
</body>
</html>
"""


def render_analysis_email(
    symbol: str,
    decision: str,
    confidence: float,
    risk_level: str,
    summary: str,
    full_report: str,
) -> EmailMessage:
    """渲染分析报告邮件。"""
    from datetime import datetime

    decision_class = {
        "buy": "buy",
        "sell": "sell",
        "hold": "hold",
    }.get(decision.lower(), "hold")

    html = ANALYSIS_REPORT_TEMPLATE.format(
        date=datetime.now().strftime("%Y-%m-%d %H:%M"),
        symbol=symbol,
        decision=decision.upper(),
        decision_class=decision_class,
        confidence=int(confidence * 100),
        risk_level=risk_level,
        summary=summary,
        full_report=full_report,
    )

    text = f"""
IBKR Daily Agent 分析报告
日期: {datetime.now().strftime("%Y-%m-%d %H:%M")}

标的: {symbol}
决策: {decision.upper()} ({int(confidence * 100)}% 置信度)
风险等级: {risk_level}

摘要:
{summary}

详细报告:
{full_report}

---
本报告由 TradingAgents AI 自动生成，仅供参考，不构成投资建议。
"""

    return EmailMessage(
        subject=f"📈 {symbol} 分析报告 - {decision.upper()}",
        body_html=html,
        body_text=text,
        to_addresses=[],  # 从配置读取
    )
