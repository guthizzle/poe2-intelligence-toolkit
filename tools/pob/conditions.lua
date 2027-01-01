-- What every line of the game waits for and what it makes true, as Path of Building reads it. Run by tools/conditions_build.py with LuaJIT from PoB's
-- src/ folder; no build is needed. Standard input: one JSON object {"lines": [text, ...]}. Answer, one line "@@ <json>":
--   options: PoB's yes-or-no settings [{var, label, tip, sets: ["player:Surrounded"]}]
--   lines:   for each text [{needs, not, makes, names}] or false where PoB can't read it
--   gems:    for each gem its stats that wait for something or make it true, [{gem, stat, value, needs, not, makes, names}]
-- needs / not / makes are "player:<condition>" or "enemy:<condition>"; names are PoB's own names of what the line changes.
io.stdout:setvbuf("full")
dofile("HeadlessWrapper.lua")
local json = require("dkjson")
local asked = json.decode(io.read("*l"))

local function add(list, seen, x) if not seen[x] then seen[x] = true list[#list + 1] = x end end

-- who: whose numbers a modifier changes. A tag without an actor speaks of that one, one with "enemy" of the other side.
local function look(mod, who, row, seen)
	if type(mod) ~= "table" or not mod.name then return end
	local made = mod.name:match("^Condition:(.+)")
	if made and mod.value ~= false then add(row.makes, seen, who .. ":" .. made) end
	add(row.names, seen, (who == "enemy" and "enemy " or "") .. mod.name)
	for _, tag in ipairs(mod) do
		if type(tag) == "table" and (tag.type == "Condition" or tag.type == "ActorCondition") then
			local of = tag.actor == "enemy" and (who == "enemy" and "player" or "enemy") or who
			for _, var in ipairs(tag.varList or { tag.var }) do add(tag.neg and row["not"] or row.needs, seen, (tag.neg and "not " or "") .. of .. ":" .. tostring(var)) end
		end
	end
	if type(mod.value) == "table" and mod.value.mod then look(mod.value.mod, mod.name == "EnemyModifier" and "enemy" or mod.name == "MinionModifier" and "minion" or who, row, seen) end
end

local function row_of(mods)
	local row, seen = { needs = {}, ["not"] = {}, makes = {}, names = {} }, {}
	for _, mod in ipairs(mods) do look(mod, "player", row, seen) end
	return row
end

local out = { options = {}, lines = {}, gems = {} }
for _, option in ipairs(LoadModule("Modules/ConfigOptions")) do
	if option.var and option.type == "check" and option.apply then
		local mine, theirs, sets = new("ModList"):ModList(), new("ModList"):ModList(), {}
		if pcall(option.apply, true, mine, theirs, build) then
			for who, list in pairs({ player = mine, enemy = theirs }) do
				for _, mod in ipairs(list) do
					local name = mod.name:match("^Condition:(.+)")
					if name then sets[#sets + 1] = who .. ":" .. name end
				end
			end
		end
		if sets[1] then
			table.sort(sets)
			out.options[#out.options + 1] = { var = option.var, label = StripEscapes(option.label or ""), tip = type(option.tooltip) == "string" and StripEscapes(option.tooltip) or "", sets = sets }
		end
	end
end
for i, line in ipairs(asked.lines) do
	local ok, mods, extra = pcall(modLib.parseMod, line)
	out.lines[i] = ok and mods and not extra and row_of(mods) or false
end
for id, gem in pairs(data.gems) do
	for _, effect in ipairs({ gem.grantedEffect, unpack(gem.additionalGrantedEffects or {}) }) do
		for _, set in ipairs(effect.statSets or {}) do
			local stats = {}
			for _, stat in ipairs(set.constantStats or {}) do stats[stat[1]] = stat[2] end
			for _, stat in ipairs(set.stats or {}) do if stats[stat] == nil then stats[stat] = false end end
			local level = set.levels and (set.levels[20] or set.levels[1]) or {}
			for i, stat in ipairs(set.stats or {}) do if stats[stat] == false and type(level[i]) == "number" then stats[stat] = level[i] end end
			for stat, value in pairs(stats) do
				local map, mods = set.statMap[stat], {}
				for _, m in ipairs(map or {}) do if m.name then mods[#mods + 1] = m else for _, x in ipairs(m) do mods[#mods + 1] = x end end end
				if mods[1] then
					local row = row_of(mods)
					if row.needs[1] or row["not"][1] or row.makes[1] then
						row.gem, row.effect, row.stat, row.value = gem.name, effect.id, stat, value or nil
						out.gems[#out.gems + 1] = row
					end
				end
			end
		end
	end
end
io.write("@@ ", json.encode(out), "\n")
