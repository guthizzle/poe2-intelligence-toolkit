// The companion app in Chromium with made-up files and store: node projects/app/tests/test_page.js
const assert = require("node:assert"), fs = require("node:fs"), path = require("node:path"), { chromium } = require("playwright");
const DIR = path.join(__dirname, "..", "page"), iso = h => new Date(Date.now() - h * 36e5).toISOString(), div = n => ({ amount: n, unit: "divine", text: `${n} divine` });
const craft = (id, name, h) => ({ id, name, status: "make", spend: "1 div", list_at: "5 div", priced_at: iso(h), buy: [{ id: "b", count: 1, most: "9 chaos" }] });
const FILES = {
  "poe2/app/menu.json": { stand_ins: { crafts: { title: "Crafts", link: "https://example.com/crafts" }, builds: { title: "Builds", link: "https://example.com/builds" } }, groups: [{ id: "g", name: "Money" }, { id: "o", name: "Old", old: true }],
    pages: [{ id: "list", group: "g", kind: "page", icon: "list", title: "My <b>list</b>", blurb: "Tick things.", file: "pages/list.html", css: ["pages/list.css"], updated: "2026-12-24", first: true }, { id: "paper", group: "o", kind: "live", icon: "doc", title: "Old paper", blurb: "A document.", link: "https://example.com/paper" }] },
  "poe2/pages/list.html": `<!DOCTYPE html><html><head><title>x</title></head><body><input type="checkbox" id="t"><a id="out" href="https://example.com/x">out</a><script>const t=document.getElementById("t");t.checked=localStorage.getItem("t")==="1";t.onchange=()=>localStorage.setItem("t",t.checked?"1":"0")</script></body></html>`,
  "poe2/pages/list.css": "body{color:rgb(1,2,3)}",
  "poe2/crafting/steps.json": { next: [{ id: "one" }, { id: "two" }], crafts: [craft("one", "Glove <i>craft</i>", 2), craft("two", "Belt craft", 30)] },
  "poe2/crafting/doc/page.json": { sold: { "Chaos Orb": 0.05 } },
  "poe2/sales/my-listings/page.json": { read_at: iso(1), items: [{ id: "a", base: "Oak Staff", price: div(20) }], sold: [{ at: iso(0), price: div(7) }, { at: iso(0), price: { amount: 20, unit: "chaos" } }], advice: { a: { price: div(14), why: "sold lower" } } },
  "poe2/build-gallery/gallery.json": { builds: [{ id: "toad", name: "Toad rain", cls: "Sorceress" }] } };
function pretend(F) { if (self !== top) return; // runs in the page before its own scripts
  const D = window.D = JSON.parse(sessionStorage.D || "{}"), text = x => typeof x === "string" ? x : JSON.stringify(x); window.reads = 0; let open = 0;
  const files = { list: async () => ({ entries: [] }), read: async p => { if (window.refuse) throw { code: "not_granted" }; if (!window.asked && open) throw Error("read beside the first one"); open++; await new Promise(r => setTimeout(r, 15)); open--; window.asked = true; window.reads++; if (!(p in F)) throw { code: "not_found" }; return { bytes: new TextEncoder().encode(text(F[p])) }; } };
  const db = { doc: k => ({ get: async () => ({ exists: k in D, data: () => D[k] }), set: async v => { D[k] = structuredClone(v); sessionStorage.D = JSON.stringify(D); } }) };
  window.refuse = sessionStorage.refuse === "1"; window.claude = { use: async n => ({ files, db })[n] || null }; }
(async () => {
  const browser = await chromium.launch(), context = await browser.newContext({ viewport: { width: 1280, height: 800 } }), page = await context.newPage(), errors = []; page.setDefaultTimeout(4000); page.on("pageerror", e => errors.push(e.message));
  await context.route("**/*", r => { const u = new URL(r.request().url()), f = path.join(DIR, u.pathname === "/" ? "index.html" : path.basename(u.pathname)); u.host === "page.test" && fs.existsSync(f) ? r.fulfill({ body: fs.readFileSync(f), contentType: { ".html": "text/html", ".css": "text/css", ".js": "text/javascript" }[path.extname(f)] }) : r.abort(); });
  await page.addInitScript(pretend, FILES);
  const see = async t => page.getByText(t, { exact: false }).filter({ visible: true }).first().waitFor(), pass = t => console.log("PASS " + t), frame = () => page.frames().find(f => f !== page.mainFrame());
  await page.goto("https://page.test/"); await see("Glove <i>craft</i>"); await see("20 divine → 14 divine"); assert.equal(await page.locator(".figs b").first().textContent(), "8", "7 div and 20 chaos at 0.05 are 8 div"); await see("Prices out of date"); pass("the start page shows the craft, the sales and what to reprice");
  await page.keyboard.press("Control+k"); await page.keyboard.type("toad"); await page.locator("#hits a").first().waitFor(); assert.match(await page.locator("#hits a").first().textContent(), /Toad rain/); await page.keyboard.press("Escape"); pass("the search box finds builds and opens a page");
  await page.keyboard.press("Control+k"); await page.keyboard.type("list"); await page.keyboard.press("Enter"); await page.waitForURL(/#guide--list$/); await page.locator("iframe.frame").waitFor();
  await frame().locator("#t").check(); assert.equal(await frame().evaluate(() => getComputedStyle(document.body).color), "rgb(1, 2, 3)", "the page wears its skin");
  await page.waitForFunction(() => D["pages/list"]?.state.t === "1"); await page.reload(); await page.locator("iframe.frame").waitFor(); await page.waitForTimeout(200); assert.ok(await frame().locator("#t").isChecked(), "a tick lives on in the store"); pass("a guide wears its skin and keeps its ticks");
  const [tab] = await Promise.all([context.waitForEvent("page"), frame().locator("#out").click()]); assert.ok(tab); await tab.close();
  await page.locator("#back").click(); await page.waitForURL(/#guides$/); await page.locator("[data-pin=list]").filter({ visible: true }).first().click(); assert.match(await page.locator("#pins").textContent(), /My <b>list<\/b>/); await page.waitForFunction(() => D["prefs/app"]?.pins[0] === "list");
  assert.equal(await page.getByText("Old paper").count(), 0); await page.locator("[data-old='1']").click(); await page.getByRole("link", { name: "Old paper" }).click(); await page.waitForURL(/#guide--paper$/); await see("Open it in its own tab"); pass("pins are saved, and old pages stay behind their button");
  await page.goBack(); await page.waitForURL(/#guides$/); await page.goto("https://page.test/#crafts"); await see("Open it in its own tab"); pass("a section without its own view shows its stand-in");
  for (const width of [360, 720, 1280]) for (const at of ["home", "guides", "guide--list"]) { await page.setViewportSize({ width, height: 760 }); await page.goto("https://page.test/#" + at); await page.waitForTimeout(80); assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), `${at} is too wide at ${width}`); } pass("nothing is wider than the screen");
  await page.evaluate(() => { sessionStorage.refuse = "1"; }); await page.goto("https://page.test/#home"); await page.reload(); await see("isn’t allowed to read"); await page.evaluate(() => { window.refuse = false; }); await page.locator("#retry").click(); await see("Glove <i>craft</i>"); assert.ok(await page.locator("#problem").isHidden()); pass("without access to the files it says so, and trying again works");
  assert.deepEqual(errors, []); pass("no script error"); await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
