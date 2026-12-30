/* The Campaign tab: Views.campaign. A levelling run's stash tab, inventory and worn gear as the game draws them, level by level.
   It holds no data. app/campaign/run.json in the private folder has the things, their places and pictures, written by tools/campaign_kit.py;
   campaign/ beside this file has the empty panels. The owner's own marks are one document in the store: prefs/campaign = { have: { <key>: bool }, setup, steps: { <setup>: step }, mode, at }. */
{
const FILE = "app/campaign/run.json", esc = s => String(s ?? "").replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`), many = (n, one) => `${n} ${one}${n === 1 ? "" : "s"}`;
// Where each slot lies on the picture of the inventory: left, top, width, height.
const PLACE = { "Weapon 1": [129, 229, 226, 437], "Weapon 2": [955, 229, 226, 437], Helmet: [542, 203, 226, 226], "Body Armour": [542, 440, 226, 332], Gloves: [283, 677, 226, 225], Boots: [801, 677, 226, 225], Belt: [542, 782, 226, 120],
  Amulet: [801, 414, 121, 121], "Ring 1": [388, 545, 121, 121], "Ring 2": [801, 545, 121, 121], "Life Flask": [306, 930, 116, 220], "Mana Flask": [842, 930, 116, 220], "Charm 1": [494, 982, 108, 112], "Charm 2": [602, 982, 108, 112], "Charm 3": [710, 982, 108, 112] };
const TOP = { stash: 292, bag: 1200 }, HEAD = { unique: 2, rare: 2 };
const keep = { get() { try { return JSON.parse(localStorage.getItem("app-campaign")); } catch { return null; } }, set(v) { try { localStorage.setItem("app-campaign", JSON.stringify(v)); } catch {} } };

Views.campaign = { mount(el, ctx) {
  let runs = [], R = null, steps = [], at = 0, tab = 0, set = 1, shown = null, held = false, lost = false;
  const mine = { have: {}, setup: "", steps: {}, mode: "run", at: "", ...keep.get() };
  el.dataset.on = "stash"; el.innerHTML = ctx.waiting?.([]) || "";

  // --- what is kept ---
  let saving = null, dirty = false;
  function save() { mine.at = new Date().toISOString(); keep.set(mine); dirty = true; clearTimeout(saving); saving = setTimeout(async () => { try { const d = await ctx.db; if (d) await d.doc("prefs/campaign").set(JSON.parse(JSON.stringify(mine))); dirty = false; } catch { ctx.toast("That isn’t saved online. It is kept on this device."); } }, 500); }
  (async () => { try { const s = await (await ctx.db)?.doc("prefs/campaign").get(), d = s?.exists ? s.data() : null; if (d && !dirty && d.at > (mine.at || "")) { Object.assign(mine, structuredClone(d)); keep.set(mine); if (R) { read(); draw(); } } } catch {} })();

  // --- the plan, step by step: an act's visit to the stash, then each level at which something goes on ---
  const have = t => mine.have[t.key] ?? t.owned, act = () => steps[at].act, now = () => steps[at].level, by = id => R.things.find(t => t.id === id);
  function read() { R = runs.find(r => r.id === mine.setup || r.build === mine.setup) || runs[0]; tab = Math.min(tab, R.tabs.length - 1); steps = [];
    for (const a of R.acts) { const own = R.things.filter(t => t.act === a.act && (t.kind !== "currency" || t.level > 1)); steps.push({ id: `act-${a.act}`, act: a.act, name: a.name || `Act ${a.act}`, level: a.from, visit: true, take: own });
      for (const l of [...new Set([...own.map(t => t.level), ...R.things.map(t => t.second).filter(l => l && l <= a.to)].filter(l => l > a.from))].sort((x, y) => x - y)) steps.push({ id: `level-${l}`, act: a.act, level: l }); }
    const first = steps.shift(); steps = [first, ...steps.filter(s => !s.visit || s.take.length)]; find(); }
  const find = () => { at = Math.max(0, steps.findIndex(s => s.id === mine.steps[R.id])); look(); };
  const worn = l => R.things.filter(t => t.kind !== "currency" && t.level <= l && !(t.out && t.out <= l));
  const fresh = t => steps[at].visit ? t.act === act() && t.level <= now() : t.level === now(); // goes on at this step
  const inTwo = t => !!t.second && t.second <= now(), moved = t => inTwo(t) && t.second > t.level && t.second === now(); // weapon set 2
  const look = () => { const guns = R.things.filter(t => t.slot?.startsWith("Weapon") && (fresh(t) || moved(t))); set = guns.length && guns.every(inTwo) ? 2 : 1; };
  const off = t => !!t.out && t.out <= now(), bagged = () => R.things.map(t => [t, off(t) ? t.off?.[act()] : t.level > now() ? t.bag?.[act()] : null]).filter(([, spot]) => spot); // [thing, its squares in the inventory]

  // --- pictures ---
  const pic = n => R.pictures[n] ? `<img src="${R.pictures[n]}" alt="">` : `<small>${esc(n)}</small>`;
  const inside = t => t.sockets?.length ? `<span class="gems" style="--n:${t.w > 1 && t.sockets.length > 1 ? 2 : 1}">${t.sockets.map(pic).join("")}</span>` : "";
  const buy = t => !have(t) && /^https:\/\/www\.pathofexile\.com\//.test(t.trade || "") ? `<a class="btn" href="${esc(t.trade)}" target="_blank" rel="noopener" aria-label="Find ${esc(t.name)} on the trade site">Trade</a>` : "";
  const what = t => t.kind === "currency" && t.qty ? `${t.qty} ${t.name}` : t.name;
  const box = (t, cls, style, extra = "") => `<button class="item ${cls}" data-id="${esc(t.id)}" style="${style}" aria-label="${esc(what(t))}${extra}">${pic(t.art)}${inside(t)}${t.kind === "currency" ? `<i>${t.qty ?? "?"}</i>` : ""}</button>`;
  const cell = (t, [x, y], where, cls, extra) => box(t, "cell " + cls, `--x:${x};--y:${y};--cw:${t.w};--ch:${t.h};--top:${TOP[where]}`, extra);

  function stash() { const pack = mine.mode === "pack", s = steps[at];
    const state = t => { if (pack) return have(t) ? ["in", ", in the tab"] : ["miss", ", still to get"]; if (t.kind === "currency" && t.level < 2) return ["", ""]; if (s.visit && t.act === s.act) return ["now", ", take it out"]; return t.act <= s.act ? ["gone", ", already taken"] : ["", ""]; };
    return `<section class="panel stash" aria-label="Stash tab"><h2>Stash</h2><div class="tabs2">${R.tabs.map((n, i) => `<button data-tab="${i}" aria-pressed="${i === tab}">${esc(n)}</button>`).join("")}</div>${R.things.filter(t => t.tab === tab).map(t => cell(t, t.at, "stash", ...state(t))).join("")}</section>`; }
  function bag() { const on = worn(now()), skills = [...new Set(on.filter(t => t.skill).map(t => t.skill))];
    return `<section class="panel bag" aria-label="Inventory"><h2>Inventory</h2>${R.things.some(t => t.second) ? `<div class="sets" role="group" aria-label="Weapon set">${[1, 2].map(n => `<button data-set="${n}" aria-pressed="${n === set}" aria-label="Weapon set ${n}" ${on.some(t => (fresh(t) || moved(t)) && inTwo(t) === (n === 2) && t.slot?.startsWith("Weapon")) ? 'class="new"' : ""}>${"I".repeat(n)}</button>`).join("")}</div>` : ""}${on.filter(t => PLACE[t.slot] && (!t.slot.startsWith("Weapon") || inTwo(t) === (set === 2))).map(t => { const [x, y, w, h] = PLACE[t.slot]; return box(t, `worn ${fresh(t) || moved(t) ? "now" : ""}`, `--x:${x};--y:${y};--cw:${w};--ch:${h}`, `, worn as ${t.slot}`); }).join("")}
      ${bagged().map(([t, spot]) => cell(t, spot, "bag", off(t) ? "off" : "", off(t) ? ", taken off" : `, goes on at level ${t.level}`)).join("")}</section>
      ${skills.length ? `<section class="skills"><h3>Skills at this level</h3>${skills.map(k => `<div><b>${esc(k)}</b>${on.filter(t => t.skill === k).map(t => box(t, fresh(t) ? "now" : "", "")).join("")}</div>`).join("")}</section>` : ""}`; }
  function want() { const left = R.things.filter(t => !have(t)), same = new Map(); for (const t of left) { const e = same.get(t.name) || same.set(t.name, { t, n: 0, open: false }).get(t.name); if (t.kind === "currency") { e.n += t.qty || 0; e.open ||= t.qty == null; } else e.n++; }
    return `<section class="want"><div class="head"><h2>Still to get</h2><span class="dim">${R.things.length - left.length} of ${R.things.length} in the tab</span></div>${left.length ? [...same.values()].map(({ t, n, open }) => `<div class="line">${pic(t.art)}<div><b>${n > 1 ? `${n} ` : ""}${esc(t.name)}</b><small class="dim">${open ? "Amount not decided yet" : t.kind === "currency" ? esc(t.note) : `Goes on at level ${t.level}`}</small></div><button class="btn" data-copy="${esc(t.name)}" aria-label="Copy the name ${esc(t.name)}">Copy name</button>${buy(t)}</div>`).join("") : `<p>Everything is in the tab. You’re ready to start.</p>`}</section>`; }

  // --- the line that says what to do ---
  const list = names => names.length < 2 ? names.join("") : names.slice(0, -1).join(", ") + " and " + names.at(-1);
  function says() { const s = steps[at], gear = R.things.filter(t => t.kind === "gear" && fresh(t)), gems = R.things.filter(t => t.skill && fresh(t)), put = [gear.length ? `Put on ${list(gear.map(t => t.second === t.level ? `${t.name} in weapon set 2` : t.name))}` : "", gems.length ? `${gear.length ? "socket" : "Socket"} ${many(gems.length, "gem")} into ${list([...new Set(gems.map(t => t.skill))])}` : ""].filter(Boolean).join(" and ");
    const used = R.things.filter(t => t.kind === "currency" && t.level > 1 && fresh(t)), use = used.length ? `use ${list([...new Set(used.map(t => t.name))].map(n => `${used.filter(t => t.name === n).reduce((s, t) => s + (t.qty || 1), 0)} ${n}`))}` : "", gone = gear.map(t => by(t.replaces)).filter(Boolean), room = R.acts.find(a => a.act === s.act).room;
    const shift = R.things.filter(moved), all = [put.charAt(0).toLowerCase() + put.slice(1), shift.length ? `move ${list(shift.map(t => t.name))} to weapon set 2` : "", use].filter(Boolean).join(", then ");
    if (s.visit) return [`${s.name}: take out the ${many(s.take.length, "marked thing")}`, `${put ? put + ". " : ""}${s.take.some(t => t.level > s.level) ? `Carry the rest: at least ${room} of 60 squares stay free.` : ""}`];
    return [`Level ${s.level}: ${all}`, !gear.length && !gems.length && used.length ? `${used[0].note}.` : gone.length ? `Takes off ${list(gone.map(t => t.name))}.` : "Everything is already in your inventory."]; }

  function draw() { if (!R) return; hide(); const pack = mine.mode === "pack", [head, sub] = pack ? ["Press each thing once it is in the tab", "Red squares are still missing."] : says(), on = el.dataset.on, scroll = el.querySelector(".steps")?.scrollLeft || 0;
    const focus = document.activeElement?.closest?.(".campaign [data-id],.campaign [data-step],.campaign [data-walk],.campaign [data-mode],.campaign .start"), again = focus && focus.classList.contains("start") ? ".start" : focus && ["id", "step", "walk", "mode"].filter(k => focus.dataset[k]).map(k => `[data-${k}="${CSS.escape(focus.dataset[k])}"]`)[0];
    el.innerHTML = `<div class="bar"><div class="seg" role="group" aria-label="What to do"><button data-mode="pack" aria-pressed="${pack}">Fill the tab</button><button data-mode="run" aria-pressed="${!pack}">Play the run</button></div>${runs.length > 1 ? `<select class="start" aria-label="Setup">${runs.map(r => `<option value="${esc(r.id)}" ${r === R ? "selected" : ""}>${esc(r.name)}${r.start ? `, ${esc(r.start)}` : ""}</option>`).join("")}</select>` : ""}
      <div class="says" aria-live="polite"><b>${esc(head)}</b><span>${esc(sub)}</span></div>${pack ? "" : `<div class="walk"><button class="btn" data-walk="-1" ${at ? "" : "disabled"}>Back</button><button class="btn main" data-walk="1" ${at < steps.length - 1 ? "" : "disabled"}>Next</button></div>`}</div>
      ${pack ? "" : `<div class="steps">${R.acts.filter(a => steps.some(s => s.act === a.act)).map(a => `<section><h3>${esc(a.name || `Act ${a.act}`)}</h3><div>${steps.map((s, i) => s.act === a.act ? `<button data-step="${i}" ${i === at ? 'aria-current="step"' : ""} aria-label="${s.visit ? `${s.name}, visit the stash` : `Level ${s.level}`}">${s.visit ? "Stash" : s.level}</button>` : "").join("")}</div></section>`).join("")}</div>`}
      <div class="seg which" role="group" aria-label="Panel"><button data-on="stash" aria-pressed="${on === "stash"}">Stash</button><button data-on="bag" aria-pressed="${on === "bag"}">${pack ? "Still to get" : "Inventory"}</button></div>
      <div class="pair">${stash()}${pack ? want() : bag()}</div>${R.settled || !R.note ? "" : `<p class="note">${esc(R.note)}</p>`}`;
    const bar = el.querySelector(".steps"); if (bar) { bar.scrollLeft = scroll; const c = bar.querySelector("[aria-current]"), a = c.offsetLeft - bar.offsetLeft; if (a < bar.scrollLeft || a + c.offsetWidth > bar.scrollLeft + bar.clientWidth) bar.scrollLeft = a - bar.clientWidth / 3; }
    if (again) el.querySelector(again)?.focus({ preventScroll: true }); }

  // --- the item's text, as in the game, with its part in the plan under it ---
  function tip(t, from, hold) { hide(); shown = t; held = hold; const two = HEAD[t.rarity] && t.name !== t.base, d = document.createElement("div"), art = s => `url(campaign/${t.rarity}-${s}.webp)`, lines = [];
    if (t.needs > 1) lines.push(`<p>Requires: Level ${t.needs}</p>`); if (t.kind === "support") lines.push(`<p>Support Gem</p>`); if (t.kind === "currency") lines.push(`<p>Stack Size: ${t.qty ?? "?"}</p>`);
    if (t.skills?.length) lines.push(...t.skills.map(s => `<p class="mod">Grants Skill: ${esc(s)}</p>`));
    const mods = t.text.map(m => m === "Corrupted" ? `<p class="bad">Corrupted</p>` : `<p class="${t.kind === "gear" ? "mod" : ""}">${esc(m)}</p>`).join("");
    const plan = [t.kind === "currency" ? (t.of ? `${t.of} in all. ${t.note}` : `${t.note}. Amount not decided yet.`) : t.skill ? `Goes into ${t.skill} at level ${t.level}.` : `Put on at level ${t.level}${by(t.replaces) ? `, in place of ${by(t.replaces).name}` : ""}.`, t.second ? t.second > t.level ? `Goes into weapon set 2 at level ${t.second}.` : "In weapon set 2." : "", t.out ? `Comes off at level ${t.out}.` : "",
      t.kind === "gear" ? R.things.filter(g => g.skill && t.skills?.some(s => s.endsWith(g.skill)) && !g.out).map(g => g.name).reduce((s, n, i, a) => i ? s : `Supports: ${a.join(", ")}.`, "") : "", t.kind === "currency" ? "" : t.note].filter(Boolean);
    d.className = `tip r-${t.rarity} ${two ? "two" : ""} ${hold ? "held" : ""}`; d.style.cssText = `--l:${art("left")};--m:${art("middle")};--rr:${art("right")}`;
    d.innerHTML = `<header>${esc(t.name)}${two ? `<span>${esc(t.base)}</span>` : ""}</header><button class="shut" aria-label="Close">×</button><div class="body">${lines.join("")}${lines.length && mods ? "<hr>" : ""}${mods}${t.flavour ? `<hr><em>${esc(t.flavour).replace(/\n/g, "<br>")}</em>` : ""}</div><div class="plan">${plan.map(p => `<p>${esc(p)}</p>`).join("")}${hold ? `<div class="row"><button class="btn" data-copy="${esc(t.name)}">Copy name</button>${buy(t) || (have(t) ? "<span>You have this.</span>" : "")}</div>` : ""}</div>`;
    el.append(d); const r = from.getBoundingClientRect(), w = d.offsetWidth, h = d.offsetHeight, right = r.right + 8 + w <= innerWidth; // beside the item, on the side with room, never over it
    d.style.left = Math.max(8, right ? r.right + 8 : r.left - 8 - w) + "px"; d.style.top = Math.max(64, Math.min(r.top, innerHeight - h - 8)) + "px"; }
  function hide() { el.querySelector(".tip")?.remove(); shown = null; held = false; }
  const thing = e => { const b = e.target.closest?.(".item"); return b && [by(b.dataset.id), b]; };
  const step = i => { at = Math.max(0, Math.min(steps.length - 1, i)); mine.steps[R.id] = steps[at].id; look(); tab = steps[at].visit ? Math.min(...steps[at].take.map(t => t.tab), R.tabs.length - 1) : tab; if (matchMedia("(max-width:859px)").matches) el.dataset.on = steps[at].visit ? "stash" : "bag"; save(); draw(); };
  el.addEventListener("pointerover", e => { if (e.pointerType !== "mouse" || held) return; const hit = thing(e); if (!hit) return shown && hide(); if (hit[0] !== shown) tip(...hit, false); });
  el.addEventListener("pointerleave", () => { if (!held) hide(); });
  el.addEventListener("focusin", e => { const hit = e.target.matches(":focus-visible") && thing(e); if (hit && !held) tip(...hit, false); });
  el.addEventListener("click", e => { const b = e.target.closest("button"), d = b?.dataset; if (!b) { if (held && !e.target.closest(".tip")) hide(); return; }
    if (d.copy) return ctx.copy(d.copy, `Copied ${d.copy}`); if (b.classList.contains("shut")) return hide();
    if (d.mode) { mine.mode = d.mode; save(); return draw(); } if (d.on) { el.dataset.on = d.on; return draw(); } if (d.set) { set = +d.set; draw(); return el.querySelector(`[data-set="${set}"]`).focus({ preventScroll: true }); } if (d.tab) { tab = +d.tab; return draw(); } if (d.step) return step(+d.step); if (d.walk) return step(at + +d.walk);
    const hit = thing(e); if (!hit) return; const [t] = hit;
    if (mine.mode === "pack") { const k = t.key, was = mine.have[k]; mine.have[k] = !have(t); save(); draw(); return ctx.toast(mine.have[k] ? `${t.name} is in the tab.` : `${t.name} is still to get.`, () => { if (was === undefined) delete mine.have[k]; else mine.have[k] = was; save(); draw(); }); }
    if (held && shown === t) hide(); else tip(t, hit[1], true); });
  el.addEventListener("change", e => { if (!e.target.matches(".start")) return; ctx.go("campaign", e.target.value); });
  addEventListener("keydown", e => { if (el.hidden || !R || e.ctrlKey || e.metaKey || e.altKey || e.target.closest?.("input,textarea,select,dialog")) return; if (e.key === "Escape") return hide(); const n = { ArrowRight: 1, ArrowLeft: -1 }[e.key]; if (n && mine.mode === "run") { e.preventDefault(); step(at + n); } });
  addEventListener("scroll", () => { if (shown && !held) hide(); }, { passive: true });

  ctx.watch(FILE, d => { lost = false; runs = d.runs.map(r => ({ ...r, pictures: d.pictures })); read(); draw(); ctx.changed(); }).catch(() => { if (R) return; lost = true; el.innerHTML = `<div class="empty"><p>No campaign run is laid out yet, or the app couldn’t read it just now.</p></div>`; });
  return { route(parts = []) { const id = parts.join("--"); ctx.title("Campaign stash"); if (id && id !== mine.setup) { mine.setup = id; tab = 0; if (R) { read(); save(); } } if (R) draw(); }, search: () => !R ? [] : R.things.filter(t => t.kind === "gear").map(t => ({ title: t.name, sub: `Goes on at level ${t.level}`, parts: ["campaign"] })), home: () => ({ waiting: !R && !lost }) };
} };
}
