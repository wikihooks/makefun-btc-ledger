# Strategy

A deterministic, long-only momentum bot. It reads one JSON candle per
line on stdin (`{"asset": ..., "close": ...}`, with `symbol`/`price`
accepted as aliases) and answers one JSON line per input on stdout:
`hold`, `buy`, or `sell`, with `pct` between 20 and 100 on trades.
Each asset is tracked independently. There is no randomness, clock,
network access, or external data, so two runs on the same input give
identical output.

## Entry

The bot stays flat until it has at least 8 candles for an asset, then
buys only when all three conditions hold:

- Trend: the 3-candle moving average is above the 8-candle average.
- Momentum: price is at least +0.8% above its level 5 candles ago.
- Drawdown guard: price is no more than 6% below its recent peak, so
  the bot does not chase a falling market.
- Extension guard: price is no more than 8% above its 8-candle
  average, so the bot does not buy a late, overextended spike.

Position size is volatility-adjusted: the base size scales with
momentum strength from 20% at the +0.8% threshold, capped at 60% for
a first entry, and is then reduced when recent candle-to-candle
returns are erratic. A single spike therefore cannot command a
full-size position. While a position is open the bot holds instead
of adding, which limits turnover and the simulated per-fill fee.

## Exit

An open position is sold in full (100%) when any of these triggers:

- Trend break: the 3-candle average falls below the 8-candle average.
- Momentum turns to -0.8% or worse over 5 candles.
- Drawdown from the recent peak reaches 10%.

Exiting early on trend or momentum breaks is deliberate: the score
penalizes worst drawdown, so protecting capital matters more than
capturing the last part of a move.

## Risk controls

- No leverage, no shorting, one position per asset at a time.
- Malformed lines, missing fields, and non-positive or non-finite
  prices produce a safe `hold` instead of crashing.
- History is capped at the last 64 candles per asset, keeping memory
  bounded on long runs.
