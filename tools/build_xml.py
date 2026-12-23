"""Read and write Path of Building files as XML without losing line breaks. Imported by the tools that write build files.

PoB writes a line break inside an attribute as it is, such as the choice made for a campaign reward. An XML parser turns that
into a space, and Python writes one as "&#10;", which PoB drops. Either way PoB no longer knows the setting. `parse` and
`write` carry line breaks through unchanged.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path

HELD = {"\n": "\ue00a", "\r": "\ue00d", "\t": "\ue009"}  # letters no build file has, standing in while ElementTree has it
HOLD, RELEASE = str.maketrans(HELD), str.maketrans({v: k for k, v in HELD.items()})
TAG = re.compile(r"<[A-Za-z][^<>]*>")
VALUE = re.compile(r"=(\"[^\"]*\"|'[^']*')")


def parse(path: str | Path) -> ET.ElementTree:
    text = Path(path).read_bytes().decode("utf-8")
    held = TAG.sub(lambda tag: VALUE.sub(lambda v: v[0].translate(HOLD), tag[0]), text)
    root = ET.fromstring(held)
    for node in root.iter():
        for k, v in node.attrib.items():
            node.attrib[k] = v.translate(RELEASE)
    return ET.ElementTree(root)


def text_of(tree: ET.ElementTree) -> str:
    for node in tree.iter():
        for k, v in node.attrib.items():
            node.attrib[k] = v.translate(HOLD)
    try:
        return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(tree.getroot(), encoding="unicode").translate(RELEASE)
    finally:
        for node in tree.iter():
            for k, v in node.attrib.items():
                node.attrib[k] = v.translate(RELEASE)


def write(tree: ET.ElementTree, path: str | Path, new: bool = False) -> None:
    """Write the build. new=True refuses a file that is there already."""
    with Path(path).open("xb" if new else "wb") as f:
        f.write(text_of(tree).encode("utf-8"))
