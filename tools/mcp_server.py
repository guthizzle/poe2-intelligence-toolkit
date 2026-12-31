#!/usr/bin/env python3
"""MCP server for the harness tools, so Claude Code and other AI clients can call them directly. Started by .mcp.json.

It knows nothing about Path of Exile: the tools come from `ask.py --schemas` and every call starts `ask.py <tool> --json -`
once, so an update to the harness is picked up without a restart and nothing a tool prints can reach the wire.
Tools only, over stdin and stdout, one JSON message per line. Stdlib only.

  python tools/mcp_server.py        waits for messages; closing stdin ends it and stops any call still running

It speaks MCP 2026-07-28 (no handshake, a version on every request) and the older revisions that open with `initialize`.
JSON-RPC batches, which only 2025-03-26 and older had, are refused. Spec: https://modelcontextprotocol.io/specification/
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
import job_guide  # noqa: E402
from harness.core import Problem, problem_envelope  # noqa: E402

MODERN = ["2026-07-28"]
LEGACY = ["2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05"]
META = "io.modelcontextprotocol/"
INFO = {"name": "poe2-intelligence-toolkit", "version": "1"}
CAPABILITIES = {"tools": {}}
INSTRUCTIONS = ("Path of Exile 2 (PoE2) knowledge harness: tools over its library, game data, builds, tests and saved "
                "prices. They only read, except fetch_data, which brings missing game data and fresh prices into this copy. Use these before the web or memory. Each answer carries its sources, confidence, game version and "
                "warnings: pass on the ones that matter. 'unavailable' means it could not be read here, not that the answer is no.\n\n" + job_guide.sense())
TIMEOUT = 60             # seconds one call may take
WORKERS = 4              # calls run at the same time
MAX_LINE = 4_000_000     # bytes one message may have
LIST_TTL_MS = 60_000     # how long a client may reuse the tool list
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)  # Windows: no console flashing up on each call


class RpcError(Exception):
    def __init__(self, code: int, message: str, data: dict | None = None):
        super().__init__(message)
        self.body = {"code": code, "message": message, **({"data": data} if data else {})}


class Request:
    """One request being worked on, so that it can be cancelled."""
    def __init__(self):
        self.cancelled = False
        self.child: subprocess.Popen | None = None


class Server:
    """command starts ask.py; out is the binary stream the client reads. Tests pass their own."""

    def __init__(self, command: list[str], out, timeout: float = TIMEOUT):
        self.command, self.out, self.timeout = command, out, timeout
        self.write_lock = threading.Lock()
        self.lock = threading.Lock()              # guards active and each Request
        self.active: dict[str | int, Request] = {}
        self.names: set[str] = set()              # tools seen in the last list
        self.handshake = False                    # an older client opened with initialize

    # --- the wire ---
    def serve(self, stdin) -> None:
        """Read until end of file. Bytes throughout: no code page and no newline translation, on any system."""
        with ThreadPoolExecutor(WORKERS) as pool:
            while line := stdin.readline(MAX_LINE):
                if len(line) == MAX_LINE and not line.endswith(b"\n"):
                    while (rest := stdin.readline(MAX_LINE)) and not rest.endswith(b"\n"):
                        pass
                    self.send_error(None, RpcError(-32600, f"Message over {MAX_LINE} bytes"))
                elif line.strip(b"\xef\xbb\xbf \t\r\n"):
                    self.receive(line, pool)
            with self.lock:                       # the client has gone: nobody is left to answer
                for request in self.active.values():
                    self.stop(request)

    def send(self, message: dict) -> None:
        data = json.dumps({"jsonrpc": "2.0", **message}).encode("ascii") + b"\n"  # non-ASCII goes out as \uXXXX
        try:
            with self.write_lock:
                self.out.write(data)
                self.out.flush()
        except (OSError, ValueError):
            pass                                  # the client closed its end; stdin will end too

    def send_error(self, rid: str | int | None, error: RpcError) -> None:
        self.send({**({} if rid is None else {"id": rid}), "error": error.body})

    def receive(self, line: bytes, pool: ThreadPoolExecutor) -> None:
        try:
            message = json.loads(line.decode("utf-8-sig"))
        except (ValueError, RecursionError):
            return self.send_error(None, RpcError(-32700, "Parse error"))
        if not isinstance(message, dict):
            return self.send_error(None, RpcError(-32600, "Expected one JSON-RPC message"))
        method, params, rid = message.get("method"), message.get("params", {}), message.get("id")
        if "id" not in message:
            if method == "notifications/cancelled" and isinstance(params, dict):
                self.cancel(params.get("requestId"))
            elif not isinstance(method, str):
                self.send_error(None, RpcError(-32600, "Invalid request"))
            return                                # notifications never get an answer
        if not isinstance(method, str) and ("result" in message or "error" in message):
            return                                # an answer to a request; this server never makes any
        if type(rid) not in (str, int):
            return self.send_error(None, RpcError(-32600, "id must be a string or an integer"))
        if not isinstance(method, str):
            return self.send_error(rid, RpcError(-32600, "Invalid request"))
        request = Request()
        with self.lock:
            duplicate = rid in self.active
            if not duplicate:
                self.active[rid] = request
        if duplicate:
            return self.send_error(rid, RpcError(-32600, "This id is already in use by a running request"))
        if method.startswith("tools/"):           # these start a process; the rest is answered at once, in order
            pool.submit(self.answer, rid, method, params, request)
        else:
            self.answer(rid, method, params, request)

    def cancel(self, rid) -> None:
        with self.lock:
            request = self.active.get(rid) if type(rid) in (str, int) else None
            if request:
                self.stop(request)

    @staticmethod
    def stop(request: Request) -> None:
        request.cancelled = True
        if request.child:
            request.child.kill()

    def answer(self, rid: str | int, method: str, params, request: Request) -> None:
        try:
            reply = {"result": self.handle(method, params, request)}
        except RpcError as e:
            reply = {"error": e.body}
        except Exception as e:
            print(f"mcp_server: {method}: {type(e).__name__}: {e}", file=sys.stderr)
            reply = {"error": {"code": -32603, "message": "Internal error"}}
        with self.lock:
            del self.active[rid]
        if not request.cancelled:
            self.send({"id": rid, **reply})

    # --- the protocol ---
    def handle(self, method: str, params, request: Request) -> dict:
        if not isinstance(params, dict) or not isinstance(params.get("_meta", {}), dict):
            raise RpcError(-32602, "params and params._meta must be objects")
        if method == "initialize":
            self.handshake = True
            asked = params.get("protocolVersion")
            return {"protocolVersion": asked if asked in LEGACY else LEGACY[0], "capabilities": CAPABILITIES,
                    "serverInfo": INFO, "instructions": INSTRUCTIONS}
        meta = params.get("_meta", {})
        version, client = meta.get(META + "protocolVersion"), meta.get(META + "clientCapabilities")
        modern = version is not None or client is not None or not self.handshake
        if method == "ping" and version is None:
            return {}                             # older clients may ping even before initialize
        if modern:
            if not isinstance(version, str) or not isinstance(client, dict):
                raise RpcError(-32602, f"_meta needs {META}protocolVersion and {META}clientCapabilities "
                                       "(or open with initialize)")
            if version not in MODERN:
                raise RpcError(-32022, "Unsupported protocol version", {"supported": MODERN, "requested": version})
        if method == "server/discover" and modern:
            result = {"supportedVersions": MODERN, "capabilities": CAPABILITIES, "instructions": INSTRUCTIONS}
        elif method == "tools/list":
            result = {"tools": self.list_tools(request)}
        elif method == "tools/call":
            result = self.call_tool(params, request)
        else:
            raise RpcError(-32601, f"Method not found: {method[:100]}")
        if modern:
            if method != "tools/call":
                result |= {"ttlMs": LIST_TTL_MS, "cacheScope": "private"}
            result |= {"resultType": "complete", "_meta": {META + "serverInfo": INFO}}
        return result

    def list_tools(self, request: Request) -> list[dict]:
        out, err = self.ask(["--schemas"], b"", request)
        try:
            tools = [{"name": t["name"], "description": t["description"], "inputSchema": t["input_schema"],
                      "annotations": {"readOnlyHint": True, "openWorldHint": False}} for t in json.loads(out)]
        except (ValueError, KeyError, TypeError):
            raise RpcError(-32603, f"The tool list could not be read. {last_line(err)}".strip()) from None
        self.names = {t["name"] for t in tools}
        return tools

    def call_tool(self, params: dict, request: Request) -> dict:
        name, args = params.get("name"), params.get("arguments")
        if not isinstance(name, str) or not isinstance(args, (dict, type(None))):
            raise RpcError(-32602, "tools/call needs a name and an arguments object")
        try:
            if name not in self.names:            # not listed yet, or added since
                self.list_tools(request)
            if name not in self.names:            # also keeps a name like --help from being read as an option
                raise RpcError(-32602, f"Unknown tool: {name[:100]}")
            out, err = self.ask([name, "--json", "-"], json.dumps(args or {}).encode("ascii"), request)
            text = out.decode("utf-8").strip()
            status = json.loads(text)["status"]
        except subprocess.TimeoutExpired:
            text, status = fault(name, "timeout", f"No answer within {self.timeout:g} seconds, so the call was stopped.")
        except (ValueError, KeyError, TypeError):
            text, status = fault(name, "bad_output", f"The tool stopped without a proper answer. {last_line(err)}".strip())
        return {"content": [{"type": "text", "text": text}], "isError": status in ("invalid", "error")}

    def ask(self, args: list[str], stdin: bytes, request: Request) -> tuple[bytes, bytes]:
        """Run ask.py once and return what it printed. Raises TimeoutExpired once the child is stopped."""
        with self.lock:
            if request.cancelled:
                raise RpcError(-32603, "Cancelled")   # never sent
            child = request.child = subprocess.Popen(
                [*self.command, *args], cwd=ROOT, env={**os.environ, "PYTHONUTF8": "1"}, creationflags=NO_WINDOW,
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            out, err = child.communicate(stdin, timeout=self.timeout)
        except subprocess.TimeoutExpired:
            child.kill()
            child.communicate()
            raise
        finally:
            with self.lock:
                request.child = None
        if err:
            print(err.decode("utf-8", "replace").rstrip(), file=sys.stderr)
        return out, err


def fault(name: str, code: str, message: str) -> tuple[str, str]:
    """The harness's own answer format for a call that never got to answer."""
    return json.dumps(problem_envelope(name, Problem("error", message, code), []), ensure_ascii=False), "error"


def last_line(err: bytes) -> str:
    lines = err.decode("utf-8", "replace").strip().splitlines()
    return lines[-1].replace(str(ROOT), ".")[:300] if lines else ""


def main() -> int:
    wire, sys.stdout = sys.stdout.buffer, sys.stderr  # a stray print must not reach the client
    sys.stderr.reconfigure(errors="backslashreplace")
    try:
        Server([sys.executable, str(ROOT / "tools" / "ask.py")], wire).serve(sys.stdin.buffer)
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
