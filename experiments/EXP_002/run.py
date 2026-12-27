"""Run the frozen Oslo comparison against a verified local data bundle."""

import argparse
from fractions import Fraction
import hashlib
from io import BytesIO
import json
from pathlib import Path

import pandas as pd

from experiments.EXP_002.execution import Dividend, Fees, Split, decimal, simulate
from strategies import LabConfig, LabStrategy


DIRECTORY = Path(__file__).resolve().parent
BENCHMARK = "Equal-weight Buy and Hold"
COLUMNS = [
    "period", "year", "from", "through", "strategy", "scenario", "initial_capital_nok",
    "final_capital_nok", "total_net_return", "cagr", "maximum_drawdown",
    "annualized_volatility", "sharpe", "commissions_nok", "slippage_nok",
    "executed_orders", "average_order_value_nok", "portfolio_turnover",
    "average_cash_allocation", "excess_return_vs_buy_and_hold",
    "zero_cost_return", "return_change_vs_zero_cost",
]


def load_bundle(directory, universe):
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    if (manifest["status"] != "VERIFIED" or manifest["venue"] != "XOSL"
            or manifest["currency"] != "NOK" or manifest["symbols"] != universe
            or not manifest["sources"] or manifest["execution_price_basis"] != "unadjusted"
            or not manifest["corporate_actions_complete"]):
        raise ValueError("Oslo prices and corporate actions need verified provenance and coverage.")
    frames = {}
    for name in ("prices", "dividends", "splits"):
        payload = (directory / f"{name}.csv").read_bytes()
        if hashlib.sha256(payload).hexdigest() != manifest["sha256"][f"{name}.csv"]:
            raise ValueError(f"Invalid SHA-256 for {name}.csv.")
        frames[name] = pd.read_csv(BytesIO(payload), dtype=str, keep_default_na=False)
        if not set(frames[name]["symbol"]).issubset(universe):
            raise ValueError(f"Unexpected instrument in {name}.csv.")
    bars = frames["prices"]
    bars["date"] = pd.to_datetime(bars["date"], format="%Y-%m-%d")
    panels = {}
    for field in ("open", "close", "signal_close"):
        panel = bars.pivot(index="date", columns="symbol", values=field)
        panel = panel.reindex(columns=universe).astype(float)
        if panel.empty or not ((panel > 0) & (panel < float("inf"))).all().all():
            raise ValueError(f"Incomplete or invalid {field} prices.")
        panels[field] = panel
    sessions = panels["open"].index.strftime("%Y-%m-%d").tolist()
    if sessions != manifest["sessions"]:
        raise ValueError("Trading sessions differ from the verified calendar.")
    for name in ("dividends", "splits"):
        key = "ex_date" if name == "dividends" else "date"
        if frames[name].duplicated(["symbol", key]).any():
            raise ValueError(f"Duplicate event in {name}.csv. Consolidate same-session distributions.")
    dividends = [Dividend(row.symbol, pd.Timestamp(row.ex_date), pd.Timestamp(row.pay_date),
                          decimal(row.nok_per_share))
                 for row in frames["dividends"].itertuples(index=False)]
    splits = [Split(row.symbol, pd.Timestamp(row.date), Fraction(row.ratio))
              for row in frames["splits"].itertuples(index=False)]
    return panels, dividends, splits


def metrics(curve, orders, initial):
    equity = curve.equity
    path = pd.concat([pd.Series([initial]), equity], ignore_index=True)
    returns = path.pct_change().iloc[1:]
    standard_deviation = returns.std(ddof=1) if len(returns) > 1 else float("nan")
    elapsed = ((curve.index[-1] - curve.index[0]).days + 1) / 365.25
    notional = sum(float(order["notional_nok"]) for order in orders)
    return {
        "from": curve.index[0].date().isoformat(),
        "through": curve.index[-1].date().isoformat(),
        "initial_capital_nok": initial,
        "final_capital_nok": equity.iloc[-1],
        "total_net_return": equity.iloc[-1] / initial - 1,
        "cagr": (equity.iloc[-1] / initial) ** (1 / elapsed) - 1,
        "maximum_drawdown": (path / path.cummax() - 1).min(),
        "annualized_volatility": standard_deviation * 252 ** .5,
        "sharpe": (returns.mean() / standard_deviation * 252 ** .5
                   if standard_deviation > 1e-12 else 0 if len(returns) > 1 else float("nan")),
        "commissions_nok": sum(float(order["commission_nok"]) for order in orders),
        "slippage_nok": sum(float(order["slippage_nok"]) for order in orders),
        "executed_orders": len(orders),
        "average_order_value_nok": notional / len(orders) if orders else 0,
        "portfolio_turnover": notional / initial,
        "average_cash_allocation": (curve.cash / equity).mean(),
    }


def compare(config, panels, dividends, splits):
    signal_input = {"close": panels["signal_close"], "open": panels["open"]}
    weights = {}
    for name, baseline_name in (("Equal Weight", "Ponderi egale"),
                                ("Momentum 126 + Trend", "Momentum 126 + trend")):
        settings = LabConfig(name=baseline_name, step=config["step"], slots=config["momentum_slots"])
        weights[name] = LabStrategy(settings).generate_weights(signal_input).weights

    rows = []
    initial = config["initial_capital_nok"]
    for period, (start, end) in config["periods"].items():
        if len(panels["open"].loc[start:end]) < 2:
            continue
        for scenario, assumptions in config["scenarios"].items():
            rate = config["commission_rate"] if assumptions["commission"] else 0
            minimum = config["minimum_commission_nok"] if assumptions["commission"] else 0
            fees = Fees(decimal(rate), decimal(minimum), assumptions["slippage_bps"])
            for strategy in config["strategies"]:
                curve, orders = simulate(
                    panels["open"], panels["close"], weights.get(strategy), start, end,
                    initial, fees, dividends, splits, buy_and_hold=strategy == BENCHMARK,
                )
                labels = {"period": period, "strategy": strategy, "scenario": scenario}
                rows.append(dict(labels, year="All", **metrics(curve, orders, initial)))
                opening_equity = initial
                for year, part in curve.groupby(curve.index.year):
                    annual_orders = [order for order in orders if order["date"].year == year]
                    rows.append(dict(labels, year=str(year),
                                     **metrics(part, annual_orders, opening_equity)))
                    opening_equity = part.equity.iloc[-1]
    if not rows:
        raise ValueError("No research period has enough verified sessions.")
    results = pd.DataFrame(rows)
    comparison = ["period", "year"]
    benchmark = results[results.strategy == BENCHMARK].set_index(
        comparison + ["scenario"])["total_net_return"]
    gross = results[results.scenario == "A"].set_index(
        comparison + ["strategy"])["total_net_return"]
    results["excess_return_vs_buy_and_hold"] = (
        results.total_net_return - results.set_index(comparison + ["scenario"]).index.map(benchmark)
    )
    results["zero_cost_return"] = results.set_index(comparison + ["strategy"]).index.map(gross)
    results["return_change_vs_zero_cost"] = results.total_net_return - results.zero_cost_return
    return results[COLUMNS]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    config = json.loads((DIRECTORY / "config.json").read_text(encoding="utf-8"))
    results = compare(config, *load_bundle(args.bundle, config["universe"]))
    with args.output.open("x", encoding="utf-8", newline="") as file:
        results.to_csv(file, index=False)


if __name__ == "__main__":
    main()
