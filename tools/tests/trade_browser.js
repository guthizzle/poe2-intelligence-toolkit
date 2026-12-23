// Starts Chromium with the toolkit's extension, where every address except this computer leads to a pretend site.
// Reads "open <url>" and "visit <port> <what to book>" lines on stdin and ends when stdin closes. Used by test_trade_browser.py.
const { chromium } = require("playwright");
const fs = require("fs"), path = require("path");
const [extension, profile, sitePort] = process.argv.slice(2);

// Runs code as the browser tool of a session does: await at the top level, and the last expression is the answer.
const run = async (page, expression) => {
  const cdp = await page.context().newCDPSession(page);
  const { result, exceptionDetails } = await cdp.send("Runtime.evaluate", { expression, replMode: true, awaitPromise: true, returnByValue: true });
  if (exceptionDetails) throw new Error(exceptionDetails.exception?.description || exceptionDetails.text);
  return result.value;
};

const visit = async (page, port, ask) => {
  const home = `http://127.0.0.1:${port}/`;
  await page.goto(home);
  const { take } = await run(page, `await trade.open(${ask})`);
  await page.waitForURL("https://www.pathofexile.com/**");
  await page.waitForTimeout(1500);
  const newest = ask.includes('"indexed": "desc"');
  const reader = fs.readFileSync(path.join(__dirname, "..", "trade_page.js"), "utf8")
    .replace("TAKE = 20, NEWEST = true", `TAKE = ${take}, NEWEST = ${newest}`).replace("127.0.0.1:8377", `127.0.0.1:${port}`);
  const read = await run(page, reader).then(() => true, () => false);
  if (read) await page.waitForURL(home + "**");
  else await page.goto(home);
  return JSON.stringify(await run(page, "await trade.read()"));
};

(async () => {
  const browser = await chromium.launchPersistentContext(profile, {
    channel: "chromium", headless: true, ignoreHTTPSErrors: true,
    args: [`--disable-extensions-except=${extension}`, `--load-extension=${extension}`, "--no-proxy-server", "--ignore-certificate-errors",
      `--host-resolver-rules=MAP www.pathofexile.com:443 127.0.0.1:${sitePort}, MAP * 127.0.0.1:9, EXCLUDE 127.0.0.1`],
  });
  // The extension starts on its own time, and a page opened before it listens would go uncounted.
  const worker = browser.serviceWorkers()[0] || await browser.waitForEvent("serviceworker");
  while (!(await worker.evaluate(() => chrome.webRequest?.onCompleted.hasListeners()))) await new Promise((r) => setTimeout(r, 50));
  console.log("ready");
  require("readline").createInterface({ input: process.stdin }).on("line", async (line) => {
    const page = await browser.newPage();
    const [what, first] = line.split(" ", 2);
    if (what === "open") {
      await page.goto(first).catch(() => {});
      console.log("opened");
    } else console.log(await visit(page, first, line.split(" ").slice(2).join(" ")).catch((e) => JSON.stringify({ error: String(e) })));
  }).on("close", async () => { await browser.close(); process.exit(0); });
})();
