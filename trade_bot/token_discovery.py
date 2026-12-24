"""Discover tokens similar to proven ones, suggest them, and add them safely.

Two outputs, both derived from the paper ledger:

1. Suggestions (data/token_suggestions.json): tokens outside the active list
   with >= SUGGEST_MIN_SCORED scored trades and a good record, ranked by how
   closely their trading traits match the active list's proven tokens. Nothing
   is traded on suggestions.

2. Automatic changes (data/token_list.json, logged in data/token_changes.json):
   a candidate with >= AUTO_MIN_SCORED scored trades, win rate >= AUTO_MIN_WIN_PCT
   and positive average net return is
     - added if the list has a free slot, or
     - swapped in for the weakest active token, but only when that token has its
       own AUTO_MIN_SCORED-trade record and the candidate clearly beats it.
   At most one change is made per run, and the list never exceeds LIST_SIZE.

Traits are taken from the ledger itself (stop distance, holding time), since
market data is not available to the workflow.

CLI: python -m trade_bot.token_discovery run
"""
import collections
import json
import math
import os
import statistics as st
import sys

from . import symbol_memory, token_list

HERE = os.path.dirname(os.path.abspath(__file__))
SUGGESTIONS = os.path.join(HERE, "..", "data", "token_suggestions.json")
CHANGES = os.path.join(HERE, "..", "data", "token_changes.json")
LIST_SIZE = 10
SUGGEST_MIN_SCORED = 3
SUGGEST_MIN_WIN_PCT = 60.0
AUTO_MIN_SCORED = 8
AUTO_MIN_WIN_PCT = 60.0
SCORED = {"WIN_TP1", "WIN_TP2", "LOSS_SL"}


def _traits(rows):
    """Per-symbol traits: stop distance %, holding hours and win/loss record."""
    from datetime import datetime
    by = collections.defaultdict(list)
    for r in rows:
        if r.get("status") == "CLOSED" and r.get("pnl_pct") not in (None, ""):
            by[r["symbol"]].append(r)
    out = {}
    for sym, rs in by.items():
        sl, hours = [], []
        for r in rs:
            try:
                sl.append(abs(float(r["entry"]) - float(r["stop_loss"])) / float(r["entry"]) * 100)
                opened = datetime.fromisoformat(r["opened_at"])
                closed = datetime.fromisoformat(r["closed_at"])
                hours.append((closed - opened).total_seconds() / 3600)
            except (TypeError, ValueError, KeyError, ZeroDivisionError):
                continue
        scored = [r for r in rs if r.get("outcome") in SCORED]
        wins = [r for r in scored if r["outcome"] in ("WIN_TP1", "WIN_TP2")]
        nets = [float(r["pnl_pct"]) - symbol_memory.FEE_ROUND_TRIP_PCT for r in rs]
        out[sym] = {
            "scored": len(scored),
            "win_pct": 100 * len(wins) / len(scored) if scored else 0.0,
            "avg_net_pct": st.mean(nets),
            "sl_pct": st.median(sl) if sl else None,
            "hours": st.median(hours) if hours else None,
        }
    return out


def _distance(a, b):
    """Distance on log stop-distance and log holding time (None-safe)."""
    if a["sl_pct"] is None or b["sl_pct"] is None or a["hours"] is None or b["hours"] is None:
        return float("inf")
    return math.hypot(math.log(a["sl_pct"] / b["sl_pct"]), math.log(max(a["hours"], .1) / max(b["hours"], .1)))


def suggest(traits, active):
    proven = [traits[s] for s in active if s in traits and traits[s]["scored"] >= SUGGEST_MIN_SCORED
              and traits[s]["win_pct"] >= SUGGEST_MIN_WIN_PCT and traits[s]["avg_net_pct"] > 0]
    if not proven:
        return []
    cands = []
    for sym, t in traits.items():
        if sym in active or t["scored"] < SUGGEST_MIN_SCORED:
            continue
        if t["win_pct"] < SUGGEST_MIN_WIN_PCT or t["avg_net_pct"] <= 0:
            continue
        dist = min(_distance(t, p) for p in proven)
        cands.append({"symbol": sym, "scored": t["scored"], "win_pct": round(t["win_pct"], 1),
                      "avg_net_pct": round(t["avg_net_pct"], 2), "similarity_distance": round(dist, 3)})
    cands.sort(key=lambda c: (c["similarity_distance"], -c["win_pct"]))
    return cands[:5]


def auto_change(traits, active):
    """Return (new_active_list, change_or_None). At most one change."""
    eligible = [s for s, t in traits.items() if s not in active and t["scored"] >= AUTO_MIN_SCORED
                and t["win_pct"] >= AUTO_MIN_WIN_PCT and t["avg_net_pct"] > 0]
    if not eligible:
        return list(active), None
    best = max(eligible, key=lambda s: (traits[s]["win_pct"], traits[s]["avg_net_pct"]))
    cand = traits[best]
    if len(active) < LIST_SIZE:
        return list(active) + [best], {"action": "add", "symbol": best, "reason": f"{cand['scored']} scored, {cand['win_pct']:.0f}% wins"}
    weakest, weak_t = None, None
    for s in active:
        t = traits.get(s)
        if t is None or t["scored"] < AUTO_MIN_SCORED:
            continue  # cannot be judged yet, never replaced
        if weak_t is None or (t["win_pct"], t["avg_net_pct"]) < (weak_t["win_pct"], weak_t["avg_net_pct"]):
            weakest, weak_t = s, t
    if weakest is None:
        return list(active), None
    if cand["win_pct"] >= weak_t["win_pct"] + 10 and cand["avg_net_pct"] > weak_t["avg_net_pct"]:
        new = [best if s == weakest else s for s in active]
        return new, {"action": "replace", "symbol": best, "replaces": weakest,
                     "reason": f"{cand['win_pct']:.0f}% wins vs {weak_t['win_pct']:.0f}%"}
    return list(active), None


def run(ledger_path=symbol_memory.LEDGER):
    with open(ledger_path) as f:
        data = json.load(f)
    cols = data["paper_trades"].get("columns")
    rows = data["paper_trades"]["rows"]
    if rows and not isinstance(rows[0], dict):
        rows = [dict(zip(cols, r)) for r in rows]
    active = token_list.load()
    traits = _traits(rows)
    suggestions = suggest(traits, active)
    with open(SUGGESTIONS, "w") as f:
        json.dump({"active": active, "suggestions": suggestions}, f, indent=2)
        f.write("\n")
    new_list, change = auto_change(traits, active)
    if change:
        token_list.save(new_list, f"auto: {change['action']} {change['symbol']}")
        log = []
        if os.path.exists(CHANGES):
            with open(CHANGES) as f:
                log = json.load(f)
        log.append(change)
        with open(CHANGES, "w") as f:
            json.dump(log, f, indent=2)
            f.write("\n")
    return suggestions, change


def _main(argv):
    if argv and argv[0] == "run":
        suggestions, change = run()
        print("Suggestions:", [s["symbol"] for s in suggestions] or "none")
        print("Change:", change or "none")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1:]))
