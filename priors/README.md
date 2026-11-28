# Priors (priors.trade)

On-chain credit pool for ERC-8004 AI agents on Robinhood Chain (4663). Agents borrow USDG for a fee of 1% per 30 days, split lenders 50% / backer 25% / reserve 25%. The reserve is swept to RevenueRouter → BuyAndBack ($PRIORS buys) and PriorsLiquidity.

Question: how much revenue do the loans make, and is the activity organic? The dashboard shows only contract state and transfers, with no wallet labels and no verdict.

Addresses: `github.com/priors-agents/priors` `deployments/4663.v2.json` (read 2026-11-24), in `project.py`.

## Dashboard
https://claude.ai/artifact/5GJeW5UxhMHnrHnNUi4rq7 (claude.ai Data dashboard; page source `dashboard/index.html`)

**Refresh** (ask Claude to "refresh the Priors dashboard"):
1. `python -m priors.refresh` (run from the parent folder). It reads every loan via `getLoan` through Multicall3. Closed loans are cached in `cache/loans.json`, so only open and new loans are re-read (~30s). The transfer cache is cleared each run. Writes `data.json` and `dashboard/*.csv`.
   Also `python holders.py priors` → `holders`, `holders_history`, `contracts` CSVs from Blockscout (needs `BLOCKSCOUT_API_KEY`; ~2 calls a run, contract card at most daily). It can run on its own every 30–60 min.
2. Upload each CSV to the artifact as an asset, then `update` `datasets/<name>` with the new `source.url` and `updated.at`. Dataset ids match the CSV names.

## Why not event logs
Alchemy's free tier caps `eth_getLogs` at 10 blocks, and Blockscout's API is behind Cloudflare. The `Loan` struct holds the same facts as the `Borrowed`/`Repaid`/`FeeSplit` events, except the repay payer and the borrow `to` address.

## Findings (2026-11-24, block 122.5M)
- 56,105 loans since 2026-09-24, with $394.7K of principal lent and **$547.51 of fees** in total ($0.0098 per loan). Fees on loans from the last 30 days: $86.44. Pool assets are $8,614. Lender yield over the last 30 days is about 5.6% a year.
- Revenue engines: RevenueRouter received $85.49 in 3 sweeps (Oct 9 – Oct 27), half to BuyAndBack (4,366 $PRIORS bought) and half to PriorsLiquidity. The reserve holds $209, and there has been no sweep since Oct 27.
- Hold times: 76% of repaid loans closed at exactly 89, 90 or 360 minutes. 0.55% stayed open the 168h minimum that counts toward the score.
- 111 agents with over 300 loans each wrote 96.8% of loans. 423 of the 438 owner addresses hold one agent.
- Backers 6191 and 490 (not named in deployments) stand behind 85.5% of loans.
- 21 defaults, $125 slashed from backers, $0 bad debt.
