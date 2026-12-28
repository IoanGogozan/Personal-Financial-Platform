"""Render local figures derived from the crypto simulations."""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter, StrMethodFormatter
import numpy as np


COLORS = ("#374151", "#64748b", "#174f84", "#b35d23", "#06725d", "#8a52a5", "#b62855")


def render_charts(tables, grid, directory, config):
    names, scenario = list(config["strategies"]), config["primary_scenario"]
    curves = {name: grid[("Continuous", name, scenario)].curve for name in names}

    def save(fig, name):
        fig.savefig(directory / f"{name}.png", dpi=150, facecolor="white")
        plt.close(fig)

    for drawdown in (False, True):
        fig, ax = plt.subplots(figsize=(10.5, 4.6), layout="constrained")
        for (name, curve), color in zip(curves.items(), COLORS):
            values = curve.equity
            if drawdown:
                peak = np.maximum.accumulate(np.r_[config["initial_capital_usd"], values])[1:]
                values = values / peak - 1
            ax.plot(values.index, values, color=color, label=name.split("_", 1)[0], linewidth=1.3)
        log_scale = not drawdown and all((curve.equity > 0).all() for curve in curves.values())
        if log_scale:
            ax.set_yscale("log")
        quantity = "Drawdown" if drawdown else "Net equity (USD, log scale)" if log_scale else "Net equity (USD)"
        ax.set(title="Continuous spot portfolios at 30 bps per side", xlabel="Year", ylabel=quantity)
        ax.yaxis.set_major_formatter(PercentFormatter(1) if drawdown else StrMethodFormatter("{x:,.0f}"))
        ax.grid(alpha=.22)
        ax.legend(ncols=4, frameon=False)
        save(fig, "continuous_drawdown" if drawdown else "continuous_equity")

    annual = tables["annual_results.csv"]
    annual = annual[(annual.window == "Continuous") & (annual.scenario == scenario)]
    matrix = annual.pivot(index="year", columns="strategy", values="total_net_return").reindex(columns=names)
    matrix.columns = [name.split("_", 1)[0] for name in matrix.columns]
    partial = set(annual.loc[annual.partial_year, "year"])
    matrix.index = [f"{year}*" if year in partial else str(year) for year in matrix.index]
    fig, ax = plt.subplots(figsize=(10.5, 4.4), layout="constrained")
    matrix.plot.bar(ax=ax, color=COLORS, rot=0, width=.83)
    ax.set(title="Net annual returns on uninterrupted portfolios", xlabel="UTC year (* partial)", ylabel="Net return")
    ax.yaxis.set_major_formatter(PercentFormatter(1))
    ax.axhline(0, color="#64748b", linewidth=.8)
    ax.grid(axis="y", alpha=.2)
    ax.legend(ncols=7, frameon=False)
    save(fig, "annual_returns")

    fig, axes = plt.subplots(2, 2, figsize=(10.5, 6.2), sharex=True, sharey=True, layout="constrained")
    for ax, name in zip(axes.flat, names[3:]):
        curve = curves[name]
        ax.stackplot(curve.index, curve.btc_weight, curve.eth_weight, curve.cash_weight,
                     labels=("BTC", "ETH", "Cash"), colors=("#d88734", "#6979a6", "#e2e8f0"))
        ax.set(title=name.split("_", 1)[0], ylim=(0, 1.02))
        ax.yaxis.set_major_formatter(PercentFormatter(1))
    axes.flat[0].legend(ncols=3, fontsize=8, loc="lower left")
    fig.suptitle("Daily closing allocations, continuous scenario B")
    save(fig, "spot_allocation")

    render_scatter(tables["results.csv"], directory, config)


def render_scatter(results, directory, config):
    names, scenario = list(config["strategies"]), config["primary_scenario"]
    results = results[(results.window == "Continuous") & (results.scenario == scenario)].set_index("strategy")
    fig, ax = plt.subplots(figsize=(7.4, 4.6), layout="constrained")
    for name, color in zip(names, COLORS):
        row = results.loc[name]
        point = abs(row.maximum_drawdown), row.cagr
        ax.scatter(*point, color=color, s=44)
        offset = (-21, 6) if name.startswith("C3") else (7, -12) if name.startswith("C4") else (6, 5)
        ax.annotate(name.split("_", 1)[0], point, xytext=offset, textcoords="offset points")
    ax.set(title="Continuous return and drawdown at 30 bps", xlabel="Maximum drawdown magnitude", ylabel="Net CAGR")
    ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.grid(alpha=.25)
    ax.margins(.13)
    fig.savefig(directory / "cagr_drawdown.png", dpi=150, facecolor="white")
    plt.close(fig)
