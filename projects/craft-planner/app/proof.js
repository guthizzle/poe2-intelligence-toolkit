// The numbers behind a recipe: for each step of a walkthrough the line it is after, that line's weight among everything that can land, the chance, and what
// it costs to hit. Weights and rules come from sim.js; averages come from playing the whole walkthrough many times, always with the same dice.
const Proof = (() => {
const S = typeof Sim === "undefined" ? require("./sim.js") : Sim, FIXED = ["crafted", "bone", "socket", "rune"], ENDS = ["new", "stop"];
const dice = seed => () => { seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
const worth = item => S.damage(item) ?? (S.defence(item).reduce((s, x) => s + x[1], 0) || null);
const SLOT = new Set(["Exalted Orb", "Orb of Augmentation", "Regal Orb", "Orb of Transmutation"]); // a miss uses up a place, so trying again on the same item isn't the same roll
const missed = b => b.miss || ENDS.includes(b.go);

/* What a step is after: { how: "lines", lines } named lines, "worth" the option that adds the most damage or defence, "branch" an outcome that goes on, "any" nothing in particular. */
function aim(g, s) {
  const last = c => !c ? [] : [...(c.last ? c.last.any || [c.last] : []), ...[...(c.all || []), ...(c.any || [])].flatMap(last)];
  const named = s.want || (Array.isArray(s.take) ? s.take : (s.next || []).filter(b => !missed(b) && b.go !== "again").flatMap(b => last(b.if)));
  if (named.length) return { how: "lines", lines: named.flatMap(c => Object.keys(c).length === 1 && c.any ? c.any : [c]) };
  if (s.take === "damage") return { how: "worth", least: s.gain || 1 };
  return { how: (s.next || []).some(missed) ? "branch" : "any" }; }
const hit = (a, e, b) => a.how === "lines" ? e.came.some(m => a.lines.some(c => S.fits(m, c))) : a.how === "worth" ? (worth(e.item) || 0) - (worth(e.bare) || 0) >= a.least : a.how === "branch" ? !missed(b) : true;
const bare = (item, came) => ({ ...item, mods: item.mods.filter(m => !came.includes(m)) });

/* Every line one use can bring on this item: { lines: [{ text, side, tiers, weight, p, good, gain }], total, chance, gone, fixed, mixed }.
   good: the share of the line's rolls that is wanted. mixed: what goes is random too, so the weights belong to more than one pool. */
function pool(P, g, s, item) {
  const act = S.actOf(item, s), k = S.kindOf(s.use, P), a = aim(g, s), out = { lines: [], total: 0, chance: null, gone: [], fixed: null, mixed: false, side: null }; if (!s.use || S.why(P, item, act)) return out;
  const reveal = k.type === "reveal", odds = reveal ? null : S.odds(P, item, act); if (odds) out.gone = odds.gone;
  if (FIXED.includes(k.type) || act.hold) { out.fixed = act.hold ? "mark" : k.type; out.lines = odds.lines; if (k.type !== "bone" || odds.lines.length) out.chance = 1; return out; }
  let left = item; if (reveal) left = { ...item, mods: item.mods.filter(m => !m.hidden) }; else if (k.type === "forge") left = { ...item, mods: item.mods.filter((m, i) => !act.marks.includes(i) && !S.pending(m)) };
  else if (out.gone.length) { left = { ...item, mods: item.mods.filter(m => m !== out.gone[0][0]) }; out.mixed = out.gone[0][1] < 0.999; }
  if (S.RARE.has(k.type)) left = { ...left, rarity: S.RARE.get(k.type) };
  const h = reveal && item.mods.find(m => m.hidden), dark = h ? S.abyss(P, left, h.side, h.lord).map(m => ({ m, w: null, p: 0 })) : [], plain = h ? h.lord && dark.length ? [] : S.free(P, left, h.side, h.floor).map(m => ({ m, w: m.w, p: 0 }))
    : odds.lines.flatMap(l => l.tiers.map(t => ({ m: P.byId[t.id + "/" + l.src], w: P.byId[t.id + "/" + l.src]?.w, p: t.p }))).filter(x => x.m && x.w);
  out.total = plain.reduce((t, x) => t + x.w, 0); if (h) plain.forEach(x => x.p = x.w / out.total); out.side = h ? h.side : null;
  const more = k.type === "forge" ? { locked: true } : {}, made = h ? "abyss" : "roll", now = worth(left) || 0, many = k.type === "forge" && act.marks.length + item.mods.filter(S.pending).length > 1;
  const judge = m => { const tries = [0, 0.999999].map(x => S.line(m, () => x, made, more)), ok = l => { const item_ = { ...left, mods: [...left.mods, l] }; return hit(a, { came: [l], item: item_, bare: left }, S.branch(g, s, item_, [l])); };
    const ends = tries.map(ok); if (ends[0] === ends[1]) return +ends[0]; const rng = dice(7); let n = 0; for (let i = 0; i < 200; i++) n += ok(S.line(m, rng, made, more)); return n / 200; };
  const rows = new Map(); for (const { m, w, p } of [...plain, ...dark]) { const key = `${m.side}|${m.src}|${m.norm}`, r = rows.get(key) || { text: S.plain(m.text), side: m.side, src: m.src, tiers: [], weight: 0, p: 0 };
    const mid = S.line(m, () => 0.5, made, more), good = a.how === "any" ? 0 : judge(m); r.tiers.push({ tier: m.tier, level: m.level, text: m.text, weight: w, p, good, guess: m.weight == null, gain: (worth({ ...left, mods: [...left.mods, mid] }) || 0) - now }); r.weight += w || 0; r.p += p; rows.set(key, r); }
  out.lines = [...rows.values()].map(r => { r.tiers.sort((x, y) => y.level - x.level); r.good = r.tiers.filter(t => t.good).length; r.hitWeight = r.tiers.reduce((t, x) => t + (x.weight || 0) * x.good, 0); r.hitP = r.tiers.reduce((t, x) => t + x.p * x.good, 0); const set = r.good ? r.tiers.filter(t => t.good) : r.tiers; r.gain = set.reduce((t, x) => t + x.gain * (x.weight || 1), 0) / set.reduce((t, x) => t + (x.weight || 1), 0); return r; }).sort((x, y) => y.hitWeight - x.hitWeight || y.good - x.good || y.weight - x.weight);
  out.hitWeight = out.lines.reduce((t, r) => t + r.hitWeight, 0); if (!h && a.how !== "any" && out.lines.length) out.chance = out.lines.reduce((t, r) => t + r.hitP, 0); out.each = many || (s.omens || []).some(o => /Greater (Exalt|Annul)/.test(o)); return out; }

/* The chance that one of the three options is wanted. One comes from the bone's own list, each other one with the chance `share`. from: what pool() said about this reveal. */
function reveal(from, share, echo, n = 20000) { const rng = dice(11), plain = [], dark = []; from.lines.forEach((r, row) => r.tiers.forEach(t => t.weight == null ? dark.push({ row, w: 1, good: t.good }) : plain.push({ row, w: t.weight, good: t.good })));
  const wheel = l => { let x = 0; return { at: l.map(y => x += y.w), l, all: x }; }, a = wheel(plain), b = wheel(dark), spin = ({ at, l, all }) => { const x = rng() * all; let lo = 0, hi = at.length - 1; while (lo < hi) { const m = lo + hi >> 1; at[m] < x ? lo = m + 1 : hi = m; } return l[lo]; };
  let hits = 0; for (let i = 0; i < n; i++) { const seen = []; for (let k = 0; k < 30 && seen.length < 3; k++) { const o = spin(!a.all || (b.all && (!seen.length || rng() < share)) ? b : a); if (!o) break; if (seen.includes(o.row)) continue; seen.push(o.row); if (rng() < o.good) { hits++; break; } } }
  const p = hits / n; return echo ? 1 - (1 - p) ** 2 : p; }

/* Plays the walkthrough again and again. sells(item): what an item brings, asked for each finished one and each miss that is laid aside.
   more(ms) goes on for that long and says whether it is done; result() is what came of it. */
function study(P, g, base, { price = () => 0, basePrice = 0, sells = null, runs = 400, seed = 20261227 } = {}) {
  const rng = dice(seed), rows = new Map(g.steps.map(s => [s.id, { s, aim: aim(g, s), visits: 0, uses: 0, hits: 0, paid: 0, ways: (s.next || [{}]).map(() => 0), seen: [], examples: [], chase: 0, caught: 0, open: 0 }])), ends = {}, items = []; let spent = 0, bases = 0, n = 0, income = 0;
  const fresh = () => S.start(P, base, g, rng);
  function one() { let total = 0; const from = {}, r = S.play(P, g, fresh(), { rng, price, fresh: () => { total += basePrice; return fresh(); }, watch: e => { const x = rows.get(e.s.id); x.visits++; if (sells && ["new", "done"].includes(e.to)) income += sells(e.item); if (!e.used) return; x.uses++; x.paid += e.paid; if (e.at >= 0) x.ways[e.at]++;
      if (!(e.s.id in from)) from[e.s.id] = total; total += e.paid; const b = e.s.next?.[e.at] || {}, good = hit(x.aim, { ...e, bare: bare(e.item, e.came) }, b); if (good) { x.hits++; if (from[e.s.id] !== null) { x.chase += total - from[e.s.id]; x.caught++; from[e.s.id] = null; } }
      if (x.seen.length < 24 && x.uses % 3 === 1) x.seen.push(e.before); if (good ? x.examples.filter(y => y.good).length < 12 : !x.examples.length) x.examples.push({ ...e, good }); } });
    for (const id in from) if (from[id] !== null) { const x = rows.get(id); x.chase += total - from[id]; x.open++; }
    n++; ends[r.how] = (ends[r.how] || 0) + 1; spent += r.spent; bases += r.items; items.push({ how: r.how, v: worth(r.item), spent: r.spent + basePrice * r.items }); }
  const back = (s, b) => { const seen = new Set(), todo = [S.after(g, s, b.go)]; while (todo.length) { const id = todo.pop(), t = S.stepOf(g, id); if (!t || seen.has(id)) continue; if (id === s.id) return true; seen.add(id); (t.next || [{}]).forEach(x => todo.push(S.after(g, t, x.go))); } return false; };
  function result() { const done = ends.done || 0; let sum = 0; const per = g.start?.paste ? n : done || n; const start = basePrice * bases / per; sum = start;
    const steps = g.steps.map((s, i) => { const x = rows.get(s.id), k = S.kindOf(s.use, P).type, first = x.examples.find(y => y.good) || x.examples[0], sum_ = first ? pool(P, g, s, first.before) : null;
      const exact = sum_?.chance != null && !sum_.each && !sum_.fixed && x.aim.how !== "any" && (s.count || 1) === 1 ? x.seen.map(y => pool(P, g, s, y).chance).filter(c => c != null) : [], p = sum_, certain = x.aim.how === "any" || (p?.fixed && x.aim.how !== "branch"), shares = k === "reveal" && first && !certain ? P.shares.map(x => reveal(sum_, x, first.before.mods.find(m => m.hidden)?.echo)) : null, chance = certain ? 1 : shares ? shares[1] : exact.length ? exact.reduce((t, c) => t + c, 0) / exact.length : x.uses ? x.hits / x.uses : null;
      const miss = (s.next || []).filter((b, j) => x.aim.how === "lines" || x.aim.how === "worth" ? !(b.if?.last || (b.if?.all || []).some(c => c.last)) : missed(b)), again = !certain && miss.some(b => back(s, b) && !(SLOT.has(k) && S.after(g, s, b.go) === s.id)), anew = !again && !certain && miss.some(b => b.go === "new"), self = again && miss.filter(b => back(s, b)).every(b => S.after(g, s, b.go) === s.id);
      const all = x.examples.filter(y => y.good === first?.good).map(y => ({ y, p: exact.length ? pool(P, g, s, y.before) : p })).sort((a, b) => Math.abs(a.p.chance - chance) - Math.abs(b.p.chance - chance)), example = all[0]?.y, item = example?.before, each = S.names(s, item ? S.actOf(item, s) : { marks: [] });
      const cost = each.reduce((t, m) => t + (price(m) || 0), 0), row = { s, i, aim: x.aim, item, example, pool: all[0]?.p || null, kind: k, names: each, cost, blind: each.some(m => price(m) == null), certain, chance, sim: { uses: x.uses, hits: x.hits }, range: shares ? { low: Math.min(...shares), high: Math.max(...shares) } : null, again, anew, self,
        lands: x.caught / Math.max(1, x.caught + x.open), label: item ? S.label(P, item, S.actOf(item, s)) : "missing", chase: x.caught ? x.chase / x.caught : null, ways: (s.next || [{}]).map((b, j) => ({ ...b, to: S.after(g, s, b.go), p: x.uses ? x.ways[j] / x.uses : 0 })), reach: x.uses / per, spend: x.paid / per };
      sum += row.spend; row.total = sum; return row; });
    return { n, done: done / n, ends, bases: bases / per, start, spent: spent / per, all: sum, income: sells ? income / per : null, steps, items, tries: bases, hits: done }; }
  return { more(ms = 30) { const until = Date.now() + ms; do one(); while (n < runs && Date.now() < until); return n >= runs; }, get share() { return n / runs; }, result }; }
const within = (p, share) => p >= 1 ? 1 : Math.ceil(Math.log(1 - share) / Math.log(1 - p)); // tries until that share of people has hit

/* What an item of a craft lists for: item => { div, guess, row }, nothing for one no price fits, and nothing at all when the craft has no prices that can be read.
   c: the craft of the list, for its price table. By its lines where the walkthrough has `sells`: each [{ if, row, price }] a condition, the start of a row of the table and a
   pattern for the price in it; a changed table so never gives a wrong sum. Else by its damage or defence. In the top quarter of a row the price leans towards the
   next one, so that 599 isn't priced like 550. guess: the table says so, or it stands between two rows. row: the row's words, or its lower edge. */
const listAt = c => c?.prices ? c.prices.head.findIndex(h => /list at/i.test(h)) : -1;
function byLines(c, g, cost) { const at = listAt(c); if (!g.sells || at < 0) return null;
  const l = g.sells.map(s => { const row = c.prices.rows.find(r => r[0].startsWith(s.row)), m = new RegExp((s.price || "([\\d.]+)") + "\\s*(chaos|div)?").exec(row?.[at] || ""); return m && { if: s.if, row: row[0], div: +m[1] * (m[2] === "chaos" ? cost("Chaos Orb") || 0 : 1) }; });
  return l.every(Boolean) ? item => l.find(s => S.holds(item, s.if)) : null; }
/* By damage or defence: the walkthrough's own table, or the craft's: [[least, div, guess]], best first, and floor: [div, guess] for what is under all of them. */
function table(c, g, cost) { if (g.worth) return g.worth; const at = listAt(c); if (at < 0) return [];
  const read_ = r => { const m = /([\d.]+) (div|chaos)/.exec(r[at] || ""), d = m && +m[1] * (m[2] === "chaos" ? cost("Chaos Orb") || 0 : 1); return d > 0 ? [d, /guess/i.test(r[at])] : null; }, low = c.prices.rows.find(r => /^(below|under) /i.test(r[0]));
  const l = c.prices.rows.filter(r => r !== low).map(r => [+(/^\D{0,12}?([\d,]{3,6})\b/.exec(r[0])?.[1] || "").replace(/,/g, ""), ...(read_(r) || [0])]).filter(([a, b]) => a >= 300 && b > 0); if (l.length + !!low !== c.prices.rows.length && l.length < 3) return [];
  l.sort((a, b) => b[0] - a[0]); l.floor = low && read_(low); return l; }
function asks(c, g, cost) { const by = byLines(c, g, cost); if (by) return item => { const x = by(item); return x?.div ? { div: x.div, guess: false, row: x.row } : null; };
  const all = table(c, g, cost); if (!all.length && !g.values?.length) return null;
  return item => { const own = g.values?.find(x => S.holds(item, x.if)), t = own?.worth || all, v = S.damage(item, own?.ele) ?? S.defence(item)[0]?.[1]; if (!t.length || v == null) return null;
    const rows = [...t, ...(t.floor ? [[0, ...t.floor]] : [])], i = rows.findIndex(([a]) => v >= a); if (i < 0) return null; const [low, d, unsure] = rows[i], [top, more] = rows[i - 1] || [], wide = Math.min(top - low, ...(rows[i - 2] ? [rows[i - 2][0] - top] : [])) / 4, lean = top && more > d ? Math.max(0, 1 - (top - v) / wide) : 0;
    return { div: d + (more - d || 0) * lean, guess: !!unsure || lean > 0, row: (own ? "special " : "") + low }; }; }

return { aim, pool, study, reveal, within, worth, dice, asks, table };
})();
if (typeof module !== "undefined") module.exports = Proof;
