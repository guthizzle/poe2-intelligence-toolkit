// The toolkit's counter. It sends nothing to the trade site: it tells the service on this computer about every trade request
// this browser makes, on a booked visit or by hand. When, which kind, the result and the site's own limits, never what was searched.
importScripts("key.js"); // written by `trade_service.py init`, never in Git: const SERVICE = "http://127.0.0.1:8377/api/", KEY = "..."

const call = async (name, body) => {
  const reply = await fetch(SERVICE + name, { method: "POST", headers: { "X-Key": KEY, "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (!reply.ok) throw new Error(`${name}: ${reply.status} ${await reply.text()}`);
};

const report = async (seen) => {
  const waiting = [...((await chrome.storage.local.get("seen")).seen || []), seen].slice(-500);
  await chrome.storage.local.set({ seen: waiting });
  while (waiting.length) {
    if (!(await call("observe", waiting[0]).then(() => true, () => false))) return; // kept until the service is back
    waiting.shift();
    await chrome.storage.local.set({ seen: waiting });
  }
};
let reporting = Promise.resolve();

const watch = (d) => {
  const api = new URL(d.url).pathname.startsWith("/api/");
  const headers = Object.fromEntries((d.responseHeaders || []).map((h) => [h.name.toLowerCase(), h.value || ""])
    .filter(([name]) => /^(x-rate-limit|retry-after)/.test(name)));
  const seen = { kind: api ? "api" : "page", status: d.statusCode, headers, at: d.timeStamp / 1000 };
  reporting = reporting.then(() => report(seen)).catch(() => {});
};
chrome.webRequest.onCompleted.addListener(watch, { urls: ["https://www.pathofexile.com/api/trade*"] }, ["responseHeaders"]);
chrome.webRequest.onCompleted.addListener(watch, { urls: ["https://www.pathofexile.com/trade*"], types: ["main_frame"] }, ["responseHeaders"]);
