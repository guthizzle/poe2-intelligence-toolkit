-- The game's data, one database in every copy: db/game.sqlite, built by tools/db.py from what the get_ commands fetched.
-- It can always be built again, so nothing is ever saved in it by hand. Decision 0030.
-- "record" keeps the source's row whole, as JSON. The other columns are for searching and joining.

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
  "command" TEXT NOT NULL
);

-- Every weapon, armour, jewel, waystone, rune and other base.
-- Filled by: get_items
CREATE TABLE "item_base" (
  "id" TEXT PRIMARY KEY,
  "name" TEXT NOT NULL,
  "class" TEXT NOT NULL,
  "domain" TEXT NOT NULL,
  "drop_level" INTEGER,
  "level" INTEGER,
  "strength" INTEGER,
  "dexterity" INTEGER,
  "intelligence" INTEGER,
  "properties" TEXT,
  "width" INTEGER,
  "height" INTEGER,
  "pool" TEXT,
  "class_name" TEXT,
  "release_state" TEXT,
  "obtainable" TEXT NOT NULL,
  "why_not" TEXT,
  "source_id" INTEGER REFERENCES source(id),
  "record" TEXT
);

-- The fixed lines and granted skills on a base.
-- Filled by: get_items
CREATE TABLE "base_line" (
  "base_id" TEXT NOT NULL REFERENCES item_base(id),
  "n" INTEGER NOT NULL,
  "kind" TEXT NOT NULL,
  "modifier_id" TEXT,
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

-- Every modifier an item can have.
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
  "source_id" INTEGER REFERENCES source(id),
  "record" TEXT
);

-- The numbers behind a modifier.
-- Filled by: get_modifiers
CREATE TABLE "modifier_stat" (
  "modifier_id" TEXT NOT NULL REFERENCES modifier(id),
  "n" INTEGER NOT NULL,
  "stat" TEXT NOT NULL,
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
  "pool" TEXT NOT NULL,
  "tier" INTEGER,
  "weight" INTEGER,
  PRIMARY KEY ("pool", "modifier_id")
);

-- What each essence or alloy adds to each kind of item.
-- Filled by: get_modifiers
CREATE TABLE "essence" (
  "name" TEXT NOT NULL,
  "tier" INTEGER,
  "target" TEXT NOT NULL,
  "classes" TEXT NOT NULL,
  "modifier_id" TEXT NOT NULL,
  "text" TEXT,
  "source_id" INTEGER REFERENCES source(id),
  "record" TEXT,
  PRIMARY KEY ("name", "target", "modifier_id")
);

-- Runes, soul cores and idols, one row per item they go in.
-- Filled by: get_modifiers
CREATE TABLE "socketable" (
  "name" TEXT NOT NULL,
  "type" TEXT NOT NULL,
  "level" INTEGER,
  "wear_limit" TEXT,
  "target" TEXT NOT NULL,
  "grants" TEXT NOT NULL,
  "bonded" TEXT,
  "obtainable" TEXT NOT NULL,
  "why_not" TEXT,
  "source_id" INTEGER REFERENCES source(id),
  "record" TEXT,
  PRIMARY KEY ("name", "target", "grants")
);

-- Every unique.
-- Filled by: get_uniques
CREATE TABLE "unique_item" (
  "id" TEXT PRIMARY KEY,
  "name" TEXT NOT NULL,
  "slot" TEXT NOT NULL,
  "class" TEXT NOT NULL,
  "base" TEXT NOT NULL,
  "level" INTEGER,
  "requirements" TEXT,
  "stats" TEXT NOT NULL,
  "change" TEXT,
  "renamed_from" TEXT,
  "league" TEXT,
  "flavour" TEXT,
  "note" TEXT,
  "mechanics" TEXT,
  "notes" TEXT,
  "corrections" TEXT,
  "url" TEXT,
  "obtainable" TEXT NOT NULL,
  "why_not" TEXT,
  "source_id" INTEGER REFERENCES source(id),
  "record" TEXT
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

-- Every skill, support, spirit and meta gem.
-- Filled by: get_gems
CREATE TABLE "gem" (
  "id" TEXT PRIMARY KEY,
  "name" TEXT NOT NULL,
  "game_id" TEXT,
  "name_now" TEXT NOT NULL,
  "kind" TEXT NOT NULL,
  "type" TEXT,
  "comes_from" TEXT,
  "colour" TEXT,
  "tier" INTEGER,
  "max_level" INTEGER,
  "tags" TEXT,
  "weapons" TEXT,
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
  "mechanics" TEXT,
  "obtainable" TEXT NOT NULL,
  "why_not" TEXT,
  "source_id" INTEGER REFERENCES source(id),
  "record" TEXT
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

-- What the gem does, line by line, at a level or from quality.
-- Filled by: get_gems
CREATE TABLE "gem_line" (
  "gem_id" TEXT NOT NULL REFERENCES gem(id),
  "level" INTEGER NOT NULL,
  "n" INTEGER NOT NULL,
  "text" TEXT NOT NULL,
  PRIMARY KEY ("gem_id", "level", "n")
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

-- Main tree and ascendancy passives.
-- Filled by: get_passives
CREATE TABLE "passive" (
  "id" INTEGER PRIMARY KEY,
  "name" TEXT NOT NULL,
  "kind" TEXT NOT NULL,
  "ascendancy" TEXT,
  "text" TEXT NOT NULL,
  "anoint" TEXT,
  "needs" TEXT,
  "obtainable" TEXT NOT NULL,
  "why_not" TEXT,
  "source_id" INTEGER REFERENCES source(id),
  "record" TEXT
);

-- The places on the tree where a passive sits.
-- Filled by: get_passives
CREATE TABLE "passive_node" (
  "passive_id" INTEGER NOT NULL REFERENCES passive(id),
  "node" INTEGER PRIMARY KEY
);

-- What a patch did to the tree.
-- Filled by: get_passives
CREATE TABLE "passive_change" (
  "from_version" TEXT NOT NULL,
  "to_version" TEXT NOT NULL,
  "node" INTEGER NOT NULL,
  "change" TEXT NOT NULL,
  "name_old" TEXT,
  "name_new" TEXT,
  "text_old" TEXT,
  "text_new" TEXT,
  "kind" TEXT,
  "ascendancy" TEXT,
  "what_changed" TEXT,
  "source_id" INTEGER REFERENCES source(id),
  "record" TEXT,
  PRIMARY KEY ("from_version", "to_version", "node")
);

-- The atlas tree.
-- Filled by: get_atlas
CREATE TABLE "atlas_passive" (
  "id" TEXT PRIMARY KEY,
  "tree" TEXT NOT NULL,
  "section" TEXT,
  "name" TEXT NOT NULL,
  "kind" TEXT NOT NULL,
  "stats" TEXT,
  "source_id" INTEGER REFERENCES source(id),
  "record" TEXT
);

-- Every monster, including bosses.
-- Filled by: get_monsters
CREATE TABLE "monster" (
  "id" TEXT PRIMARY KEY,
  "name" TEXT NOT NULL,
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
  "areas" TEXT,
  "obtainable" TEXT NOT NULL,
  "why_not" TEXT,
  "source_id" INTEGER REFERENCES source(id),
  "record" TEXT
);

-- Which resistance sets a monster has.
-- Filled by: get_monsters
CREATE TABLE "monster_resist" (
  "monster_id" TEXT NOT NULL REFERENCES monster(id),
  "resist_set" TEXT NOT NULL,
  PRIMARY KEY ("monster_id", "resist_set")
);

-- What each set gives, by rarity and level.
-- Filled by: get_monsters
CREATE TABLE "resist_value" (
  "resist_set" TEXT NOT NULL,
  "element" TEXT NOT NULL,
  "rarity" TEXT NOT NULL,
  "from_level" INTEGER NOT NULL,
  "value" INTEGER NOT NULL,
  "source_id" INTEGER REFERENCES source(id),
  "record" TEXT,
  PRIMARY KEY ("resist_set", "element", "rarity", "from_level")
);

-- Base life at each monster level.
-- Filled by: get_monsters
CREATE TABLE "monster_base" (
  "level" INTEGER PRIMARY KEY,
  "life" INTEGER NOT NULL,
  "source_id" INTEGER REFERENCES source(id),
  "record" TEXT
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
  "town" TEXT,
  "bosses" TEXT,
  "reach" TEXT,
  "source_id" INTEGER REFERENCES source(id),
  "record" TEXT
);

-- Which areas join.
-- Filled by: get_areas
CREATE TABLE "area_link" (
  "area_id" TEXT NOT NULL REFERENCES area(id),
  "to_id" TEXT NOT NULL REFERENCES area(id),
  PRIMARY KEY ("area_id", "to_id")
);

-- The game's own definition of each highlighted word.
-- Filled by: get_keywords
CREATE TABLE "keyword" (
  "id" TEXT PRIMARY KEY,
  "term" TEXT NOT NULL,
  "text" TEXT NOT NULL,
  "source_id" INTEGER REFERENCES source(id),
  "record" TEXT
);

-- The game's own tuning numbers.
-- Filled by: get_constants
CREATE TABLE "game_constant" (
  "id" TEXT PRIMARY KEY,
  "value" INTEGER NOT NULL,
  "divisor" INTEGER NOT NULL,
  "source_id" INTEGER REFERENCES source(id),
  "record" TEXT
);

-- Achievements and league challenges.
-- Filled by: get_achievements
CREATE TABLE "achievement" (
  "id" TEXT PRIMARY KEY,
  "name" TEXT NOT NULL,
  "objective" TEXT,
  "needs" TEXT,
  "parts" TEXT,
  "source_id" INTEGER REFERENCES source(id),
  "record" TEXT
);

-- Hideout decorations that exist in PoE2. The id is the hash a .hideout file uses; variations counts its looks (0 for people and stashes); hideouts names those it comes with; models are the client's files of its looks, in order.
-- Filled by: get_decorations
CREATE TABLE "decoration" (
  "id" TEXT PRIMARY KEY,
  "name" TEXT NOT NULL,
  "category" TEXT,
  "paid" INTEGER,
  "variations" INTEGER,
  "hideouts" TEXT,
  "picture" TEXT,
  "models" TEXT,
  "source_id" INTEGER REFERENCES source(id),
  "record" TEXT
);

-- The site's id for each modifier, so links work.
-- Filled by: get_trade_names
CREATE TABLE "trade_stat" (
  "id" TEXT NOT NULL,
  "text" TEXT NOT NULL,
  "kinds" TEXT NOT NULL,
  "source_id" INTEGER REFERENCES source(id),
  "record" TEXT,
  PRIMARY KEY ("id", "text")
);

-- The site's item names.
-- Filled by: get_trade_names
CREATE TABLE "trade_item" (
  "group_name" TEXT NOT NULL,
  "unique_name" TEXT NOT NULL,
  "type" TEXT NOT NULL,
  "variant" TEXT NOT NULL,
  "source_id" INTEGER REFERENCES source(id),
  "record" TEXT,
  PRIMARY KEY ("group_name", "unique_name", "type", "variant")
);

-- The site's search filters.
-- Filled by: ships in Git, loaded by setup
CREATE TABLE "trade_filter" (
  "id" TEXT PRIMARY KEY,
  "group_name" TEXT NOT NULL,
  "text" TEXT,
  "options" TEXT,
  "source_id" INTEGER REFERENCES source(id)
);

CREATE INDEX "item_base_name" ON "item_base" ("name" COLLATE NOCASE);
CREATE INDEX "unique_item_name" ON "unique_item" ("name" COLLATE NOCASE);
CREATE INDEX "gem_name" ON "gem" ("name" COLLATE NOCASE);
CREATE INDEX "passive_name" ON "passive" ("name" COLLATE NOCASE);
CREATE INDEX "monster_name" ON "monster" ("name" COLLATE NOCASE);
CREATE INDEX "keyword_term" ON "keyword" ("term" COLLATE NOCASE);
CREATE INDEX "pool_modifier_modifier" ON "pool_modifier" ("modifier_id");

-- What a wombgift costs and gives, one row a rate. kind: points, hiveblood (by level), birth and refined birth (counts), lowest level of an
-- item, and the estimates (orb share, special share, modifier weight...). evidence: game, log or estimate. Tool get_wombgift_rates reads it.
-- Filled by: get_wombgift_rates
CREATE TABLE "wombgift_rate" (
  "kind" TEXT NOT NULL,
  "gift" TEXT NOT NULL,
  "item" TEXT NOT NULL,
  "level" INTEGER,
  "value" REAL NOT NULL,
  "evidence" TEXT NOT NULL,
  "basis" TEXT NOT NULL,
  "source_id" INTEGER REFERENCES source(id),
  "record" TEXT
);

-- The Genesis Tree's nodes. Where a node is drawn is not here: projects/wombgift-planner/app/womb-map.js. Tool get_wombgift_tree reads it.
-- Filled by: get_wombgift_tree
CREATE TABLE "wombgift_node" (
  "id" TEXT PRIMARY KEY,
  "gift" TEXT NOT NULL,
  "name" TEXT NOT NULL,
  "kind" TEXT NOT NULL,
  "icon" TEXT,
  "start" INTEGER NOT NULL,
  "text" TEXT NOT NULL,
  "source_id" INTEGER REFERENCES source(id),
  "record" TEXT
);

-- What a node does, in the client's own stat names.
-- Filled by: get_wombgift_tree
CREATE TABLE "wombgift_effect" (
  "node_id" TEXT NOT NULL REFERENCES wombgift_node(id),
  "stat" TEXT NOT NULL,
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

-- The atlas trees as the game draws them: every node of the main tree and the six league trees, with the game's own words, what opens it
-- and where it stands. tree: Core, Incursion (the Temple), Breach, Delirium, Ritual, Abyss, Expedition. Tool get_atlas_tree reads it.
-- Filled by: get_atlas_tree
CREATE TABLE "atlas_node" (
  "id" TEXT PRIMARY KEY,
  "tree" TEXT NOT NULL,
  "name" TEXT NOT NULL,
  "kind" TEXT NOT NULL,
  "free" INTEGER NOT NULL,
  "needs" TEXT NOT NULL,
  "x" INTEGER NOT NULL,
  "y" INTEGER NOT NULL,
  "icon" TEXT,
  "text" TEXT NOT NULL,
  "source_id" INTEGER REFERENCES source(id),
  "record" TEXT
);

-- What can be picked on a node that offers a choice, in the game's order.
-- Filled by: get_atlas_tree
CREATE TABLE "atlas_option" (
  "node_id" TEXT NOT NULL REFERENCES atlas_node(id),
  "place" INTEGER NOT NULL,
  "name" TEXT NOT NULL,
  "text" TEXT NOT NULL,
  PRIMARY KEY ("node_id", "place")
);

-- Which nodes are joined. Each link stands under both of its nodes.
-- Filled by: get_atlas_tree
CREATE TABLE "atlas_link" (
  "node_id" TEXT NOT NULL REFERENCES atlas_node(id),
  "to_id" TEXT NOT NULL REFERENCES atlas_node(id),
  PRIMARY KEY ("node_id", "to_id")
);
