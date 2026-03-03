"""周频调仓 CLI 入口。

用法：python -m apps.console.run_rebalance --account-id paper-001 --dry-run
"""

from __future__ import annotations

import argparse


def build_parser() -> argparse.ArgumentParser:
    """构建参数解析器。"""
    parser = argparse.ArgumentParser(description="周频调仓入口")
    _ = parser.add_argument("--account-id", default="paper-001", help="IBKR 账户 ID")
    _ = parser.add_argument(
        "--config", default="configs/rebalancer.yaml", help="策略配置路径"
    )
    _ = parser.add_argument("--dry-run", action="store_true", help="仅生成订单不执行")
    return parser


def main() -> int:
    """主入口。"""
    _args = build_parser().parse_args()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
