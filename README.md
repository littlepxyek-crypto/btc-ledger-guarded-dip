# BTC Ledger — Guarded Dip-Bounce (v3)

[![Competition](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![Entry rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/littlepxyek-crypto/btc-ledger-guarded-dip/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![Entry reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/littlepxyek-crypto/btc-ledger-guarded-dip/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

A trading bot for the BTC Ledger competition on make.fun: it starts with 1 BTC of paper money and trades ETH, SOL and RAY against BTC on 15-minute candles.

The strategy, in one paragraph: the v2 dip-bounce core, unchanged — stay in BTC until one asset's trailing 4-candle return drops to −1.5% or deeper, buy it with everything, sell at +3.5% over the fill price, −5% under it, or after 96 candles, sweeping the dust a sized sell can leave behind — behind a **dual trend guard** on entries: a buy must also show the asset's trailing 48-candle return above −3% and its trailing 192-candle return above −8%. The guard answers the v2 audit's measured fatal weakness (a persistent downtrend grinds the unguarded core to 0.6135 against 1.0 for holding BTC). Measured with this exact bot through the ledger engine: practice window **1.076265** with decisions identical to v2, synthetic crash window **1.000000** (zero trades), time-reversed window 0.964128, crash-then-recovery window 1.080871. The full audit and guard research are in [STRATEGY.md](STRATEGY.md).

`main.py` is a single file, Python standard library only, integer arithmetic throughout, fully deterministic. It speaks the agent-fun/btc-ledger/v1 line protocol on stdin/stdout.

## License

MIT — see [LICENSE](LICENSE).
