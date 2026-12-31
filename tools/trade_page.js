// Reads what the site's own trade page shows, on a visit booked with trade.open(). It sends nothing: the page does, when it is
// sorted or scrolled, and the counter extension counts that. Set the first line to the visit's search and run the whole file in
// the page with the browser's JavaScript tool. It goes back to the service page, where trade.read() saves it.
// On the sales page (search: { history: true }) the first line doesn't matter. Names of sellers and buyers are never read.
const TAKE = 20, NEWEST = true;

const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const text = (e) => {
  const copy = e.cloneNode(true);
  copy.querySelectorAll("br").forEach((b) => b.replaceWith("\n"));
  return copy.textContent.trim();
};
const number = (s) => +((s || "").replace(/,/g, "").match(/[\d.]+/) || [0])[0];
const after = (e, start) => [...e.classList].map((c) => c.split(start)[1]).find((x) => /^\w+$/.test(x || ""));
const header = (e) => {
  const lines = [...e.querySelectorAll(".item-popup__header-line")].map((x) => x.textContent.trim());
  return { name: lines.length > 1 ? lines[0] : "", baseType: lines.at(-1) };
};

const listing = (row) => {
  const item = { ...header(row), shown: {}, extended: {} };
  for (const e of row.querySelectorAll(".item-popup [data-field]")) {
    if (!e.dataset.field.startsWith("stat.")) item.shown[e.dataset.field] = text(e).replace(/\s+/g, " ");
  }
  item.ilvl = number(item.shown.ilvl);
  for (const k of ["es", "ev", "ar"]) if (item.shown[k]) item.extended[k] = number(item.shown[k]);
  for (const mod of row.querySelectorAll(".item-mod")) {
    const words = mod.querySelector(".s") || mod.querySelector(".lc:not(.l):not(.r)");
    const tiers = [...mod.querySelectorAll(".lc.l")].flatMap((e) => e.textContent.match(/[PS]\d+/g) || []);
    if (words) (item[(after(mod, "item-mod--") || "explicit") + "Mods"] ??= []).push({ description: text(words), tier: tiers.join("+") });
  }
  // By its own element: the page can put the word on one line of text with what stands beside it
  const words = [...row.querySelectorAll(".item-popup__content *")].filter((e) => !e.children.length).map((e) => e.textContent.trim());
  for (const word of ["Corrupted", "Sanctified"]) item[word.toLowerCase()] = words.includes(word);
  const sockets = row.querySelectorAll(".sockets .socket").length;
  if (sockets) item.sockets = Array(sockets).fill({});
  if (item.shown.quality) item.properties = [{ name: "Quality", values: [[`${number(item.shown.quality)}%`]] }];
  const price = row.querySelector("[data-field=price]");
  const amount = (price?.innerText.replace(/,/g, "").match(/([\d.]+)\s*×/) || [])[1];
  const currency = price?.querySelector(".currency-text img")?.alt;
  const ago = (row.querySelector("[data-field=indexed] small")?.innerText || "").toLowerCase();
  const [, n, unit] = ago.match(/(\d+|an?) (second|minute|hour|day|week|month)/) || (ago.includes("yesterday") ? ["", 1, "day"] : ["", 0, "second"]);
  const seconds = { second: 1, minute: 60, hour: 3600, day: 86400, week: 604800, month: 2592000 }[unit] * (n === 0 ? 0 : +n || 1);
  return { id: row.dataset.id, item, listing: { indexed: new Date(Date.now() - 1000 * seconds).toISOString(),
    price: amount && currency ? { amount: +amount, currency } : null } };
};

const search = async () => {
  const rows = () => [...document.querySelectorAll(".resultset .row")].filter((r) => r.dataset.id && r.querySelector(".item-popup"));
  const listed = () => rows()[0]?.querySelector("[data-field=indexed]");
  if (NEWEST && listed() && !listed().classList.contains("sorted-desc")) { // a link opens cheapest first
    listed().click();
    await wait(3000);
    if (!listed()?.classList.contains("sorted-desc")) throw new Error("the page did not sort by newest");
  }
  if (!rows().length && /No results found/.test(document.querySelector(".results")?.innerText)) return { total: 0, listings: [] };
  for (let n = rows().length, idle = 0; n < TAKE && idle < 8;) { // the next ten can take seconds to appear
    window.scrollTo(0, document.body.scrollHeight);
    await wait(1000);
    idle = rows().length > n ? 0 : idle + 1;
    n = rows().length;
    if (idle % 3 === 2) window.scrollBy(0, -900); // the page loads more when its end comes into view again
  }
  window.scrollTo(0, 0);
  const [, some, all] = document.body.innerText.match(/Showing ([\d,+]+) results?(?: \(([\d,]+))?/) || [];
  if (!some) throw new Error("the page shows no result count");
  return { total: number(all || some), listings: rows().slice(0, TAKE).map(listing) };
};

// The page shows a sale's time only as "3 hours ago"; the exact time and the item's id are in the page's own component.
const sales = async () => {
  const kids = (v) => [...(v.component ? [v.component.subTree] : []), ...(Array.isArray(v.children) ? v.children : [])].filter((x) => x && typeof x === "object");
  const name = (v) => typeof v.type === "object" && (v.type?.name || v.type?.__name);
  const all = (v, test) => (test(v) ? [v] : kids(v).flatMap((x) => all(x, test)));
  const found = all(document.querySelector("#trade")._vnode, (v) => v.type === "div" && v.props?.class === "filter" && /^[0-9a-f]{20,}$/.test(String(v.key)));
  const result = [];
  for (const v of found) {
    const [, amount, words] = v.el.innerText.replace(/\s+/g, " ").match(/For: ?([\d.,]+)x (.+?)(?= (?:\d+|an?) \w+ ago| yesterday| ?$)/i);
    const button = v.el.querySelector(".toggle-btn");
    button.click(); // shows the item; it asks the site for nothing
    await wait(40);
    const popup = document.querySelector(".item-popup"), item = { ...header(popup), rarity: (popup.className.match(/item-popup--(normal|magic|rare|unique|currency|gem)/) || [])[1] || "" };
    for (const mod of popup.querySelectorAll(".item-mod")) {
      const line = mod.querySelector(".lc:not(.l):not(.r)");
      if (line) (item[(after(mod, "item-mod--") || "explicit") + "Mods"] ??= []).push(line.textContent.trim());
    }
    button.click();
    await wait(25);
    const currency = { "Divine Orb": "divine", "Chaos Orb": "chaos", "Exalted Orb": "exalted" }[words] || words;
    result.push({ item_id: v.key, time: all(v, (x) => name(x) === "RelativeTimestamp")[0].props.timestamp, item, price: { amount: number(amount), currency } });
  }
  if (!result.length) throw new Error("no sales on the page");
  return { result };
};

const found = await (location.pathname.endsWith("/history") ? sales() : search());
setTimeout(() => { location.href = "http://127.0.0.1:8377/#" + encodeURIComponent(JSON.stringify(found)); }, 300);
found.result ? `${found.result.length} sales, ${found.result.at(-1).time} to ${found.result[0].time}`
  : `${found.total} listed, ${found.listings.length} read: ${found.listings.map((x) => (x.listing.price ? `${x.listing.price.amount} ${x.listing.price.currency}` : "no price")).join("; ")}`;
