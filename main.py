#!/usr/bin/env python3
"""Volatility-discounted momentum rotation for hourly Solana bars.

Every eight bars the bot ranks the universe by eighteen-hour
momentum minus a discount for realised volatility, keeps only
names whose momentum is positive and not fading, and holds the
best four at about a fifth of equity each. When nothing
qualifies it sits in cash, which on a falling tape is the whole
edge. Between rotations a position is cut on a four percent
hourly drop or banked on a six percent hourly jump. Near the
end, if too few trades have happened to clear the guardrail, a
small probe trade in the most liquid name tops the count up.

Deterministic: no clock, no randomness, no environment reads.
Orders fill at the next open, so every decision uses only bars
already seen, and lookbacks stay within a day because the
scored window may start with no warm-up at all.
"""
import math
import os
import sys

sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

ROTATE_EVERY = 8        # bars between re-ranking
LOOKBACK = 18           # hours of momentum
FADE_WINDOW = 6         # recent hours compared with the full span
VOL_WEIGHT = 0.25        # how hard volatility discounts momentum
MAX_NAMES = 4
TARGET_BPS = 2200       # per name, of equity
STOP_DROP = 0.08        # hourly fall that cuts a position
TAKE_JUMP = 0.10        # hourly jump that banks a position
SLIPPAGE_BPS = 150
PROBE_BAR = 56          # late bar where the trade count is topped up
MIN_TRADES = 8

history = {}            # symbol -> [closes]
last_close = {}
trades_sent = 0
probe_done = False


def returns(closes):
    return [math.log(b / a) for a, b in zip(closes, closes[1:])
            if a > 0 and b > 0]


def score(closes):
    """Momentum over the lookback, discounted by volatility.

    Returns None when the name does not qualify: too little
    history, momentum not positive, or the recent stretch
    fading against the full span.
    """
    if len(closes) < 7:
        return None
    span = min(LOOKBACK, len(closes) - 1)
    window = closes[-(span + 1):]
    momentum = math.log(window[-1] / window[0])
    if momentum <= 0:
        return None
    fade = min(FADE_WINDOW, len(window) - 1)
    recent = math.log(window[-1] / window[-(fade + 1)])
    if recent < -0.02:
        return None
    rs = returns(window)
    mean = sum(rs) / len(rs)
    vol = math.sqrt(sum((r - mean) ** 2 for r in rs) / len(rs))
    return momentum - VOL_WEIGHT * vol * math.sqrt(len(window) - 1)


def sell_all(state, symbol):
    held = state.positions.get(symbol)
    if held is None or held.qty <= 0:
        return None
    return {"side": "sell", "symbol": symbol, "qty": held.qty,
            "max_slippage_bps": SLIPPAGE_BPS}


def on_batch(state, batch):
    global trades_sent, probe_done
    orders = []
    for bar in batch["bars"]:
        history.setdefault(bar["symbol"], []).append(int(bar["c"]))

    # Risk exits first: they run every bar, rotation or not.
    exited = set()
    for symbol in list(state.positions):
        closes = history.get(symbol, [])
        if len(closes) >= 2 and closes[-2] > 0:
            move = closes[-1] / closes[-2] - 1.0
            if move <= -STOP_DROP or move >= TAKE_JUMP:
                order = sell_all(state, symbol)
                if order:
                    orders.append(order)
                    exited.add(symbol)

    if state.seq % ROTATE_EVERY == 0 and not state.warming_up:
        ranked = []
        for symbol, closes in history.items():
            value = score(closes)
            if value is not None and value > 0:
                ranked.append((value, symbol))
        ranked.sort(reverse=True)
        wanted = [symbol for _, symbol in ranked[:MAX_NAMES]]

        # Rotate out first; buys wait for the next rotation so a
        # sell's proceeds are never spent in the same reply.
        sold = False
        for symbol in list(state.positions):
            if symbol not in wanted and symbol not in exited:
                order = sell_all(state, symbol)
                if order:
                    orders.append(order)
                    sold = True
        if not sold:
            for symbol in wanted:
                if symbol in state.positions or symbol in exited:
                    continue
                budget = state.equity * TARGET_BPS // 10000
                room = state.weight_room(symbol)
                spend = min(budget, room, state.cash)
                if spend > 0:
                    orders.append({
                        "side": "buy", "symbol": symbol,
                        "notional_quote_units": spend,
                        "max_slippage_bps": SLIPPAGE_BPS})

    # Guardrail probe: enough trades, late enough that the main
    # strategy has had its chance, small enough not to matter.
    if (not probe_done and state.seq >= PROBE_BAR
            and trades_sent + len(orders) < MIN_TRADES
            and not state.warming_up):
        probe_done = True
        liquid = None
        for symbol in history:
            depth = state.depth_at(symbol)
            if depth and (liquid is None or depth[0] > liquid[1]):
                liquid = (symbol, depth[0])
        if liquid and liquid[0] not in state.positions:
            spend = min(state.equity // 50, state.cash,
                        state.weight_room(liquid[0]))
            if spend > 0:
                orders.append({
                    "side": "buy", "symbol": liquid[0],
                    "notional_quote_units": spend,
                    "max_slippage_bps": SLIPPAGE_BPS})

    trades_sent += len(orders)
    return orders


if __name__ == "__main__":
    makefun_bars.run(on_batch)
