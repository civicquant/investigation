"""One-command refresh for the Tesera buyback dashboard: python -m tesera.refresh
Clears the transfer cache, re-reads the gateway, Elysium and Base, writes tesera/data.json and tesera/dashboard/*.csv.
Each check is independent: one failing (e.g. the gateway's RPC quota) is recorded in checks.csv, the rest still run."""
import json
import os
import re
import traceback
import urllib.request
from collections import defaultdict
from datetime import datetime, timedelta, timezone

from web3 import Web3

from common.chain import Project, pad, write_csv
from tesera import project as T
from tesera.mcp import gateway, tool

P, A = T.P, T.P.A
now = datetime.now(timezone.utc)
checks, data = [], {"generated": now.isoformat(timespec="seconds")}


def check(name, fn):
    """Run one step; on failure record it and carry on."""
    try:
        r = fn()
        checks.append({"check": name, "ok": True, "detail": ""})
        return r
    except Exception as e:
        checks.append({"check": name, "ok": False, "detail": f"{type(e).__name__}: {e}"[:300]})
        traceback.print_exc()
        return None


def alert(name, detail):
    checks.append({"check": name, "ok": False, "detail": detail})


# Fresh history every run: the cache only holds transfers for addresses tracked here
for f in P.cache.glob("*_*Address.json"):
    f.unlink()

os.environ.setdefault("BASE_RPC_URL", os.environ["ELYSIUM_RPC_URL"].replace("elysium-mainnet", "base-mainnet"))
B = Project("tesera", "BASE_RPC_URL", {})

# --- prices (oxley quotes through the gateway) ---
def price(sym, amt):
    q = tool("elysium_oxley_quote", {"sell": sym, "buy": "USDC", "amount": str(amt)})
    if "error" in q:
        raise RuntimeError(q["error"])
    return float(q["amount_out"]) / amt, q
hype = check("price HYPE", lambda: price("HYPE", 1))
kntq = check("price KNTQ", lambda: price(T.KNTQ, 1000))
px = {"HYPE": hype[0] if hype else None, "KNTQ": kntq[0] if kntq else None, "USDC": 1.0}
data["prices_usd"] = px

# --- swap fee: does a quote carry any Tesera/integrator fee? ---
if hype:
    fees = {k: v for k, v in hype[1].items() if "fee" in k and k != "network_fee_hype"}
    data["swap_quote_fees"] = fees
    if any(str(v).lower() not in ("none", "0", "0.0") for v in fees.values()):
        alert("swap integrator fee", f"Swap quote now shows a fee: {fees}. Prepare a swap and decode its fee transfer.")

# --- bridge fee recipients: prepare (never sent) a 10 USDC Base->Elysium bridge and read its fee transfers ---
def bridge_recipients():
    r = tool("elysium_oxley_bridge", {"from_chain": "base", "to_chain": "elysium", "token_in": "USDC", "amount": "10",
                                       "action": "prepare", "from": "0xBBBBBbbBBb9cC5e90e3b3Af64bdAF62C37EEFFCb"})
    if "error" in r:
        raise RuntimeError(r["error"])
    hexdata = r["transactions"][-1]["unsigned_tx"]["data"].lower()
    # Enso state entries are 32-byte `bytes` (length word 0x20); an address-sized value there is a transfer target
    found = {"0x" + a for a in re.findall(r"0{62}20" + r"0{24}([0-9a-f]{40})", hexdata) if int(a, 16) > 2 ** 100}
    return {"fee_pct": [h.get("oxley_fee_pct") for h in r["hops"]], "recipients": sorted(found)}
br = check("bridge fee recipients", bridge_recipients)
data["bridge"] = br
if br:
    new = [a for a in br["recipients"] if a not in T.KNOWN_FEE_WALLETS]
    if new:
        alert("new bridge fee recipient", f"Bridge calldata pays an address not seen before: {new}. Could be a Tesera integrator fee.")

# --- private payments: gateway state + relay fees actually received ---
pools = check("gateway pools", lambda: gateway("/elysium/private/pools"))
data["pools"] = pools
if pools:
    if pools["relayer"]["address"].lower() != A["Relayer"].lower():
        alert("relayer changed", f"Gateway relayer is now {pools['relayer']['address']}; update tesera/project.py")
    if (pools.get("health") or {}).get("last_error"):
        alert("gateway health", pools["health"]["last_error"][:200])

def usd(t):
    a = (t["rawContract"]["address"] or "").lower()
    sym = "USDC" if a == A["USDC"].lower() else "HYPE" if not a else None
    return (t["value"] or 0) * (px.get(sym) or 0) if sym else 0.0

pool_addrs = {A["PoolHYPE"].lower(), A["PoolUSDC"].lower()}
relay_in = check("relayer transfers", lambda: P.transfers(A["Relayer"], "toAddress")) or []
relay_fees = [t for t in relay_in if t["from"].lower() in pool_addrs]
data["relay_fees_usd"] = sum(usd(t) for t in relay_fees)

# --- buyback wallet: configured, or published on the about page ---
def find_wallet():
    if T.BUYBACK_WALLET:
        return T.BUYBACK_WALLET
    html = urllib.request.urlopen(urllib.request.Request("https://teseralab.com/about.html",
                                                         headers={"User-Agent": "research-script"}), timeout=30).read().decode()
    m = re.findall(r"0x[a-fA-F0-9]{40}", html)
    return m[0] if m else None
wallet = check("buyback wallet published", find_wallet)
data["buyback_wallet"] = wallet
buys = []
if wallet:
    if not T.BUYBACK_WALLET:
        alert("buyback wallet found", f"{wallet} found on about.html; confirm it and set BUYBACK_WALLET in tesera/project.py")
    inn = check("buyback wallet transfers", lambda: P.transfers(wallet, "toAddress")) or []
    buys = [t for t in inn if (t["rawContract"]["address"] or "").lower() == T.KNTQ]
else:
    alert("buyback wallet", "Not published yet (about.html still has no address)")
data["kntq_bought"] = sum(t["value"] or 0 for t in buys)

# --- weekly table since buybacks started ---
week = lambda ts: (datetime.fromisoformat(ts[:10]) - datetime.fromisoformat(T.BUYBACKS_START)).days // 7
w = defaultdict(lambda: {"relay_fees_usd": 0.0, "kntq_bought": 0.0})
for t in relay_fees:
    w[week(t["metadata"]["blockTimestamp"])]["relay_fees_usd"] += usd(t)
for t in buys:
    w[week(t["metadata"]["blockTimestamp"])]["kntq_bought"] += t["value"] or 0
start = datetime.fromisoformat(T.BUYBACKS_START)
weekly = []
for i in range((now.replace(tzinfo=None) - start).days // 7 + 1):
    v = w[i]
    weekly.append({"week_start": (start + timedelta(weeks=i)).date().isoformat(), "relay_fees_usd": round(v["relay_fees_usd"], 4),
                   "owed_to_buyback_usd": round(v["relay_fees_usd"] * T.BUYBACK_SHARE, 4), "kntq_bought": round(v["kntq_bought"], 4),
                   "kntq_bought_usd": round(v["kntq_bought"] * (px["KNTQ"] or 0), 2)})

# --- wallets: balances and activity ---
def wallet_row(role, chain, addr, status, evidence):
    p = P if chain == "elysium" else B
    usdc = A["USDC"] if chain == "elysium" else T.BASE_USDC
    c = Web3.to_checksum_address(addr)
    bal = p.w3.eth.get_balance(c) / 1e18
    ub = p.view(usdc, "balanceOf(address)", pad(addr))
    # latest inflow only: the Enso fee Safe has thousands, paging them all takes minutes
    last = p.rpc("alchemy_getAssetTransfers", [{"toAddress": addr, "category": ["external", "internal", "erc20"],
                                                 "order": "desc", "maxCount": "0x1", "withMetadata": True}])["transfers"]
    return {"role": role, "chain": chain, "address": addr, "status": status, "evidence": evidence,
            "native": round(bal, 6), "usdc": round((ub or 0) / 1e6, 6),
            "last_inflow_utc": last[0]["metadata"]["blockTimestamp"] if last else "",
            "nonce": p.w3.eth.get_transaction_count(c)}
wallets = [r for r in (check(f"wallet {x[0]}", lambda x=x: wallet_row(*x)) for x in T.WALLETS) if r]

streams = [
    {"stream": "Relay fees, private withdrawals", "live": True, "tesera_fee": f"{(pools or {}).get('relayer', {}).get('fee_bps', '?')} bps",
     "fees_to_date_usd": round(data["relay_fees_usd"], 2), "evidence": "Inflows to the relayer from the two privacy pools",
     "activity": f"{sum(p['deposits'] for p in (pools or {}).get('pools', []))} deposits, {sum(p['spends'] for p in (pools or {}).get('pools', []))} withdrawals"},
    {"stream": "Swaps through oxley", "live": True, "tesera_fee": json.dumps(data.get("swap_quote_fees")),
     "fees_to_date_usd": 0, "evidence": "Gateway quote shows no integrator fee", "activity": "not visible on chain per gateway"},
    {"stream": "Bridges through oxley", "live": True, "tesera_fee": "none found",
     "fees_to_date_usd": 0, "evidence": f"Fee transfers in a prepared bridge go to {', '.join((br or {}).get('recipients', [])) or '?'}",
     "activity": "fee split known wallets only" if br and not [a for a in br["recipients"] if a not in T.KNOWN_FEE_WALLETS] else "check alerts"},
    {"stream": "Hyperliquid builder fees", "live": False, "tesera_fee": "not live", "fees_to_date_usd": 0,
     "evidence": "Docs: 'once they are added'", "activity": ""},
]
snapshot = [{"generated_utc": data["generated"], "block": P.w3.eth.block_number, "hype_usd": px["HYPE"], "kntq_usd": px["KNTQ"],
             "buyback_wallet": wallet or "not published", "eligible_fees_usd": round(data["relay_fees_usd"], 2),
             "owed_to_buyback_usd": round(data["relay_fees_usd"] * T.BUYBACK_SHARE, 2), "kntq_bought": data["kntq_bought"],
             "weeks_since_start": len(weekly), "alerts": sum(1 for c in checks if not c["ok"])}]

out = P.dir / "dashboard"
for name, rows in (("snapshot.csv", snapshot), ("streams.csv", streams), ("wallets.csv", wallets),
                   ("weekly.csv", weekly), ("checks.csv", checks)):
    write_csv(out / name, rows)
data.update(snapshot=snapshot[0], weekly=weekly, wallets=wallets, checks=checks)
(P.dir / "data.json").write_text(json.dumps(data, indent=1, default=str))
print(json.dumps(snapshot[0], indent=1))
for c in checks:
    if not c["ok"]:
        print("!", c["check"], "-", c["detail"])
