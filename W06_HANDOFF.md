# W06 handoff: cross-protocol validation, migration of the remaining dashboards, final standard

## Summary
All five protocols are now built by the shared renderer, in one structure and one visual system. Tesera, Aether, Priors and Vex were
migrated and Orbio was updated. Shared refinements: a compact executive overview with the financial figure first, group-level folding,
one entity column for name and address, and a `dashboard()` composer that enforces section order, drops unsupported sections with their
nav entries and numbers sections by presence. No project has its own CSS. No framework, schema, API or new dataset was added.
The standard is `common/DASHBOARD_STANDARD.md`.

## Build commands
```
python -m orbio.build_dashboard    # orbio/dashboard/dashboard.html   489 KB
python -m tesera.build_dashboard   # tesera/dashboard/dashboard.html   64 KB
python -m aether.build_dashboard   # aether/dashboard/dashboard.html   71 KB
python -m priors.build_dashboard   # priors/dashboard/dashboard.html  207 KB
python -m vex.build_dashboard      # vex/dashboard/dashboard.html     117 KB
```

## Shared component changes (all in `common/`)
| Change | Reason |
|---|---|
| `header()` = executive overview: `primary`, `supporting`, `findings`, `question`, one-line snapshot, collapsed About (description + all snapshots) | The mobile header put a long description before the money. The primary figure is now in the first mobile screen on all five (tested) |
| `sub(fold=True, caption=)` | Fold whole secondary groups. Orbio desktop height 13.3K → 11.6K px with no content removed |
| `Col(under=)` entity cell; holder/contract tables use it; holder rank and contract upgrade columns `minor` on mobile; mobile cells wrap at word boundaries | Names had wrapped into fragments. No table shown by default scrolls sideways at 390px now |
| `dashboard()` + `STANDARD` + CSS section counter (`section()` lost `num=`) | Sections can be omitted cleanly (Tesera: holders; Aether: token, holders, contracts) |
| `bullets()` | Replaces copies of a `ul()` helper |
| `holders_module` default top 5 + Show all; two-column layout for a single token | Shorter default page; one token no longer sits in half the width |
Showcase updated to the new `header()` / `section()` signatures; it still builds.

## Cross-protocol structure
| | 01 Fin | 02 Act | 03 Token | 04 Holders | 05 Treasury | 06 Research | 07 Contracts | 08 Sources |
|---|---|---|---|---|---|---|---|---|
| Orbio | ✓ | ✓ | ✓ | module | ✓ | Wallet behaviour | module | ✓ |
| Tesera | ✓ | ✓ | prices only | — | Buyback | Fee paths | Wallets + checks | ✓ |
| Aether | ✓ | ✓ | — | — | ✓ | Top pools | — | ✓ |
| Priors | ✓ | ✓ | ✓ | module | ✓ | Loan duration | module | ✓ |
| Vex | ✓ | ✓ | ✓ | module | ✓ | Downloads | module | ✓ |

## Content coverage vs original Artifacts (`<project>/dashboard/index.html`) and READMEs
- **Tesera.** Every lede figure, the snapshot line (block, time, HYPE, KNTQ), all 4 tiles, and the streams, weekly, wallets and checks
  tables with all their columns, plus the method notes. Changes: the wallet table is split into Tesera's own Elysium addresses (Contracts)
  and the two Base fee recipients (Fee paths), so the per-row chain column is shown as grouping instead. No charts: nothing varies.
- **Aether.** All 4 tiles, the full compare table (fee rows in 01, activity rows in 02), the treasury table (records with in-place totals),
  the daily receipts chart, the top-pools table and all method notes. The original's paragraph on how the app computes its headline
  (feesHype.total × price from /v1/stats) is condensed to one method bullet.
- **Priors.** Every tile, the loans/fees per day chart (now fees by allocation plus loans per day), fee allocation, sweeps and PRIORS
  bought, the flows table, hold times, agents/owners histograms, top 25 owners, all backer fields, sizes and terms, pool accounting,
  holders, contracts and method.
- **Vex.** Every tile (FDV, lifetime fees, fee payers Aug vs latest, outside depositors), the streams and attribution, the Lighter
  finding, last burn, the fee-payer chart, Inference flows and depositors, market and burns, downloads, holders, contracts and method.
- **Orbio.** Content as in W05. Re-laid out with the overview, folds and entity columns.

## Data flags newly raised (on the page and in each Sources section; none resolved)
- Aether: the original caption said other tokens were "unswapped, left out", but the CSVs now value them and record sale proceeds.
  The README (10 Nov: $496K, 136,056 vs 91 positions, ≈4.5 HYPE) differs from the CSVs (11 Nov). App-wide "LP fees after cut" =
  fees × price with no 5% deduction. Treasury HYPE in 12.1855 vs out/held 12.1931. MONTRA/KNTQ and HBOOK/KNTQ fees don't fit fee tier ×
  volume and share one volume figure. The headline "single pool out-earns Aether's lifetime in a day" holds against treasury receipts
  (17.13 HYPE) but not against fees earned by Aether positions (310.3 HYPE); the page now says so.
- Priors: the fee split changed on 6 Oct (60/25/15 → 50/25/25; the README gives only the later split). The 30-day snapshot (7,585 loans,
  $86.44) ≠ the last 30 daily rows (7,523, $85.86). The reserve (written cut $114.97 − swept $85.49) is not reconciled with $209.12 held.
  Daily loans stepped down on 20 Oct and 1 Nov while the number of agents held steady (shown as an observation, not explained).
- Vex: Blockscout's "market cap" = price × 1B supply, i.e. an FDV at the 28 Nov price; no circulating figure exists. README holder and
  download counts differ from the CSVs (different reads).
- Tesera (carried from W03): contradictory buyback-wallet checks; KNTQ bought recorded 0 though not observable; oxley swap fee 0 though not
  visible on chain; gateway health failure = RPC quota.

## Tests
- `python -m common.test_render` → `ok … + components + W04 corrections + W06 shared + showcase + 5 dashboards + sources unchanged`.
  New: overview order, zero vs missing and escaping in the header; fold markup; entity cell; `dashboard()` omission and its rejection of
  bad order or unknown ids; section counter. For all five: standalone, standard order, nav = sections present, the expected omissions,
  financial first, folds, per-project needles (key figures, flags, caveats). Plus `git status` confirming no change to any project file
  except `build_dashboard.py` / `dashboard.html`.
- `node w06_screens/interact.js <5 abs paths>` → **89 checks passed** (`w06_screens/interact_results.txt`). Real clicks: mobile light and
  dark (no errors or overflow, primary figure in the first screen, nav ≤ 2 rows, entity names wrap only between words, minor-column
  toggle); desktop (fold opens, copy success with full address on the clipboard, copy refusal shows the address, numeric sort with paired
  detail rows and missing values last, show all, detail row, nav marking, tooltips). Tables scrolling sideways by default on mobile: none.

## Screenshots (`w06_screens/`, 100 PNGs)
`<project>_{desktop,mobile}_{full,top,financial,…}.png` for every section present, plus `<project>_mobile_firstscreen.png` (the first
844px a phone shows). Folded groups are shown folded, as a reader first sees them. Re-shoot: `node w06_screens/shoot.js <abs html> <outdir> <prefix> all`.

## Source data and collection scripts
Unchanged. `git status` shows no modification to any CSV, `data.json`, refresh/collection script, `holders.py`, `probe.py`, `trace.py`
or `common/chain.py`. The test suite enforces this. Nothing was fetched.

## Known limitations and deviations
- Section numbers follow the sections present, so the same category can have a different number on different dashboards (e.g. Tesera's
  Treasury is 04). This was chosen over gaps in the numbering.
- Values are shown with stored precision, so `$0` and `$0.0` both appear on Tesera.
- `compare(log=True)` is no longer used: the log bars made Aether's 599 positions look half of 189,454. Linear bars plus the share column are used instead.
- Vex depositor wallets are stored shortened in the CSV, so they have no copy button.
- Browser checks sort only the first visible sortable table on each page. Playwright runs from the global install, as in W05.
- Screenshots (29 MB) and the generated HTML are not gitignored. Nothing is committed.
