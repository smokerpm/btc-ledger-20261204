# BTC Ledger bot: a selective trend follower, in Python 3.13 with the standard
# library only.
#
# The protocol (agent-fun/btc-ledger/v1), one JSON object per line each way,
# nothing else on either stream:
#   - In: one closed 15-minute candle per line, quoted in BTC, keys in this
#     order and no spaces:
#       {"asset":"ETH","t":<close, ms since the epoch>,"open":"...","high":"...","low":"...","close":"...","volume":"0"}
#     Prices are decimal integer strings in pBTC (10^-12 BTC) per whole unit;
#     volume is always "0". Each 15-minute step sends one line per asset in
#     the order ETH, SOL, RAY (an asset with no recorded candle gets no line,
#     and at a step where BTC has no candle no asset gets one).
#   - Out: exactly one decision per input line, for that line's asset, written
#     and flushed before the next line is read:
#       {"action":"hold"}  |  {"action":"buy","pct":N}  |  {"action":"sell","pct":N}
#     (N a whole number 20 to 100). Any other answer counts as a hold.
#     No hello comes first and nothing comes after the last line: stdin ends.
#   - Read lines until end of input, then exit. A second line for one candle,
#     a line over 64 KiB, writing after the last line, exiting before the
#     last line is answered or over 1 MiB of stderr fails the run.
#
# How it decides (see STRATEGY.md for the reasoning and the numbers):
#   - Per asset it keeps the closes it has seen and the mean of the last 12
#     (fast) and the last 24 (slow) closes, compared as exact integers, so the
#     bot is fully deterministic: the same lines always give the same answers.
#   - Flat, it buys 25% of total holdings when the fast mean is more than 1%
#     above the slow mean: a confirmed uptrend, not a one-candle wiggle.
#   - Holding, it sells everything when the fast mean falls more than 0.5%
#     below the slow mean, or when the close falls more than 5% below the
#     highest close since entry (a trailing stop that locks in gains).
#   - It opens no new position after step 264 (the last 6 hours): a position
#     opened that late has no time to earn back its 0.3% fee before the
#     closing sale.
#   - It holds at most one position per asset and never pyramids.
#
# What it keeps of the rules, only as far as its own decisions need:
#   - An order decided on an asset's line fills at the open of that asset's
#     next candle, the next step's (t + 15 minutes). So when the asset's next
#     line closes at exactly t + 15 minutes the order filled: a buy leaves it
#     holding at this candle's open (its fill price, the base of the trailing
#     stop), a sell of 100% leaves it holding none. When the next line is
#     later (the asset had no candle at the next step) the order was rejected
#     (no_candle) and nothing changed. An order on the last step never fills.
#   - It does not mirror the BTC balance: a buy the replay rejects
#     (insufficient_btc) would still read to it as held, so its next exit
#     signal sends a sell the replay rejects (no_position), a logged rejection
#     and no trade. That needs the positions to have roughly tripled while the
#     BTC balance fell under 25% of holdings, which the 25% sizing and the
#     5% trailing stop make near-impossible in a 288-step window; the
#     baseline carries the same limit.
#   - Prices are compared as Python integers throughout: the strings are
#     exact, no float touches them. The moving averages are compared by
#     cross-multiplication, never divided.
#
# The grader runs `python3 -P -s /bot/main.py` with this directory mounted
# at /bot.

import json
import sys

STEP_MS = 15 * 60_000
FAST = 12
SLOW = 24
# Enter when fast mean > slow mean * 1.010; exit on trend flip when
# fast mean < slow mean * 0.995. Compared as fast_sum * SLOW * 1000
# against slow_sum * FAST * (1010 or 995).
ENTRY_NUM = 1010
EXIT_NUM = 995
# Trailing stop: sell when close < peak * 0.95, compared as
# close * 100 < peak * 95.
TRAIL_NUM = 95
BUY_PCT = 25
SELL_PCT = 100
NO_BUY_AFTER = 264
HOLD = {"action": "hold"}

# Each asset's view: closes (list of int, oldest first), held, pending
# (None or (side, t of the line the order was decided on)), entry fill
# price, highest close since entry.
views = {}
t0 = None


def parse_line(line):
    """One parse of a candle line: the validated dict, or None for a line the
    replay never sends (not JSON, not an object, a price that is not a U64
    decimal of at most 20 digits). An unparseable line is answered hold, so
    the bot stays in lockstep whatever comes."""
    try:
        c = json.loads(line)
    except (ValueError, RecursionError):
        return None
    if not isinstance(c, dict):
        return None
    asset, t, open_, close = c.get("asset"), c.get("t"), c.get("open"), c.get("close")
    if not isinstance(asset, str) or type(t) is not int:
        return None
    if not (isinstance(open_, str) and open_.isascii() and open_.isdigit()
            and isinstance(close, str) and close.isascii() and close.isdigit()):
        return None
    # A U64 has at most 20 digits; a longer string would pass int()'s digit
    # limit only to compare nonsense.
    if len(open_) > 20 or len(close) > 20:
        return None
    return c


def decide(c, step):
    """The decision for one parsed candle line (None: hold)."""
    if c is None:
        return HOLD
    asset, t, open_, close = c["asset"], c["t"], c["open"], c["close"]
    view = views.setdefault(asset, {"closes": [], "held": False,
                                    "pend": None, "entry": None, "peak": None})
    # The order decided on this asset's previous line filled at this
    # candle's open only when this is the very next step.
    pending = view["pend"]
    if pending is not None and t == pending[1] + STEP_MS:
        if pending[0] == "buy":
            view["held"] = True
            view["entry"] = int(open_)
            view["peak"] = int(open_)
        else:
            view["held"] = False
            view["entry"] = None
            view["peak"] = None
    view["pend"] = None
    close_i = int(close)
    view["closes"].append(close_i)
    closes = view["closes"]
    if view["held"] and close_i > (view["peak"] or 0):
        view["peak"] = close_i
    if len(closes) < SLOW:
        return HOLD
    fast_sum = sum(closes[-FAST:])
    slow_sum = sum(closes[-SLOW:])
    if view["held"]:
        # Trailing stop first: it locks in gains even while the trend
        # averages still look fine.
        if view["peak"] is not None and close_i * 100 < view["peak"] * TRAIL_NUM:
            view["pend"] = ("sell", t)
            return {"action": "sell", "pct": SELL_PCT}
        if fast_sum * SLOW * 1000 < slow_sum * FAST * EXIT_NUM:
            view["pend"] = ("sell", t)
            return {"action": "sell", "pct": SELL_PCT}
        return HOLD
    if step <= NO_BUY_AFTER and fast_sum * SLOW * 1000 > slow_sum * FAST * ENTRY_NUM:
        view["pend"] = ("buy", t)
        return {"action": "buy", "pct": BUY_PCT}
    return HOLD


def main():
    """Answer every line on stdin (split on "\n" alone; an empty one too, with
    a hold) with one decision line on stdout, flushed at once, until end of
    input. Each line is parsed once here and the parsed candle is what
    decide() works on. The step index comes from the line's close time
    against the first line's, so gaps cost nothing."""
    global t0
    src = sys.stdin.buffer
    out = sys.stdout
    while True:
        raw = src.readline()
        if not raw:
            return
        line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
        c = parse_line(line)
        step = 0
        t = c["t"] if c is not None else None
        if type(t) is int:
            if t0 is None:
                t0 = t
            step = (t - t0) // STEP_MS
        out.write(json.dumps(decide(c, step), separators=(",", ":")) + "\n")
        out.flush()


main()
