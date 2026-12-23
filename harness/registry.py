"""Every harness tool by name. A component is a module in harness/components/ with a TOOLS list; dropping one in is enough."""
from __future__ import annotations

import importlib
import pkgutil
import sys
from functools import lru_cache

from harness import components
from harness.core import Problem, Tool, call, problem_envelope


BROKEN: dict[str, str] = {}   # component -> why it could not be loaded; the others still work


@lru_cache(maxsize=1)
def tools() -> dict[str, Tool]:
    out: dict[str, Tool] = {}
    for mod in sorted(m.name for m in pkgutil.iter_modules(components.__path__)):
        try:
            found = importlib.import_module(f"harness.components.{mod}").TOOLS
        except (Exception, SystemExit) as e:
            BROKEN[mod] = f"{type(e).__name__}: {e}"
            print(f"harness: component {mod} could not be loaded: {BROKEN[mod]}", file=sys.stderr)
            continue
        for tool in found:
            if tool.name in out:
                raise RuntimeError(f"two components define {tool.name}")
            out[tool.name] = tool
    return out


def run(name: str, args: dict, log: bool = True) -> dict:
    tool = tools().get(name)
    if tool is None:
        if BROKEN:
            return problem_envelope(name, Problem("error", f"{name!r} is not available: component {', '.join(BROKEN)} could not be loaded."), [])
        return problem_envelope(name, Problem("invalid", f"There is no tool called {name!r}.", "unknown_value",
                                              choices=tools(), all_choices=True), [])
    return call(tool, args, log)


def schemas() -> list[dict]:
    """What a client needs to offer the tools, in the shape most tool-calling APIs take."""
    return [{"name": t.name, "description": t.description, "input_schema": t.schema} for t in tools().values()]
