// The route finder's engine for tools/route_finder.py. It invents routes: from an item it tries every material and omen the game has, sees where each can
// lead, and works out which one pays best at every point, when to sell, and what to do after a miss. The rules of the game are sim.js; no price and no page here.
// Answers one line of JSON with another (DO, at the end). A place ("state") is an item with only what matters kept: each line's class, which one is locked, made by a
// bone or crafted, and which has the lowest level. The first item seen at a place stands for all of them there.
"use strict";
const fs = require("fs"), path = require("path"), S = require("./sim.js");
// The same dice for the same seed, so that a run can be repeated.
const dice = seed => () => { seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
const SIDES = ["prefix", "suffix"], chance = dice(11);
let P, base, cost, all, marks, finish, ilvl, runes, guide;
const about = { classes: {}, goals: [], wanted: new Set(), blocked: new Map() }, { changes, used, holes, classOf, finished, totals, reached, shuts, keyOf, looks, signOf, rolls } = require("./app/keys.js")(S, about);

// Every use worth trying here, one for each class of line where a choice of line matters.
function actions(item) { const out = [], r = item.rarity, hidden = item.mods.some(m => m.hidden), push = (use, omens = [], marks) => { const names = [use, ...omens].filter(n => n !== "Reveal"); if (names.some(n => cost[n] == null)) return; const act = { use, omens, ...(marks ? { marks } : {}) }; if (!S.why(P, item, act)) out.push({ act, cost: names.reduce((t, n) => t + cost[n], 0) + cost[use] * ((marks?.length || 1) - 1) }); };
  if (hidden) return [{ act: { use: "Reveal", omens: [] }, cost: 0 }];
  const graded = o => [o, "Greater " + o, "Perfect " + o], sided = w => [`Omen of Sinistral ${w}`, `Omen of Dextral ${w}`];
  if (r === "normal") graded("Orb of Transmutation").forEach(u => push(u)); if (r !== "rare") push("Orb of Alchemy");
  for (const n of runes) if (!used(item).includes(n) && !(P.opens[n] && item.opens?.length)) push(n);
  if (r === "magic") { graded("Orb of Augmentation").forEach(u => push(u)); graded("Regal Orb").forEach(u => [[], ...sided("Coronation").map(o => [o])].forEach(o => push(u, o))); push("Orb of Annulment"); sided("Annulment").forEach(o => push("Orb of Annulment", [o])); }
  if (r === "rare") { const both = SIDES.every(s => S.open(item, s));
    graded("Exalted Orb").forEach(u => { push(u); if (both) sided("Exaltation").forEach(o => push(u, [o])); if (SIDES.reduce((n, s) => n + Math.max(S.left(item, s), 0), 0) > 1) push(u, ["Omen of Greater Exaltation"]); }); // with one place open it adds one line all the same
    graded("Chaos Orb").forEach(u => { push(u); [...sided("Erasure"), "Omen of Whittling"].forEach(o => push(u, [o])); });
    push("Orb of Annulment"); [...sided("Annulment"), "Omen of Light"].forEach(o => push("Orb of Annulment", [o])); push("Fracturing Orb");
    const bones = Object.keys(S.PARTS).filter(p => S.PARTS[p](item.kind)).flatMap(p => [`Preserved ${p}`, `Ancient ${p}`]).filter(b => cost[b] != null);
    for (const b of bones) for (const side of [null, ...(both || !SIDES.some(s => S.open(item, s)) ? sided("Necromancy") : [])]) for (const lord of [null, ...(S.omensFor(b, P, item).filter(o => S.LORDS[o]))]) for (const echo of [false, true]) push(b, [side, lord, echo ? "Omen of Abyssal Echoes" : null].filter(Boolean));
    for (const f of Object.keys(S.FORGE)) if (S.forgeFits(f, item.kind)) { const seen = new Set(); item.mods.forEach((m, i) => { const k = m.side + classOf(m) + shuts(m); if (!m.locked && !seen.has(k) && (classOf(m) === "x" || !item.mods.some(o => o.side === m.side && !o.locked && !o.hidden && classOf(o) === "x"))) { seen.add(k); push(f, [], [i]); } });   // never a line that counts while a worthless one is beside it
      for (const s of SIDES) { const l = item.mods.map((m, i) => i).filter(i => { const m = item.mods[i]; return m.side === s && !m.locked && !m.hidden && classOf(m) === "x"; }); if (l.length > 1) push(f, [], l.slice(0, 2));
        const two = new Set(); if (l.length === 1) item.mods.forEach((m, i) => { const k = classOf(m); if (m.side === s && !m.locked && !m.hidden && k !== "x" && !two.has(k)) { two.add(k); push(f, [], [l[0], i]); } }); } }   /* or the worthless one and a weak one that keeps a higher one of its kind out */   /* two worthless lines in one go: an item with a locked line can't be marked again */ }
  if (r !== "normal") for (const e of all) push(e); if (r === "rare") for (const e of all) sided("Crystallisation").forEach(o => { if (S.omensFor(e, P, item).includes(o)) push(e, [o]); });
  return out; }

const clean = item => ({ ...item, mods: item.mods.map(m => ({ ...m })) });
const show = (key, item) => { const own = (item.runes || []).filter(r => changes(r.name)), full = finished(item), bare = { ...item, runes: own };
  return { key, rarity: item.rarity, ready: !item.mods.some(m => m.hidden || S.pending(m)), taken: item.mods.filter(m => m.hidden || S.pending(m)).map(m => m.side), lines: item.mods.filter(m => !m.hidden && !S.pending(m)).map(m => [m.text, m.side, m.made, !!m.locked, classOf(m)]), dps: [S.damage(full, 0), S.damage(full, 1)], def: S.defence(full), bare: { dps: [S.damage(bare, 0), S.damage(bare, 1)], def: S.defence(bare) }, ...(about.goals.length ? { totals: totals(full) } : {}), runes: own.map(r => r.name), sockets: holes(item), odd: item.mods.filter(m => m.guess).length }; };

// Time by the processor, so that other jobs on the machine don't cut a search short.
const clock = () => { const u = process.cpuUsage(); return (u.user + u.system) / 1000; };
const SHOWN = 3, PRICED = 7000; // examples kept of a place: its price is their average, as lines of one class still differ
const places = new Map(); // key -> { item, reach, moves: null | [{ act, cost, to: [[key, p]] } | { act, cost, sets, how, echo }] }: the places a reveal offers together, and how often
function visit(key, item, reach, queue) { let x = places.get(key); if (x) { x.met++; if (x.more.length < SHOWN - 1) x.more.push(item); else if (chance() < SHOWN / x.met) x.more[Math.floor(chance() * x.more.length)] = item; }
  if (!x) { places.set(key, x = { item: clean(item), reach, moves: null, more: [], met: 1 }); queue.push(key); } else if (reach > x.reach) { x.reach = reach; if (!x.moves) queue.push(key); } }
/* What a reveal offers, counted over SHOWS of them: { some: [lines of one kind, up to SHOWN examples], sets: [[which kinds came together, how often]] }. A loop lives off a chance
   of one in fifty: from a hundred reveals a plan would pick the place that happened to look best. Places where the same can come share one count. */
const SHOWS = 40000, FEW = 300, RARE = 1 / 40000; let shows = new Map();
function reveals(item, many = SHOWS) { const h = item.mods.find(m => m.hidden), bare = { ...item, mods: item.mods.filter(m => m !== h) }, low = S.lowest(bare)[0]?.level ?? 99, key = [h.side, h.floor, h.lord, item.ilvl, (item.opens || []).join(), low, [...S.taken(bare)].sort(), many].join("|"); if (shows.has(key)) return shows.get(key);
  const rng = dice(7), kind = new Map(), some = [], sets = new Map(), of = new Map(), tell = m => { let i = of.get(m); if (i != null && some[i].length >= SHOWN) return i; const o = S.line(m, rng, "abyss"); if (i == null) { const c = classOf(o) + shuts(o) + (o.level < low ? "-" : ""); i = kind.get(c); if (i == null) { kind.set(c, i = some.length); some.push([]); } of.set(m, i); }
      if (some[i].length < SHOWN) some[i].push(o); return i; }, draw = S.offers(P, item, rng);
  for (let n = 0; n < FEW; n++) draw().forEach(tell);   // examples of what comes often
  const worked = S.threes(P, item, tell); if (worked) { const often = worked.filter(x => x[1] > RARE), all = often.reduce((t, x) => t + x[1], 0); const found = { some, sets: often.map(([l, p]) => [l, p / all]) }; shows.set(key, found); return found; }
  for (let n = 0; n < many; n++) { const got = draw(); if (!got.length) break; let k = 0; for (const i of got.map(tell).sort((a, b) => a - b)) k = k * 4096 + i + 1; const x = sets.get(k); if (x) x[1]++; else sets.set(k, [k, 1]); }
  const found = { some, sets: [...sets.values()].map(([k, n]) => { const l = []; for (; k > 0; k = Math.floor(k / 4096)) l.unshift(k % 4096 - 1); return [[...new Set(l)], n / many]; }) }; shows.set(key, found); return found; }
// What a reveal offers as the places it leads to: threes that lead to the same places are one.
function joined(sets, to) { const by = new Map(); for (const [l, p] of sets) { const s = [...new Set(l.map(i => to[i]))].sort(), k = s.join("\n"), x = by.get(k); if (x) x[1] += p; else by.set(k, [s, p]); } const all = [...by.values()]; return { sets: all.map(x => x[0]), how: all.map(x => x[1]) }; }
function open(place, queue) { const { item, reach } = place, rng = dice(7); place.moves = [];
  for (const { act, cost: c } of actions(item)) { const dim = reach * Math.exp(-c / 40);
    if (act.use === "Reveal") { const echo = !!item.mods.find(m => m.hidden).echo, { sets: came, some } = reveals(item), to = some.map(l => { const next = l.map(o => S.choose(item, o)), k = keyOf(next[0]); for (const x of next) visit(k, x, dim * 0.2, queue); return k; });
      place.moves.push({ act, cost: c, ...joined(came, to), echo }); continue; }
    const ends = S.ends(P, item, act, rng, 400), to = new Map();
    for (const e of ends) { const k = keyOf(e.item), t = to.get(k); if (!t) to.set(k, { p: e.p, top: e.p, item: e.item }); else { t.p += e.p; if (rng() < e.p / t.p) t.item = e.item; } }
    if (to.size === 1 && to.has(keyOf(item)) || !to.size) continue;
    for (const [k, t] of to) visit(k, t.item, dim * Math.sqrt(t.p), queue);
    place.moves.push({ act, cost: c, to: [...to].map(([k, t]) => [k, t.p]) }); } }

/* Opens a place, and with it the bones waiting there that could show a line that counts. A reveal leaves nothing to choose, and until it is looked at a loop of bones promises nothing. */
const hopeful = item => { const h = item.mods.find(m => m.hidden); if (!h || h.echo || h.lord) return false; const bare = { ...item, mods: item.mods.filter(m => m !== h) }, taken = S.taken(bare); return P.mods.some(m => m.side === h.side && classOf(m) !== "x" && (m.src === "roll" || m.src === "abyss" || item.opens?.includes(m.src)) && !m.groups.some(g => taken.has(g))); };
function unveil(place) { open(place, queue); for (const m of place.moves) for (const [k] of m.to || []) { const x = places.get(k); if (!x.moves && (x.hopeful ??= hopeful(x.item))) open(x, queue); } }

let queue = [], told = new Set();
// The new places worth a price: those likeliest to be met. The rest count as worth nothing.
const fresh = () => [...places].filter(([k]) => !told.has(k)).sort((a, b) => b[1].reach - a[1].reach).slice(0, PRICED).flatMap(([k, x]) => { told.add(k); return [x.item, ...x.more].map(i => show(k, i)); });
/* What a start can be made into by forgemarks and a Fracturing Orb, where the long loops live: one side's worthless lines locked but for one place, or one good line
   locked. Looked at from the first moment, as so many other uses lead elsewhere that they would be found too late; how to get there the search still has to find. */
const SEED = 0.4; let seeded = new Map(), turn = 0; // start: its locked variants
function seeds(item) { const keys = item.rarity !== "rare" || item.opens?.length ? [] : runes.filter(n => P.opens[n] && P.mods.some(m => m.src === P.opens[n] && classOf(m) !== "x")).map(n => ({ use: n, omens: [] })).filter(a => !S.why(P, item, a));   // the rune a wanted line needs is in, too
  return [item, ...keys.map(a => S.use(P, item, a).item)].flatMap((x, n) => [...(n ? [x] : []), ...locks(x)]); }
function locks(item) { if (item.rarity !== "rare") return []; const lock = pick => ({ ...item, mods: item.mods.map(m => pick.includes(m) ? { ...m, locked: true } : m) }), junk = s => S.on(item, s).filter(m => classOf(m) === "x" && m.made === "roll");
  const sides = SIDES.map(s => junk(s).slice(0, 2)).filter(l => l.length), good = item.mods.filter(m => classOf(m) !== "x" && !m.hidden && !m.locked && m.made === "roll");
  return [...sides.map(lock), ...(sides.length > 1 ? [lock(sides.flat())] : []), ...good.flatMap(m => [lock([m]), ...sides.map(l => lock([m, ...l]))])]; }
function explore({ starts, most, seconds = 60 }) { queue = []; told = new Set(); places.clear(); worth = null; const from = starts.map(s => { const item = build(s), k = keyOf(item); visit(k, item, 1, queue); return k; }); seeded = new Map(); if (guide !== 1) starts.forEach((s, i) => seeded.set(from[i], seeds(build(s)).map(item => { const k = keyOf(item); visit(k, item, SEED, queue); return k; }))); return { from, ...grow({ most, seconds }) }; }
// How much sooner a place is opened for the good lines it has: `guide` times for each.
const near = item => guide === 1 ? 1 : guide ** new Set(item.mods.filter(m => !m.hidden && !S.pending(m)).map(classOf).filter(c => c !== "x")).size;
const pull = k => { const x = places.get(k); return x.reach * (x.near ||= near(x.item)); };
/* Opens the places met most, best first: every use there and where it leads. What stays shut can only be sold, so a plan never counts on what wasn't looked at. */
function grow({ most, seconds = 60 }) { const end = clock() + seconds * 1000; let opened = 0; queue = [...new Set(queue)].filter(k => !places.get(k).moves);
  while (queue.length && opened < most && clock() < end) { let best = 0; for (let i = 1; i < queue.length; i++) if (pull(queue[i]) > pull(queue[best])) best = i; const [k] = queue.splice(best, 1), x = places.get(k); if (x.moves) continue; open(x, queue); opened++; }
  return { opened, places: places.size, items: fresh() }; }
function build(s) { let item = { ...S.blank(base, s.ilvl || ilvl, s.rarity), sockets: Math.max(s.sockets || 0, (s.runes || []).length) }; for (const n of s.runes || []) if (P.runes[n]) item = S.use(P, item, { use: n, omens: [], over: false }).item; for (const l of s.lines || []) item.mods.push(l.hidden ? { side: l.side, made: "abyss", hidden: true, text: "Unrevealed line", groups: [], level: null, floor: 0 } : S.worded(P, l.text, l.side, l.made || "roll", l.locked ? { locked: true } : {})); if (s.lines) item.mods = item.mods.map(m => ({ ...m })); if (item.kind === "Jewel" && item.mods.some(m => m.made === "abyss")) item.unstable = true; return item; }

/* The value of every place, and the best thing to do there. sell: what the item brings now. dear: a coin spent counts for so much more, for a purse that can't take
   bad luck. A step is taken only when it beats selling by a little, so that noise in the prices doesn't keep a craft going. */
let worth, choice;
let handling = 0.003; const SURE = 40; // a use costs a little time too, in divines, or a plan would click for hours to save nothing; real items each step is looked at with
/* Where a move leads: the average of what it does to the place's example and to the first SURE real items that came there in play. Items of one place differ in their worthless lines, and those
   decide what can still land. Each counts with all its exact chances, never with the one line it happened to get: a single lucky hit made 4.8% of a line that comes 0.5% of the time (2027-01-01). */
function real(m) { if (!m.n) return m.to; const to = new Map(m.to); for (const [k, n] of m.seen) to.set(k, (to.get(k) || 0) + n); return [...to].filter(([k]) => places.has(k)).map(([k, w]) => [k, w / (1 + m.n)]); }
const saw = (m, to) => { m.seen ||= new Map(); for (const [k, p] of to) m.seen.set(k, (m.seen.get(k) || 0) + p); m.n = (m.n || 0) + 1; }, full = m => (m.n || 0) >= SURE;
const leadsTo = (item, act) => S.ends(P, item, act, dice(7), 200).map(e => { const k = keyOf(e.item); if (!places.has(k)) visit(k, e.item, 10 * e.p, queue); return [k, e.p]; });
function settle(sell, last, dear = 0, least = 0.02) { const keys = [...places.keys()], at = new Map(keys.map((k, i) => [k, i])), base_ = Float64Array.from(keys, k => sell(k) || 0), v = base_.map((x, i) => Math.max(x, last?.get(keys[i]) || 0)), pick = new Int32Array(keys.length).fill(-1);
  // It goes on from the last answer. That one may be too high, but every use costs at least `handling`, so what isn't earned sinks by more than the 0.001 that would end this.
  // Every use as numbers in one long row, as this is gone through hundreds of times: a loop of fifty misses to a hit settles slowly.
  const rows = []; keys.forEach((k, i) => { const moves = places.get(k).moves; if (moves?.length) rows.push([i, moves.map(m => { const pay = m.cost * (1 + dear) + handling; if (m.sets) return { pay, echo: m.echo, one: new Float64Array(m.sets.length), odds: m.how, sets: m.sets.map(l => Int32Array.from(l, x => at.get(x))) };
    const to = real(m).map(([x, p]) => [at.get(x), p]), away = to.filter(([x]) => x !== i); return { pay, away: 1 - (to.find(([x]) => x === i)?.[1] || 0), where: Int32Array.from(away, x => x[0]), how: Float64Array.from(away, x => x[1]) }; })]); });
  const score = r => { if (r.sets) { const { sets, one, odds } = r, n = sets.length; let sum = 0; for (let s = 0; s < n; s++) { let b = 0; for (const x of sets[s]) if (v[x] > b) b = v[x]; one[s] = b; sum += b * odds[s]; } const mean = sum; if (!r.echo) return mean - r.pay; sum = 0; for (let s = 0; s < n; s++) sum += Math.max(one[s], mean) * odds[s]; return sum - r.pay; }
    if (r.away < 0.001) return -Infinity; let t = -r.pay; const { where, how } = r; for (let n = 0; n < where.length; n++) t += how[n] * v[where[n]]; return t / r.away; };
  let rounds = 0, moved = 1; for (; rounds < 1200 && moved > 1e-3; rounds++) { moved = 0; for (const [i, l] of rows) { let best = base_[i], b = -1; for (let n = 0; n < l.length; n++) { const s = score(l[n]); if (s > best + (b < 0 ? least : 1e-9)) { best = s; b = n; } } pick[i] = b; const d = Math.abs(best - v[i]); if (d > moved) moved = d; v[i] = best; } if (rounds % 2) rows.reverse(); }
  return { rounds, worth: new Map(keys.map((k, i) => [k, v[i]])), choice: new Map(keys.map((k, i) => [k, pick[i]])) }; }
const won = (k, prize) => prize && (places.get(k).won ??= met(places.get(k).item, prize)) ? prize.brings : 0;   // a finished item, also one nobody priced yet: without this a plan walks past it
/* For a piece somebody keeps, what a finished one counts for falls from round to round. The last answer would then be far too high, and it sinks by only a use's cost at a time:
   a plan walks in circles for thousands of uses, past finished items. No place loses more than the finished one does, so all are lowered by that much. */
let paid = null;
function lowered(prize) { if (!prize?.costing) return; if (worth && paid > prize.brings) worth = new Map([...worth].map(([k, v]) => [k, v - paid + prize.brings])); paid = prize.brings; }
function solve({ sell, starts, prize, dear, least, time, anew }) { sells_ = sell; if (anew) worth = null; if (time) handling = time; lowered(prize); let rounds; ({ rounds, worth, choice } = settle(k => sell[k] ?? won(k, prize), worth, dear, least)); plans.push({ worth, choice });
  return { rounds, plan: plans.length - 1, worth: Object.fromEntries(starts.map(k => [k, worth.get(k)])) }; }
const OTHERS = 4, OFTEN = 0.01; // starts looked at in turn; how often a place is met for it to matter
/* An item is what the aim wants: every line of `must` (codes A0, A1...) and `least` of the `of` after them. */
const met = (item, { must, of, least }) => { if (item.mods.some(m => m.hidden || S.pending(m)) || reached(item).includes("0")) return false; const have = new Set(item.mods.map(m => +(/^A(\d+)/.exec(classOf(m)) || [])[1])); let n = 0; for (let i = 0; i < must + of; i++) if (have.has(i)) n += i >= must; else if (i < must) return false; return n >= least; };
/* What a place nobody opened may be worth on the way to the aim: what a finished item brings, less for each line still missing. Without it two scarce lines in a row were never found: what has the
   first one counted as what it sells for, so no plan went there, nobody looked, and the second one's price was never seen (2027-01-01). */
const MISSING = 0.4, toward = (x, prize) => { if (!prize || x.moves) return 0; if (x.short == null) { const have = new Set(x.item.mods.map(m => +(/^A(\d+)/.exec(classOf(m)) || [])[1])); let must = 0, of = 0; for (let i = 0; i < prize.must + prize.of; i++) if (have.has(i)) i < prize.must ? must++ : of++; x.short = must + of ? prize.must - must + Math.max(0, prize.least - of) : Infinity; } return x.short < Infinity ? prize.brings * MISSING ** x.short : 0; };
const BOLD = 0.3; // of the way to the dearest place: how much better than those like it a place nobody opened may be
/* The locked variants of a start where only one place is left on the side a missing line of the aim comes on: every miss there can go round again. The cheap uses
   lead to so many other places that such a loop is never closed by looking at the cheapest first, so each use there that mostly does one thing is looked at at once. */
function loops(k0, { must }) { let n = 0; for (const k of seeded.get(k0) || []) { const x = places.get(k), item = x.item, have = new Set(item.mods.map(classOf).map(c => c.split(".")[0])), taken = S.taken(item);
    const side = SIDES.find(s => S.on(item, s).filter(m => m.locked).length === S.open(item, s) + S.on(item, s).length - 1 && P.mods.some(m => m.side === s && /^A\d/.test(classOf(m)) && +classOf(m).slice(1).split(".")[0] < must && !have.has(classOf(m).split(".")[0]) && (m.src === "roll" || m.src === "abyss" || item.opens?.includes(m.src)) && !m.groups.some(g => taken.has(g))));
    if (!side) continue; n += around(k); } return n; }
/* Opens what a loop from a place can pass: what each use there mostly does, what a miss mostly is, and what is done with that, as long as no good line is lost. Four uses close a loop of
   a bone, its reveal, an alloy and the next bone. */
const DEEP = 6, ROUND = 120, DEAR = 1.5; // uses looked ahead, places opened for one start, the dearest use a loop can live with
function around(k0) { const kept = x => x.kept ||= new Set(x.item.mods.filter(m => !m.hidden).map(classOf).filter(c => c !== "x")), all = kept(places.get(k0)), far = new Map([[k0, [1, 0]]]), done = new Set(); let n = 0;
  for (;;) { let k = null; for (const [y, [p]] of far) if (!done.has(y) && (k == null || p > far.get(k)[0])) k = y; if (k == null) return n; done.add(k); const [p0, deep] = far.get(k), x = places.get(k); if (!x.moves) { if (n >= ROUND) return n; unveil(x); n++; } if (deep >= DEEP) continue;
    for (const m of x.moves) { if (m.cost > DEAR) continue; let to = m.to || []; if (m.sets) { const by = new Map(); m.sets.forEach((s, i) => { const y = s.find(z => all.size <= kept(places.get(z)).size) || s[0]; by.set(y, (by.get(y) || 0) + m.how[i]); }); to = [...by]; } else if (!to.some(t => t[1] >= 0.5)) continue;
      for (const [y, p] of to) { const q = p0 * p; if (q >= OFTEN && q > (far.get(y)?.[0] || 0) && !done.has(y) && [...all].every(c => kept(places.get(y)).has(c))) far.set(y, [q, deep + 1]); } } } }
/* Looks further where it may pay. A place nobody opened counts as much as the best opened one with the same good lines; what the plan then wants to walk through is
   opened, until it leads through open places only. Without this a loop of four uses is never closed: each of its places alone looks like a miss. */
const core = item => item.rarity[0] + used(item).join() + "|" + SIDES.map(s => S.on(item, s).map(m => [classOf(m), !!m.locked]).filter(([c]) => c !== "x").map(([c, l]) => c + (l ? "!" : "")).sort().join()).join("|");
function dig({ sell, prize, starts, only, costs, dear, seconds = 30, most = 100, wide = 3, batch = 40 }) { lowered(prize); turn += 1; const end = clock() + seconds * 1000, best = new Map(), hope = k => { const x = places.get(k); return x.moves ? sell[k] || 0 : Math.max(sell[k] || 0, bold(best.get(x.core ||= core(x.item)) || 0)); }; let opened = 0, top_ = 0; const bold = x => x && x + BOLD * Math.max(0, top_ - x);
  for (const [k, x] of places) if (x.moves) { const c = x.core ||= core(x.item), w = worth.get(k) || 0; if (w > (best.get(c) || 0)) best.set(c, w); if (w > top_) top_ = w; }
  /* First the places where the plan as it stands ends only because nobody opened them (a miss that could go round again), until there are none, then those a hopeful plan walks through. */
  const new_ = k => sell[k] == null ? won(k, prize) : 0, known = k => sell[k] || new_(k), say = [{ says: known, last: worth }, { says: k => Math.max(hope(k), new_(k), toward(places.get(k), prize)), last: worth }]; let idle = 0, now = 0; if (only && prize) opened = Math.min(loops(only, prize), most / 2);
  for (let n = 0; clock() < end && opened < most && idle < 2; n++) { const w = say[now], s = settle(w.says, w.last, dear), flow = new Map(), top = starts.map((k, i) => [Math.max(s.worth.get(k), ...(seeded.get(k) || []).map(x => s.worth.get(x) / 2)) - costs[i], k]).sort((a, b) => b[0] - a[0]).slice(0, wide).map(x => x[1]); w.last = s.worth;
    if (only) top.splice(0, top.length, only); else for (let i = 0; i < OTHERS; i++) { const k = starts[(OTHERS * turn + i) % starts.length]; if (!top.includes(k)) top.push(k); }   // and some others in turn, so that no start is left out for looking poor at first
    /* the locked variants of the best starts too: a loop found from there is what the starts then lead to */
    for (const k of [...top]) top.push(...seeded.get(k) || []);
    for (const k0 of top) walk(k0, s.worth, s.choice, (k, p) => { const x = places.get(k); if (!x.moves) flow.set(k, (flow.get(k) || 0) + p);
      /* A choice at a reveal whose good lines no opened place has: it counted as what it sells for and was never taken, so nobody looked. A 40% increased Physical Damage was passed over that way for a line worth nothing. */
      const m = x.moves?.[s.choice.get(k) ?? -1]; if (m?.sets) { const odds = new Map(); m.sets.forEach((l, i) => new Set(l).forEach(y => odds.set(y, (odds.get(y) || 0) + m.how[i]))); for (const [y, q] of odds) { const o = places.get(y); if (!o.moves && !best.has(o.core ||= core(o.item))) flow.set(y, (flow.get(y) || 0) + p * q / 2); } } });
    const next = [...flow].filter(x => x[1] >= OFTEN).sort((a, b) => b[1] - a[1]).slice(0, batch); if (next.length) idle = 0; else { idle++; now = 1 - now; continue; } if (now) now = 0;
    for (const [k] of next) { if (clock() > end || opened >= most) break; unveil(places.get(k)); opened++; } }
  return { opened, places: places.size, items: fresh() }; }
/* Follows a plan from a place and tells `each` how often every place is met in a whole craft. What waits at a place goes on once it is SEEN: a loop of a hit in five hundred goes round
   thousands of times, and its hits split into many places. Stopped after 200 uses, and with every small share dropped, whatever comes after such a line was never looked at (2027-01-01). */
const SEEN = 1e-5, TURNS = 3e7;   // the smallest share of a craft that is followed; the sums one walk may take, about a quarter of a second
function walk(k0, worth, choice, each) { const ids = new Map([[k0, 0]]), keys = [k0], wait = [1], met = [0], on = []; let left = TURNS;
  const to = i => on[i] ||= (c => c < 0 ? [[], []] : (l => [l.map(([k]) => { let n = ids.get(k); if (n == null) { ids.set(k, n = keys.length); keys.push(k); wait.push(0); met.push(0); } return n; }), l.map(x => x[1])])(leads(keys[i], c, worth)))(choice.get(keys[i]) ?? -1);
  for (let busy = true; busy && left > 0;) { busy = false; for (let i = 0; i < keys.length; i++) { const p = wait[i]; if (p < SEEN) continue; wait[i] = 0; met[i] += p; const [l, q] = to(i); if (!l.length) continue; busy = true; left -= l.length; for (let n = 0; n < l.length; n++) wait[l[n]] += p * q[n]; } }
  for (let i = 0; i < keys.length; i++) if (met[i] + wait[i] > SEEN) each(keys[i], met[i] + wait[i]); }
const plans = [], take = n => { if (n != null) ({ worth, choice } = plans[n]); };   // every solved plan is kept: the one that played best is used, not the last

/* Plays the plan on real items with fresh dice: every line rolls its own numbers, and every place is looked up again from the item itself. */
let caught = null, counted = new Map();   // items a play ended with, when asked for; how often each place was met in the last look at a plan
const bones = new Map(), BONES = 60; // place -> items with an unrevealed line met there in the last test
const noted = new Map(); // place -> the first item met there in the last test: the plan shows these, as an item found while searching can be one this plan never makes
/* The lines of an item an act's marks go on, found on another item of the same place. */
const onItem = (from, to, act) => { const took = []; for (const i of act.marks || []) { const want = from.mods[i]; took.push(to.mods.findIndex((y, j) => !took.includes(j) && y.side === want.side && classOf(y) === classOf(want) && shuts(y) === shuts(want) && !y.locked)); } return took; };
function play({ start, tries, plan: n_, seed = 1, budget = 1e9, most = 300, learn = false, note = false, from }) { take(n_); const out = [], used = {}; if (note) { noted.clear(); bones.clear(); }
  for (let n = 0; n < tries; n++) { const rng = dice(7919 * (n + 1) + 104729 * seed); let item = from ? clean(from[n % from.length]) : build(start), spent = 0, uses = 0, end = "sold";
    for (;; uses++) { const k = keyOf(item), x = places.get(k), i = choice.get(k) ?? -1; if (learn && (!x || !x.moves && x.reach < 9)) visit(k, item, 10, queue); if (!x) { end = "new"; break; } if (note && !noted.has(k)) noted.set(k, item); if (i < 0) break; if (uses >= most) { end = "long"; break; }
      const m = x.moves[i]; if (spent + m.cost > budget) { end = "budget"; break; } let act = m.act;
      if (act.marks) { const took = onItem(x.item, item, act); if (took.includes(-1)) { if (learn && !full(m)) saw(m, [[k, 1]]); end = "stuck"; break; } act = { ...act, marks: took }; }
      spent += m.cost; const name = [...act.omens, act.use].join(" + ") + (act.marks?.length > 1 ? ` (${act.marks.length} at once)` : ""); used[name] = (used[name] || 0) + 1;
      if (act.use === "Reveal") { if (note) { if (!bones.has(k)) bones.set(k, []); const b = bones.get(k); if (b.length < BONES) b.push(item); } const value = o => worth.get(keyOf(S.choose(item, o))) || 0, best = l => l.reduce((b, o) => value(o) > value(b) ? o : b); let l = S.options(P, item, rng); if (!l.length) { end = "stuck"; break; } let o = best(l);
        if (m.echo) { const mean = m.sets.reduce((t, s, i) => t + m.how[i] * Math.max(...s.map(z => worth.get(z) || 0)), 0); if (value(o) < mean) { l = S.options(P, item, rng); if (l.length) o = best(l); } } item = S.choose(item, o); }
      else { const no = S.why(P, item, act); if (no) { if (learn && !full(m)) saw(m, [[k, 1]]); end = "stuck"; break; } if (learn && !full(m)) saw(m, leadsTo(item, act)); item = S.use(P, item, act, rng).item; if (learn) { const y = keyOf(item); if (!places.has(y)) visit(y, item, 10, queue); } } }
    if (caught) caught.push([keyOf(item), item]); out.push({ spent, uses, end, ...show(keyOf(item), item) }); }
  return { used, out }; }

/* The plan's reveals counted again over many more of them, and what each place then comes to when the plan is followed: at one in a hundred, the count a plan is made from is a tenth off,
   and its rounds and costs would not fit those of the test. */
const MANY = 80000;
/* A step's odds with every result counted, on up to FAIR items met at its place. */
const FAIR = 3;
function exactly(x, m, met_) { const items = [...(met_ ? [met_] : []), x.item, ...x.more].slice(0, FAIR), to = new Map(); let n = 0;
  for (const item of items) { const marks = m.act.marks && onItem(x.item, item, m.act), act = marks ? { ...m.act, marks } : m.act; if (marks?.includes(-1)) continue; const l = S.ends(P, item, act, dice(97), Infinity); if (!l.length) continue; n++; for (const e of l) { const y = keyOf(e.item); visit(y, e.item, 0, []); to.set(y, (to.get(y) || 0) + e.p); } }
  if (n) { m.to = [...to].map(([y, p]) => [y, p / n]); m.n = 0; m.seen = null; } }
function exact(k0) { for (let again = 0; again < 2; again++) { const on = new Set(); walk(k0, worth, choice, k => on.add(k)); for (const k of on) { const x = places.get(k), m = x?.moves?.[choice.get(k) ?? -1]; if (!m?.sets || m.exact) continue;
      const { sets, some } = reveals(x.item, MANY), to = some.map(l => { const next = S.choose(x.item, l[0]), y = keyOf(next); visit(y, next, 0, []); return y; }); Object.assign(m, joined(sets, to)); m.exact = true; } }
  for (let again = 0; again < 2; again++) { const on = new Map(); walk(k0, worth, choice, (k, p) => on.set(k, (on.get(k) || 0) + p)); for (const [k, p] of on) { const x = places.get(k), m = x?.moves?.[choice.get(k) ?? -1]; if (!m || m.sets || m.exact || p < 0.001) continue; m.exact = true; exactly(x, m, noted.get(k)); } }
  const v = new Map(worth), rows = [], on = new Set(); walk(k0, worth, choice, k => on.add(k)); for (const k of on) { const c = choice.get(k) ?? -1; if (c >= 0) rows.push([k, places.get(k).moves[c].cost, leads(k, c)]); }
  for (let n = 0; n < 50000; n++) { let far = 0; for (const [k, pay, to] of rows) { const now = to.reduce((t, [y, p]) => t + p * (v.get(y) || 0), 0) - pay; far = Math.max(far, Math.abs(now - (v.get(k) || 0))); v.set(k, now); } if (far < 1e-6) break; }
  return v; }

/* What anybody sees of a place: its key without the mark of which good line has the lowest level. Two items that look the same get the same step, or nobody could follow the plan; only where
   the Omen of Whittling is used, which takes that line, do they stay apart. */
const WHITTLE = "Omen of Whittling", stepOf = (k, c) => { if (c < 0) return "sell"; const { item, moves } = places.get(k), a = moves[c].act; return [a.use, ...a.omens, ...(a.marks || []).map(i => item.mods[i].side + classOf(item.mods[i]) + (item.mods[i].locked ? "!" : ""))].join("|"); };
function alike(k0) { const met = new Map(), by = new Map(), whittled = new Set(); walk(k0, worth, choice, (k, p) => met.set(k, (met.get(k) || 0) + p));
  for (const k of met.keys()) { const l = looks(k), c = choice.get(k) ?? -1; if (c >= 0 && places.get(k).moves[c].act.omens.includes(WHITTLE)) whittled.add(l); by.set(l, [...(by.get(l) || []), k]); } counted = met; return { met, groups: [...by].filter(([l]) => !whittled.has(l)).map(x => x[1].sort((a, b) => met.get(b) - met.get(a))) }; }
/* A plan with one step for all items that look the same: the one that brings them most together. It is a plan of its own, to be played like the others. */
function plain({ start, plan: n_ }) { take(n_); const k0 = keyOf(build(start)), ends = k => worth.get(k) || 0; choice = new Map(choice);
  for (let turn = 0; turn < 3; turn++) { const { met, groups } = alike(k0); for (const g of groups) { const steps = new Set(g.map(k => stepOf(k, choice.get(k) ?? -1))); if (steps.size < 2) continue;
    const brings = (k, s) => { if (s === "sell") return base0(k); const c = places.get(k).moves?.findIndex((m, i) => stepOf(k, i) === s) ?? -1; return c < 0 ? null : leads(k, c).reduce((t, [x, p]) => t + p * ends(x), 0) - places.get(k).moves[c].cost; };
    const sum = s => g.reduce((t, k) => { const b = brings(k, s); return t + met.get(k) * (b ?? 0); }, 0), pick = [...steps].sort((a, b) => sum(b) - sum(a))[0];
    for (const k of g) choice.set(k, pick === "sell" ? -1 : places.get(k).moves ? places.get(k).moves.findIndex((m, i) => stepOf(k, i) === pick) : -1); } }
  plans.push({ worth, choice }); return { plan: plans.length - 1 }; }
/* Items the plan sells that the search never got to look at: each is opened, and what it could become comes back to be priced (`priced`). Else `rivals` has nothing to play against selling:
   a weapon was sold for 11 div that one reforge made worth 54 (2026-12-31). */
let later = [];
function ahead({ start, plan: n_, least = 0.005 }) { take(n_); const { met, groups } = alike(keyOf(build(start))), out = new Map(), sum = g => g.reduce((t, k) => t + (met.get(k) || 0), 0), near = k => { const x = places.get(k); open(x, queue); for (const y of [k, ...x.moves.flatMap(m => m.sets ? m.sets.flat() : m.to.map(t => t[0]))]) if (sells_[y] == null && !out.has(y)) out.set(y, show(y, places.get(y).item)); };
  later = []; for (const g of groups) { if (sum(g) < least) continue; for (const k of g.slice(0, 3)) { const x = places.get(k), c = choice.get(k) ?? -1;
    if (c >= 0 && x.moves[c].sets && sum(g) >= 0.02) { for (const y of new Set(x.moves[c].sets.flat())) if (!places.get(y).moves && !later.includes(y)) { later.push(y); near(y); } }   // a line the reveal passed over because nobody looked at what comes after it: added damage went for a worthless line that one reforge makes worth 20 div
    else if (c < 0 && !x.moves && base0(k) >= 1) near(k); } }
  return { items: [...out.values()] }; }
function priced({ sell, plan: n_ }) { for (const [k, v] of Object.entries(sell)) { sells_[k] = v; for (const p of plans) if (!p.worth.has(k)) p.worth.set(k, v); } if (n_ == null) return {}; take(n_);
  for (const k of later) { const x = places.get(k), now = base0(k), l = x.moves.map((m, i) => m.sets ? -1 : m.to.reduce((t, [y, p]) => t + p * (worth.get(y) || 0), 0) - m.cost), i = l.indexOf(Math.max(...l)); if (i >= 0 && l[i] > 1.05 * now + 0.5) { worth.set(k, l[i]); choice.set(k, i); } else worth.set(k, now); }
  return {}; }
/* Where a plan often comes to, and what else could be done there: places met at least `least` of the time and worth something with their steps, the plan's own first, then the same orb in its other sizes and
   the next best ones. The plan chose by the average of a few examples, so near rivals are played against each other (`against`) before one is told to anybody. */
function rivals({ start, plan: n_, least = 0.005, most = 30, next = 2 }) { take(n_); const k0 = keyOf(build(start)), size = u => u.replace(/^(Lesser|Greater|Perfect) /, ""); return alike(k0).groups.map(g => { const k = g[0], x = places.get(k), c = choice.get(k) ?? -1; if (!x.moves || c >= 0 && x.moves[c].sets || c < 0 && !(base0(k) >= 1)) return null;   // selling is a step like any other: the same lines won in another order were sold in one branch and reforged for 6 div more in the other
    const none = { act: { use: "selling it as it is", omens: [] }, cost: 0 }, own = (x.moves[c] || none).act, l = x.moves.map((m, i) => ({ i, m, worth: m.sets ? 0 : leads(k, i).reduce((t, [y, p]) => t + p * (worth.get(y) || 0), 0) - m.cost })).filter(o => o.i !== c && !o.m.sets && stepOf(k, o.i) !== stepOf(k, c)).sort((a, b) => b.worth - a.worth), kin = l.filter(o => size(o.m.act.use) === size(own.use) && o.m.act.omens.join() === own.omens.join() && !own.marks), pick = [...new Set([...kin, ...l.slice(0, next)])];
    return { key: k, met: g.reduce((t, y) => t + (counted.get(y) || 0), 0), worth: worth.get(k) || 0, steps: [c, ...pick.map(o => o.i), ...(c >= 0 && base0(k) >= .7 * (worth.get(k) || 0) ? [-1] : [])].map(i => [i, x.moves[i] || none]).map(([i, m]) => ({ step: stepOf(k, i), use: m.act.use, omens: m.act.omens, cost: m.cost })) }; }).filter(p => p && p.met >= least && p.steps.length > 1).sort((a, b) => b.met * b.worth - a.met * a.worth).slice(0, most); }
/* Every one of those steps played on by the same real items the plan comes to that place with, on the same dice. Each is a plan of its own. */
function against({ start, plan: n_, key, steps, tries }) { take(n_); const g = alike(keyOf(build(start))).groups.find(l => l.includes(key)) || [key], all = new Set(g), was = { worth, choice }, items = [];
  choice = new Map(was.choice); for (const k of all) choice.set(k, -1); plans.push({ worth, choice }); const stop = plans.length - 1; for (let seed = 501; seed < 506 && items.length < 60; seed++) caught = [], play({ start, plan: stop, tries: 400, seed }), items.push(...caught.filter(([k]) => all.has(k)).map(x => x[1])); caught = null; if (!items.length) return [];
  return steps.map(s => { const c = new Map(was.choice); for (const k of all) { const i = places.get(k).moves?.findIndex((m, j) => stepOf(k, j) === s) ?? -1; if (i >= 0 || s === "sell") c.set(k, i); } plans.push({ worth: was.worth, choice: c }); const n = plans.length - 1; return { step: s, plan: n, out: play({ start, plan: n, from: items, tries, seed: 88 }).out }; }); }
let sells_ = {}; const base0 = k => sells_[k] || 0;

/* The plan as a tree of what is likely to happen: from each place what to do, and where it leads, down to `least` of all tries. */
/* The best first use of each kind and what the item is worth by it, costs taken off: so that a plan says what desecrating or fracturing first would have made. */
const FAMILY = [[/^(Preserved|Ancient) /, "bone"], [/^Fracturing Orb/, "fracture"], [/Exalted Orb/, "exalt"], [/Chaos Orb/, "chaos"], [/Essence/, "essence"], [/Alloy/, "alloy"], [/Annulment/, "annul"], [/ Iron$/, "reforge"], [/Alchemy|Regal|Augmentation|Transmutation/, "basic"]];
function ways(k0, v) { const best = new Map(), at = k => v.get(k) ?? worth.get(k) ?? 0; for (const m of places.get(k0).moves || []) { const to = m.sets ? null : real(m), stay = to?.find(([k]) => k === k0)?.[1] || 0; if (stay > 0.999) continue;
    const gives = m.sets ? m.sets.reduce((t, s, i) => t + m.how[i] * Math.max(...s.map(at)), 0) - m.cost : (to.reduce((t, [k, p]) => t + (k === k0 ? 0 : p * at(k)), 0) - m.cost) / (1 - stay), kind = FAMILY.find(([re]) => re.test(m.act.use))?.[1] || "other"; if (!(best.get(kind)?.gives >= gives)) best.set(kind, { kind, use: [m.act.use, ...m.act.omens].join(" + "), gives }); }
  return [...best.values()].sort((a, b) => b.gives - a.gives); }
const shown = new Map();   // how a place of the last plan looks: its key, for an item that only differs in the mark nobody sees
function plan({ start, plan: n_, least = 0.02, most = 150 }) { take(n_); const k0 = keyOf(build(start)), seen = new Map(), v = exact(k0);
  walk(k0, worth, choice, (k, p) => seen.set(k, (seen.get(k) || 0) + p));
  // Items that look the same and get the same step are one place, shown by the one met most.
  const first = new Map(), same = new Map(); for (const g of alike(k0).groups) { const by = new Map(); for (const k of g.sort((a, b) => (b === k0) - (a === k0))) { const s = stepOf(k, choice.get(k) ?? -1), to = by.get(s); if (to == null) by.set(s, k); else { first.set(k, to); same.set(to, [...(same.get(to) || [to]), k]); } } }
  shown.clear(); for (const [k] of [...seen].sort((a, b) => b[1] - a[1])) if (!shown.has(looks(k))) shown.set(looks(k), k);
  const one = k => first.get(k) ?? k, led = new Map(); for (const [r, l] of same) { const sum = l.reduce((t, k) => t + (seen.get(k) || 0), 0) || 1, to = new Map(); let val = 0;
    for (const k of l) { const w = (seen.get(k) || 0) / sum, c = choice.get(k) ?? -1; val += w * (v.get(k) || 0); if (c >= 0) for (const [x, p] of leads(k, c)) to.set(one(x), (to.get(one(x)) || 0) + w * p); } led.set(r, [...to]); v.set(r, val); seen.set(r, sum); for (const k of l) if (k !== r) seen.delete(k); }
  const onward = (k, c) => { if (led.has(k)) return led.get(k); const to = new Map(); for (const [x, p] of leads(k, c)) to.set(one(x), (to.get(one(x)) || 0) + p); return [...to]; };
  return [...seen].sort((a, b) => (b[0] === k0) - (a[0] === k0) || b[1] - a[1]).filter(([k, p]) => p >= least || k === k0 || p * (v.get(k) || 0) >= 0.01 * (v.get(k0) || 1)).slice(0, most).map(([key, met]) => { const x = places.get(key), c = choice.get(key) ?? -1, m = c < 0 ? null : x.moves[c], met_ = key !== k0 && noted.get(key), took = met_ && m ? onItem(x.item, met_, m.act) : [], eg = met_ && !took.includes(-1) ? met_ : x.item; return { key, met, worth: v.get(key), item: show(key, eg), ...(key === k0 ? { ways: ways(k0, v) } : {}), do: m && { use: m.act.use, omens: m.act.omens, mark: marked(eg, eg === x.item || !m.act.marks ? m.act : { ...m.act, marks: took }), cost: m.cost }, to: m ? onward(key, c).sort((a, b) => b[1] - a[1]) : [], same: same.get(key) || [key] }; }); }
/* The plan for the page: every item it knows by its key, with what it's worth, what it sells for and what to do. The page works out the key of the item in hand with the same words (app/keys.js) and the
   chances with the same rules (sim.js), so it has nothing of its own to get wrong. All of a place's ends are in it, also those the plan hardly ever meets. */
function table({ start, plan: n_, most = 6000 }) { take(n_); const k0 = keyOf(build(start)), v = exact(k0), acts = new Map(), out = [], seen = new Set([k0]), todo = [k0];
  const add = k => { if (!seen.has(k) && places.has(k)) { seen.add(k); todo.push(k); } };
  const doing = (k, c) => { const { item, moves } = places.get(k), m = moves[c], a = m.act, w = stepOf(k, c); if (!acts.has(w)) acts.set(w, { n: acts.size, use: a.use, omens: a.omens, cost: m.cost, ...(a.marks ? { marks: a.marks.map(i => signOf(item.mods[i])) } : {}) }); return acts.get(w).n; };
  const row = k => { const c = choice.get(k) ?? -1, shut = c < 0 || places.get(k).moves[c].act.use === "Reveal"; out.push([k, +(v.get(k) ?? worth.get(k) ?? base0(k)).toFixed(4), +base0(k).toFixed(4), shut ? -1 : doing(k, c)]); return c; };
  while (todo.length) { const k = todo.shift(), c = row(k), m = c < 0 ? null : places.get(k).moves[c]; if (m) for (const x of m.sets ? m.sets.flat() : m.to.map(t => t[0])) add(x); }
  const planned = out.length; for (const [k] of [...places].filter(([k]) => !seen.has(k) && sells_[k] != null).sort((a, b) => b[1].reach - a[1].reach).slice(0, Math.max(0, most - planned))) row(k);
  const own = new Set(build(start).mods.map(m => m.text)), shows = out.slice(0, planned).filter(([k, , , a]) => places.get(k).item && !places.get(k).item.mods.some(m => m.hidden)).map(([k]) => [k, [places.get(k).item, ...(places.get(k).more || [])].slice(0, 2).flatMap(i => rolls(i, own)).map(i => show(k, i))]);   // items that really stand at these places, for their prices
  return { start: k0, planned, shows, states: out, acts: [...acts.values()], classes: about.classes, runes, finish: finish?.name }; }
/* Every line the game can show at these reveals (S.offerable: what the base rolls on that side at this level, and the bone's own, less what the item has or shuts out), each put on `each`
   items really met there in the test, from the weakest to the strongest. on: what going on from there brings, where the plan does. none: a line that counts for nothing. */
function offered({ groups, plan: n_, each = 6 }) { take(n_); return groups.map(g => { const real = g.flatMap(k => bones.get(k) || []), seen = new Map(), hit = i => S.damage(i) || 0, met = (real.length >= 3 ? real : [...real, ...g.flatMap(k => [places.get(k).item, ...places.get(k).more])]).sort((a, b) => hit(a) - hit(b)), some = met.length <= each ? met : [...Array(each)].map((_, i) => met[Math.round(i * (met.length - 1) / (each - 1))]);
    for (const item of some) for (const m of S.offerable(P, item)) { const next = S.choose(item, S.line(m, () => 0.5, "abyss")), y = keyOf(next), x = seen.get(m) || { text: m.text, none: classOf(next.mods.find(o => o.id === m.id && o.src === m.src)) === "x", ends: [] }; x.ends.push({ ...show(y, next), like: shown.get(looks(y)) || y, on: choice.get(y) >= 0 ? worth.get(y) : null }); seen.set(m, x); }
  return { key: g[0], lines: [...seen.values()] }; }); }
function leads(k, c, says = worth) { const m = places.get(k).moves[c]; if (!m.sets) return real(m); const to = new Map(), val = x => says.get(x) || 0, best = l => l.reduce((a, b) => val(b) > val(a) ? b : a), add = (x, p) => to.set(x, (to.get(x) || 0) + p), tops = m.sets.map(best), mean = tops.reduce((t, x, i) => t + val(x) * m.how[i], 0); let again = 0;
  tops.forEach((x, i) => { if (m.echo && val(x) < mean) again += m.how[i]; else add(x, m.how[i]); }); if (again) tops.forEach((x, i) => add(x, again * m.how[i])); return [...to]; }

/* Essences and alloys worth trying: each one that can add a line worth something, and of those that can't one for each side: they only clear or fill a place. That is the cheapest, or for
   a little more one whose line shares its group with no line the base rolls: such a line, once locked, would keep the cheapest off the item for good, and end a loop that lives off it. */
const LITTLE = 0.02;
function worthwhile() { const by = {}, out = [], rolls = new Set(P.mods.filter(m => m.src === "roll").flatMap(m => m.groups)); about.blocked = new Map(); for (const e of Object.keys(P.essences).filter(x => cost[x] != null).sort((a, b) => cost[a] - cost[b])) { const l = P.essences[e].map(i => P.mods[i]); if (l.some(m => classOf(m) !== "x" || m.id.startsWith("EssenceAbyss")) || e === "Essence of the Breach") { out.push(e); continue; }
    const how = S.kindOf(e, P).replaces, k = how + [...new Set(l.map(m => m.side))].join(), groups = l.flatMap(m => m.groups).filter(g => rolls.has(g)); (by[k] ||= []).push({ e, how, groups }); }
  // The same essence a size bigger for next to nothing more: its line is higher, though too little to be told apart.
  const root = e => e.replace(/^(Lesser|Greater|Perfect) /, ""), top = e => Math.max(...P.essences[e].map(i => P.mods[i].level || 0)); for (const e of [...out]) if (out.some(o => o !== e && root(o) === root(e) && S.kindOf(o, P).replaces === S.kindOf(e, P).replaces && top(o) > top(e) && cost[o] <= cost[e] + 5 * LITTLE)) out.splice(out.indexOf(e), 1);
  for (const l of Object.values(by)) { const free = l.find(x => !x.groups.length), pick = free && cost[free.e] <= cost[l[0].e] + LITTLE ? free : l[0]; out.push(pick.e); if (pick.how) for (const g of pick.groups) about.blocked.set(g, about.blocked.size); } return out; }

const marked = (item, act) => act.marks ? act.marks.map(i => item.mods[i].text).join("” and “") : null;
/* What could be done at an item's place, best first: [use, omens, line it marks, cost, what it comes to on average after that cost]. */
function choices({ start, key, plan: n_, most = 5 }) { take(n_); const k = key || keyOf(build(start)), x = places.get(k) || {}, v = y => worth.get(y) || 0; return (x.moves || []).map((m, i) => { const l = leads(k, i); return { use: m.act.use, omens: m.act.omens, mark: marked(x.item, m.act), cost: m.cost, worth: l.reduce((t, [y, p]) => t + p * v(y), 0) - m.cost }; }).sort((a, b) => b.worth - a.worth).slice(0, most); }

/* Every way to lock a line of an item now: why it can't be done, or the chance of each line. A forgemark's lock is the line it puts there, a random one of that side. */
function locksOf({ start }) { const item = build(start), out = [], tell = i => ({ text: item.mods[i].text, side: item.mods[i].side });
  if (cost["Fracturing Orb"] != null) { const act = { use: "Fracturing Orb", omens: [] }, no = S.why(P, item, act), can = item.mods.map((m, i) => i).filter(i => item.mods[i].made !== "abyss"); out.push({ use: act.use, cost: cost[act.use], no, picks: false, lines: no ? [] : can.map(i => ({ ...tell(i), at: i, chance: 1 / can.length })) }); }
  for (const f of Object.keys(S.FORGE)) if (cost[f] != null && S.forgeFits(f, item.kind)) { const why = item.mods.map((m, i) => S.why(P, item, { use: f, omens: [], marks: [i] })), can = why.map((w, i) => i).filter(i => !why[i]); out.push({ use: f, cost: cost[f], no: can.length ? "" : why[0] || "It has no line to mark.", picks: true, lines: can.map(i => ({ ...tell(i), at: i, chance: 1 })) }); }
  return out; }

/* One step and sell, for an item with a place free: every bone and exalt that fits, every line it can bring at its middle roll, and how often each set of lines is what there is to pick from.
   [{ use, omens, cost, ends: [the item with that line], sets: [[the ends offered together], chance] }]. An item whose six lines are there has no such step. */
const DRAWS = 400;
function lasts({ start }) { const item = build(start), room = SIDES.filter(s => S.open(item, s)), out = []; if (item.rarity !== "rare" || !room.length) return out;
  const acts = actions(item).filter(({ act }) => !act.marks && (/ (Jawbone|Rib|Collarbone|Cranium)$/.test(act.use) ? !act.omens.some(o => o === "Omen of Abyssal Echoes") : / ?Exalted Orb$/.test(act.use) && !act.omens.includes("Omen of Greater Exaltation")) && !S.why(P, item, act));
  for (const { act, cost: c } of acts) { const rng = dice(11), ends = [], at = new Map(), sets = new Map(), end = (m, make) => { if (!at.has(m)) { at.set(m, ends.length); ends.push(show("", make())); } return at.get(m); }, add = (l, p) => { const k = l.join(); sets.set(k, [l, (sets.get(k)?.[1] || 0) + p]); };
    const first = S.use(P, item, act, rng).item, hides = first.mods.some(m => m.hidden), side_ = act.omens.some(o => /Sinistral|Dextral/.test(o)) || room.length === 1, tries = hides ? side_ ? 1 : 2 : DRAWS, seen = new Set();
    for (let n = 0; n < (hides && !side_ ? 40 : tries) && seen.size < 2; n++) { const made = n ? S.use(P, item, act, rng).item : first;
      if (!hides) { const m = made.mods.at(-1); add([end(m.id, () => made)], 1 / DRAWS); continue; }
      const side = made.mods.find(m => m.hidden).side; if (seen.has(side)) continue; seen.add(side); const l = S.offerable(P, made), num = new Map(l.map((m, i) => [m, i])), to = i => end(side + i, () => S.choose(made, S.line(l[i], () => .5, "abyss"))), share = side_ ? 1 : 1 / room.length;
      const known = S.threes(P, made, m => num.get(m)) || (() => { const draw = S.offers(P, made, rng); return [...Array(3000)].map(() => [draw().map(m => num.get(m)), 1 / 3000]); })(); for (const [set, p] of known) add(set.map(to), p * share); }
    out.push({ use: act.use, omens: act.omens, cost: c, ends, sets: [...sets.values()] }); }
  return out; }

// A copied item as build() takes it.
const copied = ({ text }) => { const { item, problem } = S.read(text, [base], P); if (problem) throw Error(problem); return { rarity: item.rarity, ilvl: item.ilvl, sockets: item.sockets, runes: item.runes.map(r => r.name).filter(changes), lines: item.mods.map(m => ({ text: m.text, side: m.side, made: m.made, locked: !!m.locked, hidden: !!m.hidden })) }; };

const DO = { open(t) { const read = n => JSON.parse(fs.readFileSync(path.join(t.sim, `${n}.json`), "utf8")), index = read("index"); base = index.bases.find(b => b.name === t.base); if (!base) throw Error(`no data for ${t.base}`); P = S.prepare(read(base.pool), index.opens, index.reveals || S.SHARES); ({ cost, ilvl = 82, guide = 1 } = t); Object.assign(about, { P, classes: t.classes, goals: t.goals || [] }); all = worthwhile(); shows = new Map(); about.wanted = new Set(guide === 1 ? [] : P.mods.filter(m => classOf(m) !== "x").flatMap(m => m.groups)); about.finish = finish = P.runes[t.finish] ? { name: t.finish, text: P.runes[t.finish] } : null; runes = S.sockets(base.kind) ? Object.keys(P.runes).filter(n => changes(n) && cost[n] != null && !(n === "Astrid's Creativity" && S.sockets(base.kind) > 1 && base.hit)) : []; /* never in a big weapon: its sockets are worth more (owner) */ return { mods: P.mods.length, odds: P.odds }; },
  look: ({ items }) => items.map(x => { const item = build(x); return show(keyOf(item), item); }),
  read: copied, locks: locksOf, lasts, explore, grow, dig, solve, play, plain, plan, choices, ahead, priced, rivals, against, offered, table };
require("readline").createInterface({ input: process.stdin }).on("line", l => { const t = JSON.parse(l); let r; try { r = { ok: DO[t.do](t) }; } catch (e) { r = { failed: String(e.stack || e).slice(0, 900) }; } process.stdout.write(JSON.stringify(r) + "\n"); });
