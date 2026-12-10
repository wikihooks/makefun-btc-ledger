#!/usr/bin/env python3
"""BTC Ledger entry: a deterministic momentum trading bot.

Protocol
--------
Input (stdin): one JSON object per line. Each object names an asset
(``asset`` or ``symbol``) and a price (``close`` or ``price``), e.g.
``{"asset": "ETH", "close": 3200.5}``.

Output (stdout): one JSON object per input line, flushed immediately:
``{"action": "hold"|"buy"|"sell", "asset": ..., "pct": 20-100}``
(``pct`` is present only for buy/sell).

The strategy is documented in STRATEGY.md. It uses no randomness, no
clock, no network, and no external data, so running it twice on the
same input produces identical output.
"""

import json
import math
import sys

# --- Strategy parameters (fixed constants; see STRATEGY.md) -----------------
FAST_WINDOW = 3        # candles in the fast moving average
SLOW_WINDOW = 8        # candles in the slow moving average
MOMENTUM_LOOKBACK = 5  # candles back for the momentum return
HISTORY_LIMIT = 64     # candles retained per asset
BUY_MOMENTUM = 0.008   # minimum +0.8% momentum to consider buying
SELL_MOMENTUM = -0.008  # momentum at or below -0.8% exits a position
MAX_DRAWDOWN = 0.06    # never buy more than 6% below the recent peak
EXIT_DRAWDOWN = 0.10   # exit if price falls 10% below the recent peak
MIN_PCT = 20
MAX_PCT = 100
MAX_ENTRY_PCT = 60     # never commit more than 60% on a first entry
MAX_EXTENSION = 0.08   # do not chase price >8% above the slow average


def clamp_pct(value):
    """Clamp a position size to the allowed 20-100 percent range."""
    return max(MIN_PCT, min(MAX_PCT, int(round(value))))


def moving_average(values):
    return sum(values) / len(values)


class AssetState:
    """Per-asset price history and whether we currently hold a position."""

    __slots__ = ("prices", "holding")

    def __init__(self):
        self.prices = []
        self.holding = False

    def decide(self, price):
        """Record one price and return (action, pct-or-None)."""
        self.prices.append(price)
        if len(self.prices) > HISTORY_LIMIT:
            self.prices = self.prices[-HISTORY_LIMIT:]

        # Not enough history yet: stay out rather than guess.
        if len(self.prices) < SLOW_WINDOW:
            return "hold", None

        fast = moving_average(self.prices[-FAST_WINDOW:])
        slow = moving_average(self.prices[-SLOW_WINDOW:])
        momentum = price / self.prices[-MOMENTUM_LOOKBACK] - 1.0
        peak = max(self.prices)
        drawdown = 1.0 - price / peak if peak > 0 else 0.0

        if self.holding:
            # Exit on a trend break, negative momentum, or deep drawdown.
            if fast < slow or momentum <= SELL_MOMENTUM or drawdown >= EXIT_DRAWDOWN:
                self.holding = False
                return "sell", MAX_PCT
            return "hold", None

        # Flat: enter only on a confirmed uptrend with positive momentum,
        # without chasing a price far below its peak or stretched far
        # above its slow average (a late, overextended entry).
        extension = price / slow - 1.0 if slow > 0 else 0.0
        if (
            fast > slow
            and momentum >= BUY_MOMENTUM
            and drawdown <= MAX_DRAWDOWN
            and extension <= MAX_EXTENSION
        ):
            # Volatility-adjusted sizing: base size scales with momentum
            # (+0.8% -> 20%, capped at 60% for a first entry), then is
            # cut when recent candle-to-candle returns are erratic, so a
            # single spike cannot command a full-size position.
            returns = [
                self.prices[i] / self.prices[i - 1] - 1.0
                for i in range(max(1, len(self.prices) - SLOW_WINDOW), len(self.prices))
            ]
            mean = sum(returns) / len(returns)
            volatility = math.sqrt(
                sum((r - mean) ** 2 for r in returns) / len(returns)
            )
            base = min(MAX_ENTRY_PCT, 20 + (momentum - BUY_MOMENTUM) * 1600)
            pct = clamp_pct(base - volatility * 800)
            self.holding = True
            return "buy", pct

        return "hold", None


def parse_line(line):
    """Return (asset, price) for a valid input line, else (asset, None)."""
    try:
        row = json.loads(line)
    except (ValueError, TypeError):
        return None, None
    if not isinstance(row, dict):
        return None, None

    asset = row.get("asset") or row.get("symbol") or "BTC"
    if not isinstance(asset, str) or not asset:
        asset = "BTC"

    price = row.get("close")
    if price is None:
        price = row.get("price")
    # bool is a subclass of int; reject it explicitly.
    if isinstance(price, bool) or not isinstance(price, (int, float)):
        return asset, None
    price = float(price)
    if not math.isfinite(price) or price <= 0:
        return asset, None
    return asset, price


def main():
    states = {}
    out = sys.stdout
    for line in sys.stdin:
        if not line.strip():
            continue
        asset, price = parse_line(line)
        if price is None:
            reply = {"action": "hold"}
            if asset is not None:
                reply["asset"] = asset
            out.write(json.dumps(reply) + "\n")
            out.flush()
            continue

        state = states.setdefault(asset, AssetState())
        action, pct = state.decide(price)
        reply = {"action": action, "asset": asset}
        if pct is not None:
            reply["pct"] = pct
        out.write(json.dumps(reply) + "\n")
        out.flush()


if __name__ == "__main__":
    main()
