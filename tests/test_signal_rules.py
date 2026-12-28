import os
import unittest
from types import SimpleNamespace
from unittest import mock

from trade_bot.signal_rules import filter_symbols, passes_score_rule, ranking_score


def sig(score, direction):
    return SimpleNamespace(score=score, direction=direction)


class SignalRulesTests(unittest.TestCase):
    def setUp(self):
        self._env = mock.patch.dict(os.environ, {}, clear=False)
        self._env.start()
        for k in ("SYMBOL_ALLOWLIST", "MIN_PUBLISH_SCORE", "MIN_LONG_SCORE"):
            os.environ.pop(k, None)

    def tearDown(self):
        self._env.stop()

    def test_filter_symbols_still_available_as_helper(self):
        universe = ["BTCUSDT", "PEOPLEUSDT", "WINUSDT", "EPICUSDT"]
        self.assertEqual(filter_symbols(universe), ["PEOPLEUSDT", "WINUSDT"])

    def test_priority_token_gets_bonus_but_not_excluded(self):
        self.assertEqual(ranking_score(SimpleNamespace(symbol="PEOPLEUSDT", score=66)), 71)
        self.assertEqual(ranking_score(SimpleNamespace(symbol="BTCUSDT", score=66)), 66)

    def test_empty_allowlist_keeps_full_universe(self):
        os.environ["SYMBOL_ALLOWLIST"] = ""
        universe = ["BTCUSDT", "PEOPLEUSDT"]
        self.assertEqual(filter_symbols(universe), universe)

    def test_custom_allowlist_is_case_insensitive(self):
        os.environ["SYMBOL_ALLOWLIST"] = " solusdt, xrpusdt "
        self.assertEqual(filter_symbols(["BTCUSDT", "SOLUSDT", "XRPUSDT"]), ["SOLUSDT", "XRPUSDT"])

    def test_score_below_65_rejected(self):
        self.assertFalse(passes_score_rule(sig(64, "SHORT")))
        self.assertTrue(passes_score_rule(sig(65, "SHORT")))

    def test_long_needs_70(self):
        self.assertFalse(passes_score_rule(sig(69, "LONG")))
        self.assertTrue(passes_score_rule(sig(70, "LONG")))

    def test_short_not_held_to_long_threshold(self):
        self.assertTrue(passes_score_rule(sig(66, "SHORT")))

    def test_thresholds_configurable(self):
        os.environ["MIN_PUBLISH_SCORE"] = "70"
        self.assertFalse(passes_score_rule(sig(68, "SHORT")))


if __name__ == "__main__":
    unittest.main()
