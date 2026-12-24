import json
import os
import tempfile
import unittest
from unittest import mock

from trade_bot import symbol_memory, token_list


def trade(sym, outcome, pnl, status="CLOSED"):
    return {"symbol": sym, "outcome": outcome, "pnl_pct": pnl, "status": status}


class TokenListTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.file = os.path.join(self.tmp.name, "token_list.json")
        self.p = mock.patch.object(token_list, "FILE", self.file)
        self.p.start()
        self.env = mock.patch.dict(os.environ, {}, clear=False)
        self.env.start()
        os.environ.pop("SYMBOL_ALLOWLIST", None)

    def tearDown(self):
        self.env.stop()
        self.p.stop()
        self.tmp.cleanup()

    def test_missing_file_uses_shortlist(self):
        self.assertIn("WINUSDT", token_list.load())

    def test_add_remove_set_roundtrip(self):
        token_list.save(["AAAUSDT", "bbbusdt", "AAAUSDT"])
        self.assertEqual(token_list.load(), ["AAAUSDT", "BBBUSDT"])
        token_list.save(token_list.load() + ["CCCUSDT"])
        self.assertEqual(token_list.load(), ["AAAUSDT", "BBBUSDT", "CCCUSDT"])

    def test_env_overrides_file(self):
        token_list.save(["AAAUSDT"])
        os.environ["SYMBOL_ALLOWLIST"] = "XXXUSDT"
        self.assertEqual(token_list.load(), ["XXXUSDT"])


class SymbolMemoryTests(unittest.TestCase):
    def test_build_stats_counts_scored_and_wins(self):
        stats = symbol_memory.build_stats([
            trade("AAAUSDT", "WIN_TP1", 5.0),
            trade("AAAUSDT", "LOSS_SL", -4.0),
            trade("AAAUSDT", "EXPIRED", 0.5),
            trade("AAAUSDT", None, None, status="OPEN"),
        ])
        self.assertEqual(stats["AAAUSDT"]["closed"], 3)
        self.assertEqual(stats["AAAUSDT"]["scored"], 2)
        self.assertEqual(stats["AAAUSDT"]["win_pct"], 50.0)

    def test_new_token_is_never_blocked(self):
        stats = {"AAAUSDT": {"scored": 3, "win_pct": 0.0, "avg_net_pct": -5}}
        self.assertTrue(symbol_memory.history_allows("AAAUSDT", stats))

    def test_poor_history_blocks_once_enough_trades(self):
        stats = {"AAAUSDT": {"scored": 10, "win_pct": 30.0, "avg_net_pct": 0.5}}
        self.assertFalse(symbol_memory.history_allows("AAAUSDT", stats))

    def test_negative_average_blocks(self):
        stats = {"AAAUSDT": {"scored": 10, "win_pct": 60.0, "avg_net_pct": -0.2}}
        self.assertFalse(symbol_memory.history_allows("AAAUSDT", stats))

    def test_good_history_allowed(self):
        stats = {"AAAUSDT": {"scored": 10, "win_pct": 70.0, "avg_net_pct": 1.2}}
        self.assertTrue(symbol_memory.history_allows("AAAUSDT", stats))

    def test_refresh_writes_stats_file(self):
        with tempfile.TemporaryDirectory() as d:
            ledger = os.path.join(d, "ledger.json")
            out = os.path.join(d, "stats.json")
            with open(ledger, "w") as f:
                json.dump({"paper_trades": {"columns": ["symbol", "outcome", "pnl_pct", "status"],
                                            "rows": [["AAAUSDT", "WIN_TP1", 5.0, "CLOSED"]]}}, f)
            symbol_memory.refresh(ledger, out)
            with open(out) as f:
                self.assertIn("AAAUSDT", json.load(f)["symbols"])


if __name__ == "__main__":
    unittest.main()
