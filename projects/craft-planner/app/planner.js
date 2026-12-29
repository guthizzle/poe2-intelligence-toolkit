// The Crafts and Listings views of the owner's app. The app's shell mounts each with mount(el, ctx) and gets back { route, search, home }.
// Both share one state: what the crafts list says (plan, made), the last check of the listings (market) and the owner's own marks (mine, items).
const Views = globalThis.Views || (globalThis.Views = {});
(() => {
const $ = i => document.getElementById("cp-" + i), esc = t => String(t ?? "").replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const keep = { get(k) { try { return JSON.parse(localStorage.getItem("cp-" + k)); } catch { return null; } }, set(k, v) { try { localStorage.setItem("cp-" + k, JSON.stringify(v)); } catch {} } };
const LIST = "crafting/steps.json", MADE = "crafting/doc/page.json", SALES = "sales/my-listings/page.json";
let ctx = null, plan = null, made = { sold: {}, links: {}, kinds: {} }, mine = {}, items = {}, walks = {}, market = null, itemsReady = false, ready = false, walksReady = false, late = false, asked = false, db = null, problem = "", saveProblem = "", seen = keep.get("seen");
let settled = null, listing = "", lacking = "", menu = "", jump = "", more = false, buying = null; // what the open view remembers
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

const worthOf = t => { const m = /([\d.]+)\s*(div|chaos|exalt)/i.exec(t || ""); return m ? +m[1] * (/^d/i.test(m[2]) ? 1 : made.sold[/^c/i.test(m[2]) ? "Chaos Orb" : "Exalted Orb"] || 0) : 0; };
const lack = (c, key) => Math.max(0, wanted(c, key) - have(c, key));
// What is still to buy for a craft: how many bases and kinds of material, and what they cost with each base at its top price.
const toBuy = c => { const b = bases(c), m = parts(c), sum = l => l.reduce((x, y) => x + y, 0), left = Math.max(0, target(c) - (mine[c.id]?.made || 0)); return { bases: sum(b.map(x => lack(c, "b:" + x.id))), mats: m.filter(x => lack(c, "m:" + x.name)).length, cost: left ? sum(b.map(x => lack(c, "b:" + x.id) * worthOf(x.most))) + sum(m.map(x => lack(c, "m:" + x.name) * (made.sold[x.name] || 0))) : 0, unknown: m.some(x => !made.sold[x.name]) }; };
// What the rest of a craft leaves over: for crafts counted in tries, by how many bases one finished item takes.
const leaves = c => { const f = sim.guide(c.id) ? recipe.figures(c.id) : { state: sim.settled() ? "none" : "working" }, n = Math.max(0, target(c) - (mine[c.id]?.made || 0)) / (unit(c) === "tries" ? f.bases || 1 : 1); return f.state ? f : { each: f.each * n, low: f.low * n, cost: f.cost * n }; };
// What the rest of a craft still costs: its shopping list, or its average cost when that is more, as with steps that repeat.
const toSpend = (c, l = leaves(c)) => { const b = toBuy(c), full = [...bases(c).map(x => wanted(c, "b:" + x.id) * worthOf(x.most)), ...parts(c).map(x => wanted(c, "m:" + x.name) * (made.sold[x.name] || 0))].reduce((x, y) => x + y, 0); return Math.max(b.cost, (l.cost || 0) - Math.max(0, full - b.cost), 0); };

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
  return `<div class="alert ${bad.length ? "" : "old"}">${bad.length ? `<p><strong>Out-of-date prices, don’t act on them:</strong> ${names(bad)}</p>` : ""}${old.length ? `<p><strong>Getting old, check before you start:</strong> ${names(old)}</p>` : ""}${askButton([...bad, ...old])}</div>`; }
const askButton = l => `<button data-do="ask" data-ids="${esc(l.map(c => c.id).join(" "))}">Ask for new prices${l.length > 1 ? `, ${l.length} are old` : ""}</button>`;
const oldOnes = l => l.filter(c => c.status !== "old" && level(c.priced_at) !== "fresh");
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
const putAway = c => `<button data-do="skip" data-id="${esc(c.id)}" ${ready ? "" : "disabled"}>Not now</button>`;
// What comes next for a craft: { say, more, go }, with go the part of its page to open.
function nextStep(c) { const m = mine[c.id]?.made || 0, t = target(c), b = toBuy(c), p = sim.progress(c.id), count = (n, one) => `${n} ${one}${n === 1 ? "" : "s"}`;
  if (c.status !== "make") return { say: c.status === "old" ? "This craft has stopped" : "Wait", more: rich(c, c.status === "old" ? c.why : c.wait_for) };
  if (p?.end && p.end !== "new") return { say: p.items > 1 ? `List the ${p.items} you made` : "List what you made", go: "sell" }; if (p?.n) return { say: `Make: step ${p.n} of ${p.of}`, more: esc(p.title) + (p.items > 1 ? `, ${p.here < p.items ? `${p.here} of ${p.items}` : `all ${p.items}`} items` : ""), go: "make" };
  if (m >= t) return { say: unit(c) === "tries" ? "All tries used: list your hits" : "All made: list them", go: "sell" };
  if (b.bases || b.mats) return { say: `Buy: ${[b.bases && count(b.bases, "base"), b.mats && count(b.mats, "material")].filter(Boolean).join(", ")}`, go: "buy" };
  return { say: unit(c) === "tries" ? `Make: ${count(t - m, "more tr").replace(/tr$/, "try").replace(/trs$/, "tries")}` : `Make ${m ? t - m + " more" : count(t, "item")}`, go: "make" }; }
const price = d => d < 0 ? `−${money(-d)} div` : d > 0 ? `${money(d)} div` : "0 div";
// One line and one button for each craft: the button does what comes next.
const DOES = { buy: "Buy", make: "Carry on", sell: "List" };
function row(c, i, n) { const m = mine[c.id]?.made || 0, x = nextStep(c), l = leaves(c), id = esc(c.id), off = ready ? "" : "disabled", stale = level(c.priced_at), href = to("recipe", c.id, ...(x.go ? [x.go] : []));
  return `<li class="craft ${i ? "" : "first"}"><div class="who"><a href="${href}">${esc(c.name)}</a><small>${m} of ${target(c)} ${esc(unit(c))}${l.state || m >= target(c) ? "" : `, about ${price(Math.abs(l.each))} ${l.each < 0 ? "loss" : "profit"}`}</small></div>
  <div class="does"><span>${x.say}</span>${x.more ? `<small>${x.more}</small>` : ""}${lacks(c) ? `<small>${lacks(c)}</small>` : ""}${stale === "fresh" || c.status === "old" ? "" : `<span class="chip ${TONE[stale]}">${stale === "stale" ? "Old price, ask first" : `Price ${ago(c.priced_at)}`}</span>`}</div>
  <div class="acts"><a class="btn ${i ? "" : "main"}" href="${href}">${DOES[x.go] || "Open"}</a><button class="btn icon" data-do="menu" data-id="${id}" aria-expanded="${menu === c.id}" aria-label="More for ${esc(c.name)}">⋯</button></div>
  ${menu === c.id ? `<div class="menu row">${i ? `<button data-do="first" data-id="${id}" ${off}>Do this first</button><button data-do="up" data-id="${id}" ${off}>Move up</button>` : ""}${i < n - 1 ? `<button data-do="down" data-id="${id}" ${off}>Move down</button>` : ""}${putAway(c)}</div>` : ""}</li>`; }
const ends = (ids, key, n, total, name) => total > 1 ? `<label class="nb"><input inputmode="numeric" id="cp-h-${esc(ids.join("_") + key).replace(/[^\w-]/g, "_")}" data-have="${esc(key)}" data-ids="${esc(ids.join(" "))}" value="${n}" aria-label="Bought so far: ${esc(name)}" ${ready ? "" : "disabled"}> of ${total}</label>` : `<span class="num">× ${total}</span>`;
const tickRow = (ids, key, name, n, total, what, button) => `<li><input type="checkbox" id="cp-t-${esc(ids.join("_") + key).replace(/[^\w-]/g, "_")}" data-tick="${esc(key)}" data-ids="${esc(ids.join(" "))}" ${n >= total ? "checked" : ""} ${ready ? "" : "disabled"} aria-label="Bought: ${esc(name)}"><div class="${n >= total ? "got" : ""}"><div class="what">${what}</div><div class="end">${button}${ends(ids, key, n, total, name)}</div></div></li>`;
const plainRow = (what, button, n) => `<li class="no"><div><div class="what">${what}</div><div class="end">${button}<span class="num">${n}</span></div></div></li>`;
const baseRow = (c, b, tickable, inJob) => { const url = link(c, b.id), what = `<strong>${esc(b.name)}</strong>${url ? "" : " <small>(link on its way)</small>"}${inJob || b.name.includes(c.name) ? "" : `<br><small>${esc(c.name)}</small>`}`, button = `<strong class="max">Max ${esc(String(b.most).replace(/ divine\b/, " div"))}${b.count === 1 ? "" : "<span> each</span>"}</strong>${url ? a(c, b.id, "Search", "btn") : ""}`, key = "b:" + b.id;
  return tickable ? tickRow([c.id], key, b.name, have(c, key), wanted(c, key), what, button) : plainRow(what, button, typeof b.count === "number" ? "× " + scaled(c, b.count) : `<small>${esc(b.count)}</small>`); };
const cap = (name, n) => { const d = made.sold[name]; if (!d) return "Price on its way"; const top = +most(d); return (top < 0.1 ? `1 div should buy at least ${Math.ceil(+(1 / top).toFixed(6))}` : `Pay ${top} div each at most`) + (n > 1 ? `, about ${money(d * n)} div for ${n}` : ""); };
const matWhat = (name, n, more) => `<strong>${esc(name)}</strong><br><small>${cap(name, n)}${more}</small>`;
const copyName = name => `<button data-do="copy" data-text="${esc(name)}" aria-label="Copy the name ${esc(name)}">Copy</button>`;
const feedLine = () => made.sold_at ? `<p><span class="chip ${TONE[level(made.sold_at)]}">Exchange prices ${level(made.sold_at) === "stale" ? "out of date: " : ""}${ago(made.sold_at)}</span></p>` : "";
function shopping(list) { const rows = new Map();
  for (const c of list) for (const m of parts(c)) { const r = rows.get(m.name) || { n: 0, have: 0, ids: [], who: [] }; r.n += wanted(c, "m:" + m.name); r.have += Math.min(have(c, "m:" + m.name), wanted(c, "m:" + m.name)); r.ids.push(c.id); r.who.push(c.name); rows.set(m.name, r); }
  // What is bought goes down the next time the view is opened, not under the pointer.
  if (ready) settled ||= new Set([...list.flatMap(c => bases(c).filter(b => got(c, "b:" + b.id)).map(b => `${c.id}/${b.id}`)), ...[...rows].filter(([, r]) => r.have >= r.n).map(([name]) => name)]);
  const last = k => settled?.has(k) ? 1 : 0, b = list.flatMap(c => bases(c).map(x => [c, x])).sort((x, y) => last(`${x[0].id}/${x[1].id}`) - last(`${y[0].id}/${y[1].id}`)), sum = f => list.reduce((x, c) => x + f(c), 0), mats = [...rows].reduce((x, [name, r]) => x + (r.n - r.have) * (made.sold[name] || 0), 0), none = [...rows].filter(([name, r]) => !made.sold[name] && r.n > r.have).length;
  return `<div class="cols"><section class="card"><h2>Trade site</h2><p>Bases still to buy: <strong>${price(sum(c => toBuy(c).cost) - mats)} at most</strong></p><ul class="ticks">${b.map(([c, x]) => baseRow(c, x, true, false)).join("")}</ul></section>
  <section class="card"><h2>Currency Exchange</h2><p>Materials still to buy: <strong>about ${price(mats)}</strong>${none ? `, and ${none} without a price` : ""}</p>${feedLine()}<ul class="ticks">${[...rows].sort((x, y) => last(x[0]) - last(y[0])).map(([name, r]) => tickRow(r.ids, "m:" + name, name, r.have, r.n, matWhat(name, r.n - r.have, ". For " + (r.who.length > 2 ? `${r.who.length} crafts` : esc(r.who.join(" and ")))), copyName(name))).join("")}</ul></section></div>`; }
const buyView = () => { const l = todo().filter(c => c.status === "make"); return `${l.length ? shopping(l) : '<p class="empty">Nothing on the to-do needs buying.</p>'}`; };
const fold = (id, title, body) => `<details id="cp-${id}" ${keep.get("open-" + id) ? "open" : ""}><summary>${title}</summary>${body}</details>`;
function done() {
  const log = Object.entries(mine).flatMap(([id, r]) => (r.log || []).map(l => ({ id, ...l }))).sort((x, y) => y.at.localeCompare(x.at)); if (!log.length) return "";
  return `${fold("done", `Done (${log.length})`, `<ul class="ticks">${log.slice(0, 60).map(l => `<li class="no"><div><div class="what">${craft(l.id) ? `<a href="${to("recipe", l.id)}">${esc(l.name)}</a>` : esc(l.name)}<br><small>${esc(when(l.at))}</small></div><span class="num">${esc(l.made)} ${esc(l.unit || "made")}</span></div></li>`).join("")}</ul>`)}`; }
/* The to-do in a few sentences: cost and profit of the same crafts, those with worked-out figures, and the others apart. What is made already is in neither. */
function sums(list) { const l = list.filter(c => (mine[c.id]?.made || 0) < target(c)).map(c => ({ c, ...leaves(c) })), known = l.filter(x => !x.state), rest = l.filter(x => x.state === "none").map(x => x.c), work = l.length - known.length - rest.length; if (!l.length) return "";
  const sum = k => known.reduce((x, y) => x + y[k], 0), each = sum("each"), low = sum("low"), still = rest.reduce((x, c) => x + (c.status === "make" ? toSpend(c) : 0), 0), one = l.length === 1, few = rest.length === 1, all = known.length === l.length;
  const which = one ? "This craft costs" : all ? `These ${l.length} crafts together cost` : known.length === 1 ? `1 of these ${l.length} crafts costs` : `${known.length} of these ${l.length} crafts together cost`, others = known.length || work ? (few ? "1 other craft" : `The other ${rest.length} crafts`) : one ? "This craft" : `These ${l.length} crafts`;
  return `<div class="total">${known.length ? `<p>${which} about <b>${price(sum("cost"))}</b> to make. After that cost, you should ${each < 0 ? "lose" : "make a profit of"} about <b>${price(Math.abs(each))}</b>.</p>
  <p>If everything sells for a third less, you ${low < 0 ? "lose" : "still make"} about ${price(Math.abs(low))}. This goes by what similar items are listed at, so real sales can bring in less.</p>` : ""}
  ${work ? `<p>Still working out the profit of ${known.length ? `${work} more` : work === 1 ? "1 craft" : `${work} crafts`}${known.length ? ", so these numbers will change" : ""}.</p>` : ""}
  ${rest.length ? `<p>${others} ${few ? "has" : "have"} no profit estimate${still ? `, and ${few ? "needs" : "need"} ${rest.some(c => toBuy(c).unknown) ? "at least" : "about"} ${price(still)} more to make` : ""}.</p>` : ""}</div>`; }
function todoView() { const list = todo(), off = plan.crafts.filter(putOff), later = sim.others().filter(([, g]) => g.later), rules = (plan.top || []).map(t => `<li>${rich({ id: "" }, t)}</li>`).join("");
  const rest = `<div class="folds">${off.length + later.length ? fold("off", `Saved for later (${off.length + later.length})`, off.map(c => `<div class="mini"><div><b><a href="${to("recipe", c.id)}">${esc(c.name)}</a></b><br><small>${mine[c.id].made || 0} of ${target(c)} ${esc(unit(c))}. ${lacks(c)}${mine[c.id].again ? ` Comes back ${esc(when(mine[c.id].again))}.` : ""}</small></div><button data-do="add" data-id="${esc(c.id)}">Put back</button></div>`).join("") + later.map(([id, g]) => `<div class="mini"><div><b><a href="${to("recipe", id)}">${esc(g.name || id)}</a></b><br><small>${esc(g.later)}</small></div></div>`).join("")) : ""}${rules ? fold("rules", "Rules for this round", `<ul>${rules}</ul>`) : ""}${done()}</div>`;
  if (!list.length) return !plan.crafts.length ? `<p class="empty">No crafts yet. They show here once <code>crafting/steps.json</code> lists some. Meanwhile, <a href="${to("sim")}">try one on the bench</a>.</p>` : `<p class="empty">Nothing to make right now. Pick one from <a href="${to("recipes")}">all crafts</a>, or wait for the next craft to land here.</p>${rest}`;
  return `${sums(list)}
  <ol class="crafts-list">${list.map((c, i) => row(c, i, list.length)).join("")}</ol>${rest}`; }
function recipesView() {
  const q = filter.q.trim().toLowerCase().split(/\s+/), { kind, show, sort } = filter;
  const hit = plan.crafts.filter(c => { const hay = JSON.stringify([c.name, made.kinds[c.id], c.summary, c.why, (c.buy || []).map(b => b.name), (c.materials || []).map(m => m.name)]).toLowerCase();
    return q.every(w => hay.includes(w)) && (!kind || made.kinds[c.id] === kind) && (show === "all" || (show === "now" ? c.status !== "old" : show === "stale" ? c.status !== "old" && level(c.priced_at) !== "fresh" : c.status === show)); });
  if (sort === "name") hit.sort((x, y) => x.name.localeCompare(y.name)); if (sort === "age") hit.sort((x, y) => (y.priced_at || "").localeCompare(x.priced_at || ""));
  return `<p class="dim">${hit.length} of ${plan.crafts.length} crafts</p>` + hit.map(c => `<div class="rec"><div><b><a href="${to("recipe", c.id)}">${esc(c.name)}</a></b> ${isNew(c) ? '<span class="chip go">New</span>' : ""} ${c.status === "wait" ? '<span class="chip warn">Wait</span>' : ""}<br><small>${esc(made.kinds[c.id] || "")}</small></div>
  <div>${c.list_at ? `<small>List at</small> ${esc(c.list_at)}` : `<small>${esc(c.why)}</small>`}</div><div>${flag(c)}</div><div>${c.status === "old" ? "" : pick(c, "")}</div></div>`).join(""); }
const isNew = c => Array.isArray(seen) && !seen.includes(c.id);
const pick = (c, cls = "main") => isOn(c.id) ? `<button data-do="skip" data-id="${esc(c.id)}" ${ready ? "" : "disabled"}>Not now</button>` : `<button class="btn ${cls}" data-do="add" data-id="${esc(c.id)}" ${ready ? "" : "disabled"}>${putOff(c) ? "Put back" : "Add to to-do"}</button>`;
const grid = (c, t) => `<div class="scroll"><table><thead><tr>${t.head.map(h => `<th>${esc(h)}</th>`).join("")}</tr></thead><tbody>${t.rows.map(r => `<tr>${r.map(x => `<td${x.length < 13 ? ' class="nb"' : ""}>${rich(c, x)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
// Whether the page opens past the buying. Settled when the page is opened, so that a tick doesn't fold the list away under the pointer.
function starts(c, b, m) { if (ready && buying?.id !== c.id) buying = { id: c.id, past: !b.bases || m > 0 }; return buying?.id === c.id ? buying.past || !(b.bases || b.mats) : !b.bases || m > 0; }
// A craft's own count at the top of its page: which one this is, or how many are made where one press isn't one item.
const which = (c, l) => l?.sum && isOn(c.id) ? `<b class="nb">${l.sum}</b>` : one(c, l), one = (c, l) => { const m = mine[c.id]?.made || 0, t = target(c); return !isOn(c.id) ? pick(c) : l && unit(c) === "made" && !c.rounds && m < t ? `<b class="nb">Item ${m + 1} of ${t}</b>` : counter(c); };
function craftView(id, part) { const c = craft(id), g = sim.guide(id), l = c?.status === "old" ? null : sim.live(id), head = (name, more) => `<h2 class="name">${esc(name)}</h2>${more}`;
  if (!c && g) return !g.steps.length ? `<div class="recipe-page">${head(g.name || id, `<div class="alert old"><p><strong>Saved for later.</strong> ${esc(g.later || "It has no steps yet.")}</p></div>`)}</div>` : !l ? shapes("crafts", open.crafts) : recipe.page(null, id, l, { part: "make", head: head(g.name || id, `<p class="lead">${esc(g.goal || "")}</p>${g.later ? `<p class="alert old"><strong>Saved for later.</strong> ${esc(g.later)}</p>` : ""}`), top: "", count: "", state: "", buy: "", bought: { any: true }, panel: "", finish: "", sell: () => "", notes: "" });
  if (!c) return `<h2>That craft isn’t here</h2><p><a href="${to("recipes")}">See all crafts</a></p>`;
  if (c.status === "old") return `<h2 class="name">${esc(c.name)}</h2>${flag(c)}<p><strong>Why it stopped.</strong> ${rich(c, c.why)}</p>${c.back ? `<p><strong>What would bring it back.</strong> ${rich(c, c.back)}</p>` : ""}${c.steps ? `<h3>Old steps</h3><ol>${c.steps.map(s => `<li>${rich(c, s)}</li>`).join("")}</ol>` : ""}`;
  if (g && !l && !sim.failed()) return shapes("crafts", open.crafts); const on = isOn(id), t = target(c), m = mine[id]?.made || 0, b = toBuy(c), keys = need(c), has = keys.filter(k => got(c, k)).length, stale = level(c.priced_at) !== "fresh", f = leaves(c), top = which(c, l), note = nextRow(id)?.note;
  return recipe.page(c, id, l, { part: ["buy", "make", "sell"].includes(part) ? part : "", all: on && m >= t, top, count: on ? (top.includes("cp-made-") ? "" : counter(c)) + pick(c) : "", bought: { any: !on || starts(c, b, m) },
    head: head(c.name, `${c.status === "wait" ? `<div class="alert old"><strong>Wait.</strong> ${rich(c, c.wait_for)}</div>` : ""}${c.check_first ? `<p class="alert old"><strong>Check first.</strong> ${rich(c, c.check_first)}</p>` : ""}${on && note ? `<p class="dim">${esc(note)}</p>` : ""}`),
    state: stale ? flag(c) + askButton([c]) : "", about: `<p>${flag(c)}</p><p>${rich(c, c.summary)}</p><p>${rich(c, c.proof)}</p><p class="dim">Written when the craft was added or last priced. The figures above are worked out fresh from the steps.</p>`,
    buy: `<header><h2>Buy for ${t}${unit(c) === "tries" ? " tries" : ""}</h2><p class="said">${!on ? "Add it to your to-do to tick things off." : has < keys.length ? `About <b>${price(b.cost)}</b> to go${f.state ? "" : `, leaves about ${price(f.each)}`}.` : "All bought."}</p></header><div class="cols"><div><h3>Trade site</h3><ul class="ticks">${(c.buy || []).map(x => baseRow(c, x, on && x.count !== "instead", true)).join("")}</ul>
  ${(c.buy || []).map(x => `${x.note ? `<p>${rich(c, x.note)}</p>` : ""}${link(c, x.id) ? `<details><summary>What the search for ${esc(x.name)} asks for</summary><p class="dim">${esc(link(c, x.id).asks)}.</p></details>` : ""}`).join("")}</div>
  ${(c.materials || []).length ? `<div><h3>Currency Exchange</h3>${feedLine()}<ul class="ticks">${c.materials.map(x => { const n = scaled(c, x.count), key = "m:" + x.name, ticked = on && !x.if, what = matWhat(x.name, ticked ? n - have(c, key) : n, x.if ? ". " + esc(x.if[0].toUpperCase() + x.if.slice(1)) : ""); return ticked ? tickRow([id], key, x.name, have(c, key), n, what, copyName(x.name)) : plainRow(what, copyName(x.name), "× " + n); }).join("")}</ul>${c.gold ? `<p>Gold: ${esc(c.gold)}.</p>` : ""}</div>` : ""}</div>
  ${on ? (has < keys.length ? `<button class="btn main big" data-do="bought" data-id="${esc(id)}" ${ready ? "" : "disabled"}>All bought</button>` : `<a class="btn main big" href="${to("recipe", id, "make")}">Go on to step 1</a>`) + `<div class="row">${shortButton(c)}</div>${shortPanel(c)}` : ""}${outs(c, "buy")}`,
    notes: `<section class="card"><h3>Rules</h3><p><strong>Stop</strong> ${rich(c, c.stop)}</p>${(c.notes || []).map(n => `<p>${rich(c, n)}</p>`).join("")}${(c.tables || []).map(x => `<h4>${esc(x.title)}</h4>${grid(c, x)}`).join("")}</section>`,
    finish: on ? `<div class="row">${finish(c)}</div>` : "", panel: on ? resultPanel(c) : "", sell: s => `<p>${rich(c, c.sell)}</p>${c.prices ? grid(c, s?.rows ? played(c.prices, s) : c.prices) : ""}${s?.rows ? '<p class="dim">The share is of the simulated crafts. The prices are what others ask, so expect to sell for less.</p>' : ""}${outs(c, "sell")}${(c.searches || []).length ? `<p class="row">${c.searches.map(x => a(c, x.id, x.name || "Finished ones for sale", "btn")).join("")}</p>` : ""}` }); }
// The price table with the share of simulated crafts in each row, instead of the chances written down when the craft was made.
function played(t, s) { const at = t.head.findIndex(h => /list at/i.test(h)), first = r => +(/^\D{0,12}?([\d,]{3,6})\b/.exec(r[0])?.[1] || "").replace(/,/g, "");
  return { head: [t.head[0], t.head[at], "Share"], rows: t.rows.map(r => { const x = /^below/i.test(r[0]) ? s.none : s.rows.find(([a]) => a === first(r))?.[2]; return [r[0], r[at], x == null ? "" : x < 0.005 ? "under 1%" : `${Math.round(100 * x)}%`]; }) }; }

const TABS = [["To do", []], ["All crafts", ["recipes"]], ["Bench", ["sim"]]], SIM = ["sim", "bench", "own"]; // SIM: the addresses the simulator draws
const tabs = at => `<div class="tabs-row"><nav class="tabs" aria-label="Crafts">${TABS.map(([name, parts]) => `<a href="${to(...parts)}" ${(parts[0] || "") === (SIM.includes(at) ? "sim" : at) ? 'aria-current="page"' : ""}>${name}${name === "To do" && plan ? ` (${todo().length})` : ""}</a>`).join("")}</nav>${!at && plan && todo().length ? `<div class="row">${oldOnes(todo()).length ? askButton(oldOnes(todo())) : ""}<a class="btn" href="${to("buy")}">Buy for all crafts</a></div>` : ""}</div>`;
const choice = (id, label, rows) => `<select id="cp-${id}" data-filter="${id}" aria-label="${label}">${rows.map(([v, t]) => `<option value="${esc(v)}" ${filter[id] === v ? "selected" : ""}>${esc(t)}</option>`).join("")}</select>`;
const finder = () => `<div class="tools ${more ? "open" : ""}"><input id="cp-q" data-filter="q" type="search" value="${esc(filter.q)}" placeholder="Search name, base or material" aria-label="Search crafts"><button class="btn" id="cp-more" data-do="more-filters" aria-expanded="${more}">Filter</button>
  ${choice("kind", "Item type", [["", "Every item type"], ...[...new Set(Object.values(made.kinds))].sort().map(k => [k, k])])}${choice("show", "Which crafts", [["now", "To make or waiting"], ["make", "To make"], ["stale", "Old prices"], ["old", "Stopped"], ["all", "All"]])}${choice("sort", "Order", [["rank", "Best first"], ["age", "Newest prices first"], ["name", "By name"]])}</div>`;
const note = () => { const lines = [problem, saveProblem].filter(Boolean); return `<div role="status" class="note">${lines.length ? `<div class="alert old">${lines.map(l => `<p>${esc(l)}</p>`).join("")}<button class="btn" data-do="again">Try again</button></div>` : ""}</div>`; };
const shapes = (name, parts) => ctx.waiting?.([...parts], name) ?? '<div class="skeleton" style="height:180px"></div>';
/* Nothing is drawn from half of what it needs: without the owner's marks, their saved items or the walkthroughs a page would show another state, or another layout,
   for a moment. asked: the files have been asked for and answered, also with an error; late: the store is slow or can't be read, so the page goes on without it. */
const marked = () => ready && itemsReady && walksReady || late, crafted = () => !!plan && marked() && sim.settled() && (asked || Object.keys(made.links || {}).length > 0), listed = () => marked() && (!!market || asked);

function crafts() { const [at = "", id] = open.crafts;
  if (at === "recipe") return crafted() ? craftView(id, open.crafts[2]) : shapes("crafts", open.crafts);
  if (SIM.includes(at)) return marked() ? tabs(at) + sim.view(open.crafts) : shapes("crafts", open.crafts);
  if (!crafted()) return shapes("crafts", open.crafts); return tabs(at) + (at === "recipes" ? finder() + `<div id="cp-found">${recipesView()}</div>` : at === "buy" ? buyView() : todoView()); }
let held = 0; // several changes in one go are drawn once
const hold = f => { held++; try { return f(); } finally { held--; draw(); } };
function draw() { if (held) return;
  for (const [name, html] of [["crafts", crafts], ["listings", () => listed() ? sales.view(open.listings) : shapes("listings", open.listings)]]) { const el = els[name]; if (!el || !open[name]) continue;
    const f = el.contains(document.activeElement) ? document.activeElement : null, id = f?.id, text = f?.value, at = f?.selectionStart;
    el.innerHTML = note() + html(); const rec = el.querySelector("[data-rec]"); if (rec) window.Recorder.mount(rec, ctx, CRAFTED);
    const again = id && document.getElementById(id); // what is being typed stays, with its focus
    if (again) { if (again.matches("[inputmode], textarea, input[type=search]")) { again.value = text; } again.focus({ preventScroll: true }); try { again.setSelectionRange(at, at); } catch {} } }
  if (jump && els.crafts?.offsetParent) { const el = els.crafts.querySelector(".ask"); if (el) { jump = ""; setTimeout(() => el.scrollIntoView({ block: "nearest" })); } }
  ctx.changed?.(); }

// --- reading and saving ---
async function load() {
  const get = async (path, use) => { try { use(await ctx.read(path)); return ""; } catch (e) { return e?.code || e?.name || "unknown"; } };
  const rest = [get(SALES, take.market), sim.unread() ? sim.reload() : sim.load()]; let [list, links] = await Promise.all([get(LIST, take.plan), get(MADE, take.made)]); await Promise.all(rest); asked = true;
  if (list === "not_found" && links === list && sim.here()) { plan = { crafts: [], next: [] }; list = links = ""; } // a copy of the toolkit without crafts of its own
  told(list, links); if (!problem && sim.unread()) problem = "The steps of your crafts couldn’t be read just now."; if (els.crafts?.offsetParent && open.crafts?.[0] === "recipe") ctx.title(nameFor(open.crafts[1])); draw(); }
const take = { plan: d => { if (!Array.isArray(d?.crafts)) throw { code: "changed" }; plan = d; if (!Array.isArray(seen)) keep.set("seen", seen = d.crafts.map(c => c.id)); }, made: d => { if (d?.links) made = d; }, market: d => { market = d; } };
let said = "", reported = "";
function told(list, links) { const at = keep.get("lists")?.at;
  if (list) problem = `${list === "not_granted" ? "The app isn’t allowed to read your crafts yet." : "Your crafts couldn’t be read just now."}${plan && at ? ` You’re looking at the copy from ${when(at)}.` : ""}`;
  else { problem = links ? "The trade links couldn’t be read just now." : ""; keep.set("lists", { plan, made, market, at: new Date().toISOString() }); }
  said = list ? `not read: ${list}` : `read ${plan.crafts.length} crafts, ${Object.keys(made.links).length} links, ${market?.items?.length ?? "no"} listings`; report(); }
// The last reading, saved so that an agent can see whether the view works for the owner.
const report = () => { if (!db || !said || reported === said) return; reported = said; db.doc("status/last").set({ said, at: new Date().toISOString() }).catch(() => {}); };
async function store() {
  const spare = {}, slow = setTimeout(() => { if (!marked()) { late = true; for (const k in spare) spare[k](); draw(); } if (!ready) { saveProblem = "Your ticks are slow to load. You can read everything meanwhile."; draw(); } }, 10000);
  db = await Promise.resolve(ctx.db).catch(() => null);
  if (!db) { clearTimeout(slow); mine = keep.get("mine") || {}; items = keep.get("items") || {}; walks = keep.get("walks") || {}; ready = itemsReady = walksReady = true; saveProblem = "Ticks are kept on this device only: the shared store isn’t available here."; return draw(); }
  report();
  const follow = (name, was, use, failed, soft) => // a copy that the store kept is older than what another device saved, so it only counts when nothing newer comes (soft)
     db.collection(name).onSnapshot(s => { const now = {}; for (const d of s.docs) now[d.id] = d.data(); const mineNow = was().rows; for (const id in mineNow) if (busy[`${name}/${id}`] || waiting[`${name}/${id}`]) now[id] = mineNow[id]; if (s.metadata?.fromCache && !was().ready && !late) { spare[name] = () => was().ready || soft?.(now); return; } delete spare[name]; use(now); draw(); }, e => { late = true; failed(e); });
  follow("mine", () => ({ rows: mine, ready }), now => { clearTimeout(slow); mine = now; if (!ready) saveProblem = ""; ready = true; }, () => { clearTimeout(slow); saveProblem = "Your ticks couldn’t be read."; draw(); });
  follow("items", () => ({ rows: items, ready: itemsReady }), now => { items = now; itemsReady = true; takeCrafts(); }, () => { saveProblem = "Your listings’ marks couldn’t be read."; draw(); });
  follow("walks", () => ({ rows: walks, ready: walksReady }), now => { walks = now; walksReady = true; }, draw, now => { walks = now; });
  db.collection("lists").onSnapshot(s => { recorded = s.docs.find(d => d.id === CRAFTED.id)?.data() || null; takeCrafts(); }, () => {}); }
let recorded = null, taken = "";
function takeCrafts() { const l = recorded; if (!itemsReady || !l?.savedAt || l.savedAt === l.taken || l.savedAt === taken) return; taken = l.savedAt;
  const texts = (l.items || []).filter(i => !(i.at <= l.taken)).map(i => i.text); if (texts.length) hold(() => sales.add(texts.join("\n"), { craft: true }));
  const { id, ...about } = CRAFTED; db.doc("lists/" + id).set({ ...about, ...l, taken }).catch(() => { taken = ""; }); }

// --- what is pressed ---
const whole = (v, low) => Math.max(low, Math.min(9999, Math.floor(+v) || low));
function press(e) {
  const b = e.target.closest("[data-do]"); if (!b) return; const { do: act, id, ids, text, by } = b.dataset, c = plan && id && craft(id);
  if (act === "again") { load(); Object.keys(waiting).forEach(push); }
  if (act === "more-filters") { more = !more; draw(); }
  if (act === "menu") { menu = menu === id ? "" : id; draw(); }
  if (act === "results") { listing = listing === id ? "" : id; if (listing) jump = "ask"; draw(); }
  if (act === "result" && c && itemsReady) { const f = ready ? sim.finished(id) : null, was = structuredClone(mine[id] || null), back = f?.next(), so = mine[id]?.made || 0, more = f && so < target(c), n = so + (more ? 1 : 0), listed = (mine[id]?.listed ?? (more ? so : 0)) + 1, last = ready && isOn(id) && unit(c) === "made" && !c.rounds && n >= target(c) && listed >= target(c); listing = "";
    if (ready) save(id, last ? ended(c, n) : { ...begin(c), made: n, listed }); // the last one listed finishes the craft
    if (last) ctx.go("crafts"); else if (f) ctx.go("crafts", "recipe", id, "make");
    sales.result(c, { ...b.dataset, text: f?.text }, () => { if (ready) save(id, { on: false, made: 0, got: {}, listed: 0, log: [], ended: null, ...was }); back?.(); }, last ? `. ${c.name} is done` : ""); draw(); }
  if (act === "listed" && c && ready && itemsReady) { const l = sim.sold(id, b.dataset.k), was = structuredClone(mine[id] || null), m = mine[id]?.made || 0, n = m + l.length, so = (mine[id]?.listed ?? m) + l.length, last = isOn(id) && n >= target(c) && so >= target(c); if (!l.length) return; // the finished items of a batch
    hold(() => { const back = sim.gone(id, l.map(x => x.k)), off = l.map(x => sales.result(c, x, null)); save(id, last ? ended(c, n) : { ...begin(c), made: n, listed: so }); if (last) ctx.go("crafts"); else ctx.go("crafts", "recipe", id, "make");
      ctx.toast(`${l.length === 1 ? "On your listings" : `${l.length} are on your listings`}${last ? `. ${c.name} is done` : ""}`, () => hold(() => { off.forEach(f => f()); save(id, { on: false, made: 0, got: {}, listed: 0, log: [], ended: null, ...was }); back(); })); }); return; }
  if (act === "bought" && c && ready) { const was = structuredClone(mine[id] || null); save(id, { ...begin(c), got: Object.fromEntries(need(c).map(k => [k, wanted(c, k)])) }); ctx.go("crafts", "recipe", id, "make"); ctx.toast("All bought", () => save(id, { on: false, made: 0, got: {}, ...was })); }
  if (act === "copy") ctx.copy(text, `Copied “${text}”`);
  if (act === "ask") ctx.copy(`Please read new sale prices for these crafts and update the list: ${ids.split(" ").map(i => craft(i)).map(x => `${x.name} (priced ${x.priced_at ? when(x.priced_at) : "at an unknown time"})`).join("; ")}.`, "Copied. Paste it in the PoE2 project chat.");
  if (!c || !ready) return;
  if (act === "lacks") { lacking = lacking === id ? "" : id; draw(); $("lack-" + bases(c)[0]?.id)?.focus(); }
  if (act === "fewer" || act === "later") short(c, act === "later");
  const m = begin(c), so = mine[id]?.made || 0;
  if (act === "more" || act === "less") save(id, { ...m, made: Math.max(0, so + (act === "more" ? +by : -1)) });
  if (act === "round") save(id, { ...m, rounds: (mine[id]?.rounds || 0) + +by });
  if (act === "add") { save(id, putOff(c) ? m : { on: true, count: firstNumber(c), made: 0, rounds: 0, got: {}, ended: null, off: false, again: "" }); ctx.toast(`${c.name} is on your to-do list`); }
  if (["first", "up", "down"].includes(act)) { menu = ""; const l = todo(), i = l.indexOf(c), at = Date.now(), to_ = act === "first" ? 0 : i + (act === "up" ? -1 : 1); if (i < 0) return save(id, { ...m, top: new Date().toISOString() }); l.splice(to_, 0, l.splice(i, 1)[0]);
    l.slice(0, act === "first" ? 1 : l.length).forEach((x, k) => save(x.id, { ...begin(x), top: new Date(at - k).toISOString() })); els.crafts.scrollIntoView(); }
  if (act === "skip" || (act === "done" && so)) { const before = structuredClone(mine[id] || null), now = new Date().toISOString(); settled = null; listing = menu = "";
    save(id, act === "skip" ? { ...m, on: false, off: true, again: "", ended: now, top: "" } : ended(c, so));
    ctx.toast(`${c.name} ${act === "done" ? "is done" : "is put off"}`, () => undone(id, before)); }
}
function change(e) { const t = e.target;
  if (t.dataset.tick) buy(t.dataset.ids.split(" "), t.dataset.tick, t.checked ? Infinity : 0);
  if (t.dataset.have) buy(t.dataset.ids.split(" "), t.dataset.have, t.value = whole(t.value, 0));
  if (t.dataset.made) { const c = craft(t.dataset.made), v = whole(t.value, 0); t.value = v; save(c.id, { ...begin(c), made: v }); }
  if (t.dataset.count) { const c = craft(t.dataset.count), v = whole(t.value, 1); t.value = v; recount(c, v); } }

const sales = Listings({ $, esc, money, ago, when, level, tone: l => TONE[l], draw, to: (...parts) => esc(ctx.href("listings", ...parts)), copy: (...x) => ctx.copy(...x), toast: (...x) => ctx.toast(...x), save: saveItem, kind: c => made.kinds[c.id] || "", rate: u => u === "divine" ? 1 : made.sold[{ chaos: "Chaos Orb", exalted: "Exalted Orb" }[u]] || 0, state: () => ({ file: market, items, ready: itemsReady }) });

/* A search for finished items of a craft that are at least about as good as one of this damage: the craft's own search with that damage in its range, else the one named "finished". */
function similar(id, damage) { const c = plan?.crafts.find(x => x.id === id), read = l => { try { const [at, q] = l.url.split("?q="), x = JSON.parse(decodeURIComponent(q)); return { at, x, f: x.query.filters.equipment_filters.filters.dps }; } catch { return null; } }; // null: another kind of link, used as it is
  const all = (c?.searches || []).map(s => ({ s, l: link(c, s.id) })).filter(x => x.l).map(x => ({ ...x, ...read(x.l) })), own = damage && all.find(({ f }) => f?.max && damage >= f.min && damage <= f.max) || all.find(x => x.s.id === "finished"); if (!own) return "";
  if (damage && own.f) own.f.min = Math.max(own.f.max ? own.f.min : 0, Math.floor(damage * 0.98 / 5) * 5);
  return `<a class="btn" href="${esc(own.x ? `${own.at}?q=${encodeURIComponent(JSON.stringify(own.x))}` : own.l.url)}" target="_blank" rel="noopener">Look it up</a>`; }
const sim = Simulator({ similar, bought: (id, b) => { const c = craft(id); return c && link(c, b.id) ? `<strong class="max">Max ${esc(String(b.most).replace(/ divine\b/, " div"))}</strong>${a(c, b.id, "Search", "btn")}` : ""; }, said_: (id, t) => craft(id) ? rich(craft(id), t) : esc(t), $, esc, money, when, read: (...x) => ctx.read(...x), waiting: () => ctx.bones?.bench() ?? '<div class="skeleton" style="height:280px"></div>', to, go: (...parts) => ctx.go("crafts", ...parts), copy: (...x) => ctx.copy(...x), toast: (...x) => ctx.toast(...x), draw, put: saveWalk, keep, name: t => { if (els.crafts?.offsetParent && SIM.includes(open.crafts?.[0])) ctx.title(t); }, price: n => made.sold[n] ?? null, craft: id => plan?.crafts.find(c => c.id === id), walks: () => walks, hold, tries: id => { const c = plan?.crafts.find(x => x.id === id); return !!c && isOn(id) && unit(c) === "tries" && target(c) > 1; }, left: id => { const c = plan?.crafts.find(x => x.id === id); return c && isOn(id) && unit(c) === "made" && !c.rounds ? target(c) - (mine[id]?.made || 0) : 1; } });
const recipe = Recipe({ esc, money, rich, outs, parts, copyName, draw: () => { if (["recipe", undefined, ""].includes(open.crafts?.[0])) draw(); }, keep, kit: { parts: sim.parts, words: sim.words, pct: sim.pct, tag: sim.tag, price: sim.cost, to } });
const ended = (c, n, at = new Date().toISOString()) => ({ on: false, off: false, again: "", ended: at, top: "", made: 0, listed: 0, rounds: 0, got: {}, count: 0, log: [...(mine[c.id]?.log || []), { at, name: c.name, made: n, unit: unit(c) }].slice(-50) });
const nameFor = id => plan && craft(id)?.name || sim.guide(id)?.name || "Craft";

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
  route([at, id, ...rest]) { if (at === "walk") open.crafts = [at = "recipe", id, ...rest]; settled = null; sim.enter([at, id, ...rest]); if (SIM.includes(at)) return ctx.title(sim.title([at, id])); listing = lacking = menu = ""; buying = null; jump = ""; if (at === "recipe" && Array.isArray(seen) && !seen.includes(id)) keep.set("seen", seen = [...seen, id]); ctx.title(at === "recipe" ? nameFor(id) : at === "recipes" ? "All crafts" : at === "buy" ? "Shopping list" : "To do"); },
  search: () => plan ? plan.crafts.filter(c => c.status !== "old").map(c => ({ title: c.name, sub: [made.kinds[c.id], c.list_at && `list at ${c.list_at}`].filter(Boolean).join(", "), parts: ["crafts", "recipe", c.id] })).concat(sim.search()) : [],
  home() { if (!plan || !marked()) return { waiting: true }; const list = plan ? todo() : [], c = list[0], old = list.filter(x => x.status !== "old" && level(x.priced_at) !== "fresh");
    return { title: c ? c.name : "Nothing to craft", count: list.length, ids: list.map(x => x.id), parts: ["crafts"], lines: !plan ? ["Opening your crafts…"] : [c ? `Next: ${nextStep(c).say}.` : "Pick one from all crafts.", list.length > 1 ? `Then: ${list.slice(1, 3).map(x => x.name).join(", ")}` : "", old.length ? `Needs a new price: ${old.map(x => x.name).join(", ")}` : ""].filter(Boolean) }; } });
Views.listings = view("listings", { on: el => sales.on(el), route: ([at]) => ctx.title(at === "history" ? "History" : "Listings"), search: () => sales.search(), home: () => listed() ? sales.home() : { waiting: true } });
})();
