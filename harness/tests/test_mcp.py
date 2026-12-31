#!/usr/bin/env python3
"""Tests for tools/mcp_server.py, run as a client would: the real server and ask.py in a temporary copy of the harness
that has one made-up component. Run: python harness/tests/test_mcp.py"""
from __future__ import annotations

import io
import json
import os
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tools"))
from harness import registry  # noqa: E402
import mcp_server  # noqa: E402

META = "io.modelcontextprotocol/"
MODERN = {META + "protocolVersion": "2026-07-28", META + "clientCapabilities": {}}
COMPONENT = '''
import os, sys, time
from harness.core import Answer, Problem, Tool

def fake(say="", do="", seconds=0):
    print("stray print from a tool")
    if do == "sleep":
        time.sleep(seconds)
    elif do == "crash":
        print("fatal: broke in " + os.getcwd(), file=sys.stderr, flush=True)
        os._exit(7)
    elif do == "garbage":
        os.write(1, b"\\xff not json\\n")
        os._exit(0)
    elif do == "raise":
        raise RuntimeError("boom")
    elif do:
        raise Problem(do, "made up")
    return Answer({"say": say})

TOOLS = [Tool("fake", "A made-up tool \\u2192 for tests.", {"type": "object", "additionalProperties": False, "properties": {
    "say": {"type": "string", "description": "text to repeat"},
    "do": {"type": "string", "description": "how to behave"},
    "seconds": {"type": "integer", "description": "sleep"}}}, fake)]
'''


class Client:
    """Talks to a server process in raw bytes."""

    def __init__(self, root: Path, env=None):
        self.p = subprocess.Popen([sys.executable, str(root / "tools" / "mcp_server.py")], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env={**os.environ, **(env or {})})
        self.lines: queue.Queue = queue.Queue()
        self.reader = threading.Thread(target=lambda: [self.lines.put(x) for x in self.p.stdout], daemon=True)
        self.reader.start()
        self.n = 0

    def raw(self, data: bytes):
        self.p.stdin.write(data)
        self.p.stdin.flush()

    def get(self, timeout=20) -> dict:
        line = self.lines.get(timeout=timeout)
        assert line.endswith(b"\n") and b"\r" not in line and line.isascii(), line[:80]
        return json.loads(line)

    def post(self, method, params=None, meta=MODERN, **more) -> int:
        self.n += 1
        params = {**(params or {}), **({"_meta": meta} if meta is not None else {})}
        self.raw(json.dumps({"jsonrpc": "2.0", "id": self.n, "method": method, "params": params, **more}).encode() + b"\n")
        return self.n

    def ask(self, method, params=None, meta=MODERN) -> dict:
        rid, got = self.post(method, params, meta), self.get()
        assert got["id"] == rid and got["jsonrpc"] == "2.0", got
        return got

    def call(self, meta=MODERN, **args):
        """isError and the harness answer."""
        r = self.ask("tools/call", {"name": "fake", "arguments": args}, meta)["result"]
        return r["isError"], json.loads(r["content"][0]["text"])

    def close(self) -> int:
        self.p.stdin.close()
        code = self.p.wait(10)
        self.reader.join(5)
        self.p.stdout.close()
        return code


class Case(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory(prefix="harness copy é ")  # a space and an accent, as a Windows user folder may have
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name)
        for d in ("tools", "schema", "harness/components"):
            (cls.root / d).mkdir(parents=True)
        for f in ("tools/ask.py", "tools/toolkit.py", "tools/metrics.py", "tools/runlog.py", "tools/paths.py", "schema/log.sql", "tools/mcp_server.py", "tools/job_guide.py", "CLAUDE.md", "harness/__init__.py", "harness/core.py", "harness/registry.py",
                  "harness/components/__init__.py", "INDEX.md", ".mcp.json"):
            shutil.copy(REPO / f, cls.root / f)
        (cls.root / "harness/components/fake.py").write_text(COMPONENT, encoding="utf-8")

    def client(self, **env) -> Client:
        c = Client(self.root, env)
        self.addCleanup(lambda: c.p.stdin.closed or c.close())
        return c


class Protocol(Case):
    def test_current_revision(self):
        c = self.client()
        r = c.ask("server/discover")["result"]
        self.assertEqual((r["supportedVersions"], r["resultType"], r["capabilities"]), (["2026-07-28"], "complete", {"tools": {}}))
        self.assertLessEqual({"ttlMs", "cacheScope", "instructions", "_meta"}, set(r))
        r = c.ask("tools/list")["result"]
        self.assertLessEqual({"ttlMs", "cacheScope", "resultType"}, set(r))
        self.assertEqual([t["name"] for t in r["tools"]], ["fake"])
        tool = r["tools"][0]
        self.assertEqual(set(tool), {"name", "description", "inputSchema", "annotations"})
        self.assertIn("→", tool["description"])
        self.assertEqual(tool["inputSchema"]["type"], "object")
        self.assertEqual(tool["annotations"], {"readOnlyHint": True, "openWorldHint": False})
        r = c.ask("tools/call", {"name": "fake", "arguments": {"say": "hi"}})["result"]
        self.assertEqual((r["resultType"], r["isError"]), ("complete", False))

    def test_version_and_meta_are_checked(self):
        c = self.client()
        e = c.ask("tools/list", meta={**MODERN, META + "protocolVersion": "1900-01-01"})["error"]
        self.assertEqual((e["code"], e["data"]), (-32022, {"supported": ["2026-07-28"], "requested": "1900-01-01"}))
        for meta in (None, {}, "x", {META + "protocolVersion": "2026-07-28"}, {META + "clientCapabilities": {}},
                     {**MODERN, META + "protocolVersion": 5}):
            with self.subTest(meta=meta):
                self.assertEqual(c.ask("tools/list", meta=meta)["error"]["code"], -32602)

    def test_older_handshake(self):
        for asked, given in (("2025-11-25", "2025-11-25"), ("2024-11-05", "2024-11-05"), ("1.0", "2025-11-25"), (None, "2025-11-25")):
            with self.subTest(asked=asked):
                c = self.client()
                self.assertEqual(c.ask("ping", meta=None)["result"], {})
                r = c.ask("initialize", {"protocolVersion": asked, "capabilities": {}}, meta=None)["result"]
                self.assertEqual((r["protocolVersion"], r["serverInfo"]["name"]), (given, "poe2-intelligence-toolkit"))
                c.raw(b'{"jsonrpc":"2.0","method":"notifications/initialized"}\n')
                self.assertEqual(set(c.ask("tools/list", meta={"progressToken": 1})["result"]), {"tools"})
                r = c.ask("tools/call", {"name": "fake"}, meta=None)["result"]
                self.assertEqual(set(r), {"content", "isError"})
                self.assertEqual(c.ask("server/discover", meta=None)["error"]["code"], -32601)
                self.assertIn("resultType", c.ask("tools/list")["result"])  # both eras in one process

    def test_bad_requests(self):
        c = self.client()
        for name in ("nope", "--help", "--schemas", "", None, 5):
            with self.subTest(name=name):
                self.assertEqual(c.ask("tools/call", {"name": name})["error"]["code"], -32602)
        self.assertEqual(c.ask("tools/call", {"name": "fake", "arguments": [1]})["error"]["code"], -32602)
        self.assertEqual(c.ask("resources/list")["error"]["code"], -32601)
        self.assertEqual(c.ask("tools/delete")["error"]["code"], -32601)

    def test_hostile_bytes(self):
        c = self.client()
        big = b'{"jsonrpc":"2.0","id":1,"method":"' + b"x" * mcp_server.MAX_LINE * 2 + b'"}\n'
        for data, code in ((b"garbage\n", -32700), (b"\xff\xfe\n", -32700), (b"[" * 200000 + b"\n", -32700), (big, -32600),
                           (b'{"id":1' + b"\n", -32700), (b"[]\n", -32600), (b"5\n", -32600), (b"{}\n", -32600),
                           (b'{"jsonrpc":"2.0","id":null,"method":"ping"}\n', -32600), (b'{"id":true,"method":"ping"}\n', -32600),
                           (b'{"id":1.5,"method":"ping"}\n', -32600), (b'{"id":[1],"method":"ping"}\n', -32600)):
            with self.subTest(data=data[:40]):
                c.raw(data)
                got = c.get()
                self.assertEqual(got["error"]["code"], code)
                self.assertNotIn("id", got)
        # none of these gets an answer: blank lines, notifications, a stray result
        c.raw(b'\n\r\n  \n{"method":"x/y"}\n{"method":"tools/call","params":{}}\n{"id":9,"result":{}}\n'
              b'{"method":"notifications/cancelled","params":{"requestId":[1]}}\n{"method":"notifications/cancelled","params":7}\n')
        c.raw(b'\xef\xbb\xbf{"jsonrpc":"2.0","id":"a","method":"ping"}\r\n')
        self.assertEqual(c.get(), {"jsonrpc": "2.0", "id": "a", "result": {}})
        self.assertEqual(c.close(), 0)
        self.assertTrue(c.lines.empty())

    def test_last_line_without_newline(self):
        c = self.client()
        c.raw(b'{"id":1,"method":"ping"}')
        self.assertEqual(c.close(), 0)
        self.assertEqual(c.get()["result"], {})


class Calls(Case):
    def test_answer_is_what_ask_prints(self):
        c = self.client()
        say = "Mórrigan → 你好 \u2028 \"q\" \\ %PATH% ; ls"
        bad, out = c.call(say=say)
        self.assertFalse(bad)
        self.assertEqual((out["status"], out["data"]), ("ok", {"say": say}))
        self.assertEqual(c.call(say="\ud800")[1]["error"]["code"], "bad_argument")

    def test_windows_code_page_does_not_matter(self):
        c = self.client(PYTHONUTF8="0", PYTHONIOENCODING="cp1252")
        self.assertEqual(c.call(say="→ 你好")[1]["data"], {"say": "→ 你好"})

    def test_which_statuses_are_errors(self):
        c = self.client()
        for do, is_error in (("not_found", False), ("ambiguous", False), ("unavailable", False), ("invalid", True), ("raise", True)):
            with self.subTest(do=do):
                bad, out = c.call(do=do)
                self.assertEqual((bad, out["status"]), (is_error, "error" if do == "raise" else do))
        bad, out = c.call(wrong=1)
        self.assertEqual((bad, out["status"], out["error"]["choices"]), (True, "invalid", ["say", "do", "seconds"]))

    def test_tool_that_dies(self):
        c = self.client()
        for do in ("crash", "garbage"):
            with self.subTest(do=do):
                bad, out = c.call(do=do)
                self.assertEqual((bad, out["status"], out["error"]["code"]), (True, "error", "bad_output"))
                self.assertNotIn(str(self.root), json.dumps(out, ensure_ascii=False))
        self.assertFalse(c.call()[0])

    def test_side_by_side_and_cancel(self):
        c = self.client()
        c.ask("tools/list")
        slow = {"name": "fake", "arguments": {"do": "sleep", "seconds": 20}}
        started = time.monotonic()
        first = c.post("tools/call", slow)
        self.assertFalse(c.call(say="overtakes")[0])
        c.raw(json.dumps({"id": first, "method": "ping"}).encode() + b"\n")
        self.assertEqual(c.get()["error"]["code"], -32600)  # that id is in use
        # fill every worker, with one more waiting in line, then cancel them all
        ids = [first] + [c.post("tools/call", slow) for _ in range(mcp_server.WORKERS)]
        for i in reversed(ids):
            c.raw(json.dumps({"method": "notifications/cancelled", "params": {"requestId": i}}).encode() + b"\n")
        self.assertFalse(c.call(say="free again")[0])       # and no cancelled call was answered before it
        self.assertLess(time.monotonic() - started, 15)
        self.assertEqual(c.close(), 0)
        self.assertTrue(c.lines.empty())

    def test_end_of_input_stops_running_calls(self):
        c = self.client()
        c.ask("tools/list")
        for _ in range(6):
            c.post("tools/call", {"name": "fake", "arguments": {"do": "sleep", "seconds": 60}})
        time.sleep(0.5)
        started = time.monotonic()
        self.assertEqual(c.close(), 0)
        self.assertLess(time.monotonic() - started, 5)

    def test_timeout(self):
        out = io.BytesIO()
        server = mcp_server.Server([sys.executable, str(self.root / "tools" / "ask.py")], out, timeout=1.5)
        started = time.monotonic()
        result = server.call_tool({"name": "fake", "arguments": {"do": "sleep", "seconds": 60}}, mcp_server.Request())
        self.assertLess(time.monotonic() - started, 10)
        answer = json.loads(result["content"][0]["text"])
        self.assertEqual((result["isError"], answer["status"], answer["error"]["code"]), (True, "error", "timeout"))
        self.assertEqual(set(answer), set(registry.run("nope", {})))  # the usual answer format

    def test_tool_added_while_running(self):
        c = self.client()
        c.ask("tools/list")
        new = self.root / "harness/components/later.py"
        self.addCleanup(new.unlink)
        new.write_text(COMPONENT.replace('Tool("fake"', 'Tool("later"'), encoding="utf-8")
        self.assertFalse(c.ask("tools/call", {"name": "later"})["result"]["isError"])
        self.assertEqual(len(c.ask("tools/list")["result"]["tools"]), 2)

    def test_broken_component_costs_only_its_own_tools(self):
        bad = self.root / "harness/components/broken.py"
        self.addCleanup(bad.unlink)
        bad.write_text("import no_such_module\n", encoding="utf-8")
        c = self.client()
        self.assertEqual([t["name"] for t in c.ask("tools/list")["result"]["tools"]], ["fake"])

    def test_broken_harness_is_a_protocol_error(self):
        core = self.root / "harness/registry.py"
        self.addCleanup(core.write_text, core.read_text(encoding="utf-8"), encoding="utf-8")
        core.write_text("import no_such_module\n", encoding="utf-8")
        e = self.client().ask("tools/list")["error"]
        self.assertEqual(e["code"], -32603)
        self.assertIn("no_such_module", e["message"])


class Repository(Case):
    def test_lists_exactly_the_registry(self):
        c = Client(REPO)
        self.addCleanup(c.close)
        got = [(t["name"], t["description"], t["inputSchema"]) for t in c.ask("tools/list")["result"]["tools"]]
        self.assertEqual(got, [(t["name"], t["description"], t["input_schema"]) for t in registry.schemas()])

    def test_config_points_at_the_server(self):
        got = json.loads((REPO / ".mcp.json").read_text(encoding="utf-8"))["mcpServers"]["poe2"]
        self.assertEqual(got["args"], ["${CLAUDE_PROJECT_DIR:-.}/tools/mcp_server.py"])


if __name__ == "__main__":
    unittest.main()
