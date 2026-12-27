/* What a wombgift is worth with a set of Genesis Tree points. No page code here: tests and the tab both use it.
   Prices are in div by item name, jewellery in `p.gear`. It holds no number of the game: rates
   come from the table wombgift_rate, node effects and links from wombgift_node, prices from the exchange and saved listings. */
(root => {
  // The rows of the toolkit's table wombgift_rate, sorted by what they say. No rate, level or estimate stands in this file.
  function table(rows) {
    const o = { least: {}, points: {}, blood: {} }, of = (kind, gift) => Object.fromEntries(rows.filter(r => r.kind === kind && (!gift || r.gift === gift)).map(r => [r.item, r.value]));
    for (const r of rows) if (r.kind === "hiveblood") (o.blood[r.gift] ??= {})[r.level] = r.value;
    Object.assign(o, { least: of("lowest level"), points: Object.fromEntries(rows.filter(r => r.kind === "points").map(r => [r.gift, r.value])), birth: of("birth"), refined: of("refined birth"), orbs: of("orb share"), quality: of("quality share"),
      special: of("special share"), chance: of("chance"), stack: of("stack"), weight: of("modifier weight"), suffixes: Object.entries(of("suffix count")).map(([n, v]) => [+n, v]), from: of("gift level").lowest ?? 1 });
    const change = l => Object.values(o.blood).some(b => b[l] !== b[l - 1]), all = Object.keys(Object.values(o.blood)[0] || {}).map(Number), last = Math.max(o.from, ...all.filter(change));
    o.levels = all.filter(l => l >= o.from && l <= last); return o; // above the last one nothing changes any more
  }
  const GIFT = { Currency: "Lavish", Amulets: "Ornate", Rings: "Signet", Belts: "Banded" };
  const TIERED = new Set(["Orb of Transmutation", "Orb of Augmentation", "Regal Orb", "Exalted Orb", "Chaos Orb", "Jeweller's Orb"]);
  const PLUS = { "transmutation": "Orb of Transmutation", "augmentation": "Orb of Augmentation", "alchemy": "Orb of Alchemy" };

  const choicesOf = n => { // the options of a node that lets you pick one
    const s = n.s, t = n.d.slice(1).filter(x => !x.startsWith("brequel") && !x.startsWith("Genesis"));
    return s["brequel_display_item_cannot_be_base_type"] || s["brequel_display_cannot_have_modifiers_of_type"] || s["brequel_display_crafted_modifier_chance_%"] || s["brequel_display_base_type_chance_%"] ||
      s["brequel_display_has_modifier_of_type"] || s["brequel_display_empty_modifier"] ? t : null;
  };
  const labelOf = o => o.replace(/^Birthed Items (always have|cannot have|cannot be|have) (an? )?/, (m, v) => ({ "always have": "Always ", "cannot have": "No ", "cannot be": "No ", have: "" })[v])
    .replace(/ Modifier/, " modifier").replace(/^Cannot Birth /, "No ").replace(/^(an? )?5% chance to (be crafted with|have a) /, "Crafted ").replace(/^(\d+)% chance to be /, "").replace(/''/g, "");

  // What a node does in short lines. The game's text is long, breaks in the middle of a sentence, and sometimes has a raw stat line in it that says the same again.
  const SHORT = [[/^Birthed Items (cannot be|cannot have Modifiers of type)$/, "Blocks one of these"], [/^Birthed Items have a Modifier of type$/, "Always has one of these"], [/^Birthed Items have an empty Modifier of type$/, "Always leaves one empty"], [/^(.+) chance for Birthed Items to be$/, "$1 chance to be one of these"],
    [/^Birthed Items have (?:an? )?(\S+ (?:increased )?chance) to be crafted with ''(.+)''$/, "$1 of the crafted modifier “$2”"], [/^Birthed Items have (\S+ (increased )?chance) to be /, "$1 of "], [/^Birthed Items have Minimum Modifier Level (\d+)$/, "All modifiers are at least level $1"], [/^(.+) on Birthed Items have Minimum Modifier Level (\d+)$/, "$1 are at least level $2"], [/^(.+ )?Modifiers on Birthed Items roll their values an additional (\d+) times, keeping the highest value$/, "$1Modifier values roll $2 more times, best kept"], [/ on Birthed Items have maximum values$/, " have their highest values"],
    [/^Birthed Items can roll additional (\w+)-related Modifiers$/, "$1 modifiers can roll"], [/^Birthed Items always have /, "Always has "], [/^Birthed Items cannot have /, "No "], [/^Cannot Birth /, "No "], [/^Can only Birth /, "Only "], [/^Birthing consumes (\S+) reduced Hiveblood$/, "Uses $1 less Hiveblood"], [/ chance for Birthing to not consume Hiveblood$/, " chance to use no Hiveblood"],
    [/^Birthed Breach Rings have (\S+) chance to instead Birth as an? /, "$1 chance for a Breach Ring to be a "], [/^All Birthed items are converted to /, "Everything turns into "], [/ chance for Birthed Currency to be an? /, " chance of a "], [/ chance for Birthed Catalysts to be /, " chance for catalysts to be "], [/ chance for Birthed Items to have a Crafted Modifier$/, " chance of a crafted modifier"],
    [/ Surpassing chance/, " chance"], [/^Birth an additional item of the same type when Birthing /, "One more of the same with "], [/ to Birth an additional (\d+ to \d+) items of the same type/, " of $1 more of the same"], [/ additional items? of the same type/i, " more of the same"], [/ chance to Birth an additional (\d)/, " chance of $1"], [/ chance to Birth an? (\d+ to \d+) additional (.+) when Birthing .+$/, " chance of $1 more $2"], [/ chance to Birth an additional /, " chance of one more "], [/ chance to Birth /, " chance of "], [/ when Birthing Catalysts$/, ""], [/ when Birthing /, " with "], [/^Birthed /, ""], [/Birthed /g, ""], [/\b(M)odifier/g, "modifier"], [/ of a ([AEIOU])/, " of an $1"]];
  function says(n, choice) { const out = []; for (const x of choice ? n.d.slice(0, 1) : n.d) { if (/^brequel |^Genesis: |\[[-\d.]+\]$/.test(x)) continue; if (out.length && (/^[a-z]/.test(x) || /( when|,|Items)$/.test(out.at(-1)))) out[out.length - 1] += " " + x; else out.push(x); }
    return (out.length ? out : [n.n]).map(x => { x = SHORT.reduce((t, [a, b]) => t.replace(a, (...m) => b.replace(/\$(\d)/g, (_, i) => m[i] ?? "")), x); return x[0].toUpperCase() + x.slice(1); }); }

  function make(D) {
    const nodes = D.nodes, near = Object.fromEntries(Object.entries(nodes).map(([g, n]) => [g, n.l])), first = Object.fromEntries(Object.entries(nodes).filter(([, n]) => n.start).map(([g, n]) => [n.t, g])), O = table(D.rates), LEVELS = O.levels;
    const opts = {}; for (const g in nodes) { const c = choicesOf(nodes[g]); if (c) opts[g] = c; }

    // Worked out once: every value of the page asks for these thousands of times.
    const least = {}, floors = {}; for (const g in nodes) { const o = floors[g] = []; for (const k in nodes[g].s) if (/minimum_.*modifier_level[ab]?$/.test(k)) o.push([k.replace(/(level)[ab]$/, "$1"), nodes[g].s[k]]); }
    for (const t in D.pool) for (const m of D.pool[t]) least[t + m[0]] = asks(m);
    const plus3 = b => D.pool.Amulets.filter(m => new RegExp(`^Global(Increase)?${b}.*Level3$`).test(m[0])), PLUS3 = D.pool.Amulets ? ["Spell", "Minion", "Melee", "Projectile"].map(b => [b, new Set(plus3(b).map(m => m[0]))]) : []; PLUS3.level = D.pool.Amulets && Math.min(...plus3("").map(m => m[2]));
    const read = (tree, ids, pick) => {
      const s = {}, chose = [], floor = {};
      for (const g of ids) { const n = nodes[g]; for (const k in n.s) s[k] = (s[k] || 0) + n.s[k]; if (opts[g]) chose.push([g, opts[g][pick?.[g] ?? 0]]); for (const [k, v] of floors[g]) if (!(floor[k] >= v)) floor[k] = v; }
      Object.defineProperty(s, "min", { value: ks => { let v = 0; for (const k of ks) if (floor[k] > v) v = floor[k]; return v; } });
      return { s, chose };
    };
    const has = (s, k) => s[k] || 0;
    // "10_additional_exalted_orb_chance_%": 20 and "3_to_7_additional...": the stat's own name says how many come extra. One more where it names no number.
    const extras = (s, what) => Object.entries(s).reduce((a, [k, v]) => { const m = /^(?:(\d+)(?:_to_(\d+))?_)?additional_(.+)_chance_%$/.exec(k); return m && m[3] === what ? a + v / 100 * (m[1] ? (+m[1] + +(m[2] || m[1])) / 2 : 1) : a; }, 0);
    const row = (name, n, price, o) => ({ name, key: name, n, price: price ?? null, value: n * (price || 0), ...o }); // key: the price it uses, null when it has none of its own

    function lavish(ids, level, p, pick) {
      const { s, chose } = read("Currency", ids, pick), rows = [], gone = [], no = chose.map(([, t]) => t);
      const items = 1 + extras(s, "item") + extras(s, "items_same_type");
      const only = has(s, "only_catalysts") > 0, gold = has(s, "convert_items_to_gold") > 0;
      const can = k => (O.least[k] ?? 1) <= level;
      const block = t => no.find(x => x.replace(/s$/, "") === "Cannot Birth " + t);
      let sac = has(s, "breachlord_sac_chance_%") / 1e4, bone = has(s, "desecration_chance_%") / 100, ess = has(s, "essence_chance_%") / 100, spl = has(s, "breach_splinters_chance_%") / 100;
      if (only) { for (const [v, n] of [[sac, "Breachlord Sac"], [bone, "Altered Collarbone"], [ess, "Essence of the Breach"], [spl, "Breach Splinters"]]) if (v) gone.push([n, "Complete Refinement"]); sac = bone = ess = spl = 0; }
      const cat = only ? 1 : Math.min(1 - sac - bone - ess - spl, has(s, "catalyst_chance_%") / 100), rest = Math.max(0, 1 - cat - sac - bone - ess - spl);
      const dup = 1 + extras(s, "catalyst_same_type") + extras(s, "catalyst_different_type"), jewel = has(s, "special_catalyst_chance_%") / 100;
      const keep = t => { const o = {}; let sum = 0; for (const k in t) if (block(k)) { if (!gone.some(g => g[0] === k)) gone.push([k, "blocked by a node"]); } else sum += t[k]; for (const k in t) o[k] = block(k) ? 0 : t[k] / sum; return o; };
      const cw = keep(O.birth), rw = keep(Object.fromEntries(Object.entries(O.refined).filter(([k]) => can(k)).map(([k, v]) => [k.slice(8), v])));
      if (cat) for (const k in O.birth) { if (cw[k]) rows.push(row(k, items * cat * dup * (1 - jewel) * cw[k], p[k], { src: "log" })); if (jewel && rw[k]) rows.push(row("Refined " + k, items * cat * dup * jewel * rw[k], p["Refined " + k], { src: "log" })); }
      else gone.push(["Catalysts", "needs a Catalyst Chance node"]);
      if (!jewel) gone.push(["Refined catalysts", "needs a Jewel Catalyst node"]);
      if (sac) rows.push(row("Breachlord Sac", items * sac, p["Breachlord Sac"], { src: "game" }));
      if (bone) rows.push(row("Altered Collarbone", items * bone, p["Altered Collarbone"], { src: "game" }));
      if (ess) rows.push(row("Essence of the Breach", items * ess, p["Essence of the Breach"], { src: "game" }));
      if (spl) rows.push(row("Breach Splinters", items * spl * ((O.stack["Breach Splinter"] || 1) + extras(s, "splinters")), p["Breach Splinter"], { key: "Breach Splinter", src: "guess" }));
      if (!only) for (const [k, n] of [["breachlord_sac_chance_%", "Breachlord Sac"], ["desecration_chance_%", "Altered Collarbone"], ["essence_chance_%", "Essence of the Breach"], ["breach_splinters_chance_%", "Breach Splinters"]])
        if (!has(s, k)) gone.push([n, "needs its node"]);
      // ordinary currency
      const Q = "Quality currency", w = Object.fromEntries(Object.entries(O.orbs).filter(([k]) => can(k))), more = (k, stat) => { if (w[k]) w[k] *= 1 + has(s, stat) / 100; };
      for (const k in PLUS) more(PLUS[k], `orb_of_${k}_chance_+%`);
      more("Chaos Orb", "chaos_orb_chance_+%"); more("Vaal Orb", "vaal_orb_chance_+%"); more("Divine Orb", "divine_orb_chance_+%"); more("Exalted Orb", "exalted_orb_chance_+%"); more("Regal Orb", "regal_orb_chance_+%");
      more("Jeweller's Orb", "jewellers_orb_chance_+%"); more("Orb of Annulment", "orb_of_anunulment_chance_+%"); more(Q, "quality_currency_chance_+%");
      const cut = (k, why) => { if (w[k]) { w[k] = 0; gone.push([k, why]); } };
      if (has(s, "no_divine_orbs")) { cut("Divine Orb", "Known Value"); cut("Orb of Augmentation", "Known Value"); }
      if (has(s, "no_orbs_of_annulment")) { cut("Orb of Annulment", "Refuse Emptiness"); cut("Orb of Transmutation", "Refuse Emptiness"); }
      if (has(s, "no_chance_orbs")) cut("Orb of Chance", "Known Destiny");
      for (const k of ["Chaos Orb", "Vaal Orb"]) if (block(k)) cut(k, "Selectively Bred");
      if (only) for (const k of ["Divine Orb", "Orb of Annulment", "Chaos Orb", "Exalted Orb", "Other orbs and quality currency"]) gone.push([k, "Complete Refinement"]);
      const extra = { "Exalted Orb": 1 + extras(s, "exalted_orb"), "Orb of Alchemy": 1 + extras(s, "alchemy_orb"), "Regal Orb": 1 + extras(s, "regal_orb"), "Chaos Orb": 1 + extras(s, "chaos_or_vaal"), "Vaal Orb": 1 + extras(s, "chaos_or_vaal"),
        [Q]: 1 + extras(s, "quality_currency_same_type") };
      const sum = Object.values(w).reduce((a, b) => a + b, 0), always = has(s, "brequel_display_birthed_items_always_greater_or_perfect");
      if (rest > 1e-9) for (const k in w) {
        const n = items * rest * w[k] / sum * (extra[k] || 1); if (!n) continue;
        if (k === Q) { const kinds = Object.entries(O.quality).filter(([c]) => !(c === "Gemcutter's Prism" && has(s, "no_gem_cutters_prisms"))), t = kinds.reduce((a, [, v]) => a + v, 0); rows.push(row(Q, n, kinds.reduce((a, [c, v]) => a + v / t * (p[c] || 0), 0), { key: null, src: "guess" })); continue; }
        if (!TIERED.has(k)) { rows.push(row(k, n, p[k], { src: "guess" })); continue; }
        let per = can("Perfect " + k) ? O.chance["Perfect orb"] || 0 : 0, gr = can("Greater " + k) ? O.chance["Greater orb"] || 0 : 0;
        if (always && gr && (k === "Orb of Transmutation" || k === "Orb of Augmentation")) { per /= per + gr; gr = 1 - per; } // the node's text names these two only
        if (k === "Jeweller's Orb" && has(s, "no_perfect_jewellers_orbs")) { gr += per; per = 0; }
        for (const [q, name] of [[1 - per - gr, k], [gr, "Greater " + k], [per, "Perfect " + k]]) if (q > 1e-9) rows.push(row(name, n * q, p[name], { src: "guess" }));
      }
      if (!only) for (const q of ["Greater", "Perfect"]) { const late = Object.keys(w).filter(k => w[k] && !can(`${q} ${k}`)); if (late.length) gone.push([`${q} ${late.join(", ")}`, `needs a level ${Math.min(...late.map(k => O.least[`${q} ${k}`]))} gift`]); }
      if (gold) return { items, rows: [row("Gold", items, 0, { key: null, src: "game" })], gone: rows.map(r => [r.name, "Overgrown Greed"]) };
      return { items, rows, gone };
    }

    // the "minimum modifier level" stats that count for a modifier
    function asks(m) { const c = new Set(m[4]), k = ["minimum_modifier_level", "minimum_suffix_modifier_level"];
      if (c.has("minion")) { k.push("minimum_minion_modifier_level", "minimum_minion_suffix_modifier_level"); if (c.has("damage")) k.push("minimum_minion_damage_modifier_level"); if (c.has("speed")) k.push("minimum_minion_speed_modifier_level"); if (c.has("resistance")) k.push("minimum_minion_resistance_modifier_level"); }
      else if (m[5] === "caster") { k.push("minimum_caster_modifier_level", "minimum_caster_suffix_modifier_level"); if (c.has("critical")) k.push("minimum_caster_crit_modifier_level"); if (c.has("speed")) k.push("minimum_caster_speed_modifier_level"); }
      else for (const x of ["attribute", "resistance", "damage", "charm", "flask", "strength", "dexterity", "intelligence"]) if (c.has(x)) k.push(`minimum_${x}_modifier_level`);
      if (!c.has("minion") && (c.has("life") || c.has("mana"))) k.push("minimum_resource_modifier_level");
      return k; }
    // the chance that a rare's suffixes hit each set of wanted lines; `want` is a list of tests on a pool entry
    function suffixes(tree, level, s, on, ban, taken, guaranteed, want) {
      const L = D.pool[tree].filter(m => m[2] <= level && (!m[5] || on[m[5]]) && m[2] >= s.min(least[tree + m[0]]) && !ban.some(b => b(m)));
      const W = m => m[3] ?? O.weight[m[0]] ?? O.weight["tree modifiers"] ?? 0;
      const share = list => { const t = list.reduce((a, m) => a + W(m), 0); return t ? want.map(f => list.reduce((a, m) => a + (f(m) ? W(m) : 0), 0) / t) : want.map(() => 0); };
      const free = share(L), forced = share(L.filter(m => m[5] === guaranteed.kind));
      const draw = (P, q) => { const o = {}; for (const k in P) { let miss = 1; q.forEach((x, i) => { miss -= x; const z = k | 1 << i; o[z] = (o[z] || 0) + P[k] * x; }); o[k] = (o[k] || 0) + P[k] * miss; } return o; };
      const out = {}, G = guaranteed.n, split = [[1], [.5, .5], [.25, .5, .25]][G];
      for (const [n, pn] of O.suffixes) split.forEach((pg, g) => { let P = { 0: 1 }; for (let i = 0; i < g; i++) P = draw(P, forced); for (let i = 0; i < Math.max(0, n - g - taken); i++) P = draw(P, free); for (const k in P) out[k] = (out[k] || 0) + pn * pg * P[k]; });
      return mask => Object.entries(out).reduce((a, [k, v]) => a + (mask(+k) ? v : 0), 0);
    }
    const bans = chose => chose.flatMap(([, t]) => { const m = /cannot have (\w+) Modifiers/.exec(t); return m ? [x => x[4].includes(m[1].toLowerCase()) && !x[4].includes("minion")] : []; });
    const emptied = (s, chose) => (chose.some(([, t]) => /empty Suffix/.test(t)) ? 1 : 0) + (has(s, "guarantee_open_suffix") ? 1 : 0);

    function gear(tree, ids, level, p, pick) {
      const { s, chose } = read(tree, ids, pick), rows = [], gone = [], items = 1 + extras(s, "item"), ban = bans(chose), G = p.gear || {};
      const on = { minion: has(s, "enable_minion_modifiers") > 0, caster: has(s, "enable_caster_modifiers") > 0 };
      const count = k => has(s, `guarantee_two_${k}_modifiers`) ? 2 : has(s, `guarantee_x_${k}_modifiers`) || has(s, `guarantee_x_${k}_modifier`) ? 1 : 0;
      const kind = on.minion && count("minion") ? "minion" : on.caster && count("caster") ? "caster" : "", sure = { kind, n: kind ? count(kind) : 0 };
      const add = (name, n, key, o = {}) => rows.push(row(name, items * n, G[key]?.div, { key, gear: true, src: o.src || "game", from: G[key]?.from, said: G[key]?.said, at: G[key]?.at }));
      const odds = want => suffixes(tree, level, s, on, ban, emptied(s, chose), sure, want);
      if (tree === "Belts") {
        const plus = n => m => m[1] === "GlobalIncreaseMinionSpellSkillGemLevel" && m[0].endsWith(n), q = odds([plus(1), plus(2)]);
        for (const [n, name, x] of [[1, "+1 minion skills belt", q(k => k === 1)], [2, "+2 minion skills belt", q(k => k & 2)]]) { const lv = D.pool.Belts.find(plus(n))?.[2]; x > 0 ? add(name, x, name, { src: "guess" }) : gone.push([name, !on.minion ? "needs Stench of Carrion" : level < lv ? `needs a level ${lv} gift` : "minimum level is too high"]); }
        for (const [k, n] of [["sinew", "Sinew Belt"], ["stalking", "Stalking Belt"], ["forking", "Forking Belt"], ["invoking", "Invoking Belt"]]) has(s, k + "_belt_chance_%") ? add(n, has(s, k + "_belt_chance_%") / 100, n) : gone.push([n, "needs its node"]);
      }
      if (tree === "Rings") {
        const lines = ["MinionAttackSpeed", "MinionCriticalStrikeChance", "MinionCriticalStrikeMultiplier"].map(x => m => m[0].startsWith(x)), q = odds(lines), three = q(k => k === 7), pair = q(k => k === 3 || k === 5);
        for (const [n, x] of [["Ring with minion speed, critical chance and critical damage", three], ["Ring with minion speed and one critical line", pair]]) x > 0 ? add(n, x, n, { src: "guess" }) : gone.push([n, on.minion ? "gift level is too low" : "needs Hand in the Grave"]);
        const sp = odds([m => m[0].startsWith("GlobalIncreaseSpellSkill")])(k => k & 1); sp > 0 ? add("+1 spell skills ring", sp, "+1 spell skills ring", { src: "guess" }) : gone.push(["+1 spell skills ring", "needs First Working"]);
        const br = has(s, "breach_ring_chance_%") / 100, rf = has(s, "breach_ring_additional_quality") / 100;
        if (br) { add("Breach Ring", br * (1 - rf), "Breach Ring"); rf ? add("Refined Breach Ring", br * rf, "Refined Breach Ring") : gone.push(["Refined Breach Ring", "needs Refined Grip"]); } else gone.push(["Breach Rings", "needs Otherworldly Clutch"]);
      }
      if (tree === "Amulets") {
        const sp = has(s, "reservation_amulet_chance_%") / 100, w = Object.fromEntries(Object.entries(O.special).filter(([k]) => (O.least[k] ?? 1) <= level));
        w["Lament Amulet"] *= 1 + has(s, "lament_amulet_chance_+%") / 100; w["Portent Amulet"] *= 1 + has(s, "portent_amulet_chance_+%") / 100; w["Absent Amulet"] *= 1 + has(s, "absent_amulet_chance_+%") / 100;
        const t = Object.values(w).reduce((a, b) => a + b); for (const k in w) sp ? add(k, sp * w[k] / t, k, { src: "guess" }) : gone.push([k, "needs Forms Beyond Understanding"]);
        const cor = has(s, "corona_amulet_chance_%") / 100; cor ? add("Corona Amulet", cor, "Corona Amulet") : gone.push(["Corona Amulet", "needs The Burden of Authority"]);
        const fixed = (has(s, "guarantee_resistance_modifier") || has(s, "guarantee_attribute_modifier") ? 1 : 0);
        const best = PLUS3.map(x => x[0]), lv = PLUS3.level;
        const plus = suffixes(tree, level, s, on, [...ban, ...(has(s, "no_attack_modifiers") ? [m => m[4].includes("attack")] : []), ...(has(s, "no_caster_modifiers") ? [m => m[4].includes("caster")] : []), ...(has(s, "no_critical_modifiers") ? [m => m[4].includes("critical")] : [])],
          emptied(s, chose) + fixed, sure, PLUS3.map(x => m => x[1].has(m[0])));
        best.forEach((b, i) => { const x = plus(k => k & 1 << i), n = `+3 ${b.toLowerCase()} skills amulet`; x > 0 ? add(n, x * (1 - sp - cor), n) : gone.push([n, level < lv ? `needs a level ${lv} gift` : "blocked by a node"]); });
        add("Other rare amulets", 1 - sp - cor, "Other rare amulet");
      }
      for (const [g, t] of chose) {
        const c = /crafted with ''(.+?)''|have a ''(.+?)''/.exec(t), b = /(\d+)% chance to be (\w+) Rings/.exec(t);
        if (c) { const k = `Crafted ${c[1] || c[2]}`; add(k === "Crafted of Ravaging" ? "Melee splash belt" : k, nodes[g].s["brequel_display_crafted_modifier_chance_%"] / 100, k === "Crafted of Ravaging" ? "Melee splash belt" : k); } if (b) add(b[2] + " Ring", b[1] / 100, b[2] + " Ring");
      }
      if (has(s, "temporary_minion_limit_crafted_chance_%")) add("Crafted of Multitudes", has(s, "temporary_minion_limit_crafted_chance_%") / 100, "Crafted of Multitudes");
      if (tree === "Belts" && !chose.some(([, t]) => t.includes("Ravaging"))) gone.unshift(["Melee splash belt", "needs Shepherd's Touch, of Ravaging"]);
      return { items, rows, gone };
    }

    const blood = (tree, ids, level) => { const s = read(tree, ids).s; return O.blood[GIFT[tree]][level] * (1 + has(s, "resource_cost_+%") / 100) * (1 - has(s, "consume_no_resource_chance_%") / 100); };
    function worth(tree, ids, level, p, pick) {
      const r = tree === "Currency" ? lavish(ids, level, p, pick) : gear(tree, ids, level, p, pick);
      r.rows.sort((a, b) => b.value - a.value); r.total = r.rows.reduce((a, x) => a + x.value, 0); r.blood = blood(tree, ids, level); return r;
    }
    // the options worth most, taken one node at a time
    function best(tree, ids, level, p, pick = {}) {
      const o = { ...pick }; for (const g of ids) if (opts[g] && o[g] == null) { let b = -1; opts[g].forEach((_, i) => { const t = worth(tree, ids, level, p, { ...o, [g]: i }).total; if (t > b + 1e-12) { b = t; o[g] = i; } }); } return o;
    }
    const linked = (tree, ids) => { const on = new Set(ids), seen = new Set(), q = on.has(first[tree]) ? [first[tree]] : []; while (q.length) { const g = q.pop(); if (seen.has(g)) continue; seen.add(g); for (const x of near[g] || []) if (on.has(x) && !seen.has(x)) q.push(x); } return ids.filter(g => seen.has(g)); };
    // the free nodes to take to reach g, nearest first
    function route(tree, ids, g) {
      const on = new Set(ids), start = first[tree]; if (on.has(g)) return [];
      const from = {}, q = on.size ? [...on] : [start], seen = new Set(q); if (!on.size && g === start) return [g];
      while (q.length) { const a = q.shift(); for (const b of near[a] || []) if (!seen.has(b)) { seen.add(b); from[b] = a; if (b === g) { const o = []; for (let x = g; x && !on.has(x); x = from[x]) o.unshift(x); return o; } q.push(b); } }
      return [];
    }
    /* What each node adds with the points taken now. add: div it adds (taken: what the gift loses without it), blood: Hiveblood it saves,
       opens: the most a route through it can add with the points left, est: rests on a guess, far: points to reach it. */
    function values(tree, ids, level, p, pick) {
      pick = best(tree, ids, level, p, pick); // what a choice node gives counts as it is chosen, so its worth isn't laid on the others
      const now = worth(tree, ids, level, p, pick), left = O.points[GIFT[tree]] - ids.length, on = new Set(ids), out = {}, reach = {};
      const guessy = (a, b) => { const v = {}; for (const [r, k] of [[a, 1], [b, -1]]) for (const x of r.rows) v[x.name] = [(v[x.name]?.[0] || 0) + k * x.value, x.src === "guess" || x.from === "guess"]; let g = 0, t = 0; for (const [d, e] of Object.values(v)) { t += Math.abs(d); if (e) g += Math.abs(d); } return t > 0 && g > t * .2; };
      for (const g in nodes) {
        if (nodes[g].t !== tree) continue;
        const has_ = on.has(g), set = has_ ? ids.filter(x => x !== g) : [...ids, g], o = has_ ? pick : best(tree, set, level, p, pick), r = worth(tree, set, level, p, o);
        out[g] = { add: has_ ? now.total - r.total : r.total - now.total, blood: Math.abs(now.blood - r.blood) > .5 ? Math.abs(now.blood - r.blood) : 0, est: guessy(now, r), on: has_ };
        if (!has_) { const w = route(tree, ids, g); out[g].far = w.length; if (w.length && w.length <= left) { const set2 = [...ids, ...w]; reach[g] = [w, worth(tree, set2, level, p, best(tree, set2, level, p, pick)).total - now.total]; } }
      }
      for (const g in out) if (!out[g].on) out[g].opens = Math.max(0, ...Object.values(reach).filter(([w]) => w.includes(g)).map(x => x[1]));
      return out;
    }
    return { nodes, near, opts, first, points: Object.fromEntries(Object.entries(GIFT).map(([t, g]) => [t, O.points[g]])), worth, best, values, route, linked, blood, labelOf, says: g => says(nodes[g], opts[g]), levels: LEVELS };
  }

  // prices.json as the engine takes it. own: what the owner typed in, in div: { items: {name}, gear: {name}, gifts: {"Currency 65"} }.
  function priced(file, own = {}) {
    const p = { ...file?.items, gear: { ...file?.gear }, gifts: {} }, C = p["Chaos Orb"];
    for (const t in file?.gifts || {}) p.gifts[t] = file.gifts[t].map(r => ({ ...r, div: r.div ?? r.chaos * C }));
    for (const k in own.gifts || {}) { const [t, l] = k.split(" "); p.gifts[t] = [...(p.gifts[t] || []).filter(r => r.level !== +l), { level: +l, div: own.gifts[k], from: "yours" }].sort((a, b) => a.level - b.level); }
    for (const k in own.gear || {}) p.gear[k] = { div: own.gear[k], from: "yours" };
    Object.assign(p, own.items);
    return p;
  }
  // The gift price for a level: the row of the highest level that isn't above it.
  const giftRow = (p, tree, level) => (p.gifts?.[tree] || []).filter(r => r.level <= level).at(-1);
  // Everything the bar under a tree shows, in chaos.
  function sums(E, p, tree, ids, level, pick) {
    const C = p["Chaos Orb"], r = E.worth(tree, ids, level, p, E.best(tree, ids, level, p, pick)), gift = giftRow(p, tree, level), cost = gift ? gift.div / C : null, worth = r.total / C;
    const profit = cost == null ? null : worth - cost, unsure = r.rows.reduce((a, x) => a + (x.src === "guess" || x.from === "guess" ? x.value : 0), 0);
    return { worth, cost, profit, blood: r.blood, perBlood: (profit ?? worth) / r.blood * 1000, back: cost ? profit / cost : null, guessed: r.total ? unsure / r.total : 0, rows: r.rows, gone: r.gone, items: r.items, unpriced: r.rows.filter(x => x.price == null && x.key).length };
  }
  const Womb = { make, priced, sums, giftRow };
  if (typeof module !== "undefined") module.exports = Womb; else root.WombEngine = Womb;
})(typeof window === "undefined" ? globalThis : window);
