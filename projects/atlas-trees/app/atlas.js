/* The Atlas tab: Views.atlas. The game's atlas tree with its own art, and for each farm the order to take points in.
   It holds no data. atlas/ beside this file has the nodes, links, farms and pictures, written by tools/atlas_trees.py from the toolkit's tables.
   What the owner has taken is one document in the store: prefs/atlas = { points: { <tree>: n }, farm, at }.
   Everything on the canvas is drawn from one camera, so nothing can move against anything else; nothing is drawn while nothing changes. */
{
const CORE = "Core", NAMES = { Core: "Main tree", Incursion: "Temple" }, called = t => NAMES[t] || t, slug = t => t === CORE ? "main" : called(t).toLowerCase();
const START = 3, KIND = ["small", "notable", "keystone"], FRAME = [92, 168, 200], ICON = [62, 108, 120], FIRST = 230; // how wide frames, icons and a tree's first node are, in the client's units
const SCALE = t => t === CORE ? .95 : 1.15, wide = n => (n.k === START ? FIRST : FRAME[n.k]) * SCALE(n.t);
const FAINT = .5, MOST = 5, esc = s => String(s ?? "").replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`), points = n => `${n} point${n === 1 ? "" : "s"}`;
const keep = { get() { try { return JSON.parse(localStorage.getItem("app-atlas")); } catch { return null; } }, set(v) { try { localStorage.setItem("app-atlas", JSON.stringify(v)); } catch {} } };
const still = () => matchMedia("(prefers-reduced-motion:reduce)").matches, clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const ask = async f => { const r = await fetch("atlas/" + f); if (!r.ok) throw Error(`${f}: ${r.status}`); return r; }, picture = async f => createImageBitmap(await (await ask(f)).blob());

Views.atlas = { mount(el, ctx) {
  let G = null, icons = null, sheet = null, lost = false, asked = false, colour = {}; // G: the nodes, links, trees and farms
  let farm = null, tree = null, seen = null, wanted = [], held = null, over = null; // seen: the node under the pointer, held: the one whose card stays, over: the tree under the pointer
  let W = 0, H = 0, D = 1, view = { x: 0, y: 0, k: .1 }, base = .1, moved = false, placed = false;
  const paint = {}, fade = {}, plans = new Map(), spots = {}, tags = {}, mine = { points: {}, farm: "", at: "", ...keep.get() };
  el.innerHTML = `<div class="stage"><canvas aria-hidden="true"></canvas></div><div class="tools"></div><section class="plan pane" aria-label="Order of points"><button class="grip" aria-label="Show more of the list"></button><div class="top"></div><div class="list" tabindex="-1"></div></section><section class="about pane"></section><div class="tip" hidden></div><div class="wait"></div>`;
  const q = s => el.querySelector(s), stage = q(".stage"), canvas = q("canvas"), g = canvas.getContext("2d"), tools = q(".tools"), side = q(".plan"), list = q(".list"), about = q(".about"), tip = q(".tip"), wait = q(".wait"), low = () => H <= 430, phone = () => W < 760 && !low(); // low: a phone held sideways

  // --- what is kept ---
  let saving = null, dirty = false;
  function save() { mine.at = new Date().toISOString(); keep.set(mine); dirty = true; clearTimeout(saving); saving = setTimeout(async () => { try { const d = await ctx.db; if (d) await d.doc("prefs/atlas").set(JSON.parse(JSON.stringify(mine))); dirty = false; } catch { ctx.toast("That isn’t saved online. It is kept on this device."); } }, 700); }
  async function restore() { try { const s = await (await ctx.db)?.doc("prefs/atlas").get(), d = s?.exists ? s.data() : null; if (d && !dirty && d.at > (mine.at || "")) { Object.assign(mine, structuredClone(d)); keep.set(mine); if (G && !el.hidden) { route(wanted); mark(); } } } catch {} }

  // --- the farms and their orders ---
  const farmOf = id => G.farms.find(f => f.id === id), planOf = (t, f = farm) => f.trees.find(p => p.tree === t) || null, league = f => f.trees.find(p => p.tree !== CORE)?.tree;
  function placeOf(p) { if (!plans.has(p)) plans.set(p, new Map(p.order.map((n, i) => [n, i + 1]))); return plans.get(p); } // node: its number
  const taken = t => { const p = planOf(t); return p ? clamp(mine.points[t] | 0, 0, p.order.length) : 0; }, numberOf = id => { const p = planOf(G.nodes[id].t); return p && placeOf(p).get(id) || 0; };
  function set(n, from) { const p = planOf(tree), was = mine.points[tree] | 0; n = clamp(n, 0, p.order.length); if (n === was) return; const t = tree; mine.points[t] = n; save(); mark(); if (from !== "list") follow(true);
    if (Math.abs(n - was) > 1) ctx.toast(`${points(n)} taken.`, () => { mine.points[t] = was; save(); mark(); follow(true); }); }
  const press = (n, from) => set(n === taken(tree) ? n - 1 : n, from); // pressing the last point again takes it off

  // --- the panels ---
  function drawTools() { const p = tree && planOf(tree), own = farm.trees.map(p => p.tree), on = b => `aria-pressed="${!!b}"`;
    tools.innerHTML = `<div class="farms" role="group" aria-label="Farm">${G.farms.map(f => `<button data-farm="${f.id}" ${on(f === farm && (!tree || p))}>${esc(f.short)}</button>`).join("")}</div>` + (tree ? `<div><button data-all aria-label="All trees">‹<span class="long">All trees</span></button>${own.length > 1 || !own.includes(tree) ? `<div class="set" role="group" aria-label="Tree">${(own.includes(tree) ? own : [tree]).map(t => `<button data-tree="${t}" ${on(t === tree)}>${t === CORE ? `Main<span class="long">tree</span>` : `${esc(called(t))}<span class="long">tree</span>`}</button>`).join("")}</div>` : ""}${p ? `<div class="set"><button class="step" data-step="-1" aria-label="One point less">−</button><output></output><button class="step" data-step="1" aria-label="One point more">+</button></div>` : ""}</div>` : ""); }
  // The list: one row a notable, with the small nodes on the way to it.
  const words = (n, pick) => { const o = pick != null && n.o?.[pick]; return o ? o.slice(1).join("\n") : n.d.join("\n"); };
  function drawPlan() { const f = farm, p = planOf(tree), top = q(".plan .top"); list.scrollTop = 0; side.classList.remove("up");
    if (!p) { top.innerHTML = `<h2>${esc(called(tree))}</h2>`; list.innerHTML = `<p>None of these farms uses this tree. ${phone() ? "Tap" : "Point at"} a node to read it.</p>`; return; }
    top.innerHTML = `<h2>${esc(f.name)}</h2><p>${esc(f.why)}</p><dl><dt>Tablets</dt><dd>${esc(f.tablets)}</dd><dt>Maps</dt><dd>${esc(f.maps)}</dd><dt>Master</dt><dd>${esc(f.master)}</dd></dl>`;
    const row = (id, from, to) => { const n = G.nodes[id], pick = p.pick[id]; return `<button class="at" data-to="${to}" data-node="${id}"><i>${from === to ? to : `${from}-${to}`}</i><span><b>${esc(n.n)}</b>${n.o ? ` <em>pick ${pick == null ? "any" : esc(n.o[pick][0].replace(/\.$/, ""))}</em>` : ""}<span class="says">${esc(words(n, pick))}</span>${n.need ? `<span class="need">${esc(n.need)}</span>` : ""}</span></button>`; };
    let html = `<h3>Take these in order. Press what you have.</h3>`, from = 1; p.order.forEach((id, i) => { const n = i + 1, end = n === p.main || n === p.order.length; if (G.nodes[id].k || end) { html += row(id, from, n); from = n + 1; } if (n === p.main && n < p.order.length) html += `<h3>Then the rest, in any order</h3>`; });
    if (p.skip.length) html += `<h3>Leave out</h3>${p.skip.map(id => `<div class="at" data-node="${id}"><i>–</i><span><b>${esc(G.nodes[id].n)}</b><span class="says">${esc(p.why_skip)}</span></span></div>`).join("")}`;
    list.innerHTML = html + `<p>${esc(p.basis)}</p>`; }
  function drawAbout() { const f = farm; about.innerHTML = `<div><h2>${esc(f.name)}</h2><p>${esc(f.why)}</p></div><div><span>Tablets</span><div>${esc(f.tablets)}</div></div><div><span>Maps</span><div>${esc(f.maps)}</div></div><div><span>Master</span><div>${esc(f.master)}</div></div>`; }
  // What changes with the points: no part is made again, so nothing jumps and the pressed button keeps its place.
  function mark() { const n = tree && taken(tree), p = tree && planOf(tree);
    if (p) { q("output").innerHTML = `${n}<span class="long">of ${p.order.length}</span>`; q("[data-step='-1']").disabled = !n; q("[data-step='1']").disabled = n >= p.order.length; let next = false; for (const r of list.querySelectorAll("[data-to]")) { const done = +r.dataset.to <= n; r.classList.toggle("done", done); r.classList.toggle("next", !done && !next); r.setAttribute("aria-pressed", done); if (!done) next = true; } }
    for (const t in tags) { const p = planOf(t), b = tags[t]; b.classList.toggle("own", !!p); b.innerHTML = esc(called(t)) + (p ? `<b>${taken(t)}/${p.order.length}</b>` : ""); b.half = 0; }
    if (held) card(held); redraw(); }
  function follow(slow) { const r = list.querySelector(".next") || list.querySelector(".at:last-of-type"); if (!r || !tree) return; const a = r.offsetTop - list.scrollTop, room = list.clientHeight; if (a > 40 && a + r.offsetHeight < room - 8) return; const was = r.previousElementSibling, above = was?.matches(".at") && was.offsetHeight < room * .5 ? was : r; list.scrollTo({ top: Math.max(0, above.offsetTop), behavior: slow && !still() ? "smooth" : "auto" }); }

  // --- the card of a node: its name and the game's own words, nothing else ---
  function card(id) { const n = G.nodes[id], p = planOf(n.t), at = numberOf(id), now = taken(n.t), pick = p?.pick[id];
    tip.innerHTML = `<h3>${esc(n.n)}</h3>${n.d.map(d => `<p>${esc(d)}</p>`).join("")}${n.o ? `<ul>${n.o.map((o, i) => `<li class="${i === pick ? "pick" : ""}"><b>${esc(o[0])}</b>${esc(o.slice(1).filter(x => x !== o[0]).join("\n"))}</li>`).join("")}</ul>` : ""}${n.need && !(at && at <= now) ? `<p class="need">${esc(n.need)}</p>` : ""}${held && at ? `<button data-take="${at}">${at === now ? "Take it off again" : `I have ${points(at)}, up to here`}</button>` : ""}`;
    tip.classList.toggle("held", !!held); tip.hidden = false; tip.style.maxHeight = ""; if (phone()) { const y = view.y + n.y * view.k, r = wide(n) / 2 * view.k + 22, below = H - y - r, up = tip.offsetHeight > below && y - r > below; tip.style.cssText = `max-height:${Math.max(160, Math.round(up ? y - r : below))}px;${up ? "top:0;bottom:auto" : "top:auto;bottom:0"}`; tip.scrollTop = 0; return; } // as wide as the screen, over the list, or on top when it would cover its own node
    const r = wide(n) / 2 * view.k + 10, x = view.x + n.x * view.k, y = view.y + n.y * view.k, w = tip.offsetWidth, h = tip.offsetHeight, [l, t, rw, rh] = room(true), right = l + rw, low = t + rh; let a = x + r, b = y - h / 2;
    if (a + w > right) a = x - r - w; if (a < l) { a = clamp(x - w / 2, l, Math.max(l, right - w)); b = y + r + 14 + h < low ? y + r + 14 : y - r - h; } // no room beside it: under or over it
    tip.style.bottom = "auto"; tip.style.left = Math.round(a) + "px"; tip.style.top = Math.round(clamp(b, 8, Math.max(8, H - h - 8))) + "px"; }
  function hide() { tip.hidden = true; if (held) { held = null; redraw(); } }
  function look(id, quiet) { if (held || seen === id) return; seen = id; stage.classList.toggle("hand", !!id && !!numberOf(id)); list.querySelector(".lit")?.classList.remove("lit"); if (id && !quiet) rowOf(id)?.classList.add("lit"); if (id && !goal && !move) card(id); else tip.hidden = true; redraw(); }
  const rowOf = id => { const n = numberOf(id); if (!n) return list.querySelector(`[data-node="${id}"]`); for (const r of list.querySelectorAll("[data-to]")) if (+r.dataset.to >= n) return r; };

  // --- where the picture stands ---
  function room(all) { if (low() && !tree && !all) return [126, 8, W - 126 - about.offsetWidth - 24, H - 36]; const m = phone() ? 10 : 16, top = all ? 8 : phone() ? tree ? 82 : 60 : tree ? low() ? 82 : 126 : 66; if (phone()) return [m, top, W - 2 * m, (tree ? H - Math.min(310, H * .44) : H - about.offsetHeight) - top - (all ? 6 : tree ? 14 : 34)];
    return [m, top, W - 2 * m - (tree ? side.offsetWidth + 16 : 0), H - top - (tree ? 24 : about.offsetHeight + 56)]; }
  function fit() { const pad = tree ? 75 : 60, [a, b, c, d] = tree ? G.trees[tree].box : G.box, [x, y, w, h] = room(), k = Math.min(w / (c - a + 2 * pad), h / (d - b + 2 * pad)); base = k; return { k, x: x + w / 2 - (a + c) / 2 * k, y: y + h / 2 - (b + d) / 2 * k }; }
  const about_ = (v, k, x, y) => ({ k, x: x - (x - v.x) * k / v.k, y: y - (y - v.y) * k / v.k });
  function put(v) { if (tree && moved) { const [a, b, c, d] = G.trees[tree].box, [x, y, w, h] = room(), mx = x + w / 2, my = y + h / 2; v = { ...v, x: clamp(v.x, mx - c * v.k, mx - a * v.k), y: clamp(v.y, my - d * v.k, my - b * v.k) }; } view = v; } // the middle of the screen always shows some of the tree

  // One clock for everything that moves: a way from one view to another (move), a wheel's glide (goal), and trees and paintings that fade.
  let move = null, goal = null, frame = 0, last = 0; const redraw = () => { if (!frame && !el.hidden) { last = performance.now(); frame = requestAnimationFrame(tick); } };
  function fly(to) { goal = null; if (still() || !placed) { move = null; put(to); return redraw(); } move = { from: view, to, t: 0 }; tip.hidden = true; redraw(); }
  function tick(now) { frame = 0; const dt = Math.min(50, Math.max(1, now - last)); last = now; let more = false; const slide = (o, k, to, ms) => { const d = to - (o[k] ?? 0); o[k] = Math.abs(d) < .01 || still() ? to : (o[k] ?? 0) + d * (1 - Math.exp(-dt / ms)); if (o[k] !== to) more = true; };
    if (move) { move.t = Math.min(1, move.t + dt / 460); const { from: a, to: b, t } = move, e = t < .5 ? 4 * t ** 3 : 1 - (2 - 2 * t) ** 3 / 2, k = a.k * (b.k / a.k) ** e, part = Math.abs(b.k / a.k - 1) < .01 ? e : (k - a.k) / (b.k - a.k); view = t === 1 ? b : { k, x: a.x + (b.x - a.x) * part, y: a.y + (b.y - a.y) * part }; if (t === 1) move = null; else more = true; }
    if (goal) { const part = 1 - Math.exp(-dt / 70), { to, k, x, y } = goal, mix = (a, b) => a + (b - a) * part; if (to ? Math.abs(to.k / view.k - 1) < .001 && Math.hypot(to.x - view.x, to.y - view.y) < .3 : Math.abs(k / view.k - 1) < .002) { put(to || about_(view, k, x, y)); goal = null; } else { put(to ? { k: view.k * (to.k / view.k) ** part, x: mix(view.x, to.x), y: mix(view.y, to.y) } : about_(view, view.k * (k / view.k) ** part, x, y)); more = true; } }
    for (const t in G.trees) { slide(fade, t, !tree ? (planOf(t) ? 1 : over === t ? .85 : FAINT) : t === tree ? 1 : 0, 90); slide(paint[t], "a", paint[t].image ? 1 : 0, 110); } slide(fade, "numbers", tree && !move ? 1 : 0, 70);
    draw(); if (more) redraw(); }

  // --- drawing ---
  const part = (name, x, y, w) => { const b = icons.at[name]; if (!b) return; const u = b[2] - b[0], v = b[3] - b[1], h = w * v / u; g.drawImage(sheet, b[0], b[1], u, v, x - w / 2, y - h / 2, w, h); };
  function draw() { g.setTransform(D, 0, 0, D, 0, 0); g.clearRect(0, 0, W, H); g.imageSmoothingQuality = "high"; const { k } = view, X = n => view.x + n.x * k, Y = n => view.y + n.y * k, show = id => fade[G.nodes[id].t] > .01;
    for (const t in G.trees) { const a = fade[t] * paint[t].a, [x, y, w] = G.trees[t].art; if (a > .01) { g.globalAlpha = a; g.drawImage(paint[t].image, view.x + (x - w / 2) * k, view.y + (y - w / 2) * k, w * k, w * k * paint[t].image.height / paint[t].image.width); } }
    const state = new Map(), now = {}; for (const t in G.trees) now[t] = taken(t); const on = id => { if (!state.has(id)) { const n = G.nodes[id], i = numberOf(id); state.set(id, n.k === START ? planOf(n.t) && now[n.t] > 0 ? 2 : 0 : i && i <= now[n.t] ? 2 : i && i === now[n.t] + 1 ? 1 : 0); } return state.get(id); };
    g.lineCap = "butt"; for (const lit of [false, true]) for (const [a, b] of G.links) { if (!show(a) || !show(b)) continue; const m = G.nodes[a], n = G.nodes[b]; if (m.t !== n.t || lit !== (on(a) === 2 && on(b) === 2)) continue; const dx = n.x - m.x, dy = n.y - m.y, far = Math.hypot(dx, dy), p = wide(m) * .42 / far, r = 1 - wide(n) * .42 / far; if (p >= r) continue; // from rim to rim, so a faint node shows no line through it
      g.globalAlpha = fade[m.t]; g.strokeStyle = lit ? colour.gold : colour.wire; g.lineWidth = lit ? Math.max(2, 18 * k) : Math.max(1, 10 * k); g.beginPath(); g.moveTo(X(m) + dx * p * k, Y(m) + dy * p * k); g.lineTo(X(m) + dx * r * k, Y(m) + dy * r * k); g.stroke(); }
    const mark = held || seen; for (const id in G.nodes) { const n = G.nodes[id], a = fade[n.t]; if (a <= .01) continue; const x = X(n), y = Y(n), f = wide(n) * k, s = on(id), left = tree && planOf(n.t) && planOf(n.t).skip.includes(id); if (x < -f || y < -f || x > W + f || y > H + f) continue; g.globalAlpha = a * (left ? .5 : 1);
      if (n.k === START) { part("start " + n.t, x, y, f); continue; }
      if (id === mark || s === 1 && n.t === tree) { g.globalAlpha = a * (id === mark ? 1 : .55); part(KIND[n.k] + " halo", x, y, f * 1.62); g.globalAlpha = a; } // light behind the frame, in the frame's own shape
      const w = ICON[n.k] * SCALE(n.t) * k; part(n.i + (s === 2 ? "" : " grey"), x, y, w); part(`${KIND[n.k]} ${["normal", "canallocate", "active"][s]}`, x, y, f); }
    if (tree && fade.numbers > .01 && planOf(tree)) { const p = planOf(tree), at = numbers(p), later = clamp((k / base - 1.25) / (LATER - 1.25), 0, 1); g.textAlign = "center"; g.textBaseline = "alphabetic";
      for (const id in at) { const n = G.nodes[id], num = placeOf(p).get(id), s = on(id), a = fade.numbers * (at[id].late && !s ? later : 1); if (a <= .01) continue; const [bx, by, w, h, size] = boxOf(n, at[id], k, num), x = view.x + bx, y = view.y + by; g.globalAlpha = a;
        g.fillStyle = s === 2 ? colour.gold : s ? colour.go : colour.panel; g.beginPath(); g.roundRect(x - w / 2, y - h / 2, w, h, size * .42); g.fill(); g.fillStyle = s ? colour.dark : num > p.main ? colour.dim : colour.ink; g.font = `700 ${size}px ${colour.font}`; g.fillText(num, x, y + size * .36); } }
    g.globalAlpha = 1; for (const t in tags) { const [a, , c, d] = G.trees[t].box, half = tags[t].half ||= tags[t].offsetWidth / 2 + 4, x = view.x + (a + c) / 2 * k; tags[t].style.transform = `translate(${tree ? x : clamp(x, half, W - half)}px,${view.y + (d + 55) * k + 3}px) translate(-50%,0)`; } }

  // Every number has one place beside its node, chosen once for a screen size: it never changes sides, whatever is taken and however far it is zoomed.
  // Under the node, unless something is there. The main tree is too close-set for 75 numbers on a phone or in a low window: there the ones after the plan come with the zoom, and find their place for that size.
  const grown = z => Math.max(1, z) ** .42, LATER = 1.7, SIDES = [[0, 1], [0, -1], [1, 0], [-1, 0], [.72, .72], [-.72, .72], [.72, -.72], [-.72, -.72], [.5, 1], [-.5, 1], [.5, -1], [-.5, -1], [1, .6], [-1, .6], [1, -.6], [-1, -.6]];
  const boxOf = (n, o, k, num) => { const size = o.size * grown(k / base), w = size * (num > 9 ? 1.95 : 1.6), h = size * 1.38, r = wide(n) * k / 2; return [n.x * k + o.dx * (r + (o.dx ? w / 2 : 0) + 2 * Math.abs(o.dx)), n.y * k + o.dy * (r + h / 2 + 1), w, h, size]; };
  function numbers(p) { const old = spots[tree]; if (old?.p === p && Math.abs(old.base / base - 1) < .02) return old.at; const own = Object.values(G.nodes).filter(n => n.t === tree), at = {}, [, top, , end] = G.trees[tree].box, high = (end - top) * base, many = p.order.length > 50, late = many && high < 460, full = low() || many && high < 330 ? 9.5 : phone() ? 11 : 12;
    const lines = G.links.map(([a, b]) => [G.nodes[a], G.nodes[b]]).filter(([a, b]) => a.t === tree && b.t === tree).flatMap(([a, b]) => [.2, .35, .5, .65, .8].map(t => [a.x + (b.x - a.x) * t, a.y + (b.y - a.y) * t]));
    const corners = ([x, y, w, h]) => [x - w / 2, y - h / 2, x + w / 2, y + h / 2], cross = (a, b) => a[0] < b[2] + 1 && a[2] > b[0] - 1 && a[1] < b[3] + 1 && a[3] > b[1] - 1;
    // One after the other; where two still meet, each looks again now that all stand.
    const place = (ids, k) => { const boxes = new Map(Object.keys(at).map(id => [id, corners(boxOf(G.nodes[id], at[id], k, 10))]));
      const choose = id => { const n = G.nodes[id]; let best = null; boxes.delete(id); for (const size of [full, full * .88, full * .78]) { SIDES.forEach(([dx, dy], i) => { const o = { dx, dy, size }, b = corners(boxOf(n, o, k, 10)); let c = i && 3 + i * .3; for (const x of boxes.values()) if (cross(b, x)) c += 100;
        for (const m of own) if (m !== n) { const deep = wide(m) * k * .46 - Math.hypot(Math.max(b[0] - m.x * k, 0, m.x * k - b[2]), Math.max(b[1] - m.y * k, 0, m.y * k - b[3])); if (deep > 0) c += 12 + deep * 6; } for (const [x, y] of lines) if (x * k > b[0] && x * k < b[2] && y * k > b[1] && y * k < b[3]) c += .4;
        if (!best || c < best[0]) best = [c, o, b]; }); if (best[0] < 10) break; } at[id] = best[1]; boxes.set(id, best[2]); };
      for (const id of ids) choose(id); for (let i = 0; i < 4; i++) { const meet = ids.filter(id => [...boxes].some(([other, b]) => other !== id && cross(boxes.get(id), b))); if (!meet.length) break; meet.forEach(choose); } };
    if (late) { place(p.order.slice(0, p.main), base); const first = Object.keys(at); place(p.order.slice(p.main), base * LATER); for (const id in at) at[id].late = !first.includes(id); } else place(p.order, base);
    spots[tree] = { p, base, at }; return at; }

  // --- the end of the zoom gives a little, then lets through: out of a tree to all of them, or into the one under the pointer. `push` 1 lets through ---
  let push = 0, ease = 0, lastTurn = 0, lastSize = 0, since = 0, shut = 0; const NEED = 105;
  const open = (t, f = farm) => ctx.go(...(t ? ["atlas", f.id, slug(t)] : ["atlas", f.id]));
  const bent = (way, x, y) => { const f = fit(); return about_(f, f.k * Math.exp(way * .16 * (1 - Math.exp(-1.6 * push))), x, y); };
  function through(t) { push = 0; goal = null; shut = performance.now() + 700; over = null; enter(t); }
  // A tree that another farm uses opens with that farm; one that no farm uses only shows its nodes.
  function enter(t) { if (!t) return open(null); open(t, planOf(t) ? farm : G.farms.find(f => planOf(t, f)) || farm); }
  const glide = to => { move = null; goal = to; tip.hidden = true; seen = null; if (held) held = null; redraw(); }, whole = () => { moved = false; glide({ to: fit() }); };
  const spot = e => { const b = stage.getBoundingClientRect(); return [e.clientX - b.left, e.clientY - b.top]; };
  function turn(e) { e.preventDefault(); if (!G) return; const now = performance.now(), d = e.deltaY * (e.deltaMode ? 33 : 1) * (e.ctrlKey ? 6 : 1), [x, y] = spot(e), gap = now - lastTurn, fresh = gap > 140, fading = Math.abs(d) < lastSize && Math.abs(d) < 20; lastTurn = now; lastSize = Math.abs(d); if (!d || now < shut || move) return;
    const size = goal?.k || goal?.to?.k || view.k, end = tree ? d > 0 && size <= base * 1.001 : d < 0, t = tree ? null : under(x, y);
    if (!end) { since = 0; if (push) { push = 0; whole(); } if (!tree) return; const k = Math.min((goal?.k || view.k) * Math.exp(-d * .0016), base * MOST); if (k <= base) { since = now; return whole(); } moved = true; return glide({ k, x, y }); }
    if (!tree && !t) return; if (tree && !since) since = now; if (tree && moved) whole(); if (tree && !fresh && !push && now - since < 250 || !fresh && fading) return; // a turn still running on from before the end doesn't count
    push += Math.min(Math.abs(d), 50, fresh ? 50 : gap * .6) / NEED; if (push >= 1) return through(t); glide({ to: bent(tree ? -1 : 1, x, y) }); clearTimeout(ease); ease = setTimeout(() => { if (push) { push = 0; whole(); } }, 420); }
  let pinch = null; function squeeze(f, x, y) { if (pinch.done) return; goal = move = null; hide(); pinch.size *= f; const low = pinch.size / base;
    if (tree && low >= 1) { push = 0; moved = true; put(about_(view, Math.min(pinch.size, base * MOST), x, y)); return redraw(); }
    if (tree ? pinch.from > base * 1.05 && low > .62 : low <= 1 || !pinch.tree) { push = 0; if (tree) { moved = false; put(bent(-1, x, y)); redraw(); } return; }
    push = Math.abs(Math.log(low)) / .24; if (push >= 1) { pinch.done = true; return through(tree ? null : pinch.tree); } moved = false; put(bent(tree ? -1 : 1, x, y)); redraw(); }

  // --- pressing, dragging, pinching ---
  const under = (x, y) => { let hit = null, best = 1e9; const a = (x - view.x) / view.k, b = (y - view.y) / view.k; for (const t in G.trees) { const [l, u, r, d] = G.trees[t].box, pad = 130; if (a > l - pad && a < r + pad && b > u - pad && b < d + pad + 120) { const f = Math.abs(a - (l + r) / 2); if (f < best) { best = f; hit = t; } } } return hit; };
  const nodeAt = (x, y, slack) => { let hit = null, best = slack; for (const id in G.nodes) { const n = G.nodes[id]; if (n.t !== tree || n.k === START) continue; const d = Math.hypot(view.x + n.x * view.k - x, view.y + n.y * view.k - y) - wide(n) * view.k * .46; if (d < best) { best = d; hit = id; } } return hit; };
  const fingers = new Map(); let dragged = false; const light = t => { if (over === t) return; over = t; for (const x in tags) tags[x].classList.toggle("lit", x === t); stage.classList.toggle("hand", !!t && !tree); redraw(); };
  stage.addEventListener("pointerdown", e => { if (!G || e.button || e.target.closest(".tag")) return; fingers.set(e.pointerId, [e.clientX, e.clientY]); dragged = fingers.size > 1; if (goal && !push) goal = null; if (fingers.size === 2) { const [a, b] = [...fingers.values()], r = stage.getBoundingClientRect(); pinch = { size: view.k, from: view.k, tree: tree ? null : under((a[0] + b[0]) / 2 - r.left, (a[1] + b[1]) / 2 - r.top) }; } });
  stage.addEventListener("pointermove", e => { if (!G) return; const f = fingers.get(e.pointerId), [x, y] = spot(e);
    if (!f) { if (e.pointerType === "touch" || move) return; if (!tree) return light(e.target.closest(".tag")?.dataset.open || under(x, y)); if (!goal) look(nodeAt(x, y, 4)); return; }
    if (fingers.size === 2) { const far = () => { const [a, b] = [...fingers.values()]; return [Math.hypot(a[0] - b[0], a[1] - b[1]), (a[0] + b[0]) / 2, (a[1] + b[1]) / 2]; }, was = far(); fingers.set(e.pointerId, [e.clientX, e.clientY]); const now = far(), r = stage.getBoundingClientRect(); if (was[0] > 10 && pinch) squeeze(now[0] / was[0], now[1] - r.left, now[2] - r.top); return; }
    const dx = e.clientX - f[0], dy = e.clientY - f[1]; if (!dragged && Math.hypot(dx, dy) < 7) return; if (!dragged) { dragged = true; try { stage.setPointerCapture(e.pointerId); } catch {} } fingers.set(e.pointerId, [e.clientX, e.clientY]); if (!tree || move || pinch) return; hide(); seen = null; moved = true; stage.classList.add("grabbing"); put({ ...view, x: view.x + dx, y: view.y + dy }); redraw(); });
  const lift = e => { fingers.delete(e.pointerId); if (fingers.size) return; stage.classList.remove("grabbing"); if (pinch) { const p = pinch; pinch = null; push = 0; if (!p.done && (!tree || p.size <= base)) whole(); } };
  stage.addEventListener("pointercancel", lift); stage.addEventListener("pointerleave", e => { if (fingers.size || !G) return; if (!tree) light(null); else look(null); });
  stage.addEventListener("pointerup", e => { const was = fingers.has(e.pointerId), squeezed = !!pinch; lift(e); if (!was || dragged || squeezed || move) return; const [x, y] = spot(e); if (!tree) { const t = under(x, y); if (t) enter(t); return; }
    if (side.classList.contains("up")) return sheetUp(false); const touch = e.pointerType !== "mouse" || phone(), id = nodeAt(x, y, touch ? 16 : 4);
    if (!touch) { const n = id && numberOf(id); if (n) press(n); if (id) card(id); return; }
    const again = held === id; hide(); seen = null; if (id && !again) { held = id; card(id); redraw(); } });
  stage.addEventListener("wheel", turn, { passive: false });
  const sheetUp = on => { side.classList.toggle("up", on); q(".grip").setAttribute("aria-label", on ? "Show less of the list" : "Show more of the list"); hide(); };
  let pull = null; for (const part of [q(".grip"), q(".plan .top")]) { part.addEventListener("pointerdown", e => { if (phone()) { pull = e.clientY; try { part.setPointerCapture(e.pointerId); } catch {} } }); part.addEventListener("pointerup", e => { if (pull == null) return; const d = e.clientY - pull, up = side.classList.contains("up"); pull = null; sheetUp(Math.abs(d) < 8 ? !up : d < 0); }); part.addEventListener("pointercancel", () => pull = null); }
  q(".grip").addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); sheetUp(!side.classList.contains("up")); } });
  el.addEventListener("click", e => { const b = e.target.closest("button"); if (!b || !G) return; const d = b.dataset;
    if (d.open) enter(d.open); else if (d.farm) { const f = farmOf(d.farm); if (f !== farm || tree && !planOf(tree)) open(tree && (planOf(tree, f) && tree === CORE ? CORE : league(f) || f.trees[0].tree), f); } else if ("all" in d) open(null); else if (d.tree) open(d.tree); else if (d.step) { hide(); set(taken(tree) + +d.step); } else if (d.take) { const n = +d.take; hide(); press(n); } else if (d.to) press(+d.to, "list"); });
  const fromList = e => { if (phone() || !tree) return; const r = e.target.closest?.("[data-node]"); look(r ? r.dataset.node : null, true); }; list.addEventListener("pointerover", e => e.pointerType !== "touch" && fromList(e)); list.addEventListener("pointerleave", () => phone() || look(null)); list.addEventListener("focusin", e => e.target.matches(":focus-visible") && fromList(e)); list.addEventListener("focusout", () => phone() || look(null));
  document.addEventListener("keydown", e => { if (e.key !== "Escape" || el.hidden || !G || document.querySelector("dialog[open]")) return; if (held) hide(); else if (side.classList.contains("up")) sheetUp(false); else if (tree) open(null); });

  // --- opening ---
  function colours() { const probe = document.createElement("i"), css = getComputedStyle(el); el.append(probe); for (const [k, v] of Object.entries({ gold: "--gold", wire: "--field", panel: "--panel", ink: "--ink", dim: "--dim", go: "--go", dark: "--go-ink" })) { probe.style.color = `var(${v})`; colour[k] = getComputedStyle(probe).color; } probe.remove(); colour.font = css.fontFamily; }
  function measure() { const w = stage.clientWidth, h = stage.clientHeight, d = Math.min(3, devicePixelRatio || 1); if (!w || !h || w === W && h === H && d === D) return false; const was = phone(); W = w; H = h; D = d; canvas.width = Math.round(w * d); canvas.height = Math.round(h * d); if (tree && was !== phone()) { drawPlan(); mark(); } return true; }
  const middle = () => { const [x, y, w, h] = room(); return [x + w / 2, y + h / 2]; };
  function resized() { if (!G || el.hidden || !stage.clientWidth || stage.clientWidth === W && stage.clientHeight === H && Math.min(3, devicePixelRatio || 1) === D) return; const old = base, now = W && middle(); measure(); for (const t in tags) tags[t].half = 0; const to = fit(); hide(); seen = null; goal = move = null; if (moved && tree && now) { const [x, y, w, h] = room(), k = view.k * base / old; put({ k, x: x + w / 2 - (now[0] - view.x) / view.k * k, y: y + h / 2 - (now[1] - view.y) / view.k * k }); } else view = to; tick(last = performance.now()); } // drawn at once: an emptied canvas would flash
  new ResizeObserver(resized).observe(stage);
  function route(parts) { wanted = parts || []; ctx.title("Atlas"); if (!G) { load(); return; }
    const f = farmOf(wanted[0]) || farmOf(mine.farm) || G.farms[0], t = wanted[1] ? Object.keys(G.trees).find(t => slug(t) === wanted[1]) || null : null, first = !placed, change = f !== farm || t !== tree; if (f.id !== mine.farm) { mine.farm = f.id; save(); }
    measure(); if (first || change) { const other = t !== tree || first; farm = f; tree = t; hide(); seen = null; over = null; light(null); stage.classList.remove("hand"); el.classList.toggle("in", !!tree); drawTools(); drawAbout(); if (tree) drawPlan(); mark(); if (tree) follow(); if (!W) return; if (other) moved = false; if (other || !moved) { fly(fit()); placed = true; } } redraw(); }
  async function load() { if (asked) return; asked = true; lost = false; say(); try { const [d, at, image] = await Promise.all([ask("atlas.json").then(r => r.json()), ask("icons.json").then(r => r.json()), picture("icons.webp"), document.fonts?.ready]); icons = at; sheet = image; ready(d); } catch (e) { console.warn("atlas", e); asked = false; lost = true; } say(); if (G) { if (!el.hidden) route(wanted); else farm = farmOf(mine.farm) || G.farms[0]; paintings(); } }
  function ready(d) { const span = ids => { const v = ids.map(id => d.nodes[id]), xs = v.map(n => n.x), ys = v.map(n => n.y); return [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)]; }; for (const t in d.trees) d.trees[t].box = span(Object.keys(d.nodes).filter(id => d.nodes[id].t === t)); d.box = span(Object.keys(d.nodes));
    G = d; colours(); for (const t in d.trees) { const b = document.createElement("button"); b.className = "tag"; b.dataset.open = t; stage.append(tags[t] = b); paint[t] = { a: 0, image: null }; } }
  // The paintings behind the trees come after the trees themselves, the farm's own first.
  async function paintings() { const own = farm.trees.map(p => p.tree); for (const t of Object.keys(G.trees).sort((a, b) => own.includes(b) - own.includes(a))) { try { paint[t].image = await picture(`bg-${t.toLowerCase()}.webp`); redraw(); } catch (e) { console.warn("atlas", t, e); } } }
  function say() { wait.hidden = !!G; if (G) return; wait.innerHTML = lost ? `<div><h2>The atlas isn’t here yet</h2><p>This copy of the app has no atlas data. An agent can make it: <code>python tools/atlas_trees.py page</code> and <code>art</code>, then publish the app again.</p><button data-again>Try again</button></div>` : ctx.waiting?.() ?? `<p>Loading the atlas…</p>`; wait.querySelector("[data-again]")?.addEventListener("click", load); }
  restore();
  return { full: true, up: () => null, route,
    search: () => (G?.farms || []).flatMap(f => f.trees.map(p => ({ title: `${f.short}: ${p.tree === CORE ? "main atlas tree" : "atlas tree"}`, sub: f.why, parts: ["atlas", f.id, slug(p.tree)] }))) };
} };
}
