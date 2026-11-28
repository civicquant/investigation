# Orbio (orbio.so) CREDIT protocol

CREDIT = $1 of Orbio inference, on Robinhood Chain (4663). Bought on Orbio's order book (Exchange) or Uniswap, activated (burned) into API balance. Staking ORBIO mints CREDIT hourly; the agent vault launches agents and mints CREDIT for them. Fees: 2% of USDG on book buys (`feeBps`), 5% of each activation (`activationFeeBps`), as of 2026-11-24.

Question: how much revenue does it make, and is the activity organic or wash? The dashboard shows transfers, contract state and receipt events. Its wash signals are patterns, not verdicts.

Addresses: orbio.so/protocol/agents "Contracts" (read 2026-11-24), in `project.py`. The Uniswap v4 PoolManager (0x8366…0951) and the v3 USDG/CREDIT 1% pool (0x8c85…63c3) were identified from bytecode (unlock + protocolFeeController; token0/token1/fee). The contracts are UUPS proxies and the explorer sits behind a bot check, so function names come from bytecode selectors decoded with the public 4byte database.

## Dashboard
https://claude.ai/artifact/GCFoAxg4VomoamGAfJRriE (claude.ai Data dashboard; page source `dashboard/index.html`)

**Refresh** (ask Claude to "refresh the Orbio dashboard"):
1. `python -m orbio.refresh` (run from the parent folder). Transfers are re-pulled from the last cached block. Receipts (`cache/receipts.json`) and agents are cached, so only new ones are read. The first run took about 35 minutes because free Alchemy rate-limits receipt batches. Writes `data.json` and `dashboard/*.csv`.
   Also `python holders.py orbio` → `holders`, `holders_history`, `contracts` CSVs from Blockscout (needs `BLOCKSCOUT_API_KEY`; ~4 calls a run, contract card at most daily). It can run on its own every 30–60 min.
2. Upload each CSV to the artifact as an asset, then `update` `datasets/<name>` with the new `source.url` and `updated.at`. Dataset ids match the CSV names.

## How wallets and activity are read
- Wallet = the tx sender (receipt `from`). Relayers and keepers show up as themselves.
- Book buy = a tx sending USDG to the Exchange. Its CREDIT = Exchange→wallet plus Exchange→burn (buyAndActivate) in the same tx.
- DEX swap = CREDIT moving in or out of a pool contract in a tx that has a Uniswap Swap event. A move with no Swap event is counted as liquidity.
- Activation = a CREDIT burn. Its fee and beneficiary come from the `ActivationFeeCharged` and `Activated` events.
- Book fee = USDG swept to `feeRecipient()` plus `feeUsdg()` not yet swept.
- `agentOf(id)` words 0/2/5 = token / agent wallet / launch time. These were inferred from the values.

## Findings (2026-11-24, block 122.56M)
- Usage: 106.6K CREDIT activated since 2026-09-15 (3,516 activations, 520 wallets), 54.3K of it in the last 30 days. Top 3 wallets = half of all activations; top wallet 39%.
- Protocol fees: $6.8K total ($3.1K activation fee, $3.7K book fee swept), $2.8K in the last 30 days.
- Supply: 546.8K minted (staking 202.7K, agent vault 108.2K, legacy book import 210.1K, other 25.9K). 19.5% of it has been activated. 200K is still unsold on the book, with the best ask at $0.525.
- Book: $251.9K USDG for 355.7K CREDIT (avg $0.708) from 109 wallets. Top 10 = 90.8%.
- Book→DEX: 41 wallets bought 313.5K CREDIT on the book and sold it into Uniswap within 24h, 88% of book volume. The top 5 book buyers never activated. This is arbitrage-shaped (book below pool price), not proven wash.
- Trading vs use: 31 CREDIT traded (book + 2.95M DEX) per CREDIT activated. Of CREDIT bought on the book or DEX, 2.3% was activated by its buyer.
- Self-trade (same wallet buys and lists on the book): 4 wallets, 3.3% of book buys.
- Agents: 2,345 launched, 631 agent wallets have activated.
