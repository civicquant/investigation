"""python -m common.test_render
W02 smoke (tesera raw CSVs: standalone, escaped, data intact) + W03 component checks + W04 corrections + showcase
and Orbio reference builds."""
import re
from html import escape
from html.parser import HTMLParser

import subprocess

from common.render import (HERE, NA, H, Col, columns, compare, fmt, hbars, line, load_csv, metric, page, provenance, section,
                           share_bar, smoke, sort_key, sub, table, value)


def standalone(html):
    HTMLParser().feed(html)
    assert html.startswith("<!doctype html>") and html.rstrip().endswith("</html>")
    assert "dash." not in html and "d3." not in html and "--cds-" not in html, "Claude runtime leaked in"
    assert not re.search(r'(src|href)=["\']?(https?:)?//', html), "external request"
    assert "@import" not in html and "url(" not in html, "external CSS resource"


# --- W02 smoke fixture ---
out = smoke("tesera")
html = out.read_text(encoding="utf-8")
standalone(html)
for p in sorted((HERE.parent / "tesera" / "dashboard").glob("*.csv")):
    rows = load_csv(p)
    assert f'id="{p.stem}"' in html
    for c in rows[0]:
        assert f">{escape(c)}</th>" in html, (p.name, c)
assert ">&lt;b&gt;&amp;</td>" in (t := table([{"a": "<b>&"}])) and "<b>" not in t, "not escaped"

# --- formatting ---
assert fmt("0", "usd") == "$0" and fmt("0.0", "usd") == "$0.0", "zero is a value, shown with stored precision"
assert fmt("", "usd") is None and fmt(None, "count") is None and value("", "usd") == NA, "missing is not zero"
assert fmt("0.0098", "token", "USDG") == "0.0098 USDG" and fmt("0.0098", "usd", compact=True) == "$0.0098", "small decimals"
assert fmt("0.00038453", "price", compact=True) == "$0.0003845"
assert fmt("394734.75", "usd") == "$394,734.75" and fmt("394734.75", "usd", compact=True) == "$395K"
assert fmt("6807.91", "usd", compact=True) == "$6,808" and fmt("17072545", "usd", compact=True) == "$17.1M"
assert fmt("999999", "usd", compact=True) == "$1M"
assert fmt("56105", "count", compact=True) == "56,105" and fmt("19.0", "count") == "19"
assert fmt("45.328", "pct") == "45.328%" and fmt("45.328", "pct", compact=True) == "45.3%" and fmt("0.049", "pct", compact=True) == "0.049%"
assert fmt("31.0", "ratio", compact=True) == "31×" and fmt("500", "bps") == "500 bps"
assert fmt("-12.5", "usd") == "−$12.5"
assert fmt("2026-11-24", "date") == "24 Nov 2026" and fmt("2026-11-07T21:48:37.000Z", "datetime") == "7 Nov 2026, 21:48 UTC"
assert fmt("not published", "usd") == "not published", "non-numeric text shown as recorded"
assert 'title="Exact: $394,734.75"' in value("394734.75", "usd", compact=True), "exact value reachable"
assert "&lt;script&gt;" in value("<script>", "text") and "<script>" not in value("<script>", "text")

# --- sorting values ---
assert sort_key("9.5", "usd") < sort_key("10", "usd"), "numeric, not string, order"
d = sorted(["2026-11-11T09:35:39.000Z", "2026-11-09T14:08:11.000Z", "2026-11-09T14:07:45.000Z"], key=lambda v: sort_key(v, "datetime"))
assert d[0].startswith("2026-11-09T14:07") and d[-1].startswith("2026-11-11"), d
assert sort_key("", "usd") is None
t = table([{"n": "10", "d": "2026-11-09"}, {"n": "9.5", "d": ""}], [Col("n", "N", "usd"), Col("d", "D", "date")])
assert 'data-v="10.0"' in t and 'data-v="9.5"' in t and "data-na" in t and 'data-v="2026-11-09T00:00:00"' in t
assert 'data-type="num"' in t and 'data-type="date"' in t and "data-sort" in t

# --- table totals, limits, detail ---
rows = [{"item": "A", "v": "1", "kind": "in"}, {"item": "Total", "v": "1", "kind": "total"}, {"item": "B", "v": "2", "kind": "out"}]
t = table(rows, [Col("item"), Col("v", "V", "num")], total_if=lambda r: r["kind"] == "total")
assert "data-sort" not in t, "in-place totals make a table unsortable"
assert t.index(">A<") < t.index('class="d-total"') < t.index(">B<"), "total row keeps its place"
t = table(rows[:1], [Col("item"), Col("v", "V", "num")], total={"item": "Total", "v": "1"})
assert "<tfoot>" in t and t.index("</tbody>") < t.index("Total")
t = table([{"a": str(i), "x": "e" if i else ""} for i in range(12)], [Col("a", "A", "count")], limit=5, detail=[Col("x", "X")])
assert 'data-limit="5"' in t and t.count('class="d-detail"') == 11 and t.count('class="d-tog"') == 11 + 1, "detail rows only where there is detail"
assert 'data-limit' not in table([{"a": "1"}], [Col("a")], limit=5)

# --- charts ---
one = line(["2026-11-28T19:56:41+00:00"], [("Holders", ["2129"])], "count", title="Holder count")
assert "Only one observation" in one and "<polyline" not in one, "single observation: no trend line"
multi = line(["d1", "d2", "d3"], [("A", ["1", "", "3"]), ("B", ["2", "2", "2"])], "count", xkind="text")
assert multi.count("<polyline") == 1 and multi.count('<b class="d-s1"') == 3, "gap splits A into two isolated dots (+ end dot); B is one line"
assert multi.count("<li><i") == 2, "legend for 2 series"
assert "A: —" in multi, "missing point is not zero in the tooltip"
stk = columns(["d1", "d2"], [("A", ["1", "0"]), ("B", ["2", ""])], "usd", xkind="text")
assert stk.count('style="height:') == 2 and "Chart data" in stk, "zero/missing draw no segment; data table present"
try:
    columns(["d1"], [("A", ["-1"])])
    raise AssertionError("negative columns accepted")
except AssertionError as e:
    assert "negative" in str(e)
hb = hbars([{"label": "x", "value": "0"}, {"label": "y", "value": ""}, {"label": "z", "value": "50"}], "pct", domain=100)
assert hb.count("<i class=") == 1 and NA in hb and "Scale: 0–100%" in hb
sb = share_bar([("A", "3"), ("B", "1"), ("C", "")], "usd")
assert "75%" in sb and "not available" in sb and "$4" in sb, "shares exclude missing parts"
cp = compare([{"label": "Fees", "a": "7723.261", "b": "310.332", "kind": "token", "unit": "HYPE"}, {"label": "Pools", "a": "150520", "b": ""}], "All", "Aether")
assert "4.02%" in cp and NA in cp

# --- provenance + standalone page ---
pv = provenance("orbio/dashboard/daily.csv", "2026-11-24T21:57:23+00:00", "122555518", period="15 Sep – 24 Nov", basis="Implied")
assert "<b>Source</b> orbio/dashboard/daily.csv" in pv and "24 Nov 2026, 21:57 UTC" in pv and "122,555,518" in pv and "Implied" in pv
standalone(page("<t>", [table([{"a": "1"}])]))

# --- W04 corrections ---
# UTC: offset-aware timestamps are converted before the UTC label; naive ones carry no zone label
assert fmt("2026-11-24T23:30:00-02:00", "datetime") == "25 Nov 2026, 01:30 UTC"
assert fmt("2026-11-24T23:30:00", "datetime") == "24 Nov 2026, 23:30", "naive time is not labelled UTC"
assert sort_key("2026-11-24T23:30:00-02:00", "datetime") > sort_key("2026-11-25T00:30:00+00:00", "datetime"), "offsets compared in UTC"

# time spacing: lines are placed by time; uneven bars say they are on a category axis
ln = line(["2026-11-01", "2026-11-02", "2026-11-10"], [("A", ["1", "2", "3"])], "count")
pts = [float(p.split(",")[0]) for p in re.search(r'points="([^"]+)"', ln)[1].split()]
assert abs((pts[2] - pts[1]) / (pts[1] - pts[0]) - 8) < 1e-2, "8-day gap drawn 8x the 1-day gap"
assert "Category axis" in columns(["2026-11-01", "2026-11-02", "2026-11-10"], [("A", ["1", "2", "3"])])
assert "Category axis" not in columns(["2026-11-01", "2026-11-02", "2026-11-03"], [("A", ["1", "2", "3"])])
assert "Category axis" not in columns(["a", "b", "c"], [("A", ["1", "2", "3"])], xkind="text")

# composition: exact widths (no flex-grow, no added gaps), known subtotal when a part is missing
sb = share_bar([("A", "3"), ("B", "1")], "usd")
w = [float(x) for x in re.findall(r'width:([0-9.]+)%', sb)]
assert abs(sum(w) - 100) < 1e-6 and abs(w[0] - 75) < 1e-6 and "flex-grow" not in sb
sb = share_bar([("A", "3"), ("B", "1"), ("C", "")], "usd")
assert "Known subtotal (1 of 3 parts not available)" in sb and "75% of known" in sb and "Total" not in sb
assert "too thin to draw" in share_bar([("A", "999"), ("B", "1")]), "sub-0.5% parts are called out"
css = (HERE / "dashboard.css").read_text(encoding="utf-8")
col_rule = re.search(r"\.d-col \{[^}]*\}", css)[0]
assert "gap" not in col_rule, "stacked segments must not gain height from gaps"
assert 'width:0.000%' in compare([{"label": "x", "a": "5", "b": "0"}], "A", "B"), "zero draws no comparison bar"

# trusted HTML vs escaped text
assert "&lt;b&gt;" in metric("k", "1", note="<b>x</b>") and "<b>x</b>" in metric("k", "1", note=H("<b>x</b>"))
assert "&lt;i&gt;" in section("s", "S", "", lede="<i>") and "&lt;i&gt;" in sub("T", "", caption="<i>")
assert "&lt;i&gt;" in hbars([{"label": "a", "value": "1", "sub": "<i>"}])

# minor columns: hidden on narrow screens, moved into the row's detail there
t = table([{"a": "x", "b": "1"}], [Col("a"), Col("b", "B", "count", minor=True)])
assert 'class="n d-minor"' in t and 'class="d-sm-only"' in t and "d-tog d-tog-sm" in t and "d-detail-sm" in t
t = table([{"a": "x", "b": "1", "c": "e"}], [Col("a"), Col("b", "B", "count", minor=True)], detail=[Col("c")])
assert "d-tog-sm" not in t and "d-detail-sm" not in t, "rows with real detail keep the normal toggle"

# shared modules
from common.modules import contracts_module, holders_module  # noqa: E402
hist = [{"time": "2026-11-28T19:56:41+00:00", "token": "T", "holders": "10", "top10_pct": "50", "top10_wallets_pct": "5",
         "contracts_in_top50_pct": "40", "burned_pct": "0"}]
hold = [{"token": "T", "rank": "1", "address": "0x" + "a" * 40, "label": "", "type": "wallet", "scam_flag": "False", "balance": "5", "pct_supply": "50"}]
hm = holders_module(hold, hist, tokens=["T"])
assert "<polyline" not in hm and "1 observation" in hm and "Unlabelled wallet" in hm and "Blockscout flag" not in hm
hm2 = holders_module(hold, hist + [{**hist[0], "time": "2026-11-29T19:56:41+00:00", "holders": "12"}], tokens=["T"])
assert "<polyline" in hm2, "two observations draw a history line"
cm = contracts_module([{"name": "X", "address": "0x" + "b" * 40, "verified": "False", "proxy": "", "has_upgrade_fn": "False",
                        "owner": "", "admin_functions": "", "scam_flag": "False"}])
assert "Not readable: source not verified" in cm and "None reported" in cm and "not a safety assessment" in cm

# --- showcase builds from the real CSVs and stays standalone ---
from common.showcase import build  # noqa: E402
sc = build().read_text(encoding="utf-8")
standalone(sc)
for sid in ("financial", "activity", "market", "holders", "treasury", "research", "transparency", "sources"):
    assert f'id="{sid}"' in sc, sid
assert sc.index('id="financial"') < sc.index('id="activity"'), "financial first"

# --- W06 shared refinements ---
from common.render import STANDARD, dashboard, header  # noqa: E402
hd = header("P", primary=metric("Fees", "0", "usd", size="xl"), supporting=[metric("Owed", "", "usd")], findings=["<x>"],
            snapshots=[("Snapshot", "2026-11-17T22:45:39+00:00", "7645423"), ("Other", None, "Blockscout")], about="about <i>")
assert hd.index("d-ov-figs") < hd.index("d-keys") < hd.index("d-snapline"), "financial figures before findings, snapshot last"
assert "$0" in hd and NA in hd, "observed zero and missing stay distinct in the overview"
assert "17 Nov 2026, 22:45 UTC · block 7,645,423 · 1 other source dated separately" in hd and "&lt;x&gt;" in hd and "about &lt;i&gt;" in hd
assert '<details class="d-details d-about">' in hd and " open" not in hd, "long description and source list collapsed"
fd = sub("T", "<b>body</b>", caption="what is inside", fold=True)
assert fd.startswith('<details class="d-sub d-fold"><summary><h3>T</h3>') and "what is inside" in fd and " open" not in fd
ent = table([{"n": "Exchange", "a": "0x" + "c" * 40}, {"n": "", "a": "0x" + "d" * 40}], [Col("n", "Holder", under="a"), Col("v", "V", "num")])
assert ent.count('class="d-ent"') == 2 and ent.count("data-copy") == 2 and "d-ent-n>Exchange" in ent, "name over address, one cell"
assert "Holder" in ent and ">Address<" not in ent
sec = lambda i: section(i, i, "x")
pg = dashboard("t", "", [("financial", "F", sec("financial")), ("holders", "H", None), ("sources", "S", sec("sources"))])
assert 'href="#holders"' not in pg and 'href="#financial"' in pg and 'href="#sources"' in pg, "unsupported section and its nav omitted"
for bad in ([("sources", "S", sec("sources")), ("financial", "F", sec("financial"))], [("market", "M", sec("market"))]):
    try:
        dashboard("t", "", bad)
        raise RuntimeError("accepted")
    except AssertionError:
        pass
assert "counter(sec" in css and 'class="d-num" aria-hidden="true"></span>' in sec("x"), "numbers follow present sections"

# --- all five production dashboards ---
import importlib  # noqa: E402
NEEDLES = {
    "orbio": ("$6,808", "6,806.6", "2,745.84", "53,720.3", "28 Nov 2026, 19:56 UTC", "24 Nov 2026, 21:57 UTC",
              "not proof of wash trading", "not a safety assessment", "Book fees not yet swept"),
    "tesera": ("Observed zero", "Not countable", "Not published", "contradict each other", "monthly request quota",
               "not an on-chain observation", "Not visible on chain", "Inferred", "17 Nov 2026, 22:45 UTC"),
    "aether": ("7.75 HYPE", "Estimated", "Implied", "4.02%", "561,578", "differ by", "not on quite the same basis",
               "holds against treasury receipts", "MONTRA/KNTQ", "The research notes (10 Nov"),
    "priors": ("$547.51", "60 / 25 / 15%", "50 / 25 / 25%", "7,585", "7,523", "Not reconciled", "168h x56105", "not proof of misuse",
               "Approximate", "Different definitions, not combined"),
    "vex": ("$2,778", "$167", "Inferred", "fully diluted figure at the later price", "11 Nov 2026, 19:25 UTC", "28 Nov 2026, 19:55 UTC",
            "Not in the source data", "team policy, not enforced in code", "Crawlers and mirrors"),
}
OMIT = {"tesera": {"holders"}, "aether": {"token", "holders", "contracts"}}
for proj, needles in NEEDLES.items():
    h = importlib.import_module(f"{proj}.build_dashboard").build().read_text(encoding="utf-8")
    standalone(h)
    present = [i for i in STANDARD if f'<section class="d-sec" id="{i}"' in h]
    assert set(STANDARD) - set(present) == OMIT.get(proj, set()), (proj, present)
    assert [h.index(f'id="{i}"') for i in present] == sorted(h.index(f'id="{i}"') for i in present), f"{proj}: standard order"
    assert re.findall(r'<a href="#([a-z]+)"', h) == present, f"{proj}: nav lists exactly the sections present"
    assert present[0] == "financial" and h.index("d-ov-figs") < h.index('id="financial"'), f"{proj}: financial first, overview figure on top"
    assert h.count('class="d-m d-m-xl"') >= 2, f"{proj}: overview + financial headline"
    assert 'class="d-tag"' not in h, "component ids are showcase-only"
    assert h.count("<details class=\"d-sub d-fold\"") >= 1, f"{proj}: secondary groups fold"
    for n in needles:
        assert n in h, (proj, n)

# --- source data and collection scripts unchanged ---
allowed = ("build_dashboard.py", "dashboard.html", "local.html")
diff = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all", "--", "aether", "orbio", "priors", "tesera", "vex",
                       "holders.py", "probe.py", "trace.py", "common/chain.py", "common/add_holders_section.py", "common/holders_section.html"],
                      capture_output=True, text=True, cwd=HERE.parent).stdout.splitlines()
assert not [l for l in diff if l.strip() and not l.endswith(allowed) and "__pycache__" not in l], f"source data or scripts changed: {diff}"
print("ok", out, "+ components + W04 corrections + W06 shared + showcase + 5 dashboards + sources unchanged")
