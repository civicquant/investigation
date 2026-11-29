# Protocol intelligence dashboard standard

The authoritative rules for building a protocol dashboard in this repository. It describes the system as implemented in
`common/render.py`, `common/modules.py`, `common/dashboard.css` and `common/dashboard.js`, and the five builds that use it:
`orbio/`, `tesera/`, `aether/`, `priors/` and `vex/` `build_dashboard.py`. Follow it; don't invent another visual system or page structure.

## 1. Purpose and scope
- One standalone HTML file per protocol, rendered in Python at build time from the project's existing `dashboard/*.csv`. No network,
  framework, schema interpreter, database or runtime fetch. Shared CSS and JS are inlined. The page reads fully without JS.
- A dashboard answers the project's research question with financial performance first. It presents existing research. It never
  collects, refreshes or recomputes it.
- Build: `python -m <project>.build_dashboard` writes `<project>/dashboard/dashboard.html`. Test: `python -m common.test_render`.

## 2. Standard sections and order
Use `dashboard(title, header(...), [(id, nav label, section html or None), ...])`. It enforces this order and builds the nav.

| # | id | Title | Contains |
|---|---|---|---|
| 0 | (header) | Executive overview | identity, primary financial figure, supporting figures, key findings, snapshot |
| 1 | `financial` | Financial performance and revenue | revenue / fees, their composition and allocation, revenue trend |
| 2 | `activity` | Protocol activity and adoption | usage counts, users, distributions, concentration of activity |
| 3 | `token` | Token and market information | price, FDV / market cap, liquidity, volume, supply, burns |
| 4 | `holders` | Holders and ownership | `holders_module()` |
| 5 | `treasury` | Treasury and value distribution | treasury flows, buybacks, burns, payouts, reserve, pool accounting |
| 6 | `research` | Additional research findings (may be retitled, e.g. "Fee path verification") | a distinct investigation that fits nowhere above |
| 7 | `contracts` | Contracts and transparency | `contracts_module()`, tracked wallets, refresh checks |
| 8 | `sources` | Sources and methodology | data files, definitions, method and limits, data flags |

- If a section has no supporting data, pass `None`: the section and its nav entry disappear, and the numbering (a CSS counter) closes the gap.
  Examples: Tesera has no holders; Aether has no token, holders or contracts data. Never add a placeholder, and never fetch or derive new
  datasets just to fill a section.
- Put project-specific findings in the standard section they belong to, e.g. Priors borrower/backer concentration goes in Activity.
  Use `research` only for an investigation that fits nowhere else (Orbio wallet behaviour, Aether top pools, Vex downloads, Priors loan duration).
- The number of metrics, charts and groups varies by project. Don't pad.

## 3. Financial-first requirements
- Section 01 is always `financial`, and the overview's primary figure is financial.
- Lead with the protocol's own revenue (fees kept, treasury receipts, loan fees) as an `xl` metric inside `kpis(primary, *secondary)`.
- Show composition (`share_bar`) and allocation (lenders / backers / reserve, treasury / team) next to it, then the trend (`columns`, 280px).
- Keep financial definitions apart. Never add up incompatible measures: gross LP fees vs treasury receipts (Aether), all observed streams
  vs amounts reaching the treasury (Vex), fees written vs `totalFeesEarned()` (Priors). Show them as separate metrics, or in a `compare()`.
- State unavailable financial information explicitly (`status("unavailable", ...)`), never as 0.

## 4. Executive overview: `header()`
`header(name, eyebrow="Protocol intelligence", networks=(chain, tokens, ...), primary=metric(..., size="xl"), supporting=(2–5 metric(...)),
findings=[3–5], question="one line", snapshots=[(label, ts, extra), ...], about=H("<p>…</p>"))`
- Order on every screen: identity → figures → key findings → question + one-line snapshot → collapsed "About this dashboard and its sources".
  On mobile the primary figure must sit in the first screen (browser-tested).
- Supporting figures: financial first, then the most important activity, token or ownership figure available. Use what the data has;
  there is no fixed KPI set. Put a qualification that changes the meaning of a headline in its `note` or `basis` (e.g. "observed zero",
  "Estimated", "window as recorded; see flag in 01").
- Findings are one-sentence interpretations, not copies of later paragraphs. The protocol description, background and full snapshot list
  go in `about`. The first snapshot is the headline one; the others are listed in About and repeated next to the figures they date.

## 5. Information hierarchy
| Level | What | How |
|---|---|---|
| Primary | headline financial figure, essential evidence, research findings, material flags | visible: `kpis`, charts, `finding`, `flag` |
| Secondary | supporting analysis that matters to most readers | visible `sub()` groups, compact |
| Detailed | project-specific deep dives, long ranked lists, definitions, method | `sub(..., fold=True, caption="what is inside")` |
| Records | granular tables, technical lists, raw data behind a chart | `records()`, `Chart data` (automatic), row `detail=` |

Never fold the primary financial evidence, a research finding, or a flag/caveat that qualifies a visible figure.

## 6. Component catalogue and when to use each (`common/render.py`)
| Need | Component |
|---|---|
| One value | `metric(label, v, kind, unit, note, size, basis)`. Sizes: `xl` once per overview and per primary group, `l` group figures, `m` supporting, `s` parameters |
| Headline + its parts | `kpis(primary, *secondary)` |
| Row of related values | `metrics(*m)` |
| Recorded state | `status(state, label)`: `confirmed`, `inferred`, `available`, `unavailable`, `alert`, `neutral` (always icon + label) |
| Trend over dates | `columns()` for flows per period (stacked only if the parts add up); `line()` for levels and cumulatives on one axis |
| Ordered buckets | `columns(xkind="text", labels=True)` |
| Ranking, or % of a whole | `hbars()` (`domain=100` for shares of supply or loans; `limit=` for long lists) |
| Parts of one whole | `share_bar()` (parts must not overlap; missing parts give a "known subtotal") |
| Same metric, two scopes | `compare(rows, a, b)`: shows both values and b as % of a |
| Records | `table(rows, cols, limit, detail, total, total_if)` with `Col(key, label, kind, unit, compact, states, bar, minor, under)` |
| Interpretation / limitation / contradiction | `finding()`, `caveat()`, `flag()` |
| Group / layout | `section()`, `sub(fold=)`, `cols(ratio=)`, `bullets()`, `evidence()`, `records()`, `provenance()` |

Text parameters are escaped. Wrap trusted markup in `H(...)`. Composition parameters (`body`, `*_html`) are HTML.
Add a component only when a migration shows a real need. Say why in this file (§17).

## 7. Shared holder and contract modules (`common/modules.py`)
- `holders_module(holders, holders_history, src, tokens=None, limit=5)`: per token, the holder count, concentration bars, a history line
  (drawn only from two observations; before that a one-line note), and the ranked list (entity column, top 5 + Show all 50). A single token
  is laid out in two columns. Use it whenever `holders.csv` / `holders_history.csv` exist (written by `holders.py`). Put a lede on the
  section saying when Blockscout was read.
- `contracts_module(contracts, src, note=caveat(...))`: summary counts plus a table (entity column, verification status; proxy, upgrade
  function, admin-function count and owner go into row details on mobile). Always include its "not a safety assessment" caveat. Put the
  module in `sub("What the contracts let their owners do", ...)`.
- Without these datasets, Contracts and transparency can carry tracked wallets and checks, as Tesera does.

## 8. Grouping rules
- One `sub()` answers one question ("Where the reserve goes"). Its metrics, chart, finding and caveats sit together inside it.
- Use `cols()` only for groups or components of comparable weight. It stacks below 860px.
- One `provenance()` line per section when every figure shares a source and period. Give a group its own line only when its source
  or time differs (Blockscout market data, holder reads).
- Each element does one job: section lede = analytical context; metric = value; chart = relationship or trend; `finding` = interpretation;
  `caveat` = limitation; `flag` = data contradiction. Don't repeat a sentence across them.

## 9. Chart selection
- Draw a chart only when the data varies. With no meaningful variation (Tesera's two zero weeks), use a table or metrics and say so.
- Stacked columns only for additive parts; say "Stacked: …" in the note. One measure keeps one colour slot across the page (pin `slot`).
- Lines place dates by time. Columns on uneven dates are captioned as a category axis automatically.
- `compare()` uses linear per-row bars by default. When magnitudes differ by orders, keep it linear and point to the share column
  (Aether activity, Vex Inference). `log=True` exists but visually exaggerates small values, so no production dashboard uses it.
- Heights: primary financial trend 280, default 220, compact 160–200 (mobile caps at 200).

## 10. Progressive disclosure
- Visible by default: the overview, every section's primary group, findings and flags.
- Fold with `sub(fold=True, caption=…)`: long ranked wallet or owner tables, secondary investigations (roles, counterparties, bots),
  definitions, method and limits. The caption must say what is inside.
- `records()` for technical or raw tables behind a visible summary (treasury flow table, top-pools table, downloads table).
- Tables: `limit=5–8` with Show all. `detail=` for long text, evidence and secondary columns.

## 11. Numbers and visual conventions
- Kinds: `usd price token count pct ratio bps date datetime text bool addr`. Compact form (3 significant figures, K/M/B from 10K) in
  summaries; tables and tooltips keep stored precision. A rounded value carries `title="Exact: …"`.
- Values are displayed as stored ("0.0" shows as $0.0). Don't edit the CSV to make it look tidy.
- Datetimes with an offset are shown in UTC and labelled UTC. Naive ones are not labelled.
- Tabular figures, neutral canvas, white group panels, one accent, the validated eight-colour series palette, light and dark. No
  project-specific stylesheet: every dashboard uses `common/dashboard.css` unchanged.

## 12. Missing, zero, estimated and limited history
- Missing → `—` ("Not available in the source data"). Never 0. `fmt()` returns `None` for missing.
- Observed zero → show `0` and say "observed zero" or "recorded zero" in the note.
- A recorded 0 that could not have been observed (KNTQ bought with no buyback wallet; swap fees "not visible on chain") →
  `status("unavailable", "Not countable" / "Not visible on chain")` with the stored value in the note, plus a `flag()` if the dataset
  presents it as a measurement.
- Derived values → `basis="Implied" | "Estimated" | "Approximate" | "Inferred" | "Derived"`, and the method in a note or caveat.
- Attribution inferred from fund flows → `status("inferred")` or `basis="Inferred"`. Never present it as confirmed.
- Fewer than two observations → no trend line (`single_obs` / holder note).

## 13. Provenance and caveats
- Every section ends with `provenance(source files, snapshot, block, period, basis)`.
- Data from another source or time (Blockscout holders and market data, GitHub downloads) is dated next to the figure it qualifies.
- Contradictions are flagged where they occur and listed again in Sources → "Data flags raised while building this page". Never resolve
  them silently. This covers differences between older captions or README findings and newer CSVs.
- Presentation-level checks (daily-row sums, reconciliations, shares) are computed in the build file, labelled as such, and never
  replace a stored value.
- Behavioural patterns are leads, not verdicts: say "not proof of misuse / wash trading" where relevant.

## 14. Responsive presentation
- Breakpoints: 860px (columns stack), 760px (mobile type and layout), 640px (`Col(minor=True)` columns move into the row's detail).
- Entity tables use one entity column: `Col("name", "Holder", under="address")` shows the name with the shortened address and copy button
  beneath it. Names wrap only between words. Numbers never wrap.
- Mark secondary numeric columns `minor=True` so that tables shown by default fit 390px with no sideways scroll. Wide technical records
  inside `records()` may scroll.
- Nav wraps to at most two rows on a phone and marks the section in view.
- Readability is checked in the browser (§16), not only the absence of page overflow.

## 15. Composing a new protocol dashboard
1. Read the project README and every `dashboard/*.csv` header. Use only these files and `data.json` facts already in the README.
2. Copy the closest build file. Sparse data: `tesera`. Attribution: `aether` or `vex`. Lending or flows: `priors`. Data-rich: `orbio`.
   Keep `L()`, `S = snapshot`, a `SNAP_PROV`, and colour-slot constants.
3. Write `overview()`, then one function per supported standard section, returning `section(id, title, body, lede=, prov=)`. Pass `None`
   for unsupported sections in `build()`.
4. Compute only presentation-level checks (sums, shares, reconciliations) at module level. Name them, and flag any mismatch.
5. Reuse `holders_module` / `contracts_module` when their CSVs exist.
6. Fold secondary groups, keep findings and flags visible, end with Sources (files table, folded method, data flags).
7. Add the project to `NEEDLES` (and `OMIT` if needed) in `common/test_render.py`, with its key figures, flags and caveats.
8. Run the tests, the browser checks and screenshots (§16), and look at the mobile first screen and each section.

## 16. Acceptance checklist
- [ ] `python -m common.test_render` passes: standalone (no external requests), standard order, nav = sections present, omitted sections
      as declared, financial first, overview figure above findings, folds present, key needles present, source data and scripts unchanged.
- [ ] `node w06_screens/interact.js <abs html>…` passes for light and dark mobile: no console errors or page overflow, primary figure in
      the first mobile screen, nav ≤ 2 rows, entity names wrap only between words, minor-column toggles. On desktop: folds open, copy
      success and refusal, numeric sort with paired detail rows and missing values last, show all, detail rows, nav marking, tooltips.
- [ ] `node w06_screens/shoot.js <abs html> <outdir> <prefix> all`: look at the desktop and mobile top, financial and every section.
- [ ] Every figure has a source and time. Estimated, implied and inferred values are marked. Zero and missing are distinct.
- [ ] Every contradiction is flagged and listed in Sources. Caveats sit next to the figures they qualify.
- [ ] No placeholder sections, no bespoke CSS, no new component without a §17 entry.

## 17. Shared extensions made during cross-protocol validation (W06)
| Extension | Why it was needed |
|---|---|
| `header()` rebuilt as the executive overview (`primary`, `supporting`, `question`, `about`) | The Orbio mobile header put a long description before any financial figure |
| `sub(fold=True)` | Default pages were too long. Whole secondary groups needed collapsing, not just table rows |
| `Col(under=)` entity column | Holder, contract, wallet and fee-recipient names wrapped into fragments in a narrow name column on mobile |
| `dashboard()` + `STANDARD` + CSS section counter | Tesera and Aether omit sections. Order, nav and numbering had to follow what is present |
| `bullets()` | The same list helper was copied into every build file |
| Holder rank and contract upgrade columns `minor` on mobile; mobile cells wrap at word boundaries (`break-word`) | Without this, Priors, Vex and Orbio tables scrolled 2–17px sideways or broke words |
