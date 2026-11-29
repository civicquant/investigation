"""Vex dashboard (W06): the shared renderer and modules applied to vex/dashboard/*.csv, read-only.
Revenue attribution case: every fee stream found on chain, where each one went (treasury vs team wallets, inferred),
usage, the token market (FDV and Blockscout market cap at different times), holders and contracts.

python -m vex.build_dashboard  -> vex/dashboard/dashboard.html"""
from common.modules import contracts_module, holders_module
from common.render import (H, HERE, Col, bullets, caveat, cols, columns, compare, dashboard, evidence, finding, flag, fmt, hbars,
                           header, kpis, load_csv, metric, metrics, num, provenance, records, section, share_bar, sub, table, value)

D = HERE.parent / "vex" / "dashboard"
OUT = D / "dashboard.html"


def L(name):
    return load_csv(D / f"{name}.csv")


S = L("snapshot")[0]
STREAMS = L("streams")
INF = {r["item"]: r["usd"] for r in L("inference")}
DEP = L("depositors")
PAYERS = L("fee_payers")
DL = L("downloads")
HH = L("holders_history")
MKT = HH[0]
SNAP = provenance("vex/dashboard/snapshot.csv", S["generated_utc"], S["block"])
TEAM, TREAS, OPS, OTHER = range(4)  # colour slots: team wallets, treasury, ops wallet, other
WIN, MAC, LIN = 0, 1, 2

# presentation-level sums of streams.csv, by recorded recipient (labelled where shown)
TOTAL = round(sum(num(r["usd"]) for r in STREAMS), 2)
BY = {}
for r in STREAMS:
    BY[r["went_to"]] = round(BY.get(r["went_to"], 0) + num(r["usd"]), 2)
TO_TREASURY = round(sum(u for k, u in BY.items() if k.startswith("Treasury")), 2)
FDV_X = round(num(S["fdv_usd"]) / TOTAL)
MCAP_SUPPLY = round(num(MKT["market_cap_usd"]) / num(MKT["price_usd"]) / 1e6)  # implied supply, millions
PEAK = max(PAYERS, key=lambda r: num(r["fee_payers"]))


def month(m):
    return fmt(m + "-01", "date")[2:]  # "Aug 2026"


def overview():
    return header(
        "Vex",
        eyebrow="Protocol intelligence",
        networks=("Robinhood Chain · 4663", "Also Base, Ethereum, BNB Chain", "Token: VEX"),
        primary=metric("Lifetime fees found, all streams", TOTAL, "usd", size="xl",
                       note="Sum of every fee stream found on chain since launch on 3 Jul, at today's prices"),
        supporting=(metric("Reached the treasury", TO_TREASURY, "usd", note="including fees spent on a VEX burn"),
                    metric("Passed to team wallets", BY.get("Team wallets"), "usd", basis="Inferred", note="Lighter perps fees"),
                    metric("VEX fully diluted value", S["fdv_usd"], "usd", note=f"{fmt(S['generated_utc'], 'date')}, DexScreener"),
                    metric("Outside wallets using Inference", S["outside_depositors"], "count", note=H(f"deposited {value(INF['From outside wallets'], 'usd')}"))),
        findings=[
            H(f"Lifetime fees across every stream found come to about <b>{fmt(TOTAL, 'usd', compact=True)}</b>; the token's FDV is about {FDV_X}× that."),
            H(f"The largest stream, Lighter perps fees ({value(BY.get('Team wallets'), 'usd', compact=True)}), went to wallets labelled team "
              "(inferred from fund flows), not to the treasury or a buyback."),
            H(f"Wallets paying the 0.25% swap fee peaked at <b>{fmt(PEAK['fee_payers'], 'count')}</b> in {month(PEAK['month'])} and fell to "
              f"{fmt(PAYERS[-1]['fee_payers'], 'count')} in {month(PAYERS[-1]['month'])} (to 11 Nov)."),
            H(f"Of {value(INF['Deposited, all wallets'], 'usd')} deposited into Vex Inference, {value(INF['From team or recycled wallets'], 'usd')} came from "
              "team or recycled wallets."),
            "Desktop releases ship often, but download counts split almost evenly across Windows, macOS and Linux, which is unusual for real users.",
        ],
        question="How much revenue and money actually flow through Vex, and how many people use it?",
        snapshots=[("Chain snapshot", S["generated_utc"], S["block"]),
                   ("Holders, VEX market cap", MKT["time"], "Blockscout"),
                   ("Downloads", None, "GitHub releases, read time not recorded"),
                   ("Contract attributes", None, "Blockscout verified code, read time not recorded")],
        about=H("<p>Vex Desktop charges 0.25% on swaps and bridges (paid to the treasury) and an integrator fee on Lighter perps (paid to a "
                "separate collector). Vex Inference adds a 15% share on AI usage, billed off chain against an in-app balance funded by VEX "
                "deposits. The team's stated policy is that 85% of fees buy back and burn VEX; this is policy, not code.</p>"
                "<p>Nothing here is investment advice.</p>"))


def financial():
    att = [("Passed to team wallets (inferred)", BY.get("Team wallets"), TEAM), ("Treasury, then a VEX burn", BY.get("Treasury, burned"), OTHER),
           ("Treasury", BY.get("Treasury"), TREAS), ("Ops wallet (Inference compute)", BY.get("Ops wallet"), OPS)]
    body = sub("Fee streams and where they went", kpis(
        metric("Lifetime fees found, all streams", TOTAL, "usd", size="xl", note="sum of streams.csv; older flows at today's prices"),
        metric("Reached the treasury", TO_TREASURY, "usd", size="l", note="swap fees on four chains, incl. those used for the Aug 30 burn"),
        metric("Passed to team wallets", BY.get("Team wallets"), "usd", size="l", basis="Inferred", note="Lighter perps fees via the collector"),
        metric("Inference, converted for compute", BY.get("Ops wallet"), "usd", size="l"),
        metric("Hyperliquid builder fees", next(r["usd"] for r in STREAMS if r["stream"] == "Hyperliquid builder fees"), "usd", size="l",
               compact=False, note="recorded zero on the treasury address")) +
        cols(hbars([{"label": r["stream"], "value": r["usd"], "slot": {"Team wallets": TEAM, "Ops wallet": OPS, "Treasury, burned": OTHER}.get(r["went_to"], TREAS),
                     "sub": f"{r['went_to'] or 'No recipient'} · {r['note']}"} for r in STREAMS], "usd",
                   title="Fees by stream, lifetime (USD)", note="Ranked by amount; colour = recipient."),
             share_bar(att, "usd", title="Where the fees went", total_label="All streams with a recipient",
                       note="Fee source composition by recorded recipient."),
             ratio="3fr 2fr") +
        finding("Almost all observed fee revenue is one stream, Lighter perps fees. It was withdrawn by the collector and passed to team "
                "wallets; it never reached the treasury or a buyback. The fee was cut from 10 to 2 bps on 2 Oct.", "Reading.") +
        caveat("“Team wallets”, “ops wallet” and the Lighter withdrawal relayer are labels inferred from how money moved, not confirmed by Vex. "
               "Inference billing is off chain, so on-chain flows are a floor on usage. Arbitrum, Optimism, Polygon and Linea were not checked."))
    return section("financial", "Financial performance and revenue", body,
                   lede="Total fees observed are not the same as fees reaching the protocol treasury; each stream keeps its recorded recipient.",
                   prov=provenance("vex/dashboard/streams.csv", S["generated_utc"], S["block"]))


def activity():
    payers = sub("Swap-fee payers", cols(
        columns([month(r["month"]) for r in PAYERS], [("Wallets paying swap fees", [r["fee_payers"] for r in PAYERS], TREAS)], "count",
                xkind="text", xhead="Month", labels=True, height=200, title="Wallets paying the 0.25% swap fee, per month",
                note="Robinhood Chain treasury. November counts to 11 Nov."),
        metrics(metric(f"Peak, {month(PEAK['month'])}", PEAK["fee_payers"], "count", size="l", note=f"{fmt(PEAK['fee_txs'], 'count')} fee transactions"),
                metric(f"Latest, {month(PAYERS[-1]['month'])}", PAYERS[-1]["fee_payers"], "count", size="l", note="partial month"),
                metric("Last VEX burn", S["last_burn"], "date", size="l"),
                metric("Last Inference deposit", S["last_deposit"], "date", size="l")), ratio="3fr 2fr") +
        caveat("Base and Ethereum treasuries add a few dollars and stopped receiving fees on 9 Oct and 20 Oct."))
    inf = sub("Vex Inference: who funded usage", compare(
        [{"label": "Deposited into Vex Inference", "a": INF["Deposited, all wallets"], "b": INF["From outside wallets"], "kind": "usd"}],
        "All wallets", "Outside wallets", note="Linear scale: the outside-wallet bar is a sliver because the amount is.") + metrics(
        metric("From team or recycled wallets", INF["From team or recycled wallets"], "usd", size="m", basis="Inferred"),
        metric("Converted for compute", INF["Converted to USDG for compute (usage)"], "usd", size="m"),
        metric("Burned from usage", INF["Burned from usage"], "usd", size="m"),
        metric("Sent to treasury from usage", INF["Sent to treasury from usage"], "usd", size="m", compact=False, note="recorded zero")) +
        records("Depositors", table(DEP, [Col("wallet", "Signing wallet", "addr"), Col("usd", "USD", "usd"), Col("kind", "Who"),
                                          Col("deposits", "Deposits", "count", minor=True), Col("first", "First deposit", "date", minor=True)], limit=5) +
                caveat("Wallets are stored shortened in the source, so they can't be copied in full here.")))
    return section("activity", "Protocol activity and adoption", payers + inf,
                   lede=H(f"Usage peaked in {month(PEAK['month'])} and has nearly stopped. Only <b>{fmt(S['outside_depositors'], 'count')}</b> "
                          "outside wallets have paid into Vex Inference."),
                   prov=provenance("vex/dashboard/fee_payers.csv, inference.csv, depositors.csv, snapshot.csv", S["generated_utc"], S["block"]))


def token():
    pool = sub(f"VEX market at the chain snapshot ({fmt(S['generated_utc'], 'date')})", metrics(
        metric("VEX price", S["vex_usd"], "price", size="l"),
        metric("Fully diluted value", S["fdv_usd"], "usd", size="l", note="1B tokens at the pool price"),
        metric("Pool liquidity", S["liquidity_usd"], "usd", size="l"),
        metric("Volume, last 24h", S["volume_24h_usd"], "usd", size="l")) +
        provenance("vex/dashboard/snapshot.csv (DexScreener, VEX/VIRTUAL Uniswap pool)", S["generated_utc"], S["block"]))
    later = sub(f"VEX market at the holder read ({fmt(MKT['time'], 'date')})", metrics(
        metric("VEX price", MKT["price_usd"], "price", size="m"),
        metric("Market cap, as reported", MKT["market_cap_usd"], "usd", size="m"),
        metric("Volume, 24h", MKT["volume_24h_usd"], "usd", size="m"),
        metric("Circulating market cap", None, size="m", html_value=H('<span class="d-st d-st-unavailable">Not in the source data</span>'))) +
        flag(f"Blockscout's market cap equals its price × about {MCAP_SUPPLY:,} million tokens, i.e. the full 1B supply: it is a fully diluted "
             "figure at the later price, not a circulating one.") +
        provenance("vex/dashboard/holders_history.csv (Blockscout)", MKT["time"]))
    burns = sub("Burns", metrics(
        metric("VEX burned, all time", S["burned_vex"], "token", "VEX", size="m"),
        metric("Share of supply burned", S["burned_pct_supply"], "pct", size="m"),
        metric("Last burn", S["last_burn"], "date", size="m")) +
        caveat("Most burns were a one-off by a team wallet; usage has burned about one cent of VEX."))
    return section("token", "Token and market information", cols(pool, later) + burns,
                   lede="Two readings 17 days apart, from different sources. FDV and market cap are kept with their own dates.")


def holders():
    return section("holders", "Holders and ownership",
                   holders_module(L("holders"), HH, "vex/dashboard/holders.csv, holders_history.csv (Blockscout)"),
                   lede=H(f"Read from Blockscout on {fmt(MKT['time'], 'datetime')}. The ten largest addresses hold <b>{fmt(MKT['top10_pct'], 'pct')}</b>; "
                          f"the ten largest plain wallets {fmt(MKT['top10_wallets_pct'], 'pct')}."))


def treasury():
    body = sub("What the treasury did with its fees", metrics(
        metric("Fees into the treasury", TO_TREASURY, "usd", size="l", note="all chains, lifetime"),
        metric("Spent on a VEX buy-and-burn", BY.get("Treasury, burned"), "usd", size="l", note="meme-token fees sold on 30 Aug for 283 VIRTUAL"),
        metric("Stated buyback share", None, size="l", html_value="85%", note="team policy, not enforced in code")) +
        caveat("The treasury's main use was a buy-and-burn of 45.8K VEX on 30 Aug, before Inference launched. The Lighter collector's "
               "withdrawals went to team wallets instead (see Financial performance)."))
    return section("treasury", "Treasury and value distribution", body,
                   lede="The 85% buyback-and-burn is a stated policy; on chain, one burn has been funded from fees.",
                   prov=provenance("vex/dashboard/streams.csv, snapshot.csv", S["generated_utc"], S["block"]))


def research():
    last = DL[0]
    tot = sum(num(last[k]) for k in ("windows", "macos", "linux"))
    body = sub("Desktop downloads: are they users?", cols(
        columns([r["release"] for r in reversed(DL)], [("Windows", [r["windows"] for r in reversed(DL)], WIN),
                                                       ("macOS", [r["macos"] for r in reversed(DL)], MAC),
                                                       ("Linux", [r["linux"] for r in reversed(DL)], LIN)], "count", xkind="text",
                xhead="Release", labels=True, height=220, title="Installer downloads per release, by platform",
                note="Stacked: the three platforms add up to each release's installer downloads."),
        metrics(metric(f"{last['release']}: Windows share", round(num(last["windows"]) / tot * 100, 1), "pct", size="l", basis="Derived",
                       note=f"of {fmt(tot, 'count')} installer downloads"),
                metric(f"{last['release']}: update checks", last["update_checks"], "count", size="l", note="auto-updater fetches of the manifest"),
                metric("Releases recorded", len(DL), "count", size="l", note=f"{fmt(DL[-1]['date'], 'date')} – {fmt(last['date'], 'date')}")),
        ratio="3fr 2fr") +
        finding("Each release splits almost evenly across Windows, macOS and Linux, where real users usually lean heavily to Windows. "
                "Crawlers and mirrors that fetch every file produce that pattern. Update checks show some running installs, but how many "
                "can't be pinned down.", "Reading.") +
        records("Downloads table", table(DL, [Col("release", "Release"), Col("date", "Published", "date"), Col("windows", "Windows", "count"),
                                              Col("macos", "macOS", "count"), Col("linux", "Linux", "count"),
                                              Col("update_checks", "Update checks", "count", minor=True)], sort=False)))
    return section("research", "Additional research findings", body,
                   lede="The software is being built; whether downloads reflect users is a separate question.",
                   prov=provenance("vex/dashboard/downloads.csv (GitHub releases)", basis="read time not recorded"))


def contracts():
    return section("contracts", "Contracts and transparency", sub("What the contracts let their owners do", contracts_module(
        L("contracts"), "vex/dashboard/contracts.csv (verified code on Blockscout)",
        note=caveat("Deposits and Treasury are plain wallets (EOAs), so they have no code to read. The treasury and Lighter collector "
                    "addresses come from Vex's own source code."))),
        lede="Recorded attributes of the VEX token contract and the two Vex wallets.")


def sources():
    files = [("snapshot", "Chain snapshot, VEX market, burns"), ("streams", "Fee streams and recipients"), ("fee_payers", "Swap-fee payers per month"),
             ("inference", "Vex Inference flows"), ("depositors", "Inference depositors"), ("downloads", "Desktop downloads (GitHub)"),
             ("holders", "50 largest VEX holders (Blockscout)"), ("holders_history", "Holder counts, VEX market cap (Blockscout)"),
             ("contracts", "Contract attributes (Blockscout)")]
    rows = [{"file": f"vex/dashboard/{f}.csv", "what": w, "rows": str(len(L(f)))} for f, w in files]
    body = sub("Data used", table(rows, [Col("what", "Contents"), Col("file", "File", minor=True), Col("rows", "Rows", "count", minor=True)], sort=False) +
               provenance("Alchemy (Robinhood Chain, Base, Ethereum, BNB Chain); DexScreener (VEX); CoinGecko (ETH, VIRTUAL); GitHub; Blockscout",
                          S["generated_utc"], S["block"], basis="no data was fetched to build this page")) + cols(
        sub("Method and limits", fold=True, caption="Addresses, chains checked, valuation and attribution limits.", body=bullets(
            "Addresses: Inference deposits 0xf36a…81C5 and treasury 0xe341…6E94 (both plain wallets), VEX 0x8Ff9…796b, Lighter fee collector "
            "0x10Ce…3C03 (account 743799).",
            "A depositor is the wallet that signed the transaction. Only ETH, USDG, USDC, VIRTUAL, WETH and VEX are valued; spam tokens are left out.",
            "Inference billing happens off chain against an in-app balance, so individual requests are invisible. Deposits still cap spending.",
            "Prices: VEX from DexScreener, ETH and VIRTUAL from CoinGecko, at the snapshot. Older flows are valued at today's prices.",
            "The Solana treasury is unused in Vex's code and has had no activity since 23 Sep.")),
        sub("Data flags raised while building this page", bullets(
            "Blockscout's “market cap” is price × 1B supply: a fully diluted value, 17 days after DexScreener's FDV. No circulating figure exists.",
            f"The research notes (11 Nov) give 4,280 holders and v0.4.3 downloads of 832 / 829 / 818; the CSVs record {fmt(MKT['holders'], 'count')} "
            f"holders (28 Nov) and {last_dl()} for v0.4.3. Different reads; the page uses the CSVs.",
            "Depositor wallets are stored shortened, so full addresses are not available on this page.")))
    return section("sources", "Sources and methodology", body)


def last_dl():
    r = DL[0]
    return " / ".join(fmt(r[k], "count") for k in ("windows", "macos", "linux"))


def build():
    OUT.write_text(dashboard("Vex · protocol intelligence", overview(), [
        ("financial", "Financial", financial()), ("activity", "Activity", activity()), ("token", "Token", token()),
        ("holders", "Holders", holders()), ("treasury", "Treasury", treasury()), ("research", "Downloads", research()),
        ("contracts", "Contracts", contracts()), ("sources", "Sources", sources())]), encoding="utf-8")
    return OUT


if __name__ == "__main__":
    print(build())
