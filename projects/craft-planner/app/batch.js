/* Several items of one craft at the same time: a step is done on all of them, then they move on together. Every item is a run of its own (sim-view.js), saved
   as run-<craft> and run-<craft>--2, --3 and so on; this file says which of them a press or a copied item is about, and draws the card that covers them all.
   kit: what sim-view.js lends. With one item there is no batch, and the page is the one of sim-view.js. */
const Batch = kit => {
const { S, esc, button, div, money, toast, keep, walks, run, begin, save, written, guide, real, left, hold } = kit;
const state = {}, MOST = 40; // state, per craft: { on: started, round: { step, ks }, focus, apart, asking, stack }
const st = id => state[id] ||= { on: false, round: null, focus: null, apart: "", asking: null, stack: [], ...keep.get("batch-" + id) };
const keepIt = id => { const { on, round, focus, stack } = st(id); keep.set("batch-" + id, { on, round, focus, stack: stack.slice(-12) }); };
const flat = t => String(t).replace(/\r?\n/g, " / "), clone = x => structuredClone(x), allOf = n => n === 2 ? "both" : `all ${n}`, many = (n, one) => `${n} ${one}${n === 1 || /s$/.test(one) ? "" : "s"}`;

// --- which item ---
let as_ = null, track = null; // as_: the item that a function of sim-view.js works on just now; track: the items an action changes, for its undo
function as(id, k, f) { const was = as_; as_ = { id, k }; try { return f(); } finally { as_ = was; } }
const at = (id, k) => as(id, k, () => run(id));
// An item that is really there: copied, entered by hand, started without lines, or worked on. A drawn example is none.
const alive = r => !!r?.item && !!(r.uses || r.end || r.text || r.put || !r.example && r.item.mods.length);
const places = id => { const l = new Set([0]), re = /^run-(.+)--(\d+)$/; for (const w of [...Object.keys(walks()), ...kit.open()]) { const m = re.exec(w); if (m && m[1] === id) l.add(m[2] - 1); } return [...l].sort((a, b) => a - b); };
const items = id => places(id).map(k => ({ k, r: at(id, k) })).filter(x => alive(x.r));
const anew = r => r.end?.how === "new", going = r => !r.end;
const place = (id, r) => { const g = written(id); return r.extra && r.step === r.extra.id ? g.steps.length : g.steps.findIndex(s => s.id === r.step); };
/* The items the card is about: those furthest behind, until the last of them is entered, once the first is. Ones that come to the same step meanwhile join in. */
function round(id, l = items(id)) { const s = st(id), on = l.filter(x => going(x.r)), at_ = s.round && l.some(x => going(x.r) && s.round.ks.includes(x.k) && x.r.last?.from !== s.round.step && place(id, x.r) < written(id).steps.findIndex(y => y.id === s.round.step)), here = s.round && !at_ && on.filter(x => x.r.step === s.round.step); // at_: one of them was sent back before the step, so it still has to come
  if (here?.length && (here.length < s.round.ks.length || !on.some(x => place(id, x.r) < place(id, here[0].r)))) { const ks = l.map(x => x.k).filter(k => s.round.ks.includes(k) || here.some(x => x.k === k)); if (s.round.step !== "improve") s.round = { step: s.round.step, ks }; return s.round; }
  if (!on.length) return s.round = null; const low = Math.min(...on.map(x => place(id, x.r))), these = on.filter(x => place(id, x.r) === low), step = these[0].r.step;
  return s.round = { step, ks: (step === "improve" ? these.slice(0, 1) : these).map(x => x.k) }; } // each improvement marks a line of its own
function lead(id) { const l = items(id); if (l.length < 2) return l[0]?.k ?? 0; const f = st(id).focus; if (f && l.some(x => x.k === f.k)) return f.k; const rd = round(id, l); return rd ? l.find(x => rd.ks.includes(x.k) && going(x.r) && x.r.step === rd.step).k : l[0].k; }
const slot = id => as_?.id === id ? as_.k : !real(id) || !written(id) ? 0 : lead(id);
const key = id => { const k = slot(id); return k ? `--${k + 1}` : ""; };
const wants = id => Math.min(MOST, Math.max(1, left(id)));
const on = id => id !== "bench" && real(id) && !!written(id)?.steps.length && (wants(id) > 1 || items(id).length > 1);
const total = (id, l = items(id)) => Math.max(l.length, wants(id)), begun = (id, l = items(id)) => st(id).on || l.some(x => x.r.uses);

// --- doing something, with one undo for all of it ---
function together(id, f) { const s = st(id), was = clone({ on: s.on, round: s.round, focus: s.focus, apart: s.apart }), out = track = []; try { hold(() => { f(); after(id); track = null; if (out.length || s.on !== was.on) s.stack = [...s.stack, { was, ks: out }].slice(-40); }); } finally { track = null; } keepIt(id); }
// What follows an action: an item looked at alone goes back among the others once its step is done, and a full batch starts.
function after(id) { const s = st(id), f = s.focus, r = f && at(id, f.k); if (f && (!r || !alive(r) || !f.stick && r.fill == null && !r.pick && !r.hand && (r.uses !== f.uses || r.step !== f.step || !!r.end !== f.end || f.hand))) s.focus = null;
  const l = items(id); if (!s.on && l.length && l.length >= wants(id) && !l.some(x => x.r.hand)) s.on = true; if (!l.length) Object.assign(s, { on: false, round: null, apart: "" }); if (s.apart && s.apart !== round(id, l)?.step) s.apart = ""; }
const touched = (r, fresh = false) => track?.push({ k: slot(r.id), fresh });
const clear = (id, k) => as(id, k, () => { const x = begin(id); if (x) save(x, id); });
function undo(id) { const s = st(id), r = s.focus && at(id, s.focus.k); if (r?.pick) return as(id, s.focus.k, () => { r.pick = null; save(r, id); }); const u = s.stack.pop(); if (!u) return toast("There is nothing to undo here.");
  hold(() => { for (const { k, fresh } of u.ks.slice().reverse()) fresh ? clear(id, k) : as(id, k, () => kit.back(id)); Object.assign(s, u.was); }); keepIt(id); }

// --- which item was copied ---
/* How well a copied item fits the one of a run: nothing when it can't be that one. A rare item's own name settles it. Otherwise by the lines it had: those
   that were read from it have to be there still, except as many as the step takes away. The game's numbers for a line entered by hand may differ. */
function fits(id, { k, r }, item) { const old = r.item, sure = new Set(r.sure || (r.text && !r.uses ? old.mods.map(m => m.text) : [])), order = ["normal", "magic", "rare"]; if (anew(r) || order.indexOf(item.rarity) < order.indexOf(old.rarity)) return null; if (r.named && item.rarity === "rare") return r.named === item.name ? 1e3 : null;
  if (r.text && item.ilvl !== old.ilvl) return null; const has = item.mods.map(m => m.text), kinds = item.mods.map(m => S.norm(m.text)), loses = as(id, k, () => { const s = S.stepOf(guide(id), r.step), P = kit.lines(old.base); if (!s || r.end) return 1; const a = S.actOf(old, s); return S.why(P, old, a) ? 1 : a.marks.length || Math.min(2, Math.ceil(S.odds(P, old, a).gone.reduce((t, x) => t + x[1], 0) - 1e-6)); });
  let score = 0, off = 0; for (const m of old.mods) { if (m.unknown || m.hidden) continue; if (has.includes(m.text)) score += 10; else if (sure.has(m.text)) off++; else if (kinds.includes(S.norm(m.text))) score += 3; else score--; } return off > loses ? null : score - off; }
const FRESH = { normal: 0, magic: 1, rare: 2 };
/* Where a copied item goes: { k } one of the batch, { k, fresh } a new one, or { say } why neither. */
function whose(id, item, text) { const g = written(id), l = items(id), rd = round(id, l), twin = item.mods.length && l.find(x => x.r.text === text && S.same(x.r.item, item)); if (twin && !begun(id, l)) return { say: `That one is here already, as item ${twin.k + 1}. Copy the next one.` };
  const open = l.filter(x => anew(x.r)), free = l.length < wants(id) ? Array.from({ length: MOST }, (_, k) => k).find(k => !l.some(x => x.k === k)) : null, fresh = open[0]?.k ?? free, start = FRESH[item.rarity] <= FRESH[g.start?.rarity || "normal"];
  if (!begun(id, l) && fresh != null && !l.some(x => x.r.guess && fits(id, x, item) > 0 && S.same({ ...x.r.item, mods: x.r.item.mods.map(m => ({ text: S.norm(m.text) })) }, { ...item, mods: item.mods.map(m => ({ text: S.norm(m.text) })) }))) return { k: fresh, fresh: true };
  const waits = x => rd?.ks.includes(x.k) && going(x.r) && x.r.step === rd.step ? 1 : 0, can = l.map(x => ({ ...x, n: fits(id, x, item) })).filter(x => x.n != null && (x.n > 0 || !x.r.item.mods.some(m => !m.unknown && !m.hidden))).sort((a, b) => b.n - a.n || waits(b) - waits(a) || a.k - b.k);
  if (can.length && !(start && fresh != null && can[0].n < 10 && item.mods.length)) return { k: can[0].k }; if (fresh != null && (start || !l.some(x => waits(x)))) return { k: fresh, fresh: true };
  const last = l.filter(waits); if (last.length === 1 && !(last[0].r.named && item.rarity === "rare")) return { k: last[0].k }; return { say: `That isn’t one of your ${many(l.length, "item")}: ${kit.title(item)}.` }; }
// Several items copied into one text come in one after the other.
function pasted(id, text) { const each = text.split(/(?=^Item Class:)/m).filter(x => x.trim()); each.forEach(x => entered(id, x)); }
function entered(id, text) { const found = S.read(text, kit.bases()); if (found.problem) return toast(found.problem); const P = kit.lines(found.base.name); if (!P) { setTimeout(() => entered(id, text), 300); return; }
  const g = written(id), read_ = S.read(text, kit.bases(), P).item, twin_ = items(id).find(x => going(x.r) && x.r.named && x.r.named === read_.name), item = S.keepMarks(twin_?.r.item, read_); if (item.base !== g.base && kit.pool(g.base) !== item.pool) return toast(`This craft is for a ${g.base}, and that is a ${item.base}.`);
  const w = whose(id, item, text); if (w.say) return toast(w.say); kit.shut(); together(id, () => as(id, w.k, () => { const r = run(id); if (!r) track.push({ k: w.k, fresh: true }); kit.pasted(id, text); })); }

// --- what a step asks of one item ---
function look(id, k) { return as(id, k, () => { const g = guide(id), r = run(id), s = S.stepOf(g, r.step), P = kit.lines(r.item.base), a = S.actOf(r.item, s), no = S.why(P, r.item, a), x = { k, r, s, a, no };
  if (no) return { ...x, kind: "no" }; if (s.use === "Reveal") return { ...x, kind: "see" }; if (kit.rune(P, s) && a.over && !s.over) return { ...x, kind: "keep" };
  const { can, easy, gones } = kit.ends(P, g, r, s); return { ...x, can, gones, i: can[0], kind: can.length > 1 ? "which" : easy ? "done" : "line" }; }); }
// A tap on what came of a step: the line itself isn't asked for, unless it matters which one went.
function tap(id, k, i) { as(id, k, () => { const r = run(id); kit.answer(id, i); if (!r.pick) return; if (look(id, k).gones(i) > 1) return focus(id, k); kit.landed(id, i, null); }); }
const focus = (id, k, more = {}) => { const r = at(id, k); st(id).focus = { k, stick: false, uses: r?.uses || 0, step: r?.step, end: !!r?.end, hand: false, ...more }; };

// --- the words for an item ---
const short = t => flat(t).replace(/^Adds (.+?) (\w+) Damage$/i, "$1 $2");
/* What tells an item from the others: its damage line, or the first line that not all of them have. */
function mark(r, l) { const own = r.item.mods.filter(m => !m.unknown && !m.hidden && (l.length < 2 || l.some(x => x.r !== r && !x.r.item.mods.some(y => y.text === m.text)))), m = own.find(m => m.side === "prefix" && /^Adds .* Damage$/i.test(m.text) && r.sure?.includes(m.text)) || own.find(m => r.sure?.includes(m.text)) || own.find(m => m.side === "prefix") || own[0]; return m ? short(m.text) : ""; }
const nameOf = ({ k, r }, l) => r.named || mark(r, l) || `Item ${k + 1}`;
const who = (x, l) => { const m = mark(x.r, l), n = nameOf(x, l); return `<div class="who"><b>${esc(n)}</b>${m && m !== n ? `<small>${esc(m)}</small>` : ""}</div>`; };
const row = (x, l, mid, end, cls = "") => `<li class="${cls}"><span class="no">${x.k + 1}</span>${who(x, l)}<div class="mid">${mid}</div><div class="row">${end}</div></li>`;
const see = (x, words = "See it") => button("crew-see", words, `data-k="${x.k}" aria-label="See item ${x.k + 1}"`);
const good = r => unread(r) ? "" : (S.damage(r.item) ? `${S.damage(r.item).toLocaleString("en")} damage` : S.defence(r.item)[0] ? `${S.defence(r.item)[0][1].toLocaleString("en")} ${S.defence(r.item)[0][0].toLowerCase()}` : "");
const unread = r => r.example || r.item.mods.some(m => m.unknown && m.side === "prefix");

// --- the card ---
const paste = words => kit.box("read") || button("paste", words, "", "main big pc");
const things = id => written(id).base + (/s$/.test(written(id).base) ? "" : "s");
const undoButton = id => (begun(id) && items(id).length ? button("crew-anew", "Paste them all again") : "") + (st(id).stack.length ? button("crew-undo", "Undo") : "");
function startBox(id, l) { const n = total(id, l), free = n - l.length, blank = !written(id).start?.mods?.length;
  if (blank) return `<h2>Your ${n} ${esc(things(id))}</h2><p>They have no lines yet, so there is nothing to read.</p>${button("crew-start", `Start with ${allOf(n)}`, "", "main big")}`;
  return `<h2>Show me your ${n} ${esc(things(id))}</h2><p class="pc">Hover one in the game, press Ctrl+C, then Ctrl+V here. Then the next.</p><p class="touch">Pick the lines of each.</p>${paste("Ctrl+C each one, then Ctrl+V here")}
  <ol class="crew">${l.map(x => row(x, l, `✓ ${x.r.guess ? "entered" : "read"}`, see(x) + button("crew-out", "Take it out", `data-k="${x.k}" aria-label="Take out item ${x.k + 1}"`))).join("")}${free > 0 ? `<li class="lit"><span class="no">${l.length + 1}</span><div class="who"><b>The next one</b>${free > 1 ? `<small>${free} to go</small>` : ""}</div><div class="mid pc">waiting for it</div><div class="row">${button("crew-hand", "Pick its lines")}</div></li>` : ""}</ol>
  <div class="row">${l.length ? button("crew-start", `Start with ${l.length === 1 ? "this one" : `these ${l.length}`}`) : ""}${undoButton(id)}</div>`; }
// What stands under the card while something of the batch isn't there: bases still to show, and ones to replace.
function gaps(id, l) { const need = l.filter(x => anew(x.r)), free = total(id, l) - l.length; return need.map(x => `<li><span class="no">${x.k + 1}</span><div class="who"><b>${esc(nameOf(x, l))}</b></div><div class="mid">${esc(x.r.end.say || "It missed.")} Paste a new base for it.</div><div class="row">${button("crew-hand", "Pick its lines", `data-k="${x.k}"`)}${button("crew-out", "Leave it out", `data-k="${x.k}"`)}</div></li>`).join("") + (free > 0 && !need.length ? `<li><span class="no">+</span><div class="who"><b>${free} more to make</b></div><div class="mid pc">Paste one any time and it joins in.</div><div class="row">${button("crew-hand", written(id).start?.mods?.length ? "Pick its lines" : "Add it")}</div></li>` : ""); }
/* The open step for all that wait at it. more: { line, proof }, the odds from recipe.js. */
function stepBox(id, l, { line = "", proof = "" } = {}) { const rd = round(id, l), g = guide(id), s = S.stepOf(g, rd.step), these = l.filter(x => rd.ks.includes(x.k)), wait = x => going(x.r) && x.r.step === rd.step, now = these.filter(wait).map(x => look(id, x.k)), n = these.length, all = l.filter(x => !anew(x.r)).length, first = now.filter(x => !x.no).sort((a, b) => b.a.marks.length - a.a.marks.length)[0] || now[0], apart = st(id).apart === rd.step;
  const same = now.every(x => x.kind === "done") && !apart, names = x => S.names(x.s, x.a).join(), counted = x => Object.entries(S.names(x.s, x.a).reduce((o, m) => ({ ...o, [m]: (o[m] || 0) + 1 }), {})).map(([m, c]) => `${c} × ${m}`).join(" and ");
  const note = x => { if (x.no) return `<strong>It doesn’t fit this one.</strong> ${esc(x.no)}`; if (now.length < 2) return ""; const go = as(id, x.k, () => x.a.marks.length ? x.a.marks.map(i => x.r.item.mods[i]) : x.kind === "see" ? [] : (o => o.length === 1 && o[0][1] > 0.999 ? [o[0][0]] : [])(S.odds(kit.lines(x.r.item.base), x.r.item, x.a).gone)); return [go.some(m => m.unknown) ? "Mark the line that you didn’t enter" : go.length ? `${x.a.marks.length ? "Mark" : "It loses"} “${esc(go.map(m => flat(m.text)).join("” and “"))}”` : "", names(x) !== names(first) || x.a.reforge && !x.a.marks.length ? counted(x) ? `Here: ${esc(counted(x))}` : "Nothing more to mark: only reforge" : ""].filter(Boolean).join(". "); };
  const ends = x => ({ no: () => button("past", "Go on without", `data-k="${x.k}"`) + button("finish", "It’s finished", `data-k="${x.k}"`), see: () => button("crew-see", "Enter it", `data-k="${x.k}"`), keep: () => button("crew-tap", "I replaced it", `data-k="${x.k}" data-n="0"`) + button("past", "Keep mine", `data-k="${x.k}"`), done: () => button("crew-tap", "Done", `data-k="${x.k}" data-n="${x.i}"`) + (x.r.item.runes?.length && S.lacking(x.r.item, x.s) ? button("finish", "Sell it as it is", `data-k="${x.k}"`) : ""),
    line: () => button("crew-see", "Enter it", `data-k="${x.k}"`), which: () => x.can.map(i => button("crew-tap", esc((x.s.next[i].say || "Anything else").replace(/\.$/, "")), `data-k="${x.k}" data-n="${i}"`)).join("") })[x.kind]();
  const rows = these.map(x => { const w = now.find(y => y.k === x.k), r = x.r; if (w) return row(x, l, `${r.last?.from === rd.step && r.last.to === rd.step ? `${esc(r.last.say || "Once more.")} ` : ""}${note(w)}`, ends(w) + as(id, x.k, () => kit.leaves(s, r.item)).map(y => button("leave", esc(y.say), `data-k="${x.k}" data-n="${y.i}"`)).join("") + (["see", "line"].includes(w.kind) ? "" : see(x)));
    const last = r.last?.from === rd.step ? r.last : {}, ends_ = (s.next || []).map(b => ({ b, to: S.after(g, s, b.go) })).map(({ b, to }) => ({ b, at: to === "done" ? g.steps.length : g.steps.findIndex(y => y.id === to) })), b = ends_.find(x => x.b.say && x.b.say === last.say), bad = b && (b.b.miss || b.at < Math.max(...ends_.map(x => x.at))) || r.last?.bad || r.end && r.end.how !== "done"; // missed: another way out leads further
    const on_ = r.end ? "" : place(id, r) < g.steps.indexOf(s) ? `Back to step ${place(id, r) + 1}.` : ""; return row(x, l, `${bad ? "✗" : "✓"} ${esc([last.got && short(last.got), b || r.last?.bad ? r.last.say : r.end?.say, on_].filter(Boolean).join(". ").replace(/\.\. /g, ". ") || "Done")}`, `<span class="out">${esc(good(r))}</span>${see(x)}`, "in"); });
  // Items at the step that sends others here first: this step isn't for them.
  for (const x of l) if (!rd.ks.includes(x.k) && going(x.r)) { const at_ = S.stepOf(g, x.r.step); if (at_?.first?.go === rd.step) rows.push(row(x, l, `<b>${esc(at_.first.not || "Not this one.")}</b><small>In step ${place(id, x.r) + 1}, after this.</small>`, see(x), "in")); }
  const type = now.map(x => x.kind), look_ = type.some(t => ["see", "line", "which"].includes(t)), one = now.length === 1 && n === 1, blankly = now.filter(x => x.kind === "line");
  const out = [`<header><span class="nr">${rd.step === "improve" ? "+" : g.steps.indexOf(s) + 1}</span><h3>${esc(s.title)}, on ${n === all ? (n === 1 ? "it" : allOf(n)) : `${n} of ${all}`}</h3></header>`, as(id, first.k, () => kit.clicks(kit.lines(first.r.item.base), first.r, first.s, now.length, new Set(now.map(names)).size > 1 ? now.reduce((t, x) => t + kit.total(S.names(x.s, x.a)), 0) : null))];
  if (s.check) out.push(`<p class="check"><strong>Check.</strong> ${esc(s.check)}</p>`); if (s.limit) out.push(`<p>Leave this step once ${money(s.limit.spent)} div is spent on an item.</p>`); out.push(line, proof);
  if (same) { out.push(blankly.length ? "" : `<p>${esc(now.find(x => x.r.last?.back)?.r.last.said || s.why || "")}</p>`, button("crew-all", now.length === 1 ? "Done, next step" : `Done on ${allOf(now.length)}`, "", "main big"), `<div class="row">${now.length > 1 ? button("crew-apart", "Not on all of them") : ""}${undoButton(id)}</div>`, now.some(x => note(x)) || s.leave || rows.length > n ? `<ol class="crew">${rows.join("")}</ol>` : `<details data-line="crew" ${kit.unfolded("crew") ? "open" : ""}><summary>See ${now.length === 1 ? "the item" : "each item"}</summary><ol class="crew">${rows.join("")}</ol></details>`); return out.join("") + extra(); }
  if (type.includes("line") && s.why) out.push(`<p>${esc(s.why)}</p>`); if (look_) out.push(paste(now.length === 1 ? "Ctrl+C the item, then Ctrl+V here" : "Ctrl+C each one, then Ctrl+V here")); else out.push(kit.box("read"));
  out.push(`<ol class="crew">${rows.join("")}</ol>`, n > 1 ? `<p class="dim">${n - now.length} of ${n} entered. It moves on by itself after the last.</p>` : "", `<div class="row">${blankly.length ? button("crew-skip", `Go on without entering ${now.length === 1 ? "it" : "them"}`) : ""}${apart && now.length > 1 ? button("crew-all", "Done on the rest") : ""}${one && !now[0].no ? button("finish", "Sell it as it is", `data-k="${now[0].k}"`) : ""}${undoButton(id)}</div>`); return out.join("") + extra();
  function extra() { const t = gaps(id, l); return t ? `<ol class="crew rest">${t}</ol>` : ""; } }

// --- selling ---
const done = l => l.filter(x => x.r.end && !anew(x.r));
const judged = (id, x) => x.r.price != null ? { div: x.r.price } : unread(x.r) ? null : as(id, x.k, () => kit.worth(id, x.r.item)), worth = (id, x) => judged(id, x)?.div || null;
function sellBox(id, l) { const d = done(l), s = st(id), p = d.map(x => worth(id, x)), sum = p.reduce((t, x) => t + (x || 0), 0), open = d.filter((x, i) => !p[i]).length, busy = l.length - d.length, off = kit.craft(id) ? "" : "disabled";
  const rows = d.map((x, i) => { const w = p[i], gain = x.r.price == null && !unread(x.r) && as(id, x.k, () => kit.gain(kit.lines(x.r.item.base), id, x.r.item)), how = x.r.end.how === "done" ? "" : esc(x.r.end.say || "Stopped here.");
    return row(x, l, `${w == null && unread(x.r) ? '<span class="pc">Paste it for its price</span><span class="touch">No price until its lines are in</span>' : esc(good(x.r))}${how ? `<small>${how}</small>` : ""}${gain ? `<small>One ${esc(gain.use)} for ${money(gain.cost)} div: about ${money(gain.mean)} div on average.</small>` : ""}`,
      (s.asking === x.k ? `<label class="nb"><input class="few" id="cp-crew-price" inputmode="decimal" data-crew-price="${x.k}" value="${w ? +(w >= 10 ? w.toFixed(0) : w.toPrecision(2)) : ""}" aria-label="Price in divine"> div</label>` : `<b class="out">${w ? kit.asking(w).say : "no price yet"}${w && judged(id, x).guess ? "<small>a guess</small>" : ""}</b>${!w && !unread(x.r) || judged(id, x)?.guess ? kit.similar(id, S.damage(x.r.item)) : ""}${button("crew-price", w ? "Change" : "Set a price", `data-k="${x.k}"`)}`) + (gain ? button("improve", "Improve it", `data-k="${x.k}"`) : "") + (s.apart === "sell" ? `<button type="button" class="btn main" data-do="listed" data-id="${esc(id)}" data-k="${x.k}" ${off}>List it</button>` : "") + (w == null && unread(x.r) ? see(x, "Tap its lines") : see(x))); });
  return `<h2>${d.length} finished${sum ? `, about ${kit.asking(sum).say} in all` : ""}</h2>${busy ? `<p>${busy === 1 ? "One is" : `${busy} are`} still being made. ${kit.link(id, "make", "Go on with " + (busy === 1 ? "it" : "them"))}</p>` : ""}${kit.box("read")}<ol class="crew">${rows.join("")}</ol>
  <button type="button" class="btn main big" data-do="listed" data-id="${esc(id)}" ${off}>${d.length === 1 ? "List it" : `List ${allOf(d.length)}`}</button>${open ? `<p class="dim">${open === d.length ? (open === 1 ? "It goes" : "They go") : open === 1 ? "The one without a price goes" : `The ${open} without a price go`} on your listings to be priced there.</p>` : ""}<div class="row">${d.length > 1 && s.apart !== "sell" ? button("crew-apart", "List one at a time", 'data-v="sell"') : ""}${undoButton(id)}</div>${gaps(id, l) && !busy ? `<ol class="crew rest">${gaps(id, l)}</ol>` : ""}`; }
// What the owner's list is told of the finished ones: { k, text, what, amount, unit }, and a way to take them off the batch and to put them back.
const sold = (id, k) => done(items(id)).filter(x => k == null || x.k === +k).map(x => ({ k: x.k, text: x.r.example ? "" : x.r.text || "", what: good(x.r), ...(kit.asking(worth(id, x)) || { amount: "", unit: "" }) }));
function gone(id, ks) { const was = ks.map(k => [k, at(id, k)]), s = st(id), before = clone(s); hold(() => { ks.forEach(k => clear(id, k)); s.asking = null; s.focus = null; after(id); if (!items(id).length) s.stack = []; }); keepIt(id); return () => { hold(() => was.forEach(([k, r]) => as(id, k, () => kit.put(r, id)))); Object.assign(s, before); keepIt(id); }; }

/* What the craft's page gets instead of the single run: the same pieces, for all items. one: the page's pieces for the item that leads. */
function live(id, one) { const l = items(id), s = st(id), f = l.some(x => x.k === s.focus?.k) ? s.focus : null, d = done(l), asks = !begun(id, l), n = asks ? total(id, l) : Math.max(1, l.length), spent = l.reduce((t, x) => t + x.r.spent, 0), base = { sum: !asks && n > 1 ? (spent ? `${div(spent)} spent` : "Nothing spent yet") : `${n === 1 ? "1 item" : `${n} items`}${spent ? `, ${div(spent)} spent` : ""}`, spent }, counts = {};
  l.filter(x => going(x.r)).forEach(x => { const i = place(id, x.r); counts[i] = (counts[i] || 0) + 1; }); if (d.length) counts.sell = d.length; const sells = d.length ? () => `<div class="stage card">${sellBox(id, l)}</div>` : null;
  if (f) { const x = { k: f.k, r: at(id, f.k) }, head = `<div class="crew-one row"><b>Item ${f.k + 1}${alive(x.r) && nameOf(x, l) !== `Item ${f.k + 1}` ? `, ${esc(nameOf(x, l))}` : ""}</b>${n > 1 ? button("crew-back", `Back to ${allOf(n)}`) + (f.hand || x.r?.end ? "" : button("crew-only", f.stick ? "✓ Only this one" : "Only this one", `aria-pressed="${f.stick}"`)) : ""}</div>`; return { ...one, ...base, counts, sells, began: true, undo: true, stage: more => one.stage(more, head) }; }
  const rd = asks ? null : round(id, l); return { ...one, ...base, counts, sells, asks, began: l.length > 0, many: rd?.ks.length || 0, aside: "", s: rd ? S.stepOf(guide(id), rd.step) : null, over: !asks && !rd && d.length > 0,
    stage: more => `<div class="stage card">${asks ? startBox(id, l) : rd ? stepBox(id, l, more) : d.length ? sellBox(id, l) : `<h2>On to the next</h2>${paste("Ctrl+C the new base, then Ctrl+V here")}<ol class="crew rest">${gaps(id, l)}</ol><div class="row">${undoButton(id)}</div>`}</div>` }; }

// An empty place where an item was. Its undo brings the item back.
const takeOut = (id, k) => as(id, k, () => { const r = run(id); kit.stacked(r); const x = begin(id); x.stack = r.stack; save(x, id); });
// --- what is pressed --- d: the button's data. kit.pressed does what the page of one item does, on the item named by data-k or else the leading one.
function press(id, d) { const s = st(id), k = d.k == null ? null : +d.k, l = items(id), these = () => { const rd = round(id, l); return l.filter(x => rd.ks.includes(x.k) && going(x.r) && x.r.step === rd.step).map(x => look(id, x.k)); };
  const did = { "crew-undo": () => undo(id), undo: () => undo(id), "crew-see": () => { focus(id, k); keepIt(id); kit.draw(); }, "crew-back": () => { s.focus = null; keepIt(id); kit.draw(); }, "crew-only": () => { s.focus.stick = !s.focus.stick; keepIt(id); kit.draw(); }, "crew-apart": () => { s.apart = d.v || round(id, l).step; kit.draw(); },
    "crew-start": () => together(id, () => { s.on = true; if (!l.length) for (let i = 0; i < wants(id); i++) as(id, i, () => { const x = begin(id); x.put = true; track.push({ k: i, fresh: true }); save(x, id); }); }), "crew-out": () => together(id, () => { takeOut(id, k); }),
    "crew-anew": () => { const n = l.length; together(id, () => { l.forEach(x => takeOut(id, x.k)); Object.assign(s, { on: false, round: null, focus: null }); }); toast(`Now paste each of your ${many(n, "item")} that is left. Undo brings the old state back.`); },
    "crew-hand": () => { const i = k ?? Array.from({ length: MOST }, (_, j) => j).find(j => !l.some(x => x.k === j)); together(id, () => as(id, i, () => { const r = run(id); if (!r) begin(id); else if (r.end) { track.push({ k: i, fresh: false }); kit.stacked(r); const x = begin(id); Object.assign(x, { stack: r.stack, spent: r.spent, tries: (r.tries || 0) + 1 }); } run(id).put = true; kit.byHand(id); focus(id, i, { hand: true }); })); },
    "crew-all": () => together(id, () => these().filter(x => x.kind === "done").forEach(x => tap(id, x.k, x.i))), "crew-tap": () => together(id, () => tap(id, k, +d.n)), "crew-skip": () => together(id, () => these().forEach(x => x.kind === "done" ? tap(id, x.k, x.i) : x.kind === "line" && as(id, x.k, () => { x.r.pick = { i: x.i, gone: null }; kit.landed(id, x.i, null); }))),
    "crew-price": () => { s.asking = k; kit.draw(); document.getElementById("cp-crew-price")?.focus(); }, read: () => pasted(id, document.getElementById("cp-paste-item").value),
    restart: () => { const back = gone(id, l.map(x => x.k)); if (l.length) toast("Started over", back); }, jump: () => together(id, () => { const ks = s.focus ? [s.focus.k] : round(id, l)?.ks || l.map(x => x.k); ks.forEach(i => as(id, i, () => kit.pressed(id, d))); s.round = null; }) }[d.sim];
  if (did) return did(); if (["paste", "copy", "mode", "to-pool", "side", "many", "hand", "to-bench", "went", "else", "fill", "own-drop"].includes(d.sim)) return as(id, k ?? slot(id), () => kit.pressed(id, d)); together(id, () => as(id, k ?? slot(id), () => kit.pressed(id, d))); }
function change(e, id) { const k = e.target.dataset?.crewPrice; if (k == null) return; const v = +String(e.target.value).replace(",", "."), r = at(id, +k); st(id).asking = null; if (!(v > 0)) return kit.draw(); as(id, +k, () => { r.price = v; save(r, id); }); }

/* Where a craft's items are, for the to-do: nothing before the first use. */
function progress(id, l = items(id)) { const g = written(id), w = l.filter(x => x.r.uses || x.r.end), on_ = l.filter(x => going(x.r)), spent = l.reduce((t, x) => t + (x.r.spent || 0), 0), of = g.steps.length; if (!w.length) return null; const need = l.filter(x => anew(x.r)).length, n = done(l).length;
  if (on_.length) { const low = Math.min(...on_.map(x => place(id, x.r))), these = on_.filter(x => place(id, x.r) === low); if (low < 0) return null; return { n: Math.min(of, low + 1), title: S.stepOf({ steps: [...g.steps, ...(these[0].r.extra ? [these[0].r.extra] : [])] }, these[0].r.step).title, of, spent, items: l.length, here: these.length }; }
  return n ? { end: "done", of, spent, items: n } : need ? { end: "new", of, spent } : null; }
return { as, slot, key, on, live, press, pasted, change, touched, progress, sold, gone, items };
};
if (typeof module !== "undefined") module.exports = Batch;
