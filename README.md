# On-chain investigations

One folder per project; shared code in `common/chain.py`. Run everything from this folder. `.env` here holds the RPC URLs (e.g. `ELYSIUM_RPC_URL`, Alchemy).

- `common/chain.py`: `Project(name, rpc_env, addresses)` gives `w3`, `A`, `call`/`view`, `selectors`, `transfers` (cached `alchemy_getAssetTransfers`), `mints`, `fetch_json`, `summarise`; plus `sel`, `pad`, `u`, `write_csv`
- `python probe.py <project>`: functions each contract exposes (bytecode selectors) + no-arg view values
- `python trace.py <project> [address|name]`: all transfers in/out (default: first address in `A`)
- `<project>/project.py`: `P = Project(...)` + project constants. Project scripts run as `python -m <project>.<script>`; outputs (`cache/`, `data.json`, `dashboard/`) stay in the project folder

New project: copy `vex/project.py`, fill addresses, run `probe.py` then `trace.py`.

Projects: [aether](aether/README.md), [orbio](orbio/README.md), [priors](priors/README.md), [tesera](tesera/README.md), [vex](vex/README.md)
