#!/usr/bin/env python3
"""Capture the official PoE2 patch notes from pathofexile2.com as raw text.

Usage:
  python tools/official_notes.py list
  python tools/official_notes.py fetch <post-id> [<post-id> ...] --out DIR

`list` prints every post in the official "Patch Notes" category (id, date,
author, title), newest first. `fetch` downloads each post and writes
<DIR>/<post-id>.txt: the post text as Markdown-style plain text (headings as
#, lists as "- ", nested lists indented, spoilers as "[spoiler: title]"),
with a header naming the post, its URL and when it was fetched. Nothing in
the wording is changed.

The site's own JSON API is used (the page is rendered by JavaScript):
  /internal-api/community/posts?tags[]=patch-notes   (the category list)
  /internal-api/community/posts/<id>                 (one post, ProseMirror JSON)

Needs network access to pathofexile2.com. Stdlib only.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import time
import urllib.request
from pathlib import Path

API = "https://pathofexile2.com/internal-api/community/posts"
POST_URL = "https://pathofexile2.com/community/post/{}"
UA = "Mozilla/5.0 (poe2-intelligence-toolkit research tool)"


def get_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def list_posts() -> list[dict]:
    posts, offset = [], 0
    while True:
        d = get_json(f"{API}?limit=40&offset={offset}&sort=new&tags[]=patch-notes")
        posts += d["data"]
        pag = d["meta"]["pagination"]
        if pag["currentPage"] >= pag["totalPages"]:
            return posts
        offset += 40
        time.sleep(1)


def inline(nodes: list[dict]) -> str:
    out = []
    for n in nodes or []:
        t = n.get("type")
        if t == "text":
            s = n.get("text", "")
            for m in n.get("marks", []):
                if m["type"] == "link":
                    s = f"[{s}]({m.get('attrs', {}).get('href', '')})"
            out.append(s)
        elif t == "hardBreak":
            out.append("\n")
        elif t == "image":
            out.append(f"[image: {n.get('attrs', {}).get('src', '')}]")
        else:
            out.append(inline(n.get("content", [])))
    return "".join(out)


def block(n: dict, depth: int, lines: list[str]) -> None:
    t = n.get("type")
    if t == "heading":
        lines += ["", "#" * n["attrs"].get("level", 2) + " " + inline(n.get("content", [])).strip(), ""]
    elif t == "paragraph":
        s = inline(n.get("content", [])).strip()
        if s:
            lines.append(("  " * depth) + s if depth else s)
            if not depth:
                lines.append("")
    elif t in ("bulletList", "orderedList"):
        for i, li in enumerate(n.get("content", []), 1):
            mark = "- " if t == "bulletList" else f"{i}. "
            kids = li.get("content", [])
            first = kids[0] if kids and kids[0].get("type") == "paragraph" else None
            lines.append("  " * depth + mark + (inline(first.get("content", [])).strip() if first else ""))
            for k in kids[1 if first else 0:]:
                block(k, depth + 1, lines)
        if not depth:
            lines.append("")
    elif t == "spoiler":
        title = (n.get("attrs") or {}).get("title") or ""
        lines.append("  " * depth + f"[spoiler: {title}]".replace(": ]", "]"))
        for k in n.get("content", []):
            block(k, depth, lines)
        lines.append("  " * depth + "[/spoiler]")
    elif t == "image":
        lines.append("  " * depth + inline([n]))
    else:
        for k in n.get("content", []):
            block(k, depth, lines)


def render(post: dict, fetched: str) -> str:
    lines = [
        f"Title: {post['title']}",
        f"Source: {POST_URL.format(post['id'])}",
        f"Posted: {post['createTime']} by {post['author']['name']}",
        f"Fetched: {fetched} (tools/official_notes.py, site JSON API)",
        "",
    ]
    block(post["content"], 0, lines)
    text = "\n".join(lines)
    while "\n\n\n" in text:
        text = text.replace("\n\n\n", "\n\n")
    return text.strip() + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    f = sub.add_parser("fetch")
    f.add_argument("ids", nargs="+", type=int)
    f.add_argument("--out", required=True, type=Path)
    a = ap.parse_args()
    if a.cmd == "list":
        for p in list_posts():
            print(p["id"], p["createTime"][:16], p["author"]["name"], "|", p["title"])
        return 0
    a.out.mkdir(parents=True, exist_ok=True)
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    for i in a.ids:
        post = get_json(f"{API}/{i}")["data"]
        (a.out / f"{i}.txt").write_text(render(post, now), encoding="utf-8")
        print(i, post["title"])
        time.sleep(1)
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
