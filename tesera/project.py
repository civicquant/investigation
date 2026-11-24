"""Tesera (MCP gateway) on Elysium. Addresses from mcp.teseralab.com/elysium/private/pools, 2026-11-17.
Docs (teseralab.com/docs#/buybacks): 30% of gross Tesera fees -> weekly KNTQ buyback from a public wallet (not yet published).
Private payments = 0xbow Privacy Pools; relayer is feeRecipient at fee_bps=100; vetting_bps=50 on deposits (Entrypoint)."""
from common.chain import Project

P = Project("tesera", "ELYSIUM_RPC_URL", {
    "Relayer": "0x7c165C623979975FAf5638EeebAB96Eee2d7ea00",
    "Entrypoint": "0x19b7f5f5e70DCcf3DdD5846d6307c3aE7d256DF0",
    "PoolHYPE": "0x3b0Ba064F6C1f9A94495fd2F33F4C28D398df703",
    "PoolUSDC": "0x4Da1A871Be655b74656574a17C99b9cdd4A92E5a",
    "USDC": "0xb47c4C8F73F009CC0C0d3f92B388d13E293F0B65",
})
KNTQ = "0xe45a355d9e9cad2ad85f2d03e3ee3102a036acf0"  # from elysium_oxley_markets, 2026-11-17
BUYBACKS_START = "2026-11-09"
BUYBACK_SHARE = 0.30
# Set once Tesera publishes it; refresh.py also looks for it on teseralab.com/about.html each run.
BUYBACK_WALLET = None
BASE_USDC = "0x833589fcd6edb6e08f4c7c32d4f71b54bda02913"
ENSO_ROUTER_BASE = "0xf75584ef6673ad213a685a1b58cc0330b8ea22cf"

# role, chain, address, status (confirmed = Tesera's own data or on-chain role; inferred = from fund flows only), evidence
WALLETS = [
    ("Relay fee recipient (relayer)", "elysium", P.A["Relayer"], "confirmed",
     "Gateway /elysium/private/pools names it the relayer; private.js sets it as feeRecipient on relayed withdrawals"),
    ("0xbow Entrypoint (deposit vetting fee)", "elysium", P.A["Entrypoint"], "confirmed",
     "Gateway names it; proxy whose OWNER_ROLE is the Tesera ops wallet. Vetting fee is not on the buybacks page's fee list"),
    ("Privacy pool HYPE", "elysium", P.A["PoolHYPE"], "confirmed", "Gateway pools endpoint"),
    ("Privacy pool USDC", "elysium", P.A["PoolUSDC"], "confirmed", "Gateway pools endpoint"),
    ("Tesera ops wallet", "elysium", "0xc5b0bd25a34144da3c35e2f64de809f4fb497327", "confirmed",
     "hasRole(OWNER_ROLE) and hasRole(ASP_POSTMAN) on the Entrypoint return true"),
    ("Gas funder (likely Tesera deployer)", "elysium", "0x226f8340fa7f6012ab184e54fe7fe4325bc9711c", "inferred",
     "Sent the first 0.08 HYPE to both the relayer and the ops wallet on 2026-11-09"),
    ("Bridge fee split A (likely Enso)", "base", "0x69afa05352b3797b8d08ce3b5edf27eb0585d560", "inferred",
     "Fee transfer in an oxley bridge built by Tesera; 2-of-4 Safe collecting fees through Enso routers since 2025"),
    ("Bridge fee split B (likely oxley)", "base", "0x8255e73a05ceb0db043ec6b54a371f8e22b75fc2", "inferred",
     "Other fee transfer in the same bridge; first inflow 2026-11-10; owner not confirmed"),
]
KNOWN_FEE_WALLETS = {w[2].lower() for w in WALLETS if w[1] == "base"}
