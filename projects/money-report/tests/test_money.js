// The Money tab in the companion app in Chromium with made-up sales and store: node projects/money-report/tests/test_money.js
const assert = require("node:assert"), fs = require("node:fs"), path = require("node:path"), { chromium } = require("playwright");
const ROOT = path.join(__dirname, "..", ".."), DIRS = ["money-report/app", "app/page"].map(d => path.join(ROOT, d)), DAY = 864e5;
const noon = new Date(); noon.setHours(12, 0, 0, 0); const at = (days, h = 0) => new Date(+noon - days * DAY + h * 36e5).toISOString();
// 100 div a day on the five full days before yesterday's last sale, and 3 mirror prices, up 300 in three days.
const MONEY = { made_at: at(0), mirror: [[at(6), 900], [at(4), 1000], [at(1), 1300]], sales: [...[6, 5, 4, 3, 2].flatMap(d => [[at(d), 60], [at(d, 1), 40]]), [at(1), 10]], on_sale: { at: at(0), count: 2, asked: 90 },
  fast: [{ name: "Amulets", sold: 8, of: 10 }, { name: "<b>Staves</b>", sold: 1, of: 9 }], hours: { differ: false, sales: 40, rows: [0, 4, 8, 12, 16, 20].map(f => ({ from: f, to: f + 4, chance: .02 + f / 1e3, low: .01, high: .05 })) } };
const FILES = { "poe2/app/menu.json": { groups: [{ id: "g", name: "Money" }], pages: [{ id: "zero-to-mirror", group: "g", kind: "page", icon: "coins", title: "0 to mirror", blurb: "Steps.", file: "ztm.html", updated: "2026-12-24" }] }, "poe2/sales/money.json": MONEY,
  "poe2/ztm.html": `<!DOCTYPE html><html><head></head><body><input id="bank"><script>document.getElementById("bank").value=(JSON.parse(localStorage.getItem("zero-to-mirror")||"{}").bank)||"none"</script></body></html>` };
function pretend(F) { if (self !== top) return; const D = window.D = JSON.parse(sessionStorage.D || "{}");
  window.claude = { use: async n => ({ files: { list: async () => ({ entries: [] }), read: async p => { if (!(p in F)) throw { code: "not_found" }; return { bytes: new TextEncoder().encode(typeof F[p] === "string" ? F[p] : JSON.stringify(F[p])) }; } },
    db: { doc: k => ({ get: async () => ({ exists: k in D, data: () => D[k] }), set: async v => { if (window.broken) throw { code: "unavailable" }; D[k] = structuredClone(v); sessionStorage.D = JSON.stringify(D); } }), collection: () => ({ onSnapshot() {} }) } })[n] || null }; }
(async () => {
  const browser = await chromium.launch(), errors = [], pass = t => console.log("PASS " + t);
  async function open(store = {}, files = FILES) { const context = await browser.newContext({ viewport: { width: 1280, height: 900 } }), page = await context.newPage(); page.setDefaultTimeout(8000); page.on("pageerror", e => errors.push(e.stack));
    await context.route("**/*", r => { const u = new URL(r.request().url()), n = u.pathname === "/" ? "index.html" : path.basename(u.pathname), f = DIRS.map(d => path.join(d, n)).find(f => fs.existsSync(f)); u.host === "page.test" && f ? r.fulfill({ body: fs.readFileSync(f), contentType: { ".html": "text/html", ".css": "text/css", ".js": "text/javascript" }[path.extname(f)] }) : r.abort(); });
    await page.addInitScript(s => { if (self === top) sessionStorage.D ||= JSON.stringify(s); }, store); await page.addInitScript(pretend, files); await page.goto("https://page.test/#money"); return page; }
  const text = p => p.locator(".money").innerText();

  let page = await open(); await page.locator(".money form").waitFor(); let said = await text(page);
  assert.match(said, /How far off a mirror are you\?/); assert.match(said, /Stash unknown/); assert.match(said, /On sale 90 div asked/); assert.doesNotMatch(said, /still to go/); pass("without a number it asks for one and makes nothing up");
  assert.match(said, /The mirror went up 300 div since .*, about 100 a day. You sold 100 a day./); assert.match(said, /8 of 10/); assert.match(said, /<b>Staves<\/b>/); assert.match(said, /No time stands out/); assert.match(said, /Weekdays can be compared from/); pass("sales, what sells fast and the time of day show");
  await page.fill("#m-stash", "abc"); await page.getByRole("button", { name: "Save" }).click(); await page.getByText("Type a number, like 350.").waitFor(); assert.equal(await page.evaluate(() => D["prefs/money"]), undefined);
  await page.fill("#m-stash", "1,000"); await page.keyboard.press("Enter"); await page.waitForFunction(() => D["prefs/money"]?.log[0]?.div === 1000); said = await text(page); assert.match(said, /83% of a mirror/); assert.doesNotMatch(said, /Up to/); assert.match(said, /210 div\s*still to go/); assert.match(said, /3 days\s*at today’s price, if you spend nothing/);
  await page.fill("#m-stash", "1010"); await page.keyboard.press("Enter"); await page.waitForFunction(() => D["prefs/money"]?.log.length === 1 && D["prefs/money"].log[0].div === 1010); await page.reload(); await page.getByText("200 div").first().waitFor(); assert.equal(await page.inputValue("#m-stash"), "1010"); pass("a typed number is kept, and a correction replaces it");
  await page.evaluate(() => { window.broken = true; }); await page.fill("#m-stash", "5"); await page.keyboard.press("Enter"); await page.getByText("couldn’t be saved").waitFor(); assert.equal(await page.inputValue("#m-stash"), "1010"); pass("a number that can't be saved doesn't stay on the page");

  page = await open({ "prefs/money": { log: [{ at: at(4, -1), div: 200 }] } }); await page.getByText("Up to 46% of a mirror").waitFor(); said = await text(page);
  assert.match(said, /Stash 510 div/); assert.match(said, /You had 200 on .*The 310 div you sold since is added/); assert.match(said, /700 div\s*still to go, at least/); pass("sales since the last number are added, and it says spending isn't known");
  await page.getByRole("button", { name: "Open" }).click(); await page.waitForURL(/#guide--zero-to-mirror$/); const frame = async () => { await page.locator("iframe.frame").waitFor(); await page.waitForTimeout(150); return page.frames().find(f => f !== page.mainFrame()).inputValue("#bank"); }; assert.equal(await frame(), "510");
  await page.goto("https://page.test/#money"); await page.fill("#m-stash", "650"); await page.keyboard.press("Enter"); await page.waitForFunction(() => D["prefs/money"].log.length === 2); said = await text(page); assert.match(said, /you sold 310 div and made about 140 more in other ways/);
  await page.getByRole("button", { name: "Open" }).click(); await page.waitForURL(/#guide--/); assert.equal(await frame(), "650"); pass("0 to mirror opens with the number filled in, also the second time");

  page = await open({ "prefs/money": { log: [{ at: at(6, -1), div: 500 }, { at: at(1, 1), div: 460 }] } }); await page.getByText("you sold 510 div and spent about 550").waitFor(); assert.match(await text(page), /Never\s*at this rate/); pass("two numbers show what was spent, and a stash that shrinks has no date");
  await page.locator(".plot").hover({ position: { x: 60, y: 60 } }); assert.match(await page.locator(".plot output").innerText(), /^900 div/); pass("pointing at the line shows the price of that day");
  await page.fill("#m-stash", "77"); await page.setViewportSize({ width: 1000, height: 900 }); await page.waitForTimeout(100); assert.equal(await page.inputValue("#m-stash"), "77"); pass("a redraw keeps what is being typed");
  for (const width of [320, 390, 760, 1000, 1280]) { await page.setViewportSize({ width, height: 800 }); await page.waitForTimeout(80); assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth && [...document.querySelectorAll(".money .card")].every(c => c.scrollWidth <= c.clientWidth + 1)), `too wide at ${width}`); } pass("nothing is wider than the screen");

  const month = { ...MONEY, sales: Array.from({ length: 31 }, (_, i) => [at(31 - i), 70]) }; page = await open({}, { ...FILES, "poe2/sales/money.json": month }); await page.getByText("Sold per weekday, in div").waitFor(); assert.equal((await text(page)).match(/day\n+70\n?/g).length, 7); pass("after four weeks the weekdays are compared");
  page = await open({}, { ...FILES, "poe2/sales/money.json": { made_at: at(0), mirror: [], sales: [], on_sale: { count: 0, asked: 0 }, fast: [], hours: { rows: [], differ: false, sales: 0 } } }); await page.getByText("No mirror price yet").waitFor(); await page.getByText("Not enough sales yet.").waitFor(); pass("it opens with no sales at all");
  assert.deepEqual(errors, []); pass("no script error"); await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
