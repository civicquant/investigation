# W04–W05 handoff: visual refinement and Orbio reference dashboard

## Deliverables
| What | Where |
|---|---|
| Orbio reference dashboard (standalone, 480 KB, no network) | `orbio/dashboard/dashboard.html` |
| Orbio composition / build | `orbio/build_dashboard.py` → `python -m orbio.build_dashboard` |
| Shared renderer (refined) | `common/render.py` |
| Shared holder + contract modules (new) | `common/modules.py` |
| Shared CSS / JS (refined) | `common/dashboard.css`, `common/dashboard.js` |
| Tests | `common/test_render.py` (Python), `w05_screens/interact.js` (browser) |
| Screenshots | `w05_screens/` (see below) |
| Showcase, rebuilt on the new system | `common/showcase.html` |

Source CSVs, `data.json` and every research/collection script are unchanged (checked by the test suite with `git status`).

## Screenshots (`w05_screens/`)
- Full page: `desktop_full.png` (1280), `mobile_full.png` (390 @2x), plus `_dark` variants of both.
- Sections, desktop and mobile: `*_top` (identity + key findings), `*_financial`, `*_activity`, `*_token`, `*_holders`, `*_treasury`, `*_research`, `*_contracts`, `*_sources`.
- `showcase_desktop_full.png`: W03 showcase on the refined system.
- Re-shoot: `node w05_screens/shoot.js <abs path to html> <outdir> full|sections` (uses the globally installed Playwright + Chrome).

## Shared visual system (W04)
- **Hierarchy:** canvas → section (24px heading on a 2px rule, lede) → group panel (`sub()`: white/dark surface, 1px hairline, 10px radius) → components (no box) → records (`records()`, collapsed, quieter). No card per metric or chart, no shadows or gradients.
- **Type scale:** title 34, primary metric 46, section 24, secondary metric 26, group heading 17.5, chart title 15, body 14.5, table 13.5, metadata 12–12.5. Tabular figures page-wide.
- **Metric compositions:** `kpis(primary, *secondary)` = financial overview (hero figure, divider, ruled secondary grid). `metrics()` rows now use `auto-fit` (no empty columns) and a hairline over each figure.
- **Charts:** default 220px; primary 280; compact 160–200; mobile caps at 200. Date axes label the first day, each month start and the last day at the mark's true position. `series` takes an optional colour slot so one measure keeps one colour across the page (Orbio: activation blue, order book orange, Uniswap green, staking/ORBIO amber, agents pink, supply purple).
- **Tables:** shaded header, bold entity column, hairline rows, bordered container, pill "Details ▾" and "Show all N rows". `Col(minor=True)` hides a column under 640px and moves it into that row's expandable detail, so most tables fit a phone without sideways scrolling. Technical record tables inside `records()` may still scroll.
- **Header:** identity + research question + per-source snapshot list, with a numbered **Key findings** panel. On mobile the findings move above the description.
- **Nav:** sticky, wraps to two rows on a phone (all 8 sections visible), and marks the section in view.
- **Provenance:** one line per section where every figure shares a source and period. Only figures from a different source or time (holders, ORBIO market data, contracts) carry their own line.
- **Findings / flags:** findings sit on an accent-tinted band, data flags on a warning tint, both next to the figures they qualify.

## Targeted corrections (all tested)
| Issue | Fix |
|---|---|
| UTC label on offset timestamps | `_dt()` converts aware values to UTC. Naive values get no "UTC" label. Sort keys compare in UTC. |
| Time-series spacing | `line()` places points by time. `columns()` adds "Category axis: bars are evenly spaced, the dates are not" when date gaps are uneven. |
| Missing composition parts | `share_bar()` labels the total "Known subtotal (n of m parts not available)" and shares "% of known". |
| Proportional distortion | Share segments use exact % widths with inset separators (no `flex-grow`, padding or gaps). Stacked columns have no inter-segment gap. Zero draws no comparison bar. Sub-0.5% parts are called out. |
| Clipboard | Tries the Clipboard API, then `execCommand`. If both fail, the button says so and the full address is shown and selected. Tested with real clicks: success puts the full address on the clipboard; refusal shows and selects it. |
| Trusted HTML vs text | New `H()` marker. `note`, `caption`, `lede`, `summary`, `sub`, `findings` are escaped unless wrapped in `H`. `body` / `*_html` parameters are compositions. |
| Sorting / detail rows | Unchanged logic, now browser-tested: numeric asc/desc, missing last in both directions, detail rows stay paired. |

## Orbio dashboard: structure
00 Identity + 5 key findings · 01 Financial (primary) · 02 Activity · 03 Token and market · 04 Holders (shared module) · 05 Treasury and value distribution · 06 Wallet behaviour (additional research) · 07 Contracts (shared module) · 08 Sources and methodology.

## Content coverage check
No W01 calculation inventory file exists in the repo, so coverage was checked against (a) the original Artifact (`orbio/dashboard/index.html`), (b) the README findings and (c) every CSV field. Result: **all 48 snapshot fields are used. All 9 original daily charts and all 9 original tables or tile groups are present.**

| Original section | Now |
|---|---|
| Header lede (activated, fees, traded/activated) + snapshot line | 00 Key findings 1–3; snapshot list; lede of 01/02 |
| Tiles: activated 30d, fees 30d, avg book price + best ask, unsold on book / supply, bought→activated %, traded per activated | 02 Inference demand; 01 Protocol fees; 03 CREDIT price; 02 Trading relative to activation |
| What the protocol earns: bps, activation fees, book fees swept / unswept, fees-per-day chart, inference-funding qualification | 01 (kpis, composition bar, fee parameters, 280px daily chart, caveats) |
| Inference demand: activated/day, activators/day | 02 Inference demand |
| Order book: buyers, buys, USDG, CREDIT; USDG/day; price line | 02 Trading |
| Supply: minted vs activated %, mint sources, autolisted, listed by wallets, cumulative chart; ORBIO staked, proceeds, payout, bridge locks | 03 CREDIT supply + price/listings + ORBIO; 05 USDG paid out, bridges |
| Uniswap: volume, swaps, traders; DEX/day; ratio/day | 02 Trading; 02 Trading relative to activation |
| Agent launchpad | 02 Agent launchpad |
| Wash signals: self-trade, round trip, never-activate; concentration, conversion, overlap, bots, top-30, counterparties tables | 06 (kpis, reading, signal counts, all six tables: bots/top-30/counterparties visible with Show all; overlap and concentration in records; conversion as chart + compare) |
| Who holds the token (counts, concentration, history chart, top 20) | 04 shared module (top 10 + Show all 50, per token) |
| Contract controls | 07 shared module (summary counts + table + full details) |
| Method and limits | 08 Definitions + Method and limits; Book→DEX and self-trade limits beside the signals in 06 |

README findings: all 8 bullets (usage, fees, supply, book, Book→DEX, trading vs use, self-trade, agents) are on the page.

Daily columns not charted: `listed_wallets`, bridge lock/release, `orbio_staked_in/out`, `trade_credit`. The original did not chart them either; their totals or cumulative forms are shown. `data.json → credit_by_kind` (raw transfer classes) was not in the original and is not shown; this is stated in 08.

## Data flags and qualifications on the page (not resolved)
1. All-time fees $6,807.91 include unswept $1.33; daily series sums to $6,806.60.
2. 30-day fees: snapshot $2,773.07 vs last 30 daily rows $2,745.84. 30-day activated: 54,282.77 vs 53,720.30. Window definition not recorded.
3. 15 Nov 2026: one book buy (24.23 USDG) with no CREDIT recorded, so that day has no price.
4. Concentration totals differ from the snapshot in the second decimal (rounding).
5. Activation fees are 2.9% of CREDIT activated, against a 500 bps current setting. Exemptions and the fee history are not recorded, so fees are not recomputed from volume.
6. 631 agent wallets activated vs 520 activating wallets: the two use different counting rules (sender or beneficiary vs sender only).
7. Holder and ORBIO market data were read on 28 Nov, four days after the protocol snapshot. They are labelled separately.
8. Exchange USDG paid out ($239.1K) is not reconciled with USDG paid in ($251.9K); no balance is derived.

## Implementation decisions
- `sub()` became the group panel instead of adding a new primitive, so the showcase and Orbio share one hierarchy.
- Holder and contract presentation lives in `common/modules.py`: same CSV schema in orbio, priors and vex (written by `holders.py`). Other sections are composed from generic components in the project build file, with no shared domain model.
- Presentation-level derivations (labelled where shown): daily-sum checks, first fee date, activation fee as % of activated, signal counts among the top 30, contract attribute counts.
- "Revenue" = protocol fees kept, distinguished in a caveat from gross user payments, treasury balance and Uniswap LP fees.
- Behavioural signals are framed as leads, never as wrongdoing. An extra caveat says automation is not misuse.
- The original page's "Wallets activating per day" chart was kept. A 3-line wallets chart (activating vs book vs DEX) was tried and dropped, because DEX traders flattened the activating line.

## Tests
- `python -m common.test_render` → `ok … + components + W04 corrections + showcase + orbio`. New coverage: UTC conversion and sorting; time-proportional line spacing and the category-axis label; exact share widths and known subtotal; no gap in stacked columns; zero comparison bar; escaping vs `H`; minor columns; holder module (single observation draws no line, two draw one) and contract module (unverified wording); Orbio build (standalone, section order, no component tags, one headline per primary section, flags present, source data unchanged).
- Browser (`w05_screens/interact.js`, Playwright + Chrome, real clicks): 19/19 pass. Covers no mobile table overflow, 2-row nav, minor-column toggles, copy success and refusal, sorting asc/desc with missing values last, paired detail rows, show all, detail toggle, current-section marking and tooltips. No console errors and no page-level horizontal overflow at 1280 and 390, light and dark.
- `python -m common.render <project>` smoke render passes for all five projects.

## Known limitations and deviations
- No W01 inventory file was found; coverage was checked against the original page, the README and the CSV fields instead.
- The Artifact pane browser could only show a scaled static snapshot, so validation used headless Chrome through Playwright.
- The page is about 13,300px tall on desktop, because the original's investigative depth is kept. Detailed tables default to 8–10 rows.
- Tooltips are pointer/tap only; keyboard users get the "Chart data" tables.
- The book-price line is dominated by a few thin days (peak 13.19 on 6 Oct). It is shown on a linear axis with a note, not clipped.
- The holder history chart appears automatically once `holders_history.csv` has two observations per token.
- `color-mix()` and `:has()` need a current browser (Chrome/Edge/Safari/Firefox from 2023 on). Older browsers get an opaque nav background and address cells that may wrap.
- Generated `dashboard.html` is not gitignored, so it can be reviewed in diffs, like `showcase.html`.
- Not done (out of scope): the other four protocols, hosting, refresh.
