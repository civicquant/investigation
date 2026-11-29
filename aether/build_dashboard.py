"""Aether dashboard (W06): the shared renderer applied to aether/dashboard/*.csv, read-only.
Financial attribution case: the app's headline counts fees across all of Elysium; Aether's own revenue is what its treasury
received. Aether-only position and volume figures are implied from the fee rates and are labelled so. No holder or contract
datasets exist for Aether, so those sections (and Token, which has no market data) are omitted.

python -m aether.build_dashboard  -> aether/dashboard/dashboard.html"""
from common.render import (H, HERE, Col, bullets, caveat, cols, columns, compare, dashboard, finding, flag, fmt, hbars, header,
                           kpis, load_csv, metric, metrics, num, provenance, records, section, share_bar, sub, table, value)

D = HERE.parent / "aether" / "dashboard"
OUT = D / "dashboard.html"


def L(name):
    return load_csv(D / f"{name}.csv")


S = L("snapshot")[0]
CMP = {r["metric"]: r for r in L("compare")}
TR = {r["item"]: r["hype"] for r in L("treasury")}
TRD = L("treasury_daily")
POOLS = L("top_pools")
DAYS = [r["day"] for r in TRD]
SNAP = provenance("aether/dashboard/snapshot.csv", S["generated_utc"], S["block"])
V3, V4, SWAP = "From V3 positions (5% fee)", "From V4 positions (5% fee)", "From swaps (0.25% fee)"
HYPE_FEES, OTHER, ALL_FEES = "Total HYPE fees received", "Fees paid in other tokens (HYPE value today)", "All fees received, in HYPE"
POS, FEES, FEES24, LPUSD, VOL, NPOOLS = ("Positions", "Fees generated (HYPE)", "Fees last 24h (HYPE)",
                                         "LP fees after Aether's cut (USD)", "Swap volume (HYPE)", "Pools")
V3C, V4C, SWC, OTH = range(4)  # colour slots: V3 positions, V4 positions, swaps, other tokens

# presentation-level checks (labelled where shown)
SHARE = round(num(CMP[FEES]["aether_only"]) / num(CMP[FEES]["app_elysium_wide"]) * 100, 2)
APP_USD_CHECK = round(num(CMP[FEES]["app_elysium_wide"]) * num(S["hype_usd"]))
IN_HYPE = round(num(TR[HYPE_FEES]) + num(TR["From selling non-HYPE fee tokens"]), 4)
OUT_HYPE = round(num(TR["Sent to stakers"]) + num(TR["Buyback reserve (unspent)"]) + num(TR["AETHER burned"]), 4)
TOP = POOLS[0]
BAD_POOLS = [r for r in POOLS if abs(num(r["fees_usd"]) / num(r["vol_usd"]) * 100 - num(r["fee_tier"])) > 0.05]


def hype(v, compact=True):
    return value(v, "token", "HYPE", compact)


def cmp_row(m, kind, unit=""):
    r = CMP[m]
    return {"label": m.replace(" (HYPE)", "").replace(" (USD)", ""), "a": r["app_elysium_wide"], "b": r["aether_only"],
            "kind": kind, "unit": unit, "note": r["aether_note"]}


def overview():
    return header(
        "Aether",
        eyebrow="Protocol intelligence",
        networks=("Elysium · 99901", "Fees in HYPE", "Liquidity manager on other DEXes' pools"),
        primary=metric("HYPE fees received by Aether's treasury", TR[HYPE_FEES], "token", "HYPE", size="xl",
                       note=H(f"Observed: fees paid in HYPE since the first fee on {fmt(S['treasury_first_fee_utc'], 'date')}. "
                              f"Other tokens are valued separately.")),
        supporting=(metric("Fees paid in other tokens", TR[OTHER], "token", "HYPE", basis="Estimated", note="at today's prices"),
                    metric("Fees earned by Aether positions", CMP[FEES]["aether_only"], "token", "HYPE", basis="Implied", note="gross LP fees"),
                    metric("App headline, Elysium-wide", CMP[FEES]["app_elysium_wide"], "token", "HYPE", note="every pool on Elysium"),
                    metric("Aether share of the headline", SHARE, "pct", basis="Implied")),
        findings=[
            H(f"The app's “Total fees generated” counts LP fees across <b>all of Elysium</b>. Aether's positions account for about "
              f"<b>{fmt(SHARE, 'pct', compact=True)}</b> of it, an implied figure."),
            H(f"Aether's own revenue is its treasury receipts: {hype(TR[HYPE_FEES])} paid in HYPE, plus other tokens worth an "
              f"estimated {hype(TR[OTHER])}."),
            H(f"<b>{value(CMP[POS]['aether_only'], 'count')}</b> Aether position NFTs against {value(CMP[POS]['app_elysium_wide'], 'count')} "
              "positions in the app's feed."),
            H(f"No buyback has happened: AETHER burned is {fmt(TR['AETHER burned'], 'token')} and {hype(TR['Buyback reserve (unspent)'])} sits in "
              f"the reserve; {hype(TR['Sent to stakers'])} went to stakers."),
            H(f"The top pool's LPs earned {hype(TOP['fees_hype'])} in 24 hours, about ten times everything the treasury has received."),
        ],
        question="The app shows large “Total fees generated”, but the treasury holds little. Whose fees is the headline counting?",
        snapshots=[("On-chain snapshot", S["generated_utc"], S["block"]),
                   ("App feed (/v1/stats, /v1/pools)", S["generated_utc"], "aether-indexer, read at the snapshot"),
                   ("Treasury daily series", None, f"{fmt(DAYS[0], 'date')} – {fmt(DAYS[-1], 'date')}, UTC days")],
        about=H("<p>Aether manages liquidity positions in pools run by other DEXes on Elysium (Uniswap, ElysPump, Kleos and others); it owns "
                "no pools. It takes 5% of the LP fees its positions collect and 0.25% of swaps through its router, paid to its treasury. "
                "The treasury splits HYPE between stakers and a buyback reserve; other tokens are meant to be swapped to HYPE first.</p>"))


def financial():
    received = sub("Aether's revenue: what reached the treasury", kpis(
        metric("HYPE fees received", TR[HYPE_FEES], "token", "HYPE", size="xl",
               note="HYPE and wrapped HYPE transferred in as fees: observed"),
        metric("From V3 positions", TR[V3], "token", "HYPE", size="l", note="5% of LP fees collected"),
        metric("From V4 positions", TR[V4], "token", "HYPE", size="l", note="5% of LP fees collected"),
        metric("From swaps", TR[SWAP], "token", "HYPE", size="l", note="0.25% fee; payer assumed to be Aether's router"),
        metric("Fees paid in other tokens", TR[OTHER], "token", "HYPE", size="l", basis="Estimated",
               note=f"{S['non_hype_tokens_in_treasury']} tokens at today's prices; unpriced tokens count as 0")) +
        cols(share_bar([("V3 positions (5% fee)", TR[V3], V3C), ("V4 positions (5% fee)", TR[V4], V4C), ("Swaps (0.25% fee)", TR[SWAP], SWC)],
                       "token", "HYPE", title="HYPE fees received, by source", total_label="HYPE fees received",
                       note="HYPE-paid fees only. The estimate for other tokens is kept out of this bar."),
             columns(DAYS, [("V3 positions", [r["v3_positions"] for r in TRD], V3C), ("V4 positions", [r["v4_positions"] for r in TRD], V4C),
                            ("Swaps", [r["swaps"] for r in TRD], SWC)], "token", "HYPE", labels=True, height=200,
                     title="HYPE fees into the treasury per day", note="Stacked: three separate fee sources. Five UTC days since the treasury deployed."),
             ratio="2fr 3fr") +
        caveat(f"“All fees received, in HYPE” ({hype(TR[ALL_FEES])}) adds the estimate for other tokens to the observed HYPE fees, so it is "
               "an estimate too. Uncollected fees in open positions are not counted: Aether takes its cut only on collect, remove or close."))

    scopes = sub("Whose fees: the app headline, Aether's positions and Aether's treasury", metrics(
        metric("App headline: fees generated", CMP[FEES]["app_elysium_wide"], "token", "HYPE", size="l", note="LP fees in every pool on Elysium"),
        metric("Gross LP fees in Aether positions", CMP[FEES]["aether_only"], "token", "HYPE", size="l", basis="Implied",
               note="treasury's 5% position fees (HYPE and other tokens) ÷ 0.05"),
        metric("Kept by Aether's LPs, USD", CMP[LPUSD]["aether_only"], "usd", size="l", basis="Implied", note="after Aether's 5%, at today's HYPE price"),
        metric("Received by the treasury, all tokens", TR[ALL_FEES], "token", "HYPE", size="l", basis="Estimated", note="observed HYPE + estimated other tokens")) +
        compare([cmp_row(FEES, "token", "HYPE"), cmp_row(FEES24, "token", "HYPE"), cmp_row(LPUSD, "usd")],
                "Elysium-wide (app headline)", "Aether only", title="Fee metrics under the two scopes",
                note="Aether-only values are implied from the fees its treasury received.") +
        flag(f"The app-wide “LP fees after Aether's cut” ({value(CMP[LPUSD]['app_elysium_wide'], 'usd')}) equals fees generated × the HYPE price "
             f"({fmt(CMP[FEES]['app_elysium_wide'], 'token')} × {fmt(S['hype_usd'], 'price')} ≈ {fmt(APP_USD_CHECK, 'usd')}) with no deduction, "
             "while the Aether-only value has Aether's 5% taken off. The two are not on quite the same basis; both are shown as stored.") +
        caveat("Implied, not read directly: fees earned by Aether positions are the 5% fee the treasury received divided by 0.05, with "
               "other tokens at today's prices. Fees from 5 to 7 Nov, before the treasury was deployed, are not in any Aether figure."))
    return section("financial", "Financial performance and revenue", received + scopes,
                   lede="Two different things are called fees here: gross LP fees earned by liquidity providers, and the cut Aether's "
                        "treasury receives. Only the second is Aether's revenue.",
                   prov=provenance("aether/dashboard/treasury.csv, treasury_daily.csv, compare.csv, snapshot.csv", S["generated_utc"], S["block"]))


def activity():
    body = sub("Positions and volume under the two scopes", metrics(
        metric("Aether position NFTs minted", CMP[POS]["aether_only"], "count", size="l", note="ShapeManager + ShapeManagerV4; 150 still open"),
        metric("Swap volume through Aether", CMP[VOL]["aether_only"], "token", "HYPE", size="l", basis="Implied", note="swap fee received ÷ 0.0025"),
        metric("Fees earned by Aether positions, last 24h", CMP[FEES24]["aether_only"], "token", "HYPE", size="l", basis="Implied"),
        metric("Pools owned by Aether", None, size="l", html_value=H('<span class="d-na">None</span>'), note="it deposits into other DEXes' pools")) +
        compare([cmp_row(POS, "count"), cmp_row(VOL, "token", "HYPE"), cmp_row(NPOOLS, "count")],
                "Elysium-wide (app feed)", "Aether only", title="Activity under the two scopes",
                note="Values differ by up to five orders of magnitude. On a linear scale Aether's bars are barely visible; "
                     "the last column gives the ratio.") +
        caveat("The contract paying the 0.25% swap fee into the treasury is assumed to be Aether's swap router; this is not confirmed."))
    return section("activity", "Protocol activity and adoption", body,
                   lede="The app's feed counts every position and swap on Elysium; Aether's own activity is a small part of it.",
                   prov=provenance("aether/dashboard/compare.csv", S["generated_utc"], S["block"]))


def treasury():
    rows = L("treasury")
    flows = sub("Where the treasury's HYPE went", cols(
        share_bar([("Sent to stakers", TR["Sent to stakers"], V3C), ("Buyback reserve (unspent)", TR["Buyback reserve (unspent)"], SWC),
                   ("AETHER burned", TR["AETHER burned"], OTH)], "token", "HYPE", title="HYPE distributed or held",
                  total_label="Distributed or held", note="AETHER burned is a recorded zero: no buyback has been executed."),
        metrics(metric("HYPE fees received", TR[HYPE_FEES], "token", "HYPE", size="m"),
                metric("From selling non-HYPE fee tokens", TR["From selling non-HYPE fee tokens"], "token", "HYPE", size="m",
                       note="conversions, kept separate from fees"),
                metric("Sent to stakers", TR["Sent to stakers"], "token", "HYPE", size="m"),
                metric("Buyback reserve, unspent", TR["Buyback reserve (unspent)"], "token", "HYPE", size="m")), ratio="3fr 2fr") +
        flag(f"HYPE in (fees {fmt(TR[HYPE_FEES], 'token')} + token sales {fmt(TR['From selling non-HYPE fee tokens'], 'token')} = {fmt(IN_HYPE, 'token')}) "
             f"and HYPE out or held (stakers + reserve + burned = {fmt(OUT_HYPE, 'token')}) differ by {fmt(round(OUT_HYPE - IN_HYPE, 4), 'token')} HYPE. "
             "The source does not explain the difference; nothing is adjusted.") +
        caveat("Per the docs, other fee tokens are swapped to HYPE before the split. The research notes record that conversions started on "
               "10 Nov and their proceeds went to stakers, which is why stakers received more than the buyback reserve.") +
        records("Treasury flows table", table(rows, [Col("item", "Flow"), Col("kind", "Kind"), Col("hype", "HYPE", "token")],
                                             total_if=lambda r: r["kind"] == "total") +
                caveat("Totals sit directly under the rows they total, so the table is not sortable. “Fees paid in other tokens” is an estimate.")))
    return section("treasury", "Treasury and value distribution", flows,
                   lede="The treasury splits HYPE between stakers and a buyback reserve for AETHER.",
                   prov=provenance("aether/dashboard/treasury.csv", S["generated_utc"], S["block"]))


def research():
    items = [{"label": f"{r['pair']} · {r['venue']} {r['v']}", "value": r["fees_hype"], "slot": V4C,
              "sub": f"{fmt(r['fee_tier'], 'pct')} tier · {fmt(r['vol_usd'], 'usd', compact=True)} volume"} for r in POOLS]
    items.append({"label": "Aether treasury, all fees ever received", "value": TR[ALL_FEES], "slot": SWC, "sub": "lifetime, estimated; for comparison"})
    body = sub("A single pool's LP fees in one day, against Aether's lifetime", finding(
        f"The top pool on Elysium, {TOP['pair']}, earned {hype(TOP['fees_hype'])} for its LPs in 24 hours: about ten times everything "
        f"Aether's treasury has received ({hype(TR[ALL_FEES])}). Every pool like this feeds the app's headline.") +
        hbars(items, "token", "HYPE", title="LP fees, last 24 hours, top 8 pools on Elysium (HYPE)",
              note="Last bar: Aether's lifetime treasury receipts, for scale.") +
        flag(f"The original headline said a single pool “out-earns Aether's lifetime in a day”. That holds against treasury receipts "
             f"({hype(TR[ALL_FEES])}) but not against gross fees earned by Aether positions ({hype(CMP[FEES]['aether_only'])}, implied): "
             f"the top pool's 24 hours are about half of that. The wording here compares like with like.") +
        (flag(", ".join(f"{r['pair']} ({fmt(r['fee_tier'], 'pct')} tier)" for r in BAD_POOLS) +
              f": LP fees are far above fee tier × volume, and {BAD_POOLS[0]['pair']} and {BAD_POOLS[-1]['pair']} report the same 24-hour volume "
              f"({fmt(BAD_POOLS[0]['vol_usd'], 'usd')}). Shown as recorded by the app's indexer.") if BAD_POOLS else "") +
        records("Top pools table", table(POOLS, [Col("pair", "Pool"), Col("venue", "DEX"), Col("v", "Type", minor=True),
                                                 Col("fee_tier", "Fee tier", "pct", minor=True), Col("vol_usd", "Volume 24h", "usd", compact=True, minor=True),
                                                 Col("fees_usd", "LP fees 24h", "usd", compact=True), Col("fees_hype", "LP fees 24h", "token", "HYPE")])))
    return section("research", "Additional research findings", body,
                   lede="How large the pools behind the app's headline are, compared with Aether's own receipts.",
                   prov=provenance("aether/dashboard/top_pools.csv (app feed /v1/pools)", S["generated_utc"], S["block"], period="last 24 hours"))


def sources():
    files = [("snapshot", "Snapshot time, HYPE price, headline totals"), ("compare", "Same metric, app-wide vs Aether-only"),
             ("treasury", "Treasury flows in HYPE"), ("treasury_daily", "HYPE fees per day by source"),
             ("top_pools", "Top 8 pools by 24h LP fees (app feed)")]
    rows = [{"file": f"aether/dashboard/{f}.csv", "what": w, "rows": str(len(L(f)))} for f, w in files]
    body = sub("Data used", table(rows, [Col("what", "Contents"), Col("file", "File", minor=True), Col("rows", "Rows", "count", minor=True)], sort=False) +
               provenance("Aether indexer feed (aether-indexer.onrender.com /v1/stats, /v1/pools); Elysium transfers into and out of the treasury",
                          S["generated_utc"], S["block"], basis=f"HYPE {fmt(S['hype_usd'], 'price')} at the snapshot; "
                                                                 "no data was fetched to build this page")) + cols(
        sub("Method and limits", fold=True, caption="How Aether-only figures are implied, and what is not counted.", body=bullets(
            "Headline figures come from the app's public indexer feed, read at the snapshot time. The app captions them “Elysium-wide totals”.",
            "Fees earned by Aether positions = the 5% fee the treasury received ÷ 0.05. Swap volume = swap fee received ÷ 0.0025.",
            "Fees in other tokens are valued at today's prices; unpriced tokens count as 0. Several treasury tokens are look-alike or spam tokens.",
            "Position contracts went live on 5 Nov; the treasury on 7 Nov, so fees from 5 to 7 Nov are not in these numbers.")),
        sub("Data flags raised while building this page", bullets(
            "The original page said other tokens “sit in the treasury unswapped and are left out”, and that only HYPE was counted. The newer "
            "CSVs value other tokens at today's prices and record HYPE from selling them. This page follows the CSVs and shows the estimate separately.",
            "The research notes (10 Nov, block ≈3.95M) quote a $496K headline, 136,056 vs 91 positions and ≈4.5 HYPE received. The CSVs "
            f"(11 Nov, block {fmt(S['block'], 'count')}) record {fmt(CMP[POS]['app_elysium_wide'], 'count')} vs {fmt(CMP[POS]['aether_only'], 'count')} "
            f"positions and {fmt(TR[HYPE_FEES], 'token')} HYPE. Different reads; the page uses the CSVs.",
            "App-wide LP fees in USD carry no 5% deduction; Aether-only does.",
            "Treasury HYPE in vs out or held differs by a few thousandths of a HYPE.",
            "Two top-pool rows have fees inconsistent with their fee tier and a shared volume figure.")))
    return section("sources", "Sources and methodology", body)


def build():
    OUT.write_text(dashboard("Aether · protocol intelligence", overview(), [
        ("financial", "Financial", financial()), ("activity", "Activity", activity()),
        ("token", "Token", None),        # no AETHER market data in the source
        ("holders", "Holders", None),    # no holder dataset collected for Aether
        ("treasury", "Treasury", treasury()), ("research", "Top pools", research()),
        ("contracts", "Contracts", None),  # no contract-attribute dataset for Aether
        ("sources", "Sources", sources())]), encoding="utf-8")
    return OUT


if __name__ == "__main__":
    print(build())
