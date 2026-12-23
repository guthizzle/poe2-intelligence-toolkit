"""Tiny HTML tree for scraping, stdlib only (html.parser).

parse(text) -> Node. Node has tag, attrs, children (Nodes and str), and
helpers: find_all(pred), find(pred), text(), cls (set of classes).
Not a full HTML5 parser: void tags are closed at once and stray end tags
close the nearest matching open tag.
"""
from __future__ import annotations

from html.parser import HTMLParser

IMPLIED = {
    "td": ({"td", "th"}, {"tr", "table"}),
    "th": ({"td", "th"}, {"tr", "table"}),
    "tr": ({"tr"}, {"table", "tbody", "thead"}),
    "li": ({"li"}, {"ul", "ol"}),
}
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


class Node:
    __slots__ = ("tag", "attrs", "children", "parent")

    def __init__(self, tag: str, attrs: dict[str, str], parent: "Node | None" = None):
        self.tag, self.attrs, self.children, self.parent = tag, attrs, [], parent

    @property
    def cls(self) -> set[str]:
        return set((self.attrs.get("class") or "").split())

    def iter(self):
        for c in self.children:
            if isinstance(c, Node):
                yield c
                yield from c.iter()

    def find_all(self, pred) -> list["Node"]:
        return [n for n in self.iter() if pred(n)]

    def find(self, pred) -> "Node | None":
        return next((n for n in self.iter() if pred(n)), None)

    def elements(self) -> list["Node"]:
        return [c for c in self.children if isinstance(c, Node)]

    def text(self, lines: bool = False) -> str:
        """Text content. lines=True turns <br> and block ends into newlines."""
        out: list[str] = []

        def walk(n: Node) -> None:
            for c in n.children:
                if isinstance(c, str):
                    out.append(c)
                elif c.tag in ("script", "style"):
                    continue
                elif c.tag == "br":
                    out.append("\n" if lines else " ")
                else:
                    walk(c)
                    if lines and c.tag in ("div", "li", "p", "tr"):
                        out.append("\n")

        walk(self)
        raw = "".join(out)
        if lines:
            return "\n".join(" ".join(l.split()) for l in raw.split("\n") if l.strip())
        return " ".join(raw.split())


class _Builder(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("#root", {})
        self.cur = self.root

    def handle_starttag(self, tag, attrs):
        # Implied end tags (poe2db omits </td>, </th>, </tr>).
        if tag in IMPLIED:
            group, boundary = IMPLIED[tag]
            n = self.cur
            while n is not None and n.tag not in boundary:
                if n.tag in group:
                    self.cur = n.parent
                    break
                n = n.parent
        n = Node(tag, {k: (v or "") for k, v in attrs}, self.cur)
        self.cur.children.append(n)
        if tag not in VOID:
            self.cur = n

    def handle_startendtag(self, tag, attrs):
        self.cur.children.append(Node(tag, {k: (v or "") for k, v in attrs}, self.cur))

    def handle_endtag(self, tag):
        n = self.cur
        while n is not None and n.tag != tag:
            n = n.parent
        if n is not None and n.parent is not None:
            self.cur = n.parent

    def handle_data(self, data):
        self.cur.children.append(data)


def parse(text: str) -> Node:
    b = _Builder()
    b.feed(text)
    b.close()
    return b.root
