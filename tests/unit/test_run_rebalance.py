"""周频调仓 CLI 单元测试。"""

from typing import Protocol, cast

from apps.console.run_rebalance import build_parser


class ParsedArgs(Protocol):
    account_id: str
    config: str
    dry_run: bool


def test_run_rebalance_parser_defaults():
    """默认参数值正确。"""
    parser = build_parser()
    args = cast(ParsedArgs, cast(object, parser.parse_args([])))
    assert args.account_id is None  # 默认从.env 读取
    assert args.config == "configs/rebalancer.yaml"
    assert args.dry_run is False


def test_run_rebalance_parser_dry_run():
    """--dry-run 标志正确解析。"""
    parser = build_parser()
    args = cast(ParsedArgs, cast(object, parser.parse_args(["--dry-run"])))
    assert args.dry_run is True


def test_run_rebalance_parser_custom_account():
    """自定义账户 ID。"""
    parser = build_parser()
    args = cast(
        ParsedArgs, cast(object, parser.parse_args(["--account-id", "live-001"]))
    )
    assert args.account_id == "live-001"
