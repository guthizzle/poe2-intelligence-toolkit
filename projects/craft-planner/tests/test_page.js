// The planner page in Chromium with made-up crafts, files and store: node projects/craft-planner/tests/test_page.js [shots folder] [steps.json page.json]
const assert = require("node:assert"), fs = require("node:fs"), path = require("node:path"), { chromium } = require("playwright");
const PAGE = path.join(__dirname, "..", "page", "index.html"), [shots, realList, realMade] = process.argv.slice(2);
const ago = h => new Date(Date.now() - h * 36e5).toISOString(), search = { item: "Dreaming Quarterstaff" };
const craft = (id, name, hours, more = {}) => ({ id, name, status: "make", amount: "3", spend: "1 div", list_at: "2 div", proof: "Made up", priced_at: ago(hours), summary: "**Bold** <b>tag</b> {link:base|a base}.",
  buy: [{ id: "base", name: "Magic staff", count: 3, most: "5 chaos", search }], materials: [{ name: "Greater Exalted Orb", count: 6, for: "step 1" }, { name: "Sanguine Iron", count: 1, if: "only sometimes" }],
  steps: ["Use it. A try costs {price:Greater Exalted Orb + Sanguine Iron}."], sell: "List it.", stop: "after three.", ...more });
const plan = { next: [{ id: "one", count: 2, since: ago(1) }, { id: "two", count: 3, since: ago(1), note: "Do it last." }],
  crafts: [craft("one", "Pair", 30, { amount: "2 pairs", buy: [{ id: "base", name: "Gloves", count: 1, most: "5 chaos", search }] }), craft("two", "Staff", 2), craft("three", "Belt", 15), { id: "gone", name: "Gone", status: "old", why: "It lost money." }] };
const made = { sold_at: ago(1), sold: { "Greater Exalted Orb": 0.02, "Sanguine Iron": 0.85 }, margin: 1.15, old_hours: 12, stale_hours: 24, kinds: { one: "Gloves", two: "Quarterstaves", three: "Belts" },
  links: { "two/base": { for: JSON.stringify([search, "5 chaos"]), url: "https://example.com/two", asks: "magic" }, "three/base": { for: "another search", url: "https://example.com/three", asks: "magic" } } };

function pretend(put) { // runs in the page before its own script
  const F = window.F = { "poe2/crafting/steps.json": put.plan, "poe2/crafting/doc/page.json": put.made }, D = window.D = JSON.parse(sessionStorage.getItem("D") || "{}"), subs = [];
  const snap = () => ({ docs: Object.entries(D).filter(([k]) => k.startsWith("mine/")).map(([k, v]) => ({ id: k.slice(5), data: () => v })), metadata: { fromCache: false } });
  const files = { list: async () => ({ entries: [{ path: "elsewhere/poe2", isDirectory: true }] }), read: async p => { if (window.refuse) throw { code: "not_granted" };
    if (window.moved) { if (!p.startsWith("elsewhere/")) throw { code: "not_found" }; p = p.slice(10); } return { bytes: new TextEncoder().encode(JSON.stringify(F[p])) }; } };
  const db = { collection: () => ({ onSnapshot: f => { subs.push(f); setTimeout(() => f(snap()), 20); } }), doc: k => ({ set: async v => { if (window.broken) throw Error("no"); D[k] = structuredClone(v); sessionStorage.setItem("D", JSON.stringify(D)); subs.forEach(f => f(snap())); } }) };
  window.claude = { use: async n => ({ db, files })[n] || null };
}

(async () => {
  const browser = await chromium.launch(), context = await browser.newContext({ viewport: { width: 380, height: 760 }, permissions: ["clipboard-read", "clipboard-write"] }), page = await context.newPage(), errors = [];
  page.on("pageerror", e => errors.push(e.message));
  await page.route("**/*", r => new URL(r.request().url()).host === "page.test" ? r.fulfill({ body: fs.readFileSync(PAGE), contentType: "text/html" }) : r.abort());
  const real = realList && { plan: JSON.parse(fs.readFileSync(realList, "utf8")), made: JSON.parse(fs.readFileSync(realMade, "utf8")) };
  await page.addInitScript(pretend, real || { plan, made });
  const open = async hash => { await page.goto("https://page.test/" + hash); await page.waitForFunction(() => !document.querySelector("#view button:disabled") && document.querySelector("#view h1, #view .rec")); };
  const wide = () => page.evaluate(() => document.documentElement.scrollWidth - innerWidth), text = s => page.textContent(s), pass = name => console.log("PASS " + name);
  if (real) { // only pictures and widths, with the owner's own list
    for (const [w, h, dark] of [[380, 800, 0], [1280, 860, 1]]) for (const at of ["#todo", "#recipes", ...real.plan.crafts.map(c => "#craft-" + c.id)]) {
      await page.setViewportSize({ width: w, height: h }); await page.emulateMedia({ colorScheme: dark ? "dark" : "light" }); await open(at); if (await wide() > 0) console.log("TOO WIDE", w, at);
      if (["#todo", "#recipes", "#craft-" + real.plan.crafts[0].id].includes(at)) await page.screenshot({ path: path.join(shots, `${at.slice(1)}-${w}.png`) }); }
    console.log("errors:", errors); return browser.close();
  }
  await open("");
  assert.equal(await text("#n-todo"), "To do (2)"); assert.match(await text(".job"), /1\. Pair/); assert.match(await text(".alert"), /don’t act on them: Pair/); assert.doesNotMatch(await text(".alert"), /Staff/);
  pass("the to-do fills itself, and only the craft with old prices is flagged");
  assert.match(await text(".side"), /about 0\.36 div/); assert.match(await text(".side"), /× 18/); // Pair is written for one and wanted twice: 12, and 6 for the staff
  pass("the shopping list adds up both crafts for the number wanted");
  await page.click('[data-tick="m:Greater Exalted Orb"]'); await page.click('[data-ids="two"][data-tick="b:base"]');
  assert.match(await text(".side"), /about 0 div/); assert.match(await text(".job:nth-of-type(2)"), /Next: make 3 more/); assert.match(await text(".job"), /1 of 2 things bought/);
  await page.fill("#made-two", "2"); await page.keyboard.press("Enter"); await page.click('.job:nth-of-type(2) [data-do="more"]'); assert.match(await text(".job:nth-of-type(2)"), /Next: list/);
  await open(""); assert.equal(await page.inputValue("#made-two"), "3"); assert.equal(await page.isChecked('[data-tick="m:Greater Exalted Orb"]'), true);
  pass("ticks and counts are still there after a reload");
  await page.click('.job:nth-of-type(2) [data-do="done"]'); assert.equal(await text("#n-todo"), "To do (1)"); assert.match(await text("#done"), /Staff.*3 made/s);
  await page.click("[data-undo]"); assert.equal(await text("#n-todo"), "To do (2)"); assert.equal(await page.inputValue("#made-two"), "3");
  await page.click('.job:nth-of-type(2) [data-do="done"]'); await open(""); assert.equal(await text("#n-todo"), "To do (1)");
  pass("a listed craft leaves the to-do, can be undone, and stays away");
  await page.click('[data-do="ask"]'); assert.match(await page.evaluate(() => navigator.clipboard.readText()), /new sale prices for these crafts and update the list: Pair \(priced/);
  pass("the request for new prices can be copied");
  await page.click("#n-recipes"); await page.waitForSelector(".rec"); assert.equal(await page.locator(".rec").count(), 3); await page.fill("#q", "belt"); assert.equal(await page.locator(".rec").count(), 1);
  await page.click('[data-do="add"]'); assert.equal(await text("#n-todo"), "To do (2)"); await page.fill("#q", ""); await page.selectOption("#show", "all"); assert.equal(await page.locator(".rec").count(), 4);
  await page.click('.rec a:text-is("Staff")'); await page.waitForSelector("ol li"); const said = await page.innerHTML("#view");
  assert.match(said, /&#60;b&#62;|&lt;b&gt;/); assert.match(said, /A try costs 0\.87 div/); assert.ok(said.includes('href="https://example.com/two"'));
  pass("every recipe can be found, added and opened, and its text is never markup");
  await open("#craft-three"); assert.match(await text("#view"), /link on its way/); assert.match(await text(".alert"), /Getting old/);
  pass("a link made for an older search isn’t shown");
  await page.evaluate(p => { p.crafts.push({ ...p.crafts[1], id: "four", name: "Fresh craft" }); p.next.push({ id: "four", count: 1, since: new Date().toISOString() }, { id: "two", count: 1, since: new Date(Date.now() + 1000).toISOString() }); p.next.splice(1, 1); F["poe2/crafting/steps.json"] = p; }, plan);
  await page.evaluate(() => { const real = Date.now; Date.now = () => real() + 60000; document.dispatchEvent(new Event("visibilitychange")); }); await page.waitForFunction(() => document.querySelector("#n-todo").textContent === "To do (4)");
  await page.click("#n-recipes"); await page.waitForSelector(".rec"); assert.match(await text('.rec:has-text("Fresh craft")'), /New/);
  pass("a craft added to the list appears without a reload or a new page, and one asked for again comes back");
  await page.evaluate(() => { window.broken = true; location.hash = "todo"; }); await page.waitForSelector(".job"); await page.click('.job [data-do="more"]'); await page.waitForSelector('#note:has-text("isn’t saved yet")');
  await page.evaluate(() => { window.broken = false; }); await page.click('[data-do="again"]'); await page.waitForFunction(() => D["mine/one"].made === 1 && !document.querySelector("#note").textContent);
  pass("a change that didn’t save says so and is sent again");
  await page.addInitScript(() => { window.moved = true; }); await open(""); await page.waitForFunction(() => /^read \d crafts, 2 links$/.test(D["status/last"]?.said)); assert.equal(await text("#note"), "");
  pass("the lists are found when the folder is listed under another path, and the reading is reported");
  await page.addInitScript(() => { window.refuse = true; }); await open(""); assert.match(await text("#note"), /isn’t allowed to read.*copy from/s);
  pass("without access to the files the last copy is shown, with its time");
  for (const w of [360, 720, 1280]) for (const at of ["#todo", "#recipes", "#craft-two", "#craft-gone"]) { await page.setViewportSize({ width: w, height: 760 }); await open(at); assert.ok(await wide() <= 0, `${at} at ${w}`); }
  assert.deepEqual(errors, []); pass("nothing is wider than the screen, and no script error");
  await browser.close();
})().catch(e => { console.error("FAIL", e); process.exit(1); });
