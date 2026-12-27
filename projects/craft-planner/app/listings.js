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

  // One row per item. A mark the seller made after the check wins over it; one from before gives way. Nothing is called sold because it is missing.
  function rows(file, items) {
    const live = file?.items || [], read = ms(file?.read_at), docs = Object.entries(items).filter(([, d]) => d.state !== "gone"), pairs = [];
    for (const l of live) for (const [id, d] of docs) {
      const same = plain(l.base) === plain(d.base || d.name) && (!d.ilvl || d.ilvl === l.ilvl), found = alike(l.mods, d);
      const score = id === l.id ? 3 : same && found >= 0.6 ? 1 + found : d.result && (!d.base || same) && d.price?.amount === l.price.amount && d.price?.unit === l.price.unit && ms(l.first) > ms(d.first) - 108e5 ? 0.5 : 0;
      if (score) pairs.push([score, l, id]); }
    const byLive = new Map(), used = new Set();
    for (const [, l, id] of pairs.sort((a, b) => b[0] - a[0])) if (!byLive.has(l) && !used.has(id)) { byLive.set(l, id); used.add(id); }
    const out = live.map(l => { const id = byLive.get(l), d = items[id], mine = d && ms(d.marked) > read;
      return { id: id || l.id, liveId: l.id, name: d?.name && d.name !== l.base ? d.name : l.base, base: d?.name && d.name !== l.base ? l.base : "", ilvl: l.ilvl, stats: l.stats, mods: l.mods, first: l.first, live: l, doc: d,
        state: mine && d.state !== "waiting" && d.state !== "unseen" ? d.state : "listed", price: mine && d.price ? d.price : l.price, prices: mine && d.price && d.price.text !== l.price.text ? [...l.prices, { at: d.marked, text: d.price.text }] : l.prices, ended: d?.ended }; });
    const sold = [...(file?.sold || [])], taken = new Set();
    for (const [id, d] of docs) { if (used.has(id)) continue;
      const name = `${d.name || ""} ${d.base || ""}`.trim(), s = d.result ? null : sold.find(x => !taken.has(x.id) && ms(x.at) >= ms(d.first) - 864e5 && (x.item === name || (alike(x.mods, d) >= 0.7 && x.item.endsWith(plain(d.base || d.name)))));
      if (s) taken.add(s.id);
      out.push({ id, name: d.name || d.base, base: d.name ? d.base : "", ilvl: d.ilvl, mods: d.text ? mods(d.text) : d.mods || [], first: d.first, doc: d, prices: d.prices || [], price: s ? s.price : d.price, ended: s ? s.at : d.ended,
        state: s ? "sold" : ["making", "check", "listed", "unseen"].includes(d.state) ? d.state === "listed" && ms(d.marked) > read ? "listed" : "unseen" : d.state }); }
    for (const s of sold) if (!taken.has(s.id)) out.push({ id: s.id, name: s.item, base: "", mods: s.mods || [], prices: [], price: s.price, ended: s.at, state: "sold", only: true });
    for (const r of out) { const a = file?.advice?.[r.id] || file?.advice?.[r.liveId], since = ms(r.prices.at(-1)?.at);
      r.since = r.prices.at(-1)?.at || r.first;
      if (a && ms(a.at) >= ms(r.doc?.marked) && a.price.text !== r.price?.text) r.advice = a;
      else if (!a && r.state === "listed" && r.price && r.prices.length < 2 && since && Date.now() - since > 288e5) { const x = r.price.amount * 0.8, amount = x >= 5 ? Math.round(x) : r.price.unit === "divine" ? Math.round(x * 2) / 2 : Math.round(x);
        if (amount && amount < r.price.amount) r.advice = { price: { amount, unit: r.price.unit, text: `${amount} ${r.price.unit}` }, why: "up for over 8 hours and never cut: a fifth less" }; } }
    return out; }
  return { rows, mods, alike };
})();

function Listings({ $, esc, money, ago, when, level, tone, fold, copy, toast, draw, save, kind, rate, state }) {
  const drafts = {}, now = () => new Date().toISOString(); let editing = "";
  const UNITS = ["divine", "chaos", "exalted"], short = p => p ? `${+(+p.amount).toFixed(2)} ${p.unit === "divine" ? "div" : p.unit}` : "no price", worth = p => p?.amount ? p.amount * rate(p.unit) : 0;
  const rows = () => { const { file, items } = state(); return Market.rows(file, items); };
  const due = a => a && (!a.after || Date.parse(a.after) <= Date.now());
  const off = () => state().ready ? "" : "disabled";
  const button = (act, r, words, cls = "") => `<button class="btn ${cls}" data-sale="${act}" data-id="${esc(r.id)}" ${off()}>${words}</button>`;
  // The lines that say what the item is: skill levels, then what was locked in, then the best tiers.
  const rank = m => /to Level of/.test(m) ? 0 : /^F:/.test(m) ? 1 : 2 + +(/\{[PS](\d+)/.exec(m)?.[1] || 5) / 10;
  const bare = m => m.replace(/\s*\{[^}]*\}/g, "").replace(/^[A-Z]:/, "");
  function about(r) { const n = Object.fromEntries((r.stats || "").split(" ").map(x => x.split("="))), dps = Math.round((+n.pdps || 0) * 1.2 / (1 + (+n.quality || 0) / 100) + (+n.edps || 0));
    return [r.ilvl ? `Item level ${r.ilvl}` : "", dps ? `${dps} damage at 20% quality` : +n.es ? `${n.es} energy shield` : "", ...r.mods.filter(m => !/^[RI]:/.test(m)).sort((a, b) => rank(a) - rank(b)).slice(0, 3).map(bare)].filter(Boolean).map(esc).join(" · "); }
  const title = r => `<strong>${esc(r.name)}</strong>${r.base ? ` <span class="dim">${esc(r.base)}</span>` : ""}<br><small>${about(r)}</small>`;
  const form = (r, words) => { const d = drafts[r.id] || {}, u = d.unit || r.price?.unit || r.advice?.price.unit || "divine";
    return `<span class="row"><input class="few" inputmode="decimal" id="cp-p-${esc(r.id)}" data-draft="${esc(r.id)}" value="${esc(d.amount ?? "")}" placeholder="Price" aria-label="Price of ${esc(r.name)}" ${off()}><select id="cp-u-${esc(r.id)}" data-draft-unit="${esc(r.id)}" aria-label="Currency" ${off()}>${[...new Set([...UNITS, u])].map(x => `<option ${x === u ? "selected" : ""}>${esc(x)}</option>`).join("")}</select>${button("price", r, words, "main")}</span>`; };
  const told = r => !r.advice ? "" : due(r.advice) ? `<div class="row">${button("use", r, `Use ${esc(short(r.advice.price))}`, "main")}<small>${esc(r.advice.why)}</small></div>` : `<br><small>${esc(short(r.advice.price))} if it hasn’t sold by ${esc(when(r.advice.after))}</small>`;
  function listed(r) { return `<article class="sale ${due(r.advice) ? "up" : ""}"><div>${title(r)}<br><small>${r.since ? `At this price since ${esc(when(r.since))}` : ""}</small>${told(r)}</div><span class="num">${esc(short(r.price))}</span>
    <div class="row">${editing === r.id ? form(r, "Save") + button("down", r, "Taken down") + button("edit", r, "Close") : button("edit", r, "Change price") + button("sold", r, "Sold")}</div></article>`; }
  const wait = r => `<article class="sale"><div>${title(r)}${r.advice ? told(r) : "<br><small>No suggested price yet</small>"}</div><div class="row">${form(r, "List it")}${button("drop", r, "Remove")}</div></article>`;
  const rest = r => `<article class="sale"><div>${title(r)}</div><span class="num">${esc(short(r.price))}</span>${r.state === "unseen" ? `<div class="row">${button("back", r, "Still have it")}${button("sold", r, "Sold")}${button("drop", r, "Remove")}</div>` : ""}</article>`;

  function view() {
    const { file } = state(), all = rows(), of = s => all.filter(r => r.state === s), newest = (a, b) => (b.ended || b.first || "").localeCompare(a.ended || a.first || "");
    const on = of("listed").sort((a, b) => !!due(b.advice) - !!due(a.advice) || worth(b.price) - worth(a.price)), waiting = of("waiting").sort(newest), sold = of("sold").sort(newest), unseen = of("unseen").sort((a, b) => worth(b.price) - worth(a.price));
    const day = sold.filter(r => Date.now() - Date.parse(r.ended) < 864e5);
    const cut = on.filter(r => due(r.advice)), keep = on.filter(r => !due(r.advice)), sum = l => money(l.reduce((s, r) => s + worth(r.price), 0));
    return `<div class="top"><div class="figures card"><p><b>${on.length}</b> on sale</p><p><b>${sum(on)} div</b> asked</p><p><b>${sum(day)} div</b> sold in 24 hours</p><div class="row"><span class="chip ${file ? tone(level(file.read_at)) : ""}">${file ? `Checked ${ago(file.read_at)}` : "Not checked yet"}</span><button class="btn" data-sale="ask">Copy a request to check</button></div></div>
    <div class="paste"><label for="cp-paste">Add a finished item</label><textarea id="cp-paste" rows="2" placeholder="Hover the item in the game, press Ctrl+C, then paste it here" ${off()}>${esc(drafts.paste || "")}</textarea></div></div>
    <div class="cols"><div>${cut.length ? `<section class="card"><h2>To reprice (${cut.length})</h2><p class="dim">Change it in the game first, then press the button here.</p>${cut.map(listed).join("")}</section>` : ""}
    <section class="card"><h2>Waiting for a price (${waiting.length})</h2>${waiting.length ? waiting.map(wait).join("") + (waiting.some(r => !r.advice) ? '<div class="row"><button class="btn" data-sale="value">Copy a request to price these</button></div>' : "") : '<p class="dim">Nothing waiting. A pasted item without a price lands here.</p>'}</section></div>
    <div><section class="card"><h2>On sale (${keep.length}${cut.length ? " more" : ""})</h2>${keep.length ? keep.map(listed).join("") : `<p class="dim">Nothing${cut.length ? " else" : ""} on sale.</p>`}</section>
    ${unseen.length ? fold("unseen", `Not on sale at the last check (${unseen.length})`, `<p class="dim">These may have sold, or are still in your stash.</p>${unseen.map(rest).join("")}`) : ""}
    ${sold.length ? fold("sold", `Sold (${sold.length})`, sold.slice(0, 80).map(r => `<article class="sale"><div>${title(r)}<br><small>${r.ended ? esc(when(r.ended)) : ""}</small></div><span class="num">${esc(short(r.price))}</span></article>`).join("")) : ""}</div></div>`; }

  function mark(r, change, said) { const { items } = state(), before = items[r.id] ? structuredClone(items[r.id]) : null, at = now(), base = before || { name: r.live?.base || r.name, base: r.live?.base || r.base || "", text: "", cls: "", ilvl: r.ilvl || 0, mods: r.mods, first: r.first || at, count: 1, prices: r.prices, past: [] };
    delete drafts[r.id]; editing = "";
    save(r.id, { ...base, price: r.price || null, ...change, ...(change.price ? { prices: [...(r.prices || []), { at, text: change.price.text }] } : {}), seen: at, marked: at });
    toast(said, () => save(r.id, before || { ...base, price: r.price || null, state: r.live ? "listed" : "gone", marked: "" })); }
  function add(text) { const parts = text.replace(/\r\n/g, "\n").split(/^(?=Item Class:)/m).filter(t => /^Item Class:/.test(t)); if (!parts.length) return toast("That isn’t an item copied from the game. Hover it and press Ctrl+C.");
    let last = null, there = 0;
    for (const t of parts) { const { items } = state(), { key, ...item } = Listing.read(t), at = now(), old = rows().find(r => r.id === key), priced = item.price?.amount && item.price;
      if (old && (old.state === "waiting" || old.state === "listed") && !priced) { there++; continue; }
      if (!item.text) continue;
      const facts = { ...items[key], ...item, price: priced || null, state: priced ? "listed" : "waiting", first: at, seen: at, marked: at, count: 1, prices: priced ? [{ at, text: item.price.text }] : [], past: items[key]?.past || [] };
      last = [key, items[key] ? structuredClone(items[key]) : { ...facts, state: "gone" }, facts]; save(key, facts); }
    drafts.paste = ""; draw(); if ($("paste")) $("paste").value = "";
    if (!last) return toast(there ? "That one is already on the page." : "Nothing to add.");
    const [key, before, f] = last; parts.length > 1 ? toast(`${parts.length - there} items added`) : toast(`${f.name} ${f.state === "listed" ? `is on sale at ${short(f.price)}` : "is waiting for a price"}`, () => save(key, before)); }
  function result(c, { what, amount, unit }) { const at = now(), id = "r" + Date.now().toString(36), price = amount ? { amount: +amount, unit, text: `${amount} ${unit}` } : null;
    const doc = { name: c.name, base: c.buy?.[0]?.search?.item || "", ilvl: 0, text: "", cls: kind(c), mods: what ? [what] : [], craft: true, from: c.id, result: true, state: price ? "listed" : "waiting", price, first: at, seen: at, marked: at, count: 1, prices: price ? [{ at, text: price.text }] : [], past: [] };
    save(id, doc); toast(price ? `On your listings at ${short(price)}` : "On your listings, waiting for a price", () => save(id, { ...doc, state: "gone" })); }

  const on = el => {
  el.addEventListener("click", e => { const b = e.target.closest("[data-sale]"); if (!b) return; const act = b.dataset.sale, all = rows(), r = all.find(x => x.id === b.dataset.id);
    if (act === "ask") return copy("Please check my listings: read what is still for sale and what sold, and update the prices on the craft planner page.", "Copied. Paste it in the PoE2 project chat.");
    if (act === "value") return copy(`Please price the items waiting for a price on the craft planner page: ${all.filter(x => x.state === "waiting" && !x.advice).map(x => `${x.name} ${x.base}`.trim()).join("; ")}.`, "Copied. Paste it in the PoE2 project chat.");
    if (!r || !state().ready) return;
    if (act === "edit") { editing = editing === r.id ? "" : r.id; draw(); $("p-" + r.id)?.focus(); }
    if (act === "use") mark(r, { price: r.advice.price, state: "listed" }, `${r.name} is at ${short(r.advice.price)}`);
    if (act === "price") { const amount = +String($("p-" + r.id).value).replace(",", "."), unit = $("u-" + r.id).value; if (!(amount > 0)) { toast("Type a price first."); return $("p-" + r.id).focus(); }
      mark(r, { price: { amount, unit, text: `${amount} ${unit}` }, state: "listed" }, `${r.name} is at ${short({ amount, unit })}`); }
    if (act === "sold") mark(r, { state: "sold", ended: now() }, `${r.name} is marked sold`);
    if (act === "down") mark(r, { state: "waiting" }, `${r.name} is back with the items waiting for a price`);
    if (act === "back") mark(r, { state: "waiting" }, `${r.name} is waiting for a price`);
    if (act === "drop") mark(r, { state: "gone" }, `${r.name} is removed`); });
  el.addEventListener("input", e => { const t = e.target; if (t.dataset.draft) (drafts[t.dataset.draft] ||= {}).amount = t.value; if (t.dataset.draftUnit) (drafts[t.dataset.draftUnit] ||= {}).unit = t.value;
    if (t.id === "cp-paste") { drafts.paste = t.value; if (/^Item Class:/m.test(t.value) && /^Item Level:/m.test(t.value)) add(t.value); } });
  el.addEventListener("keydown", e => { if (e.key === "Enter" && e.target.dataset?.draft) document.querySelector(`[data-sale="price"][data-id="${CSS.escape(e.target.dataset.draft)}"]`)?.click(); });
  el.addEventListener("paste", e => { if (e.target.id !== "cp-paste") return; const t = e.clipboardData?.getData("text"); if (t) { e.preventDefault(); add(t); } }); };
  const due_now = all => all.filter(r => r.state === "waiting" || (r.state === "listed" && due(r.advice)));
  const search = () => rows().filter(r => r.state === "listed" || r.state === "waiting").map(r => ({ title: `${r.name} ${r.base}`.trim(), sub: r.state === "listed" ? `on sale at ${short(r.price)}` : "waiting for a price", parts: ["listings"] }));
  function home() { const { file } = state(), all = rows(), on = all.filter(r => r.state === "listed"), wait = all.filter(r => r.state === "waiting"), cut = on.filter(r => due(r.advice)), day = all.filter(r => r.state === "sold" && Date.now() - Date.parse(r.ended) < 864e5);
    return { title: `${on.length} on sale`, count: due_now(all).length, on: on.length, asked: on.reduce((s, r) => s + worth(r.price), 0), parts: ["listings"], lines: [cut.length ? `Reprice: ${cut.map(r => `${r.name} to ${short(r.advice.price)}`).join(", ")}` : "", wait.length ? `Waiting for a price: ${wait.map(r => r.name).join(", ")}` : "", `Sold in the last 24 hours: about ${money(day.reduce((s, r) => s + worth(r.price), 0))} div`, file && level(file.read_at) !== "fresh" ? `Last checked ${ago(file.read_at)}` : ""].filter(Boolean) }; }
  return { view, result, on, search, home };
}
if (typeof module !== "undefined") module.exports = { Market };
