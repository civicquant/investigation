"""Every transfer into/out of an address via alchemy_getAssetTransfers (free tier caps eth_getLogs at 10 blocks).
Usage: python trace.py [address]   (default: Aether treasury). Cached to cache/<addr>_<dir>.json."""
import json
import os
import sys
import urllib.request
from collections import defaultdict
from pathlib import Path
from rpc import A

CACHE = Path(__file__).parent / "cache"
CACHE.mkdir(exist_ok=True)
NAMES = {v.lower(): k for k, v in A.items()}


def rpc(method, params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(os.environ["ELYSIUM_RPC_URL"], body, {"Content-Type": "application/json"})
    r = json.loads(urllib.request.urlopen(req).read())
    if "error" in r:
        raise RuntimeError(r["error"])
    return r["result"]


def transfers(addr, direction):
    f = CACHE / f"{addr.lower()}_{direction}.json"
    if f.exists():
        return json.loads(f.read_text())
    out, key = [], None
    while True:
        p = {direction: addr, "category": ["external", "internal", "erc20"], "maxCount": "0x3e8",
             "withMetadata": True, **({"pageKey": key} if key else {})}
        r = rpc("alchemy_getAssetTransfers", [p])
        out += r["transfers"]
        key = r.get("pageKey")
        if not key:
            break
    f.write_text(json.dumps(out))
    return out


def label(a):
    return NAMES.get((a or "").lower(), a)


def summarise(addr):
    inn, out = transfers(addr, "toAddress"), transfers(addr, "fromAddress")
    print(f"\n### {label(addr)} {addr}: {len(inn)} in, {len(out)} out")
    for name, rows, other in (("IN", inn, "from"), ("OUT", out, "to")):
        agg = defaultdict(lambda: [0.0, 0])
        for t in rows:
            k = (t["asset"] or "?", (t["rawContract"]["address"] or "native"), label(t[other]))
            agg[k][0] += t["value"] or 0
            agg[k][1] += 1
        print(f"{name}:")
        for (asset, tok, cp), (v, n) in sorted(agg.items(), key=lambda x: -x[1][1]):
            print(f"  {asset:<10} {tok:<44} {cp:<44} {v:>18.6f} x{n}")
    if inn:
        print("first in:", inn[0]["metadata"]["blockTimestamp"], " last in:", inn[-1]["metadata"]["blockTimestamp"])
    return inn, out


if __name__ == "__main__":
    summarise(sys.argv[1] if len(sys.argv) > 1 else A["Treasury"])
