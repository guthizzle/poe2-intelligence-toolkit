// The Listings view: what the last check of the seller's own listings found (file), put together with what the seller pasted and marked (items).
const Market = (() => {
  const words = l => l.replace(/\{[^}]*\}/g, "").replace(/\([^)]*\)/g, "").replace(/^[A-Z]:/, "").replace(/\s*\u2014 Unscalable Value/, "").replace(/\s+/g, " ").trim().toLowerCase();
  const plain = b => (b || "").replace(/^(Exceptional|Superior) /, "");
  // The modifiers of a copied item: what stands under its item level.
  const mods = text => (text || "").split(/^Item Level:.*$/m).slice(1).join("\n").split("\n").map(l => l.trim()).filter(l => l && !/^(-{4,}|\{|Note:|Corrupted|Grants Skill|\()/.test(l) && !/^[\w ]*Price:/.test(l)).map(l => l.replace(/\((?:rune|implicit|fractured|crafted|desecrated|enchant|[-\d.]+)\)/g, "").replace(/(\d)\([-\d.]+\)/g, "$1").trim());
  const known = new WeakMap();
  const own = d => { if (!known.has(d)) known.set(d, new Set((d.text ? mods(d.text) : d.mods || []).map(words))); return known.get(d); };
  function alike(theirs, d) { const t = theirs.filter(m => !/^[RI]:/.test(m)).flatMap(m => m.split(" / ")).map(words), mine = own(d); return t.length && mine.size ? t.filter(m => mine.has(m)).length / t.length : 0; }
  const ms = t => Date.parse(t || "") || 0;

  // A fifth less than a price. The game takes only whole numbers, so what falls between two small divine prices is asked in chaos.
  function lower({ amount, unit }, rate) {
    const x = amount * 0.8, chaos = unit === "divine" && x < 5 && Math.abs(x - Math.round(x)) > 0.1 ? rate("chaos") : 0;
    const to = chaos ? { amount: Math.round(x / chaos), unit: "chaos" } : { amount: x >= 5 ? Math.round(x) : Math.floor(x + 0.1), unit };
    return to.amount > 0 && (to.unit !== unit || to.amount < amount) ? { ...to, text: `${to.amount} ${to.unit}` } : null; }

  // One row per item. A mark the seller made after the check wins over it; one from before gives way. Nothing is called sold because it is missing.
  function rows(file, items, rate = () => 0) {
    const live = file?.items || [], read = ms(file?.read_at), docs = Object.entries(items).filter(([, d]) => d.state !== "gone"), pairs = [];
    for (const l of live) for (const [id, d] of docs) {
      const same = plain(l.base) === plain(d.base || d.name) && (!d.ilvl || d.ilvl === l.ilvl), found = alike(l.mods, d);
      const score = id === l.id ? 3 : same && found >= 0.6 ? 1 + found : d.result && (!d.base || same) && d.price?.amount === l.price.amount && d.price?.unit === l.price.unit && ms(l.first) > ms(d.first) - 108e5 ? 0.5 : 0;
      if (score) pairs.push([score, l, id]); }
    const byLive = new Map(), used = new Set();
    for (const [, l, id] of pairs.sort((a, b) => b[0] - a[0])) if (!byLive.has(l) && !used.has(id)) { byLive.set(l, id); used.add(id); }
    const out = live.map(l => { const id = byLive.get(l), d = items[id], mine = d && ms(d.marked) > read;
      return { id: id || l.id, liveId: l.id, name: l.name || (d?.name && d.name !== l.base ? d.name : l.base), base: l.name || (d?.name && d.name !== l.base) ? l.base : "", ilvl: l.ilvl, stats: l.stats, mods: l.mods, first: l.first, live: l, doc: d,
        state: mine && (d.down || (d.state !== "waiting" && d.state !== "unseen")) ? d.state : "listed", price: mine && d.price ? d.price : l.price, prices: mine && d.price && d.price.text !== l.price.text ? [...l.prices, { at: d.marked, text: d.price.text }] : l.prices, ended: d?.ended }; });
    const sold = [...(file?.sold || [])], taken = new Set();
    for (const [id, d] of docs) { if (used.has(id)) continue;
      const name = `${d.name || ""} ${d.base || ""}`.trim(), s = d.result ? null : sold.find(x => !taken.has(x.id) && ms(x.at) >= ms(d.first) - 864e5 && (x.item === name || (alike(x.mods, d) >= 0.7 && x.item.endsWith(plain(d.base || d.name)))));
      if (s) taken.add(s.id);
      out.push({ id, name: d.name || d.base, base: d.name ? d.base : "", ilvl: d.ilvl, mods: d.text ? mods(d.text) : d.mods || [], first: d.first, doc: d, prices: d.prices || [], price: s ? s.price : d.price, ended: s ? s.at : d.ended, account: s?.account || d.account,
        state: s ? "sold" : ["making", "check", "listed", "unseen"].includes(d.state) ? d.state === "listed" && ms(d.marked) > read ? "listed" : "unseen" : d.state }); }
    for (const s of sold) if (!taken.has(s.id)) out.push({ id: s.id, name: s.item, base: "", mods: s.mods || [], prices: [], price: s.price, ended: s.at, account: s.account, state: "sold", only: true });
    for (const r of out) { const a = file?.advice?.[r.id] || file?.advice?.[r.liveId], since = ms(r.prices.at(-1)?.at);
      r.since = r.prices.at(-1)?.at || r.first;
      if (a && ms(a.at) >= ms(r.doc?.marked) && !(ms(a.at) < since) && a.price.text !== r.price?.text) r.advice = a;
      else if (!a && r.state === "listed" && r.price && r.prices.length < 2 && since && Date.now() - since > 288e5) { const price = lower(r.price, rate);
        if (price) r.advice = { price, why: "up for over 8 hours and never cut: a fifth less" }; } }
    return out; }

  // What to call an item, so that one of several with the same base can be told from the others: skill levels, base, then its numbers.
  // Each pattern stands for one kind of line, the kinds buyers look for first.
  const BRIEF = [
    [/Gain (\d+)% of (?:Elemental )?Damage as Extra (\w+) Damage/, (n, e) => `${n}% extra ${e.toLowerCase()}`], [/(\d+)% increased Cast Speed/, n => `${n}% cast speed`], [/(\d+)% more Spell Damage/, n => `${n}% spell damage`],
    [/(\d+)% increased Movement Speed/, n => `${n}% movement speed`], [/(\d+)% increased Rarity/, n => `${n}% rarity`], [/\+(\d+) to Spirit/, n => `${n} spirit`], [/(\d+)% increased Attack Speed/, n => `${n}% attack speed`],
    [/\+(\d+) to maximum Life/, n => `${n} life`], [/\+(\d+)% to (\w+) Resistance/, (n, e) => `${n}% ${e.toLowerCase()} resistance`], [/\+(\d+)% to all Elemental Res/, n => `${n}% all resistances`], [/Gain (\d+) Life per enemy/, n => `${n} life per kill`],
    [/Mark Skills have (\d+)%/, n => `${n}% mark speed`], [/Leech(?:es)? ([\d.]+)% .* as (\w+)/, (n, e) => `${n}% ${e.toLowerCase()} leech`], [/(\d+)% increased Critical Hit Chance/, n => `${n}% crit chance`], [/Adds (\d+) to (\d+) (\w+) damage/i, (a, b, e) => `${a} to ${b} ${e.toLowerCase()} damage`], [/\+(\d+) to maximum Mana/, n => `${n} mana`]];
  const numbers = r => Object.fromEntries((r.stats || "").split(" ").filter(Boolean).map(x => x.split("="))), clean = m => m.replace(/\s*\{[^}]*\}/g, "").replace(/^[A-Z]:/, "");
  const damage = r => { const n = numbers(r); return Math.round((+n.pdps || 0) * 1.2 / (1 + (+n.quality || 0) / 100) + (+n.edps || 0)); };
  function label(r) {
    if (r.doc?.result && !r.live) return [r.name, ...r.mods.map(m => /^(?:below )?\d{3,}(?: to \d+)?$/.test(m) ? m + " damage" : m)].join(", ");
    const own = r.mods.filter(m => !/^[RIE]:/.test(m)), up = own.map(m => /\+(\d+) to Level of all (?:(\w+) )?(?:(Spell|Attack) )?Skills/.exec(m)).find(Boolean), n = numbers(r), all = damage(r), said = [];
    const what = up ? `+${up[1]} ${[up[2], up[3]].filter(Boolean).join(" ").toLowerCase()} `.replace("  ", " ") : "";
    if (all) { const flat = {}; for (const m of own) { const f = /Adds ([\d.]+) to ([\d.]+) (Fire|Cold|Lightning|Chaos) Damage/i.exec(m); if (f) flat[f[3].toLowerCase()] = (flat[f[3].toLowerCase()] || 0) + +f[1] + +f[2]; }
      const main = Object.entries(flat).sort((a, b) => b[1] - a[1])[0]?.[0]; said.push(`${all} damage`, +n.edps > all / 2 && main ? `mostly ${main}` : main && +n.edps > all / 5 ? `physical and ${main}` : "physical"); }
    if (+n.es) said.push(`${n.es} energy shield`);
    const locked = m => /^F:/.test(m) && /\{S/.test(m) ? 0 : 1, kinds = own.map(m => { const k = BRIEF.findIndex(([p]) => p.test(m)); return k < 0 || (all && /^Adds /i.test(clean(m))) ? null : [locked(m), k, BRIEF[k][1](...BRIEF[k][0].exec(m).slice(1))]; }).filter(Boolean).sort((a, b) => a[0] - b[0] || a[1] - b[1]).map(x => x[2]);
    said.push(...kinds.slice(0, Math.max(0, 3 - said.length)));
    return `${what}${plain(r.live?.base || r.base || r.name)}${said.length ? ", " + said.join(", ") : ""}`; }
  // Text for the game's own stash search that only this item shows: the line with the most distinct numbers which no other item has.
  function find(r, all) { const lines = x => x.mods.filter(m => !/^[RI]:/.test(m) && !/\+[PS]\d/.test(m)).flatMap(m => clean(m).split(" / ")), others = new Set(all.filter(x => x !== r).flatMap(lines));
    const own = lines(r).filter(m => /\d/.test(m) && !others.has(m)).sort((a, b) => b.match(/\d+/g).length - a.match(/\d+/g).length || b.length - a.length)[0]; return own ? `"${own.replace(/^[+]/, "").slice(0, 45).trim()}"` : ""; }
  // The name written on the item, the one to type in a stash search. "": it has none, null: nobody has read it yet.
  // A magic item (two mods or fewer) has none: its base line is its whole name (`whole`).
  const whole = r => r.live && !r.live.name && (r.live.mods || []).filter(m => !/^[IREC]:/.test(m)).length < 3
    && (r.live.name === "" || / of |^\S+'s? /.test(r.live.base)) ? r.live.base : "";
  const called = r => { if (r.live?.name) return r.live.name;
    if (r.base && !r.doc?.result) return r.name;
    return r.live && r.live.name === undefined && !whole(r) ? null : ""; };
  return { rows, mods, alike, label, called, whole, find, damage, clean };
})();

// The recorder's list of finished crafts (test-lab/app/page/recorder.js). Once saved, each item goes to the listings, waiting for a price.
const CRAFTED = { id: "finished-crafts", kind: "craft", title: "Finished crafts", why: "Run, press Ctrl+C on each one in the game, then Save. They go to the items waiting for a price." };

function Listings({ $, esc, money, ago, when, level, tone, copy, toast, draw, save, kind, rate, state, to }) {
  const drafts = {}, now = () => new Date().toISOString(); let editing = "";
  const UNITS = ["divine", "chaos", "exalted"], short = p => p ? `${+(+p.amount).toFixed(2)} ${p.unit === "divine" ? "div" : p.unit}` : "no price", worth = p => p?.amount ? p.amount * rate(p.unit) : 0;
  const rows = () => { const { file, items } = state(); return Market.rows(file, items, rate); };
  const due = a => a && (!a.after || Date.parse(a.after) <= Date.now());
  const off = () => state().ready ? "" : "disabled";
  const button = (act, r, words, cls = "") => `<button class="btn ${cls}" data-sale="${act}" data-id="${esc(r.id)}" ${off()}>${words}</button>`;
  // The lines that say what the item is: skill levels, then what was locked in, then the best tiers.
  const rank = m => /to Level of/.test(m) ? 0 : /^F:/.test(m) ? 1 : 2 + +(/\{[PS](\d+)/.exec(m)?.[1] || 5) / 10;
  const label = Market.label, called = Market.called, full = r => called(r) ? `${called(r)}, ${label(r)}` : label(r), lines = r => r.mods.filter(m => !/^[RI]:/.test(m)).sort((a, b) => rank(a) - rank(b)).map(Market.clean);
  const seek = (r, all) => { const name = called(r) || Market.whole(r), t = name || (r.doc?.result && !r.live ? "" : Market.find(r, all)); return t ? `<button data-sale="find" data-text="${esc(t)}">${name ? "Copy name" : "Copy a line to find it"}</button>` : ""; };
  // The item's own name leads; what tells it apart from the others follows. Without a name, that leads.
  const tint = r => r.mods?.some(m => /\{[PS]\d/.test(m)) ? called(r) ? " i-rare" : " i-magic" : ""; // only rolled lines carry a tier, so a unique or a plain base stays in the text's colour
  const head = (r, n = 1, tag = "strong") => { const name = called(r) || (r.only ? r.name : ""), rest = r.only && !called(r) ? label(r).replace(r.name, "").replace(/^, /, "").replace(" , ", ", ").trim() : label(r); return `<${tag} class="called${tint(r)}">${esc(name || label(r))}</${tag}>${n > 1 ? ` <span class="chip">${n} of these</span>` : ""}${name && rest ? `<small>${esc(rest)}</small>` : ""}`; };
  // Items that read the same and cost the same stand as one row; its buttons act on one of them.
  const merge = list => { const by = new Map(); for (const r of list) { const k = [label(r), r.ilvl, r.price?.text, r.doc?.result ? "" : r.name + lines(r).join()].join("|"); by.has(k) ? by.get(k).n++ : by.set(k, { r, n: 1 }); } return [...by.values()]; };
  const form = (r, words) => { const d = drafts[r.id] || {}, u = d.unit || r.price?.unit || r.advice?.price.unit || "divine";
    return `<span class="row"><input class="few" inputmode="decimal" id="cp-p-${esc(r.id)}" data-draft="${esc(r.id)}" value="${esc(d.amount ?? "")}" placeholder="Price" aria-label="Price of ${esc(r.name)}" ${off()}><select id="cp-u-${esc(r.id)}" data-draft-unit="${esc(r.id)}" aria-label="Currency" ${off()}>${[...new Set([...UNITS, u])].map(x => `<option ${x === u ? "selected" : ""}>${esc(x)}</option>`).join("")}</select>${button("price", r, words, "main")}</span>`; };
  const cap = t => t.charAt(0).toUpperCase() + t.slice(1);
  const next = r => r.advice && !due(r.advice) ? `${short(r.advice.price)} if it hasn’t sold by ${when(r.advice.after)}` : "";

  // --- what needs doing: prices to change in the game, and items without a price ---
  const reprice = ({ r, n }, all) => `<article class="sale"><div>${head(r, n)}<small>${esc(cap(r.advice.why))}</small></div><span class="num">${esc(short(r.price))} → ${esc(short(r.advice.price))}</span><div class="row">${seek(r, all)}${button("use", r, `Done, ${esc(short(r.advice.price))}`, "main")}</div></article>`;
  const wait = (r, all) => `<article class="sale"><div>${head(r)}${r.doc?.result ? "" : `<small>${lines(r).slice(0, 6).map(esc).join(" · ")}</small>`}<small>${r.advice ? `Suggested: ${esc(short(r.advice.price))}, ${esc(r.advice.why)}` : "No suggested price yet"}</small></div><div class="row">${r.advice && due(r.advice) ? button("use", r, `Use ${esc(short(r.advice.price))}`, "main") : ""}${form(r, "List it")}${seek(r, all)}${button("drop", r, "Remove")}</div></article>`;
  const todo = (cut, waiting, on, all) => { const jobs = merge(cut), count = jobs.length + waiting.length; return !count ? "" : `<section class="card now"><h2>Do now (${count})</h2>${cut.length ? "<p class=\"dim\">Change the price in the game, then press Done here.</p>" : ""}${jobs.map(x => reprice(x, on)).join("")}${waiting.length ? `<h3>Waiting for a price (${waiting.length})</h3>${waiting.map(r => wait(r, all)).join("")}${waiting.some(r => !r.advice) ? '<div class="row"><button class="btn" data-sale="value">Copy a request to price these</button></div>' : ""}` : ""}</section>`; };

  // --- the list, and the opened item beside it (over it on a phone) ---
  const STEP = 40, look = { q: "", sort: "high", past: "sold", shown: STEP, id: "", at: 0 }, stamp = r => r.ended || r.since || r.first || "";
  const SORTS = { high: ["Highest price", (a, b) => worth(b.price) - worth(a.price)], low: ["Lowest price", (a, b) => worth(a.price) - worth(b.price)], new: ["Newest", (a, b) => stamp(b).localeCompare(stamp(a))], old: ["Oldest", (a, b) => stamp(a).localeCompare(stamp(b))] };
  const choice = (id, name, now, list) => `<select id="cp-${id}" data-look="${id}" aria-label="${name}">${list.map(([k, t]) => `<option value="${k}" ${k === now ? "selected" : ""}>${t}</option>`).join("")}</select>`;
  const whose = r => ({ "crafting-alt": ", Crafting alt", unknown: ", account unknown" })[r.account] || ""; // main's stay plain
  const line = ({ r, n }, chosen, picked) => { const more = r.state === "sold" ? r.ended ? `Sold ${when(r.ended)}${whose(r)}` : "" : next(r); return `<li><button class="pick" id="cp-o-${esc(r.id)}" data-sale="open" data-id="${esc(r.id)}" ${chosen ? `aria-current="${picked}"` : ""}><span>${head(r, n, "b")}${more ? `<small class="${r.state === "sold" ? "" : "later"}">${esc(more)}</small>` : ""}</span><span class="num">${esc(short(r.price))}</span></button></li>`; };
  function opened({ r, n }, all, picked) { const facts = [called(r) === null ? "Name not read yet" : "", r.ilvl ? `Item level ${r.ilvl}` : ""].filter(Boolean).join(" · "), own = r.doc?.result && !r.live ? [] : lines(r);
    const time = r.state === "sold" ? r.ended ? `Sold ${when(r.ended)}${whose(r)}` : "" : r.since ? `At ${short(r.price)} since ${when(r.since)}` : "";
    const acts = r.state === "listed" ? editing === r.id ? form(r, "Save") + button("down", r, "Taken down") + button("edit", r, "Cancel") : button("edit", r, "Change price") + button("sold", r, "Sold") + seek(r, all) : r.state === "unseen" ? button("back", r, "Still have it") + button("sold", r, "Sold") + button("drop", r, "Remove") : "";
    return `<section class="card side ${picked ? "picked" : ""}" aria-label="Opened item"><div class="who"><div>${head(r, n, "h2")}</div><span class="num">${esc(short(r.price))}</span></div>${facts ? `<small>${esc(facts)}</small>` : ""}${own.length ? `<ul class="lines">${own.map(m => `<li>${esc(m)}</li>`).join("")}</ul>` : ""}
      ${time ? `<small>${esc(time)}</small>` : ""}${r.state === "listed" && r.advice ? `<small>${esc(due(r.advice) ? `Now ${short(r.advice.price)}: ${r.advice.why}` : next(r))}</small>` : ""}<div class="row">${acts}<button class="btn shut" data-sale="shut">Close</button></div></section>`; }
  function browse(list, all, tools, none) { const ask = look.q.toLowerCase().split(/\s+/).filter(Boolean), hit = r => { const t = [full(r), r.name, r.base, ...r.mods].join(" ").toLowerCase(); return ask.every(w => t.includes(w)); };
    const found = merge(list.filter(hit).sort(SORTS[look.sort][1])), mine = found.findIndex(x => x.r.id === look.id), picked = mine >= 0, at = picked ? mine : Math.max(0, Math.min(look.at, found.length - 1)), open = found[at];
    look.at = at; if (look.id && !picked) look.id = "";
    return `<div class="beside"><div><div class="look"><input type="search" id="cp-lq" placeholder="Find an item" aria-label="Find an item" value="${esc(look.q)}">${tools}${choice("sort", "Order", look.sort, Object.entries(SORTS).map(([k, [t]]) => [k, t]))}</div>
      ${found.length ? `<ul class="picks">${found.slice(0, look.shown).map((x, i) => line(x, i === at, picked)).join("")}</ul>` : `<p class="dim">${ask.length && list.length ? `Nothing here matches “${esc(look.q)}”.` : none}</p>`}${found.length > look.shown ? `<div class="row"><button class="btn" data-sale="older">Show ${Math.min(STEP, found.length - look.shown)} more</button></div>` : ""}</div>${open ? opened(open, all, picked) : ""}</div>`; }

  let where = null, adding = false;
  function view([page = "", id = ""] = []) { const at = page === "history" ? page : "", key = page + id, only = at ? id : ""; // history--2026-12-27: what sold on that day
    if (key !== where) { Object.assign(look, { q: "", sort: at ? "new" : "high", shown: STEP, id: at ? "" : id, at: 0 }); if (only) look.past = "sold"; where = key; editing = ""; }
    const { file } = state(), all = rows(), of = s => all.filter(r => r.state === s), on = of("listed"), waiting = of("waiting").sort(SORTS.new[1]), sold = of("sold"), unseen = of("unseen"), cut = on.filter(r => due(r.advice)).sort(SORTS.high[1]);
    const tabs = `<nav class="tabs" aria-label="Listings">${[["", `On sale (${on.length})`], ["history", "History"]].map(([k, t]) => `<a href="${to(...(k ? [k] : []))}" ${k === at ? 'aria-current="page"' : ""}>${t}</a>`).join("")}</nav>`;
    if (only) { const those = sold.filter(r => r.ended && new Date(r.ended).toLocaleDateString("sv") === only), date = new Date(only + "T12:00"), total = those.reduce((s, r) => s + worth(r.price), 0);
      return `<div class="top">${tabs}<h2>${isNaN(date) ? "" : esc(date.toLocaleDateString([], { weekday: "long", day: "numeric", month: "long" }))}</h2><p class="figures"><span><b>${those.length}</b> sold</span><span><b>${money(total)} div</b></span></p><div class="row"><a class="btn" href="${to("history")}">All sales</a></div></div>${browse(those, on, "", "Nothing sold on this day.")}`; }
    if (at === "history") return `<div class="top">${tabs}</div>${look.past === "unseen" ? '<p class="dim">The last check didn’t find these. Nobody has said that they sold.</p>' : ""}${browse(look.past === "unseen" ? unseen : sold, on, choice("past", "Which items", look.past, [["sold", `Sold (${sold.length})`], ["unseen", `Not up any more (${unseen.length})`]]), look.past === "unseen" ? "Nothing here." : "Nothing sold yet.")}`;
    const day = sold.filter(r => Date.now() - Date.parse(r.ended) < 864e5), sum = l => money(l.reduce((s, r) => s + worth(r.price), 0));
    return `<div class="top">${tabs}<p class="figures"><span><b>${sum(on)} div</b> asked</span><span><b>${sum(day)} div</b> sold in 24 hours</span><span class="chip ${file ? tone(level(file.read_at)) : ""}">${file ? `Checked ${ago(file.read_at)}` : "Not checked yet"}</span></p><div class="row"><button class="btn" data-sale="new" aria-expanded="${adding}">Add item</button><button class="btn" data-sale="ask">Ask for a check</button></div></div>
    ${adding || window.Recorder?.on(CRAFTED.id) ? `<section class="card paste">${window.Recorder ? '<div data-rec></div>' : ""}<label for="cp-paste">${window.Recorder ? "Or paste one item" : "Add a finished item"}</label><textarea id="cp-paste" rows="2" placeholder="Hover the item in the game, press Ctrl+C, then paste it here" ${off()}>${esc(drafts.paste || "")}</textarea><div class="row"><button class="btn" data-sale="new">Close</button></div></section>` : ""}
    ${todo(cut, waiting, on, all)}${browse(on, on, "", "Nothing on sale. Press Add item to put one here.")}`; }

  function mark(r, change, said) { const { items } = state(), before = items[r.id] ? structuredClone(items[r.id]) : null, at = now(), base = before || { name: r.live?.base || r.name, base: r.live?.base || r.base || "", text: "", cls: "", ilvl: r.ilvl || 0, mods: r.mods, first: r.first || at, count: 1, prices: r.prices, past: [] };
    delete drafts[r.id]; editing = "";
    save(r.id, { ...base, price: r.price || null, down: false, ...change, ...(change.price ? { prices: [...(r.prices || []), { at, text: change.price.text }] } : {}), seen: at, marked: at });
    toast(said, () => save(r.id, before || { ...base, price: r.price || null, state: r.live ? "listed" : "gone", marked: "" })); }
  function add(text, more = {}) { const parts = text.replace(/\r\n/g, "\n").split(/^(?=Item Class:)/m).filter(t => /^Item Class:/.test(t)); if (!parts.length) return toast("That isn’t an item copied from the game. Hover it and press Ctrl+C.");
    let last = null, there = 0;
    for (const t of parts) { const { items } = state(), { key, ...item } = Listing.read(t), at = now(), old = rows().find(r => r.id === key), priced = item.price?.amount && item.price;
      if (old && (old.state === "waiting" || old.state === "listed") && !priced) { there++; continue; }
      if (!item.text) continue;
      const facts = { ...items[key], ...item, ...more, price: priced || null, state: priced ? "listed" : "waiting", first: at, seen: at, marked: at, count: 1, prices: priced ? [{ at, text: item.price.text }] : [], past: items[key]?.past || [] };
      last = [key, items[key] ? structuredClone(items[key]) : { ...facts, state: "gone" }, facts]; save(key, facts); }
    drafts.paste = ""; draw(); if ($("paste")) $("paste").value = "";
    if (!last) return toast(there ? "That one is already on the page." : "Nothing to add.");
    const [key, before, f] = last; parts.length > 1 ? toast(`${parts.length - there} items added`) : toast(`${f.name} ${f.state === "listed" ? `is on sale at ${short(f.price)}` : "is waiting for a price"}`, () => save(key, before)); }
  function result(c, { what, amount, unit, text }, back = () => {}, more = "") { const at = now(), id = "r" + Date.now().toString(36) + Math.random().toString(36).slice(2, 5), price = amount ? { amount: +amount, unit, text: `${amount} ${unit}` } : null;
    const doc = { name: c.name, base: c.buy?.[0]?.search?.item || "", ilvl: 0, text: "", cls: kind(c), mods: what ? [what] : [], craft: true, from: c.id, result: true, state: price ? "listed" : "waiting", price, first: at, seen: at, marked: at, count: 1, prices: price ? [{ at, text: price.text }] : [], past: [] };
    const read = text ? Listing.read(text) : null, key = read?.text ? read.key : id, had = state().items[key], { key: _, price: __, ...own } = read || {}; // a copied item is listed as itself, so that the next check finds it
    save(key, read?.text ? { ...doc, ...own, result: false } : doc); const off = () => { save(key, had ? structuredClone(had) : { ...doc, ...(read?.text ? own : {}), state: "gone" }); back?.(); };
    if (back) toast((price ? `On your listings at ${short(price)}` : "On your listings, waiting for a price") + more, off); return off; } // back: nothing for one of several, which says it for all of them

  const on = el => {
  el.addEventListener("click", e => { const b = e.target.closest("[data-sale]"); if (!b) return; const act = b.dataset.sale, all = rows(), r = all.find(x => x.id === b.dataset.id);
    if (act === "ask") return copy("Please check my listings: read what is still for sale and what sold, and update the prices on the craft planner page.", "Request copied. Paste it in the PoE2 project chat.");
    if (act === "find") return copy(b.dataset.text, "Copied. Paste it in your stash’s search box.");
    if (act === "older") { look.shown += STEP; return draw(); }
    if (act === "open") { look.id = b.dataset.id; editing = ""; return draw(); }
    if (act === "shut") { const id = look.id; look.id = editing = ""; draw(); return $("o-" + id)?.focus({ preventScroll: true }); }
    if (act === "new") { adding = !adding; draw(); return $("paste")?.focus(); }
    if (act === "value") return copy(`Please price the items waiting for a price on the craft planner page: ${all.filter(x => x.state === "waiting" && !x.advice).map(full).join("; ")}.`, "Copied. Paste it in the PoE2 project chat.");
    if (!r || !state().ready) return;
    if (act === "edit") { editing = editing === r.id ? "" : r.id; draw(); $("p-" + r.id)?.focus(); }
    if (act === "use") mark(r, { price: r.advice.price, state: "listed" }, `${called(r) || label(r)} is at ${short(r.advice.price)}`);
    if (act === "price") { const amount = +String($("p-" + r.id).value).replace(",", "."), unit = $("u-" + r.id).value; if (!(amount > 0)) { toast("Type a price first."); return $("p-" + r.id).focus(); }
      if (amount % 1) { toast("The game takes only whole numbers. Use chaos or exalted for less than a divine."); return $("p-" + r.id).focus(); }
      mark(r, { price: { amount, unit, text: `${amount} ${unit}` }, state: "listed" }, `${called(r) || label(r)} is at ${short({ amount, unit })}`); }
    if (act === "sold") mark(r, { state: "sold", ended: now() }, `${called(r) || label(r)} is marked sold`);
    if (act === "down") mark(r, { state: "waiting", down: true }, `${called(r) || label(r)} is back with the items waiting for a price`);
    if (act === "back") mark(r, { state: "waiting" }, `${called(r) || label(r)} is waiting for a price`);
    if (act === "drop") mark(r, { state: "gone" }, `${called(r) || label(r)} is removed`); });
  el.addEventListener("change", e => { const k = e.target.dataset.look; if (k) { Object.assign(look, { [k]: e.target.value, shown: STEP, id: "", at: 0 }); draw(); } });
  el.addEventListener("input", e => { const t = e.target; if (t.id === "cp-lq") { Object.assign(look, { q: t.value, shown: STEP, id: "", at: 0 }); return draw(); } if (t.dataset.draft) (drafts[t.dataset.draft] ||= {}).amount = t.value; if (t.dataset.draftUnit) (drafts[t.dataset.draftUnit] ||= {}).unit = t.value;
    if (t.id === "cp-paste") { drafts.paste = t.value; if (/^Item Class:/m.test(t.value) && /^Item Level:/m.test(t.value)) add(t.value); } });
  el.addEventListener("keydown", e => { if (e.key === "Escape" && look.id) el.querySelector('[data-sale="shut"]')?.click(); if (e.key === "Enter" && e.target.dataset?.draft) document.querySelector(`[data-sale="price"][data-id="${CSS.escape(e.target.dataset.draft)}"]`)?.click(); });
  // An item can be pasted anywhere on the page, not only in the box.
  document.addEventListener("paste", e => { const t = e.clipboardData?.getData("text"), box = e.target.id === "cp-paste"; if (!t || !el.offsetParent || !state().ready || !(box || (/^Item Class:/m.test(t) && !e.target.closest?.("input, textarea")))) return; e.preventDefault(); add(t); }); };
  const due_now = all => all.filter(r => r.state === "waiting" || (r.state === "listed" && due(r.advice)));
  const search = () => rows().filter(r => r.state === "listed" || r.state === "waiting").map(r => ({ title: full(r), sub: r.state === "listed" ? `on sale at ${short(r.price)}` : "waiting for a price", parts: r.state === "listed" ? ["listings", "item", r.id] : ["listings"] }));
  function home() { const { file } = state(), all = rows(), on = all.filter(r => r.state === "listed"), wait = all.filter(r => r.state === "waiting"), cut = on.filter(r => due(r.advice)), day = all.filter(r => r.state === "sold" && Date.now() - Date.parse(r.ended) < 864e5);
    return { title: `${on.length} on sale`, reprice: cut.map(r => ({ called: called(r) || "", name: label(r), from: short(r.price), to: short(r.advice.price), why: r.advice.why })), count: due_now(all).length, on: on.length, sold: all.filter(r => r.state === "sold" && r.ended).map(r => ({ at: r.ended, worth: worth(r.price) })), asked: on.reduce((s, r) => s + worth(r.price), 0), parts: ["listings"], lines: [cut.length ? `Reprice: ${cut.map(r => `${full(r)} to ${short(r.advice.price)}`).join(", ")}` : "", wait.length ? `Waiting for a price: ${wait.map(full).join(", ")}` : "", `Sold in the last 24 hours: about ${money(day.reduce((s, r) => s + worth(r.price), 0))} div`, file && level(file.read_at) !== "fresh" ? `Last checked ${ago(file.read_at)}` : ""].filter(Boolean) }; }
  return { view, result, add, on, search, home };
}
if (typeof module !== "undefined") module.exports = { Market };
