-- What this copy and its agents saved: db/records.sqlite, one in every copy, filled by tools/records.py from the files in the
-- private folder (tools/paths.py). The saved files stay the proof; this is for asking questions over all of them. Decision 0031.
-- Every row names the file it was saved in ("save") and its place there ("line"); saved_row holds it whole, as it was saved.
-- One model for every table (decision 0057): what names something elsewhere is a key, a list is a table with a row for each entry, a part hangs on its row. A saved row that looks odd is
-- still kept: a word that names nothing stays beside an empty key, an id nobody knows goes to unmatched_word, and only a row whose parts contradict each other goes without them.

-- The files already read in, so none is skipped or counted twice.
CREATE TABLE "save" (
  "id" TEXT PRIMARY KEY,
  "kind" TEXT NOT NULL,
  "size" INTEGER NOT NULL,
  "changed" INTEGER NOT NULL,
  "sha256" TEXT NOT NULL,
  "rows" INTEGER NOT NULL,
  "read_at" TEXT NOT NULL,
  "gone" INTEGER NOT NULL DEFAULT 0
);

-- Every saved row whole, as its file has it: the proof behind the tables. "line" is its place in the file. All other tables hang on it, so what they say of a row goes when the row goes.
CREATE TABLE "saved_row" (
  "save" TEXT NOT NULL REFERENCES save(id),
  "line" INTEGER NOT NULL,
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
);

-- The ids of the game database (schema/game.sql) that rows here may point at. A key can't reach into another database file, so its ids stand here too: only the
-- ids, copied by tools/records.py whenever the game's tables change. What an id is called and does stays in db/game.sqlite.
-- gone 1: a newer version of the game's tables no longer has it. It stays, so that old rows keep their key.
CREATE TABLE "known_base" (
  "id" TEXT PRIMARY KEY,
  "gone" INTEGER NOT NULL DEFAULT 0
);

-- The ids of `modifier` in the game database, as known_base has those of `item_base`.
CREATE TABLE "known_modifier" (
  "id" TEXT PRIMARY KEY,
  "gone" INTEGER NOT NULL DEFAULT 0
);

-- The same for item_name (bases, uniques, gems, essences, currency).
CREATE TABLE "known_item" (
  "id" TEXT PRIMARY KEY,
  "gone" INTEGER NOT NULL DEFAULT 0
);

-- The same for passive, by name.
CREATE TABLE "known_passive" (
  "id" TEXT PRIMARY KEY,
  "gone" INTEGER NOT NULL DEFAULT 0
);

-- The same for tree_node.
CREATE TABLE "known_node" (
  "id" INTEGER PRIMARY KEY,
  "gone" INTEGER NOT NULL DEFAULT 0
);

-- The same for condition.
CREATE TABLE "known_condition" (
  "id" TEXT PRIMARY KEY,
  "gone" INTEGER NOT NULL DEFAULT 0
);

-- The same for ascendancy.
CREATE TABLE "known_ascendancy" (
  "id" TEXT PRIMARY KEY,
  "gone" INTEGER NOT NULL DEFAULT 0
);

-- The same for area.
CREATE TABLE "known_area" (
  "id" TEXT PRIMARY KEY,
  "gone" INTEGER NOT NULL DEFAULT 0
);

-- The same for monster_name.
CREATE TABLE "known_monster" (
  "id" TEXT PRIMARY KEY,
  "gone" INTEGER NOT NULL DEFAULT 0
);

-- The same for decoration.
CREATE TABLE "known_decoration" (
  "id" TEXT PRIMARY KEY,
  "gone" INTEGER NOT NULL DEFAULT 0
);

-- The same for pool.
CREATE TABLE "known_pool" (
  "id" TEXT PRIMARY KEY,
  "gone" INTEGER NOT NULL DEFAULT 0
);

-- The same for route_stage.
CREATE TABLE "known_stage" (
  "id" INTEGER PRIMARY KEY,
  "gone" INTEGER NOT NULL DEFAULT 0
);

-- What was saved, by id, once each: other rows point here. Several saved rows can be about one thing, as each change to a build is a row; tools/record_keys.py fills these from them.
-- A build, from build.
CREATE TABLE "known_build" (
  "id" TEXT PRIMARY KEY
);

-- A standing rule of the owner, from owner_rule.
CREATE TABLE "known_rule" (
  "id" TEXT PRIMARY KEY
);

-- A verdict, checked combination, PoB correction, measured change or upgrade price, from the ledgers.
CREATE TABLE "known_note" (
  "id" TEXT PRIMARY KEY
);

-- A job of an agent, from job, or a log without a job file.
CREATE TABLE "known_job" (
  "id" TEXT PRIMARY KEY
);

-- A receipt, from receipt and build_receipt.
CREATE TABLE "known_receipt" (
  "id" TEXT PRIMARY KEY
);

-- A craft, from craft_run.
CREATE TABLE "known_craft" (
  "id" TEXT PRIMARY KEY
);

-- One run of the route finder, from craft_run.
CREATE TABLE "known_craft_run" (
  "id" TEXT PRIMARY KEY
);

-- A bone reveal, from bone_reveal.
CREATE TABLE "known_reveal" (
  "id" TEXT PRIMARY KEY
);

-- A crafting roll, from craft_roll.
CREATE TABLE "known_roll" (
  "id" TEXT PRIMARY KEY
);

-- A real try at a craft, from craft_try and craft_roll.
CREATE TABLE "known_try" (
  "id" TEXT PRIMARY KEY
);

-- A boss fight, from boss_fight.
CREATE TABLE "known_fight" (
  "id" TEXT PRIMARY KEY
);

-- An item on the trade site, by the site's id, from every look at a listing, sale or mark.
CREATE TABLE "known_trade_item" (
  "id" TEXT PRIMARY KEY
);

-- An item the owner has or had, from owned_item.
CREATE TABLE "known_owned" (
  "id" TEXT PRIMARY KEY
);

-- A page or group of the app, from app_menu.
CREATE TABLE "known_page" (
  "id" TEXT PRIMARY KEY
);

-- A PoB file, by its path in the private folder, from build_file and build_receipt.
CREATE TABLE "known_file" (
  "id" TEXT PRIMARY KEY
);

-- The game's tables and matching rules (tools/item_links.py) the keys here were last matched with. When they change, every saved row is matched again.
CREATE TABLE "matched_with" (
  "game" TEXT PRIMARY KEY
);

-- Words that should name something of the game and couldn't be matched, and why. The row they stand in is kept, with an empty key. Nothing is put on a near match.
CREATE TABLE "unmatched_word" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "table_name" TEXT NOT NULL,
  "column_name" TEXT NOT NULL,
  "text" TEXT NOT NULL,
  "why" TEXT NOT NULL,
  "id" INTEGER PRIMARY KEY,
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);
CREATE INDEX "unmatched_word_row" ON "unmatched_word" ("save", "line");
CREATE INDEX "unmatched_word_table" ON "unmatched_word" ("table_name", "column_name", "why");

-- Saved rows that were changed or vanished after they were read in. A row that vanished stays in its table.
CREATE TABLE "lost" (
  "n" INTEGER PRIMARY KEY,
  "save" TEXT NOT NULL REFERENCES save(id),
  "kind" TEXT NOT NULL,
  "key" TEXT NOT NULL,
  "what" TEXT NOT NULL,
  "before" TEXT NOT NULL,
  "after" TEXT,
  "noticed_at" TEXT NOT NULL,
  "accepted" TEXT
);

-- Which private folder this database was filled from.
CREATE TABLE "filled_from" (
  "folder" TEXT PRIMARY KEY
);

-- poe.ninja's price of everything, at one moment.
CREATE TABLE "price" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "taken_at" TEXT,
  "league" TEXT,
  "game_version" TEXT,
  "page" TEXT,
  "name" TEXT,
  "base" TEXT,
  "variant" TEXT,
  "corrupted" TEXT,
  "divine" REAL,
  "listings" INTEGER,
  "volume_divine" REAL,
  "change_7d" REAL,
  "base_id" TEXT REFERENCES known_base(id),
  "item_name" TEXT REFERENCES known_item(id),
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);
CREATE INDEX "price_name" ON "price" ("name" COLLATE NOCASE);

-- Daily prices from before the first snapshot, from poe.ninja's own history.
CREATE TABLE "old_price" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "time" TEXT,
  "thing" TEXT,
  "divine" REAL,
  "traded" REAL,
  "league" TEXT,
  "item_name" TEXT REFERENCES known_item(id),
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);
CREATE INDEX "old_price_thing" ON "old_price" ("thing" COLLATE NOCASE);

-- Prices read one by one: what the official exchange sold for, what a search asked, sales of your own.
CREATE TABLE "sale" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "time" TEXT,
  "thing" TEXT,
  "status" TEXT,
  "price" TEXT,
  "listed" INTEGER,
  "sample" INTEGER,
  "league" TEXT,
  "origin" TEXT,
  "note" TEXT,
  "item_name" TEXT REFERENCES known_item(id),
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);
CREATE INDEX "sale_thing" ON "sale" ("thing" COLLATE NOCASE);

-- Asks and listings marked as your own, which no valuation counts.
CREATE TABLE "own_mark" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "time" TEXT,
  "thing" TEXT,
  "ask" TEXT,
  "listing_id" TEXT REFERENCES known_trade_item(id) DEFERRABLE INITIALLY DEFERRED,
  "note" TEXT,
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);
CREATE INDEX "own_mark_listing_id" ON "own_mark" ("listing_id");

-- The owner's own listings, as searches for them saw them (tools/money.py). What the owner asks is no evidence of what others ask.
CREATE TABLE "own_listing" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "listing_id" TEXT REFERENCES known_trade_item(id) DEFERRABLE INITIALLY DEFERRED,
  "base" TEXT,
  "first_at" TEXT,
  "seen_at" TEXT,
  "base_id" TEXT REFERENCES known_base(id),
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);
CREATE INDEX "own_listing_listing_id" ON "own_listing" ("listing_id");

-- The same listings with every price they had: tools/price_error.py learns from what sold, and from what stood unsold at which price. stats and lines as the search gave them.
CREATE TABLE "own_price" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "listing_id" TEXT REFERENCES known_trade_item(id) DEFERRABLE INITIALLY DEFERRED,
  "base" TEXT,
  "stats" TEXT,
  "base_id" TEXT REFERENCES known_base(id),
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);
CREATE INDEX "own_price_listing_id" ON "own_price" ("listing_id");

-- The first and the last look at each price of such a listing. since: when that price was set.
CREATE TABLE "own_price_look" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "listing_id" TEXT NOT NULL REFERENCES known_trade_item(id) DEFERRABLE INITIALLY DEFERRED,
  "at" TEXT NOT NULL,
  "price_amount" REAL,
  "price_unit" TEXT,
  "since" TEXT,
  PRIMARY KEY ("save", "line", "at"),
  FOREIGN KEY ("save", "line") REFERENCES own_price("save", "line") ON DELETE CASCADE
);

-- What the owner has for sale by the last read of their listings (tools/my_listings.py check), at its present price. id: the page's own, since the notes of a read have no listing id.
CREATE TABLE "own_offer" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "name" TEXT,
  "base" TEXT,
  "ilvl" INTEGER,
  "stats" TEXT,
  "price_amount" REAL,
  "price_unit" TEXT,
  "since" TEXT,
  "read_at" TEXT,
  "base_id" TEXT REFERENCES known_base(id),
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);

-- What an item sells for within a day as a share of our price, learned anew after every read of the owner's listings (tools/price_error.py; tools/quick_sale.py uses the
-- newest). share, slope, half, least and greatest are logs of a factor: share at the middle price, slope per log of the price, half: how far half of all items stay within.
-- items: what it was learned from. dearest: our price of the dearest of them, none when there were too few to learn from.
CREATE TABLE "price_error" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "at" TEXT,
  "items" INTEGER,
  "dearest" REAL,
  "share" REAL,
  "slope" REAL,
  "half" REAL,
  "least" REAL,
  "greatest" REAL,
  "top_at" TEXT,
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);

-- What a kind of item adds to that log, and with a stat what a line on that kind adds.
CREATE TABLE "price_error_part" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "n" INTEGER NOT NULL,
  "kind" TEXT NOT NULL,
  "stat" TEXT,
  "adds" REAL NOT NULL,
  PRIMARY KEY ("save", "line", "n"),
  FOREIGN KEY ("save", "line") REFERENCES price_error("save", "line") ON DELETE CASCADE
);

-- What the currency exchange takes in gold for one of an item that is bought there (poe2db's list, S-0575), each time it was read.
CREATE TABLE "exchange_fee" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "at" TEXT,
  "item" TEXT,
  "gold" INTEGER,
  "item_name" TEXT REFERENCES known_item(id),
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);
CREATE INDEX "exchange_fee_item_name" ON "exchange_fee" ("item_name");

-- What a craft's price table said about an item of the owner's before anyone knew what it would bring (tools/craft_search.py).
CREATE TABLE "craft_said" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT REFERENCES known_trade_item(id) DEFERRABLE INITIALLY DEFERRED,
  "at" TEXT,
  "craft" TEXT,
  "base" TEXT,
  "row" TEXT,
  "list_div" REAL,
  "base_id" TEXT REFERENCES known_base(id),
  "craft_id" TEXT REFERENCES known_craft(id),
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);

-- Each look at a rare for sale: listed, still there, or gone. A price is what its seller asks; gone is never called sold. No seller names, ever. base: the name as saved.
-- Its lines are in listing_mod, its other numbers in listing_stat. What such listings ask now: tools/asking_prices.py. What a modifier is worth: tools/market_report.py.
CREATE TABLE "listing_seen" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "listing_id" TEXT REFERENCES known_trade_item(id) DEFERRABLE INITIALLY DEFERRED,
  "time" TEXT,
  "state" TEXT,
  "search" TEXT,
  "price" TEXT,
  "listed_at" TEXT,
  "base" TEXT,
  "item_level" INTEGER,
  "league" TEXT,
  "origin" TEXT,
  "price_amount" REAL,
  "price_unit" TEXT,
  "unique_name" TEXT,
  "base_id" TEXT REFERENCES known_base(id),
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);
CREATE INDEX "listing_seen_listing_id" ON "listing_seen" ("listing_id", "time");
CREATE INDEX "listing_seen_base_id" ON "listing_seen" ("base_id", "league", "time");
CREATE INDEX "listing_seen_base" ON "listing_seen" ("base" COLLATE NOCASE) WHERE "base_id" IS NULL;

-- What a look said of the item besides its lines: pdps, edps, es, quality, sockets, corrupted (1 or 0). cheapest, cap and floor say which part of the market the search read.
CREATE TABLE "listing_stat" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "name" TEXT NOT NULL,
  "value" REAL,
  PRIMARY KEY ("save", "line", "name"),
  FOREIGN KEY ("save", "line") REFERENCES listing_seen("save", "line") ON DELETE CASCADE
);

-- Each line of a look at a listing, with the modifier of the game behind it.
-- kind: own, fractured, desecrated, crafted, implicit, enchant or rune. side and tier are the trade site's (tier 1 is the best). stat: the words with # for numbers, value and
-- value_2 its numbers. came_from: how this base can have it (tools/item_links.py, WAYS). in_range 0: the number is above what the tier gives, raised by a catalyst or sanctifying.
-- Lines of one modifier share its id. No modifier_id: a rune's or an unknown line; `unmatched_word` says why for the second.
CREATE TABLE "listing_mod" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "n" INTEGER NOT NULL,
  "kind" TEXT NOT NULL,
  "side" TEXT,
  "tier" INTEGER,
  "text" TEXT NOT NULL,
  "stat" TEXT NOT NULL,
  "value" REAL,
  "value_2" REAL,
  "modifier_id" TEXT REFERENCES known_modifier(id),
  "came_from" TEXT,
  "in_range" INTEGER,
  PRIMARY KEY ("save", "line", "n"),
  FOREIGN KEY ("save", "line") REFERENCES listing_seen("save", "line") ON DELETE CASCADE
);
CREATE INDEX "listing_mod_modifier_id" ON "listing_mod" ("modifier_id", "value");
CREATE INDEX "listing_mod_stat" ON "listing_mod" ("stat", "value");

-- Every map the owner ran, timed from the log file the game writes. Seconds are inside it, away is time in town or hideout before going back in.
CREATE TABLE "map_run" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "started_at" TEXT,
  "ended_at" TEXT,
  "area" TEXT,
  "code" TEXT,
  "kind" TEXT,
  "level" INTEGER,
  "character" TEXT,
  "ascendancy" TEXT,
  "character_level" INTEGER,
  "seconds" INTEGER,
  "away" INTEGER,
  "visits" INTEGER,
  "deaths" INTEGER,
  "game_version" TEXT,
  "area_id" TEXT REFERENCES known_area(id),
  "ascendancy_id" TEXT REFERENCES known_ascendancy(id),
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);
CREATE INDEX "map_run_id" ON "map_run" ("id" COLLATE NOCASE);

-- The other areas entered during a map, in their order.
CREATE TABLE "map_side_area" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "n" INTEGER NOT NULL,
  "area" TEXT NOT NULL,
  "area_id" TEXT REFERENCES known_area(id),
  PRIMARY KEY ("save", "line", "n"),
  FOREIGN KEY ("save", "line") REFERENCES map_run("save", "line") ON DELETE CASCADE
);

-- The three options the Well of Souls offered each time the owner revealed a bone's line, read off the screen (tools/reveals.py). `sure` is no when read once.
CREATE TABLE "bone_reveal" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "revealed_at" TEXT,
  "option_1" TEXT,
  "option_2" TEXT,
  "option_3" TEXT,
  "item" TEXT,
  "reads" INTEGER,
  "sure" TEXT,
  "game_version" TEXT,
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);
CREATE INDEX "bone_reveal_id" ON "bone_reveal" ("id" COLLATE NOCASE);

-- Which of a reveal's three options the owner took: the line the item's own text showed afterwards. No row: it wasn't seen again.
CREATE TABLE "bone_pick" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "reveal_id" TEXT REFERENCES known_reveal(id) DEFERRABLE INITIALLY DEFERRED,
  "picked" TEXT,
  "seen_at" TEXT,
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);
CREATE INDEX "bone_pick_reveal" ON "bone_pick" ("reveal_id");

-- One step of a craft, read off the screen while the owner crafts (tools/roll_reader.py). tools/crafts.py puts them together to whole crafts, tools/rolls.py counts the orbs' rolls.
-- `step`: transmute, augment, regal, alchemy, exalt, chaos (one line for another, also by an essence or alloy), annul, bone, reveal, reforge (a forgemark became a modifier), values, corrupt or lock (Hinekora's Lock).
-- `before` and `after`: every line of the item. `sure` is yes when the item level, every line, and the orb are known and it was one use: only those count. `uses`: how many of the currency
-- went into the row, `uses_how`: counted off its stack, or at least so many. `currency_how` is
-- seen, or worked out from the last material looked at. `side` is filled when only one side was open. `unread` holds lines no modifier explained.
-- `attempt_id` is the same in every step of one item's craft; the row of craft_try with that id, if there is one, says what it earned.
CREATE TABLE "craft_roll" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "at" TEXT,
  "base" TEXT,
  "item_level" INTEGER,
  "rarity_before" TEXT,
  "currency" TEXT,
  "currency_how" TEXT,
  "uses" INTEGER,
  "uses_how" TEXT,
  "side" TEXT,
  "rarity_after" TEXT,
  "sure" TEXT,
  "source" TEXT,
  "unread" TEXT,
  "attempt_id" TEXT REFERENCES known_try(id) DEFERRABLE INITIALLY DEFERRED,
  "game_version" TEXT,
  "step" TEXT,
  "item_name" TEXT,
  "before" TEXT,
  "after" TEXT,
  "base_id" TEXT REFERENCES known_base(id),
  "currency_name" TEXT REFERENCES known_item(id),
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);
CREATE INDEX "craft_roll_id" ON "craft_roll" ("id");

-- The modifiers of each roll. `part`: before (all it had), landed or removed. `modifier_id` is `modifier`.`id` of the game database.
CREATE TABLE "craft_roll_mod" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "roll_id" TEXT REFERENCES known_roll(id) DEFERRABLE INITIALLY DEFERRED,
  "part" TEXT,
  "modifier_id" TEXT REFERENCES known_modifier(id) DEFERRABLE INITIALLY DEFERRED,
  "side" TEXT,
  "mod_kind" TEXT,
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);
CREATE INDEX "craft_roll_mod_roll" ON "craft_roll_mod" ("roll_id");

-- Omens used up by a step, from the game's own log. Before 30 December 2026: omens only looked at just before it.
CREATE TABLE "craft_roll_omen" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "roll_id" TEXT REFERENCES known_roll(id) DEFERRABLE INITIALLY DEFERRED,
  "omen" TEXT,
  "item_name" TEXT REFERENCES known_item(id),
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);

-- A boss fight of the owner's, read off the screen (tools/boss_reader.py). `hitting`: seconds with at least a fifth of the best damage; `shielded`: seconds left
-- out because the boss had energy shield. `dps` is over the rest, `dps_best` the best five seconds. `boss_life` is worked out from damage and bar.
CREATE TABLE "boss_fight" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "at" TEXT,
  "boss" TEXT,
  "area" TEXT,
  "area_level" INTEGER,
  "character" TEXT,
  "seconds" INTEGER,
  "hitting" INTEGER,
  "shielded" INTEGER,
  "damage" INTEGER,
  "dps" INTEGER,
  "dps_hitting" INTEGER,
  "dps_best" INTEGER,
  "boss_life" INTEGER,
  "life_left" REAL,
  "looks" INTEGER,
  "reads" INTEGER,
  "game_version" TEXT,
  "area_id" TEXT REFERENCES known_area(id),
  "monster_name" TEXT REFERENCES known_monster(id),
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);
CREATE INDEX "boss_fight_id" ON "boss_fight" ("id");

-- What Path of Building said about a fight (tools/boss_kills.py compare): `pob_dps` on that boss's resistances, `real_dps` the game's while hitting.
CREATE TABLE "boss_prediction" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "at" TEXT,
  "fight_id" TEXT REFERENCES known_fight(id) DEFERRABLE INITIALLY DEFERRED,
  "build" TEXT,
  "loadout" TEXT,
  "skill" TEXT,
  "real_dps" INTEGER,
  "pob_dps" INTEGER,
  "game_version" TEXT,
  "build_id" TEXT REFERENCES known_build(id),
  "skill_name" TEXT REFERENCES known_item(id),
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);
CREATE INDEX "boss_prediction_fight" ON "boss_prediction" ("fight_id");

-- Blind picks (tools/blind_pick.py): versions judged without knowing who made each. State waiting, picked (by a judge) or settled (by the numbers alone).
-- `pick` is a label, start (the build as it was) or none. `blind` is 0 when the judge knew something about the makers: `knew` says what.
CREATE TABLE "blind_pick" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "at" TEXT,
  "job" TEXT,
  "loadout" TEXT,
  "life_goal" REAL,
  "state" TEXT,
  "pick" TEXT,
  "why" TEXT,
  "sure" TEXT,
  "knew" TEXT,
  "blind" INTEGER,
  "picked_at" TEXT,
  PRIMARY KEY ("save", "line"),
  UNIQUE ("save", "line", "id"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);

-- Each version of a round. `source` is the tool and its version that made it, empty until the pick is made.
CREATE TABLE "blind_version" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "pick_id" TEXT,
  "label" TEXT,
  "source" TEXT,
  "picked" INTEGER,
  "passives" INTEGER,
  PRIMARY KEY ("save", "line", "label"),
  FOREIGN KEY ("save", "line", "pick_id") REFERENCES blind_pick("save", "line", "id") ON DELETE CASCADE
);
CREATE INDEX "blind_version_pick_id" ON "blind_version" ("pick_id" COLLATE NOCASE);

-- What was measured about a version: damage in each situation, life, speed, each skill.
CREATE TABLE "blind_number" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "pick_id" TEXT,
  "label" TEXT,
  "name" TEXT,
  "value" REAL,
  PRIMARY KEY ("save", "line", "label", "name"),
  FOREIGN KEY ("save", "line", "pick_id") REFERENCES blind_pick("save", "line", "id") ON DELETE CASCADE,
  FOREIGN KEY ("save", "line", "label") REFERENCES blind_version("save", "line", "label") ON DELETE CASCADE
);
CREATE INDEX "blind_number_pick_id" ON "blind_number" ("pick_id" COLLATE NOCASE);

-- Faults of a version, found by the tool itself (by = pack) or by the judge.
CREATE TABLE "blind_fault" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "pick_id" TEXT,
  "label" TEXT,
  "kind" TEXT,
  "text" TEXT,
  "by" TEXT,
  PRIMARY KEY ("save", "line", "label", "kind", "text"),
  FOREIGN KEY ("save", "line", "pick_id") REFERENCES blind_pick("save", "line", "id") ON DELETE CASCADE,
  FOREIGN KEY ("save", "line", "label") REFERENCES blind_version("save", "line", "label") ON DELETE CASCADE
);
CREATE INDEX "blind_fault_pick_id" ON "blind_fault" ("pick_id" COLLATE NOCASE);

-- Hideout decorations the owner has: status owned, in use, gone, or unread where a name couldn't be read. The newest row of a decoration counts.
CREATE TABLE "decoration_owned" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "seen_at" TEXT,
  "decoration_id" TEXT REFERENCES known_decoration(id) DEFERRABLE INITIALLY DEFERRED,
  "name" TEXT,
  "category" TEXT,
  "status" TEXT,
  "note" TEXT,
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);
CREATE INDEX "decoration_owned_id" ON "decoration_owned" ("decoration_id");

-- How big a decoration is in each of its looks, measured on the game's models from its own middle, in the units of a .hideout file. A person is about 18 high.
-- The model faces its own -y.
CREATE TABLE "decoration_size" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "decoration_id" TEXT REFERENCES known_decoration(id) DEFERRABLE INITIALLY DEFERRED,
  "name" TEXT,
  "variation" INTEGER,
  "left" REAL,
  "right" REAL,
  "front" REAL,
  "back" REAL,
  "lowest" REAL,
  "height" REAL,
  "game_version" TEXT,
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);
CREATE INDEX "decoration_size_id" ON "decoration_size" ("decoration_id");

-- Where nobody can walk: triangles (x, y, x2, y2, x3, y3) and circles (x, y, radius).
CREATE TABLE "decoration_shape" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "n" INTEGER NOT NULL,
  "x" REAL NOT NULL,
  "y" REAL NOT NULL,
  "radius" REAL,
  "x2" REAL,
  "y2" REAL,
  "x3" REAL,
  "y3" REAL,
  PRIMARY KEY ("save", "line", "n"),
  FOREIGN KEY ("save", "line") REFERENCES decoration_size("save", "line") ON DELETE CASCADE
);

-- Every decoration placed in a saved hideout layout. A layout is saved whole each time: the rows with its newest saved_at are the layout now.
-- x, y, turn (65536 is once round) and variation are the numbers of a .hideout file. `number` is the place in that file.
CREATE TABLE "hideout_piece" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "saved_at" TEXT,
  "layout" TEXT,
  "hideout" TEXT,
  "hideout_hash" INTEGER,
  "number" INTEGER,
  "decoration_id" TEXT REFERENCES known_decoration(id) DEFERRABLE INITIALLY DEFERRED,
  "name" TEXT,
  "x" INTEGER,
  "y" INTEGER,
  "turn" INTEGER,
  "variation" INTEGER,
  "area_id" TEXT REFERENCES known_area(id),
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);
CREATE INDEX "hideout_piece_layout" ON "hideout_piece" ("layout" COLLATE NOCASE);

-- Every item the owner has or had: copied in game, worn by a saved character, or owned by their word. Builds count each one with state "owned" as free.
-- An item two sources know has two rows: the one that says less has state "same item" and the other's id in same_as.
CREATE TABLE "owned_item" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "name" TEXT,
  "base" TEXT,
  "slot" TEXT,
  "rarity" TEXT,
  "item_class" TEXT,
  "item_level" INTEGER,
  "quality" INTEGER,
  "corrupted" TEXT,
  "mirrored" TEXT,
  "count" INTEGER,
  "state" TEXT,
  "source" TEXT,
  "why" TEXT,
  "list" TEXT,
  "worn_by" TEXT,
  "ascendancy" TEXT,
  "recorded_at" TEXT,
  "gone_at" TEXT,
  "same_as" TEXT REFERENCES known_owned(id) DEFERRABLE INITIALLY DEFERRED,
  "copied_text" TEXT,
  "account" TEXT,
  "base_id" TEXT REFERENCES known_base(id),
  "unique_name" TEXT REFERENCES known_item(id),
  "ascendancy_id" TEXT REFERENCES known_ascendancy(id),
  PRIMARY KEY ("save", "line"),
  UNIQUE ("save", "line", "id"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);
CREATE INDEX "owned_item_id" ON "owned_item" ("id" COLLATE NOCASE);
CREATE INDEX "owned_item_name" ON "owned_item" ("name" COLLATE NOCASE);

-- Each line of an owned item: implicit, enchant, rune, skill, rolled, fractured, desecrated or crafted. `stat` is the line with # for its numbers, `value` and `value_2` the first two of them.
CREATE TABLE "owned_roll" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "item_id" TEXT,
  "n" INTEGER,
  "kind" TEXT,
  "text" TEXT,
  "stat" TEXT,
  "value" REAL,
  "value_2" REAL,
  PRIMARY KEY ("save", "line", "n"),
  FOREIGN KEY ("save", "line", "item_id") REFERENCES owned_item("save", "line", "id") ON DELETE CASCADE
);
CREATE INDEX "owned_roll_item_id" ON "owned_roll" ("item_id" COLLATE NOCASE);
CREATE INDEX "owned_roll_stat" ON "owned_roll" ("stat" COLLATE NOCASE);

-- What the owner sells or crafts to sell: each item on the app's Listings page, with its state and price. Sold comes only from their mark or their sales history.
CREATE TABLE "my_item" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "name" TEXT,
  "base" TEXT,
  "rarity" TEXT,
  "state" TEXT,
  "count" INTEGER,
  "craft" INTEGER,
  "seen" TEXT,
  "marked" TEXT,
  "ended" TEXT,
  "note" TEXT,
  "read_at" TEXT,
  "item_class" TEXT,
  "item_level" INTEGER,
  "copied_text" TEXT,
  "first_at" TEXT,
  "made_by_craft" TEXT,
  "price_amount" REAL,
  "price_unit" TEXT,
  "cost_amount" REAL,
  "cost_unit" TEXT,
  "sale_amount" REAL,
  "sale_unit" TEXT,
  "account" TEXT,
  "base_id" TEXT REFERENCES known_base(id),
  "unique_name" TEXT REFERENCES known_item(id),
  "craft_id" TEXT REFERENCES known_craft(id),
  PRIMARY KEY ("save", "line"),
  UNIQUE ("save", "line", "id"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);
CREATE INDEX "my_item_id" ON "my_item" ("id" COLLATE NOCASE);
CREATE INDEX "my_item_name" ON "my_item" ("name" COLLATE NOCASE);

-- Every sale the owner's sales page gave, of any kind of item, and which of their accounts sold it: main, crafting-alt or unknown (tools/accounts.py).
-- A sale can stand here twice, when two reads gave it or a later one could tell the account: count item_id with sold_at once, and prefer the known account.
CREATE TABLE "own_sale" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "item_id" TEXT REFERENCES known_trade_item(id) DEFERRABLE INITIALLY DEFERRED,
  "sold_at" TEXT,
  "account" TEXT,
  "name" TEXT,
  "base" TEXT,
  "rarity" TEXT,
  "price_amount" REAL,
  "price_unit" TEXT,
  "league" TEXT,
  "base_id" TEXT REFERENCES known_base(id),
  "unique_name" TEXT REFERENCES known_item(id),
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);
CREATE INDEX "own_sale_item_id" ON "own_sale" ("item_id");
CREATE INDEX "own_sale_name" ON "own_sale" ("name" COLLATE NOCASE);
CREATE INDEX "own_sale_base_id" ON "own_sale" ("base_id", "sold_at");

-- The owner's rares that sold, as a booked visit or the notes of that day had them (tools/sold.py add). Most stand in own_sale too, by the same item_id: tools/sold.py counts each once.
CREATE TABLE "sale_seen" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "item_id" TEXT REFERENCES known_trade_item(id) DEFERRABLE INITIALLY DEFERRED,   -- none: from notes
  "sold_at" TEXT,
  "name" TEXT,
  "base" TEXT,
  "corrupted" INTEGER,
  "price_amount" REAL,
  "price_unit" TEXT,
  "asked" TEXT,
  "source" TEXT,
  "base_id" TEXT REFERENCES known_base(id),
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);
CREATE INDEX "sale_seen_item_id" ON "sale_seen" ("item_id");
CREATE INDEX "sale_seen_base_id" ON "sale_seen" ("base_id");

-- Each line of an item the owner sold, as listing_mod has them for listings.
-- kind: own, fractured, desecrated, crafted, implicit, enchant or rune. side and tier are the trade site's (tier 1 is the best). stat: the words with # for numbers, value and
-- value_2 its numbers. came_from: how this base can have it (tools/item_links.py, WAYS). in_range 0: the number is above what the tier gives, raised by a catalyst or sanctifying.
-- Lines of one modifier share its id. No modifier_id: a rune's or an unknown line; `unmatched_word` says why for the second.
CREATE TABLE "own_sale_mod" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "n" INTEGER NOT NULL,
  "kind" TEXT NOT NULL,
  "side" TEXT,
  "tier" INTEGER,
  "text" TEXT NOT NULL,
  "stat" TEXT NOT NULL,
  "value" REAL,
  "value_2" REAL,
  "modifier_id" TEXT REFERENCES known_modifier(id),
  "came_from" TEXT,
  "in_range" INTEGER,
  PRIMARY KEY ("save", "line", "n"),
  FOREIGN KEY ("save", "line") REFERENCES own_sale("save", "line") ON DELETE CASCADE
);
CREATE INDEX "own_sale_mod_modifier_id" ON "own_sale_mod" ("modifier_id", "value");
CREATE INDEX "own_sale_mod_stat" ON "own_sale_mod" ("stat", "value");

-- Each line of such an item, as in owned_roll.
CREATE TABLE "my_item_roll" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "item_id" TEXT,
  "n" INTEGER,
  "kind" TEXT,
  "text" TEXT,
  "stat" TEXT,
  "value" REAL,
  "value_2" REAL,
  PRIMARY KEY ("save", "line", "n"),
  FOREIGN KEY ("save", "line", "item_id") REFERENCES my_item("save", "line", "id") ON DELETE CASCADE
);
CREATE INDEX "my_item_roll_item_id" ON "my_item_roll" ("item_id" COLLATE NOCASE);
CREATE INDEX "my_item_roll_stat" ON "my_item_roll" ("stat" COLLATE NOCASE);

-- One question asked of the ladder: everyone, one ascendancy, or one skill on one ascendancy. Low, middle and high are quartiles of the 100 rows shown.
CREATE TABLE "meta_search" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "taken_at" TEXT,
  "league" TEXT,
  "levels" TEXT,
  "what" TEXT,
  "ascendancy" TEXT,
  "skill" TEXT,
  "sort" TEXT,
  "characters" INTEGER,
  "life_low" INTEGER,
  "life_mid" INTEGER,
  "life_high" INTEGER,
  "es_low" INTEGER,
  "es_mid" INTEGER,
  "es_high" INTEGER,
  "ehp_low" INTEGER,
  "ehp_mid" INTEGER,
  "ehp_high" INTEGER,
  "dps_low" INTEGER,
  "dps_mid" INTEGER,
  "dps_high" INTEGER,
  "ascendancy_id" TEXT REFERENCES known_ascendancy(id),
  "skill_name" TEXT REFERENCES known_item(id),
  PRIMARY KEY ("save", "line"),
  UNIQUE ("save", "line", "id"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);
CREATE INDEX "meta_search_id" ON "meta_search" ("id" COLLATE NOCASE);

-- What well-known build makers run. Their gear and gems are in the saved row.
CREATE TABLE "creator_build" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "creator" TEXT,
  "taken_at" TEXT,
  "tier" INTEGER,
  "ascendancy" TEXT,
  "level" INTEGER,
  "ascendancy_id" TEXT REFERENCES known_ascendancy(id),
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);
CREATE INDEX "creator_build_creator" ON "creator_build" ("creator" COLLATE NOCASE);

-- What top players wear (tools/top_gear.py), one row for each thing read from poe.ninja on `day`. `what`: ladder (a character near the top of an ascendancy; no
-- player is named, `place` counts from the highest level), character (a creator's), worn (how many characters wear a kind or base) or combo (how many have all
-- lines of the craft target `target`). `level` is the character's, or the least level counted.
CREATE TABLE "worn_look" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "what" TEXT,
  "day" TEXT,
  "creator" TEXT,
  "place" INTEGER,
  "ascendancy" TEXT,
  "level" INTEGER,
  "skill" TEXT,
  "item" TEXT,
  "base" TEXT,
  "target" TEXT,
  "characters" INTEGER,
  "base_id" TEXT REFERENCES known_base(id),
  "ascendancy_id" TEXT REFERENCES known_ascendancy(id),
  "skill_name" TEXT REFERENCES known_item(id),
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);
CREATE INDEX "worn_look_day" ON "worn_look" ("what", "day");

-- Each item such a character wears; `n` is its number on that character.
CREATE TABLE "worn_item" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "n" INTEGER,
  "slot" TEXT,
  "name" TEXT,
  "base" TEXT,
  "rarity" TEXT,
  "item_level" INTEGER,
  "corrupted" INTEGER,
  "sanctified" INTEGER,
  "sockets" INTEGER,
  "quality" INTEGER,
  "quality_of" TEXT,
  "base_id" TEXT REFERENCES known_base(id),
  "unique_name" TEXT REFERENCES known_item(id),
  PRIMARY KEY ("save", "line", "n"),
  FOREIGN KEY ("save", "line") REFERENCES worn_look("save", "line") ON DELETE CASCADE
);

-- Each line of such an item with its rolls, as in owned_roll. `kind`: implicit, enchantment, fractured, explicit, desecrated, crafted or rune (what is socketed).
CREATE TABLE "worn_roll" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "item" INTEGER,
  "n" INTEGER,
  "kind" TEXT,
  "text" TEXT,
  "stat" TEXT,
  "value" REAL,
  "value_2" REAL,
  PRIMARY KEY ("save", "line", "item", "n"),
  FOREIGN KEY ("save", "line") REFERENCES worn_look("save", "line") ON DELETE CASCADE,
  FOREIGN KEY ("save", "line", "item") REFERENCES worn_item("save", "line", "n") ON DELETE CASCADE
);
CREATE INDEX "worn_roll_stat" ON "worn_roll" ("stat" COLLATE NOCASE);

-- How many of the characters in a `worn` or `combo` row have a line on that item (kind line) or wear a base (kind base).
CREATE TABLE "worn_count" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "kind" TEXT,
  "name" TEXT,
  "characters" INTEGER,
  PRIMARY KEY ("save", "line", "kind", "name"),
  FOREIGN KEY ("save", "line") REFERENCES worn_look("save", "line") ON DELETE CASCADE
);

-- What to wear, socket and carry in a levelling run: one row for a build and, where the run differs by class, its start. Only the newest list of a
-- setup is here. Its parts are in the setup_ tables below, and tools/campaign_kit.py makes the app's Campaign tab from them.
CREATE TABLE "setup" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "build" TEXT,
  "start" TEXT,
  "name" TEXT,
  "updated" TEXT,
  "settled" INTEGER,
  "note" TEXT,
  "first_saved" TEXT,
  "saved_at" TEXT,
  "dropped" INTEGER,
  "build_id" TEXT REFERENCES known_build(id),
  PRIMARY KEY ("save", "line"),
  UNIQUE ("save", "line", "id"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);
CREATE INDEX "setup_id" ON "setup" ("id" COLLATE NOCASE);

-- The acts of a setup, with the character's level at the end of each.
CREATE TABLE "setup_act" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "setup_id" TEXT,
  "act" INTEGER,
  "to_level" INTEGER,
  PRIMARY KEY ("save", "line", "act"),
  FOREIGN KEY ("save", "line", "setup_id") REFERENCES setup("save", "line", "id") ON DELETE CASCADE
);
CREATE INDEX "setup_act_setup_id" ON "setup_act" ("setup_id" COLLATE NOCASE);

-- Each piece of gear of a setup: its slot, the level it goes on and the level it comes off (empty: it stays). `item` names the same physical item in every start of a build.
CREATE TABLE "setup_item" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "setup_id" TEXT,
  "item" TEXT,
  "name" TEXT,
  "base" TEXT,
  "is_unique" INTEGER,
  "rarity" TEXT,
  "slot" TEXT,
  "level" INTEGER,
  "out_level" INTEGER,
  "second_set_level" INTEGER,
  "least_item_level" INTEGER,
  "replaces" TEXT,
  "owned" INTEGER,
  "note" TEXT,
  "base_id" TEXT REFERENCES known_base(id),
  "unique_name" TEXT REFERENCES known_item(id),
  PRIMARY KEY ("save", "line", "item"),
  FOREIGN KEY ("save", "line", "setup_id") REFERENCES setup("save", "line", "id") ON DELETE CASCADE
);
CREATE INDEX "setup_item_setup_id" ON "setup_item" ("setup_id" COLLATE NOCASE);

-- The modifiers a piece of a setup's gear should have, and what is in its sockets.
CREATE TABLE "setup_item_line" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "setup_id" TEXT,
  "item" TEXT,
  "kind" TEXT,
  "place" INTEGER,
  "text" TEXT,
  PRIMARY KEY ("save", "line", "item", "kind", "place"),
  FOREIGN KEY ("save", "line", "setup_id") REFERENCES setup("save", "line", "id") ON DELETE CASCADE,
  FOREIGN KEY ("save", "line", "item") REFERENCES setup_item("save", "line", "item") ON DELETE CASCADE
);
CREATE INDEX "setup_item_line_setup_id" ON "setup_item_line" ("setup_id" COLLATE NOCASE);

-- Skill and support gems of a setup: the skill each goes into, when, and how many.
CREATE TABLE "setup_gem" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "n" INTEGER NOT NULL,
  "setup_id" TEXT,
  "name" TEXT,
  "kind" TEXT,
  "skill" TEXT,
  "level" INTEGER,
  "out_level" INTEGER,
  "copies" INTEGER,
  "replaces" TEXT,
  "owned" INTEGER,
  "note" TEXT,
  "gem_name" TEXT REFERENCES known_item(id),
  "skill_name" TEXT REFERENCES known_item(id),
  PRIMARY KEY ("save", "line", "n"),
  FOREIGN KEY ("save", "line", "setup_id") REFERENCES setup("save", "line", "id") ON DELETE CASCADE
);
CREATE INDEX "setup_gem_setup_id" ON "setup_gem" ("setup_id" COLLATE NOCASE);

-- Currency, runes and uncut gems of a setup, with the level at which they are used (empty: before the start). No amount means it isn't decided.
CREATE TABLE "setup_currency" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "n" INTEGER NOT NULL,
  "setup_id" TEXT,
  "name" TEXT,
  "amount" INTEGER,
  "level" INTEGER,
  "owned" INTEGER,
  "use" TEXT,
  "item_name" TEXT REFERENCES known_item(id),
  PRIMARY KEY ("save", "line", "n"),
  FOREIGN KEY ("save", "line", "setup_id") REFERENCES setup("save", "line", "id") ON DELETE CASCADE
);
CREATE INDEX "setup_currency_setup_id" ON "setup_currency" ("setup_id" COLLATE NOCASE);

-- What was liked, rejected or dropped, and the lesson.
CREATE TABLE "verdict" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "date" TEXT,
  "game_version" TEXT,
  "build" TEXT,
  "confidence" TEXT,
  "by" TEXT,
  "subject" TEXT,
  "kind" TEXT,
  "verdict" TEXT,
  "lesson" TEXT,
  "quote" TEXT,
  "build_id" TEXT REFERENCES known_build(id),
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);
CREATE INDEX "verdict_id" ON "verdict" ("id" COLLATE NOCASE);

-- Interactions that were checked: works, partly, or broken. The ones the toolkit ships are here too.
CREATE TABLE "combo" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "date" TEXT,
  "game_version" TEXT,
  "build" TEXT,
  "confidence" TEXT,
  "by" TEXT,
  "claim" TEXT,
  "result" TEXT,
  "why" TEXT,
  "pob_commit" TEXT,
  "build_id" TEXT REFERENCES known_build(id),
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);
CREATE INDEX "combo_id" ON "combo" ("id" COLLATE NOCASE);

-- Where Path of Building and the game differ.
CREATE TABLE "prediction" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "date" TEXT,
  "game_version" TEXT,
  "build" TEXT,
  "confidence" TEXT,
  "by" TEXT,
  "mechanic" TEXT,
  "skill" TEXT,
  "pob" REAL,
  "game" REAL,
  "unit" TEXT,
  "basis" TEXT,
  "status" TEXT,
  "correction" TEXT,
  "build_id" TEXT REFERENCES known_build(id),
  "skill_name" TEXT REFERENCES known_item(id),
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);
CREATE INDEX "prediction_id" ON "prediction" ("id" COLLATE NOCASE);

-- What one change to a build did in Path of Building.
CREATE TABLE "pob_delta" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "date" TEXT,
  "game_version" TEXT,
  "build" TEXT,
  "confidence" TEXT,
  "by" TEXT,
  "pob_commit" TEXT,
  "build_sha1" TEXT,
  "change_kind" TEXT,
  "key" TEXT,
  "name" TEXT,
  "method" TEXT,
  "points" INTEGER,
  "base_dps" REAL,
  "base_ehp" REAL,
  "dps_pct" REAL,
  "ehp_pct" REAL,
  "node_id" INTEGER REFERENCES known_node(id),
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);
CREATE INDEX "pob_delta_id" ON "pob_delta" ("id" COLLATE NOCASE);
CREATE INDEX "pob_delta_name" ON "pob_delta" ("name" COLLATE NOCASE);

-- What an upgrade gave, linked to its price.
CREATE TABLE "upgrade_price" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "date" TEXT,
  "game_version" TEXT,
  "build" TEXT,
  "confidence" TEXT,
  "by" TEXT,
  "change" TEXT,
  "slot" TEXT,
  "dps_pct" REAL,
  "price_page" TEXT,
  "price_name" TEXT,
  "build_id" TEXT REFERENCES known_build(id),
  "item_name" TEXT REFERENCES known_item(id),
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);
CREATE INDEX "upgrade_price_id" ON "upgrade_price" ("id" COLLATE NOCASE);

-- Finds a row by an id it used to have, so old receipts and claims still work. One old id can mean different rows in different branches.
CREATE TABLE "old_id" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "old_id" TEXT,
  "named_in" TEXT,
  "row_id" TEXT REFERENCES known_note(id) DEFERRABLE INITIALLY DEFERRED,
  "ledger" TEXT,
  "claim" TEXT,
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);
CREATE INDEX "old_id_old_id" ON "old_id" ("old_id" COLLATE NOCASE);

-- Each job an agent did. outcome: finished, check failed, stopped (nothing to finish), replaced (another job was started) or left; empty while it runs.
CREATE TABLE "job" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "kind" TEXT,
  "title" TEXT,
  "started_at" TEXT,
  "commit_id" TEXT,
  "finished_at" TEXT,
  "subject" TEXT,
  "receipt_id" TEXT REFERENCES known_receipt(id) DEFERRABLE INITIALLY DEFERRED,
  "ended_at" TEXT,
  "outcome" TEXT,
  "minutes" REAL,
  "command_minutes" REAL,
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);
CREATE INDEX "job_id" ON "job" ("id" COLLATE NOCASE);

-- The checks behind a result, so anyone can run them again.
CREATE TABLE "receipt" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "kind" TEXT,
  "subject" TEXT,
  "made_at" TEXT,
  "commit_id" TEXT,
  "pob_commit" TEXT,
  "findings" INTEGER,
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);
CREATE INDEX "receipt_id" ON "receipt" ("id" COLLATE NOCASE);

-- Every toolkit command, with how long it took. Read in by metrics.py and sync --logs. No "exit": cut off, or it still ran. No "id": from before steps were measured.
CREATE TABLE "run" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "job_id" TEXT REFERENCES known_job(id) DEFERRABLE INITIALLY DEFERRED,
  "at" REAL,
  "tool" TEXT,
  "args" TEXT,
  "seconds" REAL,
  "exit" INTEGER,
  "crash" TEXT,
  "said" TEXT,
  "parent" TEXT,
  "cpu" REAL,
  "child_cpu" REAL,
  "loading" REAL,
  "metrics_ms" REAL,
  "commit_id" TEXT,
  PRIMARY KEY ("save", "line"),
  UNIQUE ("save", "line", "id"),
  UNIQUE ("save", "id"),
  FOREIGN KEY ("save", "parent") REFERENCES run("save", "id") DEFERRABLE INITIALLY DEFERRED,
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);
CREATE INDEX "run_tool" ON "run" ("tool" COLLATE NOCASE);
CREATE INDEX "run_id" ON "run" ("id");

-- What a command's steps took: its functions, named parts, websites and other programs (tools/metrics.py; columns explained in schema/log.sql).
CREATE TABLE "run_step" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "run_id" TEXT NOT NULL,
  "worker" INTEGER,
  "name" TEXT,
  "called_by" TEXT,
  "calls" INTEGER,
  "seconds" REAL,
  "own_seconds" REAL,
  "slowest" REAL,
  "failed" INTEGER,
  "error" TEXT,
  "running" INTEGER,
  "partly" INTEGER,
  "code" TEXT,
  PRIMARY KEY ("save", "line", "worker", "name"),
  FOREIGN KEY ("save", "line", "run_id") REFERENCES run("save", "line", "id") ON DELETE CASCADE
);
CREATE INDEX "run_step_run" ON "run_step" ("run_id");

-- What a command said about its own work: work done, retries, quality of the result.
CREATE TABLE "run_number" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "run_id" TEXT NOT NULL,
  "worker" INTEGER,
  "step" TEXT,
  "kind" TEXT,
  "name" TEXT,
  "value" REAL,
  PRIMARY KEY ("save", "line", "worker", "step", "kind", "name"),
  FOREIGN KEY ("save", "line", "run_id") REFERENCES run("save", "line", "id") ON DELETE CASCADE
);
CREATE INDEX "run_number_run" ON "run_number" ("run_id");

-- A tool that was wrong, slow or missing, and what closed it.
CREATE TABLE "tool_gap" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "at" TEXT,
  "tool" TEXT,
  "needed" TEXT,
  "instead" TEXT,
  "minutes" REAL,
  "job_id" TEXT REFERENCES known_job(id) DEFERRABLE INITIALLY DEFERRED,
  "closed_by" TEXT,
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);
CREATE INDEX "tool_gap_id" ON "tool_gap" ("id" COLLATE NOCASE);

-- Something an agent had to look up on the web, and what closed it.
CREATE TABLE "data_gap" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "at" TEXT,
  "game_version" TEXT,
  "had" TEXT,
  "looked_up" TEXT,
  "found_at" TEXT,
  "by" TEXT,
  "belongs_in" TEXT,
  "closed_by" TEXT,
  "job_id" TEXT REFERENCES known_job(id),
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);
CREATE INDEX "data_gap_id" ON "data_gap" ("id" COLLATE NOCASE);

-- Evidence, tags, watch words and pieces of the rows above.
CREATE TABLE "note_link" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "row_id" TEXT,
  "kind" TEXT,
  "value" TEXT,
  PRIMARY KEY ("save", "line", "kind", "value"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);
CREATE INDEX "note_link_row_id" ON "note_link" ("row_id" COLLATE NOCASE);

-- How many characters of a search use each skill, support, unique, keystone, anoint or weapon.
CREATE TABLE "meta_count" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "search_id" TEXT,
  "kind" TEXT,
  "name" TEXT,
  "characters" INTEGER,
  "item_name" TEXT REFERENCES known_item(id),
  "passive_name" TEXT REFERENCES known_passive(id),
  "ascendancy_id" TEXT REFERENCES known_ascendancy(id),
  PRIMARY KEY ("save", "line", "kind", "name"),
  FOREIGN KEY ("save", "line", "search_id") REFERENCES meta_search("save", "line", "id") ON DELETE CASCADE
);
CREATE INDEX "meta_count_search_id" ON "meta_count" ("search_id" COLLATE NOCASE);

-- How many characters of a search take each passive. `node` is passive_node.node in the game database.
CREATE TABLE "meta_node" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "search_id" TEXT,
  "node" INTEGER,
  "characters" INTEGER,
  "node_id" INTEGER REFERENCES known_node(id),
  PRIMARY KEY ("save", "line", "node"),
  FOREIGN KEY ("save", "line", "search_id") REFERENCES meta_search("save", "line", "id") ON DELETE CASCADE
);
CREATE INDEX "meta_node_search_id" ON "meta_node" ("search_id" COLLATE NOCASE);

-- The top rows of a sorted search by damage or toughness, without names.
CREATE TABLE "meta_top" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "search_id" TEXT,
  "place" INTEGER,
  "ascendancy" TEXT,
  "level" INTEGER,
  "life" INTEGER,
  "energy_shield" INTEGER,
  "ehp" TEXT,
  "dps" TEXT,
  "skill" TEXT,
  "ascendancy_id" TEXT REFERENCES known_ascendancy(id),
  "skill_name" TEXT REFERENCES known_item(id),
  PRIMARY KEY ("save", "line", "place"),
  FOREIGN KEY ("save", "line", "search_id") REFERENCES meta_search("save", "line", "id") ON DELETE CASCADE
);
CREATE INDEX "meta_top_search_id" ON "meta_top" ("search_id" COLLATE NOCASE);

-- Craft routes the route finder worked out (tools/craft.py), one row per run. `craft` is the lasting id: the same start on the same base keeps it, so a page can ask
-- for the newest run. Every number is a calculation from prices of that moment; craft_basis says what each rests on, craft_try what really happened.
CREATE TABLE "craft_run" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "craft" TEXT,
  "at" TEXT,
  "name" TEXT,
  "base" TEXT,
  "pool" TEXT,
  "item_level" INTEGER,
  "account" TEXT,
  "bank" REAL,
  "start" TEXT,
  "start_rarity" TEXT,
  "start_cost" REAL,
  "start_most" REAL,
  "start_listed" INTEGER,
  "start_seen" TEXT,
  "tries" INTEGER,
  "profit" REAL,
  "error" REAL,
  "typical" REAL,
  "loses" REAL,
  "promised" REAL,
  "spent" REAL,
  "spent_bad" REAL,
  "spent_worst" REAL,
  "lost_bad" REAL,
  "brings" REAL,
  "uses" REAL,
  "proof" TEXT,
  "backed" REAL,
  "buyers_pool" TEXT,
  "buyers_day" REAL,
  "sells_day" REAL,
  "profit_day" REAL,
  "priced_at" TEXT,
  "game_version" TEXT,
  "aim" TEXT,
  "finish" REAL,
  "finish_error" REAL,
  "finish_paid" REAL,
  "finish_typical" REAL,
  "finish_bad" REAL,
  "finish_starts" REAL,
  "faults" TEXT,
  "base_id" TEXT REFERENCES known_base(id),
  "pool_id" TEXT REFERENCES known_pool(id),
  PRIMARY KEY ("save", "line"),
  UNIQUE ("save", "line", "id"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);
CREATE INDEX "craft_run_craft" ON "craft_run" ("craft", "at");
CREATE INDEX "craft_run_base_id" ON "craft_run" ("base_id", "at");

-- The places of a run's plan: what the item is like there, what to do, what it is worth. role: go on, sell (for more than was paid) or salvage (for less).
-- dps, es, ar, ev: its damage a second and its defences at 20% quality, as the trade site counts them. The first place as it is bought, the others with an iron rune in
-- each free socket, as they are sold.
CREATE TABLE "craft_place" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "run" TEXT,
  "n" INTEGER,
  "looks" TEXT,
  "role" TEXT,
  "use" TEXT,
  "marks" TEXT,
  "cost" REAL,
  "met" REAL,
  "worth" REAL,
  "sells" REAL,
  "why" TEXT,
  "use_name" TEXT REFERENCES known_item(id),
  "dps" REAL,
  "es" REAL,
  "ar" REAL,
  "ev" REAL,
  PRIMARY KEY ("save", "line", "n"),
  FOREIGN KEY ("save", "line", "run") REFERENCES craft_run("save", "line", "id") ON DELETE CASCADE
);
CREATE INDEX "craft_place_run" ON "craft_place" ("run", "n");

-- The omens to have active at a place.
CREATE TABLE "craft_place_omen" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "run" TEXT,
  "n" INTEGER,
  "omen" TEXT,
  "item_name" TEXT REFERENCES known_item(id),
  PRIMARY KEY ("save", "line", "n", "omen"),
  FOREIGN KEY ("save", "line", "run") REFERENCES craft_run("save", "line", "id") ON DELETE CASCADE,
  FOREIGN KEY ("save", "line", "n") REFERENCES craft_place("save", "line", "n") ON DELETE CASCADE
);

-- An example item at a place, line by line. good: what the line is counted as, empty for one that adds nothing.
CREATE TABLE "craft_place_line" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "run" TEXT,
  "n" INTEGER,
  "at_line" INTEGER,
  "text" TEXT,
  "side" TEXT,
  "made" TEXT,
  "locked" INTEGER,
  "good" TEXT,
  PRIMARY KEY ("save", "line", "n", "at_line"),
  FOREIGN KEY ("save", "line", "run") REFERENCES craft_run("save", "line", "id") ON DELETE CASCADE,
  FOREIGN KEY ("save", "line", "n") REFERENCES craft_place("save", "line", "n") ON DELETE CASCADE
);

-- Where a place leads, and how often. to_n is empty when the place is met too rarely to be written down.
CREATE TABLE "craft_lead" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "run" TEXT,
  "n" INTEGER,
  "to_n" INTEGER,
  "chance" REAL,
  PRIMARY KEY ("save", "line", "n", "to_n"),
  FOREIGN KEY ("save", "line", "run") REFERENCES craft_run("save", "line", "id") ON DELETE CASCADE,
  FOREIGN KEY ("save", "line", "n") REFERENCES craft_place("save", "line", "n") ON DELETE CASCADE,
  FOREIGN KEY ("save", "line", "to_n") REFERENCES craft_place("save", "line", "n") ON DELETE CASCADE
);

-- What a run rests on. basis: sales (own sales), market (saved listings, exchange), community (estimated weights), counted (own rolls or reveals), assumed (our judgement).
-- ref: the table and rows it comes from.
CREATE TABLE "craft_basis" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "run" TEXT,
  "what" TEXT,
  "basis" TEXT,
  "says" TEXT,
  "ref" TEXT,
  "seen" TEXT,
  PRIMARY KEY ("save", "line", "what"),
  FOREIGN KEY ("save", "line", "run") REFERENCES craft_run("save", "line", "id") ON DELETE CASCADE
);

-- The way from nothing to a mirror, played out many times with the saved crafts of that day (tools/money_route.py plan). mirror: its price in divines.
CREATE TABLE "money_route" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "at" TEXT,
  "account" TEXT,
  "mirror" REAL,
  "tries" INTEGER,
  "game_version" TEXT,
  PRIMARY KEY ("save", "line"),
  UNIQUE ("save", "line", "id"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);

-- How many days a route takes: hours: played a day, farm: 1 when the hours left after crafting are farmed (in older routes the divines a day it brings), rise: divines the mirror
-- gains a day, share: what sales bring of what was worked out, mirror: its price where
-- it isn't the route's own, farmed and crafted: divines each brought, the middle. low, middle, high: 1 in 10, half and 9 in 10 are done.
CREATE TABLE "money_route_outlook" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "n" INTEGER NOT NULL,
  "route" TEXT,
  "hours" REAL,
  "farm" REAL,
  "rise" REAL,
  "share" REAL,
  "mirror" REAL,
  "farmed" REAL,
  "crafted" REAL,
  "low" INTEGER,
  "middle" INTEGER,
  "high" INTEGER,
  "never" REAL,
  PRIMARY KEY ("save", "line", "n"),
  FOREIGN KEY ("save", "line", "route") REFERENCES money_route("save", "line", "id") ON DELETE CASCADE
);

-- The day an outlook reaches each stage, in the middle of all tries.
CREATE TABLE "money_route_day" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "n" INTEGER NOT NULL,
  "stage" INTEGER NOT NULL,
  "day" INTEGER NOT NULL,
  "stage_id" INTEGER REFERENCES known_stage(id),
  PRIMARY KEY ("save", "line", "n", "stage"),
  FOREIGN KEY ("save", "line", "n") REFERENCES money_route_outlook("save", "line", "n") ON DELETE CASCADE
);

-- The crafts a route made most of at each stage (schema/craft.sql, route_stage). made: tries on average, sure: divines one try makes, value: what the route counted for it.
CREATE TABLE "money_route_pick" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "route" TEXT,
  "stage" INTEGER,
  "place" INTEGER,
  "craft" TEXT,
  "run_of_craft" TEXT REFERENCES known_craft_run(id) DEFERRABLE INITIALLY DEFERRED,
  "made" REAL,
  "sure" REAL,
  "value" REAL,
  "craft_id" TEXT REFERENCES known_craft(id),
  "stage_id" INTEGER REFERENCES known_stage(id),
  PRIMARY KEY ("save", "line", "stage", "place"),
  FOREIGN KEY ("save", "line", "route") REFERENCES money_route("save", "line", "id") ON DELETE CASCADE
);

-- Real tries at a craft, as the owner reported them or the recorder saw them. Its currency uses are the rows of craft_roll with this id as attempt_id, its sale the row
-- of own_sale with item_id.
CREATE TABLE "craft_try" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "craft" TEXT,
  "run" TEXT REFERENCES known_craft_run(id) DEFERRABLE INITIALLY DEFERRED,
  "at" TEXT,
  "account" TEXT,
  "spent" REAL,
  "ended" TEXT,
  "brought" REAL,
  "item_id" TEXT REFERENCES known_trade_item(id) DEFERRABLE INITIALLY DEFERRED,
  "item" TEXT,
  "note" TEXT,
  "craft_id" TEXT REFERENCES known_craft(id),
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);

-- What readers who hadn't seen the finder's reasoning said of a saved run: craft.py review. `part`: craft (would you spend your own money on it) or page (is what
-- the app shows clear and true). `verdict`: pass or fail; of each `reviewer` the newest counts. No craft is offered before enough of them passed it (craft.PASSED).
CREATE TABLE "craft_review" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "run" TEXT REFERENCES known_craft_run(id) DEFERRABLE INITIALLY DEFERRED,
  "at" TEXT,
  "reviewer" TEXT,
  "part" TEXT,
  "verdict" TEXT,
  "why" TEXT,
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);

-- Saved runs that turned out to rest on something wrong: craft.py withdraw. No list shows a withdrawn run, and no older run of the craft takes its place.
CREATE TABLE "craft_withdrawn" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "run" TEXT REFERENCES known_craft_run(id) DEFERRABLE INITIALLY DEFERRED,
  "at" TEXT,
  "why" TEXT,
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);

-- A build in words: its name, buttons, main catch and the version shown first. The row with the newest "at" counts; older ones are its history.
-- Its status is in build_status, its numbers in build_measure. Saved by tools/builds.py.
CREATE TABLE "build" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "at" TEXT,
  "name" TEXT,
  "class" TEXT,
  "summary" TEXT,
  "picture" TEXT,
  "colour" TEXT,
  "dark_colour" TEXT,
  "accent" TEXT,
  "main_version" TEXT,
  "boss_dps" REAL,
  "boss_words" TEXT,
  "low_dps" REAL,
  "low_when" TEXT,
  "making" TEXT,
  "unchecked" TEXT,
  "fault" TEXT,
  "left_out" TEXT,
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);
CREATE INDEX "build_id" ON "build" ("id", "at");

-- The PoB files of a build, by their path in the private folder.
CREATE TABLE "build_file" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "n" INTEGER NOT NULL,
  "path" TEXT NOT NULL REFERENCES known_file(id) DEFERRABLE INITIALLY DEFERRED,
  "label" TEXT,
  PRIMARY KEY ("save", "line", "n"),
  UNIQUE ("save", "line", "path"),
  FOREIGN KEY ("save", "line") REFERENCES build("save", "line") ON DELETE CASCADE
);

-- Loadouts of a build's file that are shown in this order or under a shorter name. A file without a "place" shows every loadout.
CREATE TABLE "build_version" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "path" TEXT NOT NULL,
  "loadout" TEXT NOT NULL,
  "place" INTEGER,
  "name" TEXT,
  PRIMARY KEY ("save", "line", "path", "loadout"),
  FOREIGN KEY ("save", "line") REFERENCES build("save", "line") ON DELETE CASCADE,
  FOREIGN KEY ("save", "line", "path") REFERENCES build_file("save", "line", "path") ON DELETE CASCADE
);

-- How a build is played, in plain words: steps of its loop, its buttons, its catch. Without a path it holds for the whole build, else for one loadout.
CREATE TABLE "build_text" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "n" INTEGER NOT NULL,
  "path" TEXT,
  "loadout" TEXT,
  "kind" TEXT NOT NULL,
  "place" INTEGER NOT NULL,
  "text" TEXT NOT NULL,
  PRIMARY KEY ("save", "line", "n"),
  FOREIGN KEY ("save", "line") REFERENCES build("save", "line") ON DELETE CASCADE,
  FOREIGN KEY ("save", "line", "path") REFERENCES build_file("save", "line", "path") ON DELETE CASCADE
);

-- Numbers of a build that PoB doesn't give, as they were written down: average on a boss, time between two Blinks, travel speed. "*" is every loadout.
CREATE TABLE "build_fact" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "path" TEXT NOT NULL,
  "loadout" TEXT NOT NULL,
  "name" TEXT NOT NULL,
  "text" TEXT NOT NULL,
  "amount" REAL,
  "estimate" INTEGER NOT NULL,
  PRIMARY KEY ("save", "line", "path", "loadout", "name"),
  FOREIGN KEY ("save", "line") REFERENCES build("save", "line") ON DELETE CASCADE,
  FOREIGN KEY ("save", "line", "path") REFERENCES build_file("save", "line", "path") ON DELETE CASCADE
);

-- What a build's damage rests on, in a player's words, by the line of the final check it explains.
CREATE TABLE "build_lean" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "finding" TEXT NOT NULL,
  "kind" TEXT,
  "about" TEXT,
  "without_dps" REAL,
  PRIMARY KEY ("save", "line", "finding"),
  FOREIGN KEY ("save", "line") REFERENCES build("save", "line") ON DELETE CASCADE
);

-- Every final check a build went through, also ones a later check replaced. "ok" 0: a check failed without a reason.
CREATE TABLE "build_receipt" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "made_at" TEXT,
  "path" TEXT REFERENCES known_file(id) DEFERRABLE INITIALLY DEFERRED,
  "ok" INTEGER,
  "fingerprint" TEXT,
  "pob_commit" TEXT,
  "game_version" TEXT,
  "job_id" TEXT REFERENCES known_job(id) DEFERRABLE INITIALLY DEFERRED,
  PRIMARY KEY ("save", "line"),
  UNIQUE ("save", "line", "id"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);
CREATE INDEX "build_receipt_path" ON "build_receipt" ("path", "made_at");

-- What PoB and the boss model gave for each loadout at a final check. "dps" is PoB's. Where the build does more than PoB counts, build_left_out names it and
-- "sim_low", "sim_likely" and "sim_high" are the average with it, played out by tools/fights.py. "looked" 0: a check from
-- before that was asked, so what PoB leaves out isn't known. The conditions are in build_finding, the patch and PoB version in build_receipt.
CREATE TABLE "build_measure" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "receipt_id" TEXT NOT NULL,
  "loadout" TEXT NOT NULL,
  "level" INTEGER,
  "stage" TEXT,
  "main_skill" TEXT,
  "dps" REAL,
  "sim_low" REAL,
  "sim_likely" REAL,
  "sim_high" REAL,
  "looked" INTEGER,
  "boss_dps" REAL,
  "boss_seconds" REAL,
  "effective_life" REAL,
  "chaos_hit" REAL,
  "speed" REAL,
  "rarity" REAL,
  "fire" REAL,
  "cold" REAL,
  "lightning" REAL,
  "chaos" REAL,
  "mana_in" REAL,
  "mana_out" REAL,
  "buttons" INTEGER,
  "skill_name" TEXT REFERENCES known_item(id),
  PRIMARY KEY ("save", "line", "loadout", "level"),
  FOREIGN KEY ("save", "line", "receipt_id") REFERENCES build_receipt("save", "line", "id") ON DELETE CASCADE
);
CREATE INDEX "build_measure_receipt" ON "build_measure" ("receipt_id");

-- What a build does that PoB's damage in build_measure doesn't have in it, a row for each thing.
CREATE TABLE "build_left_out" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "receipt_id" TEXT NOT NULL,
  "loadout" TEXT NOT NULL,
  "what" TEXT NOT NULL,
  PRIMARY KEY ("save", "line", "loadout", "what"),
  FOREIGN KEY ("save", "line", "receipt_id") REFERENCES build_receipt("save", "line", "id") ON DELETE CASCADE
);

-- What a final check found: failures with the reason they were accepted for, and the lines and settings the numbers rest on.
-- "unproven" 1: the numbers stand on it without proof; "dps_without" is the change in damage if it isn't true (-0.5 is half).
CREATE TABLE "build_finding" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "receipt_id" TEXT NOT NULL,
  "finding" TEXT NOT NULL,
  "loadout" TEXT,
  "level" TEXT,
  "what" TEXT,
  "reason" TEXT,
  "unproven" INTEGER NOT NULL,
  "dps_without" REAL,
  PRIMARY KEY ("save", "line", "finding", "loadout", "level"),
  FOREIGN KEY ("save", "line", "receipt_id") REFERENCES build_receipt("save", "line", "id") ON DELETE CASCADE
);
CREATE INDEX "build_finding_receipt" ON "build_finding" ("receipt_id");

-- Where a build stands: playing, picked, waiting, paused, rejected or withdrawn. The newest row of a build counts. The owner's words are in "verdict".
CREATE TABLE "build_status" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "at" TEXT,
  "build" TEXT REFERENCES known_build(id) DEFERRABLE INITIALLY DEFERRED,
  "status" TEXT,
  "why" TEXT,
  "verdict_id" TEXT REFERENCES known_note(id) DEFERRABLE INITIALLY DEFERRED,
  "source" TEXT,
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);
CREATE INDEX "build_status_build" ON "build_status" ("build", "at");

-- Numbers of a build that no longer hold: everything measured before "at" (of one loadout, or of all when empty), or one "number" that was written down.
CREATE TABLE "build_withdrawn" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "at" TEXT,
  "build" TEXT REFERENCES known_build(id) DEFERRABLE INITIALLY DEFERRED,
  "loadout" TEXT,
  "number" TEXT,
  "why" TEXT,
  "source" TEXT,
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);

-- What a build did in the game itself. A build without a row here is untested, whatever PoB says.
CREATE TABLE "build_game" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "at" TEXT,
  "build" TEXT REFERENCES known_build(id) DEFERRABLE INITIALLY DEFERRED,
  "what" TEXT,
  "result" TEXT,
  "value" TEXT,
  "source" TEXT,
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);

-- Tests for the owner to run in the game. Each change is a new row and the newest of a test counts. film: what the recording must show. result: pass, fail or unclear.
CREATE TABLE "owner_test" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "at" TEXT,
  "place" INTEGER,
  "title" TEXT,
  "build" TEXT,
  "picked" TEXT,
  "minutes" INTEGER,
  "why" TEXT,
  "until" TEXT,
  "film" TEXT,
  "pass" TEXT,
  "fail" TEXT,
  "added_at" TEXT,
  "dropped_at" TEXT,
  "why_dropped" TEXT,
  "result" TEXT,
  "showed" TEXT,
  "changes" TEXT,
  "result_at" TEXT,
  "build_id" TEXT REFERENCES known_build(id),
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);

-- Questions only the owner can answer, with the answer and what was done with it. Each change is a new row and the newest of a question counts.
CREATE TABLE "owner_question" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "at" TEXT,
  "place" INTEGER,
  "title" TEXT,
  "build" TEXT,
  "worth" TEXT,
  "why" TEXT,
  "until" TEXT,
  "looked" TEXT,
  "added_at" TEXT,
  "dropped_at" TEXT,
  "why_dropped" TEXT,
  "answer" TEXT,
  "note" TEXT,
  "answered_at" TEXT,
  "did" TEXT,
  "done_at" TEXT,
  "build_id" TEXT REFERENCES known_build(id),
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);

-- The lists of an owner_test or owner_question: need, step, run (more: how often) and answer (more: what is done then).
CREATE TABLE "owner_line" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "kind" TEXT NOT NULL,
  "place" INTEGER NOT NULL,
  "text" TEXT,
  "more" TEXT,
  PRIMARY KEY ("save", "line", "kind", "place"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);

-- One fact about the owner's setup under a name: account (whose profile poe.ninja shows), second_account_since. The newest row of a name counts.
CREATE TABLE "owner_setting" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "at" TEXT,
  "value" TEXT,
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);

-- What a build search keeps, never takes and aims for, saved under a name (tools/aims.py). The newest row of a name counts.
CREATE TABLE "search_aim" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "at" TEXT,
  "goal" TEXT,
  "note" TEXT,
  "dropped_at" TEXT,
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);

-- Its lines. kind: keep, ban or hold.
CREATE TABLE "search_aim_line" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "kind" TEXT NOT NULL,
  "place" INTEGER NOT NULL,
  "text" TEXT,
  "more" TEXT,
  PRIMARY KEY ("save", "line", "kind", "place"),
  FOREIGN KEY ("save", "line") REFERENCES search_aim("save", "line") ON DELETE CASCADE
);

-- Which account was playing in a stretch of time, as the owner said it. Sales nobody could tell apart take their account from here.
CREATE TABLE "account_says" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "at" TEXT,
  "account" TEXT,
  "since" TEXT,
  "until" TEXT,
  "why" TEXT,
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);

-- The menu of the owner's app. what: page, group, section, stand_in (the page shown for a section without a view). hidden: why it is put away. The newest row of a what and id counts.
CREATE TABLE "app_menu" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "at" TEXT,
  "place" INTEGER,
  "what" TEXT,
  "group_id" TEXT REFERENCES known_page(id) DEFERRABLE INITIALLY DEFERRED,
  "kind" TEXT,
  "icon" TEXT,
  "title" TEXT,
  "blurb" TEXT,
  "file" TEXT,
  "feed" TEXT,
  "link" TEXT,
  "first" INTEGER,
  "updated" TEXT,
  "old" INTEGER,
  "hidden" TEXT,
  "dropped_at" TEXT,
  "why_dropped" TEXT,
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);

-- The skins (css) and the address (to) of a page of the menu.
CREATE TABLE "app_menu_line" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "kind" TEXT NOT NULL,
  "place" INTEGER NOT NULL,
  "text" TEXT,
  "more" TEXT,
  PRIMARY KEY ("save", "line", "kind", "place"),
  FOREIGN KEY ("save", "line") REFERENCES app_menu("save", "line") ON DELETE CASCADE
);

-- A standing rule of the owner, in their own words. The newest row of an id counts. build: only for that build (empty: for all). phase: campaign or endgame.
-- how: tool (a check fails or warns), could (a check is possible, none is built) or reader (needs judgement). instead_of: the general rule it replaces for its build.
-- tools/owner_rules.py saves and lists them. Minimums with a number are in owner_bar and nowhere else.
CREATE TABLE "owner_rule" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "at" TEXT,
  "place" INTEGER,
  "rule" TEXT,
  "said" TEXT,
  "said_at" TEXT,
  "source" TEXT,
  "build" TEXT REFERENCES known_build(id) DEFERRABLE INITIALLY DEFERRED,
  "phase" TEXT,
  "how" TEXT,
  "instead_of" TEXT REFERENCES known_rule(id) DEFERRABLE INITIALLY DEFERRED,
  "dropped_at" TEXT,
  "why_dropped" TEXT,
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);

-- The kinds of job a rule is for (job) and the checks that enforce it (check: a finding of build_check.py, or a tool).
CREATE TABLE "owner_rule_line" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "kind" TEXT NOT NULL,
  "place" INTEGER NOT NULL,
  "text" TEXT,
  "more" TEXT,
  PRIMARY KEY ("save", "line", "kind", "place"),
  FOREIGN KEY ("save", "line") REFERENCES owner_rule("save", "line") ON DELETE CASCADE
);

-- One last read: what a fresh reader was shown before the owner, and what they said (tools/last_read.py). The newest row of an id counts.
-- subject: the build file or craft it is about. asked: the owner's request in their words. message: the reply as it would be sent. verdict: pass, fail, or empty while it is out.
CREATE TABLE "last_read" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "at" TEXT,
  "job_id" TEXT REFERENCES known_job(id) DEFERRABLE INITIALLY DEFERRED,
  "kind" TEXT,
  "subject" TEXT,
  "asked" TEXT,
  "message" TEXT,
  "reader" TEXT,
  "verdict" TEXT,
  "read_at" TEXT,
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);

-- shown: a file the reader saw and its fingerprint. objection: what the owner would object to, and the rule it breaks. answered: why an objection stands although nothing changed.
CREATE TABLE "last_read_line" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "kind" TEXT NOT NULL,
  "place" INTEGER NOT NULL,
  "text" TEXT,
  "more" TEXT,
  PRIMARY KEY ("save", "line", "kind", "place"),
  FOREIGN KEY ("save", "line") REFERENCES last_read("save", "line") ON DELETE CASCADE
);

-- What failed reviews named, sorted and compared (tools/review_causes.py). event: seen (a review named it), mended (shown gone or caught on every earlier failure: proof), kept (left with a reason).
-- sort: bug (a couple of lines, nothing behind it) or source (how the thing is made). review: the read, the craft's run or the round that named it. said: the cause, what was changed, or the reason.
CREATE TABLE "review_cause" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "at" TEXT,
  "job_id" TEXT REFERENCES known_job(id) DEFERRABLE INITIALLY DEFERRED,
  "kind" TEXT,
  "cause" TEXT,
  "event" TEXT,
  "sort" TEXT,
  "said" TEXT,
  "subject" TEXT,
  "review" TEXT,
  "proof" TEXT,
  "reader" TEXT,
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);

-- One answer of a build idea, scored by somebody who didn't have the idea (tools/idea_score.py, decision 0084). score: 0 to 3, empty for "no interaction". basis: measured, game text or estimate. review: the read it came from.
CREATE TABLE "idea_score" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "at" TEXT,
  "job_id" TEXT REFERENCES known_job(id) DEFERRABLE INITIALLY DEFERRED,
  "idea" TEXT,
  "question" TEXT,
  "score" INTEGER,
  "basis" TEXT,
  "why" TEXT,
  "reader" TEXT,
  "review" TEXT,
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);

-- One look at how a build was made: its time weighed against what it gained (tools/effort_review.py). The newest row of an id counts. reader: empty until somebody has answered.
CREATE TABLE "effort_review" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "at" TEXT,
  "build" TEXT,
  "minutes" REAL,
  "reader" TEXT,
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);

-- One part of the work (tools/job_time.py), its minutes and what was decided: keep, speed up, change or drop. Empty outcome: too small to weigh, or not weighed yet.
CREATE TABLE "effort_review_part" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "n" INTEGER NOT NULL,
  "part" TEXT NOT NULL,
  "minutes" REAL,
  "outcome" TEXT,
  "gained" TEXT,
  "why" TEXT,
  "gap" TEXT,
  PRIMARY KEY ("save", "line", "n"),
  FOREIGN KEY ("save", "line") REFERENCES effort_review("save", "line") ON DELETE CASCADE
);

-- The jobs whose time was counted together.
CREATE TABLE "effort_review_job" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "n" INTEGER NOT NULL,
  "job_id" TEXT REFERENCES known_job(id) DEFERRABLE INITIALLY DEFERRED,
  PRIMARY KEY ("save", "line", "n"),
  FOREIGN KEY ("save", "line") REFERENCES effort_review("save", "line") ON DELETE CASCADE
);

-- The least a build must reach before it is worth showing, and the goal above it, as the owner said it. The newest row for one "what", "gear" and "build" counts. build: only for that build, before the general one.
CREATE TABLE "owner_bar" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "at" TEXT,
  "what" TEXT,
  "gear" TEXT,
  "least" REAL,
  "goal" REAL,
  "unit" TEXT,
  "said" TEXT,
  "build" TEXT REFERENCES known_build(id) DEFERRABLE INITIALLY DEFERRED,
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);

-- How a build is played on a boss: what is pressed, over and over, and what PoB leaves out. The newest row of a build and loadout counts ('*': every loadout).
-- tools/fights.py saves and reads them. cycle is written as tools/mana_fight.py says; extra_mana is mana a second. ramp: a PoB setting that climbs from
-- ramp_from to ramp_to in ramp_seconds, such as Rage. build: the file, from the private folder on.
CREATE TABLE "fight_plan" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "at" TEXT,
  "build" TEXT REFERENCES known_file(id) DEFERRABLE INITIALLY DEFERRED,
  "loadout" TEXT,
  "cycle" TEXT,
  "extra_mana" REAL,
  "ramp" TEXT,
  "ramp_from" REAL,
  "ramp_to" REAL,
  "ramp_seconds" REAL,
  "why" TEXT,
  "dropped_at" TEXT,
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);

-- Parts of skills a fight counts that PoB hasn't picked, as "Skill: Part".
CREATE TABLE "fight_plan_count" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "n" INTEGER NOT NULL,
  "part" TEXT NOT NULL,
  "hits_ps" REAL,
  PRIMARY KEY ("save", "line", "n"),
  FOREIGN KEY ("save", "line") REFERENCES fight_plan("save", "line") ON DELETE CASCADE
);

-- Simulated fights somebody saved: the average damage a second over the fight at the low, likely and high reading of what isn't known, beside PoB's number.
CREATE TABLE "fight_run" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "at" TEXT,
  "build" TEXT REFERENCES known_file(id) DEFERRABLE INITIALLY DEFERRED,
  "loadout" TEXT,
  "boss" TEXT,
  "cycle" TEXT,
  "pob_dps" REAL,
  "low" REAL,
  "likely" REAL,
  "high" REAL,
  "seconds" REAL,
  "fights" INTEGER,
  "seed" INTEGER,
  "game_version" TEXT,
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);

-- What our tools said an item is worth. With an item_id: one of the owner's, saved by itself once a day while it was for sale (how = itself) or worked out later from the
-- listings of that day (later), to hold its sale against (tools/price_told.py). Without: an answer somebody asked item_value.py for.
CREATE TABLE "price_told" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "told_at" TEXT,
  "item_id" TEXT REFERENCES known_trade_item(id) DEFERRABLE INITIALLY DEFERRED,
  "base" TEXT,
  "divine" REAL,
  "sells" REAL,
  "how" TEXT,
  "behind" INTEGER,
  "rough" INTEGER,
  "base_id" TEXT REFERENCES known_base(id),
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);
CREATE INDEX "price_told_item_id" ON "price_told" ("item_id");

-- Which of the owner's characters plays which saved build, so that its boss fights can stand beside what we said that build does (tools/outcomes.py).
CREATE TABLE "build_player" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "at" TEXT,
  "character" TEXT,
  "build" TEXT REFERENCES known_build(id) DEFERRABLE INITIALLY DEFERRED,
  "why" TEXT,
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);

-- Each read of a trade search: how many were listed then and how many of them were read. The listings themselves are in listing_seen, by the same name and time.
CREATE TABLE "trade_search" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "seen_at" TEXT,
  "listed" INTEGER,
  "read" INTEGER,
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);
CREATE INDEX "trade_search_id" ON "trade_search" ("id", "seen_at");

-- What a trade search asked for, for those that asked for one line and nothing else, cheapest first: what such an item costs for that line alone. `locked`: 1 when the line had to be fractured.
-- `item`: the base it asked for, empty for a whole slot. The listings it found are in listing_seen under its name.
CREATE TABLE "line_search" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "item" TEXT,
  "words" TEXT,
  "least" REAL,
  "locked" INTEGER,
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);
CREATE INDEX "line_search_id" ON "line_search" ("id");

-- What tools/top_gear.py counts: its craft targets, the creators it reads and the league. `what`: target, creator or league (id: poe.ninja's word for it). The newest row of an id counts.
CREATE TABLE "gear_target" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "what" TEXT,
  "id" TEXT,
  "at" TEXT,
  "place" INTEGER,
  "name" TEXT,
  "item" TEXT,
  "base" TEXT,
  "finished" TEXT,
  "start" TEXT,
  "note" TEXT,
  "dropped_at" TEXT,
  "base_id" TEXT REFERENCES known_base(id),
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);

-- The lines an item must have to count for a target.
CREATE TABLE "gear_target_line" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "kind" TEXT NOT NULL,
  "place" INTEGER NOT NULL,
  "text" TEXT,
  "more" TEXT,
  PRIMARY KEY ("save", "line", "kind", "place"),
  FOREIGN KEY ("save", "line") REFERENCES gear_target("save", "line") ON DELETE CASCADE
);

-- The owner's characters as they were last read. The build itself is a Path of Building file with the same name.
CREATE TABLE "own_character" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "name" TEXT,
  "level" INTEGER,
  "ascendancy" TEXT,
  "league" TEXT,
  "read_at" TEXT,
  "read_from" TEXT,
  "account" TEXT,
  "ascendancy_id" TEXT REFERENCES known_ascendancy(id),
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);

-- An enabler with its payoffs that a search put on a build and made gear and tree around, against the same build without it (tools/packages.py). share: how much of the
-- fight the state was counted for. kept: 1 when the build goes on with it; why says what decided it.
CREATE TABLE "package_try" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "at" TEXT,
  "build" TEXT REFERENCES known_file(id) DEFERRABLE INITIALLY DEFERRED,
  "loadout" TEXT,
  "condition_id" TEXT REFERENCES known_condition(id) DEFERRABLE INITIALLY DEFERRED,
  "scene" TEXT,
  "share" REAL,
  "dps_without" REAL,
  "dps_with" REAL,
  "life_without" REAL,
  "life_with" REAL,
  "kept" INTEGER,
  "why" TEXT,
  "game_version" TEXT,
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);

-- One look at every enabler on a build, in the gear it wears (tools/packages.py rank, and every search): how many were measured and the best of them. The final check warns
-- about an endgame build without a row. unproven: what the best one's share of the fight rests on when nothing proves it, such as a guess.
CREATE TABLE "package_look" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "at" TEXT,
  "build" TEXT REFERENCES known_file(id) DEFERRABLE INITIALLY DEFERRED,
  "loadout" TEXT,
  "main_skill" TEXT,
  "looked" INTEGER,
  "condition_id" TEXT REFERENCES known_condition(id) DEFERRABLE INITIALLY DEFERRED,
  "best" TEXT,
  "gain" REAL,
  "share" REAL,
  "unproven" TEXT,
  "game_version" TEXT,
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);

-- A piece of an engine as tools/engine_pieces.py measured it in one job, and what was decided about it: a new row for the same id replaces the one before. standing: helps, trades,
-- waits (for a state) or unmeasured (Path of Building counts nothing of it). verdict: in, out, or empty while nobody decided; a search for that skill doesn't start before.
CREATE TABLE "engine_piece" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "at" TEXT,
  "job_id" TEXT REFERENCES known_job(id) DEFERRABLE INITIALLY DEFERRED,
  "main_skill" TEXT,
  "ascendancy" TEXT,
  "engine" TEXT,
  "source" TEXT,
  "piece" TEXT,
  "standing" TEXT,
  "damage" REAL,
  "life" REAL,
  "said" TEXT,
  "verdict" TEXT,
  "why" TEXT,
  "game_version" TEXT,
  PRIMARY KEY ("save", "line"),
  FOREIGN KEY ("save", "line") REFERENCES saved_row("save", "line") ON DELETE CASCADE
);

-- What a package was made of: the enabler and each payoff, by name, with the passive's place on the tree.
CREATE TABLE "package_try_part" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "n" INTEGER NOT NULL,
  "does" TEXT NOT NULL CHECK ("does" IN ('enabler', 'payoff')),
  "kind" TEXT NOT NULL,
  "name" TEXT NOT NULL,
  "place" TEXT,
  "node_id" INTEGER REFERENCES known_node(id),
  "item_name" TEXT REFERENCES known_item(id),
  PRIMARY KEY ("save", "line", "n"),
  FOREIGN KEY ("save", "line") REFERENCES package_try("save", "line") ON DELETE CASCADE
);
