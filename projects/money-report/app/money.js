/* The Money tab: Views.money. How far a mirror is, sales per day, what sells fast and when.
   The numbers come from sales/money.json in the private folder, written by tools/money.py. Only the divines in the stash come from here:
   the owner types them, and prefs/money = { log: [{ at, div }] } keeps each number, oldest first.
   How far off our prices are comes from sales/price-error.json. In it low and high are what our price has to be multiplied by, way is which way it is
   usually wrong ("high": we say too much), n the items it rests on. No low and high: not enough data.
   { overall: { n, sold, unsold, low, high, way }, kinds: [{ name, n, low, high, way, mods: [{ name, n, low, high, way }], thin: modifiers without enough data }],
     top: [{ kind, from, n, low, high, say }], left_out: [{ why, n }], unsold: [{ id, name, kind, ask, hours, likely: "18 divine" or null }], unsold_left_out: [{ why, n }] } */
{
const esc = t => String(t ?? '').replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`), DAY = 864e5;
const num = d => { const a = Math.abs(d); return a >= 10 ? Math.round(d).toLocaleString('en') : a >= 1 ? String(+d.toFixed(1)) : d ? String(+d.toPrecision(1)) : '0'; };
const date = t => new Date(t).toLocaleDateString([], { day: 'numeric', month: 'short' }), clock = t => `${date(t)}, ${new Date(t).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}`;
const start = t => { const d = new Date(t); d.setHours(0, 0, 0, 0); return d; }, back = (d, n) => { const x = new Date(d); x.setDate(x.getDate() - n); return x; };
const GUIDE = 'zero-to-mirror', RIGHT = 14, LEFT = 46, LOW = 26, HIGH = 180;
Views.money = { mount(el, ctx) {
  let data = null, failed = false, log = [], db = null, ready = false, typed = null, guide = null, busy = false, next = null, wrong = null, more = false; const opened = new Set();
  const sales = () => data?.sales || [], between = (a, b = Infinity) => sales().reduce((t, [at, div]) => { const x = Date.parse(at); return x > a && x <= b ? t + div : t; }, 0);
  const last = () => log.at(-1), stash = () => last() ? last().div + between(Date.parse(last().at)) : null, mirror = () => data?.mirror?.at(-1)?.[1] || 0;

  // Sold per day over the last full days, at most five. The day of the last known sale isn't full: later sales may not be read yet.
  function pace() { if (!sales().length) return null; const end = start(sales().at(-1)[0]), first = start(sales()[0][0]), days = Math.min(5, Math.round((end - first) / DAY)); return days ? { days, div: between(+back(end, days) - 1, +end - 1) / days } : null; }
  // Two typed numbers at least a day apart show what was kept, so also what was spent.
  function kept() { const b = last(); if (!b) return null; const t = Date.parse(b.at), a = log.find(x => t - Date.parse(x.at) <= 7 * DAY); if (!a || t - Date.parse(a.at) < DAY) return null;
    const from = Date.parse(a.at), sold = between(from, t); return { from, to: t, sold, spent: a.div + sold - b.div, day: (b.div - a.div) / ((t - from) / DAY) }; }

  function top() { const m = mirror(), have = stash(), asked = data.on_sale?.asked || 0, all = (have || 0) + asked, need = Math.max(0, m - all), p = pace(), k = kept(), share = m ? Math.floor(all / m * 100) : 0;
    const since = last() ? between(Date.parse(last().at)) : 0, wide = v => m ? Math.min(100, v / m * 100) : 0, speed = k ? k.day : p?.div, days = speed > 0 ? Math.ceil(need / speed) : null;
    const head = !m ? 'No mirror price yet' : have === null ? 'How far off a mirror are you?' : need ? `${since ? 'Up to ' : ''}${share}% of a mirror` : 'You can buy a mirror';
    const figs = have === null || !m ? '' : `<div class="figs"><div><b>${num(need)} div</b>still to go${since ? ', at least' : ''}</div>${p ? `<div><b>${num(p.div)} div</b>sold per day, last ${p.days === 1 ? 'full day' : `${p.days} full days`}</div>` : ''}${need && speed !== undefined ? `<div><b>${days === null ? 'Never' : days === 1 ? '1 day' : `${num(days)} days`}</b>${days === null ? 'at this rate: your stash isn’t growing' : k ? 'at today’s price, at the rate your stash grows' : 'at today’s price, if you spend nothing'}</div>` : ''}</div>`;
    const spent = k ? `<p>From ${date(k.from)} to ${date(k.to)} you sold ${num(k.sold)} div ${k.spent >= 0 ? `and spent about ${num(k.spent)}` : `and made about ${num(-k.spent)} more in other ways`}.</p>` : '';
    const say = last() ? `You had ${num(last().div)} on ${date(last().at)}.${since ? ` The ${num(since)} div you sold since is added. What you spent isn’t, until you type a new number.` : ''}` : 'Type it once. Your sales are added from then on.';
    return `<section class="card top"><div><h2>${head}</h2>${m ? `<div class="to" role="img" aria-label="${num(have || 0)} div in your stash and ${num(asked)} on sale, of ${num(m)}"><i style="width:${wide(have || 0)}%"></i><i class="ask" style="width:${Math.min(wide(asked), 100 - wide(have || 0))}%"></i></div>
      <div class="key"><span><i></i>Stash ${have === null ? 'unknown' : `${num(have)} div`}</span><span><i class="ask"></i>On sale ${num(asked)} div asked</span><span>Mirror ${num(m)} div</span></div>` : ''}${figs}${spent}${race(p)}</div>
      <form><label for="m-stash">Divines in your stash</label><div class="row"><input id="m-stash" inputmode="decimal" autocomplete="off" value="${esc(typed ?? (have === null ? '' : String(Math.round(have))))}"><button class="btn main">Save</button></div><small>${say}</small></form></section>`; }
  function race(p) { const line = data.mirror || []; if (!p || line.length < 2) return ''; const [t, now] = line.at(-1), old = line.findLast(x => Date.parse(t) - Date.parse(x[0]) >= 3 * DAY); if (!old) return '';
    const days = (Date.parse(t) - Date.parse(old[0])) / DAY, up = now - old[1]; if (Math.abs(up) < old[1] * .03) return '';
    return up > 0 ? `<p class="race">The mirror went up ${num(up)} div since ${date(old[0])}, about ${num(up / days)} a day. You sold ${num(p.div)} a day.</p>` : `<p>The mirror fell ${num(-up)} div since ${date(old[0])}.</p>`; }

  function perDay() { const today = start(Date.now()), days = [...Array(10)].map((_, i) => ({ d: back(today, 9 - i), sum: 0, n: 0 })); for (const [at, div] of sales()) { const x = days.find(y => +y.d === +start(at)); if (x) { x.sum += div; x.n++; } }
    const most = Math.max(1, ...days.map(x => x.sum)), end = sales().at(-1)?.[0], late = !end || Date.now() - Date.parse(end) > 6 * 36e5;
    return `<section class="card"><h3>Sold per day, in div</h3><div class="days">${days.map(x => { const say = `${x.d.toLocaleDateString([], { weekday: 'long', day: 'numeric', month: 'short' })}: ${x.n} sold, ${num(x.sum)} div`, tag = x.n && Views.listings ? 'a' : 'div';
      return `<${tag} ${tag === 'a' ? `href="${ctx.href('listings', 'history', x.d.toLocaleDateString('sv'))}" aria-label="${esc(say)}"` : ''} title="${esc(say)}"><b>${x.n ? num(x.sum) : ''}</b><i style="height:${x.sum / most * 120}px"></i>${x.d.toLocaleDateString([], { weekday: 'short' })}<br>${x.d.getDate()}</${tag}>`; }).join('')}</div>
      <p><small>What buyers paid, before your costs. ${late ? `${end ? `The last sale read is from ${clock(end)}. ` : ''}Open your sales page in Firefox to add newer ones.` : 'Press a day to see what sold.'}</small></p></section>`; }

  function price() { const pts = (data.mirror || []).map(([t, v]) => [Date.parse(t), v]).slice(-60); if (pts.length < 2) return `<section class="card"><h3>Mirror price, in div</h3><p>No prices saved yet.</p></section>`;
    const w = Math.max(260, (el.querySelector('.plot')?.clientWidth || (el.clientWidth > 800 ? el.clientWidth / 2 - 50 : el.clientWidth - 36))), a = pts[0][0], b = pts.at(-1)[0], max = Math.max(...pts.map(p => p[1])), step = [100, 250, 500, 1000, 2500, 5000, 10000, 25000].find(s => max / s <= 4) || 1e5, topv = Math.ceil(max * 1.02 / step) * step;
    const X = t => LEFT + (t - a) / (b - a) * (w - LEFT - RIGHT), Y = v => HIGH - LOW - v / topv * (HIGH - LOW - 14), every = Math.max(1, Math.ceil((b - a) / DAY / (w / 90))), ticks = []; for (let d = back(start(b), 0); +d >= a; d = back(d, every)) ticks.push(d);
    plot = { pts, X, Y, w }; const [t, v] = pts.at(-1);
    return `<section class="card"><h3>Mirror price, in div</h3><p>${num(v)} now, ${num(Math.min(...pts.map(p => p[1])))} to ${num(max)} since ${date(a)}.</p><div class="plot"><svg width="${w}" height="${HIGH}" viewBox="0 0 ${w} ${HIGH}" role="img" aria-label="Mirror price from ${num(pts[0][1])} div on ${date(a)} to ${num(v)} on ${date(t)}">
      ${Array.from({ length: topv / step + 1 }, (_, i) => `<line x1="${LEFT}" x2="${w - RIGHT}" y1="${Y(i * step)}" y2="${Y(i * step)}"/><text x="${LEFT - 8}" y="${Y(i * step) + 4}" text-anchor="end">${(i * step).toLocaleString('en')}</text>`).join('')}${ticks.map(d => `<text x="${Math.min(Math.max(X(+d), LEFT + 16), w - 24)}" y="${HIGH - 5}" text-anchor="middle">${date(d)}</text>`).join('')}
      <polyline points="${pts.map(p => `${X(p[0]).toFixed(1)},${Y(p[1]).toFixed(1)}`).join(' ')}"/><circle class="now" cx="${X(t)}" cy="${Y(v)}" r="4"/><circle class="at" r="5" hidden/></svg><output hidden></output></div></section>`; }
  let plot = null;
  function point(e) { const box = e.target.closest?.('.plot'), out = box?.querySelector('output'), dot = box?.querySelector('.at'); el.querySelectorAll('.plot output,.plot .at').forEach(x => x.toggleAttribute('hidden', !box)); if (!box || !plot) return;
    const x = e.clientX - box.getBoundingClientRect().left, p = plot.pts.reduce((m, q) => Math.abs(plot.X(q[0]) - x) < Math.abs(plot.X(m[0]) - x) ? q : m), px = plot.X(p[0]); dot.setAttribute('cx', px); dot.setAttribute('cy', plot.Y(p[1])); out.textContent = `${num(p[1])} div, ${clock(p[0])}`; out.style.left = Math.min(Math.max(px, 80), plot.w - 80) + 'px'; }

  const bars = list => `<div class="rows">${list.map(([name, share, said]) => `<span>${esc(name)}</span><i><u style="width:${share * 100}%"></u></i><b>${esc(said)}</b>`).join('')}</div>`;
  const fast = () => `<section class="card"><h3>What sells fast</h3>${data.fast?.length ? `<p>Sold within a day of listing, in the last two weeks.</p>${bars(data.fast.map(x => [x.name, x.sold / x.of, `${x.sold} of ${x.of}`]))}` : '<p>Shows once five listings of one kind have been followed for a day.</p>'}</section>`;
  function when() { const h = data.hours || {}, list = h.rows || [], most = Math.max(...list.map(x => x.high), .001), two = n => String(n % 24).padStart(2, '0'), best = list.reduce((m, x) => x.chance > m.chance ? x : m, list[0]), first = sales()[0] && start(sales()[0][0]), weeks = first ? (Date.now() - first) / DAY / 7 : 0;
    let week = first ? `Weekdays can be compared from ${date(back(first, -28))}, after four weeks of sales.` : '', by = '';
    if (weeks >= 4) { const sum = Array(7).fill(0), n = Array(7).fill(0), end = start(sales().at(-1)[0]); for (let d = first; d < end; d = back(d, -1)) n[d.getDay()]++; for (const [at, div] of sales()) if (start(at) < end) sum[new Date(at).getDay()] += div; const avg = sum.map((s, i) => n[i] ? s / n[i] : 0), top = Math.max(...avg, 1);
      week = ''; by = `<h4>Sold per weekday, in div</h4>${bars([1, 2, 3, 4, 5, 6, 0].map(i => [new Date(2024, 0, 7 + i).toLocaleDateString([], { weekday: 'long' }), avg[i] / top, num(avg[i])]))}`; }
    return `<section class="card"><h3>Best time of day</h3>${list.length ? `<p>Chance that a listed item sells within any one hour (UTC). The line is how far off that can be.</p><div class="rows span">${list.map(x => `<span>${two(x.from)} to ${two(x.to)}</span><i><s style="left:${x.low / most * 100}%;width:${(x.high - x.low) / most * 100}%"></s><em style="left:${x.chance / most * 100}%"></em></i><b>${(x.chance * 100).toFixed(1)}%</b>`).join('')}</div><p>${h.differ ? `Items sell best from ${two(best.from)} to ${two(best.to)}.` : 'No time stands out: the differences are small enough to be chance.'} ${week}</p>` : `<p>Not enough sales yet. ${week}</p>`}${by}</section>`; }
  const WAY = { high: 'Usually too high', low: 'Usually too low', even: 'Right on average' }, AT = 10, SPAN = 4; // a bar runs from a quarter of our price to four times it
  const known = x => x?.low > 0 && x?.high > 0, items = n => `${num(n)} ${n === 1 ? 'item' : 'items'}`, place = f => (Math.log(Math.min(SPAN, Math.max(1 / SPAN, f))) / Math.log(SPAN) + 1) * 50, span = x => `${num(AT * x.low)} to ${num(AT * x.high)} div`;
  const bar = x => `<i class="off" role="img" aria-label="${num(x.low)} to ${num(x.high)} times our price"><s style="left:${place(x.low)}%;width:${Math.max(2, place(x.high) - place(x.low))}%"></s></i>`;
  const left = (list, what) => list?.length ? `<p><small>${what}: ${list.map(x => `${esc(x.why)} (${num(x.n)})`).join(', ')}.</small></p>` : '';
  function error() { if (!wrong) return ''; const all = wrong.overall || {}, kinds = wrong.kinds || [];
    return `<section class="card error"><h3>How far off our prices are</h3>${known(all) ? `<p class="say">${WAY[all.way] || WAY.even}. When we say ${AT} div, expect <b>${span(all)}</b>.</p>` : '<p>Not enough data yet.</p>'}
      <p><small>From ${items(all.n || 0)} you listed: ${num(all.sold || 0)} sold within a day, ${num(all.unsold || 0)} were still up after one and count as priced too high.</small></p>${wrong.top?.length ? `<div class="race"><b>Don’t trust our prices for top-end gear</b>${wrong.top.map(t => `<p>${esc(t.kind)}, from ${num(t.from)} div${t.low > 0 || t.high > 0 ? `: worth ${known(t) ? `${num(t.low)} to ${num(t.high)}` : t.low > 0 ? `at least ${num(t.low)}` : `up to ${num(t.high)}`} times what we say` : ''}, ${items(t.n)}. ${esc(t.say)}</p>`).join('')}</div>` : ''}
      ${kinds.map((k, i) => { const sure = (k.mods || []).filter(known), few = k.thin || 0; return `<details ${opened.has(k.name) || (!i && !opened.size) ? 'open' : ''} data-kind="${esc(k.name)}"><summary><b>${esc(k.name)}</b><small>${known(k) ? span(k) : 'Not enough data'}</small></summary>${known(k) ? `<p><small>${WAY[k.way] || WAY.even} for all of them together, ${items(k.n)}.</small></p>` : ''}
        ${sure.length ? `<div class="mods"><small>Modifier</small><small>Worth, when we say ${AT} div</small>${sure.map(m => `<div>${esc(m.name)}<small>${WAY[m.way] || WAY.even}, ${items(m.n)}</small></div><div><b>${span(m)}</b>${bar(m)}</div>`).join('')}</div>` : ''}${few ? `<p><small>Not enough data for ${sure.length ? `${num(few)} other` : `any of its ${num(few)}`} ${few === 1 && sure.length ? 'modifier' : 'modifiers'}.</small></p>` : ''}</details>`; }).join('')}${left(wrong.left_out, 'Not counted')}</section>`; }
  function stuck() { if (!wrong) return ''; const list = wrong.unsold || [], shown = more ? list : list.slice(0, 8), up = h => h < 48 ? `${Math.round(h)} hours` : `${Math.floor(h / 24)} days`;
    return `<section class="card"><h3>Up for more than a day</h3>${list.length ? `<p>Probably priced too high.</p>${shown.map(x => { const tag = Views.listings ? 'a' : 'div'; return `<${tag} class="line" ${tag === 'a' ? `href="${ctx.href('listings', 'item', x.id)}"` : ''}><div><b>${esc(x.name)}</b><small>${esc(x.kind)}, up ${up(x.hours)}</small></div><div class="ask"><b class="num">${num(x.ask)} div</b><small>${x.likely ? `we’d ask ${esc(x.likely)}` : 'no price of ours'}</small></div></${tag}>`; }).join('')}${list.length > 8 ? `<button class="btn" data-more>${more ? 'Show fewer' : `Show all ${list.length}`}</button>` : ''}` : '<p>Nothing right now.</p>'}${left(wrong.unsold_left_out, 'Left out')}</section>`; }
  const go = () => { const p = guide; return p ? `<section class="card go"><div><b>What to do next with this much</b><small>Opens ${esc(p.title)}${stash() === null ? '' : ' with your number filled in'}.${p.updated ? ` Its steps and prices are from ${date(p.updated + 'T12:00')}.` : ''}</small></div><button class="btn" data-guide>Open</button></section>` : ''; };

  function draw() { const box = el.querySelector('#m-stash'), held = box && document.activeElement === box, at = held && [box.selectionStart, box.selectionEnd];
    el.innerHTML = data && ready ? `${top()}<div class="pair">${perDay()}${price()}${fast()}${when()}${error()}${stuck()}</div>${go()}` : failed ? '<div class="empty"><p>Your sales couldn’t be read just now. They show here as soon as the app can read them.</p></div>' : '<div class="skeleton" style="min-height:300px"></div>';
    if (held) { const now = el.querySelector('#m-stash'); now?.focus({ preventScroll: true }); now?.setSelectionRange(...at); } }
  const again = () => { if (!el.hidden) draw(); ctx.changed?.(); };
  // One write at a time, always the newest.
  async function save(log_) { const before = log; log = log_; typed = null; again(); next = log; if (busy) return; busy = true;
    while (next) { const now = next; next = null; try { if (!db) throw 0; await db.doc('prefs/money').set({ log: now }); } catch { if (!next) { log = before; again(); ctx.toast('That couldn’t be saved. Try again.'); } } } busy = false; }

  el.addEventListener('input', e => { if (e.target.id === 'm-stash') typed = e.target.value; });
  el.addEventListener('submit', e => { e.preventDefault(); const text = el.querySelector('#m-stash').value.replace(/[\s,]/g, ''), div = Number(text); if (!text || !(div >= 0) || div > 1e7) return ctx.toast('Type a number, like 350.');
    const was = log, now = new Date(), fix = last() && now - Date.parse(last().at) < 6e5; save([...(fix ? log.slice(0, -1) : log), { at: now.toISOString(), div }].slice(-200)); ctx.toast(`Saved: ${num(div)} div`, () => save(was)); });
  el.addEventListener('toggle', e => { const k = e.target.dataset?.kind; if (k) opened[e.target.open ? 'add' : 'delete'](k); }, true);
  el.addEventListener('click', async e => { if (e.target.closest('[data-more]')) { more = !more; return draw(); } if (!e.target.closest('[data-guide]')) return; const have = stash(); if (have !== null) await ctx.fill?.(GUIDE, s => { let own = {}; try { own = JSON.parse(s[GUIDE]) || {}; } catch {} s[GUIDE] = JSON.stringify({ ...own, bank: String(Math.round(have)) }); }); ctx.go('guide', GUIDE); });
  el.addEventListener('pointermove', point); el.addEventListener('pointerdown', point); el.addEventListener('pointerleave', point);
  let width = 0; addEventListener('resize', () => { if (!el.hidden && innerWidth !== width) { width = innerWidth; draw(); } });

  ctx.watch('sales/money.json', d => { data = d; failed = false; again(); }).catch(() => { failed = !data; again(); });
  ctx.watch('sales/price-error.json', d => { wrong = d; again(); }).catch(() => {}); // no such file yet: the page does without
  ctx.read('app/menu.json').then(m => { guide = m.pages.find(p => p.id === GUIDE); again(); }).catch(() => {});
  Promise.resolve(ctx.db).catch(() => null).then(async d => { db = d; try { const s = await db?.doc('prefs/money').get(); log = s?.exists && Array.isArray(s.data().log) ? structuredClone(s.data().log) : []; ready = true; } catch { failed = true; } again(); });
  return { route() { ctx.title('Money'); draw(); }, search: () => [{ title: 'Mirror progress and sales report', sub: 'Money', parts: ['money'] }] }; } };
}
