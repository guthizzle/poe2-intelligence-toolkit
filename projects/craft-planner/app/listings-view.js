// The Listings view of the owner's app: reads the last check of the listings and the owner's marks on them, and gives both to listings.js, which draws them.
// Load listing.js and listings.js first.
{
const Views = globalThis.Views || (globalThis.Views = {}), SALES = "sales/my-listings/page.json";
const $ = i => document.getElementById("cp-" + i), esc = t => String(t ?? "").replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const hours = iso => (Date.now() - Date.parse(iso)) / 36e5, ago = iso => { const h = hours(iso); return h < 1 ? "under an hour ago" : h < 48 ? `${Math.floor(h)} h ago` : `${Math.floor(h / 24)} days ago`; };
const when = iso => new Date(iso).toLocaleString([], { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
const level = iso => !iso || isNaN(Date.parse(iso)) || hours(iso) >= 24 ? "stale" : hours(iso) >= 12 ? "old" : "fresh", TONE = { stale: "hot", old: "warn", fresh: "" }; // the limits measured in tools/prices.py
const money = d => d >= 10 ? d.toFixed(0) : d >= 1 ? d.toFixed(1).replace(/\.0$/, "") : d >= 1e-4 ? String(+d.toPrecision(2)) : "0";

Views.listings = { mount(el, ctx) {
  let file = null, items = {}, ready = false, asked = false, late = false, db = null, problem = "", saveProblem = "", open = null, held = 0, recorded = null, taken = "";
  // Several changes in one go are drawn once.
  const hold = f => { held++; try { return f(); } finally { held--; draw(); } };
  const waiting = {}, busy = {}, kept = "cp-items";
  async function push(id) { if (busy[id]) return; busy[id] = true;
    while (waiting[id]) { const doc = waiting[id]; delete waiting[id];
      try { if (db) await db.doc("items/" + id).set(doc); else localStorage.setItem(kept, JSON.stringify(items)); saveProblem = ""; }
      catch { if (!waiting[id]) waiting[id] = doc; saveProblem = "Your last change isn’t saved yet."; draw(); break; } }
    busy[id] = false; }
  const save = (id, doc) => { if (!ready) return; items[id] = doc; waiting[id] = structuredClone(doc); push(id); draw(); };
  const sales = Listings({ $, esc, money, ago, when, level, tone: l => TONE[l], draw, to: (...parts) => esc(ctx.href("listings", ...parts)), copy: (...x) => ctx.copy(...x), toast: (...x) => ctx.toast(...x), save, rate: u => u === "divine" ? 1 : file?.rates?.[u] || 0, state: () => ({ file, items, ready }) });
  // Nothing is drawn from half of what it needs. late: the store is slow or can't be read, so the page goes on without it.
  const there = () => (ready || late) && (!!file || asked);
  const note = () => { const lines = [problem, saveProblem].filter(Boolean); return `<div role="status" class="note">${lines.length ? `<div class="alert old">${lines.map(l => `<p>${esc(l)}</p>`).join("")}<button class="btn" data-do="again">Try again</button></div>` : ""}</div>`; };
  function draw() { if (held || !open) return; const f = el.contains(document.activeElement) ? document.activeElement : null, id = f?.id, text = f?.value, at = f?.selectionStart;
    el.innerHTML = note() + (there() ? sales.view(open) : ctx.waiting?.(open, "listings") ?? '<div class="skeleton" style="height:180px"></div>'); const rec = el.querySelector("[data-rec]"); if (rec) window.Recorder.mount(rec, ctx, CRAFTED);
    const again = id && document.getElementById(id); // what is being typed stays, with its focus
    if (again) { if (again.matches("[inputmode], textarea, input[type=search]")) again.value = text; again.focus({ preventScroll: true }); try { again.setSelectionRange(at, at); } catch {} }
    ctx.changed?.(); }

  const load = async () => { try { file = await ctx.read(SALES); problem = ""; } catch (e) { problem = e?.code === "not_granted" ? "The app isn’t allowed to read your listings yet." : e?.code === "not_found" ? "" : "Your listings couldn’t be read just now."; } asked = true; draw(); };
  async function store() { const slow = setTimeout(() => { late = true; if (!ready) saveProblem = "Your marks are slow to load. You can read everything meanwhile."; draw(); }, 10000);
    db = await Promise.resolve(ctx.db).catch(() => null);
    if (!db) { clearTimeout(slow); try { items = JSON.parse(localStorage.getItem(kept)) || {}; } catch {} ready = true; saveProblem = "Marks are kept on this device only: the shared store isn’t available here."; return draw(); }
    db.collection("items").onSnapshot(s => { const now = Object.fromEntries(s.docs.map(d => [d.id, d.data()])); for (const id in items) if (busy[id] || waiting[id]) now[id] = items[id];
      if (s.metadata?.fromCache && !ready && !late) return; clearTimeout(slow); items = now; if (!ready) saveProblem = ""; ready = true; crafted(); draw(); }, () => { clearTimeout(slow); late = true; saveProblem = "Your listings’ marks couldn’t be read."; draw(); });
    db.collection("lists").onSnapshot(s => { recorded = s.docs.find(d => d.id === CRAFTED.id)?.data() || null; crafted(); }, () => {}); }
  // The recorder's finished crafts come in once each: the save that was taken is written down.
  function crafted() { const l = recorded; if (!ready || !l?.savedAt || l.savedAt === l.taken || l.savedAt === taken) return; taken = l.savedAt;
    const texts = (l.items || []).filter(i => !(i.at <= l.taken)).map(i => i.text); if (texts.length) hold(() => sales.add(texts.join("\n"), { craft: true }));
    const { id, ...about } = CRAFTED; db.doc("lists/" + id).set({ ...about, ...l, taken }).catch(() => { taken = ""; }); }

  el.classList.add("listings"); sales.on(el);
  el.addEventListener("click", e => { if (e.target.closest("[data-do=again]")) { load(); Object.keys(waiting).forEach(push); } });
  el.addEventListener("keydown", e => { if (e.key === "Enter" && e.target.matches("[inputmode]") && !e.target.dataset.draft) e.target.blur(); });
  load(); store(); ctx.watch(SALES, d => { file = d; draw(); })?.catch?.(() => {});
  return { route(parts = []) { open = [...parts]; ctx.title(open[0] === "history" ? "History" : "Listings"); draw(); }, search: () => sales.search(), home: () => there() ? sales.home() : { waiting: true } }; } };
}
