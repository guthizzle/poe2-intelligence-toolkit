// What to do with a weapon that sells by its damage, worked out from the very lines it has: its price now, what every step open to it makes of it on average, and what each result comes to.
// The list of crafts, the map, the page for an item in hand, the printed plan (tools/craft.py show) and the played crafts (weapon_run.js) all ask this one file, so they can't disagree.
// It needs no page: it also runs in Node. craft.calc is made by weapon_run.js: { lines, steps, first, curve, asks, levels, share, item level }.
const Weapon = (() => {
const number = /\d+(?:\.\d+)?/g, mid = t => t.replace(/\((-?[\d.]+)-(-?[\d.]+)\)/g, (_, a, b) => String(Math.round((+a + +b) / 2))), low = t => t.replace(/\((-?[\d.]+)-(-?[\d.]+)\)/g, "$1"), high = t => t.replace(/\((-?[\d.]+)-(-?[\d.]+)\)/g, "$2");
const shape = t => t.replace(/[+-]?\d+(\.\d+)?/g, "#").replace(/\s+/g, " ").trim().toLowerCase(), size = t => { const n = (t.split(" / ")[0].match(number) || []).map(Number); return n.length ? n.reduce((a, b) => a + b) / n.length : 0; };
const FULL = 3;   // prefixes, and suffixes, on a rare weapon
/* Whether a step is worth doing: it has to bring clearly more than selling now, and twice what it costs, as the prices are only known to within about half. */
const pays = (step, sells) => step.worth > sells + Math.max(.2, .15 * sells, step.cost);

/* What a line adds: flat and increased physical damage, other damage, attack speed. */
function adds(text) { const r = { flat: 0, inc: 0, el: 0, speed: 0 }; for (const t of mid(text).split(" / ")) { let m; if (m = t.match(/^Adds ([\d.]+) to ([\d.]+) (\w+) Damage$/)) r[m[3] === "Physical" ? "flat" : "el"] += (+m[1] + +m[2]) / 2; else if (m = t.match(/^([\d.]+)% increased Physical Damage$/)) r.inc += +m[1]; else if (m = t.match(/^([\d.]+)% (increased|reduced) Attack Speed$/)) r.speed += m[2] === "reduced" ? -m[1] : +m[1]; } return r; }
/* The kind of a damage line, where the elements do the same: null for one that adds no damage. */
const kindOf = l => l.speed < 0 ? "slow" : l.el ? "element" : l.flat ? "flat" : l.inc ? "inc" : null;

/* The step to take, or null to sell: what brings most, but of two that bring about the same the one that puts less at risk. */
function pick(l, now) { let best = null; for (const s of l) if (pays(s, now) && (!best || s.worth - .15 * s.cost > best.worth - .15 * best.cost)) best = s; return best; }
const made = new Map(), had = new WeakMap(), of = c => { if (!had.has(c)) had.set(c, of_(c)); return had.get(c); }, of_ = c => { const k = [c.id, c.at, c.calc.under, c.calc.asks, c.calc.steps.map(s => s.cost)].join("|"); if (!made.has(k)) { if (made.size > 20) made.clear(); made.set(k, solver(c)); } return made.get(k); };   // by what it is, not by the object: the store hands out a new copy each time
function solver(c) {
  const K = c.calc, W = c.weapon, half = k => W.hit[k] ? (W.hit[k][0] + W.hit[k][1]) / 2 : 0, phys = half("Physical"), other = half("Fire") + half("Cold") + half("Lightning") + half("Chaos");
  const L = K.lines.map(([side, bone, w, level, tier, groups, family, best, text, lords], id) => ({ id, lords: lords || [], side, bone: !!bone, w, level, tier, groups, family, best: !!best, text, mask: groups.reduce((m, g) => m | 1 << g, 0), ...adds(text) }));
  const P = L.filter(l => l.side === 0), S = L.filter(l => l.side === 1 && !l.bone), B = P.filter(l => l.bone), R = P.filter(l => !l.bone);
  const damage = (flat, inc, el, speed) => ((phys + flat) * (1 + (inc + W.runes) / 100) * 1.2 + el + other) * (1 + speed / 100) * W.rate;
  const power = it => { let f = 0, i = 0, e = 0, s = 0; for (const x of it.p) { f += x.l.flat; i += x.l.inc; e += x.l.el; s += x.l.speed; } for (const x of it.s) s += x.l.speed;   // a bone's prefix can slow it
    return damage(f, i, e, s); };
  /* What it asks by its damage: the cheapest with the same +levels on sale now, as one line that always rises, each point over 3% of damage either way, as one odd listing says little. An ask more than twice
     the one below it counts as twice: one bow at a mirror made every bow above the next worth half a mirror. What it sells for is the share of that the owner's own sales brought.
     One price for the profit, for the reveal's order and for the tag: with two, the page ranked lines one way and then asked another (eight readers, 2027-01-01). */
  const points = []; for (const [d, v] of K.asks) { const was = points.at(-1); points.push([d, Math.max(was ? was[1] : 0, was && was[1] >= 5 ? Math.min(v, 2 * was[1]) : v, .01)]); }
  const line = d => { if (!points.length) return 0; const i = points.findIndex(p => p[0] >= d); if (i < 0) return points.at(-1)[1] * d / points.at(-1)[0]; if (!i) return points[0][1]; const [a, u] = points[i - 1], [b, v] = points[i]; return b > a ? u * (v / u) ** ((d - a) / (b - a)) : v; };
  const part = a => { const l = K.under, i = l.findIndex(x => x[0] >= a); if (i < 0) return l.at(-1)[1]; if (!i) return l[0][1]; const [x, u] = l[i - 1], [y, v] = l[i]; return u + (v - u) * (a - x) / (y - x); };   // the share of an ask that is counted
  const asking = new Float64Array(2400), table = new Float64Array(2400); for (let d = 0; d < table.length; d++) { let t = 0; for (let k = -3; k <= 3; k++) t += Math.log(line(d * (1 + k / 100)) || 1e-9); asking[d] = Math.min(Math.exp(t / 7), (points.find(p => p[0] >= d) || [0, Infinity])[1]);   // never above a stronger one on sale
    table[d] = Math.max(d ? table[d - 1] : 0, asking[d] * part(asking[d])); }
  const at_ = (t, d) => t[Math.max(0, Math.min(t.length - 1, Math.round(d)))], price = d => at_(table, d), ask = d => .97 * at_(asking, d);
  const sells = it => K.levels && ![...it.s, ...it.p].some(x => /to Level of/.test(x.l.text)) ? 0 : price(power(it));   // a Chaos Orb can take the +levels off: nobody has said what it sells for then
  const taken = l => l.reduce((m, x) => m | x.l.mask, 0), pools = new Map();
  /* The prefixes that can come beside these groups, from a step that takes lines of this level and up: a line's best tier can always come. */
  const free = (mask, floor, suffix = false) => { const k = mask + "," + floor + "," + suffix; if (!pools.has(k)) { const l = (suffix ? S : R).filter(x => (x.level >= floor || x.best) && !(x.mask & mask) && x.w > 0); pools.set(k, { l, sum: l.reduce((t, x) => t + x.w, 0) }); } return pools.get(k); };
  /* The same with lines alike in all that counts as one: what a fractured line gives is all that matters of it. */
  const few = (mask, floor) => { const k = mask + ":" + floor; if (!pools.has(k)) { const f = free(mask, floor), by = new Map(); for (const x of f.l) { const g = [x.flat, x.inc, x.el, x.mask].join(), y = by.get(g); if (y) y.w += x.w; else by.set(g, { ...x }); } const l = [...by.values()], n = f => Float64Array.from(l, f); pools.set(k, { l, sum: f.sum, w: n(x => x.w), flat: n(x => x.flat), inc: n(x => x.inc), el: n(x => x.el) }); } return pools.get(k); };
  const at = (l, more) => ({ l, lk: false, bn: false, ...more }), key = it => it.p.map(x => x.l.id * 4 + (x.lk ? 2 : 0) + (x.bn ? 1 : 0)).sort((a, b) => a - b).join() + "|" + it.s.map(x => x.l.id * 2 + (x.lk ? 1 : 0)).sort((a, b) => a - b).join();
  const known = new Map(K.known || []);   // what the example's own way was worked out at comes with the page: 3 s of work otherwise
  /* What an item brings: sold now, or by its best step. Omen of Whittling isn't weighed: it added 3% to a craft, and made every reveal depend on which line it would take off later. */
  function value(it) { const k = key(it), had = known.get(k); if (had !== undefined) return had; const now = sells(it); const go = pick(steps(it), now), v = go ? go.worth : now; known.set(k, v); return v; }
  const cost = (s, it) => s.cost + (s.omen && it.s.length < FULL ? s.omenCost : 0), omens = (s, it) => s.omen && it.s.length < FULL ? [s.omen] : [];
  /* Every step this item can take: { s, marks, cost, worth: what it brings on average after all costs, its own too }. */
  function steps(it) { const out = [], mask = taken(it.p), locked = it.p.some(x => x.lk) || it.s.some(x => x.lk), open = it.p.length < FULL;
    for (const s of K.steps) {
      if (s.kind === "add" && open) { const f = free(mask, s.floor); if (f.sum) out.push({ s, cost: cost(s, it), worth: f.l.reduce((t, l) => t + l.w * value({ ...it, p: [...it.p, at(l)] }), 0) / f.sum - cost(s, it) }); }
      if (s.kind === "bone" && open && ![...it.p, ...it.s].some(x => x.bn)) { const r = reveal(it, s.floor), pay = cost(s, it); out.push({ s, cost: pay, worth: r.worth - pay }); if (B.length) for (const [name, lord, price] of K.lords || []) if (B.some(x => kindOf(x) && x.lords.includes(lord) && !(x.mask & mask))) out.push({ s, lord: [name, lord], cost: pay + price, worth: reveal(it, s.floor, lord).worth - pay - price });
        if (s.echoCost) out.push({ s, echo: r.worth, cost: pay + s.echoCost, worth: r.l.reduce((t, x) => t + x.q * Math.max(x.v, r.worth), 0) - pay - s.echoCost }); }
      if (s.kind === "forge" && !locked && !open) for (const marks of sets(it.p)) out.push({ s, marks, cost: s.cost * marks.length, worth: forge(it, marks, s) - s.cost * marks.length });
    } return out; }
  const sets = l => [...l.map(x => [x]), ...l.flatMap((x, i) => l.slice(i + 1).map(y => [x, y]))];
  /* The marked lines give way to as many new ones, which are fractured. Only on full prefixes: with room left, filling it first costs next to nothing and shows more of what to mark. Nothing follows it then. */
  function forge(it, marks, s) { const rest = it.p.filter(x => !marks.includes(x)), mask = taken(rest), f = few(mask, s.floor); let F = 0, I = 0, E = 0, V = 0, t = 0; for (const x of rest) { F += x.l.flat; I += x.l.inc; E += x.l.el; V += x.l.speed; } for (const x of it.s) V += x.l.speed;
    const A = phys + F, M = 1 + (I + W.runes) / 100, speed = (1 + V / 100) * W.rate, top = table.length - 1, all = (g, flat, inc, el) => { let u = 0; for (let i = 0; i < g.w.length; i++) { const d = ((A + flat + g.flat[i]) * (M + (inc + g.inc[i]) / 100) * 1.2 + el + g.el[i]) * speed + .5 | 0; u += g.w[i] * table[d < top ? d : top]; } return u / g.sum; };
    E += other; if (marks.length === 1) return all(f, 0, 0, E); for (const a of f.l) { const g = few(mask | a.mask, s.floor); t += a.w / f.sum * all(g, a.flat, a.inc, E + a.el); } return t; }
  /* A reveal: three lines of different kinds, one of them surely a bone's own and each other one with the chance `share`. { worth, l: [{ l, v, q: how often it is the best of the three }] } best first. */
  const shown = new Map();
  function reveal(it, floor, lord = "") { const k = key(it) + "|" + floor + lord; if (shown.has(k)) return shown.get(k); const mask = taken(it.p), n = lord ? [] : free(mask, floor).l, d = B.filter(x => !(x.mask & mask) && (!lord || x.lords.includes(lord))), l = [...n.map(x => [x, x.w, 0]), ...d.map(x => [x, 0, 1])].map(([x, a, b]) => ({ l: x, a, b, v: value({ ...it, p: [...it.p, at(x, { bn: true })] }) })).sort((x, y) => y.v - x.v || y.l.level - x.l.level);
    if (lord && new Set(l.map(x => x.l.family)).size <= 3) { l.forEach((x, i) => x.q = i ? 0 : 1); const r = { worth: l[0].v, l }; shown.set(k, r); return r; }   // all it can offer is offered
    const fam = new Map(); for (const x of l) if (!fam.has(x.l.family)) fam.set(x.l.family, fam.size); const N = fam.size, A = new Float64Array(N), D = new Float64Array(N); let a = 0, b = 0; for (const x of l) { x.f = fam.get(x.l.family); A[x.f] += x.a; D[x.f] += x.b; a += x.a; b += x.b; } const sa = a, sb = b, SA = A.slice(), SB = D.slice(), h = K.share;
    /* The chance that all three are among the lines still counted in A and D. */
    const all = () => { let t = 0; const first = sb ? D : A, one = sb || sa, plays = !sb ? [[A, A, SA, SA, sa, sa, 1]] : [[D, D, SB, SB, sb, sb, h * h], [D, A, SB, SA, sb, sa, h * (1 - h)], [A, D, SA, SB, sa, sb, h * (1 - h)], [A, A, SA, SA, sa, sa, (1 - h) * (1 - h)]]; for (const [X, Y, sx, sy, mx, my, q] of plays) { let y_ = 0; for (let i = 0; i < N; i++) y_ += Y[i]; for (let i = 0; i < N; i++) if (first[i]) for (let j = 0; j < N; j++) if (j !== i && X[j]) { const r = my - sy[i] - sy[j], m = mx - sx[i]; if (r > 1e-9 && m > 1e-9) t += q * first[i] / one * X[j] / m * (y_ - Y[i] - Y[j]) / r; } } return t; };
    let was = all(), worth = 0; const sum = was || 1; for (let i = 0; i < l.length;) { let j = i; while (j < l.length && Math.abs(l[j].v - l[i].v) < 1e-9) { A[l[j].f] -= l[j].a; D[l[j].f] -= l[j].b; if (A[l[j].f] < 1e-9) A[l[j].f] = 0; j++; } const now = all(), q = (was - now) / sum, part = l.slice(i, j), m = part.reduce((t, x) => t + x.a / (sa || 1) + x.b / (sb || 1), 0); for (const x of part) { x.q = q * (x.a / (sa || 1) + x.b / (sb || 1)) / m; worth += x.q * x.v; } was = now; i = j; }
    const r = { worth, l }; shown.set(k, r); return r; }
  /* Every result of a step: [{ q, it, news: [lines], v }]. */
  function results(it, step) { const { s, marks } = step, mask = taken(it.p), out = [];
    if (s.kind === "add") { const f = free(mask, s.floor); for (const l of f.l) out.push({ q: l.w / f.sum, it: { ...it, p: [...it.p, at(l)] }, news: [l] }); }
    if (s.kind === "bone") { const l = reveal(it, s.floor, step.lord?.[1]).l, again = step.echo == null ? 0 : l.reduce((t, x) => t + (x.v < step.echo ? x.q : 0), 0); for (const x of l) out.push({ q: (step.echo != null && x.v < step.echo ? 0 : x.q) + again * x.q, it: { ...it, p: [...it.p, at(x.l, { bn: true })] }, news: [x.l] }); }
    if (s.kind === "forge") { const rest = it.p.filter(x => !marks.includes(x)), m = taken(rest), f = few(m, s.floor), put = (q, l) => out.push({ q, it: { ...it, p: [...rest, ...l.map(x => at(x, { lk: true }))] }, news: l }); for (const a of f.l) { if (marks.length === 1) { put(a.w / f.sum, [a]); continue; } const g = few(m | a.mask, s.floor); if (!g.sum) put(a.w / f.sum, [a]); for (const b of g.l) put(a.w / f.sum * b.w / g.sum, [a, b]); } }
    for (const o of out) { o.v = value(o.it); o.sells = sells(o.it); } return out; }
  /* The one decision: { sells, power, go: the best step with what it brings, or null to sell, others: the rest, best first }. */
  function best(it) { const now = sells(it), l = steps(it).sort((a, b) => b.worth - a.worth), go = pick(l, now); return { it, sells: now, power: power(it), worth: go ? go.worth : now, go, others: l.filter(s => s !== go) }; }
  let own = 1e6; const named = new Map();
  /* A line of a real item, with its own numbers: its tier says which others it keeps out and when Whittling takes it. */
  function read(text, side, more = {}) { const k = side + text; if (!named.has(k)) { const sh = shape(text), n = size(text), like = [...L, ...K.made.map(([side, , , level, tier, groups, family, , text]) => ({ side, level, tier, groups, family, text, mask: groups.reduce((m, g) => m | 1 << g, 0) }))].filter(l => l.side === side && shape(mid(l.text)) === sh), fits = like.find(l => n >= size(low(l.text)) * .99 && n <= size(high(l.text)) * 1.01) || like.filter(l => size(low(l.text)) <= n).sort((a, b) => size(b.text) - size(a.text))[0] || like[0];
      named.set(k, { id: own++, side, w: 0, level: fits?.level ?? null, tier: fits?.tier, family: fits?.family, groups: fits?.groups || [], mask: fits?.mask || 0, text, ...adds(text) }); } return at(named.get(k), more); }
  const start = () => { const it = { p: [], s: [] }; for (const [text, side, locked] of [...K.start, ...(K.first ? [[mid(K.first.text), K.first.side]] : [])]) it[side ? "s" : "p"].push(read(text, side, { lk: !!locked })); return it; };
  return { known, L, free, price, ask, sells, power, value, steps, results, reveal, best, read, start, cost, omens, key, at };
}

// --- results as rows a person can read ---
const ELEMENT = /^Adds .* (Fire|Cold|Lightning) Damage$/, avg = l => l.el || l.flat, near = (a, b) => Math.min(a, b) >= .7 * Math.max(a, b) || Math.abs(a - b) < 1;
/* A run of tiers of one kind in words, from its number up to the next better run's: "Added Fire or Cold Damage averaging 50 to 76", "110 to 154% increased Physical Damage". from 0: every weaker one too; to null: every better one. */
function called(l, from, to, elements) { const k = kindOf(l[0]), what = k === "flat" ? "Physical" : [...new Set(elements || l.map(x => x.text.match(ELEMENT)?.[1]).filter(Boolean))].sort().join(", ").replace(/, (?=[^,]*$)/, " or "), none = !from && to == null;
  if (k === "slow") return `Increased Physical Damage with reduced Attack Speed${from ? `, ${from}% or more` : ""}${to == null ? "" : `, under ${to}%`}`;
  if (k === "inc") return none ? "Any increased Physical Damage" : !from ? `Increased Physical Damage under ${to}%` : to == null ? `${from}% or more increased Physical Damage` : `${from} to ${to - 1}% increased Physical Damage`;
  return none ? `Any added ${what} Damage` : `Added ${what} Damage averaging ${!from ? `under ${to}` : to == null ? `${from} or more` : `${from} to ${to}`}`; }
/* The elements that can still come: one on the item keeps its kind off. */
const elements = out => [...new Set(out.map(o => o.news[0].text.match(ELEMENT)?.[1]).filter(Boolean))];
const rank = o => o.news[0].inc && !o.news[0].flat ? o.news[0].inc : avg(o.news[0]), cut = (a, b) => /inc|slow/.test(kindOf(b.news[0])) && +high(a.news[0].text).match(number)[0] < +low(b.news[0].text).match(number)[0] ? +low(b.news[0].text).match(number)[0] : Math.round((rank(a) + rank(b)) / 2);
/* What to take of three: every line that can come stands in one row, by what the next screen says the item is worth with it, so the highest row that's offered is the one to take.
   [{ v, lo, hi, cells: { kind: "84 to 92%" }, named: [other lines worth a row], rest: any other line }], best first; heads: the kinds.
   again: what a second look at three other lines brings, for who used the Echoes omen. */
const KINDS = { inc: "Increased Physical", both: "Physical with Accuracy", slow: "Physical, slower attacks", flat: "Added Physical, average", element: "Added", other: "" };
function ladder(c, it, step) { const S = of(c), every = S.results(it, step), came = every.filter(o => o.q > 0), never = every.filter(o => !(o.q > 0)), els = elements(came).sort(), part = (t, x) => t.replace(/\((-?[\d.]+)-(-?[\d.]+)\)/g, (_, a, b) => String(Math.round(+a + (b - a) * x))), points = [], seen = new Set();
  const kind = l => { const k = kindOf(l); return !k ? "other" : k === "inc" && / to Accuracy/.test(l.text) ? "both" : k; };
  // A tier can be wide (65 to 84%), and its best roll worth half as much again as its worst: each is looked at from end to end.
  for (const o of came) { const l = o.news[0], k = kind(l); for (const x of k === "other" ? [.5] : [0, .1, .2, .3, .4, .5, .6, .7, .8, .9, 1]) { const text = part(l.text, x), key = k === "element" ? text.replace(ELEMENT, t => t.replace(/Fire|Cold|Lightning/, "")) : text; if (seen.has(key)) continue; seen.add(key); const e = S.read(text, 0, { bn: true }), now = { ...it, p: [...it.p, e] }, b = S.best(now); points.push({ k, l, n: rank({ news: [e.l] }), v: b.worth, by: b.worth, raw: b.worth }); } }
  for (const k of Object.keys(KINDS)) if (k !== "other") { let most = 0; for (const x of points.filter(x => x.k === k).sort((a, b) => a.n - b.n)) x.by = x.v = most = Math.max(most, x.v); }   // a better roll never stands lower
  const others = points.filter(x => x.k === "other").sort((a, b) => a.by - b.by), base = others.length ? others[0] : null, like = (a, b) => Math.abs(a - b) <= Math.max(.5, .08 * Math.max(a, b)), rest = points.filter(x => base && like(x.by, base.by)), list = points.filter(x => !rest.includes(x)).sort((a, b) => b.by - a.by), groups = []; let now = null;
  for (const x of list) { if (now && (base && (now.top > base.by) !== (x.by > base.by) ? false : x.by >= .8 * now.top || now.top - x.by < .8)) now.l.push(x); else groups.push(now = { top: x.by, l: [x] }); } groups.forEach((g, i) => g.l.forEach(x => x.row = i));
  const lines = {}; for (const k of Object.keys(KINDS)) if (k !== "other") lines[k] = points.filter(x => x.k === k).sort((a, b) => a.n - b.n);
  let either = false; const same = lines.both.length && lines.inc.length && lines.both.every(x => { const y = lines.inc.reduce((m, z) => Math.abs(z.n - x.n) < Math.abs(m.n - x.n) ? z : m); return Math.abs(y.n - x.n) > 4 || Math.abs(y.by - x.by) <= Math.max(1, .1 * x.by); }); if (same) { either = true; lines.inc = [...lines.inc, ...lines.both].sort((a, b) => a.n - b.n); lines.both = []; }   // told apart only where it matters
  for (const l of Object.values(lines)) for (let i = 1; i < l.length - 1; i++) if (l[i].row != null && l[i - 1].row === l[i + 1].row && l[i - 1].row !== l[i].row && Math.abs(l[i].by - l[i - 1].by) <= Math.max(1, .15 * l[i].by)) l[i].row = l[i - 1].row;   // one number out of step with both its neighbours by next to nothing
  groups.forEach((g, i) => g.l = points.filter(x => x.row === i && !rest.includes(x)));
  const cell = (k, i) => { const l = lines[k], u = k === "flat" || k === "element" ? "" : "%", by = u ? 1 : .5, up = x => Math.ceil(x / by) * by, down = x => Math.floor(x / by) * by, out = []; for (let a = 0; a < l.length; a++) { if (l[a].row !== i || rest.includes(l[a])) continue; let b = a; while (b + 1 < l.length && l[b + 1].row === i) b++; const edge = (x, y) => x.l === y.l || y.n - x.n <= 2 ? up((x.n + y.n) / 2) : null, from = a ? edge(l[a - 1], l[a]) ?? down(l[a].n) : never.some(o => kind(o.news[0]) === l[a].k && rank(o) < l[a].n) ? down(l[a].n) : 0, /* a weaker one can be offered too, but something better always stands beside it */ to = b < l.length - 1 ? (e => e == null ? up(l[b].n) : e - by)(edge(l[b], l[b + 1])) : null; /* only rolls that can come: 92% in a row stood for what starts at 170% */ out.push(!from && to == null ? "any" : to == null ? `${from}${u} or more` : !from ? `${to}${u} or less` : from >= to ? `${from}${u}` : `${from} to ${to}${u}`); a = b; } return out.reverse().join(", or "); };
  const plain = l => { const by = new Map(); for (const x of l) { const sh = shape(x.l.text); by.set(sh, [...(by.get(sh) || []), x.l]); } return [...by.values()].map(t => { const lo = t.reduce((a, b) => size(a.text) <= size(b.text) ? a : b), hi = t.reduce((a, b) => size(a.text) >= size(b.text) ? a : b), a = low(lo.text).match(number) || [], b = high(hi.text).match(number) || []; let i = -1; return low(lo.text).replace(number, x => (i++, b[i] && b[i] !== x ? `${x} to ${b[i]}` : x)); }); };
  const mean = l => l.reduce((t, x) => t + x.v, 0) / l.length, ends = l => ({ lo: Math.min(...l.map(x => x.raw)), hi: Math.max(...l.map(x => x.raw)) }), rows = groups.map((g, i) => ({ v: mean(g.l), ...ends(g.l), by: g.top, cells: Object.fromEntries(Object.keys(lines).map(k => [k, cell(k, i)])), named: plain(g.l.filter(x => x.k === "other")) })); if (rest.length) rows.push({ v: mean(rest), ...ends(rest), by: Math.max(...rest.map(x => x.by)), cells: {}, named: [], rest: true }); rows.sort((a, b) => b.by - a.by);
  rows.heads = Object.fromEntries(Object.keys(lines).filter(k => rows.some(r => r.cells[k])).map(k => [k, k === "element" ? `Added ${els.join(", ").replace(/, (?=[^,]*$)/, " or ")}, average` : k === "inc" && either ? "Increased Physical, with or without Accuracy" : KINDS[k]])); return rows; }
/* A step's results as rows, best first: { name, q, v, sells, out: one of it worth as much as they are on average, next }. What is worth about as little as a line that adds nothing is one row, the last. */
function rows(c, it, step) { const S = of(c), out = S.results(it, step).filter(o => o.q > 0), total = l => l.reduce((t, o) => t + o.q, 0), els = elements(out), groups = [];
  if (step.s.kind === "forge" && step.marks.length > 1) { const marks = [0, 1, 2, 5, 10, 20, 50, 100, 200, 500], by = new Map(); for (const o of out) { const k = marks.filter(m => o.v >= m).length; by.set(k, [...(by.get(k) || []), o]); } for (const l of by.values()) { const d = l.map(o => S.power(o.it)); groups.push({ l, name: `Two new lines, ${tens(Math.min(...d))} to ${tens(Math.max(...d))} damage per second` }); } }
  else { const kinds = new Map(), dull = out.filter(o => !kindOf(o.news[0])), least = dull.length ? Math.max(...dull.map(o => o.v)) : -1, low = []; for (const o of out) { if (o.v <= 1.1 * least + .5) { low.push(o); continue; } const k = kindOf(o.news[0]); kinds.set(k, [...(kinds.get(k) || []), o]); } if (low.length) groups.push({ l: low, name: "Any other line" });
    for (const [k, l] of kinds) { l.sort((a, b) => rank(a) - rank(b)); const runs = []; let now = null; for (const o of l) { if (now && near(Math.min(now.lo, o.v), Math.max(now.hi, o.v))) { now.l.push(o); now.lo = Math.min(now.lo, o.v); now.hi = Math.max(now.hi, o.v); } else runs.push(now = { l: [o], lo: o.v, hi: o.v }); }
      const weaker = low.filter(o => kindOf(o.news[0]) === k).sort((a, b) => rank(b) - rank(a))[0]; runs.forEach((r, i) => { const below = i ? runs[i - 1].l.at(-1) : weaker, up = runs[i + 1]; groups.push({ l: r.l, name: called(r.l.map(o => o.news[0]), below ? cut(below, r.l[0]) : 0, up ? cut(r.l.at(-1), up.l[0]) : null, els) }); }); } }
  const mean = (l, f) => l.reduce((t, o) => t + o.q * f(o), 0) / total(l);
  return groups.map(g => { const v = mean(g.l, o => o.v), rep = [...g.l].sort((a, b) => Math.abs(a.v - v) - Math.abs(b.v - v) || b.q - a.q)[0]; return { q: total(g.l), v, sells: mean(g.l, o => o.sells), lo: Math.min(...g.l.map(o => o.v)), hi: Math.max(...g.l.map(o => o.v)), out: rep, next: next(c, rep), name: g.name, rest: g.name === "Any other line" }; }).sort((a, b) => a.rest - b.rest || b.v - a.v || b.q - a.q); }
const tens = n => Math.round(n / 10) * 10;
/* What comes after a result, in a few words. */
function next(c, o) { const b = of(c).best(o.it); return b.go ? short(c, o.it, b.go) : "sell it"; }
const an = t => `${/^[AEIOU]/.test(t) ? "an" : "a"} ${t}`;
const short = (c, it, g) => `${g.marks?.length > 1 ? `${g.marks.length} ${g.s.use}s` : an(g.s.use)}`;
const ECHO = "Omen of Abyssal Echoes", with_ = (c, it, g) => [...of(c).omens(g.s, it), ...(g.lord ? [g.lord[0]] : []), ...(g.echo != null ? [ECHO] : [])];
/* A step in full, for the item in hand. */
const told = (c, it, g) => { const o = with_(c, it, g), on = g.marks ? `, on ${g.marks.map(x => `“${mid(x.l.text)}”`).join(" and ")}` : ""; return `Use ${g.marks?.length > 1 ? `${g.marks.length} ${g.s.use}s` : an(g.s.use)}${o.length ? ` with ${o.join(" and ")}` : ""}${on}${g.s.kind === "bone" ? ", then reveal it" : ""}`; };
/* What to ask: what the cheapest as strong asks, then down to what the profit counts on. */
function tags(c, b) { const first = of(c).ask(b.power); return first > 1.15 * b.sells && first - b.sells > .5 ? [first, Math.sqrt(first * b.sells), b.sells] : [Math.max(first, b.sells), .8 * b.sells]; }
/* How often the item ends ahead of selling it now when the page is followed to the sale, every cost taken off, what it brings then and otherwise: 400 plays from here. */
function odds(c, it, plays = 400) { const S = of(c), now = S.sells(it), met = new Map(), ends = []; let seed = 1; const rng = () => { seed = (seed * 48271) % 2147483647; return seed / 2147483647; };
  const at = x => { const k = S.key(x); if (!met.has(k)) { const b = S.best(x); let t = 0; if (b.go) { b.l = S.results(x, b.go); b.up = b.l.map(o => t += o.q); } met.set(k, b); } return met.get(k); };
  for (let n = 0; n < plays; n++) { let x = it, paid = 0; for (let i = 0; i < 12; i++) { const b = at(x); if (!b.go) break; paid += b.go.cost; const q = rng() * b.up.at(-1); x = b.l[Math.min(b.l.length - 1, b.up.findIndex(u => u >= q))].it; } ends.push(S.sells(x) - paid); }
  const line_ = [...ends].sort((a, b) => a - b); const up = ends.filter(x => x > now), low = ends.filter(x => x <= now), mean = l => l.length ? l.reduce((a, b) => a + b, 0) / l.length : null; return { up: up.length / ends.length, good: mean(up), bad: mean(low), mean: mean(ends), middle: line_[line_.length >> 1] }; }
/* How a step is done, where its name alone doesn't say. */
const how = g => g.s.kind === "forge" ? `Mark ${g.marks.length > 1 ? "both lines" : "that line"}, then reforge once at the Forgemaster’s Bench: ${g.marks.length > 1 ? "two new lines take their place" : "a new line takes its place"}. It can’t be marked again after that.` : g.s.kind === "bone" ? "Then reveal it at the Well of Souls." : "";
/* What a step uses up: [[material, how many]]. */
const uses = (c, it, g) => [[g.s.use, g.marks?.length || 1], ...with_(c, it, g).map(o => [o, 1])];
/* A copied item as the solver's: { it } or { no: why it can't be worked out }. */
function parse(c, item) { const S = of(c), it = { p: [], s: [] }; let hidden = null; const head = item.text.split(/\n-{4,}/)[0], level = +(item.text.match(/Item Level: (\d+)/) || [])[1];
  if (c.base && !head.split("\n").some(t => t.trim() === c.base || t.includes(c.base) && /Magic|Normal/.test(head))) return { no: `That isn’t ${an(c.base)}. This page is for ${c.base} only.` };
  if (level && level < c.level) return { no: `It is item level ${level}. The best lines need ${c.level} or more, so these steps and prices don’t hold for it.` };
  if (/Forgemark/i.test(item.text)) return { it, marked: true };
  if (item.mods.some(m => !m.side && !/unrevealed/i.test(m.text))) return { no: "That copy doesn’t say which lines are prefixes and suffixes. Press Ctrl+Alt+C, not Ctrl+C." };
  for (const m of item.mods) { if (/unrevealed|^desecrated (prefix|suffix)/i.test(m.text)) { hidden = m.side || "prefix"; continue; } it[m.side === "suffix" ? "s" : "p"].push(S.read(m.text, m.side === "suffix" ? 1 : 0, { lk: !!m.locked, bn: !!m.bone })); }
  const levels = item.mods.filter(m => /to Level of/.test(m.text)).map(m => m.text).sort().join(); if (levels !== c.calc.levels) return { no: `The price here is for ${c.calc.levels || "one without +levels"} only. ${levels ? `Yours has ${levels}` : "Yours has no +levels"}, so ask Claude what it brings.` };
  const side = hidden || /unrevealed/i.test(item.text) && "prefix"; return { it, hidden: side === "prefix" && it.p.length > 2 ? "suffix" : side }; }
return { of, odds, ladder, tags, how, rows, told, uses, parse, next, short, called, kindOf, mid, low, high, shape, size, adds, tens, an };
})();
if (typeof module !== "undefined") module.exports = Weapon;
