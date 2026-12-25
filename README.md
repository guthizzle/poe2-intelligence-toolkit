# PoE2 intelligence toolkit

Tools and a researched library that let an AI agent answer Path of Exile 2 questions, check builds, make trade links and
price crafts from exact data instead of memory.

This repository holds the reusable part: code, tools, tests, documentation and default settings. It holds no game tables,
prices or personal data. The tables are built on your machine on first run, and what you add stays in a private folder
that Git ignores.

## Start

You need Python 3.11 or newer and git. Setup takes about 90 seconds.

```
pip install -r tools/requirements.txt
python tools/setup_toolkit.py
python tools/check.py
python tools/tests/run.py
```

`setup_toolkit.py` ends with "Ready". [governance/setup.md](governance/setup.md) explains each step, where your own data
goes, and what a fresh copy doesn't have. Then try:

```
python tools/ask.py get_mechanics bleed
python tools/ask.py get_item "Contagion"
python tools/build_view.py examples/spark-sorceress.xml -o page.html --unchecked "the example build"
```

## Find your way

- What the toolkit can do, one line per command: [COMMANDS.md](COMMANDS.md).
- Agents start at [CLAUDE.md](CLAUDE.md), then [INDEX.md](INDEX.md). The tools they can call: [harness/README.md](harness/README.md).
- People: the layout and the reasons for it are in [decisions/0001-governing-structure.md](decisions/0001-governing-structure.md).
- "The owner" in these files is the person a copy works for. What an owner said is recorded reworded.
- Trade links are made offline. Automated trade searches are off until you turn them on yourself; read the risk first in
  [governance/trade-access.md](governance/trade-access.md).
- The code and text written here are under the [MIT licence](LICENSE). Game data and text belong to others: read [THIRD_PARTY.md](THIRD_PARTY.md) before sharing a copy.

This product isn't affiliated with or endorsed by Grinding Gear Games in any way.
