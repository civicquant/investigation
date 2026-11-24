"""aether/data.json -> CSVs uploaded to the dashboard. Run from repo root: python -m aether.build_csv"""
import json
from pathlib import Path

from common.chain import write_csv

root = Path(__file__).parent
d = json.loads((root / "data.json").read_text())
out = root / "dashboard"
t, app, px = d["treasury"], d["app"], d["hype_usd"]
src = t["hype_in_by_source"]
take = sum(v for k, v in src.items() if k != "Token conversions")
minted = sum(v["minted"] for v in d["aether_nfts"].values())
open_ = sum(v["open"] for v in d["aether_nfts"].values())


def write(name, rows):
    write_csv(out / name, rows)


write("compare.csv", [
    {"metric": "Positions", "app_elysium_wide": app["positions"]["total"], "aether_only": minted,
     "aether_note": f"NFTs ever minted by ShapeManager + ShapeManagerV4 ({open_} still open)"},
    {"metric": "Fees generated (HYPE)", "app_elysium_wide": app["feesHype"]["total"],
     "aether_only": round(t["implied_gross_position_fees_hype"], 3),
     "aether_note": f"LP fees collected through Aether positions, implied from the 5% fee the treasury received in HYPE and other tokens (other tokens at today's prices; {len(t['unpriced_fee_tokens'])} unpriced)"},
    {"metric": "Fees last 24h (HYPE)", "app_elysium_wide": app["feesHype"]["last24h"],
     "aether_only": round((t["hype_in_last24h"].get("V3 positions", 0) + t["hype_in_last24h"].get("V4 positions", 0) + t["token_fees_hype_last24h"]) / 0.05, 3),
     "aether_note": "Same method, last 24 hours"},
    {"metric": "LP fees after Aether's cut (USD)", "app_elysium_wide": round(app["feesHype"]["total"] * px),
     "aether_only": round(t["implied_gross_position_fees_hype"] * 0.95 * px),
     "aether_note": "Same fees in dollars at today's HYPE price, minus Aether's 5%; comparable to the Analytics page's 'Fees paid to liquidity providers'"},
    {"metric": "Swap volume (HYPE)", "app_elysium_wide": round(app["volumeHype"]["v3"] + app["volumeHype"]["v4"]),
     "aether_only": round(t["implied_swap_volume_hype"], 1),
     "aether_note": "Implied from the 0.25% swap fee the treasury received"},
    {"metric": "Pools", "app_elysium_wide": app["pools"], "aether_only": "",
     "aether_note": "Aether has no pools of its own; it deposits into other DEXes' pools"},
])

write("treasury.csv", [
    {"item": "From V3 positions (5% fee)", "hype": round(src.get("V3 positions", 0), 4), "kind": "in"},
    {"item": "From V4 positions (5% fee)", "hype": round(src.get("V4 positions", 0), 4), "kind": "in"},
    {"item": "From swaps (0.25% fee)", "hype": round(src.get("Swaps", 0), 4), "kind": "in"},
    {"item": "Total HYPE fees received", "hype": round(take, 4), "kind": "total"},
    {"item": "Fees paid in other tokens (HYPE value today)", "hype": round(sum(t["token_fees_hype_by_source"].values()), 4), "kind": "in"},
    {"item": "All fees received, in HYPE", "hype": round(take + sum(t["token_fees_hype_by_source"].values()), 4), "kind": "total"},
    {"item": "From selling non-HYPE fee tokens", "hype": round(src.get("Token conversions", 0), 4), "kind": "in"},
    {"item": "Sent to stakers", "hype": round(t["to_staking_whype"], 4), "kind": "out"},
    {"item": "Buyback reserve (unspent)", "hype": round(t["buyback_reserve_whype"], 4), "kind": "held"},
    {"item": "AETHER burned", "hype": t["total_burned"], "kind": "out"},
])

write("treasury_daily.csv", [
    {"day": day, "v3_positions": round(v.get("V3 positions", 0), 4), "v4_positions": round(v.get("V4 positions", 0), 4),
     "swaps": round(v.get("Swaps", 0), 4)} for day, v in t["hype_in_by_day"].items()])

write("top_pools.csv", [{**p, "fees_hype": round(p["fees_usd"] / px, 2)} for p in d["top_pools_24h"]])

write("snapshot.csv", [{"generated_utc": d["generated"], "block": d["block"], "hype_usd": px,
                        "treasury_first_fee_utc": t["first_inflow"], "non_hype_tokens_in_treasury": t["non_hype_tokens_received"],
                        "aether_fees_received_hype": round(take, 4), "app_fees_hype": app["feesHype"]["total"]}])
print("ok", [p.name for p in out.iterdir()])
