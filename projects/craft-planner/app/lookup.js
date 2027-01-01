// What a screen asks about one item of a craft, the same questions for every kind of craft. It draws nothing: plan.js answers for a craft that comes with its whole plan, weapon.js for a weapon
// that sells by its damage. An item here is { it: as its file knows it, lines: [{ text, side, locked, bone, hidden }], hidden, over, example, text }; keep it as it is and hand it back.
// c is the craft as the page's file has it; the page's own item(), which splits a copied text into lines, goes in once as Lookup.split.
const Lookup = (() => {
const P = typeof require === "undefined" ? Plan : require("./plan.js"), W = typeof require === "undefined" ? Weapon : require("./weapon.js"), HIDDEN = "Unrevealed", RUNE = 18;
const clean = t => String(t).replace(/\n/g, " / ").trim(), shape = t => clean(t).replace(/[+-]?\d+(\.\d+)?/g, "#").toLowerCase(), VEILED = /unrevealed|^desecrated (prefix|suffix)/i, OVER = /^(Corrupted|Sanctified|Mirrored)\b/im;
const ofPlan = (it, more = {}) => ({ it, lines: it.mods.map(m => ({ text: m.hidden ? HIDDEN : clean(m.text), side: m.side, locked: !!m.locked, bone: m.made === "abyss", hidden: !!m.hidden })), hidden: it.mods.some(m => m.hidden), ...more });
const ofWeapon = (it, more = {}) => ({ it, lines: ["p", "s"].flatMap(k => it[k].map(x => ({ text: clean(W.mid(x.l.text)), side: k === "p" ? "prefix" : "suffix", locked: !!x.lk, bone: !!x.bn, hidden: false }))).concat(more.hidden ? [{ text: HIDDEN, side: more.hidden, locked: false, bone: true, hidden: true }] : []), ...more });
/* The plan's own example of the start. */
const begun = c => c.plan ? ofPlan(P.of(c).start(), { example: true }) : ofWeapon(W.of(c).start(), { example: true });

/* A copied text as an item of this craft, or { no: why it can't be looked up }. last: the step done just before ({ use, omens, bone }), which alone says what hid a line. */
function read(c, text, last = null) { if (c.plan) { const x = P.of(c).parse(text, last); return x.no ? x : ofPlan(x.it, { over: x.over, text }); }
  const own = API.split(text); if (!own.ok) return { no: "That isn’t a copied item. In the game, hold the mouse over it and press Ctrl+Alt+C." }; const x = W.parse(c, own); if (x.no) return x; return { ...ofWeapon(x.it, { hidden: x.hidden || false, marked: x.marked, bone: last?.bone }), over: OVER.exec(text)?.[1].toLowerCase(), text, lines: own.mods.map(m => ({ text: clean(m.text), side: m.side, locked: !!m.locked, bone: !!m.bone, hidden: VEILED.test(m.text) })) }; }

/* A weapon as it was bought, before the essence that makes it rare: that step, and the weapon after it. */
const first = (c, x) => !c.plan && c.calc.first && /^Rarity: Magic/im.test(x.text || "") ? { ...c.calc.first, it: { p: x.it.p, s: [...x.it.s, W.of(c).read(W.mid(c.calc.first.text), c.calc.first.side)] } } : null;
/* What to do with it: { use (null: sell it), omens, marks: the lines to mark, cost, uses: [[material, how many]], told, how, worth: what going on brings after the costs still to come, sells, reveal,
   odds: { up: the share that ends ahead of selling now, good and bad: what those and the others end with }, or null }. */
function next(c, x) { if (c.plan) { const E = P.of(c), a = x.over ? null : E.step(x.it), sells = E.sells(x.it); return { use: a?.use ?? null, omens: a?.omens || [], marks: (a?.marks || []).map(i => P.lineOf(x.it.mods[i])), cost: a?.cost || 0, uses: a ? P.uses(a) : [], told: P.told(c, x.it, a), how: a ? P.how(c, x.it, a) : "", worth: a ? E.value(x.it) : sells, sells, reveal: a?.use === "Reveal", step: a, odds: a && a.use !== "Reveal" ? P.odds(c, x.it, 400) : null }; }
  const f = first(c, x); if (f) { const p = pay(c, x); return { use: f.use, omens: [], marks: [], cost: f.cost, uses: [[f.use, 1]], told: `Use ${W.an(f.use)}`, how: "", worth: p.brings + f.cost, sells: null, reveal: false, step: f, odds: null }; }
  const S = W.of(c), b = S.best(x.it); if (x.hidden) return { use: "Reveal", omens: [], marks: [], cost: 0, uses: [], told: "Reveal it at the Well of Souls", how: "", worth: null, sells: null, reveal: true, step: null, odds: null };
  if (x.marked) return { use: "Reforge", omens: [], marks: [], cost: 0, uses: [], told: "Reforge it at the Forgemaster’s Bench", how: "", worth: null, sells: null, reveal: false, step: null, odds: null };
  const g = x.over ? null : b.go, asks = W.tags(c, b)[0]; return { use: g ? g.s.use : null, omens: g ? W.told(c, x.it, g).match(/ with (.*?)(?:, |$)/)?.[1].split(" and ") || [] : [], marks: (g?.marks || []).map(m => W.mid(m.l.text)), cost: g?.cost || 0, uses: g ? W.uses(c, x.it, g) : [], told: g ? W.told(c, x.it, g) : "Sell it", how: g ? W.how(g) : "", worth: g ? b.worth : asks, sells: g ? b.sells : asks, reveal: false, step: g, power: b.power, odds: g ? W.odds(c, x.it) : null }; }

/* The short list of what its step can give, best first: [{ name, also, chance, worth, it, rest }]. Each `it` is an item like it, so a press can go on from there. Of a reveal: the best of the three. */
function outcomes(c, x) { const n = next(c, x); if (!n.use || n.use === "Reforge") return []; if (c.plan) return n.reveal ? P.ladder(c, x.it).filter(r => r.q > 0).map(r => ({ name: r.names.join(", or "), also: "", chance: r.q, worth: r.v, it: ofPlan(r.top, { example: true }), rest: r.rest })) : P.rows(c, x.it, n.step).map(r => ({ name: r.name, also: r.also || "", chance: r.q, worth: r.v, it: ofPlan(r.it, { example: true }), rest: false }));
  const f = first(c, x); if (f) return [{ name: clean(W.mid(f.text)), also: "", chance: 1, worth: n.worth, it: ofWeapon(f.it, { example: true }), rest: false }];
  const g = n.reveal ? x.bone && boned(c, x) : n.step; if (!g) return []; if (!n.reveal && g.s.kind === "bone") return [{ name: "A hidden line", also: "", chance: 1, worth: n.worth + n.cost, it: ofWeapon(x.it, { hidden: "prefix", bone: g, example: true }), rest: false }];
  return W.rows(c, x.it, g).map(r => ({ name: r.name, also: "", chance: r.q, worth: r.v, it: ofWeapon(r.out.it, { example: true }), rest: r.rest })); }
const boned = (c, x) => x.bone.s ? x.bone : W.of(c).steps(x.it).find(g => g.s.kind === "bone" && (!x.bone.use || g.s.use === x.bone.use) && (g.echo != null) === (x.bone.echo != null));
/* The bones that can have hidden its line, where the copy alone can't say: to ask which was used. The one picked goes on the item as `bone`. */
const bones = (c, x) => c.plan ? [] : W.of(c).steps(x.it).filter(g => g.s.kind === "bone").sort((a, b) => (a.echo != null) - (b.echo != null) || a.cost - b.cost);

/* Every line a reveal can show, at the lowest and the highest of its rolls, with what the next screen will say the item brings: { points: [{ kind, text, v }], once: what the three bring on average where an
   Omen of Abyssal Echoes gives a second look, else null }. Also right after the step that hides the line. null where it isn't known which bone hid it, or nothing can be chosen. */
function offers(c, x) { const ends = t => [...new Set([W.low(t), W.high(t)])], kind = t => shape(t).replace(/^adds # to #/, "added").replace(/^#%? (to )?/, "");
  if (c.plan) { const E = P.of(c), it = x.hidden ? x.it : (r => r.length === 1 ? r[0].it : null)(E.results(x.it, next(c, x).step).filter(o => o.it.mods.some(m => m.hidden))); if (!it) return null; const s = E.shown(it); return { points: s.l.flatMap(o => ends(clean(o.m.text)).map(text => ({ kind: kind(text), text, v: o.v }))), once: s.echo ? s.once : null }; }
  const g = x.hidden ? x.bone && boned(c, x) : next(c, x).step; if (!g?.s || g.s.kind !== "bone" || x.hidden === "suffix") return null; const S = W.of(c), seen = new Set(), points = [];
  for (const o of S.results(x.it, g)) if (o.q > 0) for (const [a, text] of [0, .25, .5, .75, 1].map(a => [a, clean(o.news[0].text).replace(/\((-?[\d.]+)-(-?[\d.]+)\)/g, (_, lo, hi) => String(Math.round(+lo + a * (hi - lo))))])) { if (seen.has(text)) continue; seen.add(text); const b = S.best({ ...x.it, p: [...x.it.p, S.read(text, 0, { bn: true })] }); points.push({ kind: kind(text), text, v: b.go ? b.worth : b.sells }); }
  return { points, once: g.echo ?? null }; }

/* A base before any step: { most: the most to pay for it, 0 when it isn't worth making, brings: what it makes before its own price, why }. */
function pay(c, x) { const f = first(c, x), it = f ? f.it : x.it, o = c.plan ? P.odds(c, it, 400) : W.odds(c, it), cost = f ? f.cost : 0, mid = o.middle - cost, brings = o.mean - cost, own = .5 * (mid + Math.min(c.cost || mid, mid)), most = brings - own < 3 && brings - own < .5 * own ? 0 : Math.floor(10 * own) / 10;
  return { most: Math.max(0, most), brings, why: most > 0 ? "" : brings < 1 ? "Going on would bring next to nothing." : "At any price that pays on average, a craft with ordinary luck makes too little." }; }
/* An item to be sold: { prices: [what to list it at, then lower ones, the last what the profit counts on], needs: what to do to it first }. */
function ask(c, x) { const t = x.text || "", holes = (t.match(/^Sockets: (.*)$/m)?.[1].match(/S/g) || []).length, q = +(t.match(/^Quality[^\n]*?\+(\d+)%/m)?.[1] || 0), needs = [], fixed = x.over;
  if (!fixed && !c.plan) { const all = Math.max(holes, Math.round(c.weapon.runes / RUNE)), has = +(t.match(/^(\d+)% increased Physical Damage \(rune\)/m)?.[1] || 0), n = all - holes; if (n > 0) needs.push(`give it ${n > 1 ? `${n} sockets with ${n} Artificer’s Orbs` : `${holes ? "another" : "a"} socket with an Artificer’s Orb`}`); if (has < all * RUNE) needs.push(`put a ${c.rune} in ${all > 1 ? "every socket" : "the socket"}${holes ? ", over any other rune" : ""}`); }
  if (!fixed && (c.quality || !c.plan) && q < 20) needs.push("bring it to 20% quality"); if (!fixed && c.plan && c.rune) needs.push(`put a ${c.rune} in each empty socket`);
  return { prices: c.plan ? [P.of(c).sells(x.it)] : W.tags(c, W.of(c).best(x.it)), needs }; }

/* Whether `after` can be `before` once its step is done: true, false, or null where the lines can't tell. An example is compared by kind of line alone, as its rolls are only likely ones. */
function follows(c, before, after) { const like = before.example || after.example ? shape : clean, left = after.lines.map(l => [like(l.text), l.locked]), gone = []; for (const { text: t, locked } of before.lines) { const i = left.findIndex(([x, l]) => x === like(t) && (!locked || l)); if (i < 0) gone.push(locked); else left.splice(i, 1); }
  if (gone.includes(true)) return false; if (!gone.length && !left.length) return true; const n = next(c, before), many = Math.max(1, n.marks.length, n.uses.reduce((t, [m, k]) => t + (/Greater Exaltation/.test(m) ? 1 : 0), 1)), most = Math.max(gone.length, left.length); return most <= many ? true : most > many + 1 || gone.length === before.lines.length ? false : null; }
const API = { split: null, read, next, outcomes, offers, follows, begun, bones, pay, ask, lines: (c, x) => x.lines }; return API;
})();
if (typeof module !== "undefined") module.exports = Lookup;
