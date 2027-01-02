-- Headless PoB server for the harness (tools/pob_headless.py starts it).
-- Run from PoB's src/ folder. Reads one JSON command per stdin line and
-- answers one line "@@ <json>" on stdout (PoB's own chatter has no prefix).
--   {"cmd":"load","path":"<build.xml>"}        -> context, allocated nodes, base metrics
--   {"cmd":"eval","add":[ids],"remove":[ids]}  -> metrics with those nodes changed; "picks":[{"id":N,"to":"Strength"}] adds attribute passives
--   {"cmd":"loadout","name":"<title>","level":N} -> switch the loaded file to a loadout (no reload)
--   {"cmd":"saved_form"}                       -> the stats and config settings PoB would save for this loadout
--   {"cmd":"describe"}                         -> socket groups with their gems, item slots with raw text
--   {"cmd":"item_text","unique":"<name>"} or {...,"base":"<name>","mods":[..],"runes":[..]} -> the item's text (no build needed)
--   {"cmd":"text"}                             -> the loaded build as the text PoB would save
--   {"cmd":"loadouts"}                         -> names of the file's loadouts
--   {"cmd":"radius_mods"}                      -> every modifier a Time-Lost jewel can have by id, with "Small/Notable Passive Skills in Radius also grant" before it
--   {"cmd":"weapon_damage","raw":...}         -> a weapon's damage by type and attacks a second, as the item shows them
--   {"cmd":"view"}                             -> the loadout as PoB shows it: item tooltips, gems, passives, damage sources
--   {"cmd":"skill_use"}                        -> weapon sets each group is ticked for, damage part each skill counts, who can't break Armour
--   {"cmd":"show","name":"<skill>"}            -> look at this skill, so that costs are its own; metrics
--   {"cmd":"settings","all":true}              -> config settings that differ from PoB's defaults, or all of them with their choices
--   {"cmd":"unread"}                           -> lines of worn items, passives and custom modifiers PoB can't read
--   {"cmd":"conditions"}                       -> yes-or-no settings that are off, and the passives waiting for one
--   {"cmd":"tree"}                             -> every main-tree node position and connection (for drawing)
--   {"cmd":"swap", ...changes}                 -> metrics with gems/items/nodes changed, then undone
--   {"cmd":"apply", ...changes}                -> same changes kept; becomes the new base
--     changes: "gems":[{"group":G,"index":I,"name":..,"level":..,"quality":..} or {..,"remove":true}]
--              (a gem in another's place keeps that gem's level and quality unless given its own)
--              "items":[{"slot":"Ring 1","raw":"<item text>"}]  ("raw":"" empties the slot)
--              "attributes":[{"id":N,"to":"Strength"}]  (an attribute passive's pick)
--              "add"/"remove": node ids (swap only)
--   {"cmd":"planner","name":"<title>"}         -> that loadout as PoB's exporter writes it for the in-game planner, plus item levels
--   {"cmd":"quit"}
-- Node changes use PoB's own calculator override (the one its tree tooltips
-- use), so nothing is written back to the build.

-- "Slam Skills you use yourself" don't include a slam that a totem uses or one that is triggered, but PoB gives those their Aftershock chance too.
-- PoB reads its modifier lines while it starts, so its reader is wrapped as soon as it exists.
local corrected = {}   -- a PoB module -> what is set right in it once it is loaded
setmetatable(_G, { __newindex = function(t, k, v)
	if k == "LoadModule" then
		return rawset(t, k, function(name, ...)
			local found = { v(name, ...) }
			if corrected[name] then corrected[name](found[1]) end
			return unpack(found)
		end)
	end
	rawset(t, k, v)
	if k ~= "modLib" then return end
	setmetatable(v, { __newindex = function(lib, name, f)
		if name ~= "parseMod" then return rawset(lib, name, f) end
		rawset(lib, name, function(line, ...)
			-- Queen of the Forest: PoB can't read "Increases Movement Speed by 25%, plus 1% per 600 Evasion Rating, up to a maximum of 75%", nor the line
			-- after it. Its own movement speed has a name of its own, and OnlyThisMovementSpeed makes it all there is (see Override below).
			if type(line) == "string" then
				local base, each, div, most = line:match("^Increases Movement Speed by (%d+)%%, plus (%d+)%% per (%d+) Evasion Rating, up to a maximum of (%d+)%%$")
				if base then
					return { modLib.createMod("ThisMovementSpeed", "INC", tonumber(base), ""),
						modLib.createMod("ThisMovementSpeed", "INC", tonumber(each), "", { type = "PerStat", stat = "Evasion", div = tonumber(div), limit = most - base, limitTotal = true }), modLib.createMod("OnlyThisMovementSpeed", "FLAG", true, "") }
				end
				if line == "Other Modifiers to Movement Speed except for Sprinting do not apply" then return {} end
			end
			-- PoB reads "increased Magnitude of Impales inflicted", but not the short form of jewels and passives. "per ..." lines stay unread
			if type(line) == "string" then
				local n = line:lower():match("^([%d%.]+)%% increased impale magnitude$")
				if n then return { modLib.createMod("ImpaleEffect", "INC", tonumber(n), "") } end
			end
			-- Maligaro's Virtuosity: PoB doesn't read this line. Inevitable, Lucky and Bifurcated all count as rerolling (keyword/rerolling-critical-hit-chance)
			if type(line) == "string" and line:lower() == "your critical hit chance cannot be rerolled" then
				return { modLib.createMod("CritCannotReroll", "FLAG", true, "") }
			end
			-- Surefooted Sigil: Agility gives "the benefits of Sprinting" (keyword/agility), which counts here as having Sprinted Recently
			if type(line) == "string" and line:lower() == "skills which leap into the air grant agility when you land" then
				return { modLib.createMod("Condition:SprintedRecently", "FLAG", true, "") }
			end
			-- Splinter of Lorrata: PoB knows only the words from before 1.0. Necrotic Poison is what they said, any number on one target (keyword/necrotic-poison)
			if type(line) == "string" and line:lower() == "poison inflicted with this weapon is necrotic" then
				return f("Any number of Poisons from this Weapon can affect a target at the same time", ...)
			end
			local mods, extra = f(line, ...)
			if mods and type(line) == "string" and line:lower():find("haven't dealt a critical hit recently", 1, true) then
				for _, mod in ipairs(mods) do table.insert(mod, { type = "Condition", var = "CritsAllTheTime", neg = true }) end
			end
			if mods and type(line) == "string" and line:lower():find("slam skills you use yourself", 1, true) then
				for _, mod in ipairs(mods) do
					if mod.name == "AftershockChance" then
						table.insert(mod, { type = "SkillType", skillType = SkillType.UsedByTotem, neg = true })
						table.insert(mod, { type = "SkillType", skillType = SkillType.Triggered, neg = true })
					end
				end
			end
			return mods, extra
		end)
	end })
end })
-- Umbral Well: PoB 0.28.0 still gives the bonuses its Umbral Souls had before 1.0 (keyword/umbral-souls). The amounts come from the gems and are right.
local souls = {
	["Skeletal Warrior"] = { "BlockChance", "INC" }, ["Skeletal Sniper"] = { "PierceChance", "BASE" }, ["Skeletal Cleric"] = { "EnergyShield", "INC" },
	["Skeletal Arsonist"] = { "AilmentMagnitude", "INC", "Ignite" }, ["Skeletal Storm Mage"] = { "ManaRegen", "INC" },
	["Skeletal Frost Mage"] = { "DamageGainAsCold", "BASE" }, ["Skeletal Brute"] = { "EnemyImmobilisationBuildup", "INC" }, ["Skeletal Reaver"] = { "ImpaleEffect", "INC" },
}
local function now_souls(env)
	local db, given = env.modDB, {}
	if not db:Flag(nil, "UmbralWell") then return end
	db.NewMod = function(self, name, kind, value, source, ...)
		local minion = type(source) == "string" and source:match("^Umbral Well %- .-%% per (.+)$")
		local soul = minion and souls[minion]
		if not soul then return getmetatable(self).__index.NewMod(self, name, kind, value, source, ...) end
		if given[source] then return end   -- a Reaver's old bonus was four lines
		given[source] = true
		return getmetatable(self).__index.NewMod(self, soul[1], soul[2], value, source, 0, soul[3] and KeywordFlag[soul[3]] or 0, { type = "GlobalEffect", effectType = "Buff" })
	end
end
-- A skill entered twice, once for each part it hits with, has its gems in the character once. PoB counts the copy's supports too, and from
-- that count Gem Studded and its like take the colour there is most of. A group is a copy when every gem in it is the same.
local function supports_once(env)
	if env.supports_counted then return end   -- PoB starts over inside itself for some builds
	env.supports_counted = true
	local seen, n = {}, { 0, 0, 0 }
	for _, group in pairs(env.build.skillsTab.socketGroupList) do
		local names, colours = {}, { 0, 0, 0 }
		for _, gem in pairs(group.enabled and group.gemList or {}) do
			local support = gem.supportEffect and gem.supportEffect.grantedEffect
			names[#names + 1] = table.concat({ gem.gemId or gem.nameSpec or "", gem.level or 0, gem.quality or 0 }, "/")
			if support and not support.hidden and colours[support.color] then colours[support.color] = colours[support.color] + 1 end
		end
		table.sort(names)
		local key = (group.slot or "") .. "|" .. table.concat(names, "|")
		if names[1] and seen[key] then for i = 1, 3 do n[i] = n[i] + colours[i] end end
		seen[key] = true
	end
	if n[1] + n[2] + n[3] == 0 then return end
	local db, left, most = env.modDB, {}, 0
	for i, colour in ipairs({ "Red", "Green", "Blue" }) do
		left[i] = (db.multipliers[colour .. "SupportGems"] or 0) - n[i]
		db.multipliers[colour .. "SupportGems"] = left[i]
		most = math.max(most, left[i])
	end
	for i, colour in ipairs({ "Red", "Green", "Blue" }) do
		local others = math.max(left[i % 3 + 1], left[(i + 1) % 3 + 1])
		db.conditions["Majority" .. colour .. "SocketedSupports"] = left[i] > others or nil
		db.conditions["MostNumerous" .. colour .. "SocketedSupports"] = most > 0 and left[i] == most
	end
end
-- A skill with its own attack time ("This Skill has its own Attack time", such as Worldcutter): PoB gives it to the off hand and leaves the
-- main hand the speed of the weapon.
-- "Minimum Use Time is 0.65 seconds" (Leap Slam and other leaps): PoB doesn't read it. What attack speed would save below it is added back,
-- for each hand at the moment PoB asks for time added to an attack, when every other modifier to its speed is known.
local function least_use_time(actor, skill)
	local set, list, least = skill.activeEffect.statSet, skill.skillModList, nil
	for _, stat in ipairs(set and set.statSet and set.statSet.constantStats or {}) do
		if stat[1] == "skill_minimum_use_time_ms" then least = stat[2] / 1000 end
	end
	if not (least and list and actor.weaponData1) or rawget(list, "Sum") then return end
	local sum = list.Sum
	list.Sum = function(self, kind, cfg, name, ...)
		local added = sum(self, kind, cfg, name, ...)
		if kind ~= "BASE" or name ~= "TotalAttackTime" then return added end
		local hand = cfg and cfg == skill.weapon2Cfg and actor.weaponData2 or actor.weaponData1
		if not (hand and hand.AttackRate) then return added end
		local faster = round((1 + sum(self, "INC", cfg, "Speed") / 100) * self:More(cfg, "Speed"), 2)
		local time = (1 / hand.AttackRate + (skill.skillData.additionalAttackTime or 0)) / faster + added
		return added + math.max(0, least * (actor.output.ActionSpeedMod or 1) - time)
	end
end
-- Rain of Arrows: PoB hits one target as often as the game allows (every 0.12 s). Its arrows land at random places in the rain, so only some
-- find a boss: with the boss 1 m wide from its middle (our estimate), the share is (arrow's reach + 1 m)^2 / (rain's radius)^2, and arrows that
-- land within 0.12 s of a hit do nothing. A Frenzy Charge makes more arrows and lands them as much more often (1.0 patch notes: gem/rain-of-arrows);
-- it counts where the build has one to spend. It is used again when its rain ends, since there is one at a time: o.RainTime, which the cost follows.
local rain_boss = 10
local function rain_hits(actor, skill)
	local set, list, cfg, got = skill.activeEffect.statSet, skill.skillModList, skill.skillCfg, {}
	for _, stat in ipairs(set and set.statSet and set.statSet.constantStats or {}) do got[stat[1]] = stat[2] end
	local every = got["rain_of_arrows_delay_per_arrow"]
	if not (every and list and got["active_skill_base_secondary_area_of_effect_radius"]) then return end
	local more = (actor.modDB.multipliers.RemovableFrenzyCharge or actor.output.RemovableFrenzyCharges or 0) >= 1 and not list:Flag(cfg, "Condition:CannotConsumeCharges")
		and 1 + (got["rain_of_arrows_projectile_count_multiplier_per_frenzy_charge"] or 0) / 100 or 1
	local faster = math.max(0.1, calcLib.mod(list, cfg, "ProjectileSpeed"))
	local wide = math.sqrt(math.max(0.1, calcLib.mod(list, cfg, "AreaOfEffect")))
	local share = math.min(1, ((got["active_skill_base_secondary_area_of_effect_radius"] * wide + rain_boss) / (got["active_skill_base_area_of_effect_radius"] * wide)) ^ 2)
	local arrows = share * more * faster / (every / 1000)
	skill.skillData.hitTimeOverride = 1 / arrows + (got["rain_hit_delay_ms"] or 0) / 1000
	return every / 1000 / more / faster
end
-- Ice Shards: 16 shards lie at once and a new one takes the oldest one's place, so a shard must live until it arms and is set off: 1.5 s, or 3 s
-- with Controlled Hazard, or its whole duration with Delayed Reaction. A boss stands on them, so each goes off as soon as it can. The damage grows
-- with the time armed, "up to 400% more damage 2 seconds after arming" (gem/ice-shards), read as growing evenly. PoB counts one shard for every bolt it
-- can fire, none of the growth, and a rearmed shard as free; a rearmed one keeps its place and starts again at nothing, so none is counted here.
-- Firing faster than this only pushes out shards that haven't gone off: cost and bolts follow the shards.
local function shards_due(actor, skill)
	local effect, list, cfg, hand, got = skill.activeEffect.grantedEffect, skill.skillModList, skill.skillCfg, actor.weaponData1, {}
	for _, set in ipairs(effect.statSets or {}) do for _, stat in ipairs(set.constantStats or {}) do got[stat[1]] = stat[2] end end
	local most = got["permafrost_shard_limit"]
	if not (most and list and hand and hand.AttackRate) then return end
	local arm, lives = got["permafrost_shard_arming_time_ms"] / 1000, 0
	for _, linked in ipairs(skill.effectList or {}) do
		if linked.grantedEffect.id == "SupportHourglassPlayer" then return end   -- a cooldown longer than all of this: PoB has that right
		if linked.grantedEffect.id == "SupportControlledHazardPlayer" then lives = 3 end
		if linked.grantedEffect.id == "SupportDelayedReactionPlayer" then lives = got["base_skill_effect_duration"] / 1000 * calcLib.mod(list, cfg, "Duration", "PrimaryDuration") end
	end
	lives = math.max(arm, lives)
	if cfg and not skill.skillData.shardsGrow and list:Flag(cfg, "CanCreateHazards") then
		skill.skillData.shardsGrow = true
		list:NewMod("Damage", "MORE", got["permafrost_shard_damage_+%_final_after_1_second"] * math.min(1, (lives - arm) / (got["permafrost_shard_bonus_damage_delay_ms"] / 1000)), "Shard armed for a while")
		list:NewMod("HazardRearmChance", "BASE", -list:Sum("BASE", cfg, "HazardRearmChance"), "A rearmed shard keeps its place")
	end
	local each = math.max(1, list:Sum("BASE", cfg, "ProjectileCount") * list:More(cfg, "ProjectileCount"))
	local bolts = math.max(1, skill.skillData.boltCount or 16)
	local fired = bolts / (bolts / (hand.AttackRate * 4.5 * calcLib.mod(list, cfg, "Speed")) + (hand.ReloadTime or 0.8) / calcLib.mod(list, cfg, "ReloadSpeed", "Speed"))
	local shards = math.min(fired * each, most / lives)
	skill.skillData.hitTimeOverride, skill.skillData.shardLives, skill.skillData.shardMost, skill.skillData.shardHeld = 1 / shards, lives, most, 1 / fired
	for seconds, name in pairs({ [4] = "Four", [8] = "Eight" }) do   -- a clip is loaded again only when its bolts are due
		list:ReplaceMod("Multiplier:BoltsReloadedPast" .. name .. "Seconds", "OVERRIDE", shards / each * seconds, "Config")
	end
	return shards / each
end
-- Explosive Spear: "Limit 3 lodged Spears" at level 20, each going off when its detonation time is over (gem/explosive-spear), and one thrown past
-- the limit takes the oldest away (keyword/limit). PoB has every throw explode. Its own cap for Earthquake's ground does the rest here. Something
-- that detonates them sooner isn't counted; the Frenzy-Charged explosion is immediate and has no cap.
local function lodged(skill)
	local effect, list, set = skill.activeEffect.grantedEffect, skill.skillModList, skill.activeEffect.statSet
	set = set and set.statSet
	if effect.id ~= "ExplosiveSpearPlayer" or not (list and set) or set.label ~= "Explosion" or skill.skillData.hitRateLimitedByDetonation then return end
	local got = calcLib.buildSkillInstanceStats(skill.activeEffect, effect, effect.statSets[1])
	skill.skillData.hitRateLimitedByDetonation = true
	list:NewMod("ActiveEarthquakeLimit", "BASE", got["base_number_of_remote_spear_mines_allowed"] or 1, "Lodged Spears")
	if list:Sum("BASE", skill.skillCfg, "DetonationTime") == 0 then list:NewMod("DetonationTime", "BASE", (got["base_skill_detonation_time"] or 2500) / 1000, "Explosive Spear") end
end
-- Thunderous Impact goes off once for every landing of a skill that leaps (unique/thunderstep). PoB hits with it once in its own cast time.
local function once_a_landing(calcs)
	for i = 1, 60 do
		local name, triggers = debug.getupvalue(calcs.triggers, i)
		if name == "configTable" then
			triggers["TriggeredThunderousImpactPlayer"] = { triggerOnUse = true, sourceCond = function(skill) return skill.skillTypes[SkillType.Jumping] end }
			return
		end
	end
	error("PoB's list of triggers wasn't found")
end
corrected["Modules/Calcs"] = function(calcs)
	-- Runic Ward takes what would bring life below 1. With part of each life loss prevented (Grasping Wounds), PoB first cuts a hit to what life
	-- can take, so the ward lost 1 a hit and held for dozens more, up to 50 times the effective life. The cut part goes to the ward here.
	local reduce = calcs.reducePoolsByDamage
	calcs.reducePoolsByDamage = function(...)
		local left = reduce(...)
		local over = left.OverkillDamage or 0
		if left.Life > 0 and over > 0 then
			local held = math.min(over, left.Ward or 0)
			left.Ward, left.OverkillDamage, left.hitPoolRemaining = (left.Ward or 0) - held, over - held, left.hitPoolRemaining - held
			if over > held then left.Life = 0 end
		end
		return left
	end
	once_a_landing(calcs)
	local inner = calcs.offence
	local offence = function(env, actor, activeSkill)
		least_use_time(actor, activeSkill)
		lodged(activeSkill)
		local apart, bolts = rain_hits(actor, activeSkill), shards_due(actor, activeSkill)
		local done = inner(env, actor, activeSkill)
		local o = actor.output
		if apart and (o.ProjectileCount or 0) > 0 then o.RainTime = apart * o.ProjectileCount end
		local uses = bolts or apart and o.RainTime and 1 / o.RainTime
		if uses and (o.Speed or 0) > uses then
			for _, pool in ipairs({ "Mana", "Life", "ES", "Rage" }) do
				local cost = o[pool .. "PerSecondCost"]
				if cost and cost ~= o["Slowed" .. pool] then   -- PoB can come by here several times
					o["Slowed" .. pool] = cost * uses / o.Speed
					o[pool .. "PerSecondCost"] = o["Slowed" .. pool]
				end
			end
		end
		return done
	end
	calcs.offence = function(env, actor, activeSkill)
		local time, hand = activeSkill.skillData.attackTime, actor.weaponData1
		if not (time and hand and hand.AttackRate) then return offence(env, actor, activeSkill) end
		actor.weaponData1 = copyTable(hand, true)
		actor.weaponData1.AttackRate = 1000 / time
		offence(env, actor, activeSkill)
		actor.weaponData1 = hand
	end
	local start, perform = calcs.initEnv, calcs.perform
	calcs.initEnv = function(...)
		local found = { start(...) }
		supports_once(found[1])
		return unpack(found, 1, 4)
	end
	calcs.perform = function(env, ...)
		now_souls(env)
		perform(env, ...)
		-- dodge rolling without a pause, before movement speed (CalcTriggers.lua): metres of one roll, and how much faster it is
		local db, out = env.player.modDB, env.player.output
		if out then out.RollPace = db:Sum("BASE", nil, "DodgeRollDistance") * math.sqrt(math.max(0, 1 + db:Sum("INC", nil, "DodgeRollSpeed") / 100)) end
	end
end
-- No Sacrificial Flames is a count too: PoB takes an entered 0 for "not said" and fills in 3.
corrected["Modules/ConfigOptions"] = function(options)
	for _, option in ipairs(options) do
		if option.var == "multiplierSacrificialFlame" then option.type = "countAllowZero" end
	end
end
dofile("HeadlessWrapper.lua")
setmetatable(_G, nil)
data.skills.RainOfArrowsPlayer.statSets[1].statMap["rain_of_arrows_delay_per_arrow"] = {}   -- rain_hits has the rate

-- Giant's Blood from an item (Treefingers) holds a second two-handed weapon as the passive does. PoB adds an item's keystone only after it has
-- emptied the hand, so the hand is judged with the worn items' keystones as well. The caller goes on with the same table.
do
	local tab = common.classes.ItemsTab
	local judge = tab.ValidateWeaponSlots
	function tab:ValidateWeaponSlots(flags)
		for name, slot in pairs(flags and self.slots or {}) do
			local item = not name:match("Swap") and not slot.nodeId and self.items[slot.selItemId]
			for _, mod in ipairs(item and item.modList or {}) do
				if mod.name == "Keystone" and mod.value == "Giant's Blood" and not mod[1] then flags.giantsBlood = true end
			end
		end
		return judge(self, flags)
	end
end

-- Overwhelming Presence: 1.0's gem names its two stats with "_final" at the end, which PoB has no entry for.
for _, what in ipairs({ "ailment", "stun" }) do
	local stat = "skill_overwhelming_pressure_aura_enemy_" .. what .. "_threshold_+%"
	data.skillStatMap[stat .. "_final"] = data.skillStatMap[stat .. "_final"] or data.skillStatMap[stat]
end

-- Thunderous Impact: "Causes 2 additional Aftershocks" and "70% more Area of Effect if you've Sprinted Recently". PoB has no entry for either.
data.skillStatMap["slam_aftershocks_+_if_sprinted_recently"] = {
	{ name = "AftershockChance", type = "BASE", value = nil, flags = 0, keywordFlags = 0, { type = "Condition", var = "SprintedRecently" } }, mult = 100,
}
data.skillStatMap["skill_area_of_effect_+%_final_if_sprinted_recently"] = {
	{ name = "AreaOfEffect", type = "MORE", value = nil, flags = 0, keywordFlags = 0, { type = "Condition", var = "SprintedRecently" } },
}

-- Abyssal Pact "Sacrifices N% of a damageable Minion's maximum life to deal that much Physical damage". PoB has no entry for that line.
-- The life is that of the build's minion with the most of it: base life at its level, then the player's modifiers to minion life.
-- Whether there are enough minions left to sacrifice isn't counted here.
data.skillStatMap["skeletal_chains_aoe_%_health_dealt_as_physical_damage"] = {
	{ name = "SkillData", type = "LIST", value = { key = "minionLifeAsPhysical" }, flags = 0, keywordFlags = 0 },
	div = 100,
}
local function minion_life(skill)
	local minion = skill.minion
	if not (minion and minion.minionData and minion.minionData.life and minion.lifeTable) then return 0 end
	local inc, more = 0, 1
	for _, row in ipairs(skill.skillModList:List(skill.skillCfg, "MinionModifier")) do
		local mod = row.mod
		if mod and (not row.type or row.type == minion.type) and not mod[1] then
			if mod.name == "Life" and mod.type == "INC" then inc = inc + mod.value end
			if mod.name == "Life" and mod.type == "MORE" then more = more * (1 + mod.value / 100) end
			if mod.name == "Gigantic" and not minion.gigantic_counted then more, minion.gigantic_counted = more * 1.2, true end
		end
	end
	minion.gigantic_counted = nil
	return math.floor(minion.lifeTable[minion.level] * minion.minionData.life) * (1 + inc / 100) * more
end
-- Earthquake's aftershock is as wide as its own radius line says (2.4 to 3 m). PoB also reads the Jagged Ground's 1.8 m
-- into the same place, and which of the two came last changed from start to start.
if data.skills.EarthquakePlayer then
	data.skills.EarthquakePlayer.statSets[2].statMap["active_skill_base_tertiary_area_of_effect_radius"] = {}
end
if data.skills.AbyssalPactPlayer then
	data.skills.AbyssalPactPlayer.preDamageFunc = function(activeSkill, output)
		local most = 0
		for _, skill in ipairs(activeSkill.actor.activeSkillList or {}) do most = math.max(most, minion_life(skill)) end
		local hit = most * (activeSkill.skillData.minionLifeAsPhysical or 0)
		output.SacrificedMinionLife = most
		activeSkill.skillData.PhysicalBonusMin, activeSkill.skillData.PhysicalBonusMax = hit, hit
	end
end
-- Detonating Arrow's explosion gains the same fire damage per stage as its arrow (its own stats say so), but PoB maps that line and the
-- number of stages for the arrow alone.
if data.skills.DetonatingArrowPlayer then
	local arrow, explosion = data.skills.DetonatingArrowPlayer.statSets[1], data.skills.DetonatingArrowPlayer.statSets[2]
	local line = "detonating_arrow_all_damage_%_to_gain_as_fire_per_stage"
	explosion.statMap[line] = explosion.statMap[line] or arrow.statMap[line]
	table.insert(explosion.constantStats, { "detonating_arrow_max_number_of_stages", 4 })
end
-- Skills let go at full stages: PoB counts one stage unless the file says otherwise, though a full channel gives the skill's maximum.
for id, stage in pairs({ FlameblastPlayer = "FlameblastStage", DetonatingArrowPlayer = "DetonatingArrowStage", BonestormPlayer = "BonestormStage" }) do
	local skill = data.skills[id]
	if skill then
		local time, most = skill.preDamageFunc, stage:gsub("Stage$", "MaxStages")
		skill.preDamageFunc = function(activeSkill, output)
			local list, cfg = activeSkill.skillModList, activeSkill.skillCfg
			local left = list:Sum("BASE", cfg, "Multiplier:" .. most) - list:Sum("BASE", cfg, "Multiplier:" .. stage)
			if left > 0 and not activeSkill.activeEffect.srcInstance.skillStageCount then
				list:NewMod("Multiplier:" .. stage, "BASE", left, "Full channel")
			end
			return time(activeSkill, output)
		end
	end
end
-- Perfect Strike and Gathering Storm: PoB takes "channel end duration, % of use time" (35 and 85) for the time from hit to hit. The perfect window
-- opens after one whole attack time (test T-0053's sources, the 0.1.1 notes), so no round is shorter. The recovery after it isn't published.
for _, id in ipairs({ "PerfectStrikePlayer", "GatheringStormPlayer" }) do
	local skill = data.skills[id]
	if skill then
		local time = skill.preDamageFunc
		skill.preDamageFunc = function(activeSkill, output)
			time(activeSkill, output)
			local d = activeSkill.skillData
			d.hitTimeMultiplier, d.channelTimeMultiplier = math.max(1, d.hitTimeMultiplier or 1), math.max(1, d.channelTimeMultiplier or 1)
		end
	end
end
do
	local store, rerolls = common.classes.ModStore, { InevitableCriticalHits = true, CritChanceLucky = true, BifurcateCrit = true }
	local flag = store.Flag
	local function checked(self, cfg, name, ...)
		if rerolls[name] and flag(self, cfg, "CritCannotReroll") then return false end
		return flag(self, cfg, name, ...)
	end
	for _, class in ipairs({ "ModStore", "ModList", "ModDB" }) do
		local c = common.classes[class]
		if c and c.Flag == flag then c.Flag = checked end
	end
end
do   -- The level of a skill an item grants follows the item's level (28 copies read, combo C-179850532946922424), as a gem's follows the character's.
	-- PoB lets any item give level 20, which needs item level 90. An item whose text names no item level counts as the best that drops.
	local item, best = common.classes.Item, 86
	local build_list = item.BuildModList
	item.BuildModList = function(self, ...)
		local r = build_list(self, ...)
		for _, skill in ipairs(self.grantedSkills or {}) do
			local levels = (data.skills[skill.skillId] or {}).levels or {}
			while skill.level > 1 and skill.level <= 20 and levels[skill.level] and (levels[skill.level].levelRequirement or 0) > (self.itemLevel or best) do skill.level = skill.level - 1 end
		end
		return r
	end
end
-- "Hit Recently" changes with the first hit taken. hit_now.as: true or false reads every line as if it were so; .asked: a line in use asks for it.
-- .crits: this build has a critical hit in nearly every 4 s, so what needs none doesn't count, whatever its settings leave open (see rebase).
local hit_now = { asked = false, crits = false }
do
	local store = common.classes.ModStore
	local get = store.GetCondition
	local function asked(self, var, ...)
		if var == "CritsAllTheTime" then return hit_now.crits end
		if var == "BeenHitRecently" then
			hit_now.asked = true
			if hit_now.as ~= nil then return hit_now.as end
		end
		return get(self, var, ...)
	end
	for _, class in ipairs({ "ModStore", "ModList", "ModDB" }) do
		local c = common.classes[class]
		if c and c.GetCondition == get then c.GetCondition = asked end
	end
end
do   -- Queen of the Forest: other modifiers to movement speed don't apply
	local store = common.classes.ModStore
	local override = store.Override
	local function only(self, cfg, ...)
		if ... == "MovementSpeed" and self:Flag(cfg, "OnlyThisMovementSpeed") then return 1 + self:Sum("INC", cfg, "ThisMovementSpeed") / 100 end
		return override(self, cfg, ...)
	end
	for _, class in ipairs({ "ModStore", "ModList", "ModDB" }) do
		local c = common.classes[class]
		if c and c.Override == override then c.Override = only end
	end
end
do   -- "with spells that cost life": PoB asks for a flat cost of 1 or more, so a cost in percent of maximum life (Exsanguinate) never switched those lines on
	local store = common.classes.ModStore
	local stat = store.GetStat
	local function paid(self, name, cfg, ...)
		local x = stat(self, name, cfg, ...)
		if name == "LifePerSecondCost" and (x or 0) < 1 then return math.max(x or 0, stat(self, "LifePercentCost", cfg, ...) or 0) end
		return x
	end
	for _, class in ipairs({ "ModStore", "ModList", "ModDB" }) do
		local c = common.classes[class]
		if c and c.GetStat == stat then c.GetStat = paid end
	end
end
-- The way from every free passive to the tree and its drawing are for the mouse. They took a quarter of each file's load.
if common.classes.PassiveSpec then common.classes.PassiveSpec.BuildNodePathsToRootNodes = function() end end
local json = require("dkjson")

local calc, base

local function out(t) io.write("@@ ", json.encode(t), "\n") io.flush() end

-- NaN and infinity have no JSON form; a change that produces one is no use to a caller
local function num(x) return type(x) == "number" and x == x and math.abs(x) ~= math.huge and x or 0 end

-- Held skills whose cost a second rises with attack or cast speed (Cyclone, Flameblast): PoB reads that line and doesn't apply it.
-- The factor is what the speed modifiers come to now, moved along with the speed in the output being judged. The skill's own
-- modifiers (Cyclone: 230% more, 35% less with two weapons) are left out: with them all the cost would triple, and which of
-- them the game counts hasn't been measured. Leaving out the "less" makes the cost higher, never lower, than it may be.
local held_factor = setmetatable({}, { __mode = "k" })
local held_cost
-- Skills held down that pay once a use, where PoB charges every hit (Flame Breath): {id: seconds of a use}, from fight_rows.pays_once.
local pays_once = {}
for id, seconds in (os.getenv("POE2_POB_HELD") or ""):gmatch("([%w_]+)=([%d.]+)") do pays_once[id] = tonumber(seconds) end

-- Strikes in one use, for a skill whose speed in PoB counts each Strike (Eviscerate); it pays its cost once for all of them. With two weapons
-- PoB doubles the hits of a use, as both hit at every Strike.
local function strikes(o, ms)
	if not (ms and ms.skillData.flickersMoreSpeed and num(o.AverageBurstHits) > 1) then return 1 end
	local both = o.MainHand and next(o.MainHand) and o.OffHand and next(o.OffHand) and ms.skillData.doubleHitsWhenDualWielding
	return o.AverageBurstHits / (both and 2 or 1)
end

-- Life paid by one use and in a second. PoB keeps a cost in percent of maximum life (Exsanguinate: 5%) apart, as a percentage it never charges.
local function life_cost(o, held)
	local whole = num(o.LifePercentCostRaw or o.LifePercentCost)
	local uses = num(o.LifePercentCost) > 0 and num(o.LifePercentPerSecondCost) / o.LifePercentCost or 0
	local share = whole / 100 * num(o.Life)
	return num(o.LifeCost) + share, num(o.LifePerSecondCost) * held + share * uses
end

function held_cost(o, asked)
	local env, now = asked or build.calcsTab.mainEnv, asked and o or build.calcsTab.mainOutput
	local ms = env and env.player and env.player.mainSkill
	local effect = ms and ms.activeEffect
	local level = effect and effect.grantedEffectLevel
	-- Since 1.0 a crossbow pays with every shot, not with every reload as PoB has it (R-0005, the official notes)
	if o.EffectiveReloadTime and o.TotalFiringTime and num(o.Speed) > 0 then return o.Speed * (o.TotalFiringTime + o.EffectiveReloadTime) end
	if strikes(o, ms) > 1 then return 1 / strikes(o, ms) end
	local lasts = effect and pays_once[effect.grantedEffect.id]
	if lasts and num(o.Speed) > 0 then return math.min(1, 1 / (o.Speed * math.max(lasts, num(o.Cooldown)))) end
	if not (level and level.cost and level.cost.ManaPerMinute) or num(now.Speed) <= 0 or num(o.Speed) <= 0 then return 1 end
	local scales = false
	for _, set in ipairs(effect.grantedEffect.statSets or {}) do
		for _, stat in ipairs(set.stats or {}) do
			if stat == "attack_speed_modifiers_apply_to_over_time_cost" or stat == "cast_speed_modifiers_apply_to_over_time_cost" then scales = true end
		end
	end
	if not scales then return 1 end
	if not held_factor[ms] then
		local cfg = ms.weapon1Cfg or ms.skillCfg
		local factor = calcLib.mod(ms.skillModList, cfg, "Speed")
		for _, own in ipairs(ms.skillModList:Tabulate("MORE", cfg, "Speed")) do
			if own.mod.source == "Skill:" .. effect.grantedEffect.id then factor = factor / (1 + own.value / 100) end
		end
		held_factor[ms] = factor
	end
	return held_factor[ms] * o.Speed / now.Speed
end

local last_main = {}  -- the last answer's main skill, taken from its own pass: see once_only and watch
local watched = {}   -- names of skills whose own numbers come with every answer, for tools/fight_average.py

-- PoB's numbers for a skill as the one looked at. limit and areas are set for skills PoB caps by how many can lie on the ground at
-- once: more casts than keep those up add nothing.
-- When in its use a skill takes effect, which starts its cooldown: "end" for a spell you cast, "middle" for an attack or a skill that moves you.
local function lands_with(ms)
	local t = ms and ms.skillTypes or {}
	return t[SkillType.Spell] and not t[SkillType.Travel] and not t[SkillType.Attack] and "end" or "middle"
end

local function skill_row(o, ms)
	local limit, areas = 0, 1
	if ms and ms.skillData.curseZoneLimit then -- the same sum as frogRate in CalcTriggers.lua
		limit = ms.skillData.curseZoneLimit + ms.skillModList:Sum("BASE", ms.skillCfg, "SkillLimit")
		areas = (1 + 2 * (ms.skillData.spellCascadesPerSide or 0)) * (o.Repeats or 1)
	end
	local rate = num(o.CastRate or (o.MainHand or {}).CastRate) -- an attack keeps it with its weapon
	return { mana = num(o.ManaCost), speed = num(o.Speed), cooldown = num(o.Cooldown), stored = num(ms and ms.skillData.storedUses), use_time = num(o.Time) * strikes(o, ms), strikes = strikes(o, ms), duration = num(o.Duration), limit = num(limit), areas = num(areas),
		cast = rate > 0 and 1 / rate or 0, lands = lands_with(ms) } -- cast: seconds for one use, whatever the cooldown
end

-- The skills of a socket group, in the order PoB picks from. It leaves the list empty for the weapon set that isn't in use: its gems then.
local function skills_of(group)
	local names = {}
	for i, skill in ipairs(group.displaySkillList or {}) do names[i] = skill.activeEffect.grantedEffect.name end
	if not names[1] then
		for _, gem in ipairs(group.gemList) do
			local effect = gem.gemData and gem.gemData.grantedEffect or gem.grantedEffect
			if effect and not effect.support then names[#names + 1] = effect.name end
		end
	end
	return names
end

-- One application of a damaging ailment: damage a second on this enemy after a plain hit and after a critical one of average roll, how far
-- a roll goes (lo and hi, 1 is the average), the chance per hit, seconds, and how many count at once (most; 0: no limit). PoB itself
-- only shows what it expects of all of them together. doubled: this Bleeding already counts as Aggravated or on a moving enemy. cloud: a gas cloud's Poison, one for as long as the target stands in it.
local function ailment_part(o, kind, doubled)
	local seconds, lost = num(o[kind .. "Duration"]), num(o[kind .. "UnmitigatedDamage"])
	if seconds <= 0 or lost <= 0 then return nil end
	local lo, hi, crit, on_hit, on_crit, hands = 0, 0, 0, 0, 0, 0
	for _, hand in ipairs({ o.MainHand or {}, o.OffHand or {}, o }) do
		if num(hand[kind .. "ChanceOnHit"]) + num(hand[kind .. "ChanceOnCrit"]) > 0 and (hand ~= o or hands == 0) then
			hands, on_hit, on_crit = hands + 1, on_hit + num(hand[kind .. "ChanceOnHit"]), on_crit + num(hand[kind .. "ChanceOnCrit"])
			for _, d in ipairs({ "Physical", "Lightning", "Cold", "Fire", "Chaos" }) do
				local most, stored = num(hand[kind .. d .. "Max"]), num(hand[d .. "StoredHitMax"])
				lo, hi = lo + num(hand[kind .. d .. "Min"]), hi + most
				if stored > 0 then crit = crit + (num(hand[d .. "StoredCritMin"]) + num(hand[d .. "StoredCritMax"])) / 2 * most / stored end
			end
		end
	end
	local plain, c = (lo + hi) / 2, num(o.CritChance) / 100
	if hands == 0 or plain <= 0 then return nil end
	on_hit, on_crit = math.min(100, on_hit / hands), math.min(100, on_crit / hands)
	if crit <= 0 then crit = plain end
	local h, k = on_hit * (1 - c), on_crit * c
	if h + k <= 0 then return nil end
	local each = lost / seconds * num(o[kind .. "EffMult"] or 1) / ((plain * h + crit * k) / (h + k))
	local most = o[kind .. "StacksMax"] or 1
	return { plain = plain * each, crit = crit * each, lo = lo / plain, hi = hi / plain, on_hit = on_hit, on_crit = on_crit, seconds = seconds,
		most = most == math.huge and 0 or num(most), cloud = kind == "Poison" and o.GasCloudPoison or nil,
		doubled = kind == "Bleed" and doubled or nil }
end

-- What a gem says of itself: the sum of a constant stat (its value, or 1 for a stat without one) over a skill and its supports.
local function own_stat(ms, name, more)
	local total = more and 1 or 0
	for _, e in ipairs(ms.effectList or {}) do
		for _, set in ipairs(e.grantedEffect.support and e.grantedEffect.statSets or e.statSet and e.statSet.statSet and { e.statSet.statSet } or {}) do
			for _, list in ipairs({ set.stats or {}, set.constantStats or {} }) do
				for _, stat in ipairs(list) do
					if (type(stat) == "table" and stat[1] or stat) == name then
						local value = type(stat) == "table" and stat[2] or 1
						total = more and total * (1 + value / 100) or total + value
					end
				end
			end
		end
	end
	return total
end

-- A stat of a skill that grows with its level, 0 when it has none. PoB gives a minion's skill the minion's own level; the game's gem page gives the gem's.
local function level_stat(effect, name, level)
	for _, set in ipairs(effect and effect.statSets or {}) do
		for i, stat in ipairs(set.stats or {}) do
			if stat == name then return num((set.levels[level] or set.levels[#set.levels] or {})[i]) end
		end
	end
	return 0
end

-- Impales, which PoB doesn't count: how many a hit leaves and their Magnitude, how many it can take out, the Physical share of its damage, and Armour Break.
local function impale_part(row, o, by, hand, mean, ms, env)
	local own, foe = ms.minion and ms.minion.mainSkill or ms, env and env.enemyDB
	local types = own and own.skillTypes or ms.skillTypes
	row.phys = mean > 0 and num(hand.PhysicalHitAverage) / mean or 0
	row.impales = row.phys > 0 and not ms.minion and own_stat(ms, "inflict_impale_X_times_on_hit") or 0
	if row.impales > 0 then
		row.impale_magnitude = (1 + (ms.skillModList:Sum("INC", ms.skillCfg, "ImpaleEffect") + own_stat(ms, "impale_magnitude_+%")) / 100) * own_stat(ms, "active_skill_impale_magnitude_+%_final", true)
	end
	if types[SkillType.Attack] and row.impales == 0 and own_stat(ms, "cannot_extract_impale") == 0 then row.extracts = 1 + own_stat(ms, "extract_up_to_X_additional_impale_stacks_on_hit") end
	local level = num(ms.activeEffect.level)
	row.bodies = ms.minion and math.max(1, num(o.ActiveMinionLimit), level_stat(ms.activeEffect.grantedEffect, "ravenous_swarm_maximum_swarm_count", level)) or 1
	row.breaks = ms.minion and own and level_stat(own.activeEffect.grantedEffect, "apply_X_armour_break_on_hit", level) or num(ms.skillModList:Sum("BASE", ms.skillCfg, "ArmourBreakPerHit"))
	if foe then
		row.foe_life = num(data.monsterLifeTable[env.enemyLevel] or 0)     -- what an explosion of a part of its Life starts from
		row.foe_armour, row.foe_broken = num(calcLib.val(foe, "Armour")), foe:Flag(nil, "Condition:ArmourFullyBroken") and true or false
		row.foe_takes = 1 + num(foe:Sum("INC", ms.skillCfg, "DamageTaken", "PhysicalDamageTaken")) / 100
	end
end

-- How many Grenades one use throws, and how much longer it takes. A Crossbow skill fires additional Projectiles one after another, each can hit
-- the same target, each after the first takes a share of the attack time the gem names, and each spends a Cooldown use; the use is paid once
-- (keyword/crossbows, the gem's own stats). PoB shows the count of them and leaves damage and time as they are for Grenades.
local thrown = setmetatable({}, { __mode = "k" })
local function throw_in_turn(skill)
	local effect, mods, cfg = skill.activeEffect and skill.activeEffect.grantedEffect, skill.skillModList, skill.skillCfg
	if not (effect and mods and skill.skillTypes and skill.skillTypes[SkillType.Grenade]) then return end
	local share, in_turn = 0, false
	local first = effect.statSets and effect.statSets[1] or {}
	for _, stat in ipairs(first.stats or {}) do in_turn = in_turn or stat == "projectiles_crossbow_barrage" end
	for _, stat in ipairs(first.constantStats or {}) do if stat[1] == "crossbow_barrage_attack_time_ratio_%" then share = stat[2] end end
	if not in_turn then return end
	local own = 0   -- what this part of the skill throws by itself: the small Grenades of a Cluster Grenade
	local set = skill.activeEffect.statSet and skill.activeEffect.statSet.statSet or {}
	for _, stat in ipairs(set.constantStats or {}) do if stat[1] == "base_number_of_projectiles" then own = stat[2] - 1 end end
	local n = (mods:Sum("BASE", cfg, "ProjectileCount") - own + 2 * mods:Sum("BASE", cfg, "TwoAdditionalProjectilesChance") / 100 + mods:Sum("BASE", cfg, "SurpassingProjectileChance") / 100)
		* mods:More(cfg, "ProjectileCount")
	if n <= 1 or mods:Flag(cfg, "NoAdditionalProjectiles") and not (skill.skillData and skill.skillData.fixedProjectileCount) then n = 1 end
	thrown[skill] = n
	if n == 1 then return end
	mods:ReplaceMod("DPS", "MORE", (n - 1) * 100, "Grenades thrown in turn")
	mods:ReplaceMod("SkillAttackTime", "MORE", (n - 1) * share, "Grenades thrown in turn")
	mods:ReplaceMod("CooldownRecovery", "MORE", (1 / n - 1) * 100, "Grenades thrown in turn")
end

-- A skill taken apart for tools/fights.py: what one plain and one critical hit deal on this enemy, how often, and what each leaves behind.
-- PoB's own hit DPS is always plain and critical hit by crit chance, times hits_ps.
local function fight_part(o, ms, env)
	local by = ms.minion and ms.minion.output or o
	local set, effect = ms.activeEffect.statSet, ms.activeEffect.grantedEffect
	local hand = by.MainHand and next(by.MainHand) and by.MainHand or by
	local c, multi, average = num(by.CritChance or hand.CritChance) / 100, num(by.CritMultiplier or hand.CritMultiplier or 1), num(by.AverageDamage)
	if multi <= 0 then multi = 1 end
	local lo, hi, mean, shotgun = 0, 0, 0, false
	for _, d in ipairs({ "Physical", "Lightning", "Cold", "Fire", "Chaos" }) do
		lo, hi, mean = lo + num(hand[d .. "Min"]), hi + num(hand[d .. "Max"]), mean + num(hand[d .. "HitAverage"])
	end
	for _, list in ipairs(set.statSet and { set.statSet.stats or {}, set.statSet.constantStats or {} } or {}) do
		for _, stat in ipairs(list) do if (type(stat) == "table" and stat[1] or stat) == "projectiles_can_shotgun" then shotgun = true end end
	end
	-- arrows that wait as Seals (Freezing Salvo): one use fires those gained since the last, beside its own
	local seals = 0
	for i, stat in ipairs(set.statSet and set.statSet.stats or {}) do
		if stat == "base_skill_seal_gain_interval_ms" and num(by.Speed) > 0 then
			local level = set.statSet.levels[effect.levels and ms.activeEffect.grantedEffectLevel and ms.activeEffect.level or 20] or set.statSet.levels[20] or {}
			local often = 1 + ms.skillModList:Sum("INC", ms.skillCfg, "SealGainFrequency") / 100
			seals = math.min(math.max(1, ms.skillModList:Sum("BASE", ms.skillCfg, "SealCount")), 1000 * often / num(level[i] or 750) / num(by.Speed))
		end
	end
	local plain = average / (1 + c * (multi - 1))
	local row = { name = effect.name:gsub(" %(<<.*>>%)", ""), id = effect.id, set = set.index or 1, part = set.statSet and set.statSet.label or "", skill_part = ms.skillPartName, plain = plain, crit_hit = plain * multi, crit = c * 100,
		lo = mean > 0 and lo / mean or 1, hi = mean > 0 and hi / mean or 1, speed = num(by.Speed), hits_ps = num(by.HitSpeed or by.Speed) * num(by.DpsMultiplier or 1),
		dot_dps = math.max(0, num(by.TotalDotDPS) - num(by.BleedDPS) - num(by.PoisonDPS) - num(by.IgniteDPS)), cooldown = num(by.Cooldown), stored = num(ms.skillData.storedUses), duration = num(by.Duration), chains = num(by.ChainMax), pierces = num(by.PierceCount), projectiles = num(by.ProjectileCount) + seals, in_turn = thrown[ms] or 1, shotgun = shotgun,
		triggered = (ms.skillTypes[SkillType.Triggered] or ms.triggeredBy ~= nil) and true or false, triggers_ps = num(by.SkillTriggerRate), minion = ms.minion and true or false,
		held = ms.skillTypes[SkillType.Channel] and true or false, ailments = {},
		mult = num(by.DpsMultiplier or 1), detonation = num(o.DetonationTime), limit = num(o.ActiveEarthquakeLimit) }
	local foe = env and env.enemyDB
	local doubled = (ms.skillData.aggravateBleedingOnHitChance or 0) >= 100 or foe and (foe:Flag(nil, "Condition:BleedAggravated") or foe:Flag(nil, "Condition:Moving")) or false
	for _, kind in ipairs({ "Bleed", "Poison", "Ignite" }) do row.ailments[kind:lower()] = ailment_part(by, kind, doubled) end
	if not next(row.ailments) then row.ailments = nil end
	impale_part(row, o, by, hand, mean, ms, env)
	local held = held_cost(o, env)
	row.mana, row.mana_ps = num(o.ManaCost), num(o.ManaPerSecondCost) * held
	row.life, row.life_ps = life_cost(o, held)
	row.strikes = strikes(o, ms)
	local cast = num(o.CastRate or (o.MainHand or {}).CastRate)
	row.cast = cast > 0 and 1 / cast or 0
	if o.RainTime and row.cast > 0 and o.RainTime > row.cast and row.name == "Rain of Arrows" then   -- the next one starts when this one ends
		row.cast, row.speed = o.RainTime, 1 / o.RainTime
	end
	if ms.skillData.shardLives and row.hits_ps > 0 then   -- bolts as fast as the shards allow, each shard going off when it has lived
		row.speed = row.hits_ps / math.max(1, row.projectiles)
		row.burst, row.burst_uses = row.cast, math.floor(ms.skillData.shardMost / math.max(1, row.projectiles))
		row.cast, row.detonation, row.held_cast = 1 / row.speed, ms.skillData.shardLives, ms.skillData.shardHeld   -- held_cast: seconds a bolt with the button held, reload in it
	end
	row.lands = lands_with(ms)
	row.crossbow, row.strike, row.sustained, row.supports = ms.skillTypes[SkillType.CrossbowSkill] and true or false, ms.skillTypes[SkillType.Strike] and true or false, ms.skillTypes[SkillType.Sustained] and true or false, {}
	for _, linked in ipairs(ms.effectList or {}) do
		if linked.grantedEffect.support then row.supports[#row.supports + 1] = linked.grantedEffect.id end
	end
	return row
end

local fighters = {}   -- {group, number in it, name} of the skills whose fight_part comes with every answer, for tools/fights.py
-- A swapped item that grants a skill puts its group at the end of the list, and every group after it moves up: so the skill is found by its name.
local function now_at(f)
	local groups = build.skillsTab.socketGroupList
	local function is(i, n)
		local name = groups[i] and groups[i].enabled and skills_of(groups[i])[n]
		return name and name:gsub(" %(<<.*>>%)", "") == f[3]
	end
	if not f[3] or is(f[1], f[2]) then return f end
	for i, group in ipairs(groups) do
		for n in ipairs(group.enabled and skills_of(group) or {}) do
			if is(i, n) then return { i, n } end
		end
	end
	return { 0, 0 }   -- gone: the item that granted it was taken off
end

-- PoB's pass for the skill that is the main one now.
local function passed(override)
	local calcs = build.calcsTab.calcs
	local env = calcs.initEnv(build, "CALCULATOR", override or {})
	env.triggerSourceCache = {}
	calcs.perform(env, true)
	return env
end

-- What `take` reads from the pass of group i's n-th skill. Where that is the main skill, once_only has kept it already.
local function row_of(override, i, n, kind, take)
	local kept = override and last_main.override == override and last_main.group == i and last_main.nth == n and last_main[kind]
	return kept or take(passed(override))
end

local function fight_row(env) return fight_part(env.player.output, env.player.mainSkill, env) end

local function watch_row(env)
	local ms, o = env.player.mainSkill, env.player.output
	local hand = o.MainHand and next(o.MainHand) and o.MainHand or o
	local row = skill_row(o, ms)
	row.hit, row.crit, row.hit_dps, row.dot_dps = num(hand.AverageHit), num(hand.CritChance), num(o.TotalDPS), num(o.TotalDotDPS)
	row.ignite_dps, row.ignite_s, row.radius = num(o.IgniteDPS), num(o.GlobalIgniteDuration or o.IgniteDuration), num(o.AreaOfEffectRadiusMetres)
	return { name = ms.activeEffect.grantedEffect.name, row = row }
end

-- Keeps what the watched skills need from the main skill's pass, before PoB goes on with the others in the same place.
local function keep_main(env, override)
	local group = build.skillsTab.socketGroupList[build.mainSocketGroup]
	last_main = { override = override, group = build.mainSocketGroup, nth = group and group.mainActiveSkill }
	for kind, take in pairs({ watch = next(watched) and watch_row or nil, fight = fighters[1] and fight_row or nil }) do
		local ok, got = pcall(take, env)
		last_main[kind] = ok and got or nil
	end
end

-- How often PoB counts a skill in Full DPS: the Count of its group, or the one on the gem itself.
local function times_counted(group, ms)
	local n = ms and build.calcsTab.calcs.getActiveSkillCount and build.calcsTab.calcs.getActiveSkillCount(ms)
	return math.max(num(group.groupCount or 1), num(n or 1))
end

local function watch_fight(override)
	local rows, main = {}, build.mainSocketGroup
	for _, was_at in ipairs(fighters) do
		local f = now_at(was_at)
		local group = build.skillsTab.socketGroupList[f[1]]
		if group and group.enabled then
			local was = group.mainActiveSkill
			build.mainSocketGroup, group.mainActiveSkill = f[1], f[2]
			pcall(function()
				local row = row_of(override, f[1], f[2], "fight", fight_row)
				row.group, row.nth, row.picked = f[1], f[2], true
				row.counted, row.count, row.main = group.includeInFullDPS and true or false, times_counted(group, (group.displaySkillList or {})[f[2]]), f[1] == main and f[2] == was
				rows[#rows + 1] = row
			end)
			build.mainSocketGroup, group.mainActiveSkill = main, was
		end
	end
	return rows
end

local function watch(override)
	local rows, main = {}, build.mainSocketGroup
	for i, group in ipairs(build.skillsTab.socketGroupList) do
		for n, name in ipairs(group.enabled and skills_of(group) or {}) do
			-- PoB lists some skills twice, such as Blink: the row that only reserves Spirit has no cooldown, so a later row with one wins.
			if watched[name] and (not rows[name] or num(rows[name].cooldown) == 0) then
				local was = group.mainActiveSkill
				build.mainSocketGroup, group.mainActiveSkill = i, n
				pcall(function()
					local got = row_of(override, i, n, "watch", watch_row)
					if got.name == name and (not rows[name] or num(got.row.cooldown) > 0) then rows[name] = got.row end
				end)
				build.mainSocketGroup, group.mainActiveSkill = main, was
			end
		end
	end
	return rows
end

-- PoB gives a skill it shows as an average hit, such as a slam, no gain a second, only the leech rate and the gain on hit it is made of.
local function gain_rate(o, res)
	return num(o[res .. "LeechGainRate"] or num(o[res .. "LeechRateTotal"]) + num(o[res .. "OnHitRate"]))
end

-- How much faster than normal the main skill's Poisons deal their damage. PoB keeps it to itself, and a Poison that comes back with
-- a fixed duration (Lethal Venom) may not have it.
-- And item rarity again: PoB adds it up before Mageblood's Legacies, so its own number leaves out Legacy of Gold.
-- Older builds typed that rarity in by hand; those keep PoB's sum, or it would count twice.
local function keep_hidden_numbers()
	local calcs = build.calcsTab.calcs
	if calcs.keeps_hidden_numbers then return false end
	local offence = calcs.offence
	calcs.keeps_hidden_numbers = true
	calcs.offence = function(env, actor, skill)
		throw_in_turn(skill)
		local r = offence(env, actor, skill)
		local mods, cfg = skill.skillModList, skill.skillCfg
		if actor.output and mods then
			actor.output.PoisonRate = calcLib.mod(mods, cfg, "PoisonFaster") / calcLib.mod(mods, cfg, "PoisonSlower")
		end
		if actor == env.player and actor.output then   -- increased recovery from flasks, for flasks that run by themselves: PoB leaves those out
			for _, res in ipairs({ "Mana", "Life" }) do actor.output[res .. "FlaskMod"] = calcLib.mod(actor.modDB, nil, "Flask" .. res .. "Recovery") end
			for _, node in pairs(env.allocNodes or {}) do   -- Celestial Concoction: increased Mana Regeneration Rate counts for mana flasks too; PoB doesn't read it
				if node.sd and table.concat(node.sd, " "):find("Mana Regeneration Rate also%s+apply to amount of Mana Recovered by Flasks") then
					actor.output.ManaFlaskMod = actor.output.ManaFlaskMod + actor.modDB:Sum("INC", nil, "ManaRegen") / 100
					break
				end
			end
		end
		local typed = actor.modDB:Sum("INC", { source = "Custom" }, "LootRarity")
		if actor == env.player and actor.output and typed == 0 then
			actor.output.EffectiveLootRarityMod = calcLib.mod(actor.modDB, nil, "LootRarity")
		end
		return r
	end
	return true
end

-- What the main skill's minions or beasts have of their own, and the part of Full DPS that is Culling Strike. PoB gives the best culling of
-- any counted skill to all of them, so the character's own culling also raises what only minions deal: a minion build's dps leaves it out,
-- and cull_dps says how much that was.
local function minion_numbers(m, o)
	local by = o.Minion
	m.area = num(by and by.AreaOfEffectMod or o.AreaOfEffectMod)
	if m.area <= 0 then m.area = 1 end   -- no area of its own: 1, as 0 would make every goal that weighs area nothing
	m.presence, m.cull_dps = num(o.PresenceRadiusMetres), 0
	for _, row in ipairs(type(o.SkillDPS) == "table" and o.SkillDPS or {}) do
		if row.name == "Full Culling DPS" then m.cull_dps = num(row.dps) end
	end
	local own = by or {}   -- all 0 without a minion, so that every build has the same numbers
	m.minion_life, m.minion_ehp, m.minion_cull = num(own.Life), num(own.TotalEHP), num(own.CullPercent)
	for _, kind in ipairs({ "Fire", "Cold", "Lightning", "Chaos" }) do m["minion_" .. kind:lower() .. "_res"] = num(own[kind .. "Resist"]) end
	if by then
		if m.minion_cull > 0 then m.cull_dps = 0 end
		m.dps = m.dps - m.cull_dps   -- left out here, so that no search buys the character's culling for its minions
	end
	return m
end

-- Effective life before the first hit and after it. The same number twice when nothing worn or taken asks whether you were hit.
local lives = setmetatable({}, { __mode = "k" })
local function both_lives(o, override)
	if lives[o] then return unpack(lives[o]) end
	if not hit_now.asked then return num(o.TotalEHP), num(o.TotalEHP) end
	local calcs, got = build.calcsTab.calcs, {}
	for i, as in ipairs({ false, true }) do
		hit_now.as = as
		local ok, x = pcall(function()
			local env = calcs.initEnv(build, "CALCULATOR", override or {})
			calcs.perform(env)
			return num(env.player.output.TotalEHP)
		end)
		hit_now.as = nil
		if not ok then error(x, 0) end
		got[i] = x
	end
	hit_now.asked, lives[o] = false, got
	return got[1], got[2]
end

-- What the weapons of the set not in hand need: both sets are worn, and PoB asks only for those the main skill is used with.
local function other_set_needs(o, override)
	local env, most = build.calcsTab.mainEnv, { Str = 0, Dex = 0, Int = 0 }
	if not env or env.modDB:Flag(nil, "IgnoreAttributeRequirements") then return most end
	local mult = o.GlobalWeaponAttributeRequirements or 1
	for _, name in ipairs({ "Weapon 1", "Weapon 2", "Weapon 1 Swap", "Weapon 2 Swap" }) do
		local slot = build.itemsTab.slots[name]
		local item = slot and build.itemsTab.items[slot.selItemId]
		local in_hand = ((override and override.weaponSet or env.weaponSet) == 2) == (name:match("Swap$") ~= nil)
		if item and item.base and item.base.weapon and item.requirements and not in_hand then
			for attr, field in pairs({ Str = "strMod", Dex = "dexMod", Int = "intMod" }) do
				if not (attr == "Str" and name:match("^Weapon 1") and env.modDB:Flag(nil, "IgnoreMainHandStrRequirement")) then
					most[attr] = math.max(most[attr], math.floor((item.requirements[field] or 0) * mult))
				end
			end
		end
	end
	return most
end

local function metrics(o, override)
	local held, other = held_cost(o), other_set_needs(o, override)
	local unhit, hit = both_lives(o, override)
	local dps = num(o.FullDPS)
	if dps <= 0 then dps = num(o.CombinedDPS) end
	return minion_numbers({
		dps = dps, hit_dps = num(o.TotalDPS), dot_dps = num(o.TotalDotDPS),
		ehp = math.min(unhit, hit), ehp_unhit = unhit, ehp_hit = hit, charm_slots = num(o.CharmLimit), third_ring = build.calcsTab.mainEnv and build.calcsTab.mainEnv.modDB:Flag(nil, "AdditionalRingSlot") and 1 or 0, life = num(o.Life), es = num(o.EnergyShield),
		phys_max_hit = num(o.PhysicalMaximumHitTaken), fire_max_hit = num(o.FireMaximumHitTaken),
		cold_max_hit = num(o.ColdMaximumHitTaken), lightning_max_hit = num(o.LightningMaximumHitTaken), chaos_max_hit = num(o.ChaosMaximumHitTaken),
		armour = num(o.Armour), evasion = num(o.Evasion), deflect_chance = num(o.DeflectChance), ward = num(o.Ward), ward_regen = num(o.WardRegenRecovery),
		mana = num(o.Mana), spirit = num(o.Spirit),
		fire_res = num(o.FireResist), cold_res = num(o.ColdResist),
		lightning_res = num(o.LightningResist), chaos_res = num(o.ChaosResist),
		-- before the cap: what gear choices have to add up to
		fire_res_total = num(o.FireResistTotal), cold_res_total = num(o.ColdResistTotal),
		lightning_res_total = num(o.LightningResistTotal),
		stun_threshold = num(o.StunThreshold), ailment_threshold = num(o.AilmentThreshold),
		move = num(o.EffectiveMovementSpeedMod), speed = num(o.Speed), move_using = num(o.MovementSpeedWhileUsingSkillPercent) / 100, roll = num(o.RollPace) * (num(o.EffectiveMovementSpeedMod) or 0),
		crit = num(o.CritChance), crit_multi = num(o.CritMultiplier), hit = num(o.AccuracyHitChance),
		accuracy = num(o.Accuracy or o.MainHand and o.MainHand.Accuracy), ignite_s = num(o.GlobalIgniteDuration or o.IgniteDuration),
		-- one Poison of average roll, for skills whose Poisons PoB can't stack the way the game does: its damage a second on this
		-- enemy, and how long it lasts
		poison_one = (num(o.PoisonDuration) or 0) > 0 and (num(o.PoisonUnmitigatedDamage) or 0) / o.PoisonDuration * (num(o.PoisonEffMult) or 1) or 0,
		poison_s = num(o.PoisonDuration), poison_rate = num(o.PoisonRate),
		poison_chance = num(o.PoisonChancePerHit),
		ignite_dps = num(o.IgniteDPS),   -- before PoB's cap on all damage over time together
		mana_cost_ps = num(o.ManaPerSecondCost) * held, mana_cost = num(o.ManaCost), duration = num(o.Duration), mana_regen = num(o.ManaRegenRecovery),
		mana_leech = gain_rate(o, "Mana"), mana_flask = num(o.ManaFlaskMod or 1), life_flask = num(o.LifeFlaskMod or 1), mana_on_hit = num(o.ManaOnHitRate), mana_unreserved = num(o.ManaUnreserved),
		life_cost_ps = select(2, life_cost(o, held)), life_regen = num(o.LifeRegenRecovery),
		life_leech = gain_rate(o, "Life"), life_on_hit = num(o.LifeOnHitRate), spirit_unreserved = num(o.SpiritUnreserved),
		str = num(o.Str), dex = num(o.Dex), int = num(o.Int),
		req_str = math.max(num(o.ReqStr), other.Str), req_dex = math.max(num(o.ReqDex), other.Dex), req_int = math.max(num(o.ReqInt), other.Int),
		rarity = (num(o.EffectiveLootRarityMod) - 1) * 100,
		skills = next(watched) and watch(override) or nil,
		parts = fighters[1] and watch_fight(override) or nil,
	}, o)
end

-- How much of each damage type the skill in this output hits for.
local function hit_types(o)
	local dmg = {}
	local src = (o.MainHand and next(o.MainHand)) and o.MainHand or o
	for _, d in ipairs({ "Physical", "Lightning", "Cold", "Fire", "Chaos" }) do
		dmg[d:lower()] = num(src[d .. "HitAverage"]) + num(src[d .. "Max"])
	end
	return dmg
end

local function context()
	local o = build.calcsTab.mainOutput
	local env = build.calcsTab.mainEnv
	local ms = env and env.player and env.player.mainSkill
	local names = {}
	for k, v in pairs(SkillType) do names[v] = k end
	local types = {}
	if ms then for t in pairs(ms.skillTypes or {}) do types[#types + 1] = names[t] end end
	table.sort(types)
	local dmg = hit_types(o)
	return {
		main_skill = ms and ms.activeEffect and ms.activeEffect.grantedEffect.name or "",
		skill_types = types,
		class = build.spec.curClassName or "",
		ascendancy = build.spec.curAscendClassName or "",
		level = build.characterLevel,
		damage = dmg,
		ailment_dps = { poison = num(o.PoisonDPS), bleed = num(o.BleedDPS), ignite = num(o.IgniteDPS) },
		crit = num(o.CritChance),
		minion = (ms and ms.minion) and true or false,
	}
end

local function nodeset(ids)
	local s = {}
	for _, id in ipairs(ids or {}) do
		s[build.spec.nodes[id] or error("no passive with id " .. tostring(id) .. " in tree " .. build.spec.treeVersion, 0)] = true
	end
	return next(s) and s or nil
end

-- Attribute passives the build doesn't have yet, with the attribute picked for each; the passive in the spec stays as it is.
local picked, picked_for = {}, nil
local function with_picks(set, picks)
	local spec = build.spec
	if picked_for ~= spec then picked, picked_for = {}, spec end
	for _, a in ipairs(picks or {}) do
		local key = a.id .. a.to
		if not picked[key] then
			local index = spec:GetAttributeIndexForNodeId(a.id, a.to)
			assert(index > 0, "no attribute is called " .. tostring(a.to))
			local node = copyTableSafe(spec.tree.nodes[a.id], true, true)
			spec:ReplaceNode(node, node.options[index])
			spec.tree:ProcessStats(node)
			picked[key] = node
		end
		set = set or {}
		set[picked[key]] = true
	end
	return set
end

-- PoB's calculator works the main skill out twice: once for its own page and once more as the first skill of Full DPS, from the same
-- passives and gear. This one hands the first pass on to Full DPS, which halves the time for a build with one skill in it. It gives
-- the same numbers (tools/tests/test_pob.py compares them); where the main skill doesn't come first, it is PoB's own.
local function may_hurt(skill)
	local types = skill.skillTypes or {}
	return types[SkillType.Damage] or types[SkillType.DamageOverTime] or types[SkillType.Attack] or skill.minion or not types[SkillType.AppliesCurse]
end

local function once_only(plain)
	local calcs = build.calcsTab.calcs
	return function(override, full, ...)
		if full ~= nil or select("#", ...) > 0 then return plain(override, full, ...) end
		local env, player_db, enemy_db, minion_db = calcs.initEnv(build, "CALCULATOR", override)
		local main, list = env.player.mainSkill, env.player.activeSkillList
		if not (main and main.socketGroup and main.socketGroup.includeInFullDPS and main.socketGroup.usingSkillSet == env.weaponSet) then return plain(override) end
		-- The main skill first, so that its pass can be used, and then the others that can deal damage: a curse adds nothing.
		local counted = { main }
		for _, skill in ipairs(list) do
			if skill ~= main and skill.socketGroup and skill.socketGroup.includeInFullDPS and may_hurt(skill) then counted[#counted + 1] = skill end
		end
		env.triggerSourceCache = {}
		calcs.perform(env)
		local out = env.player.output
		keep_main(env, override)
		local init, perform, given, used = calcs.initEnv, calcs.perform, false, false
		calcs.initEnv = function(...)
			if given then return init(...) end
			given, env.player.activeSkillList = true, counted
			return env, player_db, enemy_db, minion_db
		end
		calcs.perform = function(e, ...)
			if not used and e == env and e.player.mainSkill == main then
				used, env.player.activeSkillList = true, list
				return
			end
			return perform(e, ...)
		end
		local ok, all = pcall(calcs.calcFullDPS, build, "CALCULATOR", override, { triggerSourceCache = env.triggerSourceCache })
		calcs.initEnv, calcs.perform, env.player.activeSkillList = init, perform, list
		if not ok then error(all, 0) end
		out.SkillDPS, out.FullDPS, out.FullDotDPS = all.skills, all.combinedDPS, all.TotalDotDPS
		return out
	end
end

-- The quick way for as long as it gives PoB's own numbers. In 4 of 56 saved builds, with Poison or merged Bleeding, PoB's second pass
-- differs from its first by up to 0.5%: those keep the slow way. Asked only when the first number is wanted, as most loads want none.
local function proved(plain, quick)
	local use
	return function(override, ...)
		if not use then
			local a = plain({}).FullDPS
			local ok, b = pcall(quick, {})
			use = ok and math.abs(num(a) - num(b.FullDPS)) <= 1e-9 * math.abs(num(a)) and quick or plain
		end
		return use(override, ...)
	end
end

local function rebase()
	calc = build.calcsTab:GetMiscCalculator()
	if os.getenv("POE2_POB_PLAIN") ~= "1" then calc = proved(calc, once_only(calc)) end
	base = metrics(build.calcsTab.mainOutput)
	local crits = 1 - (1 - math.min(1, base.crit / 100)) ^ (base.speed * 4) > 0.9
	if crits ~= hit_now.crits then
		hit_now.crits = crits
		build.calcsTab:BuildOutput()
		calc = build.calcsTab:GetMiscCalculator()
		if os.getenv("POE2_POB_PLAIN") ~= "1" then calc = proved(calc, once_only(calc)) end
		base = metrics(build.calcsTab.mainOutput)
	end
	return base
end

-- The <Build> attributes of a PoE2 build file. PoB itself answers a bad file with its default level 1 Ranger.
local function build_attributes(text)
	if not text:find("%S") then error("the file is empty", 0) end
	local ok, xml, err = pcall(common.xml.ParseXML, text)
	if not ok or err or type(xml) ~= "table" then
		error("not a readable build file, it may be cut off (" .. tostring(ok and err or xml) .. ")", 0)
	end
	local root = xml[1]
	if type(root) ~= "table" or not root.elem then error("not a Path of Building file", 0) end
	if root.elem == "PathOfBuilding" then error("this is a Path of Exile 1 build, not a PoE2 one", 0) end
	if root.elem ~= "PathOfBuilding2" then error("not a PoE2 Path of Building file (its root is <" .. root.elem .. ">)", 0) end
	for _, node in ipairs(root) do
		if type(node) == "table" and node.elem == "Build" then
			if not node.attrib.className or not tonumber(node.attrib.level) then error("its <Build> has no class or no level", 0) end
			return node.attrib
		end
	end
	error("it has no <Build> section", 0)
end

local function load_file(text, name)
	calc = nil -- a refused file must not leave the last build answering
	local want = build_attributes(text)
	__mainObject__.promptMsg = nil
	loadBuildFromXML(text, name)
	if __mainObject__.promptMsg then error("PoB could not load it: " .. tostring(__mainObject__.promptMsg):gsub("%^%d", ""):gsub("%s+", " "), 0) end
	local class, level = build.spec.curClassName, build.characterLevel
	-- with automatic levels PoB works the level out from the passives
	if class ~= want.className or (level ~= tonumber(want.level) and want.characterLevelAutoMode ~= "true") then
		error(("PoB read it as a level %s %s, but the file says level %s %s"):format(level, class, want.level, want.className), 0)
	end
	if keep_hidden_numbers() then build.calcsTab:BuildOutput() end
end

-- Switch to a loadout. PoB fills the off-hand by the passives of the loadout it is leaving, so a second two-handed
-- weapon (Giant's Blood) or a staff's focus fell out for good when the last tree lacked the passive. Without mainEnv
-- PoB allows them, as it does on opening a file; with every flag on in the last state, the build pass that follows
-- drops what the new tree really can't hold.
local function activate(loadout)
	local env = build.calcsTab.mainEnv
	build.calcsTab.mainEnv = nil
	local ok, err = pcall(build.SetActiveLoadout, build, loadout)
	build.calcsTab.mainEnv = build.calcsTab.mainEnv or env
	if not ok then error(err, 0) end
	build.itemsTab.lastWeaponFlagState = { giantsBlood = true, instrumentsOfPower = true, lordOfTheWilds = true, arcaneArchery = true }
end

-- The numbers and settings PoB would write for the loadout it is on, under the names its files use.
local function saved_form()
	local xml, stats, inputs = {}, {}, {}
	build:Save(xml)
	for _, node in ipairs(xml) do
		if node.elem == "PlayerStat" then stats[node.attrib.stat] = tonumber(node.attrib.value) end
	end
	for k, v in pairs(build.configTab.configSets[build.configTab.activeConfigSetId].input) do inputs[k] = tostring(v) end
	return { ok = true, stats = stats, inputs = inputs }
end

-- Building an Item parses its text; candidates repeat across a run, so keep them.
local itemCache = {}
local function parse_item(raw)
	local item = itemCache[raw]
	if not item then
		item = new("Item"):Item(raw)
		if not item.base then error("item text not understood: " .. raw:sub(1, 80)) end
		item:BuildModList()
		itemCache[raw] = item
	end
	return item
end

local function grants_skills(item)
	return item and item.grantedSkills and #item.grantedSkills > 0 or false
end

local NEW_GEM = { level = 1, quality = 0, enabled = true, enableGlobal1 = true, enableGlobal2 = true, count = 1, corrupted = false, corruptLevel = 0 }

-- Put gem and item changes into the loaded build. Returns an undo function and
-- whether PoB must rebuild its socket groups (an item that grants a skill came or went).
local function change(c)
	local undo, rebuild = {}, false
	local function revert() for i = #undo, 1, -1 do undo[i]() end end
	local ok, err = pcall(function()
		local byGroup = {}
		for _, g in ipairs(c.gems or {}) do
			byGroup[g.group] = byGroup[g.group] or {}
			table.insert(byGroup[g.group], g)
		end
		for gi, list in pairs(byGroup) do
			local group = assert(build.skillsTab.socketGroupList[gi], "no socket group " .. gi)
			local old, gems = group.gemList, {}
			for i, gem in ipairs(old) do gems[i] = gem end
			local drop = {}
			for _, g in ipairs(list) do
				if g.remove then
					assert(gems[g.index], "no gem at index " .. g.index)
					drop[g.index] = true
				else
					assert(g.index <= #gems + 1, "gem index leaves a hole")
					local gem, was = {}, gems[g.index]
					for k, v in pairs(NEW_GEM) do gem[k] = v end
					local same = was and was.nameSpec == g.name
					if same then -- everything else about it stays too: skill part, corruption, count
						for k, v in pairs(was) do gem[k] = v end
						gem.supportEffect, gem.displayEffect = nil, nil
					end
					gem.nameSpec = g.name
					gem.level = g.level or was and was.level or 1
					gem.quality = g.quality or was and was.quality or 0
					for _, k in ipairs({ "statSet", "statSetCalcs", "skillMinionSkillStatSetIndexLookup", "skillMinionSkillStatSetIndexLookupCalcs" }) do
						gem[k] = same and was[k] and copyTable(was[k]) or {}
					end
					gems[g.index] = gem
				end
			end
			local kept = {}
			for i, gem in ipairs(gems) do if not drop[i] then kept[#kept + 1] = gem end end
			undo[#undo + 1] = function() group.gemList = old end
			group.gemList = kept
			build.skillsTab:ProcessSocketGroup(group)
			for _, gem in ipairs(kept) do
				if gem.errMsg then error(gem.errMsg, 0) end
				-- PoB only marks socketed supports in a full build pass; its support counts
				-- (attribute requirements, "majority red supports") read the mark.
				local effect = gem.gemData and gem.gemData.grantedEffect
				if effect and effect.support and not gem.supportEffect then
					gem.supportEffect = { grantedEffect = effect, level = gem.level, quality = gem.quality,
						srcInstance = gem, gemData = gem.gemData, superseded = false, isSupporting = {} }
				end
				-- Blasphemy's reservation reads which curses the full pass linked.
				if effect and effect.name == "Blasphemy" then rebuild = true end
			end
		end
		local tab = build.itemsTab
		for i, it in ipairs(c.items or {}) do
			local slot = assert(tab.slots[it.slot], "no item slot " .. tostring(it.slot))
			local oldId, item = slot.selItemId, it.raw ~= "" and parse_item(it.raw) or nil
			-- a jewel with a radius changes the passives around it, a plain one only adds its lines
			for _, jewel in pairs(slot.nodeId and { tab.items[oldId] or false, item or false } or {}) do
				assert(not jewel or not jewel.jewelRadiusIndex, "a jewel with a radius changes the tree: reload the build instead")
			end
			rebuild = rebuild or grants_skills(tab.items[oldId]) or grants_skills(item)
			local id = 0
			if item then
				id = 900000 + i
				while tab.items[id] do id = id + 1000 end
				tab.items[id] = item
			end
			undo[#undo + 1] = function() slot.selItemId = oldId if item then tab.items[id] = nil end end
			slot.selItemId = id
			-- The new item gives the same skill as the old one: the skill goes on with its supports and settings. PoB would start it again bare.
			for _, skill in ipairs(item and item.grantedSkills or {}) do
				for _, group in ipairs(build.skillsTab.socketGroupList) do
					local first, from = group.gemList[1], group.source
					if first and first.skillId == skill.skillId and group.slot == slot.slotName and from and from:match("^Item:") then
						undo[#undo + 1] = function() group.source = from end
						group.source = skill.source
					end
				end
			end
		end
		local spec = build.spec
		for _, a in ipairs(c.attributes or {}) do
			local node = spec.allocNodes[a.id]
			assert(node and node.isAttribute, "no attribute passive " .. tostring(a.id) .. " on the tree")
			local index = spec:GetAttributeIndexForNodeId(a.id, a.to)
			assert(index > 0, "no attribute is called " .. tostring(a.to))
			local had = spec.hashOverrides[a.id]
			undo[#undo + 1] = function()
				spec.hashOverrides[a.id] = had
				spec:ReplaceNode(node, had or spec.tree.nodes[a.id])
			end
			spec:SwitchAttributeNode(a.id, index) -- sets the pick; the passive itself follows as in PoB's importer
			spec:ReplaceNode(node, spec.hashOverrides[a.id])
			rebuild = true
		end
	end)
	if not ok then revert() error(err, 0) end
	return revert, rebuild
end

-- PoB numbers its skill groups anew when an item that grants a skill changes, and keeps the old number as the main one. So the main skill is
-- remembered by name and slot, and gets its old place in the list back after a rebuild: other tools and loadouts count on that number.
local function skill_in(group)
	for _, gem in ipairs(group and group.gemList or {}) do
		local effect = gem.gemData and gem.gemData.grantedEffect or gem.grantedEffect
		if not (effect and effect.support) then return gem.nameSpec ~= "" and gem.nameSpec or effect and effect.name end
	end
end
local function main_now()
	local group = build.skillsTab.socketGroupList[build.mainSocketGroup]
	return { at = build.mainSocketGroup, group = group, name = skill_in(group), slot = group and group.slot, active = group and group.mainActiveSkill }
end
-- PoB ticks a skill for the other weapon set when the weapons of its own can't use it, and leaves it there when they are changed back. So each
-- group's own ticks are kept from when it was first seen, and set again before every rebuild.
local ticks = setmetatable({}, { __mode = "k" })
local function own_sets()
	for _, group in ipairs(build.skillsTab.socketGroupList) do
		local own = ticks[group]
		if own then group.set1, group.set2, group.set3 = own[1], own[2], own[3]
		else ticks[group] = { group.set1, group.set2, group.set3 } end
	end
end
-- Works the build out with this main skill. Returns false when no group has it any more.
local function rebuild_with(main)
	own_sets()
	build.calcsTab:BuildOutput()
	local best, at = 0, nil
	for i, group in ipairs(build.skillsTab.socketGroupList) do
		local fits = group == main.group and 3 or skill_in(group) == main.name and (group.slot == main.slot and 2 or 1) or 0
		if fits > best then best, at = fits, i end
	end
	if not at then return main.name == nil end
	local list = build.skillsTab.socketGroupList
	local group = list[at]
	if at ~= main.at or group.mainActiveSkill ~= main.active then
		table.insert(list, math.min(main.at, #list), table.remove(list, at))
		build.mainSocketGroup, group.mainActiveSkill = main.at, main.active
		build.calcsTab:BuildOutput()
	end
	return true
end

-- Every group in the place it had: the loadout after a swap must be the one before it, down to the numbers of its groups.
local function places()
	local had = {}
	for i, group in ipairs(build.skillsTab.socketGroupList) do had[i] = { group = group, name = skill_in(group), slot = group.slot } end
	return function()
		local list, main = build.skillsTab.socketGroupList, build.skillsTab.socketGroupList[build.mainSocketGroup]
		for i, was in ipairs(had) do
			local at
			for j = i, #list do
				if list[j] == was.group then at = j break end
				if not at and skill_in(list[j]) == was.name and list[j].slot == was.slot then at = j end
			end
			if at and at ~= i then table.insert(list, i, table.remove(list, at)) end
		end
		for i, group in ipairs(list) do if group == main then build.mainSocketGroup = i end end
	end
end

-- PoB's own item tooltip, as lines ("" is a separator). Colour codes are kept: ^xRRGGBB or ^N.
local function item_lines(item, slot)
	local lines, done = {}, false
	local tip = { lines = {} }
	for _, m in ipairs({ "Clear", "CheckForUpdate", "SetRecipe", "AddBuildPlannerNote" }) do tip[m] = function() end end
	function tip:AddLine(_, text)
		if not text or done then return end
		-- what follows compares the item with the build: not part of the item
		if text:find("^%^7Effective ") or text:find("Tip: ", 1, true) or text:find("will give you:", 1, true) then done = true return end
		lines[#lines + 1] = text
	end
	function tip:AddSeparator() if not done and lines[#lines] ~= "" then lines[#lines + 1] = "" end end
	build.itemsTab:AddItemTooltip(tip, item, slot)
	return lines
end

-- Skills whose hits PoB sets a fixed time between ("hit time override" in its Calcs tab), so their hit rate already holds
-- every bolt, wave or area: {[name|part] = seconds}. Some set it while they are worked out, so the build is worked out once more.
-- And {[name] = true} for those that hit with both weapons at once, which PoB counts by itself (PV-0037).
local function fixed_rates()
	local calcs, found, both = build.calcsTab.calcs, {}, {}
	local offence = calcs.offence
	calcs.offence = function(env, actor, skill, ...)
		local got = { offence(env, actor, skill, ...) }
		local data, name = skill.skillData, skill.activeEffect.grantedEffect.name
		if data.hitTimeOverride and not data.triggeredOnDeath then
			found[name .. "|" .. (skill.skillPartName or "")] = data.hitTimeOverride
			found[name] = data.hitTimeOverride
		end
		local set = env.mode == "CALCS" and skill.activeEffect.statSetCalcs or skill.activeEffect.statSet
		local flags = set and set.skillFlags or skill.skillFlags or {}
		if flags.bothWeaponAttack and data.doubleHitsWhenDualWielding then both[name] = true end
		return unpack(got)
	end
	local ok, err = pcall(function() build.calcsTab:BuildOutput() end)
	calcs.offence = offence
	if not ok then error(err) end
	return found, both
end

local function view()
	local fixed, both = fixed_rates()
	local items, groups, nodes, sources = {}, {}, {}, {}
	local tab, spec, env = build.itemsTab, build.spec, build.calcsTab.mainEnv
	local oldDiff = tab.showStatDifferences
	tab.showStatDifferences = false
	for name, slot in pairs(tab.slots) do
		local item = tab.items[slot.selItemId]
		-- a jewel only counts while its socket is allocated
		if item and item.base and (not slot.nodeId or spec.allocNodes[slot.nodeId]) then
			items[#items + 1] = { slot = name, node = slot.nodeId, title = item.title, base = item.baseName,
				name = item.name, runes = item.runes, rarity = item.rarity, type = item.base.type, lines = item_lines(item, slot), sockets = item.itemSocketCount or 0, can_socket = (item.base.socketLimit or 0) > 0,
				active = slot.active or false }
		end
	end
	tab.showStatDifferences = oldDiff
	for i, g in ipairs(build.skillsTab.socketGroupList) do
		local gems = {}
		for j, gem in ipairs(g.gemList) do
			local ge = gem.gemData and gem.gemData.grantedEffect or gem.grantedEffect
			gems[j] = { name = gem.gemData and gem.gemData.name or ge and ge.name or gem.nameSpec, level = gem.level, quality = gem.quality,
				enabled = gem.enabled, corrupted = gem.corrupted or false, count = gem.count,
				support = ge and ge.support or false, color = ge and ge.color, id = gem.gemId,
				description = ge and ge.description, needs_level = ge and ge.levels and ge.levels[gem.level] and ge.levels[gem.level].levelRequirement,
				max_level = gem.gemData and gem.gemData.naturalMaxLevel, error = gem.errMsg }
		end
		groups[i] = { slot = g.slot, source = g.source, label = g.label, enabled = g.enabled, count = g.groupCount,
			full_dps = g.includeInFullDPS or false, main = i == build.mainSocketGroup, gems = gems }
	end
	local function add(node, granted)
		nodes[#nodes + 1] = { id = node.id, name = node.dn, type = node.type, stats = node.sd,
			ascendancy = node.ascendancyName, attribute = node.isAttribute, weapon_set = node.allocMode, granted = granted }
	end
	for _, node in pairs(spec.allocNodes) do add(node) end
	for id in pairs(env and env.grantedPassives or {}) do
		local node = spec.nodes[id] or spec.tree.nodes[id]
		if node and not spec.allocNodes[id] then add(node, true) end
	end
	for _, s in ipairs(build.calcsTab.mainOutput.SkillDPS or {}) do
		sources[#sources + 1] = { name = s.name, dps = num(s.dps), count = s.count, part = s.skillPart,
			trigger = s.trigger, source = s.source, both_weapons = both[s.name] or false,
			fixed_hit_time = num(s.skillPart and fixed[s.name .. "|" .. s.skillPart] or not s.skillPart and fixed[s.name] or nil) }
	end
	local custom = {}
	local set = build.configTab.configSets[build.configTab.activeConfigSetId]
	for _, block in ipairs(set and set.customModsList or {}) do
		for line in (block.enabled and block.text or ""):gmatch("[^\r\n]+") do
			line = line:match("^%s*(.-)%s*$")
			if line ~= "" then custom[#custom + 1] = line end
		end
	end
	local points = { build.spec:CountAllocNodes() }
	local free = build.calcsTab.mainOutput.ExtraPoints or 0
	return { ok = true, items = items, custom = custom, groups = groups, nodes = nodes, sources = sources,
		tree_version = spec.treeVersion, points = { used = points[1], ascendancy = points[2], set1 = points[5], set2 = points[6], set3 = points[7], extra = num(free) }, context = context(), base = base }
end

-- What view() leaves out of the skills: per socket group the weapon sets it is ticked for; per skill the damage part that PoB counts, its
-- other parts, and whether its hits can break Armour at all.
local function skill_use()
	local place, groups, skills = {}, {}, {}
	for i, g in ipairs(build.skillsTab.socketGroupList) do
		place[g] = i
		groups[i] = { set1 = g.set1 ~= false, set2 = g.set2 ~= false }
	end
	local player = build.calcsTab.mainEnv.player
	for _, skill in ipairs(player.activeSkillList or {}) do
		local e, parts = skill.activeEffect, {}
		for _, set in ipairs(e.grantedEffect.statSets or {}) do
			local idle = false
			for _, stat in ipairs(set.stats or {}) do if stat == "base_deal_no_damage" then idle = true end end
			if not idle then parts[#parts + 1] = set.label or "" end
		end
		local list, called = skill.skillModList, "Multiplier:" .. e.grantedEffect.name:gsub("%s+", "")
		local stages = list and { at = list:Sum("BASE", skill.skillCfg, called .. "Stage"), most = list:Sum("BASE", skill.skillCfg, called .. "MaxStages"), set = e.srcInstance and e.srcInstance.skillStageCount ~= nil or false }
		skills[#skills + 1] = { name = e.grantedEffect.name, group = place[skill.socketGroup], main = skill == player.mainSkill, stages = stages and stages.most > 0 and stages or nil,
			part = e.statSet and e.statSet.statSet and e.statSet.statSet.label or "", parts = parts,
			no_break = skill.skillModList and skill.skillModList:Flag(skill.skillCfg, "CannotArmourBreak") and true or false }
	end
	return { ok = true, groups = groups, skills = skills }
end

local function plain(text) return (tostring(text):gsub("%^x%x%x%x%x%x%x", ""):gsub("%^%d", "")) end

-- What every enabled gem says at the level and quality it has in the build, extra levels included.
local function gem_text()
	local groups = {}
	for i, g in ipairs(build.skillsTab.socketGroupList) do
		if g.enabled then
			local gems = {}
			for _, gem in ipairs(g.gemList) do
				local ge = gem.gemData and gem.gemData.grantedEffect or gem.grantedEffect
				if ge and gem.enabled then
					local now, lines = gem.displayEffect or gem, {}
					for _, effect in ipairs({ ge, unpack(gem.gemData and gem.gemData.additionalGrantedEffects or {}) }) do
						for _, set in ipairs(effect.statSets or {}) do
							local ok, said = pcall(function()
								return data.describeStats(calcLib.buildSkillInstanceStats({ level = now.level, quality = now.quality or 0 }, effect, set, build.calcsTab.mainEnv.useAltGemQualityStats), set.statDescriptionScope)
							end)
							for _, line in ipairs(ok and said or {}) do lines[#lines + 1] = plain(line) end
						end
					end
					gems[#gems + 1] = { name = gem.gemData and gem.gemData.name or ge.name, level = now.level, support = ge.support or false,
						description = ge.description, lines = lines }
				end
			end
			groups[#groups + 1] = { index = i, gems = gems }
		end
	end
	return groups
end

-- Same numbers in two of PoB's results. Tables of modifiers and skills point back at each other, so only plain values and shallow tables count.
local function same(a, b, depth)
	for _, pair in ipairs({ { a, b }, { b, a } }) do
		for k, v in pairs(pair[1]) do
			local w = pair[2][k]
			if type(v) == "number" then
				if type(w) ~= "number" then return false end
				if v ~= w and v == v and math.abs(v - w) > 1e-9 * math.max(1, math.abs(v)) then return false end
			elseif type(v) == "table" then
				if type(w) == "table" and depth > 0 and not same(v, w, depth - 1) then return false end
			elseif type(v) ~= "function" and v ~= w then
				return false
			end
		end
	end
	return true
end

-- Look at every enabled skill in turn as the main one: visit(skill name) runs with PoB's numbers worked out for it.
-- part, of: only every so-many-th skill, for several copies of PoB that share the work. The visitor hears its number last, and
-- ends the round by answering "enough".
local function each_skill(visit, part, of)
	local main, nth, enough = build.mainSocketGroup, 0, false
	for i, group in ipairs(build.skillsTab.socketGroupList) do
		if group.enabled and not enough then
			local skill = group.mainActiveSkill
			build.mainSocketGroup = i
			for n = 1, math.max(1, #(group.displaySkillList or {})) do
				group.mainActiveSkill = n
				nth = nth + 1
				-- PoB can't work out every skill on its own; one it can't adds nothing to what the others show
				if not enough and (not of or nth % of == part) and pcall(function() build.calcsTab:BuildOutput() end) then
					local ms = build.calcsTab.mainEnv.player.mainSkill
					enough = visit(ms and ms.activeEffect and ms.activeEffect.grantedEffect.name or "", ms, i, n, nth) == "enough"
				end
			end
			group.mainActiveSkill = skill
		end
	end
	build.mainSocketGroup = main
	build.calcsTab:BuildOutput()
	rebase()
end

-- Look at this skill from now on, as if it were picked in PoB's skill box: mana and life costs are then its own.
local opened   -- what the file itself has picked, while something else is shown
local function show_again()
	if opened then
		build.mainSocketGroup, opened.group.mainActiveSkill = opened.main, opened.skill
		opened = nil
	end
end

local function show(name)
	local found
	each_skill(function(seen, _, group, n)
		if seen == name then found = { group, n } return "enough" end
	end)
	if not found then error("no enabled skill called " .. tostring(name), 0) end
	show_again()
	local group = build.skillsTab.socketGroupList[found[1]]
	opened = { main = build.mainSocketGroup, group = group, skill = group.mainActiveSkill }
	build.mainSocketGroup, group.mainActiveSkill = found[1], found[2]
	build.calcsTab:BuildOutput()
	rebase()
end

-- What one use of a skill takes from each pool, and the whole of that pool: {{resource, cost, pool}}. PoB warns of a cost over the pool on
-- its own screen only. Percent costs are of the unreserved pool. Rage counts at its most, not at what a setting gives now.
local function prices(o, ms, db)
	local shield = db:Flag(nil, "EnergyShieldProtectsMana") and num(o.EnergyShield) or 0
	local list = {}
	for _, r in ipairs({ { "Mana", o.ManaCost, num(o.ManaUnreserved) + shield, o.Mana }, { "Life", (life_cost(o, 1)), o.LifeUnreserved, o.Life }, { "Energy Shield", o.ESCost, o.EnergyShield },
		{ "Runic Ward", o.WardCost, o.Ward }, { "Rage", o.RageCost, math.max(num(o.MaximumRage), num(o.Rage)) },
		{ "% of Mana", o.ManaPercentCost, o.ManaUnreservedPercent } }) do
		-- a skill that has a cost and a reservation is paid from what it doesn't hold yet
		local held = r[4] and ms and num(ms.skillData[r[1] .. "ReservedPercent"]) * num(r[4]) / 100 or 0
		if num(r[2]) > 0 then list[#list + 1] = { resource = r[1], cost = num(r[2]), pool = num(r[3]) + math.ceil(held) } end
	end
	return list
end

-- What a skill does with one use, for showing the build to a person: only the numbers it has. hit and dot are after the enemy's
-- resistances, crits counted in hit. A minion skill's hit and speed are its minion's.
local function details(o, ms)
	if not ms then return {} end
	local minion = ms.minion and ms.minion.output
	local by = minion or o
	local hand = by.MainHand and next(by.MainHand) and by.MainHand or by
	local d = { hit = hand.AverageHit, hit_no_crit = hand.AverageHit and hand.AverageHit / (1 + num(hand.CritChance) / 100 * (math.max(1, num(hand.CritMultiplier)) - 1)), crit = hand.CritChance, crit_multi = hand.CritMultiplier, dot = by.TotalDotInstance, radius = o.AreaOfEffectRadiusMetres,
		range = o.WeaponRangeMetre or hand.WeaponRangeMetre, duration = o.Duration, reload = o.ReloadTime, repeats = o.Repeats, chain = o.ChainMax, spirit = ms.skillData.SpiritReservedBase,
		base_time = ms.activeEffect.grantedEffect.castTime }
	for k, v in pairs(d) do d[k] = num(v) ~= 0 and num(v) or nil end
	d.channel = ms.skillTypes[SkillType.Channel] or nil
	if minion then d.minion, d.minion_speed, d.minion_life = ms.minion.minionData and ms.minion.minionData.name or "", num(minion.Speed), num(minion.Life) end
	return d
end

-- What each skill costs a second when it is the one being used.
local function costs(part, of)
	local list = {}
	each_skill(function(name, ms, group, _, nth)
		local o = build.calcsTab.mainOutput
		local row = skill_row(o, ms)
		row.name, row.mana_ps, row.life_ps = name, num(o.ManaPerSecondCost) * held_cost(o), select(2, life_cost(o, held_cost(o)))
		row.crossbow, row.projectiles = ms and ms.skillTypes[SkillType.CrossbowSkill] or false, num(o.ProjectileCount)
		row.curse, row.damage = ms and ms.skillTypes[SkillType.AppliesCurse] or false, hit_types(o)
		row.spell, row.attack = ms and ms.skillTypes[SkillType.Spell] or false, ms and ms.skillTypes[SkillType.Attack] or false
		row.triggered = ms and (ms.skillTypes[SkillType.Triggered] or ms.triggeredBy ~= nil) and true or false
		row.prices = prices(o, ms, build.calcsTab.mainEnv.player.modDB)
		row.group, row.detail, row.nth = group, details(o, ms), nth
		list[#list + 1] = row
	end, part, of)
	return { ok = true, skills = list }
end

-- Every skill taken apart (fight_part), with the place of its gem: every stat set of it, or only the ones the build picked. names: only these.
-- A gem's second damage, such as an explosion or an infused hit, is a stat set of its own that PoB shows only when it is picked.
local function parts(names, every)
	local list, wanted, sets, was = {}, nil, {}, build.mainSocketGroup
	local chosen = (build.skillsTab.socketGroupList[was] or {}).mainActiveSkill or 1
	if names and names[1] then wanted = {} for _, n in ipairs(names) do wanted[n] = true end end
	local function look(name, ms, group, n)
		if not ms or wanted and not wanted[name] then return end
		local row = fight_part(build.calcsTab.mainOutput, ms, build.calcsTab.mainEnv)
		row.group, row.nth, row.picked = group, n, true
		local by = ms.minion and ms.minion.output or build.calcsTab.mainOutput
		by, row.rolls = by.MainHand and next(by.MainHand) and by.MainHand or by, {}
		for _, d in ipairs({ "Fire", "Cold", "Lightning" }) do row.rolls[d:lower()] = { num(by[d .. "Min"]), num(by[d .. "Max"]) } end
		local g = build.skillsTab.socketGroupList[group]
		row.counted, row.count, row.main = g.includeInFullDPS and true or false, times_counted(g, ms), group == was and n == chosen
		list[#list + 1] = row
		if every and #(ms.activeEffect.grantedEffect.statSets or {}) > 1 and ms.activeEffect.srcInstance then sets[#sets + 1] = { group, n, ms.activeEffect.srcInstance, ms.activeEffect.grantedEffect, row.set } end
	end
	each_skill(look)
	local main = build.mainSocketGroup
	for _, s in ipairs(sets) do
		local group, gem, effect = build.skillsTab.socketGroupList[s[1]], s[3], s[4]
		local skill, had = group.mainActiveSkill, gem.statSet
		build.mainSocketGroup, group.mainActiveSkill = s[1], s[2]
		for k in ipairs(effect.statSets) do
			if k ~= s[5] then
				gem.statSet = setmetatable({ [effect.id] = k }, { __index = had })
				local ok, row = pcall(function()
					build.calcsTab:BuildOutput()
					return fight_part(build.calcsTab.mainOutput, build.calcsTab.mainEnv.player.mainSkill, build.calcsTab.mainEnv)
				end)
				if ok and row.id == effect.id then
					row.group, row.nth, row.picked = s[1], s[2], false
					list[#list + 1] = row
				end
			end
		end
		gem.statSet, group.mainActiveSkill = had, skill
	end
	build.mainSocketGroup = main
	build.calcsTab:BuildOutput()
	rebase()
	return { ok = true, parts = list }
end

-- What each named skill does with ailments on one enemy, and how the character takes them. inputs: config settings for that enemy;
-- threshold: how much higher its ailment and freeze thresholds are than normal for its level (1 = normal). PoB has no setting for that,
-- so its tables are scaled for this one question. Every number is PoB's own, except cold (what chills, before the enemy's resistances):
-- PoB calls 1% of the threshold a chill, the game ignores one under 30% (mechanics/shock-and-chill). The build is left as it was.
local function ailments(names, inputs, threshold)
	local tab, wanted, rows = build.configTab, {}, {}
	for _, n in ipairs(names or {}) do wanted[n] = true end
	local input, old = tab.configSets[tab.activeConfigSetId].input, {}
	for k, v in pairs(inputs or {}) do old[#old + 1] = { k, input[k] } input[k] = v end
	local normal = { monsterAilmentThresholdTable = data.monsterAilmentThresholdTable, monsterPoiseThresholdTable = data.monsterPoiseThresholdTable }
	for key, list in pairs(normal) do
		local high = {}
		for i, v in ipairs(list) do high[i] = v * (threshold or 1) end
		data[key] = high
	end
	local main, you = build.mainSocketGroup, nil
	local ok, err = pcall(function()
		tab:BuildModList()
		for i, group in ipairs(build.skillsTab.socketGroupList) do
			local was = group.mainActiveSkill
			for n, name in ipairs(group.enabled and skills_of(group) or {}) do
				if wanted[name] then
					build.mainSocketGroup, group.mainActiveSkill = i, n
					if pcall(function() build.calcsTab:BuildOutput() end) then
						local o, ms = build.calcsTab.mainOutput, build.calcsTab.mainEnv.player.mainSkill
						if ms.activeEffect.grantedEffect.name == name and not ms.minion then
							local mods, cfg = ms.skillModList, ms.weapon1Cfg or ms.skillCfg
							local cold, cold_crit = 0, 0
							for _, hand in ipairs((o.MainHand and next(o.MainHand)) and { o.MainHand } or { o }) do
								for _, d in ipairs({ "Physical", "Lightning", "Cold", "Fire", "Chaos" }) do
									if (d == "Cold" or mods:Flag(cfg, d .. "CanChill") or mods:Flag(cfg, "CanChill") or mods:Flag(cfg, "AllDamageContributesToElementalAilments"))
										and not (mods:Flag(cfg, d .. "CannotChill") or mods:Flag(cfg, "CannotChill")) then
										cold, cold_crit = cold + num(hand[d .. "HitAverage"]), cold_crit + num(hand[d .. "CritAverage"])
									end
								end
							end
							local triggered = ms.skillTypes[SkillType.Triggered] or ms.triggeredBy ~= nil
							rows[#rows + 1] = { name = name, group = i, hits = ms.activeEffect.statSet.skillFlags.hit and true or false, triggered = triggered and true or false,
								speed = num(o.Speed), rate = num(o.HitSpeed or o.Speed) * num(o.DpsMultiplier or 1) * num(o.HitChance or 100) / 100, crit = num(o.CritChance),
								shock = num(o.ShockChance), shock_s = num(o.ShockDuration), shock_mult = num(o.ShockEffectMod or 1),
								ignite = num(o.IgniteChancePerHit), ignite_dps = num(o.IgniteDPS), ignite_s = num(o.GlobalIgniteDuration or o.IgniteDuration),
								bleed = num(o.BleedChancePerHit), bleed_dps = num(o.BleedDPS), bleed_s = num(o.GlobalBleedDuration or o.BleedDuration),
								poison = num(o.PoisonChancePerHit), poison_dps = num(o.PoisonDPS), poison_s = num(o.GlobalPoisonDuration or o.PoisonDuration),
								freeze = num(o.FreezeBuildupAvg), freeze_mult = num(o.FreezeDurationMod or 1), electrocute = num(o.ElectrocuteBuildupAvg), pin = num(o.PinBuildupAvg), heavy_stun = num(o.HeavyStunBuildupAvg),
								cold = cold, cold_crit = cold_crit, chill_mult = calcLib.mod(mods, cfg, "EnemyChillMagnitude", "AilmentMagnitude"),
								chill_s = data.gameConstants.BaseChillDuration * (1 + mods:Sum("INC", cfg, "EnemyChillDuration", "EnemyElementalAilmentDuration", "EnemyAilmentDuration") / 100),
								chill_max = num(o.MaximumChill) > 0 and o.MaximumChill or data.gameConstants.ChillMaxEffect, chill_area = num(o.ChillSourceEffect),
								threshold = num(o.EnemyAilmentThreshold), energy_ps = num(o.EnergyPerSecond), energy_max = num(o.MaxEnergy),
								triggers_ps = num(o.SkillTriggerRate), trigger = ms.infoTrigger or "" }
						end
					end
				end
			end
			group.mainActiveSkill = was
		end
	end)
	for key, list in pairs(normal) do data[key] = list end
	for i = #old, 1, -1 do input[old[i][1]] = old[i][2] end
	build.mainSocketGroup = main
	tab:BuildModList()
	build.calcsTab:BuildOutput()
	rebase()
	if not ok then error(err, 0) end
	local o, db = build.calcsTab.mainOutput, build.calcsTab.mainEnv.player.modDB
	you = { threshold = num(o.AilmentThreshold), corrupted_blood_immune = o.CorruptedBloodImmunity and true or false, slow = calcLib.mod(db, nil, "SlowEffectOnSelf"), avoid = {}, lasts = {}, effect = {}, dot = {}, max_hit = {},
		life = num(o.Life), es = num(o.EnergyShield) }
	for _, a in ipairs(data.ailmentTypeList) do
		you.avoid[a:lower()], you.lasts[a:lower()], you.effect[a:lower()] = num(o[a .. "AvoidChance"]), num(o["Self" .. a .. "Duration"]), num(o["Self" .. a .. "Effect"])
	end
	for _, d in ipairs({ "Physical", "Fire", "Cold", "Lightning", "Chaos" }) do
		you.dot[d:lower()], you.max_hit[d:lower()] = num(o[d .. "TakenDotMult"]), num(o[d .. "MaximumHitTaken"])
	end
	return { ok = true, skills = rows, you = you }
end

-- Allocated passives whose removal changes no number PoB works out, whichever of the build's skills is looked at.
-- Attribute passives always change one, and ascendancy, socket, keystone and class passives are left to the reader.
-- part, of: a share of the work, for several copies of PoB: without `ids` of the passives, which are then tried on the skill at hand only;
-- with `ids`, of the skills, on which these passives are tried.
local function inert(part, of, ids)
	local asked = ids and {}
	for _, id in ipairs(ids or {}) do asked[id] = true end
	local left, tested = {}, 0
	for id, node in pairs(build.spec.allocNodes) do
		if (node.type == "Normal" or node.type == "Notable") and not node.ascendancyName and not node.isAttribute then
			tested = tested + 1
			if asked and asked[id] or not asked and (not of or id % of == part) then left[id] = node end
		end
	end
	local function sieve()
		local calcOne = build.calcsTab:GetMiscCalculator()
		local all = calcOne({})
		for id, node in pairs(left) do
			if not same(all, calcOne({ removeNodes = { [node] = true } }), 3) then left[id] = nil end
		end
	end
	if not asked then sieve() end
	if next(left) and (asked or not of) then each_skill(function() pcall(sieve) end, part, of) end
	local impales = false   -- PoB counts no Impale, so none of its numbers show what more Magnitude does
	for _, ms in ipairs(build.calcsTab.mainEnv.player.activeSkillList) do impales = impales or not ms.minion and own_stat(ms, "inflict_impale_X_times_on_hit") > 0 end
	if impales then
		for id, node in pairs(left) do
			for _, mod in ipairs(node.modList or {}) do if mod.name == "ImpaleEffect" then left[id] = nil end end
		end
	end
	local found = {}
	for id, node in pairs(left) do
		local needs, unread = {}, {}
		for _, mod in ipairs(node.modList or {}) do
			for _, tag in ipairs(mod) do
				if type(tag) == "table" and (tag.var or tag.varList) then
					for _, var in ipairs(tag.varList or { tag.var }) do needs[#needs + 1] = tag.type .. ":" .. tostring(var) end
				end
			end
		end
		for i, line in ipairs(node.sd or {}) do
			local mod = node.mods and node.mods[i]
			if not mod or not mod.list or mod.extra then unread[#unread + 1] = line end
		end
		found[#found + 1] = { id = id, name = node.dn, type = node.type, stats = node.sd, weapon_set = node.allocMode, needs = needs, unread = unread }
	end
	return { ok = true, tested = tested, nodes = found }
end

-- Metrics with some config settings changed, others back at PoB's default and some hand-typed lines left out. The build is left as it was.
local function with_settings(inputs, defaults, without, adds, remove)
	local tab = build.configTab
	local set = tab.configSets[tab.activeConfigSetId]
	local input, old, drop, texts = set.input, {}, {}, {}
	for _, line in ipairs(without or {}) do drop[line] = true end
	for _, block in ipairs(set.customModsList or {}) do
		texts[block] = block.text
		local kept = {}
		for line in (block.text or ""):gmatch("[^\r\n]+") do
			if not drop[line:match("^%s*(.-)%s*$")] then kept[#kept + 1] = line end
		end
		if next(drop) then block.text = table.concat(kept, "\n") end
	end
	local function put(k, v) old[#old + 1] = { k, input[k] } input[k] = v end
	local own = set.customModsList
	for k, v in pairs(inputs or {}) do
		if k == "customMods" then   -- PoB reads these from blocks, no longer from this setting
			set.customModsList = {}
			for i, block in ipairs(own or {}) do set.customModsList[i] = block end
			table.insert(set.customModsList, { title = "Tried", enabled = true, text = v })
		else put(k, v) end
	end
	for _, k in ipairs(defaults or {}) do put(k, tab.defaultState[k]) end
	local each = {}
	local ok, r = pcall(function()
		tab:BuildModList()
		build.calcsTab:BuildOutput()
		local m = metrics(build.calcsTab.mainOutput)
		if adds and #adds > 0 then rebase() end
		for i, ids in ipairs(adds or {}) do
			local override = { addNodes = nodeset(ids), removeNodes = nodeset(remove) }
			each[i] = metrics(calc(override), override)
		end
		return m
	end)
	for block, text in pairs(texts) do block.text = text end
	set.customModsList = own
	for i = #old, 1, -1 do input[old[i][1]] = old[i][2] end
	tab:BuildModList()
	build.calcsTab:BuildOutput()
	rebase()
	if not ok then error(r, 0) end
	return r, each
end

-- What Sniper's Mark's Critical Damage Bonus is worth. PoB gives it to every critical hit, the game to the one that activates the mark
-- (gem/snipers-mark). dps: as saved; without: no hit gets it, and lines typed to take it off are left out; fix: how much "reduced
-- Critical Damage Bonus" typed in gives that same DPS. nil without the mark. The build is left as it was.
local function mark_crit()
	local on = false
	for _, g in ipairs(build.skillsTab.socketGroupList) do
		for _, gem in ipairs(g.enabled ~= false and g.gemList or {}) do on = on or gem.enabled ~= false and gem.gemData and gem.gemData.name == "Sniper's Mark" end
	end
	if not on then return { ok = true } end
	local tab = build.configTab
	local list = tab.configSets[tab.activeConfigSetId].customModsList or {}
	local map = data.skills.SnipersMarkPlayer.statSets[1].statMap["enemy_additional_critical_strike_multiplier_against_self"]
	local typed, old, text, plain_text = {}, map.mult, {}, {}
	for i, block in ipairs(list) do
		text[i] = block.text
		local kept = {}
		for line in (block.text or ""):gmatch("[^\r\n]+") do
			local is = line:match("^%s*([%d%.]+%% reduced Critical Damage Bonus)%s*$")
			if is then typed[#typed + 1] = is else kept[#kept + 1] = line end
		end
		plain_text[i] = table.concat(kept, "\n")
	end
	local function dps(mult, reduced)
		map.mult = mult
		for i, block in ipairs(list) do block.text = plain_text[i] .. (i == 1 and reduced and "\n" .. reduced .. "% reduced Critical Damage Bonus" or "") end
		tab:BuildModList() build.calcsTab:BuildOutput()
		return metrics(build.calcsTab.mainOutput).dps
	end
	local r = { dps = base.dps, typed = typed }
	local ok, err = pcall(function()
		r.without = dps(0)
		local full = dps(old)
		r.full = full
		if list[1] and full > r.without then   -- DPS is a straight line in the bonus, but for PoB's cap on one ailment
			local low = dps(old, 50)
			if low < full then r.fix = math.ceil(50 * (full - r.without) / (full - low)) end
		end
	end)
	map.mult = old
	for i, block in ipairs(list) do block.text = text[i] end
	tab:BuildModList() build.calcsTab:BuildOutput() rebase()
	if not ok then error(err, 0) end
	r.ok = true
	return r
end

-- Config settings that differ from PoB's defaults, or every one, with what PoB calls them and the choices of a list.
local function settings(all)
	local tab, list = build.configTab, {}
	local input = tab.configSets[tab.activeConfigSetId].input
	for _, option in ipairs(LoadModule("Modules/ConfigOptions")) do
		local v = option.var and input[option.var]
		if option.var and all or v ~= nil and v ~= tab.defaultState[option.var] then
			local choices
			if all and option.list then
				choices = {}
				for i, choice in ipairs(option.list) do
					choices[i] = { value = tostring(choice.val), number = type(choice.val) == "number", label = StripEscapes(tostring(choice.label or "")) }
				end
			end
			list[#list + 1] = { var = option.var, label = StripEscapes(option.label or ""), type = option.type, value = v ~= nil and tostring(v) or nil,
				default = tostring(tab.defaultState[option.var]), choices = choices }
		end
	end
	return list
end

-- The Invocations that gain Energy from the spells you cast yourself (Spellslinger), which PoB doesn't count: it shows what they trigger at its
-- cooldown. per_second: Energy for a second of a spell's base cast time. A trigger takes the cost of every spell in it: 100 a second of base cast
-- time, 200 of added cast time. half: how much of the cost is left on average, with the chances to spend half or get half back.
local function energy()
	local list, casts = {}, {}
	for _, ms in ipairs(build.calcsTab.mainEnv.player.activeSkillList) do
		local effect = ms.activeEffect.grantedEffect
		local gain
		for _, set in ipairs(effect.statSets or {}) do
			for _, stat in ipairs(set.constantStats or {}) do
				if stat[1] == "spellslinger_invocation_gain_X_centienergy_per_10ms_base_cast_time" then gain = stat[2] end
			end
		end
		if gain and ms.skillTypes[SkillType.Invocation] then
			local mods, cfg = ms.skillModList, ms.skillCfg
			local spells, cost = {}, 0
			for _, s in ipairs(build.calcsTab.mainEnv.player.activeSkillList) do
				if s.socketGroup == ms.socketGroup and s.skillData.energyPerCastTimeMs then
					local a_second = 1000 / s.skillData.energyPerCastTimeMs
					local own = (s.activeEffect.grantedEffect.castTime or 0) * a_second + s.skillModList:Sum("BASE", s.skillCfg, "TotalCastTime") * a_second * 2
					spells[#spells + 1] = { id = s.activeEffect.grantedEffect.id, name = s.activeEffect.grantedEffect.name, cost = num(own) }
					cost = cost + own
				end
			end
			local halves = math.min(mods:Sum("BASE", cfg, "EnergyConsumeHalfChance"), 100) / 100
			local back = math.min(mods:Sum("BASE", cfg, "EnergyRefundChance"), 100) / 100
			local index
			for i, group in ipairs(build.skillsTab.socketGroupList) do if group == ms.socketGroup then index = i end end
			if #spells > 0 and index then
				list[#list + 1] = { id = effect.id, name = effect.name, group = index, per_second = num(gain * calcLib.mod(mods, cfg, "EnergyGenerated")),
					most = num(math.floor((ms.skillData.maxEnergy or 0) * calcLib.mod(mods, cfg, "MaximumEnergy") + 0.5)), cost = num(cost),
					half = num((1 - halves / 2) * (1 - back / 2)), spells = spells }
			end
		elseif ms.skillTypes[SkillType.Spell] and not ms.skillTypes[SkillType.Triggered] and not ms.triggeredBy and (effect.castTime or 0) > 0 then
			casts[#casts + 1] = { id = effect.id, name = effect.name, base_cast = num(effect.castTime), share = num(ms.skillModList:More(ms.skillCfg, "EnergyGeneratedFromSkill")) }
		end
	end
	return { ok = true, invocations = list, casts = casts }
end

-- What the loadout has written on it that PoB can't read, or reads only in part, so its numbers leave it out.
local function unread()
	local found = {}
	local function add(kind, where, line) found[#found + 1] = { kind = kind, where = where, line = StripEscapes(line) } end
	for name, slot in pairs(build.itemsTab.slots) do
		local item = build.itemsTab.items[slot.selItemId]
		local worn = item and not (slot.nodeId and not build.spec.allocNodes[slot.nodeId])
		for _, lines in ipairs(worn and { "enchantModLines", "runeModLines", "implicitModLines", "explicitModLines" } or {}) do
			for _, line in ipairs(item[lines] or {}) do
				if line.extra and item:CheckModLineVariant(line) then add("item", name .. ": " .. item.name, line.line) end
			end
		end
	end
	for _, node in pairs(build.spec.allocNodes) do
		for i, line in ipairs(node.sd or {}) do
			local mod = node.mods and node.mods[i]
			if not node.isAttribute and (not mod or not mod.list or mod.extra) then add("passive", node.dn .. " (" .. node.id .. ")", line) end
		end
	end
	for _, block in ipairs(build.configTab.configSets[build.configTab.activeConfigSetId].customModsList or {}) do
		for line in (block.enabled ~= false and block.text or ""):gmatch("[^\r\n]+") do
			line = StripEscapes(line):match("^%s*(.-)%s*$")
			if line ~= "" then
				local mods, extra = modLib.parseMod(line)
				if not mods or extra then add("custom modifier", block.title or "", line) end
			end
		end
	end
	table.sort(found, function(a, b) return a.kind .. a.where .. a.line < b.kind .. b.where .. b.line end)
	return found
end

-- The yes-or-no settings that are off, with what each would make true, and the passives that wait for something that is off.
local function conditions()
	local tab, options, makes = build.configTab, {}, {}
	local input = tab.configSets[tab.activeConfigSetId].input
	for _, option in ipairs(LoadModule("Modules/ConfigOptions")) do
		if option.var and option.type == "check" and option.apply and not input[option.var] then
			local mine, theirs, names = new("ModList"):ModList(), new("ModList"):ModList(), {}
			-- PoB hands some options a build that isn't ready for them; those set no condition by themselves
			if pcall(option.apply, true, mine, theirs, build) then
				for who, list in pairs({ player = mine, enemy = theirs }) do
					for _, mod in ipairs(list) do
						local name = mod.name:match("^Condition:(.+)")
						if name then names[#names + 1] = who .. ":" .. name end
					end
				end
			end
			if names[1] then
				options[#options + 1] = { var = option.var, label = StripEscapes(option.label or "") }
				for _, name in ipairs(names) do makes[name] = makes[name] or option.var end
			end
		end
	end
	local waiting = {}
	for id, node in pairs(build.spec.nodes) do
		local wants = {}
		for _, mod in ipairs(node.modList or {}) do
			for _, tag in ipairs(mod) do
				if type(tag) == "table" and not tag.neg and (tag.type == "Condition" or tag.type == "ActorCondition") then
					local who = tag.actor == "enemy" and "enemy:" or "player:"
					for _, var in ipairs(tag.varList or { tag.var }) do
						if makes[who .. tostring(var)] then wants[makes[who .. tostring(var)]] = true end
					end
				end
			end
		end
		if next(wants) then
			local vars = {}
			for var in pairs(wants) do vars[#vars + 1] = var end
			waiting[#waiting + 1] = { id = id, needs = vars }
		end
	end
	return { ok = true, options = options, waiting = waiting }
end

-- What a line can count that PoB itself doesn't put into it: Rage now, at most and a second, and the minions out at once by skill.
local function counts()
	local env, o = build.calcsTab.mainEnv, build.calcsTab.mainOutput
	local list, by = {}, {}
	for _, skill in ipairs(env.player.activeSkillList or {}) do
		local kind = skill.minion and skill.minion.minionData
		local name = skill.activeEffect.grantedEffect.name
		if kind then
			local limited = kind.limit and num(env.player.output[kind.limit]) or 0
			local n = limited > 0 and limited or num(env.calcs and env.calcs.getActiveSkillCount(skill) or build.calcsTab.calcs.getActiveSkillCount(skill))
			local undead = skill.skillTypes[SkillType.CreatesUndeadMinion] or kind.monsterCategory == "Undead"
			local key = kind.limit or name .. (kind.name or "")
			if by[key] then by[key].count = math.max(by[key].count, n)
			else
				by[key] = { skill = name, count = n, undead = undead and true or false }
				list[#list + 1] = by[key]
			end
		end
	end
	return { ok = true, rage = num(o.Rage), rage_max = num(o.MaximumRage), rage_ps = num(o.RageRegenRecovery or o.RageRegen), minions = list }
end

-- The loadout names PoB's own dropdown offers for the loaded file.
local function loadouts()
	local names = {}
	build:SyncLoadouts()
	for _, name in ipairs(build.controls.buildLoadouts.list) do
		if not name:find("^%^7%^7") and name ~= "No Loadouts" then names[#names + 1] = name end
	end
	return names
end

local function tree()
	local nodes = {}
	for id, node in pairs(build.spec.tree.nodes) do
		if node.x and node.y and not node.ascendancyName and node.type ~= "OnlyImage" and node.type ~= "Mastery" then
			nodes[#nodes + 1] = { id = id, x = math.floor(node.x + 0.5), y = math.floor(node.y + 0.5), type = node.type,
				name = node.dn, links = node.linkedId }
		end
	end
	return { ok = true, version = build.spec.treeVersion, nodes = nodes }
end

-- One item as the text PoB saves: a unique by its name at the given roll (0 worst, 1 best), or a base with modifiers.
-- PoB fills in what it knows: the unique's current modifiers, the base's implicits, and what each rune gives.
-- PoB's own explanation of a number: the lines and modifier tables its Calcs tab shows when you point at one.

local function table_rows(sec)
	local rows = {}
	for i, row in ipairs(sec.rowList) do
		local r = {}
		for _, col in ipairs(sec.colList) do
			local v = row[col.key]
			if v ~= nil and v ~= "" and type(v) ~= "table" and type(v) ~= "function" then r[col.label] = plain(v) end
		end
		if row.mod then
			r.value, r.stat, r.kind = type(row.value) == "number" and row.value or nil, row.mod.name, row.mod.type
			local id = tostring(row.mod.source):match("^Tree:(%d+)")
			r.node = tonumber(id)
			r.slot = row.mod.sourceSlot
		end
		rows[i] = r
	end
	return rows
end

local function explain(wanted)
	local tab = build.calcsTab
	local group = build.skillsTab.socketGroupList[build.mainSocketGroup]
	local kept = { tab.input.skill_number, tab.input.misc_buffMode, tab.input.showMinion, group and group.mainActiveSkillCalcs }
	tab.input.skill_number, tab.input.misc_buffMode, tab.input.showMinion = build.mainSocketGroup, "EFFECTIVE", false
	if group then group.mainActiveSkillCalcs = group.mainActiveSkill end
	local names, found = {}, {}
	local ok, err = pcall(function()
		tab:BuildOutput()
		local actor = tab.calcsEnv.player
		local control = tab.controls.breakdown
		for _, section in ipairs(tab.sectionList) do
			for _, sub in ipairs(section.subSection) do
				if tab:CheckFlag(section, actor) and tab:CheckFlag(sub.data, actor) then
					local heads = sub.data[1] and not sub.data[1].label and sub.data[1] or {}
					for _, line in ipairs(sub.data) do
						if line.label and tab:CheckFlag(line, actor) then
							for i, cell in ipairs(line) do
								if cell.format and #cell > 0 and tab:CheckFlag(cell, actor) then
									local head = heads[i] and heads[i].format and plain(heads[i].format):gsub(":$", "") or nil
									local name = plain(sub.label) .. ": " .. (head and head .. " " or "") .. plain(line.label)
									names[#names + 1] = name
									if wanted == name or wanted == "*" then
										control:SetBreakdownData()
										control:SetBreakdownData(cell)
										local parts = {}
										for _, sec in ipairs(control.shown and control.sectionList or {}) do
											if sec.type == "TEXT" then
												local lines = {}
												for n, text in ipairs(sec.lines) do lines[n] = plain(text) end
												parts[#parts + 1] = { lines = lines }
											elseif sec.type == "TABLE" then
												parts[#parts + 1] = { label = sec.label and plain(sec.label), rows = table_rows(sec) }
											end
										end
										local totals = {}
										for _, d in ipairs(cell) do
											if d.modName and tab:CheckFlag(d, actor) then
												local store = (d.enemy and actor.enemy.modDB) or (d.cfg and actor.mainSkill.skillModList) or actor.modDB
												local cfg = d.cfg and actor.mainSkill[d.cfg .. "Cfg"] and copyTable(actor.mainSkill[d.cfg .. "Cfg"], true) or {}
												cfg.source, cfg.ignoreSourceInCheckConditions, cfg.actor = d.modSource, true, d.actor
												for _, stat in ipairs(type(d.modName) == "table" and d.modName or { d.modName }) do
													for _, kind in ipairs(d.modType and { d.modType } or { "BASE", "INC", "MORE" }) do
														if kind == "BASE" or kind == "INC" or kind == "MORE" then
															totals[#totals + 1] = { label = d.label and plain(d.label), stat = stat, kind = kind, total = store:Combine(kind, cfg, stat) }
														end
													end
												end
											end
										end
										found[#found + 1] = { name = name, shown = plain(section:FormatStr(cell.format, actor, cell)), parts = parts, totals = totals }
										control:SetBreakdownData()
									end
								end
							end
						end
					end
				end
			end
		end
	end)
	tab.input.skill_number, tab.input.misc_buffMode, tab.input.showMinion = kept[1], kept[2], kept[3]
	if group then group.mainActiveSkillCalcs = kept[4] end
	tab:BuildOutput()
	rebase()
	if not ok then error(err, 0) end
	return { ok = true, names = names, found = found }
end

local function item_text(c)
	local raw
	if c.unique then
		for name, item in pairs(main.uniqueDB.list) do
			if item.title and item.title:lower() == c.unique:lower() then raw = item:BuildRaw() break end
		end
		if not raw then error("no unique called " .. c.unique, 0) end
		if c.roll then raw = raw:gsub("{range:[%d.]+}", "{range:" .. c.roll .. "}") end
	else
		local base
		for _, b in pairs(data.itemBases) do if b.name == c.base then base = b break end end
		if not base then error("no item base called " .. tostring(c.base), 0) end
		local lines = { "Rarity: " .. (c.rarity or "RARE"), c.name or "New Item", c.base, "Item Level: " .. (c.level or 82) }
		local implicits = {}
		for line in (base.implicit or ""):gmatch("[^\n]+") do implicits[#implicits + 1] = "{range:" .. (c.roll or 0.5) .. "}" .. line end
		lines[#lines + 1] = "Implicits: " .. #implicits
		for _, line in ipairs(implicits) do lines[#lines + 1] = line end
		for _, line in ipairs(c.mods or {}) do lines[#lines + 1] = line end
		raw = table.concat(lines, "\n")
	end
	local item = new("Item"):Item(raw)
	if not item.base then error("PoB doesn't understand the item " .. (c.unique or c.base), 0) end
	if item.base.quality then item.quality = c.quality or 20 end
	if c.corrupted then item.corrupted = true end
	if c.runes and #c.runes > 0 then
		item.sockets, item.runes = {}, {}
		for i, name in ipairs(c.runes) do
			if not data.itemMods.Runes[name] then name = name:gsub("ö", "o") end   -- PoB writes Legacy of Mjölner without the dots
			if not data.itemMods.Runes[name] then error("no rune or soul core called " .. name, 0) end
			item.sockets[i], item.runes[i] = { group = 0 }, name
		end
		item.itemSocketCount = #c.runes
		item:UpdateRunes()
		if #item.runeModLines == 0 then error("nothing in " .. table.concat(c.runes, ", ") .. " works on " .. item.name, 0) end
	end
	item:BuildAndParseRaw()
	local unread = {}
	for _, list in ipairs({ item.implicitModLines, item.explicitModLines }) do
		for _, line in ipairs(list) do if line.extra then unread[#unread + 1] = line.line end end
	end
	return { ok = true, raw = item:BuildRaw(), unread = unread }
end

local function radius_mods()
	local found = {}
	for _, key in ipairs({ "Jewel", "Desecrated" }) do
		for id, mod in pairs(data.itemMods[key]) do
			if id:find("JewelRadius") or id:find("RadiusJewel") then
				local lines = {}
				for i, line in ipairs(mod) do lines[i] = line end
				found[id] = table.concat(lines, "\n")
			end
		end
	end
	return { ok = true, mods = found }
end

-- The item text c.raw with these runes in its sockets instead, uniques too: what each gives is worked out as PoB does it for that item.
local function socket_item(c)
	local item = new("Item"):Item(c.raw)
	if not item.base then error("item text not understood: " .. tostring(c.raw):sub(1, 80), 0) end
	item.sockets, item.runes = {}, {}
	for i, name in ipairs(c.runes) do
		if name ~= "None" and not data.itemMods.Runes[name] then error("no rune or soul core called " .. name, 0) end
		item.sockets[i], item.runes[i] = { group = 0 }, name
	end
	item.itemSocketCount = #c.runes
	item:UpdateRunes()
	local fresh = {}
	for i, line in ipairs(item.runeModLines) do fresh[i] = line.line end
	item:BuildAndParseRaw()
	return { ok = true, raw = item:BuildRaw(), lines = fresh }
end

-- One loadout in the in-game planner's own format, from PoB's exporter. Things its file leaves out are added:
-- the level each item needs, and skill gems that share a group with the one PoB shows (a gem socketed in a meta gem).
-- granted: skills an item or passive gives and nothing is socketed in, so there is no gem to show.
local function planner(name)
	local export = LoadModule("Modules/BuildExportPoE2")
	for _, loadout in ipairs(export.GetLoadouts(build)) do
		if loadout.name == name or loadout.fileName == name then
			local _, set, items = export.ResolveSelection(build, loadout)
			-- The exporter names each group by its selected skill, which can be a support's own (Dark Consequences): select the first real gem.
			local before = {}
			for _, group in ipairs(set.socketGroupList) do
				before[group] = { group.mainActiveSkill, group.displaySkillList }
				local at, pick = 0, nil
				for _, gem in ipairs(group.gemList) do
					for index, effect in ipairs(gem.enabled and gem.gemData and gem.gemData.grantedEffectList or {}) do
						if not effect.support and not effect.hideFromSideBar and (not effect.hasGlobalEffect or gem["enableGlobal" .. index]) then
							at = at + 1
							if not pick and not gem.gemData.grantedEffect.support then pick = at end
						end
					end
				end
				if pick then group.mainActiveSkill, group.displaySkillList = pick, nil end
			end
			-- A rare the gear search made carries its working name, which says nothing to a player.
			local called = {}
			for _, item in pairs(build.itemsTab.items) do
				if item.rarity == "RARE" and (item.name or ""):match("^Searched, ") then called[item], item.name = item.name, item.name:gsub("^Searched, ", "Rare to craft or buy, ") end
			end
			-- A catalyst goes on after the purchase, so the item is told as it is sold, without it.
			local raised = {}
			for id, item in pairs(build.itemsTab.items) do
				if item.catalyst and (item.catalystQuality or 0) > 0 then
					local plain = new("Item"):Item((item:BuildRaw():gsub("\nCatalyst: [^\n]*", ""):gsub("\nCatalystQuality: [^\n]*", "")))
					plain.name, plain.id, plain.source = item.name, id, item.source
					raised[id], build.itemsTab.items[id] = item, plain
				end
			end
			local ok, plan = pcall(export.BuildTable, build, {}, loadout)
			for id, item in pairs(raised) do build.itemsTab.items[id] = item end
			for item, name in pairs(called) do item.name = name end
			for group, was in pairs(before) do group.mainActiveSkill, group.displaySkillList = was[1], was[2] end
			if not ok then error(plan, 0) end
			for slot, mapping in pairs(data.buildFileInventorySlotMap) do
				local item = items[slot] and build.itemsTab.items[items[slot].selItemId]
				for _, entry in ipairs(item and plan.inventory_slots or {}) do
					if entry.inventory_id == mapping.id and entry.slot_x == mapping.slot_x then
						entry.needs = item.requirements and item.requirements.level or 0
						-- A level the game's own text gives counts as it is. PoB writes the base's level where it was told none, so that one says nothing.
						local said = tonumber((item.raw or ""):match("LevelReq: (%d+)") or (item.raw or ""):match("Requires:? Level (%d+)"))
						entry.level_said = said ~= nil and said > (item.base and item.base.req and item.base.req.level or 0)
						entry.charms = item.charmLimit
						entry.rarity, entry.item_level, entry.raw = item.rarity, item.itemLevel, item:BuildRaw()
						local runes = {}
						for _, rune in ipairs(item.runes or {}) do if rune ~= "None" then table.insert(runes, rune) end end
						if runes[1] then
							entry.additional_text = ("%s\n\n<rgb(184, 218, 241)>{In its sockets: %s}"):format(entry.additional_text or "", table.concat(runes, ", "))
						end
						if raised[items[slot].selItemId] then
							entry.additional_text = ("%s\n\n<rgb(184, 218, 241)>{Then use %s Catalysts on it, to %d%% quality}"):format(entry.additional_text or "", (item:BuildRaw():match("Catalyst: ([^\n]+)")), item.catalystQuality)
						end
					end
				end
			end
			local inside, granted, given = {}, {}, {}
			for _, group in ipairs(set.socketGroupList) do
				local gems, supported = {}, false
				for _, gem in ipairs(group.enabled ~= false and group.gemList or {}) do
					if gem.enabled ~= false and gem.gemData and gem.gemData.grantedEffect.support then supported = true end
					if gem.enabled ~= false and gem.gemData and not gem.gemData.grantedEffect.support then gems[#gems + 1] = gem.gemData end
				end
				if group.source and gems[1] then
					local id = tonumber(group.source:match("^Tree:(%d+)"))
					local node = id and build.spec.nodes[id]
					given[#given + 1] = { id = gems[1].gameId, node = id, by = node and node.dn or group.slot or "an item" }
				end
				if group.source and #gems == 1 and not supported then granted[#granted + 1] = gems[1].gameId end
				if #gems > 1 then
					for _, gem in ipairs(gems) do inside[#inside + 1] = { id = gem.gameId, name = gem.name, group = gems[1].gameId, holder = gems[1].name } end
				end
			end
			return { ok = true, plan = plan, inside = inside, granted = granted, given = given }
		end
	end
	error("no loadout " .. tostring(name), 0)
end

-- The skill gems of each socket group of a loadout, in its order: supports are left out. holds: a meta gem, which the others go inside.
local function gem_groups(name)
	local export = LoadModule("Modules/BuildExportPoE2")
	for _, loadout in ipairs(export.GetLoadouts(build)) do
		if loadout.name == name or loadout.fileName == name then
			local groups = {}
			local _, set = export.ResolveSelection(build, loadout)
			for _, group in ipairs(set.socketGroupList) do
				local gems = {}
				for _, gem in ipairs(group.enabled ~= false and group.gemList or {}) do
					local data = gem.enabled ~= false and gem.gemData
					if data and not data.grantedEffect.support then
						local levels = {}
						for n = 1, math.min(#(data.grantedEffect.levels or {}), 20) do levels[n] = data.grantedEffect.levels[n].levelRequirement or 0 end
						gems[#gems + 1] = { id = data.gameId, name = data.name, holds = data.tags and data.tags.meta or false, tier = data.Tier or 0, levels = levels }
					end
				end
				if gems[1] then groups[#groups + 1] = { label = group.label or "", gems = gems } end
			end
			return { ok = true, groups = groups }
		end
	end
	error("no loadout " .. tostring(name), 0)
end

-- An item's text as PoB understands it (its runes' lines come from their names), and the skills it grants by PoB's exact id: two gems
-- can share a name (Byrnabas's Storm Caster). only: there is no gem of that name to socket, so the item is the one way to have it.
local function read_item(raw)
	local item, rows = parse_item(raw), {}
	for i, skill in ipairs(item.grantedSkills or {}) do
		local effect = data.skills[skill.skillId]
		local gem = effect and data.gems[data.gemForSkill[effect]]
		local name, only = gem and gem.name or effect and effect.name or skill.skillId, true
		for _, other in pairs(data.gems) do
			local own = other.name == name and other.grantedEffect
			if own and not own.fromItem and not own.fromTree then only = false end
		end
		rows[i] = { id = skill.skillId, name = name, level = skill.level, only = only }
	end
	local lines = {}
	for _, kind in ipairs({ "enchant", "rune", "implicit", "explicit" }) do
		for _, line in ipairs(item[kind .. "ModLines"] or {}) do
			lines[#lines + 1] = { kind = kind, text = line.range and itemLib.applyRange(line.line, line.range, line.valueScalar) or line.line, read = not line.extra }
		end
	end
	return { ok = true, raw = item:BuildRaw(), skills = rows, lines = lines, rarity = item.rarity, name = item.title or item.name }
end

-- A weapon's own damage as the game shows it on the item: {type = {least, most}} and attacks a second. Empty for anything else.
local function weapon_damage(raw)
	local own, found = (parse_item(raw).weaponData or {})[1], {}
	if not own or not own.AttackRate then return { ok = true, damage = found } end
	for _, kind in ipairs({ "Physical", "Fire", "Cold", "Lightning", "Chaos" }) do
		if (own[kind .. "Max"] or 0) > 0 then found[kind] = { own[kind .. "Min"], own[kind .. "Max"] } end
	end
	return { ok = true, damage = found, attacks = own.AttackRate }
end

-- With a socket's path in POE2_POB_WAITS this process never answers: it waits with PoB started, and gives every caller a copy of
-- itself (fork), which takes milliseconds where a start takes seconds. It ends when nobody has called for POE2_POB_IDLE seconds.
-- Linux only: tools/pob_headless.py starts it, and starts PoB the plain way elsewhere.
local waits = os.getenv("POE2_POB_WAITS")
local C
local function system()   -- what the system itself offers for that, on Linux
	local ffi = require("ffi")
	if C then return ffi end
	ffi.cdef[[
		struct sockaddr_un { unsigned short sun_family; char sun_path[108]; };
		struct pollfd { int fd; short events; short revents; };
		int socket(int, int, int); int bind(int, const struct sockaddr_un *, unsigned int); int listen(int, int);
		int accept(int, void *, void *); int connect(int, const struct sockaddr_un *, unsigned int); int poll(struct pollfd *, unsigned long, int); int fork(void); int dup2(int, int);
		int close(int); int getpid(void); int unlink(const char *); int rename(const char *, const char *); void (*signal(int, void (*)(int)))(int); void _exit(int);
	]]
	C = ffi.C
	return ffi
end
if waits and waits ~= "" then
	local ffi = system()
	local address = ffi.new("struct sockaddr_un", { sun_family = 1 })
	ffi.copy(address.sun_path, waits .. ".new")
	local door = C.socket(1, 1, 0)
	if door < 0 or C.bind(door, address, ffi.sizeof(address)) ~= 0 or C.listen(door, 128) ~= 0 then os.exit(1) end
	C.signal(17, ffi.cast("void (*)(int)", 1)) -- children that end leave nothing behind
	io.flush() -- or every copy would say again what PoB said while it started
	collectgarbage() collectgarbage()
	C.rename(waits .. ".new", waits) -- only now can anyone find it, so nobody meets a door that isn't open
	local watch, idle = ffi.new("struct pollfd[1]"), (tonumber(os.getenv("POE2_POB_IDLE")) or 600) * 1000
	while true do
		watch[0].fd, watch[0].events = door, 1
		local got = C.poll(watch, 1, idle)
		if got == 0 then C.unlink(waits) os.exit(0) end
		local caller = got > 0 and C.accept(door, nil, nil) or -1
		if caller >= 0 then
			local child = C.fork()
			if child == 0 then
				C.signal(17, nil)
				for fd = 0, 2 do C.dup2(caller, fd) end
				C.close(caller) C.close(door)
				out({ pid = C.getpid() })
				break
			end
			C.close(caller)
		end
	end
end

-- A copy of this PoB with its build open, which calls at the socket with this path. Returns true in the PoB that was asked.
local function twin(path)
	local ffi = system()
	io.flush()
	local child = C.fork()
	if child < 0 then error("no copy could be made", 0) end
	if child > 0 then return true end
	local address = ffi.new("struct sockaddr_un", { sun_family = 1 })
	ffi.copy(address.sun_path, path)
	local caller = C.socket(1, 1, 0)
	if caller < 0 or C.connect(caller, address, ffi.sizeof(address)) ~= 0 then C._exit(1) end
	for fd = 0, 2 do C.dup2(caller, fd) end
	C.close(caller)
	out({ pid = C.getpid() })
end

-- Builds and loadouts opened one after another leave their old ones in memory: 1.4 GB after 120, and Lua only clears up at twice what is in
-- use. Clearing at 600 MB, after the answer has gone out, keeps it near 650 MB and costs no time that could be measured.
local function tidy() if collectgarbage("count") > 600000 then collectgarbage() end end

for line in io.lines() do
	local ok, err = pcall(function()
		local c = json.decode(line)
		if not c then return out({ error = "bad json" }) end
		if c.cmd == "load" then
			local f = assert(io.open(c.path, "rb"))
			local x = f:read("*a") f:close()
			opened = nil
			load_file(x, c.name or "build")
			rebase()
			local alloc = {}
			for id in pairs(build.spec.allocNodes) do alloc[#alloc + 1] = id end
			table.sort(alloc)
			out({ ok = true, context = context(), alloc = alloc, base = base })
			tidy()
		elseif c.cmd == "eval" then
			if not calc then return out({ error = "no build loaded" }) end
			local override = { addNodes = with_picks(nodeset(c.add), c.picks), removeNodes = nodeset(c.remove), weaponSet = c.weapon_set }
			out({ ok = true, m = metrics(calc(override), override) })
		elseif c.cmd == "watch" then
			watched = {}
			for _, name in ipairs(c.names or {}) do watched[name] = true end
			fighters = c.fighters or {}
			out({ ok = true })
		elseif c.cmd == "item_text" then
			out(item_text(c))
		elseif c.cmd == "radius_mods" then
			out(radius_mods())
		elseif c.cmd == "read_item" then
			out(read_item(c.raw))
		elseif c.cmd == "weapon_damage" then
			out(weapon_damage(c.raw))
		elseif c.cmd == "socket_item" then
			out(socket_item(c))
		elseif not calc and c.cmd ~= "quit" then
			out({ error = "no build loaded" })
		elseif c.cmd == "loadout" then
			local loadout = build:GetLoadoutByName(c.name)
			if not loadout or not loadout.specId then return out({ error = "no loadout " .. tostring(c.name) }) end
			show_again()
			activate(loadout)
			if c.level then build.characterLevel = c.level build.configTab:BuildModList() end
			build.calcsTab:BuildOutput()
			out({ ok = true, base = rebase(), context = context() })
			tidy()
		elseif c.cmd == "twin" then
			if twin(c.path) then out({ ok = true }) end
		elseif c.cmd == "saved_form" then
			out(saved_form())
		elseif c.cmd == "describe" then
			local groups, items, flasks, db = {}, {}, {}, build.calcsTab.mainEnv.player.modDB
			for i, g in ipairs(build.skillsTab.socketGroupList) do
				local gems = {}
				for j, gem in ipairs(g.gemList) do
					gems[j] = { name = gem.nameSpec, level = gem.level, quality = gem.quality, enabled = gem.enabled,
						support = gem.gemData and gem.gemData.grantedEffect.support or false }
				end
				groups[i] = { index = i, slot = g.slot, source = g.source, label = g.label, enabled = g.enabled,
					full_dps = g.includeInFullDPS or false, main = i == build.mainSocketGroup, gems = gems }
			end
			for name, slot in pairs(build.itemsTab.slots) do
				local item = build.itemsTab.items[slot.selItemId]
				if item then items[name] = item:BuildRaw() end
				local f = item and item.flaskData
				if f and f.manaBase and f.manaBase > 0 then -- its own modifiers and those of the character
					flasks[name] = { mana = f.manaBase * calcLib.mod(db, nil, "FlaskManaRecovery"), seconds = f.duration / calcLib.mod(db, nil, "FlaskRecoveryRate", "FlaskManaRecoveryRate"),
						per_use = f.chargesUsed, charges = f.chargesMax, instant = f.instantPerc / 100 }
				end
			end
			out({ ok = true, groups = groups, items = items, flasks = flasks })
		elseif c.cmd == "text" then
			out({ ok = true, text = build:SaveDB("build") })
		elseif c.cmd == "view" then
			out(view())
		elseif c.cmd == "skill_use" then
			out(skill_use())
		elseif c.cmd == "gem_text" then
			local o = build.calcsTab.mainOutput
			out({ ok = true, groups = gem_text(), maximum = { Power = num(o.PowerChargesMax), Frenzy = num(o.FrenzyChargesMax), Endurance = num(o.EnduranceChargesMax) } })
		elseif c.cmd == "tree" then
			out(tree())
		elseif c.cmd == "inert" then
			out(inert(c.part, c.of, c.ids))
		elseif c.cmd == "costs" then
			out(costs(c.part, c.of))
		elseif c.cmd == "parts" then
			out(parts(c.names, c.every))
		elseif c.cmd == "ailments" then
			out(ailments(c.names, c.inputs, c.threshold))
		elseif c.cmd == "explain" then
			out(explain(c.name))
		elseif c.cmd == "show" then
			show(c.name)
			out({ ok = true, base = base, context = context() })
		elseif c.cmd == "settings" then
			out({ ok = true, settings = settings(c.all) })
		elseif c.cmd == "energy" then
			out(energy())
		elseif c.cmd == "unread" then
			out({ ok = true, lines = unread() })
		elseif c.cmd == "conditions" then
			out(conditions())
		elseif c.cmd == "with_settings" then
			local m, each = with_settings(c.inputs, c.defaults, c.without, c.adds, c.remove)
			out({ ok = true, m = m, each = each })
		elseif c.cmd == "mark_crit" then
			out(mark_crit())
		elseif c.cmd == "counts" then
			out(counts())
		elseif c.cmd == "loadouts" then
			out({ ok = true, names = loadouts() })
		elseif c.cmd == "swap" then
			local main, back = main_now(), places()
			local revert, rebuild = change(c)
			local okc, r = pcall(function()
				if rebuild then
					if not rebuild_with(main) then error("this takes the main skill " .. main.name .. " out of the build", 0) end
					if not (c.add or c.remove) then return metrics(build.calcsTab.mainOutput) end
				end
				local override = { addNodes = nodeset(c.add), removeNodes = nodeset(c.remove) }
				return metrics(calc(override), override)
			end)
			revert()
			if rebuild then rebuild_with(main) back() rebase() end
			if not okc then error(r, 0) end
			out({ ok = true, m = r, rebuilt = rebuild })
		elseif c.cmd == "apply" then
			local main, revert = main_now(), change(c)
			if not rebuild_with(main) then
				revert()
				rebuild_with(main)
				rebase()
				error("this takes the main skill " .. main.name .. " out of the build", 0)
			end
			out({ ok = true, base = rebase() })
		elseif c.cmd == "planner" then
			out(planner(c.name))
		elseif c.cmd == "gem_groups" then
			out(gem_groups(c.name))
		elseif c.cmd == "quit" then
			out({ ok = true }) os.exit(0)
		else
			out({ error = "unknown cmd " .. tostring(c.cmd) })
		end
	end)
	if not ok then out({ error = tostring(err) }) end
end
