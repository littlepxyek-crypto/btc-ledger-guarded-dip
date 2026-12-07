#!/usr/bin/env python3
"""BTC Ledger entry v3: buy the deepest dip, sell the bounce - behind a
dual trend guard.

The core is exactly the v2 strategy (see STRATEGY.md): stay in BTC,
buy the asset with the deepest trailing 4-candle drop of at least 1.5%
with 100% of holdings, sell at +3.5% over the fill price, -5% under
it, or after 96 candles, with one dust sweep after a filled sell.

v3 adds the C1 dual trend guard on entries only. A dip buy must also
pass both trend checks on the candidate asset's own closes:
  - short trend: trailing 48-candle return above -3% (the buy is
    blocked until 48 candles of history exist), and
  - long trend: trailing 192-candle return above -8% whenever 192
    candles of history exist.
The guard exists because the v2 audit measured the core's fatal
weakness: in a persistent downtrend it keeps buying dips into stop
after stop (score 0.6135 against 1.0 for holding BTC on a synthetic
-0.15%-per-step window). Across an eight-scenario suite built from
the practice window, the guarded version scores identically to v2 on
the practice window and in uptrends (1.076265), holds 1.0 in the
crash scenario (it simply never buys), and lifts the worst scenario
score from 0.6135 to 0.9122, at the known cost of a milder-downtrend
score of 0.9122 against v2's 0.9604 (mirror estimate). Measured with
this exact bot through the ledger engine: practice window 1.076265
(decisions identical to v2), crash window 1.000000 with zero trades,
time-reversed window 0.964128, crash-then-recovery window 1.080871.
Exits are unchanged.

The bot speaks the agent-fun/btc-ledger/v1 line protocol: one JSON
candle per stdin line, exactly one JSON decision per line on stdout.
It tracks its own orders the way the replay settles them - an order
decided on an asset's candle fills at that asset's next candle's
open, which the bot confirms when the next candle's close time is
exactly one step later; a wider gap means the order was rejected and
the state rolls back. All arithmetic is on integers parsed from the
price strings; no float ever touches a price. Single file, standard
library only, no randomness: two runs on the same candles give the
same decisions.
"""

import json
import sys

STEP_MS = 15 * 60_000
ASSETS = ("ETH", "SOL", "RAY")
LOOKBACK = 4            # candles in the trailing dip return
DIP_BPS = 150           # buy the dip at -1.5% or deeper
TAKE_BPS = 350          # take profit at +3.5% over the fill price
STOP_BPS = 500          # stop loss at -5% under the fill price
MAX_HOLD = 96           # candles; 24 hours in the position at most
TREND_SHORT = 48        # short trend guard window (candles)
TREND_SHORT_FLOOR = -300    # short trend must be above -3%
TREND_LONG = 192        # long trend guard window (candles)
TREND_LONG_FLOOR = -800     # long trend must be above -8% when known
HOLD = {"action": "hold"}

hist = {a: [] for a in ASSETS}      # closes per asset, in arrival order
last_t = {a: None for a in ASSETS}  # close time of each asset's last candle

phase = "flat"        # flat | pending_buy | holding | pending_sell
pend_asset = None     # asset of the order awaiting its fill candle
pend_t = 0            # close time of the candle that decided the order
swept = False         # the current pending sell is the dust sweep
hold_asset = None     # asset of the open position
entry_price = 0       # open of the fill candle (the price paid)
entry_idx = -1        # index of the fill candle in hist[hold_asset]


def parse_candle(line):
    """Read one protocol line; return (asset, t, open, close) or None
    when the line is not a readable candle (answered with a hold)."""
    try:
        c = json.loads(line)
    except (ValueError, RecursionError):
        return None
    if not isinstance(c, dict):
        return None
    asset, t = c.get("asset"), c.get("t")
    open_, close = c.get("open"), c.get("close")
    if asset not in ASSETS or type(t) is not int:
        return None
    for p in (open_, close):
        if not (isinstance(p, str) and p.isascii() and p.isdigit()) or len(p) > 20:
            return None
    return asset, t, int(open_), int(close)


def trailing_bps(asset, lookback):
    """Trailing lookback-candle return of one asset, in basis points,
    from its own recorded closes; None when not enough history."""
    h = hist[asset]
    if len(h) <= lookback:
        return None
    past = h[-1 - lookback]
    if past <= 0:
        return None
    return (h[-1] - past) * 10_000 // past


def guard_allows(asset):
    """The C1 dual trend guard: both trend checks on the candidate."""
    short = trailing_bps(asset, TREND_SHORT)
    if short is None or short <= TREND_SHORT_FLOOR:
        return False
    long = trailing_bps(asset, TREND_LONG)
    if long is not None and long <= TREND_LONG_FLOOR:
        return False
    return True


def decide(line):
    global phase, pend_asset, pend_t, swept, hold_asset, entry_price, entry_idx
    parsed = parse_candle(line)
    if parsed is None:
        return HOLD
    asset, t, open_, close = parsed
    hist[asset].append(close)
    last_t[asset] = t
    idx = len(hist[asset]) - 1

    # Settle a pending order first: it filled only when this candle is
    # exactly one step after the deciding one.
    if phase == "pending_buy" and asset == pend_asset:
        if t == pend_t + STEP_MS:
            phase = "holding"
            hold_asset = asset
            entry_price = open_
            entry_idx = idx
        else:
            phase = "flat"  # rejected (no candle at the next step)
        pend_asset = None
    elif phase == "pending_sell" and asset == pend_asset:
        if t == pend_t + STEP_MS:
            if not swept:
                # The sale filled. A sell sized from the deciding
                # candle's close can leave a dust residue of the
                # position; sweep it with one more full sell. If
                # nothing is left, the ledger rejects it harmlessly.
                swept = True
                pend_t = t
                return {"action": "sell", "pct": 100}
            phase = "flat"
            hold_asset = None
        else:
            # Rejected: a failed first sell leaves us holding; a
            # failed sweep leaves at most unsellable dust behind.
            phase = "flat" if swept else "holding"
            if swept:
                hold_asset = None
        pend_asset = None
        swept = False

    if phase == "holding" and asset == hold_asset:
        gain = (close - entry_price) * 10_000 // entry_price if entry_price > 0 else 0
        if gain >= TAKE_BPS or gain <= -STOP_BPS or idx - entry_idx >= MAX_HOLD:
            phase = "pending_sell"
            pend_asset = asset
            pend_t = t
            return {"action": "sell", "pct": 100}
        return HOLD

    if phase == "flat":
        worst, worst_bps = None, None
        for a in ASSETS:
            if last_t[a] != t:
                continue  # no candle for this step yet: not a candidate
            r = trailing_bps(a, LOOKBACK)
            if r is not None and (worst_bps is None or r < worst_bps):
                worst, worst_bps = a, r
        if worst is not None and worst == asset and worst_bps <= -DIP_BPS:
            if guard_allows(worst):
                phase = "pending_buy"
                pend_asset = asset
                pend_t = t
                return {"action": "buy", "pct": 100}
    return HOLD


def main():
    src = sys.stdin.buffer
    out = sys.stdout
    while True:
        raw = src.readline()
        if not raw:
            return
        line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
        out.write(json.dumps(decide(line), separators=(",", ":")) + "\n")
        out.flush()


main()
