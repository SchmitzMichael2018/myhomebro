"""Loopback-only quote-cart rehearsal. Uses wholly fictional catalog data."""

import argparse
import html
import json
import sqlite3
import uuid
from contextlib import closing
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlsplit


CATALOG = {
    "restaurant": ("Restaurant website package", "Includes website setup and customer menu editing.", 90000, 0, "package"),
    "website": ("Standalone website setup", "Set up a basic website without the restaurant package.", 65000, 0, "standalone"),
    "menu": ("Standalone menu editor setup", "Already included in the restaurant package.", 25000, 0, "standalone"),
    "entry": ("Initial menu entry by MyHomeBro", "Optional initial entry of the supplied menu.", 12000, 0, "extra"),
    "care": ("Monthly website care", "Optional ongoing updates; provider fees are separate.", 0, 4900, "extra"),
    "ordering": ("Custom ordering or POS", "Scope and pricing require a separate quote.", None, None, "custom"),
}


def make_quote(ids):
    if not ids or len(ids) != len(set(ids)) or any(item not in CATALOG for item in ids):
        raise ValueError("Choose valid services once each.")
    selected = set(ids)
    if "restaurant" in selected and selected & {"website", "menu"}:
        raise ValueError("The restaurant package already includes website and menu editor setup.")
    if "entry" in selected and not selected & {"restaurant", "menu"}:
        raise ValueError("Initial menu entry requires the restaurant package or menu editor setup.")
    if "care" in selected and not selected & {"restaurant", "website"}:
        raise ValueError("Website care requires a website selection.")
    items = [
        dict(zip(("name", "scope", "one_time", "monthly", "kind"), CATALOG[item]), id=item)
        for item in ids
    ]
    return {
        "items": items,
        "one_time": sum(item["one_time"] or 0 for item in items),
        "monthly": sum(item["monthly"] or 0 for item in items),
        "custom_quote": any(item["kind"] == "custom" for item in items),
    }


class Inquiries:
    def __init__(self, path):
        self.path = path
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS inquiry (id TEXT PRIMARY KEY, snapshot TEXT NOT NULL)")

    def save(self, inquiry_id, selected):
        quote = json.dumps(make_quote(selected))
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("INSERT OR IGNORE INTO inquiry VALUES (?, ?)", (inquiry_id, quote))

    def get(self, inquiry_id):
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute("SELECT snapshot FROM inquiry WHERE id = ?", (inquiry_id,)).fetchone()
        return json.loads(row[0]) if row else None


def money(cents):
    return "Custom quote" if cents is None else f"${cents / 100:,.2f}"


def cart(selected=(), error="", inquiry_id=None):
    cards = []
    for item, (name, scope, one_time, monthly, _) in CATALOG.items():
        checked = " checked" if item in selected else ""
        price = money(monthly) + " / month" if monthly else money(one_time)
        cards.append(f'<label><input type="checkbox" name="item" value="{item}"{checked}> '
                     f'<strong>{name}</strong> · {price}<small>{scope}</small></label>')
    return f'''
      <h1>Website quote cart</h1>
      <p>Fictional restaurant rehearsal. All prices are sample estimates. Provider fees are separate.</p>
      <p role="alert">{html.escape(error)}</p>
      <form method="post">
        <input type="hidden" name="inquiry" value="{inquiry_id or uuid.uuid4()}">
        <fieldset><legend>Choose a package or individual services</legend>{''.join(cards)}</fieldset>
        <button type="submit">Request my quote</button>
      </form>'''


def review(inquiry_id, quote, staff=False):
    details = "".join(f'<li><strong>{item["name"]}</strong><br>{item["scope"]}'
                      f'<br>{money(item["monthly"]) + " / month" if item["monthly"] else money(item["one_time"])}</li>'
                      for item in quote["items"])
    custom = "<p>Custom items require a separate quote and are excluded from these totals.</p>" if quote["custom_quote"] else ""
    link = "" if staff else f'<p><a href="/review?id={inquiry_id}">Open simulated staff review</a></p>'
    return f'''
      <h1>{"Simulated staff review" if staff else "Fictional quote request saved"}</h1>
      <p>Inquiry {inquiry_id}</p><ul>{details}</ul>
      <p>Estimated one-time subtotal <strong>{money(quote["one_time"])}</strong></p>
      <p>Estimated recurring services <strong>{money(quote["monthly"])}/month</strong></p>
      <p>Provider fees are separate.</p>{custom}{link}<p><a href="/">Start a new fictional request</a></p>'''


def make_server(store, port):
    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            self.request.settimeout(5)
            super().setup()

        def send_page(self, status, content):
            page = f'''<!doctype html><html lang="en"><meta charset="utf-8">
            <meta name="viewport" content="width=device-width,initial-scale=1"><title>Offline quote cart</title>
            <style>
              body{{font:1rem system-ui;margin:1rem;background:#f4f7f6;color:#173728}}
              main{{max-width:44rem;margin:auto}} fieldset{{border:0;padding:0;min-width:0}}
              label{{display:block;margin:.6rem 0;padding:.75rem;background:white;border-radius:.4rem}}
              small{{display:block;margin-top:.25rem}} button{{font:inherit;padding:.7rem;background:#164b36;color:white}}
            </style><main>{content}</main></html>'''.encode()
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(page)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(page)

        def do_GET(self):
            url = urlsplit(self.path)
            if url.path == "/":
                return self.send_page(200, cart())
            if url.path in {"/receipt", "/review"}:
                inquiry_id = parse_qs(url.query).get("id", [""])[0]
                quote = store.get(inquiry_id)
                if quote:
                    return self.send_page(200, review(inquiry_id, quote, url.path == "/review"))
            self.send_page(404, "<h1>Fictional inquiry not found</h1>")

        def do_POST(self):
            if self.path != "/":
                return self.send_page(404, "<h1>Page not found</h1>")
            selected = []
            inquiry_id = None
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 4096:
                    raise ValueError("Invalid request size.")
                fields = parse_qs(self.rfile.read(length).decode(), max_num_fields=20)
                selected = fields.get("item", [])
                inquiry_id = str(uuid.UUID(fields.get("inquiry", [""])[0]))
                store.save(inquiry_id, selected)
            except (ValueError, UnicodeError):
                try:
                    make_quote(selected)
                except ValueError as error:
                    return self.send_page(400, cart(selected, str(error), inquiry_id))
                return self.send_page(400, cart(selected, "Invalid inquiry. Please try again.", inquiry_id))
            self.send_response(303)
            self.send_header("Location", f"/receipt?id={inquiry_id}")
            self.end_headers()

    return HTTPServer(("127.0.0.1", port), Handler)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", required=True, help="Path to a disposable pilot SQLite file")
    parser.add_argument("--port", type=int, default=8766)
    args = parser.parse_args()
    with make_server(Inquiries(args.db), args.port) as server:
        print(f"Offline pilot: http://127.0.0.1:{server.server_port}", flush=True)
        server.serve_forever()
