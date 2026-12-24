"""Symbol allowlist and score rules applied before a setup can be published.

Both rules are configurable through environment variables. They only decide
which generated signals are kept; they never place orders.

- SYMBOL_ALLOWLIST: comma-separated Binance USDT spot symbols. Empty string
  disables the allowlist (full universe). The default is a fixed list of
  high-liquidity pairs chosen by liquidity, NOT by past P&L, so it can be
  judged fairly on new signals. Verify the list against live 24h volume.
- MIN_PUBLISH_SCORE: minimum signal score (default 65). The 60-64 band was
  unprofitable in the accumulated paper ledger.
- MIN_LONG_SCORE: extra minimum for LONG signals (default 70). Longs were the
  weaker side in the ledger; shorts are held to MIN_PUBLISH_SCORE only.
"""
import os

DEFAULT_ALLOWLIST = (
    "BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT",
    "DOGEUSDT", "ADAUSDT", "AVAXUSDT", "LINKUSDT", "LTCUSDT",
)


def symbol_allowlist():
    raw = os.getenv("SYMBOL_ALLOWLIST")
    if raw is None:
        return set(DEFAULT_ALLOWLIST)
    return {s.strip().upper() for s in raw.split(",") if s.strip()}


def filter_symbols(symbols):
    """Keep only allowlisted symbols. An empty allowlist keeps everything."""
    allowed = symbol_allowlist()
    if not allowed:
        return list(symbols)
    return [s for s in symbols if str(s).upper() in allowed]


def passes_score_rule(signal):
    score = float(getattr(signal, "score", 0) or 0)
    direction = str(getattr(signal, "direction", "WAIT")).upper()
    if score < int(os.getenv("MIN_PUBLISH_SCORE", "65")):
        return False
    if direction == "LONG" and score < int(os.getenv("MIN_LONG_SCORE", "70")):
        return False
    return True
