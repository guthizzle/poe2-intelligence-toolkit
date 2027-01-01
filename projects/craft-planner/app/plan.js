// What to do with an item, looked up in the whole plan the route finder made: every kind of item it knows by its key, with what it's worth, what it sells for and the next step.
// The key comes from keys.js and every chance from sim.js, the finder's own files. The list, the map, the page for an item in hand and the played crafts (plan_run.js) all ask this one file,
// so none of them can say something else. It needs no page: it also runs in Node.
// craft.plan: { base, pool, opens, shares, classes, finish, start, states: [[key, worth, sells, step]], acts: [{ use, omens, marks, cost }] }.
const Plan = (() => {
const S = typeof require === "undefined" ? Sim : require("../sim.js"), K_ = typeof require === "undefined" ? Keys : require("./keys.js");
const dice = seed => () => { seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
const NUM = /\((-?[\d.]+)-(-?[\d.]+)\)|-?\d+(?:\.\d+)?/g, shape = t => S.norm(t).replace(/\b(fire|cold|lightning)\b/g, "element"), one = t => String(t).replace(/\n/g, " / ");
const near = (a, b) => Math.abs(a - b) <= Math.max(.3, .1 * Math.max(a, b));   // no price is surer than that: such lines stand in one row
const LOOKS = 1500;   // dice for a use with too many ends to count

const had = new WeakMap(), of = c => { if (!had.has(c.plan)) had.set(c.plan, solver(c)); return had.get(c.plan); };
function solver(c) {
  const D = c.plan, base = D.base, P = S.prepare({ ...D.pool, mods: D.pool.mods.map(m => ({ ...m })) }, D.opens, D.shares), K = K_(S, { P, classes: D.classes, goals: [], wanted: new Set(), blocked: new Map(), finish: null });
  const states = new Map(D.states.map(([k, worth, sells, act]) => [k, { worth, sells, act: act < 0 ? null : D.acts[act] }])), good = k => k.split("|").slice(1).join(",").replace(/[_!~]/g, "").split(",").filter(x => x && !/^(x|h|m)/.test(x));
  const build = s => { let it = { ...S.blank(base, s.ilvl || 82, s.rarity), sockets: s.sockets || 0 }; for (const n of s.runes || []) it = S.use(P, it, { use: n, omens: [] }).item; return { ...it, mods: (s.lines || []).map(l => S.worded(P, l.text, l.side, l.made || "roll", l.locked ? { locked: true } : {})) }; };
  /* The place an item stands at. One the finder never met sells for what the best item it knows brings that has no line this one lacks: never for more than it's sure of. */
  const guessed = new Map(), kinds = [...states].filter(([k, x]) => x.sells > 0).map(([k, x]) => [k[0], good(k), x.sells]);
  const alike = new Map(); for (const [k, x] of states) { const l = K.looks(k), y = alike.get(l); if (!y || x.sells > y.sells) alike.set(l, x); }
  const at = it => { const k = K.keyOf(it); let x = states.get(k); if (x) return x; if (!it.mods.some(m => m.hidden) && (x = alike.get(K.looks(k)))) return { ...x, act: null }; if (!guessed.has(k)) { const own = good(k); let most = 0; for (const [r, l, v] of kinds) if (r === k[0] && v > most) { const left = [...own]; if (l.every(y => { const i = left.indexOf(y); return i >= 0 && left.splice(i, 1); })) most = v; } guessed.set(k, { worth: most, sells: most, act: null, guess: true }); } return guessed.get(k); };
  const cost = a => a.cost;
  /* The step to take on this very item, its marks on its own lines: null to sell it. */
  function step(it) { const hidden = it.mods.find(m => m.hidden); if (hidden) return { use: "Reveal", omens: [], cost: 0, echo: hidden.echo }; const a = at(it).act; if (!a) return null; const act = { use: a.use, omens: a.omens, cost: a.cost };
    if (a.marks) { const took = []; for (const w of a.marks) took.push(it.mods.findIndex((m, i) => !took.includes(i) && !m.locked && !m.hidden && K.signOf(m) === w)); if (took.includes(-1)) return null; act.marks = took; } return S.why(P, it, act) ? null : act; }
  /* What an item is worth: with its best step, or sold. */
  const value = it => { const x = at(it); return it.mods.some(m => m.hidden) ? x.guess ? shown(it).worth : x.worth : x.act && step(it) ? Math.max(x.worth, x.sells) : x.sells; }, sells = it => at(it).sells;
  const ended = new Map(), ends = (it, act) => { const k = JSON.stringify([it.mods.map(m => [m.text, m.locked, m.made, m.side]), (it.runes || []).map(r => r.name), act.use, act.omens, act.marks, it.rarity]); if (!ended.has(k)) { if (ended.size > 4000) ended.clear(); ended.set(k, S.ends(P, it, act, dice(7), LOOKS)); } return ended.get(k); };
  /* Every result of a step, those alike in all that matters as one: [{ q, it, v, was: lines that left, news }], likeliest first. */
  function results(it, act) { const by = new Map(); for (const e of ends(it, act)) { const k = K.keyOf(e.item), x = by.get(k); if (x) { x.q += e.p; x.all.push(e); } else by.set(k, { q: e.p, all: [e] }); }
    return [...by.values()].map(x => { const e = x.all.reduce((a, b) => b.p > a.p ? b : a); return { q: x.q, it: e.item, all: x.all.map(e => e.item), v: value(e.item) }; }).sort((a, b) => b.q - a.q); }
  /* What doing it brings on average, its own cost taken off. */
  const going = (it, act) => act.use === "Reveal" ? shown(it).worth : results(it, act).reduce((t, o) => t + o.q * o.v, 0) - act.cost;
  /* Every line a reveal of this item can offer, best first: [{ m: the line, it: the item with it, v, q: how often it's the best of the three }], and what the reveal brings. */
  const seen = new Map(); function shown(it) { const kk = JSON.stringify([it.mods.map(m => [m.text, m.locked, m.made, m.side, m.floor, m.lord, m.echo, m.hidden]), (it.runes || []).map(r => r.name), it.ilvl]); if (seen.has(kk)) return seen.get(kk); const l = S.offerable(P, it).map(m => { const next = S.choose(it, S.line(m, () => .5, "abyss")); return { m, it: next, v: value(next), q: 0 }; }).sort((a, b) => b.v - a.v || (b.m.level || 0) - (a.m.level || 0)), num = new Map(l.map((x, i) => [x.m, i]));
    const sets = S.threes(P, it, m => num.get(m)) || (() => { const draw = S.offers(P, it, dice(5)); return [...Array(3000)].map(() => [draw().map(m => num.get(m)).sort((a, b) => a - b), 1 / 3000]); })(), echo = it.mods.find(m => m.hidden)?.echo, tops = sets.filter(s => s[0].length).map(([s, p]) => [Math.min(...s), p]), all = tops.reduce((t, x) => t + x[1], 0) || 1, mean = tops.reduce((t, [i, p]) => t + p / all * l[i].v, 0); let again = 0;
    for (const [i, p] of tops) if (echo && l[i].v < mean) again += p / all; else l[i].q += p / all; if (again) { const own = l.map(() => 0); for (const [i, p] of tops) own[i] += p / all; l.forEach((x, i) => x.q += again * own[i]); } const r = { l, once: mean, worth: l.reduce((t, x) => t + x.q * x.v, 0), echo }; if (seen.size > 4000) seen.clear(); seen.set(kk, r); return r; }
  /* A copied item: { it } or { no: why it can't be looked up }. last: the step taken just before, which says what hid a line. */
  function parse(text, last) { const { item, problem } = S.read(text, [base], P); if (problem) return { no: problem.startsWith("The base") ? `That isn’t ${an(base.name)}. This page is for ${base.name} only.` : problem }; const level = (/^Item Level: (\d+)/m.exec(text) || [])[1]; if (level && +level < c.level) return { no: `It is item level ${level}. The best lines need ${c.level} or more, so these steps and prices don’t hold for it.` };
    if (!/^\{.*Modifier/m.test(text) && item.rarity !== "normal") return { no: "That copy doesn’t say which lines are prefixes and suffixes. Press Ctrl+Alt+C, not Ctrl+C." };
    const h = item.mods.find(m => m.hidden); if (h && last?.use) { const made = S.why(P, { ...item, mods: item.mods.filter(m => m !== h) }, { use: last.use, omens: last.omens || [] }) ? null : S.ends(P, { ...item, mods: item.mods.filter(m => m !== h) }, { use: last.use, omens: last.omens || [] }, dice(1), 20).map(e => e.item.mods.find(m => m.hidden)).find(Boolean); if (made) Object.assign(h, { floor: made.floor, lord: made.lord, echo: made.echo }); }
    return { it: item, over: /^(Corrupted|Sanctified|Mirrored)\b/im.exec(text)?.[1].toLowerCase() }; }
  return { P, K, D, states, at, step, value, sells, results, going, shown, parse, start: () => build(D.start), build, ends };
}

// --- in words ---
const an = t => `${/^[AEIOU]/.test(t) ? "an" : "a"} ${t}`;
/* Lines that differ only in their rolls as one: "+31 to 45% to Fire Resistance", "added Cold Damage averaging 20 to 34". kin: every tier of it that could come; from and to are left out where the group has the lowest or the highest of them. */
function called(l, kin = l) { const first = t => { const m = one(t).match(/\((-?[\d.]+)-(-?[\d.]+)\)|\d+(?:\.\d+)?/); return !m ? [0, 0] : m[1] ? [+m[1], +m[2]] : [+m[0], +m[0]]; }, adds = /^Adds /.test(one(l[0])), mean = t => { const n = [...one(t).split(" / ")[0].matchAll(/\((-?[\d.]+)-(-?[\d.]+)\)|\d+(?:\.\d+)?/g)].map(m => m[1] ? [+m[1], +m[2]] : [+m[0], +m[0]]); return n.length > 1 ? [(n[0][0] + n[1][0]) / 2, (n[0][1] + n[1][1]) / 2] : n[0] || [0, 0]; }, f = adds ? mean : first;
  const lo = Math.min(...l.map(t => f(t)[0])), hi = Math.max(...l.map(t => f(t)[1])), low = Math.min(...kin.map(t => f(t)[0])), high = Math.max(...kin.map(t => f(t)[1])), all = lo <= low && hi >= high, els = [...new Set(l.map(t => one(t).match(/\b(Fire|Cold|Lightning)\b/)?.[1]).filter(Boolean))].sort(), what = one(l[0]).replace(/\b(Fire|Cold|Lightning)\b/, els.join(", ").replace(/, (?=[^,]*$)/, " or ") || "$1");
  const range = lo === hi ? `${lo}` : all && low !== high ? null : hi >= high ? `${lo} or more` : `${lo} to ${hi}`;
  if (adds) { const kind = what.split(" / ")[0].replace(/^Adds .*? to .*? (?=[A-Z])/, ""), more = what.split(" / ").slice(1).join(" / "); return `${range ? `Added ${kind} averaging ${range}` : `Any added ${kind}`}${more ? `, with ${plain(more)}` : ""}`; }
  const [head, ...tail] = what.split(" / "), put = (t, i) => { const all_ = l.map(x => { const m = one(x).split(" / ")[i]?.match(/\((-?[\d.]+)-(-?[\d.]+)\)|\d+(?:\.\d+)?/); return m ? m[1] ? [+m[1], +m[2]] : [+m[0], +m[0]] : null; }).filter(Boolean); if (!all_.length) return t; const a = Math.min(...all_.map(x => x[0])), b = Math.max(...all_.map(x => x[1])); let n = 0; return t.replace(NUM, x => n++ ? x : a === b ? a : `${a} to ${b}`); };
  return (range ? put(head, 0).replace(/^(\+?)([\d.]+) to [\d.]+(%?)/, (all, sign, a, pc) => range.endsWith("or more") ? `${sign}${a}${pc} or more` : all) : `Any ${plain(head)}`) + (tail.length ? `, with ${tail.map((t, i) => put(t, i + 1)).join(" and ")}` : ""); }
/* The same, each stretch of rolls by itself: "20% or more" for 20 to 24 and 30 or more read as if it held 25 to 29 too. */
function calls(l, all) { const size = t => [...one(t).split(" / ")[0].matchAll(/\((-?[\d.]+)-(-?[\d.]+)\)|-?\d+(?:\.\d+)?/g)].reduce((t, m) => t + (m[1] ? (+m[1] + +m[2]) / 2 : +m[0]), 0), mine = new Set(l.map(size)), out = []; let now = null;
  for (const n of [...new Set([...all, ...l].map(size))].sort((a, b) => a - b)) if (mine.has(n)) { if (!now) out.push(now = []); now.push(...l.filter(t => size(t) === n)); } else now = null; return out.map(x => called(x, all)); }
const plain = t => { const s = one(t).replace(NUM, "#").replace(/^[+-]?#%? ?(to (?!Level|maximum))?/, "").replace(/[+-]?#%? ?/g, ""); return s.trim(); };
/* A line as it stands on an item or in the plan, its middle roll for a range. */
const lineOf = m => one(m.text);
const counts = (c, m) => of(c).K.classOf(m) !== "x" && !m.hidden;
/* What a result changed, in words: lines that count and came or left; for the rest that it adds nothing. */
function change(c, from, o) { const same = (a, b) => a.text === b.text && a.side === b.side && a.made === b.made, left = [...o.it.mods], gone = from.mods.filter(m => { const i = left.findIndex(x => same(x, m)); if (i >= 0) { if (left[i].locked && !m.locked) return left[i] = { ...left[i], now: true }, false; left.splice(i, 1); return false; } return true; }), news = left.filter(m => !m.now), fixed = left.filter(m => m.now);
  return { news, gone, fixed }; }
function named(c, from, l) { const x = change(c, from, l[0]), many = l.flatMap(o => (o.all || [o.it]).map(it => change(c, from, { it }))), group = side => { const by = new Map(); for (const y of many) for (const m of y[side].filter(m => counts(c, m))) { const k = shape(m.range || m.text); by.set(k, [...(by.get(k) || []), m.range || m.text]); } return [...by.values()]; };
  const hidden = x.news.some(m => m.hidden), got = x.news.filter(m => counts(c, m)), lost = x.gone.filter(m => counts(c, m)), fixed = x.fixed.filter(m => counts(c, m)), list = l => l.join(" and ");
  const words = side => group(side).map(t => calls([...new Set(t)], kin(c, t[0])).join(" or ")), out = [];
  if (x.fixed.length) return fixed.length ? `It locks ${list(words("fixed"))}` : "It locks a line that adds nothing";
  if (got.length) out.push(list(words("news")) + (got.every(m => m.locked) && got.length ? ", locked" : "")); else if (hidden) out.push("A hidden line"); else if (x.news.length) out.push(x.news.length > 1 ? "Lines that add nothing" : `A ${x.news[0].side} that adds nothing`);
  if (lost.length) out.push(`${out.length ? "but it takes off" : "It takes off"} ${list(words("gone"))}`); else if (x.gone.length && !x.news.length) out.push(`It takes off a ${x.gone[0].side} that adds nothing`);
  return out.join(", ") || (o => o.it.runes.length > from.runes.length ? "The rune is in" : "Nothing changes")(l[0]); }
const kin = (c, text) => of(c).P.mods.filter(m => shape(m.text) === shape(text)).map(m => m.text);
/* A step's results as rows: what has the same words, the same next step and about the same worth is one. { name, q, v, it, next }. */
function rows(c, it, act) { const E = of(c), all = E.results(it, act), by = new Map(); for (const o of all) { const x = change(c, it, o), sig = l => l.filter(m => counts(c, m)).map(m => shape(m.range || m.text)).sort().join("+"), nx = E.step(o.it), k = [sig(x.news), sig(x.gone), sig(x.fixed), x.news.some(m => m.hidden), !sig(x.news) && !sig(x.gone) && !sig(x.fixed) ? x.news.map(m => m.side).join() + x.gone.map(m => m.side).join() : "", nx ? told(c, o.it, nx).replace(/“[^”]*”/g, "") : "sell"].join("|"); by.set(k, [...(by.get(k) || []), o]); }
  const out = []; for (const l of by.values()) { l.sort((a, b) => b.v - a.v); let now = null; for (const o of l) { if (now && near(now.v, o.v)) { now.l.push(o); } else out.push(now = { v: o.v, l: [o] }); } }
  const rows_ = out.map(g => { const q = g.l.reduce((t, o) => t + o.q, 0), v = g.l.reduce((t, o) => t + o.q * o.v, 0) / q, top = g.l.reduce((a, b) => b.q > a.q ? b : a); return { name: named(c, it, [top, ...g.l.filter(o => o !== top)]), q, v, it: top.it, next: E.step(top.it), l: g.l }; }).sort((a, b) => b.v - a.v || b.q - a.q);
  const join = same => { for (let i = 0; i < rows_.length; i++) for (let j = rows_.length - 1; j > i; j--) { const a = rows_[i], b = rows_[j]; if (a.name !== b.name || !same(a, b)) continue; const big = b.q > a.q ? b : a; Object.assign(a, { v: (a.v * a.q + b.v * b.q) / (a.q + b.q), q: a.q + b.q, it: big.it, next: big.next, l: [...a.l, ...b.l] }); rows_.splice(j, 1); } };
  join((a, b) => near(a.v, b.v));
  const sided = r => { const n = s => r.it.mods.filter(m => m.side === s).length, w = s => `${n(s)} ${n(s) === 1 ? s : `${s}es`}`; return `${w("prefix")}, ${w("suffix")}`; };
  // Two rows that read alike say how many lines the item then has of each side; alike in that too, they differ in what only the pasted item shows, and stand as one.
  for (const r of [...rows_]) { const twins = rows_.filter(x => x.name === r.name); if (twins.length > 1) for (const x of twins) x.also = sided(x); }
  join((a, b) => a.also === b.also); for (const r of rows_) if (rows_.filter(x => x.name === r.name).length < 2) delete r.also; return rows_; }
/* What to take at a reveal: every line that can come stands in one row, by what the item is worth with it, so the highest row offered is the one to take. What is worth as much as a line that adds nothing is
   the row "Any other line". [{ v, names, ids: the lines of it, rest, q }] best first. */
function ladder(c, it) { const E = of(c), { l, once, echo } = E.shown(it), dull = l.filter(x => !counts(c, E.K && x.it.mods.find(m => m.id === x.m.id && m.src === x.m.src) || x.m)), base = dull.length ? Math.min(...dull.map(x => x.v)) : -1, out = []; let now = null;
  for (const x of l) { const low = base >= 0 && near(x.v, base) && x.v >= base - .3; if (now && now.rest === low && (low || near(now.top, x.v))) { now.l.push(x); } else if (low && out.some(r => r.rest)) { (now = out.find(r => r.rest)).l.push(x); } else out.push(now = { top: x.v, l: [x], rest: low }); }
  return Object.assign(out.map(r => { const by = new Map(); for (const x of r.l) { const k = shape(x.m.text); by.set(k, [...(by.get(k) || []), x.m.text]); } const q = r.l.reduce((t, x) => t + x.q, 0); return { top: r.l.reduce((a, b) => b.q > a.q ? b : a).it, v: r.l.reduce((t, x) => t + x.v, 0) / r.l.length, lo: Math.min(...r.l.map(x => x.v)), hi: Math.max(...r.l.map(x => x.v)), rest: r.rest, q, names: r.rest ? [out.length > 1 ? "Any other line" : "Any line"] : [...by.values()].flatMap(t => calls(t, l.map(x => x.m.text).filter(y => shape(y) === shape(t[0])))), ids: new Set(r.l.map(x => x.m)) }; }).sort((a, b) => b.v - a.v), { once, echo }); }
/* A step in full, for the item in hand. */
function told(c, it, a) { if (!a) return "Sell it"; if (a.use === "Reveal") return "Reveal it at the Well of Souls"; const n = a.marks?.length || 1, rune = of(c).P.runes[a.use]; return rune ? `Put ${an(a.use)} in its socket` : `Use ${n > 1 ? `${n} ${a.use}s` : an(a.use)}${a.omens.length ? ` with ${a.omens.join(" and ")}` : ""}${a.marks ? `, on ${a.marks.map(i => `“${lineOf(it.mods[i])}”`).join(" and ")}` : ""}`; }
/* What a step uses up: [[material, how many]]. */
const uses = a => a.use === "Reveal" ? [] : [[a.use, a.marks?.length || 1], ...a.omens.map(o => [o, 1])];
/* How a step is done, where its name alone doesn't say. */
function how(c, it, a) { const E = of(c); if (/ Iron$| Hide$| Gold$/.test(a.use) && a.marks) return `Mark ${a.marks.length > 1 ? "both lines" : "that line"}, then reforge once at the Forgemaster’s Bench: ${a.marks.length > 1 ? "two new lines take their place" : "a new line takes its place"}. It can’t be marked again after that.`;
  if (E.P.runes[a.use]) return "It needs an empty rune socket. None there? Use an Artificer’s Orb first."; if (/^(Preserved|Ancient|Gnawed) /.test(a.use)) return "Then reveal it at the Well of Souls."; return ""; }

/* How a craft goes from this item on: played to the sale, every cost taken off. { up: how many end ahead of selling now, good, bad, mean, paid: 9 in 10 cost no more, nets, ends: [[item, sells]], need }. */
function odds(c, it, plays = 300, seed = 1, real = false) { const E = of(c), now = E.sells(it), nets = [], paid = [], ends = [], need = new Map(), met = new Map(), rng = dice(seed), many = [];
  for (let n = 0; n < plays; n++) { let x = it, cost = 0, i = 0; const used = {}; for (; i < 2000; i++) { const a = E.step(x); if (!a) break; if (a.use !== "Reveal") many[n] = (many[n] || 0) + 1; cost += a.cost; for (const [m, k] of uses(a)) used[m] = (used[m] || 0) + k; x = a.use === "Reveal" ? reveal(c, x, rng) : S.use(E.P, x, a, rng).item; const k = E.K.keyOf(x); if (!met.has(k)) met.set(k, 0); met.set(k, met.get(k) + 1); }
    nets.push(E.sells(x) - cost); paid.push(cost); ends.push(real ? [x, E.sells(x), cost] : null); for (const [m, k] of Object.entries(used)) need.set(m, [...(need.get(m) || []), k]); }
  const up = nets.filter(x => x > now), low = nets.filter(x => x <= now), mean = l => l.length ? l.reduce((a, b) => a + b, 0) / l.length : null, line = [...nets].sort((a, b) => a - b), pay = [...paid].sort((a, b) => a - b);
  return { up: up.length / plays, good: mean(up), bad: mean(low), mean: mean(nets), middle: line[plays >> 1], low: line[Math.floor(.1 * plays)], spent: mean(paid), paid: pay[Math.floor(.9 * plays)], worst: pay[Math.floor(.99 * plays)], nets: line, ends, need, met, steps: many.reduce((a, b) => a + (b || 0), 0) / plays }; }
/* A reveal as the page tells it: three offers, the highest row, and a second look where the omen gives one. */
function reveal(c, it, rng, told_) { const E = of(c), { l, once, echo } = E.shown(it), worth = new Map(l.map(x => [x.m.id + "/" + x.m.src, x.v])), best = o => o.reduce((a, b) => worth.get(b.id + "/" + b.src) > worth.get(a.id + "/" + a.src) ? b : a); let o = S.options(E.P, it, rng), b = best(o); if (echo && worth.get(b.id + "/" + b.src) < once) { o = S.options(E.P, it, rng); b = best(o); } return S.choose(it, b); }
return { of, told, how, uses, rows, ladder, odds, reveal, called, named, near, an, lineOf, counts, shape, dice, one, S };
})();
if (typeof module !== "undefined") module.exports = Plan;
