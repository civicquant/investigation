"""Build data.json: the app's headline stats vs. what Aether's own contracts actually did."""
import json
import time
import urllib.request
from collections import defaultdict
from datetime import datetime, timezone
from rpc import w3, A, sel
from trace import rpc, transfers, CACHE

API = "https://aether-indexer.onrender.com/v1/"
ZERO = "0x0000000000000000000000000000000000000000"
WHYPE = {"0xba876237b0f021a6c6d852d6c26e107997cc5e81", "0x0269031ace34a7821e9d9980d087c35ce7c19eef"}
SWAP_SRC = "0x6131b5fae19ea4f9d964eac0408e4408b66337b5"  # contract paying native HYPE into treasury; assumed swap fee
ROUTER = "0x8f10b468b06c6fd214b65f87778827f7d113f996"  # router the treasury sells non-HYPE fee tokens into
V4_PMS = {"Uniswap": "0x73a3098520404f4ea174788bab5f0e04810e6460",
          "ElysPump": "0x1f9b957071228a3190280e062cc62a3f66b6a13a"}
T = A["Treasury"].lower()
u = lambda b: int.from_bytes(b, "big")


def api(path):
    req = urllib.request.Request(API + path, headers={"User-Agent": "research-script"})
    d = json.loads(urllib.request.urlopen(req, timeout=60).read())
    (CACHE / f"app_{path}.json").write_text(json.dumps(d))
    return d


def view(addr, sig):
    try:
        return u(w3.eth.call({"to": w3.to_checksum_address(addr), "data": "0x" + sel(sig)}))
    except Exception:
        return None


def mints(nft):
    out, key = [], None
    while True:
        r = rpc("alchemy_getAssetTransfers", [{"fromAddress": ZERO, "contractAddresses": [nft], "category": ["erc721"],
                                               "maxCount": "0x3e8", "withMetadata": True, **({"pageKey": key} if key else {})}])
        out += r["transfers"]
        key = r.get("pageKey")
        if not key:
            return out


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
other_tokens = len({t["rawContract"]["address"] for t in inn if not is_hype(t)})

out = transfers(A["Treasury"], "fromAddress")
to_staking = sum(t["value"] or 0 for t in out if t["to"].lower() == A["Staking"].lower())
reserve = u(w3.eth.call({
    "to": A["Treasury"], "data": "0x" + sel("buybackReserve(address)") + "ba876237b0f021a6c6d852d6c26e107997cc5e81".rjust(64, "0")})) / 1e18

pos_fee = by_src["V3 positions"] + by_src["V4 positions"]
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
(CACHE.parent / "data.json").write_text(json.dumps(data, indent=1))
print(json.dumps({k: v for k, v in data.items() if k != "top_pools_24h"}, indent=1))
