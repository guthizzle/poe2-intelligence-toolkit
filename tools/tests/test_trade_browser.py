#!/usr/bin/env python3
"""The real counter extension, service page and page reader in a real Chromium, against a pretend trade site on this computer.

  python tools/tests/test_trade_browser.py        (needs node with playwright and its Chromium, and openssl)

The browser can't reach the internet here: every other address is mapped to a closed port. The pretend page has the parts of the
real one that tools/trade_page.js reads, as they were on 2026-12-23; if the site changes them, only a real visit shows it.
"""
from __future__ import annotations

import json
import shutil
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

TESTS = Path(__file__).resolve().parent
sys.path[:0] = [str(TESTS.parent), str(TESTS)]
import trade_service  # noqa: E402
from trade_store import Store  # noqa: E402

LIMITS = {"search": "600:21600:3600", "fetch": "1000:10800:3600", "history": "15:10800:3600"}
SEARCH_PAGE = """<!doctype html><p>Showing 1,234+ results</p><div class="resultset"></div><script>
const box = document.querySelector(".resultset");
let ids = [], shown = 0, newest = false, busy = false;
const more = async () => {
  if (busy || shown >= ids.length) return;
  busy = true;
  const part = ids.slice(shown, shown + 10);
  await fetch("/api/trade2/fetch/" + part.join(","));
  for (const n of part) box.insertAdjacentHTML("beforeend", `<div class="row" data-id="${String(n).padStart(64, "0")}" style="height:300px">
    <div class="item-popup item-popup--magic"><div class="item-popup__header"><span class="item-popup__header-line">Pope's Ancestral Tiara of Ruin</span></div>
    <div class="item-popup__content"><div data-field="ilvl">Item Level: 81</div><div data-field="es">Energy Shield: 1,300</div><div data-field="quality">Quality: +20%</div>
      <div class="item-mod item-mod--explicit"><span class="lc l">P1</span><span class="lc s">+${n} to maximum Life<br>second line</span></div>
      <div class="item-mod item-mod--fractured"><span class="lc l">S2</span><span class="lc l">S3</span><span class="lc s">10% increased Rarity</span></div>
      ${n % 2 ? "<div><span>Corrupted</span><span>They remember</span></div><div>Sanctified</div>" : ""}</div></div><div class="sockets"><i class="socket"></i></div>
    <div data-field="price">1,00${n} \u00d7 <span class="currency-text"><img alt="divine"></span></div>
    <div data-field="indexed" class="s sorted ${newest ? "sorted-desc" : ""}"><small>listed 2 hours ago</small></div><b>SELLER-NAME</b></div>`);
  box.querySelectorAll("[data-field=indexed]").forEach((e) => { e.onclick = () => { newest = true; run(); }; });
  shown += part.length;
  busy = false;
};
const run = async () => {
  await fetch("/api/trade2/search/poe2/X?secret=what-the-owner-wants", { method: "POST", body: "{}" });
  ids = [...Array(40).keys()].map((n) => (newest ? n : 99 - n));
  shown = 0;
  box.innerHTML = "";
  await more();
};
addEventListener("scroll", () => { if (scrollY > 0) more(); });
(async () => { for (const x of ["static", "stats", "items", "filters"]) await fetch("/api/trade2/data/" + x); await run(); })();
</script>"""
SALES_PAGE = """<!doctype html><div id="trade"></div><script>(async () => {
await fetch("/api/trade2/history/X");
const root = document.querySelector("#trade"), Time = { __name: "RelativeTimestamp" }, rows = [];
for (const n of [1, 2]) {
  const el = document.createElement("div");
  el.className = "filter";
  el.innerHTML = `<button class="toggle-btn">x</button> Sold: Hat For: ${n}x Divine Orb<br>${n} hours ago`;
  el.querySelector("button").onclick = () => {
    const open = document.querySelector(".item-popup");
    if (open) return open.remove();
    root.insertAdjacentHTML("afterend", `<div class="item-popup item-popup--rare"><span class="item-popup__header-line">Doom</span><span class="item-popup__header-line">Hat</span>
      <div class="item-mod item-mod--explicit"><span class="lc">+${n} to Strength</span></div></div>`);
  };
  root.append(el);
  rows.push({ type: "div", key: String(n).repeat(64), el, props: { class: "filter" }, children: [{ type: Time, props: { timestamp: `2026-12-23T0${3 - n}:00:00+00:00` } }] });
}
root._vnode = { type: "div", children: [{ type: { __name: "HistoryPanel" }, component: { subTree: { type: "div", children: rows } } }] };
})()</script>"""


class Site(BaseHTTPRequestHandler):
    seen: list
    mode: dict

    def do_POST(self):
        self.do_GET()

    def do_GET(self):
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        trade = self.path.startswith(("/api/trade", "/trade"))
        if trade:
            self.seen.append(self.path)
        code, kind, extra, body = 200, "application/json", {}, "{}"
        part = self.path.split("/")
        if trade and self.mode.get("refuse"):
            code = 403
        elif self.path.startswith("/api/trade2/") and part[3] in LIMITS:
            state = ":".join([str(len(self.seen)), LIMITS[part[3]].split(":")[1], "0"])
            extra = {"X-Rate-Limit-Policy": part[3], "X-Rate-Limit-Rules": "Ip", "X-Rate-Limit-Ip": LIMITS[part[3]], "X-Rate-Limit-Ip-State": state}
        elif self.path.startswith("/trade2/search/"):
            kind, body = "text/html", SEARCH_PAGE
        elif self.path == "/trade2/history":
            kind, body = "text/html", SALES_PAGE
        self.send_response(code)
        for k, v in {"Content-Type": kind + "; charset=utf-8", "Content-Length": str(len(body.encode())), **extra}.items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body.encode())

    def log_message(self, *a):
        pass


class Browser(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, True)
        db = self.dir / "trade.sqlite"
        self.store = Store(db)
        self.store.create()
        self.store.visits("test", time.time() + 3600)
        self.store.allow("checks", None, "test")
        (self.dir / "trade-key.txt").write_text("secret")
        ext = self.dir / "ext"
        shutil.copytree(TESTS.parent / "trade_extension", ext)
        self.db, self.seen, self.mode = db, [], {}
        cert, private = self.dir / "c.pem", self.dir / "k.pem"
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", private, "-out", cert, "-days", "2",
                        "-subj", "/CN=www.pathofexile.com"], check=True, capture_output=True)
        site = ThreadingHTTPServer(("127.0.0.1", 0), type("S", (Site,), {"seen": self.seen, "mode": self.mode}))
        tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.load_cert_chain(cert, private)
        site.socket = tls.wrap_socket(site.socket, server_side=True)
        threading.Thread(target=site.serve_forever, daemon=True).start()
        self.addCleanup(site.server_close)
        self.addCleanup(site.shutdown)
        self.web, self.port = None, 0
        self.serve()
        (ext / "key.js").write_text(f'const SERVICE = "http://127.0.0.1:{self.port}/api/", KEY = "secret";')
        manifest = ext / "manifest.json"
        manifest.write_text(manifest.read_text().replace(str(trade_service.PORT), str(self.port)))
        self.addCleanup(self.unserve)
        self.chrome = subprocess.Popen(["node", str(TESTS / "trade_browser.js"), str(ext), str(self.dir / "profile"), str(site.server_address[1])],
                                       stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.addCleanup(self.chrome.stdout.close)
        self.addCleanup(self.close)
        self.assertEqual(self.chrome.stdout.readline().strip(), "ready")

    def serve(self):
        self.web = trade_service.server(self.db, self.port)
        self.port = self.web.RequestHandlerClass.port = self.web.server_address[1]
        threading.Thread(target=self.web.serve_forever, daemon=True).start()

    def unserve(self):
        if self.web:
            self.web.shutdown()
            self.web.server_close()
            self.web = None

    def close(self):
        if self.chrome.poll() is None:
            self.chrome.stdin.close()
            self.chrome.wait(30)

    def tell(self, line) -> str:
        self.chrome.stdin.write(line + "\n")
        self.chrome.stdin.flush()
        return self.chrome.stdout.readline().strip()

    def visit(self, **search) -> dict:
        """A whole visit, as a session makes it: book and open, read the page, save."""
        ask = {"by": "t", "what": "w", "allowance": "checks", "search": search}
        return json.loads(self.tell(f"visit {self.port} {json.dumps(ask)}"))

    def wait(self, what, seconds=50):
        end = time.time() + seconds
        while time.time() < end:
            if what():
                return
            time.sleep(0.3)
        self.fail(f"not in {seconds} s: {json.dumps(self.store.status())[:1500]} {self.seen}")

    def test_a_search_is_read_saved_and_counted(self):
        done = self.visit(id="a", take=20, query={"query": {"type": "Ancestral Tiara"}, "sort": {"indexed": "desc"}})
        self.assertEqual((done["stopped"], done["sent"], len(self.seen)), ("", 9, 10))  # the page itself is the tenth
        s = self.store.status()
        self.assertEqual((s["used"], s["outside"], s["booked"]), (9, 0, 0))
        self.assertEqual({x["policy"] for x in s["site"]}, {"search/ip", "fetch/ip"})
        lines = self.store.results(done["visit"])["searches"][0]["dump"].splitlines()
        self.assertEqual((lines[0].split(" read")[0], len(lines)), ("# a: 1234 listed, 20", 21))
        cells = lines[2].split("\t")
        self.assertEqual((cells[3], cells[4], cells[6:]), (f"{1:064}", "1001 divine", ["Ancestral Tiara", "81", "es=1300 sockets=1 quality=20 corrupted=1 sanctified=1",
                         "F:10% increased Rarity {S2+S3} | +1 to maximum Life / second line {P1}"]))
        kept = b"".join(p.read_bytes() for p in self.dir.glob("trade.sqlite*"))
        for secret in (b"what-the-owner-wants", b"SELLER-NAME"):
            self.assertNotIn(secret, kept)

    def test_the_owners_sales(self):
        done = self.visit(history=True)
        self.assertEqual((done["stopped"], done["sent"]), ("", 1))
        sales = self.store.results(done["visit"])["searches"][0]["reply"]["result"]
        self.assertEqual([(x["item_id"], x["time"], x["price"]) for x in sales],
                         [(str(n) * 64, f"2026-12-23T0{3 - n}:00:00+00:00", {"amount": n, "currency": "divine"}) for n in (1, 2)])
        self.assertEqual(sales[1]["item"], {"name": "Doom", "baseType": "Hat", "rarity": "rare", "explicitMods": ["+2 to Strength"]})

    def test_searches_by_hand_are_counted_also_after_the_service_was_away(self):
        self.unserve()
        self.assertEqual(self.tell("open https://www.pathofexile.com/trade2/search/by-hand"), "opened")
        self.wait(lambda: len(self.seen) == 7)
        self.serve()
        self.tell("open https://www.pathofexile.com/trade2/history")
        self.wait(lambda: self.store.status()["outside"] == 7)  # 6 of the search page, 1 of the sales
        self.assertEqual(self.store.status()["used"], 0)

    def test_a_refused_page_is_not_read(self):
        self.mode["refuse"] = True
        done = self.visit(id="a", take=10, query={})
        self.assertEqual((done["sent"], done["stopped"], len(self.seen)), (0, "", 1))


if __name__ == "__main__":
    unittest.main()
