#!/usr/bin/env python3
"""tools/build_data.py: which builds reach the builds page, what it says of their final check, and that task.py survives it."""
import base64
import contextlib
import io
import json
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build_data as bd  # noqa: E402
import task  # noqa: E402


class BuildData(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name) / "build-gallery"
        self.home.mkdir()
        self.enterContext(mock.patch.object(bd, "folder", lambda: self.home))

    def dev(self, name: str) -> Path:
        path = self.home.parent / "builds" / "Monk" / name / f"{name} - dev.xml"
        path.parent.mkdir(parents=True)
        path.write_text("<x/>", encoding="utf-8")
        return path

    def gallery(self, **more) -> None:
        (self.home / "gallery.json").write_text(json.dumps({"builds": [], **more}), encoding="utf-8")

    def refresh(self, *a) -> list[str]:
        made = mock.Mock(side_effect=lambda e, *_: ({"id": e["id"], "name": e["name"]}, {"build": e}, {"t": {"n": [], "e": []}}))
        with mock.patch.object(bd, "make", made), mock.patch.object(bd.bv, "read_file"):
            return bd.refresh(*a, art=False)

    def index(self) -> list[str]:
        return [b["id"] for b in json.loads((self.home / "data" / "index.json").read_text(encoding="utf-8"))["builds"]]

    def test_a_new_dev_file_shows_by_itself_and_only_changes_are_written_again(self):
        first, _ = self.dev("Palm Monk"), self.dev("Kick Monk")
        self.gallery()
        self.assertEqual(self.refresh(), ["kick-monk", "palm-monk"])
        self.assertEqual(self.refresh(), [])
        first.write_text("<y/>", encoding="utf-8")
        self.assertEqual(self.refresh(first), ["palm-monk"])
        self.assertEqual(self.index(), ["kick-monk", "palm-monk"])

    def test_a_file_an_entry_names_or_leaves_out_isnt_added_twice(self):
        self.dev("Palm Monk"), self.dev("Kick Monk")
        named = {"id": "palm", "name": "Palm", "files": [{"path": "../builds/Monk/Palm Monk/Palm Monk - dev.xml"}]}
        self.gallery(builds=[named], leave_out={"../builds/Monk/Kick Monk/Kick Monk - dev.xml": "only a test"})
        self.assertEqual(self.refresh(), ["palm"])

    def test_a_build_without_a_check_is_shown_as_unchecked(self):
        got = bd.state(self.dev("Palm Monk"))
        self.assertEqual((got["state"], got["why"]), ("unchecked", "it hasn't been through the final check"))

    def test_typed_facts_become_numbers(self):
        self.assertEqual([bd.amount(t) for t in ("25.1M, estimate", "40k", "10.3 m/s", None)], [25.1e6, 40000, 10.3, None])

    def test_what_a_build_leans_on_is_told_for_a_player_with_both_numbers(self):
        typed = {"id": "custom-modifier:140-more-damage@end", "loadout": "End", "rests": {"dps": -0.5}, "what": "typed into PoB by hand, not from the build: 140% more Damage; without it DPS is -50%"}
        shock = {"id": "condition:conditionenemyshocked@end", "loadout": "End", "rests": {"dps": -0.2}, "what": "'Is the enemy Shocked' is set to true; without it DPS is -20%"}
        other = {**typed, "loadout": "Start"}
        for own, about in ({}, "Path of Building leaves out"), ({"custom-modifier:140-more-damage": {"about": "Every bolt hits.", "without": 3e6}}, "Every bolt hits."):
            check = bd.for_version({"rests": [bd.lean(f, own) for f in (shock, typed, other)]}, "End", 10e6, True)
            self.assertEqual([r["kind"] for r in check["rests"]], ["open", "upkeep"])
            self.assertIn(about, check["rests"][0]["about"])
            self.assertNotRegex(json.dumps(check), r"typed|by hand|set to|DPS is")
            self.assertEqual(bd.lowest(check, 10e6, None)[0], 3e6 if own else 5e6)
        self.assertEqual(bd.failure({"id": "mana:life@end"}), "Life runs out during a long fight.")

    def test_the_files_to_take_away_unpack_to_what_they_were(self):
        path = self.dev("Palm Monk")
        path.with_name("Palm Monk.build").write_text("{}", encoding="utf-8")
        got = bd.takeaway({"files": [{"path": str(path)}]}, self.home)
        self.assertEqual([(f["kind"], zlib.decompress(base64.urlsafe_b64decode(f["code"])).decode()) for f in got], [("pob", "<x/>"), ("game", "{}")])

    def test_no_page_means_nothing_to_do(self):
        self.assertEqual(self.refresh(), [])

    def test_a_page_that_cant_be_written_never_fails_the_final_check(self):
        said = io.StringIO()
        with mock.patch.object(bd, "refresh", side_effect=RuntimeError("full")), contextlib.redirect_stderr(said):
            task.show_build(Path("x.xml"))
        self.assertIn("old numbers", said.getvalue())


if __name__ == "__main__":
    unittest.main()
