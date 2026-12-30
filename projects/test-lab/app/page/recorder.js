/* The item recorder as a part any page of the companion app can hold: press Run, press Ctrl+C on items in the game, press Save.
   Recorder.mount(el, ctx, { id, title, why }) draws one list in el. Without the third argument it draws every list and a field for a new one.
   With { id, title, follow } nothing is kept: every item goes to follow(text) as it is copied (the Price check page), and the same item can be copied again.
   A list is a document in the app's store: lists/<id> = { title, why, asked, savedAt, items: [{ at, text }] }; savedAt and items come with Save, text is what the game copied.
   A page that takes a saved list over for good (Listings does, with finished crafts) writes its savedAt as "taken" in the document. The next Run then starts an empty list.
   An agent asks for a list by writing the document without them. On the PC (the app installed from the Claude desktop app) this starts TestPool.exe --items, which has
   no window and writes lists\<id>.txt in "PoE2 recorder" in the user's folder at every copy, so nothing is lost without Save. app/README.md, "Recording items with Ctrl+C". */
window.Recorder = (() => {
const el = (tag, text, cls) => { const e = document.createElement(tag); if (text != null) e.textContent = text; if (cls) e.className = cls; return e; };
const button = (text, cls, press) => { const b = el("button", text, "btn " + cls); b.type = "button"; b.onclick = press; return b; };
const count = n => n === 1 ? "1 item" : n + " items", when = iso => { const d = new Date(iso); return isNaN(d) ? "" : d.toLocaleString([], { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }); };
// "Item Class: Boots / Rarity: Unique / Name / Base" as "Name, Base"
const nameOf = text => text.split(/^-{4,}\s*$/m)[0].split("\n").map(l => l.trim()).filter(l => l && !/^(Item Class|Rarity):/.test(l)).join(", ") || "Unnamed item";
const rarity = text => ({ Magic: "i-magic", Rare: "i-rare", Unique: "i-unique" })[text.match(/^Rarity: (\w+)/m)?.[1]] || "";
const boxes = new Set(); // where it is drawn: { el, only }
let lists = null, drafts = {}, now = null, busy = false, note = "", desktop, db = null, home = "", offer = "", begun = false, blocked = false;

function draw() { for (const b of boxes) paint(b); }
function paint({ el: box, only }) {
  const typed = box.querySelector("input")?.value || "", focused = box.contains(document.activeElement) && document.activeElement.tagName === "INPUT", top = box.querySelector("ol")?.scrollTop;
  box.replaceChildren();
  if (note) { const p = el("p", note, "rec-note"); p.setAttribute("role", "status"); box.append(p); if (blocked) box.append(button("Open permissions", "main", allow)); }
  if (now && (!only || only.id === now.id)) box.append(now.follow ? watching() : panel());
  if (only?.follow) { if (now?.id !== only.id) box.append(watcher(only)); return; }
  if (!lists) { box.append(el("div", null, "skeleton")); return; }
  const on = !!desktop?.fs, own = Object.fromEntries(Object.entries(drafts).filter(([id]) => !lists[id]));
  const all = only ? [[only.id, { ...only, ...own[only.id], ...lists[only.id] }]] : Object.entries({ ...own, ...lists }).sort(([, a], [, b]) => (!!a.savedAt - !!b.savedAt) || String(b.savedAt || b.asked || "").localeCompare(String(a.savedAt || a.asked || "")));
  for (const [id, l] of all) if (id !== now?.id) box.append(row(id, l, on));
  if (!only && on && !now) {
    const f = el("form", null, "rec-row"), i = el("input"), go = button("Run", "main", null); go.type = "submit"; go.disabled = busy;
    i.maxLength = 80; i.placeholder = "Something else, e.g. my rings"; i.setAttribute("aria-label", "Name for another list of items"); i.value = typed; f.append(i, go); box.append(f); if (focused) i.focus();
    f.onsubmit = e => { e.preventDefault(); const t = new Date(), name = i.value.replace(/["\\]/g, "").trim() || "Items, " + when(t.toISOString()); i.value = ""; record("own-" + t.getTime(), name); };
  }
  if (desktop !== undefined && !on) box.append(setup());
  if (top) { const o = box.querySelector("ol"); if (o) o.scrollTop = top; }
}
function row(id, l, on) {
  const r = el("div", null, "rec-row"), text = el("div"), two = el("div", null, "rec-two"), left = drafts[id]?.items.length;
  text.append(el("b", l.title || id)); if (l.why) text.append(el("small", l.why));
  if (l.savedAt) text.append(el("small", count(l.items?.length || 0) + " saved " + when(l.savedAt))); if (left) text.append(el("small", count(left) + " kept, not saved yet"));
  r.append(text); if (!on) return r;
  if (left) two.append(button("Save", "", () => saveOnly(id)));
  two.append(button(left ? "Carry on" : l.savedAt ? "Run again" : "Run", "main", () => record(id, l.title || id)));
  for (const b of two.children) b.disabled = busy; r.append(two); return r;
}
const line = (words, ...more) => { const d = el("div", null, "rec-line"); d.append(...more, el("small", words)); return d; };
function watching() { const stop = button("Stop watching", "", () => finish(false)); stop.disabled = !!now.end; return line(now.note, stop); }
function watcher(only) {
  if (desktop?.fs) { const b = button("Watch my Ctrl+C", "main", () => record(only.id, only.title, only.follow)); b.disabled = busy; return line(now ? `Recording “${now.title}” now. Stop that first.` : "Every item you copy in the game is priced by itself", b); }
  if (offer === "available") return line("Then every item you copy in the game is priced by itself", button("Install on this PC", "", () => ask("request")));
  if (offer === "installed" && desktop.install.open) return line("There every item you copy in the game is priced by itself", button("Open the PC app", "", () => ask("open")));
  const d = line("In the app on your PC, every item you copy in the game is priced by itself"); d.classList.add("rec-pc"); return d;
}
function panel() {
  const p = el("section", null, "card rec-now"), ol = el("ol"), ends = el("div", null, "rec-two"), save = button("Save", "main", () => finish(true)), stop = button("Stop for now", "", () => finish(false));
  for (const i of [...now.items].reverse()) { const li = el("li"), x = button("Remove", "", () => now?.p.stdin.write("drop " + i.at + "\n").catch(oops)); x.setAttribute("aria-label", "Remove " + nameOf(i.text)); li.append(el("span", nameOf(i.text), rarity(i.text)), x); ol.append(li); }
  save.disabled = stop.disabled = !!now.end; if (!now.items.length) save.disabled = true; ends.append(stop, save);
  p.append(el("h2", "Recording: " + now.title), el("p", count(now.items.length) + ". " + now.note, "dim"), ol, ends); return p;
}
// Not in the installed app: how to get there.
function setup() {
  const d = el("div", null, "rec-row"); const text = el("div"); d.append(text);
  if (offer === "available") { text.append(el("b", "Install the companion on this PC to record"), el("small", "Recording has to hear Ctrl+C from the game, which only an installed app can.")); d.append(button("Install", "main", () => ask("request"))); }
  else if (offer === "installed" && desktop.install.open) { text.append(el("b", "Recording works in the installed app")); d.append(button("Open it", "main", () => ask("open"))); }
  else { const ol = el("ol", null, "rec-how"); text.append(el("b", "To record, install the companion on your PC once"), ol, el("small", "Not in the menu? Then this is a browser or a separate window: open the companion in the main window of the Claude app. Still missing: ☰, Help, Check for Updates."));
    for (const s of ["In the Claude app on your PC, press ··· beside “PoE2 companion” at the top left.", "Choose Install as app, then Install. It can also be under Details.", "Open the companion from your desktop or the Start menu, and press Run there."]) ol.append(el("li", s)); }
  return d;
}
const ask = what => desktop.install[what]().then(s => { if (s !== "opened" && s !== "cancelled") offer = s; draw(); }, oops);

// ---- on the PC
const at = (...p) => [home, ...p].join("\\"), fs = () => desktop.fs;
const place = async () => { home ||= (await desktop.os.homedir()) + "\\PoE2 recorder"; };
async function build() {
  await fs().mkdir(at("lists"), { recursive: true });
  const got = await fetch("recorder.txt"); if (!got.ok) throw new Error("the recorder could not be loaded. Reload the page."); const source = await got.text();
  if (await fs().readFile(at("TestPool.cs"), "utf8").catch(() => null) !== source) await fs().writeFile(at("TestPool.cs"), source, "utf8");
  const time = p => fs().stat(p).then(s => s.mtimeMs, () => 0); if (await time(at("TestPool.exe")) > await time(at("TestPool.cs"))) return;
  let csc = "C:\\Windows\\Microsoft.NET\\Framework64\\v4.0.30319\\csc.exe"; if (!await fs().exists(csc)) csc = csc.replace("Framework64", "Framework");
  const p = desktop.childProcess.spawn(csc, ["/nologo", "/target:winexe", "/optimize+", "/r:System.Windows.Forms.dll", "/r:System.Drawing.dll", "/out:TestPool.exe", "TestPool.cs"], { cwd: home });
  let out = ""; p.stdout.on("data", c => out += c); p.stderr.on("data", c => out += c);
  if (await new Promise((ok, no) => { p.on("exit", ok); p.on("error", no); }) !== 0) throw new Error("the recorder did not build. " + out);
}
// A list's file (TestPool.cs, ItemList): its title, "# saved <time>" once saved, and the items.
function readList(text) {
  const [head, ...parts] = text.replace(/\r\n/g, "\n").split(/^=== /m);
  return { title: head.match(/^# title (.+)$/m)?.[1].trim(), savedAt: head.match(/^# saved (.+)$/m)?.[1].trim(), items: parts.map(p => { const cut = p.indexOf("\n"); return { at: p.slice(0, cut).trim(), text: p.slice(cut + 1).trim() }; }) };
}
const listFile = id => fs().readFile(at("lists", id + ".txt"), "utf8").catch(e => { if (/^ENOENT/.test(e.message)) return ""; throw e; });
// Saved lists go to the store, where agents read them. The files stay: what couldn't be sent goes when the app opens next.
async function sendLists() {
  const kept = {};
  for (const f of await fs().readdir(at("lists")).catch(() => [])) {
    const id = f.isFile && f.name.match(/^([a-z0-9-]{1,60})\.txt$/)?.[1]; if (!id) continue;
    const { title = id, savedAt, items } = readList(await listFile(id));
    if (!savedAt) { if (items.length) kept[id] = { title, items }; continue; }
    if (lists?.[id]?.savedAt === savedAt) continue;
    if (!db) throw new Error("the items are saved on this PC, but Claude can't see them yet. Open the app again when you are online.");
    const doc = db.doc("lists/" + id), old = await doc.get(), next = { ...(old.exists ? old.data() : {}), title, items, savedAt };
    await doc.set(next); if (lists?.[id]?.savedAt !== savedAt) lists = { ...lists, [id]: next }; // the store may have told us already, with "taken" in it
  }
  drafts = kept;
}
async function save(id) {
  const text = (await listFile(id)).replace(/^# saved .*\n/m, "");
  await fs().writeFile(at("lists", id + ".txt"), text.replace(/^# title .*\n/, line => line + "# saved " + new Date().toISOString() + "\n"), "utf8");
  await sendLists(); note = "Saved. Claude has " + count(lists[id].items.length) + ".";
}
// EPERM has several causes, and Claude asks only in one of them: an earlier "Don't allow" is kept for every version until it is changed by hand.
async function oops(e) {
  const state = /^EPERM/.test(e.message) && desktop?.permissions ? await desktop.permissions.state("full-access").catch(() => "") : "";
  blocked = state === "denied";
  note = blocked ? "The companion isn't allowed to run the recorder, and Claude won't ask again by itself. Turn on “Full access to this computer”, then press Run."
    : state === "prompt" ? "Press Run again, and choose Allow when Claude asks."
    : state === "unavailable" ? "Claude isn't letting the companion run programs right now. Check that you are signed in to the Claude app with your usual account, then press Run again."
    : "That didn't work: " + e.message;
  draw();
}
const allow = () => desktop.permissions.manage().then(async () => { if (await desktop.permissions.state("full-access") === "granted") { blocked = false; note = "Allowed. Press Run."; } draw(); }).catch(() => { note = "Right-click the companion's title bar, choose Permissions, turn on “Full access to this computer”, then press Run."; draw(); });
const forget = id => fs().rm(at("lists", id + ".txt")).catch(() => {}); // what was only followed is no list
async function saveOnly(id) { if (busy) return; busy = true; draw(); try { await save(id); } catch (e) { await oops(e); } busy = false; draw(); }
const running = { get() { try { return JSON.parse(sessionStorage.getItem("rec-now")); } catch { return null; } }, set(v) { try { v ? sessionStorage.setItem("rec-now", JSON.stringify(v)) : sessionStorage.removeItem("rec-now"); } catch {} } };
async function record(id, title, follow) {
  if (busy) return; busy = true; blocked = false; note = "Getting ready."; draw();
  try {
    await place(); await build();
    if (follow) await forget(id);
    const done = readList(await listFile(id)).savedAt; if (done && lists?.[id]?.taken === done) await fs().rm(at("lists", id + ".txt")); // another page has taken these over, so the next ones start a new list
    const p = desktop.childProcess.spawn(at("TestPool.exe"), ["--items", id, "--title", title], { cwd: home });
    const me = { id, title, p, follow, items: readList(await listFile(id)).items, note: follow ? "Watching. Go to the game and press Ctrl+C on an item." : "Go to the game and press Ctrl+C on each item." };
    me.over = new Promise((ok, no) => { p.on("exit", ok); p.on("error", no); });
    const said = { added: () => "Added " + nameOf(me.items.at(-1)?.text || "") + ".", again: () => "That one is already on the list.", removed: () => "Removed." };
    let rest = "", turn = Promise.resolve();
    p.stdout.on("data", chunk => { const lines = (rest + chunk).split(/\r?\n/); rest = lines.pop();
      for (const line of lines) turn = turn.then(async () => { const trouble = line.match(/^trouble (.*)/)?.[1]; if (!trouble && !said[line]) return;
        me.items = readList(await listFile(id)).items;
        if (follow && !trouble) { for (const i of line === "added" ? me.items : []) { follow(i.text); await p.stdin.write("drop " + i.at + "\n"); } return; } // dropped, so that the same item can be asked again
        me.note = trouble ? "That could not be saved: " + trouble : said[line](); if (now === me) draw(); }).catch(console.error); });
    now = me; note = ""; if (!follow) running.set({ id, title }); draw();
    const code = await me.over; await turn; now = null; running.set(null);
    if (follow) { await forget(id); note = code === 2 ? "The recorder is already running in the test pool app. Close that, then try again." : me.end || code === 0 ? "" : "The recorder could not start."; }
    else if (me.end === "save") { note = "Sending the items to Claude."; draw(); await save(id); }
    else { await sendLists(); note = code === 2 ? "The recorder is already running in the test pool app. Close that, then press Run again." : me.end ? "Stopped. Your items are kept: press Carry on, or Save." : code === 0 || drafts[id] ? "The recorder stopped. Your items are kept: press Carry on, or Save." : "The recorder could not start."; }
  } catch (e) { now = null; running.set(null); await oops(e); }
  busy = false; draw();
}
function finish(keep) { if (!now || now.end) return; now.end = keep ? "save" : "stop"; const p = now.p; draw(); p.stdin.end().catch(() => p.kill()).catch(oops); setTimeout(() => { if (now?.p === p) p.kill().catch(() => {}); }, 3000); }

// ---- once per visit
async function begin(ctx) {
  const store = ctx.db.then(d => { db = d; if (!db) { lists ||= {}; draw(); return; }
    return new Promise(ok => db.collection("lists").onSnapshot(s => { lists = Object.fromEntries(s.docs.map(x => [x.id, x.data()])); draw(); ok(); }, e => { console.error(e); lists ||= {}; draw(); ok(); })); });
  desktop = await window.claude?.use("desktop").catch(() => null) || null;
  if (!desktop?.fs) { offer = await desktop?.install?.state().catch(() => "") || ""; draw(); return; }
  draw(); const was = running.get();
  if (await desktop.permissions.state("full-access").catch(() => "") !== "granted") { if (was) { running.set(null); note = "The app was updated while you were recording. Your items are kept: press Run to carry on."; draw(); } return; }
  await place(); await store; await sendLists().catch(oops); draw();
  if (was) record(was.id, was.title); // the app loaded again while it was recording
}
return { on: id => now?.id === id, mount(box, ctx, only) { for (const b of boxes) if (b.el === box || !b.el.isConnected) boxes.delete(b); box.classList.add("rec"); boxes.add({ el: box, only }); draw(); if (!begun) { begun = true; begin(ctx).catch(oops); } } };
})();
// Not in the menu: the recorder stands in the Gear tab. This address stays for old links and the test.
Views.record = { mount(el, ctx) {
  const intro = document.createElement("p"), box = document.createElement("div"); intro.className = "dim"; intro.textContent = "Press Run, then Ctrl+C on each item in the game. Every item beeps, with a lower beep for one that is already on the list. Then press Save here.";
  el.replaceChildren(intro, box); Recorder.mount(box, ctx);
  return { route() { if (Views.gear) return ctx.go("gear"); ctx.title("Record items"); }, search: () => [], home: () => ({}) }; } };
