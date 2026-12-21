"""Package the eight public fixtures and the desk UI as one offline HTML file."""
import hashlib
import json

from brief import packet
from review import ROOT, load

# Never bundle an operator's replacement CSVs into the public demo.
FIXTURES = {
    "invoices.csv": "698f4f41320782665ce5b5165de41cb63fc01217b8cdc60ab4fc2d54dd7b8f8c",
    "orders.csv": "d84f30b2d1a1378eba18f850123b1b8b4cef47e1a85f96e542b2a0f8dc842663",
    "receipts.csv": "e65388414443553141ccba3b8984048acee571912832438953c469ad410711f9",
}

BANNER = """<section class="demo">
<p><strong>Try the desk.</strong> Review invoice 8842 or check why 8843 is on hold.
Changes last until you reload.</p>
<a href="https://github.com/alishbasaqlain/waybill-review">View source</a>
<button id="reset">Reset demo</button></section>"""

POLICY = """<meta http-equiv="Content-Security-Policy"
content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">"""


def build():
    for name, expected in FIXTURES.items():
        data = (ROOT / name).read_text(encoding="utf-8").encode()
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError(f"Restore the published sample {name} before building")
    rows = [dict(row, draft=packet(row)["draft"]) for row in load().values()]
    payload = json.dumps(rows, indent=2).replace("<", r"\u003c")
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    css = (ROOT / "desk.css").read_text(encoding="utf-8")
    js = (ROOT / "desk.js").read_text(encoding="utf-8")
    html = html.replace('<link rel="stylesheet" href="/desk.css">', f"{POLICY}\n<style>{css}</style>")
    html = html.replace("<main>", "<main>\n" + BANNER)
    html = html.replace("Decisions stay in this ledger.", "Decisions stay in this tab.")
    return html.replace('<script src="/desk.js"></script>',
                        f'<script id="sample-data" type="application/json">{payload}</script>\n'
                        f'<script>{js}</script>')


if __name__ == "__main__":
    (ROOT / "docs" / "index.html").write_text(build(), encoding="utf-8")
