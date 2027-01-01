// The rules of the craft simulator: what each orb, omen, essence, alloy, bone, forgemark and rune does to an item, and the chances.
// No data and no page here: tools/craft_sim.py writes the data. Sources: library crafting/currency, omens, essences,
// desecration-and-forgemarks, crafting-methods. What nobody has published is marked "estimate" or "missing" and never shown as sure.
const Sim = (() => {
const other = s => s === "prefix" ? "suffix" : "prefix", SIDES = ["prefix", "suffix"];
const NUM = /\((-?[\d.]+)-(-?[\d.]+)\)|\d+(?:\.\d+)?/g;
const norm = t => String(t).toLowerCase().replace(/\r?\n/g, " / ").replace(NUM, "#").replace(/\s+/g, " ").trim();
const plain = t => String(t).replace(/\r?\n/g, " / ").replace(NUM, "#"); // the line with # for its numbers, as a name for all its tiers
const values = t => [...String(t).matchAll(/-?\d+(?:\.\d+)?/g)].map(m => +m[0]);
const ranges = t => [...String(t).matchAll(NUM)].map(m => m[1] != null ? [+m[1], +m[2]].sort((a, b) => a - b) : [+m[0], +m[0]]);
const rolled = (t, rng) => t.replace(/\((-?[\d.]+)-(-?[\d.]+)\)/g, (_, a, b) => { const lo = +a, hi = +b, d = Math.max(...[a, b].map(x => (x.split(".")[1] || "").length)), f = 10 ** d; return String(Math.round(lo * f + Math.floor(rng() * (Math.round((hi - lo) * f) + 1))) / f); });

// What exists and what works with what comes from the crafting tables (schema/craft.sql), through rules.js. This file says how a use plays out.
const RULES = typeof CraftRules !== "undefined" ? CraftRules : require("./rules.js"), CLASSES = Object.entries(RULES.classes), MATERIALS = Object.entries(RULES.materials), OMENS = Object.entries(RULES.omens);
const classesOf = f => new Set(CLASSES.filter(([, c]) => f(c)).map(([k]) => k)), MARTIAL = classesOf(c => c.martial), WEAPON = classesOf(c => c.kind === "weapon"), JEWELLERY = classesOf(c => c.kind === "jewellery"), ARMOUR = classesOf(c => c.kind === "armour");
const sockets = kind => RULES.classes[kind]?.sockets ?? 1;
const room = item => item.rarity === "normal" ? 0 : item.rarity === "magic" ? 1 : item.kind === "Jewel" ? 2 : 3;
const on = (item, side) => item.mods.filter(m => m.side === side);
const ROOMY = "Serle's Triumph"; // the rune that gives a rare one more suffix
// Some bases allow more or fewer lines of a side ("+1 Prefix Modifier allowed"), counted from what the rarity allows (keyword/changes-to-allowed-modifier-count).
const ALLOWS = new Map(), allows = (item, side) => { const l = item.implicits; if (!l?.length || item.rarity === "normal") return 0; let a = ALLOWS.get(l); if (!a) { a = { prefix: 0, suffix: 0 }; for (const [, n, s] of l.join("\n").matchAll(/([+-]\d+) (Prefix|Suffix) Modifiers? allowed/g)) a[s.toLowerCase()] += +n; ALLOWS.set(l, a); } return a[side]; };
const GRANTS = { prefix: /^\+1 Prefix Modifier allowed$/, suffix: /^\+1 Suffix Modifier allowed$/ }, granted = (item, side) => item.kind === "Jewel" && item.rarity !== "normal" ? item.mods.filter(m => GRANTS[side].test(m.text)).length : 0; // Potent Liquid Contempt
const left = (item, side) => room(item) + allows(item, side) + granted(item, side) + (side === "suffix" && item.rarity === "rare" && (item.runes || []).some(r => r.name === ROOMY) ? 1 : 0) - on(item, side).length; // places still open on a side
const open = (item, side) => left(item, side) > 0;

// --- what each material is ---
const family = f => MATERIALS.filter(([, m]) => m.family === f), ofFamily = (f, get) => Object.fromEntries(family(f).map(([n, m]) => [n, get(m)]));
const ORBS = MATERIALS.filter(([n, m]) => n === m.family), RARITY = Object.fromEntries(ORBS.map(([n, m]) => [n, m.rarity]));
const FLOORS = Object.fromEntries(ORBS.filter(([n]) => RULES.materials["Greater " + n]).map(([n]) => [n, [RULES.materials["Greater " + n].least, RULES.materials["Perfect " + n].least]]));
const WITH = {}; for (const [n, o] of OMENS) (WITH[o.changes] ||= []).push(n);
const RARE = new Map([["Orb of Transmutation", "magic"], ["Regal Orb", "rare"], ["Orb of Alchemy", "rare"]]); // the rarity an orb gives before its line lands
const TOGETHER = new Set(OMENS.filter(([, o]) => o.joins && !o.lord).map(([n]) => n)); // these may join one omen that chooses a side
const LORDS = Object.fromEntries(OMENS.filter(([, o]) => o.lord).map(([n, o]) => [n, o.lord]));
const FORGE = ofFamily("forge", m => [new Set(m.fits), m.least]), BLOOD = ofFamily("blood", m => new Set(m.fits)), PARTS = Object.fromEntries(family("bone").map(([n, m]) => [n.split(" ").at(-1), k => m.fits.includes(k)]));
const forgeFits = (name, kind) => FORGE[name][0].has(kind);
const LIQUID = /^((Diluted|Concentrated|Potent) )?Liquid \w+$/, REPLACES = /^Perfect Essence|Alloy$|Essence of (the )?(Hysteria|Delirium|Horror|Insanity|Abyss|Breach)$/;

function kindOf(name, P) {
  const grade = /^(Greater|Perfect) /.exec(name)?.[1] || "", orb = grade ? name.slice(grade.length + 1) : name;
  if (RARITY[orb] && (!grade || FLOORS[orb])) return { type: orb, orb: true, floor: grade ? FLOORS[orb][grade === "Greater" ? 0 : 1] : 0 };
  if (FORGE[name]) return { type: "forge", floor: FORGE[name][1] };
  if (BLOOD[name]) return { type: "blood" };
  const bone = /^(Gnawed|Preserved|Ancient) (Jawbone|Rib|Collarbone|Cranium)$/.exec(name);
  if (bone) return { type: "bone", size: bone[1], part: bone[2], floor: RULES.materials[name].least };
  if (P?.essences[name]) return { type: "crafted", replaces: REPLACES.test(name) || LIQUID.test(name), liquid: LIQUID.test(name) };
  if (/Essence|Alloy$/.test(name)) return { type: "crafted", none: true };
  if (name === "Artificer's Orb") return { type: "socket" };
  if (name === "Reveal") return { type: "reveal" };
  if (P?.runes[name]) return { type: "rune" };
  return { type: "unknown" };
}
const omensFor = (name, P, item) => { const k = kindOf(name, P), list = WITH[k.type] || []; return k.type === "crafted" ? k.replaces && !k.liquid ? list : [] : k.type === "bone" && item && ARMOUR.has(item.kind) ? list.filter(o => !LORDS[o]) : list; };

// --- the lists a base rolls from ---
function prepare(file, opens = {}, shares = SHARES) { // the pool file, made quick to use
  const P = { ...file, opens, shares, byId: {}, cache: new Map() }; P.mods.forEach(m => { m.norm = norm(m.text); P.byId[m.id + "/" + m.src] = m; });
  for (const side of SIDES) { const mine = P.mods.filter(m => m.side === side && m.src === "roll"), known = mine.map(m => m.weight).filter(w => w > 0).sort((a, b) => a - b), tiers = {};
    mine.forEach(m => tiers[m.family] = (tiers[m.family] || 0) + 1);
    // Without a weight: that of the same line on a similar item type (`like`), else the middle one of the side, or, when the side has none at all, every kind of line as likely as the next.
    for (const m of P.mods) if (m.side === side && m.src !== "essence" && m.src !== "abyss" && m.src !== "blood") m.w = m.weight ?? m.like ?? (known.length ? known[known.length >> 1] : 1 / (tiers[m.family] || 1)); }
  P.odds = P.mods.some(m => m.src === "roll" && m.weight != null); return P; }
const taken = item => new Set(item.mods.flatMap(m => m.groups || []));
function rollable(P, item, side, floor = 0) { // what one roll on that side can give, whatever else is on the item
  const key = [side, floor, item.ilvl, ...(item.opens || [])].join(); let hit = P.cache.get(key); if (hit) return hit;
  const live = P.mods.filter(m => m.side === side && m.level <= item.ilvl && (m.src === "roll" || item.opens?.includes(m.src))), top = {};
  for (const m of live) top[m.family] = Math.max(top[m.family] || 0, m.level);
  hit = live.filter(m => (m.level >= floor || m.level === top[m.family]) && m.w > 0); P.cache.set(key, hit); return hit; } // the floor never removes a line's best tier
const free = (P, item, side, floor) => { const t = taken(item); return rollable(P, item, side, floor).filter(m => !m.groups.some(g => t.has(g))); };
const abyss = (P, item, side, lord) => { const t = taken(item); return P.mods.filter(m => m.src === "abyss" && m.side === side && m.level <= item.ilvl && (!lord || m.lords?.includes(lord)) && !m.groups.some(g => t.has(g))); };
const line = (m, rng, made, more) => ({ id: m.id, src: m.src, side: m.side, level: m.level, tier: m.tier, groups: m.groups, family: m.family, range: m.text, text: rolled(m.text, rng), made, ...(m.weight == null && (m.src === "roll") ? { guess: true } : {}), ...more });

/* A line as it is on the owner's item. `tune` gives a known line the numbers in some typed words, when there is one for each of its ranges and all fit.
   `worded` makes a line of typed words: the game's own line and tier where they match one, else the words as they are, so that nothing real is ever refused. */
const held = (t, v) => { const r = ranges(t), n = v.map(Math.abs); return r.length === n.length && r.every(([a, b], i) => n[i] >= Math.min(Math.abs(a), Math.abs(b)) - 0.01 && n[i] <= Math.max(Math.abs(a), Math.abs(b)) + 0.01); };
const numbered = (t, v) => { let i = 0; return t.replace(NUM, () => Math.abs(v[i++])); };
const tune = (m, words) => { const v = values(words), t = m.range || m.text; return v.length && held(t, v) ? { ...m, text: numbered(t, v) } : m; };
function worded(P, words, side, made = "roll", more = {}) { const text = String(words).trim(), v = values(text), far = m => Math.abs((ranges(m.text)[0]?.[0] || 0) - Math.abs(v[0] || 0)), rank = m => (made === "abyss" ? ["abyss", "roll"] : made === "craft" ? ["essence", "roll"] : ["roll", "abyss"]).indexOf(m.src) >>> 0;
  const m = P.mods.filter(x => x.side === side && x.norm === norm(text)).sort((a, b) => held(b.text, v) - held(a.text, v) || rank(a) - rank(b) || far(a) - far(b))[0];
  return m ? { ...line(m, () => 0.5, made, more), text: numbered(m.text, v) } : { side, level: null, groups: [norm(text)], text, made, strange: true, ...more }; }

// --- one use, as a row of draws ---
// Every draw is a function of the item that lists [weight, () => [item after it, line gone, line landed]]. A use is played by picking one of each, and its
// chances come from going through all of them.
const without = (item, m) => ({ ...item, mods: item.mods.filter(x => x !== m) }), plus = (item, m) => ({ ...item, mods: [...item.mods, m] });
const loose = m => !m.locked;
/* A forgemark before the reforge: it stands where the marked line was, and a bone can land again. use: the material, was: the line it took. */
const pending = m => m.made === "mark", marked = (use, side, was = "") => ({ side, made: "mark", use, was, text: ["Forgemark", "Greater Forgemark", "Perfect Forgemark"][[0, 35, 50].indexOf(FORGE[use][1])], groups: [], level: null });
const drop = pick => item => { const l = pick(item); return l.length ? l.map(m => [1, () => [without(item, m), m, null]]) : [[1, () => [item, null, null]]]; };
const add = (P, side, floor, rng, more) => item => { const s = (side ? [side] : SIDES).filter(x => open(item, x)), l = s.flatMap(x => free(P, item, x, floor)); return l.length ? l.map(m => [m.w, () => { const n = line(m, rng, "roll", more); return [plus(item, n), null, n]; }]) : [[1, () => [item, null, null]]]; };
const change = f => item => [[1, () => [f(item), null, null]]];
const put = (list, rng, made, more) => item => list(item).map(m => [1, () => { const n = line(m, rng, made, more); return [plus(item, n), null, n]; }]);
const lowest = item => { const l = item.mods.filter(m => loose(m) && m.level != null), low = Math.min(...l.map(m => m.level)); return l.filter(m => m.level === low); };
const crafts = item => item.mods.filter(m => m.made === "craft").length, limit = item => item.second ? 2 : 1;
const clash = (item, m) => item.mods.find(x => x.groups?.some(g => m.groups.includes(g)));

// Which lines an alloy or Perfect essence can replace: going, one must leave room on the new line's side, for its group and for one more craft.
function replaceable(item, news, side) { const can = m => loose(m) && !m.hidden && (!side || m.side === side);
  if (crafts(item) >= limit(item)) return [];   // at the limit nothing more is crafted: putting one crafted line in place of another was only ever shown with Astrid's Creativity (crafting/crafting-methods)
  return item.mods.filter(m => can(m) && news.some(n => { const rest = without(item, m); return open(rest, n.side) && !clash(rest, n) && crafts(rest) < limit(item) && !(n.id.startsWith("EssenceAbyss") && m.made === "abyss"); })); }
const fitting = (item, news) => news.filter(n => open(item, n.side) && !clash(item, n));

/* Why this can't be done now, in words for the page. "" when it can. act: { use, omens, marks: [indexes of lines] } */
function why(P, item, act) {
  const k = kindOf(act.use, P), omens = act.omens || [], a = `${act.use}`; if (k.type === "unknown") return `${a} isn’t something this bench can use on this base.`;
  if (item.corrupted) return "The item is corrupted, so nothing more can be done to it.";
  const wrong = omens.find(o => !omensFor(act.use, P, item).includes(o)); if (wrong) return `${wrong} does nothing with ${a}.`;
  if (omens.filter(o => !TOGETHER.has(o) && !LORDS[o]).length > 1 || omens.filter(o => LORDS[o]).length > 1) return "Those omens don’t go together, or nobody has shown what they do together.";
  const side = sideOf(omens), hidden = item.mods.find(m => m.hidden);
  if (hidden && !["reveal", "Orb of Annulment", "socket", "rune"].includes(k.type)) return "Reveal the bone’s line at the Well of Souls first.";
  if (k.type === "reveal") return hidden ? "" : "There is nothing to reveal: use a bone first.";
  if (k.type === "socket") return (item.sockets || 0) < sockets(item.kind) ? "" : "It already has every socket an orb can add.";
  if (k.type === "rune") return act.over || (item.runes || []).length < Math.max(item.sockets || 0, sockets(item.kind)) ? "" : "Every socket is full.";
  if (k.none) return `${a} has no line for this base.`;
  const need = k.orb ? RARITY[k.type] : k.type === "crafted" && !k.replaces ? ["magic"] : ["rare"];
  if (!need.includes(item.rarity)) return `${a} works on a ${need.join(" or ")} item, and this one is ${item.rarity}.`;
  if (k.type === "Orb of Augmentation" && !SIDES.some(s => open(item, s))) return "A magic item holds one prefix and one suffix, and both are there.";
  if (k.type === "Exalted Orb" && !(side ? open(item, side) : SIDES.some(s => open(item, s)))) return `There is no open ${side || "place"}.`;
  if (k.type === "Chaos Orb" || k.type === "Orb of Annulment") { const l = omens.includes("Omen of Light") ? item.mods.filter(m => m.made === "abyss") : item.mods.filter(m => loose(m) && (!side || m.side === side)); if (!l.length) return "There is nothing it could remove.";
    if (omens.includes("Omen of Whittling") && item.mods.some(m => loose(m) && m.level == null)) return "One line has no known level, so nobody can say which one Whittling takes. Hover in the game: it marks the line."; }
  if (k.type === "Fracturing Orb") return item.mods.some(m => m.locked) ? "It already has a fractured line." : item.mods.filter(m => m.made !== "abyss").length < 4 ? "It needs at least four lines that can be fractured. A bone’s line doesn’t count." : "";
  if (k.type === "crafted") { const news = P.essences[act.use].map(i => P.mods[i]), stuck = news.every(n => { const c = clash(item, n); return c && (!loose(c) || !k.replaces); });
    if (stuck) return "A line of the same kind is already there, and this can’t replace it.";
    if (!k.replaces) return ""; if (replaceable(item, news, side).length) return "";
    return crafts(item) >= limit(item) ? "It already has its one crafted line. Astrid’s Creativity allows a second." : "Nothing it could replace makes room for the new line."; }
  if (k.type === "bone") { if (!PARTS[k.part](item.kind)) return `A ${k.part.toLowerCase()} doesn’t work on this kind of item.`; if (item.ilvl > (RULES.materials[act.use].most || 100)) return "A Gnawed bone stops at item level 64.";
    if (item.mods.some(m => m.made === "abyss")) return "It already has a bone’s line. Clear that one first."; if (item.unstable) return "A second Cranium can destroy the jewel, and nobody has published how often."; const spot = bonePlaces(item, side); return spot.length ? "" : "There is no place for the bone’s line."; }
  if (k.type === "forge" || k.type === "blood") { if (k.type === "forge" ? !forgeFits(act.use, item.kind) : !BLOOD[act.use].has(item.kind)) return `${a} doesn’t work on this kind of item.`; if (item.ilvl > (RULES.materials[act.use].most || 100)) return `${a} stops at item level 64.`;
    if (k.type === "forge" && item.mods.some(m => m.locked)) return "An item with a fractured line can’t be marked."; const marks = (act.marks || []).map(i => item.mods[i]).filter(Boolean);
    if (!marks.length && (act.hold || !item.mods.some(pending))) return "Tap the lines you want to mark first."; if (k.type === "blood" && (marks.length > 1 || marks[0].side !== "suffix")) return "A Bloodvial marks one suffix."; if (marks.some(m => m.locked)) return "A fractured line can’t be marked."; }
  return ""; }
const sideOf = omens => (omens || []).some(o => o.includes("Sinistral")) ? "prefix" : (omens || []).some(o => o.includes("Dextral")) ? "suffix" : null;
const markOf = item => item.mods.find(m => m.id?.startsWith("EssenceAbyss"));
// Where a bone's line can go: [[side, the line that has to leave, or null]].
function bonePlaces(item, side) { const mark = markOf(item); if (mark && (!side || side === mark.side)) return [[mark.side, mark]];
  const s = side ? [side] : SIDES, there = s.filter(x => open(item, x)); return there.length ? there.map(x => [x, null]) : item.mods.filter(m => loose(m) && s.includes(m.side)).map(m => [m.side, m]); }

function draws(P, item, act, rng) { // the draws of one use
  const k = kindOf(act.use, P), omens = act.omens || [], side = sideOf(omens), has = o => omens.includes("Omen of " + o), rarity = r => change(i => ({ ...i, rarity: r }));
  switch (k.type) {
    case "Orb of Transmutation": return [rarity("magic"), add(P, null, k.floor, rng)];
    case "Orb of Augmentation": return [add(P, null, k.floor, rng)];
    case "Regal Orb": return [rarity("rare"), add(P, side, k.floor, rng)];
    case "Orb of Alchemy": return [change(i => ({ ...i, rarity: "rare", mods: [] })), ...(side ? [side, side, side, other(side)] : [null, null, null, null]).map(s => add(P, s, 0, rng))];
    case "Exalted Orb": return Array(has("Greater Exaltation") ? 2 : 1).fill(add(P, side, k.floor, rng));
    case "Chaos Orb": return [drop(has("Whittling") ? lowest : i => i.mods.filter(m => loose(m) && (!side || m.side === side))), add(P, null, k.floor, rng)];
    case "Orb of Annulment": return Array(has("Greater Annulment") ? 2 : 1).fill(drop(i => i.mods.filter(m => has("Light") ? m.made === "abyss" : loose(m) && (!side || m.side === side))));
    case "Fracturing Orb": return [i => i.mods.filter(m => m.made !== "abyss").map(m => [1, () => { const n = { ...m, locked: true }; return [{ ...i, mods: i.mods.map(x => x === m ? n : x) }, null, n]; }])];
    case "Divine Orb": return [change(i => ({ ...i, mods: i.mods.map(m => m.locked || !m.range ? m : { ...m, text: rolled(m.range, rng) }) }))];
    case "crafted": { const news = P.essences[act.use].map(x => P.mods[x]), more = ["Essence of the Breach", "Potent Liquid Contempt"].includes(act.use) ? { locked: true } : {};
      return k.replaces ? [drop(i => replaceable(i, news, side)), put(i => fitting(i, news), rng, "craft", more)] : [rarity("rare"), put(i => fitting(i, news), rng, "craft")]; }
    case "bone": { const lord = LORDS[omens.find(o => LORDS[o])], echo = has("Abyssal Echoes");
      return [i => bonePlaces(i, side).map(([s, out]) => [1, () => { const n = { side: s, made: "abyss", hidden: true, text: "Unrevealed line", groups: [], level: null, floor: out && out === markOf(i) ? 40 : k.floor, lord, echo }; return [{ ...plus(out ? without(i, out) : i, n), ...(k.part === "Cranium" ? { unstable: true } : {}) }, out, n]; }])]; }
    case "forge": case "blood": { const marks = act.marks.map(i => item.mods[i]), old = k.type === "forge" ? item.mods.filter(m => pending(m) && !marks.includes(m)) : [];
      if (act.hold) return [change(i => ({ ...i, mods: i.mods.map(m => marks.includes(m) ? marked(act.use, m.side, m.text) : m) }))];
      if (old.length) return [change(i => ({ ...i, mods: i.mods.filter(m => !marks.includes(m) && !old.includes(m)) })), ...[...old.map(m => [m.side, FORGE[m.use][1]]), ...marks.map(m => [m.side, k.floor])].map(([s, floor]) => add(P, s, floor, rng, { locked: true }))];
      return [change(i => ({ ...i, mods: i.mods.filter(m => !marks.includes(m)) })), ...marks.map(m => k.type === "forge" ? add(P, m.side, k.floor, rng, { locked: true }) : put(i => P.mods.filter(b => b.src === "blood" && b.side === "suffix" && b.level <= i.ilvl && !clash(i, b)), rng, "blood", { locked: true }))]; }
    case "socket": return [change(i => ({ ...i, sockets: (i.sockets || 0) + 1 }))];
    case "rune": return [change(i => ({ ...i, runes: [...(i.runes || []).filter((_, n) => !(act.over && i.runes.length >= (i.sockets || 0) && n === Math.max(0, i.runes.findIndex(x => x.name !== act.use)))), { name: act.use, text: P.runes[act.use] }], sockets: Math.max(i.sockets || 0, (i.runes || []).length + (act.over ? 0 : 1)), ...(act.use === "Astrid's Creativity" ? { second: true } : {}), ...(P.opens?.[act.use] ? { opens: [P.opens[act.use]] } : {}) }))];
  }
  return []; }

const total = l => l.reduce((s, x) => s + x[0], 0);
function pickOne(l, rng) { let x = rng() * total(l); for (const y of l) if ((x -= y[0]) <= 0) return y; return l[l.length - 1]; }
/* Plays one use: { item, gone, came }. Throws why() when it can't be done. */
function use(P, item, act, rng = Math.random) { const no = why(P, item, act); if (no) throw Error(no);
  let gone = [], came = []; const marked = (act.marks || []).map(i => item.mods[i]);
  for (const d of draws(P, item, act, rng)) { const l = d(item); if (!l.length) continue; const [next, out, landed] = pickOne(l, rng)[1](); item = next; if (out) gone.push(out); if (landed) came.push(landed); }
  return { item, gone: [...marked, ...gone], came }; }
/* All the ways a use can end: [{ p, item, gone, came }]. Exact while at most one new line is random; otherwise n tries. */
function ends(P, item, act, rng = Math.random, n = 1500) { if (why(P, item, act)) return [];
  const list = draws(P, item, act, rng), rolls = list.filter(d => d(item).length > 1).length, many = ["Orb of Alchemy", "forge"].includes(kindOf(act.use, P).type) && list.length > 2 || (act.omens || []).some(o => /Greater/.test(o));
  // n Infinity: every pair of lines with its own chance, or many dice where there are more than pairs. A plan that picked its steps by 200 dice kept the lucky ones: two Irons came to 16 div where they make 12.
  const all_ = n === Infinity; if (all_) n = 4000; if (many && !(all_ && rolls <= 2 && !(act.omens || []).some(o => /Greater/.test(o))) || rolls > 3) return Array.from({ length: n }, () => ({ p: 1 / n, ...use(P, item, act, rng) }));
  let out = [{ p: 1, item, gone: (act.marks || []).map(i => item.mods[i]), came: [] }];
  for (const d of list) out = out.flatMap(o => { const l = d(o.item), all = total(l); return l.length ? l.map(([w, go]) => { const [next, off, landed] = go(); return { p: o.p * w / all, item: next, gone: off ? [...o.gone, off] : o.gone, came: landed ? [...o.came, landed] : o.came }; }) : [o]; });
  return out; }

// --- the reveal ---
// Three options, and one of them is always an Abyss line when any can come (crafting/desecration-and-forgemarks). SHARES is how often each of the other
// two is one as well, counted on real reveals: the least that count allows, what it came to, the most. The index brings newer ones (tools/reveals.py). With a lord omen all three are that lord's (likely, crafting/omens).
const SHARES = [0.05, 0.1, 0.2];
const OFFERED = new WeakMap(); // what can come at a reveal of this very item: a plan reveals one item thousands of times
function options(P, item, rng = Math.random, share = P.shares[1]) { const h = item.mods.find(m => m.hidden); if (!h) return [];
  let pools = OFFERED.get(item); if (!pools || pools.P !== P) { const bare = without(item, h); OFFERED.set(item, pools = { P, dark: abyss(P, bare, h.side, h.lord), normal: free(P, bare, h.side, h.floor) }); }
  const { dark, normal } = pools, out = [], seen = new Set(), left = l => l.filter(m => !seen.has(m.family)), sure = Math.floor(rng() * 3);
  while (out.length < 3) { let l = left(dark.length && (h.lord || out.length === sure || rng() < share) ? dark : normal); if (!l.length && !(h.lord && dark.length)) l = left([...normal, ...dark]); if (!l.length) break;
    const m = pickOne(l.map(x => [x.src === "abyss" ? 1 : x.w, x]), rng)[1]; seen.add(m.family); out.push(line(m, rng, "abyss")); }
  return out; }
/* The odds of what options() shows, worked out instead of drawn: [[the kinds of its three lines, sorted], chance]. kind: a line's number, from 0. null where a pool is so small
   that three different lines may not come: draw those. Each line is one the pool still has, by weight, and a family comes once. */
function threes(P, item, kind, share = P.shares[1]) { options(P, item, () => 0.5, share); const h = item.mods.find(m => m.hidden), found = OFFERED.get(item), fams = new Map(); let K = 0;
  const pool = l => { const at = new Map(); let sum = 0; for (const m of l) { const w = m.src === "abyss" ? 1 : m.w, k = kind(m), f = fams.get(m.family) ?? (fams.set(m.family, fams.size), fams.size - 1); K = Math.max(K, k + 1); sum += w; if (!at.has(f)) at.set(f, new Map()); at.get(f).set(k, (at.get(f).get(k) || 0) + w); } return { at, sum }; };
  const dark = pool(found.dark), normal = pool(found.normal), used = !found.dark.length ? [normal] : h.lord ? [dark] : [dark, normal]; if (used.some(p => p.at.size < 3)) return null;
  for (const p of used) { p.rows = [...p.at].flatMap(([f, by]) => [...by].map(([k, w]) => [f, k, w])); p.of = new Float64Array(fams.size); p.kinds = new Float64Array(K); p.by = new Float64Array(fams.size * K); for (const [f, k, w] of p.rows) { p.of[f] += w; p.kinds[k] += w; p.by[f * K + k] += w; } }
  const plays = used.length === 1 ? [[used[0], used[0], used[0], 1]] : [0, 1, 2].flatMap(sure => [0, 1].flatMap(a => [0, 1].map(b => { const d = [a, b]; return [...[0, 1, 2].map(n => n === sure || d.shift() ? dark : normal), (a ? share : 1 - share) * (b ? share : 1 - share) / 3]; })));
  const out = new Float64Array(K * K * K);
  for (const [a, b, c, p] of plays) for (const [f, k, w] of a.rows) { const p1 = p * w / a.sum, rest = b.sum - b.of[f]; for (const [g, l, v] of b.rows) { if (g === f) continue; const p2 = p1 * v / rest / (c.sum - c.of[f] - c.of[g]), at = (k * K + l) * K; for (let m = 0; m < K; m++) { const left = c.kinds[m] - c.by[f * K + m] - c.by[g * K + m]; if (left > 1e-9) out[at + m] += p2 * left; } } }
  const sets = new Map(); out.forEach((p, n) => { if (!p) return; const s = [...new Set([Math.floor(n / K / K), Math.floor(n / K) % K, n % K])].sort((x, y) => x - y), key = s.join(), x = sets.get(key); if (x) x[1] += p; else sets.set(key, [s, p]); });
  return [...sets.values()]; }
/* Every line a reveal of this item can show. */
function offerable(P, item) { options(P, item, () => 0.5); const { dark, normal } = OFFERED.get(item); return [...new Set([...dark, ...normal])]; }
/* The same draw as options(), as the bare lines without their rolls: for counting tens of thousands of reveals of one item. Returns a function that draws once. */
function offers(P, item, rng, share = P.shares[1]) { options(P, item, rng, share); const h = item.mods.find(m => m.hidden), { dark, normal } = OFFERED.get(item), pool = l => { let sum = 0; return { l, kinds: new Set(l.map(m => m.family)), upTo: l.map(m => sum += m.src === "abyss" ? 1 : m.w), sum }; };
  const bone = pool(dark), roll = pool(normal), both = pool([...normal, ...dark]), left = (p, got) => p.kinds.size > got.length || [...p.kinds].some(f => !got.some(m => m.family === f));
  const one = (p, got) => { for (;;) { const x = rng() * p.sum; let a = 0, b = p.l.length - 1; while (a < b) { const c = a + b >> 1; if (p.upTo[c] > x) b = c; else a = c + 1; } const m = p.l[a]; if (!got.some(g => g.family === m.family)) return m; } };   // a line of a kind that is there already is drawn again: the same as leaving that kind out
  return () => { const got = [], sure = Math.floor(rng() * 3);
    while (got.length < 3) { let p = dark.length && (h.lord || got.length === sure || rng() < share) ? bone : roll; if (!left(p, got) && !(h.lord && dark.length)) p = both; if (!left(p, got)) break; got.push(one(p, got)); }
    return got; }; }
const choose = (item, option) => ({ ...item, mods: item.mods.map(m => m.hidden ? option : m) });

// --- what the numbers on it come to, at 20% quality ---
const sum = (lines, re) => lines.reduce((s, t) => { const m = re.exec(t); return s + (m ? +m[1] : 0); }, 0);
const texts = item => [...item.mods.filter(m => !m.hidden), ...(item.runes || [])].flatMap(m => String(m.text || "").split(/\n| \/ /));
// ele: what a point of fire, cold or lightning damage counts for, where buyers pay less for it.
function damage(item, ele = 1) { const b = item.stats; if (!b?.hit?.Physical || !b.rate) return null; const t = texts(item), base = k => b.hit[k] ? (b.hit[k][0] + b.hit[k][1]) / 2 : 0;
  const all = k => base(k) + t.reduce((s, x) => { const m = new RegExp(`^Adds ([\\d.]+) to ([\\d.]+) ${k} Damage$`, "i").exec(x); return s + (m ? (+m[1] + +m[2]) / 2 : 0); }, 0);
  const phys = all("Physical") * (1 + sum(t, /^([\d.]+)% increased Physical Damage$/i) / 100) * 1.2;
  return Math.round((phys + ele * (all("Fire") + all("Cold") + all("Lightning")) + all("Chaos")) * (1 + (sum(t, /^([\d.]+)% increased Attack Speed$/i) - sum(t, /^([\d.]+)% reduced Attack Speed$/i)) / 100) * b.rate); }
function defence(item) { const b = item.stats, t = texts(item), out = []; if (!ARMOUR.has(item.kind)) return out;
  for (const [key, name] of [["armour", "Armour"], ["evasion", "Evasion Rating"], ["energy_shield", "Energy Shield"]]) { const low = b?.[key]?.max ?? b?.[key]; if (!low) continue; const word = name.split(" ")[0];
    const more = t.reduce((s, x) => { const m = /^([\d.]+)% increased (.+)$/i.exec(x); return s + (m && !/recharge|global|from|recovery|maximum/i.test(m[2]) && new RegExp(`\\b${name === "Energy Shield" ? name : word}\\b`, "i").test(m[2]) && /^(Armour|Evasion|Energy)/i.test(m[2]) ? +m[1] : 0); }, 0);
    out.push([name === "Evasion Rating" ? "Evasion" : name, Math.round((low + sum(t, new RegExp(`^\\+([\\d.]+) to (?:maximum )?${name}$`, "i"))) * (1 + more / 100) * 1.2)]); }
  return out; }

// --- what a walkthrough asks about an item ---
/* A line: is (its whole text, numbers as #), has (part of it), min (its first number), sum (all its numbers), tier (at worst), level (at least), side, made (roll, craft, abyss, blood), locked, any, all, not. */
function fits(m, c) { return Object.entries(c).every(([k, v]) => k === "is" ? norm(m.text) === norm(v) : k === "has" ? norm(m.text).includes(norm(v)) : k === "min" ? (values(m.text)[0] || 0) >= v : k === "sum" ? values(m.text).reduce((a, b) => a + b, 0) >= v
  : k === "tier" ? m.tier != null && m.tier <= v : k === "level" ? (m.level || 0) >= v : k === "any" ? v.some(x => fits(m, x)) : k === "all" ? v.every(x => fits(m, x)) : k === "not" ? !fits(m, v) : k === "n" ? true : k === "hidden" || k === "locked" ? !!m[k] === v : m[k] === v); }
/* An item: open or full (a side), rarity, damage or defence (at least), count ({ prefix, suffix }: at least so many), line (a line it has, n of them), last (what just landed),
   lowest (what Whittling would take), score ({ least, of: [a line with times] }: its numbers added up, or with first: true only the first number of each), second (room for two crafted lines), any, all, not. Anything else is a line it has. */
const points = (item, v) => v.of.reduce((s, { times, first, ...x }) => s + times * item.mods.filter(m => fits(m, x)).reduce((a, m) => a + values(m.text).slice(0, first ? 1 : 9).reduce((b, y) => b + y, 0), 0), 0);
const ABOUT = new Set(["open", "full", "rarity", "damage", "defence", "count", "line", "last", "lowest", "score", "second", "any", "all", "not"]);
function holds(item, c, came = []) { if (!c) return true; const rest = {};
  for (const [k, v] of Object.entries(c)) { if (!ABOUT.has(k)) { rest[k] = v; continue; }
    const ok = k === "open" ? open(item, v) : k === "full" ? !open(item, v) : k === "rarity" ? item.rarity === v : k === "damage" ? (damage(item) || 0) >= v : k === "defence" ? defence(item).reduce((s, x) => s + x[1], 0) >= v
      : k === "line" ? item.mods.filter(m => !m.hidden && fits(m, v)).length >= (v.n || 1) : k === "count" ? Object.entries(v).every(([s, n]) => on(item, s).length >= n) : k === "lowest" ? lowest(item).some(m => fits(m, v))
      : k === "second" ? !!item.second === v : k === "score" ? points(item, v) >= v.least : k === "last" ? came.some(m => fits(m, v)) : k === "any" ? v.some(x => holds(item, x, came)) : k === "all" ? v.every(x => holds(item, x, came)) : !holds(item, v, came);
    if (!ok) return false; }
  return !Object.keys(rest).length || item.mods.filter(m => (rest.hidden || !m.hidden || rest.made) && fits(m, rest)).length >= (rest.n || 1); }

/* The chance that a use ends in each branch: { p: [..], low, high, label }. test(end) gives the branch's number. */
function chances(P, item, act, count, test, rng = Math.random) {
  if (kindOf(act.use, P).type !== "reveal") { const p = Array(count).fill(0), all = ends(P, item, act, rng); for (const e of all) p[test(e)] += e.p; return { p, low: p, high: p, label: label(P, item, act), some: all.length }; }
  const at = [P.shares[0], P.shares[2]].map(share => { const p = Array(count).fill(0), n = 400; for (let i = 0; i < n; i++) p[test({ options: options(P, item, rng, share), again: () => options(P, item, rng, share) })] += 1 / n; return p; });
  return { p: at[0].map((x, i) => (x + at[1][i]) / 2), low: at[0].map((x, i) => Math.min(x, at[1][i])), high: at[0].map((x, i) => Math.max(x, at[1][i])), label: P.odds ? "estimate" : "missing" }; }
/* Where a use's chances come from: sure, listed, estimate or missing. */
function label(P, item, act) { const k = kindOf(act.use, P); if (["crafted", "bone", "socket", "rune", "Orb of Annulment", "Fracturing Orb"].includes(k.type) || act.hold) return "sure"; if (k.type === "blood") return "estimate"; if (k.type === "reveal") return P.odds ? "estimate" : "missing";
  const blind = SIDES.some(s => rollable(P, item, s, k.floor).some(m => m.weight == null)); return blind ? "missing" : k.type === "forge" ? "estimate" : "listed"; }
/* Which lines a use can take, with chances, and what one new roll can be: { gone: [[line, p]], lines: [{ text, side, p, tiers }], sides, label, each } */
function odds(P, item, act) { const all = ends(P, item, act, () => 0.5, 1), k = kindOf(act.use, P), gone = new Map(), lines = new Map(), sides = { prefix: 0, suffix: 0 };
  if (k.type === "reveal" || !all.length) return { gone: [], lines: [], sides, label: label(P, item, act) };
  const list = draws(P, item, act, () => 0.5), multi = all.length === 1 && list.length > 2 || (act.omens || []).some(o => /Greater/.test(o));
  let states = [{ p: 1, item, came: null }], done = false; // up to and with the first new line
  for (const d of list) { if (done) break; states = states.flatMap(o => { const l = d(o.item), t = total(l); return l.map(([w, go]) => { const [next, off, landed] = go(); if (landed) done = true; if (off) gone.set(off, (gone.get(off) || 0) + o.p * w / t); return { p: o.p * w / t, item: next, came: landed }; }); }); }
  for (const o of states) if (o.came) { const m = o.came, key = m.side + norm(m.text), row = lines.get(key) || { text: plain(m.range || m.text), side: m.side, p: 0, tiers: new Map(), hidden: m.hidden, src: m.src }; row.p += o.p; sides[m.side] += o.p; const t = row.tiers.get(m.id) || { tier: m.tier, level: m.level, text: m.range, p: 0, id: m.id }; t.p += o.p; row.tiers.set(m.id, t); lines.set(key, row); }
  return { gone: [...gone].sort((a, b) => b[1] - a[1]), lines: [...lines.values()].map(r => ({ ...r, tiers: [...r.tiers.values()].sort((a, b) => b.level - a.level) })).sort((a, b) => b.p - a.p), sides, label: label(P, item, act), each: multi }; }

// --- following a walkthrough by itself ---
const stepOf = (g, id) => g.steps.find(s => s.id === id), after = (g, s, go) => go === "again" ? s.id : !go || go === "next" ? g.steps[g.steps.indexOf(s) + 1]?.id || "done" : go;
/* A step's `mark` names the lines it marks, and `more` { if, mark } others that it marks too on an item that `if` holds for. With `hold` they are only marked:
   the reforge comes with a later step, which then reforges every mark at once. */
function marks(item, s) { const more = s.more && holds(item, s.more.if) ? s.more.mark : null; return s.mark ? item.mods.map((m, i) => [m, i]).filter(([m]) => !m.locked && !pending(m) && (fits(m, s.mark) || more && fits(m, more))).map(x => x[1]).slice(0, s.mark.n || 9) : []; }
/* Runes on an item that may have some already: how many of the step's rune are still missing, the orbs for sockets that aren't there, and `over` when every socket
   is taken, so that the rune goes over another one. */
function runing(item, s) { const n = s.count || 1, have = (item.runes || []).filter(r => r.name === s.use).length, room = Math.max(item.sockets || 0, sockets(item.kind)), free_ = room - (item.runes || []).length, times = Math.max(1, Math.min(n - have, free_ || n));
  return { times, over: !!s.over || free_ < 1, also: s.also && Object.fromEntries(Object.entries(s.also).map(([m, c]) => [m, /Artificer/.test(m) ? Math.min(c, Math.max(0, room - (item.sockets || 0))) : c]).filter(x => x[1])) }; }
const isRune = s => /\bRune\b|^Astrid.s|^Kolr/.test(s.use || "");
const actOf = (item, s) => ({ use: s.use, ...(s.mark && !s.hold && item.mods.some(pending) ? { reforge: true } : {}), omens: s.omens || [], marks: marks(item, s), ...(s.hold ? { hold: true } : {}), ...(isRune(s) ? runing(item, s) : s.over ? { over: true } : {}) });
/* The item has what this step is for, so the step is passed over: its rune or a better one is in, its line is there, its places are full. */
function had(P, item, s) { const k = kindOf(s.use, P), side = sideOf(s.omens || []), abyssal = item.mods.some(m => m.made === "abyss"), val = i => damage(i) || defence(i).reduce((a, x) => a + x[1], 0);
  if (k.type === "rune" && !s.over) { const a = actOf(item, s); if ((item.runes || []).filter(r => r.name === s.use).length >= (s.count || 1)) return true; if (!a.over) return false; const now = val(item); return !!now && val(use(P, item, a).item) <= now; }
  if (s.mark && !marks(item, s).length) return s.hold || !item.mods.some(pending); if (!why(P, item, actOf(item, s))) return false;
  switch (k.type) { case "reveal": case "bone": return abyssal; case "socket": return true; case "forge": case "Fracturing Orb": return item.mods.some(m => m.locked);
    case "crafted": return item.rarity === "rare" && P.essences[s.use].some(i => item.mods.some(m => m.id === P.mods[i].id || norm(m.text) === P.mods[i].norm));
    case "Exalted Orb": return item.rarity === "rare" && !(side ? open(item, side) : SIDES.some(x => open(item, x)));
    case "Orb of Transmutation": case "Orb of Alchemy": return item.rarity !== "normal"; case "Orb of Augmentation": case "Regal Orb": return item.rarity === "rare" || k.type === "Orb of Augmentation" && item.mods.length > 1; } return false; }
// A rune step that isn't done on an item yet: a socket still waits for the step's rune.
const lacking = (item, s) => !!s && isRune(s) && !(s.skip && holds(item, s.skip)) && (item.runes || []).filter(r => r.name === s.use).length < (s.count || 1) && !runing(item, s).over;
// A step that sends some items elsewhere first: where to, unless the owner said no to that for this item. kept: the steps they said no to.
const turned = (s, item, kept) => s?.first && !kept?.[s.first.go] && holds(item, s.first.if) ? s.first.go : null;
// A step with a limit is left for limit.go once that much is spent: in all, or since the step limit.since was first reached. from: what was spent when each step was.
const spentOut = (s, spent, from) => s?.limit && spent - (s.limit.since ? from[s.limit.since] ?? spent : 0) >= s.limit.spent;
function branch(g, s, item, came) { const i = (s.next || [{}]).findIndex(n => holds(item, n.if, came)); return i < 0 ? { go: "stop", say: "No branch fits", at: -1 } : { ...(s.next || [{}])[i], at: i }; }
const worthOf = (item, o, ele) => { const with_ = choose(item, o); return damage(with_, ele) ?? defence(with_).reduce((s, x) => s + x[1], 0); };
/* What the walkthrough takes of the options: { at, good }. good: worth stopping the looking for. */
function best(item, s, opts) { const list = Array.isArray(s.take) ? s.take : [], hit = list.map(c => opts.findIndex(o => fits(o, c))).find(i => i >= 0); if (hit != null) return { at: hit, good: true };
  const by = s.else || (s.take === "damage" ? "damage" : "low"), score = o => by === "low" ? -(o.level || 0) : by === "high" ? o.level || 0 : worthOf(item, o, s.ele), at = opts.reduce((b, o, i) => score(o) > score(opts[b]) ? i : b, 0);
  return { at, good: !list.length && (!s.gain || worthOf(item, opts[at], s.ele) - worthOf(item, { ...opts[at], text: "" }, s.ele) >= s.gain) }; }
function look(P, item, s, rng, share) { let o = options(P, item, rng, share), b = best(item, s, o), h = item.mods.find(m => m.hidden); if (!b.good && h?.echo) { o = options(P, item, rng, share); b = best(item, s, o); } return { options: o, ...b }; }
const names = (s, act) => [...Array(s.mark && act.reforge ? act.marks.length : Math.max(1, s.mark ? act.marks.length : act.times || s.count || 1)).fill(s.use === "Reveal" ? null : s.use), ...(s.omens || []), ...Object.entries(act.also || s.also || {}).flatMap(([n, c]) => Array(c).fill(n))].filter(Boolean);
/* One whole try: { how: done | stop | budget | stuck, spent, item, uses, items, rounds }. "new" starts over with another base from fresh(), at the price base.
   watch sees every step played: { s, before, item, came, good, paid, to, at, used }. */
function play(P, g, item, { rng = Math.random, price = () => 0, budget = g.budget || Infinity, most = 3000, fresh = null, base = 0, watch = null, from: first = g.steps[0].id } = {}) {
  let at = first, spent = base, uses = 0, items = 1; const seen = {}, from = {}; const end = how => ({ how, spent, item, uses, items, rounds: Math.max(...Object.values(seen)), at });
  while (uses < most) { const s = stepOf(g, at); if (!s) return end("stuck"); from[at] ??= spent; if (spentOut(s, spent, from)) { at = s.limit.go; if (at === "done" || at === "stop") return end(at); continue; } seen[at] = (seen[at] || 0) + 1; let came = [], paid = 0, good = false; const before = item;
    if (s.use) { const act = actOf(item, s); if (!(s.skip && holds(item, s.skip))) { const cost = names(s, act).reduce((t, n) => t + (price(n) || 0), 0); if (spent + cost > budget) return end("budget");
        if (s.use === "Reveal") { const l = look(P, item, s, rng); if (!l.options.length) return end("stuck"); came = [l.options[l.at]]; good = l.good; item = choose(item, came[0]); }
        else for (let i = 0; i < (act.times || s.count || 1); i++) { if (why(P, item, act)) { if (i || kindOf(s.use, P).type === "rune") break; return { ...end("stuck"), why: why(P, item, act) }; } const r = use(P, item, act, rng); item = r.item; came.push(...r.came); }
        spent += cost; paid = cost; } }
    uses++; const b = branch(g, s, item, came), to = after(g, s, b.go); watch?.({ s, before, item, came, good, paid, to, at: b.at, used: !(s.skip && holds(before, s.skip)) }); if (to === "done" || to === "stop") return end(to);
    if (to === "new") { if (!fresh) return end("stop"); if (spent + base > budget) return end("budget"); item = fresh(); items++; spent += base; at = g.steps[0].id; } else at = to; }
  return end("stuck"); }

// --- an item to start from ---
const blank = (base, ilvl, rarity = "normal") => ({ base: base.name, pool: base.pool, kind: base.kind, ilvl, rarity, mods: [], sockets: 0, runes: [], stats: base, implicits: base.implicits || [] });
/* The start of a walkthrough: a line for each it names, as good as it asks and otherwise as luck has it, or a copied item. */
function start(P, base, g, rng = Math.random) { if (g.start?.paste) return read(g.start.paste, [base], P).item;
  const item = blank(base, g.ilvl || 82, g.start?.rarity || "normal");
  const high = m => ({ ...m, text: m.text.replace(/\((-?[\d.]+)-(-?[\d.]+)\)/g, "$2") });
  for (const c of g.start?.mods || []) { const { locked, made = "roll", any, ...rest } = c, want = any ? any[Math.floor(rng() * any.length)] : rest, srcs = made === "craft" ? ["essence"] : made === "abyss" ? ["abyss", "roll"] : made === "soul" ? ["soul"] : ["roll"], as = made === "soul" ? "roll" : made;
    const has = taken(item), l = P.mods.filter(m => srcs.includes(m.src) && m.level <= item.ilvl && open(item, m.side) && !m.groups.some(x => has.has(x)) && fits(high(m), want)); if (!l.length) throw Error(`No line of this base fits ${JSON.stringify(want)}`);
    const m = pickOne(l.map(x => [x.w || 1, x]), rng)[1], more = locked ? { locked: true } : {}; let n = line(m, rng, as, more); for (let i = 0; i < 60 && !fits(n, want); i++) n = line(m, rng, as, more); if (!fits(n, want)) n = { ...line(m, rng, as, more), text: high(m).text }; item.mods.push(n); }
  return item; }

// --- reading a copied item ---
/* What the game's Ctrl+C or Ctrl+Alt+C text says. bases: the list to find the base in. P: that base's lines, or nothing yet. Returns { base, item } or { problem }. */
function read(text, bases, P) {
  text = String(text).replace(/\r\n/g, "\n").trim(); const parts = text.split(/^-{4,}$/m).map(p => p.split("\n").map(l => l.trim()).filter(Boolean)), top = parts[0] || [];
  const rarity = (/^Rarity: (\w+)/m.exec(text) || [])[1]?.toLowerCase(); if (!rarity) return { problem: "That doesn’t look like a copied item. Hover it in the game and press Ctrl+C." };
  if (!["normal", "magic", "rare"].includes(rarity)) return { problem: `A ${rarity} item can’t be crafted here.` };
  const named = top.filter(l => !/^(Item Class|Rarity):/.test(l)), title = named.at(-1) || ""; // a magic item's title holds its base
  const clean = title.replace(/^(Superior|Exceptional) /, ""), base = bases.find(b => b.name === clean) || (rarity !== "rare" ? bases.filter(b => clean.includes(b.name)).sort((a, b) => b.name.length - a.name.length)[0] : null);
  if (!base) return { problem: `The base “${title}” isn’t in the game data here.` };
  const item = { ...blank(base, +(/^Item Level: (\d+)/m.exec(text) || [0, 82])[1], rarity), name: named.length > 1 ? named[0] : "", corrupted: /^(Corrupted|Mirrored|Sanctified)$/m.test(text) };
  item.sockets = ((/^Sockets?: (.+)$/m.exec(text) || [])[1] || "").split(/\s+/).filter(Boolean).length; if (!P) return { base, item };
  const from = parts.findIndex(p => p.some(l => /^Item Level:/.test(l))), rows = []; let head = null;
  for (const p of parts.slice(from + 1)) { head = null; for (const raw of p) {
    const h = /^\{\s*(.*?)\s*Modifier\b(?:\s*"([^"]*)")?(?:\s*\(Tier: (\d+)\))?/.exec(raw); if (h) { head = { words: h[1].toLowerCase(), tier: +h[3] || null, lines: [] }; rows.push(head); continue; }
    if (/^(Fractured Item|Corrupted|Mirrored|Sanctified|Note:|Unidentified)/.test(raw) || /^\(.*\)$/.test(raw)) continue;
    const tag = (/\((rune|implicit|crafted|fractured|desecrated|enchant)\)$/.exec(raw) || [])[1], t = raw.replace(/\s*\((?:rune|implicit|crafted|fractured|desecrated|enchant|augmented)\)$/, "").replace(/\s*— Unscalable Value/, "").replace(/(\d)\((-?[\d.]+)-+(-?[\d.]+)\)/g, "$1").trim();
    if (head && !tag) head.lines.push(t); else if (tag === "rune") item.runes.push({ name: "", text: t }); else if (tag !== "implicit" && tag !== "enchant" && /\d|[a-z]/.test(t) && (tag || !/:/.test(t))) rows.push({ words: tag || "", loose: true, lines: [t] }); } }
  // The game adds up equal runes in one line: 36% on two sockets is twice the 18% rune.
  const whole = x => Object.keys(P.runes).find(n => norm(P.runes[n]) === norm(x) && values(P.runes[n]).join() === values(x).join());
  item.runes = item.runes.flatMap(r => { if (whole(r.text)) return [{ ...r, name: whole(r.text) }]; for (let k = 2; k <= item.sockets - item.runes.length + 1; k++) { const part = r.text.replace(/\d+(\.\d+)?/g, x => String(+(x / k).toFixed(2))); if (whole(part)) return Array.from({ length: k }, () => ({ name: whole(part), text: part })); } return [r]; });
  const shape = new Map(); for (const m of P.mods) shape.set(m.norm, [...(shape.get(m.norm) || []), m]);
  const inside = (m, t) => held(m.text, values(t));
  for (let i = 0; i < rows.length; i++) { const r = rows[i]; if (!r.lines.length && /desecrat/.test(r.words)) r.lines.push("Unrevealed"); if (/implicit|unique/.test(r.words) || !r.lines.length || (r.loose && !r.words && item.implicits.some(x => norm(x) === norm(r.lines[0])))) continue;
    if (r.loose && rows[i + 1]?.loose && !shape.has(norm(r.lines[0])) | shape.has(norm(r.lines[0] + "\n" + rows[i + 1].lines[0])) && shape.has(norm(r.lines[0] + "\n" + rows[i + 1].lines[0]))) { r.lines.push(rows[i + 1].lines[0]); if (rows[i + 1].words) r.words += rows[i + 1].words; rows.splice(i + 1, 1); }
    if (r.lines.length > 1 && !shape.has(norm(r.lines.join("\n"))) && shape.has(norm(r.lines.slice().reverse().join("\n")))) r.lines.reverse(); // the game may show a double line the other way round
    const t = r.lines.join("\n"), side = /prefix/.test(r.words) ? "prefix" : /suffix/.test(r.words) ? "suffix" : null, made = /desecrat/.test(r.words) ? "abyss" : /craft/.test(r.words) ? "craft" : "roll", locked = /fractur/.test(r.words);
    const grade = /^(greater |perfect )?forgemark\b/i.exec(t); if (grade && !locked) { const use = Object.keys(FORGE).find(n => forgeFits(n, item.kind) && FORGE[n][1] === { greater: 35, perfect: 50 }[(grade[1] || "").trim().toLowerCase()] || forgeFits(n, item.kind) && !grade[1]); if (use) { item.mods.push(marked(use, side || "prefix")); continue; } }
    if (/unrevealed|^desecrated (prefix|suffix)/i.test(t)) { item.mods.push({ side: side || (/suffix/i.test(t) ? "suffix" : "prefix"), made: "abyss", hidden: true, text: "Unrevealed line", groups: [], level: null, floor: 0 }); continue; }
    const order = made === "craft" ? ["essence", "roll"] : made === "abyss" ? ["abyss", "roll"] : ["roll", "blood", "essence", "abyss"], rank = m => { const x = order.indexOf(m.src); return x < 0 ? 9 : x; };
    const l = (shape.get(norm(t)) || []).filter(m => !side || m.side === side), hits = l.filter(m => inside(m, t)), pool = (hits.length ? hits : l).slice().sort((a, b) => rank(a) - rank(b) || (b.tier === r.tier) - (a.tier === r.tier) || (hits.length ? 0 : Math.abs((ranges(a.text)[0]?.[0] || 0) - (values(t)[0] || 0)) - Math.abs((ranges(b.text)[0]?.[0] || 0) - (values(t)[0] || 0))));
    const m = pool[0]; item.mods.push(m ? { id: m.id, src: m.src, side: m.side, level: m.level, tier: m.tier, groups: m.groups, family: m.family, range: m.text, text: t, made, ...(locked ? { locked: true } : {}) }
      : { side: side || (item.mods.filter(x => x.side === "prefix").length < 3 ? "prefix" : "suffix"), level: null, groups: [norm(t)], text: t, made, strange: true, ...(locked ? { locked: true } : {}) }); }
  if (rarity === "magic" && item.mods.length > 2) item.mods.length = 2;
  item.second = item.mods.filter(m => m.made === "craft").length > 1 || item.runes.some(r => /additional Crafted Modifier/.test(r.text)); const opened = item.runes.map(r => P.opens?.[r.name]).filter(Boolean); if (opened.length) item.opens = opened; return { base, item }; }
/* A copied item whose marked line isn't told as one: nobody has shown how the game writes it. The mark stays, in place of a line that is new here or the old one. */
function keepMarks(was, item) { const l = was?.mods.filter(pending) || []; if (!l.length || item.rarity !== "rare" || item.mods.some(m => m.locked || pending(m))) return item; const mods = item.mods.slice();
  for (const k of l) { const i = mods.findIndex(m => m.side === k.side && !pending(m) && (m.strange || k.was && m.text === k.was)); if (i >= 0) mods[i] = k; else if (mods.filter(m => m.side === k.side).length < 3) mods.push(k); } return { ...item, mods }; }
const same = (a, b) => a && b && a.rarity === b.rarity && ["mods", "runes"].every(k => (a[k] || []).map(m => m.text).sort().join() === (b[k] || []).map(m => m.text).sort().join());
/* Where a copied item is in a walkthrough: after the step the owner was on, or else the last step it is ready for. An item that isn't rare yet is at its first:
   with one line on each side it reads as full, like a finished one. */
function find(g, item, was, at) { const s = at && stepOf(g, at);
  if (s && was && !same(was, item)) { const texts_ = was.mods.map(m => m.text), came = item.mods.filter(m => !texts_.includes(m.text)), b = branch(g, s, item, came), to = after(g, s, b.go), next = stepOf(g, to); if (b.at >= 0 && (!next || !next.when || came.length <= (s.count || 1) || holds(item, next.when, came))) return { to, say: b.say, came }; }
  const l = g.steps.filter(x => x.when && holds(item, x.when)); const bone = item.mods.some(m => m.hidden) && l.find(x => x.use === "Reveal"); return l.length ? { to: (bone || l.at(item.rarity === "rare" ? -1 : 0)).id, came: [] } : null; }

return { ROOMY, sockets, lacking, pending, keepMarks, norm, plain, values, ranges, rolled, prepare, line, tune, worded, free, clash, replaceable, kindOf, omensFor, why, use, ends, odds, chances, label, options, offers, offerable, threes, choose, best, look, damage, defence, fits, holds, lowest, left, open, on, room, rollable, abyss, taken, stepOf, turned, spentOut, points, after, marks, actOf, had, isRune, branch, names, play, blank, start, read, find, same, sockets, sideOf, LORDS, FORGE, BLOOD, FLOORS, RARE, WEAPON, ARMOUR, JEWELLERY, MARTIAL, SHARES, forgeFits, PARTS };
})();
if (typeof module !== "undefined") module.exports = Sim;
