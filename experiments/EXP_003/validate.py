"""Evaluate an Oslo data candidate without granting manual approval."""

import argparse
import csv
from datetime import date
import hashlib
from io import StringIO
import json
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

from experiments.EXP_003.calendar import oslo_sessions
from experiments.EXP_003.compare import CONFIG, positive, summarize


class Rejected(ValueError):
    """An input does not meet the frozen data acceptance criteria."""


def require(condition, reason):
    if not condition:
        raise Rejected(reason)


def canonical_date(value):
    parsed = date.fromisoformat(value).isoformat()
    require(parsed == value, f"Noncanonical ISO date: {value}")
    return parsed


def read_csv(path, checksum, columns):
    payload = path.read_bytes()
    require(hashlib.sha256(payload).hexdigest() == checksum, f"SHA-256 mismatch: {path.name}")
    reader = csv.DictReader(StringIO(payload.decode("utf-8-sig")))
    require(reader.fieldnames is not None and set(columns) == set(reader.fieldnames)
            and len(columns) == len(reader.fieldnames), f"Invalid schema: {path.name}")
    rows = list(reader)
    require(all(None not in row and None not in row.values() for row in rows),
            f"Malformed CSV row: {path.name}")
    return rows


def validate_prices(rows, declared_sessions, config=CONFIG):
    symbols = config["instruments"]
    prices = {symbol: set() for symbol in symbols}
    for row in rows:
        symbol, session = row["symbol"], canonical_date(row["date"])
        require(symbol in prices, f"Unexpected symbol: {symbol}")
        require(session not in prices[symbol], f"Duplicate price: {symbol} {session}")
        prices[symbol].add(session)
        require(all(positive(Decimal(row[field])) for field in ("open", "close", "signal_close")),
                f"Missing or invalid required price: {symbol} {session}")

    request = config["provider_request"]
    last_period = max(end for _, end in config["periods"].values())
    independent = oslo_sessions(request["start"], last_period)
    independent_set = set(independent)
    for symbol, actual in prices.items():
        require(actual <= independent_set, f"Off-calendar price for {symbol}")
        for period, (start, end) in config["periods"].items():
            required = set(oslo_sessions(start, end))
            missing = sorted(required - actual)
            require(bool(required) and not missing,
                    f"Incomplete period {period} for {symbol}: {len(missing)} missing, first {missing[:1]}")
        first_period = min(start for start, _ in config["periods"].values())
        pre_period = [session for session in independent if session < first_period]
        warmup = config["warmup_sessions"]
        require(len(pre_period) >= warmup and set(pre_period[-warmup:]) <= actual,
                f"Insufficient consecutive warm-up sessions for {symbol}")
    first = min(min(actual) for actual in prices.values())
    common = [session for session in independent if session >= first]
    require(declared_sessions == common and all(actual == set(common) for actual in prices.values()),
            "Candidate dates do not match the independent Oslo sessions or EXP_002 session list.")
    return set(common)


def validate_evidence(manifest, verified_ids, config=CONFIG):
    symbols = config["instruments"]
    identities = manifest["identities"]
    require(set(identities) == set(symbols), "Incomplete instrument identities.")
    for symbol, expected in symbols.items():
        identity = identities[symbol]
        require(all(identity.get(key) == expected[key] for key in ("isin", "share_class"))
                and identity.get("venue") == config["venue"]
                and identity.get("currency") == config["currency"]
                and identity.get("evidence") in verified_ids, f"Incorrect instrument identity: {symbol}")
    require(manifest["corporate_actions_complete"] is True, "Corporate-action coverage is unresolved.")
    reviews = manifest["action_reviews"]
    require(set(reviews) == set(symbols), "Corporate-action review is required for every instrument.")
    first, last = manifest["sessions"][0], manifest["sessions"][-1]
    for symbol, item in reviews.items():
        require(canonical_date(item["from"]) <= first and canonical_date(item["through"]) >= last
                and item["evidence"] in verified_ids and item["unresolved"] == []
                and item["unsupported_events"] == [], f"Unresolved corporate actions: {symbol}")
    transition = manifest["dnb_continuity"]
    require(transition.get("predecessor_isin") == "NO0010031479"
            and transition.get("first_successor_session") == "2021-07-02"
            and transition.get("share_exchange_ratio") == "1/1"
            and transition.get("supported_by_exp002") is True
            and all(transition.get(key) in verified_ids for key in (
                "issuer_evidence", "price_continuity_evidence", "position_treatment_evidence")),
            "DNB continuity or position treatment is unresolved.")
    require(manifest["unresolved_price_discrepancies"] == [],
            "Material price discrepancies are unresolved.")
    for key in ("execution_price_provenance", "signal_adjustment_provenance"):
        require(manifest[key] in verified_ids, f"Missing evidence: {key}")
    require(manifest["forward_filled_execution_prices"] is False
            and manifest["signal_adjustment_is_point_in_time"] is True,
            "Execution price or causal signal provenance is unresolved.")


def validate_actions(dividends, splits, sessions, symbols):
    split_sessions = set()
    for row in splits:
        key = row["symbol"], canonical_date(row["date"])
        ratio = Fraction(row["ratio"])
        require(key not in split_sessions and key[0] in symbols and key[1] in sessions
                and ratio > 0 and ratio.denominator == 1, f"Unsupported or duplicate split: {key}")
        split_sessions.add(key)
    dividend_sessions = set()
    for row in dividends:
        key = row["symbol"], canonical_date(row["ex_date"])
        require(key not in dividend_sessions and key not in split_sessions and key[0] in symbols
                and key[1] in sessions and canonical_date(row["pay_date"]) >= key[1]
                and positive(Decimal(row["nok_per_share"])), f"Unsupported or invalid dividend: {key}")
        dividend_sessions.add(key)


def validate_bundle(bundle, reference):
    manifest = json.loads((bundle / "manifest.json").read_text(encoding="utf-8"))
    require(manifest["status"] == "CANDIDATE" and manifest["venue"] == CONFIG["venue"]
            and manifest["currency"] == CONFIG["currency"] and manifest["symbols"] == list(CONFIG["instruments"])
            and manifest["execution_price_basis"] == "unadjusted"
            and bool(manifest["sources"]), "Not a compatible, unapproved EXP_002 candidate.")
    evidence = manifest["evidence"]
    for item in evidence.values():
        path = (bundle / item["file"]).resolve()
        require(path.is_relative_to(bundle.resolve()) and item["source"].startswith("https://"),
                "Evidence must be local to the bundle and identify the source.")
        require(hashlib.sha256(path.read_bytes()).hexdigest() == item["sha256"],
                f"Evidence SHA-256 mismatch: {path.name}")
    validate_evidence(manifest, set(evidence))
    checksums = manifest["sha256"]
    prices = read_csv(bundle / "prices.csv", checksums["prices.csv"],
                      ("date", "symbol", "open", "close", "signal_close"))
    sessions = validate_prices(prices, manifest["sessions"])
    dividends = read_csv(bundle / "dividends.csv", checksums["dividends.csv"],
                         ("symbol", "ex_date", "pay_date", "nok_per_share"))
    splits = read_csv(bundle / "splits.csv", checksums["splits.csv"], ("symbol", "date", "ratio"))
    validate_actions(dividends, splits, sessions, set(manifest["symbols"]))
    coverage, differences = summarize(reference, bundle / "prices.csv")
    require(all(row["candidate_rows_compared"] == row["euronext_execution_rows"] for row in coverage),
            "Candidate does not cover every eligible exchange reference row.")
    require(not any(row["status"] == "UNRESOLVED" for row in differences),
            "Independent exchange comparison found a material price discrepancy.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("reference", type=Path)
    args = parser.parse_args()
    try:
        validate_bundle(args.bundle, args.reference)
    except (OSError, KeyError, ValueError, ArithmeticError) as error:
        parser.exit(2, f"BLOCKED: {error}\n")
    print("PASS: candidate checks passed. Manual approval remains pending.")


if __name__ == "__main__":
    main()
