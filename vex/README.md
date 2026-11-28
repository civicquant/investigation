# Vex Inference usage investigation (Robinhood Chain, 4663)

Question: at ~$645K FDV, how much revenue and money actually flow through Vex Inference on-chain, how many people use it, and is it many small payers or a few big ones?

Addresses: Deposits `0xf36a…81C5` (plain wallet/EOA), Treasury `0xe341…6E94` (EOA), VEX `0x8Ff9…796b` (minimal proxy, 1B supply).
Docs (projectvex.ai/docs/inference, read 2026-11-11): billing happens off-chain against an in-app balance; users deposit VEX to the Deposits address; the price includes a 15% share split into 6% burned, 3% cashback, 3% to the treasury, and ~3% for VEX→USDG conversion plus the compute provider's fee.

Scripts (run from the parent folder; `.env` needs `ROBINHOOD_RPC_URL` = Alchemy `robinhood-mainnet`):
- `python probe.py vex`, `python trace.py vex Deposits|Treasury|<addr>`
- `python -m vex.build_csv` → `dashboard/*.csv`: files behind the dashboard https://claude.ai/artifact/7ZMDTLNGzkNPZZKFcHNoHn (page: `dashboard/index.html`)
- `python holders.py vex` → `dashboard/{holders,holders_history,contracts}.csv` from Blockscout (needs `BLOCKSCOUT_API_KEY`; ~2 calls a run, contract card at most daily). Upload and update `datasets/<name>` as for the other CSVs. Safe to run every 30–60 min.
- `python -m vex.analysis` → `data.json`: per-depositor ledger (user = the wallet that signed the tx), outflow categories, burns, treasury sources, implied spend. Prices: DexScreener (VEX), CoinGecko (ETH, VIRTUAL). Only VEX/USDG/VIRTUAL/WETH/ETH are valued; airdropped spam tokens are ignored.

## Findings (2026-11-11, block ~111.94M, VEX $0.000646)
1. **Almost no deposits.** Since launch (first deposit 2026-10-21) the Deposits wallet has received 24 transfers from 12 signing wallets, about $1,072 in total. The last deposit was 2026-11-04, and there have been none in the 7 days since.
2. **~$1,069 of the $1,072 is team or recycled money:**
   - $915: 0.44 ETH from `0x32e7…eb33`. That wallet also burned 440K VEX, so it looks like a team or deployer wallet. Within 75 minutes the ETH had been swapped to 1,003 USDG and sent to the ops wallet `0x0329…9207`. This looks like seed funding for compute, not a customer payment.
   - $40: five fresh wallets deposited VEX that came from the Deposits wallet itself, routed through `0x9fe0…2d3e` (58K VEX out, 5×0.00005 ETH gas, then deposited back on Oct 22). It looks like a test run.
   - The rest: the treasury, its gas-funded wallet `0x3739…04cb` ($14.62), and the ops wallet ($99 round trip).
3. **Outside users: 2 wallets, about $2.73.** `0x33ef…d2fa` deposited 4,229 VEX on Oct 22. It is an active meme-coin trader, not obviously team. The other wallet sent 0.000001 ETH. So there is no "many small users" base on-chain, and concentration is moot.
4. **Settled spend is about $2.** The only conversions that match the docs' VEX→USDG step are two USDG transfers to the ops wallet ($0.61 and $1.23, Oct 22–23). Burns from Deposits total 21.3 VEX (~$0.01), which implies ~$0.23 of model cost at the 6% burn rate. The treasury has received $0 from Deposits.
5. **The treasury is not funded by inference.** It received ~$370 of real tokens in total. The largest sources are DEX swap contracts and router `0x6131…37b5` (the same address that appeared on Elysium). They sent 162 small ETH payments, ~$46 in total, which look like swap or launch fees. Much of the rest is airdropped meme tokens. Its main use was a buy-and-burn on 2026-08-30 (45.8K VEX to `0xdead`), before Inference launched.
6. **Burns across all time: 486K VEX (0.05% of supply)**, 440K of them by `0x32e7`. Nothing has been burned since 2026-10-22.
7. **The token market is thin.** VEX/VIRTUAL Uniswap pool `0x817f…18dA`: ~$130K liquidity, ~$3.3–3.7K volume in 24h. FDV $645K.

## Beyond Inference: the other fee streams (checked 2026-11-11)
The site and source (`src/lib/vex-treasury.ts`, `src/tools/lighter/fee-policy.ts` in github.com/Vex-Foundation/Vex) describe three revenue sources: Inference (above), a 0.25% integrator fee on Desktop swaps and bridges (KyberSwap, 19 EVM chains, `feeReceiver` = the treasury), and a Lighter integrator fee (perps 10 bps, cut to 2 bps on 2026-10-02; spot 25 bps) paid to collector `0x10Ce…3C03`, Lighter account 743799. The 85% buyback is "team policy, not code". The Solana treasury is "currently unused in code" and has 14 transactions, the last on 2026-09-23.

| Stream | What's on-chain |
| --- | --- |
| Lighter perps fees | Collector withdrew **$2,599 USDG** on Robinhood (Oct 1: $1,435; Oct 8: $1,164), via `0xe3d9…f1c3`, a hot wallet with nonce 117K, likely Lighter's withdrawal relayer. Both withdrawals went on to team wallets (`0x32e7`, `0xc82a`), not the treasury or a buyback. The balance is now $10.03, accrued since the 2 bps cut. That implies ~$2.6M of perps volume at 10 bps before the cut, and only ~$50K in the ~5 weeks since. |
| Swap fees, Robinhood treasury | Distinct fee-paying wallets per month: Jul 16, **Aug 45**, Sep 16, Oct 4, Nov 2. 66 wallets all time. About $12 in ETH/USDG/VIRTUAL, plus meme-token fees that were sold on Aug 30 for ~283 VIRTUAL (~$150) and used for the 45.8K VEX burn. |
| Swap fees, Base / Ethereum / BNB | 75 / 11 / 1 inflows, about $2.40 / $0.70 / ~0. The last Base inflow was 2026-10-09. No outflows. Alchemy has no data for Arbitrum, OP, Polygon or Linea on this key, so those are unchecked. |
| Hyperliquid builder fees | Treasury builder rewards: 0. |
| Desktop downloads (GitHub) | Repo: 62 stars, 8 forks, actively pushed (Nov 11). v0.4.3 installers: Windows 832, macOS 829, Linux AppImage 818. A near-even split across platforms is unusual for real users (Windows usually dominates), which hints at crawlers or mirrors. `latest.yml` was fetched 16K times by auto-updaters, so the app has some running installs, but the count can't be pinned down. |

**Verdict.** The project is active as software (frequent releases), but the money flowing through it is small and shrinking. The biggest real stream was ~$2.6K of Lighter perps fees, mostly before the Oct 2 fee cut, and it went to team wallets rather than the treasury. Swap fee payers peaked at 45 wallets in August and fell to 2–4 a month. Inference, the product that is supposed to drive burns, has 2 outside depositors. Lifetime fee revenue across everything found is about $2.8K, against a $645K FDV.

## Caveats
- Billing is off-chain. A user's balance can be spent on many requests with no new on-chain trace, so on-chain flows give a floor on usage, not a full count. Still, a balance can only be funded by a deposit, so deposits cap what users could have spent.
- The labels for "team", "ops wallet" and "funder" are inferred from fund flows, not confirmed by Vex.

## Token holders and activity (all 767K VEX transfers, Jul 3 – Nov 11; `cache/vex_all_transfers.json`)
- **4,280 holders.** 860 hold more than ~$10, and 341 hold more than ~$100.
- **The top 10 hold 66.5%:**
  - `0x1b0d…a6d0`: 25%, a 44-byte proxy contract (likely a Virtuals lock or vesting contract)
  - `0xe289…ee8a`: 14%, an EOA with 4,973 transactions
  - the pool: 10%
  - team wallet `0x32e7`: 4.2%
- **Activity is collapsing.** Monthly transfers / active addresses: Jul 440K / 17.4K, Aug 157K / 7.1K, Sep 135K / 6.3K, Oct 28.8K / 2.5K, Nov (to the 11th) 5.8K / 672.
