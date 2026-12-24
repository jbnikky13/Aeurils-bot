"""Symbol allowlist and score rules applied before a setup can be published.

Both rules are configurable through environment variables. They only decide
which generated signals are kept; they never place orders.

- Token list: data/token_list.json (edit with `python -m trade_bot.token_list`).
  SYMBOL_ALLOWLIST env overrides it; empty string disables the restriction.
- Per-token history: a token with a poor track record (see symbol_memory) is
  skipped once it has enough scored trades.
- MIN_PUBLISH_SCORE: minimum signal score (default 65). The 60-64 band was
  unprofitable in the accumulated paper ledger.
- MIN_LONG_SCORE: extra minimum for LONG signals (default 70). Longs were the
  weaker side in the ledger; shorts are held to MIN_PUBLISH_SCORE only.
"""
import os

from .symbol_memory import history_allows
from .token_list import load as load_tokens


def symbol_allowlist():
    """Active token list (SYMBOL_ALLOWLIST env, else data/token_list.json)."""
    return set(load_tokens())


def filter_symbols(symbols):
    """Keep only allowlisted symbols. An empty allowlist keeps everything."""
    allowed = symbol_allowlist()
    if not allowed:
        return list(symbols)
    return [s for s in symbols if str(s).upper() in allowed]


def passes_history_rule(symbol):
    return history_allows(symbol)


def passes_score_rule(signal):
    score = float(getattr(signal, "score", 0) or 0)
    direction = str(getattr(signal, "direction", "WAIT")).upper()
    if score < int(os.getenv("MIN_PUBLISH_SCORE", "65")):
        return False
    if direction == "LONG" and score < int(os.getenv("MIN_LONG_SCORE", "70")):
        return False
    return True
