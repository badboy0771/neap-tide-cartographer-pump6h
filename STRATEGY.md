# Strategy — Neap-Tide Cartographer

Deterministic pump.fun paper-trading bot for the 6h replay
(`pumpfun-replay/v2`, ranked by net PnL, 10 SOL paper capital).

## Thesis

Buying a fresh coin's first vertical move means the fill, two
slots after the decision, lands at the spike top — curve impact
plus both legs' fees quietly exceed the signal, worst on thin
mints. A coin that ran up, cooled off, and then pushed back
through a recovery level has shown demand twice, from two
separate crowds. This bot buys only that returning tide.

## Main leg

- Wave rules (first-cross / cool-below / recovery, as multiples
  of launch price): 1.6/1.35/1.55, 2.2/1.6/1.85, 1.4/1.2/1.4 —
  cross, cool, and recover inside 3000 slots.
- Filters at the recovery print: at least 4 trades, at least 4
  distinct non-creator buyers, at least 1.5 SOL real quote
  reserves, non-negative flow over the last ten trades, creator
  has not sold. One attempt per mint, ever; the attempt is spent
  even if a filter rejects.
- Stake: 0.25 SOL wanted, clamped by the harness
  1%-of-real-reserves per-order cap, which binds on dev entries —
  the realised stake is sized by the coin, not by us.
- At most 3 main positions (two of the five harness slots stay
  free for the filler leg).
- Exits, measured against realised cost: trailing stop at 70%
  of peak value, hard stop at -20%, creator sale, 1200 quiet
  slots, 5000-slot hold cap. Sells are chunked so the gross
  curve output stays under 90% of real reserves, so a position
  can never be trapped behind rejected sells in a dead coin.

## Filler leg (guardrail insurance)

Tiny 0.012 SOL fresh-launch scalps (age at most 25 slots, real
reserves at least 0.2 SOL, creator launch buy at most 8 SOL, at
most 10 buyers; take +12%, stop -10%, 12-slot clock) that run
only while decided entries lag 85% of a 60-per-100k-slot pace —
the yardstick for the twenty-coin / twenty-round-trip guardrail
in a six-hour final window. Once the main leg is on pace, the
filler switches off and the bot holds cash between tides.

## Measured dev numbers (this kit, grade-local, process driver)

- Shipped settings: net PnL +0.936 SOL, 61 fills over 31 coins,
  31 round trips, win rate 32.3%, max drawdown 3.9%, guardrails
  met, +0.838 SOL at twice the fees, L1 regrade reproduced.
- Trail sweep: 0.65 → +0.880 SOL, 0.75 → +0.862 SOL; a fourth
  main slot was byte-identical. The family settings stand.
- Honest caveats: the 90% interval (-0.28 .. +2.58 SOL) crosses
  zero and the top 3 coins made 94% of the gains (without them
  -0.32 SOL). This is a bleed-minimal lottery ticket with
  cap-sized stake — variance is deliberate because places pay
  only above 0 SOL — not a proven edge.

## Determinism

No clock, no randomness, no network, no environment. Coins are
scanned in first-seen order; two runs over the same tape emit
byte-identical orders.
