"""One-command refresh for the Orbio dashboard: python -m orbio.refresh
Pulls (fetch.py, cached) then writes orbio/data.json and orbio/dashboard/*.csv.
A "wallet" is the tx sender (receipt.from) unless a column says otherwise. Wash signals are patterns, not verdicts."""
import json
import statistics as stats
from collections import Counter, defaultdict
from datetime import datetime, timezone

from web3 import Web3

from common.chain import ZERO, write_csv
from orbio import fetch
from orbio.project import DEX, P

A = {k: v.lower() for k, v in P.A.items()}
N = P.names  # lowercase address -> name
D = fetch.run()
rc, now = D["rc"], datetime.now(timezone.utc)
day = lambda t: t["metadata"]["blockTimestamp"][:10]
ts = lambda t: datetime.fromisoformat(t["metadata"]["blockTimestamp"].replace("Z", "+00:00")).timestamp()
DEXA = {A[k] for k in DEX}
BRIDGE = {A["EthBridge"]: "eth", A["SolBridge"]: "sol"}
WINDOW = 24 * 3600  # round-trip window

# --- book buys: USDG into the Exchange, matched by tx to the CREDIT it released ---
usdg_buy = defaultdict(float)
for t in D["usdg_in"]:
    usdg_buy[t["hash"]] += t["value"] or 0

# --- classify every CREDIT transfer ---
ev = []  # (kind, day, time, wallet, credit, hash)
for t in D["credit"]:
    f, to, v, h = t["from"].lower(), t["to"].lower(), t["value"] or 0, t["hash"]
    r = rc.get(h, {})
    w = r.get("from", f)
    swap = any(l["kind"] == "swap" for l in r.get("logs", []))
    if f == ZERO:
        k = {A["Staking"]: "mint_staking_autolist", A["AgentVault"]: "mint_agentvault", A["Exchange"]: "mint_exchange"}.get(to)
        k = k or {A["Staking"]: "mint_staking_claim", A["AgentVault"]: "mint_agent_claim",
                  A["Exchange"]: "mint_exchange_fill"}.get(r.get("to"), "mint_other")
    elif to == ZERO:
        k = {A["Exchange"]: "activate_buy", A["AgentVault"]: "activate_agentvault"}.get(f, "activate_direct")
    elif f == A["Exchange"]:
        k = "book_buy" if h in usdg_buy else "book_return"
    elif to == A["Exchange"]:
        k = "book_autolist" if f == A["Staking"] else "book_list"
        if k == "book_list":
            w = f
    elif to in DEXA or f in DEXA:
        k = ("dex_sell" if to in DEXA else "dex_buy") if swap else "dex_liquidity"
    elif to in BRIDGE:
        k = "bridge_lock_" + BRIDGE[to]
    elif f in BRIDGE:
        k = "bridge_release_" + BRIDGE[f]
    else:
        k = "transfer"
    ev.append((k, day(t), ts(t), w, v, h))
kinds = Counter()
for e in ev:
    kinds[e[0]] += e[4]
is_act = lambda k: k.startswith("activate")
is_mint = lambda k: k.startswith("mint")

# activation events (fee, beneficiary) from receipts
act_fee, benef = defaultdict(float), defaultdict(set)
for h in {e[5] for e in ev if is_act(e[0])}:
    for l in rc[h]["logs"]:
        if l["addr"] != A["CREDIT"]:
            continue
        if l["kind"] == "actfee":
            act_fee[h] += int(l["data"], 16) / 1e6
        elif l["kind"] == "activated":
            benef[h].add("0x" + l["topics"][3][-40:])
fee_day = defaultdict(float)
for h, v in act_fee.items():
    fee_day[next(e[1] for e in ev if e[5] == h)] += v

# book fee: USDG swept to the fee recipient (+ unswept feeUsdg on the contract)
sweep_day, proceeds_day, payout_day = defaultdict(float), defaultdict(float), defaultdict(float)
for t in D["usdg_out"]:
    to = t["to"].lower()
    bucket = sweep_day if to == A["ExchangeFeeRecipient"] else payout_day if to == A["Payout"] else proceeds_day
    bucket[day(t)] += t["value"] or 0
unswept = P.call(P.A["Exchange"], "feeUsdg()")
unswept = int.from_bytes(unswept[:32], "big") / 1e6 if unswept else 0

# per-tx book buys: buyer, USDG, CREDIT out (to wallet or burned)
buy_credit = defaultdict(float)
for k, d_, t_, w, v, h in ev:
    if k in ("book_buy", "activate_buy") or (k == "mint_exchange_fill" and h in usdg_buy):  # fills of protocol-funded asks mint to the buyer
        buy_credit[h] += v
first_ts = {}
for t in D["usdg_in"]:
    first_ts.setdefault(t["hash"], (day(t), ts(t), t["from"].lower()))

# --- daily ---
cols = ["activated", "activations", "act_fee", "book_usdg", "book_credit", "book_buys", "listed_wallets", "autolisted",
        "minted_staking", "minted_agents", "minted_exchange", "minted_other", "dex_buy", "dex_sell", "dex_swaps", "bridge_lock_eth",
        "bridge_release_eth", "bridge_lock_sol", "bridge_release_sol", "book_fee_swept", "proceeds_usdg", "payout_usdg",
        "orbio_staked_in", "orbio_staked_out", "agents_launched"]
dd = defaultdict(lambda: dict.fromkeys(cols, 0.0))
sets = defaultdict(lambda: defaultdict(set))
for k, d_, t_, w, v, h in ev:
    r = dd[d_]
    if is_act(k):
        r["activated"] += v; r["activations"] += 1; sets[d_]["activators"].add(w)
    elif k == "book_list":
        r["listed_wallets"] += v
    elif k == "book_autolist":
        r["autolisted"] += v
    elif k in ("mint_staking_autolist", "mint_staking_claim"):
        r["minted_staking"] += v
    elif k in ("mint_agentvault", "mint_agent_claim"):
        r["minted_agents"] += v
    elif k in ("mint_exchange", "mint_exchange_fill"):
        r["minted_exchange"] += v
    elif is_mint(k):
        r["minted_other"] += v
    elif k in ("dex_buy", "dex_sell"):
        r[k] += v; sets[d_]["dex_tx"].add(h); sets[d_]["dex_traders"].add(w)
    elif k.startswith("bridge"):
        r[k] += v
for h, usdg in usdg_buy.items():
    d_, _, b = first_ts[h]
    dd[d_]["book_usdg"] += usdg; dd[d_]["book_credit"] += buy_credit[h]; dd[d_]["book_buys"] += 1; sets[d_]["buyers"].add(b)
for src, col in ((fee_day, "act_fee"), (sweep_day, "book_fee_swept"), (proceeds_day, "proceeds_usdg"), (payout_day, "payout_usdg")):
    for d_, v in src.items():
        dd[d_][col] += v
for t in D["orbio_in"]:
    dd[day(t)]["orbio_staked_in"] += t["value"] or 0
for t in D["orbio_out"]:
    dd[day(t)]["orbio_staked_out"] += t["value"] or 0
for a in D["agents"].values():
    if a["launched"]:
        dd[datetime.fromtimestamp(a["launched"], timezone.utc).date().isoformat()]["agents_launched"] += 1

daily, cum = [], Counter()
for d_ in sorted(dd):
    r = dd[d_]
    r["dex_swaps"] = len(sets[d_]["dex_tx"])
    minted = r["minted_staking"] + r["minted_agents"] + r["minted_exchange"] + r["minted_other"]
    trade = r["book_credit"] + r["dex_buy"] + r["dex_sell"]
    cum.update(minted=minted, activated=r["activated"], staked=r["orbio_staked_in"] - r["orbio_staked_out"])
    daily.append({"date": d_, **{c: round(v, 2) for c, v in r.items()},
                  "activators": len(sets[d_]["activators"]), "book_buyers": len(sets[d_]["buyers"]),
                  "dex_traders": len(sets[d_]["dex_traders"]), "minted": round(minted, 2),
                  "book_avg_price": round(r["book_usdg"] / r["book_credit"], 4) if r["book_credit"] else None,
                  "protocol_fees_usd": round(r["act_fee"] + r["book_fee_swept"], 2),
                  "trade_credit": round(trade, 2),
                  "trade_per_activated": round(trade / r["activated"], 2) if r["activated"] else None,
                  "minted_cum": round(cum["minted"], 2), "activated_cum": round(cum["activated"], 2),
                  "orbio_staked_cum": round(cum["staked"], 0)})

# --- per wallet (tx sender) ---
W = defaultdict(lambda: {"book_bought": 0.0, "book_usdg": 0.0, "book_listed": 0.0, "dex_bought": 0.0, "dex_sold": 0.0,
                         "activated": 0.0, "acts": [], "seq": []})
for h, usdg in usdg_buy.items():
    d_, t_, b = first_ts[h]
    w = rc.get(h, {}).get("from", b)
    W[w]["book_bought"] += buy_credit[h]; W[w]["book_usdg"] += usdg; W[w]["seq"].append((t_, "book_buy", buy_credit[h]))
for k, d_, t_, w, v, h in ev:
    x = W[w]
    if is_act(k):
        x["activated"] += v; x["acts"].append((t_, round(v, 2)))
    elif k == "book_list":
        x["book_listed"] += v; x["seq"].append((t_, "book_list", v))
    elif k == "dex_buy":
        x["dex_bought"] += v; x["seq"].append((t_, "dex_buy", v))
    elif k == "dex_sell":
        x["dex_sold"] += v; x["seq"].append((t_, "dex_sell", v))


def round_trip(seq):
    """CREDIT a wallet bought on the book and sold on the DEX within WINDOW (greedy, oldest first). Both legs executed;
    book listings aren't counted since many are cancelled and relisted."""
    q, out = [], 0.0
    for t_, kind, v in sorted(seq):
        if kind == "book_buy":
            q.append([t_, v])
            continue
        if kind != "dex_sell":
            continue
        while q and v > 0:
            if t_ - q[0][0] > WINDOW:
                q.pop(0); continue
            m = min(v, q[0][1]); out += m; v -= m; q[0][1] -= m
            if q[0][1] <= 1e-9:
                q.pop(0)
    return out


def rhythm(acts):
    """(share of activations at the wallet's most common amount, coefficient of variation of gaps between them)."""
    if len(acts) < 10:
        return None, None
    acts = sorted(acts)
    modal = Counter(a for _, a in acts).most_common(1)[0][1] / len(acts)
    gaps = [b[0] - a[0] for a, b in zip(acts, acts[1:])]
    cv = stats.pstdev(gaps) / stats.mean(gaps) if stats.mean(gaps) else 0
    return round(modal, 2), round(cv, 2)


wallets = []
for w, x in W.items():
    bought = x["book_bought"] + x["dex_bought"]
    modal, cv = rhythm(x["acts"])
    rt = round_trip(x["seq"])
    signals = [s for s, ok in (("buys and lists on book", x["book_bought"] > 0 and x["book_listed"] > 0),
                               ("buys on book, sells on DEX within 24h", rt > 0),
                               ("same-size activations", modal is not None and modal >= 0.5),
                               ("clockwork activations", cv is not None and cv < 0.25),
                               ("buys, never activates", bought > 0 and x["activated"] == 0)) if ok]
    wallets.append({"wallet": w, "book_bought": round(x["book_bought"], 2), "book_usdg": round(x["book_usdg"], 2),
                    "book_listed": round(x["book_listed"], 2), "dex_bought": round(x["dex_bought"], 2),
                    "dex_sold": round(x["dex_sold"], 2), "activated": round(x["activated"], 2),
                    "activations": len(x["acts"]),
                    "activated_pct_of_bought": round(100 * x["activated"] / bought, 1) if bought else None,
                    "round_trip_credit": round(rt, 2), "modal_amount_share": modal, "gap_cv": cv,
                    "signals": "; ".join(signals)})
act_w = [x for x in wallets if x["activated"]]
buyers = [x for x in wallets if x["book_bought"]]
dexw = [x for x in wallets if x["dex_bought"] + x["dex_sold"]]
tot = lambda rows, f: sum(f(x) for x in rows) or 1


def conc(name, rows, f):
    v = sorted((f(x) for x in rows), reverse=True)
    s, half, n = sum(v) or 1, 0, 0
    for n, y in enumerate(v, 1):
        half += y
        if half >= s / 2:
            break
    return {"activity": name, "wallets": len(v), "total_credit": round(sum(v), 2), "top1_pct": round(100 * v[0] / s, 1) if v else 0,
            "top10_pct": round(100 * sum(v[:10]) / s, 1), "wallets_for_half": n}


concentration = [conc("Book buys", buyers, lambda x: x["book_bought"]),
                 conc("Book listings (wallets)", [x for x in wallets if x["book_listed"]], lambda x: x["book_listed"]),
                 conc("DEX swaps", dexw, lambda x: x["dex_bought"] + x["dex_sold"]),
                 conc("Activations", act_w, lambda x: x["activated"])]

# overlap of wallet sets
roles = (("book buyer", lambda x: x["book_bought"] > 0), ("book seller", lambda x: x["book_listed"] > 0),
         ("DEX trader", lambda x: x["dex_bought"] + x["dex_sold"] > 0), ("activator", lambda x: x["activated"] > 0))
ov = defaultdict(lambda: [0, 0.0, 0.0, 0.0])
for x in wallets:
    key = " + ".join(n for n, f in roles if f(x))
    if key:
        o = ov[key]; o[0] += 1; o[1] += x["book_bought"]; o[2] += x["dex_bought"] + x["dex_sold"]; o[3] += x["activated"]
overlap = sorted(({"roles": k, "wallets": v[0], "book_bought": round(v[1], 2), "dex_volume": round(v[2], 2),
                   "activated": round(v[3], 2)} for k, v in ov.items()), key=lambda r: -r["wallets"])

# buy -> activate conversion buckets (wallets that bought on book or DEX)
def cb(p):
    return "0%" if p == 0 else "1-25%" if p <= 25 else "25-75%" if p <= 75 else "75-100%" if p <= 100 else "over 100%"
cvb = defaultdict(lambda: [0, 0.0, 0.0])
for x in wallets:
    if x["activated_pct_of_bought"] is not None:
        c = cvb[cb(x["activated_pct_of_bought"])]; c[0] += 1; c[1] += x["book_bought"] + x["dex_bought"]; c[2] += x["activated"]
conversion = [{"activated_of_bought": k, "wallets": cvb[k][0], "credit_bought": round(cvb[k][1], 2), "credit_activated": round(cvb[k][2], 2)}
              for k in ("0%", "1-25%", "25-75%", "75-100%", "over 100%") if k in cvb]

top_wallets = sorted(wallets, key=lambda x: -(x["book_bought"] + x["dex_bought"] + x["dex_sold"] + x["activated"]))[:30]
bots = sorted((x for x in act_w if x["modal_amount_share"] is not None), key=lambda x: -x["activations"])[:20]

# --- counterparties: who CREDIT moves through (all transfers), labelled ---
cp = defaultdict(lambda: [0.0, 0])
for t in D["credit"]:
    for a in (t["from"].lower(), t["to"].lower()):
        if a != ZERO:
            cp[a][0] += t["value"] or 0; cp[a][1] += 1
counterparties = []
for a, (v, n) in sorted(cp.items(), key=lambda x: -x[1][0])[:20]:
    if a in N:
        lab = N[a] + (" (identified from bytecode)" if N[a] in DEX or N[a] == "ExchangeFeeRecipient" else " (Orbio contracts list)")
    else:
        lab = "contract, unnamed" if len(P.w3.eth.get_code(Web3.to_checksum_address(a))) > 100 else "wallet"
    counterparties.append({"address": a, "label": lab, "credit_moved": round(v, 2), "transfers": n})

# --- agents ---
ag = D["agents"].values()
act_addrs = {w for k, d_, t_, w, v, h in ev if is_act(k)} | set().union(*benef.values())
agents_active = sum(a["wallet"] in act_addrs for a in ag)

# --- snapshot ---
dep = P.call(P.A["Exchange"], "depth()")
book_depth = int.from_bytes(dep[:32], "big") / 1e6 if dep else None
best = P.view(P.A["Exchange"], "bestPrice()")
s = lambda key: sum(r[key] for r in daily)
since30 = (now.timestamp() - 30 * 86400)
d30 = [r for r in daily if r["date"] >= datetime.fromtimestamp(since30, timezone.utc).date().isoformat()]
bought_all = sum(x["book_bought"] + x["dex_bought"] for x in wallets)
self_w = [x for x in buyers if x["book_listed"] > 0]
snapshot = [{
    "generated_utc": now.isoformat(timespec="seconds"), "block": P.w3.eth.block_number, "first_day": daily[0]["date"],
    "credit_supply": round(P.view(P.A["CREDIT"], "totalSupply()") / 1e6, 2),
    "book_depth_credit": round(book_depth, 2), "best_ask_usdg": best / 10000 if best else None,
    "book_fee_bps": P.view(P.A["Exchange"], "feeBps()"), "activation_fee_bps": P.view(P.A["CREDIT"], "activationFeeBps()"),
    "activated_credit": round(s("activated"), 2), "activations": int(s("activations")), "activators": len(act_w),
    "activated_30d": round(sum(r["activated"] for r in d30), 2),
    "activation_fees": round(s("act_fee"), 2), "book_fees_swept": round(s("book_fee_swept"), 2), "book_fees_unswept": round(unswept, 2),
    "protocol_fees": round(s("act_fee") + s("book_fee_swept") + unswept, 2),
    "protocol_fees_30d": round(sum(r["protocol_fees_usd"] for r in d30), 2),
    "book_usdg": round(s("book_usdg"), 2), "book_credit": round(s("book_credit"), 2), "book_buys": int(s("book_buys")),
    "book_buyers": len(buyers), "book_avg_price": round(s("book_usdg") / s("book_credit"), 4),
    "dex_volume_credit": round(s("dex_buy") + s("dex_sell"), 2), "dex_swaps": int(s("dex_swaps")), "dex_traders": len(dexw),
    "minted": round(s("minted"), 2), "minted_staking": round(s("minted_staking"), 2), "minted_agents": round(s("minted_agents"), 2),
    "minted_exchange": round(s("minted_exchange"), 2), "minted_other": round(s("minted_other"), 2), "autolisted": round(s("autolisted"), 2), "listed_by_wallets": round(s("listed_wallets"), 2),
    "orbio_staked": round(P.view(P.A["Staking"], "totalStaked()") / 1e18, 0),
    "proceeds_usdg": round(s("proceeds_usdg"), 2), "payout_usdg": round(s("payout_usdg"), 2),
    "bridge_locked_eth": round(s("bridge_lock_eth") - s("bridge_release_eth"), 2),
    "bridge_locked_sol": round(s("bridge_lock_sol") - s("bridge_release_sol"), 2),
    "agents_launched": len(D["agents"]), "agents_activated": agents_active,
    "bought_activated_pct": round(100 * sum(min(x["activated"], x["book_bought"] + x["dex_bought"]) for x in wallets) / bought_all, 1),
    "minted_activated_pct": round(100 * s("activated") / s("minted"), 1),
    "trade_per_activated": round((s("book_credit") + s("dex_buy") + s("dex_sell")) / s("activated"), 1),
    "self_trade_wallets": len(self_w), "self_trade_book_pct": round(100 * sum(x["book_bought"] for x in self_w) / tot(buyers, lambda x: x["book_bought"]), 1),
    "round_trip_credit": round(sum(x["round_trip_credit"] for x in wallets), 2),
    "round_trip_wallets": sum(x["round_trip_credit"] > 0 for x in wallets),
    "round_trip_book_pct": round(100 * sum(x["round_trip_credit"] for x in wallets) / s("book_credit"), 1),
    "never_activate_buyers": sum(x["activated_pct_of_bought"] == 0 for x in wallets),
}]

out = P.dir / "dashboard"
for name, rows in (("snapshot", snapshot), ("daily", daily), ("wallets", top_wallets), ("bots", bots), ("concentration", concentration),
                   ("overlap", overlap), ("conversion", conversion), ("counterparties", counterparties)):
    write_csv(out / f"{name}.csv", rows)
(P.dir / "data.json").write_text(json.dumps({"snapshot": snapshot[0], "credit_by_kind": kinds}, indent=1))
print(json.dumps(snapshot[0], indent=1))
print({k: round(v) for k, v in kinds.most_common()})
