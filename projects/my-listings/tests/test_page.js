// The page itself in Chromium, with a pretend PC, store and game: node projects/my-listings/tests/test_page.js
const assert = require("node:assert"), fs = require("node:fs"), path = require("node:path"), { chromium } = require("playwright");
const PAGE = path.join(__dirname, "..", "page");
const item = (name, note) => `Item Class: Helmets\r\nRarity: Rare\r\n${name}\r\nAncestral Tiara\r\n--------\r\nItem Level: 82\r\n--------\r\n+88 to maximum Energy Shield\r\n${note ? "--------\r\nNote: " + note + "\r\n" : ""}`;

function pretend() { // runs in the page before its own script
  const D = window.D = {}, subs = [], files = {};
  const snap = () => ({ docs: Object.entries(D).filter(([k]) => k.startsWith("listings/")).map(([k, v]) => ({ id: k.slice(9), data: () => v })), metadata: { fromCache: false } });
  const events = () => { const h = {}; return { on: (e, f) => h[e] = f, h }; };
  const db = { collection: () => ({ onSnapshot: f => { subs.push(f); setTimeout(() => f(snap()), 20); } }), doc: k => ({ set: async v => { D[k] = structuredClone(v); subs.forEach(f => f(snap())); }, delete: async () => { delete D[k]; subs.forEach(f => f(snap())); } }) };
  const desktop = { app: { dock: { setIcon: async () => {} } }, os: { homedir: async () => "C:\\U" },
    fs: { mkdir: async () => {}, readFile: async k => { if (!(k in files)) throw Error("ENOENT"); return files[k]; }, exists: async k => k in files || /csc/.test(k), writeFile: async (k, v) => { files[k] = v; }, rm: async k => { delete files[k]; } },
    childProcess: { spawn: exe => { const out = events(), me = events(); setTimeout(() => {
      if (/csc/.test(exe)) { files["C:\\U\\PoE2 Listings\\ListingWatch.exe"] = 1; window.builds = (window.builds || 0) + 1; me.h.exit(0); }
      else { window.copy = t => { const line = "ITEM " + btoa(t) + "\n"; out.h.data(line.slice(0, 30)); out.h.data(line.slice(30)); }; out.h.data("REA"); out.h.data("DY\n"); } }, 20);
      return { stdout: out, stderr: events(), on: me.on, kill: async () => me.h.exit(null) }; } } };
  window.claude = { use: async n => ({ db, desktop })[n] || null };
}

(async () => {
  const browser = await chromium.launch(), page = await browser.newPage({ viewport: { width: 380, height: 700 } }), errors = [];
  page.on("pageerror", e => errors.push(e.message));
  await page.route("**/*", r => { const u = new URL(r.request().url()); if (u.host !== "page.test") return r.abort();
    const f = u.pathname === "/" ? "index.html" : u.pathname.slice(1).replace("ListingWatch.txt", "ListingWatch.cs");
    return r.fulfill({ body: fs.readFileSync(path.join(PAGE, f)), contentType: f.endsWith("html") ? "text/html" : "text/javascript" }); });
  await page.addInitScript(pretend);
  await page.goto("http://page.test/");
  const saved = name => page.evaluate(n => Object.values(D).find(r => r.name === n), name), copy = t => page.evaluate(t => window.copy(t), t);
  const check = async (items, end, from = "#start") => { await page.click(from); await page.waitForSelector("#some:not([hidden])"); for (const i of items) await copy(i); const lead = await page.textContent("#lead"); await page.click(end); await page.waitForSelector("#start:not([hidden])"); return lead; };
  const pass = name => console.log("PASS " + name);

  const lead = await check([item("Doom Veil", "~b/o 12 divine"), item("Rune Crown", "~b/o 40 chaos"), item("Grim Peak"), item("Doom Veil", "~b/o 12 divine")], "#all");
  assert.match(lead, /^3 copied, 1 without a price/); assert.match(await page.textContent("#lead"), /^3 listed, asking 12 divine, 40 chaos\. 1 without a price/);
  pass("a check saves each item once with its price");

  await check([item("Doom Veil", "~b/o 9 divine")], "#some");
  assert.equal((await saved("Rune Crown")).state, "listed"); assert.equal((await saved("Doom Veil")).price.amount, 9); assert.equal(await page.evaluate(() => builds), 1);
  pass("a check of some items leaves the others listed, and the reader is built once");

  await check([item("Doom Veil", "~b/o 9 divine"), item("Grim Peak")], "#all");
  assert.equal((await saved("Rune Crown")).state, "unseen"); assert.deepEqual((await saved("Doom Veil")).prices.map(p => p.text), ["12 divine", "9 divine"]);
  pass("a full check marks what is missing as not seen, never as sold");

  await page.click('summary:has-text("Grim Peak")'); await page.fill("details[open] input[type=text]", "3 divine"); await page.keyboard.press("Enter");
  await page.waitForFunction(() => Object.values(D).find(r => r.name === "Grim Peak").price?.typed);
  await page.click("#f-ask"); await page.click("summary"); await page.click('details button:text-is("Sold")');
  assert.equal((await saved("Rune Crown")).state, "sold");
  pass("a price can be typed in and an item marked sold");

  const upgraded = item("Gale Song", "~b/o 30 divine").replace("+88", "+120");
  await check([item("Gale Song")], "#some", "#make"); assert.equal((await saved("Gale Song")).state, "making"); assert.equal((await saved("Doom Veil")).state, "listed");
  await page.click("#f-making"); await page.click('summary:has-text("Gale Song")'); await page.fill('details[open] input[id^="Cost"]', "2 divine"); await page.keyboard.press("Enter");
  await page.waitForFunction(() => Object.values(D).find(r => r.name === "Gale Song").cost);
  await check([upgraded], "#some");
  const rows = await page.evaluate(() => Object.values(D).filter(r => r.name === "Gale Song").map(r => [r.state, r.craft, r.cost.amount, r.price.amount]));
  assert.deepEqual(rows, [["listed", true, 2, 30]]);
  pass("a craft moves from being made to listed as one row and keeps its cost");

  await check([item("Bale Song", "~b/o 5 divine"), item("Dusk Song")], "#some", "#make");
  assert.equal((await saved("Bale Song")).state, "listed"); assert.equal((await saved("Dusk Song")).state, "making");
  pass("an item with a price is a listing, whichever button started the check");

  await page.click("#f-making"); await page.click("#move"); assert.equal((await saved("Dusk Song")).state, "making"); assert.match(await page.textContent("#move"), /^Press again/);
  await page.click("#move"); assert.equal((await saved("Dusk Song")).state, "listed"); assert.equal((await saved("Dusk Song")).craft, true);
  await page.click("#f-listed"); await page.click('summary:has-text("Doom Veil")'); await page.click('details button:text-is("Being made")'); assert.equal((await saved("Doom Veil")).state, "making");
  pass("items move between listed and being made, all at once only after a second press");

  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), 380); assert.deepEqual(errors, []);
  pass("fits a phone, with no script error");
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
