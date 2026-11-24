"""Swaps that happen inside Aether position txs (zaps on deposit / rebalance), which pay no swap fee to the treasury.
Run from repo root: python -m aether.zap_swaps [days]"""
import json
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from aether.project import P, SWAP_SRC

V3_SWAP = "0xc42079f94a6350d7e6235f29174924f928cc2ac818eb64fed8004e115fbcca67"
V4_SWAP = "0x40e9cecb9f5f1f1c5b9c97dec2917b7ee92e57ba5563708daca94dd84ad7112f"
HYPE_ADDRS = {"0x0000000000000000000000000000000000000000", "0xba876237b0f021a6c6d852d6c26e107997cc5e81",
              "0x0269031ace34a7821e9d9980d087c35ce7c19eef"}
days = float(sys.argv[1]) if len(sys.argv) > 1 else 7
since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()[:19]

pools = {p["id"].lower(): p for p in json.loads((P.cache / "app_pools.json").read_text())["pools"]}
mgr = {P.A["ShapeManager"].lower(): "V3", P.A["ShapeManagerV4"].lower(): "V4"}
hashes = {}
for m, kind in mgr.items():
    for d in ("toAddress", "fromAddress"):
        for t in P.transfers(m, d):
            if t["metadata"]["blockTimestamp"][:19] >= since:
                hashes[t["hash"]] = kind

rc_cache = P.cache / "receipts.json"
rc = json.loads(rc_cache.read_text()) if rc_cache.exists() else {}
def receipt(h):
    for _ in range(4):
        try:
            return P.rpc("eth_getTransactionReceipt", [h])
        except OSError:  # connection timeouts; retry
            continue
    return None


todo = [h for h in hashes if h not in rc]
with ThreadPoolExecutor(4) as ex:
    for i in range(0, len(todo), 200):  # save progress per chunk
        chunk = todo[i:i + 200]
        for h, r in zip(chunk, ex.map(receipt, chunk)):
            if r:
                rc[h] = {"logs": [{"address": l["address"], "topics": l["topics"], "data": l["data"]} for l in r["logs"]]}
        rc_cache.write_text(json.dumps(rc))
missing = [h for h in hashes if h not in rc]
for h in missing:
    del hashes[h]

token0 = {}


def s256(word):
    v = int(word, 16)
    return v - (1 << 256) if v >> 255 else v


n, hype_vol, unpriced, via_router = defaultdict(int), defaultdict(float), 0, 0
for h, kind in hashes.items():
    logs = rc[h]["logs"]
    if any(SWAP_SRC[2:] in t for l in logs for t in l["topics"]):
        via_router += 1  # swap-router tx: already counted from treasury fees
        continue
    for l in logs:
        t0, data = l["topics"][0], l["data"][2:]
        if t0 == V3_SWAP and l["address"].lower() in pools:
            pool = l["address"].lower()
            if pool not in token0:
                token0[pool] = "0x" + P.call(pool, "token0()").hex()[-40:]
            a0, a1 = s256(data[:64]), s256(data[64:128])
            amt = a0 if token0[pool].lower() in HYPE_ADDRS else a1
        elif t0 == V4_SWAP and l["topics"][1].lower() in pools:
            p = pools[l["topics"][1].lower()]
            a0, a1 = s256(data[:64]), s256(data[64:128])
            # V4 currency0 is the lower address; native HYPE (0x0) is always currency0
            if p["quoteAddr"].lower() in HYPE_ADDRS:
                amt = a0 if int(p["quoteAddr"], 16) < int(p["baseAddr"], 16) else a1
            elif p["baseAddr"].lower() in HYPE_ADDRS:
                amt = a0 if int(p["baseAddr"], 16) < int(p["quoteAddr"], 16) else a1
            else:
                amt = None
        elif t0 in (V3_SWAP, V4_SWAP):
            unpriced += 1
            continue
        else:
            continue
        n[kind] += 1
        if amt is None:
            unpriced += 1
        else:
            hype_vol[kind] += abs(amt) / 1e18

print(json.dumps({"since": since, "position_txs": len(hashes), "receipts_missing": len(missing), "router_txs_skipped": via_router,
                  "zap_swaps": dict(n), "zap_hype_volume": {k: round(v, 2) for k, v in hype_vol.items()},
                  "swaps_without_hype_side": unpriced}, indent=1))
