"""Holders/concentration + contract trust card from Blockscout, for any Robinhood project.
Usage: python holders.py <project> [--contracts]
Needs in <project>/project.py: TOKENS (names in P.A); optional EXTERNAL (names left off the trust card).
Writes <project>/dashboard/{holders,holders_history,contracts}.csv.
Cost per run: 2 calls per token (~40 credits). Trust card: 1 call per contract + 1 per new implementation ABI;
it is only rebuilt when older than 24h or with --contracts."""
import csv
import importlib
import json
import re
import sys
import time
from datetime import datetime, timezone

from common.chain import BS, blockscout, write_csv

BURN = {"0x0000000000000000000000000000000000000000", "0x000000000000000000000000000000000000dead"}
ADMIN = re.compile(r"^(set|update|add|remove|grant|revoke|transferOwnership|renounce|upgrade|mint|burnFrom|pause|unpause|"
                   r"blacklist|whitelist|exclude|include|withdraw|rescue|sweep|recover|emergency|migrate|initialize|enable|disable)",
                   re.I)

name = sys.argv[1]
mod = importlib.import_module(f"{name}.project")
P, TOKENS, EXTERNAL = mod.P, mod.TOKENS, set(getattr(mod, "EXTERNAL", ()))
out = P.dir / "dashboard"
now = datetime.now(timezone.utc).isoformat(timespec="seconds")


def tags(a):
    t = [x.get("display_name") or x.get("label") or "" for x in (a.get("public_tags") or [])]
    return "; ".join(x for x in [P.names.get(a["hash"].lower()), a.get("name"), *t] if x)


def kind(a):
    h = a["hash"].lower()
    return "burn" if h in BURN else "contract" if a.get("is_contract") else "wallet"


# --- holders: token info + top 50 ---
rows, hist = [], []
for t in TOKENS:
    addr = P.A[t]
    info = blockscout(f"tokens/{addr}")
    top = blockscout(f"tokens/{addr}/holders")["items"]
    dec, supply = int(info["decimals"]), int(info["total_supply"])
    for i, h in enumerate(top, 1):
        a = h["address"]
        rows.append({"token": t, "rank": i, "address": a["hash"], "label": tags(a), "type": kind(a),
                     "scam_flag": bool(a.get("is_scam")), "balance": round(int(h["value"]) / 10 ** dec, 2),
                     "pct_supply": round(100 * int(h["value"]) / supply, 3)})
    mine = [r for r in rows if r["token"] == t]
    pct = lambda rs: round(sum(r["pct_supply"] for r in rs), 2)
    wallets = [r for r in mine if r["type"] == "wallet"]
    hist.append({"time": now, "token": t, "holders": int(info["holders_count"]),
                 "top10_pct": pct(mine[:10]), "top10_wallets_pct": pct(wallets[:10]),
                 "contracts_in_top50_pct": pct([r for r in mine if r["type"] == "contract"]),
                 "burned_pct": pct([r for r in mine if r["type"] == "burn"]),
                 "market_cap_usd": info.get("circulating_market_cap"), "price_usd": info.get("exchange_rate"),
                 "volume_24h_usd": info.get("volume_24h"), "token_reputation": info.get("reputation")})
write_csv(out / "holders.csv", rows)
hf = out / "holders_history.csv"
new = not hf.exists()
with open(hf, "a", newline="", encoding="utf-8") as f:  # append-only time series
    w = csv.DictWriter(f, fieldnames=list(hist[0]))
    new and w.writeheader()
    w.writerows(hist)

# --- contract trust card (daily) ---
cf = out / "contracts.csv"
if "--contracts" in sys.argv or not cf.exists() or time.time() - cf.stat().st_mtime > 86400:
    abi_cache = P.cache / "abi.json"
    abis = json.loads(abi_cache.read_text()) if abi_cache.exists() else {}
    card = []
    for n, addr in P.A.items():
        if n in EXTERNAL:
            continue
        a = blockscout(f"addresses/{addr}")
        impl = (a.get("implementations") or [{}])[0].get("address_hash")
        src = (impl or addr).lower()
        if a.get("is_contract") and src not in abis:  # code at an address never changes: cache forever
            try:
                sc = blockscout(f"smart-contracts/{src}")
                abis[src] = sorted({f["name"] for f in sc.get("abi") or [] if f.get("type") == "function"
                                    and f.get("stateMutability") not in ("view", "pure") and ADMIN.match(f["name"])})
            except Exception:  # unverified: 404
                abis[src] = None
        owner = P.call(addr, "owner()") if a.get("is_contract") else None
        card.append({"name": n, "address": addr, "type": "contract" if a.get("is_contract") else "wallet",
                     "verified": a.get("is_verified"), "proxy": a.get("proxy_type") or "",
                     "implementation": impl or "",
                     # from the ABI only: an upgrade function may still revert or sit behind a timelock
                     "has_upgrade_fn": any(f.lower().startswith("upgrade") for f in abis.get(src) or []),
                     "owner": ("0x" + owner[12:].hex()) if owner and len(owner) == 32 else "",
                     "deployer": a.get("creator_address_hash") or "",
                     "admin_functions": "" if abis.get(src) is None else ", ".join(abis[src]),
                     "scam_flag": bool(a.get("is_scam"))})
    abi_cache.write_text(json.dumps(abis))
    write_csv(cf, card)

print(json.dumps(hist, indent=1))
print(f"blockscout calls: {BS['calls']}, credits left today: {BS['credits_left']}")
