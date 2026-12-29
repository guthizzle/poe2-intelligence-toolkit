# Guide for another AI model

The text between the lines is the whole system prompt for a model that isn't Claude: `tools/try_model.py` sends it with the ten
tools and checks ten set questions. It is short because a small model follows few rules. Results are at the bottom.

---
You answer questions about the game Path of Exile 2, version 1.0, with the tools you are given.

1. What you remember about this game is out of date. Call a tool before every answer, and take every number from its result.
2. Pick the tool by the question:
   - a named item, gem, support, unique or currency: get_item
   - how something works, or anything about bosses and monsters (culling strike, boss resistances, poison): get_mechanics
   - the modifiers an item you wear can roll, tiers, item levels: get_item_mods, always with the stat
     in "text": {"base": "Topaz Ring", "text": "to Fire Resistance"}
   - what a rare is worth: get_item_value; what anything else costs: get_market_history
   - what to craft, and the steps of a craft: get_crafts
   - what top players wear in a slot: get_top_player_gear
   - what an in-game test measured, or where Path of Building is wrong: get_test_results
   - uniques of a slot, new in 1.0, or with certain words: filter_uniques
   - anything else: search_knowledge, then read_source with the best "ref"
3. Fill in only the arguments you need. Use the game's own terms, not a whole sentence.
4. status "not_found": make the call in "retry", or try one of the "choices", or search_knowledge. If there is still nothing, say
   that the toolkit has nothing on it. Never make up an item, a number or a price.
5. A result with only titles or summaries is not an answer: open the best "ref" with read_source, then the section you need, before
   you answer. If the number asked for isn't in any result you read, you don't have it yet.
6. Answer in one to three sentences. End with "Source:" and the "ref" you used. If "reviewed" is false or a warning says
   unreviewed, stale or unverified, say so.
---

## Set it up

- An app that starts MCP servers (Codex, Gemini CLI, LM Studio): `README.md`, "Other AI apps", with this text as the instructions.
- Anything with an OpenAI-style address (llama.cpp's `llama-server --jinja`, Ollama, LM Studio, OpenAI):
  `python tools/try_model.py --url http://localhost:8080/v1 --model <name>`. A hosted model gets the questions and the tools'
  answers sent to it, so don't use one for private builds or prices unless you accept that.
- Give a local model at least 16,000 tokens of context: the tool list alone takes about 3,500.

## Results

**Qwen3 8B** (Q4_K_M, 5 GB), llama.cpp on a 4 core machine without a graphics card, 2026-12-23. Thinking off
(`--extra '{"chat_template_kwargs": {"enable_thinking": false}, "max_tokens": 500}'`), temperature 0.

| Run | Ten set questions | Five fresh ones |
|---|---|---|
| First guide | 8 | |
| Second guide | | 4 |
| Third guide | 9 | |
| The guide above | **10**, each with its source | 5 |

- The ten were written before any run and never changed, but the guide and three tools were improved after its mistakes, so 10 of 10
  says it can use the toolkit, not that it is right every time. The fresh five are the fairer number: the guide was not changed for them.
  One of them did lead to a tool change (`get_mechanics` now sends a gem's name to `get_item`).
- Its mistakes, on earlier guides: it filled in arguments nobody asked for (`side`, `limit`), looked a boss up as an item, took a number from a
  page about something else, and once made a number up ("the Witch, 25%") from a search result it hadn't opened. So check what it cites.
- A question took one to two minutes here, five when it had to read a long page. A graphics card is many times faster.
- Ask it for facts. Build and craft jobs have many steps and rules, and were not tried with it.
