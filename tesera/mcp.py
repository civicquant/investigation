"""Call a Tesera gateway tool. CLI: python -m tesera.mcp <tool> '<json args>'. Bearer key optional (TESERA_KEY in .env)."""
import json
import os
import sys
import urllib.request

import common.chain  # noqa: F401  loads .env

URL = "https://mcp.teseralab.com/elysium"
H = {"Content-Type": "application/json", "User-Agent": "research-script", "Accept": "application/json, text/event-stream",
     **({"Authorization": "Bearer " + os.environ["TESERA_KEY"]} if os.environ.get("TESERA_KEY") else {})}


def post(body, sid=None):
    h = dict(H, **({"Mcp-Session-Id": sid} if sid else {}))
    r = urllib.request.urlopen(urllib.request.Request(URL, json.dumps(body).encode(), h), timeout=90)
    t = r.read().decode()
    if "data:" in t:
        t = [l[5:] for l in t.splitlines() if l.startswith("data:")][-1]
    return r.headers.get("Mcp-Session-Id"), (json.loads(t) if t.strip() else None)


def tool(name, args):
    """The tool's JSON answer (dict); an {"error": ...} answer is returned as is."""
    sid, _ = post({"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {
        "protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "research-script", "version": "0"}}})
    post({"jsonrpc": "2.0", "method": "notifications/initialized"}, sid)
    _, r = post({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args}}, sid)
    return json.loads(r["result"]["content"][0]["text"])


def gateway(path):
    """Plain GET on the gateway, e.g. /elysium/private/pools."""
    req = urllib.request.Request("https://mcp.teseralab.com" + path, headers={"User-Agent": "research-script"})
    return json.loads(urllib.request.urlopen(req, timeout=60).read())


if __name__ == "__main__":
    print(json.dumps(tool(sys.argv[1], json.loads(sys.argv[2])), indent=1)[:12000])
