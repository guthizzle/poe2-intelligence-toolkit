// The route finder's engine for tools/route_finder.py. It invents routes: from an item it tries every material and omen the game has, sees where each can
// lead, and works out which one pays best at every point, when to sell, and what to do after a miss. The rules of the game are sim.js; no price and no page here.
// Answers one line of JSON with another (DO, at the end). A place ("state") is an item with only what matters kept: each line's class, which one is locked, made by a
// bone or crafted, and which has the lowest level. The first item seen at a place stands for all of them there.
"use strict";
const fs = require("fs"), path = require("path"), S = require("./sim.js");
// The same dice for the same seed, so that a run can be repeated.
const dice = seed => () => { seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
const SIDES = ["prefix", "suffix"], chance = dice(11);
let P, base, classes, cost, all, marks, finish, ilvl;

const classOf = m => m.hidden ? "h" + (m.lord ? m.lord[0] : "") + (m.echo ? "e" : "") + (m.floor || "") : S.pending(m) ? "m" : classes[m.id + "/" + m.src] || classes[m.id] || "x";
const keyOf = item => { const low = item.rarity === "rare" ? S.lowest(item)[0] : null;
  return item.rarity[0] + (item.sockets > 9 ? "s" : "") + "|" + SIDES.map(s => S.on(item, s).map(m => (m === low && classOf(m) !== "x" ? "_" : "") + classOf(m) + (m.locked ? "!" : "") + (m.made === "abyss" && !m.hidden ? "~" : m.made === "craft" ? "+" + (classOf(m) === "x" ? m.id : "") : "")).sort().join(",")).join("|"); };

// Every use worth trying here, one for each class of line where a choice of line matters.
function actions(item) { const out = [], r = item.rarity, hidden = item.mods.some(m => m.hidden), push = (use, omens = [], marks) => { const names = [use, ...omens].filter(n => n !== "Reveal"); if (names.some(n => cost[n] == null)) return; const act = { use, omens, ...(marks ? { marks } : {}) }; if (!S.why(P, item, act)) out.push({ act, cost: names.reduce((t, n) => t + cost[n], 0) }); };
  if (hidden) return [{ act: { use: "Reveal", omens: [] }, cost: 0 }];
  const graded = o => [o, "Greater " + o, "Perfect " + o], sided = w => [`Omen of Sinistral ${w}`, `Omen of Dextral ${w}`];
  if (r === "normal") graded("Orb of Transmutation").forEach(u => push(u));
  if (r === "magic") { graded("Orb of Augmentation").forEach(u => push(u)); graded("Regal Orb").forEach(u => [[], ...sided("Coronation").map(o => [o])].forEach(o => push(u, o))); push("Orb of Annulment"); sided("Annulment").forEach(o => push("Orb of Annulment", [o])); }
  if (r === "rare") { const both = SIDES.every(s => S.open(item, s));
    graded("Exalted Orb").forEach(u => { push(u); if (both) sided("Exaltation").forEach(o => push(u, [o])); push(u, ["Omen of Greater Exaltation"]); });
    graded("Chaos Orb").forEach(u => { push(u); [...sided("Erasure"), "Omen of Whittling"].forEach(o => push(u, [o])); });
    push("Orb of Annulment"); [...sided("Annulment"), "Omen of Light"].forEach(o => push("Orb of Annulment", [o])); push("Fracturing Orb");
    const bones = Object.keys(S.PARTS).filter(p => S.PARTS[p](item.kind)).flatMap(p => [`Preserved ${p}`, `Ancient ${p}`]);
    for (const b of bones) for (const side of [null, ...(both || !SIDES.some(s => S.open(item, s)) ? sided("Necromancy") : [])]) for (const lord of [null, ...(S.omensFor(b, P, item).filter(o => S.LORDS[o]))]) for (const echo of [false, true]) push(b, [side, lord, echo ? "Omen of Abyssal Echoes" : null].filter(Boolean));
    for (const f of Object.keys(S.FORGE)) if (S.forgeFits(f, item.kind)) { const seen = new Set(); item.mods.forEach((m, i) => { const k = m.side + classOf(m); if (!m.locked && !seen.has(k)) { seen.add(k); push(f, [], [i]); } }); } }
  if (r !== "normal") for (const e of all) push(e); if (r === "rare") for (const e of all) sided("Crystallisation").forEach(o => { if (S.omensFor(e, P, item).includes(o)) push(e, [o]); });
  return out; }

const clean = item => ({ ...item, mods: item.mods.map(m => ({ ...m })) });
const show = (key, item) => { const runes = finish.map(name => ({ name, text: P.runes[name] })), full = { ...item, runes };
  return { key, rarity: item.rarity, ready: !item.mods.some(m => m.hidden || S.pending(m)), lines: item.mods.filter(m => !m.hidden && !S.pending(m)).map(m => [m.text, m.side, m.made, !!m.locked, classOf(m)]), dps: [S.damage(full, 0), S.damage(full, 1)], def: S.defence(full), odd: item.mods.filter(m => m.guess).length }; };

const SHOWN = 3, PRICED = 7000; // examples kept of a place: its price is their average, as lines of one class still differ
const places = new Map(); // key -> { item, reach, moves: null | [{ act, cost, to: [[key, p]] } | { act, cost, sets, echo }] }
function visit(key, item, reach, queue) { let x = places.get(key); if (x) { x.met++; if (x.more.length < SHOWN - 1) x.more.push(item); else if (chance() < SHOWN / x.met) x.more[Math.floor(chance() * x.more.length)] = item; }
  if (!x) { places.set(key, x = { item: clean(item), reach, moves: null, more: [], met: 1 }); queue.push(key); } else if (reach > x.reach) { x.reach = reach; if (!x.moves) queue.push(key); } }
function open(place, queue, sets) { const { item, reach } = place, rng = dice(7); place.moves = [];
  for (const { act, cost: c } of actions(item)) { const dim = reach * Math.exp(-c / 40);
    if (act.use === "Reveal") { const echo = !!item.mods.find(m => m.hidden).echo, tries = Array.from({ length: sets }, () => S.options(P, item, rng).map(o => { const next = S.choose(item, o), k = keyOf(next); visit(k, next, dim * 0.2, queue); return k; })); place.moves.push({ act, cost: c, sets: tries, echo }); continue; }
    const ends = S.ends(P, item, act, rng, 400), to = new Map();
    for (const e of ends) { const k = keyOf(e.item), t = to.get(k); if (!t) to.set(k, { p: e.p, top: e.p, item: e.item }); else { t.p += e.p; if (rng() < e.p / t.p) t.item = e.item; } }
    if (to.size === 1 && to.has(keyOf(item)) || !to.size) continue;
    for (const [k, t] of to) visit(k, t.item, dim * Math.sqrt(t.p), queue);
    place.moves.push({ act, cost: c, to: [...to].map(([k, t]) => [k, t.p]) }); } }

let queue = [], told = new Set();
// The new places worth a price: those likeliest to be met. The rest count as worth nothing.
const fresh = () => [...places].filter(([k]) => !told.has(k)).sort((a, b) => b[1].reach - a[1].reach).slice(0, PRICED).flatMap(([k, x]) => { told.add(k); return [x.item, ...x.more].map(i => show(k, i)); });
function explore({ starts, most, sets = 120, seconds = 60 }) { queue = []; told = new Set(); places.clear(); const from = starts.map(s => { const item = build(s), k = keyOf(item); visit(k, item, 1, queue); return k; }); return { from, ...grow({ most, sets, seconds }) }; }
/* Opens the places met most, best first: every use there and where it leads. What stays shut can only be sold, so a plan never counts on what wasn't looked at. */
function grow({ most, sets = 120, seconds = 60 }) { const end = Date.now() + seconds * 1000; let opened = 0; queue = [...new Set(queue)].filter(k => !places.get(k).moves);
  while (queue.length && opened < most && Date.now() < end) { let best = 0; for (let i = 1; i < queue.length; i++) if (places.get(queue[i]).reach > places.get(queue[best]).reach) best = i; const [k] = queue.splice(best, 1), x = places.get(k); if (x.moves) continue; open(x, queue, sets); opened++; }
  return { opened, places: places.size, items: fresh() }; }
function build(s) { const item = { ...S.blank(base, s.ilvl || ilvl, s.rarity) }; for (const l of s.lines || []) item.mods.push(l.hidden ? { side: l.side, made: "abyss", hidden: true, text: "Unrevealed line", groups: [], level: null, floor: 0 } : S.worded(P, l.text, l.side, l.made || "roll", l.locked ? { locked: true } : {})); if (s.lines) item.mods = item.mods.map(m => ({ ...m })); return item; }

/* The value of every place, and the best thing to do there. sell: what the item brings now. dear: a coin spent counts for so much more, for a purse that can't take
   bad luck. A step is taken only when it beats selling by a little, so that noise in the prices doesn't keep a craft going. */
let worth, choice;
const HANDLING = 0.01, SURE = 15; // a use costs a little time too, in divines, or a plan would click for hours to save nothing; plays that count for as much as what the example showed
/* Where a move leads: what the place's example showed, corrected by what real items did in play. Items of one place differ in their worthless lines, and those decide what can still land. */
function real(m) { if (!m.n) return m.to; const to = new Map(m.to.map(([k, p]) => [k, p * SURE])); for (const [k, n] of m.seen) to.set(k, (to.get(k) || 0) + n); return [...to].filter(([k]) => places.has(k)).map(([k, w]) => [k, w / (SURE + m.n)]); }
const saw = (m, k) => { m.seen ||= new Map(); m.seen.set(k, (m.seen.get(k) || 0) + 1); m.n = (m.n || 0) + 1; };
function solve({ sell, starts, dear = 0, least = 0.02 }) { const keys = [...places.keys()], at = new Map(keys.map((k, i) => [k, i])), v = Float64Array.from(keys, k => sell[k] || 0), base_ = v.slice(), pick = Array(keys.length).fill(-1);
  const rows = keys.map(k => (places.get(k).moves || []).map(m => m.sets ? { pay: m.cost * (1 + dear) + HANDLING, sets: m.sets.map(l => l.map(x => at.get(x))), echo: m.echo } : (to => ({ pay: m.cost * (1 + dear) + HANDLING, to: to.map(([x, p]) => [at.get(x), p]), self: to.find(([x]) => x === k)?.[1] || 0 }))(real(m))));
  const score = (r, i) => { if (r.sets) { const one = r.sets.map(l => l.reduce((b, x) => Math.max(b, v[x]), 0)), mean = one.reduce((a, b) => a + b, 0) / one.length; return (r.echo ? one.reduce((a, b) => a + Math.max(b, mean), 0) / one.length : mean) - r.pay; }
    if (r.self > 0.999) return -Infinity; let t = -r.pay; for (const [x, p] of r.to) if (x !== i) t += p * v[x]; return t / (1 - r.self); };
  let rounds = 0, moved = 1; for (; rounds < 400 && moved > 1e-3; rounds++) { moved = 0; for (let i = 0; i < keys.length; i++) { let best = base_[i], b = -1; rows[i].forEach((r, n) => { const s = score(r, i); if (s > best + (b < 0 ? least : 1e-9)) { best = s; b = n; } }); pick[i] = b; moved = Math.max(moved, Math.abs(best - v[i])); v[i] = best; } }
  worth = new Map(keys.map((k, i) => [k, v[i]])); choice = new Map(keys.map((k, i) => [k, pick[i]])); plans.push({ worth, choice });
  return { rounds, plan: plans.length - 1, worth: Object.fromEntries(starts.map(k => [k, worth.get(k)])) }; }
const plans = [], take = n => { if (n != null) ({ worth, choice } = plans[n]); };   // every solved plan is kept: the one that played best is used, not the last

/* Plays the plan on real items with fresh dice: every line rolls its own numbers, and every place is looked up again from the item itself. */
function play({ start, tries, plan: n_, seed = 1, budget = 1e9, most = 300, learn = false }) { take(n_); const out = [], used = {};
  for (let n = 0; n < tries; n++) { const rng = dice(7919 * (n + 1) + 104729 * seed); let item = build(start), spent = 0, uses = 0, end = "sold";
    for (;; uses++) { const k = keyOf(item), x = places.get(k), i = choice.get(k) ?? -1; if (learn && (!x || !x.moves && x.reach < 9)) visit(k, item, 10, queue); if (!x) { end = "new"; break; } if (i < 0) break; if (uses >= most) { end = "long"; break; }
      const m = x.moves[i]; if (spent + m.cost > budget) { end = "budget"; break; } let act = m.act;
      if (act.marks) { const want = x.item.mods[act.marks[0]], j = item.mods.findIndex(y => y.side === want.side && classOf(y) === classOf(want) && !y.locked); if (j < 0) { if (learn) saw(m, k); end = "stuck"; break; } act = { ...act, marks: [j] }; }
      spent += m.cost; const name = [...act.omens, act.use].join(" + "); used[name] = (used[name] || 0) + 1;
      if (act.use === "Reveal") { const value = o => worth.get(keyOf(S.choose(item, o))) || 0, best = l => l.reduce((b, o) => value(o) > value(b) ? o : b); let l = S.options(P, item, rng); if (!l.length) { end = "stuck"; break; } let o = best(l); if (learn && m.sets.length < 60) m.sets.push(l.map(z => S.choose(item, z)).map(z => (visit(keyOf(z), z, 1, queue), keyOf(z))));
        if (m.echo) { const mean = m.sets.reduce((t, s) => t + Math.max(...s.map(z => worth.get(z) || 0)), 0) / m.sets.length; if (value(o) < mean) { l = S.options(P, item, rng); if (l.length) o = best(l); } } item = S.choose(item, o); }
      else { const no = S.why(P, item, act); if (no) { if (learn) saw(m, k); end = "stuck"; break; } item = S.use(P, item, act, rng).item; if (learn) { const y = keyOf(item); if (!places.has(y)) visit(y, item, 10, queue); saw(m, y); } } }
    out.push({ spent, uses, end, ...show(keyOf(item), item) }); }
  return { used, out }; }

/* The plan as a tree of what is likely to happen: from each place what to do, and where it leads, down to `least` of all tries. */
function plan({ start, plan: n_, least = 0.02, most = 60 }) { take(n_); const k0 = keyOf(build(start)), flow = new Map([[k0, 1]]), seen = new Map(), todo = [k0];
  // How often each place is met, a try: solved by following the plan until nothing much moves.
  let now = new Map([[k0, 1]]); for (let i = 0; i < 300 && now.size; i++) { const next = new Map(); for (const [k, p] of now) { seen.set(k, (seen.get(k) || 0) + p); const c = choice.get(k) ?? -1; if (c < 0) continue; for (const [x, q] of leads(k, c)) if (p * q > 1e-5) next.set(x, (next.get(x) || 0) + p * q); } now = next; }
  return [...seen].sort((a, b) => b[1] - a[1]).filter(([, p]) => p >= least).slice(0, most).map(([key, met]) => { const x = places.get(key), c = choice.get(key) ?? -1, m = c < 0 ? null : x.moves[c]; return { key, met, worth: worth.get(key), item: show(key, x.item), do: m && { use: m.act.use, omens: m.act.omens, mark: m.act.marks ? x.item.mods[m.act.marks[0]].text : null, cost: m.cost }, to: m ? leads(key, c).sort((a, b) => b[1] - a[1]).map(([k, p]) => [k, p]) : [] }; }); }
function leads(k, c) { const m = places.get(k).moves[c]; if (!m.sets) return real(m); const to = new Map(), val = x => worth.get(x) || 0, best = l => l.reduce((a, b) => val(b) > val(a) ? b : a), add = (x, p) => to.set(x, (to.get(x) || 0) + p), n = m.sets.length, tops = m.sets.map(best), mean = tops.reduce((t, x) => t + val(x), 0) / n; let again = 0;
  for (const x of tops) if (m.echo && val(x) < mean) again += 1 / n; else add(x, 1 / n); if (again) for (const x of tops) add(x, again / n); return [...to]; }

/* Essences and alloys worth trying: each one that can add a line worth something, and of those that can't the cheapest for each side: they only clear or fill a place. */
function worthwhile() { const best = {}, out = []; for (const e of Object.keys(P.essences).filter(x => cost[x] != null).sort((a, b) => cost[a] - cost[b])) { const l = P.essences[e].map(i => P.mods[i]); if (l.some(m => classOf(m) !== "x" || m.id.startsWith("EssenceAbyss")) || e === "Essence of the Breach") { out.push(e); continue; }
    const k = S.kindOf(e, P).replaces + [...new Set(l.map(m => m.side))].join(); if (!best[k]) { best[k] = e; out.push(e); } } return out; }

/* What could be done at an item's place, best first: [use, omens, line it marks, cost, what it comes to on average after that cost]. */
function choices({ start, plan: n_, most = 5 }) { take(n_); const k = keyOf(build(start)), x = places.get(k), v = y => worth.get(y) || 0; return (x.moves || []).map((m, i) => { const l = leads(k, i); return { use: m.act.use, omens: m.act.omens, mark: m.act.marks ? x.item.mods[m.act.marks[0]].text : null, cost: m.cost, worth: l.reduce((t, [y, p]) => t + p * v(y), 0) - m.cost }; }).sort((a, b) => b.worth - a.worth).slice(0, most); }

// A copied item as build() takes it.
const copied = ({ text }) => { const { item, problem } = S.read(text, [base], P); if (problem) throw Error(problem); return { rarity: item.rarity, ilvl: item.ilvl, lines: item.mods.map(m => ({ text: m.text, side: m.side, made: m.made, locked: !!m.locked, hidden: !!m.hidden })) }; };

const DO = { open(t) { const read = n => JSON.parse(fs.readFileSync(path.join(t.sim, `${n}.json`), "utf8")), index = read("index"); base = index.bases.find(b => b.name === t.base); if (!base) throw Error(`no data for ${t.base}`); P = S.prepare(read(base.pool), index.opens, index.reveals || S.SHARES); ({ classes, cost, ilvl = 82 } = t); all = worthwhile(); finish = (t.finish || []).filter(n => P.runes[n]); return { mods: P.mods.length, odds: P.odds }; },
  look: ({ items }) => items.map(x => { const item = build(x); return show(keyOf(item), item); }),
  read: copied, explore, grow, solve, play, plan, choices };
require("readline").createInterface({ input: process.stdin }).on("line", l => { const t = JSON.parse(l); let r; try { r = { ok: DO[t.do](t) }; } catch (e) { r = { failed: String(e.stack || e).slice(0, 900) }; } process.stdout.write(JSON.stringify(r) + "\n"); });
