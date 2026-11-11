"""Treasury's current holdings per token it has ever received, and the buyback reserve for each."""
from rpc import w3, A, sel
from trace import transfers

T = A["Treasury"]
pad = lambda a: a[2:].lower().rjust(64, "0")
u = lambda b: int.from_bytes(b, "big")

rows = transfers(T, "toAddress")
sym = {x["rawContract"]["address"]: x["asset"] for x in rows if x["rawContract"]["address"]}
print(f"native HYPE {w3.eth.get_balance(T) / 1e18:.6f}")
for t, s in sorted(sym.items(), key=lambda x: x[1] or ""):
    t = w3.to_checksum_address(t)
    try:
        d = u(w3.eth.call({"to": t, "data": "0x313ce567"}))
        bal = u(w3.eth.call({"to": t, "data": "0x70a08231" + pad(T)}))
        res = u(w3.eth.call({"to": T, "data": "0x" + sel("buybackReserve(address)") + pad(t)}))
    except Exception as e:
        print(f"{s:<10} {t} error {e}")
        continue
    if bal or res:
        print(f"{s or '?':<10} {t} held={bal / 10**d:>18.6f} buybackReserve={res / 10**d:>18.6f}")
