/* The Wombgifts tab: Views.wombgifts. The whole Genesis Tree, what every node adds, and what the gifts are worth with the points taken.
   It holds no data. app/wombgifts/ in the private folder has the toolkit's wombgift tables, pictures and prices, written by tools/wombgifts.py. Where a node
   is drawn is in womb-map.js, the sums are in womb-engine.js.
   The owner's own builds, points and prices are one document in the store: prefs/womb = { trees, builds, prices, at }. */
{
const W = window.WombEngine, M = window.WombMap, AT = "app/wombgifts/", esc = t => String(t ?? "").replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const TREES = ["Currency", "Amulets", "Rings", "Belts"], GIFT = { Currency: "Lavish", Amulets: "Ornate", Rings: "Signet", Belts: "Banded" }, SLUG = t => GIFT[t].toLowerCase(), OF = s => TREES.find(t => SLUG(t) === s);
const SIDE = { Currency: "right", Rings: "right", Amulets: "left", Belts: "left" }, PIC = { Currency: "cur", Amulets: "eq", Rings: "mis", Belts: "uni" }, TINT = { Currency: "#8a5cf0", Amulets: "#5aa2f0", Rings: "#e05ab4", Belts: "#f09a4a" };
const LABEL = { Currency: [-1500, -230], Amulets: [2350, -270], Rings: [-1750, 4180], Belts: [2650, 4140] }, R = [70, 112]; // where each tree's worth stands, and how big nodes are
const NS = "http://www.w3.org/2000/svg", keep = { get() { try { return JSON.parse(localStorage.getItem("app-womb")); } catch { return null; } }, set(v) { try { localStorage.setItem("app-womb", JSON.stringify(v)); } catch {} } };
const one = x => { const a = Math.abs(x); return a >= 100 ? x.toFixed(0) : a >= .95 ? x.toFixed(1) : x.toFixed(2); }, ch = x => (x < 0 ? "−" : "") + one(Math.abs(x)) + "c", sign = x => (x >= 0 ? "+" : "−") + one(Math.abs(x)) + "c";
const often = n => n >= .095 ? n.toFixed(n < .995 ? 2 : 1) : `1 in ${Math.round(1 / n).toLocaleString("en")}`, points = n => `${n} point${n === 1 ? "" : "s"}`;

// The last tree, pictures and prices, kept on this device so that the next visit shows them at once. Without room or permission for it the tab only loads slower.
const LOOK = 1; // one higher when prepare() makes other pictures
const shelf = { open: () => shelf.db ||= new Promise((ok, no) => { const r = indexedDB.open("app-womb", 1); r.onupgradeneeded = () => r.result.createObjectStore("kept"); r.onsuccess = () => ok(r.result); r.onerror = no; setTimeout(no, 1500); }),
  async get() { try { const s = (await shelf.open()).transaction("kept").objectStore("kept"), o = {}; await Promise.all(["game", "art", "prices"].map(k => new Promise((ok, no) => { const r = s.get(k); r.onsuccess = () => ok(o[k] = r.result); r.onerror = no; }))); return o; } catch { return {}; } },
  async set(k, v) { try { (await shelf.open()).transaction("kept", "readwrite").objectStore("kept").put(v, k); } catch {} } };

Views.wombgifts = { mount(el, ctx) {
  let game = null, art = {}, file = null, E = null, P = null, C = 1, asked = false, lost = null, tree = null, over = null, focus = null, menu = false, drops = false, typing = null, pinned = null; // pinned: the node whose options are open
  let view = { x: 0, y: 0, k: .1 }, base = .1, moved = false, wide = innerWidth, db = null, naming = false;
  const blank = t => ({ ids: [], level: E?.levels[0], pick: {}, from: null }), undo = [];
  const mine = { trees: {}, builds: [], prices: {}, at: "", ...keep.get() };
  const st = t => mine.trees[t] ||= blank(t), q = s => el.querySelector(s), phone = () => wide < 860;
  const found = id => game?.builds.find(b => b.id === id) || mine.builds.find(b => b.id === id), same = (a, b) => a.length === b.length && a.every(x => b.includes(x));
  const ours = t => game.builds.filter(b => b.tree === t && b.ids.every(g => game.nodes[g])); // a patch can take nodes away
  const picks = (t, s) => { const p = E.best(t, s.ids, s.level, P, s.pick || {}); return s.ids.filter(g => E.opts[g]).sort().map(g => g + p[g]).join(); }; // the options as they count, chosen or best
  const edited = t => { const s = st(t), b = found(s.from); return b ? !same(b.ids, s.ids) || b.level !== s.level || picks(t, b) !== picks(t, s) : s.ids.length > 0; };
  const called = t => found(st(t).from)?.name || (st(t).ids.length ? "Your own points" : "Empty tree");

  // --- what is kept ---
  let saving = null, dirty = false;
  function save() { mine.at = new Date().toISOString(); keep.set(mine); dirty = true; clearTimeout(saving); saving = setTimeout(async () => { try { const d = await db; if (d) await d.doc("prefs/womb").set(JSON.parse(JSON.stringify(mine))); dirty = false; } catch { ctx.toast("That isn’t saved online. It is kept on this device."); } }, 700); }
  async function restore() { db = ctx.db; try { const s = await (await db)?.doc("prefs/womb").get(), d = s?.exists ? s.data() : null; if (d && !dirty && d.at > (mine.at || "")) { Object.assign(mine, structuredClone(d)); keep.set(mine); if (E) { price(); draw(); } } } catch {} }

  // --- the sums ---
  function price() { if (game) for (const b of [...Object.values(mine.trees), ...mine.builds]) b.ids = b.ids.filter(g => game.nodes[g]); P = W.priced(file || { items: {} }, mine.prices); if (!P["Chaos Orb"]) P["Chaos Orb"] = 1; C = P["Chaos Orb"]; memo.clear(); }
  const memo = new Map(), once = (k, f) => { if (!memo.has(k)) { if (memo.size > 400) memo.clear(); memo.set(k, f()); } return memo.get(k); };
  const key = (t, s) => t + s.level + s.ids.join() + JSON.stringify(s.pick);
  const sums = (t, s = st(t)) => once("s" + key(t, s), () => W.sums(E, P, t, s.ids, s.level, s.pick));
  const values = t => once("v" + key(t, st(t)), () => E.values(t, st(t).ids, st(t).level, P, st(t).pick));
  const left = t => E.points[t] - st(t).ids.length;

  // --- changing points ---
  const snap = t => JSON.stringify([t, mine.trees[t]]);
  function change(t, f) { undo.push(snap(t)); if (undo.length > 60) undo.shift(); f(st(t)); save(); draw(); }
  function back() { const u = undo.pop(); if (!u) return; const [t, s] = JSON.parse(u); mine.trees[t] = s; save(); if (tree && tree !== t) ctx.go("wombgifts", SLUG(t)); draw(); }
  function press(t, g) { const s = st(t);
    if (s.ids.includes(g)) { const stay = E.linked(t, s.ids.filter(x => x !== g)), gone = s.ids.length - stay.length - 1; change(t, s => { s.ids = stay; for (const k in s.pick) if (!stay.includes(k)) delete s.pick[k]; }); if (gone) ctx.toast(`${points(gone)} behind it came off too.`, back); return; }
    const way = E.route(t, s.ids, g); if (!way.length) return; if (way.length > left(t)) return ctx.toast(left(t) ? `That takes ${points(way.length)} and you have ${left(t)} left.` : "No points left. Take one off first.");
    change(t, s => { s.ids = [...s.ids, ...way]; }); if (way.length > 1) ctx.toast(`Took ${points(way.length)} to get there.`, back); }
  const use = (t, b) => change(t, s => Object.assign(s, { ids: [...b.ids], level: b.level, pick: { ...b.pick }, from: b.id }));

  // --- drawing: the frame ---
  el.innerHTML = `<div class="stage"><div class="world"></div><div class="tags"></div></div><div class="tools"></div><div class="tip" hidden></div><aside class="drops pane"></aside><section class="bar pane" aria-live="polite"></section><div class="menu pane" hidden></div><div class="wait"></div>`;
  const stage = q(".stage"), world = q(".world"), tags = q(".tags"), tools = q(".tools"), tip = q(".tip"), side = q(".drops"), bar = q(".bar"), pop = q(".menu"), wait = q(".wait"), at = {}; // at: the drawn parts of each node
  const make = (n, a, to) => { const e = document.createElementNS(NS, n); for (const k in a) e.setAttribute(k, a[k]); to?.append(e); return e; };
  // The pictures as the tab shows them, made once from the game's art. Ready pictures, not filters or fades: those are redrawn with every hover, and shift.
  const cloth = (w, h) => { const c = document.createElement("canvas"); c.width = w; c.height = h; return c.getContext("2d"); }, picture = async src => { const i = new Image(); i.src = src; await i.decode(); const x = cloth(i.naturalWidth, i.naturalHeight); x.drawImage(i, 0, 0); return x; };
  const paint = (x, f) => { const { width: w, height: h } = x.canvas, d = x.getImageData(0, 0, w, h), p = d.data, y = cloth(w, h); for (let n = 0; n < p.length; n += 4) [p[n], p[n + 1], p[n + 2]] = f((.3 * p[n] + .59 * p[n + 1] + .11 * p[n + 2]), p[n], p[n + 1], p[n + 2]); y.putImageData(d, 0, 0); return y; };
  const solid = (x, over = 60) => { const { width: w, height: h } = x.canvas, p = x.getImageData(0, 0, w, h).data; return (a, b) => a >= 0 && b >= 0 && a < w && b < h && p[(b * w + a) * 4 + 3] > over; };
  const hole = x => { const { width: w, height: h } = x.canvas, on = solid(x, 128), m = w >> 1, k = h >> 1, go = (a, b) => { let i = m, j = k; while (i > 0 && j > 0 && i < w && j < h && !on(i, j)) { i += a; j += b; } return a ? i : j; }; const l = go(-1, 0), r = go(1, 0); return [(l + r) / 2, (go(0, -1) + go(0, 1)) / 2, (r - l) / 2]; }; // the middle and radius of a frame's opening: the client's frames don't have it in the middle of the picture
  const GLOW = 1.5, NEST = [57, 98, 53, 55]; // how much wider a glowing frame's picture is, and the square the client leaves open in the nest for the gift
  // what stands in for a picture that this copy doesn't have, or that isn't read yet
  const plain = (t, big) => { const x = cloth(96, 96); x.fillStyle = "#1c0f2b"; x.fillRect(0, 0, 96, 96); x.fillStyle = TINT[t]; x.beginPath(); for (let i = 0; i < 8; i++) { const a = i * Math.PI / 4, r = i % 2 ? (big ? 17 : 18) : big ? 35 : 25; x.lineTo(48 + r * Math.sin(a), 48 - r * Math.cos(a)); } x.fill(); return x; };
  const egg = t => { const x = cloth(96, 96); x.fillStyle = TINT[t]; x.beginPath(); x.ellipse(48, 52, 29, 36, 0, 0, 7); x.fill(); return x; };
  const drawnRing = big => { const x = cloth(96, 96); x.strokeStyle = "#7a5b9c"; x.lineWidth = big ? 9 : 7; x.beginPath(); x.arc(48, 48, 34, 0, 7); x.stroke(); return x; };
  async function prepare(a) { const out = {}, get = async k => { try { return a[k] ? await picture(a[k]) : null; } catch { return null; } };
    const round = x => { const { width: w, height: h } = x.canvas, y = cloth(w, h); y.beginPath(); y.arc(w / 2, h / 2, w * .49, 0, 7); y.clip(); y.drawImage(x.canvas, 0, 0); return y; };
    for (const t of TREES) for (const z of ["N", "B"]) { const k = PIC[t] + z, x = round(await get(k) || plain(t, z === "B")); out[k] = x.canvas.toDataURL(); out[k + "grey"] = paint(x, (l, r, g, b) => [l * .8 + r * .12, l * .72 + g * .12, l * .93 + b * .12]).canvas.toDataURL(); }
    for (const z of ["f", "F"]) { const dull = await get(z + "0") || drawnRing(z === "F"), lit = await get(z + "1") || dull, w = dull.canvas.width, [cx, cy, open] = hole(dull);
      const frame = (x, color, blur, times) => { const y = cloth(w * GLOW, w * GLOW), at = [w * GLOW / 2 - cx, w * GLOW / 2 - cy]; if (color) { y.shadowColor = color; y.shadowBlur = w * blur; for (let i = 0; i < times; i++) y.drawImage(x.canvas, ...at); y.shadowColor = "transparent"; y.globalCompositeOperation = "destination-out"; y.beginPath(); y.arc(w * GLOW / 2, w * GLOW / 2, open, 0, 7); y.fill(); y.globalCompositeOperation = "source-over"; } y.drawImage(x.canvas, ...at); return y.canvas.toDataURL(); }, tint = (c, low, k) => paint(lit, l => c.map(v => Math.min(255, v * (low + k * l / 255))));
      out[z] = frame(dull); out[z + "Next"] = frame(lit, "#a06be8", .07, 1); out[z + "On"] = frame(tint([255, 190, 78], .3, 1.4), "#ffb938", .13, 3); out[z + "Seen"] = frame(tint([255, 247, 232], .62, 1.3), "#fff3dc", .15, 3); }
    const nest = await get("slot"); if (nest) { const [x, y, w, h] = NEST, c = nest.canvas, under = cloth(c.width, c.height); under.drawImage(c, x - 3, y + h, w + 6, h, x - 3, y - 2, w + 6, h + 4); under.drawImage(c, 0, 0); const mx = x + w / 2, my = y + h / 2, dark = under.createRadialGradient(mx, my, w * .45, mx, my, w * 1.05); dark.addColorStop(0, "#0b0512f0"); dark.addColorStop(.45, "#0b0512b0"); dark.addColorStop(1, "#0b051200"); under.globalCompositeOperation = "source-atop"; under.fillStyle = dark; under.fillRect(0, 0, c.width, c.height); out.nest = under.canvas.toDataURL(); }
    for (const t of TREES) { const x = await get("g" + GIFT[t]) || egg(t), { width: w, height: h } = x.canvas, on = solid(x); let l = w, r = 0, u = h, d = 0; for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) if (on(i, j)) { l = Math.min(l, i); r = Math.max(r, i); u = Math.min(u, j); d = Math.max(d, j); }
      const y = cloth(w, h); y.drawImage(x.canvas, (w - l - r) / 2, (h - u - d) / 2); out["g" + GIFT[t]] = y.canvas.toDataURL(); }
    return out; }
  const PAD = 520, box = t => { const [a, b, c, d] = M.shapes[t].box; return [a - PAD, b - PAD, c - a + 2 * PAD, d - b + 2 * PAD]; };
  // Plain pictures, not <use>: for each <use> the browser builds a copy of all it points to, and again on every change.
  const show = (e, k) => { if (e.dataset.k === k) return; e.dataset.k = k; if (art[k]) e.setAttribute("href", art[k]); else e.removeAttribute("href"); }, image = (k, x, y, w, h, to) => { const e = make("image", { x, y, width: w, height: h }, to); show(e, k); return e; };
  function dress(a) { art = a; for (const e of world.querySelectorAll("image")) { const k = e.dataset.k; e.dataset.k = ""; show(e, k); } }
  function build() { world.innerHTML = ""; tags.innerHTML = ""; drawn = 0;
    for (const t of TREES) { const [x, y, w, h] = box(t), s = make("svg", { viewBox: `${x} ${y} ${w} ${h}`, class: "tree", "data-tree": t }, world), N = game.nodes, slot = M.shapes[t].slot, first = N[E.first[t]];
      const glow = make("g", { class: "glow", "aria-hidden": "true" }, s); make("path", { d: M.shapes[t].o, class: "g1" }, glow); make("path", { d: M.shapes[t].o, class: "g2" }, glow); make("path", { d: M.shapes[t].o, class: "g3" }, glow);
      make("path", { d: M.shapes[t].o, class: "hit", tabindex: 0, role: "button", "aria-label": `Open the ${GIFT[t]} tree` }, s);
      image("nest", slot[0] - 460 * .488, slot[1] - 460 * .734, 460, 697, s); // its opening lies on the slot
      const lines = make("g", { class: "lines" }, s); make("line", { x1: first.x, y1: first.y, x2: slot[0], y2: slot[1], class: "root", "data-first": E.first[t] }, lines);
      for (const a in N) for (const b of N[a].l) if (N[a].t === t && a < b) make("line", { x1: N[a].x, y1: N[a].y, x2: N[b].x, y2: N[b].y, "data-a": a, "data-b": b }, lines);
      image("g" + GIFT[t], slot[0] - 125, slot[1] - 125, 250, 250, s);
      const all = make("g", { class: "nodes" }, s), text = make("g", { class: "nums", "aria-hidden": "true" }, s); s.nums = text; s.lines = [...lines.children];
      for (const g in N) { const n = N[g]; if (n.t !== t) continue; const r = R[n.big], f = r * 1.48 * GLOW, k = make("g", { class: "node", "data-g": g, role: "button" }, all);
        make("circle", { cx: n.x, cy: n.y, r, class: "disc" }, k); 
        at[g] = { el: k, pic: image("", n.x - r, n.y - r, 2 * r, 2 * r, k), frame: image("", n.x - f, n.y - f, 2 * f, 2 * f, k) }; }
      s.seen = image("", 0, 0, 0, 0, all); // the one white frame, moved to the node under the pointer
      tags.insertAdjacentHTML("beforeend", `<button class="tag" data-open="${t}"></button>`); }
    tags.querySelectorAll(".tag").forEach(b => at[b.dataset.open] = b); wait.hidden = true; el.classList.add("ready"); }

  // --- where the picture stands ---
  function room() { const w = stage.clientWidth, h = stage.clientHeight; if (phone()) return tree ? [8, 64, w - 16, h - 64 - bar.offsetHeight - 14] : [6, 60, w - 12, h - 60 - bar.offsetHeight - 60];
    const s = tree ? side.offsetWidth + 24 : 0, l = tree && SIDE[tree] === "left"; return [l ? s : 0, tree ? 66 : 12, w - s, h - bar.offsetHeight - (tree ? 96 : 92)]; }
  function fit() { let a = 1e9, b = 1e9, c = -1e9, d = -1e9; for (const t of tree ? [tree] : TREES) { const s = M.shapes[t].box; a = Math.min(a, s[0]); b = Math.min(b, s[1]); c = Math.max(c, s[2]); d = Math.max(d, s[3]); } if (tree) { const i = 190; a += i; b += i; c -= i; d -= i; }
    const [x, y, w, h] = room(), k = Math.min(w / (c - a), h / (d - b)); base = k; return { k, x: Math.round(x + (w - (c - a) * k) / 2 - a * k), y: Math.round(y + (h - (d - b) * k) / 2 - b * k) }; }
  // The trees are laid out at the size they are shown, so they are sharp and no picture is larger than the screen needs; between two sizes they are only scaled. A slow move is laid out at its last size before it starts, so nothing shifts when it ends.
  let drawn = 0; function sharpen() { if (drawn === view.k) return; drawn = view.k; for (const s of world.children) { const b = box(s.dataset.tree); if (!tree || s.dataset.tree === tree || !s.at) s.at = drawn; [s.style.left, s.style.top] = b.map(v => v * drawn + "px"); [s.style.width, s.style.height] = b.slice(2).map(v => v * s.at + "px"); s.style.transform = s.at === drawn ? "" : `scale(${drawn / s.at})`; } // a blurred tree keeps its size and is only stretched
    world.style.transform = `translate(${view.x}px,${view.y}px) scale(1)`; }
  let settle; function place(v, slow) { const from = slow && drawn && new DOMMatrix(getComputedStyle(world).transform), k = from && from.a * drawn; view = v; if (!drawn || slow) sharpen();
    if (from) { stage.classList.remove("slow"); world.style.transform = `translate(${from.e}px,${from.f}px) scale(${k / drawn})`; world.getBoundingClientRect(); } stage.classList.toggle("slow", !!slow); world.style.transform = `translate(${v.x}px,${v.y}px) scale(${v.k / drawn})`; if (!slow) for (const x of world.getAnimations()) x.cancel(); // a move that is still under way would go on
    for (const t of TREES) { const [x, y] = LABEL[t]; at[t].style.transform = `translate(${v.x + x * v.k}px,${v.y + y * v.k}px) translate(-50%,0)`; }
    clearTimeout(settle); shrink(); if (!slow) el.classList.remove("moving"); else { el.classList.add("moving"); settle = setTimeout(() => { el.classList.remove("moving"); stage.classList.remove("slow"); }, matchMedia("(prefers-reduced-motion:reduce)").matches ? 0 : 520); } }
  const reset = slow => { moved = false; goal = null; push = 0; place(fit(), slow); if (!slow) sharpen(); numbers(); };
  const about = (v, k, cx, cy) => { const r = k / v.k; return { k, x: cx - (cx - v.x) * r, y: cy - (cy - v.y) * r }; };
  // The wheel turns in steps: the picture glides to where they lead. A goal is a size round a point, or a whole view.
  let goal = null; function glide(g) { const idle = !goal; goal = { ...g, t: idle ? performance.now() : goal.t }; hide(); if (idle) requestAnimationFrame(step); }
  function step(now) { if (!goal) return; const { to, k, cx, cy } = goal, part = 1 - Math.exp(-Math.min(50, Math.max(1, now - goal.t)) / 70), mix = (a, b) => a + (b - a) * part; goal.t = now;
    if (to ? Math.abs(to.k / view.k - 1) < .001 && Math.hypot(to.x - view.x, to.y - view.y) < .4 : Math.abs(k / view.k - 1) < .002) { goal = null; return place(to || about(view, k, cx, cy)); }
    place(to ? { k: mix(view.k, to.k), x: mix(view.x, to.x), y: mix(view.y, to.y) } : about(view, view.k * (k / view.k) ** part, cx, cy)); requestAnimationFrame(step); }
  const whole = () => { const was = moved; moved = false; glide({ to: fit() }); if (was) drawTools(); }, loose = () => { if (!moved) { moved = true; drawTools(); } };

  // The end of the zoom gives a little under more turning, then lets through: out of a tree to all four, or from there into the one under the pointer. `push` is how hard it was pushed, 1 lets through.
  let push = 0, ease = null, lastTurn = 0, lastSize = 0, since = 0, shut = 0; const NEED = 105;
  const bent = (way, cx, cy) => { const f = fit(); return about(f, f.k * Math.exp(way * .16 * (1 - Math.exp(-1.6 * push))), cx, cy); };
  function through(t) { push = 0; goal = null; shut = performance.now() + 700; light(null); ctx.go("wombgifts", ...(t ? [SLUG(t)] : [])); }
  function turn(e) { e.preventDefault(); if (!E || !P) return; const now = performance.now(), d = e.deltaY * (e.deltaMode ? 33 : 1) * (e.ctrlKey ? 6 : 1), b = stage.getBoundingClientRect(), cx = e.clientX - b.left, cy = e.clientY - b.top; const gap = now - lastTurn, fresh = gap > 140, fading = Math.abs(d) < lastSize && Math.abs(d) < 20; lastTurn = now; lastSize = Math.abs(d); if (!d || now < shut) return;
    const end = tree ? d > 0 && (goal?.k || goal?.to?.k || view.k) <= base * 1.001 : d < 0, t = tree ? null : under(e) || e.target.closest?.(".tag")?.dataset.open;
    if (!end) { since = 0; if (push) { push = 0; whole(); } if (!tree) return; const k = Math.min((goal?.k || view.k) * Math.exp(-d * .0016), base * 5); if (k <= base) { since = now; return whole(); } loose(); return glide({ k, cx, cy }); }
    if (!tree && !t) return; if (tree && !since) since = now; if (tree && moved) whole();
    // a turn that is still running on from before the end doesn't count at first, so nobody falls out by scrolling fast
    if (tree && !fresh && !push && now - since < 250) return; if (!fresh && fading) return; // a touchpad running out
    push += Math.min(Math.abs(d), 50, fresh ? 50 : gap * .6) / NEED; if (push >= 1) return through(t); glide({ to: bent(tree ? -1 : 1, cx, cy) }); clearTimeout(ease); ease = setTimeout(() => { if (push) { push = 0; whole(); } }, 420); }

  // Two fingers do the same. `size` is where they lead without an end in the way.
  let pinch = null; function squeeze(f, cx, cy, t) { if (pinch.done) return; goal = null; hide(); pinch.size *= f; const low = pinch.size / base;
    if (tree && low >= 1) { push = 0; loose(); return place(about(view, Math.min(pinch.size, base * 5), cx, cy)); }
    if (tree ? pinch.from > base * 1.05 && low > .62 : low <= 1 || !pinch.tree) { push = 0; if (tree) place(bent(-1, cx, cy)); return; }
    push = Math.abs(Math.log(low)) / .24; if (push >= 1) { pinch.done = true; return through(tree ? null : pinch.tree); } place(bent(tree ? -1 : 1, cx, cy)); }

  // --- the numbers beside the nodes: plain, one per node that changes the worth. "› 3.3": nothing itself, but the way to 3.3 ---
  // Every node has one place for its number, whatever the number says, chosen once for a screen size. It hangs on its node, so it moves with it and never changes sides. Zoomed in it grows less than the node, so it stays a label.
  const places = {}; function spots(t) { const full = (phone() ? 11 : 14) / base, old = places[t]; if (old && Math.abs(old.full / full - 1) < .15) return old;
    const N = game.nodes, own = Object.keys(N).filter(g => N[g].t === t), [sx, sy] = M.shapes[t].slot, lo = M.shapes[t].box[0] + 190 - 6 / base, hi = M.shapes[t].box[2] - 190 + 6 / base, size = g => R[N[g].big] * 1.3, at = {}, over = (a, b) => a[0] < b[0] + b[2] && a[0] + a[2] > b[0] && a[1] < b[1] + b[3] && a[1] + a[3] > b[1];
    const lines = own.flatMap(g => N[g].l.filter(b => N[b] && g < b).flatMap(b => Array.from({ length: 13 }, (_, k) => [g + b, N[g].x + (N[b].x - N[g].x) * k / 12, N[g].y + (N[b].y - N[g].y) * k / 12])));
    for (const part of [1, .8, .6]) { const fs = full * part, w = fs * 2.3, h = fs * .95, taken = Object.values(at).map(o => o.b); // a node without room for a full number gets a smaller one
      const options = g => { const { x, y } = N[g], r = size(g), a = fs * .1, d = r * .74; return [["middle", x, y + r + a, 0], ["start", x + r + a, y - h / 2, .5], ["end", x - r - a, y - h / 2, .5], ["middle", x, y - r - h - a, 1], ["start", x + d, y + d * .8, 0], ["end", x - d, y + d * .8, 0], ["start", x + d, y - d * .8 - h, 1], ["end", x - d, y - d * .8 - h, 1]]
        .map(([anchor, x, y, hang], i) => ({ anchor, x, y: y + h * hang, down: fs * .78 - h * hang, fs, i, b: [anchor === "middle" ? x - w / 2 : anchor === "end" ? x - w : x, y, w, h] }))
        .filter(({ b }) => b[0] > lo && b[0] + w < hi && !over(b, [sx - 200, sy - 180, 400, 520]) && !taken.some(o => over(o, b)) && !own.some(o => { if (o === g) return false; const n = N[o], r = size(o), dx = Math.max(b[0] - n.x, 0, n.x - b[0] - w), dy = Math.max(b[1] - n.y, 0, n.y - b[1] - h); return dx * dx + dy * dy < r * r; }))
        .map(o => ({ ...o, cost: (o.i && 1 + o.i * .2) + .5 * new Set(lines.filter(([, x, y]) => x > o.b[0] && x < o.b[0] + w && y > o.b[1] && y < o.b[1] + h).map(l => l[0])).size })); };
      const wait = own.filter(g => !at[g]).map(g => [g, options(g)]);
      while (wait.length) { wait.sort((a, b) => a[1].length - b[1].length); const [g, l] = wait.shift(); if (!l.length) continue; const cost = o => o.cost + wait.filter(([, l]) => l.length < 3 && l.some(x => over(x.b, o.b))).length; const best = l.map(o => [cost(o), o]).reduce((a, b) => b[0] < a[0] ? b : a)[1]; at[g] = best; for (const x of wait) x[1] = x[1].filter(y => !over(y.b, best.b)); } }
    for (const g in at) { const o = at[g]; o.y = Math.round((o.y + o.down) * base) / base - o.down; } // on a whole pixel, so the figures are sharp
    return places[t] = { full, at }; }
  function shrink() { const z = view.k / base, f = z > 1 && tree ? z ** -.6 : 1, s = tree && world.querySelector(`[data-tree=${tree}]`); if (s?.texts && s.f !== f) { s.f = f; for (const g in s.texts) hang(s.texts[g], f); } }
  const hang = (e, f) => e.setAttribute("transform", `translate(${e.o.x} ${e.o.y}) scale(${f})`);
  function numbers() { if (!tree || !P) return; const s = world.querySelector(`[data-tree=${tree}]`), V = values(tree), { at: put } = spots(tree), free = left(tree) > 0; s.texts ||= {};
    for (const g in V) { const v = V[g], lead = !v.on && v.far === 1 && free && Math.abs(v.add / C) < .05 && v.opens / C >= .05, says = put[g] && (lead || Math.abs(v.add / C) >= .05); let e = s.texts[g]; if (!says) { if (e) e.textContent = ""; continue; }
      e ||= s.texts[g] = make("text", { "data-for": g }, s.nums); const o = put[g]; if (e.o !== o) { e.o = o; for (const [k, x] of [["y", o.down], ["font-size", o.fs], ["stroke-width", o.fs * .26], ["text-anchor", o.anchor]]) e.setAttribute(k, x); hang(e, s.f || 1); }
      const t = lead ? "› " + (v.opens / C).toFixed(1) : (v.add < 0 ? "−" : "") + Math.abs(v.add / C).toFixed(1), c = lead ? "opens" : `${v.on ? "on" : v.far === 1 && free ? "next" : "far"}${v.add < 0 ? " bad" : ""}`; if (e.textContent !== t) e.textContent = t; if (e.getAttribute("class") !== c) e.setAttribute("class", c); } }

  // --- the parts that change with the points ---
  function marks(t) { const s = st(t), on = new Set(s.ids), svg = world.querySelector(`[data-tree=${t}]`), next = new Set(on.size ? s.ids.flatMap(g => E.near[g] || []) : [E.first[t]]), open = t === tree;
    for (const l of svg.lines) l.classList.toggle("on", l.dataset.first ? on.has(l.dataset.first) : on.has(l.dataset.a) && on.has(l.dataset.b));
    for (const g in game.nodes) { const n = game.nodes[g]; if (n.t !== t) continue; const a = on.has(g), k = at[g].el; k.classList.toggle("on", a); k.classList.toggle("next", !a && next.has(g) && left(t) > 0); show(at[g].frame, `${n.big ? "F" : "f"}${a ? "On" : open && k.classList.contains("next") ? "Next" : ""}`); show(at[g].pic, `${PIC[t]}${n.big ? "B" : "N"}${a ? "" : "grey"}`);
      if (open) { k.setAttribute("tabindex", a || next.has(g) ? 0 : -1); k.setAttribute("aria-pressed", a); k.setAttribute("aria-label", `${n.n}, ${sign(values(t)[g].add / C)} a gift`); } else k.removeAttribute("tabindex"); }
    svg.classList.toggle("open", open); svg.classList.toggle("dim", !!tree && !open); svg.querySelector(".hit").setAttribute("tabindex", tree ? -1 : 0); }
  function tag(t) { const s = sums(t), b = at[t]; b.innerHTML = `<b>${ch(s.worth)}<i> a gift</i></b><span>${GIFT[t]}<i>, ${esc(called(t))}${edited(t) && found(st(t).from) ? ", edited" : ""}</i></span>`; b.setAttribute("aria-label", `${GIFT[t]}: ${ch(s.worth)} a gift. Open the tree`); }
  const stale = () => file?.at && Date.now() - Date.parse(file.at) > 864e5, when = iso => new Date(iso).toLocaleString([], { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
  const age = () => file?.at ? `<span class="${stale() ? "old" : ""}">Currency prices from ${esc(when(file.at))}</span>` : `<span class="old">No prices yet. Press a price to type your own.</span>`;
  const evidence = g => g > .5 ? ["Mostly estimated", "odds or prices nobody has logged"] : g > .15 ? ["Partly estimated", `${Math.round(g * 100)}% of the value`] : ["Well backed", "logged gifts and real prices"];

  const told = p => p.from === "yours" ? "Your own price" : `${p.said ? `${p.said[0].toUpperCase()}${p.said.slice(1)}, ${when(p.at)}. ` : p.gear || !("price" in p) ? "No saved listings yet. " : `From the currency exchange, ${file?.at ? when(file.at) : "no date"}. `}Press to type your own.`;

  function drawTools() { const t = tree, n = t && left(t), hang = t && edited(t) && found(st(t).from);
    tools.innerHTML = t ? `<button class="b" data-do="all" aria-label="All trees">‹<span class="wide"> All trees</span></button><button class="b" data-do="menu" aria-expanded="${menu}"><span class="cut">${esc(called(t))}${hang ? ", edited" : ""}</span> ▾</button><span class="b left ${n ? "some" : ""}">${n} left<span class="wide"> of ${E.points[t]}</span></span><button class="b" data-do="undo" ${undo.length ? "" : "disabled"}>Undo</button><button class="b spare" data-do="empty" ${st(t).ids.length ? "" : "disabled"}>Reset</button>${edited(t) ? `<button class="b gold" data-do="save">Save</button>` : ""}`
      : `<button class="b" data-do="menu" aria-expanded="${menu}">Builds ▾</button><button class="b" data-do="undo" ${undo.length ? "" : "disabled"}>Undo</button><span class="hint">${phone() ? "Tap" : "Click"} a tree to plan it.</span>`;
    if (moved && tree) tools.insertAdjacentHTML("beforeend", `<button class="b" data-do="fit">Fit</button>`); }

  const row = (t, b, own) => { const s = sums(t, { ids: b.ids, level: b.level, pick: b.pick || {} }), on = st(t).from === b.id; return `<div class="pick ${on ? "on" : ""}"><button data-use="${esc(b.id)}" data-t="${t}" ${on ? 'aria-current="true"' : ""}><span>${esc(b.name)}<small>${b.about ? esc(b.about) + " " : ""}Level ${b.level} gifts.</small></span><b>${ch(s.worth)}</b></button>${own ? `<button class="x" data-drop="${esc(b.id)}" aria-label="Delete ${esc(b.name)}">×</button>` : ""}</div>`; };
  function drawMenu() { pop.hidden = !menu; if (!menu) return; const list = tree ? [tree] : TREES, by = (a, b) => sums(b.tree, { ids: b.ids, level: b.level, pick: b.pick || {} }).worth - sums(a.tree, { ids: a.ids, level: a.level, pick: a.pick || {} }).worth;
    const own = t => mine.builds.filter(b => b.tree === t), loaded = tree && mine.builds.find(b => b.id === st(tree).from);
    pop.innerHTML = `<div class="scroll">${tree ? "" : `<button class="act" data-do="best">Load the best build for every tree</button>`}${list.map(t => `<h3>${tree ? "Found for you" : GIFT[t]}</h3>${ours(t).sort(by).map(b => row(t, b)).join("")}${own(t).length ? `<h3>Yours${tree ? "" : ", " + GIFT[t]}</h3>${own(t).map(b => row(t, b, true)).join("")}` : ""}`).join("")}</div>
      ${tree ? `<div class="acts">${naming ? `<form><input name="n" maxlength="40" placeholder="Name of your build" aria-label="Name of your build" autocomplete="off" required><button class="b gold">Save</button></form>` : `${loaded && edited(tree) ? `<button class="act" data-do="over">Save changes to “${esc(loaded.name)}”</button>` : ""}<button class="act" data-do="name" ${st(tree).ids.length ? "" : "disabled"}>Save these points as a new build</button><button class="act" data-do="empty">Start from an empty tree</button>`}</div>` : ""}`;
    pop.querySelector("input")?.focus(); }

  const cost = d => d == null ? "Set price" : d / C >= 1 / C && d >= 1 ? `${+d.toPrecision(3)} div` : ch(d / C);
  function drawDrops() { const t = tree; if (!t) return; const s = sums(t), pick = E.best(t, st(t).ids, st(t).level, P, st(t).pick), choice = st(t).ids.filter(g => E.opts[g]), top = side.querySelector(".scroll")?.scrollTop || 0;
    const priced = r => !r.key ? `<span>${r.price == null ? "" : ch(r.price / C)}</span>` : typing === r.key ? `<input data-price="${esc(r.key)}" data-gear="${r.gear ? 1 : ""}" value="" placeholder="5c or 2 div" aria-label="Price of ${esc(r.name)}">` : `<button data-type="${esc(r.key)}" class="${r.from === "yours" || mine.prices.items?.[r.key] != null ? "mine" : ""}" title="${esc(told(r))}">${r.price != null && r.from === "guess" ? "~" : ""}${cost(r.price)}</button>`;
    const rows = s.rows.filter(r => r.n > 1e-6);
    side.innerHTML = `<button class="grab" data-do="drops" aria-expanded="${drops}"><b>What this tree can drop</b></button><div class="scroll"><p>${age()}. ~ marks an estimated chance.</p>
      ${choice.length ? `<div class="choices">${choice.map(g => `<label>${esc(game.nodes[g].n)}<select data-pick="${g}">${E.opts[g].map((o, i) => `<option value="${i}" ${pick[g] === i ? "selected" : ""}>${esc(E.labelOf(o))}</option>`).join("")}</select></label>`).join("")}</div>` : ""}
      <table><thead><tr><th>Item</th><th>A gift</th><th>Price</th><th>Adds</th></tr></thead><tbody>${rows.map(r => `<tr><td>${esc(r.name)}</td><td>${r.src === "guess" ? "~" : ""}${often(r.n)}</td><td>${priced(r)}</td><td><b>${r.price == null ? "?" : ch(r.value / C)}</b></td></tr>`).join("") || `<tr><td colspan="4">Take the first node to see what it drops.</td></tr>`}</tbody>
      ${s.gone.length ? `<tbody class="gone"><tr><th colspan="4">Not with these points</th></tr>${s.gone.map(([n, why]) => `<tr><td><s>${esc(n)}</s></td><td colspan="3">${esc(why)}</td></tr>`).join("")}</tbody>` : ""}</table></div>`;
    if (top) side.querySelector(".scroll").scrollTop = top; side.querySelector("input[data-price]")?.focus(); }

  const bestTree = () => TREES.reduce((a, t) => ((sums(t).profit ?? sums(t).worth) > (sums(a).profit ?? sums(a).worth) ? t : a), TREES[0]);
  function drawBar() { const t = tree || over || bestTree(), s = sums(t), l = st(t).level, gift = W.giftRow(P, t, l), k = `${t} ${gift?.level ?? E.levels[0]}`, [e1, e2] = evidence(s.guessed);
    const paid = typing === k ? `<input data-gift="${k}" placeholder="2c" aria-label="Price of a ${GIFT[t]} Wombgift">` : `<button data-type="${k}" title="${esc(told(gift || {}))}" class="${gift?.from === "yours" ? "mine" : ""}">${s.cost == null ? "Set price" : ch(s.cost)}</button>`;
    const chosen = phone() && tree && focus && game.nodes[focus]?.t === tree ? card(focus) : "";
    bar.innerHTML = `${chosen ? `<div class="chosen">${chosen}</div>` : ""}<div class="big"><b>${ch(s.worth)}</b><span>${tree ? "expected a gift" : `${GIFT[t]}, ${over ? "expected a gift" : phone() ? "best now" : "your best tree now"}`}</span></div><div class="cost"><b>${paid}</b><span>${phone() ? "gift" : GIFT[t] + " gift"} costs</span></div><div><b class="${s.profit < 0 ? "bad" : ""}">${s.profit == null ? "?" : sign(s.profit)}</b><span>profit a gift</span></div><div class="blood"><b>${s.blood.toFixed(0)}</b><span>Hiveblood a gift</span></div><div><b class="${s.perBlood < 0 ? "bad" : ""}">${sign(s.perBlood)}</b><span>per 1,000 ${phone() ? "blood" : "Hiveblood"}</span></div><div><b class="${s.back < 0 ? "bad" : ""}">${s.back == null ? "?" : (s.back < 0 ? "−" : "") + Math.abs(Math.round(s.back * 100)).toLocaleString("en") + "%"}</b><span>return on cost</span></div>
      <div class="level"><select data-level="${t}" aria-label="Level of the ${GIFT[t]} gift">${E.levels.map(x => `<option ${x === l ? "selected" : ""}>${x}</option>`).join("")}</select><span>gift level</span></div><div class="proof"><b>${e1}</b><span>${s.unpriced ? `${s.unpriced} item${s.unpriced === 1 ? " has" : "s have"} no price` : e2}</span></div>`;
    bar.querySelector("input")?.focus(); }

  // --- one node, told in full ---
  // The tooltip is the node's name and the game's own text, nothing else. The box of a clicked node with options lists them and what each adds. On a phone the card has the buttons too, and the value of a node that has no room for it on the tree.
  function card(g) { const n = game.nodes[g], v = values(tree)[g], opt = E.opts[g], free = left(tree), touch = phone(), held = pinned === g, lines = opt && (held || touch) ? E.says(g).slice(0, 1) : E.says(g), c = v.add / C, bare = touch && !places[tree]?.at[g] && Math.abs(c) >= .05;
    const act = v.on ? "Remove" : v.far <= free ? (v.far > 1 ? `Take ${v.far} points` : "Take point") : `Needs ${points(v.far)}`;
    return `<h3>${esc(n.n)}${bare ? ` <b class="${c < 0 ? "bad" : "good"}">${ch(c)}</b>` : ""}</h3>${lines.map(x => `<p>${esc(x)}</p>`).join("")}${opt && (held || touch) ? chooser(g) : ""}${touch ? `<button class="b gold" data-take="${g}" ${!v.on && v.far > free ? "disabled" : ""}>${act}</button>` : held ? `<button class="b" data-take="${g}">Remove point</button>` : ""}`; }
  // What each option of a node is worth to the gift: with the node taken and that option, against the gift without the node.
  function optionsOf(g) { const s = st(tree), without = s.ids.filter(x => x !== g), ids = s.ids.includes(g) ? s.ids : [...s.ids, g], pick = E.best(tree, ids, s.level, P, s.pick), bare = sums(tree, { ids: without, level: s.level, pick }), had = new Set(bare.rows.map(r => r.name));
    return { now: s.ids.includes(g) ? pick[g] : -1, list: E.opts[g].map((o, i) => { const w = sums(tree, { ids, level: s.level, pick: { ...pick, [g]: i } }), none = w.rows.some(r => r.price == null && r.key && !had.has(r.name)); return { name: E.labelOf(o), add: w.worth - bare.worth, none }; }) }; }
  const chooser = g => { const { now, list } = optionsOf(g); return `<div class="opts" role="group" aria-label="Options">${list.map((o, i) => `<button data-opt="${i}" data-g="${g}" aria-pressed="${i === now}"><span>${esc(o.name.replace(/^(No|Always|Crafted) (.)/, (_, a, b) => b.toUpperCase()))}</span><b class="${o.add <= -.005 ? "bad" : ""}">${o.none ? "no price" : Math.abs(o.add) < .005 ? "0c" : sign(o.add)}</b></button>`).join("")}</div>`; };
  function option(g, i) { const s = st(tree), way = s.ids.includes(g) ? [] : E.route(tree, s.ids, g); if (way.length > left(tree)) return ctx.toast(left(tree) ? `That takes ${points(way.length)} and you have ${left(tree)} left.` : "No points left. Take one off first."); change(tree, s => { s.ids = [...s.ids, ...way]; s.pick = { ...s.pick, [g]: i }; }); }
  const hide = () => { tip.hidden = true; pinned = null; tip.classList.remove("held"); };
  function showTip(g) { if (pinned) g = pinned; tip.classList.toggle("held", !!pinned); if (!g || phone() || !tree || el.classList.contains("moving")) { tip.hidden = true; return; } const n = game.nodes[g], r = R[n.big] * 1.5 * view.k, x = view.x + n.x * view.k, y = view.y + n.y * view.k; tip.innerHTML = card(g); tip.hidden = false;
    const w = tip.offsetWidth, h = tip.offsetHeight, W0 = stage.clientWidth, H = stage.clientHeight - bar.offsetHeight - 24, fitR = x + r + 10 + w < W0 - 8; tip.style.left = (fitR ? x + r + 10 : Math.max(8, x - r - 10 - w)) + "px"; tip.style.top = Math.max(8, Math.min(y - h / 2, H - h)) + "px"; }
  let ringed = null; const ring = g => { if (ringed) ringed.setAttribute("width", 0); ringed = null; if (!g || !tree) return; const n = game.nodes[g], f = R[n.big] * 1.48 * GLOW; ringed = world.querySelector(`[data-tree=${n.t}]`).seen; show(ringed, n.big ? "FSeen" : "fSeen"); for (const [k, v] of [["x", n.x - f], ["y", n.y - f], ["width", 2 * f], ["height", 2 * f]]) ringed.setAttribute(k, v); };

  function draw() { if (!E || !P) return; el.classList.toggle("in", !!tree); el.dataset.side = tree ? SIDE[tree] : ""; el.classList.toggle("sheet", drops);
    for (const t of TREES) { marks(t); tag(t); } drawTools(); drawMenu(); drawDrops(); drawBar(); if (!el.classList.contains("moving")) numbers(); if (pinned && !st(tree)?.ids.includes(pinned)) hide(); if ((pinned || focus) && !phone()) showTip(focus); ring(pinned || focus); }
  const light = t => { if (over === t) return; over = t; for (const s of world.children) s.classList.toggle("lit", s.dataset.tree === t); for (const x of TREES) at[x].classList.toggle("lit", x === t); if (!tree && P) drawBar(); };

  // --- pressing, dragging, pinching ---
  // A click on a node with options takes it if it wasn't, and opens them; the point comes off with the button there.
  function choose(g) { if (!E.opts[g]) return press(tree, g); if (!st(tree).ids.includes(g)) press(tree, g); if (st(tree).ids.includes(g)) { pinned = g; ring(g); showTip(g); } }
  const nearest = e => { if (!tree) return null; const b = stage.getBoundingClientRect(), x = (e.clientX - b.left - view.x) / view.k, y = (e.clientY - b.top - view.y) / view.k, slack = (e.pointerType === "touch" ? 20 : 4) / view.k; let hit = null, near = 1e9; for (const g in game.nodes) { const n = game.nodes[g]; if (n.t !== tree) continue; const d = Math.hypot(n.x - x, n.y - y) - R[n.big] * 1.25; if (d < slack && d < near) { near = d; hit = g; } } return hit; };
  const under = e => e.target.closest?.(".hit")?.parentNode.dataset.tree || null, fingers = new Map(); let from = null, dragged = false;
  stage.addEventListener("pointerdown", e => { if (e.target.closest(".tag")) return; fingers.set(e.pointerId, [e.clientX, e.clientY]); from = { ...view }; dragged = fingers.size > 1; goal = null; if (fingers.size === 2) { const [a, b] = [...fingers.values()], hit = document.elementFromPoint((a[0] + b[0]) / 2, (a[1] + b[1]) / 2); pinch = { size: view.k, from: view.k, tree: hit?.closest(".hit")?.parentNode.dataset.tree || under(e) }; } });
  stage.addEventListener("pointermove", e => { const f = fingers.get(e.pointerId);
    if (!f) { if (e.pointerType === "touch" || !E) return; if (!tree) return light(under(e) || e.target.closest(".tag")?.dataset.open || null); const g = nearest(e); stage.style.cursor = g ? "pointer" : ""; if (g !== focus) { focus = g; if (!pinned) { ring(g); showTip(g); } } return; }
    if (fingers.size === 2) { const [a, b] = [...fingers.values()], d0 = Math.hypot(a[0] - b[0], a[1] - b[1]); fingers.set(e.pointerId, [e.clientX, e.clientY]); const [c, d] = [...fingers.values()], d1 = Math.hypot(c[0] - d[0], c[1] - d[1]), r = stage.getBoundingClientRect(); if (d0 > 10 && E) squeeze(d1 / d0, (c[0] + d[0]) / 2 - r.left, (c[1] + d[1]) / 2 - r.top); return; }
    const dx = e.clientX - f[0], dy = e.clientY - f[1]; if (!dragged && Math.hypot(dx, dy) < 7) return; if (!dragged) { dragged = true; try { stage.setPointerCapture(e.pointerId); } catch {} } if (!tree) return; hide(); fingers.set(e.pointerId, [e.clientX, e.clientY]); if (!moved) { moved = true; drawTools(); } place({ ...view, x: view.x + dx, y: view.y + dy }); });
  const lift = e => { fingers.delete(e.pointerId); if (pinch && fingers.size < 2) { const p = pinch; pinch = null; push = 0; if (!p.done && (!tree || p.size <= base)) whole(); } }; stage.addEventListener("pointercancel", lift); stage.addEventListener("pointerleave", e => { if (!fingers.size) { light(null); if (!phone() && !pinned) { focus = null; ring(null); hide(); } } });
  stage.addEventListener("pointerup", e => { const was = fingers.has(e.pointerId); lift(e); if (!was || dragged || !E) return; if (menu) { menu = naming = false; drawMenu(); return; }
    if (!tree) { const t = under(e); if (t) ctx.go("wombgifts", SLUG(t)); return; } const g = nearest(e);
    if (phone()) { focus = g; drops = false; draw(); if (!moved) place(fit()); return; } if (pinned) { const was = pinned; hide(); if (!g || g === was) return showTip(g); } if (g) { focus = g; choose(g); } });
  stage.addEventListener("wheel", turn, { passive: false });
  stage.addEventListener("keydown", e => { if (e.key !== "Enter" && e.key !== " ") return; const n = e.target.closest(".node"), h = e.target.closest(".hit"); if (!n && !h) return; e.preventDefault(); if (h) ctx.go("wombgifts", SLUG(h.parentNode.dataset.tree)); else { focus = n.dataset.g; choose(focus); if (pinned) tip.querySelector("button")?.focus(); } });
  stage.addEventListener("focusin", e => { const n = e.target.closest(".node"), h = e.target.closest(".hit"); if (n && n.matches(":focus-visible")) { focus = n.dataset.g; ring(focus); showTip(focus); } if (h) light(h.parentNode.dataset.tree); });

  const amount = s => { const m = /^\s*([\d.,]+)\s*(c|chaos|d|div|divines?)?\s*$/i.exec(s); if (!m) return null; const n = parseFloat(m[1].replace(",", ".")); return isNaN(n) ? null : /^d/i.test(m[2] || "") ? n : n * C; };
  function typed(i) { const k = i.dataset.price || i.dataset.gift, kind = i.dataset.gift ? "gifts" : i.dataset.gear ? "gear" : "items", text = i.value; if (typing !== k) return; typing = null; const have = mine.prices[kind]?.[k] != null;
    if (text.trim()) { const v = amount(text); if (v == null) ctx.toast("Type a price like 5c or 2 div."); else { (mine.prices[kind] ||= {})[k] = v; save(); price(); } } else if (have && i.dataset.touched) { delete mine.prices[kind][k]; save(); price(); ctx.toast("Back to the price that was found."); } draw(); }
  el.addEventListener("input", e => { if (e.target.matches("[data-price],[data-gift]")) e.target.dataset.touched = 1; });
  document.addEventListener("keydown", e => { if (el.hidden || !E || document.querySelector("dialog[open]")) return; if (e.key === "Escape") { if (typing) { typing = null; draw(); } else if (pinned) hide(); else if (menu) { menu = naming = false; draw(); q("[data-do=menu]")?.focus(); } else if (tree) ctx.go("wombgifts"); }
    if (e.key === "Enter" && e.target.matches("[data-price],[data-gift]")) { e.target.dataset.touched = 1; typed(e.target); } if ((e.ctrlKey || e.metaKey) && e.key === "z" && !e.target.matches("input")) { e.preventDefault(); back(); } });
  el.addEventListener("focusout", e => { if (e.target.matches("[data-price],[data-gift]")) typed(e.target); });
  el.addEventListener("change", e => { const d = e.target.dataset; if (d.level) { const t = d.level; change(t, s => { s.level = +e.target.value; }); } if (d.pick) change(tree, s => { s.pick = { ...s.pick, [d.pick]: +e.target.value }; }); });
  el.addEventListener("submit", e => { e.preventDefault(); const name = e.target.n.value.trim(); if (!name) return; const s = st(tree), b = { id: "own-" + Date.now().toString(36), tree, name, level: s.level, ids: [...s.ids], pick: { ...s.pick } }; mine.builds.push(b); s.from = b.id; naming = menu = false; save(); draw(); ctx.toast(`Saved “${name}”.`); });
  el.addEventListener("click", e => { const b = e.target.closest("button"); if (!b) return; const d = b.dataset;
    if (d.open) return ctx.go("wombgifts", SLUG(d.open)); if (d.opt) return option(d.g, +d.opt); if (d.take) { hide(); return press(tree, d.take); } if (d.type) { typing = d.type; return draw(); }
    if (d.use) { use(d.t, found(d.use)); if (!phone() || tree) menu = false; return draw(); }
    if (d.drop) { const i = mine.builds.findIndex(x => x.id === d.drop), [x] = mine.builds.splice(i, 1); save(); draw(); return ctx.toast(`Deleted “${x.name}”.`, () => { mine.builds.splice(i, 0, x); save(); draw(); }); }
    const act = { all: () => ctx.go("wombgifts"), menu: () => { menu = !menu; naming = false; drops = false; draw(); }, undo: back, empty: () => { menu = false; change(tree, s => Object.assign(s, { ids: [], pick: {}, from: null })); }, fit: whole, drops: () => { drops = !drops; draw(); }, name: () => { naming = true; drawMenu(); }, save: () => { if (mine.builds.some(b => b.id === st(tree).from)) saveOver(); else { menu = naming = true; drops = false; draw(); } },
      over: saveOver, best: () => { load(); menu = false; save(); draw(); } }[d.do]; act?.(); });
  const saveOver = () => { const o = found(st(tree).from), s = st(tree); Object.assign(o, { ids: [...s.ids], level: s.level, pick: { ...s.pick } }); menu = false; save(); draw(); ctx.toast(`Saved “${o.name}”.`); };
  function load(only) { for (const t of TREES) { if (only && mine.trees[t]) continue; const b = ours(t).reduce((a, b) => { const x = sums(t, { ids: b.ids, level: b.level, pick: {} }), y = a && sums(t, { ids: a.ids, level: a.level, pick: {} }); return !a || (x.profit ?? x.worth) > (y.profit ?? y.worth) ? b : a; }, null); if (!only) undo.push(snap(t)); mine.trees[t] = b ? { ids: [...b.ids], level: b.level, pick: {}, from: b.id } : blank(t); } }

  function saying() { wait.hidden = !!E && !!P; if (wait.hidden) return; wait.innerHTML = lost ? `<div class="pane"><h2>The tree isn’t here yet</h2><p>${lost === "not_found" ? "This copy has no Genesis Tree data. An agent can build it with <code>python tools/get.py wombgift_rates wombgift_tree</code> and <code>python tools/wombgifts.py prices</code>." : "Its file couldn’t be read just now."}</p><button class="b" data-again>Try again</button></div>` : ctx.waiting?.() ?? `<p>Loading the Genesis Tree…</p>`; const a = wait.querySelector("[data-again]"); if (a) a.onclick = () => { asked = false; lost = null; open(); }; }
  // The map says where a node is drawn. One that a patch added is put beside a node it is joined to, on the side with most room.
  function spot(N) { const free = Object.keys(N).filter(g => { const at = M.spots[g]; if (at) [N[g].x, N[g].y] = at; return !at; });
    for (let again = true; again && free.length;) { again = false; for (const g of [...free]) { const by = N[N[g].l.find(b => N[b]?.x != null)]; if (!by) continue; const others = Object.values(N).filter(n => n.x != null); let best = -1;
      for (let i = 0; i < 12; i++) { const x = by.x + 260 * Math.cos(i * Math.PI / 6), y = by.y + 260 * Math.sin(i * Math.PI / 6), room = Math.min(...others.map(n => Math.hypot(n.x - x, n.y - y))); if (room > best) { best = room; N[g].x = Math.round(x); N[g].y = Math.round(y); } }
      free.splice(free.indexOf(g), 1); again = true; } }
    for (const g of free) delete N[g]; }
  function begin() { if (!game || !P || E) return; E = W.make(game); price(); load(true); build(); draw(); reset(); }
  function open() { saying(); if (asked) return; asked = true;
    // First what this device kept from the last visit, then the files, one after another: the tree, its prices, and the pictures last.
    const kept = shelf.get(), fresh = {}, set = g => { spot(g.nodes); game = g; E = null; begin(); saying(); };
    kept.then(k => { if (k.art && !fresh.art) { art = k.art.made; if (E) dress(art); } if (k.game && !fresh.game) { file ||= k.prices || null; if (!P) price(); set(structuredClone(k.game)); } });
    ctx.read(AT + "game.json").then(async g => { fresh.game = true; const k = await kept, same = k.game && JSON.stringify(k.game) === JSON.stringify(g); if (!same) shelf.set("game", structuredClone(g)); if (!same || !E) set(g); }).catch(e => { console.error(e); asked = false; if (!E) { lost = e?.code || "unread"; saying(); } });
    ctx.watch(AT + "prices.json", d => { file = d; shelf.set("prices", d); price(); if (!E) begin(); else if (!typing && !naming) draw(); saying(); }).catch(() => { if (!file) { price(); begin(); } saying(); });
    ctx.read(AT + "art.json").catch(() => null).then(async a => { const k = await kept; if (!a && k.art || k.art?.look === LOOK && JSON.stringify(k.art.from) === JSON.stringify(a)) return; const made = await prepare(a || {}); fresh.art = true; if (a) shelf.set("art", { look: LOOK, from: a, made }); art = made; if (E) dress(art); });
    restore(); }
  new ResizeObserver(() => { const w = el.clientWidth; if (w) wide = w; if (E && !el.hidden && stage.clientWidth) { draw(); if (!moved) reset(); } }).observe(el);

  return { full: true,
    route(parts) { const t = OF(parts[0]) || null, was = tree, first = !el.dataset.been; el.dataset.been = 1; tree = t; if (was !== t) { hide(); focus = null; menu = naming = drops = false; typing = null; } wide = el.clientWidth || wide; ctx.title(t ? `${GIFT[t]} Wombgift` : "Wombgifts"); light(null); open(); if (E) { el.classList.add("moving"); draw(); reset(!first && was !== t); if (first || was === t) { el.classList.remove("moving"); } } },
    search: () => [...TREES.map(t => ({ title: `${GIFT[t]} Wombgift tree`, sub: "Plan its points and see what it is worth", parts: ["wombgifts", SLUG(t)] })), ...mine.builds.map(b => ({ title: b.name, sub: `Your ${GIFT[b.tree]} build`, parts: ["wombgifts", SLUG(b.tree)] }))] }; } };
}
