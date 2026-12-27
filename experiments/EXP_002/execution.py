"""Offline whole-share execution for the Oslo pilot."""

from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction

import numpy as np
import pandas as pd


def decimal(value):
    return Decimal(str(value))


@dataclass(frozen=True)
class Fees:
    rate: Decimal
    minimum: Decimal
    slippage_bps: int

    def commission(self, notional):
        return max(notional * self.rate, self.minimum) if notional else Decimal(0)

    def fill_price(self, open_price, side):
        return open_price * (1 + side * decimal(self.slippage_bps) / 10000)


@dataclass(frozen=True)
class Dividend:
    symbol: str
    ex_date: pd.Timestamp
    pay_date: pd.Timestamp
    nok_per_share: Decimal


@dataclass(frozen=True)
class Split:
    symbol: str
    date: pd.Timestamp
    ratio: Fraction


def rebalance(cash, shares, opens, weights, fees):
    """Size from open equity, sell first and fund buys in universe order."""
    allocation = {s: decimal(weights[s]) for s in shares}
    if (any(not value.is_finite() or value < 0 for value in allocation.values())
            or sum(allocation.values()) > decimal("1.000000000001")):
        raise ValueError("Target weights must be long-only and unleveraged.")
    equity = cash + sum(shares[s] * opens[s] for s in shares)
    targets = {s: int(equity * allocation[s] / opens[s]) for s in shares}
    orders = []
    for side in (-1, 1):
        for symbol in shares:
            quantity = side * (targets[symbol] - shares[symbol])
            if quantity <= 0:
                continue
            price = fees.fill_price(opens[symbol], side)
            if side == 1:
                quantity = min(quantity, int(max(0, cash - fees.minimum) / price),
                               int(cash / (price * (1 + fees.rate))))
            if quantity == 0:
                continue
            notional = price * quantity
            commission = fees.commission(notional)
            remaining = cash - side * notional - commission
            if remaining < 0:
                continue
            cash = remaining
            shares[symbol] += side * quantity
            orders.append({"symbol": symbol, "side": "buy" if side == 1 else "sell",
                           "quantity": quantity, "notional_nok": notional,
                           "commission_nok": commission,
                           "slippage_nok": abs(price - opens[symbol]) * quantity})
    return cash, orders


def simulate(opens, closes, weights, start, end, capital, fees,
             dividends=(), splits=(), buy_and_hold=False):
    """Credit dividends on payment and trade only after the preceding close."""
    dates = opens.index
    if (not dates.equals(closes.index) or not opens.columns.equals(closes.columns)
            or not dates.is_monotonic_increasing or not dates.is_unique):
        raise ValueError("Open and close sessions must be aligned, sorted and unique.")
    for frame in (opens, closes):
        prices = frame.to_numpy()
        if not np.isfinite(prices).all() or (prices <= 0).any():
            raise ValueError("Execution and valuation prices must be positive and finite.")
    days = dates[(dates >= start) & (dates <= end)]
    if len(days) < 2:
        raise ValueError("At least two sessions are required.")

    shares = dict.fromkeys(opens.columns, 0)
    cash = decimal(capital)
    receivable = Decimal(0)
    payments = defaultdict(Decimal)
    ex_events = defaultdict(list)
    split_events = defaultdict(list)
    for dividend in dividends:
        payment = dates.searchsorted(dividend.pay_date)
        if (dividend.symbol not in shares or dividend.ex_date not in dates
                or dividend.pay_date < dividend.ex_date or dividend.nok_per_share <= 0):
            raise ValueError("Invalid dividend event.")
        ex_events[dividend.ex_date].append((dividend, payment))
    for split in splits:
        if split.symbol not in shares or split.date not in dates or split.ratio <= 0:
            raise ValueError("Invalid split event.")
        if any(dividend.symbol == split.symbol for dividend, _ in ex_events[split.date]):
            raise ValueError("Same-session split and dividend need an explicit entitlement convention.")
        split_events[split.date].append(split)

    rows, journal = [], []
    for day in days:
        session = dates.get_loc(day)
        for split in split_events[day]:
            adjusted = shares[split.symbol] * split.ratio
            if adjusted.denominator != 1:
                raise ValueError("Fractional split settlement requires verified cash-in-lieu terms.")
            shares[split.symbol] = int(adjusted)
        for dividend, payment in ex_events[day]:
            amount = shares[dividend.symbol] * dividend.nok_per_share
            receivable += amount
            payments[payment] += amount
        cash += payments[session]
        receivable -= payments[session]

        previous = dates[session - 1] if session else None
        if buy_and_hold:
            target = dict.fromkeys(shares, 1 / len(shares)) if day == days[0] else None
        else:
            target = weights.loc[previous] if weights is not None and previous in weights.index else None
        raw_open = {s: decimal(opens.at[day, s]) for s in shares}
        if target is not None:
            cash, orders = rebalance(cash, shares, raw_open, target, fees)
            journal.extend(dict(order, date=day, signal_date=None if buy_and_hold else previous)
                           for order in orders)
        equity = cash + receivable + sum(shares[s] * decimal(closes.at[day, s]) for s in shares)
        rows.append({"date": day, "equity": float(equity), "cash": float(cash),
                     "receivable": float(receivable)})
    return pd.DataFrame(rows).set_index("date"), journal
