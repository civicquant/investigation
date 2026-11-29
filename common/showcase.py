"""W03 component showcase: the shared presentation system applied to real project CSVs (read-only).
A design/implementation validation fixture, not a protocol dashboard. Project-specific selection and the few
presentation-level sums live here; generic components live in common/render.py.

python -m common.showcase  -> common/showcase.html"""
from common.render import (HERE, Col, bullets, caveat, cols, columns, compare, evidence, finding, flag, fmt, header, hbars,
                           line, load_csv, metric, metrics, nav, num, page, provenance, section, share_bar, status, sub,
                           table, value)

ROOT = HERE.parent


def L(project, name):
    return load_csv(ROOT / project / "dashboard" / f"{name}.csv")


def src(project, name):
    return f"{project}/dashboard/{name}.csv"


SNAP = {p: L(p, "snapshot")[0] for p in ("aether", "orbio", "priors", "tesera", "vex")}
ADDR_STATES = {"confirmed": ("confirmed", "Confirmed"), "inferred": ("inferred", "Inferred")}


# ---------- 01 financial performance ----------

def financial():
    o = SNAP["orbio"]
    daily = L("orbio", "daily")
    x = [r["date"] for r in daily]
    orbio = sub("Orbio: protocol fees", metrics(
        metric("Protocol fees, all time", o["protocol_fees"], "usd", size="xl",
               note="Activation fees (CREDIT, counted at $1) + book fees swept and unswept (USDG)"),
        metric("Last 30 days", o["protocol_fees_30d"], "usd", size="l", note="Activation fee + book fee swept"),
        metric("Activation fees", o["activation_fees"], "token", "CREDIT", note=f"{fmt(o['activation_fee_bps'], 'bps')} kept per activation"),
        metric("Book fees swept", o["book_fees_swept"], "token", "USDG", note=f"{fmt(o['book_fee_bps'], 'bps')} of USDG on book buys"),
        metric("Book fees not yet swept", o["book_fees_unswept"], "token", "USDG"),
        cls="d-ms-head") + columns(
        x, [("Activation fee", [r["act_fee"] for r in daily]), ("Book fee swept", [r["book_fee_swept"] for r in daily])],
        "usd", title="Protocol fees per day", note="Stacked: the two fees are separate charges and add up to the day's protocol fees.",
        prov=provenance(src("orbio", "daily"), period=f"{fmt(x[0], 'date')} – {fmt(x[-1], 'date')}, UTC days")) +
        caveat("The inference itself is paid for out of ORBIO trading fees, which these figures don't count.") +
        flag(f"All-time protocol fees ({fmt(o['protocol_fees'], 'usd')}) include the unswept {fmt(o['book_fees_unswept'], 'usd')}; "
             f"the daily series sums to {fmt(sum(num(r['protocol_fees_usd']) for r in daily), 'usd')}. The snapshot's 30-day figure "
             f"({fmt(o['protocol_fees_30d'], 'usd')}) differs from the last 30 daily rows ({fmt(round(sum(num(r['protocol_fees_usd']) for r in daily[-30:]), 2), 'usd')}): "
             "the window definitions are not recorded, so both are shown as stored."),
        caption="Headline figure, supporting fee components, then the daily evidence.", tag="C02 C03 C06 stacked")

    a = SNAP["aether"]
    cmp_rows = [{"label": r["metric"], "a": r["app_elysium_wide"], "b": r["aether_only"], "note": r["aether_note"],
                 "kind": "usd" if "(USD)" in r["metric"] else "count" if r["metric"] in ("Positions", "Pools") else "token",
                 "unit": "HYPE" if "(HYPE)" in r["metric"] else ""} for r in L("aether", "compare")]
    tre = {r["item"]: r["hype"] for r in L("aether", "treasury")}
    td = L("aether", "treasury_daily")
    aether = sub("Aether: whose fees is the headline counting?", finding(
        f"The app's “Total fees generated” ({value(a['app_fees_hype'], 'token', 'HYPE', True)}) counts LP fees across every pool on Elysium. "
        f"Aether's treasury has received {value(a['aether_fees_received_hype'], 'token', 'HYPE')}.") +
        compare(cmp_rows, "Elysium-wide (app headline)", "Aether only", title="Same metric, two scopes",
                note="Aether-only figures are implied from the fee its treasury received (5% of LP fees, 0.25% of swaps).",
                prov=provenance(src("aether", "compare"), a["generated_utc"], a["block"], basis="Aether-only values implied, not read directly")) +
        cols(share_bar([("V3 positions (5% fee)", tre["From V3 positions (5% fee)"]), ("V4 positions (5% fee)", tre["From V4 positions (5% fee)"]),
                        ("Swaps (0.25% fee)", tre["From swaps (0.25% fee)"])], "token", "HYPE",
                       title="Treasury HYPE fees by source", total_label="Total HYPE fees received",
                       note="Fees paid in HYPE only. Fees paid in other tokens are valued separately (below) and not added in.") +
             metrics(metric("Fees paid in other tokens", tre["Fees paid in other tokens (HYPE value today)"], "token", "HYPE",
                            basis="Estimated", note=f"{a['non_hype_tokens_in_treasury']} tokens at today's prices; unpriced tokens count as 0")),
             columns([r["day"] for r in td], [("V3 positions", [r["v3_positions"] for r in td]), ("V4 positions", [r["v4_positions"] for r in td]),
                                               ("Swaps", [r["swaps"] for r in td])], "token", "HYPE",
                     title="HYPE fees into the treasury per day", note="Only five days since the treasury deployed on 7 Nov.", labels=True,
                     prov=provenance(src("aether", "treasury_daily"), period="7–11 Nov 2026, UTC days"))),
        caption="Reported vs observed, and the composition of what actually arrived.", tag="C08 comparison · C06 composition")

    st = L("vex", "streams")
    team = sum(num(r["usd"]) for r in st if r["went_to"] == "Team wallets")
    rest = sum(num(r["usd"]) for r in st if r["went_to"] not in ("Team wallets", ""))
    vex = sub("Vex: revenue streams and where they went", metrics(
        metric("Lifetime fees found, all streams", round(sum(num(r["usd"]) for r in st), 2), "usd", size="l",
               note="Sum of every fee stream found on-chain, since launch on 3 Jul"),
        metric("Passed to team wallets", round(team, 2), "usd", size="l")) +
        cols(hbars([{"label": r["stream"], "value": r["usd"], "sub": f"{r['went_to'] or 'No recipient'} · {r['note']}"} for r in st],
                   "usd", title="Fees by stream, lifetime (USD)", note="Ranked by amount.",
                   prov=provenance(src("vex", "streams"), SNAP["vex"]["generated_utc"])),
             share_bar([("Passed to team wallets", round(team, 2)), ("Treasury, ops or burn", round(rest, 2))], "usd",
                       title="Fee attribution", total_label="All streams with a recipient") +
             finding("The largest stream, Lighter perps fees, was withdrawn to team wallets and never reached the treasury or a buyback.") +
             caveat("Hyperliquid builder fees read 0 on the treasury address; shown as a recorded zero, not missing."),
             ratio="3fr 2fr"),
        caption="Ranked streams with recipient attribution.", tag="C06 ranked + composition")
    return section("financial", "Financial performance and revenue", orbio + aether + vex,
                   lede="Financial metrics keep their own definitions: protocol fees (Orbio), treasury receipts vs app-wide LP fees (Aether) and fee streams by recipient (Vex) are not interchangeable and are never summed across projects.")


# ---------- 02 activity ----------

def activity():
    o = SNAP["orbio"]
    daily = L("orbio", "daily")
    x = [r["date"] for r in daily]
    conc = L("orbio", "concentration")
    conv = L("orbio", "conversion")
    orbio = sub("Orbio: inference demand and who drives it", metrics(
        metric("CREDIT activated, all time", o["activated_credit"], "token", "CREDIT", size="l", note="1 CREDIT = $1 of inference"),
        metric("Last 30 days", o["activated_30d"], "token", "CREDIT", size="l"),
        metric("Activations", o["activations"], "count"), metric("Activating wallets", o["activators"], "count"),
        metric("Traded per CREDIT activated", o["trade_per_activated"], "ratio", note="Book + DEX volume, all time")) +
        cols(columns(x, [("CREDIT activated", [r["activated"] for r in daily])], "token", "CREDIT", title="CREDIT activated per day"),
             line(x, [("Activating", [r["activators"] for r in daily]), ("Book buyers", [r["book_buyers"] for r in daily]),
                      ("DEX traders", [r["dex_traders"] for r in daily])], "count", title="Wallets per day, by activity",
                  note="Same unit, one axis. A wallet can appear in more than one line.")) +
        line(x, [("Average book price", [r["book_avg_price"] for r in daily])], "price", "USDG", title="Average price paid on the book (USDG per CREDIT)",
             note="Days without book buys have no price and leave a gap, not a zero.", height=120) +
        cols(hbars([{"label": r["activity"], "value": r["top10_pct"], "sub": f"{fmt(r['wallets'], 'count')} wallets · top wallet {fmt(r['top1_pct'], 'pct')} · {r['wallets_for_half']} wallets make half"}
                    for r in conc], "pct", domain=100, title="Share made by the top 10 wallets",
                   prov=provenance(src("orbio", "concentration"), o["generated_utc"])),
             columns([r["activated_of_bought"] for r in conv], [("Wallets", [r["wallets"] for r in conv])], "count", xkind="text", xhead="Activated / bought",
                     title="Buy → activate: wallets by share of bought CREDIT they activated", height=150,
                     prov=provenance(src("orbio", "conversion"), o["generated_utc"]))) +
        provenance(src("orbio", "daily") + ", snapshot.csv", o["generated_utc"], o["block"]),
        caption="Headline activity, trends, then concentration and conversion.", tag="C06 C07 multi-series · proportional bars · distribution")

    p = SNAP["priors"]
    sizes = L("priors", "sizes")
    hold = L("priors", "hold")
    priors = sub("Priors: loan sizes, terms and holding time", metrics(
        metric("Loans written", p["loans"], "count", size="l", note=f"{fmt(p['first_loan_utc'], 'date')} – {fmt(p['last_loan_utc'], 'date')}"),
        metric("Median loan", p["median_principal_usd"], "token", "USDG", size="l"),
        metric("Fee per loan", p["fee_per_loan_usd"], "token", "USDG", note="Small values keep their precision"),
        metric("Loans by agents with 300+ loans", p["loans_by_agents_over_300_pct"], "pct", note=f"{p['agents_over_300_loans']} of {p['agents']} agents")) +
        cols(columns([r["bucket"] for r in sizes if r["kind"] == "principal"], [("Loans", [r["loans"] for r in sizes if r["kind"] == "principal"])],
                     "count", xkind="text", xhead="Principal", title="Loans by principal", height=150),
             columns([f"{r['bucket']}d" for r in sizes if r["kind"] == "term_days"], [("Loans", [r["loans"] for r in sizes if r["kind"] == "term_days"])],
                     "count", xkind="text", xhead="Term", title="Loans by term (days)", height=150, labels=True)) +
        hbars([{"label": r["minutes_held"] + ("" if not r["minutes_held"].isdigit() else " min"), "value": r["pct_of_repaid"],
                "sub": f"{fmt(r['loans'], 'count')} loans"} for r in hold], "pct", domain=100, limit=6,
              title="Time from issue to repayment, share of repaid loans", note="Ranked by share; durations are exact minute marks, not ranges.") +
        finding(f"The contract counts a repayment toward an agent's score only if the loan stayed open long enough; {value(p['repaid_qualifying_pct'], 'pct')} did.") +
        flag(f"snapshot.csv field <code>min_score_hold_hours</code> reads “{p['min_score_hold_hours']}”, which looks like a formatting artefact rather than a duration. Shown as stored.") +
        provenance(src("priors", "sizes") + ", hold.csv, snapshot.csv", p["generated_utc"], p["block"]),
        caption="Distributions where the buckets are ordered; ranked bars where they are not.", tag="C06 distribution · ranked + show more")
    return section("activity", "Protocol activity and adoption", orbio + priors)


# ---------- 03 market ----------

def market():
    v = SNAP["vex"]
    hh = L("orbio", "holders_history") + L("priors", "holders_history") + L("vex", "holders_history")
    body = sub("Token market", metrics(
        metric("VEX price", v["vex_usd"], "price", size="l"),
        metric("VEX fully diluted value", v["fdv_usd"], "usd", size="l", note="1B tokens at the pool price"),
        metric("Pool liquidity", v["liquidity_usd"], "usd"), metric("Volume, last 24h", v["volume_24h_usd"], "usd")) +
        provenance("vex/dashboard/snapshot.csv (DexScreener, VEX/VIRTUAL pool)", v["generated_utc"], v["block"]) +
        table(hh, [Col("token", "Token"), Col("price_usd", "Price", "price"), Col("market_cap_usd", "Market cap", "usd", compact=True),
                   Col("volume_24h_usd", "Volume 24h", "usd", compact=True), Col("time", "Read at", "datetime")]) +
        provenance("orbio, priors, vex holders_history.csv (Blockscout)", basis="each row carries its own timestamp") +
        caveat("The VEX figures above (11 Nov, FDV) and the VEX row in the table (28 Nov, market cap) are different measures at different times. "
               "CREDIT has no market data in the source, shown as unavailable rather than zero."),
        caption="Headline market figures, then a compact multi-token table where snapshots differ.", tag="C02 price · C09 · C12 timestamps")
    return section("market", "Token and market information", body)


# ---------- 04 holders ----------

def holders():
    hh = L("orbio", "holders_history") + L("priors", "holders_history") + L("vex", "holders_history")
    top = [r for r in L("orbio", "holders") if r["token"] == "CREDIT"]
    conc = cols(*[hbars([{"label": "Top 10 addresses", "value": r["top10_pct"]}, {"label": "Top 10 wallets (no contracts)", "value": r["top10_wallets_pct"]},
                         {"label": "Contracts in top 50", "value": r["contracts_in_top50_pct"]}, {"label": "Burned", "value": r["burned_pct"]}],
                        "pct", domain=100, title=f"{r['token']} · {fmt(r['holders'], 'count')} holders") for r in hh[:2]]) + \
        cols(*[hbars([{"label": "Top 10 addresses", "value": r["top10_pct"]}, {"label": "Top 10 wallets (no contracts)", "value": r["top10_wallets_pct"]},
                      {"label": "Contracts in top 50", "value": r["contracts_in_top50_pct"]}, {"label": "Burned", "value": r["burned_pct"]}],
                     "pct", domain=100, title=f"{r['token']} · {fmt(r['holders'], 'count')} holders") for r in hh[2:]])
    hist = cols(*[line([r["time"]], [("Holders", [r["holders"]])], "count", title=f"{r['token']} holder count over time") for r in hh[:2]])
    body = (sub("Concentration by token", conc + provenance("orbio, priors, vex holders_history.csv (Blockscout)", hh[0]["time"]) +
                caveat("“Top 10 wallets” leaves out contracts (pools, lockers, vaults, bridges) and burn addresses."),
                caption="Same component for every token; one small block per token.", tag="C06 proportional · multi-token") +
            sub("Holder history", hist, caption="Only one refresh exists, so the snapshot state replaces a line.", tag="limited history") +
            sub("Largest CREDIT holders", table(top, [Col("rank", "Rank", "count"), Col("address", "Address", "addr"), Col("label", "Name"),
                                                     Col("type", "Type"),
                                                     Col("pct_supply", "% of supply", "pct", bar=True), Col("balance", "Balance", "token", "CREDIT")], limit=10) +
                provenance(src("orbio", "holders"), hh[0]["time"]) +
                caveat("An unnamed address is unlabelled, not unknown to the team."), tag="C09 limit · inline bars · address copy"))
    return section("holders", "Holders and ownership", body)


# ---------- 05 treasury ----------

def treasury():
    t = SNAP["tesera"]
    wk = L("tesera", "weekly")
    streams = L("tesera", "streams")
    tesera = sub("Tesera: the 30% KNTQ buyback commitment", finding(
        "Tesera has committed 30% of its gross fees to weekly KNTQ buybacks since 9 November 2026.") + metrics(
        metric("Eligible fees to date", t["eligible_fees_usd"], "usd", size="l", note="Relay fees received on chain: a measured zero"),
        metric("Owed to buybacks (30%)", t["owed_to_buyback_usd"], "usd", size="l"),
        metric("KNTQ bought back", None, size="l", html_value=status("unavailable", "Not countable"),
               note=f"Dataset records {t['kntq_bought']}, but with no buyback wallet published purchases can't be observed"),
        metric("Buyback wallet", t["buyback_wallet"], "text", size="l", html_value=status("unavailable", t["buyback_wallet"].capitalize()),
               note="Promised “before the first buyback”")) +
        cols(table(streams, [Col("stream", "Fee stream"), Col("live", "Live", "status", states={"true": ("available", "Live"), "false": ("unavailable", "Not live")}),
                             Col("tesera_fee", "Tesera's fee"), Col("fees_to_date_usd", "Fees to date", "usd")],
                   detail=[Col("activity", "Activity"), Col("evidence", "How it's checked")]),
             table(wk, [Col("week_start", "Week starting", "date"), Col("relay_fees_usd", "Eligible fees", "usd"),
                        Col("owed_to_buyback_usd", "Owed, 30%", "usd"), Col("kntq_bought", "KNTQ bought", "token", "KNTQ")]) +
             caveat("Two weeks, all zero: a table, not a chart."), ratio="3fr 2fr") +
        flag("streams.csv records “Swaps through oxley” fees as 0, but its activity is “not visible on chain per gateway”: the 0 is not an on-chain observation. Its fee cell holds raw JSON (<code>{&quot;oxley_fee&quot;: &quot;none&quot;}</code>) as stored.") +
        provenance("tesera/dashboard/snapshot.csv, streams.csv, weekly.csv", t["generated_utc"], t["block"]),
        caption="Recorded zeros vs unavailable information.", tag="C10 status · C02 missing vs zero")

    tr = L("aether", "treasury")
    a = SNAP["aether"]
    aether = sub("Aether: treasury flows in HYPE", table(tr, [Col("item", "Flow"), Col("kind", "Kind"), Col("hype", "HYPE", "token")],
                                                         total_if=lambda r: r["kind"] == "total") +
                 caveat("Totals stay directly under the rows they total, so this table is not sortable. “Fees paid in other tokens” is an estimate at today's prices.") +
                 provenance(src("aether", "treasury"), a["generated_utc"], a["block"]), tag="C09 in-place totals")
    pf = L("priors", "flows")
    p = SNAP["priors"]
    priors = sub("Priors: where the reserve goes", table(pf, [Col("contract", "Contract"), Col("direction", "Direction"),
                                                              Col("counterparty", "Counterparty"), Col("usdg", "USDG", "token"), Col("transfers", "Transfers", "count"),
                                                              Col("first", "First", "date"), Col("last", "Last", "date")]) +
                 metrics(metric("$PRIORS bought by BuyAndBack", p["priors_bought"], "token", "PRIORS", note=f"for {fmt(p['buyandback_usdg_in'], 'token', 'USDG')} received")) +
                 provenance(src("priors", "flows"), p["generated_utc"], p["block"]), tag="C09 dates")
    return section("treasury", "Treasury and value distribution", tesera + cols(aether, priors, ratio="2fr 3fr"))


# ---------- 06 additional research ----------

def research():
    inf = {r["item"]: r["usd"] for r in L("vex", "inference")}
    body = sub("Vex Inference: who funded usage?", compare(
        [{"label": "Deposited into Vex Inference", "a": inf["Deposited, all wallets"], "b": inf["From outside wallets"], "kind": "usd"}],
        "All wallets", "Outside wallets", log=False) + metrics(
        metric("From team or recycled wallets", inf["From team or recycled wallets"], "usd"),
        metric("Converted for compute", inf["Converted to USDG for compute (usage)"], "usd"),
        metric("Burned from usage", inf["Burned from usage"], "usd"),
        metric("Sent to treasury from usage", inf["Sent to treasury from usage"], "usd", note="Recorded zero")) +
        finding("Almost every dollar deposited came from team wallets or from VEX the deposit wallet had just handed out.") +
        evidence("What “team or recycled” means", bullets(
            "The wallet burned team VEX, was funded by the deposit wallet or the treasury, or is the treasury itself.",
            "The largest, 0.44 ETH, was swapped to USDG and moved to the ops wallet within 75 minutes.") +
            table(L("vex", "depositors"), [Col("wallet", "Wallet", "addr"), Col("usd", "USD", "usd"), Col("deposits", "Deposits", "count"),
                                           Col("first", "First deposit", "date"), Col("kind", "Who")], limit=5)) +
        provenance("vex/dashboard/inference.csv, depositors.csv", SNAP["vex"]["generated_utc"], SNAP["vex"]["block"]),
        caption="Used only for findings that fit no standard section.", tag="C08 paired · C11 evidence")
    return section("research", "Additional research findings", body)


# ---------- 07 transparency ----------

def transparency():
    t = SNAP["tesera"]
    checks = sorted(L("tesera", "checks"), key=lambda r: r["ok"] != "False")  # failures first
    wallets = L("tesera", "wallets")
    oc = L("orbio", "contracts")
    ow = L("orbio", "wallets")
    o = SNAP["orbio"]
    body = (
        sub("Tesera: wallets tracked, and how sure we are",
            table(wallets, [Col("role", "Role"), Col("status", "Attribution", "status", states=ADDR_STATES), Col("chain", "Chain"),
                            Col("address", "Address", "addr"), Col("native", "Native", "num"), Col("usdc", "USDC", "num"),
                            Col("last_inflow_utc", "Last inflow", "datetime")], detail=[Col("evidence", "Evidence"), Col("nonce", "Nonce", "count")]) +
            caveat("Confirmed: Tesera's own gateway data or an on-chain role says what the wallet is. Inferred: read from fund flows only.") +
            provenance(src("tesera", "wallets"), t["generated_utc"], t["block"]), tag="C10 confirmed/inferred · detail rows") +
        cols(sub("Refresh checks", table(checks, [Col("check", "Check"), Col("ok", "Result", "status", states={"true": ("available", "Passed"), "false": ("alert", "Failed")})],
                                         detail=[Col("detail", "Detail")], limit=6) +
                 flag("“buyback wallet published” passed while “buyback wallet” failed with “Not published yet”. The two checks contradict each other; both are shown as recorded.") +
                 caveat("“gateway health” failed because the data provider's quota ran out: a collection failure, not a statement about the protocol.") +
                 provenance(src("tesera", "checks"), t["generated_utc"]), tag="C10 alert"),
             sub("Orbio: what the contracts let their owners do",
                 table(oc, [Col("name", "Contract"), Col("verified", "Verified", "status", states={"true": ("available", "Verified"), "false": ("unavailable", "Not verified")}),
                            Col("proxy", "Proxy"), Col("has_upgrade_fn", "Upgrade function", "bool"), Col("address", "Address", "addr")],
                       detail=[Col("implementation", "Implementation", "addr"), Col("owner", "Owner", "addr"), Col("deployer", "Deployer", "addr"),
                               Col("admin_functions", "Admin functions")]) +
                 caveat("A function name doesn't prove who can call it: some are limited to an owner or role, a timelock, or always revert.") +
                 provenance(src("orbio", "contracts") + " (verified code on Blockscout)", o["generated_utc"]), tag="C09 detail · long identifiers"),
             ratio="2fr 3fr") +
        sub("Orbio: top 30 wallets by CREDIT bought, traded and activated",
            table(ow, [Col("wallet", "Wallet", "addr"), Col("book_bought", "Book bought", "token", compact=True), Col("dex_sold", "DEX sold", "token", compact=True),
                       Col("activated", "Activated", "token", compact=True), Col("round_trip_credit", "Book→DEX in 24h", "token", compact=True), Col("signals", "Signals")],
                  detail=[Col("book_usdg", "Book USDG", "num"), Col("book_listed", "Book listed", "num"), Col("dex_bought", "DEX bought", "num"),
                          Col("activations", "Activations", "count"), Col("activated_pct_of_bought", "Activated % of bought", "pct"),
                          Col("modal_amount_share", "Same-size share", "num"), Col("gap_cv", "Gap variation", "num")], limit=8) +
            caveat("Signals are patterns to look into, not verdicts. One operator can run many wallets.") +
            provenance(src("orbio", "wallets"), o["generated_utc"], o["block"]), tag="C09 limit · compact values · sortable")
    )
    return section("transparency", "Contracts and transparency", body)


# ---------- 08 sources ----------

def sources():
    rows = [{"project": p, "file": f"{p}/dashboard/snapshot.csv", "generated_utc": s["generated_utc"], "block": s["block"]} for p, s in SNAP.items()]
    body = (table(rows, [Col("project", "Project"), Col("file", "Snapshot file"), Col("generated_utc", "Generated", "datetime"), Col("block", "Block", "count")]) +
            evidence("Measurement definitions used on this page", bullets(
                "<b>Orbio protocol fees</b>: activation fee (CREDIT, read from each ActivationFeeCharged event, counted as $1) plus book fee (USDG, counted when swept to the Exchange's fee recipient).",
                "<b>Aether fees earned by positions</b>: the 5% fee the treasury received, divided by 0.05. Swap volume: swap fee received divided by 0.0025. Uncollected fees in open positions are not counted.",
                "<b>Vex lifetime fees</b>: sum of every fee stream found on-chain, in USD.",
                "<b>Priors fee</b>: fixed when the loan is written, 1% per 30 days of term plus any backer premium.",
                "<b>Tesera eligible fees</b>: relay fees from the two 0xbow privacy pools to the relayer.")) +
            evidence("Data flags raised while building this page", bullets(
                "Orbio all-time protocol fees include unswept book fees; the daily series does not. 30-day snapshot vs daily-row sum differ.",
                "Priors <code>min_score_hold_hours</code> holds “168h x56105”.",
                "Tesera: “buyback wallet published” passed while “buyback wallet” failed; KNTQ bought recorded as 0 though not observable; oxley swap fee recorded as 0 though not visible on chain.")) +
            caveat("No data was fetched for this page; it reads the CSVs above unchanged. Figures that come from different snapshots carry their own timestamp."))
    return section("sources", "Sources and methodology", body)


def build():
    secs = [("financial", "01 Financial"), ("activity", "02 Activity"), ("market", "03 Market"), ("holders", "04 Holders"),
            ("treasury", "05 Treasury"), ("research", "06 Research"), ("transparency", "07 Transparency"), ("sources", "08 Sources")]
    head = header("Protocol intelligence: component showcase",
                  question="W03 validation fixture. Every component of the shared presentation system, filled with real values from the five existing "
                  "investigations, in the standard section order. It is not a dashboard for any one protocol.",
                  networks=("Robinhood Chain", "Elysium", "Base"),
                  snapshots=[(p.capitalize(), s["generated_utc"], s["block"]) for p, s in SNAP.items()])
    blocks = [head, nav(secs), financial(), activity(), market(), holders(), treasury(), research(), transparency(), sources()]
    out = HERE / "showcase.html"
    out.write_text(page("Protocol intelligence: component showcase", blocks, heading=False), encoding="utf-8")
    return out


if __name__ == "__main__":
    print(build())
