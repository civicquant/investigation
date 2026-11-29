"""Tesera dashboard (W06): the shared renderer applied to tesera/dashboard/*.csv, read-only.
Sparse-data case: almost every financial figure is a recorded zero or cannot be observed, so the page uses status
indicators, metrics and evidence tables, and no charts (nothing varies). No holder data or contract attributes exist
for Tesera, so the Holders section is omitted; tracked wallets carry Contracts and transparency.

python -m tesera.build_dashboard  -> tesera/dashboard/dashboard.html"""
from common.render import (H, HERE, Col, bullets, caveat, cols, dashboard, finding, flag, fmt, header, kpis, load_csv, metric,
                           metrics, provenance, section, status, sub, table)

D = HERE.parent / "tesera" / "dashboard"
OUT = D / "dashboard.html"


def L(name):
    return load_csv(D / f"{name}.csv")


S = L("snapshot")[0]
STREAMS = L("streams")
WEEKLY = L("weekly")
WALLETS = L("wallets")
CHECKS = L("checks")
CHK = {r["check"]: r for r in CHECKS}
W = {r["role"]: r for r in WALLETS}
OWN = [r for r in WALLETS if r["chain"] == "elysium"]   # Tesera's disclosed infrastructure
THIRD = [r for r in WALLETS if r["chain"] == "base"]    # fee recipients found in a prepared bridge
START = WEEKLY[0]["week_start"]
SNAP = provenance("tesera/dashboard/snapshot.csv", S["generated_utc"], S["block"])
ATTR = {"confirmed": ("confirmed", "Confirmed"), "inferred": ("inferred", "Inferred")}
UNPUBLISHED = status("unavailable", "Not published")
NOT_COUNTABLE = status("unavailable", "Not countable")

# How each fee stream's "fees to date" is known. Restates the evidence and activity columns of streams.csv as a status;
# keyed by the stored stream name so a renamed stream shows "—" rather than a guessed basis.
BASIS = {"Relay fees, private withdrawals": ("confirmed", "Observed on chain"),
         "Swaps through oxley": ("unavailable", "Not visible on chain"),
         "Bridges through oxley": ("inferred", "Fees traced to non-Tesera wallets"),
         "Hyperliquid builder fees": ("neutral", "Not live")}
STREAM_VIEW = [{**r, "basis": BASIS.get(r["stream"], ("", ""))[0]} for r in STREAMS]


def overview():
    return header(
        "Tesera",
        eyebrow="Protocol intelligence",
        networks=("Elysium · 99901", "Buyback token: KNTQ", "Bridge fees traced on Base"),
        primary=metric("Buyback-eligible fees to date", S["eligible_fees_usd"], "usd", size="xl", compact=False,
                       note=f"Observed zero: relay fees received on chain since {fmt(START, 'date')}"),
        supporting=(metric("Owed to buybacks (30%)", S["owed_to_buyback_usd"], "usd", compact=False, note="30% of eligible fees"),
                    metric("KNTQ bought back", None, html_value=NOT_COUNTABLE, note="no buyback wallet to observe"),
                    metric("Buyback wallet", None, html_value=UNPUBLISHED, note="promised “before the first buyback”"),
                    metric("Fee streams live", sum(r["live"] == "True" for r in STREAMS), "count", note=f"of {len(STREAMS)} listed")),
        findings=[
            "No Tesera fee recipient appears in any fee path checked, so no buyback-eligible fees are visible on chain.",
            "Both privacy pools are empty and the relayer has never sent a transaction: the one fee Tesera would collect directly has not started.",
            "Swap and bridge fees go to two wallets that are not Tesera's (most likely Enso and oxley; inferred from fund flows).",
            "The buyback wallet is unpublished, so a recorded zero for KNTQ bought cannot rule out purchases from an undisclosed wallet.",
            "Two refresh checks failed: one is a data-provider quota, not a protocol failure; the other contradicts a passing check.",
        ],
        question="Is anything flowing into Tesera's 30% KNTQ buyback?",
        snapshots=[("Snapshot", S["generated_utc"], S["block"]), ("Weekly records", None, f"{len(WEEKLY)} weeks from {fmt(START, 'date')}")],
        about=H("<p>Tesera (teseralab.com) runs an MCP gateway for AI agents on Elysium. From 9 November 2026 it has committed 30% of its "
                "gross fees to a weekly KNTQ buyback from a public wallet. The fee list comes from teseralab.com/docs#/buybacks: relay fees "
                "on private withdrawals, fees on swaps, bridges and partner products, Hyperliquid builder fees once added, and any later "
                "paid feature. Elysium gas is excluded.</p>"))


def financial():
    streams = table(STREAM_VIEW, [
        Col("stream", "Fee stream"),
        Col("live", "Live", "status", states={"true": ("available", "Live"), "false": ("unavailable", "Not live")}),
        Col("fees_to_date_usd", "Fees to date", "usd"),
        Col("basis", "How the figure is known", "status", states={st[0]: st for st in BASIS.values()}, minor=True),
        Col("tesera_fee", "Tesera's fee", minor=True)],
        detail=[Col("activity", "Activity"), Col("evidence", "How it's checked")], sort=False)
    body = sub("Fees Tesera earns", kpis(
        metric("Buyback-eligible fees to date", S["eligible_fees_usd"], "usd", size="xl", compact=False,
               note=f"Relay fees received on chain since {fmt(START, 'date')}: an observed zero, not a missing value"),
        metric("Owed to buybacks (30%)", S["owed_to_buyback_usd"], "usd", size="l", compact=False),
        metric("Fee streams live", sum(r["live"] == "True" for r in STREAMS), "count", size="l", note=f"of {len(STREAMS)} on the buybacks page"),
        metric("Tesera fee recipient in a fee path", None, size="l", html_value=status("unavailable", "None found"),
               note="relay, swap and bridge paths checked")) +
        streams +
        flag("streams.csv records swap fees through oxley as $0, but the activity column says they are “not visible on chain per gateway”: "
             "that 0 comes from a gateway quote, not an on-chain observation. Its fee cell holds raw JSON "
             "(<code>{&quot;oxley_fee&quot;: &quot;none&quot;}</code>), shown as stored.") +
        caveat("Fees Tesera earns off chain, or into wallets it hasn't disclosed, can't be seen here. The deposit vetting fee "
               "(50 bps, taken by the 0xbow Entrypoint) is not on the buybacks page's fee list and is not counted as eligible."))
    return section("financial", "Financial performance and revenue", body,
                   lede="Revenue that counts toward the buyback is Tesera's own fees from the listed streams. On chain, none has arrived.",
                   prov=provenance("tesera/dashboard/snapshot.csv, streams.csv", S["generated_utc"], S["block"]))


def activity():
    relay = W["Relay fee recipient (relayer)"]
    ops = W["Tesera ops wallet"]
    body = sub("Is anything using the fee paths?", metrics(
        metric("Privacy pools", None, html_value=H(STREAMS[0]["activity"]), note="HYPE and USDC pools combined"),
        metric("Relayer transactions sent", relay["nonce"], "count", note="nonce at the snapshot"),
        metric("Ops wallet transactions", ops["nonce"], "count", note="nonce; holds the Entrypoint's owner role"),
        metric("Swaps and bridges via the gateway", None, html_value=status("unavailable", "Not visible on chain"),
               note="the gateway sets no integrator fee")) +
        caveat("A relayed withdrawal is the only path where Tesera's own address is the fee recipient. With no deposits, "
               "there is nothing to withdraw and so nothing to relay."))
    return section("activity", "Protocol activity and adoption", body,
                   lede="Adoption is measured through the fee paths: deposits into the privacy pools and transactions by Tesera's wallets.",
                   prov=provenance("tesera/dashboard/streams.csv, wallets.csv", S["generated_utc"], S["block"]))


def token():
    body = sub("Prices at the snapshot", metrics(
        metric("KNTQ price", S["kntq_usd"], "price", size="l", note="the buyback token"),
        metric("HYPE price", S["hype_usd"], "price", size="l", note="Elysium's gas token")) +
        caveat("Oxley quotes through the Tesera gateway at the snapshot. No KNTQ supply, market capitalisation or holder data is recorded."))
    return section("token", "Token and market information", body, prov=SNAP)


def treasury():
    wk = table(WEEKLY, [Col("week_start", "Week starting", "date"), Col("relay_fees_usd", "Eligible fees", "usd"),
                        Col("owed_to_buyback_usd", "Owed, 30%", "usd"), Col("kntq_bought", "KNTQ bought (recorded)", "token", minor=True),
                        Col("kntq_bought_usd", "KNTQ bought, USD (recorded)", "usd", minor=True)], sort=False)
    body = sub("The 30% KNTQ buyback commitment", metrics(
        metric("Committed share of gross fees", None, size="l", html_value="30%", note=f"weekly, since {fmt(START, 'date')}"),
        metric("Owed to buybacks", S["owed_to_buyback_usd"], "usd", size="l", compact=False, note="observed zero"),
        metric("KNTQ bought back", None, size="l", html_value=NOT_COUNTABLE, note=f"dataset records {S['kntq_bought']}"),
        metric("Buyback wallet", None, size="l", html_value=UNPUBLISHED, note=CHK["buyback wallet"]["detail"])) +
        cols(wk + caveat(f"{len(WEEKLY)} weeks, every value zero: a table, not a chart."),
             finding("The recorded zero for KNTQ bought is what the collector found, not proof that nothing was bought: until Tesera "
                     "publishes the buyback wallet, purchases made from any other wallet cannot be counted.", "Reading.") +
             caveat("Nothing is owed yet because no eligible fee has been observed, so the absence of purchases is consistent with the "
                    "commitment so far."), ratio="3fr 2fr"))
    return section("treasury", "Treasury and value distribution", body,
                   lede="Value distribution here is the buyback: 30% of gross fees, paid out weekly as KNTQ purchases.",
                   prov=provenance("tesera/dashboard/snapshot.csv, weekly.csv, checks.csv", S["generated_utc"], S["block"],
                                   period=f"weeks starting {fmt(START, 'date')} – {fmt(WEEKLY[-1]['week_start'], 'date')}"))


def research():
    body = sub("Where swap and bridge fees actually go", finding(
        "A 10 USDC bridge from Base to Elysium, prepared through the gateway and never signed, runs through Enso's router. Its "
        "“oxley 0.25%” fee is two USDC transfers of 0.125% each, and neither goes to a Tesera address.") +
        table(THIRD, [Col("role", "Recipient", under="address"),
                      Col("status", "Attribution", "status", states=ATTR),
                      Col("usdc", "USDC held", "token", minor=True), Col("last_inflow_utc", "Last inflow", "datetime", minor=True)],
              detail=[Col("evidence", "Evidence"), Col("native", "ETH held", "num"), Col("nonce", "Nonce", "count")], sort=False) +
        caveat("Both owners are inferred from fund flows. Split A is a 2-of-4 Safe that has collected small fees through Enso routers since "
               "2025; split B is an EOA whose only inflow is 0.006018 USDC. Neither is confirmed by Enso or oxley.") +
        bullets("Swaps: the gateway's quote returns <code>oxley_fee: none</code>, so no integrator fee is set.",
                "Bridges: the fee-split check passes while every fee recipient is one of these two known wallets; a new recipient raises an alert.",
                "Hyperliquid builder fees: not live (docs: “once they are added”)."))
    return section("research", "Fee path verification", body,
                   lede="Each refresh re-checks the swap and bridge fee paths, to see whether any fee reaches a Tesera wallet.",
                   prov=provenance("tesera/dashboard/wallets.csv, streams.csv, checks.csv", S["generated_utc"], S["block"]))


def contracts():
    failed = sorted(CHECKS, key=lambda r: r["ok"] != "False")
    wallets = sub("Tesera's wallets and contracts, and how sure we are", table(OWN, [
        Col("role", "Role", under="address"), Col("status", "Attribution", "status", states=ATTR),
        Col("native", "HYPE", "num", minor=True), Col("last_inflow_utc", "Last inflow", "datetime", minor=True)],
        detail=[Col("evidence", "Evidence"), Col("usdc", "USDC", "num"), Col("nonce", "Nonce", "count")], sort=False) +
        caveat("Confirmed: Tesera's own gateway data or an on-chain role says what the address is. Inferred: read from fund flows only. "
               "No verified-code attributes were collected for these contracts."))
    checks = sub("Refresh checks", table(failed, [Col("check", "Check"), Col("ok", "Result", "status",
                                                                             states={"true": ("available", "Passed"), "false": ("alert", "Failed")})],
                                         detail=[Col("detail", "Detail")], limit=4, sort=False) +
                 flag(f"“buyback wallet published” passed while “buyback wallet” failed with “{CHK['buyback wallet']['detail']}”. "
                      "The two checks contradict each other; both are shown as recorded.") +
                 caveat("“gateway health” failed because the gateway's RPC provider was over its monthly request quota: a data-collection "
                        "failure, not evidence that the protocol stopped working."))
    return section("contracts", "Contracts and transparency", cols(wallets, checks, ratio="3fr 2fr"),
                   lede="Addresses Tesera's gateway names, what each one is, and the automated checks run at each refresh.",
                   prov=provenance("tesera/dashboard/wallets.csv, checks.csv", S["generated_utc"], S["block"]))


def sources():
    files = [("snapshot", "Prices, buyback state, totals"), ("streams", "Fee streams and how each is checked"),
             ("weekly", "Weekly eligible fees and purchases"), ("wallets", "Tracked addresses with attribution"),
             ("checks", "Refresh checks and alerts")]
    rows = [{"file": f"tesera/dashboard/{f}.csv", "what": w, "rows": str(len(L(f)))} for f, w in files]
    body = sub("Data used", table(rows, [Col("what", "Contents"), Col("file", "File", minor=True), Col("rows", "Rows", "count", minor=True)], sort=False) +
               provenance("Tesera gateway (mcp.teseralab.com), Elysium and Base transfers", S["generated_utc"], S["block"],
                          basis="no data was fetched to build this page; it reads the CSVs above unchanged")) + cols(
        sub("Method and limits", fold=True, caption="How fees, wallets and prices were read, and what can't be seen.", body=bullets(
            "Relay fees are inflows to the relayer from the two 0xbow privacy pools. The gateway names the relayer as fee recipient at 100 bps.",
            "Swap and bridge fees are checked by asking the gateway for a quote and preparing a 10 USDC bridge from Base, which is never signed.",
            "Fees earned off chain or in undisclosed wallets can't be seen. Until the buyback wallet is published, KNTQ purchases can't be counted.",
            "Prices are oxley quotes through the Tesera gateway at the snapshot.")),
        sub("Data flags raised while building this page", bullets(
            "Checks “buyback wallet published” (passed) and “buyback wallet” (failed, not published) contradict each other.",
            f"KNTQ bought is recorded as {S['kntq_bought']} although purchases can't be observed without a published wallet: shown as not countable.",
            "Swap fees through oxley are recorded as 0 though not visible on chain; the fee cell holds raw JSON.",
            "“gateway health” failed on the data provider's request quota, not on protocol behaviour.")))
    return section("sources", "Sources and methodology", body)


def build():
    OUT.write_text(dashboard("Tesera · protocol intelligence", overview(), [
        ("financial", "Financial", financial()), ("activity", "Activity", activity()), ("token", "Token", token()),
        ("holders", "Holders", None),  # no holder data collected for Tesera
        ("treasury", "Buyback", treasury()), ("research", "Fee paths", research()),
        ("contracts", "Wallets", contracts()), ("sources", "Sources", sources())]), encoding="utf-8")
    return OUT


if __name__ == "__main__":
    print(build())
