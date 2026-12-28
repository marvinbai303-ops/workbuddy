#!/usr/bin/env python3
"""Position sizing for the 2027 A-share trading playbook.

All money values are in the account currency (CNY). Lot size defaults to 100
for A-shares. The script returns the largest legal position allowed by:
  1) per-trade risk budget = equity * risk_pct%
  2) single-stock cap = equity * single_cap_pct% - existing stock exposure
  3) single-industry cap = equity * industry_cap_pct% - existing industry exposure
"""
import argparse
import json
import math


def floor_lot(value, lot):
    return int(math.floor(value / lot) * lot)


def main():
    p = argparse.ArgumentParser(description="2027 playbook position sizing")
    p.add_argument("--equity", type=float, required=True, help="current total account equity")
    p.add_argument("--entry", type=float, required=True, help="planned entry price")
    p.add_argument("--stop", type=float, required=True, help="hard stop price")
    p.add_argument("--risk-pct", type=float, default=1.5,
                   help="risk budget as %% of equity (1.5 normal, 2.5 core)")
    p.add_argument("--single-cap-pct", type=float, default=60.0,
                   help="single-stock cap as %% of equity (60 standard, 50 conservative)")
    p.add_argument("--industry-cap-pct", type=float, default=70.0,
                   help="industry cap as %% of equity (70 standard, 60 conservative)")
    p.add_argument("--existing-stock", type=float, default=0.0,
                   help="current cost/value already held in this stock")
    p.add_argument("--existing-industry", type=float, default=0.0,
                   help="current cost/value already held in this industry")
    p.add_argument("--lot-size", type=int, default=100, help="board lot size")
    p.add_argument("--first-fraction", type=int, default=3,
                   help="split total position into this many first-tranche parts")
    p.add_argument("--target", type=float, default=None,
                   help="optional first target for R:R calculation")
    args = p.parse_args()

    if args.stop >= args.entry:
        raise SystemExit("ERROR: stop must be below entry for a long position")
    if args.equity <= 0 or args.entry <= 0:
        raise SystemExit("ERROR: equity and entry must be positive")

    stop_distance = args.entry - args.stop
    stop_pct = stop_distance / args.entry * 100.0
    risk_budget = args.equity * args.risk_pct / 100.0
    shares_by_risk = floor_lot(risk_budget / stop_distance, args.lot_size)
    value_by_risk = shares_by_risk * args.entry

    single_room = max(0.0, args.equity * args.single_cap_pct / 100.0 - args.existing_stock)
    industry_room = max(0.0, args.equity * args.industry_cap_pct / 100.0 - args.existing_industry)

    max_value = min(value_by_risk, single_room, industry_room)
    max_shares = floor_lot(max_value / args.entry, args.lot_size)
    first_shares = floor_lot(max_shares / max(1, args.first_fraction), args.lot_size)
    final_value = max_shares * args.entry
    max_loss = max_shares * stop_distance

    binding = "risk_budget"
    if max_shares * args.entry == floor_lot(single_room / args.entry, args.lot_size) * args.entry and single_room < value_by_risk:
        binding = "single_stock_cap"
    if max_shares * args.entry == floor_lot(industry_room / args.entry, args.lot_size) * args.entry and industry_room < min(value_by_risk, single_room):
        binding = "industry_cap"

    out = {
        "inputs": {
            "equity": round(args.equity, 2),
            "entry": args.entry,
            "stop": args.stop,
            "risk_pct": args.risk_pct,
            "single_cap_pct": args.single_cap_pct,
            "industry_cap_pct": args.industry_cap_pct,
            "existing_stock": round(args.existing_stock, 2),
            "existing_industry": round(args.existing_industry, 2),
        },
        "stop_distance_pct": round(stop_pct, 2),
        "risk_budget": round(risk_budget, 2),
        "shares_by_risk": shares_by_risk,
        "value_by_risk": round(value_by_risk, 2),
        "single_cap_room": round(single_room, 2),
        "industry_cap_room": round(industry_room, 2),
        "max_shares": max_shares,
        "max_position_value": round(final_value, 2),
        "max_position_pct": round(final_value / args.equity * 100.0, 1),
        "first_tranche_shares": first_shares,
        "first_tranche_value": round(first_shares * args.entry, 2),
        "max_loss_at_stop": round(max_loss, 2),
        "actual_risk_pct": round(max_loss / args.equity * 100.0, 2),
        "binding_constraint": binding,
    }
    if args.target is not None and args.target > args.entry:
        out["target"] = args.target
        out["reward_risk"] = round((args.target - args.entry) / stop_distance, 2)

    warnings = []
    if stop_pct > 8:
        warnings.append("止损距离超过8%，按2027手册应缩减仓位或改用更近的止损。")
    if args.risk_pct > 2.5:
        warnings.append("单笔风险预算超过2.5%，只在核心票且无连续亏损时允许。")
    if args.risk_pct > 1.5 and args.risk_pct <= 2.5:
        warnings.append("使用核心票风险预算(>1.5%)，确认该票已通过核心票验证。")
    if max_shares == 0:
        warnings.append("按当前约束无法开出1手，放弃或等更好买点。")
    if args.existing_stock > 0 and args.existing_stock + final_value >= args.equity * args.single_cap_pct / 100.0 - 1:
        warnings.append("加仓后已触及单票上限，不再加仓。")
    if args.existing_industry > 0 and args.existing_industry + final_value >= args.equity * args.industry_cap_pct / 100.0 - 1:
        warnings.append("加仓后已触及单行业上限，不再加仓。")
    out["warnings"] = warnings
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
