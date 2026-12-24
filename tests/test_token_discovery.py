import unittest

from trade_bot import token_discovery as td


def t(scored, win, avg, sl=3.0, hours=10.0):
    return {"scored": scored, "win_pct": win, "avg_net_pct": avg, "sl_pct": sl, "hours": hours}


class SuggestTests(unittest.TestCase):
    def test_suggests_similar_good_token_outside_list(self):
        traits = {"ACTIVEUSDT": t(5, 80, 2.0), "NEWUSDT": t(3, 67, 1.0, sl=3.1, hours=11)}
        out = td.suggest(traits, ["ACTIVEUSDT"])
        self.assertEqual([x["symbol"] for x in out], ["NEWUSDT"])

    def test_bad_or_thin_tokens_not_suggested(self):
        traits = {"ACTIVEUSDT": t(5, 80, 2.0), "BADUSDT": t(6, 30, -1.0), "THINUSDT": t(2, 100, 5.0)}
        self.assertEqual(td.suggest(traits, ["ACTIVEUSDT"]), [])

    def test_no_suggestions_without_proven_members(self):
        traits = {"ACTIVEUSDT": t(1, 100, 5.0), "NEWUSDT": t(3, 67, 1.0)}
        self.assertEqual(td.suggest(traits, ["ACTIVEUSDT"]), [])


class AutoChangeTests(unittest.TestCase):
    def test_adds_when_free_slot(self):
        traits = {"NEWUSDT": t(8, 75, 1.5)}
        new, change = td.auto_change(traits, ["A", "B"])
        self.assertEqual(new, ["A", "B", "NEWUSDT"])
        self.assertEqual(change["action"], "add")

    def test_no_add_below_minimum_record(self):
        traits = {"NEWUSDT": t(7, 100, 5.0)}
        new, change = td.auto_change(traits, ["A"])
        self.assertEqual(new, ["A"]); self.assertIsNone(change)

    def test_replaces_weakest_proven_member_when_clearly_better(self):
        active = ["GOOD", "WEAK"] + [f"X{i}" for i in range(8)]
        traits = {"GOOD": t(10, 80, 2.0), "WEAK": t(10, 50, 0.1), "NEWUSDT": t(8, 75, 1.5)}
        new, change = td.auto_change(traits, active)
        self.assertIn("NEWUSDT", new); self.assertNotIn("WEAK", new)
        self.assertEqual(change["action"], "replace")
        self.assertEqual(len(new), len(active))

    def test_no_replace_when_not_clearly_better(self):
        active = ["WEAK"] + [f"X{i}" for i in range(9)]
        traits = {"WEAK": t(10, 70, 0.5), "NEWUSDT": t(8, 75, 1.5)}
        new, change = td.auto_change(traits, active)
        self.assertEqual(new, active); self.assertIsNone(change)

    def test_unjudged_members_never_replaced(self):
        active = ["THIN"] + [f"X{i}" for i in range(9)]
        traits = {"THIN": t(2, 0, -5.0), "NEWUSDT": t(8, 100, 5.0)}
        new, change = td.auto_change(traits, active)
        self.assertEqual(new, active); self.assertIsNone(change)


if __name__ == "__main__":
    unittest.main()
