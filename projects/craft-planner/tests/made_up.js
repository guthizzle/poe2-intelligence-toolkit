// A made-up weapon that sells by its damage, for test_weapon.js and test_screens.js.
// [side, only from a bone, weight, item level, tier, groups, kinds it is told apart by, family, the best of its kind, text]
let n = 0; const tiers = (side, group, rows, bone = 0) => rows.map(([level, w, text], i) => [side, bone, w, level, rows.length - i, [group], group, +(i === rows.length - 1), text]);
const lines = [
  ...tiers(0, 0, [[1, 800, "(40-49)% increased Physical Damage"], [35, 500, "(65-84)% increased Physical Damage"], [60, 200, "(110-134)% increased Physical Damage"], [82, 50, "(170-179)% increased Physical Damage"]]),
  ...tiers(0, 1, [[1, 800, "Adds (3-5) to (7-9) Physical Damage"], [60, 200, "Adds (20-26) to (34-40) Physical Damage"]]),
  ...tiers(0, 2, [[1, 800, "Adds (1-4) to (60-80) Lightning Damage"], [60, 200, "Adds (8-12) to (180-210) Lightning Damage"]]), ...tiers(0, 3, [[1, 800, "+(11-60) to Accuracy Rating"], [60, 300, "+(300-400) to Accuracy Rating"]]),
  ...tiers(0, 4, [[1, 600, "(20-60)% increased Elemental Damage with Attacks"]]), ...tiers(0, 5, [[40, 500, "Attacks Gain (10-15)% of Damage as Extra Chaos Damage"]], 1), ...tiers(0, 6, [[40, 500, "(8-12)% of Damage taken Recouped as Life"]], 1),
  ...tiers(1, 7, [[1, 500, "(5-7)% increased Attack Speed"], [60, 100, "(23-25)% increased Attack Speed"]]), ...tiers(1, 8, [[60, 50, "+4 to Level of all Melee Skills"]])];
const step = (use, kind, cost, floor, omen, echoCost = 0) => ({ use, kind, cost, omen, omenCost: omen ? .1 : 0, echoCost, floor });
const craft = (more = {}) => ({ id: "x" + n++, at: "", base: "Test Blade", level: 80, rune: "Test Rune", weapon: { hit: { Physical: [50, 80] }, rate: 1.5, runes: 18 }, calc: { levels: "+4 to Level of all Melee Skills", share: .5, under: [[10, .5], [20, .8], [40, .8], [80, .6]], lines, made: [], known: [], first: null,
  asks: [[300, 1, "a"], [400, 6, "b"], [500, 20, "c"], [520, 400, "one at a wild price"], [700, 120, "d"]], start: [["Adds 10 to 190 Lightning Damage", 0, 0], ["+4 to Level of all Melee Skills", 1, 0], ["24% increased Attack Speed", 1, 0]],
  steps: [step("Greater Exalted Orb", "add", .02, 35, "Omen of Sinistral Exaltation"), step("Preserved Jawbone", "bone", .01, 0, "Omen of Sinistral Necromancy", 3), step("Ancient Jawbone", "bone", 8, 40, "Omen of Sinistral Necromancy", 3), step("Sanguine Iron", "forge", 1, 35)] , ...more } });
module.exports = { craft, lines, step };
