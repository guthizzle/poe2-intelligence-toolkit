// Tests of page/listing.js with made-up items: node projects/my-listings/tests/test_listing.js
const assert = require("node:assert"), L = require("../page/listing.js");
const item = (note, roll = "88") => `Item Class: Helmets\r\nRarity: Rare\r\nDoom Veil\r\nAncestral Tiara\r\n--------\r\nEnergy Shield: 412 (augmented)\r\n--------\r\nRequires: Level 80, 137 Int\r\n--------\r\nItem Level: 82\r\n--------\r\n+${roll} to maximum Energy Shield\r\n18% increased Rarity of Items found\r\n${note ? "--------\r\nNote: " + note + "\r\n" : ""}`;
const long = item("~b/o 3 divine").replace("+88 to", '{ Prefix Modifier "Seraphim\'s" (Tier: 1) — Defences }\r\n+88(80-91) to').replace("18% inc", '{ Suffix Modifier "of Raiding" (Tier: 2) }\r\n18(15-18)% inc');
const tests = {
  "reads name, base, level and price"() {
    const i = L.read(item("~b/o 12 divine"));
    assert.deepEqual([i.cls, i.rarity, i.name, i.base, i.ilvl], ["Helmets", "Rare", "Doom Veil", "Ancestral Tiara", 82]);
    assert.deepEqual(i.price, { text: "12 divine", amount: 12, unit: "divine" });
  },
  "reads other ways to write a price"() {
    for (const [line, amount, unit] of [["Note: ~price 1.5 exalted", 1.5, "exalted"], ["Note: ~b/o 1/2 divine", 0.5, "divine"], ["Price: 1,200x Chaos Orb", 1200, "chaos"], ["Asking Price: 2 Mirror of Kalandra", 2, "mirror"]]) {
      const p = L.price("x\n" + line); assert.deepEqual([p.amount, p.unit], [amount, unit], line);
    }
    assert.equal(L.read(item("")).price, null);
    assert.equal(L.price("Note: ask me").amount, null);
  },
  "a new price or the longer copy is the same listing, another roll is not"() {
    const k = L.read(item("~b/o 12 divine")).key;
    assert.equal(L.read(item("~b/o 9 divine")).key, k); assert.equal(L.read(item("")).key, k); assert.equal(L.read(long).key, k);
    assert.notEqual(L.read(item("~b/o 12 divine", "87")).key, k);
  },
  "keeps the price history and the first time it was seen"() {
    let r = L.seen(null, L.read(item("~b/o 12 divine")), "t1", "c1");
    r = L.seen({ ...r, count: 3 }, L.read(item("~b/o 12 divine")), "t2", "c2");
    r = L.seen(r, L.read(item("~b/o 9 divine")), "t3", "c3");
    assert.deepEqual([r.first, r.seen, r.count, r.price.amount], ["t1", "t3", 3, 9]);
    assert.deepEqual(r.prices, [{ at: "t1", text: "12 divine" }, { at: "t3", text: "9 divine" }]);
  },
  "a copy without a price keeps the known one"() {
    const r = L.seen(L.seen(null, L.read(item("~b/o 12 divine")), "t1", "c1"), L.read(item("")), "t2", "c2");
    assert.equal(r.price.amount, 12); assert.equal(r.prices.length, 1);
  },
  "an item back on sale starts again and remembers the sale"() {
    const old = { ...L.seen(null, L.read(item("~b/o 12 divine")), "t1", "c1"), state: "sold", ended: "t2" };
    const r = L.seen(old, L.read(item("~b/o 15 divine")), "t3", "c3");
    assert.deepEqual([r.state, r.first, r.ended, r.past], ["listed", "t3", undefined, [{ state: "sold", at: "t2" }]]);
  },
  "a finished craft is found by its name and keeps its cost"() {
    const made = L.seen(null, L.read(item("")), "t1", "c1", "making"), done = L.read(item("~b/o 12 divine", "120"));
    assert.deepEqual([made.state, made.craft], ["making", true]);
    const rows = { x: { ...made, cost: { text: "2 divine", amount: 2, unit: "divine" } } };
    assert.equal(L.grown(rows, done), "x"); assert.equal(L.grown({ x: { ...rows.x, state: "listed" } }, done), null);
    assert.equal(L.grown({ x: { ...rows.x, ilvl: 80 } }, done), null); assert.equal(L.grown({ ...rows, y: rows.x }, done), null);
    const r = L.seen(rows.x, done, "t2", "c2");
    assert.deepEqual([r.state, r.craft, r.cost.amount, r.first, r.price.amount], ["listed", true, 2, "t2", 12]);
  },
};
for (const [name, run] of Object.entries(tests)) { run(); console.log("PASS " + name); }
