"""Static dashboard renderer: Python builds the whole HTML page; the browser only presents it.
No Claude dash runtime, no external requests. Shared CSS/JS are inlined so the output is one self-contained file.
Values stay as stored in the CSVs; formatting is display-only.

Escaping contract
  Text parameters (label, title, note, caption, lede, summary, sub, findings) are escaped, unless wrapped in H(...).
  H marks trusted HTML built by this module (value(), status(), addr()...) or literal markup written in a build script.
  Parameters named body / blocks / *_html are compositions of component output and are inserted as HTML.

Formatting   num(v) -> float|None    fmt(v, kind, unit, compact) -> str|None (None = missing, never 0)
             value(...) -> html      kinds: num count usd price token pct ratio bps date datetime text bool addr
Figures      metric(label, v, kind, size="xl"|"l"|"m"|"s", note, basis)   metrics(*m)   kpis(primary, *secondary)
             status(state, label)
Charts       columns(x, series)  line(x, series)  hbars(items)  share_bar(parts)  compare(rows, a, b)
             series = [(name, values)] or [(name, values, slot)]: slot pins a colour so one measure keeps one colour.
             all plain HTML/CSS (+ one SVG polyline for lines); hover tips via data-tip; data table in <details>
Tables       table(rows, cols, limit, detail, total, total_if, sort)   Col(key, label, kind, ..., minor, under)
Structure    header() (executive overview)  nav()  section()  sub(fold=) (analytical group panel)  cols()  finding()  caveat()
             flag()  evidence()  records()  details()  provenance()  bullets()  page()  dashboard() (standard page: order + nav)
Standard     STANDARD = section ids in the required order; rules in common/DASHBOARD_STANDARD.md

Smoke preview: python -m common.render <project>  -> <project>/dashboard/local.html (every CSV as a table)"""
import csv
import math
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
NA = '<span class="d-na" title="Not available in the source data">—</span>'
EPOCH = datetime(1970, 1, 1)


class H(str):
    """Trusted HTML: inserted as is where a text parameter would otherwise be escaped."""
    __slots__ = ()


def _t(s):
    """Text parameter -> HTML: escaped unless it is H."""
    if s is None or s == "":
        return ""
    return str(s) if isinstance(s, H) else escape(str(s))


def load_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


# ---------- formatting ----------

def num(v):
    """float, or None for missing/non-numeric. '0' is 0.0, '' is None."""
    if v is None or isinstance(v, bool):
        return None
    try:
        x = float(v) if isinstance(v, (int, float)) else float(str(v).strip())
    except ValueError:
        return None
    return None if math.isnan(x) or math.isinf(x) else x


def _is_num(v):  # W02 raw-table helper
    return num(v) is not None


def _sig(x, n=3):
    """n significant digits, grouped, trailing zeros trimmed. Integer part never rounded away."""
    if x == 0:
        return "0"
    d = max(0, n - 1 - math.floor(math.log10(abs(x))))
    s = f"{x:,.{d}f}"
    return s.rstrip("0").rstrip(".") if "." in s else s


def _compact(x, n=3):
    a = abs(x)
    if a >= 1e4:
        for f, suf in ((1e12, "T"), (1e9, "B"), (1e6, "M"), (1e3, "K")):
            if a >= f * 0.9995:
                return _sig(x / f, n) + suf
    return _sig(x, n)


def _full(v, x):
    """Original precision from the stored string, with thousands separators."""
    s = str(v).strip()
    m = re.fullmatch(r"(-?)(\d+)(\.\d+)?", s)
    if m:
        return m[1] + f"{int(m[2]):,}" + (m[3] or "")
    return f"{x:,}"


def _dt(v):
    """datetime; offset-aware values are converted to UTC (still aware). Naive values stay naive (zone unknown)."""
    try:
        d = datetime.fromisoformat(str(v).strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return d.astimezone(timezone.utc) if d.tzinfo else d


def fmt(v, kind="num", unit="", compact=False):
    """Display text for one value. Returns None when the value is missing (caller shows NA); 0 is a value.
    A non-numeric string in a numeric column (e.g. 'not published') is shown as recorded.
    Datetimes with an offset are converted to UTC and labelled UTC; naive datetimes carry no zone label."""
    raw = "" if v is None else str(v).strip()
    if not raw:
        return None
    if kind in ("text", "addr"):
        return raw
    if kind == "bool":
        return {"true": "Yes", "false": "No"}.get(raw.lower(), raw)
    if kind in ("date", "datetime"):
        d = _dt(raw)
        if not d:
            return raw
        if kind == "date" or len(raw) == 10:
            return f"{d.day} {d:%b %Y}"
        return f"{d.day} {d:%b %Y}, {d:%H:%M}" + (" UTC" if d.tzinfo else "")
    x = num(raw)
    if x is None:
        return raw
    if kind == "count" and not compact:
        body = f"{x:,.0f}" if x.is_integer() else _full(raw, x)
    elif compact:
        body = _compact(abs(x), 4 if kind == "price" else 3)
    else:
        body = _full(raw.lstrip("-"), abs(x))
    if kind == "count" and compact and abs(x) < 1e6 and x.is_integer():
        body = f"{abs(x):,.0f}"
    sign = "−" if x < 0 else ""
    if kind in ("usd", "price"):
        return f"{sign}${body}" + (f" {unit}" if unit else "")
    if kind == "pct":
        return f"{sign}{body}%"
    if kind == "ratio":
        return f"{sign}{body}×"
    if kind == "bps":
        return f"{sign}{body} bps"
    return f"{sign}{body}" + (f" {unit}" if unit else "")


def short_addr(a):
    a = str(a).strip()
    return a[:6] + "…" + a[-4:] if re.fullmatch(r"0x[0-9a-fA-F]{40}", a) else a


def addr(a):
    """Shortened 0x address; full value in title and (with JS) a copy button. Already-short text is left as is."""
    a = str(a or "").strip()
    if not a:
        return NA
    if not re.fullmatch(r"0x[0-9a-fA-F]{40}", a):
        return f'<code class="d-addr">{escape(a)}</code>'
    return f'<code class="d-addr" title="{escape(a)}" data-copy="{escape(a)}">{escape(short_addr(a))}</code>'


def value(v, kind="num", unit="", compact=False):
    """HTML for one value: NA for missing, exact stored value in title when the display is rounded."""
    if kind == "addr":
        return H(addr(v))
    s = fmt(v, kind, unit, compact)
    if s is None:
        return H(NA)
    exact = fmt(v, kind, unit, False)
    t = f' title="Exact: {escape(exact)}"' if compact and exact != s else ""
    return H(f'<span class="d-val"{t}>{escape(s)}</span>' if t else escape(s))


def sort_key(v, kind="num"):
    """Typed value used for sorting: number, ISO timestamp (UTC when the source has an offset), or lowercase text.
    None = missing (sorts last)."""
    raw = "" if v is None else str(v).strip()
    if not raw:
        return None
    if kind in ("date", "datetime"):
        d = _dt(raw)
        return d.replace(tzinfo=None).isoformat() if d else raw.lower()
    if kind in ("text", "addr", "bool", "status"):
        return raw.lower()
    x = num(raw)
    return x if x is not None else raw.lower()


# ---------- figures ----------

STATES = ("confirmed", "inferred", "available", "unavailable", "alert", "neutral")


def status(state, label=None):
    """Recorded state only (e.g. confirmed/inferred attribution, a check that failed). Icon + label, never colour alone."""
    assert state in STATES, state
    return H(f'<span class="d-st d-st-{state}">{escape(label or state.capitalize())}</span>')


def basis_tag(basis):
    return f' <span class="d-basis" title="Derived from other measurements, not read directly">{escape(basis)}</span>' if basis else ""


def metric(label, v, kind="num", unit="", note="", size="m", basis="", compact=True, html_value=None):
    """size: xl = the one headline per section, l = secondary headline, m = supporting, s = compact stat.
    basis: e.g. 'Estimated' / 'Implied' for derived measurements. html_value overrides the formatted value."""
    val = html_value if html_value is not None else value(v, kind, unit, compact)
    n = f'<div class="d-m-n">{_t(note)}</div>' if note else ""
    return H(f'<div class="d-m d-m-{size}"><div class="d-m-k">{escape(label)}{basis_tag(basis)}</div>'
             f'<div class="d-m-v">{val}</div>{n}</div>')


def metrics(*items, cls=""):
    """A row of related figures sharing one grid; each sits under a hairline rule, no individual cards."""
    return H(f'<div class="d-ms {cls}">' + "".join(items) + "</div>")


def kpis(primary, *secondary):
    """Financial overview composition: one primary figure (size xl) beside a compact grid of secondary figures."""
    return H(f'<div class="d-kpis"><div class="d-kpi-main">{primary}</div>'
             f'<div class="d-kpi-rest">{"".join(secondary)}</div></div>')


# ---------- charts (HTML/CSS bars, SVG polyline for lines; no library) ----------

SERIES = 8  # categorical slots in dashboard.css, fixed order; a 9th series folds into "Other" upstream


def _series(series):
    """[(name, values, slot)]: slot defaults to the series position."""
    return [(s[0], s[1], s[2] if len(s) > 2 else i) for i, s in enumerate(series)]


def _ticks(m):
    """Clean axis ticks from 0 covering m: step of 1/2/2.5/5 x 10^k, at most 5 intervals."""
    if m <= 0:
        return [0, 1]
    raw = m / 4
    e = 10 ** math.floor(math.log10(raw))
    step = next(f * e for f in (1, 2, 2.5, 5, 10) if f * e >= raw)
    return [i * step for i in range(math.ceil(m / step - 1e-9) + 1)]


def _legend(series):
    if len(series) < 2:
        return ""
    return '<ul class="d-legend">' + "".join(f'<li><i class="d-s{s % SERIES + 1}"></i>{escape(n)}</li>' for n, _, s in series) + "</ul>"


def _xlabel(x, xkind):
    if xkind == "text":
        return fmt(x, "text")
    d = _dt(x)
    return f"{d.day} {d:%b}" if d else str(x)


def _times(x, xkind):
    """Seconds (UTC where known) for each x, or None when x is not all dates."""
    if xkind not in ("date", "datetime"):
        return None
    out = []
    for v in x:
        d = _dt(v)
        if d is None:
            return None
        out.append((d.replace(tzinfo=None) - EPOCH).total_seconds())
    return out


def _even(ts):
    return ts is not None and len({round(b - a) for a, b in zip(ts, ts[1:])}) <= 1


def _data_table(x, series, kind, unit, xhead):
    rows = [{"x": xi, **{n: vals[i] for n, vals, _ in series}} for i, xi in enumerate(x)]
    return details("Chart data", table(rows, [Col("x", xhead, "text")] + [Col(n, n, kind, unit) for n, _, _ in series], sort=False), cls="d-chart-data")


def _figure(title, note, legend, plot, data, prov="", cls=""):
    t = (f"<figcaption>{f'<b>{escape(title)}</b>' if title else ''}{f'<span>{note}</span>' if note else ''}</figcaption>"
         if title or note else "")
    return H(f'<figure class="d-chart {cls}">{t}{legend}{plot}{data}{prov}</figure>')


def single_obs(title, x, items, note=""):
    """Snapshot presentation when a series has fewer than two observations: no trend line is drawn."""
    when = fmt(x, "datetime") if x else "no observation"
    body = metrics(*items) if items else ""
    return H(f'<figure class="d-chart d-single"><figcaption><b>{escape(title)}</b></figcaption>{body}'
             f'<p class="d-cap">Only one observation ({escape(when)}). A trend appears after more refreshes.{" " + _t(note) if note else ""}</p></figure>')


def _axis(ticks, kind):
    n = len(ticks) - 1
    lab = "".join(f'<span style="bottom:{i / n * 100:.3f}%">{escape(fmt(round(t, 12), kind, "", True) or "0")}</span>' for i, t in enumerate(ticks))
    grid = "".join(f'<i style="bottom:{i / n * 100:.3f}%"></i>' for i in range(n + 1))
    return f'<div class="d-yax" aria-hidden="true">{lab}</div>', f'<div class="d-grid" aria-hidden="true">{grid}</div>'


def _xaxis(x, xkind, pos, every=False):
    """x labels placed at the same horizontal position (%) as their marks. Dates: first, each month start, last."""
    if every:
        return '<div class="d-xax d-xax-all" aria-hidden="true">' + "".join(f"<span>{escape(_xlabel(v, xkind))}</span>" for v in x) + "</div>"
    n = len(x)
    ds = [_dt(v) for v in x] if xkind in ("date", "datetime") else []
    cand = [0] + [i for i in range(1, n - 1) if ds[i].day == 1] + [n - 1] if ds and all(ds) else sorted({0, n // 2, n - 1})
    keep = []
    for i in cand:
        if not keep or pos[i] - pos[keep[-1]] >= 12:
            keep.append(i)
    if keep[-1] != n - 1:
        if len(keep) > 1 and pos[n - 1] - pos[keep[-1]] < 12:
            keep.pop()
        keep.append(n - 1)
    spans = []
    for i in keep:
        p = pos[i]
        style = "left:0" if p < 6 else "right:0" if p > 94 else f"left:{p:.3f}%;transform:translateX(-50%)"
        spans.append(f'<span style="{style}">{escape(_xlabel(x[i], xkind))}</span>')
    return '<div class="d-xax" aria-hidden="true">' + "".join(spans) + "</div>"


def _tip(xi, xkind, series, i, kind, unit):
    head = fmt(xi, "date" if xkind == "date" else "datetime") if xkind in ("date", "datetime") else str(xi)
    return (head or str(xi)) + "\n" + "\n".join(f"{n}: {fmt(vals[i], kind, unit) or '—'}" for n, vals, _ in series)


def columns(x, series, kind="num", unit="", title="", note="", xkind="date", xhead="Date", height=220, labels=None, prov=""):
    """Vertical bars. One series = simple/distribution; several = stacked (caller guarantees they are additive parts).
    series: [(name, [values], slot?)]. Missing values draw nothing and show '—' (never 0). Negative values unsupported.
    Bars are evenly spaced: for dates with uneven gaps the caption says it is a category axis."""
    series = _series(series)
    nums = [[num(v) for v in vals] for _, vals, _ in series]
    tot = [sum(v for v in col if v is not None) for col in zip(*nums)]
    assert all(v is None or v >= 0 for s in nums for v in s), "columns(): negative values not supported"
    ticks = _ticks(max(tot, default=0))
    top = ticks[-1]
    labels = len(x) <= 12 if labels is None else labels
    ts = _times(x, xkind)
    if ts is not None and len(x) > 2 and not _even(ts):
        note = H(_t(note) + ' <span class="d-cap">Category axis: bars are evenly spaced, the dates are not.</span>')
    yax, grid = _axis(ticks, kind)
    cols_html = []
    for i, xi in enumerate(x):
        segs = "".join(f'<i class="d-s{s % SERIES + 1}" style="height:{nums[k][i] / top * 100:.3f}%"></i>'
                       for k, (_, _, s) in enumerate(series) if nums[k][i])
        cap = f'<em style="bottom:{tot[i] / top * 100:.3f}%">{escape(fmt(tot[i], kind, "", True))}</em>' if labels and any(n[i] is not None for n in nums) else ""
        cols_html.append(f'<div class="d-col" data-tip="{escape(_tip(xi, xkind, series, i, kind, unit))}">{segs}{cap}</div>')
    pos = [(i + 0.5) / len(x) * 100 for i in range(len(x))]
    plot = (f'<div class="d-plot" style="--h:{height}px">{yax}<div class="d-area">{grid}<div class="d-cols">{"".join(cols_html)}</div></div></div>'
            + (_xaxis(x, xkind, pos, labels) if x else ""))
    return _figure(title, _t(note), _legend(series), plot, _data_table(x, series, kind, unit, xhead), prov)


def line(x, series, kind="num", unit="", title="", note="", xkind="date", xhead="Date", height=220, prov=""):
    """One or more series on ONE shared axis (same unit only; never a second y-axis). Gaps for missing values.
    Dates are placed by time, so uneven observation intervals keep their real spacing.
    Fewer than two observations -> single_obs() instead of a misleading line."""
    series = _series(series)
    if len(x) < 2:
        return single_obs(title, x[0] if x else None, [metric(n, vals[0] if vals else None, kind, unit) for n, vals, _ in series], note)
    nums = [[num(v) for v in vals] for _, vals, _ in series]
    ticks = _ticks(max((v for s in nums for v in s if v is not None), default=0))
    top = ticks[-1]
    yax, grid = _axis(ticks, kind)
    n = len(x)
    ts = _times(x, xkind)
    if ts and ts[-1] > ts[0]:
        pos = [(0.5 + (t - ts[0]) / (ts[-1] - ts[0]) * (n - 1)) / n * 100 for t in ts]
    else:
        pos = [(i + 0.5) / n * 100 for i in range(n)]
    paths, dots = [], []
    for k, s in enumerate(nums):
        segs, cur = [], []
        for i, v in enumerate(s):
            if v is None:
                cur and segs.append(cur)
                cur = []
            else:
                cur.append(f"{pos[i]:.3f},{100 - v / top * 100:.3f}")
        cur and segs.append(cur)
        c = f"d-s{series[k][2] % SERIES + 1}"
        paths += [f'<polyline class="{c}" points="{" ".join(p)}"/>' for p in segs if len(p) > 1]
        dots += [f'<b class="{c}" style="left:{p[0].split(",")[0]}%;top:{p[0].split(",")[1]}%"></b>' for p in segs if len(p) == 1]  # isolated point
        last = max((i for i, v in enumerate(s) if v is not None), default=None)
        if last is not None:
            dots.append(f'<b class="{c}" style="left:{pos[last]:.3f}%;top:{100 - s[last] / top * 100:.3f}%"></b>')
    edges = [0] + [(pos[i] + pos[i + 1]) / 2 for i in range(n - 1)] + [100]
    bands = "".join(f'<div class="d-band" style="left:{edges[i]:.3f}%;width:{edges[i + 1] - edges[i]:.3f}%" '
                    f'data-tip="{escape(_tip(xi, xkind, series, i, kind, unit))}"></div>' for i, xi in enumerate(x))
    svg = f'<svg class="d-lines" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">{"".join(paths)}</svg>'
    plot = (f'<div class="d-plot" style="--h:{height}px">{yax}<div class="d-area">{grid}{svg}<div class="d-dots">{"".join(dots)}</div>'
            f'{bands}</div></div>' + _xaxis(x, xkind, pos))
    return _figure(title, _t(note), _legend(series), plot, _data_table(x, series, kind, unit, xhead), prov)


def hbars(items, kind="num", unit="", title="", note="", domain=None, limit=None, prov="", slot=0):
    """Horizontal bars, in the order given (ranking is the caller's analytical choice).
    items: [{"label", "value", "sub"?, "slot"?}]. domain=100 for percentages of a whole (concentration)."""
    vals = [num(i["value"]) for i in items]
    top = domain or max((v for v in vals if v is not None), default=0) or 1
    rows = []
    for it, v in zip(items, vals):
        w = 0 if v is None else max(v / top * 100, 0)
        sub = f'<span class="d-hb-sub">{_t(it["sub"])}</span>' if it.get("sub") else ""
        bar = f'<i class="d-s{it.get("slot", slot) % SERIES + 1}" style="width:{w:.3f}%"></i>' if w > 0 else ""  # zero draws nothing
        rows.append(f'<li data-item><span class="d-hb-l">{escape(it["label"])}{sub}</span>'
                    f'<span class="d-hb-t">{bar}</span>'
                    f'<span class="d-hb-v">{value(it["value"], kind, unit, True)}</span></li>')
    lim = f' data-limit="{limit}"' if limit and len(items) > limit else ""
    dom = f' <span class="d-cap">Scale: 0–{escape(fmt(domain, kind))}</span>' if domain else ""
    return _figure(title, _t(note) + dom, "", f'<ul class="d-hbars"{lim}>{"".join(rows)}</ul>', "", prov)


def share_bar(parts, kind="num", unit="", title="", note="", total_label="Total", prov=""):
    """One whole split into mutually exclusive parts: [(label, value, slot?)]. The caller guarantees the parts don't overlap.
    Segment widths are exact shares (separators are drawn inside segments, never added to them).
    If any part is missing, the total is labelled a known subtotal and shares are 'of known subtotal'."""
    vals = [(p[0], num(p[1]), p[2] if len(p) > 2 else i) for i, p in enumerate(parts)]
    assert all(v is None or v >= 0 for _, v, _ in vals), "share_bar(): negative parts not supported"
    missing = [l for l, v, _ in vals if v is None]
    tot = sum(v for _, v, _ in vals if v)
    of = " of known" if missing else ""
    blocks, legend, tiny = [], [], False
    for l, v, s in vals:
        share = v / tot * 100 if tot and v is not None else None
        c = f"d-s{s % SERIES + 1}"
        if share:
            tiny |= share < 0.5
            lab = f"<em>{share:.0f}%</em>" if share >= 9 else ""
            blocks.append(f'<i class="{c}" style="width:{share:.4f}%" data-tip="{escape(f"{l}: {fmt(v, kind, unit)} ({_sig(share)}%{of})")}">{lab}</i>')
        legend.append(f'<li><i class="{c}"></i>{escape(l)} <b>{value(v, kind, unit, True)}</b>'
                      f'{f" <span>{_sig(share)}%{of}</span>" if share is not None else " <span>not available</span>"}</li>')
    tl = f"Known subtotal ({len(missing)} of {len(vals)} parts not available)" if missing else total_label
    extra = (" Parts under 0.5% are too thin to draw; their values are in the legend." if tiny else "")
    plot = (f'<div class="d-share" role="img" aria-label="{escape("; ".join(f"{l}: {fmt(v, kind, unit) or "not available"}" for l, v, _ in vals))}">'
            f'{"".join(blocks)}</div><ul class="d-legend d-legend-v">{"".join(legend)}'
            f'<li class="d-share-tot">{escape(tl)} <b>{value(tot, kind, unit, True)}</b></li></ul>')
    return _figure(title, _t(note) + (f'<span class="d-cap">{extra}</span>' if extra else ""), "", plot, "", prov, "d-sharefig")


def compare(rows, a_label, b_label, title="", note="", log=False, prov=""):
    """Same metric under two scopes (e.g. app-wide vs protocol-only, reported vs observed).
    rows: [{"label", "a", "b", "kind", "unit", "note"?}]. Shows both values, b as a share of a, and bars on a per-row
    scale (log10 when log=True: only for magnitudes many orders apart, and the caption says so). Zero draws no bar."""
    out = []
    for r in rows:
        a, b = num(r["a"]), num(r["b"])
        k, u = r.get("kind", "num"), r.get("unit", "")
        top = max(v for v in (a, b, 0) if v is not None) or 1
        sc = (lambda v: math.log10(1 + v) / math.log10(1 + top) * 100) if log else (lambda v: v / top * 100)
        bar = lambda v, s: f'<span class="d-cmp-t"><i class="d-s{s}" style="width:{0 if not v else max(sc(v), 0.4):.3f}%"></i></span>'
        share = f"{_sig(b / a * 100)}%" if a and b is not None else None
        rn = f'<span class="d-cmp-n">{escape(r["note"])}</span>' if r.get("note") else ""
        out.append(
            f'<tr><th scope="row">{escape(r["label"])}{rn}</th>'
            f'<td class="n" data-label="{escape(a_label)}">{value(r["a"], k, u, True)}{bar(a, 1)}</td>'
            f'<td class="n" data-label="{escape(b_label)}">{value(r["b"], k, u, True)}{bar(b, 2)}</td>'
            f'<td class="n" data-label="Share">{escape(share) if share else NA}</td></tr>')
    head = (f'<thead><tr><th scope="col">Metric</th><th scope="col" class="n"><i class="d-key d-s1"></i>{escape(a_label)}</th>'
            f'<th scope="col" class="n"><i class="d-key d-s2"></i>{escape(b_label)}</th><th scope="col" class="n">{escape(b_label)} as % of {escape(a_label)}</th></tr></thead>')
    scale = " Bars: log scale, each row on its own scale." if log else " Bars: each row on its own linear scale."
    return _figure(title, _t(note) + f'<span class="d-cap">{scale}</span>', "",
                   f'<div class="d-scroll"><table class="d-table d-cmp">{head}<tbody>{"".join(out)}</tbody></table></div>', "", prov)


# ---------- tables ----------

@dataclass
class Col:
    key: str
    label: str = None
    kind: str = "text"     # see fmt(); 'status' uses states; 'raw' shows the stored string unchanged
    unit: str = ""
    compact: bool = False  # summaries only; detail tables keep stored precision
    states: dict = field(default_factory=dict)  # status: recorded value (lowercase) -> (state, label)
    bar: bool = False      # inline proportional bar, scaled to the column max (or 100 for pct)
    minor: bool = False    # hidden on narrow screens; its value moves into the row's detail panel there
    under: str = ""        # entity column: key of a second value (usually the address) shown under the name, same cell

    def __post_init__(self):
        self.label = self.label or self.key


def _num_kind(k):
    return k in ("num", "count", "usd", "price", "token", "pct", "ratio", "bps")


def _inner(c, v, colmax=None, row=None):
    """(td class, inner html) for one cell. Col.under: the name with the row's address beneath it (one entity cell)."""
    if c.under:
        u = (row or {}).get(c.under)
        name = value(v, c.kind) if str(v or "").strip() else ""
        return "", f'<span class="d-ent">{f"<span class=d-ent-n>{name}</span>" if name else ""}{value(u, "addr") if u else ""}</span>'
    if c.kind == "status":
        raw = str(v or "").strip()
        st = c.states.get(raw.lower())
        return "", status(*st) if st else (escape(raw) if raw else NA)
    if c.kind == "raw":
        return ("n" if _is_num(v) else ""), escape(v or "")
    inner = value(v, c.kind, c.unit, c.compact)
    if c.bar and num(v) is not None and colmax:
        inner = f'<span class="d-cbar"><i style="width:{num(v) / colmax * 100:.2f}%"></i></span>{inner}'
    return ("n" if _num_kind(c.kind) or c.kind in ("date", "datetime") else ""), inner


def _cell(c, v, colmax=None, attr="", extra="", row=None):
    cls, inner = _inner(c, v, colmax, row)
    cls = " ".join(x for x in (cls, extra, "d-minor" if c.minor else "") if x)
    cls = f' class="{cls}"' if cls else ""
    return f"<td{cls}{attr}>{inner}</td>"


def _sv(c, v):
    if c.kind == "raw":
        x = num(v)
        return x if x is not None else (str(v).lower() if v else None)
    return sort_key(v, c.kind)


def table(rows, cols=None, *, limit=None, detail=None, total=None, total_if=None, sort=True, cls=""):
    """Compact table. cols: list of Col or keys (default: CSV header, raw values as stored).
    limit: rows shown before 'Show all' (JS; all rows visible without JS). detail: Cols shown in an expandable row.
    Col(minor=True): hidden below 640px, and shown in the expandable row there instead.
    total: one row dict rendered in <tfoot> (never sorted). total_if(row): rows styled as subtotals in place;
    tables with in-place totals are not sortable, since sorting would move a total away from its parts.
    Sorting uses each cell's typed data-v, not its display text; missing values sort last.
    The first column is the row's entity label (class pk)."""
    if not rows:
        return H('<p class="d-meta">No rows.</p>')
    cols = [c if isinstance(c, Col) else Col(c, c, "raw") for c in (cols or [Col(k, k, "raw") for k in rows[0]])]
    detail = [c if isinstance(c, Col) else Col(c) for c in (detail or [])]
    minor = [c for c in cols if c.minor]
    sort = sort and not total_if
    colmax = {c.key: (100 if c.kind == "pct" else max((num(r.get(c.key)) or 0 for r in rows), default=0)) for c in cols if c.bar}
    th = []
    for c in cols:
        t = "num" if _num_kind(c.kind) or (c.kind == "raw" and all(_is_num(r.get(c.key)) or not r.get(c.key) for r in rows)) else \
            "date" if c.kind in ("date", "datetime") else "text"
        k = " ".join(x for x in ("n" if t != "text" else "", "d-minor" if c.minor else "") if x)
        th.append(f'<th scope="col"{f" class=\"{k}\"" if k else ""} data-type="{t}">{escape(c.label)}</th>')
    if detail or minor:
        th.append('<th class="d-tog"><span class="d-sr">Details</span></th>')
    body = []
    for r in rows:
        tds = []
        for j, c in enumerate(cols):
            sv = _sv(c, r.get(c.key))
            tds.append(_cell(c, r.get(c.key), colmax.get(c.key), f' data-v="{escape(str(sv))}"' if sv is not None else " data-na",
                             "pk" if j == 0 and not _num_kind(c.kind) else "", r))
        tr_cls = ' class="d-total"' if total_if and total_if(r) else ""
        has_d = any(str(r.get(c.key) or "").strip() for c in detail)
        has = has_d or bool(minor)
        tog = (f'<td class="d-tog{"" if has_d else " d-tog-sm"}"></td>' if has else "<td></td>") if detail or minor else ""
        body.append(f'<tr{tr_cls}>{"".join(tds)}{tog}</tr>')
        if has:
            dl = "".join(f'<div class="d-sm-only"><dt>{escape(c.label)}</dt><dd>{_inner(c, r.get(c.key), row=r)[1]}</dd></div>' for c in minor)
            dl += "".join(f"<div><dt>{escape(c.label)}</dt><dd>{_inner(c, r.get(c.key), row=r)[1]}</dd></div>" for c in detail)
            body.append(f'<tr class="d-detail{"" if has_d else " d-detail-sm"}"><td colspan="{len(cols) + 1}"><dl>{dl}</dl></td></tr>')
    foot = ""
    if total:
        foot = "<tfoot><tr class=\"d-total\">" + "".join(_cell(c, total.get(c.key), None) for c in cols) + ('<td></td>' if detail or minor else "") + "</tr></tfoot>"
    attrs = (' data-sort' if sort else "") + (f' data-limit="{limit}"' if limit and len(rows) > limit else "")
    return H(f'<div class="d-scroll"><table class="d-table {cls}"{attrs}><thead><tr>{"".join(th)}</tr></thead>'
             f'<tbody>{"".join(body)}</tbody>{foot}</table></div>')


# ---------- structure ----------

def provenance(source, as_of=None, block=None, period=None, basis=None):
    """One line of data provenance. Use once per group when its components share source and period."""
    bits = [f"<b>Source</b> {escape(source)}"]
    if as_of:
        bits.append(f"Snapshot {escape(fmt(as_of, 'datetime'))}")
    if block:
        bits.append(f"block {escape(fmt(block, 'count'))}")
    if period:
        bits.append(f"Period: {escape(period)}")
    if basis:
        bits.append(escape(basis))
    return H(f'<p class="d-prov">{" · ".join(bits)}</p>')


def finding(text_html, title=""):
    """A research observation (interpretation). Kept short; evidence goes in evidence()."""
    t = f"<b>{escape(title)}</b> " if title else ""
    return H(f'<p class="d-find">{t}{text_html}</p>')


def caveat(text_html):
    return H(f'<p class="d-caveat"><b>Caveat</b> {text_html}</p>')


def flag(text_html):
    """A contradiction or data issue found while presenting the data; never silently resolved."""
    return H(f'<p class="d-flag"><b>Data flag</b> {text_html}</p>')


def details(summary, body, open=False, cls="d-details"):
    return H(f'<details class="{cls}"{" open" if open else ""}><summary>{escape(summary)}</summary><div class="d-det-body">{body}</div></details>')


def evidence(summary, body, open=False):
    return details(summary, body, open, "d-details d-ev")


def records(summary, body, open=False):
    """Detailed records / technical information: collapsed by default, visually quieter than analysis."""
    return details(summary, body, open, "d-details d-rec")


def section(id, title, body, meta="", *, lede="", prov=""):
    """Primary analytical section: number + heading, optional lede (analytical context), groups, shared provenance.
    Numbers come from a CSS counter, so an omitted section leaves no gap."""
    n = '<span class="d-num" aria-hidden="true"></span>'
    m = f'<p class="d-meta">{escape(meta)}</p>' if meta else ""
    l = f'<p class="d-lede">{_t(lede)}</p>' if lede else ""
    return H(f'<section class="d-sec" id="{escape(id)}"><header class="d-sec-h"><h2>{n}{escape(title)}</h2>{m}{l}</header>{body}{prov}</section>')


def sub(title, body, caption="", tag="", fold=False):
    """Analytical group: one question with its metrics, charts and explanation, on one subtle surface.
    fold=True: secondary or detailed group, collapsed to its heading + caption (the caption says what is inside).
    tag: optional component label (showcase only; never in production dashboards)."""
    t = f'<span class="d-tag">{escape(tag)}</span>' if tag else ""
    c = f'<p class="d-cap">{_t(caption)}</p>' if caption else ""
    h = f"<h3>{escape(title)}{t}</h3>" if title or tag else ""
    if fold:
        return H(f'<details class="d-sub d-fold"><summary>{h}{c}</summary><div class="d-fold-body">{body}</div></details>')
    return H(f'<div class="d-sub">{h}{c}{body}</div>')


def bullets(*items):
    """Plain list of trusted HTML items (definitions, method notes, flags)."""
    return H("<ul>" + "".join(f"<li>{i}</li>" for i in items) + "</ul>")


def cols(*blocks, ratio="1fr 1fr"):
    """Side-by-side layout; stacks below 760px."""
    return H(f'<div class="d-cols2" style="--cols:{ratio}">' + "".join(f"<div>{b}</div>" for b in blocks) + "</div>")


def header(name, *, primary="", supporting=(), findings=(), eyebrow="", networks=(), question="", snapshots=(), about=""):
    """Executive overview: identity, the primary financial figure with a few supporting figures, key findings and one
    compact snapshot line. primary: metric(size="xl"); supporting: 2-5 metric(size="m"), financial first, then the most
    important activity / token / ownership figures. findings: 3-5 short interpretations (escaped unless H).
    question: the research question in one line. snapshots: [(label, timestamp, extra)]; the first is the headline
    snapshot, shown inline. All of them, plus `about` (description, scope), sit under a collapsed 'About this dashboard'."""
    net = "".join(f"<li>{escape(n)}</li>" for n in networks)
    snaps = []
    for l, ts, b in snapshots:
        bits = [fmt(ts, "datetime") or ""] if ts else []
        if b:
            bits.append(f"block {fmt(b, 'count')}" if num(b) is not None else str(b))
        snaps.append((l, " · ".join(x for x in bits if x)))
    more = len(snaps) - 1
    line1 = (f'<p class="d-snapline"><b>{escape(snaps[0][0])}</b> {escape(snaps[0][1])}'
             + (f" · {more} other source{'s' if more > 1 else ''} dated separately" if more else "") + "</p>") if snaps else ""
    slist = "".join(f"<li><b>{escape(l)}</b> <span>{escape(t)}</span></li>" for l, t in snaps)
    ab = (f'<details class="d-details d-about"><summary>About this dashboard and its sources</summary><div class="d-det-body">'
          f'{f"<div class=d-desc>{_t(about)}</div>" if about else ""}{f"<ul class=d-snaps>{slist}</ul>" if slist else ""}</div></details>'
          if about or slist else "")
    fl = "".join(f"<li>{_t(f)}</li>" for f in findings)
    return H(f'<header class="d-head">'
             f'<div class="d-ident">{f"<p class=d-eyebrow>{escape(eyebrow)}</p>" if eyebrow else ""}<h1>{escape(name)}</h1>'
             f'{f"<ul class=d-nets>{net}</ul>" if net else ""}</div>'
             + (f'<div class="d-ov-figs">{primary}<div class="d-ov-rest">{"".join(supporting)}</div></div>' if primary else "") +
             f'{f"<div class=d-keys><h2>Key findings</h2><ol>{fl}</ol></div>" if fl else ""}'
             f'<div class="d-ov-meta">{f"<p class=d-question>{_t(question)}</p>" if question else ""}{line1}{ab}</div></header>')


def nav(items):
    """In-page navigation: [(id, label)]. Wraps on narrow screens so every section stays one tap away."""
    return H('<nav class="d-nav" aria-label="Sections"><ul>' + "".join(f'<li><a href="#{escape(i)}">{escape(l)}</a></li>' for i, l in items) + "</ul></nav>")


STANDARD = ("financial", "activity", "token", "holders", "treasury", "research", "contracts", "sources")


def dashboard(title, head, sections):
    """A production dashboard page. sections: [(id, nav label, section html or None)] with STANDARD ids in STANDARD order.
    A section without supporting data is passed as None and is left out together with its nav entry."""
    secs = [(i, l, h) for i, l, h in sections if h]
    ids = [i for i, _, _ in secs]
    assert set(ids) <= set(STANDARD) and ids == sorted(ids, key=STANDARD.index), f"non-standard section order: {ids}"
    assert all(f'id="{i}"' in h for i, _, h in secs), "section id does not match its nav entry"
    return page(title, [head, nav([(i, l) for i, l, _ in secs])] + [h for _, _, h in secs], heading=False)


def page(title, blocks, js=True, heading=True):
    css = (HERE / "dashboard.css").read_text(encoding="utf-8")
    script = f"<script>\n{(HERE / 'dashboard.js').read_text(encoding='utf-8')}</script>\n" if js else ""
    h1 = f"<h1>{escape(title)}</h1>\n" if heading else ""
    return (f'<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
            f'<meta name="viewport" content="width=device-width, initial-scale=1">\n<meta name="color-scheme" content="light dark">\n'
            f"<title>{escape(title)}</title>\n<style>\n{css}</style>\n</head>\n<body>\n"
            f'<main class="d-page">\n{h1}' + "\n".join(blocks) +
            f"\n</main>\n{script}</body>\n</html>\n")


def smoke(project):
    """Technical fixture: every CSV in <project>/dashboard/ as a table, in filename order. Not a dashboard design."""
    d = HERE.parent / project / "dashboard"
    blocks = [section(p.stem, p.stem, table(load_csv(p)), meta=f"Source: {project}/dashboard/{p.name}")
              for p in sorted(d.glob("*.csv"))]
    blocks.append(details("About this page", "<p>Smoke render of the raw CSVs, built by common/render.py.</p>"))
    out = d / "local.html"
    out.write_text(page(f"{project}: local render", blocks), encoding="utf-8")
    return out


if __name__ == "__main__":
    print(smoke(sys.argv[1]))
