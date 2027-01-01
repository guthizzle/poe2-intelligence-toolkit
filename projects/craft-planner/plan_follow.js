// Goes through every item a craft's whole plan can lead to, and every line each reveal can show, for tools/craft_follow.py. Nothing is drawn by luck: no result is left out.
// The page of the app is opened without a browser, each item is pasted into it as the game copies it, and what the page then says is read as a person reads it, word by word.
// Reads one JSON object: { craft: as the page gets it, openers, part: [this, of so many] }. Writes { items: [{ item, asks, act, worth, often }], reveals: [{ item, often, lines, ends, rows, worth, chance }], faults, counts }.
"use strict";
const S = require("./sim.js"), F = require("./follow.js"), P = require("./app/plan.js"), lineOf = m => String(m.text).replace(/\n/g, " / ");
const { craft, openers = [], part = [0, 1] } = JSON.parse(require("fs").readFileSync(0, "utf8")), E = P.of(craft), page = F.open(craft, openers), faults = new Map();
const fault = (kind, says, often) => { const f = faults.get(kind) || { kind, times: 0, often: 0, says }; f.times++; f.often += often; if (often > (f.top || -1)) { f.top = often; f.says = says; } faults.set(kind, f); };
const plain = i => ({ rarity: i.rarity, ilvl: i.ilvl, sockets: i.sockets, runes: (i.runes || []).map(r => r.name), lines: i.mods.map(m => ({ text: m.text, side: m.side, made: m.made, locked: !!m.locked, ...(m.hidden ? { hidden: true } : {}) })) }), all = i => i.mods.map(m => lineOf(m) + (m.locked ? " (fractured)" : "")).join("; ");

// --- a person holding a line beside the page's words; on purpose not the page's own file ---
const ELS = "(?:Fire|Cold|Lightning)", bare = t => t.replace(new RegExp(`\\b${ELS}((?:, ${ELS})*(?:,? or ${ELS})?)\\b`, "g"), "Element").replace(/[+-]?\d+(\.\d+)?%?/g, "").replace(/\s+/g, " ").trim().toLowerCase(), els = t => t.match(new RegExp(ELS, "g")) || [];
function half(said, own) { if (els(said).length && els(own).length && !els(own).every(x => els(said).includes(x))) return false; const adds = own.match(/^Adds ([\d.]+) to ([\d.]+) (.*)$/), kin = (a, b) => bare(a) === bare(b); let m;
  if (adds) { const mean = (+adds[1] + +adds[2]) / 2, what = adds[3]; if (m = said.match(/^(?:Any )?added (.*?)(?: averaging ([\d.]+)(?: or more| to ([\d.]+))?)?$/i)) return kin(m[1], what) && (!m[2] || mean >= +m[2] - .51 && (/ or more$/.test(said) || mean <= +(m[3] || m[2]) + .51)); }
  if (m = said.match(/^Any (.*)$/)) return bare(m[1].replace(/^(to|of) /, "")) === bare(own).replace(/^(to|of) /, "");
  const want = said.replace(new RegExp(`${ELS}(, ${ELS})*( or ${ELS})?`, "g"), "Element"), got = own.replace(new RegExp(ELS, "g"), "Element"), spans = [], text = want.replace(/([\d.]+)(%?) or more|([\d.]+)(%?) to ([\d.]+)(%?)|([\d.]+)/g, (_, a, pa, b, pb, c, pc, d) => { spans.push(a ? [+a, Infinity] : b ? [+b, +c] : [+d, +d]); return `§${pa || pc || pb || ""}`; });
  const hit = new RegExp("^" + text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&").replace(/§/g, "([\\d.]+)") + "$", "i").exec(got); return !!hit && spans.every(([a, b], i) => +hit[i + 1] >= a - .01 && +hit[i + 1] <= b + .01); }
function is(said, line) { const any = said.split(/ or (?=[+\d]|Any |Added )/); if (any.length > 1) return any.some(x => is(x, line)); const [a, ...b] = said.replace(/, (fractured|locked)$/, "").split(/, with | and (?=[+\d]|Gain)/), own = line.split(" / "); return half(a, own[0]) && (!b.length || b.every((x, i) => own[i + 1] && half(x, own[i + 1]))); }

// --- every item the plan leads to, with how often a craft meets it ---
const places = new Map(), order = []; { const start = E.start(); places.set(E.K.keyOf(start), { it: start, often: 1, to: null }); const list = [start];
  while (list.length) { const it = list.shift(), p = places.get(E.K.keyOf(it)), a = E.step(it); if (!a) continue; p.a = a; const next = a.use === "Reveal" ? E.shown(it).l.map(x => [x.it, x.q]) : E.results(it, a).map(x => [x.it, x.q]); p.to = [];
    for (const [i, q] of next) { const k = E.K.keyOf(i); if (!places.has(k)) { places.set(k, { it: i, often: 0, to: null }); if (places.size > 4000) throw Error("over 4,000 kinds of item: the plan isn't closed"); list.push(i); } p.to.push([k, q]); } }
  let now = new Map([[E.K.keyOf(start), 1]]); for (let n = 0; n < 400 && now.size; n++) { const then = new Map(); for (const [k, m] of now) for (const [t, q] of places.get(k).to || []) { const x = m * q; if (x > 1e-9) { places.get(t).often += x; then.set(t, (then.get(t) || 0) + x); } } now = then; } }

(async () => { await new Promise(setImmediate);   // the page has its store
const own = new Set(E.start().mods.map(m => m.text)), items = [], reveals = [], words = [...places.values()].filter((_, i) => i % part[1] === part[0]); let checked = 0;
const price = t => +(t.match(/([\d.,]+) div/)?.[1].replace(/,/g, "") ?? NaN), close = (a, b) => Math.abs(a - b) <= .051 * Math.max(Math.abs(b), 1);
for (const { it, often } of words) { const text = F.copied(it), key = E.K.keyOf(it), a = E.step(it), known = E.at(it), x = E.parse(text, null); checked++;
  // A hidden line says nothing of its bone or omen: only the step before tells, so it is pasted right after that step.
  const hidden = it.mods.find(m => m.hidden), from = hidden && [...places.values()].find(p => p.a && p.to.some(([k]) => k === key)), steps = from ? [{ use: from.a.use, omens: from.a.omens, item: F.copied(from.it), cost: from.a.cost }] : [];
  const back = hidden ? E.parse(text, steps.at(-1)) : x; if (back.no) { fault("the page can't read an item of the plan", `${back.no} ${all(it)}`, often); continue; }
  if (E.K.keyOf(back.it) !== key) fault("the page takes a pasted item for another one", `${E.K.keyOf(back.it)} for ${key}: ${all(it)}`, often);
  if (known.guess && !hidden) fault("the plan leads to an item it has no price for", all(it), often);
  if (known.act && !a) fault("the plan's step can't be done on the item", `${known.act.use} on ${all(it)}`, often);
  page.put({ craft, item: text, steps, paid: craft.cost, at: 0 }); const said = F.words(page.el.innerHTML), head = said.split("\n").map(t => t.trim()).find(t => /^(Use|Put|Sell it|Reveal|Paste|This one)/.test(t)) || "";
  if (!a) { if (!/^Sell it/.test(head)) fault("the page doesn't say to sell what the plan sells", `“${head}” for ${all(it)}`, often); else if (!close(price(head), E.sells(it)) && E.sells(it) >= .1) fault("the page names another price than the plan", `“${head}”, and the plan has ${E.sells(it)}`, often); }
  else if (a.use === "Reveal") { if (!/^Reveal/.test(head)) fault("the page doesn't say to reveal", `“${head}” for ${all(it)}`, often); }
  else { if (![a.use, ...a.omens].every(n => head.includes(n))) fault("the page names another step than the plan", `“${head}”, and the plan has ${a.use}`, often);
    const named = [...head.matchAll(/“([^”]*)”/g)].map(m => m[1]), due = (a.marks || []).map(i => lineOf(it.mods[i])); if (named.join() !== due.join()) fault("the page marks another line than the plan", `“${head}”, and the plan has ${due.join("; ")}`, often); }
  // The rows of its step in the list: each result in exactly one, and no two that read alike but lead on differently.
  if (a && a.use !== "Reveal") { const rows = P.rows(craft, it, a), seen = new Map(); for (const r of rows) { const k = r.name + "|" + (r.also || ""), was = seen.get(k); if (was && !P.near(was.v, r.v)) fault("two results read alike but aren't worth the same", `“${r.name}” ${was.v.toFixed(1)} and ${r.v.toFixed(1)} div, after ${a.use} on ${all(it)}`, often); seen.set(k, r);
      for (const o of r.l) { const left = it.mods.map(m => lineOf(m)), news = o.it.mods.filter(m => { const i = left.indexOf(lineOf(m)); if (i >= 0) left.splice(i, 1); return i < 0 && !m.hidden && P.counts(craft, m); }); if (news.length === 1 && !is(r.name.split(", but it takes off")[0], lineOf(news[0]))) fault("a result's words don't fit its line", `“${r.name}” for ${lineOf(news[0])}`, often); } } }
  // A reveal: every line that can come has to stand in exactly one row as the page words it.
  if (a?.use === "Reveal" || a && /^(Preserved|Ancient|Gnawed) /.test(a.use)) { const table = [...page.el.innerHTML.matchAll(/<tr data-row="\d+"><td>(.*?)<\/td><td[^>]*>(.*?)<\/td>/g)].map(m => [m[1].split("<br>").map(t => F.words(t).trim()), price(F.words(m[2]))]);
    if (a.use === "Reveal") { const { l, echo, once } = E.shown(it), rest = table.findIndex(r => r[0].some(t => /^Any (other )?line$/.test(t))), lines = []; if (!table.length) fault("a reveal without a list", all(it), often);
      for (const x of l) { const own = lineOf(x.it.mods.find(m => m.id === x.m.id && m.src === x.m.src) || x.m), rows = table.map((r, i) => r[0].some(w => is(w, own)) ? i : -1).filter(i => i >= 0), i = rows[0] ?? rest; lines.push({ own, i, v: x.v, q: x.q });
        if (rows.length > 1) fault("a line of a reveal stands in two rows", `${own}: ${rows.map(i => `“${table[i][0].join(", ")}” ${table[i][1]}`).join(" and ")}`, often * x.q); else if (i < 0) fault("a line of a reveal stands in no row", own, often * x.q); }
      for (const x of lines) for (const y of lines) if (x.i >= 0 && y.i >= 0 && x.i < y.i && y.v > x.v * 1.15 + .5) fault("the list takes a worse line of a reveal", `${x.own} (${x.v.toFixed(1)} div) over ${y.own} (${y.v.toFixed(1)}), on ${all(it)}`, often * x.q);
      if (echo) { const mark = page.el.innerHTML.indexOf("data-again"), low = lines.filter(x => x.v < once - .5).some(x => page.el.innerHTML.indexOf(`data-row="${x.i}"`) < mark); if (mark >= 0 && low) fault("the second look is asked for in the wrong place", all(it), often); }
      reveals.push({ item: plain(it), often, lines: lines.map(x => x.own), rows: lines.map(x => x.i), worth: lines.map(x => x.v), chance: lines.map(x => x.q), acts: l.map(x => !!E.step(x.it)), ends: l.map(x => plain(x.it)) }); } }
  items.push({ item: plain(it), like: E.K.rolls(it, own).map(plain), asks: E.sells(it), act: a ? a.use : null, worth: E.value(it), often }); }
process.stdout.write(JSON.stringify({ items, reveals, faults: [...faults.values()], counts: { items: checked, all: places.size, lines: reveals.reduce((t, r) => t + r.lines.length, 0) } }));
})();
