"""Raw pulls for the Orbio dashboard, all cached in orbio/cache/. Run by refresh.py; safe to rerun (only new data is read).
- CREDIT transfers (all), USDG to/from Exchange, ORBIO to/from Staking: alchemy_getAssetTransfers, re-pulled from the last cached block.
- A trimmed receipt for every tx that moved CREDIT: sender, called contract, CREDIT events and DEX Swap events. Receipts never change.
- agentOf(id) for every launched agent (AgentVault), via Multicall3."""
import json
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from eth_abi import decode, encode
from web3 import Web3

from common.chain import sel
from orbio.project import MULTICALL3, P

A = P.A
T = lambda s: "0x" + Web3.keccak(text=s).hex().removeprefix("0x")
TOPICS = {
    T("Activated(uint256,address,bytes32,uint256)"): "activated",
    T("ActivationFeeCharged(uint256,uint256)"): "actfee",
    T("Swap(address,address,int256,int256,uint160,uint128,int24)"): "swap",  # Uniswap v3
    T("Swap(bytes32,address,int128,int128,uint160,uint128,int24,uint24)"): "swap",  # Uniswap v4
}


def transfers(name, **params):
    """Incremental: keeps the cached list and re-reads from its last block (dedup on uniqueId)."""
    f = P.cache / f"{name}.json"
    old = json.loads(f.read_text()) if f.exists() else []
    start = hex(int(old[-1]["blockNum"], 16)) if old else "0x0"
    new = P.asset_transfers(fromBlock=start, category=["erc20"], **params)
    seen = {t["uniqueId"] for t in old}
    out = old + [t for t in new if t["uniqueId"] not in seen]
    f.write_text(json.dumps(out))
    return out


def _receipts(hashes):
    body = json.dumps([{"jsonrpc": "2.0", "id": i, "method": "eth_getTransactionReceipt", "params": [h]}
                       for i, h in enumerate(hashes)]).encode()
    for wait in (1, 2, 4, 8, 15, 30, 60, 60):  # free-tier Alchemy answers 429 when pushed
        try:
            r = json.loads(urllib.request.urlopen(urllib.request.Request(P.url, body, {"Content-Type": "application/json"}), timeout=120).read())
            if isinstance(r, list) and all("result" in x and x["result"] for x in r):
                return [x["result"] for x in sorted(r, key=lambda x: x["id"])]
        except Exception:
            pass
        __import__("time").sleep(wait)
    raise RuntimeError("receipt batch failed")


def trim(r):
    logs = []
    for l in r["logs"]:
        kind = TOPICS.get(l["topics"][0] if l["topics"] else None)
        if kind:
            logs.append({"kind": kind, "addr": l["address"].lower(), "topics": l["topics"], "data": l["data"]})
    return {"from": r["from"].lower(), "to": (r["to"] or "").lower(), "status": int(r["status"], 16), "logs": logs}


def receipts(hashes):
    f = P.cache / "receipts.json"
    cache = json.loads(f.read_text()) if f.exists() else {}
    todo = sorted(set(hashes) - set(cache))
    print(f"receipts: {len(cache)} cached, {len(todo)} to read")
    chunks = [todo[i:i + 10] for i in range(0, len(todo), 10)]
    with ThreadPoolExecutor(2) as ex:
        for n, (ch, rs) in enumerate(zip(chunks, ex.map(_receipts, chunks))):
            cache.update({h: trim(r) for h, r in zip(ch, rs)})
            if n % 200 == 0:
                f.write_text(json.dumps(cache))
                print(" ", len(cache))
    f.write_text(json.dumps(cache))
    return cache


def multicall(calls):
    data = sel("aggregate3((address,bool,bytes)[])") + encode(["(address,bool,bytes)[]"], [[(t, True, d) for t, d in calls]]).hex()
    raw = P.rpc("eth_call", [{"to": MULTICALL3, "data": "0x" + data}, "latest"])
    return [d if ok else None for ok, d in decode(["(bool,bytes)[]"], bytes.fromhex(raw[2:]))[0]]


def agents():
    """agentOf(id) words used: 0 token, 2 agent wallet, 5 launch time. Meaning inferred from values (see README)."""
    f = P.cache / "agents.json"
    cache = json.loads(f.read_text()) if f.exists() else {}
    n = P.view(A["AgentVault"], "nextAgentId()")
    todo = [i for i in range(1, n) if str(i) not in cache]
    for k in range(0, len(todo), 300):
        ids = todo[k:k + 300]
        res = multicall([(A["AgentVault"], bytes.fromhex(sel("agentOf(uint256)") + i.to_bytes(32, "big").hex())) for i in ids])
        for i, r in zip(ids, res):
            w = [r[j:j + 32] for j in range(0, len(r), 32)] if r else []
            if len(w) > 5:
                cache[str(i)] = {"token": "0x" + w[0][-20:].hex(), "wallet": "0x" + w[2][-20:].hex(),
                                 "launched": int.from_bytes(w[5], "big")}
    f.write_text(json.dumps(cache))
    return cache


def run():
    credit = transfers("credit", contractAddresses=[A["CREDIT"]])
    usdg_in = transfers("ex_usdg_in", toAddress=A["Exchange"], contractAddresses=[A["USDG"]])
    usdg_out = transfers("ex_usdg_out", fromAddress=A["Exchange"], contractAddresses=[A["USDG"]])
    orbio_in = transfers("stk_orbio_in", toAddress=A["Staking"], contractAddresses=[A["ORBIO"]])
    orbio_out = transfers("stk_orbio_out", fromAddress=A["Staking"], contractAddresses=[A["ORBIO"]])
    rc = receipts({t["hash"] for t in credit})
    ag = agents()
    return dict(credit=credit, usdg_in=usdg_in, usdg_out=usdg_out, orbio_in=orbio_in, orbio_out=orbio_out, rc=rc, agents=ag)


if __name__ == "__main__":
    d = run()
    print({k: len(v) for k, v in d.items()})
