/* What the Firefox add-on saved on the owner's PC, brought in by the refresh button before the files of the project have it (tools/browsed.py writes it, governance/trade-access.md).
   It only reads files on the PC: nothing is written there, no program of ours starts, and no trade page is opened. The installed app alone can do it, with "full-access".
   Kept: status/fresh in the store = { at, sales: [{ at, item, price, mods, div, ask, account }] }, so that a phone has the sales too, and the listings on this device only.
   Everything stays an addition: over() puts it on top of a file as read, and what the file has by now is left out, so nothing counts twice. README.md, "What Firefox saved". */
window.Saved = (() => {
const SALES = "sales/my-listings/page.json", MONEY = "sales/money.json", MADE = "crafting/doc/page.json", DIR = "app/database/", INDEX = DIR + "index.json", TABLE = "listing_seen", ROWS = `${DIR}${TABLE}.json.gz`;
const HOST = "HKCU\\Software\\Mozilla\\NativeMessagingHosts\\poe2_toolkit_listings"; // where `browsed.py setup` tells Firefox, and us, where its folder is
const COOLDOWN = 60000, DAYS = 3, NAMES = { listing_id: "id", listed_at: "listed", item_level: "ilvl", origin: "source" }; // a column of the table: its name in the saved file
const KINDS = [["fractured", "F:"], ["explicit", ""], ["desecrated", "D:"], ["crafted", "C:"], ["implicit", "I:"], ["enchant", "E:"], ["rune", "R:"]]; // as tools/trade_rows.py
let fresh = null, extra = null; // extra: { sum: of the table it belongs to, rows }
const lines = text => text.slice(0, text.lastIndexOf("\n") + 1).split(/\r?\n/).filter(Boolean); // the last line may still be on its way

// ---- on the PC
async function look(desktop) {
  const said = await desktop.childProcess.exec(`reg query "${HOST}" /ve`), manifest = said.stdout.match(/REG_SZ\s+(.+?)\s*$/m)?.[1]; if (said.code !== 0 || !manifest) throw new Error("ENOENT: the add-on isn't set up");
  const home = manifest.split("\\").slice(0, -2).join("\\"), read = (...p) => desktop.fs.readFile([home, ...p].join("\\"), "utf8").catch(e => { if (/^ENOENT/.test(e.message)) return ""; throw e; });
  const once = new Map(), rows = []; for (const l of lines(await read("sales", "history.browsed.jsonl"))) { const x = JSON.parse(l), k = x.item_id + x.time, was = once.get(k); if (!was || was.account === "unknown") once.set(k, x); } // written once more when a later look could tell the account
  const sales = [...once.values()];
  const days = (await desktop.fs.readdir(home + "\\prices")).map(d => d.name).filter(n => /^20\d\d-\d\d-\d\d$/.test(n)).sort().slice(-DAYS);
  for (const d of days) { const [head, ...all] = lines(await read("prices", d, "listings.browsed.tsv")).map(l => l.split("\t")); for (const r of all) rows.push(Object.fromEntries(head.map((h, i) => [h, r[i]]))); }
  return { sales, rows }; }

// ---- a sale as the page's file has it (tools/my_listings.py, merged)
const words = p => `${p.amount} ${p.currency}`, called = x => `${x.name || ""} ${x.base || ""}`.trim();
function sale(x, worth) { const i = x.item, price = { text: words(x.price), amount: x.price.amount, unit: x.price.currency };
  return { at: x.time.slice(0, 16) + "Z", item: `${i.name || ""} ${i.baseType}`.trim(), price, mods: KINDS.flatMap(([k, mark]) => (i[k + "Mods"] || []).map(m => mark + m)), div: worth(price), ...(x.account && x.account !== "main" ? { account: x.account } : {}) }; }
// Those of `got` that `have` lacks. Two at one minute are told apart by `far`: 0 is the same one. Without a match at all the nearest one is it.
function lacking(have, got, far) { const left = [...got]; for (const h of have) { let best = -1, least = Infinity; left.forEach((g, i) => { const d = g.at === h.at ? far(h, g) : Infinity; if (d < least) { least = d; best = i; } }); if (best >= 0) left.splice(best, 1); } return left; }
const notOn = (page, got) => { const first = page.sold?.reduce((a, s) => s.at < a ? s.at : a, "~") ?? "~"; return lacking(page.sold || [], first === "~" ? got : got.filter(s => s.at >= first), (h, g) => +(h.price.text !== g.price.text)); }; // the page keeps only so many
const notIn = (money, got) => lacking((money.sales || []).map(([at, div]) => ({ at, div })), got, (h, g) => Math.abs(h.div - g.div));
const stillUp = (page, s) => !s.account && s.at >= page.read_at && page.items.find(i => i.name && called(i) === s.item); // the page holds main's listings only. Sold after that read, so it isn't on sale any more

/* Works out what the files lack. raw(path): a file as it is now. Says how much is new since the last time. */
async function take(found, raw) {
  const page = await raw(SALES), money = await raw(MONEY).catch(() => null), made = await raw(MADE).catch(() => null), worth = p => p.amount * (p.unit === "divine" ? 1 : made?.sold?.[{ chaos: "Chaos Orb", exalted: "Exalted Orb", mirror: "Mirror of Kalandra" }[p.unit]] || (p.unit === "mirror" && money?.mirror?.at(-1)?.[1]) || 0);
  const since = new Date(Date.now() - DAYS * 864e5).toISOString(), all = found.sales.filter(x => x.time >= since).map(x => sale(x, worth)), lack = new Set(money ? notIn(money, all) : notOn(page, all)); // Money has every sale; the page shows two alike in one minute as one
  const sales = all.filter(s => lack.has(s)).map(s => { const up = stillUp(page, s); return up ? { ...s, ask: worth(up.price) } : s; }), had = (fresh?.sales || []).map(s => s.at + s.item + s.price.text), before = new Set(extra?.rows.map(r => r.id + r.time));
  const more = { sum: "", rows: [] }, t = await raw(INDEX).then(i => i.tables.find(x => x.id === TABLE)).catch(() => null);
  if (t) try { const c = (await raw(ROWS, t.sum)).columns, of = v => Array.isArray(v) ? v : v.i.map(i => v.d[i]), ids = of(c.listing_id), times = of(c.time), have = new Set(ids.map((id, i) => id + times[i])); Object.assign(more, { sum: t.sum, rows: found.rows.filter(r => !have.has(r.id + r.time)) }); } catch (e) { console.warn(e); }
  fresh = { at: new Date().toISOString(), sales }; extra = more;
  return { sales: sales.filter(s => !had.includes(s.at + s.item + s.price.text)).length, listings: more.rows.filter(r => r.state === "listed" && !before.has(r.id + r.time)).length }; }

// ---- on top of a file
const sumOf = () => extra?.rows.length ? `${extra.sum}+${extra.rows.length}` : "", onto = (v, add) => { if (Array.isArray(v)) return [...v, ...add]; const d = [...v.d], at = new Map(d.map((x, i) => [x, i])); return { ...v, d, i: [...v.i, ...add.map(x => at.get(x) ?? (at.set(x, d.push(x) - 1), d.length - 1))] }; };
const LAYERS = {
  [SALES](page) { const add = notOn(page, fresh.sales); if (!add.length) return page; const gone = new Set(add.map(s => stillUp(page, s)).filter(Boolean));
    return { ...page, items: page.items.filter(i => !gone.has(i)), sold: [...add.map((s, n) => ({ id: `new-${s.at}-${n}`, at: s.at, item: s.item, price: s.price, mods: s.mods, ...(s.account ? { account: s.account } : {}) })), ...page.sold || []].sort((a, b) => a.at < b.at ? 1 : -1) }; },
  [MONEY](money) { const add = notIn(money, fresh.sales); if (!add.length) return money; const gone = add.filter(s => s.ask && s.at >= (money.on_sale?.at || ""));
    return { ...money, sales: [...money.sales || [], ...add.map(s => [s.at, s.div, ...(s.account ? [s.account] : [])])].sort((a, b) => a[0] < b[0] ? -1 : 1), ...(money.on_sale && gone.length ? { on_sale: { ...money.on_sale, count: money.on_sale.count - gone.length, asked: Math.max(0, money.on_sale.asked - gone.reduce((t, s) => t + s.ask, 0)) } } : {}) }; },
  [INDEX](index) { const t = index.tables?.find(x => x.id === TABLE); if (!sumOf() || t?.sum !== extra.sum) return index; return { ...index, made_at: fresh.at, tables: index.tables.map(x => x === t ? { ...t, rows: t.rows + extra.rows.length, sum: sumOf() } : x) }; },
  [ROWS](table, mark) { if (!mark || mark !== sumOf()) return table; return { ...table, columns: Object.fromEntries(Object.entries(table.columns).map(([k, v]) => [k, onto(v, extra.rows.map(r => { const x = r[NAMES[k] || k]; return x === "" || x === undefined ? null : k === "item_level" ? +x : x; }))])) }; } };
const kept = new WeakMap(); // the same file and the same additions give the same object, so no screen is drawn twice
function over(path, data, mark) { if (!fresh || !LAYERS[path] || !data) return data; const was = kept.get(data); if (was && was.fresh === fresh && was.extra === extra && was.mark === mark) return was.out;
  let out = data; try { out = LAYERS[path](data, mark); } catch (e) { console.error(e); } kept.set(data, { fresh, extra, mark, out }); return out; }
return { look, take, over, COOLDOWN, paths: [SALES, MONEY, INDEX], plain: mark => typeof mark === "string" ? mark.replace(/\+\d+$/, "") : mark, // a table's own mark, without ours
  left: () => fresh ? Math.max(0, Date.parse(fresh.at) + COOLDOWN - Date.now()) : 0, get at() { return fresh?.at || ""; }, get doc() { return fresh; }, get listings() { return extra; },
  put(doc, listings) { if (Array.isArray(doc?.sales) && !(fresh?.at >= doc.at)) fresh = doc; if (Array.isArray(listings?.rows) && !extra) extra = listings; } };
})();
