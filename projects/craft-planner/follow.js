// Follows a craft's page to the letter with real items, for tools/craft_follow.py: the page of the app is opened without a browser, every step is read from what it
// says there, done with the game's rules (sim.js), and its result is told to the page again, by pasting the item or by pressing the result that fits it.
// Reads one JSON object: { craft: as the page gets it, openers, sim: folder of the pools, starts: [items], tries, seed, way: "paste" | "press" }. Writes { plays, faults }.
"use strict";
const fs = require("fs"), path = require("path"), S = require("./sim.js");
const dice = seed => () => { seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };

// --- the page, without a browser ---
global.Views = {}; global.document = { activeElement: null, getElementById: () => null }; const C = require("./app/crafts.js");
function open(craft, openers) { const hear = {}, kept = {}; let told = () => {}, view; const el = { innerHTML: "", classList: { add() {} }, addEventListener: (t, f) => { hear[t] = f; }, querySelector: () => null, querySelectorAll: () => [], contains: () => false };
  const tell = () => told({ docs: Object.entries(kept).map(([id, d]) => ({ id, data: () => d })) }), db = { doc: k => ({ set: async d => { kept[k.split("/")[1]] = d; }, delete: async () => { delete kept[k.split("/")[1]]; } }), collection: () => ({ onSnapshot: f => { told = f; tell(); } }) };
  const ctx = { href: (...p) => p.join("/"), title() {}, changed() {}, toast() {}, copy() {}, waiting: () => "", go: (...p) => view.route(p), watch: async (f, say) => say({ crafts: [craft], openers, tries: [], chaos: 1 }), db: Promise.resolve(db) };
  view = Views.crafts.mount(el, ctx);
  return { el, view, put(m) { for (const k in kept) delete kept[k]; kept.x = m; tell(); view.route(["crafts"]); view.route(["make", "x"]); }, item: () => kept.x, press: (n, what = "got") => hear.click({ target: { closest: () => ({ dataset: { [what]: String(n) } }) } }), paste: (text, id = "cr-paste") => hear.submit({ preventDefault() {}, target: { id, querySelector: () => ({ value: text }) } }) }; }
const words = html => html.replace(/<\/(p|h2|h3|li|td|small|div|button)>/g, "\n").replace(/<[^>]*>/g, "").replace(/&#(\d+);/g, (_, n) => String.fromCharCode(n));

// --- the item as the game copies it ---
const lineOf = m => String(m.text).replace(/\n/g, " / ");
function copied(item) { const of = m => `{ ${m.hidden ? "Desecrated Modifier" : `${m.locked ? "Fractured " : ""}${m.made === "abyss" ? "Desecrated " : m.made === "craft" ? "Crafted " : ""}${m.side === "prefix" ? "Prefix" : "Suffix"} Modifier "of it" (Tier: ${m.tier || 1})`} }\n${m.hidden ? "Unrevealed" : m.text}`;
  const bare = { ...item, runes: [] }, all = S.damage(bare), rate = item.stats?.rate;
  return [`Item Class: ${item.kind}\nRarity: ${item.rarity[0].toUpperCase() + item.rarity.slice(1)}\nIts Name\n${item.base}`, ...(all ? [`Physical Damage: ${Math.round(all / rate)}-${Math.round(all / rate)}\nAttacks per Second: ${rate}`] : []), `Item Level: ${item.ilvl}`, item.mods.map(of).join("\n")].join("\n--------\n"); }

// --- a person comparing a line with the page's words ---
const NUMBER = /-?\d+(?:\.\d+)?/g, shape = t => t.replace(/[+-]?\d+(\.\d+)?/g, "#").toLowerCase().trim(), nums = t => (t.match(NUMBER) || []).map(Number), mean = t => { const n = nums(t); return n.length ? n.reduce((a, b) => a + b) / n.length : 0; };
/* Whether a line is what the page calls so: "85% increased X or better", "50 to 84% increased X", "Added X averaging 14 to 23", or the line itself. null: the words aren't understood. */
function fits(said, line) { const own = [line, ...line.split(" / ")]; let m;
  said = said.replace(/, fractured$/, "").replace(/ \(or .*\)$/, "").trim();
  if (m = said.match(/^Added (.*?) averaging ([\d.]+) (?:or more|to ([\d.]+))$/)) return own.some(l => { const x = l.match(/^Adds (\d+) to (\d+) (.*)$/); return x && x[3] === m[1] && (+x[1] + +x[2]) / 2 >= +m[2] * .995 && (!m[3] || (+x[1] + +x[2]) / 2 < +m[3] + 1); });
  if (m = said.match(/^\+?(\d+) to (\d+)(%? .*)$/)) return own.some(l => { const x = l.match(/^\+?(\d+)(%? .*)$/); return x && x[2] === m[3] && +x[1] >= +m[1] && +x[1] <= +m[2]; });
  const open_ = / or better$/.test(said), t = said.replace(/ or better$/, ""); return own.some(l => shape(l) === shape(t) && (/to Level of/.test(t) ? mean(l) === mean(t) : open_ ? mean(l) >= mean(t) * .995 : mean(l) === mean(t))); }
/* The lines a result's name speaks of. */
const named = name => [...name.replace(/, both fractured$/, "").matchAll(/(?:^|(?:, but loses | and |: |Loses ))((?:Added .*? averaging [\d.]+ (?:or more|to [\d.]+)|\+?\d+ to \d+%? .*?|[+\d].*?|Adds .*?)(?: or better)?)(?=, but loses| and |, fractured|, one of|, but below|$)/g)].map(m => m[1]);

module.exports = { fits, named, copied, open, words }; if (require.main !== module) return;

// --- following it ---
const task = JSON.parse(fs.readFileSync(0, "utf8")), { craft, openers = [], starts, tries, seed = 1, way } = task, read = n => JSON.parse(fs.readFileSync(path.join(task.sim, `${n}.json`), "utf8")), index = read("index"), base = index.bases.find(b => b.name === craft.base), P = S.prepare(read(base.pool), index.opens, index.reveals || S.SHARES);
const build = s => { const item = { ...S.blank(base, s.ilvl || craft.level, s.rarity), sockets: Math.max(s.sockets || 0, S.sockets(base.kind)) }; for (const l of s.lines) item.mods.push(S.worded(P, l.text, l.side, l.made || "roll", l.locked ? { locked: true } : {})); return item; };
const plain = item => ({ rarity: item.rarity, ilvl: item.ilvl, sockets: item.sockets, runes: (item.runes || []).map(r => r.name), lines: item.mods.map(m => ({ text: m.text, side: m.side, made: m.made, locked: !!m.locked, ...(m.hidden ? { hidden: true } : {}) })) });
const page = open(craft, openers), at = n => craft.places.find(p => p.n === n), faults = new Map(), fault = (kind, where, says) => { const k = kind + "|" + where, f = faults.get(k); if (f) f.times++; else faults.set(k, { kind, where, says, times: 1 }); };
/* The lines the page says to mark, as places on the item: its own words when it was pasted, else the lines of a side that aren't among those the page counts. */
function marksOf(p, item, text, m) { if (!p.marks) return null; const head = text.split("\n")[0].split(", on ")[1] || "", also = text.match(/^Replace (.*?) too:/m)?.[1] || "", took = [], many = +(head.match(/(\d+) of “|^(\d+) (?:prefix|suffix)/)?.slice(1).find(Boolean) || 0);
  const quoted = [...(head + (also && !head.includes(also) ? " " + also : "")).matchAll(/“([^”]*)”/g)].map(x => x[1]), one = /\bone of “/.test(head) ? 1 : many || quoted.length;
  for (const q of quoted) { const i = item.mods.findIndex((x, i) => !took.includes(i) && (lineOf(x) === q || !m.item && shape(lineOf(x)).endsWith(shape(q.replace(/…/g, "0")).replace(/^#%? ?/, "")))); if (i < 0) fault("the page names a line that isn’t on the item", p.n, `“${q}”, on ${item.mods.map(lineOf).join("; ")}`); else took.push(i); }
  const by = head.match(/(\d+|the) (prefix|suffix)(?:es)? that adds? little or nothing/); if (by) { const good = (m.lines || p.lines).filter(x => x[4]).map(x => x[4]), dull = item.mods.map((x, i) => i).filter(i => { const x = item.mods[i]; return x.side === by[2] && !x.locked && !took.includes(i) && !good.some(g => fits(g + " or better", lineOf(x))); }); took.push(...dull.slice(0, +by[1] || 1)); }
  return by ? took : took.slice(0, Math.max(one, p.each || 1)); }
/* The order a reveal's lines are taken in, from the page's words: [[words, whether the line is it]], and what to do when none is there. */
let row = null;   // which button of the list it was
/* Whether a line is what a reveal's list calls so, besides the page's other words: "any Accuracy Rating", "Accuracy Rating under +237", "added Cold Damage averaging under 20". */
function listed(said, line) { const own = line.split(" / ")[0], kind = t => shape(own).replace(/^adds # to #/, "added").replace(/^#%? (to )?/, "") === t.toLowerCase(), adds = /^Adds /.test(own), size = adds ? mean(own) : nums(own)[0]; let m;
  if (m = said.match(/^Any (.*)$/)) return kind(m[1]); if (m = said.match(/^(.*?)(?: averaging)? under [+-]?([\d.]+)%?$/)) return kind(m[1]) && size < +m[2]; return fits(said, line); }
function pick(text, l, p, html = page.el.innerHTML) { const list = html.match(/<ol class="got order">(.*?)<\/ol>/)?.[1]; row = null;
  if (list) { const names = [...list.matchAll(/<button data-take="(\d+)">(.*?)<\/button>/g)].map(x => [words(x[2]).trim(), +x[1]]), at_ = o => { const n = names.find(([w]) => w !== "Any other line" && listed(w, lineOf(o))) || names.find(([w]) => w === "Any other line"); return n ? n[1] : Infinity; }, all = l.map(at_), best = Math.min(...all); if (best < Infinity) { row = best; return all.indexOf(best); } }
  const wants = html.match(/<ol class="order">(.*?)<\/ol>/)?.[1], said = wants ? [...wants.matchAll(/<li>(.*?)<\/li>/g)].map(x => words(x[1]).trim()) : [...(text.match(/^Take “.*$/m)?.[0].split(/ if it’s offered|: it is sure/)[0] || "").matchAll(/“([^”]*)”/g)].map(x => x[1]);
  for (const w of said) { const i = l.findIndex(o => /^Any (of the three|other line)/.test(w) || fits(w, lineOf(o))); if (i >= 0) return i; }
  const not = text.match(/take any line but (.*?): a low one/i)?.[1], ok = l.map((o, i) => i).filter(i => !not || !not.split(/ or /).some(n => n.replace(/^added /, "").toLowerCase().split(" with ").every(w => shape(lineOf(l[i])).includes(w)))), dmg = o => S.damage({ ...S.blank(base, 82, "rare"), mods: [o] }) || 0;
  return /adds most damage/.test(text) ? l.reduce((b, o, i) => dmg(o) > dmg(l[b]) ? i : b, 0) : ok[0] ?? 0; }
/* The button that says what happened: the one naming most of the new lines. Two that say the same are told apart by nobody. */
function button(was, item, results) { const new_ = item.mods.filter(m => !was.mods.some(x => lineOf(x) === lineOf(m) && !!x.locked === !!m.locked)), score = r => { if (!r.place) return 0; const side = r.name.match(/^(?:A|Another) (prefix|suffix) that adds little/)?.[1]; if (side && new_.length && !new_.some(m => m.side === side)) return -1; const two = r.name.match(/^Two lines of (.*?), both/)?.[1]; if (two) return new_.filter(m => shape(lineOf(m)).includes(two.replace(/^added /, "").toLowerCase())).length > 1 ? 2.5 : -1; const l = /little or nothing/.test(r.name) ? [] : named(r.name.split(", but loses")[0]), left = [...new_]; for (const w of l) { const i = left.findIndex(m => fits(w, lineOf(m))); if (i < 0) return -1; left.splice(i, 1); } return l.length + (!l.length && /little or nothing|stay as they are|hidden line/.test(r.name) ? .5 : 0); };
  const all = results.map((r, i) => [score(r), i]).sort((a, b) => b[0] - a[0]), top = all.filter(x => x[0] === all[0][0]).map(x => x[1]); return { i: all[0][0] < 0 ? -1 : top[0], twins: top.map(i => results[i]) }; }
/* What else could be done to an item the page sells: every step of the plan that works on it, done `many` times to it. A worthless line is one the page doesn't count. */
const acts = [...new Map(craft.places.filter(p => p.use && p.use !== "Reveal").map(p => [[p.use, ...(p.omens || []), !!p.marks].join(), p])).values()], tried = new Map(), LOOKED = 6, many = 40;
function further(item, p, m, rng) { const good = (m.lines || p.lines).filter(x => x[4]).map(x => x[4]), out = []; if ((tried.get(p.n) || 0) >= LOOKED) return out; tried.set(p.n, (tried.get(p.n) || 0) + 1);
  const free = side => item.mods.map((x, i) => i).filter(i => item.mods[i].side === side && !item.mods[i].locked), dull = l => l.filter(i => !good.some(g => fits(g + " or better", lineOf(item.mods[i])))).slice(0, 2);
  const marked = ["prefix", "suffix"].flatMap(side => { const l = free(side), d = dull(l); return [...(d.length > 1 ? [d] : []), ...l.map(i => [i])]; });   // each line by itself too, also one the page counts: a weak Cold line ended a craft where a worthless one was replaced for 4 div more
  for (const a of acts) for (const marks of a.marks ? marked : [null]) { const side = marks && item.mods[marks[0]].side, act = { use: a.use, omens: a.omens || [], ...(side ? { marks } : {}) }; if (S.why(P, item, act)) continue;
    const ends = [...Array(many)].map(() => S.use(P, item, act, rng).item); if (ends.some(x => x.mods.some(y => y.hidden))) continue; out.push({ step: [a.use, ...(a.omens || [])].join(" with ") + (side ? `, on ${marks.map(i => lineOf(item.mods[i])).join(" and ")}` : ""), cost: (a.cost || 0) / (a.each || 1) * (marks?.length || a.each || 1), ends: ends.map(plain) }); }
  return out; }
const plays = [], met = new Map();   // the items met at each reveal, with what the page said for each
/* Every line a reveal can show, on a spread of the items met there, and how the page ranks them: luck brings up the rare ones too seldom to find a wrong order among them.
   Gives { n, met: how many crafts came there, items: [{ item, lines, ends: [item with the line], to, rank, pairs: [[line taken, line passed over, chance in one reveal]] }] }. */
const SPREAD = 6;
function reveals() { return [...met].map(([n, l]) => { const p = at(n), one = [...new Map(l.map(x => [x.item.mods.map(lineOf).join("; "), x])).values()].sort((a, b) => S.damage(a.item) - S.damage(b.item)), some = one.length <= SPREAD ? one : [...Array(SPREAD)].map((_, i) => one[Math.round(i * (one.length - 1) / (SPREAD - 1))]);
  return { n, met: l.length, items: some.map(({ item, text, html }) => { const mods = S.offerable(P, item), lines = mods.map(m => S.line(m, () => .5, "abyss")), rank = lines.map(o => { row = null; pick(text, [o], p, html); return row; }), num = new Map(mods.map((m, i) => [m, i])), pairs = new Map();
    const takes = set => { const top = Math.min(...set.map(i => rank[i] ?? Infinity)); return top < Infinity ? set.filter(i => rank[i] === top) : [set[pick(text, set.map(i => lines[i]), p, html)]]; };
    const sets = S.threes(P, item, m => num.get(m)) || (() => { const draw = S.offers(P, item, dice(5)); return [...Array(3000)].map(() => [draw().map(m => num.get(m)), 1 / 3000]); })();
    for (const [set, chance] of sets) { const took = takes(set); for (const i of took) for (const j of set) if (i !== j) { const k = i * lines.length + j; pairs.set(k, (pairs.get(k) || 0) + chance / took.length); } }
    return { item: plain(item), lines: lines.map(lineOf), rank, ends: lines.map(o => plain(S.choose(item, o))), to: lines.map(o => C.placeOf(craft, p, C.item(copied(S.choose(item, o))))?.n ?? null), pairs: [...pairs].map(([k, c]) => [Math.floor(k / lines.length), k % lines.length, c]) }; }) }; }); }
(async () => { await new Promise(setImmediate);   // the page has its store
for (let n = 0; n < tries; n++) { const rng = dice(7919 * (n + 1) + 104729 * seed), first = craft.places[0]; let item = build(starts[n % starts.length]), spent = craft.cost; const steps = []; let end = "sell";
  page.put({ craft, at: first.n, paid: craft.cost, steps: [], began: "2026-01-01T00:00:00Z", ended: null }); if (way === "paste") page.paste(copied(item));
  const told_ = () => words(page.el.innerHTML.split('<section class="card item">')[0]).replace(/\n+/g, "\n").trim();
  for (let uses = 0;; uses++) { if (/^Paste your item/.test(told_())) page.paste(copied(item)); if (/Paste it here for the price/.test(told_())) page.paste(copied(item), "cr-dps");   // where the page asks for it, everybody does
    const m = page.item(), p = m.at == null ? null : at(m.at), text = told_(), step = { n: p?.n ?? null, item: plain(item) }; steps.push(step);
    if (!p) { end = "no plan"; step.from = steps.at(-2)?.n; break; } step.said = text.split("\n")[0]; if (!p.use || /^(Sell it|Stop here|Finished)/.test(text)) { const asks = text.match(/(?:list it at (?:about |just under )?|bring )(-?[\d.,]+) div/) || text.match(/The profit counts on only (?:about )?([\d.,]+) div/); step.text = text; step.like = m.like ?? p.n; step.power = C.power(craft, item.mods.map(lineOf)); step.beside = step.power && item ? C.closest(craft, step.power) : null; step.further = further(item, p, m, rng); step.asks = asks ? +asks[1].replace(/,/g, "") : p.sells; break; } if (uses > 3000) { end = "long"; break; }
    let next; if (p.use === "Reveal") { const h = item.mods.find(x => x.hidden); if (!h) { fault("a reveal without a bone’s line", p.n, item.mods.map(lineOf).join("; ")); end = "stuck"; break; } let l = S.options(P, item, rng); if (!l.length) { end = "stuck"; break; }
      if (h.echo) { const once = [...(text.match(/unless (?:one of these|this) is offered: (.*?), and choose/)?.[1] || "").matchAll(/“([^”]*)”/g)].map(x => x[1]), firsts = +(text.match(/unless one of the first (\d+) /)?.[1] || 0), lis = [...(page.el.innerHTML.match(/<ol class="got order">(.*?)<\/ol>/)?.[1] || "").matchAll(/<li>(.*?)<\/li>/g)].map(x => x[1]);
        if (lis.length) { const upTo = firsts || lis.findIndex(x => x.includes("Any other line")); pick(text, l, p); if (!lis.slice(0, upTo).some(x => x.includes(`data-take="${row}"`))) l = S.options(P, item, rng); } else if (!l.some(o => once.some(w => fits(w, lineOf(o))))) l = S.options(P, item, rng); }
      if (!met.has(p.n)) met.set(p.n, []); met.get(p.n).push({ item, text, html: page.el.innerHTML });
      const i = pick(text, l, p); step.offers = l.map(o => plain(S.choose(item, o))); step.took = i; step.to = l.map(o => C.placeOf(craft, p, C.item(copied(S.choose(item, o))))?.n ?? null); next = S.choose(item, l[i]); }
    else { if (/don’t do this step: sell it/.test(text)) { const low = S.lowest(item)[0], good = (m.lines || p.lines).filter(x => x[4] && !x[3]).map(x => x[4]); if (low && good.some(g => fits(g + " or better", lineOf(low)))) { end = "sell"; break; } }   // the page says to look first, and what to do then
      const act = { use: p.use, omens: p.omens || [], ...(p.marks ? { marks: marksOf(p, item, text, m) } : {}) }, no = S.why(P, item, act); if (no) { fault("the step can’t be done", p.n, `${step.said}: ${no} On ${item.mods.map(lineOf).join("; ")}`); end = "stuck"; break; } next = S.use(P, item, act, rng).item; }
    spent += p.cost || 0; const all = C.possible(C.results(craft, p, m.lines || p.lines), p, m.item), sure = all.length === 1 && all[0].place;
    if (sure) page.press(0); else if (way === "paste" || !/data-got|data-take/.test(page.el.innerHTML)) page.paste(copied(next)); else if (p.use === "Reveal" && row != null && /data-take/.test(page.el.innerHTML)) page.press(row, "take"); else { const b = button(item, next, all); if (b.i < 0) { fault("no result on the page fits what came", p.n, next.mods.filter(x => !item.mods.includes(x)).map(lineOf).join("; ")); end = "no button"; item = next; steps.push({ n: null, from: p.n, item: plain(item) }); break; }
      const uses_ = new Set(b.twins.map(r => r.place && [r.place.use, ...(r.place.omens || [])].join())); if (uses_.size > 1 && b.twins.every(r => !r.told)) fault("two results read alike and lead to different steps", p.n, b.twins.map(r => r.name).join(" | ")); page.press(b.i); }
    item = next; }
  plays.push({ spent, end, steps }); }
process.stdout.write(JSON.stringify({ plays, faults: [...faults.values()], reveals: way === "paste" ? reveals() : [] })); })();
