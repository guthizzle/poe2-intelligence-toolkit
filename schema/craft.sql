-- What crafting is made of: which items can be crafted, what every material and omen does, and which modifier weights are known.
-- Part of db/game.sqlite (tools/db.py). These rows are the source: change them here, with the library page that shows it, and nowhere else.
-- projects/craft-planner/rules.js is made from them (python tools/craft_sim.py rules), so the simulator and the route finder read the same rules.
-- Essences, alloys and runes have tables of their own in schema/game.sql: what they add comes from the game's files.

-- The kinds of item a material can be for.
CREATE TABLE "craft_kind" (
  "kind" TEXT PRIMARY KEY
);

INSERT INTO "craft_kind" VALUES ('weapon'), ('armour'), ('jewellery'), ('belt'), ('quiver'), ('jewel');

-- What an omen can work with: a family of materials that do the same at different strengths, or "crafted", the essences and alloys.
CREATE TABLE "craft_family" (
  "family" TEXT PRIMARY KEY
);

INSERT INTO "craft_family" VALUES ('Orb of Transmutation'), ('Orb of Augmentation'), ('Regal Orb'), ('Exalted Orb'), ('Chaos Orb'), ('Orb of Annulment'), ('Orb of Alchemy'),
  ('Fracturing Orb'), ('Divine Orb'), ('socket'), ('bone'), ('forge'), ('blood'), ('sanguar'), ('bloodstone'), ('other bone'), ('crafted');

-- Every item class that can carry modifiers. in_play 0: the game's files have it, but nobody can get one, so it is no gap in any data.
CREATE TABLE "craft_class" (
  "class" TEXT PRIMARY KEY REFERENCES item_class(class),
  "kind" TEXT NOT NULL REFERENCES craft_kind(kind),
  "martial" INTEGER NOT NULL,
  "sockets" INTEGER NOT NULL,
  "in_play" INTEGER NOT NULL,
  "evidence" TEXT
);

INSERT INTO "craft_class" VALUES
  ('Bow', 'weapon', 1, 2, 1, NULL),
  ('Claw', 'weapon', 1, 1, 0, 'The game''s files list 13 bases as released, but no saved listing and no ladder character has one (1.0.1, 2026-12-29); the owner confirms they don''t exist'),
  ('Crossbow', 'weapon', 1, 2, 1, NULL),
  ('Dagger', 'weapon', 1, 1, 1, NULL),
  ('Flail', 'weapon', 1, 1, 0, 'The game''s files list 21 bases as released, but no saved listing and no ladder character has one (1.0.1, 2026-12-29); the owner confirms they don''t exist'),
  ('Spear', 'weapon', 1, 1, 1, NULL),
  ('Talisman', 'weapon', 1, 2, 1, NULL),
  ('Warstaff', 'weapon', 1, 2, 1, NULL),
  ('One Hand Axe', 'weapon', 1, 1, 0, 'The game''s files list 21 bases as released, but no saved listing and no ladder character has one (1.0.1, 2026-12-29); the owner confirms they don''t exist'),
  ('One Hand Mace', 'weapon', 1, 1, 1, NULL),
  ('One Hand Sword', 'weapon', 1, 1, 1, NULL),
  ('Two Hand Axe', 'weapon', 1, 2, 0, 'The game''s files list 21 bases as released, but no saved listing and no ladder character has one (1.0.1, 2026-12-29); the owner confirms they don''t exist'),
  ('Two Hand Mace', 'weapon', 1, 2, 1, NULL),
  ('Two Hand Sword', 'weapon', 1, 2, 1, NULL),
  ('Wand', 'weapon', 0, 1, 1, NULL),
  ('Staff', 'weapon', 0, 2, 1, NULL),
  ('Sceptre', 'weapon', 0, 1, 1, NULL),
  ('Body Armour', 'armour', 0, 2, 1, NULL),
  ('Boots', 'armour', 0, 1, 1, NULL),
  ('Gloves', 'armour', 0, 1, 1, NULL),
  ('Helmet', 'armour', 0, 1, 1, NULL),
  ('Focus', 'armour', 0, 1, 1, NULL),
  ('Buckler', 'armour', 0, 1, 1, NULL),
  ('CrestShield', 'armour', 0, 1, 1, NULL),
  ('Targe', 'armour', 0, 1, 1, NULL),
  ('TowerShield', 'armour', 0, 1, 1, NULL),
  ('Amulet', 'jewellery', 0, 0, 1, NULL),
  ('Ring', 'jewellery', 0, 0, 1, NULL),
  ('Belt', 'belt', 0, 0, 1, NULL),
  ('Quiver', 'quiver', 0, 0, 1, NULL),
  ('Jewel', 'jewel', 0, 0, 1, NULL);

-- Every orb, bone, forgemark and bloodvial. least_level: the lowest modifier level it can bring (a line's best tier always stays possible).
-- most_item_level: it stops working above that item level. gold: the exchange's fee for one; empty when nobody has read it.
CREATE TABLE "craft_material" (
  "name" TEXT PRIMARY KEY REFERENCES item_name(name),
  "family" TEXT NOT NULL REFERENCES craft_family(family),
  "least_level" INTEGER NOT NULL,
  "most_item_level" INTEGER,
  "gold" INTEGER,
  "effect" TEXT NOT NULL,
  "page" TEXT NOT NULL
);

INSERT INTO "craft_material" VALUES
  ('Orb of Transmutation', 'Orb of Transmutation', 0, NULL, 50, 'Makes a normal item magic with one random line', 'crafting/currency'),
  ('Greater Orb of Transmutation', 'Orb of Transmutation', 44, NULL, 150, 'Makes a normal item magic with one random line', 'crafting/currency'),
  ('Perfect Orb of Transmutation', 'Orb of Transmutation', 70, NULL, 450, 'Makes a normal item magic with one random line', 'crafting/currency'),
  ('Orb of Augmentation', 'Orb of Augmentation', 0, NULL, 20, 'Adds a random line to a magic item with an open side', 'crafting/currency'),
  ('Greater Orb of Augmentation', 'Orb of Augmentation', 44, NULL, 60, 'Adds a random line to a magic item with an open side', 'crafting/currency'),
  ('Perfect Orb of Augmentation', 'Orb of Augmentation', 70, NULL, 180, 'Adds a random line to a magic item with an open side', 'crafting/currency'),
  ('Regal Orb', 'Regal Orb', 0, NULL, 120, 'Makes a magic item rare and adds one random line', 'crafting/currency'),
  ('Greater Regal Orb', 'Regal Orb', 35, NULL, 360, 'Makes a magic item rare and adds one random line', 'crafting/currency'),
  ('Perfect Regal Orb', 'Regal Orb', 50, NULL, 1000, 'Makes a magic item rare and adds one random line', 'crafting/currency'),
  ('Exalted Orb', 'Exalted Orb', 0, NULL, 120, 'Adds one random line to a rare item with an open place', 'crafting/currency'),
  ('Greater Exalted Orb', 'Exalted Orb', 35, NULL, 360, 'Adds one random line to a rare item with an open place', 'crafting/currency'),
  ('Perfect Exalted Orb', 'Exalted Orb', 50, NULL, 1000, 'Adds one random line to a rare item with an open place', 'crafting/currency'),
  ('Chaos Orb', 'Chaos Orb', 0, NULL, 160, 'Removes one random line of a rare item and adds one random line', 'crafting/currency'),
  ('Greater Chaos Orb', 'Chaos Orb', 35, NULL, 500, 'Removes one random line of a rare item and adds one random line', 'crafting/currency'),
  ('Perfect Chaos Orb', 'Chaos Orb', 50, NULL, 1500, 'Removes one random line of a rare item and adds one random line', 'crafting/currency'),
  ('Orb of Annulment', 'Orb of Annulment', 0, NULL, 1000, 'Removes one random line', 'crafting/currency'),
  ('Orb of Alchemy', 'Orb of Alchemy', 0, NULL, 200, 'Makes a normal or magic item rare with four random lines', 'crafting/currency'),
  ('Fracturing Orb', 'Fracturing Orb', 0, NULL, 1000, 'Locks one random line of a rare item with four or more; a bone''s line is never the one', 'crafting/currency'),
  ('Divine Orb', 'Divine Orb', 0, NULL, 800, 'Rolls the numbers of every line that isn''t locked again', 'crafting/currency'),
  ('Artificer''s Orb', 'socket', 0, NULL, NULL, 'Adds a rune socket', 'crafting/currency'),
  ('Gnawed Jawbone', 'bone', 0, 64, NULL, 'Adds a hidden line to a rare item; the Well of Souls then offers three to pick from, one of them always a bone''s own', 'crafting/desecration-and-forgemarks'),
  ('Preserved Jawbone', 'bone', 0, NULL, 540, 'Adds a hidden line to a rare item; the Well of Souls then offers three to pick from, one of them always a bone''s own', 'crafting/desecration-and-forgemarks'),
  ('Ancient Jawbone', 'bone', 40, NULL, NULL, 'Adds a hidden line to a rare item; the Well of Souls then offers three to pick from, one of them always a bone''s own', 'crafting/desecration-and-forgemarks'),
  ('Gnawed Rib', 'bone', 0, 64, NULL, 'Adds a hidden line to a rare item; the Well of Souls then offers three to pick from, one of them always a bone''s own', 'crafting/desecration-and-forgemarks'),
  ('Preserved Rib', 'bone', 0, NULL, NULL, 'Adds a hidden line to a rare item; the Well of Souls then offers three to pick from, one of them always a bone''s own', 'crafting/desecration-and-forgemarks'),
  ('Ancient Rib', 'bone', 40, NULL, NULL, 'Adds a hidden line to a rare item; the Well of Souls then offers three to pick from, one of them always a bone''s own', 'crafting/desecration-and-forgemarks'),
  ('Gnawed Collarbone', 'bone', 0, 64, NULL, 'Adds a hidden line to a rare item; the Well of Souls then offers three to pick from, one of them always a bone''s own', 'crafting/desecration-and-forgemarks'),
  ('Preserved Collarbone', 'bone', 0, NULL, NULL, 'Adds a hidden line to a rare item; the Well of Souls then offers three to pick from, one of them always a bone''s own', 'crafting/desecration-and-forgemarks'),
  ('Ancient Collarbone', 'bone', 40, NULL, NULL, 'Adds a hidden line to a rare item; the Well of Souls then offers three to pick from, one of them always a bone''s own', 'crafting/desecration-and-forgemarks'),
  ('Crimson Iron', 'forge', 0, 64, NULL, 'One on each line to replace, then reforge the item once at the Forgemaster''s Bench: each marked line becomes a random line of the same side, fractured, so it can''t change any more', 'crafting/desecration-and-forgemarks'),
  ('Sanguine Iron', 'forge', 35, NULL, NULL, 'One on each line to replace, then reforge the item once at the Forgemaster''s Bench: each marked line becomes a random line of the same side, fractured, so it can''t change any more', 'crafting/desecration-and-forgemarks'),
  ('Sovereign Iron', 'forge', 50, NULL, NULL, 'One on each line to replace, then reforge the item once at the Forgemaster''s Bench: each marked line becomes a random line of the same side, fractured, so it can''t change any more', 'crafting/desecration-and-forgemarks'),
  ('Scarlet Hide', 'forge', 0, 64, NULL, 'One on each line to replace, then reforge the item once at the Forgemaster''s Bench: each marked line becomes a random line of the same side, fractured, so it can''t change any more', 'crafting/desecration-and-forgemarks'),
  ('Incurable Hide', 'forge', 35, NULL, NULL, 'One on each line to replace, then reforge the item once at the Forgemaster''s Bench: each marked line becomes a random line of the same side, fractured, so it can''t change any more', 'crafting/desecration-and-forgemarks'),
  ('Undying Hide', 'forge', 50, NULL, NULL, 'One on each line to replace, then reforge the item once at the Forgemaster''s Bench: each marked line becomes a random line of the same side, fractured, so it can''t change any more', 'crafting/desecration-and-forgemarks'),
  ('Vermilion Gold', 'forge', 0, 64, NULL, 'One on each line to replace, then reforge the item once at the Forgemaster''s Bench: each marked line becomes a random line of the same side, fractured, so it can''t change any more', 'crafting/desecration-and-forgemarks'),
  ('Auric Gold', 'forge', 35, NULL, NULL, 'One on each line to replace, then reforge the item once at the Forgemaster''s Bench: each marked line becomes a random line of the same side, fractured, so it can''t change any more', 'crafting/desecration-and-forgemarks'),
  ('Eternal Gold', 'forge', 50, NULL, NULL, 'One on each line to replace, then reforge the item once at the Forgemaster''s Bench: each marked line becomes a random line of the same side, fractured, so it can''t change any more', 'crafting/desecration-and-forgemarks'),
  ('Bloodvial of Komaki', 'blood', 0, NULL, NULL, 'Put it on one suffix, then reforge the item at the Forgemaster''s Bench: that suffix becomes a random blood line, fractured, so it can''t change any more', 'crafting/desecration-and-forgemarks'),
  ('Bloodvial of Eldra', 'blood', 0, NULL, NULL, 'Put it on one suffix, then reforge the item at the Forgemaster''s Bench: that suffix becomes a random blood line, fractured, so it can''t change any more', 'crafting/desecration-and-forgemarks'),
  ('Bloodvial of Rithva', 'blood', 0, NULL, NULL, 'Put it on one suffix, then reforge the item at the Forgemaster''s Bench: that suffix becomes a random blood line, fractured, so it can''t change any more', 'crafting/desecration-and-forgemarks'),
  ('Bloodvial of Sevira', 'blood', 0, NULL, NULL, 'Put it on one suffix, then reforge the item at the Forgemaster''s Bench: that suffix becomes a random blood line, fractured, so it can''t change any more', 'crafting/desecration-and-forgemarks'),
  ('Sanguar Resin', 'sanguar', 0, 35, NULL, 'Raises one line a tier and locks it', 'crafting/desecration-and-forgemarks'),
  ('Sanguar Thread', 'sanguar', 0, 35, NULL, 'Raises one line a tier and locks it', 'crafting/desecration-and-forgemarks'),
  ('Raw Bloodstone', 'bloodstone', 0, NULL, NULL, 'Marks a jewel', 'crafting/desecration-and-forgemarks'),
  ('Altered Collarbone', 'other bone', 0, NULL, NULL, 'Adds a hidden line to a rare item, from Breach modifiers', 'crafting/desecration-and-forgemarks'),
  ('Preserved Cranium', 'bone', 0, NULL, NULL, 'Adds a hidden line to a rare jewel; each further one is likelier to destroy it, how likely nobody has published', 'crafting/desecration-and-forgemarks');

-- What a material works on. what: "rarity" (the item's rarity), "kind" (craft_class.kind) or "class" (craft_class.class).
CREATE TABLE "craft_material_fits" (
  "material" TEXT NOT NULL REFERENCES craft_material(name),
  "what" TEXT NOT NULL CHECK ("what" IN ('rarity', 'kind', 'class')),
  "value" TEXT NOT NULL CHECK ("what" != 'rarity' OR "value" IN ('normal', 'magic', 'rare')),
  "of_kind" TEXT GENERATED ALWAYS AS (CASE "what" WHEN 'kind' THEN "value" END) REFERENCES craft_kind(kind),
  "of_class" TEXT GENERATED ALWAYS AS (CASE "what" WHEN 'class' THEN "value" END) REFERENCES craft_class(class),
  PRIMARY KEY ("material", "what", "value")
);

INSERT INTO "craft_material_fits" VALUES
  ('Orb of Transmutation', 'rarity', 'normal'),
  ('Greater Orb of Transmutation', 'rarity', 'normal'),
  ('Perfect Orb of Transmutation', 'rarity', 'normal'),
  ('Orb of Augmentation', 'rarity', 'magic'),
  ('Greater Orb of Augmentation', 'rarity', 'magic'),
  ('Perfect Orb of Augmentation', 'rarity', 'magic'),
  ('Regal Orb', 'rarity', 'magic'),
  ('Greater Regal Orb', 'rarity', 'magic'),
  ('Perfect Regal Orb', 'rarity', 'magic'),
  ('Exalted Orb', 'rarity', 'rare'),
  ('Greater Exalted Orb', 'rarity', 'rare'),
  ('Perfect Exalted Orb', 'rarity', 'rare'),
  ('Chaos Orb', 'rarity', 'rare'),
  ('Greater Chaos Orb', 'rarity', 'rare'),
  ('Perfect Chaos Orb', 'rarity', 'rare'),
  ('Orb of Annulment', 'rarity', 'magic'),
  ('Orb of Annulment', 'rarity', 'rare'),
  ('Orb of Alchemy', 'rarity', 'normal'),
  ('Orb of Alchemy', 'rarity', 'magic'),
  ('Fracturing Orb', 'rarity', 'rare'),
  ('Divine Orb', 'rarity', 'magic'),
  ('Divine Orb', 'rarity', 'rare'),
  ('Artificer''s Orb', 'rarity', 'normal'),
  ('Artificer''s Orb', 'rarity', 'magic'),
  ('Artificer''s Orb', 'rarity', 'rare'),
  ('Gnawed Jawbone', 'rarity', 'rare'),
  ('Gnawed Jawbone', 'kind', 'weapon'),
  ('Gnawed Jawbone', 'kind', 'quiver'),
  ('Preserved Jawbone', 'rarity', 'rare'),
  ('Preserved Jawbone', 'kind', 'weapon'),
  ('Preserved Jawbone', 'kind', 'quiver'),
  ('Ancient Jawbone', 'rarity', 'rare'),
  ('Ancient Jawbone', 'kind', 'weapon'),
  ('Ancient Jawbone', 'kind', 'quiver'),
  ('Gnawed Rib', 'rarity', 'rare'),
  ('Gnawed Rib', 'kind', 'armour'),
  ('Preserved Rib', 'rarity', 'rare'),
  ('Preserved Rib', 'kind', 'armour'),
  ('Ancient Rib', 'rarity', 'rare'),
  ('Ancient Rib', 'kind', 'armour'),
  ('Gnawed Collarbone', 'rarity', 'rare'),
  ('Gnawed Collarbone', 'kind', 'jewellery'),
  ('Gnawed Collarbone', 'kind', 'belt'),
  ('Preserved Collarbone', 'rarity', 'rare'),
  ('Preserved Collarbone', 'kind', 'jewellery'),
  ('Preserved Collarbone', 'kind', 'belt'),
  ('Ancient Collarbone', 'rarity', 'rare'),
  ('Ancient Collarbone', 'kind', 'jewellery'),
  ('Ancient Collarbone', 'kind', 'belt'),
  ('Crimson Iron', 'rarity', 'rare'),
  ('Crimson Iron', 'kind', 'weapon'),
  ('Crimson Iron', 'kind', 'quiver'),
  ('Sanguine Iron', 'rarity', 'rare'),
  ('Sanguine Iron', 'kind', 'weapon'),
  ('Sanguine Iron', 'kind', 'quiver'),
  ('Sovereign Iron', 'rarity', 'rare'),
  ('Sovereign Iron', 'kind', 'weapon'),
  ('Sovereign Iron', 'kind', 'quiver'),
  ('Scarlet Hide', 'rarity', 'rare'),
  ('Scarlet Hide', 'kind', 'armour'),
  ('Scarlet Hide', 'kind', 'belt'),
  ('Incurable Hide', 'rarity', 'rare'),
  ('Incurable Hide', 'kind', 'armour'),
  ('Incurable Hide', 'kind', 'belt'),
  ('Undying Hide', 'rarity', 'rare'),
  ('Undying Hide', 'kind', 'armour'),
  ('Undying Hide', 'kind', 'belt'),
  ('Vermilion Gold', 'rarity', 'rare'),
  ('Vermilion Gold', 'kind', 'jewellery'),
  ('Auric Gold', 'rarity', 'rare'),
  ('Auric Gold', 'kind', 'jewellery'),
  ('Eternal Gold', 'rarity', 'rare'),
  ('Eternal Gold', 'kind', 'jewellery'),
  ('Bloodvial of Komaki', 'rarity', 'rare'),
  ('Bloodvial of Komaki', 'kind', 'weapon'),
  ('Bloodvial of Eldra', 'rarity', 'rare'),
  ('Bloodvial of Eldra', 'kind', 'armour'),
  ('Bloodvial of Rithva', 'rarity', 'rare'),
  ('Bloodvial of Rithva', 'kind', 'jewellery'),
  ('Bloodvial of Sevira', 'rarity', 'rare'),
  ('Bloodvial of Sevira', 'class', 'Amulet'),
  ('Bloodvial of Sevira', 'class', 'Belt'),
  ('Sanguar Resin', 'rarity', 'rare'),
  ('Sanguar Thread', 'rarity', 'rare'),
  ('Raw Bloodstone', 'rarity', 'rare'),
  ('Altered Collarbone', 'rarity', 'rare'),
  ('Preserved Cranium', 'rarity', 'rare'),
  ('Sanguar Resin', 'kind', 'weapon'),
  ('Sanguar Resin', 'class', 'Quiver'),
  ('Sanguar Thread', 'kind', 'armour'),
  ('Sanguar Thread', 'class', 'Belt'),
  ('Raw Bloodstone', 'class', 'Jewel'),
  ('Altered Collarbone', 'kind', 'jewellery'),
  ('Altered Collarbone', 'class', 'Belt'),
  ('Preserved Cranium', 'class', 'Jewel');

-- What each omen changes. changes: the material family it works with (craft_material.family; "crafted" is Perfect and special essences and alloys).
-- side: the side it limits the use to. joins: 1 when it may be used together with an omen that chooses a side. lord: the Abyssal lord a reveal is sure to be from.
CREATE TABLE "craft_omen" (
  "name" TEXT PRIMARY KEY REFERENCES item_name(name),
  "changes" TEXT NOT NULL REFERENCES craft_family(family),
  "side" TEXT CHECK ("side" IN ('prefix', 'suffix')),
  "joins" INTEGER NOT NULL,
  "lord" TEXT,
  "effect" TEXT NOT NULL,
  "page" TEXT NOT NULL
);

INSERT INTO "craft_omen" VALUES
  ('Omen of Sinistral Coronation', 'Regal Orb', 'prefix', 0, NULL, 'The added line is a prefix', 'crafting/omens'),
  ('Omen of Dextral Coronation', 'Regal Orb', 'suffix', 0, NULL, 'The added line is a suffix', 'crafting/omens'),
  ('Omen of Sinistral Exaltation', 'Exalted Orb', 'prefix', 0, NULL, 'The added line is a prefix', 'crafting/omens'),
  ('Omen of Dextral Exaltation', 'Exalted Orb', 'suffix', 0, NULL, 'The added line is a suffix', 'crafting/omens'),
  ('Omen of Sinistral Erasure', 'Chaos Orb', 'prefix', 0, NULL, 'Only a prefix is removed', 'crafting/omens'),
  ('Omen of Dextral Erasure', 'Chaos Orb', 'suffix', 0, NULL, 'Only a suffix is removed', 'crafting/omens'),
  ('Omen of Sinistral Annulment', 'Orb of Annulment', 'prefix', 0, NULL, 'Only a prefix is removed', 'crafting/omens'),
  ('Omen of Dextral Annulment', 'Orb of Annulment', 'suffix', 0, NULL, 'Only a suffix is removed', 'crafting/omens'),
  ('Omen of Sinistral Alchemy', 'Orb of Alchemy', 'prefix', 0, NULL, 'Three of the four lines are of the prefix side', 'crafting/omens'),
  ('Omen of Dextral Alchemy', 'Orb of Alchemy', 'suffix', 0, NULL, 'Three of the four lines are of the suffix side', 'crafting/omens'),
  ('Omen of Sinistral Crystallisation', 'crafted', 'prefix', 0, NULL, 'Only a prefix is removed', 'crafting/omens'),
  ('Omen of Dextral Crystallisation', 'crafted', 'suffix', 0, NULL, 'Only a suffix is removed', 'crafting/omens'),
  ('Omen of Sinistral Necromancy', 'bone', 'prefix', 0, NULL, 'The bone''s line is a prefix', 'crafting/omens'),
  ('Omen of Dextral Necromancy', 'bone', 'suffix', 0, NULL, 'The bone''s line is a suffix', 'crafting/omens'),
  ('Omen of Greater Exaltation', 'Exalted Orb', NULL, 1, NULL, 'Adds two lines instead of one', 'crafting/omens'),
  ('Omen of Whittling', 'Chaos Orb', NULL, 0, NULL, 'Removes the line with the lowest modifier level', 'crafting/omens'),
  ('Omen of Greater Annulment', 'Orb of Annulment', NULL, 1, NULL, 'Removes two lines instead of one', 'crafting/omens'),
  ('Omen of Light', 'Orb of Annulment', NULL, 0, NULL, 'Removes only a bone''s line', 'crafting/omens'),
  ('Omen of Sanctification', 'Divine Orb', NULL, 0, NULL, 'Every line''s number is multiplied by 0.78 to 1.22, each on its own, and nothing can be crafted on the item after it', 'crafting/omens'),
  ('Omen of Abyssal Echoes', 'bone', NULL, 1, NULL, 'The three choices can be rolled again once', 'crafting/omens'),
  ('Omen of the Sovereign', 'bone', NULL, 1, 'ulaman', 'A bone''s line of Ulaman is sure to be offered; weapons and jewellery only', 'crafting/omens'),
  ('Omen of the Liege', 'bone', NULL, 1, 'amanamu', 'A bone''s line of Amanamu is sure to be offered; weapons and jewellery only', 'crafting/omens'),
  ('Omen of the Blackblooded', 'bone', NULL, 1, 'kurgal', 'A bone''s line of Kurgal is sure to be offered; weapons and jewellery only', 'crafting/omens');

-- How long a craft is, roughly: no tool knows how long a person takes over it, so none gives minutes (the owner, 2027-01-01).
-- The first row that holds is the one: what it starts from (NULL: anything) and the most materials it uses on average (NULL: any number).
CREATE TABLE "craft_length" (
  "order" INTEGER PRIMARY KEY,
  "name" TEXT NOT NULL CHECK ("name" IN ('short', 'medium', 'long')),
  "from" TEXT CHECK ("from" IN ('normal', 'magic', 'rare')),
  "uses" REAL,
  "why" TEXT NOT NULL
);

INSERT INTO "craft_length" VALUES
  (1, 'short', 'rare', 5, 'the owner: a quick desecrated finish on a rare with five modifiers takes a minute'),
  (2, 'medium', NULL, 60, 'the owner: from crafting on a magic base to chaos rolling for Spirit'),
  (3, 'long', NULL, NULL, 'the owner: rolling for tier 2 physical damage, or for +3 on an amulet and above');

CREATE TABLE "craft_goal" (
  "name" TEXT PRIMARY KEY,
  "div" REAL NOT NULL,
  "why" TEXT NOT NULL
);

INSERT INTO "craft_goal" VALUES
  ('use', 0.02, 'assumed: what one more use of a material has to bring besides its price, or a plan clicks hundreds of times to save nothing'),
  ('craft', 10, 'the owner, 2027-01-01: 10 divines is fine at the lower end of a medium craft; a search aims at finished items that can bring as much. Nothing is left out for less'),
  ('short', 1.0, 'the owner, 2026-12-30: a small profit is fine when the craft is really quick. The number is ours'),
  ('medium', 10.0, 'the owner, 2027-01-01: 10 divines is fine at the lower end of a medium craft'),
  ('long', 20.0, 'the owner, 2026-12-30 and 2027-01-01: about 20 divines is the normal aim, and a long craft has to bring clearly more than a medium one');

-- Several items made at the same time: when a batch counts as very fast, what it then has to make, and what fits in the inventory (tools/craft_batch.py, decision 0079).
CREATE TABLE "craft_batch" (
  "name" TEXT PRIMARY KEY,
  "value" REAL NOT NULL,
  "why" TEXT NOT NULL
);

INSERT INTO "craft_batch" VALUES
  ('total', 40, 'the owner, 2027-01-02: about 40 divines for the usual batch is good when it is very fast'),
  ('fast', 5, 'ours: so many uses of a material on average for each item. The owner called a batch of 4 uses each very fast'),
  ('wide', 12, 'the game: cells of the inventory. The owner, 2027-01-02: a batch has to fit in one'),
  ('high', 5, 'the game: cells of the inventory'),
  ('stack', 10, 'ours, careful: omens stack to 10, and no material of a craft to less');

-- Runes that let an extra list of modifiers roll, by the list's name on the pool pages.
CREATE TABLE "craft_opener" (
  "rune" TEXT PRIMARY KEY REFERENCES item_name(name),
  "opens" TEXT NOT NULL,
  "page" TEXT NOT NULL
);

INSERT INTO "craft_opener" VALUES
  ('Uhtred''s Sidereus', 'chronomancy', 'crafting/currency'),
  ('Kolr''s Hunt', 'marksman', 'crafting/currency'),
  ('Katla''s Gloom', 'decay', 'crafting/currency'),
  ('Vorana''s Carnage', 'berserking', 'crafting/currency'),
  ('Thrud''s Might', 'destruction', 'crafting/currency'),
  ('Medved''s Tending', 'soul', 'crafting/currency');

-- Item types whose modifiers nobody has published weights for, and the type with much the same lines that lends its own. An assumption, always shown as one.
CREATE TABLE "craft_borrow" (
  "pool" TEXT PRIMARY KEY REFERENCES pool(id),
  "from_pool" TEXT NOT NULL REFERENCES pool(id),
  "why" TEXT NOT NULL
);

INSERT INTO "craft_borrow" VALUES
  ('two-hand-swords', 'two-hand-maces', 'Nobody has published its weights; weights borrowed between weapon types were right for 72% of the lines both have'),
  ('one-hand-swords', 'one-hand-maces', 'Nobody has published its weights; weights borrowed between weapon types were right for 72% of the lines both have'),
  ('crossbows-cannon', 'crossbows-plain', 'Nobody has published its weights; weights borrowed between weapon types were right for 72% of the lines both have'),
  ('body-armours-str-dex-int', 'body-armours-str-dex', 'Nobody has published its weights; weights borrowed between weapon types were right for 72% of the lines both have'),
  ('boots-str-dex-int', 'boots-str-dex', 'Nobody has published its weights; weights borrowed between weapon types were right for 72% of the lines both have'),
  ('gloves-str-dex-int', 'gloves-str-dex', 'Nobody has published its weights; weights borrowed between weapon types were right for 72% of the lines both have'),
  ('helmets-str-dex-int', 'helmets-str-dex', 'Nobody has published its weights; weights borrowed between weapon types were right for 72% of the lines both have');

-- What the lines a rune opens weigh. Nobody has published any, so a line much like one with a known weight takes that; the others count as the middle one of their side.
CREATE TABLE "craft_opener_weight" (
  "modifier_id" TEXT PRIMARY KEY REFERENCES modifier(id),
  "weight" REAL NOT NULL,
  "why" TEXT NOT NULL
);

INSERT INTO "craft_opener_weight" VALUES
  ('MarksmanInfluenceProjectileSkills1', 500, 'one crafter counted a +2 on gloves in 1 of 60 Perfect Orbs of Augmentation and 1 of 300 Chaos Orbs (December 2026); this weight gives 1 in 50 and 1 in 320. The same crafter''s 1 in 55 to 60 bone reveals would need about 900'),
  ('MarksmanInfluenceProjectileSkills2', 500, 'one crafter counted a +2 on gloves in 1 of 60 Perfect Orbs of Augmentation and 1 of 300 Chaos Orbs (December 2026); this weight gives 1 in 50 and 1 in 320. The same crafter''s 1 in 55 to 60 bone reveals would need about 900'),
  ('MarksmanInfluenceCriticalHitChance1', 1000, 'gloves'' own critical hit chance, lower tiers'),
  ('MarksmanInfluenceCriticalHitChance2', 500, 'gloves'' own critical hit chance, second tier'),
  ('MarksmanInfluenceCriticalHitChance3', 250, 'gloves'' own critical hit chance, best tier'),
  ('SoulInfluenceIncreasedLifePercent', 300, 'amulets'' increased maximum life'),
  ('SoulInfluenceIncreasedManaPercent', 300, 'amulets'' increased maximum mana'),
  ('SoulInfluenceIncreasedSpiritPercent', 300, 'amulets'' increased maximum life, the nearest line');

-- What each Liquid Emotion puts on a rare jewel: it removes a random line and adds this one, crafted (S-0566). A jewel gets the line that its colour can have; of two that
-- fit, either as likely (one guide). "line" and "side" only where the game's files give the modifier no id; "pool" where
-- such a line is for one colour only. The Ancient ones, for Time-Lost jewels, aren't here.
CREATE TABLE "craft_liquid" (
  "liquid" TEXT NOT NULL REFERENCES item_name(name),
  "n" INTEGER NOT NULL,
  "modifier_id" TEXT REFERENCES modifier(id),
  "line" TEXT,
  "side" TEXT,
  "pool" TEXT REFERENCES pool(id),
  PRIMARY KEY ("liquid", "n")
);

INSERT INTO "craft_liquid" VALUES
  ('Diluted Liquid Ire', 1, 'JewelArmour', NULL, NULL, NULL),
  ('Diluted Liquid Ire', 2, 'JewelEnergyShield', NULL, NULL, NULL),
  ('Diluted Liquid Ire', 3, 'JewelEvasion', NULL, NULL, NULL),
  ('Diluted Liquid Guilt', 1, 'JewelFireDamage', NULL, NULL, NULL),
  ('Diluted Liquid Guilt', 2, 'JewelColdDamage', NULL, NULL, NULL),
  ('Diluted Liquid Guilt', 3, 'JewelLightningDamage', NULL, NULL, NULL),
  ('Diluted Liquid Greed', 1, 'JewelPhysicalDamage', NULL, NULL, NULL),
  ('Diluted Liquid Greed', 2, 'JewelChaosDamage', NULL, NULL, NULL),
  ('Diluted Liquid Greed', 3, 'JewelElementalDamage', NULL, NULL, NULL),
  ('Liquid Paranoia', 1, 'JewelAttackDamage', NULL, NULL, NULL),
  ('Liquid Paranoia', 2, 'JewelCastSpeed', NULL, NULL, NULL),
  ('Liquid Paranoia', 3, 'JewelAttackSpeed', NULL, NULL, NULL),
  ('Liquid Envy', 1, 'JewelLifeCost', NULL, NULL, NULL),
  ('Liquid Envy', 2, 'JewelSpellDamage', NULL, NULL, NULL),
  ('Liquid Envy', 3, 'JewelCooldownSpeed', NULL, NULL, NULL),
  ('Liquid Disgust', 1, 'JewelLifeRegeneration', NULL, NULL, NULL),
  ('Liquid Disgust', 2, 'JewelManaonKill', NULL, NULL, NULL),
  ('Liquid Disgust', 3, 'JewelLifeonKill', NULL, NULL, NULL),
  ('Liquid Despair', 1, 'JewelRageonHit', NULL, NULL, NULL),
  ('Liquid Despair', 2, 'JewelIncreasedDuration', NULL, NULL, NULL),
  ('Liquid Despair', 3, 'JewelAilmentEffect', NULL, NULL, NULL),
  ('Concentrated Liquid Fear', 1, 'JewelCriticalDamage', NULL, NULL, NULL),
  ('Concentrated Liquid Suffering', 1, 'JewelMaximumRage', NULL, NULL, NULL),
  ('Concentrated Liquid Suffering', 2, 'JewelAreaofEffect', NULL, NULL, NULL),
  ('Concentrated Liquid Suffering', 3, 'JewelMovementSpeed', NULL, NULL, NULL),
  ('Concentrated Liquid Isolation', 1, 'JewelMaximumFireResistance', NULL, NULL, NULL),
  ('Concentrated Liquid Isolation', 2, 'JewelMaximumColdResistance', NULL, NULL, NULL),
  ('Concentrated Liquid Isolation', 3, 'JewelMaximumLightningResistance', NULL, NULL, NULL),
  ('Concentrated Liquid Isolation', 4, NULL, '+1% to Maximum Chaos Resistance', 'suffix', 'jewels-dexjewel-intjewel-strjewel'),
  ('Potent Liquid Melancholy', 1, NULL, 'Debilitate Enemies on Hit while you have an Emerald and a Sapphire socketed in your tree', 'suffix', 'jewels-ruby'),
  ('Potent Liquid Melancholy', 2, NULL, 'Inflict Elemental Exposure on Hit while you have a Ruby and an Emerald socketed in your tree', 'suffix', 'jewels-sapphire'),
  ('Potent Liquid Melancholy', 3, NULL, 'Blind Enemies on Hit while you have a Ruby and a Sapphire socketed in your tree', 'suffix', 'jewels-emerald'),
  ('Potent Liquid Ferocity', 1, NULL, '(40-60)% increased Effect of Suffixes', 'prefix', NULL),
  ('Potent Liquid Ferocity', 2, NULL, '(40-60)% increased Effect of Prefixes', 'suffix', NULL),
  ('Potent Liquid Contempt', 1, NULL, '+1 Suffix Modifier allowed', 'prefix', NULL),
  ('Potent Liquid Contempt', 2, NULL, '+1 Prefix Modifier allowed', 'suffix', NULL);

-- What is made from other things without a craft of chance, and sold on the exchange: `count` of each `takes` make one (R-0061, S-0235).
CREATE TABLE "craft_recipe" (
  "makes" TEXT NOT NULL REFERENCES item_name(name),
  "takes" TEXT NOT NULL REFERENCES item_name(name),
  "count" INTEGER NOT NULL,
  PRIMARY KEY ("makes", "takes")
);

INSERT INTO "craft_recipe" VALUES
  ('Concentrated Liquid Isolation', 'Concentrated Liquid Suffering', 3),
  ('Concentrated Liquid Suffering', 'Concentrated Liquid Fear', 3),
  ('Concentrated Liquid Fear', 'Liquid Despair', 3),
  ('Liquid Despair', 'Liquid Disgust', 3),
  ('Simulacrum', 'Simulacrum Splinter', 300),
  ('Origin Core', 'Origin Spark', 1),
  ('Origin Core', 'Origin Cradle', 1);

-- Catalyst quality that lifts a "+levels" line of a finished amulet by one: 3 x 1.34 counts as 4, 20% quality isn't enough (S-0592), so the amulet needs the line `needs`.
-- uses: catalysts to reach `quality`, an estimate: about 1% each on an amulet of item level 75 or more, as the higher the item level the less one adds (raiddex.com and timesaver.gg, read 2027-01-01; nobody gives the
-- number). Of 289 saved rare amulets with +20% maximum quality and 34 to 39%, 201 stand at exactly 34 and 79 at 35, which steps of 5% can't give, and the market agrees: spell, melee and minion ones with +4 ask as
-- much more than the same with +3 as 30 to 40 catalysts cost. It said 7 until then, and a craft lived off that. To settle it: one catalyst on such an amulet, and read its quality.
CREATE TABLE "craft_quality" (
  "catalyst" TEXT PRIMARY KEY REFERENCES item_name(name),
  "line" TEXT NOT NULL,
  "becomes" TEXT NOT NULL,
  "needs" TEXT NOT NULL,
  "quality" INTEGER NOT NULL,
  "uses" INTEGER NOT NULL
);

INSERT INTO "craft_quality" VALUES
  ('Sibilant Catalyst', '+3 to Level of all Spell Skills', '+4 to Level of all Spell Skills', '+20% to Maximum Quality', 34, 34),
  ('Reaver Catalyst', '+3 to Level of all Melee Skills', '+4 to Level of all Melee Skills', '+20% to Maximum Quality', 34, 34),
  ('Necrotic Catalyst', '+3 to Level of all Minion Skills', '+4 to Level of all Minion Skills', '+20% to Maximum Quality', 34, 34);

-- How likely each modifier is in each pool, one row per modifier and where its weight comes from. The game's files hold no weights (every line there is 0 or 1):
-- "community" is the Prohibited Library's estimate from recombinators and trade listings (poe2db.tw, craftofexile.com), "assumed" takes an ordinary weight of the
-- same pool, "borrowed" is craft_borrow, "none" is unknown.
-- Own rolls are never stored here: tools/rolls.py counts them. Filled by tools/db.py.
CREATE TABLE "craft_weight" (
  "pool" TEXT NOT NULL REFERENCES pool(id),
  "modifier_id" TEXT NOT NULL REFERENCES modifier(id),
  "weight" REAL,
  "basis" TEXT NOT NULL,
  "from_pool" TEXT REFERENCES pool(id),
  "game_version" TEXT,
  "said" TEXT NOT NULL,
  PRIMARY KEY ("pool", "modifier_id"),
  FOREIGN KEY ("pool", "modifier_id") REFERENCES pool_modifier("pool", "modifier_id")
);

-- The amounts of money at which the way to a mirror changes (tools/money_route.py). from_div: the stage starts here. farm: what to do beside the crafts. farm_hour: divines an hour it brings then, gear: divines the character needs for it. Both rest on rests_on.
CREATE TABLE "route_stage" (
  "n" INTEGER PRIMARY KEY,
  "from_div" REAL NOT NULL,
  "name" TEXT NOT NULL,
  "farm" TEXT NOT NULL,
  "stop" TEXT NOT NULL,
  "farm_hour" REAL NOT NULL,
  "gear" REAL NOT NULL,
  "rests_on" TEXT NOT NULL
);

INSERT INTO "route_stage" VALUES
  (1, 0, 'Campaign to 1 div', 'Sell spare gems, runes, bones and essences at the exchange', '', 0, 0, 'nothing to farm before maps'),
  (2, 1, '1 to 12 div', 'Farm tier 1 Breach maps', 'three of one craft are up and nothing has sold for a day.', 4, 0, 'judgement: 1.25 div a map over 43 logged maps (endgame/farming-for-profit) is about 6 an hour; a weak character is slower'),
  (3, 12, '12 to 50 div', 'Keep farming', 'three of one craft are up and nothing has sold for a day.', 5, 0, 'judgement: the same maps, a little faster'),
  (4, 50, '50 to 300 div', 'Farm Cleansed maps', 'three of one craft are up and nothing has sold for a day.', 12, 40, 'judgement: 2.3 div a map over 60 logged maps (S-0608), about 5 maps an hour with a new tier 15 character and zones to clear'),
  (5, 300, '300 div to a mirror', 'Keep farming', 'you want to put most of your money into one item.', 18, 100, 'judgement: the same maps at about 8 an hour, zones to clear included');

-- What to know at a stage beside its crafts. stage 0: a closed note of its own, named by `note`. {item} stands for the item's price now.
CREATE TABLE "route_tip" (
  "stage" INTEGER NOT NULL,
  "place" INTEGER NOT NULL,
  "note" TEXT NOT NULL,
  "text" TEXT NOT NULL,
  "rests_on" TEXT NOT NULL,
  "of_stage" INTEGER GENERATED ALWAYS AS (NULLIF("stage", 0)) REFERENCES route_stage(n),
  PRIMARY KEY ("stage", "note", "place")
);

INSERT INTO "route_tip" VALUES
  (1, 1, '', 'Make a normal league character, not a solo self-found one: a self-found character can’t trade at all.', 'game rule, read 2026-12-29'),
  (1, 2, '', 'Keep every spare uncut gem, rune, bone and essence, and sell them on the Currency Exchange once Kingsmarch opens in Act 4. Now: Uncut Spirit Gem (Level 8) {Uncut Spirit Gem (Level 8)}, Uncut Spirit Gem (Level 9) {Uncut Spirit Gem (Level 9)}, Iron Rune {Iron Rune}, Gnawed Jawbone {Gnawed Jawbone}.', 'exchange feed'),
  (1, 3, '', 'Use the gems your build needs first. Sell only the spare ones.', 'judgement'),
  (1, 4, '', 'Gear can only be listed from a Merchant’s Tab (40 points of real money), and only once the account has a level 25 character.', 'official shop and help pages, read 2026-12-29'),
  (2, 1, '', 'Farm tier 1 maps with three Breach Tablets that add Wombgifts, and sell the Wombgifts. One player logged 1.25 div a map over 43 maps.', 'endgame/farming-for-profit'),
  (2, 2, '', 'Make one item at a time until you have 5 div, so that one that doesn’t sell can’t stop you.', 'judgement'),
  (4, 1, '', 'Spend about 40 div on your character first, so that it clears tier 15. Then farm Cleansed maps for Fracturing Orbs in the hours crafting leaves. One player logged 0.38 orbs a map over 60 maps; an orb is {Fracturing Orb} now. The Burning Monolith has to be open.', 'endgame/farming-for-profit'),
  (5, 1, '', 'Make one of an unproven craft, and the next only after it has sold.', 'judgement'),
  (5, 2, '', 'Keep the spare hours in Cleansed maps. Spend about 60 div more on your character first, so that it does about 8 maps an hour.', 'judgement'),
  (5, 3, '', 'Buy the mirror the day you can pay for it. Its price has risen in every league so far. Never corrupt or sanctify something you could sell.', 'XTheFarmerX’s runs, read 2026-12-29'),
  (0, 1, 'When to buy gold', 'Buy gold whenever a craft would wait for it. At 2 div a million it is a small part of what each craft here costs.', 'crafting/gold-costs'),
  (0, 2, 'When to buy gold', 'Buying a magic staff costs about 14,000 gold, or 0.03 div. A rare one costs about 58,000, or 0.12 div.', 'crafting/gold-costs');
