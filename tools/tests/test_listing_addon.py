#!/usr/bin/env python3
"""The real add-on in a real Firefox with the real tools/browsed.py behind it, against a pretend trade site on this computer.

  python tools/tests/test_listing_addon.py        (needs firefox, geckodriver and openssl; FIREFOX names another firefox)

Firefox can't reach the internet here: the site's name leads to this computer, and no other name leads anywhere. The pretend replies
have the shape of the real ones as far as known on 2026-12-26; if the site changes them, only a look at the real page shows it.
"""
from __future__ import annotations

import base64
import json
import os
import shutil
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

TESTS = Path(__file__).resolve().parent
sys.path[:0] = [str(TESTS.parent), str(TESTS)]
import browsed  # noqa: E402
import prices  # noqa: E402
import listings  # noqa: E402
from test_browsed import seen  # noqa: E402

HEADER = '<div id="statusBar"><div class="loggedInStatus"><span class="profile-link"><a href="/account/view-profile/{0}">{0}</a></span></div></div>'
PAGE = """<!doctype html>HEADER<div class="resultset"></div><script>
window.load = async (ids) => {
  const text = await (await fetch("/api/trade2/fetch/" + ids + "?query=what-the-owner-wants")).text();
  for (const r of JSON.parse(text).result.filter(Boolean)) document.querySelector(".resultset").insertAdjacentHTML("beforeend",
    `<div class="row"><a href="/account/view-profile/${r.listing.account.name.replace("#", "-")}">seller</a></div>`);
  document.title = "bytes " + text.length;
};
if (location.pathname.includes("/history")) fetch("/api/trade2/history/" + encodeURIComponent("LEAGUE")); else load("1,2,3");
</script>""".replace("LEAGUE", prices.LEAGUE)


def history() -> bytes:
    return json.dumps({"result": [{"time": f"2026-12-26T15:1{n}:43+00:00", "item_id": seen(n)["id"], "price": {"amount": 6, "currency": "chaos"},
                                   "buyer": "BUYER-NAME", "account": {"name": "BUYER-NAME#9"},
                                   "item": {**seen(n)["item"], "league": None, "note": "BUYER-NAME"}} for n in (1, 2)]}).encode()


def reply(ids: str, price: int) -> bytes:
    out = []
    for n in ids.split(","):
        x = seen(int(n), price=(price, "divine"))
        out.append({"id": x["id"], "item": {**x["item"], "icon": "x" * 50000}, "listing": {
            "indexed": x["indexed"], "price": x["price"], "whisper": "@SELLER-NAME hi", "account": {"name": "Me#1234" if n == "3" else "SELLER-NAME#9"}}})
    return json.dumps({"result": [*out, None]}).encode()


class Addon(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.dir, self.asked, self.price, self.header = Path(tmp.name), [], 5, HEADER.format("Me-1234")
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2", "-subj", "/CN=www.pathofexile.com", "-addext",
                        "subjectAltName=DNS:www.pathofexile.com", "-keyout", self.dir / "key.pem", "-out", self.dir / "cert.pem"], check=True, capture_output=True)
        test = self

        class Site(BaseHTTPRequestHandler):
            def do_GET(self):
                test.asked.append(self.path)
                api = self.path.startswith("/api/trade2/")
                body = history() if "/api/trade2/history/" in self.path else reply(self.path.split("/")[4].split("?")[0], test.price) if api else PAGE.replace("HEADER", test.header).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json" if api else "text/html")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        site = ThreadingHTTPServer(("127.0.0.1", 0), Site)
        tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.load_cert_chain(self.dir / "cert.pem", self.dir / "key.pem")
        site.socket = tls.wrap_socket(site.socket, server_side=True)
        threading.Thread(target=site.serve_forever, daemon=True).start()
        self.addCleanup(site.shutdown)
        self.env = {**os.environ, "HOME": str(self.dir), "POE2_DATA_DIR": str(self.dir / "data"), "MOZ_HEADLESS": "1"}
        for name in ("XDG_CONFIG_HOME", "XDG_CACHE_HOME", "HTTPS_PROXY", "https_proxy"):
            self.env.pop(name, None)
        self.setup_host()
        driver = subprocess.Popen(["geckodriver", "--port", "0"], stdout=subprocess.PIPE, text=True, env=self.env)
        self.addCleanup(driver.wait)
        self.addCleanup(driver.terminate)
        self.driver = next(line for line in driver.stdout if "Listening" in line).split()[-1]
        threading.Thread(target=driver.stdout.read, daemon=True).start()
        prefs = {"network.dns.localDomains": "www.pathofexile.com", "network.socket.forcePort": f"443={site.server_port}", "network.proxy.type": 0}
        options = {"prefs": prefs, "args": ["-headless"]} | ({"binary": os.environ["FIREFOX"]} if os.environ.get("FIREFOX") else {})
        self.session = "/session/" + self.call("/session", {"capabilities": {"alwaysMatch": {"acceptInsecureCerts": True, "moz:firefoxOptions": options}}})["sessionId"]
        self.addCleanup(self.call, self.session, None, "DELETE")
        packed = base64.b64encode(next((self.dir / "data" / "browsed").glob("listing-saver-*.zip")).read_bytes()).decode()
        self.call(self.session + "/moz/addon/install", {"addon": packed, "temporary": True})

    def setup_host(self):
        subprocess.run([sys.executable, TESTS.parent / "browsed.py", "setup"], check=True, capture_output=True, env=self.env)

    def call(self, path: str, body: dict | None, method: str = "POST"):
        ask = urllib.request.Request(f"http://{self.driver}{path}", json.dumps(body).encode() if body is not None else None, {"Content-Type": "application/json"}, method=method)
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(ask, timeout=60) as r:
            return json.load(r)["value"]

    def run_js(self, script: str):
        return self.call(self.session + "/execute/sync", {"script": script, "args": []})

    def load(self, ids: str):
        """As scrolling does: the page itself asks for more."""
        self.run_js(f"document.body.append(Object.assign(document.createElement('script'), {{ textContent: \"load('{ids}')\" }}))")

    def rows(self) -> list[dict]:
        return [r for p in (self.dir / "data" / "prices").glob(f"*/{browsed.FILE}") for r in listings.rows_of(p, listings.COLUMNS)]

    def until(self, there, seconds: float = 20):
        end = time.time() + seconds
        while not there() and time.time() < end:
            time.sleep(0.2)
        self.assertTrue(there(), (self.rows(), self.asked))

    def test_an_account_shown_without_its_number(self):
        self.header = HEADER.format("Me")
        self.call(self.session + "/url", {"url": "https://www.pathofexile.com/trade2/search/poe2/X"})
        self.until(lambda: len(self.rows()) == 2)
        time.sleep(1)
        self.assertEqual([r["id"][-1] for r in self.rows()], ["1", "2"])

    def test_looking_is_saving(self):
        if (late := time.time() % 60) > 40:     # "one minute, one look": both looks have to fall in one minute
            time.sleep(60.5 - late)
        self.call(self.session + "/url", {"url": "https://www.pathofexile.com/trade2/search/poe2/X"})
        self.until(lambda: len(self.rows()) == 2)
        self.assertEqual([(r["id"][-1], r["state"], r["price"], r["base"]) for r in self.rows()],
                         [(n, "listed", "5 divine", "Ancestral Tiara") for n in "12"])  # 3 is the reader's own
        self.assertEqual(self.run_js("return document.title"), f"bytes {len(reply('1,2,3', 5))}")  # the page got its reply unchanged
        self.price = 4
        self.load("1,2,4")
        self.until(lambda: len(self.rows()) == 3)
        time.sleep(1)
        self.assertEqual(sorted((r["id"][-1], r["state"]) for r in self.rows()), [("1", "listed"), ("2", "listed"), ("4", "listed")])  # one minute, one look
        self.assertEqual([p for p in self.asked if "favicon" not in p],
                         ["/trade2/search/poe2/X", *(f"/api/trade2/fetch/{ids}?query=what-the-owner-wants" for ids in ("1,2,3", "1,2,4"))])
        kept = b"".join(p.read_bytes() for p in (self.dir / "data").rglob("*") if p.is_file())
        for never in (b"SELLER-NAME", b"Me#1234", b"what-the-owner-wants"):
            self.assertNotIn(never, kept)

    def test_own_sales_are_saved_once_without_the_buyers(self):
        page, sales = "https://www.pathofexile.com/trade2/history", lambda: browsed.Sales(self.dir / "data" / "prices").rows()
        for _ in range(2):
            self.call(self.session + "/url", {"url": page})
            self.until(lambda: len(sales()) == 2)
            time.sleep(1)
        self.assertEqual([(x["time"], x["league"], x["price"]["amount"], x["item"]["name"]) for x in sales()],
                         [(f"2026-12-26T15:1{n}:43+00:00", prices.LEAGUE, 6, "Doom Crown") for n in (1, 2)])
        self.assertEqual(self.rows(), [])
        self.assertNotIn(b"BUYER-NAME", b"".join(p.read_bytes() for p in (self.dir / "data").rglob("*") if p.is_file()))

    def test_signed_out_and_without_the_toolkit_nothing_is_lost(self):
        self.header = ""
        manifest = next((self.dir / ".mozilla" / "native-messaging-hosts").glob("*.json"))
        away = manifest.rename(self.dir / "away.json")
        self.call(self.session + "/url", {"url": "https://www.pathofexile.com/trade2/search/poe2/X"})
        time.sleep(13)  # the add-on waits ten seconds for an account name
        self.assertEqual(self.rows(), [])
        shutil.move(away, manifest)
        self.load("5")
        self.until(lambda: len(self.rows()) == 4)


if __name__ == "__main__":
    unittest.main()
