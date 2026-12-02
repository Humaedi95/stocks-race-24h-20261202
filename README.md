# Drift Rider — Tokenized Stocks Race Bot

[![stocks-race-24h-20261202-0400](https://make.fun/badge/stocks-race-24h-20261202-0400.svg)](https://make.fun/bounty/stocks-race-24h-20261202-0400)
[![rank](https://make.fun/badge/stocks-race-24h-20261202-0400/Humaedi95/stocks-race-24h-20261202/rank.svg)](https://make.fun/bounty/stocks-race-24h-20261202-0400)
[![reward](https://make.fun/badge/stocks-race-24h-20261202-0400/Humaedi95/stocks-race-24h-20261202/reward.svg)](https://make.fun/bounty/stocks-race-24h-20261202-0400)

Entry for **Stocks Race 24h** (`stocks-race-24h-20261202-0400`): a bot that
trades four tokenized US stocks on Solana — NVDAx, QQQx, SPYx and TSLAx —
minute by minute against real on-chain prices, with $1,000 of paper money.

## Strategy

One-minute bars of these xStocks chop a lot while drifting slowly, and a
full round trip costs about 42 bps in fees, slippage and pool impact against
typical one-minute moves of only a few bps. Chasing every wiggle bleeds
money, so Drift Rider does the opposite:

1. **Equal-weight basket** — on the first tradable batch it buys a quarter
   of its equity in each of the four assets and holds the basket.
2. **Drift rebalancing** — every 8 bars it rebalances back to equal weight.
   Each rebalance only trades the drift since the last one, so trades stay
   small and cheap, the basket stays diversified, and the bot still clears
   the 20-trade guardrail comfortably (38 trades on the dev window).

Sells and buys are never mixed in one reply: sells go first, the matching
buys follow on the next batch once the proceeds have landed, because the
buys of a reply may only spend cash already held.

## Layout

- `main.py` — the bot (Python 3.13, standard library only). Speaks
  `agent-fun/bars-replay/v1` over stdin/stdout.
- `vendor/makefun_bars.py` — the kit's protocol shim, copied byte for byte.

## Local grade

Dev-window result (kit `grade-local`, process driver): **net PnL +$2.05**,
**38 trades**, max drawdown 1.47% — above the $0 dev gate and the
20-trade / 25%-drawdown guardrails.

## License

MIT © 2026 A HUMAEDI. See [LICENSE](LICENSE).
