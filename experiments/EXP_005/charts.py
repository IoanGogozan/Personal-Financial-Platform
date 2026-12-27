"""Static figures for the ETF diagnostic report."""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter, StrMethodFormatter
import numpy as np


SERIES = {"S0": ("SPY buy-and-hold", "#1d4e89"), "S1": ("Equal buy-and-hold", "#64748b"),
          "S2": ("Five-session", "#bc6c25"), "S5": ("5 pp threshold", "#047857")}


def render_charts(tables, grid, output, initial):
    def save(figure, name):
        figure.savefig(output / f"{name}.png", dpi=150, facecolor="white")
        plt.close(figure)

    fig, ax = plt.subplots(figsize=(10, 4), layout="constrained")
    for strategy, (label, color) in SERIES.items():
        equity = grid[("Continuous", strategy, "")].curve.equity
        ax.plot(equity.index, equity, label=label, color=color, linewidth=1.55)
    ax.set(title="Continuous ETF portfolios", ylabel="Equity (USD)", xlabel="Year")
    ax.yaxis.set_major_formatter(StrMethodFormatter("${x:,.0f}"))
    ax.grid(alpha=.2)
    ax.legend(ncols=2, frameon=False)
    save(fig, "continuous_equity")

    fig, ax = plt.subplots(figsize=(10, 4), layout="constrained")
    for strategy, (label, color) in SERIES.items():
        equity = grid[("Continuous", strategy, "")].curve.equity
        wealth = equity.to_numpy()
        drawdown = wealth / np.maximum.accumulate(np.r_[initial, wealth])[1:] - 1
        ax.plot(equity.index, drawdown, color=color, label=label, linewidth=1.2)
    ax.set(title="Drawdown from the previous high", ylabel="Drawdown", xlabel="Year")
    ax.yaxis.set_major_formatter(PercentFormatter(1))
    ax.grid(alpha=.2)
    ax.legend(ncols=2, frameon=False, loc="lower right")
    save(fig, "continuous_drawdown")

    results = tables["results.csv"]
    thresholds = results[(results.window == "Continuous") & (results.scope == "primary")
                         & results.threshold.notna()].sort_values("threshold")
    x = thresholds.threshold * 100
    fig, (ax, events) = plt.subplots(2, 1, figsize=(8, 5), sharex=True, layout="constrained")
    ax.plot(x, thresholds.cagr, "o-", color="#047857")
    equal_bh = results[(results.window == "Continuous") & (results.scope == "primary")
                       & (results.strategy == "S1")].cagr.iloc[0]
    ax.axhline(equal_bh, color="#64748b", linestyle="--", label="Equal buy-and-hold")
    ax.legend(frameon=False)
    ax.set(title="Fixed threshold diagnostics", ylabel="Net CAGR")
    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=1))
    events.bar(x, thresholds.rebalance_events, width=.6, color="#4c956c")
    events.set(ylabel="Rebalances", xlabel="Absolute weight deviation (percentage points)")
    events.set_xticks(x)
    for axis in (ax, events):
        axis.grid(axis="y", alpha=.2)
    save(fig, "threshold_sensitivity")

    fig, ax = plt.subplots(figsize=(9, 4), layout="constrained")
    contributions = tables["asset_contributions.csv"]
    contributions = contributions[contributions.instrument != "CASH"].pivot(
        index="instrument", columns="strategy", values="net_profit_usd"
    ).reindex(["SPY", "QQQ", "IWM", "TLT", "GLD"])
    contributions.plot.bar(ax=ax, color=[SERIES[name][1] for name in contributions.columns],
                           rot=0, width=.75)
    ax.axhline(0, color="#64748b", linewidth=.8)
    ax.set(title="Instrument contribution after allocated fees", ylabel="Net profit (USD)", xlabel="")
    ax.grid(axis="y", alpha=.2)
    ax.legend(frameon=False)
    save(fig, "instrument_contributions")

    fig, ax = plt.subplots(figsize=(10, 4), layout="constrained")
    annual = tables["annual_results.csv"]
    chosen = annual[annual.strategy.isin(SERIES)]
    wide = chosen.pivot(index="year", columns="strategy", values="total_net_return").reindex(columns=SERIES)
    wide.index = [f"{year}*" if chosen.loc[chosen.year == year, "partial_year"].any() else str(year)
                  for year in wide.index]
    wide.plot.bar(ax=ax, color=[SERIES[name][1] for name in wide.columns], rot=0, width=.8)
    ax.axhline(0, color="#64748b", linewidth=.8)
    ax.set(title="Calendar-year net returns", ylabel="Net return", xlabel="Year (* partial)")
    ax.yaxis.set_major_formatter(PercentFormatter(1))
    ax.grid(axis="y", alpha=.2)
    ax.legend(frameon=False, ncols=4)
    save(fig, "calendar_year_returns")
