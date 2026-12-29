// The shell: menu, addresses, search, pins, reading the project's files, and the pages without a view of their own.
// A view is Views.<name> = { mount(el, ctx) -> { route(parts), search?(), home?() } }. README.md says what ctx holds.
{
const $ = i => document.getElementById(i), esc = t => String(t ?? "").replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const LINES = { help: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM9.500 9.500a2.500 2.500 0 1 1 3.600 2.200c-.7.4-1.100.9-1.100 1.800M12 16.500h.01", home: "M4 11 12 4l8 7v8a1 1 0 0 1-1 1h-4v-6H9v6H5a1 1 0 0 1-1-1z", craft: "M14 4 20 10M17 7 7.5 16.5M4 20l1-4 3 3zM5 5l4 4M4 8l4-4", tag: "M4 4h8l8 8-8 8-8-8zM8.5 8.5h.01", build: "M12 3l7 3v5c0 5-3 8-7 10-4-2-7-5-7-10V6zM9 11l2.2 2.2L15.500 9", book: "M12 6c-2-1.500-5-2-8-2v14c3 0 6 .5 8 2 2-1.500 5-2 8-2V4c-3 0-6 .5-8 2zM12 6v14", search: "M10.500 4a6.500 6.500 0 1 0 0 13 6.500 6.500 0 0 0 0-13zM15.500 15.500 20 20", back: "M15 5l-7 7 7 7", again: "M19 12a7 7 0 1 1-2-5M19 4v4h-4", look: "M12 4a8 8 0 1 0 0 16zM12 4a8 8 0 0 1 0 16", pin: "M12 4l2.400 5 5.600.7-4 3.900 1 5.400-5-2.700L7 19l1-5.400-4-3.900L9.600 9z",
  coins: "M9 5c3 0 5 1 5 2.500S12 10 9 10 4 9 4 7.500 6 5 9 5zM4 7.500V12c0 1.500 2 2.500 5 2.500M14 7.500V10M15 10c3 0 5 1 5 2.500S18 15 15 15s-5-1-5-2.500S12 10 15 10zM10 12.500V17c0 1.500 2 2.500 5 2.500s5-1 5-2.500v-4.500", tree: "M12 20v-7M12 13 6 8M12 13l6-5M12 11V5M6 8a2 2 0 1 0-.1 0M18 8a2 2 0 1 0-.1 0M12 5a1.500 1.500 0 1 0-.1 0", map: "M4 6l5-2 6 2 5-2v14l-5 2-6-2-5 2zM9 4v14M15 6v14", filter: "M4 5h16l-6 7v6l-4 2v-8z", list: "M9 6h11M9 12h11M9 18h11M4.500 6h.01M4.500 12h.01M4.500 18h.01", key: "M8 11a4 4 0 1 0 0 .1M11.500 12H20v3M16 12v3", flask: "M10 4h4M11 4v6l-5 8a1.500 1.500 0 0 0 1.500 2h9a1.500 1.500 0 0 0 1.500-2l-5-8V4M8.500 15h7", doc: "M6 3h8l4 4v14H6zM14 3v4h4M9 12h6M9 16h6",
  helm: "M5 13a7 7 0 0 1 14 0v7h-5v-6h-4v6H5zM12 6v5",
  chest: "M4 10c0-3 2-5 4-5h8c2 0 4 2 4 5v9H4zM4 11h6M14 11h6M10 9.500h4v4h-4z",
  data: "M5 6c0-1.500 3-2.500 7-2.500s7 1 7 2.500-3 2.500-7 2.500S5 7.500 5 6zM5 6v12c0 1.500 3 2.500 7 2.500s7-1 7-2.500V6M5 12c0 1.500 3 2.500 7 2.500s7-1 7-2.500", more: "M5 11a1 1 0 1 0 .1 0M12 11a1 1 0 1 0 .1 0M19 11a1 1 0 1 0 .1 0" };
$("icons").innerHTML = Object.entries(LINES).map(([k, d]) => `<symbol id="i-${k}" viewBox="0 0 24 24"><path d="${d}" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></symbol>`).join("")
  + `<symbol id="i-orb" viewBox="0 0 40 40"><circle cx="20" cy="20" r="18" fill="light-dark(#cfd0d1,#34373c)"/><path d="M20 2a18 18 0 0 1 0 36C27 32 29 26 29 20S27 8 20 2z" fill="light-dark(#bcbec0,#212327)"/><path d="M20 7 30 20 20 33 10 20z" fill="light-dark(#3a3c41,#d9dadb)"/><path d="M20 7 30 20 20 33z" fill="light-dark(#1f2023,#8d9198)"/><path d="M20 13 25 20 20 27 15 20z" fill="#fff"/></symbol>`;
const icon = k => `<svg aria-hidden="true"><use href="#i-${LINES[k] ? k : "doc"}"/></svg>`;
const keep = { get(k) { try { return JSON.parse(localStorage.getItem("app-" + k)); } catch { return null; } }, set(k, v) { try { localStorage.setItem("app-" + k, JSON.stringify(v)); } catch {} }, drop(k) { try { localStorage.removeItem("app-" + k); } catch {} } };
const hours = iso => (Date.now() - Date.parse(iso)) / 36e5, ago = iso => { const h = hours(iso); return h < 1 ? "under an hour ago" : h < 48 ? `${Math.floor(h)} h ago` : `${Math.floor(h / 24)} days ago`; };
const day = iso => { const [y, m, d] = iso.split("-"); return new Date(y, m - 1, d).toLocaleDateString([], { day: "numeric", month: "short" }); };
const money = d => d >= 10 ? d.toFixed(0) : d >= 1 ? d.toFixed(1).replace(/\.0$/, "") : d ? String(+d.toPrecision(2)) : "0";

// --- reading the project's files ---
const MENU = "app/menu.json", CRAFTS = "crafting/steps.json", MADE = "crafting/doc/page.json", SALES = "sales/my-listings/page.json";
const cache = new Map(), watchers = new Map(); let filesApi = null, found = false, prefix = "poe2/";
const wait = ms => new Promise(r => setTimeout(r, ms));
/* The line for the files service. It refuses reads that come in a bunch, so only a few go at once, and after a refusal one at a time. Nothing may ask beside the
   very first read of a device, which can ask for permission. What the open section waits for goes before everything else. */
const jobs = [], kin = name => name === "listings" ? "crafts" : name; let running = 0, room = keep.get("allowed") ? 4 : 1, most = 4;
const inLine = (job, who) => new Promise((ok, no) => { jobs.push({ job, who, ok, no }); pump(); });
function pump() { while (running < room && jobs.length) { const open = kin(where().nav), at = Math.max(0, jobs.findIndex(j => j.who.has(open) || j.who.has("shell"))), [{ job, ok, no }] = jobs.splice(at, 1); running++; job().then(ok, no).finally(() => { running--; pump(); }); } }
const BUSY = ["rate_limited", "changed", "unavailable"];
async function again(job) { for (let i = 0; ; i++) try { return await job(); } catch (e) { if (e?.code === "rate_limited") room = most = 1; if (!(BUSY.includes(e?.code) || e instanceof SyntaxError) || i >= 4) throw e; await wait(Math.min(Math.max(e.retryAfterMs || 700 * 2 ** i, 300), 15000)); } }
async function fetched(path, part) {
  filesApi ||= window.claude?.use("files"); const files = await filesApi; if (!files) { filesApi = null; throw { code: "unavailable", message: "no files service" }; }
  try { return await files.read(prefix + path, part); } catch (e) { if (e?.code === "not_granted") keep.set("allowed", false); if (found || e?.code !== "not_found") throw e;
    const folder = (await files.list()).entries.find(x => x.isDirectory && /(^|\/)poe2\/?$/.test(x.path)); if (!folder) throw e; prefix = folder.path.replace(/\/?$/, "/"); return await files.read(prefix + path, part); } }
const plain = async b => b[0] === 31 && b[1] === 139 ? new Uint8Array(await new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream("gzip"))).arrayBuffer()) : b; // a .gz file
/* Every file that was read stays on this device, in the browser's own database: { bytes, rev, at, mark }. Without one (a private window) the app works as if it were new. */
const disk = { open: () => disk.db ||= new Promise(ok => { try { const r = indexedDB.open("app-files", 1); r.onupgradeneeded = () => r.result.createObjectStore("files"); r.onsuccess = () => ok(r.result); r.onerror = () => ok(null); } catch { ok(null); } setTimeout(ok, 1500, null); }),
  async get(path) { try { const s = (await disk.open())?.transaction("files").objectStore("files"); return s && await new Promise((ok, no) => { const r = s.get(path); r.onsuccess = () => ok(r.result || null); r.onerror = no; }); } catch { return null; } },
  async set(path, kept) { try { (await disk.open())?.transaction("files", "readwrite").objectStore("files").put(kept, path); } catch {} },
  async tidy() { try { const r = (await disk.open())?.transaction("files", "readwrite").objectStore("files").openCursor(); if (r) r.onsuccess = () => { const c = r.result; if (!c) return; if (hours(c.value.at) > 24 * 45) c.delete(); c.continue(); }; } catch {} } };
const BIG = 100000; // a file bigger than this is first asked whether it changed
const read_ = async b => JSON.parse(new TextDecoder().decode(await plain(b)));
// The copy of a file on this device: { data, rev, at }, or null. Read once per visit.
const copies = new Map(), ages = new Map(); function copyOf(path) { if (!copies.has(path)) copies.set(path, disk.get(path).then(async k => k && ages.set(path, k.at) ? { ...k, data: await read_(k.bytes) } : null).catch(() => null)); return copies.get(path); }
const text = path => inLine(() => again(async () => { const got = new TextDecoder().decode((await fetched(path)).bytes); found = true; return got; }), new Set(["shell"])).catch(e => { report(path, e); throw e; });
const coming = new Map(), seen = new Map(); // seen: when each file was last read well
/* A file as it is now. The copy on this device is used only when the service says that the file hasn't changed, or when it was kept under the same `mark`, for a
   file whose index says which version it is. For something on the screen at once, that may be old for a moment: watch. */
function raw(path, fresh, mark, who = "shell") { if (coming.has(path)) { const c = coming.get(path); c.who.add(who); return c.p; } if (cache.has(path) && !fresh) return Promise.resolve(cache.get(path));
  const asks = new Set([who]), asked = performance.now();
  const p = (async () => { const kept = await copyOf(path); if (kept && mark != null && kept.mark === mark) { cache.set(path, kept.data); return kept.data; }
    let began; try { return await inLine(() => { began = performance.now(); return again(async () => {
      let same = false, got = null; const is = r => !!kept?.rev && r.revision === kept.rev; if (kept?.rev && kept.bytes.length > BIG) same = is(await fetched(path, { length: 1 })); if (!same) { got = await fetched(path); same = is(got); }
      const data = same ? kept.data : await read_(got.bytes), at = new Date().toISOString();
      if (!same || kept.mark !== mark) { const now = { bytes: got ? got.bytes : kept.bytes, rev: got ? got.revision : kept.rev, mark, at }; disk.set(path, now); copies.set(path, Promise.resolve({ ...now, data })); }
      if (path === MENU) keep.set("file " + path, { at, data }); else keep.drop("file " + path); // where copies were kept before
      if (!found) { found = true; keep.set("allowed", true); room = most; }
      cache.set(path, data); seen.set(path, Date.now()); speed.reads[path] = [Math.round(asked), Math.round(began - asked), Math.round(performance.now() - began), same ? 1 : 0]; return data; }); }, asks); }
    catch (e) { report(path, e); throw e; } })().finally(() => coming.get(path)?.p === p && coming.delete(path));
  coming.set(path, { p, who: asks }); return p; }
// The same with what Firefox saved on top (saved.js).
const read = async (path, fresh, mark, who) => Saved.over(path, await raw(path, fresh, Saved.plain(mark), who), mark);
const tell = (fn, d) => { try { fn(d); } catch (e) { console.error(e); report("a screen", e); } };
/* Shows the copy on this device at once and the file as it is now after it, if that is another one. A file that can't be read leaves the copy, and the promise still
   fails, so the caller knows. */
function watch(path, fn, who) { if (!watchers.has(path)) watchers.set(path, new Set()); watchers.get(path).add(fn); let told = null; const now = read(path, false, undefined, who);
  copyOf(path).then(k => { if (k && !told && !cache.has(path)) tell(fn, told = Saved.over(path, k.data)); });
  return now.then(d => { if (d !== told) tell(fn, told = d); }); }
async function refresh() { let failed = null;
  await Promise.all([...watchers].map(async ([path, fns]) => { try { const now = await read(path, true); fns.forEach(f => tell(f, now)); } catch (e) { failed ||= e; } })); return failed; }
// The last read that failed, saved so that an agent can see why: status/app.
function report(path, e) { console.warn(path, e); put("status/app", { at: new Date().toISOString(), path, code: String(e?.code || e?.name || "unknown"), said: String(e?.message || "").slice(0, 300) }); }
let retry, tries = 0;
function trouble(e) { if (e?.code === "not_found" && found) e = null; // other files can be read, so this copy just doesn't have that one
  clearTimeout(retry); $("problem").hidden = !e; if (!e) { tries = 0; return; }
  const no = e.code === "not_granted" || e.code === "not_found", olds = [MENU, ...watchers.keys()].filter(p => !seen.has(p)).map(p => ages.get(p)).filter(Boolean).sort();
  const why = no ? "This app isn’t allowed to read your PoE2 project’s files yet. Reload the page and allow it when asked." : `Some of your project’s files couldn’t be read just now (${esc(e.code || e.name || "unknown")}).${tries < 5 ? " The app keeps trying." : ""}`;
  $("problem").innerHTML = `<span>${why}${olds.length ? ` You’re looking at a copy from ${esc(ago(olds[0]))}.` : ""}</span><button id="retry">Try again</button>`;
  if (!no && tries < 5) retry = setTimeout(() => { tries++; start(); }, 10000 * 2 ** tries); }

// How long each section took, for whoever makes the app faster: status/speed. shown: nothing is waiting on the screen any more; still: nothing changed after that.
const VERSION = "now", speed = { reads: {}, opens: {} }; let timing = null;
function timed(key) { if (timing?.key === key) return; if (timing) told(); if (speed.opens[key]) return; timing = { key, from: Object.keys(speed.opens).length ? performance.now() : 0, shown: 0, still: 0 }; speed.opens[key] = [0, 0, 0]; look_(); timing.end = setTimeout(told, 20000); }
function look_() { const t = timing, el = t && [...$("main").children].find(x => !x.hidden); if (!el) return; const now = Math.round(performance.now() - t.from), waits = [...el.querySelectorAll(".skeleton, .skeleton-page, .wait, .pt-wait")].some(x => x.checkVisibility()) || !el.innerText.trim() && !el.querySelector("iframe"); if (waits) t.shown = 0; else t.shown ||= now; t.still = now; }
function told() { const t = timing; if (!t) return; timing = null; clearTimeout(t.end); speed.opens[t.key] = [Math.round(t.from), t.shown, t.still]; const doc = { ...speed, version: VERSION, at: new Date().toISOString(), wide: innerWidth, agent: navigator.userAgent.slice(0, 160) }; put("status/speed-" + VERSION + (innerWidth < 760 ? "-phone" : ""), structuredClone(doc)); }
new MutationObserver(look_).observe($("main"), { childList: true, subtree: true, attributes: true, attributeFilter: ["hidden"] });
for (const e of ["pointerdown", "keydown"]) addEventListener(e, () => timing && told(), true); // what the owner's own press changes isn't loading

// --- the store: pins, and what is ticked or typed on the pages that run in a frame ---
let store = null; const db = Promise.resolve(window.claude?.use("db")).then(d => store = d).catch(() => null);
let prefs = { pins: [], ...keep.get("prefs") };
const soon = (ms, p) => Promise.race([p, wait(ms)]);
const get = async path => { const d = await soon(8000, db), s = d && await soon(6000, d.doc(path).get().catch(() => null)); return s?.exists ? structuredClone(s.data()) : null; };
const queue = {}; // one write at a time per document, always the newest
async function put(path, doc) { const q = queue[path] ||= {}; q.next = doc; if (q.busy) return; q.busy = true;
  while (q.next) { const now = q.next; q.next = null; try { const d = await db; if (d) await d.doc(path).set(now); } catch { toast("That isn’t saved online. It is kept on this device."); } } q.busy = false; }
function savePrefs() { keep.set("prefs", prefs); put("prefs/app", prefs); }

// --- small services for the views ---
let toastTimer; function toast(words, undo, stay = 3500) { const t = $("toast"); t.textContent = words; if (undo) { const b = document.createElement("button"); b.textContent = "Undo"; b.onclick = () => { t.hidden = true; undo(); }; t.append(b); } t.hidden = false; clearTimeout(toastTimer); toastTimer = setTimeout(() => t.hidden = true, undo ? 9000 : stay); }
async function copy(words, said = "Copied") { try { await navigator.clipboard.writeText(words); toast(said); } catch { toast("Copying was refused. Select the text and press Ctrl+C."); } }
const href = (...parts) => "#" + parts.filter(p => p != null && p !== "").join("--"), go = (...parts) => { location.hash = href(...parts); };
let menu = { groups: [], pages: [] }, changing;
// `hidden` in the menu file: a section or page that is put away for now, and why. Nothing of it is deleted, and taking the line out brings it back.
const off = id => menu.hidden?.[id] || "", taken = m => ({ ...m, pages: m.pages.filter(p => !m.hidden?.[p.id]) });
const ctx = { off, read, watch, db, go, href, toast, copy, title: t => { $("title").textContent = t; document.title = t; }, changed: () => { clearTimeout(changing); changing = setTimeout(() => { drawMenu(); if (current === "home") shown.home.view.draw(); }, 60); } };

// What one section gets: the same services, with its name on what it reads, and its own waiting page.
const lent = name => ({ ...ctx, read: (path, fresh, mark) => read(path, fresh, mark, kin(name)), watch: (path, fn) => watch(path, fn, kin(name)), waiting: (parts, other) => Bones.page(other || name, parts), bones: Bones.part });

// --- what can be opened ---
const page = id => menu.pages.find(p => p.id === id);
const NAV = [["home", "Home", "home"], ["crafts", "Crafts", "craft"], ["listings", "Listings", "tag"], ["builds", "Builds", "build"], ["gear", "Gear", "helm"], ["campaign", "Campaign", "chest"], ["money", "Money", "coins"], ["wombgifts", "Wombgifts", "tree"], ["atlas", "Atlas", "map"], ["tests", "Questions", "help"], ["guides", "Guides", "book"], ["data", "Database", "data"]];
const FEW = 4; // so many sections stand in a phone's bottom bar; the others are behind its More button
const there = id => !off(id) && (Views[id] || !["listings", "money", "wombgifts", "atlas", "campaign", "gear", "data"].includes(id)); // Listings is inside the craft page until it has a view here
const tile = p => `<article class="card tile">${icon(p.icon)}<a href="${href("guide", p.id)}">${esc(p.title)}</a><button class="btn icon" data-pin="${esc(p.id)}" aria-pressed="${prefs.pins.includes(p.id)}" aria-label="Pin ${esc(p.title)}" title="Pin to the menu">${icon("pin")}</button><p>${esc(p.blurb)}<small>${p.updated ? "Updated " + esc(day(p.updated)) : ""}${p.note ? `. ${esc(p.note)}` : ""}</small></p></article>`;

Views.home = { mount(el) { const at = { crafts: null, made: null, sales: null }; const bad = {}; // bad: the files that couldn’t be read
  const rate = u => u === "divine" ? 1 : at.made?.sold?.[{ chaos: "Chaos Orb", exalted: "Exalted Orb" }[u]] || 0, worth = p => p?.amount ? p.amount * rate(p.unit) : 0;
  const age = iso => { const l = !iso || hours(iso) >= (at.made?.stale_hours || 24) ? "hot" : hours(iso) >= (at.made?.old_hours || 12) ? "warn" : "ok"; return `<span class="chip ${l}">${l === "hot" ? "Prices out of date: " : "Priced "}${iso ? ago(iso) : "unknown"}</span>`; };
  const craftHref = id => Views.crafts ? href("crafts", "recipe", id) : href("crafts");
  // What stands here follows the owner's own marks, so it waits for them rather than show something else first.
  const pending = name => Views[name] && (!shown[name] || shown[name].view?.home?.()?.waiting), gone = () => Object.keys(at).some(k => !at[k] && !bad[k]) || !bad.crafts && !off("crafts") && pending("crafts") || !bad.sales && pending("listings");
  function next() { const own = shown.crafts?.view?.home?.()?.ids, ids = own || (at.crafts?.next || []).map(n => n.id), list = !at.crafts ? [] : ids.map(id => at.crafts.crafts.find(c => c.id === id)).filter(Boolean), [c, ...rest] = list; if (!c) return at.crafts ? `<div class="empty"><p>No craft is planned right now.</p></div>` : "";
    const pay = [...new Set((c.buy || []).filter(b => b.count !== "instead" && b.most).map(b => b.most))].slice(0, 2).join(" or ");
    return `<section class="next"><p>${own ? "Craft this now" : "First in your craft plan"}</p><h2>${esc(c.name)}</h2><div>${age(c.priced_at)}</div><dl>${pay ? `<div><dt>Most to pay for a base</dt><dd>${esc(pay)}</dd></div>` : ""}<div><dt>Spend</dt><dd>${esc(c.spend)}</dd></div><div><dt>List at</dt><dd>${esc(c.list_at)}</dd></div></dl><div><a class="btn main" href="${craftHref(c.id)}">${Views.crafts ? "Open recipe" : "Open crafts"}</a></div></section>
    ${rest.length ? `<section class="card"><div class="head"><h2>After that</h2><a class="btn quiet" href="#crafts">All crafts</a></div>${rest.slice(0, 5).map(r => `<a class="line" href="${craftHref(r.id)}"><div><b>${esc(r.name)}</b><small>Spend ${esc(r.spend)}${r.list_at ? `. List at ${esc(r.list_at)}` : ""}</small></div>${hours(r.priced_at) >= 24 ? age(r.priced_at) : ""}</a>`).join("")}</section>` : ""}`; }
  function sales() { const s = at.sales; if (!s || !at.made) return "";
    const days = [...Array(7)].map((_, i) => { const d = new Date(); d.setHours(0, 0, 0, 0); d.setDate(d.getDate() - 6 + i); return { d, sum: 0, n: 0 }; }), mine = shown.listings?.view?.home?.();
    // The Listings view also knows what was marked sold by hand, so a bar holds the same items as the day it opens.
    for (const x of mine?.sold ?? s.sold.map(x => ({ at: x.at, worth: worth(x.price) }))) { const d = new Date(x.at); d.setHours(0, 0, 0, 0); const hit = days.find(y => +y.d === +d); if (hit) { hit.sum += x.worth; hit.n++; } }
    const top = Math.max(1, ...days.map(x => x.sum)), told = Object.entries(s.advice || {}).map(([id, a]) => ({ a, item: s.items.find(i => i.id === id) })).filter(x => x.item && (!x.a.after || Date.parse(x.a.after) <= Date.now()) && x.a.price.text !== x.item.price.text);
    const advice = mine?.reprice ?? told.map(({ a, item }) => ({ called: item.name || "", name: item.base, from: item.price.text, to: a.price.text, why: a.why }));
    return `<section class="card"><div class="head"><h2>Sold in the last seven days</h2></div><div class="figs"><div><b>${money(days.reduce((t, x) => t + x.sum, 0))}</b>div sold</div><div><b>${mine?.on ?? s.items.length}</b>on sale</div><div><b>${money(mine?.asked ?? s.items.reduce((t, x) => t + worth(x.price), 0))}</b>div asked</div></div>
      <div class="bars">${days.map((x, i) => { const tag = x.n && Views.listings ? "a" : "div", say = `${x.d.toLocaleDateString([], { weekday: "long" })}: ${x.n} sold, ${money(x.sum)} div`;
        return `<${tag} class="${i === 6 ? "now" : ""}" ${tag === "a" ? `href="${href("listings", "history", x.d.toLocaleDateString("sv"))}" aria-label="${esc(say)}"` : ""}><b>${x.sum ? money(x.sum) : ""}</b><i style="height:${66 * x.sum / top}%"></i>${i === 6 ? "Today" : x.d.toLocaleDateString([], { weekday: "short" })}</${tag}>`; }).join("")}</div><p><small>Press a day to see what sold. Listings read ${ago(s.read_at)}. Chaos and exalted are counted at today’s exchange price.</small></p></section>
      ${advice.length ? `<section class="card"><div class="head"><h2>Change these prices</h2><a class="btn quiet" href="${Views.listings ? "#listings" : "#crafts"}">Open listings</a></div>${advice.map(x => `<div class="line ask"><div><b>${esc(x.called || x.name)}</b><small>${x.called ? `${esc(x.name)}<br>` : ""}${esc(x.why)}</small></div>${x.called ? `<button class="btn" data-copy="${esc(x.called)}" aria-label="Copy the name ${esc(x.called)}">Copy name</button>` : ""}<span class="num">${esc(x.from)} → ${esc(x.to)}</span></div>`).join("")}</section>` : ""}`; }
  function draw() { const want = [...new Set([...prefs.pins, ...(keep.get("recent") || []), ...menu.pages.filter(p => p.first).map(p => p.id)])].map(page).filter(p => p && p.group !== "archive").slice(0, 6);
    if (gone()) { el.innerHTML = Bones.page("home"); return; } el.innerHTML = `<div class="home">${bad.crafts && !at.crafts ? `<div class="empty"><p>Your crafts and sales show here once the app can read the project’s files.</p></div>` : `${off("crafts") ? sales() : `<div class="two"><div class="home">${next()}</div><div class="home">${sales()}</div></div>`}`}${want.length ? `<section><div class="head"><h2>Guides and tools</h2><a class="btn quiet" href="#guides">All guides</a></div><div class="grid">${want.map(tile).join("")}</div></section>` : ""}</div>`; }
  for (const [k, path] of [["crafts", CRAFTS], ["made", MADE], ["sales", SALES]]) watch(path, d => { at[k] = d; delete bad[k]; draw(); }).catch(() => { bad[k] = true; draw(); });
  return { route() { ctx.title("Home"); draw(); }, draw }; } };

Views.guides = { mount(el) { let words = "", old = false;
  el.className = "guides"; el.innerHTML = `<div class="tools"><input id="g-q" type="search" placeholder="Filter by name or topic" aria-label="Filter guides"><div class="seg" role="group" aria-label="Which pages"><button data-old="" aria-pressed="true">Current</button><button data-old="1" aria-pressed="false">Archive</button></div></div><div id="g-list"></div>`;
  const draw = () => { const hit = p => words.toLowerCase().split(/\s+/).every(w => `${p.title} ${p.blurb}`.toLowerCase().includes(w)), groups = menu.groups.filter(g => !!g.old === old).map(g => ({ ...g, pages: menu.pages.filter(p => p.group === g.id && hit(p)) })).filter(g => g.pages.length);
    $("g-list").innerHTML = groups.length ? groups.map(g => `<section><h2>${esc(g.name)}</h2>${g.about ? `<p class="dim" style="margin:-8px 0 12px">${esc(g.about)}</p>` : ""}<div class="grid">${g.pages.map(tile).join("")}</div></section>`).join("") : menu.pages.length ? `<section class="empty"><p>Nothing here matches “${esc(words)}”.</p></section>` : Bones.part.topics(); };
  el.addEventListener("input", e => { if (e.target.id === "g-q") { words = e.target.value.trim(); draw(); } });
  el.addEventListener("click", e => { const b = e.target.closest("[data-old]"); if (b) { old = !!b.dataset.old; el.querySelectorAll("[data-old]").forEach(x => x.setAttribute("aria-pressed", x === b)); draw(); } });
  return { route() { ctx.title("Guides and tools"); draw(); }, draw }; } };

// A page kept in the project's files, run in a frame of its own. Its memory is this app's store, so ticks follow him from PC to phone.
const frames = new Map(), looks = () => matchMedia("(prefers-color-scheme: dark)").matches;
const isDark = () => { const r = document.documentElement.dataset, t = r.look || r.theme; return t ? t === "dark" : looks(); };
const inside = (id, state) => `<script>(()=>{const s=${JSON.stringify(state).replace(/</g, "\\u003c")},say=m=>parent.postMessage(m,"*"),save=()=>say({page:"${id}",state:s});
Object.defineProperty(window,"localStorage",{configurable:true,value:{getItem:k=>Object.hasOwn(s,k)?s[k]:null,setItem(k,v){v=String(v);if(s[k]!==v){s[k]=v;save()}},removeItem(k){delete s[k];save()},clear(){for(const k in s)delete s[k];save()},key:i=>Object.keys(s)[i]??null,get length(){return Object.keys(s).length}}});
addEventListener("message",e=>{if(e.source===parent&&e.data?.theme)document.documentElement.dataset.theme=e.data.theme});
addEventListener("click",e=>{const a=e.target.closest?.("a[href]");if(!a)return;const h=a.getAttribute("href");if(/^https:/.test(h)){e.preventDefault();say({open:a.href})}else if(h[0]==="#"){const t=document.getElementById(h.slice(1));if(t){e.preventDefault();if(t.tagName==="DETAILS")t.open=true;t.scrollIntoView()}}});
addEventListener("keydown",e=>{if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==="k"){e.preventDefault();say({find:1})}})})()<\/script>`;
// What others write for such a page (its `feed`, a document in the store), told to it when it opens and at each change. It never touches the page's own memory.
async function feed(p, f) { const d = await db; let last = null; const tell = () => last && f.contentWindow?.postMessage({ feed: last }, "*"); f.addEventListener("load", tell);
  const off = d?.collection("pages").onSnapshot(s => { if (frames.get(p.id) !== f) return off?.(); const x = s.docs.find(x => x.id === p.feed)?.data(); if (x) { last = structuredClone(x); tell(); } }, () => {}); }
async function openPage(el, p) {
  el.innerHTML = Bones.page("guide");
  try { const [html, css, saved] = await Promise.all([text(p.file), Promise.all((p.css || []).map(text)).then(l => l.join("")), get("pages/" + p.id)]), local = keep.get("page-" + p.id);
    const state = local && (!saved || local.at > saved.at) ? local.state : saved?.state || {}, f = document.createElement("iframe"); // the newer of the two
    f.className = "frame"; f.title = p.title; f.setAttribute("sandbox", "allow-scripts allow-forms allow-popups allow-popups-to-escape-sandbox"); f.allow = "clipboard-write";
    let doc = html.replace(/<html\b/i, `<html data-theme="${isDark() ? "dark" : "light"}"`); doc = /<head[^>]*>/i.test(doc) ? doc.replace(/<head[^>]*>/i, m => m + inside(p.id, state)) : inside(p.id, state) + doc;
    f.srcdoc = css ? doc.replace(/<\/head>/i, m => `<style>${css}</style>${m}`) : doc; frames.set(p.id, f); el.replaceChildren(f); if (p.feed) feed(p, f);
  } catch (e) { el.innerHTML = `<div class="empty" style="margin:26px 16px"><p>${esc(p.title)} couldn’t be opened just now.</p><p class="row" style="justify-content:center"><button data-retry>Try again</button>${p.link ? `<a class="btn" href="${esc(p.link)}" target="_blank" rel="noopener">Open the original page</a>` : ""}</p></div>`; el.querySelector("[data-retry]").onclick = () => openPage(el, p); } }
addEventListener("message", e => { const m = e.data; if (!m || ![...frames.values()].some(f => f.contentWindow === e.source)) return;
  if (m.find) return search(); if (typeof m.open === "string" && m.open.startsWith("https://")) { const a = document.createElement("a"); a.href = m.open; a.target = "_blank"; a.rel = "noopener"; document.body.append(a); a.click(); a.remove(); return; }
  if (m.page && m.state && frames.get(m.page)?.contentWindow === e.source) { const doc = { state: m.state, at: new Date().toISOString() }; keep.set("page-" + m.page, doc); put("pages/" + m.page, doc); } });

// Another artifact, live inside this one: documents, and pages that keep their own data.
async function openLive(el, p) {
  el.innerHTML = `<div class="frame"><div class="empty" style="margin:26px 16px"><p>${esc(p.title)}</p><p><a class="btn main" href="${esc(p.link)}" target="_blank" rel="noopener">Open it in its own tab</a></p></div></div>`;
  const embed = await window.claude?.use("embed"); try { await embed?.render?.(el.firstChild, { server: "Artifacts", tool: "render_artifact", input: { slug: p.link } }); } catch {} }

// --- addresses ---
const shown = {}, places = {}; let current = "";
function where() { let parts = location.hash.slice(1).split("--").map(p => { try { return decodeURIComponent(p); } catch { return p; } }), [name] = parts; if (!name) parts = [name = "home"];
  const to = name === "guide" && page(parts[1])?.to; if (to && Views[to[0]]) return { key: to[0], parts: to.slice(1), nav: to[0] }; // a page that became part of a section
  if (name === "guide" && page(parts[1])) return { key: "guide--" + parts[1], page: page(parts[1]), parts: [], nav: "guides" };
  if (name === "guide" && !menu.pages.length) return { key: "wait", nav: "guides" };
  if (off(name)) return { key: "off--" + name, off: name, parts: [], nav: name };
  if (Views[name]) return { key: name, parts: parts.slice(1), nav: name };
  if (menu.stand_ins?.[name]) return { key: name, page: { id: name, kind: "live", ...menu.stand_ins[name] }, parts: [], nav: name };
  return !menu.pages.length && NAV.some(n => n[0] === name) ? { key: "wait", nav: name } : { key: "home", parts: [], nav: "home" }; }
function mount(name, s) { s.el.className = name; s.view = Views[name].mount(s.el, lent(name)); return s; }
// The sections he hasn’t opened yet are made ready out of sight, for the search box, the menu’s counts and the start page.
// One after another, whenever the browser has nothing better to do: the crafts first, which the start page and the counts need.
const mountHidden = name => { const el = document.createElement("div"); el.hidden = true; $("main").append(el); try { mount(name, shown[name] = { el }); } catch (e) { el.remove(); delete shown[name]; console.error(e); } };
const unopened = () => ["crafts", "listings", ...Object.keys(Views)].filter(name => Views[name] && !shown[name]); let idle = false;
function ready(now) { if (now) { unopened().forEach(mountHidden); drawMenu(); shown.home?.view.draw(); return; } if (idle) return; idle = true;
  (window.requestIdleCallback || setTimeout)(() => { idle = false; const [name] = unopened(); if (!name) { disk.tidy(); return; } mountHidden(name); ctx.changed(); ready(); }, { timeout: 1500 }); }
function route() { const w = where(), main = $("main"); if (current) places[current] = scrollY;
  for (const s of Object.values(shown)) s.el.hidden = true;
  let s = shown[w.key]; const fresh = !s || !s.seen;
  if (!s) { s = shown[w.key] = { el: document.createElement("div") }; main.append(s.el); if (w.key === "wait") s.el.innerHTML = Bones.page(where().nav === "guides" ? "guide" : w.nav); else if (w.off) s.el.innerHTML = `<div class="empty"><p>${esc(off(w.off))}</p><p><a class="btn" href="#home">Go to the start page</a></p></div>`; else if (w.page) (w.page.kind === "live" ? openLive : openPage)(s.el, w.page); else mount(w.key, s); }
  s.el.hidden = false; s.seen = true; main.classList.toggle("full", !!(w.page || s.view?.full || w.key === "wait" && w.nav === "guides")); $("first")?.remove();
  if (w.off) ctx.title(NAV.find(n => n[0] === w.off)?.[1] || ""); else if (w.page) { ctx.title(w.page.title); if (w.page.id !== w.nav) { keep.set("recent", [w.page.id, ...(keep.get("recent") || []).filter(x => x !== w.page.id)].slice(0, 6)); } } else s.view?.route?.(w.parts);
  const deep = !w.off && (w.parts?.length || 0) > 0 || w.nav !== w.key && !w.off; $("back").hidden = !deep || w.key === "wait"; const up = s.view?.up?.(w.parts); if (up === null) $("back").hidden = true; // a view can name another page above this one, or none
  $("back").querySelector("span").textContent = up?.label || NAV.find(n => n[0] === w.nav)?.[1] || "Back"; $("back").onclick = () => go(...(up?.parts || [w.nav])); // the page it names, not the last address: that may be another tab of the same build
  timed(w.key); drawMenu(w.nav); const key = w.key + (w.parts?.length ? "--" + w.parts.join("--") : ""); if (current !== key) scrollTo(0, fresh ? 0 : places[key] || 0); if (current !== key) $("palette").open && $("palette").close(); current = key; }
function drawMenu(on = where().nav) { const all = NAV.filter(([id]) => there(id)), count = id => shown[id]?.view?.home?.()?.count, badge = n => n ? `<span class="n">${esc(n)}</span>` : "", rest = all.slice(FEW);
  const entry = ([id, name, i], late) => `<a class="go${late ? " late" : ""}" href="#${id}" ${id === on ? 'aria-current="page"' : ""}>${icon(i)}<span>${name}</span>${badge(count(id))}</a>`;
  $("nav").innerHTML = all.map((n, i) => entry(n, i >= FEW)).join("") + `<button id="more" class="go" aria-haspopup="dialog" ${rest.some(([id]) => id === on) ? 'aria-current="page"' : ""}>${icon("more")}<span>More</span>${badge(rest.reduce((t, [id]) => t + (+count(id) || 0), 0))}</button>`;
  $("rest").innerHTML = rest.map(n => entry(n)).join("");
  const pins = prefs.pins.map(page).filter(Boolean); $("pins-h").hidden = !pins.length; $("pins").innerHTML = pins.map(p => `<a class="go" href="${href("guide", p.id)}">${icon(p.icon)}<span>${esc(p.title)}</span></a>`).join(""); }
addEventListener("hashchange", route);

// --- search ---
let index = [], picked = 0, hits = [];
function search() { const box = $("palette"); if (box.open) return; $("q").value = ""; box.showModal(); $("q").focus(); ready(true); gatherIndex(); }
function gatherIndex() { index = NAV.filter(([id]) => there(id)).map(([id, title]) => ({ title, sub: "", kind: "Section", parts: [id] })).concat(menu.pages.map(p => ({ title: p.title, sub: p.blurb, kind: menu.groups.find(g => g.id === p.group)?.old ? "Archive" : "Guide", parts: ["guide", p.id] })));
  for (const [id, , ] of NAV) if (!off(id)) for (const r of shown[id]?.view?.search?.() || []) index.push({ kind: NAV.find(n => n[0] === id)[1], ...r });
  results();
  if (!off("crafts") && !shown.crafts?.view?.search) read(CRAFTS).then(d => { index.push(...d.crafts.filter(c => c.status !== "old").map(c => ({ title: c.name, sub: c.list_at ? `List at ${c.list_at}` : "", kind: "Craft", parts: Views.crafts ? ["crafts", "recipe", c.id] : ["crafts"] }))); results(); }).catch(() => {});
  if (!shown.builds?.view?.search) read("build-gallery/data/index.json").then(d => { index.push(...d.builds.map(b => ({ title: b.name, sub: b.cls || "", kind: "Build", parts: Views.builds ? ["builds", b.id] : ["builds"] }))); results(); }).catch(() => {}); }
function results() { const words = $("q").value.toLowerCase().split(/\s+/).filter(Boolean), score = r => { const t = r.title.toLowerCase(), all = `${t} ${(r.sub || "").toLowerCase()} ${r.kind.toLowerCase()}`; if (!words.every(w => all.includes(w))) return 0; return 1 + words.filter(w => t.includes(w)).length * 2 + (words.length && t.startsWith(words[0]) ? 3 : 0) - (r.kind === "Archive" ? 1 : 0); };
  hits = index.map((r, i) => [words.length ? score(r) : r.kind === "Section" || prefs.pins.includes(r.parts[1]) ? 1 : 0, i, r]).filter(x => x[0]).sort((a, b) => b[0] - a[0] || a[1] - b[1]).slice(0, 40).map(x => x[2]); picked = 0; drawHits(); }
function drawHits() { $("hits").innerHTML = hits.map((r, i) => `<a id="hit-${i}" role="option" aria-selected="${i === picked}" href="${esc(href(...r.parts))}"><span>${esc(r.title)}${r.sub ? `<small>${esc(r.sub)}</small>` : ""}</span><span class="chip">${esc(r.kind)}</span></a>`).join("") || `<div class="empty" style="border:0">Nothing matches “${esc($("q").value)}”.</div>`; $("q").setAttribute("aria-activedescendant", hits.length ? "hit-" + picked : ""); $("hit-" + picked)?.scrollIntoView({ block: "nearest" }); }
$("q").addEventListener("input", results);
$("q").addEventListener("keydown", e => { const by = { ArrowDown: 1, ArrowUp: -1 }[e.key]; if (by && hits.length) { e.preventDefault(); picked = (picked + by + hits.length) % hits.length; drawHits(); } if (e.key === "Enter" && hits[picked]) { e.preventDefault(); $("hit-" + picked).click(); } });
$("hits").addEventListener("click", e => e.target.closest("a") && $("palette").close());
$("palette").addEventListener("click", e => e.target === $("palette") && $("palette").close());

// --- the rest of the controls ---
const LOOKS = { "": "automatic", light: "light", dark: "dark" };
function look(set) { if (set !== undefined) keep.set("look", set); const l = keep.get("look") || ""; if (l) document.documentElement.dataset.look = l; else delete document.documentElement.dataset.look; $("look").querySelector("span").textContent = "Colours: " + LOOKS[l]; frames.forEach(f => f.contentWindow?.postMessage({ theme: isDark() ? "dark" : "light" }, "*")); if (set !== undefined) toast("Colours: " + LOOKS[l]); }
const turn = () => { const k = Object.keys(LOOKS); look(k[(k.indexOf(keep.get("look") || "") + 1) % 3]); }; $("look").onclick = $("look2").onclick = turn;
new MutationObserver(() => look()).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] }); matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => look());
$("find").onclick = search;
$("nav").addEventListener("click", e => e.target.closest("#more") && $("rest").showModal());
$("rest").addEventListener("click", e => (e.target === $("rest") || e.target.closest("a")) && $("rest").close());
/* The refresh button reads the project's files, and in the installed app also what Firefox saved on this PC. That is in at most once a minute: the add-on writes a listing the moment
   it is looked at, reading takes about a second, and each time is one write to the store. The files are read on every press. */
const clock = iso => new Date(iso).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }), some = (n, one) => `${n} new ${one}${n === 1 ? "" : "s"}`;
let calm; function drawSaved() { const left = Saved.left(), at = Saved.at, day_ = at && hours(at) > 12 ? day(new Date(at).toLocaleDateString("sv")) + ", " : ""; clearTimeout(calm); $("saved").hidden = !at; if (!at) return;
  $("saved").textContent = `Firefox ${day_}${clock(at)}${left ? `, again at ${new Date(Date.parse(at) + Saved.COOLDOWN).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" })}` : ""}`; if (left) calm = setTimeout(drawSaved, left + 50); }
const retell = () => { for (const path of Saved.paths) if (cache.has(path)) watchers.get(path)?.forEach(f => tell(f, Saved.over(path, cache.get(path)))); };
const HAD = "saved listings"; // their name among the copies on this device
async function restore() { const was = Saved.at, [doc, here] = await Promise.all([get("status/fresh"), disk.get(HAD).then(k => k && read_(k.bytes)).catch(() => null)]); Saved.put(doc, here); if (Saved.at !== was) retell(); drawSaved(); }
$("again").onclick = async () => { $("again").disabled = true; let words = "Everything is up to date.", bad = "";
  try { const desktop = await Promise.resolve(window.claude?.use("desktop")).catch(() => null), pc = !!desktop?.fs, left = Saved.left(), found = pc && !left ? Saved.look(desktop).catch(e => ({ e })) : null, e = await refresh(); trouble(e);
    if (!pc) { await restore(); words += `${Saved.at ? ` Firefox was last read at ${clock(Saved.at)}.` : ""} To read it again, press this in the installed app on your PC.`; }
    else if (left) words += ` Firefox can be read again in ${Math.ceil(Saved.left() / 1000)} seconds.`;
    else { const got = await found; if (got.e) throw got.e; const n = await Saved.take(got, (path, mark) => raw(path, mark != null || !(Date.now() - seen.get(path) < 30000), mark));
      put("status/fresh", Saved.doc); disk.set(HAD, { bytes: new TextEncoder().encode(JSON.stringify(Saved.listings)), at: Saved.at }); retell(); drawSaved();
      words = n.sales || n.listings ? `From Firefox: ${[n.sales && some(n.sales, "sale"), n.listings && some(n.listings, "listing")].filter(Boolean).join(" and ")}.` : "Everything is up to date. Nothing new from Firefox."; }
    if (!$("problem").hidden) words = words.replace(/^Everything is up to date\. ?/, ""); }
  catch (e) { console.warn(e); const m = String(e?.message || e?.code || e); bad = /^EPERM/.test(m) ? "The app isn’t allowed to read what Firefox saved. Right-click its title bar, choose Permissions, and turn on full access." : /add-on isn't set up/.test(m) ? "The Firefox add-on isn’t set up on this PC." : `What Firefox saved couldn’t be read: ${m.slice(0, 120)}`; }
  $("again").disabled = false; if (bad || words) toast(bad || words, null, bad || words.length > 60 ? 8000 : 3500); };
document.addEventListener("click", e => { const c = e.target.closest("[data-copy]"); if (c) return copy(c.dataset.copy, `Copied “${c.dataset.copy}”`); if (e.target.id === "retry") { filesApi = null; start(); } const b = e.target.closest("[data-pin]"); if (!b) return; const id = b.dataset.pin, on = prefs.pins.includes(id); prefs.pins = on ? prefs.pins.filter(x => x !== id) : [...prefs.pins, id]; savePrefs(); drawMenu(); shown.home?.view.draw(); shown.guides?.view.draw(); toast(on ? "Taken out of the menu" : "Pinned to the menu"); document.querySelector(`main>div:not([hidden]) [data-pin="${CSS.escape(id)}"]`)?.focus(); });
document.addEventListener("keydown", e => { if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); search(); } else if (e.key === "/" && !/^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName)) { e.preventDefault(); search(); } });
const open = () => { if (shown.wait) { shown.wait.el.remove(); delete shown.wait; } shown.home?.view.draw(); route(); if (current === "home") for (const name of ["crafts", "listings"]) if (Views[name] && !shown[name]) mountHidden(name); /* its first card is theirs */ ready(); if ($("palette").open) gatherIndex(); };
async function start() { let e = null, shownMenu = false; // shownMenu: the page stands already, drawn from the same menu
  const had = !menu.pages.length && keep.get("file " + MENU); if (had?.data?.pages) { menu = taken(had.data); ages.set(MENU, had.at); open(); } // the menu as it was last time, at once
  try { const now = taken(await read(MENU, true)); shownMenu = JSON.stringify(now) === JSON.stringify(menu) && !!shown[where().key]; menu = now; } catch (x) { e = x; }
  if (menu.pages.length && !shownMenu) open(); // what was asked for already comes by itself; only what failed before is asked for again
  const missed = [...watchers.keys()].filter(p => !seen.has(p) && !coming.has(p)); if (missed.length) e = await refresh() || e; else if (!e) e = (await Promise.allSettled([...coming.values()].map(c => c.p))).find(x => x.status === "rejected")?.reason || null;
  trouble(e); }
look(); route(); start(); restore(); setInterval(() => document.hidden || refresh(), 300000);
get("prefs/app").then(p => { if (p) { prefs = { ...prefs, ...p }; keep.set("prefs", prefs); drawMenu(); shown.home?.view.draw(); shown.guides?.view.draw(); } }).catch(() => {});
}
