-- The wide look of tools/tree_search.py: whole passive trees tried on plain numbers, no PoB (see tools/tree_rough.py).
-- Run by tree_rough.py with LuaJIT; reads one model from standard input, answers with a line for each tree it keeps.
local read = io.read
local function num() return read("*n") end

local n, dims, points, any, seconds, seed, heat, apart, keepers =
	num(), num(), num(), num(), num(), num(), num(), num(), num()
local ehp_weight, half = num(), num()
local REST, EHP, ACCURACY, CRIT, MULTI, SPEED, FIRST = 1, 2, 3, 4, 5, 6, 7   -- as in tree_rough.py, counted from 1
local LEAST, FAR = 0.02, 14
local exp, log, random, floor, ceil, max, min, clock = math.exp, math.log, math.random, math.floor, math.ceil, math.max, math.min, os.clock

local sums = {}
for k = 1, dims do sums[k] = num() end
local least, costs, attribute, counted = {}, {}, {}, {}   -- for places FIRST and up; a counted one is scored like damage
for k = FIRST, dims do
	least[k], costs[k] = num(), num()
	local kind = num()
	attribute[k], counted[k] = kind == 1, kind == 2
	if counted[k] then least[k] = -math.huge end
end
local lives = {}
for i = 1, num() do lives[i] = { log(num()), num() } end

-- everything about a passive in flat arrays: neighbours first
local first, near = {}, {}
for i = 1, n do
	first[i] = #near + 1
	for _ = 1, num() do near[#near + 1] = num() end
end
first[n + 1] = #near + 1
local effects = {}
for k = 1, dims do effects[k] = {} for i = 1, n do effects[k][i] = 0 end end
local extra, fresh, keep, keeps = {}, {}, {}, {}
for i = 1, n do
	extra[i], fresh[i], keep[i] = num(), num() == 1, num() == 1
	if keep[i] then keeps[#keeps + 1] = i end
	for _ = 1, num() do local k = num() effects[k][i] = num() end
end
local function read_tree()
	local t, size = {}, num()
	for i = 1, n do t[i] = false end
	for _ = 1, size do t[num()] = true end
	return t, size
end
local given, given_size = read_tree()
math.randomseed(seed)

local total, members = {}, {}
local function dps(t)
	local accuracy = max(t[ACCURACY], 0)
	local hit = half > 0 and min(1, 1.25 * accuracy / (accuracy + half)) or 1
	return max(LEAST, t[REST] * max(t[SPEED], LEAST) * hit * (1 + min(max(t[CRIT], 0), 1) * hit * max(t[MULTI] - 1, 0)))
end
local function totals(tree)
	local size = 0
	for i = 2, n do if tree[i] then size = size + 1 members[size] = i end end
	for k = 1, dims do
		local sum, e = sums[k], effects[k]
		for x = 1, size do sum = sum + e[members[x]] end
		total[k] = sum
	end
	return size
end
local function score(tree)
	local size = totals(tree)
	local life = log(max(total[EHP], LEAST))
	local out, spare = 100 * log(dps(total)) + 100 * ehp_weight * life, 0
	for x = 1, size do
		out = out + extra[members[x]]
		if fresh[members[x]] then spare = spare + any end
	end
	for _, l in ipairs(lives) do out = out - 100 * l[2] * max(0, l[1] - life) end
	for k = FIRST, dims do
		if counted[k] then out = out + 100 * costs[k] * log(max(total[k], LEAST)) end
		local lack = least[k] - total[k]
		if lack > 0 then
			if attribute[k] then
				lack = any * ceil(lack / any - 1e-9)
				local used = min(spare, lack)
				spare, lack = spare - used, lack - used
			end
			out = out - costs[k] * lack
		end
	end
	return out
end

-- The part of a tree that hangs together with the start; returns it and its size.
local queue, seen, stamp = {}, {}, 0
for i = 1, n do seen[i] = 0 end
local function joined(tree)
	stamp = stamp + 1
	seen[1], queue[1] = stamp, 1
	local head, tail = 1, 1
	while head <= tail do
		local u = queue[head]
		head = head + 1
		for x = first[u], first[u + 1] - 1 do
			local v = near[x]
			if tree[v] and seen[v] ~= stamp then
				seen[v] = stamp
				tail = tail + 1
				queue[tail] = v
			end
		end
	end
	local out = {}
	for i = 1, n do out[i] = seen[i] == stamp end
	out[1] = false
	return out, tail - 1
end

-- Spend the points left on the best ways, by worths drawn anew each time so that different trees come out.
local shaken, shake, worth, came, gain, layer = {}, {}, {}, {}, {}, {}
for i = 1, n do came[i], gain[i], layer[i] = 0, 0, 0 end
local FARS = { 4, 6, 9, FAR }
local round = 0
local active = {}  -- the passives that do anything, per place
for k = 1, dims do
	active[k] = {}
	for i = 2, n do if effects[k][i] ~= 0 then active[k][#active[k] + 1] = i end end
end
local discount = {}
for d = 1, points + 1 do discount[d] = 1 / d ^ 0.9 end

local function fill(tree, size, noise)
	local spread, luck, far = noise, {}, FARS[random(4)]
	for k = 1, dims do luck[k] = k >= FIRST and random() ^ 3 or 1 + spread * (2 * random() - 1) end
	local life_too = random() ^ 2   -- now and then life counts for more than it scores: a way to other trees
	for i = 2, n do shake[i] = 1 + noise * (2 * random() - 1) end
	totals(tree)
	while size < points do
		-- What a little more of each place is worth to the tree as it now is.
		local now = dps(total)
		for k = 1, dims do
			local w
			if k == EHP then
				local e = max(total[EHP], LEAST)
				w = ehp_weight + life_too
				for _, l in ipairs(lives) do if l[1] > log(e) then w = w + l[2] end end
				w = 100 * w / e
			elseif k < FIRST then
				local step, was = max(1e-4, 0.03 * math.abs(total[k])), total[k]
				total[k] = was + step
				w = 100 * log(dps(total) / now) / step
				total[k] = was
			elseif counted[k] then
				w = 100 * costs[k] / max(total[k], LEAST)
			else
				w = total[k] < least[k] and costs[k] * (attribute[k] and 0.3 or 1) or costs[k]
			end
			worth[k] = w * luck[k]
			if k >= FIRST and total[k] < least[k] then worth[k] = w end
		end
		for i = 1, n do shaken[i] = extra[i] end
		for k = 1, dims do
			local w, e, list = worth[k], effects[k], active[k]
			if w ~= 0 then for x = 1, #list do local i = list[x] shaken[i] = shaken[i] + w * e[i] end end
		end
		for i = 2, n do if shaken[i] ~= 0 then shaken[i] = shaken[i] * shake[i] end end
		local lost = false
		for x = 1, #keeps do if not tree[keeps[x]] then lost = true break end end
		round = round + 1
		local edge, count = queue, 1
		edge[1], came[1], gain[1], layer[1] = 1, 0, 0, round * 1000
		for i = 2, n do
			if tree[i] then
				count = count + 1
				edge[count], came[i], gain[i], layer[i] = i, 0, 0, round * 1000
			end
		end
		local head, best, goal = 1, 0, 0
		local depth_most = lost and points or min(far, points - size)
		for depth = 1, depth_most do
			local tail, mark = count, round * 1000 + depth
			while head <= tail do
				local u = edge[head]
				head = head + 1
				local so_far = gain[u]
				for x = first[u], first[u + 1] - 1 do
					local v = near[x]
					local l = layer[v]
					if l < round * 1000 then
						count = count + 1
						edge[count], came[v], gain[v], layer[v] = v, u, so_far + shaken[v], mark
					elseif l == mark and so_far + shaken[v] > gain[v] then
						came[v], gain[v] = u, so_far + shaken[v]
					end
				end
			end
			if count == tail then break end
			for x = tail + 1, count do
				local v = edge[x]
				if lost then
					if keep[v] then goal = v break end
				elseif gain[v] > 0 then
					local g = gain[v] * discount[depth] * (1 + noise * (random() - 0.5))
					if g > best then best, goal = g, v end
				end
			end
			if lost and goal ~= 0 then break end
		end
		if goal == 0 or (not lost and best <= 1e-7) then return size end
		while goal ~= 0 and goal ~= 1 and not tree[goal] do
			tree[goal] = true
			size = size + 1
			for k = 1, dims do total[k] = total[k] + effects[k][goal] end
			goal = came[goal]
		end
	end
	return size
end

local function copy(t) local c = {} for i = 1, n do c[i] = t[i] end return c end
local function apart_from(a, b)
	local d = 0
	for i = 2, n do if a[i] ~= b[i] then d = d + 1 end end
	return d
end

-- The trees worth showing PoB: the best, and the best that really differ from it and from each other.
local kept = {}
local function offer(tree, got)
	if #kept == keepers and got <= kept[#kept].score then return end
	for _, k in ipairs(kept) do
		if k.score >= got and apart_from(k.tree, tree) < apart then return end
	end
	local rest = {}
	for _, k in ipairs(kept) do if k.score >= got or apart_from(k.tree, tree) >= apart then rest[#rest + 1] = k end end
	rest[#rest + 1] = { score = got, tree = copy(tree) }
	table.sort(rest, function(a, b) return a.score > b.score end)
	rest[keepers + 1] = nil
	kept = rest
end

local began, tried = clock(), 0
local here, size = copy(given), given_size
if size == 0 then size = fill(here, 0, 0.15) end
local now = score(here)
local top = now
local missing = false
local function whole(t) for _, i in ipairs(keeps) do if not t[i] then return false end end return true end
if whole(here) and size <= points then offer(here, now) else now, top = -math.huge, -math.huge end
while true do
	local gone = (clock() - began) / seconds
	if gone >= 1 then break end
	local warmth = heat * 0.02 ^ gone
	local taken = {}
	for i = 2, n do if here[i] and not keep[i] then taken[#taken + 1] = i end end
	if #taken == 0 then break end
	local cut = copy(here)
	if random() < 0.2 then   -- everything around one passive
		stamp = stamp + 1
		local around = { taken[random(#taken)] }
		seen[around[1]] = stamp
		local from, till = 1, 1
		for _ = 1, random(2, 8) do
			for x = from, till do
				local u = around[x]
				if not keep[u] then cut[u] = false end
				for y = first[u], first[u + 1] - 1 do
					local v = near[y]
					if seen[v] ~= stamp then seen[v] = stamp around[#around + 1] = v end
				end
			end
			from, till = till + 1, #around
		end
	else
		for _ = 1, min(#taken, 1 + floor(random() * random() * 7)) do cut[taken[random(#taken)]] = false end
	end
	local trial, count = joined(cut)
	count = fill(trial, count, random() < 0.5 and 0.15 or 0.6)
	tried = tried + 1
	if count <= points and whole(trial) then
		local got = score(trial)
		if got > now or random() < exp((got - now) / warmth) then
			here, now = trial, got
			if got > top then top = got end
		end
		if #kept < keepers or got > kept[#kept].score then offer(trial, got) end
	end
end
print(tried)
for _, k in ipairs(kept) do
	local ids = {}
	for i = 2, n do if k.tree[i] then ids[#ids + 1] = i end end
	print(k.score .. " " .. table.concat(ids, " "))
end
