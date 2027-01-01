"""First-run setup on made-up Path of Building files: what each reader takes, leaves out and refuses."""
from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import get  # noqa: E402
import paths  # noqa: E402
import pob_items_capture as items  # noqa: E402
import pob_uniques_capture as uniques  # noqa: E402
import setup_toolkit  # noqa: E402

BASES = '''
itemBases["Made/Up/Ring"] = {
	name = "Tin Ring",
	type = "Ring",
	tags = { default = true, ring = true, genesis_tree_caster = true, },
	implicit = "+(1-2) to maximum Life",
	req = { level = 8, },
}
itemBases["Made/Up/Shield"] = {
	name = "Tin Targe",
	type = "Shield",
	tags = { default = true, targe = true, },
	armour = { Armour = 5, BlockChance = 20, },
	req = { },
}
'''
UNIQUE = '''Tin Crown
Version: Pre 0.2.0
Version: Pre 1.0.0
Version: Current
{version:1,2}Old Hat
{version:3}New Hat
League: Dawn of the Hunt
Requires Level 52
Implicits: 1
{tags:life}+(5-10) to maximum Life
{version:1}(1-2)% increased Damage
{version:3}(-3-3)% increased Damage
'''


class ItemReader(unittest.TestCase):
    def test_reads_every_base(self):
        got = items.item_bases(BASES)
        self.assertEqual([b["name"] for b in got.values()], ["Tin Ring", "Tin Targe"])

    def test_refuses_a_changed_file_shape(self):
        with self.assertRaises(SystemExit):
            items.item_bases(BASES + 'itemBases["Made/Up/New"] = makeBase("x")\n')

    def test_shield_kind_comes_from_tags(self):
        got = items.item_bases(BASES)["Made/Up/Shield"]
        self.assertEqual(items.class_of(got), ("Targe", "Targes"))
        self.assertEqual(items.properties(got), {"armour": {"min": 5, "max": 5}, "block": 20})

    def test_types_since_pob_0_28(self):
        for kind, want in (("Buckler", "Bucklers"), ("Targe", "Targes"), ("Crest Shield", "Crest Shields"), ("Tower Shield", "Tower Shields"),
                           ("Quarterstaff", "Quarterstaves"), ("Staff", "Staves")):
            self.assertEqual(items.class_of({"type": kind, "tags": {}})[1], want)
        self.assertEqual([items.fits(t, {"type": "Quarterstaff", "weapon": {"Range": 1}}) for t in ("caster", "weapon", "quarterstaff")], [False, True, True])
        self.assertTrue(items.fits("shield", {"type": "Targe"}))

    def test_rune_targets(self):
        staff, quarterstaff, bow = {"type": "Staff", "weapon": {}}, {"type": "Staff", "subType": "Warstaff", "weapon": {"Range": 1}}, {"type": "Bow", "weapon": {"Range": 1}}
        self.assertEqual([items.fits("caster", b) for b in (staff, quarterstaff, bow)], [True, False, False])
        self.assertEqual([items.fits("weapon", b) for b in (staff, quarterstaff, bow)], [False, True, True])
        self.assertTrue(items.fits("body armour", {"type": "Body Armour"}))

    def test_base_without_numbers_has_no_damage(self):
        self.assertEqual(items.properties({"weapon": {}}), {})


class UniqueReader(unittest.TestCase):
    def test_keeps_only_what_drops_now(self):
        got = uniques.page(UNIQUE, {"Old Hat", "New Hat"})
        self.assertEqual((got["name"], got["base_type"], got["league"]), ("Tin Crown", "New Hat", "Dawn of the Hunt"))
        self.assertEqual([m["text"] for m in got["implicit"]], ["+(5—10) to maximum Life"])
        self.assertEqual([m["text"] for m in got["explicit"]], ["(-3—3)% increased Damage"])
        self.assertTrue(got["changed_in_1_0"])
        self.assertEqual(got["level"], 52, "its own level, not only its base's")

    def test_refuses_a_unique_without_a_base(self):
        with self.assertRaises(SystemExit):
            uniques.page(UNIQUE, {"Some Other Hat"})


class PrivateFolder(unittest.TestCase):
    def folder(self, env: dict, local: dict | None = None) -> Path:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            if local is not None:
                (root / "local").mkdir()
                (root / "local" / "paths.json").write_text(json.dumps(local), encoding="utf-8")
            clean = {k: v for k, v in os.environ.items() if k != "POE2_DATA_DIR"}
            with mock.patch.object(paths, "ROOT", root), mock.patch.dict(os.environ, {**clean, **env}, clear=True):
                got = paths.data_dir()
            return got.relative_to(root) if got.is_relative_to(root) else got

    def test_order_is_variable_then_file_then_workspace(self):
        full = str(Path(tempfile.gettempdir()).resolve() / "made-up-a")
        other = str(Path(tempfile.gettempdir()).resolve() / "made-up-b")
        self.assertEqual(self.folder({"POE2_DATA_DIR": full}, {"data_dir": other}), Path(full))
        self.assertEqual(self.folder({}, {"data_dir": other}), Path(other))
        self.assertEqual(self.folder({}, {"pob_builds_dir": other}), Path("workspace"))
        self.assertEqual(self.folder({}), Path("workspace"))

    def test_refuses_a_relative_folder(self):
        with self.assertRaises(SystemExit):
            self.folder({"POE2_DATA_DIR": "somewhere"})


class Setup(unittest.TestCase):
    def check(self, root: Path) -> list[str]:
        env = {**os.environ, "POE2_DATA_DIR": str(root / "private")}
        with mock.patch.object(setup_toolkit, "ROOT", root), mock.patch.dict(os.environ, env), \
                mock.patch.object(setup_toolkit.pob_sync, "ready", lambda: True), contextlib.redirect_stdout(io.StringIO()):
            return setup_toolkit.check()

    def test_empty_copy_is_not_ready(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = "\n".join(self.check(Path(tmp)))
        for name in ({*setup_toolkit.TABLES} - ({"conditions"} if os.name == "nt" else set())) | {"filters.json", "private data folder"}:      # Windows can't make that table
            self.assertIn(name, bad)

    def test_full_copy_is_ready_and_a_short_table_is_not(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for rel, least in setup_toolkit.TABLES.values():
                path = root / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                line = {".jsonl": '{"a": 1}\n', ".md": "| [a](a.md) |\n"}.get(path.suffix, "a\n")
                path.write_text(line * (least + 1), encoding="utf-8")
            (root / "data" / "trade" / "filters.json").write_text("{}", encoding="utf-8")
            for name in setup_toolkit.PRIVATE:
                (root / "private" / name).mkdir(parents=True)
            self.assertEqual(self.check(root), [])
            (root / "data" / "uniques" / "uniques.jsonl").write_text('{"a": 1}\n', encoding="utf-8")
            self.assertEqual(len(self.check(root)), 1)

    def test_saved_tables_replace_built_ones_and_leave_git_and_prices_alone(self):
        with tempfile.TemporaryDirectory() as tmp:
            git = lambda where, *args: subprocess.run(["git", "-C", str(where), *args], check=True, capture_output=True)  # noqa: E731
            own, copies = Path(tmp) / "own", [Path(tmp) / n for n in ("full", "fresh")]
            for c, bases in zip(copies, ("full table", "built table")):
                (c / "data" / "item-bases").mkdir(parents=True)
                (c / "data" / "prices").mkdir()
                (c / ".gitignore").write_text("data/*/*\n!data/*/README.md\nlocal/\n", encoding="utf-8")
                (c / "data" / "item-bases" / "README.md").write_text(f"{c.name} guide", encoding="utf-8")
                (c / "data" / "item-bases" / "bases.jsonl").write_text(bases, encoding="utf-8")
                (c / "data" / "prices" / "p.tsv").write_text(c.name, encoding="utf-8")
                git(c, "init", "-q")
                git(c, "add", ".")
            (copies[1] / "data" / "item-bases" / "stale.md").write_text("only in the built one", encoding="utf-8")
            tables = mock.patch.object(setup_toolkit, "TABLES", {"item bases": ("data/item-bases/bases.jsonl", 1)})
            with mock.patch.dict(os.environ, POE2_DATA_DIR=str(own)), tables, contextlib.redirect_stdout(io.StringIO()) as said:
                with mock.patch.object(setup_toolkit, "ROOT", copies[1]):
                    self.assertFalse(setup_toolkit.unpack_tables())  # none saved yet
                with mock.patch.object(setup_toolkit, "ROOT", copies[0]):
                    setup_toolkit.save_tables()
                with mock.patch.object(setup_toolkit, "ROOT", copies[1]):
                    self.assertTrue(setup_toolkit.unpack_tables())
                    self.assertTrue(setup_toolkit.unpack_tables())
            self.assertIn("ready   your own", said.getvalue())  # the second time there is nothing to do
            here = copies[1] / "data"
            self.assertEqual({p.relative_to(here).as_posix(): p.read_text(encoding="utf-8") for p in here.rglob("*") if p.is_file()},
                             {"item-bases/README.md": "fresh guide", "item-bases/bases.jsonl": "full table", "prices/p.tsv": "fresh"})

    def test_tables_kept_in_git_are_never_built_over(self):
        with mock.patch.object(get, "in_git", lambda name: True), \
                mock.patch.object(get, "tool", side_effect=AssertionError("built over a tracked table")), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            setup_toolkit.build(rebuild=True)
        self.assertEqual(out.getvalue().count("kept"), len(get.KINDS))


if __name__ == "__main__":
    unittest.main()
