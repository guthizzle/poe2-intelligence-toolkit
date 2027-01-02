// What the making screen needs beside the engine: which of the items being made a pasted one is, and a reveal as a short guide, best first, in the rolls the game shows.
// It needs no page and knows no craft: it works on lines and on what the engine says they are worth. It also runs in Node.
const Bench = (() => {
const clean = t => t.replace(/\(-?[\d.]+--?[\d.]+\)/g, "").replace(/\s+/g, " ").trim(), veiled = x => /unrevealed|^desecrated (prefix|suffix)/i.test(x.text);
/* What changed from one list of lines to the next: { kept, fresh, gone }. A line is the same one when its text is, rolls too, and it isn't fractured since: an iron can bring the very line it took. */
function change(was, now) { const left = [...was], kept = [], fresh = []; for (const x of now) { const i = left.findIndex(y => veiled(x) ? veiled(y) && y.side === x.side : clean(y.text) === clean(x.text) && !y.locked === !x.locked); if (i < 0) fresh.push(x); else { kept.push(x); left.splice(i, 1); } } return { kept, fresh, gone: left }; }
/* Whether these lines can be that item one step on. due: { adds: how many lines its next step brings, takes: how many it can take off, marks: the only ones it can take, if known, grow: by how many lines at least and at most }. */
function follows(was, now, due = {}) { const { kept, fresh, gone } = change(was, now), lost = gone.filter(x => !veiled(x)), shown = gone.length - lost.length;
  if (!fresh.length && !gone.length) return "same"; if (!kept.length) return null; if (due.grow && now.length - was.length < due.grow[0]) return null;   // a step that swaps a line never only takes one: that is an older copy
  const may = due.marks ? lost.every(x => due.marks.some(t => clean(t) === clean(x.text))) : lost.length <= (due.takes || 0);
  return may && fresh.length <= (due.adds ?? 1) + shown + (due.marks ? 0 : lost.length) ? "next" : null; }
/* Whose lines these are. items: [{ id, mods: its lines when last pasted, or null, due }], the one on the screen first. Of one that went on by presses only some lines are
   known for sure: { sure: [texts], most: how many lines it can have by now } in place of due; with none of them known it is only what's left when nothing else fits.
   { id, how: "next" | "same" | "first" }, { ask: [ids] } when more than one can be it, or {} when none can. */
function whose(items, now) { const has = t => now.some(y => clean(y.text) === clean(t)), how = items.map(x => [x.id, !x.mods ? null : x.sure ? x.sure.length && x.sure.every(has) && now.length <= x.most ? "next" : null : follows(x.mods, now, x.due), x]), same = how.filter(x => x[1] === "same"), next = how.filter(x => x[1] === "next");
  const fresh = items.find(x => !x.mods); if (same.length) return fresh || next.length ? { ask: [same[0][0], ...next.map(x => x[0]), ...(fresh ? [fresh.id] : [])] } : { id: same[0][0], how: "same" };   // bases can be twins: one not pasted yet may be the same again, and two can become alike
  if (next.length) { const kept = x => x[2].sure ? x[2].sure.length : change(x[2].mods, now).kept.length, most = Math.max(...next.map(kept)), best = next.filter(x => kept(x) === most); return best.length === 1 ? { id: best[0][0], how: "next" } : { ask: best.map(x => x[0]) }; }
  const new_ = items.find(x => !x.mods) || items.find(x => x.sure && !x.sure.length && now.length <= x.most); return new_ ? { id: new_.id, how: "first" } : {}; }

const mean = t => { const n = (t.split(" / ")[0].match(/\d+(\.\d+)?/g) || []).map(Number); return n.length ? n.reduce((a, b) => a + b) / n.length : 0; };
/* A reveal as price levels, best first: [{ lo, hi, least: [{ kind, text: the lowest roll that is worth this, top: no roll of it is worth more }], rest: all else }].
   points: every line that can come, at several of its rolls: [{ kind, text, v: what the item brings with it }]. Lines of one level are worth about the same, and
   levels that hold only the same one kind are one: of two such lines the higher roll is the better, which needs no row. once: what a second look brings, or null; no level reaches across it. */
function guide(points, once = null) { if (!points.length) return []; const kinds = new Map(); for (const x of points) kinds.set(x.kind, [...(kinds.get(x.kind) || []), { ...x, n: mean(x.text) }]);
  for (const l of kinds.values()) { let down = Infinity; l.sort((a, b) => a.n - b.n || a.v - b.v); for (const x of [...l].reverse()) x.by = down = Math.min(down, x.v); }   // "at least" holds for every better roll too: one of 40% was worth less than one of 39%, as its next step is another, and stood in a row that promised more (2027-01-02)
  const all = [...kinds.values()].flat().sort((a, b) => b.by - a.by), base = all.at(-1).by, low = x => x.by <= base + Math.max(.8, .1 * base), good = all.filter(x => !low(x)), rest = all.filter(low);
  const levels = [], one = l => l.every(x => x.kind === l[0].kind) ? l[0].kind : null, side = x => once != null && x.by < once;
  for (const x of good) { const l = levels.at(-1); if (l && side(l[0]) === side(x) && (x.by >= .78 * l[0].by || l[0].by - x.by < .8)) l.push(x); else levels.push([x]); }
  for (let i = 1; i < levels.length; i++) if (one(levels[i]) && one(levels[i]) === one(levels[i - 1]) && side(levels[i][0]) === side(levels[i - 1][0])) levels[i - 1].push(...levels.splice(i--, 1)[0]);
  const ends = l => ({ lo: Math.min(...l.map(x => x.v)), hi: Math.max(...l.map(x => x.v)) }), seen = new Set();
  return [...levels.map(l => ({ ...ends(l), least: [...kinds].flatMap(([kind, k]) => { const mine = k.filter(x => l.includes(x)); if (!mine.length) return []; const top = !seen.has(kind); seen.add(kind); return [{ kind, text: mine[0].text, top, any: mine[0] === k[0] }]; }) })), ...(rest.length ? [{ ...ends(rest), least: [], rest: true, done: finished(rest) }] : [])]; }
/* Of lines worth about the same: the kinds that finish the item, where others need one more paid step for it. A price that is sure comes before the same one on average. */
function finished(l) { const by = new Map(); for (const x of l) by.set(x.kind, [...(by.get(x.kind) || []), x]); const most = Math.max(...l.map(x => x.v)), all = [...by].filter(([, k]) => k.every(x => x.done && x.v >= most - Math.max(.3, .04 * most))).map(([kind]) => kind); return all.length < by.size ? all.slice(0, 2) : []; }
/* The level an offered line stands in, 0 the best: what somebody reads off the guide. */
const level = (g, kind, text) => { const i = g.findIndex(l => l.least.some(x => x.kind === kind && mean(text) >= mean(x.text) - 1e-9)); return i < 0 ? g.length - 1 : i; };
return { change, follows, whose, guide, level, mean };
})();
if (typeof module !== "undefined") module.exports = Bench;
