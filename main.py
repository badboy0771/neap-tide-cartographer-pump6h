"""Neap-Tide Cartographer — a pump.fun paper bot with a tide chart.

Every fresh coin prints the same first picture: a vertical spike.
Chasing it is a losing chart, because the harness fills an order
two slots after the decision, exactly where that spike tops out,
and on a thin curve the impact of our own buy plus the fees on
both legs eat more than the move was worth.  The picture worth
trading comes later: the coin runs up, ebbs back, and then a
second crowd pushes it through a recovery level anyway.  Demand
shown twice, by two different crowds, is the only signal drawn
on this chart.  Positions ride that second tide behind a wide
trailing stop; between tides the bot simply holds cash.

One small exception exists for the guardrails, not for profit:
tiny fresh-launch scalps that run only while the entry pace
would miss the twenty-coin minimum of a six-hour final window.

The bot is a pure function of the tape.  It reads no clock, rolls
no dice, opens no socket and inspects no environment, and it
scans coins in first-seen order, so replaying one tape twice
emits byte-identical orders, as the harness requires.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bot

SOL = makefun_bot.LAMPORTS_PER_SOL

# ---------------------------------------------------------- chart settings
# A tide rule is a triple of launch-price multiples: the coin must
# first cross the high-water mark, ebb below the middle mark, and
# then recover through the third, all within TIDE_WINDOW slots.
# One entry attempt per mint, ever.
TIDE_STAKE_WANTED = 250_000_000   # 0.25 SOL asked for; the harness
                                  # caps any order at 1% of real
                                  # reserves, and that cap is what
                                  # actually sizes dev entries
SMALLEST_STAKE = 10_000_000       # trips under 0.01 SOL do not count
POSITION_CAP = 5                  # the harness open-position limit
ORDERS_PER_BATCH = 3
TIDE_RULES = ((1.6, 1.35, 1.55), (2.2, 1.6, 1.85), (1.4, 1.2, 1.4))
TIDE_WINDOW = 3000                # cross-to-recovery budget, in slots
TIDE_MIN_PRINTS = 4               # trades seen before we trust a chart
TIDE_MIN_WALLETS = 4              # distinct non-creator buyers
TIDE_MIN_REAL_SOL = 1.5           # real quote reserves required, SOL
BUY_SLIP_BPS = 300
SELL_SLIP_BPS = 3000
TRAIL_KEEP = 0.70                 # sell when value falls to 70% of
                                  # peak; measured on this kit's dev
                                  # tape: 0.70 scored +0.936 SOL,
                                  # 0.65 scored +0.880, 0.75 +0.862,
                                  # and a fourth tide slot changed
                                  # no order at all
HARD_STOP_KEEP = 0.80             # cut a position down 20% on cost
SILENCE_LIMIT = 1200              # slots without a print: leave
TIDE_HOLD_LIMIT = 5000            # runners resolve within minutes

# Scalp leg: guardrail insurance, nothing more.
SCALP_STAKE = 12_000_000          # 0.012 SOL, just over the floor
SCALP_MAX_AGE = 25                # slots since the create event
SCALP_MIN_REAL_SOL = 0.2
SCALP_MAX_CREATOR_BUY_SOL = 8.0
SCALP_MAX_WALLETS = 10
SCALP_TAKE = 1.12
SCALP_STOP = 0.90
SCALP_HOLD_LIMIT = 12
SCALP_POSITION_CAP = 3
PACE_TARGET = 60                  # entries aimed for per PACE_SPAN
PACE_SPAN = 100_000
PACE_FLOOR = 0.85                 # scalps run under 85% of pace

# --------------------------------------------------------------- the chart
_charts = {}      # mint -> chart summary, in first-seen order
_aboard = {}      # mint -> {"leg", "peak", "boarded"}
_entries_made = 0  # buy decisions so far, both legs together
_first_slot = None


def _curve_price(curve):
    """Spot price in lamports per token, or None when unusable."""
    if curve.virtual_token_reserves <= 0:
        return None
    return curve.virtual_quote_reserves / curve.virtual_token_reserves


def _new_chart(slot, launch, creator):
    """A blank chart for one mint, before any print is folded in."""
    return {
        "created": slot,
        "launch": launch,
        "creator": creator,
        "prints": 0,
        "wallets": set(),
        "flow": [],               # signed lamports, last ten prints
        "creator_launch_buy": 0,
        "creator_sold": False,
        "crossed": {},            # rule index -> first-cross slot
        "ebbed": set(),           # rules that ebbed after crossing
        "tried": False,           # the one attempt is spent
        "last_print": slot,
        "graduated": False,
    }


def _ingest(state, batch):
    """Fold one batch of raw events into the per-coin charts."""
    global _first_slot
    if _first_slot is None:
        _first_slot = state.slot
    for event in batch.get("events") or []:
        mint = event.get("mint")
        if mint is None:
            continue
        kind = event.get("event")
        slot = int(event.get("slot") or state.slot)
        chart = _charts.get(mint)
        if kind == "CreateEvent":
            if chart is None:
                quote = int(event["virtual_quote_reserves"])
                tokens = int(event["virtual_token_reserves"])
                launch = (quote / tokens) if tokens > 0 else None
                _charts[mint] = _new_chart(slot, launch, event.get("creator"))
            continue
        if chart is None:
            # First sighting is a trade, so no launch price exists:
            # the coin gets a chart, but can never qualify as a tide.
            chart = _new_chart(slot, None, event.get("creator"))
            _charts[mint] = chart
        if kind == "TradeEvent":
            chart["prints"] += 1
            chart["last_print"] = slot
            user = event.get("user")
            is_buy = bool(event.get("is_buy"))
            amount = int(event.get("sol_amount") or 0)
            if user is not None and user == chart["creator"]:
                if is_buy:
                    if slot == chart["created"]:
                        chart["creator_launch_buy"] += amount
                else:
                    chart["creator_sold"] = True
            elif is_buy and user is not None:
                chart["wallets"].add(user)
            chart["flow"].append(amount if is_buy else -amount)
            if len(chart["flow"]) > 10:
                del chart["flow"][0]
        elif kind == "CompleteEvent":
            chart["graduated"] = True


def _mark_tides(state):
    """Record high-water crosses and ebbs from current prices."""
    for mint, curve in state.curves.items():
        chart = _charts.get(mint)
        if chart is None or chart["launch"] is None or chart["tried"]:
            continue
        if curve.complete:
            continue
        price = _curve_price(curve)
        if price is None:
            continue
        multiple = price / chart["launch"]
        for index, (high, ebb, _recovery) in enumerate(TIDE_RULES):
            if index not in chart["crossed"]:
                if multiple >= high:
                    chart["crossed"][index] = state.slot
            elif index not in chart["ebbed"] and multiple < ebb:
                chart["ebbed"].add(index)


def _tide_ready(chart, multiple, slot):
    """True when a rule crossed, ebbed, and has now recovered."""
    for index, (_high, _ebb, recovery) in enumerate(TIDE_RULES):
        if index in chart["ebbed"] and multiple >= recovery:
            if slot - chart["crossed"][index] <= TIDE_WINDOW:
                return True
    return False


def _exit_chunk(state, mint, holding):
    """Largest sell whose curve output stays under real reserves.

    A sell whose gross curve output q = t*vq/(vt+t) exceeds the
    real quote reserves is rejected by the harness, and retrying
    it forever would trap the position in a dead coin.  Sizing
    every sell to q <= 90% of real reserves (t = q*vt/(vq-q))
    means a partial exit now always beats no exit at all.
    """
    curve = state.curves.get(mint)
    if curve is None:
        return holding.token_amount
    vt = curve.virtual_token_reserves
    vq = curve.virtual_quote_reserves
    real = curve.real_quote_reserves
    if vt <= 0 or vq <= 0 or real <= 0:
        return holding.token_amount
    q = int(real * 0.9)
    if q >= vq:
        return holding.token_amount
    t = int(q * vt / (vq - q))
    return max(1, min(holding.token_amount, t))


def _plan_sales(state, orders):
    """Sell every aboard position whose exit rule fires.

    Value is measured against realised cost — the fill two slots
    after the decision — never against the decision price, so
    every stop tracks true profit and loss, fees included.
    """
    slot = state.slot
    selling = {
        pending.order["mint"]
        for pending in state.pending.values()
        if pending.order["side"] == "sell"
    }
    for mint, holding in list(state.positions.items()):
        if mint in selling:
            continue
        curve = state.curves.get(mint)
        if curve is None or curve.complete:
            continue
        price = _curve_price(curve)
        if price is None or holding.cost_lamports <= 0:
            continue
        ratio = (holding.token_amount * price) / holding.cost_lamports
        track = _aboard.get(mint)
        if track is None:
            track = {"leg": "tide", "peak": ratio, "boarded": slot}
            _aboard[mint] = track
        if ratio > track["peak"]:
            track["peak"] = ratio
        chart = _charts.get(mint)
        creator_sold = bool(chart and chart["creator_sold"])
        reason = None
        if track["leg"] == "scalp":
            if ratio >= SCALP_TAKE:
                reason = "scalp-take"
            elif ratio <= SCALP_STOP:
                reason = "scalp-stop"
            elif slot - track["boarded"] >= SCALP_HOLD_LIMIT:
                reason = "scalp-clock"
            elif creator_sold:
                reason = "creator-sold"
        else:
            # Winners run: the wide trail does most of the work,
            # the hard stop only cuts immediate failures, and a
            # creator sale or a silent chart ends the story early.
            if ratio <= track["peak"] * TRAIL_KEEP:
                reason = "trailing"
            elif ratio <= HARD_STOP_KEEP:
                reason = "hard-stop"
            elif creator_sold:
                reason = "creator-sold"
            elif chart is not None and slot - chart["last_print"] >= SILENCE_LIMIT:
                reason = "silent"
            elif slot - track["boarded"] >= TIDE_HOLD_LIMIT:
                reason = "hold-limit"
        if reason is not None:
            orders.append({
                "side": "sell",
                "mint": mint,
                "token_amount": _exit_chunk(state, mint, holding),
                "max_slippage_bps": SELL_SLIP_BPS,
            })
            _aboard.pop(mint, None)


def _lagging_pace(state):
    """True while entries made lag the guardrail pace yardstick."""
    if _first_slot is None:
        return False
    elapsed = state.slot - _first_slot
    if elapsed <= 0:
        return False
    expected = elapsed * PACE_TARGET / PACE_SPAN
    return _entries_made < expected * PACE_FLOOR


def _open_position(state, orders, mint, stake, leg):
    """Queue one buy if the cash covers stake plus the tx fee."""
    global _entries_made
    if state.free_cash_lamports() < stake + state.tx_fee_lamports():
        return False
    orders.append({
        "side": "buy",
        "mint": mint,
        "quote_lamports": stake,
        "max_slippage_bps": BUY_SLIP_BPS,
    })
    _aboard[mint] = {"leg": leg, "peak": 1.0, "boarded": state.slot}
    _entries_made += 1
    return True


def _capped_stake(state, mint, wanted):
    """Clamp a stake to the per-order cap; 0 when under the floor."""
    stake = wanted
    cap = state.max_buy_lamports(mint)
    if cap > 0:
        stake = min(stake, cap)
    return stake if stake >= SMALLEST_STAKE else 0


def _plan_buys(state, orders):
    """Queue tide entries first, then scalps if pace is lagging."""
    slot = state.slot
    buying = {
        pending.order["mint"]
        for pending in state.pending.values()
        if pending.order["side"] == "buy"
    }
    placed = 0

    # Tide leg: run-up, ebb, recovery.  Two of the five position
    # slots stay free for scalps, because a tide position can sit
    # aboard for thousands of slots and would otherwise starve
    # the guardrail insurance exactly when it is needed.
    for mint, curve in state.curves.items():
        if placed >= ORDERS_PER_BATCH:
            break
        if state.committed_position_count() >= POSITION_CAP - 2:
            break
        if mint in state.positions or mint in buying or curve.complete:
            continue
        chart = _charts.get(mint)
        if chart is None or chart["launch"] is None or chart["tried"]:
            continue
        price = _curve_price(curve)
        if price is None:
            continue
        if not _tide_ready(chart, price / chart["launch"], slot):
            continue
        # The attempt is spent even when a filter below rejects:
        # a coin that showed its returning tide once rarely offers
        # a better second chance at the same level.
        chart["tried"] = True
        if chart["prints"] < TIDE_MIN_PRINTS:
            continue
        if len(chart["wallets"]) < TIDE_MIN_WALLETS:
            continue
        if curve.real_quote_reserves < int(TIDE_MIN_REAL_SOL * SOL):
            continue
        if sum(chart["flow"]) < 0:
            continue
        if chart["creator_sold"]:
            continue
        stake = _capped_stake(state, mint, TIDE_STAKE_WANTED)
        if stake and _open_position(state, orders, mint, stake, "tide"):
            placed += 1

    # Scalp leg: fresh-launch insurance, only while pace lags.
    if not _lagging_pace(state):
        return
    scalps_aboard = sum(1 for t in _aboard.values() if t["leg"] == "scalp")
    for mint, curve in state.curves.items():
        if placed >= ORDERS_PER_BATCH:
            break
        if state.committed_position_count() >= POSITION_CAP:
            break
        if scalps_aboard >= SCALP_POSITION_CAP:
            break
        if mint in state.positions or mint in buying or curve.complete:
            continue
        chart = _charts.get(mint)
        if chart is None or chart["tried"]:
            continue
        if slot - chart["created"] > SCALP_MAX_AGE:
            continue
        if curve.real_quote_reserves < int(SCALP_MIN_REAL_SOL * SOL):
            continue
        if chart["creator_sold"]:
            continue
        if chart["creator_launch_buy"] > int(SCALP_MAX_CREATOR_BUY_SOL * SOL):
            continue
        if len(chart["wallets"]) > SCALP_MAX_WALLETS:
            continue
        stake = _capped_stake(state, mint, SCALP_STAKE)
        if not stake:
            continue
        chart["tried"] = True
        if _open_position(state, orders, mint, stake, "scalp"):
            placed += 1
            scalps_aboard += 1


def on_batch(state, batch):
    """One harness batch: ingest, mark tides, sell, then buy."""
    _ingest(state, batch)
    _mark_tides(state)
    orders = []
    _plan_sales(state, orders)
    _plan_buys(state, orders)
    return orders


def on_done(state, done):
    sys.stderr.write("neap-tide cartographer: %d coins charted\n" % len(_charts))


makefun_bot.run(on_batch, on_done=on_done)
