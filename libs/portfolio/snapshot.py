from __future__ import annotations

from typing import List

from libs.policy.gates import PortfolioSnapshot, Position
from libs.schemas.broker import AccountSnapshot, PositionSnapshot


def build_portfolio_snapshot(account_snapshot: AccountSnapshot, positions: List[PositionSnapshot]) -> PortfolioSnapshot:
    nav = account_snapshot.net_liquidation or 0.0
    cash = account_snapshot.total_cash or 0.0
    mapped_positions: List[Position] = []
    for pos in positions:
        notional = pos.market_value
        if notional is None and pos.market_price is not None:
            notional = pos.market_price * pos.quantity
        if notional is None:
            notional = 0.0
        pct = (notional / nav * 100) if nav > 0 else 0.0
        mapped_positions.append(
            Position(
                symbol=pos.symbol,
                notional=notional,
                pct=pct,
                sector=pos.sector,
                beta=pos.beta,
            )
        )

    return PortfolioSnapshot(nav=nav, cash=cash, positions=mapped_positions, mode="normal")
