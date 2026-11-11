# Aether fee investigation (Elysium, chain 99901)

Question: UI shows "Total fees generated $496K" but the treasury holds ~$726. Where are the fees?

Scripts (run from the parent folder; need `.env` with `ELYSIUM_RPC_URL`; transfers cached in `aether/cache/`):
- `python probe.py aether`: which functions each contract exposes (bytecode selectors), and reads its no-argument view functions
- `python trace.py aether [addr|name]`: all transfers in/out of an address (default treasury)
- `python -m aether.balances`: treasury holdings + `buybackReserve` per token
- `python -m aether.dashboard_data` → `data.json`: app's `/v1/stats` + `/v1/pools` (aether-indexer.onrender.com) vs Aether-only on-chain figures
- `python -m aether.build_csv` → `dashboard/*.csv`: files behind the dashboard https://claude.ai/artifact/8KX3kyP39DLfnF5qvy4rkL

## Findings (2026-11-10, block ~3.95M)
1. **$496K is chain-wide, not Aether revenue.** The stats card is captioned "Elysium-wide totals". 136,056 positions on the card vs **91** Aether position NFTs (16 V3 + 75 V4).
2. **Wiring matches the docs.** Both ShapeManagers' `treasury()` = `0xb3c8…2D9C`. Owner = EOA `0x39e2…72fD`, no pending owner. Deposits are not paused.
3. **Timeline.** Position contracts got their first transfers on Nov 5. The treasury was deployed Nov 7 21:25 UTC (block 2142306), and the first fee arrived 23 min later.
4. **HYPE fees received in total ≈ 4.5 HYPE (~$330):**
   - position fees: ~3.6 HYPE (WHYPE + native)
   - from `0x6131…37b5`, likely swap fees: ~0.94 HYPE
5. **The HYPE split works.** 16 distributions sent 2.218 WHYPE to Staking, and `buybackReserve(WHYPE)` = 2.218, an exact 50/50 split.
6. **No buybacks yet.** `totalBurned()` = 0, and the 2.218 WHYPE buyback reserve has not been spent.
7. **Non-HYPE fee tokens: conversion started Nov 10 21:37 UTC.** Until then KNTQ, BOXA, MONTRA, AETHER etc. sat unswapped. The treasury then sold KNTQ/MONTRA/BOXA/kHYPE into router `0x8f10…f996` (plus USDC to `0x8b3b…`) for ~4.43 WHYPE, all sent to Staking. AETHER is still held. `dashboard_data.py` labels this "Token conversions", kept separate from fees.
8. **Spam tokens.** Many inflows come from random EOAs with look-alike tokens (several "USDC"/"MONTRA"/"HYPEPE" contracts, TESTICLES 319k). A wallet viewer may count them in the $726.
9. **No sign of fee diversion.** Transfers from the managers to the owner come as token+HYPE pairs, which looks like the owner's own LP collects. Owner → own position is not yet verified per tx.
