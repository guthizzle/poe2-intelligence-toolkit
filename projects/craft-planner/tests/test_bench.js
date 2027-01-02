// The making screen's own rules (app/bench.js): a paste goes to its own item, and a reveal's guide names the line that is worth most.
const assert = require("assert"), B = require("../app/bench.js");
const m = (...t) => t.map(x => ({ text: x, side: /Level|Speed/.test(x) ? "suffix" : "prefix" })), L = "+4 to Level of all Melee Skills", add = { adds: 1, takes: 0 };
const A = m(L, "Adds 90 to 131 Fire Damage"), C = m(L, "Adds 70 to 100 Fire Damage"), new_ = id => ({ id, mods: null });
// five in a row, none pasted yet: each takes a place of its own, though the page stays on the first
{ const items = ["a", "b", "c"].map(new_), got = []; for (const t of [A, C, m(L, "Adds 60 to 91 Fire Damage")]) { const w = B.whose(items, t); got.push(w.id); Object.assign(items.find(x => x.id === w.id), { mods: t, due: add }); } assert.deepEqual(got, ["a", "b", "c"]); }
const two = [{ id: "a", mods: A, due: add }, { id: "b", mods: C, due: add }];
assert.deepEqual(B.whose(two, [...C, ...m("72% increased Physical Damage")]), { id: "b", how: "next" });   // out of turn
assert.deepEqual(B.whose(two, A), { id: "a", how: "same" });
// a finished twin has just these lines, and the other can get them in its next step
assert.deepEqual(B.whose([{ id: "a", mods: [...A, ...m("72% increased Physical Damage")], due: {} }, { id: "b", mods: A, due: add }], [...A, ...m("72% increased Physical Damage")]), { ask: ["a", "b"] });
assert.deepEqual(B.whose([...two, new_("c")], A), { ask: ["a", "c"] });   // a twin of it, or itself again
assert.deepEqual(B.whose(two, m(L, "Adds 10 to 20 Fire Damage")), {});   // nobody's
assert.deepEqual(B.whose([two[0], new_("c")], m(L, "Adds 10 to 20 Fire Damage")), { id: "c", how: "first" });
assert.deepEqual(B.whose([two[0], { ...two[0], id: "b" }], [...A, ...m("72% increased Physical Damage")]), { ask: ["a", "b"] });   // twins: ask
// one that went on by presses: only what was copied of it is sure
{ const press = (id, l) => ({ id, mods: [...l, ...m("24% increased Attack Speed")], sure: [l[1].text], most: 3 }), now = [...C, ...m("25% increased Attack Speed")]; assert.deepEqual(B.whose([press("a", A), press("c", C)], now), { id: "c", how: "next" }); assert.deepEqual(B.whose([press("a", A), new_("n")], now), { id: "n", how: "first" }); }
// a hidden line, then what it turned out to be; rolls with their ranges are the same rolls
const veil = [{ text: "Unrevealed Desecrated Prefix Modifier", side: "prefix" }]; assert.equal(B.follows(A, [...A, ...veil], add), "next"); assert.equal(B.follows([...A, ...veil], [...A, ...m("Adds 34 to 56 Physical Damage")], { adds: 0 }), "next");
assert.equal(B.follows(m("Adds 90(84-95) to 131(120-140) Fire Damage"), m("Adds 90 to 131 Fire Damage")), "same");
// a forge takes only the lines it was put on
const F = [...A, ...m("20% increased Physical Damage", "Adds 1 to 3 Cold Damage")], due = { adds: 2, marks: ["20% increased Physical Damage", "Adds 1 to 3 Cold Damage"] };
assert.equal(B.follows(F, [...A, ...m("90% increased Physical Damage", "Adds 30 to 50 Physical Damage")], due), "next"); assert.equal(B.follows(F, [...m(L, "20% increased Physical Damage", "Adds 2 to 4 Cold Damage", "Adds 7 to 9 Fire Damage")], due), null);
// the guide: best first, the lowest roll of each level, one row for all the rest
const g = B.guide([["p", 20, 30, 15], ["p", 34, 56, 57], ["p", 45, 77, 75], ["c", 10, 20, 15], ["c", 95, 134, 58], ["x", 1, 1, 15]].map(([kind, a, b, v]) => ({ kind, text: `Adds ${a} to ${b} Damage`, v })));
assert.deepEqual(g.map(l => l.least.map(x => x.text)), [["Adds 45 to 77 Damage"], ["Adds 34 to 56 Damage", "Adds 95 to 134 Damage"], []]); assert.ok(g[2].rest);
assert.equal(B.level(g, "c", "Adds 99 to 140 Damage"), 1); assert.equal(B.level(g, "p", "Adds 33 to 55 Damage"), 2);
assert.ok(B.guide(Array.from({ length: 60 }, (_, i) => ({ kind: "p", text: `${i}%`, v: i }))).length <= 5);
// an iron brought the very line it took, now fractured: that is a new item, not the same copy again
{ const was = m("Adds 90 to 131 Fire Damage", "20% increased Attack Speed"), now = was.map((x, i) => i ? x : { ...x, locked: true }); assert.equal(B.follows(was, now, { adds: 1, takes: 1, marks: [was[0].text] }), "next"); }
// lines of one level are worth about the same, whatever their kind, and no level reaches across what a second look brings
{ const two = [...Array.from({ length: 30 }, (_, i) => ({ kind: "p", text: `${20 + 4 * i}%`, v: 5 + 2 * i })), ...Array.from({ length: 30 }, (_, i) => ({ kind: "c", text: `${40 + 3 * i}%`, v: 6 + 1.9 * i }))];
  for (const once of [null, 30]) for (const l of B.guide(two, once)) { assert.ok(l.least.length < 2 || l.rest || l.lo >= .75 * l.hi || l.hi - l.lo < 1, JSON.stringify(l)); if (once) assert.ok(l.hi < once || l.lo >= once); } }
console.log("ok: a paste finds its item, a reveal's guide");
{ const Bench = require("../app/bench.js"), assert = require("node:assert"), p = (kind, text, v, done) => ({ kind, text, v, done }), rest = l => Bench.guide(l).find(r => r.rest).done; assert.deepEqual(rest([p("% Physical", "30% increased Physical Damage", 13, true), p("adds Cold", "Adds 10 to 20 Cold Damage", 13, false)]), ["% Physical"]); assert.deepEqual(rest([p("% Physical", "30% increased Physical Damage", 13, true), p("adds Cold", "Adds 10 to 20 Cold Damage", 13, true)]), []); console.log("PASS of lines worth the same, the guide names the kind that finishes the item"); }
