"""vex/data.json + cached transfers -> vex/dashboard/*.csv for the dashboard.
Run from repo root after python -m vex.analysis:  python -m vex.build_csv

Figures outside Robinhood Chain were read once on 2026-11-11 and are constants below (see README "Beyond Inference").
"""
import json
import unicodedata
from collections import defaultdict
from pathlib import Path

from common.chain import write_csv
from vex.project import P

d = json.loads((P.dir / "data.json").read_text())
px = d["prices_usd"]
out = P.dir / "dashboard"

# Read 2026-11-11: Lighter collector 0x10Ce…3C03 (account 743799) withdrawals on Robinhood + current balance;
# treasury inflows on Base (0.947339 USDC + 0.0007 ETH) and Ethereum (0.3725 USDC + 0.000139 ETH); Hyperliquid builder rewards.
LIGHTER_WITHDRAWN, LIGHTER_BALANCE = 1435.0 + 1163.77, 10.031501
BASE_USD = 0.947339 + 0.000700 * px["ETH"]
ETH_USD = 0.3725 + 0.000139 * px["ETH"]
MEME_SOLD_VIRTUAL = 283.227744  # treasury's meme-token fees, swapped to VIRTUAL on 2026-08-30 and used to buy VEX to burn

# Robinhood treasury: swap-fee payers per month (wallets, not contracts; spam and look-alike tokens dropped)
KNOWN = {None: "ETH", "0x5fc5360d0400a0fd4f2af552add042d716f1d168": "USDG", "0xc6911796042b15d7fa4f6cde69e245ddcd3d9c31": "VIRTUAL",
         "0x0bd7d308f8e1639fab988df18a8011f41eacad73": "WETH", P.A["VEX"].lower(): "VEX"}
weird = lambda s: s is None or any(unicodedata.category(c) in ("Cf", "Mn") or ord(c) > 0x2000 for c in s)
code = {}
months = defaultdict(lambda: {"payers": set(), "txs": 0, "usd": 0.0})
for t in P.transfers(P.A["Treasury"], "toAddress"):
    tok = (t["rawContract"]["address"] or "").lower() or None
    f = t["from"].lower()
    if (tok not in KNOWN and weird(t["asset"])) or tok == f:
        continue
    if f not in code:
        code[f] = len(P.w3.eth.get_code(P.w3.to_checksum_address(f))) > 23  # 23B = EIP-7702 delegated EOA
    if code[f]:
        continue
    m = months[t["metadata"]["blockTimestamp"][:7]]
    m["payers"].add(f)
    m["txs"] += 1
    if tok in KNOWN:
        m["usd"] += (t["value"] or 0) * px[KNOWN[tok]]
write_csv(out / "fee_payers.csv", [{"month": k, "fee_payers": len(v["payers"]), "fee_txs": v["txs"]} for k, v in sorted(months.items())])
swap_rh_usd = sum(v["usd"] for v in months.values())

dep = d["deposits"]
write_csv(out / "streams.csv", [
    {"stream": "Lighter perps fees", "usd": round(LIGHTER_WITHDRAWN + LIGHTER_BALANCE, 2), "went_to": "Team wallets",
     "note": "Collector withdrew $2,599 on Oct 1 and Oct 8 and passed it to team wallets; $10 accrued since the fee cut to 2 bps on Oct 2"},
    {"stream": "Swap fees paid in meme tokens", "usd": round(MEME_SOLD_VIRTUAL * px["VIRTUAL"], 2), "went_to": "Treasury, burned",
     "note": "Sold on Aug 30 for 283 VIRTUAL, used to buy and burn 45.8K VEX"},
    {"stream": "Swap fees on Robinhood (ETH, USDG, VIRTUAL)", "usd": round(swap_rh_usd, 2), "went_to": "Treasury",
     "note": "0.25% fee on Desktop swaps, paid straight to the treasury"},
    {"stream": "Swap fees on Base", "usd": round(BASE_USD, 2), "went_to": "Treasury", "note": "Last inflow Oct 9"},
    {"stream": "Inference, converted for compute", "usd": round(d["usdg_converted_for_compute"] - 1003.0, 2), "went_to": "Ops wallet",
     "note": "Two USDG conversions on Oct 22 and 23; excludes the team's own $1,003 compute seed"},
    {"stream": "Swap fees on Ethereum", "usd": round(ETH_USD, 2), "went_to": "Treasury", "note": "Last inflow Oct 20"},
    {"stream": "Hyperliquid builder fees", "usd": 0, "went_to": "", "note": "Builder rewards on the treasury address: 0"},
])

write_csv(out / "depositors.csv", [
    {"wallet": r["user"][:6] + "…" + r["user"][-4:], "usd": round(r["usd"], 2), "deposits": r["n"], "first": r["first"][:10],
     "kind": "Team or recycled" if r["recycled"] else "Outside"} for r in dep["by_user"]])

write_csv(out / "inference.csv", [
    {"item": "Deposited, all wallets", "usd": round(dep["total_usd"], 2)},
    {"item": "From team or recycled wallets", "usd": round(dep["total_usd"] - dep["external_usd"], 2)},
    {"item": "From outside wallets", "usd": round(dep["external_usd"], 2)},
    {"item": "Converted to USDG for compute (usage)", "usd": round(d["usdg_converted_for_compute"] - 1003.0, 2)},
    {"item": "Burned from usage", "usd": round(d["burns"]["from_deposits_vex"] * px["VEX"], 4)},
    {"item": "Sent to treasury from usage", "usd": round(d["treasury"]["from_deposits_usd"], 2)},
])

m = d["vex_market"]
write_csv(out / "snapshot.csv", [{
    "generated_utc": d["generated"], "block": d["block"], "vex_usd": px["VEX"], "fdv_usd": m["fdv"],
    "liquidity_usd": round(m["liquidity_usd"]), "volume_24h_usd": round(m["vol24h_usd"]),
    "burned_vex": round(d["burns"]["vex"]), "burned_pct_supply": round(d["burns"]["vex"] / 1e9 * 100, 3),
    "last_burn": d["burns"]["last"][:10], "outside_depositors": dep["external"]["users"],
    "last_deposit": dep["last"][:10]}])

# GitHub release downloads, read 2026-11-11 (installers only; latest.yml = auto-update checks)
write_csv(out / "downloads.csv", [
    {"release": r, "date": dt, "windows": w, "macos": m_, "linux": l, "update_checks": u} for r, dt, w, m_, l, u in [
        ("v0.4.3", "2026-10-25", 853, 858, 843, 16452), ("v0.4.2", "2026-10-23", 102, 106, 103, 2039),
        ("v0.4.1", "2026-10-20", 169, 166, 158, 3345), ("v0.4.0", "2026-10-13", 325, 320, 316, 10322),
        ("v0.3.1", "2026-10-10", 141, 140, 134, 6138), ("v0.2.14", "2026-09-24", 823, 756, 753, 40116)]])
print("ok", sorted(p.name for p in out.iterdir()))
