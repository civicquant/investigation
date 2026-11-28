"""Which known functions each project contract exposes, and what the no-arg views return. Usage: python probe.py <project>"""
import sys

from common.chain import load, sel, sig_names

CANDIDATES = """owner() pendingOwner() treasury() feeRecipient() feeBps() fee() protocolFee() performanceFee()
protocolFeeBps() swapFeeBps() paused() depositsPaused() weth() WETH() whype() WHYPE() wrappedNative()
staking() stakingContract() stakersBps() stakerShareBps() stakersShare() buybackReserve(address) reserve(address)
buybackReserves(address) totalBurned() aether() AETHER() token() router() swapRouter() pendingRouter()
distribute(address) distribute() split(address) distribute(address[]) withdrawReserve(address,uint256,address)
withdrawBuyback(address,uint256,address) renounceWithdraw() withdrawRenounced() canWithdrawReserve()
buyback(address,uint256,uint256,bytes) totalSupply() name() symbol() rewardToken() rewardRate()
periodFinish() totalWeight() totalStaked() notifyRewardAmount(uint256) collect(uint256) rescue(address,uint256,address)
sweep(address,address,uint256) withdraw(address,uint256,address) setTreasury(address)""".split()

P = load(sys.argv[1])
w3 = P.w3
print("chainId", w3.eth.chain_id, "block", w3.eth.block_number)
for name, addr in P.A.items():
    code = w3.eth.get_code(addr)
    print(f"\n== {name} {addr} code={len(code)}B native={w3.eth.get_balance(addr)/1e18:.4f}")
    if not code:
        continue
    have = P.selectors(addr)
    hits = [c for c in CANDIDATES if sel(c) in have]
    print("  matched:", " ".join(hits))
    rest = sorted(have - {sel(c) for c in hits})
    print(f"  unmatched selectors: {len(rest)}")
    for h, names in sig_names(rest).items():
        print(f"    {h} {' | '.join(names[:3]) or '?'}")
    for c in hits:
        if c.endswith("()"):
            r = P.call(addr, c)
            if r is not None and len(r) == 32:
                v = int.from_bytes(r, "big")
                print(f"  {c} = {('0x'+r[12:].hex()) if v >> 160 == 0 and v > 2**64 else v}")
