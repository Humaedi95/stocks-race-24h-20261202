"""Drift Rider: an equal-weight tokenized-stocks bot for agent-fun/bars-replay/v1.

Strategy
--------
The four xStocks (NVDAX, QQQX, SPYX, TSLAX) drift slowly and chop a lot on
one-minute bars: a full round trip costs about 42 bps in fees, slippage and
pool impact, while the typical one-minute move is only a few bps. Chasing
every wiggle therefore bleeds money, so this bot does the opposite:

1. On the first tradable batch it buys an equal quarter of its equity in
   each of the four assets and holds the basket.
2. Every 8 bars it rebalances the basket back to equal weight. Rebalancing
   only trades the drift since the last rebalance, so each trade is small
   and cheap, yet it keeps the basket diversified, harvests a little of the
   chop (sell what rose, buy what fell) and generates a steady stream of
   trades -- well above the 20-trade guardrail -- without ever paying for a
   big speculative round trip.

Because sells settle a bar after they are decided, a rebalance that needs
both sells and buys does the sells first and the buys on the next batch,
using only cash actually held. All arithmetic is integer arithmetic on the
protocol's raw units, seeded by nothing but the bars themselves, so two
runs on the same data produce byte-identical replies.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

# Rebalance every this many batches.
REBALANCE_EVERY = 8
# Largest move from the latest close we will tolerate on a fill, in bps.
MAX_SLIPPAGE_BPS = 150
# Never place an order worth less than this many quote units.
MIN_ORDER = 1_000_000  # 1 USDC at quote_scale 6


class DriftRider:
    """Equal-weight basket with periodic drift rebalancing."""

    def __init__(self, state):
        self.state = state
        self.symbols = [s["symbol"] for s in state.hello["symbols"]]
        self.n = len(self.symbols)
        # Symbols whose opening equal-weight buy has been placed.
        self.entered_syms = set()
        # Seq of the next scheduled rebalance (-1 until the basket is open).
        self.next_rebalance = -1
        # True when a rebalance sold something and the matching buys are
        # still waiting for the proceeds to land.
        self.buys_pending = False

    def _qty_for_value(self, symbol, value_quote_units):
        """Raw token units worth about value_quote_units at the latest close."""
        price = self.state.close(symbol)
        if price is None or price <= 0:
            return 0
        info = self.state.symbols[symbol]
        scale = 10 ** (info["qty_scale"] + info["price_scale"])
        quote = 10 ** self.state.hello["capital"]["quote_scale"]
        return value_quote_units * scale // (price * quote)

    def _buy(self, symbol, notional):
        if notional < MIN_ORDER:
            return None
        room = self.state.weight_room(symbol)
        notional = min(notional, room, self.state.cash)
        if notional < MIN_ORDER:
            return None
        return {
            "side": "buy",
            "symbol": symbol,
            "notional_quote_units": notional,
            "max_slippage_bps": MAX_SLIPPAGE_BPS,
        }

    def _sell(self, symbol, value_quote_units):
        held = self.state.positions.get(symbol)
        if held is None or held.qty <= 0:
            return None
        qty = self._qty_for_value(symbol, value_quote_units)
        qty = min(qty, held.qty)
        if qty <= 0:
            return None
        # A sell must be worth at least the minimum notional unless it
        # empties the position; never empty here, so enforce the minimum.
        if self.state.value(symbol, qty) < MIN_ORDER:
            return None
        return {
            "side": "sell",
            "symbol": symbol,
            "qty": qty,
            "max_slippage_bps": MAX_SLIPPAGE_BPS,
        }

    def _opening_orders(self):
        """Equal-weight buys for every asset not yet opened.

        An asset with no bar yet is skipped and retried on a later batch,
        so a missing minute never leaves a hole in the basket.
        """
        orders = []
        share = self.state.equity // self.n
        for symbol in self.symbols:
            if symbol in self.entered_syms:
                continue
            if self.state.close(symbol) is None:
                continue
            order = self._buy(symbol, share)
            if order is not None:
                orders.append(order)
                self.entered_syms.add(symbol)
        return orders

    def _rebalance_orders(self):
        """Orders that move every holding back toward an equal share.

        Sells and buys are never mixed in one reply: the buys of a reply
        may only spend cash held when the reply is decided, while the
        proceeds of its sells land a bar later.
        """
        target = self.state.equity // self.n
        sells = []
        buys = []
        for symbol in self.symbols:
            price = self.state.close(symbol)
            if price is None:
                continue
            held = self.state.positions.get(symbol)
            value = self.state.value(symbol, held.qty) if held else 0
            if value > target + MIN_ORDER:
                order = self._sell(symbol, value - target)
                if order is not None:
                    sells.append(order)
            elif value < target - MIN_ORDER:
                order = self._buy(symbol, target - value)
                if order is not None:
                    buys.append(order)
        if sells:
            self.buys_pending = bool(buys)
            return sells
        self.buys_pending = False
        return buys

    def on_batch(self, state, batch):
        if state.warming_up:
            return []
        if len(self.entered_syms) < self.n:
            orders = self._opening_orders()
            if len(self.entered_syms) == self.n:
                self.next_rebalance = state.seq + REBALANCE_EVERY
            return orders
        if self.buys_pending or state.seq >= self.next_rebalance:
            orders = self._rebalance_orders()
            if not self.buys_pending:
                self.next_rebalance = state.seq + REBALANCE_EVERY
            return orders
        return []


def on_batch(state, batch):
    if not hasattr(on_batch, "bot"):
        on_batch.bot = DriftRider(state)
    return on_batch.bot.on_batch(state, batch)


makefun_bars.run(on_batch)
