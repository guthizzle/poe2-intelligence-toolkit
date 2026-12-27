// Copies the listings the trade page has just loaded for its reader and hands them to tools/browsed.py on this computer.
// The reader's own sales page is saved the same way, without the buyers. It makes no request of its own: it reads the replies to the
// page's requests and passes them on unchanged. Seller names are used only to leave out the reader's own listings, in memory, and are
// never stored or handed on.
const HOST = "poe2_toolkit_listings";
const ITEM = ["name", "frameType", "typeLine", "baseType", "rarity", "ilvl", "league", "corrupted", "sockets", "properties", "extended",
  "fracturedMods", "explicitMods", "desecratedMods", "craftedMods", "implicitMods", "enchantMods", "runeMods",
  "bondedMods", "veiledMods", "utilityMods", "identified", "duplicated", "split", "doubleCorrupted", "sanctified", "unmodifiable", "mutated", "desecrated",
  "forgemarked", "requirements", "grantedSkills", "gemSockets", "socketedItems", "stackSize", "additionalProperties"];
const SIGNED_OUT_AFTER = 10000; // no account name on the page by then: nobody is signed in
const RETRY = 60000;

let account = null;            // null: not known yet, "": signed out
let held = [];                 // listings that wait for that answer, in memory only
let queue = Promise.resolve(); // changes to storage, one after the other
let port = null, sending = null;
const state = { saved: 0, sales: 0, seen: 0, unreadable: 0, own: 0, error: "" };

const same = (name) => (name || "").toLowerCase().replace(/-(\d+)$/, "#$1");
// The page may name the account without the number that sellers' names end in.
const own = (seller) => !!account && (account.includes("#") ? same(seller) : same(seller).split("#")[0]) === account;
const waiting = async () => (await browser.storage.local.get({ waiting: [] })).waiting;
const change = (edit) => (queue = queue.then(async () => browser.storage.local.set({ waiting: edit(await waiting()) })).catch((e) => problem(String(e))));

const problem = (text) => {
  state.error = text;
  browser.browserAction.setBadgeText({ text: text ? "!" : "" });
  browser.browserAction.setBadgeBackgroundColor({ color: "#b3261e" });
};

const connect = () => {
  if (port) return;
  port = browser.runtime.connectNative(HOST);
  port.onMessage.addListener(async (m) => {
    problem(m.error || "");
    if (m.error) { // it could not write them, so they stay here
      sending = null;
      setTimeout(send, RETRY);
      return;
    }
    state.saved += m.saved;
    state.sales += m.sales || 0;
    state.seen += m.seen;
    state.unreadable += m.unreadable;
    const done = new Set(m.done);
    await change((w) => w.filter((x) => !done.has(x.key)));
    sending = null;
    send();
  });
  port.onDisconnect.addListener((p) => {
    problem(p.error?.message || "the toolkit's program on this computer stopped");
    port = sending = null;
    setTimeout(send, RETRY);
  });
};

// One batch at a time. A batch leaves the browser's storage only once the toolkit says it is on disk.
const send = async () => {
  await queue;
  const batch = (await waiting()).slice(0, 200);
  if (!batch.length || sending) return;
  sending = batch;
  connect();
  port?.postMessage({ listings: batch });
};

const pass = async (found) => {
  const mine = found.filter((x) => own(x.seller));
  state.own += mine.length;
  const kept = found.filter((x) => !mine.includes(x)).map(({ seller, ...x }) => x);
  if (!kept.length) return;
  await change((w) => [...w, ...kept]);
  send();
};

const settle = (name) => {
  account = same(name);
  pass(held.splice(0));
};

const kept = (item) => Object.fromEntries(ITEM.filter((k) => item?.[k] !== undefined).map((k) => [k, item[k]]));
const money = (price) => (price ? { amount: price.amount, currency: price.currency } : null);
const sale = (r, at, league) => ({
  key: crypto.randomUUID(), at, sale: { item_id: r.item_id, time: r.time, league, price: money(r.price), item: kept(r.item) },
});
const listing = (r, at) => ({
  key: crypto.randomUUID(), at, id: r.id, gone: !!r.gone, seller: r.listing?.account?.name,
  indexed: r.listing?.indexed, price: money(r.listing?.price), item: kept(r.item),
});

// Hands every reply to such requests of the page to `use`, once the page has it.
const watch = (urls, use) => browser.webRequest.onBeforeRequest.addListener((d) => {
  const reply = browser.webRequest.filterResponseData(d.requestId), parts = [];
  reply.ondata = (e) => {
    reply.write(e.data); // the page gets every byte first
    parts.push(e.data);
  };
  reply.onstop = async () => {
    reply.close();
    let body;
    try {
      body = JSON.parse(await new Blob(parts).text());
    } catch {
      return; // not a list of listings, such as the site's "please wait" page
    }
    if (Array.isArray(body?.result)) use(body.result.filter((r) => r?.item), d.timeStamp, decodeURIComponent(new URL(d.url).pathname.split("/").pop()));
  };
}, { urls, types: ["xmlhttprequest"] }, ["blocking"]);

watch(["https://www.pathofexile.com/api/trade2/fetch/*"], (result, at) => {
  const found = result.filter((r) => r.id).map((r) => listing(r, at));
  if (account !== null) return pass(found);
  held.push(...found);
  setTimeout(() => account === null && settle(""), SIGNED_OUT_AFTER);
});
watch(["https://www.pathofexile.com/api/trade2/history/*"], async (result, at, league) => {
  await change((w) => [...w, ...result.filter((r) => r.item_id && r.time).map((r) => sale(r, at, league))]);
  send();
});

browser.runtime.onMessage.addListener(async (m) => {
  if (m.account) settle(m.account);
  if (m.ask) return { ...state, waiting: (await waiting()).length + held.length, signedIn: !!account };
});
send(); // what an earlier session of the browser could not hand over
