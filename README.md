# On-chain investigations

One folder per project; shared code in `common/chain.py`. Run everything from this folder. `.env` here holds the RPC URLs (e.g. `ELYSIUM_RPC_URL`, Alchemy).

- `common/chain.py`: `Project(name, rpc_env, addresses)` gives `w3`, `A`, `call`/`view`, `selectors`, `transfers` (cached `alchemy_getAssetTransfers`), `mints`, `fetch_json`, `summarise`; plus `sel`, `pad`, `u`, `write_csv`
- `python probe.py <project>`: functions each contract exposes (bytecode selectors) + no-arg view values
- `python trace.py <project> [address|name]`: all transfers in/out (default: first address in `A`)
- `<project>/project.py`: `P = Project(...)` + project constants. Project scripts run as `python -m <project>.<script>`; outputs (`cache/`, `data.json`, `dashboard/`) stay in the project folder

- Local dashboards (no Claude runtime, no network): `common/render.py` builds a standalone HTML page in Python from the existing CSVs; shared look in `common/dashboard.css`, optional presentation JS in `common/dashboard.js` (both inlined). `python -m common.render <project>` writes `<project>/dashboard/local.html` (raw-CSV smoke render, gitignored); open it in a browser. Components (metrics, charts, tables, status, evidence, provenance) are documented at the top of `render.py`. `python -m common.showcase` writes `common/showcase.html`, the component showcase built from all five projects' CSVs. Shared holder/contract modules: `common/modules.py`. Protocol dashboards: `python -m <project>.build_dashboard` (orbio, tesera, aether, priors, vex) writes `<project>/dashboard/dashboard.html`; rules for new ones in `common/DASHBOARD_STANDARD.md`. Test: `python -m common.test_render`

New project: copy `vex/project.py`, fill addresses, run `probe.py` then `trace.py`.

Projects: [aether](aether/README.md), [orbio](orbio/README.md), [priors](priors/README.md), [tesera](tesera/README.md), [vex](vex/README.md)
