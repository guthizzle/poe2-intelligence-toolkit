// The Crafts and Listings views of the owner's app. The app's shell mounts each with mount(el, ctx) and gets back { route, search, home }.
// Both share one state: what the crafts list says (plan, made), the last check of the listings (market) and the owner's own marks (mine, items).
const Views = globalThis.Views || (globalThis.Views = {});
(() => {
const $ = i => document.getElementById("cp-" + i), esc = t => String(t ?? "").replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const keep = { get(k) { try { return JSON.parse(localStorage.getItem("cp-" + k)); } catch { return null; } }, set(k, v) { try { localStorage.setItem("cp-" + k, JSON.stringify(v)); } catch {} } };
const LIST = "crafting/steps.json", MADE = "crafting/doc/page.json", SALES = "sales/my-listings/page.json";
let ctx = null, plan = null, made = { sold: {}, links: {}, kinds: {} }, mine = {}, items = {}, walks = {}, market = null, itemsReady = false, ready = false, db = null, problem = "", saveProblem = "", seen = keep.get("seen");
let settled = null, listing = "", lacking = "", more = false; // what the open view remembers
const filter = { q: "", kind: "", show: "now", sort: "rank", ...keep.get("filter") }, els = {}, open = {}; // open: the address of each view that was shown
const to = (...parts) => esc(ctx.href("crafts", ...parts));

// --- what the lists say ---
const number = t => typeof t === "number" ? t : +(/\d+/.exec(t || "") || [0])[0];
const firstNumber = c => number(c.amount) || 1;
const basis = c => { const n = c.buy?.[0]?.count; return typeof n === "number" ? n : firstNumber(c); }; // how many the written quantities are for
const craft = id => plan.crafts.find(c => c.id === id);
const nextRow = id => (plan.next || []).find(n => n.id === id);
const isOn = id => { const r = mine[id], n = nextRow(id); return !!(r?.on || (r?.again && Date.parse(r.again) <= Date.now()) || (n && !(r?.ended && Date.parse(r.ended) >= Date.parse(n.since)))); };
const target = c => mine[c.id]?.count || (isOn(c.id) && nextRow(c.id)?.count) || firstNumber(c);
const todo = () => { const order = (plan.next || []).map(n => n.id), at = c => order.includes(c.id) ? order.indexOf(c.id) : 1e3 + plan.crafts.indexOf(c);
  return plan.crafts.filter(c => isOn(c.id)).sort((a, b) => (mine[b.id]?.top || "").localeCompare(mine[a.id]?.top || "") || at(a) - at(b)); };
const hours = iso => (Date.now() - Date.parse(iso)) / 36e5;
const ago = iso => { const h = hours(iso); return h < 1 ? "under an hour ago" : h < 48 ? `${Math.floor(h)} h ago` : `${Math.floor(h / 24)} days ago`; };
const when = iso => new Date(iso).toLocaleString([], { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
const level = iso => !iso || isNaN(Date.parse(iso)) ? "stale" : hours(iso) >= (made.stale_hours || 24) ? "stale" : hours(iso) >= (made.old_hours || 12) ? "old" : "fresh";
const TONE = { stale: "hot", old: "warn", fresh: "" };
const flag = c => { if (c.status === "old") return '<span class="chip">Stopped</span>'; const l = level(c.priced_at), t = c.priced_at ? ago(c.priced_at) : "at an unknown time";
  return `<span class="chip ${TONE[l]}">${l === "stale" ? "Out of date: priced " : l === "old" ? "Getting old: priced " : "Priced "}${t}</span>`; };
const money = d => d >= 10 ? d.toFixed(0) : d >= 1 ? d.toFixed(1).replace(/\.0$/, "") : d >= 1e-4 ? String(+d.toPrecision(2)) : "0";
const most = d => { const top = d * (made.margin || 1.15), step = 10 ** (Math.floor(Math.log10(top)) - 1); return String(+(Math.ceil(+(top / step).toFixed(6)) * step).toFixed(4)); };
const link = (c, id) => { const r = [...(c.buy || []), ...(c.searches || [])].find(x => x.id === id), l = made.links[`${c.id}/${id}`];
  return r && l && l.for === JSON.stringify([r.search, r.most || ""]) && l.url.startsWith("https://") ? l : null; };
const a = (c, id, words, cls = "") => { const l = link(c, id); return l ? `<a class="${cls}" href="${esc(l.url)}" target="_blank" rel="noopener">${esc(words)}</a>` : `${esc(words)} <small>(link on its way)</small>`; };
const rich = (c, text) => { let out = "", at = 0; const re = /\*\*(.+?)\*\*|`(.+?)`|\{link:([\w-]+)\|([^}]+)\}|\{price:([^}]+)\}/g;
  for (const m of String(text ?? "").matchAll(re)) { out += esc(text.slice(at, m.index)); at = m.index + m[0].length;
    if (m[1]) out += `<strong>${esc(m[1])}</strong>`; else if (m[2]) out += `<code>${esc(m[2])}</code>`; else if (m[3]) out += a(c, m[3], m[4]);
    else { const p = m[5].split(" + ").map(n => made.sold[n.trim()]); out += p.every(x => x) ? money(p.reduce((x, y) => x + y)) + " div" : "an unknown price"; } }
  return out + esc(String(text ?? "").slice(at)); };
const bases = c => (c.buy || []).filter(b => b.count !== "instead");
const parts = c => (c.materials || []).filter(m => !m.if);
const scaled = (c, n) => typeof n === "number" ? Math.ceil(n * target(c) / basis(c)) : n;
const wanted = (c, key) => { const x = key[0] === "b" ? bases(c).find(b => "b:" + b.id === key) : parts(c).find(m => "m:" + m.name === key); return typeof x?.count === "number" ? scaled(c, x.count) : 1; };
const have = (c, key) => { const v = mine[c.id]?.got?.[key]; return v === true ? wanted(c, key) : +v || 0; }; // how many are bought; true, from before they were counted, is all of them
const got = (c, key) => have(c, key) >= wanted(c, key);
const unit = c => c.unit || (/\b(batch|tries)\b/.test(c.amount) ? "tries" : "made");
const need = c => [...bases(c).map(b => "b:" + b.id), ...parts(c).map(m => "m:" + m.name)];

// --- saving what is ticked ---
const waiting = {}, busy = {};
async function push(path) {
  if (busy[path]) return; busy[path] = true;
  while (waiting[path]) { const doc = waiting[path]; delete waiting[path];
    try { if (db) await db.doc(path).set(doc); else { keep.set("mine", mine); keep.set("items", items); keep.set("walks", walks); } saveProblem = ""; }
    catch { if (!waiting[path]) waiting[path] = doc; saveProblem = "Your last change isn’t saved yet."; draw(); break; } }
  busy[path] = false;
}
const put = (path, doc) => { waiting[path] = structuredClone(doc); push(path); draw(); };
function save(id, change) { if (!ready) return; mine[id] = { ...mine[id], ...change, at: new Date().toISOString() }; put("mine/" + id, mine[id]); }
function saveWalk(path, doc) { if (!ready) return draw(); walks[path.split("/")[1]] = doc; put(path, doc); }
function saveItem(id, doc) { if (!itemsReady) return; items[id] = doc; put("items/" + id, doc); }
// What a craft starts from when it comes onto the to-do: what was put off is still there, and a finished one left nothing.
const begin = c => mine[c.id]?.on ? {} : { on: true, count: target(c), made: mine[c.id]?.made || 0, got: mine[c.id]?.got || {}, ended: null, off: false, again: "" };
const putOff = c => !isOn(c.id) && (mine[c.id]?.off || (mine[c.id]?.ended && nextRow(c.id) && !mine[c.id].log?.length) || (mine[c.id]?.made || 0) > 0 || Object.values(mine[c.id]?.got || {}).some(Boolean));
// n of one thing bought: given to the crafts that want it in their order on the to-do.
function buy(ids, key, n) { const list = todo().filter(c => ids.includes(c.id)); if (!list.length) list.push(...ids.map(craft));
  for (const c of list) { const b = begin(c), w = wanted(c, key), now = Math.min(w, n); n -= now; save(c.id, { ...b, got: { ...(b.got || mine[c.id].got), [key]: now } }); } }
function recount(c, count) { const b = begin(c), was = b.got || mine[c.id].got || {}; save(c.id, { ...b, count, got: Object.fromEntries(Object.keys(was).map(k => [k, have(c, k)])) }); }

// --- views ---
function priceAlert(list) {
  const bad = list.filter(c => level(c.priced_at) === "stale"), old = list.filter(c => level(c.priced_at) === "old"); if (!bad.length && !old.length) return "";
  const names = l => l.map(c => `<a href="${to("recipe", c.id)}">${esc(c.name)}</a>`).join(", ");
  return `<div class="alert ${bad.length ? "" : "old"}">${bad.length ? `<p><strong>Out-of-date prices, don’t act on them:</strong> ${names(bad)}</p>` : ""}${old.length ? `<p><strong>Getting old, check before you start:</strong> ${names(old)}</p>` : ""}<button data-do="ask" data-ids="${esc([...bad, ...old].map(c => c.id).join(" "))}">Copy a request for new prices</button></div>`; }
function counter(c) { const n = mine[c.id]?.made || 0, t = target(c), off = ready ? "" : "disabled", id = esc(c.id), rounds = mine[c.id]?.rounds || 0;
  const plus = (by, label = "+", what = "more") => `<button data-do="${what}" data-by="${by}" data-id="${id}" aria-label="${by} more" ${off}>${label}</button>`;
  return `<span class="step"><button data-do="less" data-id="${id}" aria-label="One fewer" ${off}>−</button><input id="cp-made-${id}" data-made="${id}" inputmode="numeric" value="${n}" aria-label="How many so far" ${off}>${plus(1)}</span>${t >= 20 ? plus(10, "+10") : ""}<label>of <input class="few" id="cp-count-${id}" data-count="${id}" inputmode="numeric" value="${t}" aria-label="How many you want" ${off}> ${esc(unit(c))}</label>`
    + (c.rounds ? `<span class="${rounds >= c.rounds ? "over" : ""}">Rounds: ${rounds} of ${esc(c.rounds)} at most</span>${plus(1, "+1", "round")}${plus(10, "+10", "round")}` : ""); }
// Too few bases for sale: how many there were, then a smaller craft or a later try. What was short is saved for whoever writes the crafts.
const lacks = c => { const s = mine[c.id]?.short?.at(-1); return s && hours(s.at) < 24 ? `Only ${s.got} of ${s.wanted} bases for sale on ${esc(when(s.at))}.` : ""; };
const undone = (id, before) => save(id, { off: false, again: "", short: [], rounds: 0, ...(before || { on: false, ended: null, log: [] }) });
const LATER = 4; // hours until a craft without bases is offered again
const shortButton = c => bases(c).length ? `<button data-do="lacks" data-id="${esc(c.id)}" aria-expanded="${lacking === c.id}" ${ready ? "" : "disabled"}>Not enough bases</button>` : "";
const shortPanel = c => lacking !== c.id ? "" : `<div class="ask"><strong>How many did you get?</strong>${bases(c).map(b => `<p><label><input class="few" inputmode="numeric" id="cp-lack-${esc(b.id)}" value="${have(c, "b:" + b.id)}"> of ${wanted(c, "b:" + b.id)}: ${esc(b.name)}</label></p>`).join("")}${outs(c, "buy")}
  <div class="row"><button class="btn main" data-do="fewer" data-id="${esc(c.id)}">Make it with those</button><button data-do="later" data-id="${esc(c.id)}">Put off, offer it again in ${LATER} hours</button><button data-do="lacks" data-id="${esc(c.id)}">Close</button></div></div>`;
function short(c, later) { const got = bases(c).map(b => ({ b, key: "b:" + b.id, n: whole($("lack-" + b.id).value, 0) })), at = new Date().toISOString(), before = structuredClone(mine[c.id] || null), m = begin(c);
  const count = Math.min(target(c), ...got.map(({ b, n }) => typeof b.count === "number" ? Math.floor(n * basis(c) / b.count) : n ? target(c) : 0)), was = m.got || mine[c.id].got || {};
  if (!later && count < 1) return ctx.toast("That is too few to make one. Put it off instead.");
  const now = { ...m, got: { ...Object.fromEntries(Object.keys(was).map(k => [k, have(c, k)])), ...Object.fromEntries(got.map(({ key, n }) => [key, n])) },
    short: [...(mine[c.id]?.short || []), ...got.filter(({ key, n }) => n < wanted(c, key)).map(({ b, key, n }) => ({ at, base: b.id, got: n, wanted: wanted(c, key), most: b.most }))].slice(-20) };
  lacking = ""; settled = null; save(c.id, later ? { ...now, on: false, off: true, ended: at, top: "", again: new Date(Date.now() + LATER * 36e5).toISOString() } : { ...now, count });
  ctx.toast(later ? `${c.name} comes back in ${LATER} hours` : `${c.name}: now ${count} ${unit(c) === "tries" ? "tries" : "to make"}`, () => undone(c.id, before)); }
// Ways out of a craft: at a step (its number), while buying or while selling.
const outs = (c, at) => { const l = (c.outs || []).filter(o => o.at === at); return l.length ? `<ul class="outs">${l.map(o => `<li><strong>${rich(c, o.when.replace(/\.$/, ""))}.</strong> ${rich(c, o.do)}${o.worth ? ` <span class="chip">${esc(o.worth)}${o.sure === "seen" ? ", seen" : ", an estimate"}</span>` : ""}</li>`).join("")}</ul>` : ""; };
const priceOf = t => { const m = /^\s*(?:about |try )?(\d+(?:\.\d+)?)(?: (?:to|or) [\d.]+)?\s*(div|chaos)/i.exec(t || ""); return m ? { amount: +m[1], unit: m[2].toLowerCase() === "div" ? "divine" : "chaos" } : null; };
function resultPanel(c) { if (listing !== c.id) return ""; const at = c.prices ? c.prices.head.findIndex(h => /list at/i.test(h)) : -1;
  const rows = at < 0 ? [] : c.prices.rows.map(r => [r[0], priceOf(r[at])]);
  rows.push(...(c.outs || []).filter(o => typeof o.at === "number" && priceOf(o.worth)).map(o => [o.when.replace(/\*\*|\{link:[^|]*\||\}|\.$/g, ""), priceOf(o.worth)]));
  return `<div class="ask"><strong>What came out?</strong> <small>One press puts it on your listings at that price. You can change it there.</small><div class="row" style="margin-top:8px">${rows.map(([what, p]) => `<button data-do="result" data-id="${esc(c.id)}" data-what="${esc(what)}" data-amount="${p?.amount ?? ""}" data-unit="${p?.unit ?? ""}">${esc(what)}: ${p ? `${p.amount} ${p.unit === "divine" ? "div" : "chaos"}` : "price it later"}</button>`).join("")}<button data-do="result" data-id="${esc(c.id)}" data-what="" data-amount="" data-unit="">${rows.length ? "Something else" : "Add it, price it there"}</button><button data-do="results" data-id="${esc(c.id)}">Close</button></div>${rows.length ? "" : `<p>List at ${esc(c.list_at)}.</p>`}</div>`; }
const finish = c => { const n = mine[c.id]?.made || 0, all = n >= target(c), off = ready && n ? "" : "disabled";
  return `<button class="btn ${all ? "main" : ""}" data-do="results" data-id="${esc(c.id)}" aria-expanded="${listing === c.id}" ${ready && itemsReady ? "" : "disabled"}>List a result</button><button data-do="done" data-id="${esc(c.id)}" ${off} ${n ? "" : 'title="Nothing made yet"'}>Finish craft</button>`; };
const nowLine = c => { const keys = need(c), b = keys.filter(k => got(c, k)).length, m = mine[c.id]?.made || 0, t = target(c), tries = unit(c) !== "made";
  return c.status !== "make" ? `<strong>${c.status === "old" ? "This craft has stopped. " : "Wait: "}</strong>${rich(c, c.status === "old" ? c.why : c.wait_for)}` : b < keys.length && !m ? `<strong>Next: buy.</strong> ${b} of ${keys.length} things bought.`
    : m < t ? `<strong>Next: ${tries ? `${t - m} more tries` : `make ${t - m} more`}.</strong>${b < keys.length ? ` ${keys.length - b} things aren’t fully bought.` : ""}` : `<strong>${tries ? "All tries used. Next: list your hits" : "Next: list"}</strong> at ${esc(c.list_at)}.`; };
const putAway = c => `<button data-do="skip" data-id="${esc(c.id)}" ${ready ? "" : "disabled"}>Not now</button>`;
function job(c) { const m = mine[c.id]?.made || 0, t = target(c), note = nextRow(c.id)?.note;
  return `<article class="job card"><div class="row"><h2><a href="${to("recipe", c.id)}">Now: ${esc(c.name)}</a></h2>${flag(c)}</div>${c.check_first ? `<p class="alert old"><strong>Check first.</strong> ${rich(c, c.check_first)}</p>` : ""}<p>${nowLine(c)}</p>${lacks(c) ? `<p class="dim">${lacks(c)}</p>` : ""}${need(c).every(k => got(c, k)) ? "" : `<p>${maxes(c)}</p>`}${note ? `<p class="dim">${esc(note)}</p>` : ""}
  <div class="bar" role="img" aria-label="${m} of ${t} ${esc(unit(c))}"><i style="width:${Math.min(100, 100 * m / t)}%"></i></div>
  <div class="row">${counter(c)}</div><div class="row"><a class="btn ${m < t ? "main" : ""}" href="${to("recipe", c.id)}">Open recipe</a>${walkLinks(c)}${finish(c)}${shortButton(c)}${putAway(c)}</div>${shortPanel(c)}${resultPanel(c)}<p><small>${amounts(c)}</small></p></article>`; }
const maxes = c => bases(c).map(b => `${esc(b.name)}: <strong class="max">max ${esc(b.most)}${b.count === 1 ? "" : " each"}</strong>`).join("<br>");
const amounts = c => `Cost of ${esc(c.amount)}: ${esc(c.spend || "")}.`;
function mini(c) { const m = mine[c.id]?.made || 0, b = need(c).filter(k => have(c, k)).length, note = nextRow(c.id)?.note;
  const pay = [...new Set(bases(c).map(b => b.most))], at = [m ? `${m} of ${target(c)} ${esc(unit(c))}` : `${target(c)} to do`, !m && b ? "buying started" : "", pay.length === 1 ? `<strong class="max">max ${esc(pay[0])} a base</strong>` : "", c.spend ? `spend ${esc(c.spend)}` : "", lacks(c).slice(0, -1), note ? esc(note) : ""].filter(Boolean).join(". ");
  return `<article class="mini"><div><b><a href="${to("recipe", c.id)}">${esc(c.name)}</a></b> ${c.status !== "make" || level(c.priced_at) !== "fresh" ? flag(c) : ""}<br><small>${at}</small></div><div class="row"><button data-do="first" data-id="${esc(c.id)}" ${ready ? "" : "disabled"}>Do this first</button><a class="btn" href="${to("recipe", c.id)}">Recipe</a>${putAway(c)}</div></article>`; }
const ends = (ids, key, n, total, name) => total > 1 ? `<label class="nb"><input inputmode="numeric" id="cp-h-${esc(ids.join("_") + key).replace(/[^\w-]/g, "_")}" data-have="${esc(key)}" data-ids="${esc(ids.join(" "))}" value="${n}" aria-label="Bought so far: ${esc(name)}" ${ready ? "" : "disabled"}> of ${total}</label>` : `<span class="num">× ${total}</span>`;
const tickRow = (ids, key, name, n, total, what, button) => `<li><input type="checkbox" id="cp-t-${esc(ids.join("_") + key).replace(/[^\w-]/g, "_")}" data-tick="${esc(key)}" data-ids="${esc(ids.join(" "))}" ${n >= total ? "checked" : ""} ${ready ? "" : "disabled"} aria-label="Bought: ${esc(name)}"><div class="${n >= total ? "got" : ""}"><div class="what">${what}</div><div class="end">${button}${ends(ids, key, n, total, name)}</div></div></li>`;
const plainRow = (what, button, n) => `<li class="no"><div><div class="what">${what}</div><div class="end">${button}<span class="num">${n}</span></div></div></li>`;
const baseRow = (c, b, tickable, inJob) => { const url = link(c, b.id), what = `<strong>${esc(b.name)}</strong>${url ? "" : " <small>(link on its way)</small>"}<br><small>${inJob ? "" : esc(c.name)}</small>`, button = `<strong class="max">Max ${esc(b.most)}${b.count === 1 ? "" : " each"}</strong>${url ? a(c, b.id, "Search", "btn") : ""}`, key = "b:" + b.id;
  return tickable ? tickRow([c.id], key, b.name, have(c, key), wanted(c, key), what, button) : plainRow(what, button, typeof b.count === "number" ? "× " + scaled(c, b.count) : `<small>${esc(b.count)}</small>`); };
const cap = (name, n) => { const d = made.sold[name]; if (!d) return "Price on its way"; const top = +most(d); return (top < 0.1 ? `1 div should buy at least ${Math.ceil(+(1 / top).toFixed(6))}` : `Pay ${top} div each at most`) + (n > 1 ? `, about ${money(d * n)} div for ${n}` : ""); };
const matWhat = (name, n, more) => `<strong>${esc(name)}</strong><br><small>${cap(name, n)}${more}</small>`;
const copyName = name => `<button data-do="copy" data-text="${esc(name)}" aria-label="Copy the name ${esc(name)}">Copy</button>`;
const feedLine = () => made.sold_at ? `<p><span class="chip ${TONE[level(made.sold_at)]}">Exchange prices ${level(made.sold_at) === "stale" ? "out of date: " : ""}${ago(made.sold_at)}</span></p>` : "";
function shopping(all) {
  const only = keep.get("shop") !== "all" || all.length < 2, list = only ? all.slice(0, 1) : all, rows = new Map(); let left = 0, unknown = 0;
  for (const c of list) for (const m of parts(c)) { const r = rows.get(m.name) || { n: 0, have: 0, ids: [], who: [] }; r.n += wanted(c, "m:" + m.name); r.have += Math.min(have(c, "m:" + m.name), wanted(c, "m:" + m.name)); r.ids.push(c.id); r.who.push(c.name); rows.set(m.name, r); }
  for (const [name, r] of rows) made.sold[name] ? left += (r.n - r.have) * made.sold[name] : r.n > r.have && unknown++;
  // What is bought goes down the next time the view is opened, not under the pointer.
  if (ready) settled ||= new Set([...list.flatMap(c => bases(c).filter(b => got(c, "b:" + b.id)).map(b => `${c.id}/${b.id}`)), ...[...rows].filter(([, r]) => r.have >= r.n).map(([name]) => name)]);
  const last = k => settled?.has(k) ? 1 : 0, b = list.flatMap(c => bases(c).map(x => [c, x])).sort((x, y) => last(`${x[0].id}/${x[1].id}`) - last(`${y[0].id}/${y[1].id}`));
  return `<h2 id="cp-shopping">Shopping list</h2>${all.length > 1 ? `<div class="seg" role="group" aria-label="Shop for"><button data-do="shop" data-text="first" aria-pressed="${only}">First craft</button><button data-do="shop" data-text="all" aria-pressed="${!only}">All ${all.length} crafts</button></div>` : ""}
  ${only ? `<p class="dim">For ${esc(list[0].name)}</p>${outs(list[0], "buy")}` : ""}<p>Materials still to buy: <strong>about ${money(left)} div</strong>${unknown ? `, and ${unknown} without a price` : ""}. Bases come on top.</p>
  <h3>Trade site</h3><ul class="ticks">${b.map(([c, x]) => baseRow(c, x, true, only)).join("")}</ul>
  <h3>Currency Exchange</h3>${feedLine()}<ul class="ticks">${[...rows].sort((x, y) => last(x[0]) - last(y[0])).map(([name, r]) => tickRow(r.ids, "m:" + name, name, r.have, r.n, matWhat(name, r.n - r.have, only ? "" : ". For " + esc(r.who.join(", "))), copyName(name))).join("")}</ul>`; }
const fold = (id, title, body) => `<details id="cp-${id}" ${keep.get("open-" + id) ? "open" : ""}><summary>${title}</summary>${body}</details>`;
function done() {
  const log = Object.entries(mine).flatMap(([id, r]) => (r.log || []).map(l => ({ id, ...l }))).sort((x, y) => y.at.localeCompare(x.at)); if (!log.length) return "";
  return `${fold("done", `Done (${log.length})`, `<ul class="ticks">${log.slice(0, 60).map(l => `<li class="no"><div><div class="what">${craft(l.id) ? `<a href="${to("recipe", l.id)}">${esc(l.name)}</a>` : esc(l.name)}<br><small>${esc(when(l.at))}</small></div><span class="num">${esc(l.made)} ${esc(l.unit || "made")}</span></div></li>`).join("")}</ul>`)}`; }
function todoView() { const list = todo(), off = plan.crafts.filter(putOff), rules = (plan.top || []).map(t => `<li>${rich({ id: "" }, t)}</li>`).join("");
  const rest = `${list.length > 1 ? `<section class="card"><h2>After that</h2>${list.slice(1).map(mini).join("")}</section>` : ""}${rules ? fold("rules", "Rules for this round", `<ul>${rules}</ul>`) : ""}
  ${off.length ? fold("off", `Put off (${off.length})`, off.map(c => `<div class="mini"><div><b><a href="${to("recipe", c.id)}">${esc(c.name)}</a></b><br><small>${mine[c.id].made || 0} of ${target(c)} ${esc(unit(c))}. ${lacks(c)}${mine[c.id].again ? ` Comes back ${esc(when(mine[c.id].again))}.` : ""}</small></div><button data-do="add" data-id="${esc(c.id)}">Put back</button></div>`).join("")) : ""}${done()}`;
  return list.length ? `${priceAlert(list.filter(c => c.status !== "old"))}<div class="cols todo"><div class="now">${job(list[0])}</div><section class="side card">${shopping(list)}</section><div class="rest">${rest}</div></div>`
    : !plan.crafts.length ? `<p class="empty">No crafts yet. They show here once <code>crafting/steps.json</code> lists some. Meanwhile, <a href="${to("sim")}">practise one in the simulator</a>.</p>` : `<p class="empty">Nothing to make right now. Pick one from <a href="${to("recipes")}">the recipes</a>, or wait for the next craft to land here.</p>${rest}`; }
function recipesView() {
  const q = filter.q.trim().toLowerCase().split(/\s+/), { kind, show, sort } = filter;
  const hit = plan.crafts.filter(c => { const hay = JSON.stringify([c.name, made.kinds[c.id], c.summary, c.why, (c.buy || []).map(b => b.name), (c.materials || []).map(m => m.name)]).toLowerCase();
    return q.every(w => hay.includes(w)) && (!kind || made.kinds[c.id] === kind) && (show === "all" || (show === "now" ? c.status !== "old" : show === "stale" ? c.status !== "old" && level(c.priced_at) !== "fresh" : c.status === show)); });
  if (sort === "name") hit.sort((x, y) => x.name.localeCompare(y.name)); if (sort === "age") hit.sort((x, y) => (y.priced_at || "").localeCompare(x.priced_at || ""));
  return `<p class="dim">${hit.length} of ${plan.crafts.length} recipes</p>` + hit.map(c => `<div class="rec"><div><b><a href="${to("recipe", c.id)}">${esc(c.name)}</a></b> ${isNew(c) ? '<span class="chip go">New</span>' : ""} ${c.status === "wait" ? '<span class="chip warn">Wait</span>' : ""}<br><small>${esc(made.kinds[c.id] || "")}</small></div>
  <div>${c.list_at ? `<small>List at</small> ${esc(c.list_at)}` : `<small>${esc(c.why)}</small>`}</div><div>${flag(c)}</div><div>${c.status === "old" ? "" : pick(c)}</div></div>`).join(""); }
const isNew = c => Array.isArray(seen) && !seen.includes(c.id);
const pick = c => isOn(c.id) ? `<button data-do="skip" data-id="${esc(c.id)}" ${ready ? "" : "disabled"}>Not now</button>` : `<button class="btn main" data-do="add" data-id="${esc(c.id)}" ${ready ? "" : "disabled"}>${putOff(c) ? "Put back" : "Add to to-do"}</button>`;
const grid = (c, t) => `<div class="scroll"><table><thead><tr>${t.head.map(h => `<th>${esc(h)}</th>`).join("")}</tr></thead><tbody>${t.rows.map(r => `<tr>${r.map(x => `<td${x.length < 13 ? ' class="nb"' : ""}>${rich(c, x)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
function craftView(id) {
  const c = craft(id); if (!c && sim.guide(id)) return page(null, id, { head: `<h2 class="name">${esc(sim.guide(id).name || id)}</h2><p class="lead">${esc(sim.guide(id).goal || "")}</p>`, actions: `<div class="row">${walkLinks({ id })}</div>`, buy: "", sell: () => "", notes: "" });
  if (!c) return `<h2>That recipe isn’t here</h2><p><a href="${to("recipes")}">See all recipes</a></p>`;
  const on = isOn(id), l = level(c.priced_at), t = target(c);
  if (c.status === "old") return `<h2 class="name">${esc(c.name)}</h2>${flag(c)}<p><strong>Why it stopped.</strong> ${rich(c, c.why)}</p>${c.back ? `<p><strong>What would bring it back.</strong> ${rich(c, c.back)}</p>` : ""}${c.steps ? `<h3>Old steps</h3><ol>${c.steps.map(s => `<li>${rich(c, s)}</li>`).join("")}</ol>` : ""}`;
  const cost = parts(c).reduce((s, m) => s + scaled(c, m.count) * (made.sold[m.name] || 0), 0);
  return page(c, id, { head: `<h2 class="name">${esc(c.name)}</h2>${l === "fresh" ? "" : priceAlert([c])}${c.status === "wait" ? `<div class="alert old"><strong>Wait.</strong> ${rich(c, c.wait_for)}</div>` : ""}${c.check_first ? `<p class="alert old"><strong>Check first.</strong> ${rich(c, c.check_first)}</p>` : ""}`,
    about: `<p>${rich(c, c.summary)}</p><p>${rich(c, c.proof)}</p><p class="dim">Written when the craft was added or last priced. The figures above are worked out fresh from the steps.</p>`, actions: `<div class="row">${walkLinks(c)}${on ? finish(c) + shortButton(c) : ""}${pick(c)}</div>${on ? `<div class="row">${counter(c)}</div>${shortPanel(c)}${resultPanel(c)}` : ""}<p>${flag(c)}</p>`,
    buy: `<section class="side card"><h2>Buy for ${t}</h2>${outs(c, "buy")}<ul class="ticks">${(c.buy || []).map(b => baseRow(c, b, on && b.count !== "instead", true)).join("")}</ul>
  ${(c.buy || []).map(b => `${b.note ? `<p>${rich(c, b.note)}</p>` : ""}${link(c, b.id) ? `<details><summary>What the search for ${esc(b.name)} asks for</summary><p class="dim">${esc(link(c, b.id).asks)}.</p></details>` : ""}`).join("")}
  ${(c.materials || []).length ? `<h3>Currency Exchange</h3>${feedLine()}<ul class="ticks">${c.materials.map(m => { const n = scaled(c, m.count), key = "m:" + m.name, ticked = on && !m.if, what = matWhat(m.name, ticked ? n - have(c, key) : n, m.if ? ". " + esc(m.if) : ""); return ticked ? tickRow([id], key, m.name, have(c, key), n, what, copyName(m.name)) : plainRow(what, copyName(m.name), "× " + n); }).join("")}</ul><p>Together about <strong>${money(cost)} div</strong>${c.materials.some(m => m.if) ? ", without the “only” rows" : ""}.${c.gold ? ` Gold: ${esc(c.gold)}.` : ""}</p>` : ""}</section>`,
    notes: `<section class="make card"><h2>Rules</h2><p><strong>Stop</strong> ${rich(c, c.stop)}</p>${(c.notes || []).map(n => `<p>${rich(c, n)}</p>`).join("")}${(c.tables || []).map(x => `<h3>${esc(x.title)}</h3>${grid(c, x)}`).join("")}</section>`,
    sell: s => `<section class="sell card"><h2>Sell</h2><p>${rich(c, c.sell)}</p>${c.prices ? grid(c, s?.rows ? played(c.prices, s) : c.prices) : ""}${s?.rows ? '<p class="dim">The share is of the simulated crafts. The prices are what others ask, so expect to sell for less.</p>' : ""}${outs(c, "sell")}${(c.searches || []).length ? `<p class="row">${c.searches.map(x => a(c, x.id, x.name || "Finished ones for sale", "btn")).join("")}</p>` : ""}</section>` }); }
// The price table with the share of simulated crafts in each row, instead of the chances written down when the craft was made.
function played(t, s) { const at = t.head.findIndex(h => /list at/i.test(h)), first = r => +(/^\D{0,12}?([\d,]{3,6})\b/.exec(r[0])?.[1] || "").replace(/,/g, "");
  return { head: [t.head[0], t.head[at], "Share"], rows: t.rows.map(r => { const x = /^below/i.test(r[0]) ? s.none : s.rows.find(([a]) => a === first(r))?.[2]; return [r[0], r[at], x == null ? "" : x < 0.005 ? "under 1%" : `${Math.round(100 * x)}%`]; }) }; }
const page = (...x) => recipe.page(...x);

const TABS = [["To do", []], ["Recipes", ["recipes"]], ["Simulator", ["sim"]]], SIM = ["sim", "walk", "bench", "own"]; // SIM: the addresses the simulator draws
const tabs = at => `<nav class="tabs" aria-label="Crafts">${TABS.map(([name, parts]) => `<a href="${to(...parts)}" ${(parts[0] || "") === (SIM.includes(at) ? "sim" : at) ? 'aria-current="page"' : ""}>${name}${name === "To do" && plan ? ` (${todo().length})` : ""}</a>`).join("")}</nav>`;
const choice = (id, label, rows) => `<select id="cp-${id}" data-filter="${id}" aria-label="${label}">${rows.map(([v, t]) => `<option value="${esc(v)}" ${filter[id] === v ? "selected" : ""}>${esc(t)}</option>`).join("")}</select>`;
const finder = () => `<div class="tools ${more ? "open" : ""}"><input id="cp-q" data-filter="q" type="search" value="${esc(filter.q)}" placeholder="Search name, base or material" aria-label="Search recipes"><button class="btn" id="cp-more" data-do="more-filters" aria-expanded="${more}">Filter</button>
  ${choice("kind", "Item type", [["", "Every item type"], ...[...new Set(Object.values(made.kinds))].sort().map(k => [k, k])])}${choice("show", "Which recipes", [["now", "To make or waiting"], ["make", "To make"], ["stale", "Old prices"], ["old", "Stopped"], ["all", "All"]])}${choice("sort", "Order", [["rank", "Best first"], ["age", "Newest prices first"], ["name", "By name"]])}</div>`;
const note = () => { const lines = [problem, saveProblem].filter(Boolean); return `<div role="status" class="note">${lines.length ? `<div class="alert old">${lines.map(l => `<p>${esc(l)}</p>`).join("")}<button class="btn" data-do="again">Try again</button></div>` : ""}</div>`; };
const skeleton = '<div class="skeleton" style="height:180px"></div>';

function crafts() { const [at = "", id] = open.crafts;
  if (at === "recipe") return plan ? craftView(id) : skeleton;
  if (SIM.includes(at)) return tabs(at) + sim.view(open.crafts);
  return tabs(at) + (!plan ? skeleton : at === "recipes" ? finder() + `<div id="cp-found">${recipesView()}</div>` : todoView()); }
function draw() {
  for (const [name, html] of [["crafts", crafts], ["listings", () => sales.view(open.listings)]]) { const el = els[name]; if (!el || !open[name]) continue;
    const f = el.contains(document.activeElement) ? document.activeElement : null, id = f?.id, text = f?.value, at = f?.selectionStart;
    el.innerHTML = note() + html();
    const again = id && document.getElementById(id); // what is being typed stays, with its focus
    if (again) { if (again.matches("[inputmode], textarea, input[type=search]")) { again.value = text; } again.focus({ preventScroll: true }); try { again.setSelectionRange(at, at); } catch {} } }
  ctx.changed?.(); }

// --- reading and saving ---
async function load() {
  const get = async (path, use) => { try { use(await ctx.read(path)); return ""; } catch (e) { return e?.code || e?.name || "unknown"; } };
  let list = await get(LIST, take.plan), links = await get(MADE, take.made); await get(SALES, take.market); await sim.load();
  if (list === "not_found" && links === list && sim.here()) { plan = { crafts: [], next: [] }; list = links = ""; } // a copy of the toolkit without crafts of its own
  told(list, links); if (els.crafts?.offsetParent && open.crafts?.[0] === "recipe") ctx.title(nameFor(open.crafts[1])); draw(); }
const take = { plan: d => { if (!Array.isArray(d?.crafts)) throw { code: "changed" }; plan = d; if (!Array.isArray(seen)) keep.set("seen", seen = d.crafts.map(c => c.id)); }, made: d => { if (d?.links) made = d; }, market: d => { market = d; } };
let said = "", reported = "";
function told(list, links) { const at = keep.get("lists")?.at;
  if (list) problem = `${list === "not_granted" ? "The app isn’t allowed to read your crafts yet." : "Your crafts couldn’t be read just now."}${plan && at ? ` You’re looking at the copy from ${when(at)}.` : ""}`;
  else { problem = links ? "The trade links couldn’t be read just now." : ""; keep.set("lists", { plan, made, market, at: new Date().toISOString() }); }
  said = list ? `not read: ${list}` : `read ${plan.crafts.length} crafts, ${Object.keys(made.links).length} links, ${market?.items?.length ?? "no"} listings`; report(); }
// The last reading, saved so that an agent can see whether the view works for the owner.
const report = () => { if (!db || !said || reported === said) return; reported = said; db.doc("status/last").set({ said, at: new Date().toISOString() }).catch(() => {}); };
async function store() {
  const slow = setTimeout(() => { if (!ready) { saveProblem = "Your ticks are slow to load. You can read everything meanwhile."; draw(); } }, 10000);
  db = await Promise.resolve(ctx.db).catch(() => null);
  if (!db) { clearTimeout(slow); mine = keep.get("mine") || {}; items = keep.get("items") || {}; walks = keep.get("walks") || {}; ready = itemsReady = true; saveProblem = "Ticks are kept on this device only: the shared store isn’t available here."; return draw(); }
  report();
  const follow = (name, was, use, failed) => db.collection(name).onSnapshot(s => { if (s.metadata?.fromCache && !was().ready) return;
    const now = {}; for (const d of s.docs) now[d.id] = d.data(); const mineNow = was().rows; for (const id in mineNow) if (busy[`${name}/${id}`] || waiting[`${name}/${id}`]) now[id] = mineNow[id]; use(now); draw(); }, failed);
  follow("mine", () => ({ rows: mine, ready }), now => { clearTimeout(slow); mine = now; if (!ready) saveProblem = ""; ready = true; }, () => { clearTimeout(slow); saveProblem = "Your ticks couldn’t be read."; draw(); });
  follow("items", () => ({ rows: items, ready: itemsReady }), now => { items = now; itemsReady = true; }, () => { saveProblem = "Your listings’ marks couldn’t be read."; draw(); });
  follow("walks", () => ({ rows: walks, ready: true }), now => { walks = now; }, () => {}); }

// --- what is pressed ---
const whole = (v, low) => Math.max(low, Math.min(9999, Math.floor(+v) || low));
function press(e) {
  const b = e.target.closest("[data-do]"); if (!b) return; const { do: act, id, ids, text, by } = b.dataset, c = plan && id && craft(id);
  if (act === "again") { load(); Object.keys(waiting).forEach(push); }
  if (act === "more-filters") { more = !more; draw(); }
  if (act === "shop") { keep.set("shop", text); settled = null; draw(); }
  if (act === "results") { listing = listing === id ? "" : id; draw(); }
  if (act === "result" && c && itemsReady) { sales.result(c, b.dataset); listing = ""; draw(); }
  if (act === "copy") ctx.copy(text, `Copied “${text}”`);
  if (act === "ask") ctx.copy(`Please read new sale prices for these crafts and update the list: ${ids.split(" ").map(i => craft(i)).map(x => `${x.name} (priced ${x.priced_at ? when(x.priced_at) : "at an unknown time"})`).join("; ")}.`, "Copied. Paste it in the PoE2 project chat.");
  if (!c || !ready) return;
  if (act === "lacks") { lacking = lacking === id ? "" : id; draw(); $("lack-" + bases(c)[0]?.id)?.focus(); }
  if (act === "fewer" || act === "later") short(c, act === "later");
  const m = begin(c), so = mine[id]?.made || 0;
  if (act === "more" || act === "less") save(id, { ...m, made: Math.max(0, so + (act === "more" ? +by : -1)) });
  if (act === "round") save(id, { ...m, rounds: (mine[id]?.rounds || 0) + +by });
  if (act === "add") { save(id, putOff(c) ? m : { on: true, count: firstNumber(c), made: 0, rounds: 0, got: {}, ended: null, off: false, again: "" }); ctx.toast(`${c.name} is on your to-do list`); }
  if (act === "first") { settled = null; save(id, { ...m, top: new Date().toISOString() }); els.crafts.scrollIntoView(); }
  if (act === "skip" || (act === "done" && so)) { const before = structuredClone(mine[id] || null), now = new Date().toISOString(); settled = null; listing = "";
    save(id, act === "skip" ? { ...m, on: false, off: true, again: "", ended: now, top: "" } : { on: false, off: false, again: "", ended: now, top: "", made: 0, rounds: 0, got: {}, count: 0, log: [...(mine[id]?.log || []), { at: now, name: c.name, made: so, unit: unit(c) }].slice(-50) });
    ctx.toast(`${c.name} ${act === "done" ? "is done" : "is put off"}`, () => undone(id, before)); }
}
function change(e) { const t = e.target;
  if (t.dataset.tick) buy(t.dataset.ids.split(" "), t.dataset.tick, t.checked ? Infinity : 0);
  if (t.dataset.have) buy(t.dataset.ids.split(" "), t.dataset.have, t.value = whole(t.value, 0));
  if (t.dataset.made) { const c = craft(t.dataset.made), v = whole(t.value, 0); t.value = v; save(c.id, { ...begin(c), made: v }); }
  if (t.dataset.count) { const c = craft(t.dataset.count), v = whole(t.value, 1); t.value = v; recount(c, v); } }

const sales = Listings({ $, esc, money, ago, when, level, tone: l => TONE[l], draw, to: (...parts) => esc(ctx.href("listings", ...parts)), copy: (...x) => ctx.copy(...x), toast: (...x) => ctx.toast(...x), save: saveItem, kind: c => made.kinds[c.id] || "", rate: u => u === "divine" ? 1 : made.sold[{ chaos: "Chaos Orb", exalted: "Exalted Orb" }[u]] || 0, state: () => ({ file: market, items, ready: itemsReady }) });

const sim = Simulator({ $, esc, money, when, read: p => ctx.read(p), to, go: (...parts) => ctx.go("crafts", ...parts), copy: (...x) => ctx.copy(...x), toast: (...x) => ctx.toast(...x), draw, put: saveWalk, keep, name: t => { if (els.crafts?.offsetParent && SIM.includes(open.crafts?.[0])) ctx.title(t); }, price: n => made.sold[n] ?? null, craft: id => plan?.crafts.find(c => c.id === id), plan: () => plan, walks: () => walks, ready: () => ready });
const recipe = Recipe({ esc, money, rich, outs, parts, copyName, draw: () => { if (open.crafts?.[0] === "recipe") draw(); }, kit: { parts: sim.parts, words: sim.words, pct: sim.pct, tag: sim.tag, price: sim.cost, to } });
const nameFor = id => plan && craft(id)?.name || sim.guide(id)?.name || "Recipe";
const walkLinks = c => !sim.guide(c.id) ? "" : `<a class="btn main" href="${to("walk", c.id, "real")}">Walk me through it</a><a class="btn" href="${to("walk", c.id, "practice")}">Practice</a>`;

// --- what the shell calls ---
function start(shell) { if (ctx) return; ctx = shell; const old = keep.get("lists"); if (old?.plan) { plan = old.plan; made = old.made; market = old.market || null; }
  load(); store(); for (const [path, use] of [[LIST, take.plan], [MADE, take.made], [SALES, take.market]]) ctx.watch(path, d => { try { use(d); draw(); } catch {} })?.catch?.(() => {}); }
const plain = html => { const d = document.createElement("template"); d.innerHTML = html.replace(/<br>/g, " "); return d.content.textContent.trim(); };
function view(name, { route, search, home, on }) { return { mount(el, shell) { start(shell); els[name] = el; el.classList.add(name); on(el);
    el.addEventListener("keydown", e => { if (e.key === "Enter" && e.target.matches("[inputmode]") && !e.target.dataset.draft) e.target.blur(); });
    el.addEventListener("toggle", e => { if (e.target.id) keep.set("open-" + e.target.id.slice(3), e.target.open); }, true);
    return { route(parts = []) { open[name] = parts[0] === name ? parts.slice(1) : [...parts]; route(open[name]); draw(); }, search, home }; } }; }

Views.crafts = view("crafts", {
  on(el) { sim.on(el); recipe.on(el); el.addEventListener("click", press); el.addEventListener("change", change);
    el.addEventListener("input", e => { const k = e.target.dataset.filter; if (!k) return; filter[k] = e.target.value; keep.set("filter", { ...filter, q: "" }); $("found").innerHTML = recipesView(); }); },
  route([at, id, ...rest]) { settled = null; if (SIM.includes(at)) { sim.enter([at, id, ...rest]); return ctx.title(sim.title([at, id])); } listing = lacking = ""; if (at === "recipe" && Array.isArray(seen) && !seen.includes(id)) keep.set("seen", seen = [...seen, id]); ctx.title(at === "recipe" ? nameFor(id) : at === "recipes" ? "Recipes" : "To do"); },
  search: () => plan ? plan.crafts.filter(c => c.status !== "old").map(c => ({ title: c.name, sub: [made.kinds[c.id], c.list_at && `list at ${c.list_at}`].filter(Boolean).join(", "), parts: ["crafts", "recipe", c.id] })).concat(sim.search()) : [],
  home() { const list = plan ? todo() : [], c = list[0], old = list.filter(x => x.status !== "old" && level(x.priced_at) !== "fresh");
    return { title: c ? c.name : "Nothing to craft", count: list.length, ids: list.map(x => x.id), parts: ["crafts"], lines: !plan ? ["Opening your crafts…"] : [c ? plain(nowLine(c)) : "Pick one from the recipes.", list.length > 1 ? `Then: ${list.slice(1, 3).map(x => x.name).join(", ")}` : "", old.length ? `Needs a new price: ${old.map(x => x.name).join(", ")}` : ""].filter(Boolean) }; } });
Views.listings = view("listings", { on: el => sales.on(el), route: ([at]) => ctx.title(at === "history" ? "History" : "Listings"), search: () => sales.search(), home: () => sales.home() });
})();
