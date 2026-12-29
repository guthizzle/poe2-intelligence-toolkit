-- The wide look of tools/tree_search.py: whole passive trees tried on plain numbers, no PoB (see tools/tree_rough.py).
-- Run by tree_rough.py with LuaJIT; reads one model from standard input, answers with a line for each tree it keeps.
local read = io.read
local function num() return read("*n") end

local n, dims, points, any, seconds, seed, heat, apart, keepers =
	num(), num(), num(), num(), num(), num(), num(), num(), num()
local ehp_weight, half = num(), num()
local REST, EHP, ACCURACY, CRIT, MULTI, SPEED, APARTLY, FIRST = 1, 2, 3, 4, 5, 6, 7, 8   -- as in tree_rough.py, counted from 1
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
local extra, fresh, keep, keeps, may_end = {}, {}, {}, {}, {}   -- may_end: a branch may end there
for i = 1, n do
	extra[i], fresh[i], keep[i], may_end[i] = num(), num() == 1, num() == 1, num() == 1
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


local ffi = require("ffi")
local function ints(size) return ffi.new("int32_t[?]", size + 2) end
local function floats(size) return ffi.new("double[?]", size + 2) end

-- Only what can matter to a tree: no dead ends that do nothing, and none a branch may not end on.
local dead, ways = {}, {}
for i = 1, n do ways[i] = first[i + 1] - first[i] end
do
	local idle, stack = {}, {}
	for i = 2, n do
		idle[i] = not keep[i] and not fresh[i] and extra[i] <= 0
		if idle[i] then for k = 1, dims do if effects[k][i] ~= 0 then idle[i] = false break end end end
		idle[i] = idle[i] or not may_end[i]
		if idle[i] and ways[i] <= 1 then stack[#stack + 1] = i end
	end
	while #stack > 0 do
		local u = table.remove(stack)
		if not dead[u] then
			dead[u] = true
			for x = first[u], first[u + 1] - 1 do
				local v = near[x]
				ways[v] = ways[v] - 1
				if idle[v] and ways[v] <= 1 and not dead[v] then stack[#stack + 1] = v end
			end
		end
	end
end
local from, to = ints(n + 1), ints(#near)
do
	local c = 0
	for i = 1, n do
		from[i] = c
		if not dead[i] then for x = first[i], first[i + 1] - 1 do local v = near[x] if v ~= 1 and not dead[v] then to[c] = v c = c + 1 end end end
	end
	from[n + 1] = c
end
local e_from, e_place, e_much = ints(n + 1), nil, nil
do
	local p, m = {}, {}
	for i = 1, n do
		e_from[i] = #p
		for k = 1, dims do if effects[k][i] ~= 0 then p[#p + 1], m[#m + 1] = k, effects[k][i] end end
	end
	e_from[n + 1] = #p
	e_place, e_much = ints(#p), floats(#p)
	for x = 1, #p do e_place[x - 1], e_much[x - 1] = p[x], m[x] end
end
local own, new, must, ends, at_start = floats(n), ints(n), ints(n), ints(n), ints(n)
for i = 1, n do own[i], new[i], must[i], ends[i] = extra[i], fresh[i] and 1 or 0, keep[i] and 1 or 0, may_end[i] and 1 or 0 end
for x = from[1], from[2] - 1 do at_start[to[x]] = 1 end

-- The tree at hand: its passives in a list, and its sums.
local has, list, spot, size = ints(n), ints(n), ints(n), 0
local total, side, spare_passives = floats(dims), 0, 0
for k = 1, dims do total[k] = sums[k] end
local function put(i)
	has[i], size = 1, size + 1
	list[size], spot[i] = i, size
	for x = e_from[i], e_from[i + 1] - 1 do local k = e_place[x] total[k] = total[k] + e_much[x] end
	side, spare_passives = side + own[i], spare_passives + new[i]
end
local function drop(i)
	local last = list[size]
	list[spot[i]], spot[last] = last, spot[i]
	has[i], size = 0, size - 1
	for x = e_from[i], e_from[i + 1] - 1 do local k = e_place[x] total[k] = total[k] - e_much[x] end
	side, spare_passives = side - own[i], spare_passives - new[i]
end
local function dps()
	local accuracy = max(total[ACCURACY], 0)
	local hit = half > 0 and min(1, 1.25 * accuracy / (accuracy + half)) or 1
	return max(LEAST, total[REST] * max(total[APARTLY], LEAST) * max(total[SPEED], LEAST) * hit * (1 + min(max(total[CRIT], 0), 1) * hit * max(total[MULTI] - 1, 0)))
end
local function score()
	local life = log(max(total[EHP], LEAST))
	local out, spare = 100 * log(dps()) + 100 * ehp_weight * life + side, any * spare_passives
	for x = 1, #lives do out = out - 100 * lives[x][2] * max(0, lives[x][1] - life) end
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

-- What a little more of each place is worth to the tree as it now is, and with that what a passive is worth.
local worth, room, new_worth = floats(dims), floats(dims), 0
local mood = floats(n)
for i = 1, n do mood[i] = 1 end
local function weigh()
	local now = dps()
	for k = 1, FIRST - 1 do
		if k == EHP then
			local e = max(total[EHP], LEAST)
			local w = ehp_weight
			for x = 1, #lives do if lives[x][1] > log(e) then w = w + lives[x][2] end end
			worth[k] = 100 * w / e
		else
			local was = total[k]
			local step = max(1e-4, 0.03 * math.abs(was))
			total[k] = was + step
			worth[k] = 100 * log(dps() / now) / step
			total[k] = was
		end
	end
	local spare = any * spare_passives
	new_worth = 0
	for k = FIRST, dims do
		if counted[k] then worth[k] = 100 * costs[k] / max(total[k], LEAST)
		else
			room[k] = total[k] - least[k]
			if attribute[k] and room[k] < 0 then
				local used = min(spare, -room[k])
				spare = spare - used
				room[k] = room[k] + used
				if room[k] < -1e-9 then new_worth = any * costs[k] end
			end
		end
	end
end
local function gives(i)
	local v = own[i] + new[i] * new_worth
	for x = e_from[i], e_from[i + 1] - 1 do
		local k, e = e_place[x], e_much[x]
		if k < FIRST or counted[k] then v = v + worth[k] * e
		else v = v + costs[k] * (min(0, room[k] + e) - min(0, room[k])) end
	end
	return v
end
local function takes(i)   -- what the tree loses without it
	local v = own[i]
	for x = e_from[i], e_from[i + 1] - 1 do
		local k, e = e_place[x], e_much[x]
		if k < FIRST or counted[k] then v = v + worth[k] * e
		else v = v + costs[k] * (min(0, room[k]) - min(0, room[k] - e)) end
	end
	return v
end

-- Taking v from `before` joins two parts of the tree: the passives between them then lead somewhere.
local function closes_ring(v, before)
	for x = from[v], from[v + 1] - 1 do if to[x] ~= before and has[to[x]] == 1 then return true end end
	return false
end
-- Give back what leads nowhere, end by end: a branch ends on a passive it may end on, never on the way to one.
local heap = ints(n)
local function peel()
	local count = 0
	for x = 1, size do if ends[list[x]] == 0 then count = count + 1 heap[count] = list[x] end end
	while count > 0 do
		local u = heap[count]
		count = count - 1
		if has[u] == 1 then
			local ways_on, next_one = at_start[u], 0
			for x = from[u], from[u + 1] - 1 do if has[to[x]] == 1 then ways_on, next_one = ways_on + 1, to[x] end end
			if ways_on <= 1 then
				drop(u)
				if next_one > 0 and ends[next_one] == 0 then count = count + 1 heap[count] = next_one end
			end
		end
	end
end

-- Spend points until the tree has `most`: each time on the way of at most `far` passives that gives most for its length.
-- A higher power likes short ways, noise and the moods bring luck in, so that different trees come out.
local queue, came, gain, layer, seen, under, stamp = ints(n), ints(n), floats(n), ints(n), ints(n), ints(n), 0
local discount = floats(points + 90)
local function fill(most, far, noise, power)
	for d = 1, points + 80 do discount[d] = d ^ -power end
	while size < most do
		weigh()
		stamp = stamp + 1
		local count = 1
		queue[1], seen[1], gain[1], layer[1] = 1, stamp, 0, 0
		for x = 1, size do local i = list[x] count = count + 1 queue[count], seen[i], gain[i], layer[i] = i, stamp, 0, 0 end
		local lost = 0
		for x = 1, #keeps do if has[keeps[x]] == 0 then lost = lost + 1 end end
		local head, best, goal, second, next_best = 1, 1e-7, 0, 0, 1e-7
		for depth = 1, lost > 0 and points or min(far, most - size) do
			local tail = count
			while head <= tail do
				local u = queue[head]
				head = head + 1
				local so_far = gain[u]
				for x = from[u], from[u + 1] - 1 do
					local v = to[x]
					if seen[v] ~= stamp then
						count = count + 1
						queue[count], seen[v], layer[v], came[v] = v, stamp, depth, u
						under[v] = 0
						gain[v] = so_far
					elseif layer[v] == depth and so_far > gain[v] then
						came[v], gain[v] = u, so_far
					end
				end
			end
			if count == tail then break end
			for x = tail + 1, count do
				local v = queue[x]
				local g = gives(v)
				if g ~= 0 then g = g * mood[v] end
				gain[v] = gain[v] + g
				if lost > 0 then
					if must[v] == 1 then goal = v break end
				elseif gain[v] > 0 and (ends[v] == 1 and g > 0 or closes_ring(v, came[v])) then
					local w = gain[v] * discount[depth] * (1 + noise * (random() - 0.5))
					if w > best then second, next_best, best, goal = goal, best, w, v elseif w > next_best then second, next_best = v, w end
				end
			end
			if lost > 0 and goal ~= 0 then break end
		end
		if goal == 0 then return end
		while goal > 1 and has[goal] == 0 do put(goal) goal = came[goal] end
		-- the runner-up too, where it fits and leaves the tree at another place: no need to look all over again for it
		if second > 1 and lost == 0 and has[second] == 0 and layer[second] <= most - size and next_best > 0.5 * best then
			local v = second
			while has[v] == 0 and v > 1 do v = came[v] end
			if v == 1 or layer[v] == 0 then
				while second > 1 and has[second] == 0 do put(second) second = came[second] end
			end
		end
	end
end

-- What still hangs together with the start stays; false when a passive to keep would go.
local function join()
	stamp = stamp + 1
	queue[1], seen[1] = 1, stamp
	local head, tail = 1, 1
	while head <= tail do
		local u = queue[head]
		head = head + 1
		for x = from[u], from[u + 1] - 1 do
			local v = to[x]
			if has[v] == 1 and seen[v] ~= stamp then
				seen[v], came[v] = stamp, u
				tail = tail + 1
				queue[tail] = v
			end
		end
	end
	if tail - 1 < size then
		for x = size, 1, -1 do local i = list[x] if seen[i] ~= stamp then drop(i) end end
	end
	return tail
end
-- Give back the branches worth least for their points, with some luck, until the tree has at most `most`.
local function trim(most, luck)
	while size > most do
		weigh()
		local tail = join()
		for x = 1, tail do local i = queue[x] gain[i], under[i] = i > 1 and takes(i) or 0, must[i] == 1 and 100000 or 1 end
		for x = tail, 2, -1 do
			local i = queue[x]
			local p = came[i]
			gain[p], under[p] = gain[p] + gain[i], under[p] + under[i]
		end
		local best, pick, most_under = 1e300, 0, size - most + 4
		for x = 2, tail do
			local i = queue[x]
			if under[i] <= most_under then
				local g = gain[i] / under[i] + luck * (random() - 0.5)
				if g < best then best, pick = g, i end
			end
		end
		if pick == 0 then return false end
		drop(pick)
		-- a passive with another way to the start stays: join looks for it
		if under[pick] > 1 then join() end
		peel()
	end
	return true
end

-- The trees worth showing PoB: the best, and the best that differ from it and from each other.
local kept = {}
local function apart_from(a, b)
	local d = 0
	for i = 2, n do if a[i] ~= b[i] then d = d + 1 end end
	return d
end
local function photo() local c = ints(n) ffi.copy(c, has, 4 * (n + 1)) return c end
local function offer(got)
	if #kept == keepers and got <= kept[#kept].score + 1e-9 then return end
	for _, k in ipairs(kept) do if k.score >= got and apart_from(k.tree, has) < apart then return end end
	local rest = {}
	for _, k in ipairs(kept) do if k.score >= got or apart_from(k.tree, has) >= apart then rest[#rest + 1] = k end end
	rest[#rest + 1] = { score = got, tree = photo() }
	table.sort(rest, function(a, b) return a.score > b.score end)
	rest[keepers + 1] = nil
	kept = rest
end
local function whole() for x = 1, #keeps do if has[keeps[x]] == 0 then return false end end return size <= points end

-- The tree at hand, to go back to after a change that is not kept.
local back, back_size = ints(n), 0
local function remember() back_size = size ffi.copy(back, list, 4 * (size + 1)) end
local function restore()
	stamp = stamp + 1
	for x = 1, back_size do seen[back[x]] = stamp end
	for x = size, 1, -1 do local i = list[x] if seen[i] ~= stamp then drop(i) end end
	for x = 1, back_size do local i = back[x] if has[i] == 0 then put(i) end end
end

local began, tried = clock(), 0
local pool = {}   -- the best tree of each short walk
local function recall(tree)
	for x = size, 1, -1 do local i = list[x] if tree[i] == 0 then drop(i) end end
	for i = 2, n do if tree[i] == 1 and has[i] == 0 then put(i) end end
end
local FARS = { 4, 6, 9, 14, 20 }   -- how far from the tree one change may look
-- Walk on from the tree at hand until a share of the time is over: worse trees are taken now and then, less often as it cools.
local function walk(till, warm)
	local now = score()
	if whole() then offer(now) else now = -math.huge end
	local from_time = (clock() - began) / seconds
	local gone, top, best = from_time, now, photo()
	while size > #keeps or tried == 0 do
		tried = tried + 1
		if tried % 16 == 0 then
			gone = (clock() - began) / seconds
			if gone >= till then break end
		end
		if tried % 40 == 0 then
			local noise = random() * 0.6
			for i = 1, n do mood[i] = 1 + noise * (2 * random() - 1) end
			-- sums drift by rounding: count them anew
			for k = 1, dims do total[k] = sums[k] end
			side, spare_passives = 0, 0
			for x = 1, size do
				local i = list[x]
				for y = e_from[i], e_from[i + 1] - 1 do total[e_place[y]] = total[e_place[y]] + e_much[y] end
				side, spare_passives = side + own[i], spare_passives + new[i]
			end
		end
		local warmth = warm * 0.02 ^ ((gone - from_time) / (till - from_time))
		remember()
		local how, fine, power = random(), true, 0.6 + 0.5 * random()
		local far, noise = FARS[random(5)], random() < 0.5 and 0.3 or 1.5
		if #pool > 1 and random() < 0.05 then   -- all of two trees, less the weakest branches
			local other = pool[random(#pool)].tree
			for i = 2, n do if other[i] == 1 and has[i] == 0 then put(i) end end
			fine = trim(points, random() < 0.5 and 0 or random())
		elseif how < 0.25 then
			fine = trim(size - min(size - #keeps, random(2, random() < 0.2 and 30 or 12)), random() < 0.3 and 0 or 2 * random())
		elseif how < 0.75 then   -- first more than fits, then the weakest goes
			fill(size + random(4, random() < 0.5 and 16 or 40), 24, 1.5, power)
			fine = trim(points, random())
		elseif how < 0.8 then
			local around, level = list[random(size)], random(2, 8)
			stamp = stamp + 1
			queue[1], seen[around], layer[around] = around, stamp, 0
			local head, tail = 1, 1
			while head <= tail do
				local u = queue[head]
				head = head + 1
				if layer[u] < level then
					for x = from[u], from[u + 1] - 1 do
						local v = to[x]
						if seen[v] ~= stamp then seen[v], layer[v] = stamp, layer[u] + 1 tail = tail + 1 queue[tail] = v end
					end
				end
			end
			for x = 1, tail do local u = queue[x] if has[u] == 1 and must[u] == 0 then drop(u) end end
			join()
			peel()
		else
			for _ = 1, 1 + floor(random() * random() * 7) do if size > 0 then local u = list[random(size)] if must[u] == 0 then drop(u) end end end
			join()
			peel()
		end
		if fine then fill(points, far, noise, power) end
		local got = fine and whole() and score() or -math.huge
		if got > now or (got > -math.huge and random() < exp((got - now) / warmth)) then
			now = got
			if got > top then top, best = got, photo() end
			if #kept < keepers or got > kept[#kept].score then offer(got) end
		else restore() end
	end
	return top, best
end

for i = 2, n do if given[i] then put(i) end end
join()
peel()
-- several short walks, then a long one from the best of them, which may take over parts of the others
local walks, share = 6, 0.5
for w = 1, walks do
	if given_size == 0 then
		for x = size, 1, -1 do drop(list[x]) end
		local noise = random()
		for i = 1, n do mood[i] = 1 + noise * (2 * random() - 1) end
		fill(points, FAR, 0.5, 0.9)
	elseif w > 1 then recall(pool[1].tree) end
	local top, best = walk(share * w / walks, heat)
	pool[w] = { score = top, tree = best }
end
table.sort(pool, function(a, b) return a.score > b.score end)
recall(pool[1].tree)
walk(1, heat / 2)
print(tried)
for _, k in ipairs(kept) do
	local ids = {}
	for i = 2, n do if k.tree[i] == 1 then ids[#ids + 1] = i end end
	print(k.score .. " " .. table.concat(ids, " "))
end
