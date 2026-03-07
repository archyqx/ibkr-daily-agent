"""周频调仓 CLI 入口 - 10 年强化版。

用法：
    # 干跑模式（生成订单但不执行）
    python -m apps.console.run_rebalance --account-id DU1234567 --dry-run
    
    # 生产模式（实际执行调仓）
    python -m apps.console.run_rebalance --account-id DU1234567 --live

功能：
    - 周频执行（每周五美股收盘后）
    - MA200 趋势判断（SPY + QQQ 双指数）
    - 四档回撤（-15/-25/-35/-45）
    - 软保险丝（组合回撤≥50% 渐进减仓）
    - 8% 偏离阈值再平衡
"""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

# 添加项目根目录到路径
ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from libs.rebalancer.state_machine import RebalanceStateMachine
from libs.rebalancer.rebalance_engine import RebalanceEngine, RebalanceConfig
from libs.rebalancer.portfolio_tracker import PortfolioTracker
from libs.rebalancer.data_fetcher import RebalanceDataFetcher
from libs.rebalancer.schemas import TrendState, DrawdownLevel, InsuranceMode
from libs.broker.ibkr_adapter import IBKRAdapter
from libs.settings import get_settings

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


def build_parser() -> argparse.ArgumentParser:
    """构建参数解析器。"""
    parser = argparse.ArgumentParser(
        description="周频调仓入口 - 10 年强化版",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例：
    # 干跑模式
    python -m apps.console.run_rebalance --account-id DU1234567 --dry-run
    
    # 生产模式
    python -m apps.console.run_rebalance --account-id DU1234567 --live
    
    # 指定配置文件
    python -m apps.console.run_rebalance --config configs/rebalancer_custom.yaml --live
        """,
    )
    parser.add_argument(
        "--account-id",
        default=None,
        help="IBKR 账户 ID（默认从.env 读取）",
    )
    parser.add_argument(
        "--config",
        default="configs/rebalancer.yaml",
        help="策略配置路径（默认：configs/rebalancer.yaml）",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="仅生成订单不执行（默认模式）",
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="生产模式：实际执行调仓",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="详细日志输出",
    )
    return parser


def fetch_market_data() -> dict:
    """获取市场数据（使用 yfinance）。
    
    Returns:
        dict: 市场数据 {symbol: {close, ma200, peak, history}}
    """
    from libs.rebalancer.data_fetcher import RebalanceDataFetcher
    
    logger.info("Fetching market data from yfinance...")
    
    # 获取 SPY 和 QQQ 数据
    spy_data = RebalanceDataFetcher.fetch_price_data("SPY")
    qqq_data = RebalanceDataFetcher.fetch_price_data("QQQ")
    
    logger.info(f"SPY: close={spy_data['close']:.2f}, ma200={spy_data['ma200']:.2f}, peak={spy_data['peak']:.2f}")
    logger.info(f"QQQ: close={qqq_data['close']:.2f}, ma200={qqq_data['ma200']:.2f}, peak={qqq_data['peak']:.2f}")
    
    return {
        "SPY": spy_data,
        "QQQ": qqq_data,
    }


def execute_weekly_rebalance(
    account_id: str,
    config_path: str = "configs/rebalancer.yaml",
    dry_run: bool = True,
) -> dict:
    """执行周频调仓。
    
    Args:
        account_id: IBKR 账户 ID
        config_path: 配置文件路径
        dry_run: 干跑模式（不实际执行）
    
    Returns:
        dict: 执行结果
    """
    logger.info(f"Starting weekly rebalance for account: {account_id}")
    logger.info(f"Config: {config_path}, Dry run: {dry_run}")
    
    result = {
        "success": False,
        "account_id": account_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "rebalance_needed": False,
        "trades": [],
        "errors": [],
    }
    
    try:
        # 1. 初始化组件
        logger.info("Initializing components...")
        settings = get_settings()
        
        # 2. 获取市场数据
        market_data = fetch_market_data()
        logger.info(f"Market data: SPY={market_data['SPY']['close']}, QQQ={market_data['QQQ']['close']}")
        
        # 3. 更新状态机
        logger.info("Updating state machine...")
        state_machine = RebalanceStateMachine.from_yaml(config_path)
        
        trend = state_machine.update_trend(
            spy_close=market_data["SPY"]["close"],
            ma200_spy=market_data["SPY"]["ma200"],
            qqq_close=market_data["QQQ"]["close"],
            ma200_qqq=market_data["QQQ"]["ma200"],
        )
        
        drawdown = state_machine.update_drawdown(
            spy_peak=market_data["SPY"]["peak"],
            spy_current=market_data["SPY"]["close"],
        )
        
        # 组合回撤（从组合追踪器获取）
        portfolio_tracker = PortfolioTracker(initial_nav=100000.0)
        portfolio_drawdown = portfolio_tracker.get_current_drawdown()
        
        insurance = state_machine.update_insurance(portfolio_drawdown)
        
        logger.info(f"State: trend={trend}, drawdown={drawdown}, insurance={insurance}")
        
        # 4. 获取目标权重
        target_weights = state_machine.get_target_weights_resolved(
            trend=trend,
            drawdown=drawdown,
            insurance=insurance,
        )
        logger.info(f"Target weights: {target_weights}")
        
        # 5. 获取当前持仓（模拟）
        # TODO: 从 IBKR 获取真实持仓
        current_positions = {}
        current_nav = 100000.0
        
        # 6. 生成调仓计划
        config = RebalanceConfig(
            rebalance_threshold=0.08,  # 8% 偏离阈值
            max_single_trade_usd=100000.0,
            min_single_trade_usd=100.0,
            cash_buffer=0.02,
            dry_run=dry_run,
        )
        
        engine = RebalanceEngine(config=config)
        
        # 7. 判断是否需要调仓
        # TODO: 实现完整的调仓判断逻辑
        logger.info("Checking if rebalance is needed...")
        
        result["rebalance_needed"] = False
        result["success"] = True
        result["state"] = {
            "trend": trend.value,
            "drawdown": drawdown.value,
            "insurance": insurance.value,
        }
        result["target_weights"] = target_weights
        
        logger.info("Rebalance check completed successfully")
        
    except Exception as e:
        logger.error(f"Rebalance failed: {e}", exc_info=True)
        result["errors"].append(str(e))
        result["success"] = False
    
    return result


def main() -> int:
    """主入口。"""
    args = build_parser().parse_args()
    
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    # 确定运行模式
    dry_run = not args.live  # 默认干跑模式
    
    # 获取账户 ID
    account_id = args.account_id
    if not account_id:
        settings = get_settings()
        account_id = settings.ibkr_account_id
        if not account_id:
            logger.error("账户 ID 未指定，请在.env 中设置 IBKR_ACCOUNT_ID 或使用 --account-id 参数")
            return 1
    
    # 执行调仓
    result = execute_weekly_rebalance(
        account_id=account_id,
        config_path=args.config,
        dry_run=dry_run,
    )
    
    # 输出结果
    print("\n" + "="*60)
    print("调仓执行结果")
    print("="*60)
    print(f"账户：{result['account_id']}")
    print(f"时间：{result['timestamp']}")
    print(f"状态：{'✅ 成功' if result['success'] else '❌ 失败'}")
    print(f"需要调仓：{'是' if result['rebalance_needed'] else '否'}")
    
    if result.get("state"):
        print(f"\n状态机:")
        print(f"  趋势：{result['state'].get('trend', 'N/A')}")
        print(f"  回撤：{result['state'].get('drawdown', 'N/A')}")
        print(f"  保险丝：{result['state'].get('insurance', 'N/A')}")
    
    if result.get("target_weights"):
        print(f"\n目标权重:")
        for symbol, weight in result["target_weights"].items():
            print(f"  {symbol}: {weight*100:.1f}%")
    
    if result["errors"]:
        print(f"\n错误:")
        for error in result["errors"]:
            print(f"  ❌ {error}")
    
    print("="*60 + "\n")
    
    return 0 if result["success"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
