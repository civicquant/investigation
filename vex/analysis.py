"""Who pays into Vex Inference, how much, and where it goes. Writes vex/data.json.
Run from repo root: python -m vex.analysis

Billing is off-chain (internal balance); on-chain we only see deposits/withdrawals at the Deposits wallet, burns of VEX,
and transfers to the Treasury. Spam/airdrop tokens are ignored: only VEX, USDG, VIRTUAL, WETH and native ETH are valued.
"""
import json
from collections import defaultdict
from datetime import datetime, timezone

from common.chain import ZERO
from vex.project import P

DEP, TRE, VEX = (P.A[k].lower() for k in ("Deposits", "Treasury", "VEX"))
DISTRIBUTOR = "0x9fe01936ba529fb08a4012f15f3f7126feb42d3e"  # got 58k VEX from Deposits, handed it to 5 fresh wallets + gas
OPS = "0x032968950a3a0c48448639fc7eb394b9e8429207"  # receives every USDG the Deposits wallet converts (docs: VEX->USDG for compute)
FUNDER = "0x32e7c4afea4f868a53ec51435c92ed80625eeb33"  # 0.44 ETH in; swapped to 1003 USDG and sent to OPS within 75 min
DEAD = "0x000000000000000000000000000000000000dead"
TOKENS = {VEX: "VEX", "0x5fc5360d0400a0fd4f2af552add042d716f1d168": "USDG",
          "0xc6911796042b15d7fa4f6cde69e245ddcd3d9c31": "VIRTUAL", "0x0bd7d308f8e1639fab988df18a8011f41eacad73": "WETH",
          None: "ETH"}


def prices():
    dex = P.fetch_json(f"https://api.dexscreener.com/latest/dex/tokens/{P.A['VEX']}", "dexscreener_vex")
    pool = max(dex["pairs"], key=lambda p: p["liquidity"]["usd"])
    cg = P.fetch_json("https://api.coingecko.com/api/v3/simple/price?ids=ethereum,virtual-protocol&vs_currencies=usd", "coingecko")
    eth = cg["ethereum"]["usd"]
    return {"VEX": float(pool["priceUsd"]), "USDG": 1.0, "VIRTUAL": cg["virtual-protocol"]["usd"], "ETH": eth, "WETH": eth}, pool


def token(t):
    return TOKENS.get(t["rawContract"]["address"] and t["rawContract"]["address"].lower(), "spam")


def signer(h, cache={}):
    """EOA that signed the tx: the actual user behind a router/pool/smart-wallet transfer."""
    f = P.cache / "tx_from.json"
    if not cache and f.exists():
        cache.update(json.loads(f.read_text()))
    if h not in cache:
        cache[h] = P.w3.eth.get_transaction(h)["from"].lower()
        f.write_text(json.dumps(cache))
    return cache[h]


def concentration(amounts):
    s = sorted(amounts, reverse=True)
    tot = sum(s) or 1
    n = len(s)
    gini = sum((2 * i - n + 1) * x for i, x in enumerate(sorted(s))) / (n * tot) if n else 0
    return {"users": n, "top1_share": s[0] / tot if s else 0, "top3_share": sum(s[:3]) / tot, "gini": gini,
            "median_usd": s[n // 2] if s else 0}


px, pool = prices()
usd = lambda t: (t["value"] or 0) * px.get(token(t), 0)
d_in, d_out = P.transfers(P.A["Deposits"], "toAddress"), P.transfers(P.A["Deposits"], "fromAddress")
t_in, t_out = P.transfers(P.A["Treasury"], "toAddress"), P.transfers(P.A["Treasury"], "fromAddress")
dist_out = P.transfers(DISTRIBUTOR, "fromAddress")

# Wallets that were handed funds by the Deposits wallet or its distributor: money going in from them is recycled
funded_by_team = {t["to"].lower() for t in d_out + dist_out + t_out}

users = defaultdict(lambda: {"usd": 0.0, "n": 0, "first": None, "recycled": False, "tokens": defaultdict(float)})
for t in d_in:
    if token(t) == "spam" or not t["value"]:
        continue
    u = signer(t["hash"])
    if u == DEP:  # Deposits wallet's own swaps (tokens returning to itself), not a user
        continue
    r = users[u]
    r["usd"] += usd(t)
    r["n"] += 1
    r["tokens"][token(t)] += t["value"]
    r["first"] = r["first"] or t["metadata"]["blockTimestamp"]
    r["recycled"] |= u in funded_by_team or t["from"].lower() in funded_by_team or u in (TRE, FUNDER)


def is_contract(a, cache={}):
    if a not in cache:
        cache[a] = len(P.w3.eth.get_code(P.w3.to_checksum_address(a))) > 23  # 23B = EIP-7702 delegated EOA
    return cache[a]


out_cat = defaultdict(float)
for t in d_out:
    if token(t) == "spam":
        continue
    to = t["to"].lower()
    cat = ("burn" if to in (ZERO, DEAD) else "treasury" if to == TRE else "team distributor" if to == DISTRIBUTOR
           else "ops wallet (USDG for compute)" if to == OPS else "swaps (DEX)" if is_contract(to)
           else "withdrawals to depositors" if to in users else "other")
    out_cat[cat] += usd(t)

tre_src = defaultdict(float)
for t in t_in:
    if token(t) != "spam":
        tre_src[t["from"].lower()] += usd(t)

burns = [t for addr in (ZERO, DEAD) for t in P.asset_transfers(toAddress=addr, contractAddresses=[P.A["VEX"]], category=["erc20"])]
burns.sort(key=lambda t: t["metadata"]["blockTimestamp"])
ext = {u: r for u, r in users.items() if not r["recycled"]}
data = {
    "generated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    "block": P.w3.eth.block_number,
    "prices_usd": px,
    "vex_market": {"fdv": pool["fdv"], "liquidity_usd": pool["liquidity"]["usd"], "vol24h_usd": pool["volume"]["h24"],
                   "pair": pool["pairAddress"]},
    "deposits": {
        "first": d_in[0]["metadata"]["blockTimestamp"], "last": d_in[-1]["metadata"]["blockTimestamp"],
        "total_usd": sum(r["usd"] for r in users.values()),
        "external_usd": sum(r["usd"] for r in ext.values()),
        "all": concentration([r["usd"] for r in users.values()]),
        "external": concentration([r["usd"] for r in ext.values()]),
        "by_user": sorted(({"user": u, **{k: v for k, v in r.items() if k != "tokens"}, "tokens": dict(r["tokens"])}
                           for u, r in users.items()), key=lambda r: -r["usd"]),
    },
    "deposit_outflows_usd": dict(out_cat),
    "burns": {"count": len(burns), "vex": sum(b["value"] for b in burns), "last": burns[-1]["metadata"]["blockTimestamp"] if burns else None,
              "from_deposits_vex": sum(b["value"] for b in burns if b["from"].lower() == DEP),
              "by_burner_vex": {a: sum(b["value"] for b in burns if b["from"] == a) for a in {b["from"] for b in burns}}},
    "usdg_converted_for_compute": sum(t["value"] for t in d_out if t["to"].lower() == OPS and token(t) == "USDG"
                                      and t["from"].lower() == DEP and signer(t["hash"]) == DEP),
    "treasury": {"in_usd_by_source": dict(sorted(tre_src.items(), key=lambda x: -x[1])), "in_usd": sum(tre_src.values()),
                 "out_usd": sum(usd(t) for t in t_out if token(t) != "spam"),
                 "from_deposits_usd": tre_src.get(DEP, 0.0)},
}
data["implied_model_spend_usd"] = {  # docs: 6% of model cost is burned, 3% to treasury
    "from_burns": data["burns"]["from_deposits_vex"] * px["VEX"] / 0.06,
    "from_treasury_share": data["treasury"]["from_deposits_usd"] / 0.03,
}
(P.dir / "data.json").write_text(json.dumps(data, indent=1))
print(json.dumps({k: v for k, v in data.items() if k != "deposits"}, indent=1))
print(json.dumps({k: v for k, v in data["deposits"].items() if k != "by_user"}, indent=1))
for r in data["deposits"]["by_user"]:
    print(f"  {r['user']} ${r['usd']:>9.2f} x{r['n']} {r['first'][:10]} {'RECYCLED' if r['recycled'] else 'external'} {r['tokens']}")
