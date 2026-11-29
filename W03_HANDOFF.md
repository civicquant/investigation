# W03 handoff: shared dashboard design system and components

## Summary
Extended the W02 renderer (`common/render.py`) into a small component library: formatting, metrics, five chart types, typed tables, status, evidence, provenance and layout. Added one showcase page (`common/showcase.html`) built from the five projects' existing CSVs, in the standard 00–08 order with financial first. Still Python at build time, one standalone HTML file, no network, no framework, no Claude runtime. Source CSVs and research scripts are unchanged (git diff is empty outside `common/`, README, .gitignore).

## Files
| File | Status | Purpose |
|---|---|---|
| `common/render.py` | extended | Generic components (Level A + B). W02 API kept: `load_csv`, `table`, `section`, `details`, `page`, `smoke` |
| `common/dashboard.css` | rewritten | Shared look; series palette = validated reference palette; light + dark |
| `common/dashboard.js` | rewritten | Sort, show more/fewer, detail rows, copy address, chart tooltips (84 lines) |
| `common/showcase.py` | new | Level C composition: the project-specific selection and presentation-level sums |
| `common/showcase.html` | generated | The showcase (about 240 KB, self-contained) |
| `common/test_render.py` | extended | W02 smoke test + component tests + showcase build |
| `README.md` | 1 line | How to build the showcase |
| `w03_screens/` | new (untracked) | Desktop (1280px) and mobile (390px) screenshots |

## Architectural decisions
- **Charts are plain HTML/CSS bars, plus one SVG polyline for lines. No library.** Every chart we need is bars, stacked bars, a 100% bar or lines on one axis. HTML bars keep their text at full size on mobile (a scaled SVG would shrink it to about 7px). They need no JS to display, and stay simple enough to read. Lines use an SVG with `preserveAspectRatio=none` and non-scaling 2px strokes; dots and axes are HTML, so nothing distorts.
- **Exact values come three ways:** a hover/tap tooltip per x-position (JS), a `Chart data` table under each chart (native `<details>`, works without JS), and a `title="Exact: …"` on rounded values.
- **No JS needed to read anything.** All rows, detail rows and data tables are in the HTML. CSS hides extra rows and detail rows only under `html.js`, so without JS everything shows.
- **Sorting uses typed values.** Each cell carries `data-v` (number, ISO timestamp or lowercase text), never the display text. Missing cells are `data-na` and sort last in both directions. Sort controls are real `<button>`s with `aria-sort`. A detail row moves with its parent row.
- **Totals:** `total=` puts a row in `<tfoot>`, which sorting never moves. `total_if=` styles subtotal rows where they sit, and then switches sorting off, because sorting would separate a subtotal from its parts (Aether treasury).
- **Missing ≠ zero:** `fmt()` returns `None` for missing (shown as —, "Not available in the source data"). `"0"` stays a value. A non-numeric string in a numeric column (e.g. "not published") is shown as recorded.
- **Precision:** summaries use compact form (3 significant figures, K/M/B from 10K; counts in full below 1M). Tables and tooltips keep the stored decimals.
- **No common data model.** Modules take plain lists and dicts. Project meaning (which fields, what counts as a total) stays in `showcase.py`.

## Component catalogue (as implemented)
| ID | Function(s) | Notes |
|---|---|---|
| C01 | `header()`, `nav()` | name, networks, description, summary, per-project snapshot list; sticky section nav |
| C02 | `metric()` | sizes `xl` (one headline per section) / `l` / `m` / `s`; `basis="Estimated"` tag; kinds `usd price token count pct ratio bps date datetime text bool addr` |
| C03 | `metrics()` | responsive grid, no cards; `cls="d-ms-head"` = headline group with the xl metric leading |
| C04 | `section()`, `sub()` | numbered heading, lede, body, provenance; `sub` = one analytical question; `tag` = component label (showcase only) |
| C05 | `cols(ratio=)` | two columns, stacks under 760px |
| C06 | `columns()`, `hbars()`, `share_bar()` | vertical / stacked / distribution; horizontal ranked; proportional with `domain=100`; composition (100% bar); show-more on hbars |
| C07 | `line()` | 1–n series on one axis; gaps for missing; under 2 observations → `single_obs()` snapshot state |
| C08 | `compare()` | two scopes per metric, b as % of a, per-row bars; `log=True` supported, not used (see deviations) |
| C09 | `table()` + `Col` | typed formatting, alignment, sorting, `limit`, `detail`, `total`, `total_if`, `bar` (inline proportional), status columns, long IDs, overflow scroll |
| C10 | `status()` | confirmed ● / inferred ◐ / available ✓ / unavailable ○ / alert ▲ / neutral ·, always icon + label |
| C11 | `finding()`, `caveat()`, `flag()`, `evidence()`, `details()` | finding = interpretation; flag = data contradiction; evidence = expandable |
| C12 | `provenance()`, `addr()`, `fmt()`, `value()` | source · snapshot · block · period · basis; short 0x address + title + copy button |

## Showcase content (real values only)
- **01 Financial:** Orbio protocol fees (xl headline + components + stacked daily fees); Aether app-wide vs Aether-only comparison, treasury HYPE composition with the non-HYPE estimate kept apart, daily treasury stack (5 days); Vex ranked streams with recipient, team-vs-treasury attribution.
- **02 Activity:** Orbio activity metrics, daily activations, 3-series wallets line, book price with gaps, top-10 concentration, buy→activate distribution; Priors principal and term distributions, ranked hold times (show more).
- **03 Market:** VEX market metrics; multi-token table with per-row timestamps; CREDIT market data shown as unavailable.
- **04 Holders:** concentration for 4 tokens (same component); one-observation holder history; CREDIT top holders (limit 10, inline bars, copy).
- **05 Treasury:** Tesera buyback with measured zeros vs "Not countable" / "Not published"; Aether flows with in-place totals; Priors reserve flows.
- **06 Research:** Vex Inference team vs outside deposits, with evidence disclosure.
- **07 Transparency:** Tesera confirmed/inferred wallets with evidence rows; refresh checks (failures first); Orbio contract controls; Orbio top-30 wallet table.
- **08 Sources:** snapshot table, definitions, data flags.

## Data flags raised (shown on the page, not resolved)
1. Orbio: all-time `protocol_fees` (6,807.91) includes unswept book fees (1.33); the daily series sums to 6,806.60. Snapshot `protocol_fees_30d` (2,773.07) ≠ sum of the last 30 daily rows (2,745.84). The window definition is not recorded.
2. Orbio: activation fees are CREDIT counted as $1 and added to USDG book fees. This is the existing research definition, kept and stated.
3. Priors: `min_score_hold_hours` = "168h x56105" looks like a formatting artefact.
4. Tesera: check "buyback wallet published" = True but "buyback wallet" = False ("Not published yet").
5. Tesera: `kntq_bought` = 0 although purchases can't be observed with no wallet published. Shown as "Not countable", with the stored 0 noted.
6. Tesera: "Swaps through oxley" fees = 0, but the activity note says "not visible on chain". Its fee cell holds raw JSON.
7. Tesera: "gateway health" failed because the data provider's quota ran out. Labelled as a collection failure, not a protocol alert.

## Tests
`python -m common.test_render` → `ok … + components + showcase`. Covers: W02 smoke (standalone, no runtime, no external URLs, all headers present, escaping); formatting (zero vs missing, small decimals, usd/price/pct/ratio/bps, negatives, dates, compact rounding edge 999,999 → $1M, exact-value title); sort values (numeric, datetime, missing); table totals (tfoot, in-place totals unsortable and kept in place), limits, detail rows; single observation; multi-series and gaps; stacked zero/missing; hbars zero/missing; share bar; comparison; provenance; full showcase build is standalone. Smoke render also re-run for all five projects.

Two real bugs were caught by the tests and fixed: isolated points in a gappy line crashed, and a chart note was dropped when the chart had no title.

**Browser checks:**
- Built-in browser at 1280 and 375/441px: no page-level horizontal overflow (tables scroll inside their box).
- Sorting checked: numeric descending/ascending, missing last both ways, datetime in time order, detail rows stay paired.
- Show all 50 / Show fewer, detail toggle (`aria-expanded`), tooltips, and keyboard focus on sort buttons all work.
- 112 copy buttons rendered. The clipboard write itself was not tested (it needs a user gesture).

## Screenshots
`w03_screens/desktop_01_financial.png … desktop_07-08_transparency_sources.png`, `desktop_full.png`, `mobile_01_top.png`, `mobile_full.png`.

## Known limitations
- No table filtering, series switching or time-range selection: no dataset here needed them.
- Tooltips are mouse/tap only; keyboard users get the `Chart data` table.
- A long time series on mobile gets thin bars (71 days in about 330px). Readable as a shape; exact values are in the tooltip and table.
- On mobile, wide tables scroll sideways (CSS only, no column hiding). The comparison table stacks per row.
- Visual identity is provisional: system sans, the reference palette, no brand work.
- `showcase.html` is a generated file; it is not gitignored yet, so it can be reviewed in diffs.

## Deviations
- **Log scale is supported in `compare()` but not used.** Showing both values plus the share (e.g. swap volume 0.000456%) says more than log bars. The existing Aether dashboard put mixed units on one shared log axis; that was dropped.
- **Several research findings sit in 06 instead of their standard section.** Vex Inference funding is in 06 to show what the section is for. Orbio wash signals appear only as the wallet table's Signals column, not a separate module.
- **The showcase mixes projects within one section** (e.g. holder concentration for 4 tokens). This shows component reuse; a real dashboard has one protocol.
