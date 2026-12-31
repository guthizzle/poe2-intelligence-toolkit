#!/usr/bin/env python3
"""The one door to the official trade site: every search made for the toolkit is booked, allowed and counted here.

It sends nothing itself. A Claude session opens the site's own trade page in the owner's browser, after booking the visit here.

  python tools/trade_service.py init --db <file outside the checkout>
        once per computer: an empty ledger, a key, and a ready copy of the browser extension beside it
  python tools/trade_service.py serve [--watch]
        run the service on http://127.0.0.1:8377 (--watch starts it again if it dies)
  python tools/trade_service.py status [--json]
        what was used in the last 6 hours, what is booked and free, every stop, and every request
  python tools/trade_service.py result <visit> [--out <folder>]
        what a visit found; --out writes one file per search for `python tools/listings.py add`
  python tools/trade_service.py stop "<why>"
  python tools/trade_service.py resume --said "<the owner's words>"
  python tools/trade_service.py visits --said "<the owner's words>" --until 2027-01-01T08:00Z
        allow counted visits to the site's own trade page, made by a Claude session in the owner's browser    (or: disable)
  python tools/trade_service.py allow <id> [--cap 60] [--locked] --said "..."    (or: lock / unlock <id> --said "...")
  python tools/trade_service.py limit <requests in 6 hours> --total <with the owner's own> --said "..." [--pace <in 5 minutes>] [--until <UTC>]
        the owner's own limit in place of 200, 360 and 12; with --until for that long only
  python tools/trade_service.py backup | restore <backup file> | carry-over <old request log.tsv>

A session uses the service through the owner's browser: open http://127.0.0.1:8377/ and call `await trade.open({...})`,
`await trade.read()`, `await trade.result(visit)` or `await trade.status()` there. How it works, what stops it and what it
can't prevent: governance/trade-access.md. Visits are off until the owner turns them on. Stdlib only.
"""
from __future__ import annotations

import argparse
import csv
import json
import secrets
import shutil
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import prices
from trade_store import ROOT, Refused, Store, configured

PORT = 8377
EXTENSION = Path(__file__).resolve().parent / "trade_extension"
DAY = 86400

PAGE = """<!doctype html><meta charset="utf-8"><title>Trade searches</title>
<style>body{font:15px/1.5 system-ui;max-width:60rem;margin:2rem auto;padding:0 1rem;color-scheme:light dark}
table{border-collapse:collapse}td,th{padding:.2rem .8rem .2rem 0;text-align:left;vertical-align:top}b.stop{color:#c33}</style>
<h1>Trade searches</h1><p id="sum">Loading</p><div id="more"></div>
<script>
const call = async (name, body = {}) => {
  const r = await fetch("/api/" + name, { method: "POST", headers: { "X-Key": __KEY__, "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const x = await r.json();
  if (!r.ok) throw new Error(x.refused || r.status);
  return x;
};
window.trade = { status: () => call("status"), result: (visit) => call("results", { visit }),
  resume: (said) => call("resume", { said }), // only with the owner's own words
  // Books a visit and opens the trade page in this tab. There, run tools/trade_page.js: it comes back here with what it read.
  open: async (v) => {
    const x = await call("visit", v);
    localStorage.visit = x.visit;
    setTimeout(() => { location.href = x.url; }, 300);
    return { visit: x.visit, take: x.take, most: x.most };
  },
  // Ends the visit with what trade_page.js brought, or with nothing if the page failed.
  read: async () => {
    const found = location.hash.length > 1 ? JSON.parse(decodeURIComponent(location.hash.slice(1))) : null;
    history.replaceState(null, "", "/");
    await new Promise((r) => setTimeout(r, 5000)); // lets the extension report the last requests
    return call("visited", { visit: localStorage.visit, found });
  } };
const table = (title, rows) => {
  if (!rows.length) return;
  const box = document.getElementById("more"), t = document.createElement("table"), keys = Object.keys(rows[0]);
  box.append(Object.assign(document.createElement("h2"), { textContent: title }), t);
  for (const cells of [keys, ...rows.map((r) => keys.map((k) => r[k] ?? ""))]) {
    const tr = t.insertRow();
    for (const c of cells) tr.insertCell().textContent = c;
  }
};
trade.status().then((s) => {
  const sum = document.getElementById("sum");
  sum.textContent = `${s.used} of ${s.limit} requests used in the last 6 hours, ${s.booked} booked, ${s.free} free. ${s.outside} more seen that were made by hand. Visits to the trade page are ${s.visits_until ? "on until " + s.visits_until : "off"}.`;
  for (const x of s.stops) sum.after(Object.assign(document.createElement("b"), { className: "stop", textContent: `Stopped ${x.at}: ${x.why}` }));
  table("The site's own counts", s.site); table("Visits", s.jobs); table("Allowances", s.allowances); table("Requests", s.requests);
}).catch((e) => { document.getElementById("sum").textContent = String(e); });
</script>"""


def home(db: Path) -> Path:
    return db.parent


def key(db: Path) -> str:
    path = home(db) / "trade-key.txt"
    if not path.exists():
        raise Refused(f"{path} is missing: run init again")
    return path.read_text(encoding="utf-8").strip()


class Handler(BaseHTTPRequestHandler):
    store: Store
    secret: str
    port: int

    def _reply(self, code: int, body: str, kind: str = "application/json") -> None:
        data = body.encode()
        self.send_response(code)
        for name, value in (("Content-Type", f"{kind}; charset=utf-8"), ("Content-Length", str(len(data))), ("Cache-Control", "no-store"),
                            ("X-Frame-Options", "DENY"), ("X-Content-Type-Options", "nosniff")):
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(data)

    def _local(self) -> bool:
        """Only an address of this computer: another site can't reach the service under a name of its own."""
        return self.headers.get("Host") in (f"127.0.0.1:{self.port}", f"localhost:{self.port}")

    def do_GET(self) -> None:
        if self._local() and self.path == "/":
            self._reply(200, PAGE.replace("__KEY__", json.dumps(self.secret)), "text/html")
        else:
            self._reply(404, "{}")

    def do_POST(self) -> None:
        size = int(self.headers.get("Content-Length") or 0)
        if not self._local() or not secrets.compare_digest(self.headers.get("X-Key") or "", self.secret) or size > 20_000_000:
            self.rfile.read(min(size, 1_000_000))   # Windows cuts the connection before the answer arrives when what was sent stays unread
            return self._reply(403, '{"refused": "wrong key"}')
        s = self.store
        acts = {
            "status": lambda b: s.status(), "results": lambda b: s.results(b["visit"]), "resume": lambda b: {"cleared": s.resume(b["said"])},
            "visit": lambda b: s.visit(b.get("by", ""), b.get("what", ""), b.get("allowance", ""), b["search"], prices.LEAGUE, b.get("most")),
            "visited": lambda b: s.visited(b["visit"], b["found"]),
            "observe": lambda b: {"outcome": s.observe(b["kind"], b["status"], b["headers"], b.get("at"))},
        }
        try:
            act = acts[self.path.removeprefix("/api/")]
            self._reply(200, json.dumps(act(json.loads(self.rfile.read(size) or b"{}")) or {}))
        except Refused as e:
            self._reply(409, json.dumps({"refused": str(e)}))
        except (KeyError, TypeError, ValueError, AttributeError) as e:
            self._reply(400, json.dumps({"refused": f"not understood: {e!r}"}))

    def log_message(self, *args) -> None:
        pass


class Server(ThreadingHTTPServer):
    allow_reuse_address = sys.platform != "win32"  # on Windows it would let a second service share the port
    daemon_threads = True


def server(db: Path, port: int = PORT, now=time.time) -> Server:
    store = Store(db, now)
    store.status()  # refuses to start without a healthy ledger
    return Server(("127.0.0.1", port), type("Bound", (Handler,), {"store": store, "secret": key(db), "port": port}))


def cmd_init(a) -> None:
    db = Path(a.db).resolve()
    if ROOT in db.parents:
        sys.exit("keep the database outside the checkout, so it can never be committed")
    if not db.exists():
        Store(db).create()
        print(f"new, empty ledger: {db}")
    secret = home(db) / "trade-key.txt"
    if not secret.exists():
        secret.write_text(secrets.token_urlsafe(32), encoding="utf-8")
        secret.chmod(0o600)
    copy = home(db) / "trade-extension"
    shutil.copytree(EXTENSION, copy, dirs_exist_ok=True)
    (copy / "key.js").write_text(f"const SERVICE = \"http://127.0.0.1:{PORT}/api/\", KEY = {json.dumps(key(db))};\n", encoding="utf-8")
    local = ROOT / "local" / "paths.json"
    paths = json.loads(local.read_text(encoding="utf-8")) if local.exists() else {}
    local.write_text(json.dumps({**paths, "trade_db": db.as_posix()}, indent=2) + "\n", encoding="utf-8")
    print(f"extension ready to load in the browser: {copy}\nnext steps: governance/trade-access.md")


def cmd_serve(a) -> None:
    if a.watch:
        while True:
            code = subprocess.run([sys.executable, __file__, "serve"]).returncode
            print(f"the service ended with {code}; starting again in 10 seconds", flush=True)
            time.sleep(10)
    db = configured()
    web = server(db)

    def copies() -> None:
        while True:
            try:
                web.RequestHandlerClass.store.backup(home(db) / "backups")
            except (Refused, OSError) as e:
                print(f"no backup: {e}", flush=True)
            time.sleep(DAY)

    threading.Thread(target=copies, daemon=True).start()
    print(f"trade service on http://127.0.0.1:{PORT}/", flush=True)
    web.serve_forever()


def cmd_status(a) -> None:
    s = store().status()
    if a.json:
        print(json.dumps(s, indent=1))
        return
    print(f"{s['time']}: {s['used']} of {s['limit']} requests used in the last 6 hours, {s['booked']} booked, {s['free']} free"
          + (f" (0 until {s['free_from']})" if s["free_from"] else ""))
    print(f"{s['outside']} more were seen that no visit made")
    print(f"Visits to the trade page are {'on until ' + s['visits_until'] if s['visits_until'] else 'OFF'}")
    for x in s["stops"]:
        print(f"STOPPED {x['at']}: {x['why']}")
    for x in s["site"]:
        print(f"the site's own count, {x['policy']}: {x['used']} of {x['most']} in {x['period']} s, seen {x['at']}")
    for x in s["allowances"]:
        print(f"allowance {x['id']}: {x['spent']} of {x['cap'] if x['cap'] is not None else 'no cap'}{', LOCKED' if x['locked'] else ''}")
    for x in s["jobs"]:
        print(f"visit {x['id']} {x['state']}: {x['sent']} sent, {x['booked']} booked, {x['what']} ({x['who']})")
    for x in s["requests"]:
        print(f"  {x['at']}  {x['source']:8}{x['kind']:8}{x['status'] or '':4} {x['outcome']}  {x['who'] or ''}")


def cmd_result(a) -> None:
    r = store().results(a.visit)
    print(f"visit {r['job']}: {r['state']}")
    for x in r["stopped"]:
        print(f"STOPPED: {x}")
    for x in r["searches"]:
        body = x.get("dump") or (json.dumps(x["reply"]) if "reply" in x else "")
        print(f"  {x['id']}: {x['state']} {x['note']}  {x.get('dump', '').splitlines()[0] if x.get('dump') else ''}")
        if a.out and body:
            path = Path(a.out) / f"{r['job']}-{x['id']}.{'tsv' if 'dump' in x else 'json'}"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(body + "\n", encoding="utf-8")
            print(f"    wrote {path}")


def cmd_restore(a) -> None:
    db = configured()
    if db.exists():
        old = f"{db.name}.before-restore-{int(time.time())}"
        for tail in ("", "-wal", "-shm"):  # the -wal file can hold the newest requests, so it stays with the old ledger
            if (part := db.with_name(db.name + tail)).exists():
                part.rename(db.with_name(old + tail))
    shutil.copy(a.file, db)
    Store(db).restored()
    print("restored. No visit is allowed for 6 hours, because requests made since the backup are unknown")


def cmd_carry(a) -> None:
    with open(a.file, encoding="utf-8", newline="") as fh:
        rows = [(prices.when(r["time"]).timestamp(), int(r["requests"]), r["what"]) for r in csv.DictReader(fh, delimiter="\t")]
    store().carry_over(rows)
    print(f"{sum(r[1] for r in rows)} earlier requests written down; {a.file} is unchanged")


def store() -> Store:
    return Store(configured())


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add(name, run, *args):
        p = sub.add_parser(name)
        p.set_defaults(run=run)
        for flags, options in args:
            p.add_argument(*flags, **options)

    said = (["--said"], {"required": True, "help": "the owner's own words"})
    add("init", cmd_init, (["--db"], {"required": True}))
    add("serve", cmd_serve, (["--watch"], {"action": "store_true"}))
    add("status", cmd_status, (["--json"], {"action": "store_true"}))
    add("result", cmd_result, (["visit"], {}), (["--out"], {}))
    add("stop", lambda a: store().stop(a.why), (["why"], {}))
    add("resume", lambda a: print(f"{store().resume(a.said)} stops cleared"), said)
    add("visits", lambda a: store().visits(a.said, prices.when(a.until).timestamp()), said, (["--until"], {"required": True}))
    add("disable", lambda a: store().disable())
    add("allow", lambda a: store().allow(a.id, a.cap, a.said, a.locked), (["id"], {}), (["--cap"], {"type": int}),
        (["--locked"], {"action": "store_true"}), said)
    add("lock", lambda a: store().lock(a.id, True, a.said), (["id"], {}), said)
    add("unlock", lambda a: store().lock(a.id, False, a.said), (["id"], {}), said)
    add("self-restart", lambda a: store().self_restart(a.id, not a.off, a.said), (["id"], {}), (["--off"], {"action": "store_true"}), said)
    add("limit", lambda a: store().limit(a.share, a.total, a.said, prices.when(a.until).timestamp() if a.until else None, a.pace), (["--pace"], {"type": int}), (["share"], {"type": int}), (["--total"], {"type": int, "required": True}), (["--until"], {}), said)
    add("backup", lambda a: print(store().backup(home(configured()) / "backups")))
    add("restore", cmd_restore, (["file"], {}))
    add("carry-over", cmd_carry, (["file"], {}))
    a = ap.parse_args()
    try:
        a.run(a)
    except Refused as e:
        sys.exit(f"REFUSED: {e}")
    except FileNotFoundError as e:
        sys.exit(f"no such file: {e.filename}")


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        main()
