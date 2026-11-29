"""Priors dashboard (W06): the shared renderer and modules applied to priors/dashboard/*.csv, read-only.
Lending case: gross loan fees first, then how each fee is allocated (lenders, backer, reserve), loan economics,
borrower and backer concentration, and where the reserve goes. Sums below are presentation-level checks, labelled where shown.

python -m priors.build_dashboard  -> priors/dashboard/dashboard.html"""
from common.modules import contracts_module, holders_module
from common.render import (H, HERE, Col, bullets, caveat, cols, columns, dashboard, finding, flag, fmt, hbars, header, kpis,
                           load_csv, metric, metrics, num, provenance, records, section, share_bar, sub, table, value)

D = HERE.parent / "priors" / "dashboard"
OUT = D / "dashboard.html"


def L(name):
    return load_csv(D / f"{name}.csv")


S = L("snapshot")[0]
DAILY = L("daily")
X = [r["date"] for r in DAILY]
HH = L("holders_history")
MKT = HH[0]
BACK = L("backers")
SIZES = L("sizes")
HOLD = L("hold")
AGENTS = L("agents_hist")
OWNERS = L("owners_hist")
TOPOWN = L("top_owners")
FLOWS = L("flows")
PERIOD = f"{fmt(X[0], 'date')} – {fmt(X[-1], 'date')}, by loan issue date (UTC)"
SNAP_PROV = provenance("priors/dashboard/snapshot.csv + daily.csv", S["generated_utc"], S["block"], period=PERIOD)
LEND, BACKER, RESERVE, LOANS, PRINC = range(5)  # colour slots


def v(field, kind="num", unit="", compact=True):
    return value(S[field], kind, unit, compact)


def dsum(field, rows=DAILY):
    return round(sum(num(r[field]) or 0 for r in rows), 2)


def series(field):
    return [r[field] for r in DAILY]


# presentation-level checks shown next to the figures they qualify
TO_LEND, TO_BACK, TO_RES = dsum("to_lenders_usd"), dsum("to_backers_usd"), dsum("to_reserve_usd")
LAST30_LOANS, LAST30_FEES = dsum("loans", DAILY[-30:]), dsum("fees_usd", DAILY[-30:])
SPLIT = [(r["date"], round(num(r["to_lenders_usd"]) / num(r["fees_usd"]) * 100)) for r in DAILY]
SPLIT_CHANGE = next(d for (d, p), (_, q) in zip(SPLIT[1:], SPLIT) if p != q)  # first day the lenders' share moved
STEPS = [(a, b) for a, b in zip(DAILY, DAILY[1:]) if num(b["loans"]) < 0.6 * num(a["loans"])]  # days loans fell by over 40%
AFTER = [num(r["agents"]) for r in DAILY[DAILY.index(STEPS[0][1]):]] if STEPS else []
OLD_SPLIT = [round(num(DAILY[0][k]) / num(DAILY[0]["fees_usd"]) * 100) for k in ("to_lenders_usd", "to_backers_usd", "to_reserve_usd")]


def overview():
    return header(
        "Priors",
        eyebrow="Protocol intelligence",
        networks=("Robinhood Chain · 4663", "Lends USDG to ERC-8004 agents", "Token: PRIORS"),
        primary=metric("Loan fees, all loans", S["fees_written_usd"], "usd", size="xl", compact=False,
                       note=H(f"Fixed when each loan is written; {v('loans', 'count')} loans since {fmt(S['first_loan_utc'], 'date')}")),
        supporting=(metric("Fees, loans of the last 30 days", S["fees_30d_usd"], "usd", compact=False),
                    metric("Principal lent", S["principal_lent_usd"], "usd"),
                    metric("Lender yield, last 30 days", S["lender_apr_30d_pct"], "pct", basis="Approximate", note="a year, on current pool assets"),
                    metric("Pool assets now", S["tvl_usd"], "usd", note="idle plus lent out")),
        findings=[
            H(f"Loans are tiny and cheap: median {v('median_principal_usd', 'usd')} for a fee of {v('fee_per_loan_usd', 'usd')}."),
            H(f"<b>{v('agents_over_300_loans', 'count')} agents</b> with over 300 loans each wrote {v('loans_by_agents_over_300_pct', 'pct')} of all loans; "
              f"two backers stand behind {v('top2_backers_pct', 'pct')}."),
            H(f"<b>{v('top3_hold_minutes_pct', 'pct')}</b> of repaid loans closed at exactly {S['top3_hold_minutes']} minutes; "
              f"{v('repaid_qualifying_pct', 'pct')} stayed open long enough to count toward an agent's score. A pattern, not proof of misuse."),
            H(f"The reserve sent {v('router_usdg_in', 'usd')} to the RevenueRouter in three sweeps; half bought {v('priors_bought', 'token', 'PRIORS')}. "
              f"No sweep since {fmt(FLOWS[0]['last'], 'date')}."),
            H(f"{v('defaulted', 'count')} defaults, {v('slashed_usd', 'usd')} slashed from backers, {v('bad_debt_usd', 'usd')} bad debt."),
        ],
        question="How much revenue do the loans make, and is the activity organic?",
        snapshots=[("Contract snapshot", S["generated_utc"], S["block"]),
                   ("Daily series", None, PERIOD),
                   ("Holders, PRIORS market", MKT["time"], "Blockscout"),
                   ("Contract attributes", None, "Blockscout verified code, read time not recorded")],
        about=H("<p>Priors is an on-chain credit pool for ERC-8004 AI agents. Agents borrow USDG for a fee of 1% per 30 days of term plus "
                "any backer premium. Each fee is split between lenders, the loan's backer and a reserve, which is swept to the RevenueRouter "
                "for $PRIORS buys (BuyAndBack) and liquidity (PriorsLiquidity).</p><p>Every figure is contract state or a token transfer. "
                "Nothing here labels a wallet, and nothing here is a verdict.</p>"))


def financial():
    fees = sub("Loan fees", kpis(
        metric("Fees on all loans written", S["fees_written_usd"], "usd", size="xl", compact=False,
               note=H(f"Gross fee recorded on each loan, {fmt(S['first_loan_utc'], 'date')} – {fmt(S['last_loan_utc'], 'date')}")),
        metric("Fees on repaid loans", S["fees_repaid_usd"], "usd", size="l", compact=False),
        metric("Fees, loans of the last 30 days", S["fees_30d_usd"], "usd", size="l", compact=False, note=H(f"on {v('loans_30d', 'count')} loans")),
        metric("Fee per loan", S["fee_per_loan_usd"], "usd", size="l", compact=False, note="average"),
        metric("Principal lent", S["principal_lent_usd"], "usd", size="l", note=H(f"median loan {v('median_principal_usd', 'usd')}"))) +
        cols(share_bar([("To lenders", TO_LEND, LEND), ("To backers", TO_BACK, BACKER), ("To the reserve", TO_RES, RESERVE)], "usd",
                       title="Allocation of the gross fees", total_label="Gross fees, summed from the daily series",
                       note="Each loan records its own split; summed here from daily.csv."),
             metrics(metric("Lender yield, last 30 days", S["lender_apr_30d_pct"], "pct", size="m", basis="Approximate",
                            note="lenders' share of repaid loans issued in the last 30 days, annualised over pool assets at the snapshot"),
                     metric("Lenders' fees earned, cumulative", S["lender_fees_cum_usd"], "usd", size="m", compact=False, note="totalFeesEarned() on the pool"),
                     metric("Backer fees not yet claimed", S["backer_fees_unclaimed_usd"], "usd", size="m", compact=False)), ratio="3fr 2fr") +
        columns(X, [("To lenders", series("to_lenders_usd"), LEND), ("To backers", series("to_backers_usd"), BACKER),
                    ("To the reserve", series("to_reserve_usd"), RESERVE)], "usd", height=280, title="Loan fees per day, by allocation (USDG)",
                note="Stacked: the three shares add up to each day's fees. Dated by the day the loan was issued.") +
        flag(f"The recorded split changed on {fmt(SPLIT_CHANGE, 'date')}: loans before it give lenders / backer / reserve "
             f"{OLD_SPLIT[0]} / {OLD_SPLIT[1]} / {OLD_SPLIT[2]}%, loans from the next day on 50 / 25 / 25% (that day mixes both). "
             "The research notes give only the later split.") +
        flag(f"Last-30-day figures: snapshot {fmt(S['loans_30d'], 'count')} loans and {fmt(S['fees_30d_usd'], 'usd')} vs last 30 daily rows "
             f"{fmt(LAST30_LOANS, 'count')} and {fmt(LAST30_FEES, 'usd')}. The window definition is not recorded; both are shown as stored.") +
        caveat(f"Lenders' fees by loan record ({fmt(TO_LEND, 'usd')}) include fees on open loans; totalFeesEarned() "
               f"({fmt(S['lender_fees_cum_usd'], 'usd')}) counts what lenders have earned. Different definitions, not combined.") +
        caveat("Not counted: the x402 API fee (0.03 USDG a call), $PRIORS creator fees, anything paid off chain, and the paused v1 pools."))
    return section("financial", "Financial performance and revenue", fees,
                   lede="Priors earns a fee on every loan, fixed when the loan is written, and splits it between lenders, the loan's "
                        "backer and a protocol reserve.", prov=SNAP_PROV)


def activity():
    loans = sub("Loans written", metrics(
        metric("Loans", S["loans"], "count", size="l"),
        metric("Repaid", S["repaid"], "count", size="l"),
        metric("Defaulted", S["defaulted"], "count", size="l", note=H(f"covered by backers; bad debt {v('bad_debt_usd', 'usd')}")),
        metric("Open at the snapshot", S["active"], "count", size="l")) +
        columns(X, [("Loans issued", series("loans"), LOANS)], "count", title="Loans issued per day", height=200) +
        (finding("Daily loans stepped down " + " and ".join(f"on {fmt(b['date'], 'date')} ({fmt(a['loans'], 'count')} → {fmt(b['loans'], 'count')})"
                                                         for a, b in STEPS) +
                 f", while the agents borrowing each day stayed between {fmt(min(AFTER), 'count')} and {fmt(max(AFTER), 'count')}: "
                 "fewer loans per agent, not fewer agents. The data doesn't record why.", "Observation.") if STEPS else "") +
        cols(columns([r["bucket"] for r in SIZES if r["kind"] == "principal"], [("Loans", [r["loans"] for r in SIZES if r["kind"] == "principal"], PRINC)],
                     "count", xkind="text", xhead="Principal", title="Loans by principal (USDG)", height=170, labels=True),
             columns([r["bucket"] for r in SIZES if r["kind"] == "term_days"], [("Loans", [r["loans"] for r in SIZES if r["kind"] == "term_days"], PRINC)],
                     "count", xkind="text", xhead="Term (days)", title="Loans by term (days)", height=170,
                     note="Only terms that occur are shown, so the axis skips days.")))

    who = sub("Who borrows, and who backs the loans", cols(
        hbars([{"label": f"{r['loans_per_agent']} loans", "value": r["pct_of_loans"], "slot": LOANS,
                "sub": f"{fmt(r['agents'], 'count')} agents · {fmt(r['loans'], 'count')} loans"} for r in AGENTS], "pct", domain=100,
              title="Share of loans, by agents' loan count", note=H(f"{v('agents', 'count')} agents, {v('owners', 'count')} owner addresses.")),
        hbars([{"label": r["named_as"] if r["named_as"] != "not named in deployments" else f"Backer {r['backer_id']}", "value": r["pct_of_loans"],
                "slot": BACKER, "sub": f"id {r['backer_id']} · {fmt(r['agents'], 'count')} agent{'' if r['agents'] == '1' else 's'}" + ("" if r["named_as"] != "not named in deployments" else " · not named in deployments")}
               for r in BACK], "pct", domain=100, limit=5, title="Share of loans, by backer",
              note=H(f"{v('backers', 'count')} backers; the top two stand behind {v('top2_backers_pct', 'pct')}."))) +
        hbars([{"label": f"{r['agents_per_owner']} agent{'s' if r['agents_per_owner'] != '1' else ''} per owner", "value": r["owners"], "slot": LOANS,
                "sub": f"{fmt(r['agents'], 'count')} agents · {fmt(r['loans'], 'count')} loans"} for r in OWNERS], "count",
              title="Owner addresses, by agents held") +
        caveat("The owner is the address that held the agent's identity NFT when it borrowed. Backer names come only from the protocol's own "
               "deployments file; other backers are shown by id. Concentration describes the activity; it does not identify operators."))
    return section("activity", "Protocol activity and adoption", loans + who,
                   lede=H(f"{v('loans', 'count')} loans with a median principal of {v('median_principal_usd', 'usd')}, written mostly by "
                          f"<b>{v('agents_over_300_loans', 'count')} high-volume agents</b>."), prov=SNAP_PROV)


def token():
    body = sub("PRIORS market", metrics(
        metric("PRIORS price", MKT["price_usd"], "price", size="l"),
        metric("Market cap", MKT["market_cap_usd"], "usd", size="l", note="as reported by Blockscout"),
        metric("Volume, 24h", MKT["volume_24h_usd"], "usd", size="l"),
        metric("PRIORS bought by BuyAndBack", S["priors_bought"], "token", "PRIORS", size="l",
               note=H(f"for {v('buyandback_usdg_in', 'token', 'USDG')} received; protocol snapshot"))) +
        provenance("priors/dashboard/holders_history.csv (Blockscout) for price, market cap and volume", MKT["time"],
                   basis="four days after the protocol snapshot") +
        caveat("No fully diluted value or supply figure is recorded alongside the market cap, so its basis (circulating or total) is not stated."))
    return section("token", "Token and market information", body)


def holders():
    return section("holders", "Holders and ownership",
                   holders_module(L("holders"), HH, "priors/dashboard/holders.csv, holders_history.csv (Blockscout)"),
                   lede=H(f"Read from Blockscout on {fmt(MKT['time'], 'datetime')}, after the protocol snapshot. The ten largest plain wallets "
                          f"hold <b>{fmt(MKT['top10_wallets_pct'], 'pct')}</b>; contracts hold most of the rest of the top 50."))


def treasury():
    flows = sub("Where the reserve goes", metrics(
        metric("Swept to the RevenueRouter", S["router_usdg_in"], "usd", size="l", compact=False,
               note=f"{FLOWS[0]['transfers']} sweeps, {fmt(FLOWS[0]['first'], 'date')} – {fmt(FLOWS[0]['last'], 'date')}"),
        metric("To BuyAndBack", S["buyandback_usdg_in"], "usd", size="l", compact=False, note=H(f"bought {v('priors_bought', 'token', 'PRIORS')}")),
        metric("To PriorsLiquidity", S["liquidity_usdg_in"], "usd", size="l", compact=False),
        metric("Reserve still held", S["reserve_usd"], "usd", size="l", compact=False, note="in the pool")) +
        flag(f"Not reconciled: the reserve's share of fees written comes to {fmt(TO_RES, 'usd')}; {fmt(S['router_usdg_in'], 'usd')} was swept out, "
             f"yet the reserve holds {fmt(S['reserve_usd'], 'usd')}. The source doesn't record the reserve's other inflows, so no balance is derived.") +
        records("Reserve flows table", table(FLOWS, [Col("contract", "Contract"), Col("direction", "Direction"), Col("counterparty", "Counterparty"),
                                                    Col("usdg", "USDG", "token"), Col("transfers", "Transfers", "count", minor=True),
                                                    Col("first", "First", "date", minor=True), Col("last", "Last", "date", minor=True)], sort=False)))
    pool = sub("Pool accounting now", share_bar([("Idle USDG", S["idle_usd"], LEND), ("Lent out", S["principal_out_usd"], LOANS)], "usd",
                                                 title="Pool assets", total_label="Pool assets") + metrics(
        metric("Backer stake slashed", S["slashed_usd"], "usd", size="m", compact=False, note="principal covered on defaults"),
        metric("Bad debt", S["bad_debt_usd"], "usd", size="m", compact=False, note="recorded zero"),
        metric("Open loans", S["active"], "count", size="m")))
    return section("treasury", "Treasury and value distribution", cols(flows, pool, ratio="3fr 2fr"),
                   lede="The reserve's share of fees is swept to the RevenueRouter, which splits it between buying $PRIORS and adding liquidity.",
                   prov=provenance("priors/dashboard/snapshot.csv, flows.csv", S["generated_utc"], S["block"]))


def research():
    hold = sub("How long loans stay open", hbars(
        [{"label": r["minutes_held"] + (" minutes" if r["minutes_held"].isdigit() else ""), "value": r["pct_of_repaid"], "slot": LOANS,
          "sub": f"{fmt(r['loans'], 'count')} loans"} for r in HOLD], "pct", domain=100, limit=6,
        title="Share of repaid loans, by minutes from issue to repayment", note="Exact minute marks, not ranges.") +
        metrics(metric(f"Closed at {S['top3_hold_minutes']} minutes", S["top3_hold_minutes_pct"], "pct", size="l", note="of repaid loans"),
                metric("Stayed open long enough to count toward the score", S["repaid_qualifying_pct"], "pct", size="l",
                       note=H(f"{fmt(dsum('repaid_qualifying'), 'count')} loans"))) +
        finding("Repayments cluster at a few exact durations, which is the shape of automated borrowing. Automation is not misuse: agents "
                "are expected to borrow on a schedule, and the clustering alone doesn't show who operates them or why.", "Reading.") +
        flag(f"snapshot.csv field <code>min_score_hold_hours</code> reads “{S['min_score_hold_hours']}”, which looks like a formatting artefact "
             "rather than a duration. The research notes give the minimum as 168 hours. Shown as stored."))
    owners = sub("Top 25 owner addresses by loans", fold=True, caption="Agents held, loans written and fees paid by the busiest owners.",
                 body=table(TOPOWN, [Col("owner", "Owner", "addr"), Col("loans", "Loans", "count"), Col("fees_usd", "Fees", "usd"),
                                     Col("agents", "Agents", "count", minor=True)], limit=8))
    backers = sub("All backers", fold=True, caption="Loans, principal, fees and defaults behind each backer id.", body=table(BACK, [
        Col("backer_id", "Backer id"), Col("loans", "Loans", "count"), Col("pct_of_loans", "% of loans", "pct", bar=True),
        Col("principal_usd", "Principal", "usd", compact=True, minor=True)],
        detail=[Col("named_as", "Named in deployments as"), Col("agents", "Agents", "count"), Col("fees_usd", "Fees", "usd"),
                Col("backer_fees_usd", "Backer fees", "usd"), Col("repaid_qualifying", "Repaid, qualifying", "count"), Col("defaults", "Defaults", "count")]))
    return section("research", "Loan duration and concentration", hold + cols(owners, backers),
                   lede="Whether loans behave like organic borrowing: how long they stay open, and how few addresses write them.",
                   prov=provenance("priors/dashboard/hold.csv, top_owners.csv, backers.csv, snapshot.csv", S["generated_utc"], S["block"]))


def contracts():
    return section("contracts", "Contracts and transparency", sub("What the contracts let their owners do", contracts_module(
        L("contracts"), "priors/dashboard/contracts.csv (verified code on Blockscout)",
        note=caveat("Addresses are from github.com/priors-agents/priors deployments/4663.v2.json, read 24 Nov 2026."))),
        lede="Recorded attributes of each Priors contract. Full addresses, owners, deployers and admin-named functions are in each row's details.")


def sources():
    files = [("snapshot", "Contract state and all-time totals"), ("daily", "Loans and fee allocation per issue day"),
             ("sizes", "Loans by principal and term"), ("hold", "Repaid loans by minutes held"), ("agents_hist", "Loans per agent"),
             ("owners_hist", "Agents per owner"), ("top_owners", "Top 25 owners"), ("backers", "Backers"), ("flows", "Reserve flows"),
             ("holders", "50 largest PRIORS holders (Blockscout)"), ("holders_history", "Holder counts, PRIORS market (Blockscout)"),
             ("contracts", "Contract attributes (Blockscout)")]
    rows = [{"file": f"priors/dashboard/{f}.csv", "what": w, "rows": str(len(L(f)))} for f, w in files]
    body = sub("Data used", table(rows, [Col("what", "Contents"), Col("file", "File", minor=True), Col("rows", "Rows", "count", minor=True)], sort=False) +
               provenance("Robinhood Chain via Alchemy RPC (getLoan for every loan, USDG and PRIORS transfers); Blockscout (holders, contracts, market)",
                          S["generated_utc"], S["block"], basis="no data was fetched to build this page")) + cols(
        sub("Definitions and method", fold=True, caption="Loans, fee shares, revenue flows, lender yield and what is not shown.", body=bullets(
            "Loans: every loan id from 1 to loanCount() is read with getLoan() on CreditPoolV2. Repaid and defaulted loans don't change.",
            "Lenders' share of a fee = fee minus premium minus the backer cut minus the reserve cut, all four as stored on the loan.",
            "Revenue flows are USDG and $PRIORS transfers to and from RevenueRouter, BuyAndBack and PriorsLiquidity.",
            "Lender yield annualises the lenders' share of repaid loans issued in the last 30 days over pool assets at the snapshot. "
            "Pool assets on earlier dates aren't read, so it is an approximation.",
            "Not shown: who funds borrowers' gas, who pays each repayment, and whether addresses share an operator.")),
        sub("Data flags raised while building this page", bullets(
            f"Fee split changed on {fmt(SPLIT_CHANGE, 'date')} ({OLD_SPLIT[0]}/{OLD_SPLIT[1]}/{OLD_SPLIT[2]} → 50/25/25).",
            f"Last-30-day loans and fees differ between snapshot and daily rows ({fmt(S['loans_30d'], 'count')} vs {fmt(LAST30_LOANS, 'count')}).",
            "Reserve held is not reconciled with reserve cut minus sweeps.",
            f"<code>min_score_hold_hours</code> holds “{S['min_score_hold_hours']}”.",
            "Holder and PRIORS market data were read on 28 Nov 2026, four days after the protocol snapshot.")))
    return section("sources", "Sources and methodology", body)


def build():
    OUT.write_text(dashboard("Priors · protocol intelligence", overview(), [
        ("financial", "Financial", financial()), ("activity", "Activity", activity()), ("token", "Token", token()),
        ("holders", "Holders", holders()), ("treasury", "Treasury", treasury()), ("research", "Loan behaviour", research()),
        ("contracts", "Contracts", contracts()), ("sources", "Sources", sources())]), encoding="utf-8")
    return OUT


if __name__ == "__main__":
    print(build())
