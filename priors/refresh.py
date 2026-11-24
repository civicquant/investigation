"""One-command refresh for the Priors dashboard: python -m priors.refresh
Reads every loan from CreditPoolV2.getLoan (via Multicall3, cached; only open/new loans re-read), the pool's accounting
state, and USDG/PRIORS transfers of the revenue contracts. Writes priors/data.json and priors/dashboard/*.csv.
Only contract state and transfers: no wallet labels beyond the deployments file."""
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone

from eth_abi import decode, encode

from common.chain import sel, write_csv
from priors.project import MULTICALL3, NAMED_BACKERS, P

A = P.A
POOL = A["Pool"]
now = datetime.now(timezone.utc)
FIELDS = ["agent", "sponsor", "principal", "fee", "sponsorCut", "reserveCut", "premium", "owner",
          "issuedAt", "dueAt", "defaultableAt", "minScoreTerm", "closedAt", "status"]
STATUS = {1: "active", 2: "repaid", 3: "defaulted"}


def multicall(calls):
    """calls: [(target, calldata bytes)] -> [bytes|None] via Multicall3.aggregate3(allowFailure=true)."""
    data = sel("aggregate3((address,bool,bytes)[])") + encode(["(address,bool,bytes)[]"], [[(t, True, d) for t, d in calls]]).hex()
    raw = P.rpc("eth_call", [{"to": MULTICALL3, "data": "0x" + data}, "latest"])
    return [d if ok else None for ok, d in decode(["(bool,bytes)[]"], bytes.fromhex(raw[2:]))[0]]


def loans():
    f = P.cache / "loans.json"
    cache = json.loads(f.read_text()) if f.exists() else {}
    n = P.view(POOL, "loanCount()")
    todo = [i for i in range(1, n) if str(i) not in cache or cache[str(i)]["status"] == 1]
    print(f"{n - 1} loans, reading {len(todo)}")
    for k in range(0, len(todo), 400):
        ids = todo[k:k + 400]
        res = multicall([(POOL, bytes.fromhex(sel("getLoan(uint256)") + i.to_bytes(32, "big").hex())) for i in ids])
        for i, r in zip(ids, res):
            w = decode(["uint256"] * 7 + ["address"] + ["uint64"] * 5 + ["uint8"], r)
            cache[str(i)] = dict(zip(FIELDS, w))
        if k % 8000 == 0:
            f.write_text(json.dumps(cache))
            print(" ", k + len(ids))
    f.write_text(json.dumps(cache))
    return n - 1, [dict(id=int(i), **v) for i, v in cache.items() if int(i) < n]


count, L = loans()
day = lambda ts: datetime.fromtimestamp(ts, timezone.utc).date().isoformat()
usd = lambda x: x / 1e6
for l in L:
    l["lenders"] = l["fee"] - l["premium"] - l["sponsorCut"] - l["reserveCut"]
    l["held"] = l["closedAt"] - l["issuedAt"] if l["closedAt"] else None
    l["at_min"] = l["status"] == 2 and l["held"] >= l["minScoreTerm"]  # repaid after the minimum scoring hold
repaid = [l for l in L if l["status"] == 2]

# --- pool accounting (contract state) ---
st = {s: P.view(POOL, s + "()") for s in ("totalAssets", "poolLiquidity", "totalPrincipalOut", "reserve", "totalFeesEarned",
                                          "unclaimedSponsorFees", "totalSlashed", "totalBadDebt", "totalShares")}

# --- daily, by issue date ---
d = defaultdict(lambda: Counter())
agents_d, owners_d = defaultdict(set), defaultdict(set)
for l in L:
    k = day(l["issuedAt"])
    c = d[k]
    c["loans"] += 1; c["principal"] += l["principal"]; c["fee"] += l["fee"]
    c["lenders"] += l["lenders"]; c["backer"] += l["sponsorCut"] + l["premium"]; c["reserve"] += l["reserveCut"]
    c[STATUS.get(l["status"], "other")] += 1; c["qualifying"] += l["at_min"]
    agents_d[k].add(l["agent"]); owners_d[k].add(l["owner"])
daily = [{"date": k, "loans": c["loans"], "principal_usd": round(usd(c["principal"]), 2), "fees_usd": round(usd(c["fee"]), 4),
          "to_lenders_usd": round(usd(c["lenders"]), 4), "to_backers_usd": round(usd(c["backer"]), 4),
          "to_reserve_usd": round(usd(c["reserve"]), 4), "repaid": c["repaid"], "defaulted": c["defaulted"], "active": c["active"],
          "repaid_qualifying": c["qualifying"], "agents": len(agents_d[k]), "owners": len(owners_d[k])} for k, c in sorted(d.items())]

# --- hold time of repaid loans, relative to each loan's minimum scoring hold ---
# exact minutes held (closedAt - issuedAt, floored): the 10 most common, then everything else
hm = Counter(l["held"] // 60 for l in repaid)
hold = [{"minutes_held": str(m), "loans": v, "pct_of_repaid": round(100 * v / len(repaid), 2)} for m, v in hm.most_common(10)]
rest = len(repaid) - sum(r["loans"] for r in hold)
hold.append({"minutes_held": "all other durations", "loans": rest, "pct_of_repaid": round(100 * rest / len(repaid), 2)})
mins = Counter(l["minScoreTerm"] // 3600 for l in L)
qualifying = sum(l["held"] >= l["minScoreTerm"] for l in repaid)
pa = Counter(l["agent"] for l in L)
def lpa_bucket(n):
    for lim, name in ((10, "1-10"), (100, "11-100"), (300, "101-300"), (500, "301-500")):
        if n <= lim: return name
    return "over 500"
lb = defaultdict(lambda: [0, 0])
for n in pa.values():
    lb[lpa_bucket(n)][0] += 1; lb[lpa_bucket(n)][1] += n
agents_hist = [{"loans_per_agent": k, "agents": lb[k][0], "loans": lb[k][1], "pct_of_loans": round(100 * lb[k][1] / len(L), 2)}
               for k in ("1-10", "11-100", "101-300", "301-500", "over 500") if k in lb]

# --- size and term ---
def size_bucket(p):
    for lim, name in ((5e6, "$5"), (10e6, "$5-10"), (25e6, "$10-25"), (100e6, "$25-100"), (500e6, "$100-500")):
        if p <= lim: return name
    return "over $500"
order = ["$5", "$5-10", "$10-25", "$25-100", "$100-500", "over $500"]
sb = Counter(size_bucket(l["principal"]) for l in L)
tb = Counter(round((l["dueAt"] - l["issuedAt"]) / 86400) for l in L)
sizes = [{"kind": "principal", "bucket": b, "loans": sb[b]} for b in order if sb[b]] + \
        [{"kind": "term_days", "bucket": str(t), "loans": v} for t, v in sorted(tb.items())]

# --- backers ---
bk = defaultdict(lambda: {"loans": 0, "principal": 0, "fees": 0, "backer_fees": 0, "agents": set(), "at_min": 0, "defaults": 0})
for l in L:
    b = bk[l["sponsor"]]
    b["loans"] += 1; b["principal"] += l["principal"]; b["fees"] += l["fee"]; b["backer_fees"] += l["sponsorCut"] + l["premium"]
    b["agents"].add(l["agent"]); b["at_min"] += l["at_min"]; b["defaults"] += l["status"] == 3
backers = sorted(({"backer_id": k, "named_as": NAMED_BACKERS.get(k, "not named in deployments"), "loans": v["loans"],
                   "pct_of_loans": round(100 * v["loans"] / len(L), 2), "agents": len(v["agents"]),
                   "principal_usd": round(usd(v["principal"]), 2), "fees_usd": round(usd(v["fees"]), 2),
                   "backer_fees_usd": round(usd(v["backer_fees"]), 2), "repaid_qualifying": v["at_min"], "defaults": v["defaults"]}
                  for k, v in bk.items()), key=lambda r: -r["loans"])

# --- owners: how many agents each owner address borrowed through ---
ow = defaultdict(lambda: {"agents": set(), "loans": 0, "fees": 0})
for l in L:
    o = ow[l["owner"].lower()]
    o["agents"].add(l["agent"]); o["loans"] += 1; o["fees"] += l["fee"]
apo = Counter(len(v["agents"]) for v in ow.values())
def apo_bucket(n):
    return "1" if n == 1 else "2-5" if n <= 5 else "6-20" if n <= 20 else "21-100" if n <= 100 else "over 100"
ab = defaultdict(lambda: [0, 0, 0])
for v in ow.values():
    r = ab[apo_bucket(len(v["agents"]))]; r[0] += 1; r[1] += len(v["agents"]); r[2] += v["loans"]
owners_hist = [{"agents_per_owner": k, "owners": ab[k][0], "agents": ab[k][1], "loans": ab[k][2]}
               for k in ("1", "2-5", "6-20", "21-100", "over 100") if k in ab]
top_owners = sorted(({"owner": k, "agents": len(v["agents"]), "loans": v["loans"], "fees_usd": round(usd(v["fees"]), 2)}
                     for k, v in ow.items()), key=lambda r: -r["loans"])[:25]

# --- revenue engines: USDG into the router, out to the engines; PRIORS into BuyAndBack ---
for f in P.cache.glob("*_*Address.json"):
    f.unlink()
def usdg_rows(addr, direction):
    return [t for t in P.transfers(addr, direction) if (t["rawContract"]["address"] or "").lower() == A["USDG"].lower()]
flows = []
for addr, direction, other in ((A["RevenueRouter"], "toAddress", "from"), (A["RevenueRouter"], "fromAddress", "to"),
                               (A["BuyAndBack"], "toAddress", "from"), (A["PriorsLiquidity"], "toAddress", "from")):
    agg = defaultdict(lambda: [0.0, 0, "", ""])
    for t in usdg_rows(addr, direction):
        a = agg[t[other].lower()]
        ts = t["metadata"]["blockTimestamp"][:10]
        a[0] += t["value"] or 0; a[1] += 1; a[2] = a[2] or ts; a[3] = ts
    for cp, (v, n, first, last) in agg.items():
        flows.append({"contract": P.label(addr), "direction": "in" if direction == "toAddress" else "out",
                      "counterparty": P.label(cp), "usdg": round(v, 2), "transfers": n, "first": first, "last": last})
priors_in = [t for t in P.transfers(A["BuyAndBack"], "toAddress") if (t["rawContract"]["address"] or "").lower() == A["PRIORS"].lower()]
priors_bought = sum(t["value"] or 0 for t in priors_in)

# --- snapshot ---
last30 = [l for l in L if l["issuedAt"] >= now.timestamp() - 30 * 86400]
lenders30 = sum(l["lenders"] for l in last30 if l["status"] == 2)
snapshot = [{
    "generated_utc": now.isoformat(timespec="seconds"), "block": P.w3.eth.block_number, "loans": count,
    "first_loan_utc": day(min(l["issuedAt"] for l in L)), "last_loan_utc": day(max(l["issuedAt"] for l in L)),
    "repaid": len(repaid), "defaulted": sum(l["status"] == 3 for l in L), "active": sum(l["status"] == 1 for l in L),
    "principal_lent_usd": round(usd(sum(l["principal"] for l in L)), 2),
    "fees_written_usd": round(usd(sum(l["fee"] for l in L)), 2),
    "fees_repaid_usd": round(usd(sum(l["fee"] for l in repaid)), 2),
    "fee_per_loan_usd": round(usd(sum(l["fee"] for l in L)) / len(L), 4),
    "median_principal_usd": usd(sorted(l["principal"] for l in L)[len(L) // 2]),
    "agents": len({l["agent"] for l in L}), "owners": len(ow), "backers": len(bk),
    "top2_backers_pct": round(sum(b["pct_of_loans"] for b in backers[:2]), 2),
    "repaid_qualifying_pct": round(100 * qualifying / len(repaid), 2),
    "min_score_hold_hours": ", ".join(f"{h}h x{n}" for h, n in mins.most_common()),
    "top3_hold_minutes_pct": round(sum(r["pct_of_repaid"] for r in hold[:3]), 2),
    "top3_hold_minutes": ", ".join(r["minutes_held"] for r in hold[:3]),
    "agents_over_300_loans": sum(n > 300 for n in pa.values()),
    "loans_by_agents_over_300_pct": round(100 * sum(n for n in pa.values() if n > 300) / len(L), 2),
    "tvl_usd": round(usd(st["totalAssets"]), 2), "idle_usd": round(usd(st["poolLiquidity"]), 2),
    "principal_out_usd": round(usd(st["totalPrincipalOut"]), 2), "reserve_usd": round(usd(st["reserve"]), 2),
    "lender_fees_cum_usd": round(usd(st["totalFeesEarned"]), 2), "backer_fees_unclaimed_usd": round(usd(st["unclaimedSponsorFees"]), 2),
    "slashed_usd": round(usd(st["totalSlashed"]), 2), "bad_debt_usd": round(usd(st["totalBadDebt"]), 2),
    "loans_30d": len(last30), "fees_30d_usd": round(usd(sum(l["fee"] for l in last30)), 2),
    "lender_apr_30d_pct": round(100 * usd(lenders30) * 365 / 30 / usd(st["totalAssets"]), 2),
    "router_usdg_in": round(sum(f["usdg"] for f in flows if f["contract"] == "RevenueRouter" and f["direction"] == "in"), 2),
    "buyandback_usdg_in": round(sum(f["usdg"] for f in flows if f["contract"] == "BuyAndBack"), 2),
    "liquidity_usdg_in": round(sum(f["usdg"] for f in flows if f["contract"] == "PriorsLiquidity"), 2),
    "priors_bought": round(priors_bought, 2),
}]

out = P.dir / "dashboard"
for name, rows in (("snapshot", snapshot), ("daily", daily), ("hold", hold), ("sizes", sizes), ("backers", backers[:25]),
                   ("owners_hist", owners_hist), ("agents_hist", agents_hist), ("top_owners", top_owners), ("flows", flows)):
    if rows:
        write_csv(out / f"{name}.csv", rows)
(P.dir / "data.json").write_text(json.dumps({"snapshot": snapshot[0], "pool_state_raw": st}, indent=1))
print(json.dumps(snapshot[0], indent=1))
