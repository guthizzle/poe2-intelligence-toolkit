-- What this copy and its agents saved: db/records.sqlite, one in every copy, filled by tools/records.py from the files in the
-- private folder (tools/paths.py). The saved files stay the proof; this is for asking questions over all of them. Decision 0031.
-- No column here refuses a value: a saved row that looks odd is still kept.
-- Every row names the file it was saved in ("save") and its place there ("line"), and keeps the saved row whole in "record".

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

-- The game's tables and matching rules (tools/item_links.py) the keys here were last matched with. When they change, every saved row is matched again.
CREATE TABLE "matched_with" (
  "game" TEXT NOT NULL
);

-- Words that should name something of the game and couldn't be matched, and why. The row they stand in is kept, with an empty key. Nothing is put on a near match.
CREATE TABLE "unmatched_word" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "table_name" TEXT NOT NULL,
  "column_name" TEXT NOT NULL,
  "text" TEXT NOT NULL,
  "why" TEXT NOT NULL
);
CREATE INDEX "unmatched_word_save" ON "unmatched_word" ("save", "line");
CREATE INDEX "unmatched_word_table" ON "unmatched_word" ("table_name", "column_name", "why");

-- Saved rows that were changed or vanished after they were read in. A row that vanished stays in its table.
CREATE TABLE "lost" (
  "n" INTEGER PRIMARY KEY,
  "save" TEXT NOT NULL,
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
  "page" TEXT,
  "name" TEXT,
  "base" TEXT,
  "variant" TEXT,
  "corrupted" TEXT,
  "divine" REAL,
  "listings" INTEGER,
  "volume_divine" REAL,
  "change_7d" REAL,
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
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
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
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
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
);
CREATE INDEX "sale_thing" ON "sale" ("thing" COLLATE NOCASE);

-- Asks and listings marked as your own, which no valuation counts.
CREATE TABLE "own_mark" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "time" TEXT,
  "thing" TEXT,
  "ask" TEXT,
  "listing_id" TEXT,
  "note" TEXT,
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
);
CREATE INDEX "own_mark_listing_id" ON "own_mark" ("listing_id");

-- The owner's own listings, as searches for them saw them (tools/money.py). What the owner asks is no evidence of what others ask.
CREATE TABLE "own_listing" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "listing_id" TEXT,
  "base" TEXT,
  "first_at" TEXT,
  "seen_at" TEXT,
  "base_id" TEXT REFERENCES known_base(id),
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
);
CREATE INDEX "own_listing_listing_id" ON "own_listing" ("listing_id");

-- What a craft's price table said about an item of the owner's before anyone knew what it would bring (tools/craft_search.py).
CREATE TABLE "craft_said" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "at" TEXT,
  "craft" TEXT,
  "base" TEXT,
  "row" TEXT,
  "list_div" REAL,
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
);

-- Each look at a rare for sale: listed, still there, or gone. A price is what its seller asks; gone is never called sold. No seller names, ever. base: the name as saved.
-- What such listings ask now: tools/asking_prices.py. What a modifier is worth: tools/market_report.py.
CREATE TABLE "listing_seen" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "listing_id" TEXT,
  "time" TEXT,
  "state" TEXT,
  "search" TEXT,
  "price" TEXT,
  "listed_at" TEXT,
  "base" TEXT,
  "item_level" INTEGER,
  "stats" TEXT,
  "mods" TEXT,
  "league" TEXT,
  "origin" TEXT,
  "price_amount" REAL,
  "price_unit" TEXT,
  "unique_name" TEXT,
  "base_id" TEXT REFERENCES known_base(id),
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
);
CREATE INDEX "listing_seen_listing_id" ON "listing_seen" ("listing_id", "time");
CREATE INDEX "listing_seen_base_id" ON "listing_seen" ("base_id", "league", "time");
CREATE INDEX "listing_seen_base" ON "listing_seen" ("base" COLLATE NOCASE) WHERE "base_id" IS NULL;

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
  PRIMARY KEY ("save", "line", "n")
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
  "side_areas" TEXT,
  "game_version" TEXT,
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
);
CREATE INDEX "map_run_id" ON "map_run" ("id" COLLATE NOCASE);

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
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
);
CREATE INDEX "bone_reveal_id" ON "bone_reveal" ("id" COLLATE NOCASE);

-- One use of an orb on an item, read off the screen while the owner crafts (tools/roll_reader.py); tools/rolls.py counts them.
-- `sure` is yes when the item level, every line before and after, and the orb are known: only those count. `currency_how` is seen, or worked out from
-- the last such orb looked at. `side` is filled when only one side was open. `unread` holds lines no modifier explained.
-- `attempt_id` is for the planned craft a roll belongs to, empty until crafts are planned that way.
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
  "side" TEXT,
  "rarity_after" TEXT,
  "sure" TEXT,
  "source" TEXT,
  "unread" TEXT,
  "attempt_id" TEXT,
  "game_version" TEXT,
  "base_id" TEXT REFERENCES known_base(id),
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
);
CREATE INDEX "craft_roll_id" ON "craft_roll" ("id");

-- The modifiers of each roll. `part`: before (all it had), landed or removed. `modifier_id` is `modifier`.`id` of the game database.
CREATE TABLE "craft_roll_mod" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "roll_id" TEXT,
  "part" TEXT,
  "modifier_id" TEXT,
  "side" TEXT,
  "mod_kind" TEXT,
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
);
CREATE INDEX "craft_roll_mod_roll" ON "craft_roll_mod" ("roll_id");

-- Omens looked at just before a roll. The screen doesn't show whether one was switched on.
CREATE TABLE "craft_roll_omen" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "roll_id" TEXT,
  "omen" TEXT,
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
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
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
);
CREATE INDEX "boss_fight_id" ON "boss_fight" ("id");

-- What Path of Building said about a fight (tools/boss_kills.py compare): `pob_dps` on that boss's resistances, `real_dps` the game's while hitting.
CREATE TABLE "boss_prediction" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "at" TEXT,
  "fight_id" TEXT,
  "build" TEXT,
  "loadout" TEXT,
  "skill" TEXT,
  "real_dps" INTEGER,
  "pob_dps" INTEGER,
  "game_version" TEXT,
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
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
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
);

-- Each version of a round. `source` is the tool and its version that made it, empty until the pick is made.
CREATE TABLE "blind_version" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "pick_id" TEXT,
  "label" TEXT,
  "source" TEXT,
  "picked" INTEGER,
  "passives" INTEGER
);
CREATE INDEX "blind_version_pick_id" ON "blind_version" ("pick_id" COLLATE NOCASE);
CREATE INDEX "blind_version_save" ON "blind_version" ("save", "line");

-- What was measured about a version: damage in each situation, life, speed, each skill.
CREATE TABLE "blind_number" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "pick_id" TEXT,
  "label" TEXT,
  "name" TEXT,
  "value" REAL
);
CREATE INDEX "blind_number_pick_id" ON "blind_number" ("pick_id" COLLATE NOCASE);
CREATE INDEX "blind_number_save" ON "blind_number" ("save", "line");

-- Faults of a version, found by the tool itself (by = pack) or by the judge.
CREATE TABLE "blind_fault" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "pick_id" TEXT,
  "label" TEXT,
  "kind" TEXT,
  "text" TEXT,
  "by" TEXT
);
CREATE INDEX "blind_fault_pick_id" ON "blind_fault" ("pick_id" COLLATE NOCASE);
CREATE INDEX "blind_fault_save" ON "blind_fault" ("save", "line");

-- Hideout decorations the owner has: status owned, in use, gone, or unread where a name couldn't be read. The newest row of a decoration counts.
CREATE TABLE "decoration_owned" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "seen_at" TEXT,
  "decoration_id" TEXT,
  "name" TEXT,
  "category" TEXT,
  "status" TEXT,
  "note" TEXT,
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
);
CREATE INDEX "decoration_owned_id" ON "decoration_owned" ("decoration_id");

-- How big a decoration is in each of its looks, measured on the game's models from its own middle, in the units of a .hideout file. A person is about 18 high.
-- `outline` is where nobody can walk: triangles of six numbers and circles of three (x, y, radius), as JSON. The model faces its own -y.
CREATE TABLE "decoration_size" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "decoration_id" TEXT,
  "name" TEXT,
  "variation" INTEGER,
  "left" REAL,
  "right" REAL,
  "front" REAL,
  "back" REAL,
  "lowest" REAL,
  "height" REAL,
  "outline" TEXT,
  "game_version" TEXT,
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
);
CREATE INDEX "decoration_size_id" ON "decoration_size" ("decoration_id");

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
  "decoration_id" TEXT,
  "name" TEXT,
  "x" INTEGER,
  "y" INTEGER,
  "turn" INTEGER,
  "variation" INTEGER,
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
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
  "same_as" TEXT,
  "copied_text" TEXT,
  "account" TEXT,
  "base_id" TEXT REFERENCES known_base(id),
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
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
  "value_2" REAL
);
CREATE INDEX "owned_roll_item_id" ON "owned_roll" ("item_id" COLLATE NOCASE);
CREATE INDEX "owned_roll_stat" ON "owned_roll" ("stat" COLLATE NOCASE);
CREATE INDEX "owned_roll_save" ON "owned_roll" ("save", "line");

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
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
);
CREATE INDEX "my_item_id" ON "my_item" ("id" COLLATE NOCASE);
CREATE INDEX "my_item_name" ON "my_item" ("name" COLLATE NOCASE);

-- Every sale the owner's sales page gave, of any kind of item, and which of their accounts sold it: main, crafting-alt or unknown (tools/accounts.py).
-- A sale can stand here twice, when two reads gave it or a later one could tell the account: count item_id with sold_at once, and prefer the known account.
CREATE TABLE "own_sale" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "item_id" TEXT,
  "sold_at" TEXT,
  "account" TEXT,
  "name" TEXT,
  "base" TEXT,
  "rarity" TEXT,
  "price_amount" REAL,
  "price_unit" TEXT,
  "league" TEXT,
  "base_id" TEXT REFERENCES known_base(id),
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
);
CREATE INDEX "own_sale_item_id" ON "own_sale" ("item_id");
CREATE INDEX "own_sale_name" ON "own_sale" ("name" COLLATE NOCASE);
CREATE INDEX "own_sale_base_id" ON "own_sale" ("base_id", "sold_at");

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
  PRIMARY KEY ("save", "line", "n")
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
  "value_2" REAL
);
CREATE INDEX "my_item_roll_item_id" ON "my_item_roll" ("item_id" COLLATE NOCASE);
CREATE INDEX "my_item_roll_stat" ON "my_item_roll" ("stat" COLLATE NOCASE);
CREATE INDEX "my_item_roll_save" ON "my_item_roll" ("save", "line");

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
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
);
CREATE INDEX "meta_search_id" ON "meta_search" ("id" COLLATE NOCASE);

-- What well-known build makers run. Their gear and gems are in `record`.
CREATE TABLE "creator_build" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "creator" TEXT,
  "taken_at" TEXT,
  "tier" INTEGER,
  "ascendancy" TEXT,
  "level" INTEGER,
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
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
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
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
  "quality_of" TEXT
);
CREATE INDEX "worn_item_save" ON "worn_item" ("save", "line", "n");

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
  "value_2" REAL
);
CREATE INDEX "worn_roll_save" ON "worn_roll" ("save", "line", "item");
CREATE INDEX "worn_roll_stat" ON "worn_roll" ("stat" COLLATE NOCASE);

-- How many of the characters in a `worn` or `combo` row have a line on that item (kind line) or wear a base (kind base).
CREATE TABLE "worn_count" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "kind" TEXT,
  "name" TEXT,
  "characters" INTEGER
);
CREATE INDEX "worn_count_save" ON "worn_count" ("save", "line");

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
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
);
CREATE INDEX "setup_id" ON "setup" ("id" COLLATE NOCASE);

-- The acts of a setup, with the character's level at the end of each.
CREATE TABLE "setup_act" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "setup_id" TEXT,
  "act" INTEGER,
  "to_level" INTEGER
);
CREATE INDEX "setup_act_setup_id" ON "setup_act" ("setup_id" COLLATE NOCASE);
CREATE INDEX "setup_act_save" ON "setup_act" ("save", "line");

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
  "note" TEXT
);
CREATE INDEX "setup_item_setup_id" ON "setup_item" ("setup_id" COLLATE NOCASE);
CREATE INDEX "setup_item_save" ON "setup_item" ("save", "line");

-- The modifiers a piece of a setup's gear should have, and what is in its sockets.
CREATE TABLE "setup_item_line" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "setup_id" TEXT,
  "item" TEXT,
  "kind" TEXT,
  "place" INTEGER,
  "text" TEXT
);
CREATE INDEX "setup_item_line_setup_id" ON "setup_item_line" ("setup_id" COLLATE NOCASE);
CREATE INDEX "setup_item_line_save" ON "setup_item_line" ("save", "line");

-- Skill and support gems of a setup: the skill each goes into, when, and how many.
CREATE TABLE "setup_gem" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "setup_id" TEXT,
  "name" TEXT,
  "kind" TEXT,
  "skill" TEXT,
  "level" INTEGER,
  "out_level" INTEGER,
  "copies" INTEGER,
  "replaces" TEXT,
  "owned" INTEGER,
  "note" TEXT
);
CREATE INDEX "setup_gem_setup_id" ON "setup_gem" ("setup_id" COLLATE NOCASE);
CREATE INDEX "setup_gem_save" ON "setup_gem" ("save", "line");

-- Currency, runes and uncut gems of a setup, with the level at which they are used (empty: before the start). No amount means it isn't decided.
CREATE TABLE "setup_currency" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "setup_id" TEXT,
  "name" TEXT,
  "amount" INTEGER,
  "level" INTEGER,
  "owned" INTEGER,
  "use" TEXT
);
CREATE INDEX "setup_currency_setup_id" ON "setup_currency" ("setup_id" COLLATE NOCASE);
CREATE INDEX "setup_currency_save" ON "setup_currency" ("save", "line");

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
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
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
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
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
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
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
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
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
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
);
CREATE INDEX "upgrade_price_id" ON "upgrade_price" ("id" COLLATE NOCASE);

-- Finds a row by an id it used to have, so old receipts and claims still work. One old id can mean different rows in different branches.
CREATE TABLE "old_id" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "old_id" TEXT,
  "named_in" TEXT,
  "row_id" TEXT,
  "ledger" TEXT,
  "claim" TEXT,
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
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
  "receipt_id" TEXT,
  "ended_at" TEXT,
  "outcome" TEXT,
  "minutes" REAL,
  "command_minutes" REAL,
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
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
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
);
CREATE INDEX "receipt_id" ON "receipt" ("id" COLLATE NOCASE);

-- Every toolkit command, with how long it took. Read in by metrics.py and sync --logs. No "exit": cut off, or it still ran. No "id": from before steps were measured.
CREATE TABLE "run" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "job_id" TEXT,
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
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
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
  "code" TEXT
);
CREATE INDEX "run_step_run" ON "run_step" ("run_id");
CREATE INDEX "run_step_save" ON "run_step" ("save");

-- What a command said about its own work: work done, retries, quality of the result.
CREATE TABLE "run_number" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "run_id" TEXT NOT NULL,
  "worker" INTEGER,
  "step" TEXT,
  "kind" TEXT,
  "name" TEXT,
  "value" REAL
);
CREATE INDEX "run_number_run" ON "run_number" ("run_id");
CREATE INDEX "run_number_save" ON "run_number" ("save");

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
  "job_id" TEXT,
  "closed_by" TEXT,
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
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
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
);
CREATE INDEX "data_gap_id" ON "data_gap" ("id" COLLATE NOCASE);

-- Evidence, tags, watch words and pieces of the rows above.
CREATE TABLE "note_link" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "row_id" TEXT,
  "kind" TEXT,
  "value" TEXT
);
CREATE INDEX "note_link_row_id" ON "note_link" ("row_id" COLLATE NOCASE);
CREATE INDEX "note_link_save" ON "note_link" ("save", "line");

-- How many characters of a search use each skill, support, unique, keystone, anoint or weapon.
CREATE TABLE "meta_count" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "search_id" TEXT,
  "kind" TEXT,
  "name" TEXT,
  "characters" INTEGER
);
CREATE INDEX "meta_count_search_id" ON "meta_count" ("search_id" COLLATE NOCASE);
CREATE INDEX "meta_count_save" ON "meta_count" ("save", "line");

-- How many characters of a search take each passive. `node` is passive_node.node in the game database.
CREATE TABLE "meta_node" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "search_id" TEXT,
  "node" INTEGER,
  "characters" INTEGER
);
CREATE INDEX "meta_node_search_id" ON "meta_node" ("search_id" COLLATE NOCASE);
CREATE INDEX "meta_node_save" ON "meta_node" ("save", "line");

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
  "skill" TEXT
);
CREATE INDEX "meta_top_search_id" ON "meta_top" ("search_id" COLLATE NOCASE);
CREATE INDEX "meta_top_save" ON "meta_top" ("save", "line");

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
  "base_id" TEXT REFERENCES known_base(id),
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
);
CREATE INDEX "craft_run_craft" ON "craft_run" ("craft", "at");
CREATE INDEX "craft_run_base_id" ON "craft_run" ("base_id", "at");

-- The places of a run's plan: what the item is like there, what to do, what it is worth. role: go on, sell (for more than was paid) or salvage (for less).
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
  "why" TEXT
);
CREATE INDEX "craft_place_run" ON "craft_place" ("run", "n");

-- The omens to have active at a place.
CREATE TABLE "craft_place_omen" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "run" TEXT,
  "n" INTEGER,
  "omen" TEXT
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
  "good" TEXT
);

-- Where a place leads, and how often. to_n is empty when the place is met too rarely to be written down.
CREATE TABLE "craft_lead" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "run" TEXT,
  "n" INTEGER,
  "to_n" INTEGER,
  "chance" REAL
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
  "seen" TEXT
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
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
);

-- How many days a route takes: hours: played a day, farm: 1 when the hours left after crafting are farmed (in older routes the divines a day it brings), rise: divines the mirror
-- gains a day, share: what sales bring of what was worked out, mirror: its price where
-- it isn't the route's own, farmed and crafted: divines each brought, the middle. low, middle, high: 1 in 10, half and 9 in 10 are done.
CREATE TABLE "money_route_outlook" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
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
  "stage_days" TEXT
);

-- The crafts a route made most of at each stage (schema/craft.sql, route_stage). made: tries on average, sure: divines one try makes, value: what the route counted for it.
CREATE TABLE "money_route_pick" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "route" TEXT,
  "stage" INTEGER,
  "place" INTEGER,
  "craft" TEXT,
  "run_of_craft" TEXT,
  "made" REAL,
  "sure" REAL,
  "value" REAL
);

-- Real tries at a craft, as the owner reported them or the recorder saw them. Its currency uses are the rows of craft_roll with this id as attempt_id, its sale the row
-- of own_sale with item_id.
CREATE TABLE "craft_try" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "craft" TEXT,
  "run" TEXT,
  "at" TEXT,
  "account" TEXT,
  "spent" REAL,
  "ended" TEXT,
  "brought" REAL,
  "item_id" TEXT,
  "item" TEXT,
  "note" TEXT,
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
);

-- Saved runs that turned out to rest on something wrong: craft.py withdraw. No list shows a withdrawn run, and no older run of the craft takes its place.
CREATE TABLE "craft_withdrawn" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "run" TEXT,
  "at" TEXT,
  "why" TEXT,
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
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
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
);
CREATE INDEX "build_id" ON "build" ("id", "at");

-- The PoB files of a build, by their path in the private folder.
CREATE TABLE "build_file" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "n" INTEGER NOT NULL,
  "path" TEXT NOT NULL,
  "label" TEXT
);
CREATE INDEX "build_file_row" ON "build_file" ("save", "line");

-- Loadouts of a build's file that are shown in this order or under a shorter name. A file without a "place" shows every loadout.
CREATE TABLE "build_version" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "path" TEXT NOT NULL,
  "loadout" TEXT NOT NULL,
  "place" INTEGER,
  "name" TEXT
);
CREATE INDEX "build_version_row" ON "build_version" ("save", "line");

-- How a build is played, in plain words: steps of its loop, its buttons, its catch. Without a path it holds for the whole build, else for one loadout.
CREATE TABLE "build_text" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "path" TEXT,
  "loadout" TEXT,
  "kind" TEXT NOT NULL,
  "place" INTEGER NOT NULL,
  "text" TEXT NOT NULL
);
CREATE INDEX "build_text_row" ON "build_text" ("save", "line");

-- Numbers of a build that PoB doesn't give, as they were written down: average on a boss, time between two Blinks, travel speed. "*" is every loadout.
CREATE TABLE "build_fact" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "path" TEXT NOT NULL,
  "loadout" TEXT NOT NULL,
  "name" TEXT NOT NULL,
  "text" TEXT NOT NULL,
  "amount" REAL,
  "estimate" INTEGER NOT NULL
);
CREATE INDEX "build_fact_row" ON "build_fact" ("save", "line");

-- What a build's damage rests on, in a player's words, by the line of the final check it explains.
CREATE TABLE "build_lean" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "finding" TEXT NOT NULL,
  "kind" TEXT,
  "about" TEXT,
  "without_dps" REAL
);
CREATE INDEX "build_lean_row" ON "build_lean" ("save", "line");

-- Every final check a build went through, also ones a later check replaced. "ok" 0: a check failed without a reason.
CREATE TABLE "build_receipt" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "made_at" TEXT,
  "path" TEXT,
  "ok" INTEGER,
  "fingerprint" TEXT,
  "pob_commit" TEXT,
  "game_version" TEXT,
  "job_id" TEXT,
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
);
CREATE INDEX "build_receipt_path" ON "build_receipt" ("path", "made_at");

-- What PoB and the boss model gave for each loadout at a final check. The conditions are in build_finding, the patch and PoB version in build_receipt.
CREATE TABLE "build_measure" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "receipt_id" TEXT NOT NULL,
  "loadout" TEXT NOT NULL,
  "level" INTEGER,
  "stage" TEXT,
  "main_skill" TEXT,
  "dps" REAL,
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
  "buttons" INTEGER
);
CREATE INDEX "build_measure_row" ON "build_measure" ("save", "line");
CREATE INDEX "build_measure_receipt" ON "build_measure" ("receipt_id");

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
  "dps_without" REAL
);
CREATE INDEX "build_finding_row" ON "build_finding" ("save", "line");
CREATE INDEX "build_finding_receipt" ON "build_finding" ("receipt_id");

-- Where a build stands: playing, picked, waiting, paused, rejected or withdrawn. The newest row of a build counts. The owner's words are in "verdict".
CREATE TABLE "build_status" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "at" TEXT,
  "build" TEXT,
  "status" TEXT,
  "why" TEXT,
  "verdict_id" TEXT,
  "source" TEXT,
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
);
CREATE INDEX "build_status_build" ON "build_status" ("build", "at");

-- Numbers of a build that no longer hold: everything measured before "at" (of one loadout, or of all when empty), or one "number" that was written down.
CREATE TABLE "build_withdrawn" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "at" TEXT,
  "build" TEXT,
  "loadout" TEXT,
  "number" TEXT,
  "why" TEXT,
  "source" TEXT,
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
);

-- What a build did in the game itself. A build without a row here is untested, whatever PoB says.
CREATE TABLE "build_game" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "at" TEXT,
  "build" TEXT,
  "what" TEXT,
  "result" TEXT,
  "value" TEXT,
  "source" TEXT,
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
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
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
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
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
);

-- The lists of an owner_test or owner_question: need, step, run (more: how often) and answer (more: what is done then).
CREATE TABLE "owner_line" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "kind" TEXT NOT NULL,
  "place" INTEGER NOT NULL,
  "text" TEXT,
  "more" TEXT
);
CREATE INDEX "owner_line_row" ON "owner_line" ("save", "line");

-- One fact about the owner's setup under a name: account (whose profile poe.ninja shows), second_account_since. The newest row of a name counts.
CREATE TABLE "owner_setting" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "at" TEXT,
  "value" TEXT,
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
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
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
);

-- Its lines. kind: keep, ban or hold.
CREATE TABLE "search_aim_line" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "kind" TEXT NOT NULL,
  "place" INTEGER NOT NULL,
  "text" TEXT,
  "more" TEXT
);
CREATE INDEX "search_aim_line_row" ON "search_aim_line" ("save", "line");

-- Which account was playing in a stretch of time, as the owner said it. Sales nobody could tell apart take their account from here.
CREATE TABLE "account_says" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "at" TEXT,
  "account" TEXT,
  "since" TEXT,
  "until" TEXT,
  "why" TEXT,
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
);

-- The menu of the owner's app. what: page, group, section, stand_in (the page shown for a section without a view). hidden: why it is put away. The newest row of a what and id counts.
CREATE TABLE "app_menu" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "at" TEXT,
  "place" INTEGER,
  "what" TEXT,
  "group_id" TEXT,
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
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
);

-- The skins (css) and the address (to) of a page of the menu.
CREATE TABLE "app_menu_line" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "kind" TEXT NOT NULL,
  "place" INTEGER NOT NULL,
  "text" TEXT,
  "more" TEXT
);
CREATE INDEX "app_menu_line_row" ON "app_menu_line" ("save", "line");

-- The least a build must reach before it is worth showing, as the owner said it. The newest row for one "what" and "gear" counts.
CREATE TABLE "owner_bar" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "at" TEXT,
  "what" TEXT,
  "gear" TEXT,
  "least" REAL,
  "unit" TEXT,
  "said" TEXT,
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
);

-- How a build is played on a boss: what is pressed, over and over, and what PoB leaves out. The newest row of a build and loadout counts ('*': every loadout).
-- tools/fights.py saves and reads them. cycle is written as tools/mana_fight.py says; extra_mana is mana a second. ramp: a PoB setting that climbs from
-- ramp_from to ramp_to in ramp_seconds, such as Rage. counts: parts of skills to count that PoB hasn't picked, as "Skill: Part".
CREATE TABLE "fight_plan" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "at" TEXT,
  "build" TEXT,
  "loadout" TEXT,
  "cycle" TEXT,
  "extra_mana" REAL,
  "ramp" TEXT,
  "ramp_from" REAL,
  "ramp_to" REAL,
  "ramp_seconds" REAL,
  "counts" TEXT,
  "why" TEXT,
  "dropped_at" TEXT,
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
);

-- Simulated fights somebody saved: the average damage a second over the fight at the low, likely and high reading of what isn't known, beside PoB's number.
CREATE TABLE "fight_run" (
  "save" TEXT NOT NULL,
  "line" INTEGER NOT NULL,
  "id" TEXT,
  "at" TEXT,
  "build" TEXT,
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
  "record" TEXT NOT NULL,
  PRIMARY KEY ("save", "line")
);
