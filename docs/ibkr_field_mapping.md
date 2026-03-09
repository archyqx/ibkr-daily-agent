# IBKR Field Mapping → Broker Schemas
_Last updated: 2026-01-14_

Note: Field names may vary by API wrapper; always persist `raw_json` blobs for forward compatibility.

## AccountSnapshot
| IBKR API Field | Broker Schema Field |
| --- | --- |
| `NetLiquidation` | `net_liquidation` |
| `TotalCashValue` | `total_cash` |
| `BuyingPower` | `buying_power` |
| `EquityWithLoanValue` | `equity_with_loan` |
| `InitMarginReq` | `init_margin_req` |
| `MaintMarginReq` | `maint_margin_req` |
| `AvailableFunds` | `available_funds` |
| `UnrealizedPnL` | `unrealized_pnl` |
| `RealizedPnL` | `realized_pnl` |
| `GrossPositionValue` | `gross_position_value` |
| `SMA` | `sma` |
| `account`/`currency`/`timestamp` | `account_id` / `base_currency` / `ts` |

## PositionSnapshot
| IBKR Contract/Position Field | Broker Schema Field |
| --- | --- |
| `contract.conid` | `conid` |
| `contract.secType` | `asset_class` |
| `contract.symbol`/`contract.localSymbol` | `symbol` |
| `contract.exchange` | `exchange` |
| `contract.currency` | `currency` |
| `position` | `quantity` |
| `avgCost` | `avg_cost` |
| `marketPrice` | `market_price` |
| `marketValue` | `market_value` |
| `unrealizedPNL` | `unrealized_pnl` |
| `realizedPNL` | `realized_pnl` |

## OrderSnapshot
| IBKR Order Field | Broker Schema Field |
| --- | --- |
| `orderId` / `permId` | `broker_order_id` (stringified) |
| `action` | `side` |
| `orderType` | `order_type` |
| `tif` | `tif` |
| `lmtPrice` | `limit_price` |
| `auxPrice` (for stop) | `stop_price` |
| `totalQuantity` | `quantity` |
| `status` | `status` |
| `submittedAt` / `transmitTime` | `submitted_at` |
| raw order JSON | `raw_json` |

## ExecutionFill
| IBKR Execution/Commission Field | Broker Schema Field |
| --- | --- |
| `exec.execId` | part of `raw_json` (fill_id generated) |
| `exec.orderId` | `broker_order_id` |
| `exec.side` | `side` |
| `exec.shares` | `fill_qty` |
| `exec.price` | `fill_price` |
| `exec.time` (parse to tz-aware) | `ts` |
| `exec.exchange` | `exchange` |
| `commissionReport.commission` | `commission` |
| raw exec/commission JSON | `raw_json` |

## MarketDataMeta
- Mark quotes as `is_realtime=True` when sourced from live market data subscriptions.
- Mark as `is_delayed=True` and set `delayed_seconds` from IBKR feed latency (commonly 15 min for delayed).
- `source` can reflect subscription type or exchange code; include in `raw_json`.

## Data Quality & Pitfalls
- **Timezones**: IBKR timestamps can be exchange-local; always convert to timezone-aware UTC before storing.
- **Partial fills**: IBKR sends multiple exec messages; aggregate carefully and preserve each fill.
- **Delayed feeds**: Ensure `is_delayed` flag is set; delayed data can distort TCA/arrival prices.
- **Permissions**: Missing market data or account permissions yield zeros/nulls; keep `raw_json` for debugging.
- **Stale snapshots**: Polling gaps can create drift; store `raw_json` and `ts` to detect staleness.
- **Forward compatibility**: Always persist `raw_json` blobs so new fields can be backfilled without losing detail.
