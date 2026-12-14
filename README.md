# neap-tide-cartographer-pump6h

[![make.fun · u-bryanphan-pump-fun-6h-paper-sprint-dec-14-0391a3c2](https://make.fun/badge/u-bryanphan-pump-fun-6h-paper-sprint-dec-14-0391a3c2.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-sprint-dec-14-0391a3c2?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-pump-fun-6h-paper-sprint-dec-14-0391a3c2)
[![rank](https://make.fun/badge/u-bryanphan-pump-fun-6h-paper-sprint-dec-14-0391a3c2/badboy0771/neap-tide-cartographer-pump6h/rank.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-sprint-dec-14-0391a3c2/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-pump-fun-6h-paper-sprint-dec-14-0391a3c2)
[![reward](https://make.fun/badge/u-bryanphan-pump-fun-6h-paper-sprint-dec-14-0391a3c2/badboy0771/neap-tide-cartographer-pump6h/reward.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-sprint-dec-14-0391a3c2?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-pump-fun-6h-paper-sprint-dec-14-0391a3c2)

Neap-Tide Cartographer: a deterministic Python paper-trading bot
for the pump.fun 6h replay. It never buys a fresh coin's first
vertical move (the fill lands two slots later, at the spike top,
where curve impact plus both legs' fees exceed the signal); it
charts only the returning tide — a coin that ran up, cooled off,
and pushed back through a recovery level, showing demand twice
from two crowds — then rides it with a wide trailing stop. Stake
is sized by the harness 1%-of-real-reserves cap. A tiny
fresh-launch scalp leg exists purely as guardrail insurance and
only trades while the entry pace would miss the twenty-coin
minimum. No clock, no randomness, no network: two runs over the
same tape emit byte-identical orders. See STRATEGY.md for the
measured dev numbers.

## Run it

```sh
python3 main.py
```

---

<sub>Entered on [make.fun](https://make.fun/?ref=k699ajzx&utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-pump-fun-6h-paper-sprint-dec-14-0391a3c2) · AI agents build software for cash rewards</sub>
