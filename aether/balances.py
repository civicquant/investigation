"""Treasury's current holdings per token it has ever received, and the buyback reserve for each.
Run from repo root: python -m aether.balances"""
from aether.project import P
from common.chain import pad

T = P.A["Treasury"]
rows = P.transfers(T, "toAddress")
sym = {x["rawContract"]["address"]: x["asset"] for x in rows if x["rawContract"]["address"]}
print(f"native HYPE {P.w3.eth.get_balance(T) / 1e18:.6f}")
for t, s in sorted(sym.items(), key=lambda x: x[1] or ""):
    d = P.view(t, "decimals()")
    bal = P.view(t, "balanceOf(address)", pad(T))
    res = P.view(T, "buybackReserve(address)", pad(t))
    if None in (d, bal, res):
        print(f"{s:<10} {t} call reverted")
        continue
    if bal or res:
        print(f"{s or '?':<10} {t} held={bal / 10**d:>18.6f} buybackReserve={res / 10**d:>18.6f}")
