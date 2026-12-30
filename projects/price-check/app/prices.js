/* Price check: one item, pasted or copied in the game, and what it is worth. The estimate is tools/price_page.py, run in prices-worker.js; this only shows its answer.
   Reads app/price/ (index.json, pack.tar.gz, near-<slot>.gz, python.zip). Keeps the items checked before in prefs/price of the store. */
Views.prices = { mount(el, ctx) {
  const esc = t => String(t ?? "").replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`), phone = matchMedia("(max-width: 859px)"), KEEP = 20, HERE = "app-price-checked";
  const UNIT = { divine: "div", chaos: "chaos", exalted: "exalted" }, said = p => `${p.amount.toLocaleString("en")} ${UNIT[p.unit]}`, day = iso => new Date(iso).toLocaleDateString([], { day: "numeric", month: "short" });
  let got = null, text = "", state = "", wrong = "", before = [];   // state: what it is doing, for the owner

  // --- the engine: Python, and the pack it works on ---
  let engine = null, count = 0;
  function begin(index) { const worker = new Worker("prices-worker.js", { type: "module" }), open = new Map(), near = new Map();
    worker.onmessage = ({ data }) => { const j = open.get(data.n); open.delete(data.n); data.error ? j.no(new Error(data.error)) : j.ok(data.out); };
    worker.onerror = e => { e.preventDefault(); for (const j of open.values()) j.no(new Error(e.message || "Python didn’t load")); open.clear(); };
    const tell = (job, more, give = []) => new Promise((ok, no) => { const n = ++count; open.set(n, { ok, no }); worker.postMessage({ n, job, ...more }, give); });
    // Each packed file begins with the id of its pack, so files of two packs never mix.
    const packed = async name => (await ctx.bytes(`app/price/${name}`, index.id, b => new TextDecoder().decode(b.subarray(0, 16)) === index.id)).slice(16);
    const ready = (async () => { const [python, pack] = await Promise.all([ctx.bytes("app/price/python.zip", index.python), packed("pack.tar.gz")]); await tell("start", { python, pack }, [python.buffer, pack.buffer]); })();
    const slot = name => { if (!near.has(name)) near.set(name, packed(`near-${name}.gz`).then(bytes => tell("near", { slot: name, bytes }, [bytes.buffer]))); return near.get(name); };
    return { id: index.id, ready, end: () => worker.terminate(), async ask(text) { await ready; const s = await tell("slot", { text }); if (s) await slot(s); return tell("ask", { text }); } }; }
  const stop = () => { engine?.end(); engine = null; };
  async function started(fresh) { const index = await ctx.read("app/price/index.json", fresh); if (engine?.id !== index.id) { stop(); engine = begin(index); engine.ready.catch(() => {}); } return engine; }
  // A pack that was written again between two reads is read once more, and after a moment again.
  async function answer(text, tries = 0) { try { return await (await started(tries > 0)).ask(text); } catch (e) { stop(); if (e?.code !== "mixed" || tries > 1) throw e; if (tries) await new Promise(r => setTimeout(r, 5000)); return answer(text, tries + 1); } }

  // --- asking ---
  let turn = Promise.resolve(), asked = 0;
  function ask(words) { words = words.replace(/\r\n/g, "\n").trim(); if (!words) return; const mine = ++asked; text = words; got = null; wrong = ""; state = engine ? "Working out the price" : "Loading the saved prices. The first time takes longest"; draw();
    turn = turn.then(async () => { try { const a = await answer(words); if (a.name) remember(words, a); if (mine === asked) got = a; }
      catch (e) { console.error(e); if (mine === asked) wrong = e?.code === "mixed" ? "The saved prices are being written again just now." : e?.code ? "The project’s files couldn’t be read just now." : `The estimate stopped: ${e?.message || e}`; }
      if (mine === asked) state = ""; draw(); }); }

  // --- what was checked before ---
  try { before = JSON.parse(localStorage.getItem(HERE)) || []; } catch {}
  const listed = ctx.db.then(async d => { const s = await d?.doc("prefs/price").get(); const theirs = s?.exists && s.data().checked || []; before = merged([...before, ...structuredClone(theirs)]); if (!state) draw(); }).catch(() => {});
  const merged = all => { const seen = new Set(); return all.sort((a, b) => b.at.localeCompare(a.at)).filter(x => !seen.has(x.text) && seen.add(x.text)).slice(0, KEEP); };
  async function remember(words, a) { const p = a.price?.ask || a.single?.price; if (!p) return;
    before = merged([{ at: new Date().toISOString(), name: a.name, base: a.base, rarity: a.rarity, text: words, price: said(p), least: !!a.price?.least }, ...before]);
    try { localStorage.setItem(HERE, JSON.stringify(before)); } catch {}
    await listed; try { await (await ctx.db)?.doc("prefs/price").set({ checked: before }); } catch { /* it stays on this device */ } }

  // --- drawing ---
  const change = x => Math.abs(x - 1) < 0.03 ? ["as usual", ""] : x >= 2 ? [`${x < 10 ? x.toFixed(1).replace(/\.0$/, "") : Math.round(x)} times`, "up"] : x > 1 ? [`+${Math.round(x * 100 - 100)}%`, "up"] : [`−${Math.round(100 - x * 100)}%`, "down"];
  const line = l => { const [words, cls] = l.unknown ? ["not priced", "not"] : l.in ? [`counts in ${l.in}`, ""] : change(l.times); return `<li><span>${esc(l.text)}${l.kind ? ` <em>${esc(l.kind)}</em>` : ""}</span><b class="${cls}">${esc(words)}</b></li>`; };
  function itemPart(a) { const not = a.lines.filter(l => l.unknown).map(l => l.text), own = a.lines.filter(l => !l.whole), whole = a.lines.filter(l => l.whole);
    return `${own.length ? `<div class="p-over"><small>Its lines</small><small>Against a usual one</small></div><ul class="p-lines">${own.map(line).join("")}</ul>` : ""}${whole.length ? `<div class="p-over"><small>The whole item</small></div><ul class="p-lines">${whole.map(line).join("")}</ul>` : ""}
      ${not.length || a.doubts.length ? `<div class="p-not">${not.length ? `<p><b>Couldn’t price:</b> ${esc(not.join("; "))}. No saved listing has ${not.length > 1 ? "them" : "it"}, which doesn’t make ${not.length > 1 ? "them" : "it"} worthless.</p>` : ""}${a.doubts.map(d => `<p>${esc(d)}</p>`).join("")}</div>` : ""}`; }
  const named = a => `<div class="p-name i-${esc(a.rarity)}"><b>${esc(a.name)}</b>${a.base ? `<span>${esc(a.base)}</span>` : ""}</div>${a.facts.length ? `<p class="dim">${esc(a.facts.join(" · "))}</p>` : ""}`;
  function range(p) { const [at, low, high] = p.at.map(Math.log), x = high > low ? Math.min(1, Math.max(0, (at - low) / (high - low))) : .5; return `<div class="p-range" aria-hidden="true"><i></i><b style="left:${18 + 60 * x}%"></b></div><div class="p-ends"><span>${said(p.low)}</span><span>${said(p.high)}</span></div>`; }
  const acts = (a, p) => `${a.link ? `<a class="btn main" href="${esc(a.link)}" target="_blank" rel="noopener">Open trade search</a>` : ""}<button data-copy="${p.amount}" data-unit="${p.unit}">Copy price</button>`;
  function priceCard(a) { const p = a.price;
    if (a.single) return `<section class="card"><small>${a.why ? "The cheapest one asks" : "Price"}</small><div class="p-big">${said(a.single.price)}</div><small>poe.ninja, ${esc(day(a.single.seen))}</small>${a.why ? `<p>${esc(a.why)}</p>` : ""}<div class="row p-acts">${acts(a, a.single.price)}</div></section>`;
    if (!p) return `<section class="card"><h2>No price</h2><p>${esc(a.why)}</p>${a.link ? `<div class="row p-acts"><a class="btn main" href="${esc(a.link)}" target="_blank" rel="noopener">Open trade search</a></div>` : ""}</section>`;
    if (p.mirror) return `<section class="card"><small>${p.only ? "One of a kind" : "Mirror tier"}, worth at least</small><div class="p-big">${said(p.ask)}</div><p>That is the price of a Mirror of Kalandra. ${p.only ? "It is better than its base can roll, and nothing as good is saved, so nobody can say how much more." : "The items as good as this one ask that much or more."}</p>${phone.matches ? "" : `<div class="row p-acts">${acts(a, p.ask)}</div>`}</section>`;
    return `<section class="card"><small>${p.least ? "Worth at least" : "Items like it ask"}</small><div class="p-big">${said(p.ask)}</div>${p.least ? `<p>Nothing as good is saved, so this is only a minimum.</p>` : range(p)}
      <p class="row"><span class="chip ${p.level === "HIGH" ? "ok" : "warn"}">${esc(p.sure)}</span><small>${p.matches ? `${p.matches} close listing${p.matches > 1 ? "s" : ""} saved, newest ${esc(day(p.newest))}` : "No close listing saved"}</small></p>${p.rough ? `<p class="p-look">Look at the trade search before you list it at this price.</p>` : ""}
      ${p.quick ? `<hr><small>To sell within a day</small><div class="p-mid">${said(p.quick)}</div><small>Worked out from your own ${p.sales} gear sales.</small>` : ""}${phone.matches ? "" : `<div class="row p-acts">${acts(a, p.ask)}</div>`}</section>`; }
  const mods = m => esc(m.slice(0, 4).join(", ")) + (m.length > 4 ? ` and ${m.length - 4} more` : "");
  const nearPart = a => `<ul class="p-list">${a.near.map(o => `<li title="${esc(o.mods.join("\n"))}"><div><b>${esc(o.base)}</b><small>${mods(o.mods)}</small></div><b class="num">${said(o.price)}</b></li>`).join("")}</ul><small>Asking prices, not sales</small>`;
  const others = () => before.filter(x => !got || x.text !== text), beforePart = () => `<ul class="p-list">${others().map(x => `<li><button data-before="${before.indexOf(x)}"><span><b class="i-${esc(x.rarity)}">${esc(x.name)}</b><small>${esc(x.base ? x.base + ", " : "")}${esc(day(x.at))}</small></span><b class="num">${x.least ? "at least " : ""}${esc(x.price)}</b></button></li>`).join("")}</ul>`;
  const part = (title, inner, n = "") => phone.matches ? `<details class="card"><summary>${title}${n ? ` (${n})` : ""}</summary>${inner}</details>` : `<section class="card"><h2>${title}</h2>${inner}</section>`;

  el.innerHTML = `<section class="card p-paste"><textarea rows="2" aria-label="Item" placeholder="Copy an item in game with Ctrl+C, then paste it here" spellcheck="false"></textarea><div class="p-watch"></div></section><div class="p-out" aria-live="polite"></div>`;
  const box = el.querySelector("textarea"), out = el.querySelector(".p-out");
  function draw() { const a = got, last = others().length ? part("Checked before", beforePart()) : "";
    const work = state ? `<section class="card p-wait" role="status"><p>${esc(state)}…</p><span class="sk" style="height:52px;width:60%"></span><span class="sk" style="height:10px;width:100%"></span><span class="sk" style="height:15px;width:75%"></span></section>` : wrong ? `<section class="card" role="alert"><h2>That didn’t work</h2><p>${esc(wrong)}</p><button data-again>Try again</button></section>` : "";
    if (work || !a) { out.innerHTML = work + last; return; }
    if (!a.name) { out.innerHTML = `<section class="card"><p>${esc(a.why)}</p></section>${last}`; return; }
    const near = a.near.length ? part("Closest saved listings", nearPart(a), a.near.length) : "", lines = a.lines.length ? itemPart(a) : "";
    out.innerHTML = phone.matches ? `<section class="card p-only">${named(a)}</section>${priceCard(a)}${lines ? part("Its lines, one by one", lines) : ""}${near}${last}${a.price ? `<div class="p-acts p-end">${acts(a, a.price.ask)}</div>` : ""}`
      : `<div class="p-two"><div><section class="card">${named(a)}${lines}</section>${last}</div><div>${priceCard(a)}${near}</div></div>`; }
  phone.addEventListener("change", draw);

  // --- what the owner does ---
  const take = words => { box.value = ""; ask(words); };
  el.addEventListener("paste", e => { if (e.target !== box) return; const words = e.clipboardData?.getData("text"); if (words) { e.preventDefault(); take(words); } });
  addEventListener("paste", e => { if (el.hidden || e.defaultPrevented || /^(INPUT|TEXTAREA)$/.test(e.target?.tagName)) return; const words = e.clipboardData?.getData("text"); if (/^Rarity: /m.test(words || "")) take(words); }); // anywhere on the page
  box.addEventListener("input", () => { if (/^Rarity: .+\n.+/m.test(box.value)) take(box.value); }); // put there in another way than by pasting
  el.addEventListener("click", e => { const b = e.target.closest("button"); if (!b) return;
    if (b.dataset.before) { ask(before[b.dataset.before].text); scrollTo(0, 0); } else if ("again" in b.dataset) ask(text); else if (b.dataset.copy) ctx.copy(b.dataset.copy, `Copied ${b.dataset.copy}. Set the currency to ${b.dataset.unit}.`); });
  const warm = () => started().catch(e => console.error(e));
  let opened = false;
  return { route() { ctx.title("Price check"); if (!opened) { opened = true; window.Recorder?.mount(el.querySelector(".p-watch"), ctx, { id: "price-check", title: "Price check", follow: ask }); draw(); if (!phone.matches) warm(); } }, // a phone loads the prices only for an item
    search: () => [], home: () => ({}) }; } };
