-- What a set of rare gear is like for its money: how many modifiers an item has and how good each is. Part of db/game.sqlite (tools/db.py). These rows are
-- the source: change them here and nowhere else. tools/make_gear.py reads them, so that a draft wears what people wear and not the best of everything.
-- Counted on 2027-01-02 from saved trade listings in divines with the tier of every modifier (15,000 rares) and the rares of the top of the ladder (263).

CREATE TABLE "gear_grade" (
  "id" TEXT PRIMARY KEY,
  "says" TEXT NOT NULL,
  "asks_from" REAL, "asks_to" REAL,              -- divines one such rare asks; a rune of the set costs no more than asks_to
  "best_ring" INTEGER NOT NULL CHECK ("best_ring" IN (0, 1)),   -- 1: one ring, and Kalandra's Touch copies it
  "basis" TEXT NOT NULL CHECK ("basis" IN ('measured', 'estimate')),
  "why" TEXT NOT NULL,
  "game_version" TEXT NOT NULL
);

-- One row for each modifier an item may have: how near the best tier this item level allows its n-th best one is (1 is the best).
CREATE TABLE "gear_grade_line" (
  "grade" TEXT NOT NULL REFERENCES "gear_grade"("id"),
  "n" INTEGER NOT NULL,
  "tier" INTEGER NOT NULL,
  PRIMARY KEY ("grade", "n")
);

INSERT INTO "gear_grade" VALUES
  ('found', 'what a character finds or a vendor sells on the way up', 0, 1, 0, 'estimate', 'Four modifiers as gear_search.py --campaign has them; nobody counted what such gear holds', '1.0.1'),
  ('plain', 'one to three divines a piece', 1, 3, 0, 'measured', '2,470 listings: 4.5 modifiers, 35% of them the best tier, 27% the second, 16% the third', '1.0.1'),
  ('good', 'eight to fifty divines a piece', 8, 50, 0, 'measured', '5,470 listings: 5.3 modifiers, 40% of them the best tier, 26% the second, 15% the third', '1.0.1'),
  ('rich', 'fifty to four hundred divines a piece, about half a mirror for a set', 50, 400, 1, 'measured', '4,923 listings: 5.9 modifiers, 48% of them the best tier, 25% the second, 14% the third', '1.0.1'),
  ('top', 'what the three best of each ladder wear', NULL, NULL, 1, 'measured', '263 rares: 59% of the lines are the best tier, 22% the second, 11% the third', '1.0.1'),
  ('best', 'the best tier of everything, which nobody has', NULL, NULL, 1, 'estimate', 'The ceiling, to see how far a build could go', '1.0.1');

INSERT INTO "gear_grade_line" VALUES
  ('found', 1, 1), ('found', 2, 2), ('found', 3, 2), ('found', 4, 3),
  ('plain', 1, 1), ('plain', 2, 2), ('plain', 3, 3), ('plain', 4, 4),
  ('good', 1, 1), ('good', 2, 1), ('good', 3, 2), ('good', 4, 3), ('good', 5, 4),
  ('rich', 1, 1), ('rich', 2, 1), ('rich', 3, 1), ('rich', 4, 2), ('rich', 5, 2), ('rich', 6, 4),
  ('top', 1, 1), ('top', 2, 1), ('top', 3, 1), ('top', 4, 1), ('top', 5, 2), ('top', 6, 3),
  ('best', 1, 1), ('best', 2, 1), ('best', 3, 1), ('best', 4, 1), ('best', 5, 1), ('best', 6, 1);
