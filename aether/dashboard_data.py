"""Build aether/data.json: the app's headline stats vs. what Aether's own contracts actually did.
Run from repo root: python -m aether.dashboard_data"""
import json
import time
from collections import defaultdict
from datetime import datetime, timezone

from aether.project import API, P, ROUTER, SWAP_SRC, V4_PMS, WHYPE

A, w3, view, mints, transfers = P.A, P.w3, P.view, P.mints, P.transfers


def api(path):
    return P.fetch_json(API + path, f"app_{path}")


def is_hype(t):
    return t["rawContract"]["address"] is None or t["rawContract"]["address"].lower() in WHYPE


def day(t):
    return t["metadata"]["blockTimestamp"][:10]


stats, pools = api("stats"), api("pools")
now = time.time()

# Aether position NFTs ever minted vs held now
aether_nfts = {}
for name in ("ShapeManager", "ShapeManagerV4"):
    m = mints(A[name])
    aether_nfts[name] = {"minted": len(m), "open": view(A[name], "totalSupply()"),
                         "first": m[0]["metadata"]["blockTimestamp"] if m else None}

# Independent chain-side count: V4 position managers' NFT counters
v4_pm = {k: view(a, "nextTokenId()") for k, a in V4_PMS.items()}

# Treasury inflows, HYPE-denominated (native + both WHYPEs); skip WHYPE minted from treasury's own wrap
inn = transfers(A["Treasury"], "toAddress")
mgrs = {A["ShapeManager"].lower(): "V3 positions", A["ShapeManagerV4"].lower(): "V4 positions", SWAP_SRC: "Swaps",
        ROUTER: "Token conversions"}
by_src, by_day, last24 = defaultdict(float), defaultdict(lambda: defaultdict(float)), defaultdict(float)
for t in inn:
    src = mgrs.get(t["from"].lower())
    if not src or not is_hype(t):
        continue
    v = t["value"] or 0
    by_src[src] += v
    by_day[day(t)][src] += v
    ts = datetime.fromisoformat(t["metadata"]["blockTimestamp"].replace("Z", "+00:00")).timestamp()
    if now - ts < 86400:
        last24[src] += v
# Fees Aether took in non-HYPE tokens (from position managers), valued at today's prices from the app's pool list.
# ponytail: current price, not price at fee time; tokens outside the 700 listed pools stay unpriced.
usd, tvl = {}, {}
for p in pools["pools"]:
    for addr, px in ((p["baseAddr"], p["price"] * p["quoteUsd"]), (p["quoteAddr"], p["quoteUsd"])):
        a = addr.lower()
        if px and p["tvl"] > tvl.get(a, -1):
            usd[a], tvl[a] = px, p["tvl"]
pos_srcs = {A["ShapeManager"].lower(): "V3 positions", A["ShapeManagerV4"].lower(): "V4 positions"}
tok_src, tok_24, tok_by_token, unpriced = defaultdict(float), 0.0, defaultdict(float), set()
for t in inn:
    src = pos_srcs.get(t["from"].lower())
    if not src or is_hype(t):
        continue
    a = t["rawContract"]["address"].lower()
    if a not in usd:
        unpriced.add(t["asset"] or a)
        continue
    h = (t["value"] or 0) * usd[a] / stats["hype"]["mid"]
    tok_src[src] += h
    tok_by_token[t["asset"]] += h
    ts = datetime.fromisoformat(t["metadata"]["blockTimestamp"].replace("Z", "+00:00")).timestamp()
    if now - ts < 86400:
        tok_24 += h
other_tokens = len({t["rawContract"]["address"] for t in inn if not is_hype(t)})

out = transfers(A["Treasury"], "fromAddress")
to_staking = sum(t["value"] or 0 for t in out if t["to"].lower() == A["Staking"].lower())
reserve = view(A["Treasury"], "buybackReserve(address)", "ba876237b0f021a6c6d852d6c26e107997cc5e81".rjust(64, "0")) / 1e18

pos_fee = by_src["V3 positions"] + by_src["V4 positions"] + sum(tok_src.values())
data = {
    "generated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    "block": w3.eth.block_number,
    "hype_usd": stats["hype"]["mid"],
    "app": {k: stats[k] for k in ("positions", "feesHype", "volumeHype", "swaps", "tvlHypeApprox", "pools")},
    "app_pool_list": {"total": pools["total"], "open": pools["open"], "listed": len(pools["pools"])},
    "top_pools_24h": sorted(({"pair": f"{p['base']}/{p['quote']}", "venue": p["venue"], "v": p["v"], "fee_tier": p["fee"],
                               "fees_usd": p["fees"], "vol_usd": p["vol"]} for p in pools["pools"]),
                             key=lambda p: -p["fees_usd"])[:8],
    "v4_pm_next_token_id": v4_pm,
    "aether_nfts": aether_nfts,
    "treasury": {
        "hype_in_by_source": dict(by_src),
        "hype_in_last24h": dict(last24),
        "hype_in_by_day": {d: dict(v) for d, v in sorted(by_day.items())},
        "token_fees_hype_by_source": dict(tok_src),
        "token_fees_hype_last24h": tok_24,
        "token_fees_hype_by_token": dict(sorted(tok_by_token.items(), key=lambda x: -x[1])),
        "unpriced_fee_tokens": sorted(unpriced),
        "implied_gross_position_fees_hype": pos_fee / 0.05,   # docs: Aether takes 5% of fees on collect
        "implied_swap_volume_hype": by_src["Swaps"] / 0.0025,  # docs: 0.25% of swaps
        "to_staking_whype": to_staking,
        "buyback_reserve_whype": reserve,
        "total_burned": view(A["Treasury"], "totalBurned()"),
        "native_held": w3.eth.get_balance(A["Treasury"]) / 1e18,
        "non_hype_tokens_received": other_tokens,
        "first_inflow": inn[0]["metadata"]["blockTimestamp"],
    },
}
(P.dir / "data.json").write_text(json.dumps(data, indent=1))
print(json.dumps({k: v for k, v in data.items() if k != "top_pools_24h"}, indent=1))
