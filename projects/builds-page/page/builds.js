/* The builds part of the owner's app: find a build, open it, put two or three side by side.
   It holds no builds. Everything comes from build-gallery/data/ (tools/build_data.py writes it), read through ctx.read. */
(() => {
const DATA = 'build-gallery/data/';
const E = s => String(s ?? '').replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const M = (a, f) => (a || []).map((x, i) => f(x, i)).join('');
const num = n => n >= 1e6 ? (n / 1e6).toFixed(n < 9.995e6 ? 2 : 1) + 'M' : n >= 1e4 ? (n / 1e3).toFixed(n < 1e5 ? 1 : 0) + 'k' : n >= 1e3 ? (n / 1e3).toFixed(1) + 'k' : String(Math.round(n));
const safe = s => /^data:image\/webp;base64,[\w+/=]+$/.test(s || '') ? s : '';
const store = { get: k => { try { return JSON.parse(localStorage.getItem('builds-' + k)); } catch { return null; } }, set: (k, v) => { try { localStorage.setItem('builds-' + k, JSON.stringify(v)); } catch { } } };

/* the owner's minimums for a build, from the table owner_bar through index.json; the numbers here stand in until it is read. How well it clears a map has no number */
const least = { damage: 20e6, life: 40e3, speed: 10, rarity: 100, resistance: 75 }, short = n => n >= 1e6 ? n / 1e6 + 'M' : n >= 1e4 ? n / 1e3 + 'k' : String(n);
const LEAST = [['Damage', v => dmg(v) >= least.damage, () => short(least.damage)], ['Effective life', v => v.ehp >= least.life, () => short(least.life)], ['Travel speed', v => v.speed >= least.speed, () => least.speed + ' m/s'],
  ['Item rarity', v => v.rarity >= least.rarity, () => least.rarity + '%'], ['Fire, cold and lightning resistance', v => Math.min(...v.res.slice(0, 3)) >= least.resistance, () => least.resistance + '%']];
const dmg = v => v.boss ?? v.dps;
const meets = v => LEAST.every(([, ok]) => ok(v));
const STATES = { passed: ['ok', 'Checked'], conditional: ['warn', 'Conditional'], unchecked: ['hot', 'Not checked'], failed: ['hot', 'Failed its check'], dropped: ['hot', 'Dropped'] };
const stateOf = (b, v) => b.dropped ? 'dropped' : b.fault ? 'unchecked' : v.state;
const chip = s => `<span class="chip ${STATES[s][0]}">${STATES[s][1]}</span>`;
const TABS = [['overview', 'Play'], ['gear', 'Gear'], ['passives', 'Tree'], ['numbers', 'Numbers']];
const DOLL = [['Weapon 1', 'Weapon', 'tall'], ['Helmet', 'Helmet', 'tall'], ['Weapon 2', 'Off hand', 'tall'], ['Ring 1', 'Ring', ''], ['Body Armour', 'Body', 'tall'], ['Ring 2', 'Ring', ''], ['Gloves', 'Gloves', ''], ['Amulet', 'Amulet', ''], ['Boots', 'Boots', ''], ['Flask 1', 'Life flask', ''], ['Belt', 'Belt', ''], ['Flask 2', 'Mana flask', '']];
const slotName = s => s.replace('Weapon 1', 'Main hand').replace('Weapon 2', 'Off hand').replace(' Swap', ', second weapon set').replace(' Set 3', ', third weapon set');

function mount(root, ctx) {
root.classList.add('builds');
root.innerHTML = '<div class="stack" id="b-main"></div><div id="b-tip" popover role="dialog" aria-label="Item or skill"></div>';
const $ = id => root.querySelector('#' + id), main = $('b-main');
let index = null, D = null, B = null, V = null, at_ = 0, tab = 'overview', picked = {}, asked = 0, tree = null, chosen = store.get('compare') || [];
const F = { q: '', cls: '', sort: 'damage', only: [], ...store.get('list') };
let first = null; const got = new Map(), fresh = new Map(); // build -> the mark it was read at: a newer mark means its file changed
const load = async () => { first ||= new Promise((ok, no) => { const began = Date.now(); ctx.watch(DATA + 'index.json', d => { index = d; Object.assign(least, d.least); ok(); if (view === 'list' && $('b-list')) listBody(); if (view === 'build' && B && Date.now() - began < 15000 && byId(B.id)?.mark !== fresh.get(B.id)) { B = null; route(route_); } }).catch(e => { if (index) return; first = null; no(e); }); }); await first; }; // the list on this device first, and the build that is open again when it has changed
const whole = async id => { const now = byId(id).mark, old = fresh.has(id) && fresh.get(id) !== now, d = await ctx.read(`${DATA}builds/${id}.json`, old, now); fresh.set(id, now); return d; };
const byId = id => index.builds.find(b => b.id === id);
const pic = n => { const s = D && safe(D.img[n]); return s ? `<img src="${s}" alt="">` : ''; };
const icon = b => `<span class="b-pic">${safe(b.pic) ? `<img src="${safe(b.pic)}" alt="">` : ''}</span>`;
const inTray = (id, v) => chosen.some(c => c === `${id}.${v}`);

/* ---- the list ---- */
const SORTS = { damage: ['Most damage', v => -dmg(v)], life: ['Most effective life', v => -v.ehp], speed: ['Fastest', v => -(v.speed || 0)], rarity: ['Most rarity', v => -v.rarity], name: ['Name', (v, b) => b.name] };
const making = b => !b.dropped && (b.making || Math.max(...b.v.map(v => v.lvl)) < 90); // no version for the endgame yet
const ONLY = { yours: ['Yours', b => b.yours || making(b)], meets: ['Meets your minimums', b => b.v.some(meets)], one: ['One button on maps', b => /^one\b/i.test(b.buttons || '')], passed: ['Passed its check', b => ['passed', 'conditional'].includes(stateOf(b, b.v[b.main]))], dropped: ['Dropped builds', b => b.dropped] };
const shownVersion = b => { const k = F.only.includes('meets') ? b.v.findIndex(meets) : b.main; return k < 0 ? b.main : k; };
function found() {
  const words = F.q.toLowerCase().split(/\s+/).filter(Boolean);
  const rows = index.builds.filter(b => (!!b.dropped === F.only.includes('dropped')) && F.only.every(k => ONLY[k][1](b)) && (!F.cls || b.classes.includes(F.cls)) &&
    words.every(w => [b.name, b.cls, b.sub, b.skill, b.buttons, ...b.classes, ...b.v.map(v => v.name)].join(' ').toLowerCase().includes(w)));
  const by = SORTS[F.sort][1];
  return rows.map(b => [b, shownVersion(b)]).sort(([a, i], [b, j]) => { const x = by(a.v[i], a), y = by(b.v[j], b); return x < y ? -1 : x > y ? 1 : 0; });
}
const pace = v => v.speed ? (+v.speed).toFixed(1).replace('.0', '') + ' m/s' : 'unknown';
const mark = (ok, text) => ok ? `<span class="good">${text}</span>` : text;
const damage = (b, v) => b.boss_words && v === b.v[b.main] ? E(b.boss_words) : num(dmg(v));
const lower = v => v.low ? `<p class="b-low"><b>${num(v.low[0])}</b> if ${E(v.low[1])}</p>` : '';
const COLUMNS = [['damage', 'Damage', (v, b) => mark(LEAST[0][1](v), damage(b, v)) + (v.low ? `<small class="b-low" title="${num(v.low[0])} if ${E(v.low[1])}">or ${num(v.low[0])}</small>` : '')], ['life', 'Eff. life', v => mark(LEAST[1][1](v), num(v.ehp))], ['speed', 'Speed', v => mark(v.speed && LEAST[2][1](v), pace(v))], ['rarity', 'Rarity', v => mark(LEAST[3][1](v), Math.round(v.rarity) + '%')]];
const link = (b, k) => `<a href="${E(ctx.href('builds', b.id, 'overview', k + 1))}">${E(b.name)}</a>`;
function row([b, k]) {
  const v = b.v[k], on = inTray(b.id, k), s = stateOf(b, v), sort = COLUMNS.some(([c]) => c === F.sort) ? F.sort : 'damage';
  return `<div class="b-row ${on ? 'on' : ''}">${icon(b)}<div class="b-name">${link(b, k)}<small>${E(b.cls)}${b.v.length > 1 ? `, ${b.v.length} versions` : ''}</small>${['unchecked', 'failed', 'dropped'].includes(s) ? chip(s) : ''}</div><p>${E(b.dropped || b.buttons || b.sub || '')}</p>
${M(COLUMNS, ([c, title, show]) => `<div class="b-cell ${c === sort ? 'now' : ''}" aria-label="${title}">${show(v, b)}</div>`)}<button class="btn icon" data-compare="${E(b.id)}.${k}" aria-pressed="${on}" aria-label="Compare ${E(b.name)}" title="${on ? 'Chosen to compare' : 'Compare'}"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${on ? 'M5 12l5 5 9-11' : 'M12 5v14M5 12h14'}"/></svg></button></div>`;
}
const underway = ([b, k]) => `<div class="card b-making">${icon(b)}<div class="b-name">${link(b, k)}<small>${E(b.cls)}</small><p>${E(b.making || `Ready up to level ${Math.max(...b.v.map(v => v.lvl))} so far`)}</p></div></div>`;
function tray() {
  if (!chosen.length) return '';
  const names = chosen.map(c => { const i = c.lastIndexOf('.'), b = byId(c.slice(0, i)); return b?.name; }).filter(Boolean);
  return `<div class="b-tray" role="status"><span>${E(names.join(', '))}</span><span class="row"><button class="btn quiet" data-clear>Clear</button><button class="btn main" data-open-compare ${chosen.length < 2 ? 'disabled' : ''}>${chosen.length < 2 ? 'Choose one more' : `Compare ${chosen.length}`}</button></span></div>`;
}
function listBody() {
  const rows = found(), top = rows.filter(([b]) => making(b)), rest = rows.filter(([b]) => !making(b)), more = F.only.filter(k => k !== 'yours').length;
  $('b-under').innerHTML = top.length ? `<h2>Being made <span class="dim">${top.length}</span></h2><div class="b-makings">${M(top, underway)}</div>` : '';
  $('b-list').innerHTML = rest.length ? M(rest, row) : top.length ? '' : `<div class="empty"><p>No build fits these filters.</p><button class="btn" data-reset>Clear the filters</button></div>`;
  $('b-heads').hidden = !rest.length; $('b-what').textContent = F.only.includes('dropped') ? 'Dropped builds' : F.only.includes('yours') ? 'Your builds' : more || F.cls || F.q ? 'Builds that fit' : 'All builds'; $('b-count').textContent = rest.length;
  $('b-tray').innerHTML = tray(); $('b-more').textContent = more ? `Filters: ${more}` : 'Filters'; $('b-sort').value = F.sort;
  for (const p of root.querySelectorAll('[data-only]')) p.setAttribute('aria-pressed', F.only.includes(p.dataset.only));
  for (const p of root.querySelectorAll('[data-sort]')) p.setAttribute('aria-pressed', F.sort === p.dataset.sort);
}
function list() {
  ctx.title('Builds');
  const classes = [...new Set(index.builds.flatMap(b => b.classes))].sort();
  main.innerHTML = `<div class="b-tools"><input id="b-q" type="search" placeholder="Search builds, skills or classes" aria-label="Search builds" value="${E(F.q)}"><button class="btn" data-only="yours" aria-pressed="false">Yours</button><select id="b-cls" aria-label="Class"><option value="">All classes</option>${M(classes, c => `<option ${c === F.cls ? 'selected' : ''}>${E(c)}</option>`)}</select>
<details class="b-filters"><summary id="b-more">Filters</summary><div class="card">${M(Object.entries(ONLY).filter(([k]) => k !== 'yours'), ([k, [t]]) => `<button class="btn" data-only="${k}" aria-pressed="false">${t}</button>`)}</div></details></div>
<section class="stack" id="b-under"></section>
<section class="b-table"><div class="b-heads" id="b-heads"><h2><span id="b-what"></span> <span class="dim" id="b-count" role="status"></span></h2>${M(COLUMNS, ([k, t]) => `<button data-sort="${k}" aria-label="Sort by ${t}">${t}</button>`)}<select id="b-sort" aria-label="Sort by">${M(Object.entries(SORTS), ([k, [t]]) => `<option value="${k}">${t}</option>`)}</select></div><div id="b-list"></div></section><div id="b-tray" style="display:contents"></div>
<p class="dim">Green reaches your minimum: ${LEAST.slice(0, 4).map(l => l[2]()).join(', ')}. Damage is the average on a boss where we have one, else Full DPS. The amber number is the damage if something nobody has tested turns out false.</p>`;
  listBody();
}

/* ---- one build ---- */
const called = i => i.r === 'rare' && i.b ? i.b : i.n; // a rare's own name says nothing
const facts = v => Object.entries(v.facts || {});
const onBoss = v => { const x = v.facts?.['Average on a boss'] || ''; return /^[\d.]+[kM]?(, estimate)?$/.test(x) ? '' : x; }; // what the boss number at the top counts, when it isn't plain
const card = (k, slot) => { const i = D.items[k]; return `<article class="item ${E(i.r)}"><header><div><small>${E(slot)}</small><b>${E(called(i))}</b>${called(i) === i.b ? '' : `<small>${E(i.b)}</small>`}</div>${pic(i.i)}</header><ul>${M(i.l, l => l === '' ? '</ul><hr><ul>' : `<li class="${E(l[0])}">${E(l[1])}</li>`)}</ul></article>`; };
function status(brief) {
  const c = D.build.checks[at_], s = stateOf(B, { state: c.state }), why = B.dropped || B.fault || c.why || '', rests = c.rests || [];
  const say = { passed: 'It passed the final check in Path of Building.', conditional: 'It passed the final check, but its numbers need these things to be true.', unchecked: 'Don’t trust these numbers yet.', failed: 'The final check found a problem.', dropped: 'This build was dropped.' }[s];
  const KINDS = { open: ['Nobody has tested this', 'If true', 'If not'], text: ['The game’s text says so', 'If true', 'If not'], upkeep: ['Changes during the fight', 'All the time', 'Never'] };
  const lines = M(Object.entries(KINDS), ([kind, [title, yes, no]]) => { const some = rests.filter(r => r.kind === kind); return some.length ? `<div class="b-lean"><h3>${title}</h3><ul>${M(some, r => `<li><span>${E(r.about)}</span>${r.no ? `<span class="b-if"><span>${yes} <b>${num(r.yes)}</b></span><span>${no} <b>${num(r.no)}</b></span></span>` : ''}</li>`)}</ul></div>` : ''; });
  return `<div class="b-note ${{ passed: 'fine', conditional: '' }[s] ?? 'bad'}"><div class="row">${chip(s)}<b>${say}</b></div>${why ? `<p>${E(why[0].toUpperCase() + why.slice(1))}${/[.!?]$/.test(why) ? '' : '.'}</p>` : ''}${brief && (c.faults?.length || lines) ? '<p>The details are under Numbers.</p>' : ''}${!brief && c.faults?.length ? `<ul class="b-faults">${M(c.faults, f => `<li>${E(f)}</li>`)}</ul>` : ''}${brief ? '' : lines}</div>`;
}
const FILES = { pob: ['Path of Building file', '<button class="btn" data-get="code">Copy the code</button>'], game: ['In-game planner file', ''] };
const files = () => M(D.has || [], ([kind, name], k) => `<div class="b-file"><div><b>${E(name.replace(/( - dev)?\.\w+$/, ''))}</b><small class="dim">${FILES[kind][0]}</small></div><div class="row" data-file="${k}">${FILES[kind][1]}<button class="btn" data-get="save">Save the file</button></div></div>`);
const ownFile = () => { const pob = (D.has || []).flatMap(([kind, name], k) => kind === 'pob' ? [[name, k]] : []); return (pob.find(([name]) => name === V.pob) || (pob.length === 1 ? pob[0] : []))[1]; }; // the file this version is in
async function getFile(k, how, button) {
  button.disabled = true;
  try {
    const { code, name } = (await ctx.read(`${DATA}files/${B.id}.json`, fresh.get(B.id) !== got.get(B.id))).files[k]; got.set(B.id, fresh.get(B.id));
    if (how === 'code') return await ctx.copy(code, 'Copied. In Path of Building: Import/Export Build, then paste it');
    const raw = Uint8Array.from(atob(code.replace(/-/g, '+').replace(/_/g, '/')), c => c.charCodeAt(0)), data = await new Response(new Blob([raw]).stream().pipeThrough(new DecompressionStream('deflate'))).text();
    const downloads = await window.claude?.use('downloads'); if (!downloads) return ctx.toast('Saving files isn’t possible here. Copy the code instead.');
    await downloads.save({ filename: name, data }); ctx.toast('Saved');
  } catch (e) { console.warn(e); if (!/declin|cancel|denied/i.test(e?.code || '')) ctx.toast('That file couldn’t be read. Try again.'); }
  finally { button.disabled = false; }
}
/* the skills of a version in the order they are pressed: attacks, then what is turned on once, then what nobody labelled, then what is switched off */
const once = g => /^turn on once/i.test(g.l || '');
function skillsOf() {
  const all = V.groups.map((g, k) => ({ g, k, ...named(g) })).filter(x => x.g.g.length || x.g.num?.length), links = x => x.g.g.filter(y => y[3]).map(y => y[0]).sort().join('|');
  for (const x of all) if (x.bare && links(x)) { const own = all.find(y => !y.bare && !y.g.off && links(y) === links(x)); if (own) { own.first = true; x.into = own.name; } } // PoB's stand-in for what that skill sets off: one line, not two
  const at = ({ g, first }) => first ? 0 : g.off ? 3 : once(g) ? 1 : g.l || g.f || g.m ? 0 : 2;
  return all.filter(x => !x.into).sort((a, b) => at(a) - at(b) || !!b.first - !!a.first || a.k - b.k);
}
const unnamed = () => { const x = skillsOf().find(y => y.first || y.bare); return x ? x.name : 'Other damage'; }; // what PoB counts without a name
/* supports with no skill gem boost a skill an item gives: its name is what the note says after the key, "HOLD SPRINT: Gloomform's explosion. Keep Immolate in" */
function named(g) {
  const gem = g.g.find(x => !x[3])?.[0] || g.num?.[0]?.[0]; if (gem) return { name: gem, note: g.l || '' };
  const said = /^([^:.]+): ([^.]+)(?:\. ?(.*))?$/s.exec(g.l || ''); if (said) return { name: said[2], note: [said[1], said[3]].filter(Boolean).join('. '), bare: true };
  return { name: g.s ? `Skill from ${g.s}` : 'Supports with no skill gem', note: g.l || '', bare: true };
}
const purpose = ({ note, name }) => { const l = note.toLowerCase() === 'main' ? '' : note, at = l.toLowerCase().indexOf(': ' + name.toLowerCase()), end = at + name.length + 2; return at > 0 && !/\w/.test(l[end] || '') ? l.slice(0, at) + l.slice(end) : l.toLowerCase() === name.toLowerCase() ? '' : l; }; // the name stands above it
const sec = n => (n < 1 ? n.toFixed(2) : n.toFixed(n < 10 ? 2 : 1)).replace(/\.?0+$/, '') + ' s';
function figures(name, n, first) {
  const f = [], put = (l, v) => f.push([l, v]), all = V.src.filter(s => s[0] === name).reduce((a, s) => a + s[1], 0);
  if (n.trig) put('Cast', 'By itself');
  for (const [k, l] of [['cast', 'Cast time'], ['attack', 'Attack time'], ['channel', 'Channel time'], ['cd', 'Cooldown'], ['reload', 'Reload']]) if (n[k]) put(l, sec(n[k]));
  if (n.hit) put(n.minion ? 'Minion hit' : 'Average hit', num(n.hit)); if (n.dot) put('Damage a second', num(n.dot)); if (all && first) put('In Full DPS', num(all));
  if (n.crit) { put('Crit chance', Math.round(n.crit) + '%'); put('Crit damage', 'x' + n.multi.toFixed(1)); }
  M(n.cost, ([r, c]) => put(r[0] === '%' ? 'Cost' : r + (r.includes('second') ? '' : ' cost'), num(c) + (r[0] === '%' ? r : ''))); if (n.spirit) put('Spirit held', num(n.spirit));
  if (n.repeats) put('Repeats', +n.repeats.toFixed(1)); if (n.proj) put('Projectiles', +n.proj.toFixed(1)); if (n.radius) put('Radius', n.radius + ' m'); if (n.duration) put('Lasts', sec(n.duration)); if (n.minion_life) put('Minion life', num(n.minion_life));
  return `<dl class="use">${M(f, ([l, v]) => `<div><dt>${E(l)}</dt><dd>${E(v)}</dd></div>`)}</dl>${n.types?.length ? `<p>Hits for ${n.types.map(([k, v]) => n.types.length > 1 ? `${v}% ${E(k)}` : E(k)).join(', ')} damage.</p>` : ''}`;
}
function skillCard({ g, k, name, note, bare }) {
  const nums = new Map(g.num || []), first = V.groups.findIndex(x => x.g[0]?.[0] === name) === k, p = purpose({ note, name });
  const gem = x => {
    const i = D.gems[x[0]], sup = x[3], now = !sup && g.now?.[x[0]], n = !sup && !x[4] && nums.get(x[0]), text = now ? D.said[now[1]] : []; if (n) nums.delete(x[0]);
    return `<div class="g ${sup ? '' : 'main'} g${i.c}">${pic(x[0]) || '<i></i>'}<div><b>${E(x[0])}</b>${sup ? '' : ` <small>Level ${now ? now[0] : x[1]}${now && now[0] !== x[1] ? ` (gem ${x[1]})` : ''}${x[2] ? `, quality ${x[2]}%` : ''}</small>`}${x[4] ? ' <small>(off)</small>' : ''}${x[5] ? '<p>Path of Building does not know this gem.</p>' : ''}${n ? figures(x[0], n, first) : ''}${sup && i.l.length ? `<ul>${M(i.l, l => `<li>${E(l)}</li>`)}</ul>` : i.d ? `<p>${E(i.d)}</p>` : ''}${text.length ? `<ul class="b-said">${M(text, l => `<li>${E(l)}</li>`)}</ul>` : ''}</div></div>`;
  };
  return `<article class="gem">${p || g.off || g.s ? `<p class="b-for">${E([p, g.off && 'Switched off', g.s && `From ${g.s}`].filter(Boolean).join('. '))}</p>` : ''}${bare ? `<div class="g main g0"><i></i><div><b>${E(name)}</b></div></div>` : ''}${M(g.g, gem)}${M([...nums], ([n, x]) => `<div class="g main g0"><i></i><div><b>${E(n)}</b>${figures(n, x, first)}</div></div>`)}</article>`;
}
/* what a press opens: beside the list where there is room, else over the page. A key is "g:<slot>", "j:<jewel>" or "s:<skill group>" */
function told(key) {
  const [kind, at] = [key[0], key.slice(2)];
  if (kind === 's') return skillCard(skillsOf().find(x => x.k === +at));
  const j = kind === 'j' && V.jewels[at], k = j ? j[0] : V.gear[at], has = f => D.items[k].l.some(l => l[0] === f);
  return card(k, j ? (j[1].length > 1 ? `Jewel, ${j[1].length} of these` : 'Jewel') : slotName(at)) + (has('u') || has('b') ? `<div class="b-under">${has('u') ? '<p>* Path of Building does not count this line in its numbers.</p>' : ''}${has('b') ? '<p>Dim Bonded lines only work for a Shaman.</p>' : ''}</div>` : '');
}
const beside = matchMedia('(min-width:1000px)'), side = () => { root.classList.toggle('b-side', beside.matches); if (tipAt) tip.hidePopover(); };
beside.addEventListener('change', side);
const exists = key => key && (key[0] === 's' ? skillsOf().some(x => 's:' + x.k === key) : key[0] === 'j' ? V.jewels[key.slice(2)] : V.gear[key.slice(2)] != null);
const press = key => `data-tip="${E(key)}" aria-pressed="${key === picked[tab]}"`;
function choose(b) {
  picked[tab] = b.dataset.tip;
  for (const x of root.querySelectorAll('#b-pane [data-tip]')) x.setAttribute('aria-pressed', x === b);
  $('b-detail').innerHTML = told(picked[tab]); place(true);
}
const detail = keys => { if (!exists(picked[tab])) picked[tab] = keys[0]; return `<section class="b-detail" id="b-detail" aria-label="The one you chose">${keys.length ? told(picked[tab]) : ''}</section>`; };
const box = (h, x, cls = '') => x ? `<section class="card stack ${cls}"><h2>${h}</h2>${x}</section>` : '';
const isBad = () => { const b = byId(B.id); return !['passed', 'conditional'].includes(stateOf(b, b.v[at_])); };
const views = {
overview() {
  const c = V.catch ?? B.catch, loop = V.loop ?? B.loop, btn = V.buttons ?? B.buttons, skills = skillsOf(), side = detail(skills.map(x => 's:' + x.k));
  const steps = (loop?.length ? `<ol class="b-steps">${M(loop, l => `<li><span>${E(l)}</span></li>`)}</ol>` : '') + (btn ? `<p><span class="dim">Buttons on maps</span><br><b>${E(btn)}</b></p>` : '') + (onBoss(V) ? `<p><span class="dim">On bosses</span><br>${E(onBoss(V))}</p>` : ''), how = box('How it plays', loop?.length || btn ? steps : steps + `<p class="dim">The steps${c ? ' aren’t' : ' and the catch aren’t'} written yet. The list of skills says what each one is for.</p>`, 'b-how'), but = box('The catch', c ? `<p>${E(c)}</p>` : steps && '<p class="dim">Not written yet.</p>', 'b-catch');
  return `${isBad() ? status(true) : ''}<div class="b-play">${how}${but}<section class="b-skills" aria-label="Skills"><h2>Skills</h2>${M(skills, x => `<button ${press('s:' + x.k)} class="b-skill ${x.g.off ? 'off' : ''}">${pic(x.name) || `<i class="g${D.gems[x.name]?.c ?? 0}"></i>`}<span><b>${E(x.name)}</b>${purpose(x) || x.g.off || x.g.s ? `<small>${E(purpose(x) || (x.g.off ? 'Switched off' : 'From ' + x.g.s))}</small>` : ''}</span><em>${M(x.g.g.filter(y => y[3]), y => pic(y[0]) || `<i class="g${D.gems[y[0]].c}"></i>`)}</em></button>`)}</section>${side}</div>`;
},
gear() {
  const g = V.gear, used = new Set(DOLL.map(d => d[0])), extra = Object.keys(g).filter(s => !used.has(s)), order = [...DOLL.map(d => d[0]).filter(s => g[s] != null), ...extra], side = detail([...order.map(s => 'g:' + s), ...V.jewels.map((j, k) => 'j:' + k)]);
  const slot = (s, l, c) => { const i = D.items[g[s]]; return `<button class="${c} ${E(i.r)}" ${press('g:' + s)}>${pic(i.i) || `<small>${E(l)}</small>`}<b>${E(called(i))}</b></button>`; };
  return `<div class="b-gear"><div class="doll">${M(DOLL, ([s, l, c]) => g[s] == null ? `<div class="${c}"><small>${l}</small>empty</div>` : slot(s, l, c))}${M(extra, s => { const i = D.items[g[s]]; return `<button class="half ${E(i.r)}" ${press('g:' + s)}><small>${E(slotName(s))}</small><b>${E(called(i))}</b></button>`; })}${M(V.jewels, (j, k) => { const i = D.items[j[0]]; return `<button class="half ${E(i.r)}" ${press('j:' + k)}><small>Jewel${j[1].length > 1 ? `, ${j[1].length} of these` : ''}</small><b>${E(called(i))}</b></button>`; })}</div>${side}</div>`;
},
numbers() {
  const s = V.st, v = byId(B.id).v[at_], src = V.src.filter(x => x[1] >= s.dps * .005), low = LEAST.filter(([, ok]) => !ok(v)), counted = (n = 1) => n === 1 ? '' : n < 1 ? `, counted at ${Math.round(n * 100)}%` : `, counted ${+n.toFixed(1)} times`;
  const own = facts(V).filter(([k]) => k !== 'Travel speed' && (k !== 'Average on a boss' || onBoss(V))), stats = list => `<dl class="b-stats">${M(list, ([k, x]) => `<div><dt>${E(k)}</dt><dd>${E(x)}</dd></div>`)}</dl>`;
  return `${isBad() ? status() : ''}<div class="b-cols"><div class="stack">${box('Where the damage comes from', M(src, x => `<div class="b-bar" style="--w:${Math.min(100, x[1] / s.dps * 100)}%"><span>${E((x[0] || unnamed()).replace('Full DoT DPS', 'Damage over time').replace(/^(Best|Full) (.*) DPS$/, '$2'))}${counted(x[2])}${x[3] ? `, from ${E(x[3])}` : ''}</span><b class="num">${num(x[1])}</b><i></i></div>`))}
${B.v.length > 1 ? `<section class="card stack b-vers"><h2>Every version</h2><div><p class="dim"><span>Version</span><span>Full DPS</span><span>Eff. life</span></p>${M(B.v, (x, k) => `<button data-v="${k}" aria-current="${k === at_}"><span>${E(x.name)}</span><span>${num(x.st.dps)}</span><span>${num(x.st.ehp)}</span></button>`)}</div></section>` : ''}</div>
<div class="stack">${box('Your minimums for best gear', v.early ? '<p>They don’t judge a version from before the map tiers.</p>' : `<p>${low.length ? `Misses ${low.length} of ${LEAST.length}: ${low.map(([n, , said]) => `${n.toLowerCase()} (${said()})`).join(', ')}.` : `It reaches all of them: ${LEAST.map(([n, , said]) => `${said()} ${n.toLowerCase()}`).join(', ')}.`}${v.low && dmg(v) >= least.damage && v.low[0] < least.damage ? ` The ${short(least.damage)} only holds if the untested part is true.` : ''}</p>`)}
${box(`Stats at level ${+V.lvl}`, stats([['Fire res.', +s.fire_res + '%'], ['Cold res.', +s.cold_res + '%'], ['Lightning res.', +s.lightning_res + '%'], ['Chaos res.', +s.chaos_res + '%'], ['Full DPS', num(s.dps)], ['Item rarity', Math.round(s.rarity) + '%'], ['Life', num(s.life)], ['Energy shield', num(s.es)], ['Mana', num(s.mana)], ['Spirit', num(s.spirit)], ['Move speed', (s.move > 0 ? '+' : '') + s.move + '%'], ...(s.crit ? [['Crit chance', Math.round(s.crit) + '%']] : []), ['Strength', num(s.str)], ['Dexterity', num(s.dex)], ['Intelligence', num(s.int)]]) + (own.length ? stats(own) : ''))}
${V.needs?.length ? box('What this needs', M(V.needs, x => `<p><span class="dim">${E(x[0])}</span><br>${E(x[1])}</p>`)) : ''}</div>
<div class="stack">${isBad() ? '' : status()}${box('Files', files())}</div></div>
<p class="dim">The numbers are Path of Building’s for this version, with gear, passives and supports. An average hit counts crits and the boss’s resistances. For a skill you hold down, or one that strikes many times, the time is for one hit or one stage.</p>`;
},
passives() {
  return `<div class="b-tree" id="b-tree"><div class="b-treetop"><input type="search" id="b-find" placeholder="Find a passive or a stat" aria-label="Find a passive or a stat" autocomplete="off"><button class="btn" data-tree="next" id="b-hits" hidden></button>
<button class="btn" data-tree="plan" aria-pressed="false">Plan changes</button></div>
<div class="b-planbar" id="b-plan" role="status" hidden></div><div class="b-stage" id="b-stage"><div class="b-treekeys">${M([['full', 'Full screen', 'M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5'], ['in', 'Zoom in', 'M12 5v14M5 12h14'], ['out', 'Zoom out', 'M5 12h14'], ['fit', 'Show the whole build', 'M12 3v4M12 17v4M3 12h4M17 12h4M12 9a3 3 0 1 0 0 6a3 3 0 0 0 0-6']], ([k, t, d]) => `<button class="btn icon" data-tree="${k}" aria-label="${t}" title="${t}"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${d}"/></svg></button>`)}</div></div><p class="b-treefoot dim" id="b-points"></p></div>
<div class="b-taken" id="b-taken"></div>`; }
};
function pane() {
  for (const a of root.querySelectorAll('[data-tab]')) { a.toggleAttribute('aria-current', a.dataset.tab === tab); if (a.dataset.tab === tab) a.setAttribute('aria-current', 'page'); a.href = ctx.href('builds', B.id, a.dataset.tab, at_ + 1); }
  if (tab === 'passives' && $('b-stage')) return showTree(); // another version: the tree stays where it is and only its points change
  $('b-pane').innerHTML = views[tab]();
  if (tab === 'passives') showTree(); else place();
}
function versionBar() {
  V = B.v[at_];
  const s = $('b-ver'); if (s) s.value = at_;
  const [p, n] = [root.querySelector('[data-step="-1"]'), root.querySelector('[data-step="1"]')]; if (p) { p.disabled = !at_; n.disabled = at_ === B.v.length - 1; }
  $('b-who').textContent = `${V.cls}${V.asc ? ', ' + V.asc : ''}, level ${V.lvl}`;
  const v = byId(B.id).v[at_]; $('b-chip').innerHTML = chip(stateOf(byId(B.id), v)); $('b-big').innerHTML = `<div><dt>${v.boss ? (v.est ? 'Boss (est.)' : 'On bosses') : 'Full DPS'}</dt><dd>${num(v.boss || v.dps)}</dd></div><div><dt>Eff. life</dt><dd>${num(v.ehp)}</dd></div><div><dt>Speed</dt><dd>${pace(v)}</dd></div>`; $('b-low').innerHTML = lower(v);
  const c = $('b-add'), on = inTray(B.id, at_); c.setAttribute('aria-pressed', on); c.textContent = on ? 'Chosen to compare' : 'Compare'; c.dataset.compare = `${B.id}.${at_}`;
  const own = ownFile(), copy = $('b-copy'); copy.hidden = own === undefined; copy.dataset.file = own;
  $('b-tray').innerHTML = tray();
}
function build() {
  const b = byId(B.id);
  main.innerHTML = `<div class="b-head"><div class="b-top">${icon(b)}<div><p class="b-sub">${E(B.sub || B.name)}</p><p class="row"><span class="dim" id="b-who"></span><span id="b-chip"></span></p></div><div class="b-acts"><button class="btn" id="b-add" data-compare=""></button><button class="btn main" id="b-copy" data-get="code">Copy the code</button></div></div>
<div class="b-keep">${B.v.length > 1 ? `<div class="b-ver"><button class="btn" data-step="-1" aria-label="Previous version">‹</button><select id="b-ver" aria-label="Version of the build">${M(B.v, (v, k) => `<option value="${k}">${E(v.name)}</option>`)}</select><button class="btn" data-step="1" aria-label="Next version">›</button></div>` : ''}<div class="b-nowrap"><dl class="b-big" id="b-big"></dl><div id="b-low"></div></div>
<nav class="tabs b-tabs" aria-label="Parts of the build">${M(TABS, ([k, t]) => `<a data-tab="${k}" href="#">${t}</a>`)}<a id="b-stash" href="${E(ctx.href('campaign', B.id))}" hidden>Stash</a></nav></div></div><div class="stack" id="b-pane" style="gap:18px"></div><div id="b-tray" style="display:contents"></div>`; stashLink();
}

/* A build whose levelling run is laid out on the Campaign tab links to it. */
let setups; // the builds that have one, by id
async function stashLink() { if (!window.Views.campaign) return; try { setups ||= new Set((await ctx.read('app/campaign/setups.json')).map(s => s.build)); } catch { return; } const a = $('b-stash'); if (a) a.hidden = !setups.has(B.id); }

/* ---- side by side ---- */
async function compare(keys) {
  const picks = [];
  for (const key of keys.slice(0, 3)) { const i = key.lastIndexOf('.'), b = byId(key.slice(0, i)), k = +key.slice(i + 1); if (b?.v[k]) picks.push({ b, k, v: b.v[k], key, full: await whole(b.id) }); }
  return picks;
}
function compared(picks) {
  ctx.title('Compare builds');
  const best = (vals, high = true) => { const n = vals.filter(x => typeof x === 'number'); return n.length > 1 && new Set(n).size > 1 ? (high ? Math.max : Math.min)(...n) : null; };
  const line = (name, get, show = x => E(x)) => { const vals = picks.map(get), top = best(vals); return `<tr><th scope="row">${name}</th>${M(vals, x => `<td class="${top !== null && x === top ? 'best' : ''}">${x == null || x === '' ? '<span class="dim">unknown</span>' : show(x)}</td>`)}</tr>`; };
  const text = (name, get) => `<tr><th scope="row">${name}</th>${M(picks, p => `<td>${get(p) || '<span class="dim">none</span>'}</td>`)}</tr>`;
  const V_ = p => p.full.build.v[p.k], item = (p, s) => { const k = V_(p).gear[s]; if (k == null) return ''; const i = p.full.items[k]; return `${E(i.n)}${i.b && i.b !== i.n ? `<br><span class="dim">${E(i.b)}</span>` : ''}`; };
  const main_ = p => { const g = V_(p).groups.find(g => g.f || g.m); const n = g && named(g).name; return g ? `<b>${E(n)}</b><br>${g.g.filter(x => x[0] !== n).map(x => E(x[0])).join('<br>')}` : ''; };
  main.innerHTML = `${picks.length < 2 ? '<div class="empty"><p>Choose two or three builds in the list with their Compare button.</p></div>' : `<p class="dim">The best number in each row is green.</p>
<div class="scroll"><table class="b-cmp" style="--n:${picks.length}"><thead><tr><th><span class="dim">Build</span></th>${M(picks, p => `<th scope="col"><a href="${E(ctx.href('builds', p.b.id, 'overview', p.k + 1))}">${E(p.b.name)}</a><div class="dim">${E(p.v.name)}</div><button class="btn" data-drop="${E(p.key)}">Remove</button></th>`)}</tr></thead><tbody>
${text('Check', p => chip(stateOf(p.b, p.v)))}${text('Class', p => E(`${V_(p).cls}${V_(p).asc ? ', ' + V_(p).asc : ''}`))}
${line('Damage', p => dmg(p.v), num)}${picks.some(p => p.v.low) ? line('If the untested part fails', p => (p.v.low || [dmg(p.v)])[0], num) : ''}${line('Full DPS', p => p.v.dps, num)}${line('Effective life', p => p.v.ehp, num)}${line('Travel speed', p => p.v.speed ? +p.v.speed : null, x => x.toFixed(1) + ' m/s')}${line('Item rarity', p => Math.round(p.v.rarity), x => x + '%')}${line('Life', p => V_(p).st.life, num)}${line('Energy shield', p => V_(p).st.es, num)}${line('Lowest elemental resistance', p => Math.min(...p.v.res.slice(0, 3)), x => x + '%')}${line('Chaos resistance', p => p.v.res[3], x => x + '%')}
${text('Your minimums', p => { if (p.v.early) return 'Not judged before the map tiers'; const low = LEAST.filter(([, ok]) => !ok(p.v)); return low.length ? 'Misses ' + low.map(l => l[0].toLowerCase()).join(', ') : '<span class="good">Reaches all</span>'; })}
${text('Buttons on maps', p => E(V_(p).buttons ?? p.b.buttons))}${text('The catch', p => E(V_(p).catch ?? p.full.build.catch))}${text('Main skill and supports', main_)}
<tr class="sec"><th scope="rowgroup" colspan="${picks.length + 1}">Gear</th></tr>${M(DOLL.filter(([s]) => picks.some(p => V_(p).gear[s] != null)), ([s, l]) => text(l + (/^Ring/.test(s) ? s.slice(4) : ''), p => item(p, s)))}</tbody></table></div>`}`;
}

/* ---- the passive tree: tree.js draws it, this tells it what the build takes ---- */
const every = v => v.every || v.alloc.map(id => { const p = v.pas.find(p => p[1] === id); return [id, p ? p[0] : -1, p?.[2] || 0, v.granted.includes(id) ? 1 : 0]; });
const planKey = () => `${B.id}/${V.title}`;
const plans = () => store.get('plans') || {};
function savePlan(s) { const all = plans(), k = planKey(); delete all[k]; if (s.added.length || s.cut.length || Object.keys(s.picks).length) all[k] = { added: s.added, cut: s.cut, picks: s.picks }; const names = Object.keys(all); for (const old of names.slice(0, -30)) delete all[old]; store.set('plans', all); }
const some = (n, one, more = one + 's') => `${n} ${n === 1 ? one : more}`;
const KIND = ['Passive', 'Notable', 'Keystone', 'Jewel socket', '', 'Ascendancy', '', 'Campaign reward'], COLOURS = ['', 'red', 'green', 'blue'];
function tellNode(n, pinned) {
  const j = V.jewels.find(j => j[1].includes(n.id)), item = j && D.items[j[0]];
  return `<header><b>${E(item ? item.n : n.name)}</b></header>${M(n.lines, l => `<p>${E(l)}</p>`)}${item ? M(item.l.filter(l => l), l => `<p>${E(l[1])}</p>`) : ''}
${n.choose.length ? `<div class="row">${M(n.choose, ([name, on]) => `<button class="btn" data-choose="${E(name)}" data-of="${n.id}" aria-pressed="${on}">${E(name)}</button>`)}</div>` : ''}${pinned ? '<button class="b-shut" data-tree="shut" aria-label="Close">×</button>' : ''}`;
}
function planned(s) { // after each change of points
  if (!B || !$('b-points')) return; const changed = s.added.length + s.cut.length, bar = $('b-plan'); savePlan(s);
  $('b-points').innerHTML = `${some(s.points, 'point')} on the tree, ${s.asc} in ${E(V.asc || 'no ascendancy')}.${s.sets.some(Boolean) ? ' ' + s.sets.map((n, i) => n ? `<span class="b-set${i + 1}">${COLOURS[i + 1][0].toUpperCase() + COLOURS[i + 1].slice(1)}: weapon set ${i + 1}, ${n} of them</span>` : '').filter(Boolean).join(' ') : ''}`;
  bar.hidden = !s.plan && !changed;
  bar.innerHTML = `<span>${changed ? `Your plan: <b>${s.added.length} added</b>, <b>${s.cut.length} taken out</b>. The build’s damage and life don’t follow it.` : 'Press a passive to take it or take it out. The shortest way to it is taken along.'}</span><span class="row"><button class="btn" data-tree="undo" ${s.undo ? '' : 'disabled'}>Undo</button><button class="btn" data-tree="reset" ${changed || Object.keys(s.picks).length ? '' : 'disabled'}>Back to the build</button></span>`;
  root.querySelector('[data-tree=plan]').setAttribute('aria-pressed', s.plan); if (!s.plan) fitStage();
}
function showTree() {
  const P = k => V.pas.filter(p => D.nodes[p[0]].k === k), row = p => { const n = D.nodes[p[0]]; return `<button data-node="${p[1]}" aria-pressed="false"><b>${E(n.n)}</b>${p[2] ? ` <span class="b-set${p[2]}">weapon set ${p[2]}</span>` : ''}${p[3] ? ' <span class="dim">given by an item</span>' : ''}${M(n.l, l => `<small>${E(l)}</small>`)}</button>`; };
  const part = (title, list) => list.length ? `<section><h2>${E(title)}</h2><div class="pas">${M(list, row)}</div></section>` : '', attrs = Object.entries(V.attrs);
  $('b-taken').innerHTML = part('Keystones', P('k')) + part(V.asc || 'Ascendancy', [...P('a'), ...P('s')]) + part('Notables', P('n')) + part('Small passives', P('m')) + (attrs.length ? `<p class="dim">Attribute passives: ${attrs.map(([k, v]) => `${v} ${k}`).join(', ')}.</p>` : '');
  tree ||= window.PassiveTree.create({ card: tellNode, changed: planned, picked: id => { for (const b of root.querySelectorAll('[data-node]')) b.setAttribute('aria-pressed', +b.dataset.node === id); } });
  if (tree.el.parentNode !== $('b-stage')) { $('b-stage').prepend(tree.el); tree.plan(false); tree.close(); tree.search(''); }
  const own = every(V), jewels = new Map(V.jewels.flatMap(([k, ids]) => ids.map(id => [id, { name: D.items[k].n, base: D.items[k].b }])));
  fitStage(); tree.show({ version: V.tree, cls: V.cls, asc: V.asc, taken: own.map(([id, , set, granted]) => [id, set, granted]), texts: new Map(own.filter(x => x[1] >= 0).map(([id, k]) => [id, [D.nodes[k].n, D.nodes[k].l]])), jewels, changes: plans()[planKey()] }).then(hits);
}
// below 1200 pixels the list goes under the tree, and the tree takes what is left of the window
function fitStage() { const s = $('b-stage'), foot = $('b-points'); if (!s || $('b-tree').classList.contains('full')) return; if (matchMedia('(min-width:1200px)').matches) { s.style.height = ''; return; }
  const h = innerHeight - (parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--bottom')) || 0) - (s.getBoundingClientRect().top + scrollY) - Math.max(20, foot.offsetHeight) - 18; s.style.height = Math.max(300, h) + 'px'; }
addEventListener('resize', fitStage);
const hits = () => { const f = $('b-find'), b = $('b-hits'); if (!f) return; const n = tree.search(f.value); b.hidden = n === null; b.disabled = !n; b.textContent = n ? `${n} found, next` : 'None found'; };
const TREE = { in: () => tree.zoom(1.5), out: () => tree.zoom(1 / 1.5), fit: () => tree.fit(), next: () => tree.next(), undo: () => tree.undo(), reset: () => tree.reset(), shut: () => tree.close(), plan: b => tree.plan(b.getAttribute('aria-pressed') !== 'true'), full: () => full(!$('b-tree').classList.contains('full')) };
function full(on) { const t = $('b-tree'), b = root.querySelector('[data-tree=full]'); if (!t) return; t.classList.toggle('full', on); document.documentElement.classList.toggle('b-still', on); b.title = on ? 'Leave full screen' : 'Full screen'; b.setAttribute('aria-label', b.title); b.querySelector('path').setAttribute('d', on ? 'M9 4v5H4M20 9h-5V4M15 20v-5h5M4 15h5v5' : 'M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5'); }
root.addEventListener('keydown', e => { if (e.key === 'Escape' && $('b-tree')?.classList.contains('full')) full(false); else if (e.key === 'Enter' && e.target.id === 'b-find') tree.next(); });

/* ---- on a narrow window, the item or skill of the pressed button by it: below, above, or over it when neither side has room ---- */
let tipAt = null, shut = [];
const tip = $('b-tip');
tip.addEventListener('beforetoggle', e => { if (e.newState === 'closed' && tipAt) { shut = [tipAt, e.timeStamp]; tipAt = null; } });
side();
function showTip(b) { // it lies on the page, so a long one is read by scrolling the page
  tip.innerHTML = `<div>${told(b.dataset.tip)}</div><button data-close aria-label="Close">×</button>`; tip.showPopover(); tipAt = b;
  const r = b.getBoundingClientRect(), gap = 8, h = tip.offsetHeight, wide = document.documentElement.clientWidth;
  tip.style.top = scrollY + (r.bottom + gap + h <= innerHeight - gap ? r.bottom + gap : r.top - gap - h >= gap ? r.top - gap - h : Math.max(gap, innerHeight - gap - h)) + 'px';
  tip.style.left = Math.max(10, Math.min(r.left + r.width / 2 - tip.offsetWidth / 2, wide - 10 - tip.offsetWidth)) + 'px';
}
/* the open panel beside a list: a short one stays in view, one longer than the window starts where you are and goes along with the page */
function place(chosenNow) {
  const d = $('b-detail'); if (!d || !beside.matches) return; d.style.top = '';
  const from = parseFloat(getComputedStyle(d).top) || 0, all = d.parentNode, top = d.previousElementSibling.getBoundingClientRect().top, tall = d.offsetHeight > innerHeight - from - 16;
  if (chosenNow && scrollY) all.style.minHeight = innerHeight - all.getBoundingClientRect().top + 'px'; // the page may not get shorter under the pointer
  if (chosenNow || !tall) d.style.marginTop = tall ? Math.max(0, from - top) + 'px' : '';
  d.style.top = Math.min(from, innerHeight - d.offsetHeight - 16) + 'px';
}
addEventListener('resize', () => place());

/* ---- what the owner presses ---- */
const saveList = () => store.set('list', { cls: F.cls, sort: F.sort, only: F.only });
function toggle(key) {
  if (chosen.includes(key)) chosen = chosen.filter(c => c !== key);
  else if (chosen.length === 3) return ctx.toast('You can compare three builds at a time. Take one off first.');
  else chosen = [...chosen, key];
  store.set('compare', chosen);
}
const again = () => { if (view === 'list') listBody(); else if (view === 'build') versionBar(); };
let view = '';
root.addEventListener('click', e => {
  const t = e.target.closest('button'); if (!t || !root.contains(t)) return; const d = t.dataset;
  if (d.compare) { toggle(d.compare); again(); if (view === 'list') root.querySelector(`[data-compare="${CSS.escape(d.compare)}"]`)?.focus({ preventScroll: true }); }
  else if ('clear' in d) { const was = chosen; chosen = []; store.set('compare', chosen); again(); ctx.toast('Nothing chosen to compare now.', () => { chosen = was; store.set('compare', was); again(); }); }
  else if ('openCompare' in d) ctx.go('builds', 'compare', ...chosen);
  else if (d.drop) { chosen = chosen.filter(c => c !== d.drop); store.set('compare', chosen); ctx.go('builds', 'compare', ...route_.slice(1).filter(k => k !== d.drop)); }
  else if (d.sort) { F.sort = d.sort; saveList(); listBody(); }
  else if (d.only) { F.only = F.only.includes(d.only) ? F.only.filter(k => k !== d.only) : [...F.only, d.only]; saveList(); listBody(); }
  else if ('reset' in d) { Object.assign(F, { q: '', cls: '', only: [] }); saveList(); list(); }
  else if ('retry' in d) route(route_);
  else if (d.get) getFile(+t.closest('[data-file]').dataset.file, d.get, t);
  else if (d.step) ctx.go('builds', B.id, tab, at_ + 1 + +d.step);
  else if (d.v) { ctx.go('builds', B.id, tab, +d.v + 1); scrollTo({ top: 0 }); }
  else if (d.tip) { choose(t); if (!beside.matches && !(shut[0] === t && e.timeStamp - shut[1] < 400)) showTip(t); }
  else if ('close' in d) tip.hidePopover();
  else if (d.tree) TREE[d.tree](t);
  else if ('treeAgain' in d) tree.again();
  else if (d.choose) tree.choose(+d.of, d.choose);
  else if (d.node) { tree.focus(+d.node); const r = $('b-tree').getBoundingClientRect(); if (r.top < 0 || r.bottom > innerHeight + 200) $('b-stage').scrollIntoView({ block: 'center' }); }
});
root.addEventListener('click', e => { const f = root.querySelector('.b-filters[open]'); if (f && !f.contains(e.target)) f.open = false; });
root.addEventListener('input', e => { if (e.target.id === 'b-q') { F.q = e.target.value; listBody(); } else if (e.target.id === 'b-find') hits(); });
root.addEventListener('change', e => { const t = e.target; if (t.id === 'b-cls') F.cls = t.value; else if (t.id === 'b-sort') F.sort = t.value; else { if (t.id === 'b-ver') ctx.go('builds', B.id, tab, +t.value + 1); return; } saveList(); listBody(); });

/* ---- addresses: [], [build, tab, version] or ["compare", "build.version", ...] ---- */
let route_ = []; const waits = () => ctx.waiting?.(route_) ?? '<div class="skeleton" style="height:320px" aria-label="Loading"></div>';
async function route(parts = []) {
  route_ = parts; full(false); const mine = ++asked, late = () => mine !== asked;
  if (tipAt) tip.hidePopover();
  try {
    if (!index) { main.innerHTML = waits(); await load(); if (late()) return; } // once read, the list is drawn at once, so that Back finds its place in it
    const [id, t, n] = parts;
    if (!id) { view = 'list'; B = null; return list(); }
    if (id === 'compare') { view = 'compare'; B = null; const picks = await compare(parts.slice(1)); if (!late()) { chosen = picks.map(p => p.key); store.set('compare', chosen); compared(picks); } return; }
    const b = byId(id);
    if (!b) { view = 'none'; main.innerHTML = `<div class="empty"><p>There is no build at this address.</p><a class="btn main" href="${E(ctx.href('builds'))}">All builds</a></div>`; return; }
    const same = view === 'build' && B?.id === id;
    if (!same) main.innerHTML = waits();
    const full = await whole(id); if (late()) return;
    const next = +n >= 1 && +n <= full.build.v.length ? +n - 1 : full.build.main, wants = TABS.some(([k]) => k === t) ? t : 'overview'; // the old Skills address too
    const moved = same && tab !== wants;
    D = full; B = D.build; view = 'build'; at_ = next; tab = wants; ctx.title(B.name);
    if (!same) { picked = {}; build(); }
    versionBar(); pane();
    if (!same) (window.requestIdleCallback || setTimeout)(() => window.PassiveTree?.warm(V.tree, V.asc)); // so that the tree is there when its tab is pressed
    if (moved) { const bar = [root.querySelector('.b-keep'), root.querySelector('.b-head')].find(x => getComputedStyle(x).display !== 'contents'), top = parseFloat(getComputedStyle(bar).top) || 0; if (bar.getBoundingClientRect().top <= top + 1) $('b-pane').scrollIntoView({ behavior: 'instant' }); }
  } catch (e) {
    if (late()) return; console.error(e); view = 'error';
    main.innerHTML = `<div class="empty"><p>Your builds couldn’t be read just now.</p><button class="btn main" data-retry>Try again</button></div>`;
  }
}
const best = b => b.v[b.main];
load().catch(() => { }); // so that the app's search finds builds before this view is opened
return {
  route,
  search: () => (index?.builds || []).filter(b => !b.dropped).map(b => ({ title: b.name, sub: `${b.cls}, ${damage(b, best(b))} damage`, parts: ['builds', b.id] })),
};
}
window.Views = window.Views || {};
window.Views.builds = { mount };
})();
