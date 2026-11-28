"""Shared helpers for on-chain investigations: Alchemy RPC, bytecode selectors, cached transfer history, CSV out.

Each project folder has a project.py that builds `P = Project(name, rpc_env, addresses)`; its cache lives in <project>/cache/.
Alchemy free tier caps eth_getLogs at 10 blocks, so history comes from alchemy_getAssetTransfers.
"""
import csv
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path

from web3 import Web3

ROOT = Path(__file__).resolve().parents[1]
ZERO = "0x0000000000000000000000000000000000000000"

if (ROOT / ".env").exists():
    for line in (ROOT / ".env").read_text(encoding="utf-8-sig").splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())


def sel(sig):
    return Web3.keccak(text=sig)[:4].hex()


def u(b):
    return int.from_bytes(b, "big")


def pad(addr):
    """Address as a 32-byte ABI argument (hex, no 0x)."""
    return addr[2:].lower().rjust(64, "0")


SIG_CACHE = ROOT / "common" / "cache" / "sigs.json"


def sig_names(hexes, kind="function"):
    """Candidate text signatures for 4-byte selectors (kind="function") or 32-byte event topics (kind="event")
    from 4byte.directory; {hex: [sigs]}. Names only, not proof: collisions exist, so confirm against source/behaviour.
    Cached in common/cache/sigs.json. ponytail: misses cached as [] forever, delete the file to retry them."""
    SIG_CACHE.parent.mkdir(exist_ok=True)
    cache = json.loads(SIG_CACHE.read_text()) if SIG_CACHE.exists() else {}
    path = "signatures" if kind == "function" else "event-signatures"
    out = {}
    for h in hexes:
        h = "0x" + h.lower().removeprefix("0x")
        if h not in cache:  # per-hex: the API ignores hex_signature__in
            req = urllib.request.Request(f"https://www.4byte.directory/api/v1/{path}/?hex_signature={h}",
                                         headers={"User-Agent": "research-script"})
            res = json.loads(urllib.request.urlopen(req, timeout=30).read())["results"]
            cache[h] = [r["text_signature"] for r in sorted(res, key=lambda r: r["id"])]  # oldest first: least likely spam
            SIG_CACHE.write_text(json.dumps(cache, indent=0))
        out[h] = cache[h]
    return out


BS = {"calls": 0, "credits_left": None}  # usage this run; free tier = 100K credits/day, ~20 per call, 5 req/s


def blockscout(path, chain=4663, **params):
    """GET Blockscout PRO REST /api/v2/<path> (needs BLOCKSCOUT_API_KEY). Counts calls/credits in BS."""
    q = urllib.parse.urlencode({**params, "apikey": os.environ["BLOCKSCOUT_API_KEY"]})
    req = urllib.request.Request(f"https://api.blockscout.com/{chain}/api/v2/{path}?{q}",
                                 headers={"User-Agent": "research-script"})
    for wait in (1, 3, 10, None):
        time.sleep(0.22)  # stay under 5 req/s
        try:
            r = urllib.request.urlopen(req, timeout=60)
            break
        except urllib.error.HTTPError as e:
            if wait is None or e.code not in (429, 500, 502, 503):
                raise
            time.sleep(wait)
    BS["calls"] += 1
    BS["credits_left"] = r.headers.get("x-credits-remaining")
    return json.loads(r.read())


def blockscout_pages(path, max_pages, chain=4663, **params):
    """Items across up to max_pages pages (50 per page)."""
    out, nxt = [], {}
    for _ in range(max_pages):
        d = blockscout(path, chain, **params, **nxt)
        out += d.get("items", [])
        nxt = d.get("next_page_params")
        if not nxt:
            break
    return out


def write_csv(path, rows):
    path.parent.mkdir(exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


class Project:
    def __init__(self, name, rpc_env, addresses):
        self.dir = ROOT / name
        self.cache = self.dir / "cache"
        self.cache.mkdir(exist_ok=True)
        self.url = os.environ.get(rpc_env) or os.environ["ALCHEMY_" + rpc_env]  # .env names them ALCHEMY_<CHAIN>_RPC_URL
        self.w3 = Web3(Web3.HTTPProvider(self.url))
        self.A = {k: Web3.to_checksum_address(v) for k, v in addresses.items()}
        self.names = {v.lower(): k for k, v in self.A.items()}

    def label(self, addr):
        return self.names.get((addr or "").lower(), addr)

    def rpc(self, method, params):
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
        req = urllib.request.Request(self.url, body, {"Content-Type": "application/json"})
        for wait in (2, 5, 15, None):  # Alchemy returns transient 503/429 on heavy transfer pages
            try:
                r = json.loads(urllib.request.urlopen(req, timeout=120).read())
                break
            except urllib.error.HTTPError as e:
                if wait is None or e.code not in (429, 503):
                    raise
                time.sleep(wait)
        if "error" in r:
            raise RuntimeError(r["error"])
        return r["result"]

    def call(self, addr, sig, args=""):
        """Raw eth_call; `args` is pre-encoded hex (e.g. pad(token)). None on revert."""
        try:
            return bytes(self.w3.eth.call({"to": Web3.to_checksum_address(addr), "data": "0x" + sel(sig) + args}))
        except Exception:
            return None

    def view(self, addr, sig, args=""):
        r = self.call(addr, sig, args)
        return None if r is None else u(r)

    def selectors(self, addr):
        """4-byte selectors found as PUSH4 operands in runtime bytecode (no ABI needed)."""
        code = bytes(self.w3.eth.get_code(addr))
        out, i = set(), 0
        while i < len(code):
            op = code[i]
            if op == 0x63:
                out.add(code[i + 1:i + 5].hex())
            i += 1 + (op - 0x5F if 0x60 <= op <= 0x7F else 0)
        return out

    def asset_transfers(self, **params):
        out, key = [], None
        while True:
            p = {"maxCount": "0x3e8", "withMetadata": True, **params, **({"pageKey": key} if key else {})}
            r = self.rpc("alchemy_getAssetTransfers", [p])
            out += r["transfers"]
            key = r.get("pageKey")
            if not key:
                return out

    def transfers(self, addr, direction):
        """All native/internal/erc20 transfers to (direction="toAddress") or from ("fromAddress") addr. Cached."""
        f = self.cache / f"{addr.lower()}_{direction}.json"
        if f.exists():
            return json.loads(f.read_text())
        out = self.asset_transfers(**{direction: addr, "category": ["external", "internal", "erc20"]})
        f.write_text(json.dumps(out))
        return out

    def mints(self, nft):
        return self.asset_transfers(fromAddress=ZERO, contractAddresses=[nft], category=["erc721"])

    def fetch_json(self, url, name):
        """GET a JSON API; a copy goes to cache/<name>.json."""
        req = urllib.request.Request(url, headers={"User-Agent": "research-script"})
        d = json.loads(urllib.request.urlopen(req, timeout=60).read())
        (self.cache / f"{name}.json").write_text(json.dumps(d))
        return d

    def summarise(self, addr):
        inn, out = self.transfers(addr, "toAddress"), self.transfers(addr, "fromAddress")
        print(f"\n### {self.label(addr)} {addr}: {len(inn)} in, {len(out)} out")
        for name, rows, other in (("IN", inn, "from"), ("OUT", out, "to")):
            agg = defaultdict(lambda: [0.0, 0])
            for t in rows:
                k = (t["asset"] or "?", (t["rawContract"]["address"] or "native"), self.label(t[other]))
                agg[k][0] += t["value"] or 0
                agg[k][1] += 1
            print(f"{name}:")
            for (asset, tok, cp), (v, n) in sorted(agg.items(), key=lambda x: -x[1][1]):
                print(f"  {asset:<10} {tok:<44} {cp:<44} {v:>18.6f} x{n}")
        if inn:
            print("first in:", inn[0]["metadata"]["blockTimestamp"], " last in:", inn[-1]["metadata"]["blockTimestamp"])
        return inn, out


def load(project):
    """`P` from <project>/project.py, for the generic root scripts."""
    import importlib
    return importlib.import_module(f"{project}.project").P
