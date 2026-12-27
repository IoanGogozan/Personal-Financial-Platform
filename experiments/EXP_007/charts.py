"""Render static relative momentum research figures."""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter, StrMethodFormatter
import numpy as np


COLORS = ("#334155", "#1e5a96", "#b35d23", "#047857", "#8a52a5", "#bf325c")
ASSET_COLORS = ("#31588d", "#69a4c9", "#dd8b57", "#927cb0", "#d8b454")


def render_charts(tables, grid, directory, config):
    scenario = config["primary_scenario"]
    strategies = list(config["strategies"])
    curves = {name: grid[("Continuous", name, scenario)].curve for name in strategies}
    initial = config["initial_capital_usd"]

    def save(fig, name):
        fig.savefig(directory / f"{name}.png", dpi=150, facecolor="white")
        plt.close(fig)

    for drawdown in (False, True):
        fig, ax = plt.subplots(figsize=(10.5, 4.4), layout="constrained")
        for (name, curve), color in zip(curves.items(), COLORS):
            equity = curve.equity
            values = equity / np.maximum.accumulate(np.r_[initial, equity])[1:] - 1 if drawdown else equity
            ax.plot(equity.index, values, label=name.split("_")[0], color=color, linewidth=1.25)
        quantity = "Drawdown" if drawdown else "Equity (USD)"
        ax.set(title=f"Continuous {quantity.lower()} at 15 bps per side", xlabel="Year", ylabel=quantity)
        ax.yaxis.set_major_formatter(PercentFormatter(1) if drawdown else StrMethodFormatter("{x:,.0f}"))
        ax.grid(alpha=.2)
        ax.legend(ncols=3, frameon=False)
        save(fig, "continuous_drawdown" if drawdown else "continuous_equity")

    annual = tables["annual_results.csv"]
    annual = annual[(annual.window == "Continuous") & (annual.scenario == scenario)]
    matrix = annual.pivot(index="year", columns="strategy", values="total_net_return").reindex(columns=strategies)
    matrix.columns = [name.split("_")[0] for name in matrix.columns]
    partial = set(annual.loc[annual.partial_terminal_year, "year"])
    matrix.index = [f"{year}*" if year in partial else str(year) for year in matrix.index]
    fig, ax = plt.subplots(figsize=(10.5, 4.4), layout="constrained")
    matrix.plot.bar(ax=ax, color=COLORS, rot=0, width=.83)
    ax.set(title="Continuous calendar-year net returns", xlabel="Year (* partial)", ylabel="Net return")
    ax.yaxis.set_major_formatter(PercentFormatter(1))
    ax.grid(axis="y", alpha=.2)
    ax.legend(ncols=6, frameon=False)
    save(fig, "annual_returns")

    fig, ax = plt.subplots(figsize=(8, 4.1), layout="constrained")
    ranks = list(range(1, 6))
    summary = tables["signal_diagnostics.csv"].set_index("strategy")
    for name, label, color in ((strategies[3], "126-session return", COLORS[3]),
                               (strategies[5], "Composite return", COLORS[5])):
        ax.plot(ranks, [summary.at[name, f"rank_{i}_mean_return"] for i in ranks],
                "o-", label=label, color=color)
    ax.set(title="Momentum rank and mean subsequent asset return", xlabel="Rank (1 = highest)",
           ylabel="Open-to-open return", xticks=ranks)
    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=1))
    ax.grid(alpha=.2)
    ax.legend(frameon=False)
    save(fig, "rank_subsequent_return")

    fig, axes = plt.subplots(2, 2, figsize=(11, 6.5), sharex=True, sharey=True, layout="constrained")
    symbols = config["universe"]
    for ax, name in zip(axes.flat, strategies[2:]):
        weights = curves[name][[f"weight_{symbol}" for symbol in symbols]]
        ax.stackplot(weights.index, weights.to_numpy().T, labels=symbols, colors=ASSET_COLORS)
        ax.plot(weights.index, weights.weight_SPY + weights.weight_QQQ, color="#17212b",
                linestyle="--", linewidth=.8, label="SPY + QQQ")
        ax.set(title=name.split("_", 1)[0], ylim=(0, 1.02))
        ax.yaxis.set_major_formatter(PercentFormatter(1))
    handles, labels = axes.flat[0].get_legend_handles_labels()
    axes.flat[0].legend(handles, labels, ncols=3, fontsize=8, frameon=True, loc="lower left")
    fig.suptitle("Daily closing allocations, continuous scenario B")
    save(fig, "instrument_allocation")
