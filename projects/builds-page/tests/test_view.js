// The builds view in Chromium with made-up builds and a stand-in for the app: node projects/builds-page/tests/test_view.js
const assert = require("node:assert"), fs = require("node:fs"), path = require("node:path"), zlib = require("node:zlib"), { chromium } = require("playwright");
const PAGE = path.join(__dirname, "..", "page"), HOSTILE = "<img src=x onerror=window.hurt=1>";
const st = (dps, ehp, rarity) => ({ dps, ehp, rarity, life: 2000, es: 500, mana: 400, spirit: 100, spirit_unreserved: 0, fire_res: 75, cold_res: 75, lightning_res: 75, chaos_res: 50, crit: 10, mana_regen: 9, mana_cost_ps: 4, str: 50, dex: 60, int: 70, move: 30 });
const version = (name, s, facts = {}) => ({ title: name, name, cls: "Monk", asc: "Invoker", lvl: 90, st: s, gear: { "Weapon 1": 0, Helmet: 1 }, jewels: [], src: [["Palm", 9e5]], pas: [[0, 1]], alloc: [1], granted: [], pts: 1, attrs: {}, tree: "t", custom: [], facts,
  groups: [{ f: 1, m: 1, l: "HOLD: Palm", now: { Palm: [21, 0] }, num: [["Palm", { hit: 1000, crit: 10, multi: 2, types: [["fire", 100]], cost: [["Mana", 5]] }]], g: [["Palm", 20], ["Heft", 1, 0, 1]] }] });
const builds = {
  strong: [{ name: "Strong Palm", yours: true, buttons: "One: Palm" }, [version("Early", st(1e6, 9000, 100)), version("End", st(25e6, 41000, 105), { "Travel speed": "11 m/s" })], 1, "passed"],
  weak: [{ name: `Weak ${HOSTILE}`, buttons: "Two: Palm and Blink" }, [version("End", st(3e6, 50000, 100), { "Travel speed": "6 m/s" })], 0, "conditional"],
  gone: [{ name: "Gone Palm", dropped: "It needs a swap." }, [version("End", st(9e7, 9000, 100))], 0, "unchecked"] };
const cards = [], files = {};
for (const [id, [entry, v, main, state]] of Object.entries(builds)) {
  const check = { state, receipt: "abc", made: "2026-12-26 10:00 UTC", ...(state === "conditional" ? { rests: [{ kind: "open", about: "Every bolt hits.", yes: 3e6, no: 1e6 }] } : {}) };
  cards.push({ id, cls: "Monk, Invoker", classes: ["Invoker", "Monk"], sub: "", main, skill: "Palm", check, mark: "1", ...entry, v: v.map(x => ({ name: x.name, lvl: 90, dps: x.st.dps, ehp: x.st.ehp, rarity: x.st.rarity, res: [75, 75, 75, 50], state, speed: parseFloat(x.facts["Travel speed"]) || null, ...(state === "conditional" ? { low: [1e6, "one bolt hits"] } : {}) })) });
  files[`build-gallery/data/builds/${id}.json`] = { format: 2, build: { id, cls: "Monk, Invoker", loop: ["Hold it."], catch: "", ...entry, main, v, checks: v.map(() => check) }, nodes: [{ n: "Easy Going", k: "n", l: ["10% more"] }], gems: { Palm: { c: 1, d: "Hits.", l: ["Deals 5"] }, Heft: { c: 1, d: "", l: ["30% more"] } }, said: [["Deals 6"]], has: [["pob", "Palm - dev.xml"], ["game", "Palm.build"]], img: {},
    items: [{ n: "Big Staff", b: "Oak Staff", r: "rare", t: "Staff", l: [["m", "+4 to Level"], "", ["m", HOSTILE]] }, { n: "Vertex", b: "Mask", r: "unique", t: "Helmet", l: [["m", "+1"]] }] };
}
for (const id in builds) files[`build-gallery/data/files/${id}.json`] = { format: 3, files: ["<PathOfBuilding/>", "{}"].map((x, i) => ({ name: ["Palm - dev.xml", "Palm.build"][i], code: zlib.deflateSync(x).toString("base64url") })) };
files["build-gallery/data/index.json"] = { format: 2, note: "", builds: cards };
files["build-gallery/data/trees/t.json"] = { n: [1, 0, 0, 1, 2, 90, 90, 0], e: [0, 1] };

function app(files) {
  window.claude = { use: async n => n === "downloads" ? { save: async f => { window.saved = f; } } : null }; // what the real app gives a view, no more
  const href = (...p) => "#" + p.filter(x => x != null && x !== "").join("--"), read = async p => { if (window.broken || !files[p]) throw Error("no"); return structuredClone(files[p]); };
  const ctx = { read, watch: async (p, f) => f(await read(p)), href, go: (...p) => { location.hash = href(...p); }, toast() {}, copy: async x => { window.copied = x; }, title: t => { document.title = t; } };
  addEventListener("load", () => { const view = window.view = Views.builds.mount(document.getElementById("main"), ctx), go = () => view.route(location.hash.slice(1).split("--").slice(1)); addEventListener("hashchange", go); go(); });
}

(async () => {
  const browser = await chromium.launch(), page = await browser.newPage({ viewport: { width: 380, height: 760 } }), errors = [];
  page.on("pageerror", e => { errors.push(e.message); console.error(e.stack.slice(0, 400)); }); page.on("console", m => m.type() === "error" && !/Failed to load/.test(m.text()) && console.error(m.text().slice(0, 300))); page.setDefaultTimeout(4000);
  await page.route("**/*", r => { const p = new URL(r.request().url()).pathname; return /^\/builds\.(js|css)$/.test(p) ? r.fulfill({ path: path.join(PAGE, p) }) : p === "/" ? r.fulfill({ contentType: "text/html", body: `<!DOCTYPE html><meta name="viewport" content="width=device-width"><link rel="stylesheet" href="builds.css"><style>*{box-sizing:border-box;min-width:0}[hidden]{display:none!important}.scroll{overflow-x:auto}body{margin:0;padding:16px}</style><main id="main"></main><script src="builds.js"></script><script>(${app})(${JSON.stringify(files).replace(/</g, "\\u003c")})</script>` }) : r.abort(); });
  const open = async (hash, wait) => { await page.goto("about:blank"); await page.goto("https://page.test/#builds" + hash); await page.waitForSelector(wait); };
  const names = () => page.$$eval(".b-name a", x => x.map(a => a.textContent)), wide = () => page.evaluate(() => document.documentElement.scrollWidth - innerWidth), pass = n => console.log("PASS " + n);

  await open("", ".b-row"); assert.deepEqual(await names(), ["Strong Palm", `Weak ${HOSTILE}`]); assert.ok(await wide() <= 0); assert.deepEqual(await page.evaluate(() => view.search().map(x => x.parts)), [["builds", "strong"], ["builds", "weak"]]); assert.match(await page.textContent(".b-row:nth-child(2)"), /3\.00M.*1\.00M if one bolt hits/s); pass("the list leaves out dropped builds and starts with the most damage");
  await page.click("[data-only=meets]"); assert.deepEqual(await names(), ["Strong Palm"]); await page.click("[data-only=meets]");
  await page.click("[data-only=dropped]"); assert.deepEqual(await names(), ["Gone Palm"]); assert.match(await page.textContent(".b-row"), /Dropped.*It needs a swap/s); await page.click("[data-only=dropped]");
  await page.fill("#b-q", "nothing"); await page.click("[data-reset]"); assert.equal((await names()).length, 2); pass("filters and search");
  for (const i of [0, 1]) await page.locator("[data-compare]").nth(i).click();
  await page.click("[data-open-compare]"); await page.waitForSelector(".b-cmp"); assert.equal(await page.evaluate(() => location.hash), "#builds--compare--strong.1--weak.0"); assert.ok(await wide() <= 0);
  await page.goBack(); await page.waitForSelector(".b-row"); pass("two builds side by side, and back");
  await page.click("[data-clear]"); await page.click(".b-name a"); await page.waitForSelector(".b-big"); assert.match(await page.textContent(".b-big"), /25\.0M.*41\.0k.*11 m\/s/s);
  await page.click("[data-get=code]"); assert.match(await page.waitForFunction(() => window.copied).then(h => h.jsonValue()), /^[\w-]+$/); await page.locator("[data-get=save]").nth(1).click(); assert.deepEqual(await page.waitForFunction(() => window.saved).then(h => h.jsonValue()), { filename: "Palm.build", data: "{}" }); pass("a build's files, copied and saved");
  await page.locator(".b-tabs a, .b-tabs button", { hasText: "Gear" }).click(); await page.click('[data-tip="Weapon 1"]'); assert.equal(await page.evaluate(() => document.querySelector("#b-tip").matches(":popover-open")), true); assert.match(await page.textContent("#b-tip"), /Big Staff.*\+4 to Level/s);
  await page.click('#b-tip > button'); assert.equal(await page.evaluate(() => document.querySelector("#b-tip").matches(":popover-open")), false); pass("a build, its gear and an item");
  await page.locator(".b-tabs a, .b-tabs button", { hasText: "Skills" }).click(); await page.waitForSelector(".gem"); assert.match(await page.textContent(".gem"), /Palm.*Heft.*30% more/s);
  await page.locator(".b-tabs a, .b-tabs button", { hasText: "Tree" }).click(); await page.waitForSelector(".treebox svg"); assert.ok(await wide() <= 0); pass("skills and passives");
  await open("--strong--overview--1", ".b-big"); assert.match(await page.textContent(".b-big"), /1\.00M/); await open("--weak", ".b-note"); assert.match(await page.textContent(".b-note"), /Conditional.*Nobody has tested this.*Every bolt hits\..*If true 3\.00M.*If not 1\.00M/s);
  await open("--nobody", ".empty"); assert.match(await page.textContent(".empty"), /no build at this address/); pass("addresses of a version, a conditional build and a missing one");
  await open("", ".b-row"); await page.evaluate(() => { window.broken = true; location.hash = "builds--strong"; }); await page.waitForSelector("[data-retry]"); await page.evaluate(() => { window.broken = false; }); await page.click("[data-retry]"); await page.waitForSelector(".b-big"); pass("files that can't be read, then can");
  assert.equal(await page.evaluate(() => window.hurt), undefined); assert.deepEqual(errors, []); pass("names from files never run, and no errors");
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
