"""Reproduce the frozen ETF robustness diagnostics without external data."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from engine import execute
from experiments.EXP_004.run import (
    CONFIG as BASELINE, NOTIONAL_EPSILON, observations, segment_metrics,
    simulate, threshold_hit, threshold_limits, verified_data, write_results,
)


DIRECTORY = Path(__file__).resolve().parent
CONFIG = json.loads((DIRECTORY / "config.json").read_text(encoding="utf-8"))
CONTINUOUS = "Continuous"


def replay(data, window, variant, config, omitted=""):
    spec = config["variants"][variant]
    rule = BASELINE["strategies"][spec["base"]]
    if omitted:
        columns = [symbol for symbol in config["universe"] if symbol != omitted]
        data = {name: panel[columns] for name, panel in data.items()}
        rule = {**rule, "target": [1 / len(columns)] * len(columns)}
    return simulate(data, *config["windows"][window], config["initial_capital_usd"],
                    config["cost_bps_per_side"], rule, spec["threshold"])


def primary_grid(data, config):
    return {(window, variant, ""): replay(data, window, variant, config)
            for window in config["windows"] for variant in config["variants"]}


def leave_one_out_grid(data, config):
    settings = config["leave_one_out"]
    window = settings["window"]
    return {(window, variant, omitted): replay(data, window, variant, config, omitted)
            for omitted in config["universe"] for variant in settings["variants"]}
