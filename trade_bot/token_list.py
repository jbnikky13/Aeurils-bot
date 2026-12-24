"""Editable list of tokens the bot may publish signals for.

Source of truth: data/token_list.json. The SYMBOL_ALLOWLIST env var, when set,
overrides the file (empty string = no restriction).

CLI:
  python -m trade_bot.token_list show
  python -m trade_bot.token_list add SYMBOL [SYMBOL ...]
  python -m trade_bot.token_list remove SYMBOL [SYMBOL ...]
  python -m trade_bot.token_list set SYMBOL [SYMBOL ...]   # replace the list
  python -m trade_bot.token_list reset                      # restore shortlist
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FILE = os.path.join(HERE, "..", "data", "token_list.json")
DEFAULT = [
    "METABUSDT", "STOUSDT", "PEOPLEUSDT", "0GUSDT", "GLMRUSDT",
    "BNSOLUSDT", "ADXUSDT", "CATIUSDT", "PENDLEUSDT", "WINUSDT",
]


def _norm(symbols):
    out = []
    for s in symbols:
        s = str(s).strip().upper()
        if s and s not in out:
            out.append(s)
    return out


def load():
    """Return the active list of symbols (env override first, then file)."""
    raw = os.getenv("SYMBOL_ALLOWLIST")
    if raw is not None:
        return _norm(raw.split(","))
    try:
        with open(FILE) as f:
            return _norm(json.load(f).get("symbols", []))
    except FileNotFoundError:
        return list(DEFAULT)


def save(symbols, source="manual edit"):
    data = {
        "description": "Tokens the bot may publish signals for. Edit with: python -m trade_bot.token_list. SYMBOL_ALLOWLIST env var overrides this file when set.",
        "source": source,
        "symbols": _norm(symbols),
    }
    os.makedirs(os.path.dirname(FILE), exist_ok=True)
    with open(FILE, "w") as f:
        json.dump(data, f, indent=2)
        f.write("\n")
    return data["symbols"]


def _main(argv):
    if not argv or argv[0] == "show":
        print("\n".join(load()) or "(empty: all Binance USDT spot pairs)")
        return 0
    cmd, args = argv[0], argv[1:]
    current = load()
    if cmd == "add":
        new = _norm(current + args)
        save(new, "manual edit: add")
    elif cmd == "remove":
        drop = {a.strip().upper() for a in args}
        new = [s for s in current if s not in drop]
        save(new, "manual edit: remove")
    elif cmd == "set":
        save(args, "manual edit: set")
    elif cmd == "reset":
        save(DEFAULT, "reset to shortlist")
    else:
        print(__doc__)
        return 2
    print("Active tokens:", ", ".join(load()) or "(none)")
    return 0


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1:]))
