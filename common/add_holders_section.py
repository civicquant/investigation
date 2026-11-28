"""One-off: add common/holders_section.html to <project>/dashboard/index.html (before the Method details). Idempotent.
Usage: python -m common.add_holders_section <project>"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
snip = (ROOT / "common" / "holders_section.html").read_text(encoding="utf-8")
section, style, script = (snip.split(f"<!--{k}-->")[1].split("<!--")[0].strip("\n") for k in ("SECTION", "STYLE", "SCRIPT"))
page = ROOT / sys.argv[1] / "dashboard" / "index.html"
html = page.read_text(encoding="utf-8")
if 'id="holders"' in html:
    sys.exit("already added")
m = re.search(r'\n  <details class="[a-z]+-details" id="method">', html)
html = html[:m.start()] + "\n\n" + section + html[m.start():]
i = html.index("</style>") + len("</style>")
html = html[:i] + "\n" + style + html[i:]
page.write_text(html.rstrip("\n") + "\n" + script + "\n", encoding="utf-8")
print("added to", page)
