-- The game's data, one database in every copy: db/game.sqlite, built by tools/db.py from what the get_ commands fetched.
-- It can always be built again, so nothing is ever saved in it by hand. Decision 0030.
-- A fact stands once, in the table it belongs to; other tables point at it with REFERENCES, and a list is a table with a row for each entry (decision 0052).
-- The row as its file has it is in "source_row" and nowhere else.

-- The files this database was built from. When one changes, tools/db.py builds the database again.
CREATE TABLE "built_from" (
  "file" TEXT PRIMARY KEY,
  "size" INTEGER NOT NULL,
  "changed" INTEGER NOT NULL
);

-- One row per download. Every other row points here, which gives it a source and a date.
-- Filled by: every get_ command
CREATE TABLE "source" (
  "id" INTEGER PRIMARY KEY,
  "name" TEXT NOT NULL,
  "url" TEXT NOT NULL,
  "version" TEXT,
  "game_version" TEXT NOT NULL,
  "fetched_at" TEXT NOT NULL,
  "command" TEXT NOT NULL,
  "dataset" TEXT NOT NULL
);

-- Each row of a data file as the file has it, as JSON. "row" is the rowid of its row in "table_name". Tools get rows from here; every other table is for asking.
CREATE TABLE "source_row" (
  "table_name" TEXT NOT NULL,
  "row" INTEGER NOT NULL,
  "record" TEXT NOT NULL,
  PRIMARY KEY ("table_name", "row")
) WITHOUT ROWID;

-- What a source names that no table has: its key stays empty and the source's words are here, with the reason. "row" is the rowid of the row in "table_name".
CREATE TABLE "unmatched" (
  "table_name" TEXT NOT NULL,
  "row" INTEGER NOT NULL,
  "column_name" TEXT NOT NULL,
  "text" TEXT NOT NULL,
  "why" TEXT NOT NULL,
  PRIMARY KEY ("table_name", "row", "column_name")
);

-- Every name an item can have: bases, uniques, gems, currency, runes, essences, omens. Several bases can share one, so where a name is all a source gives, this is what it points at.
CREATE TABLE "item_name" (
  "name" TEXT PRIMARY KEY
);

-- The kinds of item, as the game's files call them ("class") and as players read them ("name").
CREATE TABLE "item_class" (
  "class" TEXT PRIMARY KEY,
  "name" TEXT NOT NULL UNIQUE
);

-- The lists of modifiers that roll together: every base has one.
CREATE TABLE "pool" (
  "id" TEXT PRIMARY KEY
);

-- Every weapon, armour, jewel, waystone, rune and other base.
-- Filled by: get_items
CREATE TABLE "item_base" (
  "id" TEXT PRIMARY KEY,
  "name" TEXT NOT NULL REFERENCES item_name(name),
  "class" TEXT NOT NULL REFERENCES item_class(class),
  "domain" TEXT NOT NULL,
  "drop_level" INTEGER,
  "level" INTEGER,
  "strength" INTEGER,
  "dexterity" INTEGER,
  "intelligence" INTEGER,
  "width" INTEGER,
  "height" INTEGER,
  "pool" TEXT REFERENCES pool(id),
  "release_state" TEXT,
  "obtainable" TEXT NOT NULL,
  "why_not" TEXT,
  "source_id" INTEGER REFERENCES source(id)
);

-- The numbers and words of a base: armour, evasion, attack time in ms, stack size. A range has a low and a high, a single number only "low".
-- Filled by: get_items
CREATE TABLE "base_property" (
  "base_id" TEXT NOT NULL REFERENCES item_base(id),
  "name" TEXT NOT NULL,
  "low" REAL,
  "high" REAL,
  "text" TEXT,
  PRIMARY KEY ("base_id", "name")
);

-- The fixed lines and granted skills on a base.
-- Filled by: get_items
CREATE TABLE "base_line" (
  "base_id" TEXT NOT NULL REFERENCES item_base(id),
  "n" INTEGER NOT NULL,
  "kind" TEXT NOT NULL,
  "modifier_id" TEXT REFERENCES modifier(id),
  "text" TEXT NOT NULL,
  PRIMARY KEY ("base_id", "n")
);

-- The game's tags on a base. They decide what can roll.
-- Filled by: get_items
CREATE TABLE "base_tag" (
  "base_id" TEXT NOT NULL REFERENCES item_base(id),
  "n" INTEGER NOT NULL,
  "tag" TEXT NOT NULL,
  PRIMARY KEY ("base_id", "n")
);

-- Every modifier an item can have, with the fixed ones of bases (kind implicit).
-- Filled by: get_modifiers
CREATE TABLE "modifier" (
  "id" TEXT PRIMARY KEY,
  "affix" TEXT,
  "domain" TEXT NOT NULL,
  "kind" TEXT NOT NULL,
  "family" TEXT,
  "item_level" INTEGER,
  "text" TEXT NOT NULL,
  "obtainable" TEXT NOT NULL,
  "why_not" TEXT,
  "source_id" INTEGER REFERENCES source(id)
);

-- The numbers behind a modifier.
-- Filled by: get_modifiers
CREATE TABLE "modifier_stat" (
  "modifier_id" TEXT NOT NULL REFERENCES modifier(id),
  "n" INTEGER NOT NULL,
  "stat" TEXT NOT NULL REFERENCES client_stat(id),
  "low" REAL,
  "high" REAL,
  PRIMARY KEY ("modifier_id", "n")
);

-- Groups (only one per item), tags, and the base tags it rolls on.
-- Filled by: get_modifiers
CREATE TABLE "modifier_label" (
  "modifier_id" TEXT NOT NULL REFERENCES modifier(id),
  "kind" TEXT NOT NULL,
  "n" INTEGER NOT NULL,
  "label" TEXT NOT NULL,
  PRIMARY KEY ("modifier_id", "kind", "n")
);

-- Which modifiers each pool can roll, at what tier and how often.
-- Filled by: get_modifiers
CREATE TABLE "pool_modifier" (
  "modifier_id" TEXT NOT NULL REFERENCES modifier(id),
  "pool" TEXT NOT NULL REFERENCES pool(id),
  "tier" INTEGER,
  "weight" INTEGER,
  PRIMARY KEY ("pool", "modifier_id")
);

-- What a pool gets only by something else: way is "essence" (an essence or alloy, name says which) or what unlocks it, a rune's tag ("marksman tag"), a Breach ("Breach: caster")
-- or liquid emotions. item_level: none where only the client's own essence list knows it. No modifier_id: a line that only poe2db shows.
-- Filled by: get_modifiers
CREATE TABLE "pool_addition" (
  "pool" TEXT NOT NULL REFERENCES pool(id),
  "way" TEXT NOT NULL,
  "n" INTEGER NOT NULL,
  "name" TEXT,
  "item_level" INTEGER,
  "modifier_id" TEXT REFERENCES modifier(id),
  "text" TEXT,
  PRIMARY KEY ("pool", "way", "n")
);

-- What each essence or alloy adds to each kind of item.
-- Filled by: get_modifiers
CREATE TABLE "essence" (
  "id" INTEGER PRIMARY KEY,
  "name" TEXT NOT NULL REFERENCES item_name(name),
  "tier" INTEGER,
  "target" TEXT NOT NULL,
  "modifier_id" TEXT REFERENCES modifier(id),
  "text" TEXT,
  "source_id" INTEGER REFERENCES source(id),
  UNIQUE ("name", "target", "modifier_id")
);

-- The item classes an essence or alloy works on with that modifier.
-- Filled by: get_modifiers
CREATE TABLE "essence_class" (
  "essence_id" INTEGER NOT NULL REFERENCES essence(id),
  "class" TEXT NOT NULL REFERENCES item_class(class),
  PRIMARY KEY ("essence_id", "class")
);

-- Runes, soul cores and idols, one row per item they go in.
-- Filled by: get_modifiers
CREATE TABLE "socketable" (
  "name" TEXT NOT NULL REFERENCES item_name(name),
  "type" TEXT NOT NULL,
  "level" INTEGER,
  "wear_limit" TEXT,
  "target" TEXT NOT NULL,
  "grants" TEXT NOT NULL,
  "bonded" TEXT,
  "obtainable" TEXT NOT NULL,
  "why_not" TEXT,
  "source_id" INTEGER REFERENCES source(id),
  PRIMARY KEY ("name", "target", "grants")
);

-- Every unique. "base_id" is empty where several bases have the name in "base" and the source doesn't say which.
-- Filled by: get_uniques
CREATE TABLE "unique_item" (
  "id" TEXT PRIMARY KEY,
  "name" TEXT NOT NULL REFERENCES item_name(name),
  "slot" TEXT NOT NULL,
  "class" TEXT REFERENCES item_class(class),
  "base" TEXT REFERENCES item_name(name),
  "base_id" TEXT REFERENCES item_base(id),
  "level" INTEGER,
  "strength" INTEGER,
  "dexterity" INTEGER,
  "intelligence" INTEGER,
  "stats" TEXT NOT NULL,
  "change" TEXT,
  "renamed_from" TEXT,
  "league" TEXT,
  "flavour" TEXT,
  "note" TEXT,
  "url" TEXT,
  "obtainable" TEXT NOT NULL,
  "why_not" TEXT,
  "source_id" INTEGER REFERENCES source(id)
);

-- Each line on a unique.
-- Filled by: get_uniques
CREATE TABLE "unique_line" (
  "unique_id" TEXT NOT NULL REFERENCES unique_item(id),
  "n" INTEGER NOT NULL,
  "section" TEXT NOT NULL,
  "text" TEXT NOT NULL,
  PRIMARY KEY ("unique_id", "n")
);

-- What else is known of a unique. kind: mechanic (what it touches), patch note, correction (where sources disagreed).
-- Filled by: get_uniques
CREATE TABLE "unique_note" (
  "unique_id" TEXT NOT NULL REFERENCES unique_item(id),
  "kind" TEXT NOT NULL,
  "n" INTEGER NOT NULL,
  "text" TEXT NOT NULL,
  PRIMARY KEY ("unique_id", "kind", "n")
);

-- Every skill, support, spirit and meta gem.
-- Filled by: get_gems
CREATE TABLE "gem" (
  "id" TEXT PRIMARY KEY,
  "name" TEXT NOT NULL REFERENCES item_name(name),
  "game_id" TEXT,
  "name_now" TEXT NOT NULL,
  "kind" TEXT NOT NULL,
  "type" TEXT,
  "comes_from" TEXT,
  "colour" TEXT,
  "tier" INTEGER,
  "max_level" INTEGER,
  "family" TEXT,
  "cast_time" REAL,
  "crit_chance" REAL,
  "cooldown" REAL,
  "uses" INTEGER,
  "description" TEXT,
  "patch_note" TEXT,
  "attack_speed" TEXT,
  "patch_note_text" TEXT,
  "pob_change" TEXT,
  "data_status" TEXT,
  "obtainable" TEXT NOT NULL,
  "why_not" TEXT,
  "source_id" INTEGER REFERENCES source(id)
);

-- Cost and requirements at a level.
-- Filled by: get_gems
CREATE TABLE "gem_level" (
  "gem_id" TEXT NOT NULL REFERENCES gem(id),
  "level" INTEGER NOT NULL,
  "needs_level" INTEGER,
  "cost" TEXT,
  "spirit" TEXT,
  "damage" TEXT,
  PRIMARY KEY ("gem_id", "level")
);

-- A gem's words, one a row. kind: tag, weapon (what it can be used with) or mechanic.
-- Filled by: get_gems
CREATE TABLE "gem_label" (
  "gem_id" TEXT NOT NULL REFERENCES gem(id),
  "kind" TEXT NOT NULL,
  "n" INTEGER NOT NULL,
  "label" TEXT NOT NULL,
  PRIMARY KEY ("gem_id", "kind", "n")
);

-- What the gem does, line by line. section: level, quality (level 0) or sets off, which is what a support triggers, at a level of its own. part: the piece of the skill the line is about, where the gem has several; piece numbers them, as two can have one name.
-- Filled by: get_gems
CREATE TABLE "gem_line" (
  "gem_id" TEXT NOT NULL REFERENCES gem(id),
  "section" TEXT NOT NULL,
  "level" INTEGER NOT NULL,
  "n" INTEGER NOT NULL,
  "piece" INTEGER NOT NULL,
  "part" TEXT,
  "text" TEXT NOT NULL,
  PRIMARY KEY ("gem_id", "section", "level", "n")
);

-- What else the gem's page says: what it supports, what it adds, its limits.
-- Filled by: get_gems
CREATE TABLE "gem_fact" (
  "gem_id" TEXT NOT NULL REFERENCES gem(id),
  "n" INTEGER NOT NULL,
  "fact" TEXT NOT NULL,
  "value" TEXT NOT NULL,
  PRIMARY KEY ("gem_id", "n")
);

-- The ascendancies.
-- Filled by: get_ascendancies
CREATE TABLE "ascendancy" (
  "name" TEXT PRIMARY KEY
);

-- Main tree and ascendancy passives.
-- Filled by: get_passives
CREATE TABLE "passive" (
  "id" INTEGER PRIMARY KEY,
  "name" TEXT NOT NULL,
  "kind" TEXT NOT NULL,
  "ascendancy" TEXT REFERENCES ascendancy(name),
  "obtainable" TEXT NOT NULL,
  "why_not" TEXT,
  "source_id" INTEGER REFERENCES source(id)
);

-- What a passive says, line by line.
-- Filled by: get_passives
CREATE TABLE "passive_line" (
  "passive_id" INTEGER NOT NULL REFERENCES passive(id),
  "n" INTEGER NOT NULL,
  "text" TEXT NOT NULL,
  PRIMARY KEY ("passive_id", "n")
);

-- The three emotions that anoint a passive, in order. The Ancient form of each does the same.
-- Filled by: get_passives
CREATE TABLE "passive_anoint" (
  "passive_id" INTEGER NOT NULL REFERENCES passive(id),
  "n" INTEGER NOT NULL,
  "item" TEXT NOT NULL REFERENCES item_name(name),
  PRIMARY KEY ("passive_id", "n")
);

-- What has to be taken before a passive opens: other passives, or an ascendancy.
-- Filled by: get_passives
CREATE TABLE "passive_need" (
  "passive_id" INTEGER NOT NULL REFERENCES passive(id),
  "n" INTEGER NOT NULL,
  "needs_id" INTEGER REFERENCES passive(id),
  "ascendancy" TEXT REFERENCES ascendancy(name),
  PRIMARY KEY ("passive_id", "n")
);

-- Every place on the tree, by the id builds and the ladder use, also those a patch took away (now 0): attribute nodes, sockets, starts and the pictures of a mastery too.
-- kind: small, notable, keystone, attribute, jewel socket, quest reward, ascendancy start, class start or picture. What a node says is in "passive_line", by "passive_node".
-- Filled by: get_passives
CREATE TABLE "tree_node" (
  "node" INT PRIMARY KEY,
  "now" INTEGER NOT NULL,
  "name" TEXT,
  "kind" TEXT,
  "ascendancy" TEXT REFERENCES ascendancy(name),
  "source_id" INTEGER REFERENCES source(id)
);

-- The places on the tree where a passive sits.
-- Filled by: get_passives
CREATE TABLE "passive_node" (
  "passive_id" INTEGER NOT NULL REFERENCES passive(id),
  "node" INTEGER PRIMARY KEY REFERENCES tree_node(node)
);

-- What a patch did to the tree.
-- Filled by: get_passives
CREATE TABLE "passive_change" (
  "from_version" TEXT NOT NULL,
  "to_version" TEXT NOT NULL,
  "node" INTEGER NOT NULL REFERENCES tree_node(node),
  "change" TEXT NOT NULL,
  "name_old" TEXT,
  "name_new" TEXT,
  "kind" TEXT,
  "ascendancy" TEXT REFERENCES ascendancy(name),
  "source_id" INTEGER REFERENCES source(id),
  PRIMARY KEY ("from_version", "to_version", "node")
);

-- What a changed passive said before ("old") and says since ("new"), line by line.
-- Filled by: get_passives
CREATE TABLE "passive_change_line" (
  "from_version" TEXT NOT NULL,
  "to_version" TEXT NOT NULL,
  "node" INTEGER NOT NULL,
  "side" TEXT NOT NULL CHECK ("side" IN ('old', 'new')),
  "n" INTEGER NOT NULL,
  "text" TEXT NOT NULL,
  PRIMARY KEY ("from_version", "to_version", "node", "side", "n"),
  FOREIGN KEY ("from_version", "to_version", "node") REFERENCES passive_change("from_version", "to_version", "node")
);

-- The atlas tree.
-- Filled by: get_atlas
CREATE TABLE "atlas_passive" (
  "id" TEXT PRIMARY KEY,
  "tree" TEXT NOT NULL,
  "section" TEXT,
  "name" TEXT NOT NULL,
  "kind" TEXT NOT NULL,
  "source_id" INTEGER REFERENCES source(id)
);

-- The numbers behind an atlas passive, in the client's own stat names.
-- Filled by: get_atlas
CREATE TABLE "atlas_passive_stat" (
  "passive_id" TEXT NOT NULL REFERENCES atlas_passive(id),
  "stat" TEXT NOT NULL REFERENCES client_stat(id),
  "value" REAL,
  PRIMARY KEY ("passive_id", "stat")
);

-- Every name a monster can have. A boss has several rows in "monster" under one name, so an area names its bosses by this.
-- Filled by: get_monsters
CREATE TABLE "monster_name" (
  "name" TEXT PRIMARY KEY
);

-- Every monster, including bosses.
-- Filled by: get_monsters
CREATE TABLE "monster" (
  "id" TEXT PRIMARY KEY,
  "name" TEXT NOT NULL REFERENCES monster_name(name),
  "type" TEXT NOT NULL,
  "life" INTEGER,
  "damage" INTEGER,
  "attack_ms" INTEGER,
  "reach" INTEGER,
  "speed" INTEGER,
  "armour" INTEGER,
  "evasion" INTEGER,
  "energy_shield" INTEGER,
  "spirit" INTEGER,
  "obtainable" TEXT NOT NULL,
  "why_not" TEXT,
  "source_id" INTEGER REFERENCES source(id)
);

-- The sets of resistances, by name. What each gives is in "resist_value".
-- Filled by: get_monsters
CREATE TABLE "resist_set" (
  "id" TEXT PRIMARY KEY
);

-- Where a monster is said to appear. "place" is the source's word, "area_id" the area it means where only one fits.
-- Filled by: get_monsters
CREATE TABLE "monster_area" (
  "monster_id" TEXT NOT NULL REFERENCES monster(id),
  "n" INTEGER NOT NULL,
  "place" TEXT NOT NULL,
  "area_id" TEXT REFERENCES area(id),
  PRIMARY KEY ("monster_id", "n")
);

-- Which resistance sets a monster has.
-- Filled by: get_monsters
CREATE TABLE "monster_resist" (
  "monster_id" TEXT NOT NULL REFERENCES monster(id),
  "resist_set" TEXT NOT NULL REFERENCES resist_set(id),
  PRIMARY KEY ("monster_id", "resist_set")
);

-- What each set gives, by rarity and level.
-- Filled by: get_monsters
CREATE TABLE "resist_value" (
  "resist_set" TEXT NOT NULL REFERENCES resist_set(id),
  "element" TEXT NOT NULL,
  "rarity" TEXT NOT NULL,
  "from_level" INTEGER NOT NULL,
  "value" INTEGER NOT NULL,
  "source_id" INTEGER REFERENCES source(id),
  PRIMARY KEY ("resist_set", "element", "rarity", "from_level")
);

-- Base life at each monster level.
-- Filled by: get_monsters
CREATE TABLE "monster_base" (
  "level" INTEGER PRIMARY KEY,
  "life" INTEGER NOT NULL,
  "source_id" INTEGER REFERENCES source(id)
);

-- Campaign areas, maps, towns and hideouts.
-- Filled by: get_areas
CREATE TABLE "area" (
  "id" TEXT PRIMARY KEY,
  "name" TEXT NOT NULL,
  "act" INTEGER,
  "level" INTEGER,
  "kind" TEXT NOT NULL,
  "waypoint" INTEGER NOT NULL,
  "town" TEXT REFERENCES area(id),
  "reach" TEXT,
  "source_id" INTEGER REFERENCES source(id)
);

-- The bosses of an area, by name.
-- Filled by: get_areas
CREATE TABLE "area_boss" (
  "area_id" TEXT NOT NULL REFERENCES area(id),
  "n" INTEGER NOT NULL,
  "boss" TEXT NOT NULL REFERENCES monster_name(name),
  PRIMARY KEY ("area_id", "n")
);

-- Which areas join.
-- Filled by: get_areas
CREATE TABLE "area_link" (
  "area_id" TEXT NOT NULL REFERENCES area(id),
  "to_id" TEXT NOT NULL REFERENCES area(id),
  PRIMARY KEY ("area_id", "to_id")
);

-- The stages a build is made in: 20 levels each up to 80, then maps by tier. `level` is where gems, gear and points are judged, `boss` the preset of juice_boss.py.
-- Filled by: data/build-stages (in Git)
CREATE TABLE "build_stage" (
  "id" TEXT PRIMARY KEY,
  "name" TEXT NOT NULL,
  "from_level" INTEGER NOT NULL,
  "to_level" INTEGER NOT NULL,
  "level" INTEGER NOT NULL,
  "boss" TEXT,
  "about" TEXT NOT NULL,
  "source_id" INTEGER REFERENCES source(id)
);

-- What a character has from a level on: passive points from quests, and the penalty to fire, cold and lightning resistance.
-- Filled by: data/build-stages (in Git)
CREATE TABLE "level_step" (
  "level" INTEGER PRIMARY KEY,
  "quest_points" INTEGER NOT NULL,
  "penalty" INTEGER NOT NULL,
  "source_id" INTEGER REFERENCES source(id)
);

-- An Affinity, granted by a unique such as Pale Sovereign's Demand. `tag` is the modifier tag it counts on equipped items.
-- Filled by: get_affinities
CREATE TABLE "affinity" (
  "id" TEXT PRIMARY KEY,
  "name" TEXT NOT NULL,
  "rank" TEXT NOT NULL,
  "tag" TEXT NOT NULL,
  "source_id" INTEGER REFERENCES source(id)
);

-- What an Affinity grants, in order: bonus `n` needs `n` equipped items with a modifier of the tag.
-- Filled by: get_affinities
CREATE TABLE "affinity_bonus" (
  "affinity_id" TEXT NOT NULL REFERENCES affinity(id),
  "n" INTEGER NOT NULL,
  "text" TEXT NOT NULL,
  PRIMARY KEY ("affinity_id", "n")
);

-- The game's own definition of each highlighted word.
-- Filled by: get_keywords
CREATE TABLE "keyword" (
  "id" TEXT PRIMARY KEY,
  "term" TEXT NOT NULL,
  "text" TEXT NOT NULL,
  "source_id" INTEGER REFERENCES source(id)
);

-- The game's own tuning numbers.
-- Filled by: get_constants
CREATE TABLE "game_constant" (
  "id" TEXT PRIMARY KEY,
  "value" INTEGER NOT NULL,
  "divisor" INTEGER NOT NULL,
  "source_id" INTEGER REFERENCES source(id)
);

-- Achievements and league challenges.
-- Filled by: get_achievements
CREATE TABLE "achievement" (
  "id" TEXT PRIMARY KEY,
  "name" TEXT NOT NULL,
  "objective" TEXT,
  "needs" TEXT,
  "source_id" INTEGER REFERENCES source(id)
);

-- The parts of an achievement.
-- Filled by: get_achievements
CREATE TABLE "achievement_part" (
  "achievement_id" TEXT NOT NULL REFERENCES achievement(id),
  "n" INTEGER NOT NULL,
  "part" TEXT NOT NULL,
  PRIMARY KEY ("achievement_id", "n")
);

-- Hideout decorations that exist in PoE2. The id is the hash a .hideout file uses; variations counts its looks (0 for people and stashes).
-- Filled by: get_decorations
CREATE TABLE "decoration" (
  "id" TEXT PRIMARY KEY,
  "name" TEXT NOT NULL,
  "category" TEXT,
  "paid" INTEGER,
  "variations" INTEGER,
  "picture" TEXT,
  "source_id" INTEGER REFERENCES source(id)
);

-- The hideouts a decoration comes with.
-- Filled by: get_decorations
CREATE TABLE "decoration_hideout" (
  "decoration_id" TEXT NOT NULL REFERENCES decoration(id),
  "area_id" TEXT NOT NULL REFERENCES area(id),
  PRIMARY KEY ("decoration_id", "area_id")
);

-- The client's file for each look of a decoration; "variation" is the number a .hideout file uses.
-- Filled by: get_decorations
CREATE TABLE "decoration_model" (
  "decoration_id" TEXT NOT NULL REFERENCES decoration(id),
  "variation" INTEGER NOT NULL,
  "model" TEXT NOT NULL,
  PRIMARY KEY ("decoration_id", "variation")
);

-- The site's id for each modifier, so links work.
-- Filled by: get_trade_names
CREATE TABLE "trade_stat" (
  "id" TEXT NOT NULL,
  "text" TEXT NOT NULL,
  "source_id" INTEGER REFERENCES source(id),
  PRIMARY KEY ("id", "text")
);

-- Where a trade site modifier can come from: explicit, implicit, crafted, enchant, rune, desecrated.
-- Filled by: get_trade_names
CREATE TABLE "trade_stat_kind" (
  "id" TEXT NOT NULL,
  "text" TEXT NOT NULL,
  "kind" TEXT NOT NULL,
  PRIMARY KEY ("id", "text", "kind"),
  FOREIGN KEY ("id", "text") REFERENCES trade_stat("id", "text")
);

-- The site's item names.
-- Filled by: get_trade_names
CREATE TABLE "trade_item" (
  "group_name" TEXT NOT NULL,
  "unique_name" TEXT NOT NULL,
  "type" TEXT NOT NULL REFERENCES item_name(name),
  "variant" TEXT NOT NULL,
  "source_id" INTEGER REFERENCES source(id),
  "of_unique" TEXT GENERATED ALWAYS AS (NULLIF("unique_name", '')) REFERENCES item_name(name),
  PRIMARY KEY ("group_name", "unique_name", "type", "variant")
);

-- The site's search filters.
-- Filled by: ships in Git, loaded by setup
CREATE TABLE "trade_filter" (
  "id" TEXT PRIMARY KEY,
  "group_name" TEXT NOT NULL,
  "text" TEXT,
  "source_id" INTEGER REFERENCES source(id)
);

-- The choices of a filter.
-- Filled by: ships in Git, loaded by setup
CREATE TABLE "trade_filter_option" (
  "filter_id" TEXT NOT NULL REFERENCES trade_filter(id),
  "n" INTEGER NOT NULL,
  "id" TEXT NOT NULL,
  "text" TEXT,
  PRIMARY KEY ("filter_id", "n")
);

-- The leagues the trade site offers, the current one first.
-- Filled by: ships in Git, loaded by setup
CREATE TABLE "trade_league" (
  "n" INTEGER PRIMARY KEY,
  "name" TEXT NOT NULL UNIQUE
);

-- The character level a lineage support asks for.
-- Filled by: get_gems
CREATE TABLE "lineage_level" (
  "name" TEXT PRIMARY KEY REFERENCES item_name(name),
  "level" INTEGER,
  "source_id" INTEGER REFERENCES source(id)
);

-- What a passive did for the damage and effective life of builds in Path of Building, summed up over runs in the same kind of build.
-- node: empty for one that has left the tree since. context: words for the kind of build, with a space between. The runs of your own builds are in the records, table "delta".
-- Filled by: ships with the toolkit
CREATE TABLE "passive_weight" (
  "id" INTEGER PRIMARY KEY,
  "node" INTEGER REFERENCES tree_node(node),
  "name" TEXT NOT NULL,
  "change_kind" TEXT NOT NULL,
  "method" TEXT NOT NULL,
  "context" TEXT NOT NULL,
  "runs" INTEGER NOT NULL,
  "points" REAL,
  "dps_percent" REAL,
  "ehp_percent" REAL,
  "game_version" TEXT NOT NULL,
  "pob_commit" TEXT,
  "source_id" INTEGER REFERENCES source(id)
);

CREATE INDEX "passive_weight_name" ON "passive_weight" ("name" COLLATE NOCASE);
CREATE INDEX "item_base_name" ON "item_base" ("name" COLLATE NOCASE);
CREATE INDEX "unique_item_name" ON "unique_item" ("name" COLLATE NOCASE);
CREATE INDEX "gem_name" ON "gem" ("name" COLLATE NOCASE);
CREATE INDEX "passive_name" ON "passive" ("name" COLLATE NOCASE);
CREATE INDEX "monster_by_name" ON "monster" ("name" COLLATE NOCASE);
CREATE INDEX "keyword_term" ON "keyword" ("term" COLLATE NOCASE);
CREATE INDEX "pool_modifier_modifier" ON "pool_modifier" ("modifier_id");

-- What a wombgift costs and gives, one row a rate. kind: points, hiveblood (by level), birth and refined birth (counts), lowest level of an
-- item, and the estimates (orb share, special share, modifier weight...). evidence: game, log or estimate. Tool get_wombgift_rates reads it.
-- Filled by: get_wombgift_rates
CREATE TABLE "wombgift_rate" (
  "id" INTEGER PRIMARY KEY,
  "kind" TEXT NOT NULL,
  "gift" TEXT NOT NULL,
  "item" TEXT NOT NULL,
  "level" INTEGER,
  "value" REAL NOT NULL,
  "evidence" TEXT NOT NULL,
  "basis" TEXT NOT NULL,
  "of_gift" TEXT GENERATED ALWAYS AS (NULLIF(NULLIF("gift", 'any'), '')) REFERENCES wombgift(name),
  "source_id" INTEGER REFERENCES source(id)
);

-- The Genesis Tree's nodes. Where a node is drawn is not here: projects/wombgift-planner/app/womb-map.js. Tool get_wombgift_tree reads it.
-- Filled by: get_wombgift_tree
CREATE TABLE "wombgift_node" (
  "id" TEXT PRIMARY KEY,
  "gift" TEXT NOT NULL REFERENCES wombgift(name),
  "name" TEXT NOT NULL,
  "kind" TEXT NOT NULL,
  "icon" TEXT,
  "start" INTEGER NOT NULL,
  "source_id" INTEGER REFERENCES source(id)
);

-- What a node of the Genesis Tree says, line by line.
-- Filled by: get_wombgift_tree
CREATE TABLE "wombgift_line" (
  "node_id" TEXT NOT NULL REFERENCES wombgift_node(id),
  "n" INTEGER NOT NULL,
  "text" TEXT NOT NULL,
  PRIMARY KEY ("node_id", "n")
);

-- What a node does, in the client's own stat names.
-- Filled by: get_wombgift_tree
CREATE TABLE "wombgift_effect" (
  "node_id" TEXT NOT NULL REFERENCES wombgift_node(id),
  "stat" TEXT NOT NULL REFERENCES client_stat(id),
  "value" INTEGER NOT NULL,
  PRIMARY KEY ("node_id", "stat")
);

-- Which nodes are joined. Each link stands under both of its nodes.
-- Filled by: get_wombgift_tree
CREATE TABLE "wombgift_link" (
  "node_id" TEXT NOT NULL REFERENCES wombgift_node(id),
  "to_id" TEXT NOT NULL REFERENCES wombgift_node(id),
  PRIMARY KEY ("node_id", "to_id")
);

-- The atlas trees by name. "place" is their order in the game.
CREATE TABLE "atlas_tree" (
  "name" TEXT PRIMARY KEY,
  "place" INTEGER NOT NULL
);

INSERT INTO "atlas_tree" VALUES ('Core', 1), ('Incursion', 2), ('Breach', 3), ('Delirium', 4), ('Ritual', 5), ('Abyss', 6), ('Expedition', 7);

-- The atlas trees as the game draws them: every node of the main tree and the six league trees, with the game's own words, what opens it
-- and where it stands. tree: Core, Incursion (the Temple), Breach, Delirium, Ritual, Abyss, Expedition. Tool get_atlas_tree reads it.
-- Filled by: get_atlas_tree
CREATE TABLE "atlas_node" (
  "id" TEXT PRIMARY KEY,
  "tree" TEXT NOT NULL REFERENCES atlas_tree(name),
  "name" TEXT NOT NULL,
  "kind" TEXT NOT NULL,
  "free" INTEGER NOT NULL,
  "needs" TEXT NOT NULL,
  "x" INTEGER NOT NULL,
  "y" INTEGER NOT NULL,
  "icon" TEXT,
  "source_id" INTEGER REFERENCES source(id)
);

-- What can be picked on a node that offers a choice, in the game's order.
-- Filled by: get_atlas_tree
CREATE TABLE "atlas_option" (
  "node_id" TEXT NOT NULL REFERENCES atlas_node(id),
  "place" INTEGER NOT NULL,
  "name" TEXT NOT NULL,
  PRIMARY KEY ("node_id", "place"),
  UNIQUE ("node_id", "name")
);

-- What an atlas node says, line by line. "option" is the place of the choice that says it, 0 for the node itself.
-- Filled by: get_atlas_tree
CREATE TABLE "atlas_line" (
  "node_id" TEXT NOT NULL REFERENCES atlas_node(id),
  "option" INTEGER NOT NULL,
  "n" INTEGER NOT NULL,
  "text" TEXT NOT NULL,
  "of_option" INTEGER GENERATED ALWAYS AS (NULLIF("option", 0)),
  PRIMARY KEY ("node_id", "option", "n"),
  FOREIGN KEY ("node_id", "of_option") REFERENCES atlas_option("node_id", "place")
);

-- Which nodes are joined. Each link stands under both of its nodes.
-- Filled by: get_atlas_tree
CREATE TABLE "atlas_link" (
  "node_id" TEXT NOT NULL REFERENCES atlas_node(id),
  "to_id" TEXT NOT NULL REFERENCES atlas_node(id),
  PRIMARY KEY ("node_id", "to_id")
);

-- Every stat of the client: the pieces that modifiers, passives and buffs are made of. In a name, "+%" adds to others of its kind and "+%_final" multiplies.
-- semantic is the client's number for what is measured: mostly 1 a percentage, 3 a number, 4 yes or no (read from the names). virtual: worked out from other stats.
-- Filled by: get_client_stats
CREATE TABLE "client_stat" (
  "id" TEXT PRIMARY KEY,
  "semantic" INTEGER,
  "local" INTEGER NOT NULL,
  "weapon_local" INTEGER NOT NULL,
  "virtual" INTEGER NOT NULL,
  "not_for_minions" INTEGER NOT NULL,
  "source_id" INTEGER REFERENCES source(id)
);

-- Every buff and debuff of the client. Which stats it gives is in "buff_stat"; how strong it is, only the skill or item that applies it says.
-- merge_mode is the client's number for what a second one does; it has no names there. Seen: 13 ignite, chill, shock, Onslaught; 11 poison; 4 charges; 6 curses; 14 marks.
-- most: how many at once, where the client has a limit. count_stat and most_stat: the stats that hold the count and its limit.
-- Filled by: get_buffs
CREATE TABLE "buff" (
  "id" TEXT PRIMARY KEY,
  "name" TEXT NOT NULL,
  "text" TEXT NOT NULL,
  "hidden" INTEGER NOT NULL,
  "ends_on_death" INTEGER NOT NULL,
  "merge_mode" INTEGER NOT NULL,
  "most" INTEGER,
  "category" INTEGER NOT NULL,
  "works_by" TEXT NOT NULL,
  "from_skill" INTEGER NOT NULL,
  "count_stat" TEXT REFERENCES client_stat(id),
  "most_stat" TEXT REFERENCES client_stat(id),
  "source_id" INTEGER REFERENCES source(id)
);

-- The stats of a buff. kind: gives (its value comes from what applies it), gives fixed, flag (switched on while it lasts), on you (what modifiers check to know you have it).
-- Filled by: get_buffs
CREATE TABLE "buff_stat" (
  "buff_id" TEXT NOT NULL REFERENCES buff(id),
  "kind" TEXT NOT NULL,
  "n" INTEGER NOT NULL,
  "stat" TEXT NOT NULL REFERENCES client_stat(id),
  PRIMARY KEY ("buff_id", "kind", "n")
);

-- Every quest flag of the client. NEVER_SET is the game's own off switch: nothing sets it.
-- Filled by: get_dialogue
CREATE TABLE "quest_flag" (
  "id" TEXT PRIMARY KEY,
  "source_id" INTEGER REFERENCES source(id)
);

-- The people and things a player can talk to. "flag" is the quest flag the client keeps with one.
-- Filled by: get_dialogue
CREATE TABLE "npc" (
  "id" TEXT PRIMARY KEY,
  "name" TEXT NOT NULL,
  "flag" TEXT REFERENCES quest_flag(id),
  "source_id" INTEGER REFERENCES source(id)
);

-- Every dialogue option, by its row number in the client. Switched off: select l.id, n.name, l.text from npc_line l join npc n on n.id = l.npc_id join npc_line_flag f on f.line_id = l.id where f.kind = 'needs' and f.flag = 'NEVER_SET'.
-- Objects the same flag switches off are in no table of the client: the few there are stand in R-0692.
-- Filled by: get_dialogue
CREATE TABLE "npc_line" (
  "id" INT PRIMARY KEY,
  "npc_id" TEXT NOT NULL REFERENCES npc(id),
  "text" TEXT NOT NULL,
  "script" TEXT NOT NULL,
  "source_id" INTEGER REFERENCES source(id)
);

-- The quest flags of a dialogue option. kind: needs (all of them, or it doesn't show), blocked by (any of them hides it), sets (once it was picked).
-- Filled by: get_dialogue
CREATE TABLE "npc_line_flag" (
  "line_id" INT NOT NULL REFERENCES npc_line(id),
  "kind" TEXT NOT NULL,
  "n" INTEGER NOT NULL,
  "flag" TEXT NOT NULL REFERENCES quest_flag(id),
  PRIMARY KEY ("line_id", "kind", "n")
);

-- What an explicit modifier of rare or magic gloves becomes on a Martial Artist with Way of the Stonefist. Rolls as (3-5), lines apart by a newline.
-- comes_from: the essence, alloy or orb the modifier is from, where it isn't an ordinary one. Tool get_stonefist_gloves reads it.
-- Filled by: get_stonefist
CREATE TABLE "stonefist_change" (
  "id" INTEGER PRIMARY KEY,
  "side" TEXT NOT NULL,
  "comes_from" TEXT NOT NULL,
  "was" TEXT NOT NULL,
  "becomes" TEXT NOT NULL,
  "source_id" INTEGER REFERENCES source(id)
);

-- The modifiers with exactly that text. A few rare ones aren't in the modifier table, so they have none.
-- Filled by: get_stonefist
CREATE TABLE "stonefist_modifier" (
  "change_id" INTEGER NOT NULL REFERENCES stonefist_change(id),
  "modifier_id" TEXT NOT NULL REFERENCES modifier(id),
  PRIMARY KEY ("change_id", "modifier_id")
);

-- Every state a line of the game waits for or brings about: yours ("Surrounded", "On Low Life") or the enemy's ("Blinded"). setting: Path of Building's tick for it; its numbers
-- count no line that waits for one that is off. rule: what PoB says of it, where the game's own glossary has no entry (keyword_id).
-- Filled by: get_conditions
CREATE TABLE "condition" (
  "id" TEXT PRIMARY KEY,
  "name" TEXT NOT NULL,
  "who" TEXT NOT NULL CHECK ("who" IN ('player', 'enemy')),
  "rule" TEXT,
  "setting" TEXT,
  "label" TEXT NOT NULL,
  "keyword_id" TEXT REFERENCES keyword(id),
  "source_id" INTEGER REFERENCES source(id)
);

-- What brings a state about, one line of one thing. does: makes it so, eases it (amount: how much, at the best roll), turns its effect round, or prevents it.
-- pob: 1 when Path of Building reads the line, 0 when it was sorted by its words, so PoB's numbers leave it out.
-- Filled by: get_conditions
CREATE TABLE "condition_enabler" (
  "condition_id" TEXT NOT NULL REFERENCES condition(id),
  "id" TEXT PRIMARY KEY,
  "does" TEXT NOT NULL CHECK ("does" IN ('makes', 'eases', 'turns', 'prevents')),
  "amount" REAL,
  "unique_id" TEXT REFERENCES unique_item(id),
  "node" INTEGER REFERENCES tree_node(node),
  "gem_id" TEXT REFERENCES gem(id),
  "modifier_id" TEXT REFERENCES modifier(id),
  "item" TEXT REFERENCES item_name(name),
  "line" TEXT NOT NULL,
  "pob" INTEGER NOT NULL,
  CHECK (("unique_id" IS NOT NULL) + ("node" IS NOT NULL) + ("gem_id" IS NOT NULL) + ("modifier_id" IS NOT NULL) + ("item" IS NOT NULL) = 1)
);

-- What a state switches on, one line of one thing. pob as above. node is one place of the passive; "passive_node" has the others.
-- Filled by: get_conditions
CREATE TABLE "condition_payoff" (
  "condition_id" TEXT NOT NULL REFERENCES condition(id),
  "id" TEXT PRIMARY KEY,
  "unique_id" TEXT REFERENCES unique_item(id),
  "node" INTEGER REFERENCES tree_node(node),
  "gem_id" TEXT REFERENCES gem(id),
  "modifier_id" TEXT REFERENCES modifier(id),
  "item" TEXT REFERENCES item_name(name),
  "line" TEXT NOT NULL,
  "pob" INTEGER NOT NULL,
  CHECK (("unique_id" IS NOT NULL) + ("node" IS NOT NULL) + ("gem_id" IS NOT NULL) + ("modifier_id" IS NOT NULL) + ("item" IS NOT NULL) = 1)
);

-- Every place on the passive tree as Path of Building draws it. Its options and lines are in its source_row (tools/tree_path.py).
-- Filled by: get_pob_facts
CREATE TABLE "pob_place" (
  "node" INTEGER PRIMARY KEY REFERENCES tree_node(node),
  "group_id" INTEGER,
  "orbit" INTEGER,
  "orbit_index" INTEGER,
  "client_id" TEXT,
  "source_id" INTEGER REFERENCES source(id)
);

-- A line between two places of the passive tree, written at one of its ends. A few lead to a place PoB does not have.
-- Filled by: get_pob_facts
CREATE TABLE "pob_link" (
  "node" INTEGER NOT NULL REFERENCES pob_place(node),
  "to_node" INTEGER NOT NULL,
  "orbit" INTEGER,
  PRIMARY KEY ("node", "to_node")
);

-- The rest of Path of Building's tree file, a row a part: groups and where they lie, classes and their ascendancies, constants, jewel sockets, pictures.
-- Filled by: get_pob_facts
CREATE TABLE "pob_tree_part" (
  "part" TEXT NOT NULL,
  "key" TEXT NOT NULL,
  "source_id" INTEGER REFERENCES source(id),
  PRIMARY KEY ("part", "key")
);

-- A stat of a skill that Path of Building counts. One that is missing here changes nothing in its numbers.
-- Filled by: get_pob_facts
CREATE TABLE "pob_stat" (
  "id" TEXT PRIMARY KEY,
  "source_id" INTEGER REFERENCES source(id)
);

-- What must hold before Path of Building counts a stat, such as Glory.
-- Filled by: get_pob_facts
CREATE TABLE "pob_stat_condition" (
  "stat_id" TEXT NOT NULL REFERENCES pob_stat(id),
  "n" INTEGER NOT NULL,
  "condition" TEXT NOT NULL,
  PRIMARY KEY ("stat_id", "n")
);

-- A skill as Path of Building works it out. `kind`: act (used), sup (support), other, minion, spectre. `forms`: how many ways to count it. `slows`: movement speed while using it.
-- Filled by: get_pob_facts
CREATE TABLE "pob_skill" (
  "id" TEXT PRIMARY KEY,
  "name" TEXT,
  "kind" TEXT NOT NULL,
  "attack" INTEGER NOT NULL,
  "forms" INTEGER NOT NULL,
  "slows" INTEGER,
  "source_id" INTEGER REFERENCES source(id)
);

-- What a skill needs and does at each gem level: the character level, and its share of attack damage (1 is all of it).
-- Filled by: get_pob_facts
CREATE TABLE "pob_skill_level" (
  "skill_id" TEXT NOT NULL REFERENCES pob_skill(id),
  "level" INTEGER NOT NULL,
  "needs_level" INTEGER,
  "damage" REAL,
  PRIMARY KEY ("skill_id", "level")
);

-- The stats a support gives.
-- Filled by: get_pob_facts
CREATE TABLE "pob_skill_stat" (
  "skill_id" TEXT NOT NULL REFERENCES pob_skill(id),
  "stat_id" TEXT NOT NULL,
  PRIMARY KEY ("skill_id", "stat_id")
);

-- A gem as a build file names it.
-- Filled by: get_pob_facts
CREATE TABLE "pob_gem" (
  "id" TEXT PRIMARY KEY,
  "name" TEXT NOT NULL,
  "support" INTEGER NOT NULL,
  "tier" INTEGER NOT NULL,
  "family" TEXT,
  "source_id" INTEGER REFERENCES source(id)
);

-- The other ids a build file can have for a gem, some from before it was changed.
-- Filled by: get_pob_facts
CREATE TABLE "pob_gem_id" (
  "gem_id" TEXT NOT NULL REFERENCES pob_gem(id),
  "game_id" TEXT NOT NULL,
  PRIMARY KEY ("gem_id", "game_id")
);

-- The skills a gem gives, in order: a crossbow's ammunition first, then its bolts.
-- Filled by: get_pob_facts
CREATE TABLE "pob_gem_skill" (
  "gem_id" TEXT NOT NULL REFERENCES pob_gem(id),
  "n" INTEGER NOT NULL,
  "skill_id" TEXT REFERENCES pob_skill(id),
  PRIMARY KEY ("gem_id", "n")
);

-- What only Path of Building tells of a base: its sockets with the two a corruption can add, and what a flask gives back.
-- Filled by: get_pob_facts
CREATE TABLE "pob_base" (
  "id" TEXT PRIMARY KEY REFERENCES item_base(id),
  "name" TEXT NOT NULL,
  "sockets" INTEGER,
  "attacks_per_second" REAL,
  "gives" TEXT,
  "amount" INTEGER,
  "seconds" REAL,
  "charges_used" INTEGER,
  "charges" INTEGER,
  "source_id" INTEGER REFERENCES source(id)
);

-- A weapon base's damage by type: the client's own table adds elemental damage to the physical.
-- Filled by: get_pob_facts
CREATE TABLE "pob_base_hit" (
  "base_id" TEXT NOT NULL REFERENCES pob_base(id),
  "type" TEXT NOT NULL,
  "low" REAL NOT NULL,
  "high" REAL NOT NULL,
  PRIMARY KEY ("base_id", "type")
);

-- A unique that takes jewels, and how many; and a unique jewel of which one character may have only some in the tree: most, and the kind that counts together.
-- Filled by: get_pob_facts
CREATE TABLE "unique_jewels" (
  "name" TEXT PRIMARY KEY REFERENCES item_name(name),
  "jewels" INTEGER NOT NULL,
  "most" INTEGER,
  "most_of" TEXT,
  "source_id" INTEGER REFERENCES source(id)
);

-- A monster that a Spectre or companion gem can be bound to, by Path of Building's id.
-- Filled by: get_pob_facts
CREATE TABLE "spectre" (
  "id" TEXT PRIMARY KEY REFERENCES monster(id),
  "name" TEXT NOT NULL,
  "source_id" INTEGER REFERENCES source(id)
);
