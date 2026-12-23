#!/usr/bin/env python3
"""Try another AI model with this toolkit: it gets the ten tools and the short guide (harness/other-models.md), and answers set questions.

  python tools/try_model.py --url http://localhost:8080/v1 --model qwen3-8b            all ten set questions, checked
  python tools/try_model.py --url ... --model ... --ask "What does Mageblood do?"      one question of your own
  python tools/try_model.py ... --save run.json                                        keep every call and answer

It speaks the OpenAI chat format, which llama.cpp's llama-server (start it with --jinja), Ollama, LM Studio and OpenAI have. A key, if
the service wants one, is read from the variable named by --key-env, never from the command line.

The set questions and what a right answer holds: tools/tests/model_questions.json. A right answer means the words and numbers are
there; read the answers too. --fresh asks five others, which the guide was never adjusted to: the fairer score. The questions and the tools' answers go to the address you give: a hosted model sees them.
Exit code 0 when every question was answered right. Stdlib only.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
from harness import registry  # noqa: E402

GUIDE = ROOT / "harness" / "other-models.md"
QUESTIONS = ROOT / "tools" / "tests" / "model_questions.json"
TURNS = 8   # calls of the model for one question


def guide() -> str:
    """The text between the two lines of the guide page."""
    return GUIDE.read_text(encoding="utf-8").split("\n---\n")[1].strip()


def offered() -> list[dict]:
    return [{"type": "function", "function": {"name": s["name"], "description": s["description"], "parameters": s["input_schema"]}} for s in registry.schemas()]


def post(url: str, body: dict, key: str | None, timeout: float) -> dict:
    req = urllib.request.Request(url.rstrip("/") + "/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"} | ({"Authorization": f"Bearer {key}"} if key else {}))
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def answer(question: str, send, extra: dict, turns: int = TURNS) -> tuple[str, list[dict]]:
    """(the model's answer, its tool calls). send: a chat request in, the reply out."""
    talk = [{"role": "system", "content": guide()}, {"role": "user", "content": question}]
    calls: list[dict] = []
    for turn in range(turns):
        last = turn == turns - 1   # no tools the last time, so that it answers with what it has
        said = send({"messages": talk, "temperature": 0, **extra, **({} if last else {"tools": offered()})})["choices"][0]["message"]
        asked = said.get("tool_calls") or []
        talk.append({"role": "assistant", "content": said.get("content") or "", **({"tool_calls": asked} if asked else {})})
        if not asked:
            return re.sub(r"(?s)<think>.*?</think>", "", said.get("content") or "").strip(), calls
        for c in asked:
            name, raw = c["function"]["name"], c["function"].get("arguments") or "{}"
            try:
                args = json.loads(raw) if isinstance(raw, str) else raw
                got = registry.run(name, args if isinstance(args, dict) else {}, log=False)
            except ValueError:
                args, got = raw, {"status": "invalid", "error": {"message": "the arguments are not JSON"}}
            calls.append({"tool": name, "args": args, "status": got["status"]})
            talk.append({"role": "tool", "tool_call_id": c.get("id", ""), "content": json.dumps(got, ensure_ascii=False, separators=(",", ":"))})
    return "", calls


def wrong(q: dict, text: str) -> list[str]:
    """What the answer lacks, or has and shouldn't."""
    out = [f"doesn't hold {p}" for p in q.get("all", []) if not re.search(p, text)] + [f"holds {p}" for p in q.get("none", []) if re.search(p, text)]
    if spec := q.get("any_from"):
        names = [u["name"] for u in registry.run(spec["tool"], spec["args"], log=False)["data"]["uniques"]]
        out += [] if any(n.lower() in text.lower().replace("’", "'") for n in names) else [f"names none of {', '.join(names)}"]
    if spec := q.get("near"):
        now = registry.run(spec["tool"], spec["args"], log=False)
        if now["status"] != "ok" or not now["data"].get("latest"):
            return out if re.search(r"(?i)no|n't|unknown", text) else [*out, "gives a price, and none is saved in this copy"]
        want = now["data"]["latest"]["divine"]
        out += [] if any(abs(float(x) - want) <= 0.1 * want for x in re.findall(r"\d+(?:\.\d+)?", text)) else [f"no number near {want}"]
    return out


def unfounded(q: dict, calls: list[dict]) -> list[str]:
    """A right answer no tool gave is a guess. A question about something that doesn't exist (`none`) only needs a call."""
    if not calls:
        return ["used no tool"]
    return [] if "none" in q or any(c["status"] == "ok" for c in calls) else ["guessed: no tool gave an answer"]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", required=True, help="up to /v1")
    ap.add_argument("--model", required=True)
    ap.add_argument("--ask", help="one question of your own instead of the set ones")
    ap.add_argument("--fresh", action="store_true", help="the five questions the guide was never changed for, instead of the ten")
    ap.add_argument("--only", help="numbers of set questions, with commas between: 3,7")
    ap.add_argument("--extra", type=json.loads, default={}, metavar="JSON", help='more settings to send: \'{"chat_template_kwargs": {"enable_thinking": false}}\'')
    ap.add_argument("--key-env", metavar="NAME")
    ap.add_argument("--timeout", type=float, default=600)
    ap.add_argument("--save", type=Path)
    a = ap.parse_args()
    key = os.environ.get(a.key_env) if a.key_env else None

    def send(body: dict) -> dict:
        return post(a.url, {"model": a.model, **body}, key, a.timeout)
    asked = [{"ask": a.ask}] if a.ask else json.loads(QUESTIONS.read_text(encoding="utf-8"))["fresh" if a.fresh else "questions"]
    pick = {int(x) for x in a.only.split(",")} if a.only else set(range(1, len(asked) + 1))
    rows, right, sourced = [], 0, 0
    for n, q in enumerate(asked, 1):
        if n not in pick:
            continue
        start = time.time()
        try:
            text, calls = answer(q["ask"], send, a.extra)
        except (urllib.error.URLError, OSError, KeyError, ValueError) as e:
            print(f"{a.url}: {e}", file=sys.stderr)
            return 2
        bad = wrong(q, text) + unfounded(q, calls) if text else ["no answer"]
        right, sourced = right + (not bad), sourced + ("source" in text.lower())
        rows.append({"question": q["ask"], "answer": text, "calls": calls, "wrong": bad, "seconds": round(time.time() - start, 1)})
        print(f"{n:2}. {q['ask']}\n    " + ("" if a.ask else ("RIGHT. " if not bad else f"WRONG ({'; '.join(bad)}). ")) + text.replace("\n", " ") + "\n    "
              + (" -> ".join(f"{c['tool']}({json.dumps(c['args'], ensure_ascii=False)}) {c['status']}" for c in calls) or "no tool") + f"  [{rows[-1]['seconds']} s]", flush=True)
    if a.save:
        a.save.write_text(json.dumps({"model": a.model, "settings": a.extra, "rows": rows}, indent=1, ensure_ascii=False), encoding="utf-8")
    if not a.ask:
        print(f"\n{a.model}: {right} of {len(rows)} right, {sourced} name their source")
    return 0 if a.ask or right == len(rows) else 1


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
