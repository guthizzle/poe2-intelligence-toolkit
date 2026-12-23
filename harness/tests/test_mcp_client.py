"""tools/mcp_server.py driven by the official MCP client (pip install mcp), in both protocol versions.

  python tools/tests/run.py local
"""
from __future__ import annotations

import asyncio
import importlib.util
import json
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_mcp  # noqa: E402


class OfficialClient(test_mcp.Case):
    @unittest.skipUnless(importlib.util.find_spec("mcp"), "the official MCP client (pip package mcp) is not installed")
    def test_official_client(self):
        try:
            from mcp.client.client import Client as Official
            from mcp.client.stdio import StdioServerParameters, stdio_client
        except ImportError as e:
            self.skipTest(f"the installed mcp package has no version 2 client: {e}")

        async def go(mode):
            server = StdioServerParameters(command=sys.executable, args=[str(self.root / "tools" / "mcp_server.py")])
            with open(os.devnull, "w") as quiet:
                async with Official(stdio_client(server, errlog=quiet), mode=mode) as c:
                    tools = (await c.list_tools()).tools
                    good, wrong = await asyncio.gather(c.call_tool("fake", {"say": "→"}), c.call_tool("fake", {"wrong": 1}))
                    with self.assertRaisesRegex(Exception, "Unknown tool"):
                        await c.call_tool("nope", {})
                    return (c.protocol_version, tools[0].annotations.read_only_hint, good.is_error, wrong.is_error,
                            json.loads(good.content[0].text)["data"])
        for mode, version in (("auto", "2026-07-28"), ("legacy", "2025-11-25")):
            with self.subTest(mode=mode):
                self.assertEqual(asyncio.run(go(mode)), (version, True, False, True, {"say": "→"}))


if __name__ == "__main__":
    unittest.main()
