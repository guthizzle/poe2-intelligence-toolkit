// The Crafts and Listings views in a stand-in for the app with made-up crafts, files and store: node projects/craft-planner/tests/test_app.js [shots folder] [steps.json page.json]
const assert = require("node:assert"), fs = require("node:fs"), path = require("node:path"), { chromium } = require("playwright");
const { Market } = require("../app/listings.js");
const PAGE = path.join(__dirname, "app_shell.html"), [shots, realList, realMade, realSales, realItems] = process.argv.slice(2);
const ago = h => new Date(Date.now() - h * 36e5).toISOString(), search = { item: "Dreaming Quarterstaff" };
const craft = (id, name, hours, more = {}) => ({ id, name, status: "make", amount: "3", spend: "1 div", list_at: "2 div", proof: "Made up", priced_at: ago(hours), summary: "**Bold** <b>tag</b> {link:base|a base}.",
  buy: [{ id: "base", name: "Magic staff", count: 3, most: "5 chaos", search }], materials: [{ name: "Greater Exalted Orb", count: 6, for: "step 1" }, { name: "Sanguine Iron", count: 1, if: "only sometimes" }],
  steps: ["Use it. A try costs {price:Greater Exalted Orb + Sanguine Iron}."], sell: "List it.", stop: "after three.", prices: { head: ["Result", "List at"], rows: [["Good", "7 div"], ["Bad", "keep it"]] }, ...more });
const plan = { next: [{ id: "one", count: 2, since: ago(1) }, { id: "two", count: 3, since: ago(1), note: "Do it last." }],
  crafts: [craft("one", "Pair", 30, { amount: "2 pairs", buy: [{ id: "base", name: "Gloves", count: 1, most: "5 chaos", search }] }), craft("two", "Staff", 2, { outs: [{ at: 1, when: "It <b>misses</b>.", do: "Sell {link:base|like these}.", worth: "2 div", sure: "estimate" }, { at: "buy", when: "Few bases", do: "Make fewer." }, { at: "sell", when: "No sale", do: "Cut it." }] }), craft("three", "Belt", 15), { id: "gone", name: "Gone", status: "old", why: "It lost money." }] };
const divs = (amount, unit = "divine") => ({ amount, unit, text: `${amount} ${unit}` }), copied = (name, base, mods, price = "") => `Item Class: Quarterstaves\r\nRarity: Rare\r\n${name}\r\n${base}\r\n--------\r\nItem Level: 80\r\n--------\r\n${mods}${price && "\r\n--------\r\nNote: ~b/o " + price}`;
const sale = (id, base, mods, amount, h, more) => ({ id: "live-" + id, base, ilvl: 80, stats: "", mods, price: divs(amount), first: ago(h), prices: [{ at: ago(h), text: `${amount} divine` }], ...more });
const market = { read_at: ago(1), items: [sale("a", "Oak Staff", ["+4 to Level of all <i>Melee</i> Skills {S2}", "F:Adds 5 to 9 Fire Damage {P1}", "R:Runed"], 20, 5), sale("b", "Oak Staff", ["10% increased Attack Speed {S3}"], 10, 9), sale("c", "Ash Staff", ["1% increased Cast Speed"], 30, 2)],
  sold: [{ id: "sale-1", at: ago(3), item: "Dire Song Ash Staff", price: divs(12), mods: ["+7 to Strength"] }], advice: { "live-a": { price: divs(14), why: "like ones went at 12", at: ago(0.5) }, "live-c": { price: divs(20), why: "night", at: ago(0.5), after: ago(-3) } } };
const made = { sold_at: ago(1), sold: { "Greater Exalted Orb": 0.02, "Sanguine Iron": 0.85 }, margin: 1.15, old_hours: 12, stale_hours: 24, kinds: { one: "Gloves", two: "Quarterstaves", three: "Belts" },
  links: { "two/base": { for: JSON.stringify([search, "5 chaos"]), url: "https://example.com/two", asks: "magic" }, "three/base": { for: "another search", url: "https://example.com/three", asks: "magic" } } };

const HERE = { "/app.css": process.env.APP_CSS || path.join(__dirname, "app_shell.css"), "/listing.js": path.join(__dirname, "../../my-listings/page/listing.js") }, TYPE = { ".css": "text/css", ".js": "text/javascript" };
const served = p => p === "/" ? { body: fs.readFileSync(PAGE), contentType: "text/html" } : { body: fs.readFileSync(HERE[p] || path.join(__dirname, "../app", path.basename(p))), contentType: TYPE[path.extname(p)] };
function pretend(put) { // runs in the page before its own script
  const F = window.F = { "poe2/crafting/steps.json": put.plan, "poe2/crafting/doc/page.json": put.made, ...(put.market ? { "poe2/sales/my-listings/page.json": put.market } : {}) }, D = window.D = JSON.parse(sessionStorage.getItem("D") || "null") || Object.fromEntries(Object.entries(put.items || {}).map(([k, v]) => ["items/" + k, v])), subs = [];
  const snap = c => ({ docs: Object.entries(D).filter(([k]) => k.startsWith(c + "/")).map(([k, v]) => ({ id: k.slice(c.length + 1), data: () => v })), metadata: { fromCache: false } });
  const files = { read: async p => { if (window.refuse) throw { code: "not_granted" };
    return { bytes: new TextEncoder().encode(JSON.stringify(F[p])) }; } };
  const db = { collection: c => ({ onSnapshot: f => { subs.push([f, c]); setTimeout(() => f(snap(c)), 20); } }), doc: k => ({ set: async v => { if (window.broken) throw Error("no"); D[k] = structuredClone(v); sessionStorage.setItem("D", JSON.stringify(D)); subs.forEach(([f, c]) => f(snap(c))); } }) };
  window.claude = { use: async n => ({ db, files })[n] || null };
}

(async () => {
  const browser = await chromium.launch(), context = await browser.newContext({ viewport: { width: 380, height: 760 }, permissions: ["clipboard-read", "clipboard-write"] }), page = await context.newPage(), errors = [];
  page.on("pageerror", e => { errors.push(e.message); console.error(e.stack.slice(0, 400)); }); page.setDefaultTimeout(4000);
  await page.route("**/*", r => new URL(r.request().url()).host === "page.test" ? r.fulfill(served(new URL(r.request().url()).pathname)) : r.abort());
  const real = realList && { plan: JSON.parse(fs.readFileSync(realList, "utf8")), made: JSON.parse(fs.readFileSync(realMade, "utf8")), market: realSales && JSON.parse(fs.readFileSync(realSales, "utf8")), items: realItems && JSON.parse(fs.readFileSync(realItems, "utf8")) };
  await page.addInitScript(pretend, real || { plan, made, market });
  const open = async hash => { await page.goto("https://page.test/" + hash); await page.waitForFunction(() => !document.querySelector('#view [data-do]:disabled:not([data-do="done"]), #cp-lq:disabled') && document.querySelector("#view .tabs, #view h2, #cp-lq") && !document.querySelector("#view .skeleton")); };
  const wide = () => page.evaluate(() => document.documentElement.scrollWidth - innerWidth), text = s => page.textContent(s), pass = name => console.log("PASS " + name);
  if (real) { // only pictures and widths, with the owner's own list
    for (const [w, h, dark] of [[380, 800, 0], [1280, 860, 1]]) for (const at of ["#crafts", "#crafts--recipes", "#listings", ...real.plan.crafts.map(c => "#crafts--recipe--" + c.id)]) {
      await page.setViewportSize({ width: w, height: h }); await page.emulateMedia({ colorScheme: dark ? "dark" : "light" }); await open(at); if (await wide() > 0) console.log("TOO WIDE", w, at);
      if (["#crafts", "#crafts--recipes", "#listings", "#crafts--recipe--" + real.plan.crafts[0].id].includes(at)) await page.screenshot({ path: path.join(shots, `${at.slice(1)}-${w}.png`), fullPage: at === "#listings" || at === "#crafts" }); }
    console.log("errors:", errors); return browser.close();
  }
  const mine = id => page.evaluate(i => D["mine/" + i], id);
  await open("");
  const first = ".craft.first", row_ = n => `.craft:has-text("${n}")`, menu = async (n, act) => { await page.click(row_(n) + ' [data-do="menu"]'); await page.click(`${row_(n)} [data-do="${act}"]`); }, craftPage = (id, part) => open(`#crafts--recipe--${id}${part ? "--" + part : ""}`);
  assert.equal(await text('.tabs a'), "To do (2)"); assert.match(await text(first), /Pair.*0 of 2 made.*Buy: 2 bases, 1 material.*Old price.*Buy/s); assert.doesNotMatch(await text(row_("Staff")), /Old price/); assert.match(await text(".tabs-row"), /Ask for new prices/);
  pass("the to-do fills itself, says what comes next, and only the craft with old prices is flagged");
  assert.match(await text(".total"), /About .* to spend/); await page.click('a:text("Buy for all crafts")'); await page.waitForSelector(".cols"); assert.match(await text("#view"), /Max 5 chaos/); assert.match(await text("#view"), /about 0\.36 div/); assert.match(await text("#view"), /of 18/); // Pair is written for one and wanted twice: 12, and 6 for the staff
  pass("one shopping list holds what every craft needs, for the number wanted");
  await page.fill('[data-have="m:Greater Exalted Orb"]', "14"); await page.keyboard.press("Enter"); assert.equal((await mine("one")).got["m:Greater Exalted Orb"], 12); assert.equal((await mine("two")).got["m:Greater Exalted Orb"], 2); assert.match(await text("#view"), /about 0\.08 div/);
  const top = () => page.locator(".cols .what strong").first().textContent(); assert.equal(await top(), "Gloves"); await page.click('[data-ids="one"][data-tick="b:base"]'); assert.equal(await top(), "Gloves"); await open(""); await open("#crafts--buy"); assert.equal(await top(), "Magic staff");
  pass("part of an amount can be bought, and a row stays in place until the view is opened again");
  await craftPage("one"); assert.match(await text(".phase.make"), /Use it/); assert.equal(await page.locator(".phase.buy").count(), 0); await page.fill("#cp-count-one", "4"); await page.keyboard.press("Enter"); await page.click(".track a:text('Buy')"); await page.waitForSelector(".phase.buy"); assert.equal(await page.isChecked('[data-ids="one"][data-tick="b:base"]'), false); assert.equal(await page.inputValue('[data-ids="one"][data-have="b:base"]'), "2");
  pass("a higher number needs the rest bought, and a craft opens at its next part");
  await page.click('[data-do="more"]'); await open(""); await menu("Pair", "skip"); assert.equal(await text('.tabs a'), "To do (1)"); await page.click("#cp-off summary"); await page.click('#cp-off [data-do="add"]'); assert.match(await text(row_("Pair")), /1 of 4 made/);
  assert.equal((await mine("one")).got["b:base"], 2); assert.equal((await mine("one")).count, 4);
  pass("a craft that was put off comes back with what was bought and made");
  assert.match(await text(first), /Pair/); await menu("Pair", "down"); assert.match(await text(first), /Staff/); await menu("Pair", "up"); assert.match(await text(first), /Pair/); await menu("Staff", "first"); assert.match(await text(first), /Staff/);
  pass("crafts can be moved up, down and to the top");
  await craftPage("two", "sell"); assert.equal(await page.isDisabled('[data-do="done"]'), true); await page.fill("#cp-made-two", "2"); await page.keyboard.press("Enter"); await page.click('[data-do="done"]'); await page.click("[data-undo]"); assert.equal(await page.inputValue("#cp-made-two"), "2");
  await page.click('[data-do="done"]'); await open(""); assert.equal(await text('.tabs a'), "To do (1)"); assert.match(await text("#cp-done"), /Staff.*2 made/s);
  pass("a finished craft counts what was made, can be undone, and stays away");
  await craftPage("three"); await page.click('[data-do="add"]'); await page.click('.phase.buy [data-tick="b:base"]'); assert.equal(await page.locator(".phase.buy").count(), 1, "ticking the base leaves the rest of the list open"); await page.click('[data-do="bought"]'); await page.waitForSelector(".phase.make"); await page.click("[data-undo]"); await craftPage("three", "buy"); assert.match(await text(".phase.buy"), /About .* to go/); await page.click('[data-do="bought"]'); await craftPage("three", "buy"); assert.match(await text(".phase.buy"), /All bought\..*Go on to step 1/s); await page.evaluate(() => { delete D["mine/three"]; sessionStorage.setItem("D", JSON.stringify(D)); }); pass("the buying stays open while things are ticked, and all of it takes one press");
  await craftPage("one", "buy"); await page.click('[data-do="lacks"]'); await page.fill("#cp-lack-base", "3"); await page.click('[data-do="fewer"]'); assert.equal(await page.inputValue("#cp-count-one"), "3"); await open(""); assert.match(await text(first), /Only 3 of 4 bases/);
  await craftPage("one", "buy"); assert.equal((await mine("one")).short[0].most, "5 chaos"); await page.click('[data-do="lacks"]'); await page.fill("#cp-lack-base", "0"); await page.click('[data-do="fewer"]'); assert.match(await text("#toast"), /too few/); await page.click('[data-do="later"]');
  await page.click("[data-undo]"); assert.deepEqual([(await mine("one")).off, (await mine("one")).again, (await mine("one")).short.length], [false, "", 1]); await page.click('[data-do="lacks"]'); await page.fill("#cp-lack-base", "0"); await page.click('[data-do="later"]'); await open("");
  assert.equal(await text('.tabs a'), "To do (0)"); assert.match(await text("#cp-off"), /Pair.*Comes back/s); await page.evaluate(() => { const real = Date.now; Date.now = () => real() + 5 * 36e5; dispatchEvent(new Event("hashchange")); }); assert.equal(await text('.tabs a'), "To do (1)"); await open(""); await page.click("#cp-off summary").catch(() => {}); if (!await page.isVisible("[data-do=add]")) await page.click("#cp-off summary"); await page.click("[data-do=add]");
  pass("too few bases makes the craft smaller or brings it back later, and is noted for the next plan");
  await craftPage("one", "sell"); await page.click('[data-do="results"]'); await page.click('[data-what="Good"]'); assert.match(await text("#toast"), /at 7 div/); await page.click("#n-listings"); await page.waitForSelector("#cp-lq"); assert.match(await text('.pick:has-text("Pair")'), /Good.*7 div/s);
  pass("a result goes onto the listings at the craft's price");
  const row = n => `.sale:has-text("${n}")`, line = n => `.pick:has-text("${n}")`, paste = t => page.evaluate(x => { const d = new DataTransfer(); d.setData("text", x); (document.getElementById("cp-paste") || document.body).dispatchEvent(new ClipboardEvent("paste", { clipboardData: d, bubbles: true, cancelable: true })); }, t);
  assert.match(await text("#view"), /On sale \(4\)/); assert.equal(await page.locator("#view i").count(), 0); assert.match(await text(line("fire damage")), /20 div/); assert.match(await text(row("attack speed")), /over 8 hours.*10 div → 8 div.*Done, 8 div/s); assert.match(await text(line("cast speed")), /20 div if it hasn’t sold by/);
  await page.click(row("fire damage") + ' [data-sale="use"]'); assert.match(await text(line("fire damage")), /14 div/); assert.equal((await page.evaluate(() => D["items/live-a"])).price.text, "14 divine");
  assert.match(await text(line("fire damage")), /Oak Staff, 5 to 9 fire damage/); await page.click(row("attack speed") + ' [data-sale="find"]'); assert.equal(await page.evaluate(() => navigator.clipboard.readText()), '"10% increased Attack Speed"');
  const same = { base: "Vaal Axe", ilvl: 80, stats: "pdps=100 edps=200 quality=20", mods: ["Adds 5 to 9 Cold Damage {P1}", "Adds 90 to 99 Fire Damage {P1}"] }; assert.match(Market.label({ ...same, mods: ["+4 to Level of all Melee Skills {S2}"] }), /^\+4 melee Vaal Axe/); assert.equal(Market.label(same), "Vaal Axe, 300 damage, mostly fire"); assert.equal(Market.find(same, [same, { mods: ["Adds 90 to 99 Fire Damage {P3}"] }]), '"Adds 5 to 9 Cold Damage"');
  assert.equal(Market.called({ live: { name: "Dire Rod" }, doc: { result: true } }), "Dire Rod"); assert.equal(Market.called({ live: {} }), null); assert.equal(Market.called({ live: { name: "" } }), ""); assert.equal(Market.rows({ items: [{ ...same, id: "x", name: "Dire Rod", price: divs(1), prices: [] }] }, {})[0].base, "Vaal Axe");
  for (const [told, want] of [["2026-12-27T00:00Z", undefined], ["2026-12-27T02:00Z", "6 divine"]]) assert.equal(Market.rows({ items: [{ ...same, id: "x", price: divs(3), prices: [{ ...divs(3), at: "2026-12-27T01:00Z" }] }], advice: { x: { ...{ price: divs(6), why: "slow" }, at: told } } }, {})[0].advice?.price.text, want, "a price changed since the advice ends it");
  pass("the last check fills the listings, each named by what sets it apart, and a suggested price takes one press");
  assert.equal(await page.isVisible(".side"), false); await page.click(line("fire damage")); assert.match(await text(".side"), /<i>Melee<\/i>.*Adds 5 to 9 Fire Damage.*At 14 div/s); assert.equal(await page.isVisible(".side"), true); await page.click('.side [data-sale="shut"]'); assert.equal(await page.isVisible(".side"), false);
  await page.fill("#cp-lq", "CAST ash"); assert.equal(await page.locator(".pick").count(), 1); assert.equal(await page.evaluate(() => document.activeElement.id), "cp-lq"); await page.fill("#cp-lq", "zzz"); assert.match(await text("#view"), /Nothing here matches “zzz”/); await page.fill("#cp-lq", "");
  const tops = () => page.locator(".pick .num").allTextContents(); assert.equal((await tops())[0], "30 div"); await page.selectOption("#cp-sort", "low"); assert.equal((await tops()).at(-1), "30 div"); await page.selectOption("#cp-sort", "high");
  await page.click(line("cast speed")); await page.click('.side [data-sale="edit"]'); await page.click('.side [data-sale="down"]'); assert.match(await text(row("cast speed")), /List it/); assert.equal(await page.locator(line("cast speed")).count(), 0); await page.click("[data-undo]"); assert.equal(await page.locator(line("cast speed")).count(), 1);
  pass("a press opens an item, the list can be searched and sorted, and an item taken down waits for a price");
  await page.click('.top [data-sale="new"]'); await paste(copied("Grim Song", "Oak Staff", "Adds 3(2-4) to 5(4-9) Cold Damage\r\n+9 to Dexterity")); assert.match(await text("#view"), /Waiting for a price \(1\)/); assert.match(await text(row("Grim Song")), /List it/);
  await page.fill(row("Grim Song") + " input", "6,5"); await page.click('#title').catch(() => {}); await page.evaluate(() => dispatchEvent(new Event("hashchange"))); assert.equal(await page.inputValue(row("Grim Song") + " input"), "6,5");
  await page.click(row("Grim Song") + ' [data-sale="price"]'); assert.match(await text("#view"), /On sale \(5\)/); assert.doesNotMatch(await text("#view"), /Waiting for a price/); assert.match(await text(line("Grim Song")), /6\.5 div/); await page.click('.paste [data-sale="new"]'); await paste(copied("Pale Song", "Oak Staff", "+1 to Strength", "3 chaos")); assert.match(await text(line("Pale Song")), /3 chaos/);
  await page.click('.top [data-sale="new"]'); await paste("hello"); assert.match(await text("#toast"), /isn’t an item/);
  pass("a pasted item waits for a price, and is on sale once it has one");
  await page.evaluate(([now, m]) => { const p = structuredClone(m); p.read_at = now; p.items = [{ ...p.items[1], price: { amount: 9, unit: "divine", text: "9 divine" }, mods: ["Adds 3 to 5 Cold Damage {P9}", "+9 to Dexterity"], id: "live-z" }]; p.sold.push({ id: "sale-2", at: now, item: "Pale Song Oak Staff", price: { amount: 3, unit: "chaos", text: "3 chaos" }, mods: [] }); F["poe2/sales/my-listings/page.json"] = p; const real = Date.now; Date.now = () => real() + 60000; document.dispatchEvent(new Event("visibilitychange")); }, [new Date(Date.now() + 5000).toISOString(), market]);
  await page.waitForFunction(() => /On sale \(1\)/.test(document.querySelector("#view").textContent)); assert.match(await text(line("Grim Song")), /9 div/); await page.click('.tabs a:text-is("History")'); await page.waitForSelector("#cp-past"); const past = async k => { await page.selectOption("#cp-past", k); return text(".picks"); }; assert.match(await past("sold"), /Pale Song/); assert.doesNotMatch(await past("sold"), /fire damage/); assert.match(await past("unseen"), /fire damage/);
  pass("the next check updates the prices, sales come from the history only, and what is missing isn't called sold");
  await open("");
  await page.click('[data-do="ask"]'); assert.match(await page.evaluate(() => navigator.clipboard.readText()), /new sale prices for these crafts and update the list: Pair \(priced/);
  pass("the request for new prices can be copied");
  await page.click("#n-recipes"); await page.waitForSelector(".rec"); assert.equal(await page.locator(".rec").count(), 3); await page.fill("#cp-q", "belt"); assert.equal(await page.locator(".rec").count(), 1);
  await page.click('[data-do="add"]'); assert.equal(await text('.tabs a'), "To do (2)"); await page.fill("#cp-q", ""); await page.click("#cp-more"); await page.selectOption("#cp-show", "all"); assert.equal(await page.locator(".rec").count(), 4);
  await page.click('.rec a:text-is("Staff")'); await page.waitForSelector("ol li"); const said = await page.innerHTML("#view");
  assert.match(said, /&#60;b&#62;|&lt;b&gt;/); assert.match(said, /A try costs 0\.87 div/);
  assert.match(await text(".phase.make .outs"), /It <b>misses<\/b>\. Sell like these\..*2 div, an estimate/); await page.click(".track a:text('Buy')"); await page.waitForSelector(".phase.buy"); assert.match(await text(".phase.buy .outs"), /Make fewer/); assert.match(await page.innerHTML("#view"), /href="https:\/\/example.com\/two"/); await page.click(".track a:text('Sell')"); await page.waitForSelector(".phase.sell"); assert.match(await text(".phase.sell"), /List it\.[\s\S]*No sale\. Cut it/);
  pass("every way out stands at its step, beside the buying or beside the selling");
  pass("every recipe can be found, added and opened, and its text is never markup");
  await open("#crafts--recipe--three--buy"); assert.match(await text("#view"), /link on its way/); assert.match(await text(".old-price"), /Getting old.*Ask for new prices/s);
  pass("a link made for an older search isn’t shown");
  await page.evaluate(p => { p.crafts.push({ ...p.crafts[1], id: "four", name: "Fresh craft" }); p.next.push({ id: "four", count: 1, since: new Date().toISOString() }, { id: "two", count: 1, since: new Date(Date.now() + 1000).toISOString() }); p.next.splice(1, 1); F["poe2/crafting/steps.json"] = p; }, plan);
  await page.evaluate(() => { const real = Date.now; Date.now = () => real() + 60000; document.dispatchEvent(new Event("visibilitychange")); }); await page.waitForFunction(() => views.crafts.home().count === 4);
  await page.click("#n-recipes"); await page.waitForSelector(".rec"); assert.match(await text('.rec:has-text("Fresh craft")'), /New/);
  pass("a craft added to the list appears without a reload or a new page, and one asked for again comes back");
  await page.evaluate(() => { window.broken = true; location.hash = "crafts"; }); await page.waitForSelector(".craft"); await page.evaluate(() => { location.hash = "crafts--recipe--one"; }); await page.waitForSelector(".where"); await page.click('[data-do="more"]'); await page.waitForSelector('#view .note:has-text("isn’t saved yet")');
  await page.evaluate(() => { window.broken = false; }); await page.click('[data-do="again"]'); await page.waitForFunction(() => D["mine/one"].made === 2 && !document.querySelector("#view .note").textContent);
  pass("a change that didn’t save says so and is sent again");
  await open(""); await page.waitForFunction(() => /^read \d crafts, 2 links, 3 listings$/.test(D["status/last"]?.said)); assert.equal(await text("#view .note"), "");
  pass("the reading is reported");
  const found = await page.evaluate(() => ["crafts", "listings"].map(n => [views[n].search(), views[n].home()]));
  assert.deepEqual(found[0][0].find(x => x.title === "Pair").parts, ["crafts", "recipe", "one"]); assert.ok(!found[0][0].some(x => x.title === "Gone")); assert.equal(found[0][1].title, "Pair"); assert.match(found[0][1].lines.join("|"), /Needs a new price: Pair/); assert.doesNotMatch(found[0][1].lines.join(), /[<&]/);
  assert.match(found[1][1].title, /on sale/); assert.deepEqual(found[1][1].parts, ["listings"]); assert.equal(typeof found[1][1].on, "number"); assert.ok(found[1][1].asked > 0); assert.equal(found[0][1].ids[0], "one"); assert.equal(found[0][1].ids.length, found[0][1].count);
  pass("the app's search and start page get the craft to do now, old prices and the listings");
  await page.addInitScript(() => { window.refuse = true; }); await open(""); assert.match(await text("#view .note"), /isn’t allowed to read.*copy from/s);
  pass("without access to the files the last copy is shown, with its time");
  for (const w of [360, 720, 1280]) for (const at of ["#crafts", "#crafts--recipes", "#crafts--buy", "#listings", "#listings--history", "#crafts--recipe--two", "#crafts--recipe--gone"]) { await page.setViewportSize({ width: w, height: 760 }); await open(at); assert.ok(await wide() <= 0, `${at} at ${w}`); }
  assert.deepEqual(errors, []); pass("nothing is wider than the screen, and no script error");
  await browser.close();
})().catch(e => { console.error("FAIL", e); process.exit(1); });
