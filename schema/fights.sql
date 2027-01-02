-- What a fight needs beside PoB's numbers: how many hits of a use land on one target, what sets off a triggered skill, which lines change
-- Bleeding and Poison, and what a simulation assumes. Part of db/game.sqlite (tools/db.py). These rows are the source: change them here and
-- nowhere else. tools/fights.py reads them and tools/fight_play.py plays them, so neither holds a number of its own.
-- basis says how sure a row is: measured (in game), game text, or estimate (ours, with the reason in why).

-- How many of a use's hits land on ONE large target for each hit PoB counts. PoB counts one hit where the game often gives more, or fewer.
-- covers: name is a PoB skill id, the id of a support linked to the skill, or a type of skill. part: only this stat set of it ('' for all).
-- low, likely, high: NULL is one for each projectile; a likely one that is an estimate takes the share in fight_setting (shotgun_share). delay_s: from use to hit. again_s: one target can't be hit by it more often than this.
CREATE TABLE "fight_hit" (
  "covers" TEXT NOT NULL CHECK ("covers" IN ('skill', 'support', 'type')),
  "name" TEXT NOT NULL,
  "part" TEXT NOT NULL DEFAULT '',
  "gem" TEXT REFERENCES "gem"("id"),
  "low" REAL, "likely" REAL, "high" REAL,
  "delay_s" REAL NOT NULL DEFAULT 0,
  "again_s" REAL NOT NULL DEFAULT 0,
  "basis" TEXT NOT NULL CHECK ("basis" IN ('measured', 'game text', 'estimate')),
  "why" TEXT NOT NULL,
  "source" TEXT NOT NULL,
  "game_version" TEXT NOT NULL,
  PRIMARY KEY ("covers", "name", "part")
);

INSERT INTO "fight_hit" VALUES
  ('skill', 'SparkPlayer', '', 'spark', 1, 1.5, 2, 0, 1, 'game text', 'One cast can hit the same enemy once a second for its 2 s; how many sparks come back is luck', 'PV-0001', '1.0.0'),
  ('skill', 'TwisterPlayer', '', 'twister', 1, 1, 3, 0, 1, 'game text', 'Twisters thrown together hit one target at most once a second and last 3 s; how long one stays on a boss is not measured', 'D-skill-gems-1_0', '1.0.0'),
  ('skill', 'TriggeredMoltenShowerPlayer', '', 'molten-shower', 2, 3, 6, 0.9, 0, 'measured', 'Balls explode where they land, 0.6 to 1.2 s after the hit: 9 hits from at most 5 showers of 6 balls in a recording', 'C-179847487681236114', '1.0.1'),
  ('skill', 'LivingBombPlayer', 'Explosion', 'living-bomb', 0.33, 0.33, 1, 0, 0, 'estimate', 'One seed at a time, which waits for other damage: about a third of the casts explode', 'C-0108', '1.0.0'),
  ('skill', 'OilBarragePlayer', '', 'oil-barrage', 0.5, 0.5, 1, 0, 0, 'game text', 'PoB leaves out the start and the end of the channel: about 4 shots in 7.5 use times', 'D-skill-gems-1_0', '1.0.1'),
  ('skill', 'FangsOfAgnarDividePlayer', 'Crystal', 'fangs-of-agnar', 1, 2, 4, 0.2, 0, 'estimate', 'The slam breaks the two walls of crystals it just made; each blast reaches 2 m, so one or more from each wall. Not measured', 'D-skill-gems-1_0', '1.0.1'),
  ('support', 'SupportSpellCascadePlayer', '', 'spell-cascade', 1, 2, 3, 0, 0, 'game text', 'PoB counts one of the three areas; 2 to 3 reach a large boss (also PV-0030)', 'PV-0002', '1.0.0'),
  ('skill', 'BonestormPlayer', '', 'bonestorm', 0.5, 1, 1, 0, 0, 'estimate', 'All 20 spikes hit a large boss, about half of them a small one (a player''s guide for 0.1.1)', 'S-0614', '1.0.1'),
  ('skill', 'BonestormPlayer', 'Explosion', 'bonestorm', 0.05, 0.05, 1, 0, 0, 'estimate', 'The spikes land together, and explosions that go off together hit a target once (Gas Arrow''s clouds [S-0557], Bonestorm''s own with a Power Charge [S-0614]): one of 20. Not measured without a charge; high: all of them', 'S-0614', '1.0.1'),
  ('skill', 'FreezingSalvoPlayer', '', 'freezing-salvo', 1, NULL, NULL, 0, 0, 'estimate', 'Every additional projectile and every Seal repeats the shot at the same place, each with a blast of its own (1.2 m); the spread grew by 25% in 0.3.0 and nobody gives it in metres, so half of them is our estimate', 'D-skill-gems-1_0', '1.0.1'),
  ('type', 'crossbow', '', NULL, 1, NULL, NULL, 0, 0, 'game text', 'Extra projectiles of a crossbow shot fire one after another, so all can hit; PoB counts one', 'PV-0025', '1.0.0'),
  ('type', 'shotgun', '', NULL, 1, NULL, NULL, 0, 0, 'estimate', 'The game marks its projectiles as able to hit the same target; PoB counts one. How many reach a boss is not known', 'S-0554', '1.0.0');

-- What sets off a triggered skill, and what it does. PoB shows a trigger at its cooldown or not at all.
-- event: what sets it off. hit bleeding: a hit on a target that bleeds. time: nothing the enemy feels, so once every cooldown_s. by: which skills can: linked to the support named in `linked`, or any other.
-- chance: percent; NULL is read from the build's own line about it. cooldown_s and stored: where PoB shows none. balls, balls_aggravated: projectiles, and
-- how many more against Aggravated Bleeding. bleed_share: percent of the bleed damage still to come that each ball deals, instead of PoB's hit.
-- low, likely, high: the share of the balls that hit one large target (1 for a skill without balls).
CREATE TABLE "fight_trigger" (
  "pob_id" TEXT PRIMARY KEY,
  "name" TEXT NOT NULL,
  "gem" TEXT REFERENCES "gem"("id"),
  "event" TEXT NOT NULL CHECK ("event" IN ('use', 'hit', 'crit', 'poison', 'ignite', 'hit bleeding', 'time')),
  "by" TEXT NOT NULL CHECK ("by" IN ('linked', 'other')),
  "linked" TEXT,
  "chance" REAL,
  "cooldown_s" REAL NOT NULL,
  "stored" INTEGER NOT NULL,
  "delay_s" REAL NOT NULL,
  "balls" INTEGER NOT NULL,
  "balls_aggravated" INTEGER NOT NULL,
  "most_balls" INTEGER,
  "bleed_share" REAL,
  "low" REAL NOT NULL, "likely" REAL NOT NULL, "high" REAL NOT NULL,
  "basis" TEXT NOT NULL CHECK ("basis" IN ('measured', 'game text', 'estimate')),
  "why" TEXT NOT NULL,
  "source" TEXT NOT NULL,
  "game_version" TEXT NOT NULL
);

INSERT INTO "fight_trigger" VALUES
  ('TriggeredHaemocrystalsPlayer', 'Haemocrystals', 'haemocrystals', 'hit bleeding', 'linked', 'SupportHaemocrystalsPlayer', 100, 0.5, 1, 1.5, 4, 2, 20, 8, 0.25, 0.75, 1, 'game text',
   'The skill is marked as able to hit one target with several crystals, each with a 2 m blast; how many reach a boss is not measured', 'C-179836161921332068', '1.0.1'),
  ('TriggeredBloodMoonCrystalPlayer', 'Bloodmoon Crystals', 'bloodmoon-crystals', 'hit bleeding', 'other', NULL, 100, 0.33, 3, 1.5, 4, 0, 20, 9, 0.25, 0.5, 1, 'game text',
   'Needs a target that is Frozen too, which is taken as given; 9% at a high gem level; a 1 m blast, so fewer reach a boss', 'D-skill-gems-1_0', '1.0.0'),
  ('TriggeredMoltenShowerPlayer', 'Molten Shower', 'molten-shower', 'hit', 'other', NULL, NULL, 0.25, 6, 0, 1, 0, NULL, NULL, 1, 1, 1, 'game text',
   'Its chance grows with Strength on the mace that gives it; what lands is in fight_hit', 'D-skill-gems-1_0', '1.0.0'),
  ('UniqueBreachLightningBoltPlayer', 'Lightning Bolt', 'lightning-bolt-uniquebreachlightningbolt', 'crit', 'other', NULL, 100, 0.5, 5, 0, 1, 0, NULL, NULL, 1, 1, 1, 'game text',
   'Choir of the Storm: every critical hit, five uses stored', 'D-skill-gems-1_0', '1.0.0'),
  ('HollowResonancePlayer', 'Hollow Resonance', 'hollow-resonance', 'crit', 'other', NULL, 100, 0.5, 3, 0, 1, 0, NULL, NULL, 1, 1, 1, 'game text',
   'Critical hits with other skills ring the bell, three uses stored', 'D-skill-gems-1_0', '1.0.0'),
  ('ElementalExpressionTriggeredPlayer', 'Elemental Expression', 'elemental-expression', 'crit', 'other', NULL, 100, 0.25, 1, 0, 1, 0, NULL, NULL, 1, 1, 1, 'game text',
   'Every melee critical hit; whether the skills played are melee is not checked', 'D-skill-gems-1_0', '1.0.0'),
  ('TriggeredFanTheFlamesPlayer', 'Fan the Flames', 'fan-the-flames-i', 'hit', 'linked', 'SupportFanTheFlamesPlayer', 100, 0.1, 5, 0, 1, 0, NULL, NULL, 1, 1, 1, 'game text',
   'Each hit of the supported Wind Skill on an Ignited target, which is taken as given; five uses stored. Twister and Gale hits set it off', 'D-skill-gems-1_0', '1.0.1'),
  ('TriggeredFanTheFlamesSpellPlayer', 'Fan the Flames', 'fan-the-flames-i', 'hit', 'linked', 'SupportFanTheFlamesPlayer', 100, 0.1, 5, 0, 1, 0, NULL, NULL, 1, 1, 1, 'game text',
   'Each hit of the supported Wind Skill on an Ignited target, which is taken as given; five uses stored. Twister and Gale hits set it off', 'D-skill-gems-1_0', '1.0.1'),
  ('TriggeredFanTheFlamesPlayerTwo', 'Fan the Flames', 'fan-the-flames-ii', 'hit', 'linked', 'SupportFanTheFlamesPlayerTwo', 100, 0.1, 5, 0, 1, 0, NULL, NULL, 1, 1, 1, 'game text',
   'Each hit of the supported Wind Skill on an Ignited target, which is taken as given; five uses stored. Twister and Gale hits set it off', 'D-skill-gems-1_0', '1.0.1'),
  ('TriggeredFanTheFlamesSpellPlayerTwo', 'Fan the Flames', 'fan-the-flames-ii', 'hit', 'linked', 'SupportFanTheFlamesPlayerTwo', 100, 0.1, 5, 0, 1, 0, NULL, NULL, 1, 1, 1, 'game text',
   'Each hit of the supported Wind Skill on an Ignited target, which is taken as given; five uses stored. Twister and Gale hits set it off', 'D-skill-gems-1_0', '1.0.1'),
  ('TriggeredCatalysingDischargePlayer', 'Catalysing Discharge', 'catalysing-elements', 'time', 'other', NULL, 100, 0.833, 1, 0, 1, 0, NULL, NULL, 1, 1, 1, 'measured',
   '3 every 2.5 s on one Tornado that stands on elemental ground, one cooldown shared by all elements. Pick the element with counts', 'C-179848710956782802', '1.0.1'),
  ('TriggeredCatalysingDischargeAttackPlayer', 'Catalysing Discharge', 'catalysing-elements', 'time', 'other', NULL, 100, 0.833, 1, 0, 1, 0, NULL, NULL, 1, 1, 1, 'measured',
   '3 every 2.5 s on one Tornado that stands on elemental ground, one cooldown shared by all elements. Pick the element with counts', 'C-179848710956782802', '1.0.1'),
  ('TriggeredThunderousImpactPlayer', 'Thunderous Impact', NULL, 'use', 'other', NULL, 100, 0.1, 1, 0, 1, 0, NULL, NULL, 1, 1, 1, 'game text',
   'Thunderstep: every landing sets it off, so it stops when you wait for mana. As if only leaps are pressed. Its Aftershocks are all taken to reach the boss', 'unique/thunderstep', '1.0.1'),
  ('ShatteringPalmExplosionPlayer', 'Freezing Explosion', 'shattering-palm', 'hit', 'other', NULL, 100, 0.1, 1, 0, 1, 0, NULL, NULL, 1, 1, 1, 'game text',
   'One set of shards on the boss: each palm shatters those of the palm before it and puts new ones on, so it stops when you wait for mana. Only shards on other enemies near the boss would add more', 'gem/shattering-palm', '1.0.1');

-- The lines of a build that change its Bleeding or Poison through a fight. line: the line, with {chance}, {age} or {seconds} where its number stands.
-- does: aggravate (the Bleeding there deals double until it ends), return (a Poison that runs out comes back as Necrotic Poison, without limit) or
-- one at a time (no new Poison while one is on the target). keeps_low, keeps_likely, keeps_high: for a Poison that comes back, whether it
-- still has what makes Poison deal its damage faster (1) or not (0): no text says.
CREATE TABLE "fight_line" (
  "line" TEXT PRIMARY KEY,
  "does" TEXT NOT NULL CHECK ("does" IN ('aggravate', 'return', 'one at a time')),
  "event" TEXT NOT NULL CHECK ("event" IN ('bleed', 'hit', 'crit', 'poison', 'poison ends')),
  "keeps_low" REAL NOT NULL DEFAULT 1, "keeps_likely" REAL NOT NULL DEFAULT 1, "keeps_high" REAL NOT NULL DEFAULT 1,
  "source" TEXT NOT NULL,
  "game_version" TEXT NOT NULL
);

INSERT INTO "fight_line" VALUES
  ('Bleeding you inflict is Aggravated', 'aggravate', 'bleed', 1, 1, 1, 'D-uniques-1_0', '1.0.0'),
  ('{chance}% chance to Aggravate Bleeding on Hit', 'aggravate', 'hit', 1, 1, 1, 'D-uniques-1_0', '1.0.0'),
  ('{chance}% chance to Aggravate Bleeding on targets you Hit with Attacks', 'aggravate', 'hit', 1, 1, 1, 'D-uniques-1_0', '1.0.0'),
  ('Attack Hits Aggravate any Bleeding on targets which is older than {age} seconds', 'aggravate', 'hit', 1, 1, 1, 'D-passives-1_0', '1.0.0'),
  ('Aggravate Bleeding on targets you Critically Hit with Attacks', 'aggravate', 'crit', 1, 1, 1, 'D-uniques-1_0', '1.0.0'),
  ('{chance}% chance to Aggravate Bleeding on targets you Critically Hit with Attacks', 'aggravate', 'crit', 1, 1, 1, 'D-uniques-1_0', '1.0.0'),
  ('Non-Necrotic Poison you inflict has {chance}% chance to be re-inflicted as Necrotic Poison after expiring, with an unscalable duration of {seconds} seconds', 'return', 'poison ends', 0, 0, 1, 'D-passives-1_0', '1.0.0'),
  ('Cannot inflict non-Necrotic Poison on targets already inflicted with non-Necrotic Poison', 'one at a time', 'poison', 1, 1, 1, 'D-passives-1_0', '1.0.0');

-- What repeats a Strike: an Echo is another hit of the same use that deals less, and PoB counts none of them. A build has the row when it uses the skill
-- pob_id or has the line. wakes: next use (pressing that skill makes the next Strike echo, for as long as its buff lasts) or every use. needs: a skill whose
-- effect must be up. lasts_s: how long what is pressed lasts, where PoB shows no duration. wait_s: the shortest time between two that echo. echoes and per_charge: how many copies, and how many more for each charge
-- spent on it. damage: of a copy, against the hit itself. low, likely, high: the share of the copies per charge that reach one large target; the others all do.
CREATE TABLE "fight_echo" (
  "name" TEXT PRIMARY KEY,
  "gem" TEXT REFERENCES "gem"("id"),
  "pob_id" TEXT,
  "line" TEXT,
  "wakes" TEXT NOT NULL CHECK ("wakes" IN ('next use', 'every use')),
  "needs" TEXT,
  "lasts_s" REAL,
  "wait_s" REAL NOT NULL DEFAULT 0,
  "echoes" REAL NOT NULL,
  "per_charge" REAL NOT NULL DEFAULT 0,
  "charge" TEXT CHECK ("charge" IN ('Frenzy', 'Power', 'Endurance')),
  "damage" REAL NOT NULL,
  "low" REAL NOT NULL, "likely" REAL NOT NULL, "high" REAL NOT NULL,
  "basis" TEXT NOT NULL CHECK ("basis" IN ('measured', 'game text', 'estimate')),
  "why" TEXT NOT NULL,
  "source" TEXT NOT NULL,
  "game_version" TEXT NOT NULL,
  CHECK (("pob_id" IS NULL) <> ("line" IS NULL))
);

INSERT INTO "fight_echo" VALUES
  ('Afterimages', 'echoing-strikes', 'EchoingStrikesPlayer', NULL, 'next use', NULL, 10, 0, 1, 1, 'Frenzy', 0.5, 0, 0.5, 1, 'estimate',
   'Echoing Strikes gives one afterimage and one more for each Frenzy Charge it consumes. They strike in other places, so how many reach one boss is not measured: the first one always, and none, half or all of the rest', 'keyword/echoing-skills', '1.0.1'),
  ('Forged Mirage', NULL, NULL, 'Consuming Redblade-Forged causes a Forged Mirage to Echo the Strike', 'every use', 'RedbladeForgePlayer', 10, 0.6, 1, 0, NULL, 0.5, 1, 1, 1, 'game text',
   'Each Strike near the molten sphere consumes one Redblade-Forged, and a new one comes every 0.6 s', 'D-ascendancies', '1.0.0'),
  ('Ancestral spirits', 'ahuanas-aid', NULL, 'Supported Strikes are Ancestrally Boosted', 'every use', NULL, NULL, 0, 2, 0, NULL, 0.5, 2, 2, 2, 'game text',
   'An Ancestrally Boosted Strike summons two spirits that echo it, each for 50% less damage and otherwise the same [keyword/ancestral-boost, keyword/echoing-skills]. That both reach the boss you stand at isn''t measured', 'gem/ahuanas-aid', '1.0.1');

-- What an enemy does to those around it when it dies. line: the words on the gem, passive or item (# is any number). does: explode (share of its maximum Life), plague (the
-- poison damage it took, up to that share) spread (its poisons, to `most` enemies), burn (an ignite from that share of the hit's Overkill), or splash (not on a death: a Strike hits those around its target too). needs: poison, regular poison, or hit (the hit itself kills). radius_basis: estimate where the game names none.
CREATE TABLE "pack_burst" (
  "name" TEXT PRIMARY KEY,
  "gem" TEXT REFERENCES "gem"("id"),
  "line" TEXT NOT NULL,
  "does" TEXT NOT NULL CHECK ("does" IN ('explode', 'plague', 'spread', 'splash', 'burn', 'blast')),
  "needs" TEXT CHECK ("needs" IN ('poison', 'regular poison', 'hit', 'ignite')),
  "chance" REAL NOT NULL,
  "life_share" REAL,
  "most" INTEGER,
  "radius_m" REAL NOT NULL,
  "area_more" REAL,
  "radius_basis" TEXT NOT NULL CHECK ("radius_basis" IN ('game text', 'client', 'estimate')),
  "why" TEXT NOT NULL,
  "source" TEXT NOT NULL,
  "game_version" TEXT NOT NULL,
  "pob_id" TEXT
);

INSERT INTO "pack_burst" VALUES
  ('Fiery Death', 'fiery-death', 'Enemies Ignited by Supported Skills have #% chance to explode on death', 'explode', 'ignite', 0.6, 0.1, NULL, 2, NULL, 'game text', 'Its damage is Path of Building''s, which grows with yours. Only enemies lit by the skill it supports; one that the igniting hit itself kills counts as lit, which nobody has shown', 'gem/fiery-death', '1.0.1', 'TriggeredFieryDeathPlayer'),
  ('Herald of Ice', 'herald-of-ice', 'Enemies you Shatter explode', 'blast', 'hit', 1, NULL, NULL, 1.6, NULL, 'game text', 'Its damage is Path of Building''s. As if every enemy your hit kills was frozen by it and so shatters; its own explosions can''t set off more', 'gem/herald-of-ice', '1.0.1', 'HeraldOfIcePlayer'),
  ('Herald of Plague', 'herald-of-plague', 'Each Poison affecting enemies you kill is Spread to', 'spread', 'regular poison', 1, NULL, 5, 1.8, NULL, 'game text', 'Level 20 numbers. Necrotic Poison cannot be Spread [keyword/necrotic-poison]', 'gem/herald-of-plague', '1.0.1', NULL),
  ('Contagion', 'contagion', 'Spreads Poison to # enemies', 'spread', 'regular poison', 1, NULL, 5, 1.7, NULL, 'game text', 'As if every enemy that dies has Contagion on it. Necrotic Poison cannot be Spread', 'gem/contagion', '1.0.1', NULL),
  ('Bursting Plague', 'bursting-plague', 'Poison from Supported Skills also adds #% of Damage per Second to Enemy as Plague', 'plague', 'poison', 1, 0.2, NULL, 1.8, 1, 'client', 'Plague is the poison damage it took, up to 20% of its maximum Life, and the burst is up to twice as large in area (both PoB data). Necrotic Poison behaves like regular Poison but for its limit and spreading [keyword/necrotic-poison], so it counts; not tested in game', 'gem/bursting-plague', '1.0.1', NULL),
  ('Harbinger of Madness', 'harbinger-of-madness', 'Unstable Apparitions spawned from slain enemies deal #% of that enemy''s Life', 'explode', 'hit', 1, 0.08, NULL, 2, NULL, 'game text', 'Only kills with Melee Hits, not kills by poison; its own base damage is left out', 'gem/harbinger-of-madness', '1.0.1', NULL),
  ('Explosive Empowerment', NULL, 'Enemies you kill with Empowered Attacks have a #% chance to Explode', 'explode', 'hit', 0.1, 0.1, NULL, 2, NULL, 'estimate', 'As if every attack is Empowered', 'passive/explosive-empowerment', '1.0.1', NULL),
  ('Explosive Impact', NULL, 'Burning Enemies you kill have a #% chance to Explode', 'explode', NULL, 0.05, 0.1, NULL, 2, NULL, 'estimate', 'As if every enemy burns', 'passive/explosive-impact', '1.0.1', NULL),
  ('Rivers of Blood', NULL, 'Enemies you kill on Blood Ground have a #% chance to explode', 'explode', NULL, 0.1, 0.1, NULL, 2, NULL, 'estimate', 'As if every enemy stands on Blood Ground', 'passive/rivers-of-blood', '1.0.1', NULL),
  ('Cursed enemies explode', NULL, 'Cursed Enemies killed by you, or by Allies in your Presence, have a #% chance to explode', 'explode', NULL, 0.33, 0.25, NULL, 2, NULL, 'estimate', 'A Lich passive; as if every enemy is Cursed', 'D-ascendancies/lich', '1.0.1', NULL),
  ('Splash Damage', NULL, 'Strikes deal Splash Damage', 'splash', NULL, 1, NULL, NULL, 1.5, NULL, 'game text', 'One more Hit on each enemy around the one a Strike hits, taken as strong as the Strike and able to poison like it: the words say Hit, nobody tested the poison. Base radius, more area isn''t in it', 'keyword/splash-damage', '1.0.1', NULL),
  ('Kulemak explosion', NULL, 'Enemies you kill have a #% chance to explode, dealing a quarter of their maximum Life as Chaos', 'explode', NULL, 0.1, 0.25, NULL, 2, NULL, 'estimate', 'A desecrated modifier with 5% to 10%, taken at its best roll', 'PoB''s unique and desecrated modifier data', '1.0.1', NULL),
  ('Herald of Ash', 'herald-of-ash', 'Ignite surrounding enemies if Overkill damage is at least #% of enemy''s maximum Life', 'burn', 'hit', 1, 0.49, NULL, 1.2, NULL, 'game text', 'The burn is a plain ignite from its share of the Overkill: more area and Searing Flame aren''t in it, Wildfire on it is', 'gem/herald-of-ash', '1.0.1', NULL),
  ('Zealous Inquisition', NULL, 'chance for Enemies you Kill to Explode, dealing #%', 'explode', NULL, 0.1, 1, NULL, 2, NULL, 'estimate', 'A Witchhunter passive: all of their maximum Life. Twice the chance on Undead and Demons, which isn''t counted', 'D-ascendancies/witchhunter', '1.0.1', NULL);

-- How a skill clears apart from what PoB says. first: uses on an enemy without your poison that only poison it. reach_m: how far away it can be used. grows: more area for each kill.
-- shape: line (areas one after another in front of you: length_m and half_m, half its width, before more area; base_m is the radius PoB starts from, so that its radius says how
-- much larger all of it is; fan_deg: degrees between two lines when one use makes several) or around (centred on you while you go on walking, with the reach of the weapon). beside_m: the area around each enemy hit, which hits the others there.
-- jumps: one use strikes enemy after enemy inside the skill's radius; per_kill and per_magic: strikes that a kill of a normal and a magic monster adds; climbs: more damage for each
-- strike before it. ring: a blast throws small ones around itself, from half_m to length_m away; base_m is its own radius and beside_m that of a small one, before more area.
-- shards: one use coats every enemy inside base_m, and the next damage a coated one takes blows its shards up over beside_m, which sets off those of the others there.
-- circle: one circle that you steer, half_m its real radius before more area; base_m is the radius PoB starts from, which is another one.
-- terrain_part: the part of the skill that goes off only on a wall, so it clears nothing in the open.
CREATE TABLE "pack_skill" (
  "pob_id" TEXT PRIMARY KEY,
  "name" TEXT NOT NULL,
  "gem" TEXT NOT NULL REFERENCES "gem"("id"),
  "first" INTEGER NOT NULL,
  "reach_m" REAL NOT NULL,
  "grows" REAL,
  "grows_most" REAL,
  "shape" TEXT CHECK ("shape" IN ('line', 'around', 'jumps', 'ring', 'shards', 'circle')),
  "length_m" REAL,
  "half_m" REAL,
  "beside_m" REAL,
  "base_m" REAL,
  "fan_deg" REAL,
  "why" TEXT NOT NULL,
  "source" TEXT NOT NULL,
  "game_version" TEXT NOT NULL,
  "terrain_part" TEXT,
  "per_kill" REAL,
  "per_magic" REAL,
  "climbs" REAL
);

INSERT INTO "pack_skill" VALUES
  ('WyvernFlameBreathPlayer', 'Flame Breath', 'flame-breath', 0, 7, NULL, NULL, 'circle', NULL, 2.0, NULL, 7.0, NULL, 'Only the circle that burns hits, 2 m in the game''s own text; Path of Building shows the 7 m the breath reaches as its radius', 'gem/flame-breath', '1.0.1', NULL, NULL, NULL, NULL),
  ('VipersBitePlayer', 'Viper''s Bite', 'vipers-bite', 1, 6.8, 0.05, 0.5, NULL, NULL, NULL, NULL, NULL, NULL, 'The serpent comes only to an enemy that is already heavily Poisoned: the first stab on a fresh one poisons it, taken as enough. Dash range is the client''s 68 units', 'gem/vipers-bite', '1.0.1', NULL, NULL, NULL, NULL),
  ('ViperStrikePlayer', 'Viper Strike', 'viper-strike', 0, 6.8, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, 'Dash range is the client''s 68 units', 'gem/viper-strike', '1.0.1', NULL, NULL, NULL, NULL),
  ('ShatteringPalmPlayer', 'Shattering Palm', 'shattering-palm', 0, 6.5, NULL, NULL, 'shards', NULL, NULL, 1.6, 3.8, NULL, 'The palm hits one enemy, coats all within 3.8 m, and the next damage a coated one takes blows its shards up over 1.6 m, so one blast sets off the next. The palm''s own damage comes before its shards, so the first on a pack only coats it: our reading, nobody tested the order. Dash range is the client''s 65 units', 'gem/shattering-palm', '1.0.1', NULL, NULL, NULL, NULL),
  ('SunderPlayer', 'Sunder', 'sunder', 0, 4, NULL, NULL, 'line', 6.5, 1.0, 1.2, 0.9, 60, 'Five areas in a row, 0.9 m long and each 0.2 m longer than the one before: 6.5 m. Nobody published how wide they are: 1 m to each side is our estimate. Up to 7 enemies hit in each area send a shockwave over 1.2 m, taken as one more hit as strong as the wave on each enemy beside them. Used from 4 m: the client lets it start 2.4 m further away than the mace reaches. More fissures (Upheaval, Seismic Upheaval, Kaom''s Madness, passives) go out from you side by side, and an enemy under two of them is hit once: players saw that in December 2024 and April 2025 (gap log), nobody tested 1.0. How far apart nobody published: 60 degrees is our estimate, from the only angle in the client''s data for Sunder, and a screenshot of one use would settle it; 25 instead of 60 clears about 15% faster', 'gem/sunder', '1.0.1', NULL, NULL, NULL, NULL),
  ('TriggeredThunderousImpactPlayer', 'Thunderous Impact', 'thunderous-impact', 0, 6, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, 'Goes off where a leap lands, so a leap carries it to the pack. How far a leap goes nobody published: 6 m is our estimate. Every Aftershock is taken to hit what the slam hit', 'unique/thunderstep', '1.0.1', NULL, NULL, NULL, NULL),
  ('CyclonePlayer', 'Cyclone', 'cyclone', 0, 0, NULL, NULL, 'around', NULL, NULL, NULL, NULL, NULL, 'Hits around you while you walk, as far as PoB says the weapon reaches: the game names no radius, and more area is taken to add nothing. Blood waves and sand disks are left out', 'gem/cyclone', '1.0.1', NULL, NULL, NULL, NULL),
  ('FrostboltPlayer', 'Frostbolt', 'frostbolt', 0, 12, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, 'Reach is our estimate, half a screen. It pierces every target: what stands in one line is counted as one target', 'gem/frostbolt', '1.0.1', 'Explosion', NULL, NULL, NULL),
  ('EvisceratePlayer', 'Eviscerate', 'eviscerate', 0, 6, 0.1, 1, 'jumps', NULL, NULL, NULL, NULL, NULL, 'One use strikes enemy after enemy inside 6 m, which grows 10% a kill up to twice as far. A kill adds 1 strike, of a magic monster 2, and each strike deals 5% more than the one before: the gem''s own stats in Path of Building', 'gem/eviscerate', '1.0.1', NULL, 1, 2, 0.05),
  ('ClusterGrenadePlayer', 'Cluster Grenade', 'cluster-grenade', 0, 12, NULL, NULL, 'ring', 4, 1, 1.4, 2.5, NULL, 'The grenade explodes once its fuse is out and throws 18 small ones around it, each with a blast of its own. How far they fly nobody published: 1 to 4 m is our estimate. All grenades of one throw land on one spot here', 'gem/cluster-grenade', '1.0.1', NULL, NULL, NULL, NULL);

-- Buffs that gain stages through the fight; PoB counts the number of stages that its setting names, all the time. setting: that setting. grows: mana spent (a
-- stage for each mana_share of maximum Mana spent) or time. every_s: the shortest time between two stages. most: where PoB's setting doesn't say more.
CREATE TABLE "fight_stage" (
  "pob_id" TEXT PRIMARY KEY,
  "name" TEXT NOT NULL,
  "gem" TEXT NOT NULL REFERENCES "gem"("id"),
  "setting" TEXT NOT NULL UNIQUE,
  "most" INTEGER NOT NULL,
  "grows" TEXT NOT NULL CHECK ("grows" IN ('mana spent', 'time')),
  "mana_share" REAL,
  "every_s" REAL NOT NULL,
  "basis" TEXT NOT NULL CHECK ("basis" IN ('measured', 'game text', 'estimate')),
  "why" TEXT NOT NULL,
  "source" TEXT NOT NULL,
  "game_version" TEXT NOT NULL
);

INSERT INTO "fight_stage" VALUES
  ('SigilOfPowerPlayer', 'Sigil of Power', 'sigil-of-power', 'sigilOfPowerStages', 4, 'mana spent', 0.5, 1, 'game text',
   'A stage for each half of maximum Mana spent inside it, one a second at most; you are taken to stand in it all the time', 'skills/sigil-of-power', '1.0.0'),
  ('DemonFormPlayer', 'Demon Form', 'demon-form', 'demonFormStacks', 10, 'time', NULL, 1, 'game text',
   'One Demonflame each second. Whether life lasts that long is not played: say how long you stay with a plan', 'D-skill-gems-1_0', '1.0.1');

-- Held skills that let everything go at once, which PoB starts again the moment the channel is full. seconds: from the full channel to the next use.
CREATE TABLE "fight_release" (
  "pob_id" TEXT PRIMARY KEY,
  "name" TEXT NOT NULL,
  "gem" TEXT NOT NULL REFERENCES "gem"("id"),
  "seconds" REAL NOT NULL,
  "basis" TEXT NOT NULL CHECK ("basis" IN ('measured', 'game text', 'estimate')),
  "why" TEXT NOT NULL,
  "source" TEXT NOT NULL,
  "game_version" TEXT NOT NULL
);

INSERT INTO "fight_release" VALUES
  ('BonestormPlayer', 'Bonestorm', 'bonestorm', 0.4, 'estimate', 'The spikes fly out and the next channel starts. Nobody published how long that takes: 0.15 s would give about 15% more', 'D-skill-gems-1_0', '1.0.1');

-- Skills held down whose Ignites from one use Compound: each new one takes the place of the one before and is as strong as all so far together [keyword/compounding-ignite].
-- PoB counts one Ignite of one hit, at most. holds_s: how long one use is held, rests_s: how long you then leave it, where the build regenerates Rage; without that it is held for free_s, the time that costs none.
-- rage_ps: what each second after that costs. least_s: it can't be let go of sooner. wind_up: uses of PoB's speed before the first hit.
CREATE TABLE "fight_compound" (
  "pob_id" TEXT PRIMARY KEY,
  "name" TEXT NOT NULL,
  "gem" TEXT NOT NULL REFERENCES "gem"("id"),
  "holds_s" REAL NOT NULL,
  "least_s" REAL NOT NULL,
  "wind_up" REAL NOT NULL,
  "rests_s" REAL NOT NULL,
  "free_s" REAL NOT NULL,
  "rage_ps" REAL NOT NULL,
  "basis" TEXT NOT NULL CHECK ("basis" IN ('measured', 'game text', 'estimate')),
  "why" TEXT NOT NULL,
  "source" TEXT NOT NULL,
  "game_version" TEXT NOT NULL
);

INSERT INTO "fight_compound" VALUES
  ('WyvernFlameBreathPlayer', 'Flame Breath', 'flame-breath', 6, 3, 4, 2, 5, 6, 'game text', 'The gem says that Ignites from a single use Compound. Its Rage cost is ignored for 4 s, and 1 s more at 20 quality; then it is 6 a second (3 when a Power Charge Empowers it, not counted), and no Rage comes in while it is used. How long to hold and to rest is our choice: one second past the free time, two seconds off: longer loses as much Rage as it wins burn once a line adds to the cost. Nobody has filmed the burn growing', 'D-skill-gems-1_0', '1.0.1');

-- What every simulation assumes unless it is told otherwise.
CREATE TABLE "fight_setting" (
  "name" TEXT PRIMARY KEY,
  "value" REAL NOT NULL,
  "unit" TEXT NOT NULL,
  "why" TEXT NOT NULL
);

INSERT INTO "fight_setting" VALUES
  ('fights', 200, 'fights', 'How many are played for an answer. The average then moves by about 1% with another seed'),
  ('fights_in_search', 12, 'fights', 'How many a search plays for each try: the same luck every time, so two versions differ only by the build'),
  ('fights_in_check', 60, 'fights', 'How many the final check plays for the number it puts beside the one of Path of Building'),
  ('seed', 1, '', 'The same input always gives the same answer'),
  ('longest', 90, 's', 'A fight longer than this is called unwinnable'),
  ('search_length', 30, 's', 'A search judges the average over a fight of this length when no boss is given'),
  ('dodge_every_low', 4, 's', 'How often a boss makes you break off a skill you hold down, on average, in the low reading. Our estimate: nobody timed it'),
  ('dodge_every_likely', 8, 's', 'The same in the likely reading'),
  ('dodge_every_high', 15, 's', 'The same in the high reading'),
  ('dodge_takes', 0.6, 's', 'What one dodge costs before the skill can be held again. Our estimate'),
  ('pack_packs', 4, 'packs', 'Packs on one screen in a clearing test. Our estimate'),
  ('pack_size', 10, 'monsters', 'Monsters in a pack. Our estimate; the same for every build, so builds compare'),
  ('pack_spread', 1.4, 'm', 'How far a monster stands from the middle of its pack (one standard deviation). Our estimate'),
  ('pack_magic', 0.3, 'of the monsters', 'Share of magic monsters. Our estimate'),
  ('pack_magic_life', 2, 'times', 'Life of a magic monster against a normal one: not in the client tables, our estimate'),
  ('pack_life_more', 1.3, 'times', 'More monster life in maps, as the strongest tier of that waystone modifier gives [endgame/waystone-modifiers]'),
  ('pack_level', 80, 'area level', 'Maps are cleared at this level at most; before that at the level of the character'),
  ('pack_screens', 240, 'screens', 'How many are cleared for an answer: with 24 two sets of screens were up to 0.4 s apart'),
  ('screen_wide', 24, 'm', 'What one screen shows from left to right. Our estimate'),
  ('screen_high', 14, 'm', 'What one screen shows from top to bottom. Our estimate'),
  ('strike_reach', 2, 'm', 'How near you go for a melee skill without a dash of its own. Our estimate'),
  ('chain_reach', 3.5, 'm', 'How far a projectile jumps when it Chains. Our estimate: no text or table gives it'),
  ('far_reach', 12, 'm', 'How far a skill reaches that is no melee skill: half a screen. Our estimate'),
  ('shotgun_share', 0.5, 'of the projectiles', 'Our estimate where the game lets several hit one target and nobody measured how many: Molten Shower gave 3 of 6'),
  ('shortest_cooldown', 0.1, 's', 'No trigger goes off faster than this, however far its cooldown is cut'),
  ('drain_catches_at', 1, 's', 'When a mana draining aura catches you in the fight that tests it'),
  ('curse_delay', 1.5, 's', 'A curse area works this long after its cast [R-0602]; 0 when a line says curses have no Activation Delay'),
  ('curse_worth', 0.1137, 'of full damage', 'What each further curse is worth to toads, measured in PoB'),
  ('boss_hit_takes', 0.5, 'of the full pool', 'What one boss hit takes from Mana that is taken before Life, in the fight that tests it. Our estimate'),
  ('boss_hit_every', 2, 's', 'How often such a hit lands in that fight. Our estimate: nobody timed it'),
  ('boss_hit_keeps', 0.75, 'of the damage', 'A build that shields itself with the Mana it pays with must keep this share of its damage under those hits, or say why not'),
  ('flask_fits', 0.9, 'of a flask', 'You drink when this share of the flask fits in the pool'),
  ('remnants_found', 0.5, 'of the Remnants', 'Our estimate of how many Mana and Life Remnants you walk over on a boss before they are gone; nobody measured it'),
  ('scraps_found', 0.5, 'of the scraps', 'How many of all scraps of Scrap Collector you collect. A player who used it says they are still collected at full Ordnance; the share is our estimate for standing 2 m from the boss, nobody measured it. Never under the 4 each throw needs'),
  ('lands_end', 1, 'of the use', 'When a spell takes effect, which starts its cooldown since 1.0 [R-0343]: at the end of its cast'),
  ('lands_middle', 0.5, 'of the use', 'The same for an attack or a skill that moves you. Our estimate: a Blink was measured at less than half its cast [R-0386]'),
  ('counted_on', 0.8, 'of pool and flasks', 'What a search counts on of the pool and the flasks'),
  ('short_fight', 8, 's', 'A search plans its mana for a fight of at least this length, however strong the build'),
  ('rage_again', 0.5, 's', 'Only one Hit in this time can give Rage [keyword/rage]'),
  ('charges_last', 15, 's', 'How long charges last [keyword/charges]'),
  ('chalice_charges', 2, 'flask charges a second', 'What Overflowing Chalice gives life and mana flasks [keyword/overflowing-chalice, R-0333]'),
  ('charge_rounds', 4000, 'rounds', 'How many rounds of a cycle are played for charges, after 50 to warm up'),
  ('most_uses', 6, 'uses', 'With no plan saved, a skill that empowers the next Strike is pressed again after 1 to this many uses of the main skill, whichever deals most'),
  ('impales_most', 20, 'Impales', 'What one target can hold [mechanics/impale]'),
  ('impale_share', 0.3, 'of the hit', 'Physical damage each Impale stores, before Magnitude [mechanics/impale]'),
  ('impale_eruption', 0.2, 'of what was stored', 'More damage when the target is Poisoned as an Impale is taken out, taken to hit that target too [mechanics/impale]'),
  ('minions_extract', 1, 'of the Impales', 'Minions'' attacks take Impales out as yours do: no text says whose hit it must be, and nobody filmed it in 1.0 [S-0614]. The low reading counts none'),
  ('broken_armour_s', 15, 's', 'How long Fully Broken Armour lasts on a monster [keyword/armour-break]'),
  ('broken_armour_more', 0.25, 'increased', 'Physical damage from hits a monster with Fully Broken Armour takes [keyword/armour-break]'),
  ('aggravated', 2, 'times', 'Aggravated Bleeding, or Bleeding on a moving enemy, deals 100% more [S-0029]');

-- How much of a fight a player stands within a few metres of the enemy, by the kind of main skill: how it is really played, not how far it could reach. label: a tag of the
-- skill, or NULL for any other. The skill's highest row counts.
CREATE TABLE "close_play" (
  "id" INTEGER PRIMARY KEY,
  "label" TEXT UNIQUE,
  "share" REAL NOT NULL CHECK ("share" BETWEEN 0 AND 1),
  "basis" TEXT NOT NULL CHECK ("basis" IN ('measured', 'as played', 'game text', 'estimate')),
  "why" TEXT NOT NULL,
  "source" TEXT NOT NULL,
  "game_version" TEXT NOT NULL
);

INSERT INTO "close_play" VALUES
  (1, 'Melee', 1, 'game text', 'It only reaches what is beside you', 'keyword/melee', '1.0.1'),
  (2, 'Grenade', 0.9, 'as played', 'A player''s word: grenades are played very close to a boss, as they explode where they land. A tenth is kept off for steps away', 'keyword/grenade-skills', '1.0.1'),
  (3, 'Nova', 0.9, 'estimate', 'It goes out from you, so you stand in what you hit. A tenth is kept off for steps away', 'keyword/nova-skills', '1.0.1'),
  (4, NULL, 0.5, 'estimate', 'A skill that hits from afar: nobody measured how often its player stands close', 'keyword/projectile', '1.0.1');

-- How much of the time a state holds, on a boss alone and in packs. With an enabler: once that is worn or taken; without: for a build that does nothing for it.
-- near: 1 when you have to stand within a few metres of the enemy; the kind of main skill then counts it for its share in "close_play". needs: what the player does for it. What no row covers is unknown: tools/packages.py says so and ranks it at half. A build's own answer goes in its reasons ("uptime:<setting>").
CREATE TABLE "condition_uptime" (
  "id" INTEGER PRIMARY KEY,
  "condition_id" TEXT NOT NULL REFERENCES condition(id),
  "enabler_id" TEXT REFERENCES condition_enabler(id),
  "scene" TEXT NOT NULL CHECK ("scene" IN ('boss', 'pack')),
  "share" REAL NOT NULL CHECK ("share" BETWEEN 0 AND 1),
  "near" INTEGER NOT NULL CHECK ("near" IN (0, 1)),
  "needs" TEXT NOT NULL,
  "basis" TEXT NOT NULL CHECK ("basis" IN ('measured', 'game text', 'estimate')),
  "why" TEXT NOT NULL,
  "source" TEXT NOT NULL,
  "game_version" TEXT NOT NULL
);

INSERT INTO "condition_uptime" VALUES
  (1, 'surrounded', NULL, 'boss', 0, 0, 'nothing you do helps', 'game text', 'It takes 5 enemies within 3 metres, and a boss alone is one', 'keyword/surrounded', '1.0.1'),
  (2, 'surrounded', NULL, 'pack', 0.6, 1, 'stand in the pack', 'estimate', 'Five within 3 metres while a pack still lives. The last few of it are too few', 'keyword/surrounded', '1.0.1'),
  (3, 'surrounded', 'surrounded/Constricting_Command/1', 'boss', 0.9, 1, 'wear one that rolled 4 fewer, and stay within 3 metres of the boss', 'estimate', '5 less 4 is 1 enemy, so a lone boss is enough. A roll of 2 or 3 gives nothing on a lone boss. A tenth is lost stepping away', 'unique/constricting-command', '1.0.1'),
  (4, 'surrounded', 'surrounded/Constricting_Command/1', 'pack', 0.9, 1, 'stand in the pack', 'estimate', 'One enemy within 3 metres is enough', 'unique/constricting-command', '1.0.1'),
  (5, 'blinded', 'blinded/Decree_of_Acuity/1', 'boss', 1, 0, 'wear it', 'game text', 'You are Blind has no condition', 'unique/decree-of-acuity', '1.0.1'),
  (6, 'blinded', 'blinded/Decree_of_Acuity/1', 'pack', 1, 0, 'wear it', 'game text', 'You are Blind has no condition', 'unique/decree-of-acuity', '1.0.1'),
  (7, 'ignited', 'ignited/23630/1', 'boss', 0.9, 0, 'ignite the boss again and again, and don''t be immune to Ignite', 'estimate', 'Each Ignite you cause comes back to you and lasts 5 seconds by default. The start of a fight is without it', 'keyword/ignite', '1.0.1'),
  (8, 'ignited', 'ignited/23630/1', 'pack', 0.8, 0, 'ignite what you kill, and don''t be immune to Ignite', 'estimate', 'As on a boss, with gaps between packs', 'keyword/ignite', '1.0.1'),
  (9, 'low-life', 'low-life/Cowards_Legacy/1', 'boss', 1, 0, 'wear it', 'game text', 'You count as on Low Life has no condition', 'unique/cowards-legacy', '1.0.1'),
  (10, 'low-life', 'low-life/Cowards_Legacy/1', 'pack', 1, 0, 'wear it', 'game text', 'You count as on Low Life has no condition', 'unique/cowards-legacy', '1.0.1'),
  (11, 'enemy-blinded', 'enemy-blinded/Gloomform/1', 'boss', 1, 1, 'stay close enough for your Presence', 'game text', 'Every enemy in your Presence is Blinded', 'unique/gloomform', '1.0.1'),
  (12, 'enemy-blinded', 'enemy-blinded/Gloomform/1', 'pack', 1, 1, 'stay close enough for your Presence', 'game text', 'Every enemy in your Presence is Blinded', 'unique/gloomform', '1.0.1'),
  (13, 'enemy-blinded', 'enemy-blinded/Sandstorm_Visage/1', 'boss', 1, 1, 'stay close enough for your Presence', 'game text', 'Every enemy in your Presence is Blinded', 'unique/sandstorm-visage', '1.0.1'),
  (14, 'enemy-blinded', 'enemy-blinded/Sandstorm_Visage/1', 'pack', 1, 1, 'stay close enough for your Presence', 'game text', 'Every enemy in your Presence is Blinded', 'unique/sandstorm-visage', '1.0.1'),
  (15, 'enemy-intimidated', 'enemy-intimidated/Perfidy/1', 'boss', 1, 1, 'stay close enough for your Presence', 'game text', 'Every enemy in your Presence is Intimidated', 'unique/perfidy', '1.0.1'),
  (16, 'enemy-intimidated', 'enemy-intimidated/Perfidy/1', 'pack', 1, 1, 'stay close enough for your Presence', 'game text', 'Every enemy in your Presence is Intimidated', 'unique/perfidy', '1.0.1'),
  (17, 'enemy-low-life', NULL, 'boss', 0.35, 0, 'nothing', 'game text', 'The last 35% of its life', 'keyword/low-life', '1.0.1'),
  (18, 'enemy-low-life', NULL, 'pack', 0.35, 0, 'nothing', 'game text', 'The last 35% of each one''s life, and less when a hit kills', 'keyword/low-life', '1.0.1'),
  (19, 'enemy-low-life', 'enemy-low-life/The_Deepest_Tower/1', 'boss', 1, 1, 'stay close enough for your Presence', 'game text', 'Every enemy in your Presence counts as on Low Life', 'unique/the-deepest-tower', '1.0.1'),
  (20, 'enemy-low-life', 'enemy-low-life/The_Deepest_Tower/1', 'pack', 1, 1, 'stay close enough for your Presence', 'game text', 'Every enemy in your Presence counts as on Low Life', 'unique/the-deepest-tower', '1.0.1'),
  (21, 'enemy-full-life', NULL, 'boss', 0, 0, 'nothing', 'game text', 'Only the first hit finds it so', 'keyword/low-life', '1.0.1'),
  (22, 'empowered', 'empowered/The_Empty_Roar/1', 'boss', 1, 0, 'wear it and use attacks', 'game text', 'All Attacks count as Empowered Attacks', 'unique/the-empty-roar', '1.0.1'),
  (23, 'empowered', 'empowered/The_Empty_Roar/1', 'pack', 1, 0, 'wear it and use attacks', 'game text', 'All Attacks count as Empowered Attacks', 'unique/the-empty-roar', '1.0.1'),
  (24, 'surrounded', 'surrounded/24766/1', 'boss', 0, 1, 'stand in the pack', 'estimate', 'A wider area finds five enemies more often, and still finds only one on a lone boss', 'keyword/surrounded', '1.0.1'),
  (25, 'surrounded', 'surrounded/24766/1', 'pack', 0.7, 1, 'stand in the pack', 'estimate', 'A wider area finds five enemies more often, and still finds only one on a lone boss', 'keyword/surrounded', '1.0.1'),
  (26, 'surrounded', 'surrounded/Rearguard/1', 'boss', 0, 1, 'stand in the pack', 'estimate', 'A wider area finds five enemies more often, and still finds only one on a lone boss', 'keyword/surrounded', '1.0.1'),
  (27, 'surrounded', 'surrounded/Rearguard/1', 'pack', 0.7, 1, 'stand in the pack', 'estimate', 'A wider area finds five enemies more often, and still finds only one on a lone boss', 'keyword/surrounded', '1.0.1'),
  (28, 'enemy-bleed-aggravated', 'enemy-bleed-aggravated/9085/1', 'boss', 1, 0, 'make them bleed', 'game text', 'Bleeding you inflict is Aggravated has no condition', 'keyword/aggravated-bleeding', '1.0.1'),
  (29, 'enemy-bleed-aggravated', 'enemy-bleed-aggravated/9085/1', 'pack', 1, 0, 'make them bleed', 'game text', 'Bleeding you inflict is Aggravated has no condition', 'keyword/aggravated-bleeding', '1.0.1'),
  (30, 'enemy-bleed-aggravated', 'enemy-bleed-aggravated/Apron_of_Emiran/1', 'boss', 1, 0, 'make them bleed', 'game text', 'Bleeding you inflict is Aggravated has no condition', 'unique/apron-of-emiran', '1.0.1'),
  (31, 'enemy-bleed-aggravated', 'enemy-bleed-aggravated/Apron_of_Emiran/1', 'pack', 1, 0, 'make them bleed', 'game text', 'Bleeding you inflict is Aggravated has no condition', 'unique/apron-of-emiran', '1.0.1'),
  (32, 'enemy-blinded', 'enemy-blinded/Vestige_of_Darkness/1', 'boss', 1, 1, 'stay close enough for your Presence', 'game text', 'Every enemy in your Presence is Blinded', 'unique/vestige-of-darkness', '1.0.1'),
  (33, 'enemy-blinded', 'enemy-blinded/Vestige_of_Darkness/1', 'pack', 1, 1, 'stay close enough for your Presence', 'game text', 'Every enemy in your Presence is Blinded', 'unique/vestige-of-darkness', '1.0.1'),
  (34, 'enemy-hindered', 'enemy-hindered/Amor_Mandragora/1', 'boss', 1, 1, 'stay close enough for your Presence', 'game text', 'Every enemy in your Presence is Hindered', 'unique/amor-mandragora', '1.0.1'),
  (35, 'enemy-hindered', 'enemy-hindered/Amor_Mandragora/1', 'pack', 1, 1, 'stay close enough for your Presence', 'game text', 'Every enemy in your Presence is Hindered', 'unique/amor-mandragora', '1.0.1'),
  (36, 'onslaught', 'onslaught/Thrillsteel/1', 'boss', 1, 0, 'wear it', 'game text', 'Onslaught has no condition', 'unique/thrillsteel', '1.0.1'),
  (37, 'onslaught', 'onslaught/Thrillsteel/1', 'pack', 1, 0, 'wear it', 'game text', 'Onslaught has no condition', 'unique/thrillsteel', '1.0.1'),
  (38, 'onslaught', 'onslaught/Death_Rush/1', 'boss', 0, 0, 'keep killing', 'estimate', '4 seconds from every kill, and a lone boss is no kill', 'unique/death-rush', '1.0.1'),
  (39, 'onslaught', 'onslaught/Death_Rush/1', 'pack', 0.8, 0, 'keep killing', 'estimate', '4 seconds from every kill, and a lone boss is no kill', 'unique/death-rush', '1.0.1'),
  (40, 'unholy-might', 'unholy-might/The_Unborn_Lich/1', 'boss', 1, 0, 'wear it', 'game text', 'You have Unholy Might has no condition', 'unique/the-unborn-lich', '1.0.1'),
  (41, 'unholy-might', 'unholy-might/The_Unborn_Lich/1', 'pack', 1, 0, 'wear it', 'game text', 'You have Unholy Might has no condition', 'unique/the-unborn-lich', '1.0.1'),
  (42, 'arcane-surge', 'arcane-surge/8867/1', 'boss', 1, 0, 'take it', 'game text', 'You have Arcane Surge has no condition', 'keyword/arcane-surge', '1.0.1'),
  (43, 'arcane-surge', 'arcane-surge/8867/1', 'pack', 1, 0, 'take it', 'game text', 'You have Arcane Surge has no condition', 'keyword/arcane-surge', '1.0.1'),
  (44, 'arcane-surge', 'arcane-surge/Midnight_Braid/1', 'boss', 0.5, 0, 'press a Mana Flask again and again', 'estimate', 'A flask fills from kills, and on a boss far more slowly', 'unique/midnight-braid', '1.0.1'),
  (45, 'arcane-surge', 'arcane-surge/Midnight_Braid/1', 'pack', 0.8, 0, 'press a Mana Flask again and again', 'estimate', 'A flask fills from kills, and on a boss far more slowly', 'unique/midnight-braid', '1.0.1'),
  (46, 'enemy-intimidated', 'enemy-intimidated/46444/1', 'boss', 0, 0, 'keep killing', 'estimate', 'It takes a kill', 'keyword/intimidate', '1.0.1'),
  (47, 'enemy-intimidated', 'enemy-intimidated/46444/1', 'pack', 0.7, 0, 'keep killing', 'estimate', 'It takes a kill', 'keyword/intimidate', '1.0.1'),
  (48, 'enemy-intimidated', 'enemy-intimidated/22532/1', 'boss', 0.3, 0, 'freeze, stun, pin or electrocute', 'estimate', '4 seconds from each time a boss is Immobilised, which grows rarer through a fight', 'keyword/immobilised', '1.0.1'),
  (49, 'enemy-intimidated', 'enemy-intimidated/22532/1', 'pack', 0.3, 0, 'freeze, stun, pin or electrocute', 'estimate', '4 seconds from each time a boss is Immobilised, which grows rarer through a fight', 'keyword/immobilised', '1.0.1'),
  (50, 'enemy-intimidated', 'enemy-intimidated/32683/1', 'boss', 0.3, 0, 'freeze, stun, pin or electrocute', 'estimate', '4 seconds from each time a boss is Immobilised, which grows rarer through a fight', 'keyword/immobilised', '1.0.1'),
  (51, 'enemy-intimidated', 'enemy-intimidated/32683/1', 'pack', 0.3, 0, 'freeze, stun, pin or electrocute', 'estimate', '4 seconds from each time a boss is Immobilised, which grows rarer through a fight', 'keyword/immobilised', '1.0.1'),
  (52, 'enemy-intimidated', 'enemy-intimidated/Blackheart/1', 'boss', 0.95, 0, 'hit a few times a second', 'estimate', 'A quarter of the hits for 4 seconds: two hits a second keep it up nine tenths of the time', 'unique/blackheart', '1.0.1'),
  (53, 'enemy-intimidated', 'enemy-intimidated/Blackheart/1', 'pack', 0.6, 0, 'hit a few times a second', 'estimate', 'A quarter of the hits for 4 seconds: two hits a second keep it up nine tenths of the time', 'unique/blackheart', '1.0.1'),
  (54, 'enemy-intimidated', 'enemy-intimidated/Kaoms_Heart/1', 'boss', 0.4, 0, 'be hit', 'estimate', 'Only an enemy that has just hit you, and most hits of a boss are there to be dodged', 'unique/kaoms-heart', '1.0.1'),
  (55, 'enemy-intimidated', 'enemy-intimidated/Kaoms_Heart/1', 'pack', 0.4, 0, 'be hit', 'estimate', 'Only an enemy that has just hit you, and most hits of a boss are there to be dodged', 'unique/kaoms-heart', '1.0.1'),
  (56, 'enemy-maimed', 'enemy-maimed/12906/1', 'boss', 0.2, 0, 'Pin them', 'estimate', '4 seconds from each Pin that ends, and a boss is Pinned a few times in a fight', 'keyword/pinned', '1.0.1'),
  (57, 'enemy-maimed', 'enemy-maimed/12906/1', 'pack', 0.2, 0, 'Pin them', 'estimate', '4 seconds from each Pin that ends, and a boss is Pinned a few times in a fight', 'keyword/pinned', '1.0.1'),
  (58, 'enemy-maimed', 'enemy-maimed/13482/1', 'boss', 0.7, 0, 'break their Armour fully', 'estimate', 'As long as Armour stays broken, if you break it', 'keyword/armour-break', '1.0.1'),
  (59, 'enemy-maimed', 'enemy-maimed/13482/1', 'pack', 0.4, 0, 'break their Armour fully', 'estimate', 'As long as Armour stays broken, if you break it', 'keyword/armour-break', '1.0.1'),
  (60, 'enemy-maimed', 'enemy-maimed/41580/1', 'boss', 0.95, 0, 'hit with attacks a few times a second', 'estimate', 'A quarter of the hits for some seconds', 'keyword/maim', '1.0.1'),
  (61, 'enemy-maimed', 'enemy-maimed/41580/1', 'pack', 0.6, 0, 'hit with attacks a few times a second', 'estimate', 'A quarter of the hits for some seconds', 'keyword/maim', '1.0.1'),
  (62, 'enemy-maimed', 'enemy-maimed/46696/1', 'boss', 0.8, 0, 'hit with attacks a few times a second', 'estimate', 'A tenth of the hits for some seconds', 'keyword/maim', '1.0.1'),
  (63, 'enemy-maimed', 'enemy-maimed/46696/1', 'pack', 0.4, 0, 'hit with attacks a few times a second', 'estimate', 'A tenth of the hits for some seconds', 'keyword/maim', '1.0.1'),
  (64, 'enemy-full-life', 'enemy-full-life/The_Honoured_Dead/1', 'boss', 0.7, 0, 'break their Armour fully', 'estimate', 'As long as Armour stays broken, if you break it', 'unique/the-honoured-dead', '1.0.1'),
  (65, 'enemy-full-life', 'enemy-full-life/The_Honoured_Dead/1', 'pack', 0.4, 0, 'break their Armour fully', 'estimate', 'As long as Armour stays broken, if you break it', 'unique/the-honoured-dead', '1.0.1'),
  (66, 'enemy-crushed', 'enemy-crushed/Marohi_Erqi/1', 'boss', 1, 0, 'hit', 'game text', 'Every hit Crushes', 'unique/marohi-erqi', '1.0.1'),
  (67, 'enemy-crushed', 'enemy-crushed/Marohi_Erqi/1', 'pack', 1, 0, 'hit', 'game text', 'Every hit Crushes', 'unique/marohi-erqi', '1.0.1'),
  (68, 'enemy-crushed', 'enemy-crushed/Trephina/1', 'boss', 1, 0, 'hit', 'game text', 'Every hit Crushes', 'unique/trephina', '1.0.1'),
  (69, 'enemy-crushed', 'enemy-crushed/Trephina/1', 'pack', 1, 0, 'hit', 'game text', 'Every hit Crushes', 'unique/trephina', '1.0.1'),
  (70, 'full-mana', 'full-mana/Idle_Hands/1', 'boss', 0.3, 0, 'cast little', 'estimate', 'Nine tenths of your mana, which any skill with a real cost takes you under', 'unique/idle-hands', '1.0.1'),
  (71, 'full-mana', 'full-mana/Idle_Hands/1', 'pack', 0.3, 0, 'cast little', 'estimate', 'Nine tenths of your mana, which any skill with a real cost takes you under', 'unique/idle-hands', '1.0.1'),
  (72, 'on-consecrated-ground', 'on-consecrated-ground/Gifts_from_Above/1', 'boss', 0.4, 0, 'stand still', 'estimate', 'Only while stationary', 'unique/gifts-from-above', '1.0.1'),
  (73, 'on-consecrated-ground', 'on-consecrated-ground/Gifts_from_Above/1', 'pack', 0.2, 0, 'stand still', 'estimate', 'Only while stationary', 'unique/gifts-from-above', '1.0.1'),
  (74, 'low-life', 'low-life/Serpents_Lesson/1', 'boss', 0.7, 0, 'spend mana down to 35% and stay there', 'estimate', 'A build that spends mana as it comes stays low most of the time', 'unique/serpents-lesson', '1.0.1'),
  (75, 'low-life', 'low-life/Serpents_Lesson/1', 'pack', 0.7, 0, 'spend mana down to 35% and stay there', 'estimate', 'A build that spends mana as it comes stays low most of the time', 'unique/serpents-lesson', '1.0.1'),
  (76, 'low-mana', 'low-mana/Serpents_Lesson/1', 'boss', 0.3, 0, 'be at 35% of your life or less', 'estimate', 'A build that reserves no life is there only when it is about to die', 'unique/serpents-lesson', '1.0.1'),
  (77, 'low-mana', 'low-mana/Serpents_Lesson/1', 'pack', 0.3, 0, 'be at 35% of your life or less', 'estimate', 'A build that reserves no life is there only when it is about to die', 'unique/serpents-lesson', '1.0.1'),
  (78, 'shocked', 'shocked/Redflare_Conduit/1', 'boss', 0.6, 0, 'reach maximum Power Charges again and again', 'estimate', 'A Shock on you lasts 4 seconds by default', 'unique/redflare-conduit', '1.0.1'),
  (79, 'shocked', 'shocked/Redflare_Conduit/1', 'pack', 0.6, 0, 'reach maximum Power Charges again and again', 'estimate', 'A Shock on you lasts 4 seconds by default', 'unique/redflare-conduit', '1.0.1'),
  (80, 'blinded', 'blinded/25619/1', 'boss', 0.9, 0, 'blind with your hits', 'estimate', 'Each Blind you inflict comes back to you, if you inflict it at all', 'keyword/blind', '1.0.1'),
  (81, 'blinded', 'blinded/25619/1', 'pack', 0.7, 0, 'blind with your hits', 'estimate', 'Each Blind you inflict comes back to you, if you inflict it at all', 'keyword/blind', '1.0.1'),
  (82, 'enemy-maimed', 'enemy-maimed/maim/1', 'boss', 0.95, 0, 'hit with the supported attack', 'estimate', 'Every hit Maims for some seconds', 'keyword/maim', '1.0.1'),
  (83, 'enemy-maimed', 'enemy-maimed/maim/1', 'pack', 0.6, 0, 'hit with the supported attack', 'estimate', 'Every hit Maims for some seconds', 'keyword/maim', '1.0.1'),
  (84, 'enemy-crushed', 'enemy-crushed/styrns-ferocity/1', 'boss', 0.95, 0, 'hit with the supported skill', 'estimate', 'Every hit Crushes for 8 seconds', 'keyword/crushed', '1.0.1'),
  (85, 'enemy-crushed', 'enemy-crushed/styrns-ferocity/1', 'pack', 0.6, 0, 'hit with the supported skill', 'estimate', 'Every hit Crushes for 8 seconds', 'keyword/crushed', '1.0.1'),
  (86, 'shocked', 'shocked/overamplification/1', 'boss', 0.8, 0, 'shock with the supported skill, and don''t be immune to Shock', 'estimate', 'Each Shock you cause comes back to you, if the skill shocks at all', 'keyword/shock', '1.0.1'),
  (87, 'shocked', 'shocked/overamplification/1', 'pack', 0.6, 0, 'shock with the supported skill, and don''t be immune to Shock', 'estimate', 'Each Shock you cause comes back to you, if the skill shocks at all', 'keyword/shock', '1.0.1'),
  (88, 'enemy-blinded', 'enemy-blinded/surprise-attack/1', 'boss', 0, 0, 'hit enemies that are on full life', 'estimate', 'Only the first hit finds a boss on full life', 'keyword/blind', '1.0.1'),
  (89, 'enemy-blinded', 'enemy-blinded/surprise-attack/1', 'pack', 0.5, 0, 'hit enemies that are on full life', 'estimate', 'Only the first hit finds a boss on full life', 'keyword/blind', '1.0.1'),
  (90, 'enemy-dazed', 'enemy-dazed/opening-move/1', 'boss', 0, 0, 'hit enemies that are on full life', 'estimate', 'Only the first hit finds a boss on full life', 'keyword/daze', '1.0.1'),
  (91, 'enemy-dazed', 'enemy-dazed/opening-move/1', 'pack', 0.5, 0, 'hit enemies that are on full life', 'estimate', 'Only the first hit finds a boss on full life', 'keyword/daze', '1.0.1');
