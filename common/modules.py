"""Shared analytical modules for datasets every project has in the same shape (written by holders.py from Blockscout):
holders.csv + holders_history.csv -> holders_module(); contracts.csv -> contracts_module().
Each returns HTML for the body of a section. Other sections are composed per project from the generic components."""
from common.render import H, Col, caveat, cols, hbars, line, metric, metrics, provenance, sort_key, sub, table

FLAG = {"true": ("alert", "Flagged"), "false": ("neutral", "Not flagged")}


def _history(history, token):
    return sorted((r for r in history if r["token"] == token), key=lambda r: sort_key(r["time"], "datetime"))


def holders_module(holders, history, src="holders.csv, holders_history.csv (Blockscout)", tokens=None, limit=5):
    """Per token: holder count, concentration of supply, holder-count history (drawn only from two observations),
    and the ranked holder list (top `limit`, rest behind Show all, full address + copy)."""
    tokens = tokens or list(dict.fromkeys(r["token"] for r in history))
    panels = []
    for tk in tokens:
        hist = _history(history, tk)
        last = hist[-1] if hist else {}
        when = last.get("time")
        top = [r for r in holders if r["token"] == tk]
        conc = hbars([{"label": "Top 10 addresses", "value": last.get("top10_pct")},
                      {"label": "Top 10 wallets", "value": last.get("top10_wallets_pct"), "sub": "excluding contracts and burn addresses"},
                      {"label": "Contracts in the top 50", "value": last.get("contracts_in_top50_pct")},
                      {"label": "Burned", "value": last.get("burned_pct")}],
                     "pct", domain=100, title="Share of supply")
        if len(hist) >= 2:
            trend = line([r["time"] for r in hist], [("Holders", [r["holders"] for r in hist])], "count", xkind="datetime",
                         xhead="Read at (UTC)", title="Holder count at each refresh", height=160)
        else:
            trend = (f'<p class="d-cap">Holder history: {len(hist)} observation{"" if len(hist) == 1 else "s"} so far, '
                     "so no trend is drawn. A chart appears after the next refresh.</p>")
        top = [{**r, "name_v": r.get("label") or f"Unlabelled {r.get('type') or 'address'}"} for r in top]
        cols_ = [Col("rank", "#", "count", minor=True), Col("name_v", "Holder", under="address"),
                 Col("pct_supply", "% of supply", "pct", bar=True),
                 Col("balance", "Balance", "token", minor=True)]
        if any(str(r.get("scam_flag")).lower() == "true" for r in top):
            cols_.append(Col("scam_flag", "Blockscout flag", "status", states=FLAG))
        ranked = table(top, cols_, limit=limit) if top else '<p class="d-cap">No ranked holder list in the source data.</p>'
        summary = (metrics(metric("Holders", last.get("holders"), "count", size="l", compact=False),
                           metric("Top 10 addresses", last.get("top10_pct"), "pct", size="l", note="of supply")) + conc + trend)
        ranked = f'<h4 class="d-h4">Largest holders</h4>' + ranked
        body = (cols(summary, ranked) if len(tokens) == 1 else summary + ranked) +             provenance(src, when, basis=f"{len(top)} largest holders listed" if top else None)
        panels.append(sub(f"{tk}", body))
    note = (caveat("“Top 10 wallets” leaves out contracts (pools, lockers, vaults, bridges) and burn addresses, so it shows how much "
                   "plain addresses control. Names are Blockscout contract names or this project's own address names; "
                   "an unnamed address is unlabelled, not unknown to the team."))
    return H((cols(*panels) if len(panels) > 1 else "".join(panels)) + note)


def contracts_module(rows, src="contracts.csv (verified code on Blockscout)", as_of=None, note=""):
    """Recorded contract attributes: verification, proxy pattern, upgrade function, owner, admin-named functions.
    A readable summary table; full addresses, implementation, owner, deployer and the function list in each row's details."""
    n = len(rows)
    t = lambda k: sum(str(r.get(k)).lower() == "true" for r in rows)
    proxies = sum(bool(r.get("proxy")) for r in rows)
    owners = sum(bool(r.get("owner")) for r in rows)
    view = []
    for r in rows:
        fns = [f.strip() for f in (r.get("admin_functions") or "").split(",") if f.strip()]
        unverified = str(r.get("verified")).lower() != "true"
        view.append({**r,
                     "proxy_v": r.get("proxy") or "None reported",
                     "owner_v": r.get("owner") or "",
                     "fn_n": "" if unverified else str(len(fns)),
                     "fn_list": "Not readable: source not verified" if unverified else (", ".join(fns) or "None found")})
    summary = metrics(
        metric("Contracts recorded", n, "count", size="m"),
        metric("Verified source", t("verified"), "count", size="m", note=f"of {n}"),
        metric("Proxy pattern reported", proxies, "count", size="m", note=f"of {n}"),
        metric("Upgrade function present", t("has_upgrade_fn"), "count", size="m", note=f"of {n}"),
        metric("owner() returned an address", owners, "count", size="m", note=f"of {n}; others may use roles"))
    tbl = table(view, [Col("name", "Contract", under="address"),
                       Col("verified", "Verified", "status", states={"true": ("available", "Verified"), "false": ("unavailable", "Not verified")}),
                       Col("proxy_v", "Proxy", minor=True), Col("has_upgrade_fn", "Upgrade fn", "bool", minor=True),
                       Col("fn_n", "Admin-named functions", "count", minor=True),
                       Col("owner_v", "Owner", "addr", minor=True)],
                detail=[Col("address", "Address", "addr"), Col("implementation", "Implementation", "addr"), Col("owner_v", "Owner (owner())", "addr"),
                        Col("deployer", "Deployer", "addr"), Col("fn_list", "Admin-named functions"),
                        Col("scam_flag", "Blockscout flag", "status", states=FLAG)])
    body = (summary + tbl +
            caveat("These are recorded attributes of the code, not a safety assessment. Verification, a proxy pattern, or the presence "
                   "or absence of an upgrade function does not establish that a contract is safe or unsafe. Admin-named functions are "
                   "write functions whose names suggest special powers (set, mint, pause, upgrade, withdraw and similar); a name doesn't "
                   "prove who can call it: some are limited to an owner or role, a timelock, or always revert. An empty owner means "
                   "owner() returned nothing, which is common for role-based contracts (grantRole / revokeRole).") + note +
            provenance(src, as_of, basis=None if as_of else "read time not recorded in the file"))
    return H(body)
