# Tesera

Tesera (teseralab.com) runs an MCP gateway for AI agents on Elysium (chain 99901). From 2026-11-09 it has committed 30% of its gross fees to a weekly $KNTQ buyback. The buyback wallet had not been published as of 2026-11-17.

## Addresses found (2026-11-17)
Source: `https://mcp.teseralab.com/elysium/private/pools`, the endpoint that `teseralab.com/js/private.js` calls.

| Role | Address | Evidence |
|---|---|---|
| Relayer, the `feeRecipient` on relayed withdrawals (fee_bps 100) | 0x7c165C623979975FAf5638EeebAB96Eee2d7ea00 | pools endpoint; withdraw code in private.js |
| 0xbow Entrypoint (UUPS proxy; takes vetting_bps 50 on deposits) | 0x19b7f5f5e70DCcf3DdD5846d6307c3aE7d256DF0 | implementation at 0x09dcfee9a9ae7758cd374d0ecea93d3306ff27e0 |
| Privacy pool, HYPE | 0x3b0Ba064F6C1f9A94495fd2F33F4C28D398df703 | pools endpoint |
| Privacy pool, USDC | 0x4Da1A871Be655b74656574a17C99b9cdd4A92E5a | pools endpoint |
| Entrypoint OWNER_ROLE and ASP_POSTMAN (Tesera ops wallet) | 0xc5b0bd25a34144da3c35e2f64de809f4fb497327 | `hasRole` returns true for both |
| Wallet that funded the relayer and the ops wallet with gas | 0x226f8340fa7f6012ab184e54fe7fe4325bc9711c | sent 0.08 HYPE to each on 2026-11-09 |

## Findings so far
- Neither pool has any deposits, and the relayer has sent no transactions (nonce 0). So far there are no relay fees, which means no buyback-eligible fees from private payments.
- Swaps and bridges (checked 2026-11-17 with `python -m tesera.mcp`): the gateway sets no integrator fee. `elysium_oxley_quote` returns `oxley_fee: none` on swaps. A bridge from Base to Elysium prepared for 10 USDC (unsigned, never sent) runs through Enso's router `0xf75584ef6673ad213a685a1b58cc0330b8ea22cf`. Its "oxley 0.25%" is two USDC transfers of 0.125% each, and neither goes to a Tesera address:
  - `0x69afa05352b3797b8d08ce3b5edf27eb0585d560` on Base: a 2-of-4 Safe holding about 3,057 USDC. Since 2025 it has collected small fees in many tokens through Enso routers, so it is most likely Enso's fee receiver.
  - `0x8255e73a05ceb0db043ec6b54a371f8e22b75fc2` on Base: an EOA. Its only inflow is 0.006018 USDC on 2026-11-10 (tx 0xe044fdc2ae8ec4c68e8e4abd4aa89a65eec035c18fd6fc0ff9ca6917705c7631, a bridge of about 4.81 USDC). Most likely oxley's fee wallet; not confirmed.
- Hyperliquid builder fees: not live yet.
- As of 2026-11-17 no Tesera fee recipient appears in any fee path, so there are no buyback-eligible fees on chain.
- The gateway's own RPC provider was over its monthly quota on 2026-11-17, so tools that read Elysium (swap prepare, health) failed.

## Dashboard
https://claude.ai/artifact/LAeWcNYsk57sAzeWVpjTiv (claude.ai Data dashboard; page source `dashboard/index.html`)

**Refresh** (ask Claude to "refresh the Tesera dashboard"):
1. `python -m tesera.refresh`: clears the transfer cache and re-reads the gateway, Elysium and Base (~30s). Writes `data.json` and `dashboard/{snapshot,streams,wallets,weekly,checks}.csv`. Alerts are printed and also listed in checks.csv.
2. Upload each CSV to the artifact as an asset, then `update` `datasets/<name>` with the new `source.url` and `updated.at`. Dataset ids match the CSV names.
3. If an alert says the buyback wallet was found, confirm it (whose wallet is it, what has it bought) and set `BUYBACK_WALLET` in `project.py`. If an alert says a new bridge fee recipient appeared, trace it before labelling it Tesera's.

Run: `python -m tesera.mcp <tool> '<json>'`, `python probe.py tesera`, `python trace.py tesera <name|address>`.
