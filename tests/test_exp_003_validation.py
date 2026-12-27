import copy
import unittest

from experiments.EXP_003.calendar import oslo_sessions
from experiments.EXP_003.validate import CONFIG, Rejected, validate_actions, validate_evidence, validate_prices


class OsloDataAcceptanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sessions = oslo_sessions("2017-01-01", "2026-12-26")
        cls.prices = [
            {"symbol": symbol, "date": session, "open": "100",
             "close": "100", "signal_close": "100"}
            for symbol in CONFIG["instruments"] for session in cls.sessions
        ]
        cls.evidence_ids = {"identity", "actions", "issuer", "history", "positions", "signals"}
        cls.manifest = {
            "identities": {
                symbol: dict(identity, venue="XOSL", currency="NOK", evidence="identity")
                for symbol, identity in CONFIG["instruments"].items()
            },
            "sessions": cls.sessions,
            "corporate_actions_complete": True,
            "action_reviews": {
                symbol: {"from": cls.sessions[0], "through": cls.sessions[-1],
                         "evidence": "actions", "unresolved": [], "unsupported_events": []}
                for symbol in CONFIG["instruments"]
            },
            "dnb_continuity": {
                "predecessor_isin": "NO0010031479", "first_successor_session": "2021-07-02",
                "share_exchange_ratio": "1/1", "supported_by_exp002": True,
                "issuer_evidence": "issuer", "price_continuity_evidence": "history",
                "position_treatment_evidence": "positions",
            },
            "execution_price_provenance": "history",
            "signal_adjustment_provenance": "signals",
            "forward_filled_execution_prices": False,
            "signal_adjustment_is_point_in_time": True,
            "unresolved_price_discrepancies": [],
        }

    def test_full_fixture_and_official_holiday_boundaries(self):
        self.assertIn("2026-12-23", self.sessions)
        self.assertNotIn("2026-12-24", self.sessions)
        self.assertIn("2025-04-16", self.sessions)
        self.assertNotIn("2025-04-17", self.sessions)
        self.assertEqual(validate_prices(self.prices, self.sessions), set(self.sessions))
        validate_evidence(self.manifest, self.evidence_ids)

    def test_missing_session_even_when_declared_calendar_is_shortened(self):
        missing = "2025-05-06"
        rows = [row for row in self.prices if row["date"] != missing]
        with self.assertRaisesRegex(Rejected, "Retrospective test.*1 missing"):
            validate_prices(rows, [session for session in self.sessions if session != missing])

    def test_incomplete_period_cannot_be_skipped(self):
        rows = [row for row in self.prices if row["date"] >= "2025-01-01"]
        with self.assertRaisesRegex(Rejected, "Incomplete period Development"):
            validate_prices(rows, self.sessions)

    def test_insufficient_warmup_despite_complete_research_periods(self):
        rows = [row for row in self.prices if row["date"] >= "2017-12-01"]
        with self.assertRaisesRegex(Rejected, "Insufficient consecutive warm-up"):
            validate_prices(rows, self.sessions)

    def test_incorrect_instrument_identity(self):
        manifest = copy.deepcopy(self.manifest)
        manifest["identities"]["EQNR"]["venue"] = "XNYS"
        with self.assertRaisesRegex(Rejected, "Incorrect instrument identity: EQNR"):
            validate_evidence(manifest, self.evidence_ids)

    def test_unresolved_corporate_actions_and_incompatible_splits(self):
        manifest = copy.deepcopy(self.manifest)
        manifest["action_reviews"]["NHY"]["unresolved"] = ["Unconfirmed ex-date"]
        with self.assertRaisesRegex(Rejected, "Unresolved corporate actions: NHY"):
            validate_evidence(manifest, self.evidence_ids)
        reverse_split = {"symbol": "NHY", "date": "2025-05-06", "ratio": "1/2"}
        with self.assertRaisesRegex(Rejected, "Unsupported or duplicate split"):
            validate_actions([], [reverse_split], set(self.sessions), set(CONFIG["instruments"]))

    def test_unverified_dnb_history_and_invalid_price_are_rejected(self):
        manifest = copy.deepcopy(self.manifest)
        manifest["dnb_continuity"]["price_continuity_evidence"] = "missing"
        with self.assertRaisesRegex(Rejected, "DNB continuity"):
            validate_evidence(manifest, self.evidence_ids)
        rows = [dict(self.prices[0], open="NaN"), *self.prices[1:]]
        with self.assertRaisesRegex(Rejected, "Missing or invalid required price"):
            validate_prices(rows, self.sessions)
