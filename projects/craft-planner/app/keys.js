// Which place of a plan an item stands at: its key, made of only what matters on it (each line's class, which one is locked, made by a bone or crafted, which has the lowest level, its runes).
// The route finder (finder.js) makes its plans by these keys, and the page looks an item in hand up by them: one file, so that both always mean the same place.
// about: { P: the pool, classes: line -> its class, goals, wanted, blocked, finish }, read anew at each use.
const Keys = (S, about) => { const SIDES = ["prefix", "suffix"];
// Runes that change what can be crafted: they open more modifiers, a second crafted line or one more suffix. Each fills a socket for good.
const changes = n => !!(about.P.opens[n] || n === "Astrid's Creativity" || n === S.ROOMY), used = item => (item.runes || []).map(r => r.name).filter(changes).sort();
const holes = item => Math.max(item.sockets || 0, S.sockets(item.kind));

const classOf = m => m.hidden ? "h" + (m.lord ? m.lord[0] : "") + (m.echo ? "e" : "") + (m.floor || "") : S.pending(m) ? "m" : about.classes[m.id + "/" + m.src] || about.classes[m.id] || m.strange && about.classes["~" + S.norm(m.text)] || "x";
const band = item => ["d", "c", "b", ""][[65, 75, 82].filter(l => (item.ilvl || 82) >= l).length]; // item levels between which nearly the same lines can roll (craft_market.band)
// What an item's lines come to as it is sold: 20% quality and iron runes in the free sockets. An aim can ask for such a total, and an item that has it is a place of its own.
const finished = item => { const own = (item.runes || []).filter(r => changes(r.name)); return { ...item, runes: [...own, ...Array(Math.max(0, holes(item) - own.length)).fill(about.finish)].filter(Boolean) }; };
const RESISTS = /^\+?([\d.]+)% to (all Elemental|Fire|Cold|Lightning)(?: and (Fire|Cold|Lightning|Chaos))? Resistances?$/;
const totals = full => ({ ...Object.fromEntries(S.defence(full)), "Damage per second": S.damage(full, 1) || 0, "Elemental Resistance": full.mods.filter(m => !m.hidden).flatMap(m => String(m.text).split("\n")).reduce((t, x) => { const m = RESISTS.exec(x); return t + (m ? +m[1] * (m[2] === "all Elemental" ? 3 : m[3] && m[3] !== "Chaos" ? 2 : 1) : 0); }, 0) });
const reached = item => { if (!about.goals.length) return ""; const has = totals(finished(item)); return "=" + about.goals.map(([name, least]) => +(has[name] >= least)).join(""); };
// With an aim: a worthless line of the same group as a line it wants keeps that line out, so a loop would go on for ever. Such an item is a place of its own.
const shuts = m => about.wanted.size && classOf(m) === "x" && m.groups.some(g => about.wanted.has(g)) ? "z" + (m.locked ? m.groups.find(g => about.wanted.has(g)) : "") : about.wanted.size /* a locked one says which kind it keeps out for good: a reveal beside locked cold offers no cold, one beside locked accuracy does */ && m.locked && classOf(m) === "x" ? (g => g ? "y" + about.blocked.get(g) : "")(m.groups.find(g => about.blocked.has(g))) : "";
// about.blocked: groups of the essences and alloys that only clear a place (worthwhile): a locked line of one keeps that essence out for good
const keyOf = item => { const low = item.rarity === "rare" ? S.lowest(item)[0] : null;
  return item.rarity[0] + band(item) + (item.unstable ? "u" : "") + "s".repeat(holes(item) - S.sockets(item.kind)) + used(item).map(n => n.slice(0, 2)).join("") + "|" + SIDES.map(s => S.on(item, s).map(m => (m === low && classOf(m) !== "x" ? "_" : "") + classOf(m) + shuts(m) + (m.locked ? "!" : "") + (m.made === "abyss" && !m.hidden ? "~" : m.made === "craft" ? "+" + (classOf(m) === "x" ? m.id : "") : "")).sort().join(",")).join("|") + reached(item); };
const signOf = m => m.side + classOf(m) + shuts(m);   // which line of an item a step goes on
const looks = k => k.replace(/_/g, "").split("|").map((x, i) => i ? x.split(",").sort().join() : x).join("|");   // the key without the mark of the lowest line, which nobody sees at a glance
// The same item at four rolls of each line that isn't in `keep`, from low to high: a place stands for all of them, so its price is for them together.
const rolls = (item, keep = new Set()) => [.12, .37, .63, .88].map(q => ({ ...item, mods: item.mods.map(m => m.range && !m.hidden && !keep.has(m.text) ? { ...m, text: S.rolled(m.range, () => q) } : m) }));
return { rolls, changes, used, holes, classOf, band, finished, totals, reached, shuts, keyOf, looks, signOf }; };
if (typeof module !== "undefined") module.exports = Keys;
