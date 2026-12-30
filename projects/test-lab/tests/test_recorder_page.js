// The recorder in the app: Run, copies, Remove, Stop, Carry on, Save; a phone; no store; a reload while recording. The PC (files, the program) is pretended.
const { chromium } = require("playwright"), fs = require("fs"), path = require("path"), assert = require("assert"), folder = process.argv[2];
const fake = mode => {
  const D = { "lists/twink-gear": { title: "Twink gear", why: "Everything for levelling.", asked: "2026-12-28" } }, subs = []; window.D = D;
  const F = window.F = JSON.parse(sessionStorage.getItem("F") || "{}"), keep = () => sessionStorage.setItem("F", JSON.stringify(F));
  const snap = k => ({ id: k.split("/")[1], exists: k in D, data: () => D[k] }), fire = () => subs.forEach(([c, f]) => f({ docs: Object.keys(D).filter(k => k.startsWith(c + "/")).map(snap) }));
  const db = { collection: c => ({ onSnapshot: f => { subs.push([c, f]); setTimeout(fire, 20); return () => {}; } }), doc: k => ({ get: async () => snap(k), set: async v => { D[k] = structuredClone(v); fire(); } }) };
  const spawn = (exe, a) => { const h = {}, o = [], say = t => o.forEach(g => g(t)), p = { stdout: { on: (e, g) => o.push(g) }, stderr: { on() {} }, on: (e, g) => h[e] = g };
    if (exe.endsWith("csc.exe")) { F["C:\\u\\PoE2 recorder\\TestPool.exe"] = "x"; keep(); setTimeout(() => h.exit(0), 10); return p; }
    window.args = a; const f = exe.replace("TestPool.exe", "lists\\" + a[1] + ".txt"), its = (F[f] || "").split(/^=== /m).slice(1).map(q => q.split(/\n([\s\S]*)/).slice(0, 2).map(x => x.trim()));
    const put = () => { F[f] = "# title " + a[3] + "\n" + its.map(i => "=== " + i[0] + "\n" + i[1] + "\n").join(""); keep(); };
    window.copy = t => { if (its.some(i => i[1] === t)) return say("again\r\n"); its.push(["t" + its.length + Date.now(), t]); put(); say("add"); say("ed\r\n"); };
    setTimeout(say, 20, "ready\r\n");
    return Object.assign(p, { kill: async () => h.exit(null), stdin: { write: async d => { its.splice(its.findIndex(i => i[0] === d.trim().slice(5)), 1); put(); say("removed\r\n"); }, end: async () => setTimeout(() => h.exit(0), 20) } }); };
  let allowed = mode === "refused" ? "denied" : "granted";
  const desktop = { fs: { mkdir: async () => {}, rm: async k => { delete F[k]; keep(); }, exists: async () => true, stat: async k => { if (!(k in F)) throw Error("ENOENT: " + k); return { mtimeMs: k.endsWith("exe") ? 2 : 1 }; }, writeFile: async (k, v) => { F[k] = v; keep(); },
      readFile: async k => { if (k in F) return F[k]; throw Error("ENOENT: " + k); }, readdir: async d => Object.keys(F).filter(k => k.startsWith(d + "\\")).map(k => ({ name: k.slice(d.length + 1), isFile: true })) },
    os: { homedir: async () => { if (allowed !== "granted") throw Error("EPERM: no"); return "C:\\u"; } }, permissions: { state: async () => allowed, manage: async () => { allowed = "granted"; } }, childProcess: { spawn } };
  const web = { install: { state: async () => "available", request: async () => "installed" } };
  window.claude = { use: async n => n === "db" ? (mode === "offline" ? null : db) : n === "desktop" ? (mode === "phone" ? web : desktop) : n === "files" && mode === "crafts" ? { read: async () => { throw { code: "not_found" }; } } : null };
};
(async () => {
  const browser = await chromium.launch(), BOOTS = "Item Class: Boots\nRarity: Unique\nSeven-League Step\nRawhide Boots\n--------\n47% speed", JEWEL = "Item Class: Jewels\nRarity: Rare\nDoom <b>Eye</b>\nSapphire";
  try {
    for (const mode of process.env.ONLY?.split(",") || ["pc", "phone", "offline", "refused", "crafts", "price"]) {
      const ctx = await browser.newContext({ viewport: mode === "phone" ? { width: 390, height: 800 } : { width: 1200, height: 800 } }), p = await ctx.newPage(), errors = []; p.setDefaultTimeout(4000); p.on("pageerror", e => errors.push(e.message));
      await p.route("**/*", r => { const f = path.join(folder, new URL(r.request().url()).pathname.slice(1) || "index.html"); return fs.existsSync(f) ? r.fulfill({ path: f }) : r.fulfill({ status: 404, body: "" }); });
      await p.addInitScript(fake, mode); await p.goto("http://app.test/#" + ({ crafts: "listings", price: "prices" }[mode] || "gear"));
      const box = p.locator(mode === "price" ? "main .prices" : mode === "crafts" ? "main .listings [data-rec]" : "main .gear .rec"), says = async t => { await box.getByText(t).first().waitFor(); }, press = t => box.getByRole("button", { name: t, exact: true }).first().click();
      if (mode === "crafts") await p.getByRole("button", { name: "Add item", exact: true }).click();
      await box.getByText(mode === "price" ? "Watch my" : mode === "crafts" ? "Finished crafts" : mode === "offline" ? "Press Run" : "Twink gear").first().waitFor().catch(() => {});
      if (mode === "price") { await press("Watch my Ctrl+C"); await says("Watching."); await p.waitForTimeout(60); const kept = () => p.evaluate(() => F["C:\\u\\PoE2 recorder\\lists\\price-check.txt"]?.includes("===") || false);
        for (let i = 0; i < 2; i++) { await p.evaluate(x => copy(x), BOOTS); await says("Loading the saved prices"); await p.waitForTimeout(80); assert.equal(await kept(), false, "dropped, so the same item can be asked again"); }
        await press("Stop watching"); await box.getByRole("button", { name: "Watch my Ctrl+C" }).waitFor(); assert.equal(await p.evaluate(() => Object.keys(F).some(k => k.includes("price-check"))), false); assert.ok(!Object.keys(await p.evaluate(() => D)).includes("lists/price-check")); }
      else if (mode === "phone") { await says("Install the companion"); assert.equal(await box.getByRole("button", { name: "Run" }).count(), 0); assert.ok(await p.evaluate(() => document.documentElement.scrollWidth <= 390)); }
      else if (mode === "crafts") {
        const D_ = () => p.evaluate(() => D), one = async (t, n) => { await press("Run" + n); await says("Recording:"); await p.waitForTimeout(60); await p.evaluate(x => copy(x), t); await says("1 item. Added"); await press("Save"); await p.waitForFunction(() => D["lists/finished-crafts"]?.taken === D["lists/finished-crafts"]?.savedAt && D["lists/finished-crafts"]?.taken); };
        await one(BOOTS, ""); const first = (await D_())["lists/finished-crafts"].taken; if (process.env.SHOT_CRAFTS) await p.screenshot({ path: process.env.SHOT_CRAFTS });
        await press("Run again"); await says("Recording:"); await p.waitForTimeout(60); await says("0 items."); await p.evaluate(x => copy(x), JEWEL); await says("1 item. Added"); await press("Save"); await p.waitForFunction(t => D["lists/finished-crafts"].taken !== t, first);
        const rows = Object.entries(await D_()).filter(([k]) => k.startsWith("items/")).map(([, v]) => v); assert.deepEqual(rows.map(r => [r.name, r.state, r.craft]).sort(), [["Doom <b>Eye</b>", "waiting", true], ["Seven-League Step", "waiting", true]]); assert.equal((await D_())["lists/finished-crafts"].kind, "craft"); }
      else if (mode === "refused") { await press("Run"); await says("won't ask again by itself"); await press("Open permissions"); await says("Allowed. Press Run."); await press("Run"); await says("Recording:"); }
      else {
        await press("Run"); await says("Recording:"); await p.waitForTimeout(60);
        await p.evaluate(([a, b]) => { copy(a); copy(b); copy(a); }, [BOOTS, JEWEL]); await says("2 items. That one is already on the list."); await says("Doom <b>Eye</b>, Sapphire");
        if (process.env.SHOT && mode === "pc") await p.screenshot({ path: process.env.SHOT });
        await press("Remove Doom <b>Eye</b>, Sapphire"); await says("1 item. Removed."); await press("Stop for now"); await says("1 item kept, not saved yet");
        if (mode === "pc") {
          assert.deepEqual(await p.evaluate(() => args), ["--items", "twink-gear", "--title", "Twink gear"]);
          await press("Carry on"); await says("Recording: Twink gear"); await p.reload(); await says("Recording: Twink gear"); await says("1 item."); // the app loaded again: it goes on by itself
          await press("Save"); await says("Saved. Claude has 1 item."); const d = await p.evaluate(() => D["lists/twink-gear"]);
          assert.equal(d.items[0].text, BOOTS); assert.ok(d.savedAt && d.why && d.asked); await says("1 item saved");
        } else { await press("Save"); await says("Claude can't see them yet"); }
      }
      assert.deepEqual(errors, []); await ctx.close(); console.log("PASS " + { pc: "run, copy, remove, stop, carry on, reload and save", phone: "a phone shows the lists and no Run", offline: "a save without the store stays on the PC", refused: "an earlier Don't allow says so and opens the permissions", crafts: "finished crafts go to the listings, and the next Run starts an empty list", price: "watching for a price keeps no list, and the same item can be copied again" }[mode]);
    }
  } finally { await browser.close(); }
})().catch(e => { console.error(e); process.exit(1); });
