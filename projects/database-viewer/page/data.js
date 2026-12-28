// The Database section: every table of the toolkit, to search, filter and sort. It holds no table, column or title of its own:
// app/database/ in the private folder says what there is, written by tools/database_page.py. README.md explains the files.
Views.data = { mount(el, ctx) {
  const DIR = "app/database/", esc = t => String(t ?? "").replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`), phone = () => matchMedia("(max-width:859px)").matches;
  const keep = { get(k) { try { return JSON.parse(localStorage.getItem("db-" + k)); } catch { return null; } }, set(k, v) { try { localStorage.setItem("db-" + k, JSON.stringify(v)); } catch {} } };
  const whole = new Intl.NumberFormat("en", { maximumFractionDigits: 0 }), part = new Intl.NumberFormat("en", { maximumSignificantDigits: 4 }), order = new Intl.Collator("en", { numeric: true, sensitivity: "base" });
  const clock = new Intl.DateTimeFormat([], { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }), count = n => whole.format(n);
  const key = v => encodeURIComponent(v).replace(/-/g, "%2D"); // an address splits at two dashes
  let index = null, names = null, at = null, row = null, asked = [], waiting = null, all = "";
  const states = {}, tables = new Map(), entry = id => index?.tables.find(t => t.id === id);
  const state = id => states[id] ||= { q: "", filters: [], sort: null, top: 0 };

  el.innerHTML = `<div class="db"><aside class="db-list"><input type="search" id="db-all" placeholder="Search all tables" aria-label="Search all tables" autocomplete="off"><div id="db-tables">${ctx.bones?.tables() ?? '<div class="skeleton"></div>'}</div></aside>
    <section class="db-mid" aria-label="Table"></section><aside class="db-side" aria-label="Row" tabindex="-1"></aside></div><dialog class="db-box"></dialog>`;
  const box = el.querySelector(".db"), list = el.querySelector("#db-tables"), mid = el.querySelector(".db-mid"), side = el.querySelector(".db-side"), ask = el.querySelector("dialog");
  const oops = (where, what, again) => { where.innerHTML = `<div class="empty"><p>${what}</p><button>Try again</button></div>`; where.querySelector("button").onclick = again; };

  // --- a table's rows ---
  // A column is a plain list, or {d: different values, i: which one each row has}. Work on d is done once for each value.
  function made(t, data) { const cols = new Map();
    for (const c of t.columns) { const v = data.columns[c.id] || [], d = Array.isArray(v) ? null : v.d, ix = d && v.i; cols.set(c.id, { ...c, d, ix, v, of: d ? i => d[ix[i]] : i => v[i] }); }
    return { t, cols, name: i => cols.get(t.name)?.of(i) ?? cols.get(t.or)?.of(i) ?? cols.get(t.key)?.of(i) ?? "No name" }; }
  async function table(id, fresh) { const t = entry(id), have = tables.get(id); if (have && !fresh && have.t.sum === t.sum) return have;
    const got = made(t, await ctx.read(`${DIR}${id}.json.gz`, fresh || !!have, t.sum)); tables.set(id, got); return got; }
  const test = (col, ok) => { if (!col.d) return i => ok(col.v[i]); const yes = col.d.map(ok); return i => yes[col.ix[i]]; };
  const fits = f => f.any ? v => f.any.includes(v) : f.starts ? v => v != null && String(v).startsWith(f.is) : "is" in f ? v => v === f.is : f.has ? v => v != null && String(v).toLowerCase().includes(f.has.toLowerCase())
    : v => v != null && (f.min == null || v >= f.min) && (f.max == null || v <= (typeof f.max === "string" ? f.max + "~" : f.max));
  function rows(T, s) { let ids = Array.from({ length: T.t.rows }, (_, i) => i);
    for (const f of s.filters) if (T.cols.has(f.c)) ids = ids.filter(test(T.cols.get(f.c), fits(f)));
    for (const w of s.q.toLowerCase().split(/\s+/).filter(Boolean)) { const tests = [...T.cols.values()].filter(c => !c.empty).map(c => test(c, v => v != null && String(v).toLowerCase().includes(w))); ids = ids.filter(i => tests.some(t => t(i))); }
    if (s.sort && T.cols.has(s.sort.c)) { const c = T.cols.get(s.sort.c), way = s.sort.down ? -1 : 1; let of = c.of;
      if (c.kind !== "number") { const vals = c.d || [...new Set(c.v)], rank = new Map(vals.filter(v => v != null).sort(c.kind === "time" ? undefined : order.compare).map((v, n) => [v, n])); if (c.d) { const r = c.d.map(v => rank.get(v)); of = i => r[c.ix[i]]; } else of = i => rank.get(c.v[i]); }
      ids.sort((a, b) => { const x = of(a), y = of(b); return x == null ? (y == null ? a - b : 1) : y == null ? -1 : (x - y) * way || a - b; }); } // rows without a value stay last
    return ids; }

  // --- words ---
  const isId = (T, c) => c.id === T.t.key || /(^|_)(id|node)$/.test(c.id);
  function show(T, c, v) { if (v == null) return ""; if (c.kind === "number") return isId(T, c) ? String(v) : Number.isInteger(v) || Math.abs(v) >= 1000 ? whole.format(v) : part.format(v);
    if (c.kind === "time" && v.length > 10) return clock.format(new Date(v)); return String(v); }
  const line = (T, c, v) => show(T, c, v).replace(/\n/g, " · ");
  const says = (T, f) => { const c = T.cols.get(f.c), l = c.label, w = v => v == null ? "empty" : line(T, c, v); return f.any ? `${l}: ${f.any.length > 2 ? f.any.length + " picked" : f.any.map(w).join(" or ")}` : "is" in f ? `${l}: ${w(f.is)}` : f.has ? `${l} has “${f.has}”`
    : f.min != null && f.max != null ? `${l}: ${w(f.min)} to ${w(f.max)}` : f.min != null ? `${l}: from ${w(f.min)}` : `${l}: up to ${w(f.max)}`; };
  const dull = c => { if (c.empty) return true; if (c.dull === undefined) c.dull = c.v.length !== 1 && (c.d ? c.d.length < 2 : c.v.every(v => v === c.v[0])); return c.dull; }; // the same in every row
  function shownCols(T) { const own = keep.get("cols-" + T.t.id)?.filter(c => T.cols.has(c)); if (own?.length) return own;
    const want = T.t.show?.filter(c => T.cols.has(c) && !T.cols.get(c).empty); if (want?.length) return want;
    const first = [T.t.name, T.t.sub, T.t.value].filter(c => T.cols.has(c)); return [...new Set([...first, ...[...T.cols.values()].filter(c => !dull(c)).map(c => c.id)])].slice(0, 8); }

  // --- the list of tables, and the search over all of them ---
  function drawList() { if (!index) return; const words = all.toLowerCase().split(/\s+/).filter(Boolean); if (words.length) return drawHits(words);
    list.innerHTML = index.groups.map(g => { const ts = g.tables.map(entry).filter(t => t?.rows); if (!ts.length) return ""; const mine = ts.some(t => t.id === at?.t.id);
      const lines = ts.map(t => `<a href="${ctx.href("data", t.id)}" ${t.id === at?.t.id ? 'aria-current="true"' : ""}><span>${esc(t.title)}</span><small>${count(t.rows)}</small></a>`).join("");
      return g.fold ? `<details ${mine ? "open" : ""}><summary>${esc(g.name)}</summary>${lines}</details>` : `<h2>${esc(g.name)}</h2>${lines}`; }).join("") + `<p><small>Written out ${clock.format(new Date(index.made_at))}.</small></p>`; }
  async function drawHits(words) { const now = all; if (!names) { list.innerHTML = ctx.bones?.tables() ?? `<div class="skeleton"></div>`; try { names = await ctx.read(DIR + "names.json.gz"); } catch { return oops(list, "The names couldn’t be read just now.", drawList); } if (now !== all) return; }
    const found = []; asked = [];
    for (const g of index.groups) for (const id of g.tables) { const t = entry(id); if (!t || !names[id]) continue; const hits = [];
      for (const h of names[id]) { const n = h[0].toLowerCase(); if (words.every(w => n.includes(w))) hits.push([n === words.join(" ") ? 3 : n.startsWith(words[0]) ? 2 : n.includes(" " + words[0]) ? 1 : 0, h]); }
      if (hits.length) found.push([t, hits.sort((a, b) => b[0] - a[0] || a[1][0].length - b[1][0].length)]); }
    found.sort((a, b) => b[1][0][0] - a[1][0][0]); const few = found.length > 6 ? 3 : 5;
    list.innerHTML = found.map(([t, hits]) => `<h2>${esc(t.title)} <small>${count(hits.length)}</small></h2>${hits.slice(0, few).map(([, h]) => `<button data-hit="${asked.push([t, h]) - 1}"><span>${esc(h[0])}</span>${h[1] > 1 ? `<small>${count(h[1])} rows</small>` : ""}</button>`).join("")}${hits.length > few ? `<button class="more" data-hits="${esc(t.id)}">All ${count(hits.length)} in ${esc(t.title)}</button>` : ""}`).join("") || `<div class="empty"><p>No name in any table has “${esc(all)}”. A table’s own search box looks through all its text.</p></div>`; }
  el.querySelector("#db-all").addEventListener("input", e => { all = e.target.value.trim(); clearTimeout(waiting); waiting = setTimeout(drawList, 150); });
  list.addEventListener("click", e => { const b = e.target.closest("[data-hit],[data-hits]"); if (!b) return;
    if (b.dataset.hits) { Object.assign(state(b.dataset.hits), { q: all, filters: [], top: 0, changed: true }); return open(b.dataset.hits); }
    const [t, [name, n, first]] = asked[+b.dataset.hit]; if (n === 1) return ctx.go("data", t.id, "~" + first); narrow(t.id, { c: t.name, is: name, starts: name.length >= 160 }); });
  // Opens a table on the rows with one value. Where that is a single row, the row itself.
  function narrow(id, f, one) { Object.assign(state(id), { q: "", filters: [f], sort: null, top: 0, one, changed: true }); open(id); }
  const open = id => { const to = ctx.href("data", id); if (location.hash === to) route([id]); else location.hash = to; };

  // --- the table ---
  let ids = [], cols = [], high = 40, wide = "";
  function drawTable() { const T = at, s = state(T.t.id);
    mid.innerHTML = `<header><h2>${esc(T.t.title)}</h2><span class="dim" id="db-n" role="status"></span><p class="dim">${esc(T.t.about)}${T.t.fetched_at ? ` Fetched ${esc(clock.format(new Date(T.t.fetched_at)))}.` : ""}</p></header>
      <div class="db-tools"><input type="search" id="db-q" placeholder="Search ${esc(T.t.title.toLowerCase())}" aria-label="Search this table" autocomplete="off" value="${esc(s.q)}"><button data-ask="filter">Filter</button><button data-ask="sort" class="small">Sort</button><button data-ask="columns" class="big">Columns</button></div><div class="db-chips"></div>
      <div class="db-grid" role="grid" tabindex="0" aria-label="${esc(T.t.title)}"><div class="db-head" role="row"></div><div class="db-rows"></div></div>`;
    const g = mid.querySelector(".db-grid"); g.addEventListener("scroll", () => { s.top = g.scrollTop; drawRows(); }, { passive: true }); again(true); }
  function again(stay) { const T = at, s = state(T.t.id), g = mid.querySelector(".db-grid"); ids = rows(T, s); cols = shownCols(T).map(c => T.cols.get(c)); high = phone() ? 64 : 40;
    const width = c => { let most = c.label.length + 3; for (let n = 0; n < Math.min(ids.length, 60); n++) most = Math.max(most, line(T, c, c.of(ids[n])).length); return Math.round(Math.min(Math.max(most * 8.4 + 24, 76), c.id === T.t.name ? 300 : 340)); };
    const w = cols.map(width); wide = `grid-template-columns:${w.map((x, n) => cols[n].kind === "number" ? x + "px" : `minmax(${x}px,${x}fr)`).join(" ")};min-width:${w.reduce((a, b) => a + b, 0)}px`;
    mid.querySelector("#db-n").textContent = ids.length === T.t.rows ? `${count(T.t.rows)} rows` : `${count(ids.length)} of ${count(T.t.rows)}`;
    const h = mid.querySelector(".db-head"); h.style.cssText = wide; h.innerHTML = cols.map(c => { const on = s.sort?.c === c.id; return `<button role="columnheader" data-sort="${esc(c.id)}" class="${c.kind === "number" ? "r" : ""}" aria-sort="${on ? s.sort.down ? "descending" : "ascending" : "none"}">${esc(c.label)}${on ? `<i aria-hidden="true">${s.sort.down ? "▾" : "▴"}</i>` : ""}</button>`; }).join("");
    mid.querySelector(".db-chips").innerHTML = s.filters.map((f, n) => `<button data-drop="${n}" aria-label="Remove the filter ${esc(says(T, f))}"><span>${esc(says(T, f))}</span><i aria-hidden="true">✕</i></button>`).join("");
    g.setAttribute("aria-rowcount", ids.length); mid.querySelector(".db-rows").style.height = ids.length * high + "px"; g.scrollTop = stay ? s.top : s.top = 0; drawRows(); }
  function drawRows() { const T = at, s = state(T.t.id), g = mid.querySelector(".db-grid"), body = mid.querySelector(".db-rows"); if (!g) return;
    if (!ids.length) { body.innerHTML = `<div class="empty"><p>No row fits.</p><button data-clear>Clear search and filters</button></div>`; body.style.height = "auto"; return; }
    const from = Math.max(0, Math.floor(g.scrollTop / high) - 8), to = Math.min(ids.length, from + Math.ceil((g.clientHeight || 900) / high) + 18), small = phone(), side = small && T.cols.get(s.sort && s.sort.c !== T.t.name && s.sort.c !== T.t.sub ? s.sort.c : T.t.value), sub = T.cols.get(T.t.sub);
    let out = ""; for (let n = from; n < to; n++) { const i = ids[n]; out += `<div role="row" data-i="${i}" aria-rowindex="${n + 1}" aria-selected="${i === row}" style="top:${n * high}px;${small ? "" : wide}">${small ? `<div role="gridcell"><b>${esc(T.name(i))}</b><small>${esc(sub ? line(T, sub, sub.of(i)) : "")}</small></div><span role="gridcell">${side ? esc(line(T, side, side.of(i))) : ""}</span>`
      : cols.map(c => `<div role="gridcell" class="${c.kind === "number" ? "r" : ""}${c.id === T.t.name ? " b" : ""}">${esc(line(T, c, c.id === T.t.name ? T.name(i) : c.of(i)))}</div>`).join("")}</div>`; } body.innerHTML = out; }
  const place = i => at.t.key ? key(at.cols.get(at.t.key).of(i)) : "~" + i;
  function pick(i) { const to = ctx.href("data", at.t.id, place(i)); if (row != null && !phone()) location.replace(to); else location.hash = to; } // on a PC, going from row to row is one step back
  mid.addEventListener("input", e => { if (e.target.id !== "db-q") return; state(at.t.id).q = e.target.value.trim(); clearTimeout(waiting); waiting = setTimeout(() => again(), at.t.rows > 50000 ? 300 : 120); });
  mid.addEventListener("click", e => { const b = e.target.closest("button"), r = e.target.closest("[data-i]"), s = at && state(at.t.id); if (r) return pick(+r.dataset.i); if (!b) return;
    if (b.dataset.sort) { sortBy(b.dataset.sort); mid.querySelector(`[data-sort="${CSS.escape(b.dataset.sort)}"]`)?.focus(); }
    if (b.dataset.drop) { s.filters.splice(+b.dataset.drop, 1); again(); } if ("clear" in b.dataset) { s.q = ""; s.filters = []; mid.querySelector("#db-q").value = ""; again(); }
    if (b.dataset.ask) { ({ filter: askFilter, sort: askSort, columns: askColumns })[b.dataset.ask](); ask.showModal(); } });
  function sortBy(c) { const s = state(at.t.id), first = at.cols.get(c).kind !== "text"; s.sort = s.sort?.c !== c ? { c, down: first } : s.sort.down === first ? { c, down: !first } : null; again(); }
  mid.addEventListener("keydown", e => { if (!e.target.classList.contains("db-grid")) return; const by = { ArrowDown: 1, ArrowUp: -1 }[e.key]; if (!by || !ids.length) return; e.preventDefault();
    const n = Math.min(Math.max((row == null ? -1 : ids.indexOf(row)) + by, 0), ids.length - 1), g = e.target, y = n * high, head = 40; if (y < g.scrollTop) g.scrollTop = y; else if (y + high + head > g.scrollTop + g.clientHeight) g.scrollTop = y + high + head - g.clientHeight; pick(ids[n]); });

  // --- filter, sort and columns ---
  const top = (title, back) => `<header>${back ? `<button class="btn quiet" data-back>Back</button>` : ""}<h2>${esc(title)}</h2></header>`, done = () => `<footer><button class="btn main" data-done>Show ${count(ids.length)} row${ids.length === 1 ? "" : "s"}</button></footer>`;
  const usual = () => [...new Set([...shownCols(at), ...at.cols.keys()])].map(c => at.cols.get(c)).filter(c => !dull(c)); // the columns he sees come first
  function askFilter() { const s = state(at.t.id); ask.innerHTML = `${top("Filter by")}<div class="db-pick">${usual().map(c => { const f = s.filters.find(x => x.c === c.id); return `<button data-by="${esc(c.id)}"><span>${esc(c.label)}</span>${f ? `<small>${esc(says(at, f))}</small>` : ""}</button>`; }).join("")}</div>${done()}`; }
  function askOne(id) { const s = state(at.t.id), c = at.cols.get(id), f = s.filters.find(x => x.c === id) || {}, tally = new Map(); if (c.kind === "text") for (let i = 0; i < at.t.rows; i++) { const v = c.of(i) ?? null; tally.set(v, (tally.get(v) || 0) + 1); if (tally.size > 200) break; }
    const set = x => { s.filters = s.filters.filter(y => y.c !== id); if (x) s.filters.push({ c: id, ...x }); again(); ask.querySelector("[data-done]").textContent = `Show ${count(ids.length)} row${ids.length === 1 ? "" : "s"}`; };
    let body; const type = c.kind === "time" ? "date" : "number"; if (c.kind !== "text") body = `<div class="db-form"><label>From <input type="${type}" step="any" data-min value="${esc(f.min ?? "")}"></label><label>To <input type="${type}" step="any" data-max value="${esc(f.max ?? "")}"></label></div>`;
    else if (tally.size <= 200) { const vals = [...tally].sort((a, b) => b[1] - a[1]), on = f.any || ("is" in f ? [f.is] : []); body = `<div class="db-pick">${vals.map(([v, n], k) => `<label><input type="checkbox" data-v="${k}" ${on.includes(v) ? "checked" : ""}><span>${v == null ? "<i>Empty</i>" : esc(line(at, c, v))}</span><small>${count(n)}</small></label>`).join("")}</div>`;
      ask.onchange = () => { const any = [...ask.querySelectorAll("[data-v]:checked")].map(x => vals[+x.dataset.v][0]); set(any.length ? { any } : null); }; }
    else body = `<div class="db-form"><label>Has the words <input type="search" data-has value="${esc(f.has ?? f.is ?? "")}"></label></div>`;
    if (c.kind !== "text" || tally.size > 200) ask.onchange = null;
    ask.innerHTML = top(c.label, true) + body + done(); ask.oninput = () => { const g = q => ask.querySelector(q)?.value.trim(), num = v => v === "" ? null : type === "date" ? v : +v; if (ask.querySelector("[data-has]")) { const has = g("[data-has]"); set(has ? { has } : null); } else if (ask.querySelector("[data-min]")) { const min = num(g("[data-min]")), max = num(g("[data-max]")); set(min == null && max == null ? null : { min, max }); } };
    ask.querySelector("input")?.focus(); }
  function askSort() { const s = state(at.t.id); ask.innerHTML = `${top("Sort by")}<div class="db-pick">${usual().map(c => `<button data-order="${esc(c.id)}" aria-pressed="${s.sort?.c === c.id}"><span>${esc(c.label)}</span>${s.sort?.c === c.id ? `<small>${s.sort.down ? "Highest or last first" : "Lowest or A first"}</small>` : ""}</button>`).join("")}</div>${done()}`; }
  function askColumns() { const on = shownCols(at); ask.innerHTML = `${top("Columns")}<div class="db-pick">${[...at.cols.values()].filter(c => !c.empty).map(c => `<label><input type="checkbox" data-col="${esc(c.id)}" ${on.includes(c.id) ? "checked" : ""}><span>${esc(c.label)}</span></label>`).join("")}</div><footer><button data-usual>Usual columns</button><button class="btn main" data-done>Done</button></footer>`;
    ask.onchange = () => { const want = [...ask.querySelectorAll("[data-col]:checked")].map(x => x.dataset.col); keep.set("cols-" + at.t.id, [...on.filter(c => want.includes(c)), ...want.filter(c => !on.includes(c))]); again(true); }; }
  ask.addEventListener("click", e => { if (e.target === ask) return ask.close(); const b = e.target.closest("button"); if (!b) return; const d = b.dataset;
    if ("done" in d) ask.close(); if (d.by) askOne(d.by); if ("back" in d) { ask.oninput = ask.onchange = null; askFilter(); } if (d.order) { sortBy(d.order); askSort(); } if ("usual" in d) { keep.set("cols-" + at.t.id, null); again(true); askColumns(); } });
  ask.addEventListener("close", () => { ask.oninput = ask.onchange = null; });

  // --- one row ---
  async function drawSide() { const T = at, i = row; if (i == null) { side.innerHTML = ""; return; } const t = T.t, sub = T.cols.get(t.sub), src = t.sources || [], show1 = c => { const v = c.of(i), p = t.parents[c.id];
      if (p && entry(p)?.key) return `<a href="${ctx.href("data", p, key(v))}">${esc(v)}</a>`; if (/^https:\/\/\S+$/.test(v)) return `<a href="${esc(v)}" target="_blank" rel="noopener">${esc(v)}</a>`; return esc(show(T, c, v)); };
    const facts = [...T.cols.values()].filter(c => c.of(i) != null && c.id !== t.name);
    side.innerHTML = `<header><h2>${esc(T.name(i))}</h2><button class="btn quiet icon close" data-close aria-label="Close this row">✕</button></header>${sub && sub.of(i) != null && line(T, sub, sub.of(i)).length < 90 ? `<p class="dim">${esc(line(T, sub, sub.of(i)))}</p>` : ""}<div class="db-lines"></div>
      <div class="db-links"></div><h3>Everything in this row</h3><dl>${facts.map(c => `<div><dt>${esc(c.label)}</dt><dd>${show1(c)}</dd></div>`).join("")}</dl>
      ${src.length ? `<h3>Source and date</h3>${src.slice(0, 3).map(s => `<p>${esc(s.name)}${s.version ? ` <small>${esc(s.version)}</small>` : ""}<br><small>Game version ${esc(s.game_version)}, fetched ${esc(clock.format(new Date(s.fetched_at)))}</small></p>`).join("")}${src.length > 3 ? `<p><small>and ${src.length - 3} more</small></p>` : ""}` : ""}${t.saved ? `<details class="db-saved"><summary>The row as it was saved</summary><pre>Reading…</pre></details>` : ""}`;
    side.scrollTop = 0; const still = () => at === T && row === i;
    side.querySelector(".db-saved")?.addEventListener("toggle", async e => { const pre = e.target.querySelector("pre"); try { const d = await ctx.read(`${DIR}${t.id}.saved.json.gz`), r = d.rows[i]; if (!still()) return; pre.textContent = r == null ? "Nothing more was saved." : JSON.stringify(d.beside.length ? r[0] : r, null, 1) + (d.beside.length ? `\n\n${r[1]}, line ${r[2]}` : ""); } catch { pre.textContent = "It couldn’t be read just now."; } }, { once: true });
    if (t.lines && t.key) try { const [id, text] = t.lines.split("."), L = await table(id), own = Object.entries(L.t.parents).find(([, p]) => p === t.id)?.[0]; if (own && still()) { const mine = rows(L, { q: "", filters: [{ c: own, is: T.cols.get(t.key).of(i) }] }), lv = L.cols.get("level"); let last;
      side.querySelector(".db-lines").innerHTML = mine.map(n => { const l = lv?.of(n), h = lv && l !== last ? `<h3>${l ? `Level ${l}` : esc(t.zero || "Level 0")}</h3>` : ""; last = l; return `${h}<p>${esc(L.cols.get(text).of(n))}</p>`; }).join(""); } } catch {}
    try { const found = (await ctx.read(`${DIR}${t.id}.links.json.gz`)).filter(l => l.n[i] && entry(l.table) && l.table !== t.lines?.split(".")[0]); if (still() && found.length) { side.querySelector(".db-links").innerHTML = `<h3>Linked rows</h3>${found.map((l, n) => `<button data-link="${n}"><span>${esc(l.title)}</span><small>${count(l.n[i])}</small></button>`).join("")}`;
      side.querySelector(".db-links").onclick = e => { const b = e.target.closest("[data-link]"); if (b) { const l = found[+b.dataset.link]; narrow(l.table, { c: l.column, is: T.cols.get(l.from).of(i) }, l.n[i] === 1); } }; } } catch {} }
  side.addEventListener("click", e => { if (e.target.closest("[data-close]")) ctx.go("data", at.t.id); });

  // --- addresses ---
  let turn = 0;
  async function route(parts) { const mine = ++turn; ctx.title("Database"); ask.open && ask.close();
    if (!index) try { await (began ||= new Promise((ok, no) => ctx.watch(DIR + "index.json", d => { took(d); ok(); }).catch(e => index || no(e)))); } catch { began = null; } if (mine !== turn) return;
    if (!index) return oops(list, "The list of tables couldn’t be read just now.", () => route(parts));
    let [id, which] = parts; if (!id && !phone()) id = entry(keep.get("last"))?.rows ? keep.get("last") : index.groups.flatMap(g => g.tables).find(x => entry(x)?.rows);
    box.dataset.at = !id ? "list" : which ? "row" : "table"; const t = entry(id);
    if (!t) { at = null; row = null; mid.innerHTML = side.innerHTML = ""; if (id) { box.dataset.at = "table"; mid.innerHTML = `<div class="empty"><p>There is no table called ${esc(id)}.</p><a class="btn" href="#data">All tables</a></div>`; } return drawList(); }
    if (phone()) ctx.title(t.title); keep.set("last", id);
    if (at?.t !== t || !mid.querySelector(".db-grid")) { mid.innerHTML = `<header><h2>${esc(t.title)}</h2></header>${ctx.bones?.rows() ?? '<div class="skeleton"></div>'}`; side.innerHTML = ""; row = null; at = null; let T; try { T = await table(id); } catch { return mine === turn && oops(mid, `${esc(t.title)} couldn’t be read just now.`, () => route(parts)); } if (mine !== turn) return; if (entry(id)?.sum !== t.sum) return route(parts); at = T; drawTable(); }
    else if (state(id).changed) drawTable(); // changed from outside: a linked row, the search over all tables
    const s = state(id), T = at; s.changed = false; if (!which && s.one && ids.length === 1) { s.one = false; return location.replace(ctx.href("data", id, place(ids[0]))); } s.one = false;
    row = null; if (which) { if (/^~\d+$/.test(which) && +which.slice(1) < t.rows) row = +which.slice(1); else { const c = T.cols.get(t.key); if (c) for (let i = 0; i < t.rows; i++) if (String(c.of(i)) === which) { row = i; break; } } }
    if (which && row == null) { side.innerHTML = `<div class="empty"><p>This row isn’t in ${esc(t.title)} any more.</p></div>`; } else drawSide();
    if (mid.querySelector(".db-grid").scrollTop !== s.top) mid.querySelector(".db-grid").scrollTop = s.top; // a hidden pane forgets it
    drawList(); drawRows(); if (which && phone()) side.focus({ preventScroll: true }); }
  let began = null;
  function took(d) { const had = index; index = d; names = had && had.made_at !== d.made_at ? null : names; if (!had || had.made_at === d.made_at) return; // a newer export while he looks: read again what is open
    if (names === null) ctx.read(DIR + "names.json.gz", true).then(n => names = n).catch(() => {}); const id = at?.t.id; if (!id) return drawList();
    const t = entry(id), old = at.t, seen = row == null ? null : place(row); if (t && t.sum === old.sum) { at.t = t; for (const x of tables.values()) x.t = entry(x.t.id) || x.t; return drawList(); }
    if (t) table(id, true).then(T => { if (at?.t.id !== id) return; at = T; row = null; drawTable(); if (seen && T.t.key) for (let i = 0; i < T.t.rows; i++) if (key(T.cols.get(T.t.key).of(i)) === seen) row = i; drawSide(); drawList(); }).catch(() => {}); }
  addEventListener("resize", () => { if (at && !el.hidden && mid.querySelector(".db-grid")) again(true); });
  return { full: true, route, search: () => (index?.tables || []).filter(t => t.rows).map(t => ({ title: t.title, sub: t.about, kind: "Table", parts: ["data", t.id] })),
    up: parts => !phone() ? null : parts.length > 1 ? { label: entry(parts[0])?.title || "Table", parts: ["data", parts[0]] } : undefined }; } };
