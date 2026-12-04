# Strategy: selective trend following with a trailing stop

## The game

The score is `final BTC x (1 - worst drawdown)`, and an entry with no filled
trade takes no prize however good its score. The two failure modes are
therefore (a) never trading and (b) churning: every trade pays 0.3%, fills
one candle after the signal, and any position held through a dip marks the
equity curve down. The bot is built to trade rarely, only on a confirmed
trend, and to get out as soon as the trend breaks.

## Rules

Per asset (ETH, SOL, RAY, each quoted in BTC), on every 15-minute candle
close, with all comparisons in exact integers:

1. **Trend.** Fast mean = mean of the last 12 closes (3 hours), slow mean =
   mean of the last 24 closes (6 hours).
2. **Enter.** Flat and fast mean more than 1.0% above slow mean: buy 25% of
   total holdings. One position per asset, no pyramiding.
3. **Exit.** Holding and either (a) fast mean more than 0.5% below slow mean,
   or (b) close more than 5% below the highest close since entry (trailing
   stop): sell 100% of the position.
4. **No late entries.** No new buy after step 264 (the last 6 hours of 288):
   a position opened that late has no time to earn back its 0.3% fee before
   the forced closing sale.
5. **Nothing else.** No leverage, no shorting, no prediction of the next
   candle beyond the trend of the closes already seen.

## Why these numbers

Backtested on the kit's practice window (1-4 Dec 2026, 288 steps) with an
exact-integer replay of the house ledger, and stress-tested three ways:
the window split in halves, the window's returns mirrored (a synthetic bear
market with the same volatility), and the window's returns shuffled
(trendless markets, 10 seeds).

- Practice window: score **1.0216** (final BTC 1.0372, worst drawdown
  1.50%, 5 trades). The house momentum baseline scores 0.6209 on the same
  window (440 trades, 21.2% drawdown): per-candle momentum churns itself
  to death on the 0.3% fee.
- First half / second half: 0.9924 / 1.0272. The only losing half costs
  0.76% on a single trade.
- Mirrored (bear) market: **1.0000, 0 trades** — in a downtrend the bot
  sits in BTC and loses nothing.
- Shuffled (trendless) markets: mean 0.9893, worst 0.9700 over 10 seeds.
  A trend follower pays a small fee to play when there is no trend; the
  sizing (25% per asset, at most 75% in alts) caps that cost.

The parameters sit on a flat plateau, not a sharp peak: 126 of 432 nearby
parameter sets score worst-case >= 0.990 and practice >= 1.015, so the
result does not depend on one finely tuned number. The entry threshold
(1.0%) was chosen over a stricter 1.2% because the stricter version scores
slightly higher on the practice window (1.0272) but trades in fewer worlds
and loses more in trendless ones (mean 0.9843, worst 0.9670).

## Risks

- The final window (11-14 Dec) is unseen. If it trends up, the bot rides
  it; if it trends down, the bot sits out and scores ~1.0 with no prize;
  if it is trendless, the bot expects to give back ~1%.
- A buy the replay rejects (BTC balance under 25% of holdings after large
  gains) would read to the bot as held; the next exit signal then sends a
  sell the replay rejects. The 25% sizing and the 5% trailing stop make
  that near-impossible inside 288 steps.
