"""Per-token performance memory built from closed paper trades.

The memory is learned from the bot's own history: each token's scored trades
(TP or SL outcomes), win rate and average net return after fees. A token's
history can only block a new setup once it has MIN_HISTORY_TRADES scored
trades, so new tokens are never judged on a handful of results.

Rules (env-configurable):
  MIN_HISTORY_TRADES   scored trades before history can block a token (default 8)
  MIN_HISTORY_WIN_PCT  block when win rate falls below this (default 45)
  Also blocked when average net return is negative.

CLI:
  python -m trade_bot.symbol_memory refresh   # rebuild data/symbol_stats.json
  python -m trade_bot.symbol_memory show      # print stats for active tokens
"""
import datetime as dt
import json
import os
import statistics as st
import sys

from .token_list import load as active_tokens

HERE = os.path.dirname(os.path.abspath(__file__))
LEDGER = os.path.join(HERE, "..", "data", "aurelis_paper_ledger.json")
STATS = os.path.join(HERE, "..", "data", "symbol_stats.json")
FEE_ROUND_TRIP_PCT = 0.2
WIN_OUTCOMES = {"WIN_TP1", "WIN_TP2"}
SCORED_OUTCOMES = WIN_OUTCOMES | {"LOSS_SL"}


def build_stats(trades):
    by = {}
    for t in trades:
        if t.get("status") != "CLOSED" or t.get("pnl_pct") in (None, ""):
            continue
        by.setdefault(t["symbol"], []).append(t)
    stats = {}
    for sym, rs in by.items():
        scored = [r for r in rs if r.get("outcome") in SCORED_OUTCOMES]
        wins = [r for r in scored if r["outcome"] in WIN_OUTCOMES]
        nets = [float(r["pnl_pct"]) - FEE_ROUND_TRIP_PCT for r in rs]
        stats[sym] = {
            "closed": len(rs),
            "scored": len(scored),
            "win_pct": round(100 * len(wins) / len(scored), 1) if scored else None,
            "avg_net_pct": round(st.mean(nets), 3),
        }
    return stats


def refresh(ledger_path=LEDGER, out_path=STATS):
    with open(ledger_path) as f:
        data = json.load(f)
    cols = data["paper_trades"].get("columns")
    rows = data["paper_trades"]["rows"]
    if rows and not isinstance(rows[0], dict):
        rows = [dict(zip(cols, r)) for r in rows]
    stats = build_stats(rows)
    payload = {
        "updated_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "source": os.path.basename(ledger_path),
        "symbols": stats,
    }
    with open(out_path, "w") as f:
        json.dump(payload, f, indent=2, sort_keys=True)
        f.write("\n")
    return stats


def load_stats(path=STATS):
    try:
        with open(path) as f:
            return json.load(f).get("symbols", {})
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def history_allows(symbol, stats=None):
    """True unless this token's accumulated history is clearly poor."""
    stats = load_stats() if stats is None else stats
    s = stats.get(str(symbol).upper())
    if not s or s.get("scored", 0) < int(os.getenv("MIN_HISTORY_TRADES", "8")):
        return True
    if s.get("win_pct") is not None and s["win_pct"] < float(os.getenv("MIN_HISTORY_WIN_PCT", "45")):
        return False
    if s.get("avg_net_pct", 0) < 0:
        return False
    return True


def _main(argv):
    if argv and argv[0] == "refresh":
        stats = refresh()
        print(f"Wrote {len(stats)} token histories to {STATS}")
        return 0
    stats = load_stats()
    for sym in active_tokens():
        print(sym, stats.get(sym, "no history yet"))
    return 0


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1:]))
