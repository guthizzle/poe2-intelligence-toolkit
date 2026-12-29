// Plays whole crafts for tools/craft_search.py and craft_batches.py: from the base to the sale, thousands of times, with the rules of app/sim.js. No page here.
// Reads one task from standard input and answers on standard output, both JSON. Fields of a task:
//   sim: folder of the simulator's data     prices: { material: div }     task: "route", "search" or "match"
//   crafts: [{ id, craft, guide, base, basePrice, sale, runs }]     sale: { share, upto, above }: what a sale brings of the listed price, up to a listed price of `upto`, and above that
//   items (match): [{ id, base, ilvl, rarity, lines: [{ side, made, text, locked }], runes: [text], ids: [crafts to try] }]
"use strict";
const fs = require("fs"), path = require("path"), S = require("./app/sim.js"), Proof = require("./app/proof.js");
const task = JSON.parse(fs.readFileSync(0, "utf8")), read = n => JSON.parse(fs.readFileSync(path.join(task.sim, `${n}.json`), "utf8"));
const index = read("index"), bases = new Map(index.bases.map(b => [b.name, b])), pools = {};
const poolOf = b => pools[b.pool] ||= S.prepare(read(b.pool), index.opens), cost = n => task.prices[n] ?? null;
const mean = l => l.reduce((a, b) => a + b, 0) / (l.length || 1), clone = x => structuredClone(x), ORDER = ["normal", "magic", "rare"];

const brings = (sale, list) => list > (sale.upto ?? Infinity) ? sale.above : sale.share;
/* What a craft's item is worth as it stands: what it lists for times what sales bring. Nothing for one that isn't as far as a finished one: a line hidden, or a
   magic item of a craft that ends in rare ones. */
function seller(c) { const asks = Proof.asks(c.craft, c.guide, cost), sale = c.sale || { share: 1 }, magic = c.magic ?? !c.guide.steps.some(s => S.kindOf(s.use || "", poolOf(bases.get(c.base))).type.match(/bone|forge|Regal|Exalted|Chaos|Alchemy|crafted/));
  if (!asks) return c.done ? () => null : null; return item => { if (item.mods.some(m => m.hidden || m.made === "mark") || !magic && item.rarity !== "rare") return null; const x = asks(item); return x && { row: x.row, list: x.div, div: x.div * brings(sale, x.div) }; }; }

/* What a try is worth that no price fits: a finished one the craft's lowest asking price (c.done, marked "finished"), a miss what the walkthrough says to list it at. */
function unread(c, how, say) { const sale = c.sale || { share: 1 }, m = /\b[Ll]ist .*?\bat (?:about )?(?:([\d.]+) (div|chaos)|what .*?\b(?:cost|paid))/.exec(say || "");
  const row = how === "done" && c.done ? "finished" : m ? "miss" : null, list = row === "finished" ? c.done : m ? m[1] ? +m[1] * (m[2] === "chaos" ? cost("Chaos Orb") || 0 : 1) : c.basePrice : 0; return row && { row, list, div: list * brings(sale, list) }; }

/* Plays one base after another. Each try: { spent (without the base), end, item, trail: [[step, worth now, spent so far]] }. The same number of a try has the same dice in
   every version of a craft, so two versions differ by what they do and less by luck. */
function plays(c, from, n) { const base = bases.get(c.base), P = poolOf(base), g = c.guide, worth = seller(c), out = [];
  for (let i = from; i < from + n; i++) { const rng = Proof.dice(1009 * (i + 1)), trail = []; let spent = 0, say = "", item = S.start(P, base, g, rng);
    const first = g.steps[0].when && !S.holds(item, g.steps[0].when) && S.find(g, item)?.to || g.steps[0].id;
    trail.push([first, worth(item)?.div || 0, 0, item.rarity === "magic" && g.start?.mods?.length ? 1 : 0]);
    const r = S.play(P, g, item, { rng, price: cost, from: first, watch: e => { spent += e.paid; say = e.s.next?.[e.at]?.say; if (!["done", "stop", "new"].includes(e.to)) trail.push([e.to, worth(e.item)?.div || 0, spent]); } });
    const x = worth(r.item) || unread(c, r.how, say); out.push({ spent: r.spent, how: r.how, why: r.why, end: x?.div || 0, list: x?.list || 0, row: x?.row ?? "nothing", trail }); }
  return out; }

/* When to sell instead of going on: at a step, sell what is already worth `high` or more, and what is worth `low` or less. Learned from half of the tries by what
   going on brought on average, and judged on the other half: a rule that only fits the luck of the first half shows no gain in the second. */
function settle(run, rule) { for (const [step, now, spent, start] of run.trail) { const r = rule[step]; if (r && !start && (now >= r.high || now <= r.low)) return { net: now - spent, spent, at: step, end: now }; } return { net: run.end - run.spent, spent: run.spent, at: null, end: run.end }; }
function stops(runs, order) { const half = runs.filter((_, i) => i % 2), rest = runs.filter((_, i) => !(i % 2)), rule = {}, score = (l, r) => mean(l.map(x => settle(x, r).net)); let best = score(half, rule);
  for (let turn = 0; turn < 2; turn++) for (const step of order.slice().reverse()) { const seen = half.flatMap(r => r.trail.filter(t => t[0] === step && !t[3]).map(t => t[1])).sort((a, b) => a - b); if (seen.length < 40) continue;
    const at = [...new Set([0.05, 0.1, 0.2, 0.3, 0.45, 0.6, 0.75, 0.85, 0.92, 0.97].map(q => seen[Math.floor(q * seen.length)]))];
    for (const [k, off] of [["high", Infinity], ["low", -1]]) for (const v of [off, ...at]) { const was = rule[step], next = { high: Infinity, low: -1, ...was, [k]: v }; if (next.low >= next.high) continue; const now = score(half, { ...rule, [step]: next }); if (now > best + 1e-9) { best = now; rule[step] = next; } } }
  const before = rest.map(r => settle(r, {}).net), after = rest.map(r => settle(r, rule).net), gain = after.map((x, i) => x - before[i]), sure = mean(gain) / (Math.sqrt(mean(gain.map(x => (x - mean(gain)) ** 2)) / gain.length) || 1);
  return sure > 2 && mean(gain) > 0.02 ? { rule, gain: mean(gain) } : { rule: {}, gain: 0 }; }

const stuck = runs => { const l = runs.filter(r => r.how === "stuck"); return l.length ? { share: l.length / runs.length, why: l[0].why || "a step that leads nowhere" } : null; };
function judged(c, runs, stop = true) { const s = stop ? stops(runs, c.guide.steps.map(x => x.id)) : { rule: {}, gain: 0 }, ends = runs.map(r => settle(r, s.rule)), nets = ends.map(e => e.net - c.basePrice), m = mean(nets), sorted = nets.slice().sort((a, b) => a - b), rows = {};
  runs.forEach((r, i) => { if (!ends[i].at) { const x = rows[r.row] ||= { n: 0, list: 0, brings: 0 }; x.n++; x.list += r.list; x.brings += r.end; } });
  // listed, orbs: every try sold where it ended, before any share is taken off: what a flat share says.
  return { n: runs.length, net: m, listed: mean(runs.map(r => r.list)), orbs: mean(runs.map(r => r.spent)), error: Math.sqrt(mean(nets.map(x => (x - m) ** 2)) / nets.length), spent: mean(ends.map(e => e.spent)), brings: mean(ends.map(e => e.end)), typical: sorted[sorted.length >> 1], loses: nets.filter(x => x < 0).length / nets.length, stuck: stuck(runs),
    // What a start may cost at most before the craft stops paying.
    breaks: m + c.basePrice, stop: Object.fromEntries(Object.entries(s.rule).map(([k, v]) => [k, { high: Number.isFinite(v.high) ? v.high : null, low: v.low >= 0 ? v.low : null }])), stopGain: s.gain, sold: ends.filter(e => e.at).length / ends.length,
    rows: Object.fromEntries(Object.entries(rows).map(([k, x]) => [k, { p: x.n / runs.length, list: x.list / x.n, brings: x.brings / x.n }])), nets: sorted.filter((_, i) => i % Math.ceil(sorted.length / 200) === 0) }; }

// --- other versions of a whole craft ---
const GRADES = [["Exalted Orb", "Greater Exalted Orb", "Perfect Exalted Orb"], ["Orb of Augmentation", "Greater Orb of Augmentation", "Perfect Orb of Augmentation"], ["Orb of Transmutation", "Greater Orb of Transmutation", "Perfect Orb of Transmutation"], ["Regal Orb", "Greater Regal Orb", "Perfect Regal Orb"], ["Chaos Orb", "Greater Chaos Orb", "Perfect Chaos Orb"],
  ["Preserved Jawbone", "Ancient Jawbone"], ["Preserved Rib", "Ancient Rib"], ["Preserved Collarbone", "Ancient Collarbone"], ["Sanguine Iron", "Sovereign Iron"], ["Incurable Hide", "Undying Hide"], ["Auric Gold", "Eternal Gold"]];
const LORDS = Object.keys(S.LORDS), ECHO = "Omen of Abyssal Echoes", RUNES = ["Greater Iron Rune", "Greater Storm Rune"];
/* Every craft that differs from this one by one decision: a material, an omen, a step left out, how good a revealed line has to be, another base. { says, craft } */
function versions(c, others) { const g = c.guide, P = poolOf(bases.get(c.base)), out = [], make = (says, f) => { const x = clone(g); f(x); out.push({ says, craft: { ...c, guide: x } }); };
  g.steps.forEach((s, i) => { const row = GRADES.find(l => l.includes(s.use)), type = S.kindOf(s.use || "", P).type;
    for (const use of row || []) if (use !== s.use && cost(use) != null) make(`${use} instead of ${s.use} in “${s.title}”`, x => { x.steps[i].use = use; });
    if (type === "bone") { const omens = s.omens || [], lord = omens.find(o => S.LORDS[o]), can = S.omensFor(s.use, P, { kind: bases.get(c.base).kind });
      if (omens.includes(ECHO)) make(`no Abyssal Echoes in “${s.title}”`, x => { x.steps[i].omens = omens.filter(o => o !== ECHO); }); else if (cost(ECHO) != null) make(`Abyssal Echoes in “${s.title}”`, x => { x.steps[i].omens = [...omens, ECHO]; x.steps.filter(y => y.use === "Reveal" && y.take === "damage").forEach(y => y.gain ??= 90); });
      for (const o of [null, ...LORDS]) if (o !== (lord || null) && (!o || can.includes(o) && cost(o) != null)) make(`${o || "no lord omen"} in “${s.title}”`, x => { x.steps[i].omens = [...omens.filter(y => !S.LORDS[y]), ...(o ? [o] : [])]; }); }
    if (s.use === "Reveal" && s.take === "damage" && g.steps.some(y => y.omens?.includes(ECHO))) for (const gain of [40, 90, 140, 190]) if (gain !== s.gain) make(`reroll the reveal when the best line adds under ${gain} damage`, x => { x.steps[i].gain = gain; });
    if (type === "rune") for (const use of RUNES) if (use !== s.use && P.runes[use] && cost(use) != null) make(`${use} instead of ${s.use}`, x => { x.steps[i].use = use; });
    // Not where every finished one has the same price: nothing would show what the step was good for.
    if (g.steps.length > 1 && Proof.asks(c.craft, g, cost) && s.use !== "Reveal" && type !== "bone") { const to = g.steps[i + 1]?.id || "done"; make(`without “${s.title}”`, x => { x.steps.splice(i, 1); x.steps.forEach(y => { (y.next || []).forEach(n => { if (n.go === s.id) n.go = to; }); if (y.first?.go === s.id) delete y.first; if (y.past === s.id) y.past = to; }); }); } });
  for (const o of others) if (o.base !== c.base && bases.get(o.base)?.kind === bases.get(c.base).kind && JSON.stringify(o.guide.start) === JSON.stringify(g.start)) out.push({ says: `on a ${o.base}`, craft: { ...c, base: o.base, craft: o.craft, basePrice: o.basePrice, sale: o.sale, guide: { ...clone(g), base: o.base } } });
  return out; }
/* The best whole craft that can be reached from this one. Each round plays every version from base to sale with the same dice; the few best are played again with new
   dice, and one is taken only when it is better there too, by more than luck. */
function search(c, others, { few = 240, many = 1600, keep = 4, rounds = 6, until }) { let now = c, base = 0; const path_ = [], tried = [];
  for (let round = 0; round < rounds; round++) { if (Date.now() > until) return { now, path: path_, tried, cut: true }; const start = 100000 * (round + 1), mine = plays(now, base, few), net = l => mean(l.map(r => r.end - r.spent)), was = net(mine) - now.basePrice, list = [];
    for (const v of versions(now, others)) { try { const l = plays(v.craft, base, few); if (stuck(l)?.share > 0.02) { tried.push([v.says, null, stuck(l).why]); continue; } list.push({ ...v, gain: net(l) - v.craft.basePrice - was }); } catch (e) { tried.push([v.says, null, String(e.message || e).slice(0, 160)]); } }
    list.sort((a, b) => b.gain - a.gain); let best = null; const mine_ = list.length ? plays(now, start, many) : [];
    for (const v of list.slice(0, keep)) { if (v.gain <= 0) break; const l = plays(v.craft, start, many), d = l.map((r, i) => r.end - r.spent - v.craft.basePrice - (mine_[i].end - mine_[i].spent - now.basePrice)), m = mean(d), e = Math.sqrt(mean(d.map(x => (x - m) ** 2)) / d.length); tried.push([v.says, m, e]); if (m > 2.5 * e && m > 0.03 && (!best || m > best.gain)) best = { ...v, gain: m }; }
    if (!best) break; path_.push({ says: best.says, gain: best.gain }); now = best.craft; base += few; }
  return { now, path: path_, tried }; }

// --- which craft an item came from ---
const itemOf = x => { const b = bases.get(x.base), P = poolOf(b), item = { ...S.blank(b, x.ilvl || 82, x.rarity), sockets: x.runes.length, runes: x.runes.map(t => ({ name: "", text: t })) }; for (const l of x.lines) item.mods.push(S.worded(P, l.text, l.side, l.made, l.locked ? { locked: true } : {})); return item; };
const cares = c => { const { made, locked, any, ...rest } = c; return any ? { any: any.map(cares) } : rest; };
function match(x) { const item = itemOf(x), out = []; for (const id of x.ids) { const c = byId[id], g = c.guide, need = g.start?.mods || []; if (ORDER.indexOf(item.rarity) < ORDER.indexOf(g.start?.rarity || "normal")) continue;
    if (!need.every(m => item.mods.some(y => S.fits(y, cares(m))))) continue; const worth = seller(c), w = worth?.(item); if (w) out.push({ craft: id, row: w.row, list: w.list, fits: need.length }); }
  return { id: x.id, damage: S.damage(item), defence: S.defence(item)[0]?.[1] ?? null, found: out.sort((a, b) => b.fits - a.fits) }; }

const byId = Object.fromEntries((task.crafts || []).map(c => [c.id, c])), out = [];
const row = (c, r, more = {}) => ({ id: c.id, base: c.base, ...r, ...more }), fail = (c, e) => ({ id: c.id, base: c.base, failed: String(e.message || e) });
if (task.task === "match") for (const x of task.items) { try { out.push(match(x)); } catch (e) { out.push({ id: x.id, found: [], failed: String(e.message || e) }); } }
else for (const c of task.crafts) { if (task.only && !task.only.includes(c.id)) continue; const t = Date.now(); try { if (!bases.has(c.base)) throw Error(`no data for ${c.base}`); if (!seller(c)) throw Error("its price table can't be read"); const first = judged(c, plays(c, 900000, c.runs));
    if (task.task === "route") { out.push(row(c, first, { ms: Date.now() - t })); continue; }
    const s = search(c, task.crafts, { until: t + (task.seconds || 40) * 1000 }), best = s.path.length ? judged(s.now, plays(s.now, 900000, c.runs)) : first; out.push(row(c, first, { best, bestBase: s.now.base, basePrice: s.now.basePrice, path: s.path, tried: s.tried.length, cut: !!s.cut, guide: s.path.length ? s.now.guide : null, ms: Date.now() - t })); } catch (e) { out.push(fail(c, e)); } }
process.stdout.write(JSON.stringify(out));
