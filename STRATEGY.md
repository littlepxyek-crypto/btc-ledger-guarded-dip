# Strategy — BTC Ledger v3: dip-bounce behind a dual trend guard

## Lineage

- **v1** (counted first): static basket ETH 60 / SOL 20 / RAY 20 with a 5%
  trailing stop. Dev score 1.063816474503.
- **v2** (counted until v3): causal mean reversion — buy the deepest
  trailing-4-candle dip of at least 1.5% at 100%, exit at +3.5% / −5% /
  96 candles, plus a dust sweep after each filled sell. Dev score
  1.076265497378, reproduced exactly by the dev server.
- **v3** (this entry): the v2 core, byte-for-byte the same exit and
  sizing logic, with a dual trend guard added to the entry gate.

## Why a guard: the v2 audit

After v2 was submitted, the entry was audited in depth on the exact
simulator (a line-for-line port of the kit's ledger engine):

- Integrity: the submitted bot, the research mirror and the dev server
  agree on the integer 1076265497378; the bot is deterministic.
- The edge is thinner than the dev window suggests: rolling 96-step
  sub-windows have median score 1.0000 against holding BTC, one dev
  quarter loses (0.9760), and the time-reversed dev window scores
  0.8223 — the dev path itself was kind.
- The fatal weakness is a persistent downtrend: on the dev window
  transformed with a −0.15%-per-step drift, v2 keeps buying dips into
  repeated −5% stops (16 trades) and scores **0.6135** against 1.0 for
  doing nothing. On a milder −0.05% drift it scores 0.9604.

## The guard research

The core parameters were locked (4 / 150 / 350 / 500 / 96) — this was
not a re-tune. Three guard families, 24 candidates, were searched on
eight testbeds (the dev window plus seven transforms: drifts of
+0.15% / +0.05% / −0.05% / −0.15% per step, time reversal, a
crash-then-recovery V, and a 48-step alternating chop):

- **Reactive breakers lose**: pausing after N consecutive stop-outs,
  or after an equity drawdown brake trips, only acts after the first
  losses land; the crash score improves merely to ≈0.85–0.89.
- **A long-only trend filter is full insurance at a high premium**: a
  192-candle floor alone never has a losing scenario (worst 1.0000)
  but surrenders the dev edge (1.0199) by barely trading.
- **The winner is the dual filter (C1)**: require the candidate's
  trailing 48-candle return above −300 bps (no buy before 48 candles
  of history exist) AND its trailing 192-candle return above −800 bps
  whenever that history exists.

## Measured results (this exact bot, through the ledger engine)

| Window | v2 | v3 (this bot) |
| --- | --- | --- |
| Practice (dev) | 1.076265 | **1.076265** (decisions identical, 10 trades) |
| Crash (−0.15%/step) | 0.613542 | **1.000000** (0 trades) |
| Time-reversed dev | 0.822273 | **0.964128** |
| Crash then recovery (V) | 0.816950 | **1.080871** |

Mirror estimates for the remaining scenarios: strong uptrend 1.057228
and mild uptrend 1.074028 (identical to v2), mild downtrend 0.9122
(v2: 0.9604 — the guard's known cost), chop 0.9253 (same as v2). The
worst scenario across the suite rises from 0.6135 to 0.9122.

Honest limits: all eight testbeds are transforms of a single practice
window, not eight independent markets. The guard's claim is
structural — *do not buy an asset whose long trend has already
collapsed* — not a promise about the final window, whose candles are
recorded after entries close. The core's parameters were deliberately
not re-fitted: on the dev window alone, for example, a +4.0%
take-profit scores higher (1.0972) than the chosen +3.5%, and that
temptation was rejected as overfitting.

## Mechanics (unchanged from v2)

- Prices are integers parsed from the protocol's price strings; all
  comparisons are integer basis points. No floats, no randomness, no
  state outside the candle stream.
- An order decided on an asset's candle is treated as filled only
  when that asset's next candle arrives exactly one step later;
  otherwise the state rolls back, mirroring the replay's settlement.
- A sell sized from the deciding candle's close can leave a dust
  residue (the engine sizes sells off the close, fills at the next
  open), so one extra full sell follows every filled sell; when
  nothing is left it is rejected harmlessly.
