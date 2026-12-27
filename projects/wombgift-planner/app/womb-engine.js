/* What a wombgift is worth with a set of Genesis Tree points. No page code here: tests and the tab both use it.
   Prices are in div by item name, jewellery in `p.gear`. Everything that is an estimate rather than game data, a log or a price is in GUESS. */
(root => {
  const LEVELS = [65, 70, 75, 79, 80, 81, 82];
  const CAT = { // births in three logs: 576 gifts at level 79, 576 at 82, 164 on 1.0.0 (library S-0597)
    "Sibilant Catalyst": 229, "Skittering Catalyst": 148, "Reaver Catalyst": 280, "Xoph's Catalyst": 324, "Esh's Catalyst": 308, "Neural Catalyst": 508,
    "Tul's Catalyst": 356, "Necrotic Catalyst": 238, "Chayula's Catalyst": 214, "Uul-Netol's Catalyst": 324, "Flesh Catalyst": 515, "Carapace Catalyst": 492, "Adaptive Catalyst": 409 };
  const REF = { // refined births in the two level 79 and 82 logs
    "Sibilant Catalyst": 19, "Skittering Catalyst": 10, "Reaver Catalyst": 27, "Xoph's Catalyst": 40, "Esh's Catalyst": 60, "Neural Catalyst": 69,
    "Tul's Catalyst": 46, "Necrotic Catalyst": 24, "Chayula's Catalyst": 14, "Uul-Netol's Catalyst": 59, "Flesh Catalyst": 64, "Carapace Catalyst": 83, "Adaptive Catalyst": 52 };
  const GUESS = {
    // share of ordinary currency births, out of 1,000: never published. Divine and Annulment fit what three divine-tree logs earned.
    orbs: { "Orb of Transmutation": 210, "Orb of Augmentation": 160, "Orb of Alchemy": 90, "Regal Orb": 90, "Orb of Chance": 50, "Exalted Orb": 140, "Chaos Orb": 55, "Vaal Orb": 45,
      "Jeweller's Orb": 60, quality: 74, "Orb of Annulment": 17, "Divine Orb": 9 },
    great: .1, perfect: .02, // of orbs from level 72 and 79
    genesis: 1000, // weight of a minion or caster modifier next to ordinary ones of about 700
    gemBelt: 12.7, // same for +1 minion skills on belts, fitted to 1 in 750 belts; +2 is half as common
    gemRing: 1, // +1 spell skills on rings, fitted to one in about 5,500 gifts
    special: { "Lament Amulet": .67, "Portent Amulet": .29, "Absent Amulet": .04 }, // shares of the 10%, from 84 logged gifts
    lucky: .15, // extra price for rings and belts whose values roll three times
    better: .05, // extra price of ordinary amulets for each node that improves their modifiers
    splinters: 5, // splinters in a stack without the two extra nodes
  };
  const QUALITY = { "Blacksmith's Whetstone": .3, "Armourer's Scrap": .3, "Arcanist's Etcher": .15, "Glassblower's Bauble": .15, "Gemcutter's Prism": .1 };
  const TIERED = new Set(["Orb of Transmutation", "Orb of Augmentation", "Regal Orb", "Exalted Orb", "Chaos Orb", "Jeweller's Orb"]);
  const PLUS = { "transmutation": "Orb of Transmutation", "augmentation": "Orb of Augmentation", "alchemy": "Orb of Alchemy" };
  const COUNTS = [[2, .79], [3, .21]]; // suffixes on a rare

  const choicesOf = n => { // the options of a node that lets you pick one
    const s = n.s, t = n.d.slice(1).filter(x => !x.startsWith("brequel") && !x.startsWith("Genesis"));
    return s["brequel_display_item_cannot_be_base_type"] || s["brequel_display_cannot_have_modifiers_of_type"] || s["brequel_display_crafted_modifier_chance_%"] || s["brequel_display_base_type_chance_%"] ||
      s["brequel_display_has_modifier_of_type"] || s["brequel_display_empty_modifier"] ? t : null;
  };
  const labelOf = o => o.replace(/^Birthed Items (always have|cannot have|cannot be|have) (an? )?/, (m, v) => ({ "always have": "Always ", "cannot have": "No ", "cannot be": "No ", have: "" })[v])
    .replace(/^Cannot Birth /, "No ").replace(/^(an? )?5% chance to (be crafted with|have a) /, "Crafted ").replace(/^(\d+)% chance to be /, "").replace(/''/g, "");

  function make(D) {
    const nodes = D.nodes, near = {};
    for (const [a, b] of D.edges) { (near[a] ??= []).push(b); (near[b] ??= []).push(a); }
    const opts = {}; for (const g in nodes) { const c = choicesOf(nodes[g]); if (c) opts[g] = c; }

    const read = (tree, ids, pick) => {
      const s = {}, chose = [];
      for (const g of ids) { const n = nodes[g]; for (const k in n.s) s[k] = (s[k] || 0) + n.s[k]; if (opts[g]) chose.push([g, opts[g][pick?.[g] ?? 0]]); }
      s.min = (...ks) => Math.max(0, ...ids.flatMap(g => Object.entries(nodes[g].s).filter(([k]) => ks.includes(k.replace(/(level)[ab]$/, "$1"))).map(e => e[1])));
      return { s, chose };
    };
    const has = (s, k) => s[k] || 0;
    const row = (name, n, price, o) => ({ name, key: name, n, price: price ?? null, value: n * (price || 0), ...o }); // key: the price it uses, null when it has none of its own

    function lavish(ids, level, p, pick) {
      const { s, chose } = read("Currency", ids, pick), rows = [], gone = [], no = chose.map(([, t]) => t);
      const items = 1 + has(s, "additional_item_chance_%") / 100 + 5 * has(s, "5_additional_items_same_type_chance_%") / 100;
      const only = has(s, "only_catalysts") > 0, gold = has(s, "convert_items_to_gold") > 0;
      const block = t => no.find(x => x.replace(/s$/, "") === "Cannot Birth " + t);
      let sac = has(s, "breachlord_sac_chance_%") / 1e4, bone = has(s, "desecration_chance_%") / 100, ess = has(s, "essence_chance_%") / 100, spl = has(s, "breach_splinters_chance_%") / 100;
      if (only) { for (const [v, n] of [[sac, "Breachlord Sac"], [bone, "Altered Collarbone"], [ess, "Essence of the Breach"], [spl, "Breach Splinters"]]) if (v) gone.push([n, "Complete Refinement"]); sac = bone = ess = spl = 0; }
      const cat = only ? 1 : Math.min(1 - sac - bone - ess - spl, has(s, "catalyst_chance_%") / 100), rest = Math.max(0, 1 - cat - sac - bone - ess - spl);
      const dup = 1 + (has(s, "additional_catalyst_same_type_chance_%") + has(s, "additional_catalyst_different_type_chance_%")) / 100, jewel = has(s, "special_catalyst_chance_%") / 100;
      const keep = t => { const o = {}; let sum = 0; for (const k in t) if (block(k)) { if (!gone.some(g => g[0] === k)) gone.push([k, "blocked by a node"]); } else sum += t[k]; for (const k in t) o[k] = block(k) ? 0 : t[k] / sum; return o; };
      const cw = keep(CAT), rw = keep(REF);
      if (cat) for (const k in CAT) { if (cw[k]) rows.push(row(k, items * cat * dup * (1 - jewel) * cw[k], p[k], { src: "log" })); if (jewel && level >= 50 && rw[k]) rows.push(row("Refined " + k, items * cat * dup * jewel * rw[k], p["Refined " + k], { src: "log" })); }
      else gone.push(["Catalysts", "needs a Catalyst Chance node"]);
      if (!jewel) gone.push(["Refined catalysts", "needs a Jewel Catalyst node"]);
      if (sac) rows.push(row("Breachlord Sac", items * sac, p["Breachlord Sac"], { src: "game" }));
      if (bone) rows.push(row("Altered Collarbone", items * bone, p["Altered Collarbone"], { src: "game" }));
      if (ess) rows.push(row("Essence of the Breach", items * ess, p["Essence of the Breach"], { src: "game" }));
      if (spl) rows.push(row("Breach Splinters", items * spl * (GUESS.splinters + 20 * has(s, "16_to_24_additional_splinters_chance_%") / 100), p["Breach Splinter"], { key: "Breach Splinter", src: "guess" }));
      if (!only) for (const [k, n] of [["breachlord_sac_chance_%", "Breachlord Sac"], ["desecration_chance_%", "Altered Collarbone"], ["essence_chance_%", "Essence of the Breach"], ["breach_splinters_chance_%", "Breach Splinters"]])
        if (!has(s, k)) gone.push([n, "needs its node"]);
      // ordinary currency
      const w = { ...GUESS.orbs }, more = (k, stat) => { w[k] *= 1 + has(s, stat) / 100; };
      for (const k in PLUS) more(PLUS[k], `orb_of_${k}_chance_+%`);
      more("Chaos Orb", "chaos_orb_chance_+%"); more("Vaal Orb", "vaal_orb_chance_+%"); more("Divine Orb", "divine_orb_chance_+%"); more("Exalted Orb", "exalted_orb_chance_+%"); more("Regal Orb", "regal_orb_chance_+%");
      more("Jeweller's Orb", "jewellers_orb_chance_+%"); more("Orb of Annulment", "orb_of_anunulment_chance_+%"); more("quality", "quality_currency_chance_+%");
      const cut = (k, why) => { if (w[k]) { w[k] = 0; gone.push([k, why]); } };
      if (has(s, "no_divine_orbs")) { cut("Divine Orb", "Known Value"); cut("Orb of Augmentation", "Known Value"); }
      if (has(s, "no_orbs_of_annulment")) { cut("Orb of Annulment", "Refuse Emptiness"); cut("Orb of Transmutation", "Refuse Emptiness"); }
      if (has(s, "no_chance_orbs")) cut("Orb of Chance", "Known Destiny");
      for (const k of ["Chaos Orb", "Vaal Orb"]) if (block(k)) cut(k, "Selectively Bred");
      if (only) for (const k of ["Divine Orb", "Orb of Annulment", "Chaos Orb", "Exalted Orb", "Other orbs and quality currency"]) gone.push([k, "Complete Refinement"]);
      const extra = { "Exalted Orb": 1 + has(s, "additional_exalted_orb_chance_%") / 100 + 10 * has(s, "10_additional_exalted_orb_chance_%") / 100, "Orb of Alchemy": 1 + has(s, "additional_alchemy_orb_chance_%") / 100,
        "Regal Orb": 1 + has(s, "additional_regal_orb_chance_%") / 100, "Chaos Orb": 1 + 5 * has(s, "3_to_7_additional_chaos_or_vaal_chance_%") / 100, "Vaal Orb": 1 + 5 * has(s, "3_to_7_additional_chaos_or_vaal_chance_%") / 100,
        quality: 1 + has(s, "2_additional_quality_currency_same_type_chance_%") / 100 };
      const sum = Object.values(w).reduce((a, b) => a + b, 0), always = has(s, "brequel_display_birthed_items_always_greater_or_perfect");
      if (rest > 1e-9) for (const k in w) {
        const n = items * rest * w[k] / sum * (extra[k] || 1); if (!n) continue;
        if (k === "quality") { let q = 0; for (const c in QUALITY) q += (c === "Gemcutter's Prism" && has(s, "no_gem_cutters_prisms") ? 0 : QUALITY[c]) * (p[c] || 0); rows.push(row("Quality currency", n, q, { key: null, src: "guess" })); continue; }
        if (!TIERED.has(k)) { rows.push(row(k, n, p[k], { src: "guess" })); continue; }
        let per = level >= 79 ? GUESS.perfect : 0, gr = level >= 72 ? GUESS.great : 0;
        if (always && level >= 72 && (k === "Orb of Transmutation" || k === "Orb of Augmentation")) { // the node's text names these two only
          per = level >= 79 ? GUESS.perfect / (GUESS.perfect + GUESS.great) : 0; gr = 1 - per; }
        if (k === "Jeweller's Orb" && has(s, "no_perfect_jewellers_orbs")) { gr += per; per = 0; }
        const N = k.startsWith("Orb") ? k : k; for (const [q, name] of [[1 - per - gr, N], [gr, "Greater " + N], [per, "Perfect " + N]]) if (q > 1e-9) rows.push(row(name, n * q, p[name], { src: "guess" }));
      }
      if (level < 72 && !only) gone.push(["Greater orbs", "need a level 75 gift"]); if (level < 79 && !only) gone.push(["Perfect orbs", "need a level 79 gift"]);
      if (gold) return { items, rows: [row("Gold", items, 0, { key: null, src: "game" })], gone: rows.map(r => [r.name, "Overgrown Greed"]) };
      return { items, rows, gone };
    }

    // the chance that a rare's suffixes hit each set of wanted lines; `want` is a list of tests on a pool entry
    function suffixes(tree, level, s, on, ban, taken, guaranteed, want) {
      const least = m => { const c = new Set(m[4]), k = ["minimum_modifier_level", "minimum_suffix_modifier_level"];
        if (c.has("minion")) { k.push("minimum_minion_modifier_level", "minimum_minion_suffix_modifier_level"); if (c.has("damage")) k.push("minimum_minion_damage_modifier_level"); if (c.has("speed")) k.push("minimum_minion_speed_modifier_level"); if (c.has("resistance")) k.push("minimum_minion_resistance_modifier_level"); }
        else if (m[5] === "caster") { k.push("minimum_caster_modifier_level", "minimum_caster_suffix_modifier_level"); if (c.has("critical")) k.push("minimum_caster_crit_modifier_level"); if (c.has("speed")) k.push("minimum_caster_speed_modifier_level"); }
        else for (const x of ["attribute", "resistance", "damage", "charm", "flask", "strength", "dexterity", "intelligence"]) if (c.has(x)) k.push(`minimum_${x}_modifier_level`);
        if (!c.has("minion") && (c.has("life") || c.has("mana"))) k.push("minimum_resource_modifier_level");
        return s.min(...k); };
      const L = D.pool[tree].filter(m => m[2] <= level && (!m[5] || on[m[5]]) && m[2] >= least(m) && !ban.some(b => b(m)));
      const W = m => m[3] ?? (m[0] === "MinionGemLevelBelt1" ? GUESS.gemBelt : m[0] === "MinionGemLevelBelt2" ? GUESS.gemBelt / 2 : m[0].startsWith("GlobalIncreaseSpellSkill") ? GUESS.gemRing : GUESS.genesis);
      const share = list => { const t = list.reduce((a, m) => a + W(m), 0); return t ? want.map(f => list.reduce((a, m) => a + (f(m) ? W(m) : 0), 0) / t) : want.map(() => 0); };
      const free = share(L), forced = share(L.filter(m => m[5] === guaranteed.kind));
      const draw = (P, q) => { const o = {}; for (const k in P) { let miss = 1; q.forEach((x, i) => { miss -= x; const z = k | 1 << i; o[z] = (o[z] || 0) + P[k] * x; }); o[k] = (o[k] || 0) + P[k] * miss; } return o; };
      const out = {}, G = guaranteed.n, split = [[1], [.5, .5], [.25, .5, .25]][G];
      for (const [n, pn] of COUNTS) split.forEach((pg, g) => { let P = { 0: 1 }; for (let i = 0; i < g; i++) P = draw(P, forced); for (let i = 0; i < Math.max(0, n - g - taken); i++) P = draw(P, free); for (const k in P) out[k] = (out[k] || 0) + pn * pg * P[k]; });
      return mask => Object.entries(out).reduce((a, [k, v]) => a + (mask(+k) ? v : 0), 0);
    }
    const bans = chose => chose.flatMap(([, t]) => { const m = /cannot have (\w+) Modifiers/.exec(t); return m ? [x => x[4].includes(m[1].toLowerCase()) && !x[4].includes("minion")] : []; });
    const emptied = (s, chose) => (chose.some(([, t]) => /empty Suffix/.test(t)) ? 1 : 0) + (has(s, "guarantee_open_suffix") ? 1 : 0);

    function gear(tree, ids, level, p, pick) {
      const { s, chose } = read(tree, ids, pick), rows = [], gone = [], items = 1 + has(s, "additional_item_chance_%") / 100, ban = bans(chose), G = p.gear || {};
      const on = { minion: has(s, "enable_minion_modifiers") > 0, caster: has(s, "enable_caster_modifiers") > 0 };
      const count = k => has(s, `guarantee_two_${k}_modifiers`) ? 2 : has(s, `guarantee_x_${k}_modifiers`) || has(s, `guarantee_x_${k}_modifier`) ? 1 : 0;
      const kind = on.minion && count("minion") ? "minion" : on.caster && count("caster") ? "caster" : "", sure = { kind, n: kind ? count(kind) : 0 };
      const lucky = 1 + GUESS.lucky * Math.min(1, (has(s, "minion_modifier_value_lucky_rolls_+") + has(s, "caster_modifier_value_lucky_rolls_+") + has(s, "modifier_value_lucky_rolls_+")) / 2);
      const add = (name, n, key, o = {}) => rows.push(row(name, items * n, G[key]?.div == null ? null : G[key].div * (G[key].from === "yours" ? 1 : o.lucky || 1), { key, gear: true, src: o.src || "game", from: G[key]?.from }));
      const odds = want => suffixes(tree, level, s, on, ban, emptied(s, chose), sure, want);
      if (tree === "Belts") {
        const q = odds([m => m[0] === "MinionGemLevelBelt1", m => m[0] === "MinionGemLevelBelt2"]), one = q(k => k === 1), two = q(k => k & 2);
        for (const [n, x, lv] of [["+1 minion skills belt", one, 36], ["+2 minion skills belt", two, 64]]) x > 0 ? add(n, x, n, { src: "guess" }) : gone.push([n, !on.minion ? "needs Stench of Carrion" : level < lv ? `needs a level ${lv} gift` : "minimum level is too high"]);
        for (const [k, n] of [["sinew", "Sinew Belt"], ["stalking", "Stalking Belt"], ["forking", "Forking Belt"], ["invoking", "Invoking Belt"]]) has(s, k + "_belt_chance_%") ? add(n, has(s, k + "_belt_chance_%") / 100, n) : gone.push([n, "needs its node"]);
      }
      if (tree === "Rings") {
        const good = [m => m[0].startsWith("MinionAttackSpeed") && m[2] >= 53, m => m[0].startsWith("MinionCriticalStrikeChance") && m[2] >= 58, m => m[0].startsWith("MinionCriticalStrikeMultiplier") && m[2] >= 57];
        const bits = k => (k & 1) + (k >> 1 & 1) + (k >> 2 & 1), q = odds(good), three = q(k => bits(k) === 3), pair = q(k => bits(k) === 2);
        for (const [n, x] of [["Ring with three strong minion lines", three], ["Ring with two strong minion lines", pair]]) x > 0 ? add(n, x, n, { src: "guess", lucky }) : gone.push([n, on.minion ? "gift level is too low" : "needs Hand in the Grave"]);
        const sp = odds([m => m[0].startsWith("GlobalIncreaseSpellSkill")])(k => k & 1); sp > 0 ? add("+1 spell skills ring", sp, "+1 spell skills ring", { src: "guess" }) : gone.push(["+1 spell skills ring", "needs First Working"]);
        const br = has(s, "breach_ring_chance_%") / 100, rf = has(s, "breach_ring_additional_quality") / 100;
        if (br) { add("Breach Ring", br * (1 - rf), "Breach Ring"); rf ? add("Refined Breach Ring", br * rf, "Refined Breach Ring") : gone.push(["Refined Breach Ring", "needs Refined Grip"]); } else gone.push(["Breach Rings", "needs Otherworldly Clutch"]);
      }
      if (tree === "Amulets") {
        const sp = has(s, "reservation_amulet_chance_%") / 100, w = { ...GUESS.special };
        w["Lament Amulet"] *= 1 + has(s, "lament_amulet_chance_+%") / 100; w["Portent Amulet"] *= 1 + has(s, "portent_amulet_chance_+%") / 100; w["Absent Amulet"] *= 1 + has(s, "absent_amulet_chance_+%") / 100;
        const t = Object.values(w).reduce((a, b) => a + b); for (const k in w) sp ? add(k, sp * w[k] / t, k, { src: "guess" }) : gone.push([k, "needs Forms Beyond Understanding"]);
        const cor = has(s, "corona_amulet_chance_%") / 100; cor ? add("Corona Amulet", cor, "Corona Amulet") : gone.push(["Corona Amulet", "needs The Burden of Authority"]);
        const fixed = (has(s, "guarantee_resistance_modifier") || has(s, "guarantee_attribute_modifier") ? 1 : 0);
        const three = suffixes(tree, level, s, on, [...ban, ...(has(s, "no_attack_modifiers") ? [m => m[4].includes("attack")] : []), ...(has(s, "no_caster_modifiers") ? [m => m[4].includes("caster")] : []), ...(has(s, "no_critical_modifiers") ? [m => m[4].includes("critical")] : [])],
          emptied(s, chose) + fixed, sure, [m => /SkillGemLevel(Weapon)?3$|GemLevel3$/.test(m[0]) || m[6] === 3])(k => k & 1);
        three > 0 ? add("+3 skill level amulet", three * (1 - sp - cor), "+3 skill level amulet", { src: "game" }) : gone.push(["+3 skill level amulet", "needs a level 75 gift"]);
        const nice = ids.filter(g => Object.keys(nodes[g].s).some(k => /minimum_|guarantee_|values_always_max|lucky_rolls|no_\w+_modifiers|has_modifier_of_type/.test(k))).length, key = level >= 75 ? "Other rare amulet, level 75" : "Other rare amulet";
        add("Other rare amulets", 1 - sp - cor, key, { src: "guess", lucky: 1 + GUESS.better * nice });
      }
      for (const [g, t] of chose) {
        const c = /crafted with ''(.+?)''|have a ''(.+?)''/.exec(t), b = /(\d+)% chance to be (\w+) Rings/.exec(t);
        if (c) { const k = `Crafted ${c[1] || c[2]}`; add(k === "Crafted of Ravaging" ? "Melee splash belt" : k, .05, k); } if (b) add(b[2] + " Ring", b[1] / 100, b[2] + " Ring");
      }
      if (has(s, "temporary_minion_limit_crafted_chance_%")) add("Crafted of Multitudes", .05, "Crafted of Multitudes");
      if (tree === "Belts" && !chose.some(([, t]) => t.includes("Ravaging"))) gone.unshift(["Melee splash belt", "needs Shepherd's Touch, of Ravaging"]);
      return { items, rows, gone };
    }

    const blood = (tree, ids, level) => { const s = read(tree, ids).s; return D.blood[tree][level] * (1 + has(s, "resource_cost_+%") / 100) * (1 - has(s, "consume_no_resource_chance_%") / 100); };
    function worth(tree, ids, level, p, pick) {
      const r = tree === "Currency" ? lavish(ids, level, p, pick) : gear(tree, ids, level, p, pick);
      r.rows.sort((a, b) => b.value - a.value); r.total = r.rows.reduce((a, x) => a + x.value, 0); r.blood = blood(tree, ids, level); return r;
    }
    // the options worth most, taken one node at a time
    function best(tree, ids, level, p, pick = {}) {
      const o = { ...pick }; for (const g of ids) if (opts[g] && o[g] == null) { let b = -1; opts[g].forEach((_, i) => { const t = worth(tree, ids, level, p, { ...o, [g]: i }).total; if (t > b + 1e-12) { b = t; o[g] = i; } }); } return o;
    }
    const linked = (tree, ids) => { const on = new Set(ids), seen = new Set(), q = on.has(D.first[tree]) ? [D.first[tree]] : []; while (q.length) { const g = q.pop(); if (seen.has(g)) continue; seen.add(g); for (const x of near[g] || []) if (on.has(x) && !seen.has(x)) q.push(x); } return ids.filter(g => seen.has(g)); };
    // the free nodes to take to reach g, nearest first
    function route(tree, ids, g) {
      const on = new Set(ids), first = D.first[tree]; if (on.has(g)) return [];
      const from = {}, q = on.size ? [...on] : [first], seen = new Set(q); if (!on.size && g === first) return [g];
      while (q.length) { const a = q.shift(); for (const b of near[a] || []) if (!seen.has(b)) { seen.add(b); from[b] = a; if (b === g) { const o = []; for (let x = g; x && !on.has(x); x = from[x]) o.unshift(x); return o; } q.push(b); } }
      return [];
    }
    /* What each node adds with the points taken now. add: div it adds (taken: what the gift loses without it), blood: Hiveblood it saves,
       opens: the most a route through it can add with the points left, est: rests on a guess, far: points to reach it. */
    function values(tree, ids, level, p, pick) {
      pick = best(tree, ids, level, p, pick); // what a choice node gives counts as it is chosen, so its worth isn't laid on the others
      const now = worth(tree, ids, level, p, pick), left = D.points[tree] - ids.length, on = new Set(ids), out = {}, reach = {};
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
    return { nodes, near, opts, worth, best, values, route, linked, blood, labelOf, LEVELS };
  }
  // The trees found so far, by hand and by search over these sums (library endgame/genesis-tree). `level`: the cheapest gift level that can give what the tree is for.
  const FOUND = [
    { id: "lavish-stack", tree: "Currency", level: 65, name: "Stacked catalysts", about: "Every gift gives catalysts only, with as many extra items and duplicates as fit.",
      ids: "21000 8280 49971 64886 22854 22316 51219 23188 61017 34789 42866 16590 2149 26189 8504".split(" ") },
    { id: "lavish-guide", tree: "Currency", level: 65, name: "Usual guide tree", about: "The catalyst tree most guides show.",
      ids: "21000 8280 49971 64886 22854 22316 26189 34992 23188 51219 62365 59271 45210 30078 29469".split(" ") },
    { id: "lavish-block", tree: "Currency", level: 65, name: "Fewer, better catalysts", about: "Blocks the cheapest catalysts, so fewer drop but dearer ones.",
      ids: "21000 8280 49971 64886 22854 22316 26189 43407 34992 38137 23188 59626 61017 34789 42866".split(" ") },
    { id: "lavish-jackpot", tree: "Currency", level: 65, name: "Breachlord Sac gamble", about: "A small chance of a Breachlord Sac on top of catalysts.",
      ids: "21000 61017 34789 42866 56902 30203 16590 2149 42016 8280 49971 38476 8893 51227 54649".split(" ") },
    { id: "lavish-divine", tree: "Currency", level: 79, name: "Divine and Annulment orbs", about: "No catalysts: Divine and Annulment Orbs from high level gifts.",
      ids: "21000 50063 21001 6671 4903 62720 3273 22634 37369 36855 27260 26554 8685 61017 34789".split(" ") },
    { id: "banded-splash", tree: "Belts", level: 65, name: "Splash belts", about: "Belts crafted with melee splash.",
      ids: "9827 21219 18466 54034 44601 20578 51925 695 41571 54712".split(" ") },
    { id: "banded-plus2", tree: "Belts", level: 65, name: "+2 minion skills chase", about: "Chases belts with +2 to minion skills.",
      ids: "9827 21219 18466 54034 44601 20578 51925 15635 15128 63647".split(" ") },
    { id: "banded-two", tree: "Belts", level: 65, name: "Splash with two minion modifiers", about: "Splash belts with two sure minion modifiers.",
      ids: "9827 21219 18466 54034 15128 63647 44601 20578 51925 41571".split(" ") },
    { id: "signet-minion", tree: "Rings", level: 70, name: "Two-modifier minion rings", about: "Two sure minion modifiers on every ring.",
      ids: "64869 27815 7193 52005 49827 41099 39388 35504 57713 31951".split(" ") },
    { id: "signet-tiers", tree: "Rings", level: 70, name: "High-tier minion rings", about: "One minion modifier, but higher tiers.",
      ids: "64869 27815 7193 52005 49827 31951 12073 56389 54333 57713".split(" ") },
    { id: "signet-refined", tree: "Rings", level: 82, name: "Refined Breach Rings", about: "Breach Rings with extra quality, from level 82 gifts.",
      ids: "64869 56198 18694 53276 18569 7883 10469 60382 19095 23849".split(" ") },
    { id: "signet-caster", tree: "Rings", level: 82, name: "+1 spell skill lottery", about: "A very rare ring with +1 to spell skills. Expect nothing for thousands of gifts.",
      ids: "64869 38276 10176 19440 54771 58137 12716 50564 38828 23276".split(" ") },
    { id: "ornate-absent", tree: "Amulets", level: 65, name: "Absent Amulet hunt", about: "Raises the chance of an Absent Amulet. One dropped in 84 logged gifts.",
      ids: "8289 45356 16419 53271 62622 50934 24503 32630 17897 13059 22497 2382 47679 17630 26595".split(" ") },
    { id: "ornate-lament", tree: "Amulets", level: 65, name: "Lament (Herald) amulets", about: "Raises the chance of a Lament Amulet.",
      ids: "8289 50934 24503 32630 17897 13059 59363 47679 5485 19732 18620 12330 7811 9875 45356".split(" ") },
    { id: "ornate-skills", tree: "Amulets", level: 75, name: "+3 skill amulets", about: "Rare amulets with +3 to skill levels.",
      ids: "8289 50934 24503 32630 17897 18620 47679 5485 19732 45356 16419 17630 26595 9079 49941".split(" ") },
  ];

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
  const Womb = { make, priced, sums, giftRow, GUESS, LEVELS, FOUND };
  if (typeof module !== "undefined") module.exports = Womb; else root.WombEngine = Womb;
})(typeof window === "undefined" ? globalThis : window);
