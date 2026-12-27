"""Static charts for the frozen trend protection report."""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter, StrMethodFormatter
import numpy as np


PALETTE = ["#334155", "#174f84", "#a25121", "#107466", "#8447a8", "#be3060"]


def render_charts(tables, grid, output, config):
    scenario = config["primary_scenario"]
    strategies = list(config["strategies"])
    curves = {name: grid[("Continuous", name, scenario)].curve for name in strategies}

    def save(fig, filename):
        fig.savefig(output / f"{filename}.png", dpi=150, facecolor="white")
        plt.close(fig)

    def line_plot(title, ylabel, filename, values, formatter):
        fig, ax = plt.subplots(figsize=(10.5, 4.4), layout="constrained")
        for (name, curve), color in zip(curves.items(), PALETTE):
            series = values(curve)
            ax.plot(series.index, series, label=name.split("_", 1)[0], color=color, linewidth=1.25)
        ax.set(title=title, xlabel="Year", ylabel=ylabel)
        ax.yaxis.set_major_formatter(formatter)
        ax.grid(alpha=.25)
        ax.legend(frameon=False, ncols=3)
        save(fig, filename)

    line_plot("Continuous equity at 15 bps per traded side", "Equity (USD)", "continuous_equity",
              lambda curve: curve.equity, StrMethodFormatter("{x:,.0f}"))

    def drawdown(curve):
        peak = np.maximum.accumulate(np.r_[config["initial_capital_usd"], curve.equity])[1:]
        return curve.equity / peak - 1

    line_plot("Continuous drawdowns at 15 bps per traded side", "Drawdown", "continuous_drawdown",
              drawdown, PercentFormatter(1))

    annual = tables["annual_results.csv"]
    annual = annual[(annual.window == "Continuous") & (annual.scenario == scenario)]
    values = annual.pivot(index="year", columns="strategy", values="total_net_return").reindex(columns=strategies)
    values.columns = [name.split("_", 1)[0] for name in values.columns]
    partial = set(annual.loc[annual.partial_year, "year"])
    values.index = [f"{year}*" if year in partial else str(year) for year in values.index]
    fig, ax = plt.subplots(figsize=(10.5, 4.4), layout="constrained")
    values.plot.bar(ax=ax, color=PALETTE, rot=0, width=.82)
    ax.set(title="Annual returns from continuous portfolios", xlabel="Year (* partial)", ylabel="Net return")
    ax.yaxis.set_major_formatter(PercentFormatter(1))
    ax.axhline(0, color="#64748b", linewidth=.8)
    ax.grid(axis="y", alpha=.25)
    ax.legend(frameon=False, ncols=6)
    save(fig, "annual_returns")

    results = tables["results.csv"]
    selected = results[(results.window == "Continuous") & (results.scenario == scenario)].set_index("strategy")
    fig, ax = plt.subplots(figsize=(7.2, 4.8), layout="constrained")
    for name, color in zip(strategies, PALETTE):
        point = selected.loc[name]
        coord = abs(point.maximum_drawdown), point.cagr
        ax.scatter(*coord, color=color, s=45)
        offset = (-22, 6) if name.startswith("P3") else (6, 5)
        ax.annotate(name.split("_", 1)[0], coord, xytext=offset, textcoords="offset points")
    ax.set(title="Continuous return and drawdown at 15 bps", xlabel="Maximum drawdown magnitude", ylabel="Net CAGR")
    ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=1))
    ax.grid(alpha=.25)
    ax.margins(.13)
    save(fig, "cagr_drawdown")

    def monthly(curve):
        return curve.invested_weight.groupby(curve.index.to_period("M")).tail(1)

    line_plot("Invested exposure at monthly closes (final month partial)", "Invested share",
              "monthly_exposure", monthly, PercentFormatter(1))
