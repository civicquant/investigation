"""Orbio reference dashboard (W05): the shared renderer and modules applied to orbio/dashboard/*.csv, read-only.
Composition only: which figures, in which standard section, with which qualifications. No fetching, no new metrics;
the few sums and counts below are presentation-level checks of the stored values and are labelled where shown.

python -m orbio.build_dashboard  -> orbio/dashboard/dashboard.html"""
from collections import Counter

from common.modules import contracts_module, holders_module
from common.render import (H, HERE, Col, addr, bullets, caveat, cols, columns, compare, dashboard, evidence, finding, flag, fmt,
                           hbars, header, kpis, line, load_csv, metric, metrics, num, provenance, records, section, share_bar,
                           status, sub, table, value)

D = HERE.parent / "orbio" / "dashboard"
OUT = D / "dashboard.html"

# colour semantics, used by every chart on the page (slot -> --s{slot+1})
ACT, BOOK, DEX, STAKE, AGENT, UNSWEPT, SUPPLY, SELL = range(8)


def L(name):
    return load_csv(D / f"{name}.csv")


S = L("snapshot")[0]
DAILY = L("daily")
X = [r["date"] for r in DAILY]
HH = L("holders_history")
HOLD = L("holders")
CON = L("contracts")
CONC = {r["activity"]: r for r in L("concentration")}
CONV = L("conversion")
OVER = L("overlap")
BOTS = L("bots")
WAL = L("wallets")
CP = L("counterparties")

PERIOD = f"{fmt(X[0], 'date')} – {fmt(X[-1], 'date')}, UTC days"
SNAP_PROV = provenance("orbio/dashboard/snapshot.csv + daily.csv", S["generated_utc"], S["block"], period=PERIOD)
HH_TIME = HH[0]["time"]
ORBIO_MKT = next(r for r in HH if r["token"] == "ORBIO")
FEE_RECIPIENT = next((r["address"] for r in CON if r["name"] == "ExchangeFeeRecipient"), "")


def v(field, kind="num", unit="", compact=True):
    return value(S[field], kind, unit, compact)


def dsum(field, rows=DAILY):
    return round(sum(num(r[field]) or 0 for r in rows), 2)


def series(field):
    return [r[field] for r in DAILY]


# presentation-level checks shown next to the figures they qualify
DAILY_FEES = dsum("protocol_fees_usd")
LAST30_FEES = dsum("protocol_fees_usd", DAILY[-30:])
LAST30_ACT = dsum("activated", DAILY[-30:])
FIRST_FEE_DAY = next(r["date"] for r in DAILY if (num(r["act_fee"]) or 0) > 0 or (num(r["book_fee_swept"]) or 0) > 0)
ACT_FEE_PCT = round(num(S["activation_fees"]) / num(S["activated_credit"]) * 100, 1)
NO_PRICE_DAYS = [r for r in DAILY if not r["book_avg_price"] and (num(r["book_buys"]) or 0) > 0]
PRICE_PEAK = max(DAILY, key=lambda r: num(r["book_avg_price"]) or 0)


# ---------- 00 overview ----------

def overview():
    credit = next(r for r in HH if r["token"] == "CREDIT")
    a = CONC["Activations"]
    return header(
        "Orbio",
        eyebrow="Protocol intelligence",
        networks=("Robinhood Chain · 4663", "Tokens: CREDIT, ORBIO"),
        primary=metric("Protocol fees, all time", S["protocol_fees"], "usd", size="xl",
                       note=H(f"Since {fmt(S['first_day'], 'date')}: activation fees (CREDIT at $1) plus order-book fees (USDG)")),
        supporting=(metric("Protocol fees, last 30 days", S["protocol_fees_30d"], "usd", note="window as recorded; see flag in 01"),
                    metric("CREDIT activated", S["activated_credit"], "token", "CREDIT", note="all time; 1 CREDIT = $1 of inference"),
                    metric("Traded per CREDIT activated", S["trade_per_activated"], "ratio", note="order book + Uniswap"),
                    metric("CREDIT holders", credit["holders"], "count", note=f"Blockscout, {fmt(HH_TIME, 'date')}")),
        findings=[
            H(f"Fees split into {v('activation_fees', 'token', 'CREDIT')} kept from activations and {v('book_fees_swept', 'token', 'USDG')} "
              "of order-book fees swept to the fee recipient."),
            H(f"<b>{a['wallets_for_half']} wallets</b> made half of all activation; the largest made {fmt(a['top1_pct'], 'pct')}."),
            H(f"Buyers activated only <b>{v('bought_activated_pct', 'pct')}</b> of the CREDIT they bought."),
            H(f"<b>{v('round_trip_book_pct', 'pct')}</b> of order-book volume was sold on Uniswap within 24 hours: arbitrage-shaped, not proven wash."),
            H(f"Contracts hold most CREDIT; the ten largest plain wallets hold {fmt(credit['top10_wallets_pct'], 'pct')}."),
        ],
        question="How much revenue does Orbio make, and is its activity organic or wash?",
        snapshots=[("Protocol snapshot", S["generated_utc"], S["block"]),
                   ("Daily series", None, PERIOD),
                   ("Holders, ORBIO market", HH_TIME, "Blockscout"),
                   ("Contract attributes", None, "Blockscout verified code, read time not recorded")],
        about=H("<p>CREDIT is $1 of Orbio inference. It is bought on Orbio's order book (the Exchange) or on Uniswap and activated "
                "(burned) into API balance. Staking ORBIO mints CREDIT hourly; the agent vault launches agents and mints CREDIT for them.</p>"
                "<p>Wash signals on this page are patterns to look into, not verdicts.</p>"))


# ---------- 01 financial performance ----------

def financial():
    fees = sub("Protocol fees", kpis(
        metric("Protocol fees, all time", S["protocol_fees"], "usd", size="xl",
               note=H(f"Since {fmt(S['first_day'], 'date')}. Activation fees (CREDIT, counted at $1) plus book fees swept and not yet swept (USDG).")),
        metric("Last 30 days", S["protocol_fees_30d"], "usd", size="l", note="Activation fee + book fee swept, 30-day window as recorded"),
        metric("Activation fees", S["activation_fees"], "token", "CREDIT", size="l", note="CREDIT kept from activations, all time"),
        metric("Book fees swept", S["book_fees_swept"], "token", "USDG", size="l", note="USDG swept to the Exchange's fee recipient"),
        metric("Book fees not yet swept", S["book_fees_unswept"], "token", "USDG", size="l", note="feeUsdg() at the snapshot; undated")) +
        cols(share_bar([("Activation fees (CREDIT at $1)", S["activation_fees"], ACT), ("Book fees swept (USDG)", S["book_fees_swept"], BOOK),
                        ("Book fees not yet swept (USDG)", S["book_fees_unswept"], UNSWEPT)], "usd",
                       title="Fee composition, all time", total_label="Protocol fees, all time"),
             metrics(metric("Activation fee", S["activation_fee_bps"], "bps", size="s", note="kept from each activation; current setting"),
                     metric("Book fee", S["book_fee_bps"], "bps", size="s", note="of USDG on book buys; current setting"),
                     metric("First fee recorded", FIRST_FEE_DAY, "date", size="s", note="first day with a non-zero fee in the daily series"),
                     metric("Book fee recipient", None, size="s", html_value=addr(FEE_RECIPIENT), note="ExchangeFeeRecipient, from feeRecipient()")),
             ratio="3fr 2fr") +
        columns(X, [("Activation fee", series("act_fee"), ACT), ("Book fee swept", series("book_fee_swept"), BOOK)], "usd",
                title="Protocol fees per day (USD)", height=280,
                note="Stacked: two separate charges that add up to the day's protocol fees. Book fees are dated when swept, so they arrive "
                     "in lumps; the unswept balance has no date and is not in this series.") +
        caveat(f"The {fmt(S['activation_fee_bps'], 'bps')} activation fee is the current setting. Recorded activation fees equal {ACT_FEE_PCT}% of all CREDIT "
               "activated: fee-exempt activations (the CREDIT contract has setActivationFeeExempt) and earlier settings are not recorded, "
               "so fees can't be recomputed from volume.") +
        caveat("Revenue here means fees the protocol keeps. It is not what users paid in gross (the rest of each activation becomes API "
               "balance), not a treasury balance, and not Uniswap LP fees, which go to liquidity providers. The inference itself is paid "
               "for out of ORBIO trading fees, which this page doesn't count.") +
        flag(f"The all-time figure ({fmt(S['protocol_fees'], 'usd')}) includes the unswept {fmt(S['book_fees_unswept'], 'usd')}; the daily series sums to "
             f"{fmt(DAILY_FEES, 'usd')}. The snapshot's 30-day figure ({fmt(S['protocol_fees_30d'], 'usd')}) differs from the last 30 daily rows "
             f"({fmt(LAST30_FEES, 'usd')}): the 30-day window definition is not recorded, so both are shown as stored.") +
        SNAP_PROV)
    return section("financial", "Financial performance and revenue", fees,
                   lede=H(f"Orbio's revenue is its protocol fees: {fmt(S['activation_fee_bps'], 'bps')} kept from each activation and "
                          f"{fmt(S['book_fee_bps'], 'bps')} of the USDG spent on its order book. <b>{v('protocol_fees', 'usd')}</b> since "
                          f"{fmt(S['first_day'], 'date')}, {v('protocol_fees_30d', 'usd')} in the last 30 days."))


# ---------- 02 activity ----------

def activity():
    demand = sub("Inference demand: CREDIT activated", kpis(
        metric("CREDIT activated, all time", S["activated_credit"], "token", "CREDIT", size="xl", note="1 CREDIT = $1 of inference; an activation burns it into API balance"),
        metric("Last 30 days", S["activated_30d"], "token", "CREDIT", size="l"),
        metric("Activations", S["activations"], "count", size="l"),
        metric("Activating wallets", S["activators"], "count", size="l", note="transaction senders")) +
        cols(columns(X, [("CREDIT activated", series("activated"), ACT)], "token", "CREDIT", title="CREDIT activated per day"),
             columns(X, [("Activating wallets", series("activators"), ACT)], "count", title="Wallets activating per day")) +
        flag(f"The snapshot's 30-day activation figure ({fmt(S['activated_30d'], 'token', 'CREDIT')}) differs from the last 30 daily rows "
             f"({fmt(LAST30_ACT, 'token', 'CREDIT')}); as with fees, the window definition is not recorded."))

    trading = sub("Trading: order book and Uniswap", metrics(
        metric("USDG spent on the book", S["book_usdg"], "usd", size="l", note=H(f"{v('book_buys', 'count')} buys by {v('book_buyers', 'count')} wallets")),
        metric("CREDIT bought on the book", S["book_credit"], "token", "CREDIT", size="l"),
        metric("Average price paid", S["book_avg_price"], "price", size="l", note="USDG per CREDIT, all book buys"),
        metric("Uniswap CREDIT volume", S["dex_volume_credit"], "token", "CREDIT", size="l",
               note=H(f"{v('dex_swaps', 'count')} swap transactions by {v('dex_traders', 'count')} wallets"))) +
        cols(columns(X, [("USDG spent", series("book_usdg"), BOOK)], "usd", title="USDG spent on the book per day"),
             columns(X, [("Bought from pools", series("dex_buy"), DEX), ("Sold into pools", series("dex_sell"), SELL)], "token", "CREDIT",
                     title="Uniswap CREDIT volume per day", note="Stacked: bought + sold = volume. A swap routed through both pools counts both legs.")) +
        line(X, [("Average book price", series("book_avg_price"), BOOK)], "price", "USDG", height=160,
             title="Average price paid on the book (USDG per CREDIT)",
             note=f"Days with few buys swing widely (highest: {fmt(PRICE_PEAK['book_avg_price'], 'price')} on {fmt(PRICE_PEAK['date'], 'date')}, "
                  f"{fmt(PRICE_PEAK['book_buys'], 'count')} buys). Days without a price leave a gap, not a zero.") +
        (flag(f"{fmt(NO_PRICE_DAYS[0]['date'], 'date')}: {fmt(NO_PRICE_DAYS[0]['book_buys'], 'count')} book buy of "
              f"{fmt(NO_PRICE_DAYS[0]['book_usdg'], 'token', 'USDG')} with no CREDIT recorded, so the day has no price. Shown as stored.") if NO_PRICE_DAYS else "") +
        caveat("A book buy is a transaction that sent USDG to the Exchange; its CREDIT is what the Exchange released or burned in the same "
               "transaction. A Uniswap swap is CREDIT moving in or out of the v4 PoolManager or the v3 USDG/CREDIT 1% pool in a transaction "
               "with a Swap event."))

    ratio = sub("Trading relative to activation", metrics(
        metric("Traded per CREDIT activated", S["trade_per_activated"], "ratio", size="l", note="book + Uniswap CREDIT, all time"),
        metric("Bought CREDIT its buyer activated", S["bought_activated_pct"], "pct", size="l", note="of CREDIT bought on the book or Uniswap"),
        metric("Buyers who never activated", S["never_activate_buyers"], "count", size="l", note="wallets that bought on the book or Uniswap")) +
        cols(columns([r["activated_of_bought"] for r in CONV], [("Wallets", [r["wallets"] for r in CONV], ACT)], "count", xkind="text",
                     xhead="Activated / bought", title="Buyers by share of their bought CREDIT they activated", height=200, labels=True),
             line(X, [("Traded per activated", series("trade_per_activated"), DEX)], "ratio", height=200,
                  title="CREDIT traded per CREDIT activated, per day", note="Spikes are days with little activation.")) +
        caveat("“Over 100%”: wallets that activated more than they bought, using CREDIT from staking or agent mints or transfers.") +
        records("Bought vs activated, by bucket", compare(
            [{"label": r["activated_of_bought"], "a": r["credit_bought"], "b": r["credit_activated"], "kind": "token", "unit": "CREDIT",
              "note": f"{fmt(r['wallets'], 'count')} wallets"} for r in CONV], "CREDIT bought", "CREDIT activated")))

    conc = sub("Concentration: how few wallets make each activity", hbars(
        [{"label": k, "value": r["top10_pct"], "slot": s,
          "sub": f"{fmt(r['wallets'], 'count')} wallets · largest {fmt(r['top1_pct'], 'pct')} · {r['wallets_for_half']} make half"}
         for k, s in (("Activations", ACT), ("Book buys", BOOK), ("Book listings (wallets)", BOOK), ("DEX swaps", DEX)) for r in [CONC[k]]],
        "pct", domain=100, title="Share made by the 10 largest wallets") +
        records("Concentration table", table(list(CONC.values()), [
            Col("activity", "Activity"), Col("wallets", "Wallets", "count"), Col("total_credit", "CREDIT", "token", compact=True),
            Col("top1_pct", "Largest wallet", "pct"), Col("top10_pct", "Top 10", "pct"), Col("wallets_for_half", "Wallets for half", "count")])))

    agents = sub("Agent launchpad", fold=True, caption=f"{fmt(S['agents_launched'], 'count')} agents launched; "
                 f"{fmt(S['minted_agents'], 'token', 'CREDIT', True)} minted by the agent vault.", body=metrics(
        metric("Agents launched", S["agents_launched"], "count", size="l"),
        metric("Agent wallets that activated", S["agents_activated"], "count", size="l", note="as sender or beneficiary"),
        metric("CREDIT minted by the agent vault", S["minted_agents"], "token", "CREDIT", size="l")) +
        columns(X, [("Agents launched", series("agents_launched"), AGENT)], "count", title="Agents launched per day", height=160) +
        caveat(f"Agent wallets that activated ({fmt(S['agents_activated'], 'count')}) can exceed activating wallets ({fmt(S['activators'], 'count')}): "
               "agent wallets are counted as sender or beneficiary, activating wallets as sender only. Which agentOf() fields are the agent wallet "
               "and launch time was inferred from their values."))
    return section("activity", "Protocol activity and adoption", demand + trading + ratio + cols(conc, agents),
                   lede=H(f"Activation is the use signal. Trading is far larger: <b>{v('trade_per_activated', 'ratio')}</b> as much CREDIT changed hands as "
                          "was activated, and a few wallets make most of every activity."),
                   prov=SNAP_PROV)


# ---------- 03 token and market ----------

def token():
    supply = sub("CREDIT supply: minted against activated", metrics(
        metric("CREDIT in supply", S["credit_supply"], "token", "CREDIT", size="l", note="minted minus activated"),
        metric("Minted, all time", S["minted"], "token", "CREDIT", size="l"),
        metric("Share of minted CREDIT activated", S["minted_activated_pct"], "pct", size="l")) +
        cols(share_bar([("Staking (auto-listed or claimed)", S["minted_staking"], STAKE), ("Agent vault", S["minted_agents"], AGENT),
                        ("Exchange: legacy book import", S["minted_exchange"], BOOK), ("Other mints", S["minted_other"], SUPPLY)],
                       "token", "CREDIT", title="CREDIT minted, by source", total_label="Minted, all time",
                       note="The Exchange mint matches orders imported from the legacy book (legacyImportState())."),
             line(X, [("Minted", series("minted_cum"), SUPPLY), ("Activated", series("activated_cum"), ACT)], "token", "CREDIT",
                  title="Cumulative CREDIT minted and activated")))

    book = sub("CREDIT price and listings", metrics(
        metric("Average price paid on the book", S["book_avg_price"], "price", size="m", note="USDG per CREDIT, all time"),
        metric("Best ask now", S["best_ask_usdg"], "price", size="m", note="USDG per CREDIT"),
        metric("Unsold CREDIT on the book", S["book_depth_credit"], "token", "CREDIT", size="m", note=H(f"of {v('credit_supply', 'token', 'CREDIT')} in supply")),
        metric("Auto-listed by staking", S["autolisted"], "token", "CREDIT", size="m"),
        metric("Listed by wallets", S["listed_by_wallets"], "token", "CREDIT", size="m", note="all listings; cancelled and relisted orders count again"),
        metric("CREDIT market cap, liquidity", None, size="m", html_value=status("unavailable", "Not in the source data"))) +
        caveat("1 CREDIT buys $1 of inference; the book sells it below that. No market capitalisation or pool liquidity is recorded for CREDIT."))

    orbio = sub("ORBIO: the staking token", metrics(
        metric("ORBIO price", ORBIO_MKT["price_usd"], "price", size="m"),
        metric("ORBIO market cap", ORBIO_MKT["market_cap_usd"], "usd", size="m"),
        metric("ORBIO volume, 24h", ORBIO_MKT["volume_24h_usd"], "usd", size="m"),
        metric("ORBIO staked", S["orbio_staked"], "token", "ORBIO", size="m", note="totalStaked() at the protocol snapshot")) +
        provenance("orbio/dashboard/holders_history.csv (Blockscout) for price, market cap and volume", HH_TIME,
                   basis="four days after the protocol snapshot") +
        line(X, [("ORBIO staked", series("orbio_staked_cum"), STAKE)], "token", "ORBIO", height=180,
             title="ORBIO staked, cumulative", note="Net ORBIO transferred into Staking since 15 Sep; it ends at totalStaked()."))
    return section("token", "Token and market information", supply + cols(book, orbio),
                   lede=H(f"Only <b>{v('minted_activated_pct', 'pct')}</b> of the CREDIT ever minted has been activated. CREDIT is priced in use at $1 "
                          f"and sold on the book for less ({v('book_avg_price', 'price')} paid on average, {v('best_ask_usdg', 'price')} best ask)."),
                   prov=SNAP_PROV)


# ---------- 04 holders ----------

def holders():
    credit = next(r for r in HH if r["token"] == "CREDIT")
    top2 = [r for r in HOLD if r["token"] == "CREDIT"][:2]
    return section("holders", "Holders and ownership",
                   holders_module(HOLD, HH, "orbio/dashboard/holders.csv, holders_history.csv (Blockscout)", tokens=("CREDIT", "ORBIO")),
                   lede=H(f"Read from Blockscout on {fmt(HH_TIME, 'datetime')}, after the protocol snapshot. Two contracts hold most CREDIT: "
                          f"the Exchange's order book ({fmt(top2[0]['pct_supply'], 'pct', compact=True)}) and the Uniswap PoolManager ({fmt(top2[1]['pct_supply'], 'pct', compact=True)}); "
                          f"the ten largest plain wallets hold <b>{fmt(credit['top10_wallets_pct'], 'pct')}</b>."))


# ---------- 05 treasury and value distribution ----------

def treasury():
    usdg = sub("USDG paid out by the Exchange", metrics(
        metric("Paid to sellers", S["proceeds_usdg"], "usd", size="l", note="USDG proceeds of book sales"),
        metric("Routed to ORBIO via Payout", S["payout_usdg"], "usd", size="l")) +
        columns(X, [("Paid to sellers", series("proceeds_usdg"), BOOK), ("Routed via Payout", series("payout_usdg"), STAKE)], "usd",
                title="USDG paid out per day", note="Stacked: two separate destinations.") +
        caveat(H(f"Not reconciled with the {v('book_usdg', 'usd')} USDG spent on the book: the source doesn't record whether all of it has been "
                 "paid out, so no balance is derived. Book fees go to the fee recipient (Financial performance).")))
    bridge = sub("CREDIT locked in bridges", metrics(
        metric("Locked for Ethereum CREDIT", S["bridge_locked_eth"], "token", "CREDIT", size="l", note="net CREDIT into the bridge"),
        metric("Locked for Solana CREDIT", S["bridge_locked_sol"], "token", "CREDIT", size="l", note="net CREDIT into the bridge")) +
        caveat("CREDIT activated on Ethereum or Solana is not counted on this page."))
    return section("treasury", "Treasury and value distribution", cols(usdg, bridge, ratio="2fr 1fr"),
                   lede="Where the USDG paid into the order book goes, and how much CREDIT sits in bridges. No treasury balance is recorded.",
                   prov=SNAP_PROV)


# ---------- 06 additional research: wallet behaviour ----------

def research():
    sig = Counter(s.strip() for r in WAL for s in r["signals"].split(";") if s.strip())
    signals = hbars([{"label": k, "value": n, "slot": SUPPLY} for k, n in sig.most_common()], "count",
                    title="Signals among the 30 largest wallets", note="Counted from the wallet table below. A wallet can show more than one signal.")
    rt = sub("Bought on the book, sold on Uniswap", kpis(
        metric("Book volume sold on Uniswap within 24h", S["round_trip_book_pct"], "pct", size="xl",
               note=H(f"{v('round_trip_credit', 'token', 'CREDIT')} by {v('round_trip_wallets', 'count')} wallets")),
        metric("CREDIT round-tripped", S["round_trip_credit"], "token", "CREDIT", size="l"),
        metric("Wallets", S["round_trip_wallets"], "count", size="l"),
        metric("Book buyers who also list", S["self_trade_wallets"], "count", size="l",
               note=H(f"{v('self_trade_book_pct', 'pct')} of CREDIT bought on the book"))) +
        finding("Most order-book buying is resold on Uniswap within a day, and the five largest book buyers never activated. That is the "
                "shape of arbitrage (the book sells below the pool price) as much as of wash trading.", "Reading.") +
        cols(signals,
             evidence("How the signals are measured", bullets(
                 "Book→Uniswap: CREDIT a wallet bought on the book and sold into a Uniswap pool within 24 hours, matched oldest first. "
                 "The reverse direction isn't counted, because book listings are often cancelled and relisted.",
                 "“Buys and lists on book”: the same sender both bought and listed. Order fills aren't decoded, so it doesn't show that a "
                 "wallet filled its own order.",
                 "Same-size share: the part of a wallet's activations at its most common amount. Gap variation: how irregular the time between "
                 "activations is (0 = a fixed clock; people are usually above 1).",
                 "A wallet is the transaction sender. Relayed or keeper transactions name the relayer, and one operator can run many wallets, "
                 "so counts are lower bounds."), open=True)))

    roles = sub("Which roles each wallet plays", fold=True, caption=f"{len(OVER)} role combinations, with the CREDIT each moved.", body=hbars(
        [{"label": r["roles"], "value": r["wallets"], "slot": SUPPLY,
          "sub": " · ".join(f"{lab} {fmt(r[k], 'token', compact=True)}" for k, lab in (("book_bought", "book bought"), ("dex_volume", "DEX"), ("activated", "activated")) if num(r[k]))}
         for r in OVER], "count", limit=6, title="Wallets by role combination", note="CREDIT volumes under each label.") +
        records("Role overlap table", table(OVER, [Col("roles", "Roles"), Col("wallets", "Wallets", "count"), Col("book_bought", "Book bought", "token"),
                                                   Col("dex_volume", "DEX volume", "token"), Col("activated", "Activated", "token")])))

    wcols = [Col("book_bought", "Book bought", "token", compact=True), Col("book_usdg", "Book USDG", "token", compact=True, minor=True),
             Col("dex_bought", "DEX bought", "token", compact=True, minor=True), Col("dex_sold", "DEX sold", "token", compact=True, minor=True),
             Col("activated", "Activated", "token", compact=True)]
    wdet = [Col("book_listed", "Book listed", "token"), Col("activations", "Activations", "count"),
            Col("activated_pct_of_bought", "Activated % of bought", "pct"), Col("round_trip_credit", "Book→DEX in 24h", "token"),
            Col("modal_amount_share", "Same-size share", "num"), Col("gap_cv", "Gap variation", "num")]
    top = sub("Top 30 wallets by CREDIT bought, traded and activated", fold=True,
              caption="Per-wallet volumes, round trips and behavioural signals.", body=table(
        WAL, [Col("wallet", "Wallet", "addr")] + wcols + [Col("round_trip_credit", "Book→DEX 24h", "token", compact=True, minor=True), Col("signals", "Signals", minor=True)],
        detail=wdet, limit=8))
    bots = sub("Activation rhythm: the 20 most frequent activators", fold=True,
               caption="Same-size share and timing regularity of the busiest activators.", body=table(
        BOTS, [Col("wallet", "Wallet", "addr"), Col("activations", "Activations", "count"), Col("activated", "CREDIT", "token", compact=True),
               Col("modal_amount_share", "Same-size share", "num", minor=True), Col("gap_cv", "Gap variation", "num", minor=True),
               Col("signals", "Signals", minor=True)],
        detail=wcols[:4] + wdet[:1] + wdet[2:4], limit=8) +
        caveat("Same-size share near 1 and gap variation near 0 look automated. Automation is not misuse: agents and keepers activate on a schedule."))
    cp = sub("Where CREDIT moves: the 20 busiest addresses", fold=True, caption="Exchange, Uniswap pools and the largest wallets by CREDIT moved.", body=table(
        CP, [Col("label", "Address", under="address"), Col("credit_moved", "CREDIT moved", "token", compact=True),
             Col("transfers", "Transfers", "count", minor=True)], limit=8) +
        caveat("The Uniswap PoolManager and the v3 USDG/CREDIT pool aren't on Orbio's contract list; they were identified from bytecode."))
    return section("research", "Wallet behaviour: is the activity organic?", rt + top + bots + cols(roles, cp),
                   lede="Patterns that organic use wouldn't usually make. Each counts wallets, and one operator can run many, so they are lower "
                        "bounds. They are leads to look into, not proof of wash trading or of any wrongdoing.",
                   prov=SNAP_PROV)


# ---------- 07 contracts ----------

def contracts():
    return section("contracts", "Contracts and transparency", sub("What the contracts let their owners do", contracts_module(
        CON, "orbio/dashboard/contracts.csv (verified code on Blockscout)", note=caveat("Addresses are the ones on orbio.so/protocol/agents (read 24 Nov 2026). The protocol contracts are UUPS proxies (EIP-1967); "
               "the fee recipient is an EIP-7702 delegated account."))),
        lede="Recorded attributes of each Orbio contract. Full addresses, implementations, owners, deployers and every admin-named function are in each row's details.")


# ---------- 08 sources ----------

def sources():
    files = [("snapshot", "Protocol state and all-time totals", "Snapshot " + fmt(S["generated_utc"], "datetime")),
             ("daily", "Daily series", PERIOD),
             ("concentration", "Wallet concentration per activity", "All time to snapshot"),
             ("conversion", "Buyers by share activated", "All time to snapshot"),
             ("overlap", "Wallet role combinations", "All time to snapshot"),
             ("wallets", "Top 30 wallets", "All time to snapshot"),
             ("bots", "20 most frequent activators", "All time to snapshot"),
             ("counterparties", "20 busiest CREDIT addresses", "All time to snapshot"),
             ("holders", "50 largest holders per token (Blockscout)", "Read " + fmt(HH_TIME, "datetime")),
             ("holders_history", "Holder counts and ORBIO market data (Blockscout)", "Read " + fmt(HH_TIME, "datetime")),
             ("contracts", "Contract attributes (Blockscout)", "Read time not recorded")]
    rows = [{"file": f"orbio/dashboard/{f}.csv", "what": w, "rows": str(len(L(f))), "when": t} for f, w, t in files]
    body = sub("Data used", table(rows, [Col("what", "Contents"), Col("file", "File", minor=True), Col("rows", "Rows", "count", minor=True), Col("when", "Observed")], sort=False) +
               provenance("Robinhood Chain via Alchemy RPC (transfers, receipts, contract state); Blockscout (holders, contracts, ORBIO market data)",
                          S["generated_utc"], S["block"], basis="no data was fetched to build this page; it reads the CSVs above unchanged")) + cols(
        sub("Definitions", fold=True, caption="Wallet, protocol fees, book buy, swap, activation, mints, agents.", body=bullets(
            "<b>Wallet</b>: the transaction sender (receipt <code>from</code>). Relayers and keepers show up as themselves.",
            "<b>Protocol fees</b>: activation fee (CREDIT, from each ActivationFeeCharged event, counted as $1) plus book fee (USDG swept to "
            "<code>feeRecipient()</code>, plus <code>feeUsdg()</code> not yet swept).",
            "<b>Book buy</b>: a transaction sending USDG to the Exchange. Its CREDIT is Exchange→wallet plus Exchange→burn (buyAndActivate) in the same transaction.",
            "<b>Uniswap swap</b>: CREDIT moving in or out of a pool contract in a transaction with a Swap event. A move with no Swap event counts as liquidity.",
            "<b>Activation</b>: a CREDIT burn; fee and beneficiary from the ActivationFeeCharged and Activated events.",
            "<b>Mints</b>: attributed by destination (Staking, agent vault, Exchange) or, for mints to wallets, by the contract the transaction called.",
            "<b>Agents</b>: <code>agentOf(id)</code> for every id below <code>nextAgentId()</code>; words 0/2/5 = token / agent wallet / launch time, inferred from the values.")),
        sub("Method and limits", fold=True, caption="How contracts and transfers were identified, and what is not counted.", body=bullets(
            "Contracts: the addresses on orbio.so/protocol/agents. The Uniswap v4 PoolManager and the v3 USDG/CREDIT 1% pool were identified from "
            "bytecode and view calls (unlock() and protocolFeeController(); token0 = USDG, token1 = CREDIT, fee 1%).",
            "Data: every CREDIT transfer, USDG transfers to and from the Exchange, ORBIO transfers to and from Staking, and a receipt for each "
            "transaction that moved CREDIT.",
            "Contract attributes and admin-named functions come from verified ABIs on Blockscout. In the original investigation, function names "
            "came from bytecode selectors decoded with the public 4byte database, because the explorer sat behind a bot check.",
            "Not counted: inference Orbio serves from other balances, ORBIO trading fees that fund inference, CREDIT activated on Ethereum or "
            "Solana, and who funds each wallet."))) + sub("Data flags raised while building this page", bullets(
                f"All-time protocol fees ({fmt(S['protocol_fees'], 'usd')}) include unswept book fees; the daily series ({fmt(DAILY_FEES, 'usd')}) does not.",
                f"30-day protocol fees: snapshot {fmt(S['protocol_fees_30d'], 'usd')} vs last 30 daily rows {fmt(LAST30_FEES, 'usd')}. "
                f"30-day CREDIT activated: snapshot {fmt(S['activated_30d'], 'token')} vs {fmt(LAST30_ACT, 'token')}. Window definition not recorded.",
                *([f"{fmt(NO_PRICE_DAYS[0]['date'], 'date')}: a book buy with USDG but no CREDIT recorded."] if NO_PRICE_DAYS else []),
                f"Concentration totals differ from the snapshot in the second decimal (activations {fmt(CONC['Activations']['total_credit'], 'token')} vs "
                f"{fmt(S['activated_credit'], 'token')}): rounding, shown as stored.",
                "Holder and ORBIO market data were read on 28 Nov 2026, four days after the protocol snapshot; they are labelled separately.",
                "data.json also holds a raw transfer classification (credit_by_kind). It was not part of the original dashboard and is not shown."))
    return section("sources", "Sources and methodology", body)


def build():
    OUT.write_text(dashboard("Orbio · protocol intelligence", overview(), [
        ("financial", "Financial", financial()), ("activity", "Activity", activity()), ("token", "Token", token()),
        ("holders", "Holders", holders()), ("treasury", "Treasury", treasury()), ("research", "Wallet behaviour", research()),
        ("contracts", "Contracts", contracts()), ("sources", "Sources", sources())]), encoding="utf-8")
    return OUT


if __name__ == "__main__":
    print(build())
