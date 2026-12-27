"""Summarize local Euronext references and optional candidate quotes."""

import argparse
import csv
from datetime import date
from decimal import Decimal
import hashlib
from io import StringIO
import json
from pathlib import Path

from experiments.EXP_003.calendar import oslo_sessions


DIRECTORY = Path(__file__).resolve().parent
CONFIG = json.loads((DIRECTORY / "config.json").read_text(encoding="utf-8"))


def positive(value):
    return value.is_finite() and value > 0


def reference_quotes(content):
    # The public export starts with three metadata lines before the CSV header.
    records = csv.DictReader(StringIO("\n".join(content.decode("utf-8-sig").splitlines()[3:])),
                             delimiter=";")
    prices, no_trading = {}, set()
    for row in records:
        day, month, year = row["Date"].split("/")
        session = date(int(year), int(month), int(day)).isoformat()
        if session in prices or session in no_trading:
            raise ValueError(f"Duplicate exchange reference date {session}")
        pair = Decimal(row["Open"]), Decimal(row["Close"])
        if all(map(positive, pair)) and int(row["Number of Trades"]) > 0:
            prices[session] = pair
        else:
            no_trading.add(session)
    return prices, no_trading


def candidate_quotes(path):
    quotes = {symbol: {} for symbol in CONFIG["instruments"]}
    if path is not None:
        with path.open(newline="", encoding="utf-8-sig") as file:
            for row in csv.DictReader(file):
                days = quotes[row["symbol"]]
                session = date.fromisoformat(row["date"]).isoformat()
                if session in days:
                    raise ValueError(f"Duplicate candidate row {row['symbol']} {session}")
                days[session] = tuple(Decimal(row[field] or "NaN") for field in ("open", "close"))
    return quotes


def compare(reference, adjusted, candidate, symbol, sessions, tolerance):
    differences = []
    for kind, prices in (("candidate_vs_exchange", candidate), ("exchange_adjustment_check", adjusted)):
        for day in sorted(reference.keys() & prices.keys() & sessions):
            for field, a, b in zip(("open", "close"), reference[day], prices[day]):
                if not positive(b) or abs(a - b) > tolerance:
                    differences.append({"symbol": symbol, "date": day, "check": kind,
                                        "field": field, "status": "UNRESOLVED" if kind.startswith("candidate")
                                        else "ADJUSTMENT_DIAGNOSTIC"})
    return differences


def summarize(raw_directory, candidate_path):
    old_manifest = json.loads((DIRECTORY.parent / "EXP_002" / "data_manifest.json")
                              .read_text(encoding="utf-8"))
    manifest = json.loads((DIRECTORY / "data_manifest.json").read_text(encoding="utf-8"))
    evidence = {row["symbol"]: row for row in old_manifest["instruments"]}
    request = CONFIG["provider_request"]
    sessions = set(oslo_sessions(request["start"], CONFIG["periods"]["Retrospective test"][1]))
    tolerance = Decimal(str(CONFIG["price_comparison_tolerance_nok"]))
    candidates = candidate_quotes(candidate_path)
    coverage, discrepancies = [], []
    for symbol, identity in CONFIG["instruments"].items():
        isin = identity["isin"]
        payload = (raw_directory / f"{isin}.csv").read_bytes()
        if hashlib.sha256(payload).hexdigest() != evidence[symbol]["unadjusted_export_sha256"]:
            raise ValueError(f"Archived raw hash differs for {symbol}.")
        raw, no_trading = reference_quotes(payload)
        adjusted_payload = (raw_directory / f"{isin}-adjusted.csv").read_bytes()
        if hashlib.sha256(adjusted_payload).hexdigest() != manifest["reference"]["adjusted_sha256"][symbol]:
            raise ValueError(f"Archived adjusted hash differs for {symbol}.")
        adjusted, _ = reference_quotes(adjusted_payload)
        candidate = candidates[symbol]
        discrepancies.extend(compare(raw, adjusted, candidate, symbol, sessions, tolerance))
        for year in range(2017, 2027):
            expected = {day for day in sessions if day.startswith(str(year))}
            available = {day for day, prices in candidate.items() if all(map(positive, prices))}
            coverage.append({
                "symbol": symbol, "year": year, "expected_sessions": len(expected),
                "euronext_execution_rows": len(expected & raw.keys()),
                "euronext_non_session_rows": sum(day.startswith(str(year)) and day not in sessions
                                                for day in no_trading),
                "euronext_sessions_with_no_trade": len(expected & no_trading),
                "euronext_off_calendar_execution_rows": sum(day.startswith(str(year)) and day not in sessions
                                                             for day in raw),
                "candidate_execution_rows": len(expected & available),
                "candidate_missing_sessions": len(expected - available),
                "candidate_rows_compared": len(expected & raw.keys() & candidate.keys()),
                "exchange_adjusted_rows_compared": len(expected & raw.keys() & adjusted.keys()),
            })
        if not candidate:
            discrepancies.append({"symbol": symbol, "date": "", "check": "candidate_acquisition",
                                  "field": "", "status": "BLOCKED_NO_CANDIDATE"})
        if not manifest["corporate_actions"]["coverage_complete"]:
            discrepancies.append({"symbol": symbol, "date": "", "check": "corporate_action_coverage",
                                  "field": "", "status": "BLOCKED_INCOMPLETE_LEDGER"})
    transition = manifest["corporate_actions"]["dnb_continuity"]
    if not transition["historical_price_mapping_verified"]:
        discrepancies.append({"symbol": "DNB", "date": transition["first_successor_session"],
                              "check": "dnb_continuity", "field": "", "status": "BLOCKED_PRICE_MAPPING"})
    return coverage, discrepancies


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw_directory", type=Path)
    parser.add_argument("output_directory", type=Path)
    parser.add_argument("--candidate-prices", type=Path)
    args = parser.parse_args()
    coverage, discrepancies = summarize(args.raw_directory, args.candidate_prices)
    for name, rows, fields in (
        ("coverage.csv", coverage, list(coverage[0])),
        ("discrepancies.csv", discrepancies, ["symbol", "date", "check", "field", "status"]),
    ):
        with (args.output_directory / name).open("x", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)


if __name__ == "__main__":
    main()
