/* The Gear tab: Views.gear. What the owner has, by slot, each item with its rolls. A build counts these as free (tools/owned.py).
   It holds no data. app/gear/gear.json in the private folder has the items and pictures, written by owned.py. Items saved with the recorder
   (lists/<id> in the store) show at once, before owned.py has read them. What the owner marks as gone is prefs/gear = { gone: { <id>: time } }. */
{
const FILE = "app/gear/gear.json", esc = s => String(s ?? "").replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`), FEW = 6;
const ORDER = ["Weapons", "Off hands", "Helmets", "Body Armour", "Gloves", "Boots", "Amulets", "Rings", "Belts", "Flasks", "Charms", "Jewels", "Other"], LABEL = { "Body Armour": "Body armour" };
const CLASS = [[/quiver|shield|buckler|foci|focus|targe/i, "Off hands"], [/helmet/i, "Helmets"], [/body armour/i, "Body Armour"], [/glove/i, "Gloves"], [/boot/i, "Boots"], [/amulet/i, "Amulets"], [/ring/i, "Rings"], [/belt/i, "Belts"], [/flask/i, "Flasks"], [/charm/i, "Charms"], [/jewel/i, "Jewels"],
  [/wand|sta[fv]|bow|sword|mace|axe|spear|flail|dagger|claw|sceptre|talisman|trap/i, "Weapons"]];
// The same item gets the same id here and in owned.py: a hash of its text, line by line.
const idOf = async text => { const t = text.trim().split(/\r?\n/).map(l => l.trim()).join("\n"); if (!crypto.subtle) return t; const h = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(t)); return [...new Uint8Array(h)].slice(0, 5).map(b => b.toString(16).padStart(2, "0")).join(""); };
function read(text) { const parts = text.trim().split(/^-{4,}\s*$/m).map(p => p.split(/\r?\n/).map(l => l.trim()).filter(Boolean)), head = parts[0] || [], of = k => head.find(l => l.startsWith(k + ": "))?.slice(k.length + 2) || "", names = head.filter(l => !/^(Item Class|Rarity):/.test(l)); if (!of("Rarity") || !names.length) return null;
  const top = [], mods = [], marked = /^\{/m.test(text); let kind = "";
  for (const p of parts.slice(1)) { kind = ""; for (const l of p) { if (l.startsWith("{")) { kind = /implicit|enchant|enhancement|rune/i.test(l.split('"')[0]) ? "top" : "mod"; continue; } if (l.startsWith("(") || l !== "Corrupted" && l !== "Mirrored" && (/^(?!Grants Skill|Bonded)[\w' ()]+:( |$)/.test(l) || !/\d|^Grants Skill/.test(l) && !kind)) continue;
    const tag = /\s*\((implicit|enchant|rune|fractured|desecrated|crafted)\)$/.exec(l), plain = l.replace(/\s*\((implicit|enchant|rune|fractured|desecrated|crafted)\)$/, "").replace(/(\d)\(-?[\d.]+(--?[\d.]+)?\)/g, "$1").replace(/ — Unscalable Value$/, "").replace("+-", "-"); if (marked && !kind && !tag && !/^(Grants Skill|Corrupted$|Mirrored$)/.test(l)) continue; if (kind && !tag && /^[a-z]/.test(plain)) { const to = kind === "top" ? top : mods; to.push(((to.pop() || "") + " " + plain).trim()); continue; } (kind === "top" || tag && /implicit|enchant|rune/.test(tag[1]) ? top : mods).push(plain); } }
  return { name: names[0], base: names[1] || "", rarity: of("Rarity").toLowerCase(), group: CLASS.find(([r]) => r.test(of("Item Class")))?.[1] || "Other", top, mods, copy: text, worn_by: "", class: "" }; }

Views.gear = { mount(el, ctx) {
  let file = null, bad = false, fresh = [], group = "", words = "", open = "", gone = {}, dirty = false, saving = null;
  const all = () => { const out = (file?.items || []).map(x => ({ ...x })), ids = new Set(out.map(x => x.id)), dead = new Set(file?.gone || []);
    for (const x of fresh) { if (ids.has(x.id) || dead.has(x.id)) continue; const same = out.find(y => !y.copy && y.name === x.name && (!y.base || !x.base || y.base === x.base)); if (same) Object.assign(same, { id: x.id, copy: x.copy, top: x.top, mods: x.mods, at: x.at }); else { out.push(x); ids.add(x.id); } }
    return out.filter(x => !(gone[x.id] && gone[x.id] > (x.at || ""))).sort((a, b) => ORDER.indexOf(a.group) - ORDER.indexOf(b.group) || b.mods.length - a.mods.length || a.name.localeCompare(b.name)); };
  function save() { dirty = true; clearTimeout(saving); saving = setTimeout(async () => { try { const d = await ctx.db; if (!d) throw 0; await d.doc("prefs/gear").set({ gone: { ...gone } }); dirty = false; } catch { ctx.toast("That isn’t saved. Try again when you’re online."); } }, 300); }

  const bold = t => esc(t).replace(/[+\-]?\d[\d.,]*%?/g, (m, i, s) => s[i - 1] === "#" ? m : `<b>${m}</b>`); // the numbers stand out, except in an escaped character
  const line = t => `<li>${bold(t)}</li>`;
  function row(x) { const on = open === x.id, state = x.mods.filter(m => m === "Corrupted" || m === "Mirrored"), mods = x.mods.filter(m => !state.includes(m)), shown = on || mods.length === FEW + 1 ? mods : mods.slice(0, FEW), more = mods.length - shown.length, src = file?.pictures?.[x.art];
    const none = !x.mods.length && !x.top.length && x.rarity !== "normal";
    return `<article class="${on ? "on" : ""}"><button class="it" data-id="${esc(x.id)}" aria-expanded="${on}"><span class="pic">${src ? `<img src="${src}" alt="">` : ""}</span><span class="who"><b class="r-${esc(x.rarity)}">${esc(x.name)}</b>${x.base ? `<small>${esc(x.base)}</small>` : ""}${x.worn_by ? `<small>On your ${esc(x.class || x.worn_by)}</small>` : ""}${x.account ? `<small>${esc(x.account)}</small>` : ""}${state.map(s => `<small class="bad">${s}</small>`).join("")}</span>
      <span class="rolls">${none ? `<small>Rolls not recorded yet</small>` : ""}${on && x.top.length ? `<ul class="top">${x.top.map(line).join("")}</ul>` : ""}<ul>${shown.map(line).join("")}</ul>${more ? `<small>${more} more</small>` : ""}</span></button>
      ${on ? `<div class="row do">${x.copy ? `<button class="btn" data-do="copy">Copy item</button>` : ""}<button class="btn" data-do="gone">I don’t have it any more</button></div>` : ""}</article>`; }
  function list() { const items = all(), w = words.toLowerCase().split(/\s+/).filter(Boolean), hit = items.filter(x => (!group || x.group === group) && w.every(v => `${x.name} ${x.base} ${x.top.join(" ")} ${x.mods.join(" ")}`.toLowerCase().includes(v)));
    const groups = ORDER.filter(g => items.some(x => x.group === g)); if (group && !groups.includes(group)) { group = ""; return list(); }
    el.querySelector(".kinds").innerHTML = ["", ...groups].map(g => `<button data-group="${esc(g)}" aria-pressed="${g === group}">${esc(LABEL[g] || g || "All")}</button>`).join("");
    el.querySelector(".lead").textContent = `${items.length} item${items.length === 1 ? "" : "s"}. A build that uses one of them counts it as free.`;
    el.querySelector(".items").innerHTML = ORDER.filter(g => hit.some(x => x.group === g)).map(g => `<section class="card"><h2>${esc(LABEL[g] || g)}</h2>${hit.filter(x => x.group === g).map(row).join("")}</section>`).join("") || `<div class="empty"><p>${bad && !file ? "Your gear couldn’t be read. Open the page again in a moment." : items.length ? "Nothing you own matches that." : "Nothing here yet."}</p></div>`; }
  function draw() { // The recorder stands from the start: it must work also when the gear can't be read.
    if (!el.querySelector(".items")) { el.innerHTML = `<p class="lead dim"></p><p class="dim how">To add gear: press Run, press Ctrl+C on each item in the game, then press Save here.</p><div class="rec"></div><div class="bar"><input type="search" placeholder="Search a name or modifier" aria-label="Search your gear"></div><div class="kinds" role="group" aria-label="Slot"></div><div class="items"></div>`; el.querySelector("input").value = words;
      if (window.Recorder) window.Recorder.mount(el.querySelector(".rec"), ctx); }
    if (!file) { el.querySelector(".items").innerHTML = `<div class="skeleton"></div>`; if (!bad) return; }
    list(); }

  el.addEventListener("input", e => { if (e.target.type === "search" && !e.target.closest(".rec")) { words = e.target.value; list(); } });
  el.addEventListener("click", e => { const b = e.target.closest("button"); if (!b || b.closest(".rec")) return; const d = b.dataset;
    if (d.group !== undefined) { group = d.group; list(); return el.querySelector(`[data-group="${CSS.escape(group)}"]`)?.focus({ preventScroll: true }); }
    if (d.id) { open = open === d.id ? "" : d.id; list(); return el.querySelector(`[data-id="${CSS.escape(d.id)}"]`)?.focus({ preventScroll: true }); }
    const x = all().find(x => x.id === open); if (!x) return;
    if (d.do === "copy") return ctx.copy(x.copy, `Copied ${x.name}`);
    if (d.do === "gone") { const was = gone[x.id]; gone[x.id] = new Date().toISOString(); open = ""; save(); list(); ctx.changed?.(); ctx.toast(`${x.name} is off your list.`, () => { if (was) gone[x.id] = was; else delete gone[x.id]; save(); list(); ctx.changed?.(); }); } });

  ctx.watch(FILE, d => { file = d; bad = false; draw(); ctx.changed?.(); }).catch(() => { bad = !file; draw(); });
  (async () => { try { const db = await ctx.db, s = await db?.doc("prefs/gear").get(); if (s?.exists && !dirty) { gone = { ...(s.data().gone || {}) }; draw(); } } catch {} })();
  (async () => { try { const db = await ctx.db; db?.collection("lists").onSnapshot(async s => { const got = []; for (const doc of s.docs) { const l = doc.data(); if (l.savedAt && l.kind !== "craft") for (const i of l.items || []) { const x = read(i.text || ""); if (x) got.push({ ...x, id: await idOf(i.text), at: i.at || "" }); } } fresh = got; draw(); ctx.changed?.(); }, () => {}); } catch {} })();
  draw();
  return { route() { draw(); }, home: () => ({ waiting: !file && !bad }), search: () => all().map(x => ({ title: x.name, sub: x.base, parts: ["gear"] })) };
} };
}
