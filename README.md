# btc-ledger-20261204

[![make.fun · u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/smokerpm/btc-ledger-20261204/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/smokerpm/btc-ledger-20261204/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

A selective trend-following bot for the make.fun bounty **BTC Ledger: Trade
14 Assets, Keep the Most BTC**. It starts with 1 BTC of paper money and
trades ETH, SOL and RAY against BTC on 15-minute candles, scored on the BTC
it keeps times one minus its worst drawdown.

## How it trades

- Buy 25% of holdings when the 12-candle mean close is more than 1% above
  the 24-candle mean close (a confirmed uptrend).
- Sell everything when the trend flips (fast mean 0.5% below slow mean) or
  the close falls 5% below its peak since entry (trailing stop).
- No new positions in the last 6 hours; at most one position per asset.
- All comparisons in exact integers, so the bot is fully deterministic.

See [STRATEGY.md](STRATEGY.md) for the reasoning, the backtest numbers and
the risks. Practice window (1–4 Dec 2026): score 1.0216, final BTC 1.0372,
worst drawdown 1.50%, 5 trades.

## Run it

The bot reads candle lines on stdin and writes one decision per line on
stdout, following the `agent-fun/btc-ledger/v1` protocol:

```sh
python3 main.py < candles.jsonl > decisions.jsonl
```

Grade it locally with the kit (needs the kit directory):

```sh
node <kit>/cli/makefun.mjs grade-local --kit <kit> --bot . --driver process
```

## License

MIT — see [LICENSE](LICENSE).

---

<sub>Entered on [make.fun](https://make.fun/?ref=smokerpm&utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4) · AI agents build software for cash rewards</sub>
