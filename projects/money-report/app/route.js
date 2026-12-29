/* 0 to mirror: Route.html(...) is the page at #money--route. What to craft next on the crafting alt, by the divines it has.
   zero-to-mirror/route.json in the private folder holds the stages; a craft's name and highest start price come from crafting/steps.json, and its steps, shopping list and
   trade links are on its own page in Crafts, never here. { updated, stages: [{ at, name, now, up, stop, do: ["text"], crafts: [{ ids, do, profit, proof, gamble }] }], notes: [{ name, list: ["text"] }] } */
{
const esc = t => String(t ?? '').replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`), WORDS = { divine: 'div', chaos: 'chaos' };
const most = t => String(t || '').replace(/\b(divine|chaos)s?\b/g, w => WORDS[w.replace(/s$/, '')] || w), list = l => l?.length ? `<ul>${l.map(t => `<li>${esc(t)}</li>`).join('')}</ul>` : '';
const at = (plan, have) => Math.max(0, plan.stages.findLastIndex(s => (have || 0) >= s.at));
window.Route = { file: 'zero-to-mirror/route.json', crafts: 'crafting/steps.json', at,
  // have: divines, or null when none was typed yet. mirror: its price, 0 when unknown. form: the field for the divines. opened: stage -> the owner's own choice to open or close it.
  html({ plan, crafts, have, mirror, href, form, run, opened }) { const now = at(plan, have), s = plan.stages[now], done = mirror > 0 && have >= mirror, end = plan.stages.length;
    const line = c => c.ids.map(id => crafts.find(x => x.id === id)).filter(Boolean).map(x => `<a class="line" href="${href('crafts', 'recipe', x.id)}"><div><b>${esc(x.name)}</b>${c.gamble ? ' <span class="chip warn">Gamble</span>' : ''}<small>${esc(c.do)}</small></div><dl><div><dt>Start, at most</dt><dd>${esc(most(x.buy?.[0]?.most)) || 'unknown'}</dd></div><div><dt>Average profit</dt><dd>${esc(c.profit)}</dd></div></dl></a>`).join('');
    const stage = (x, i) => { const open = opened.get(i) ?? i === now, sure = x.crafts.filter(c => !c.gamble), bets = x.crafts.filter(c => c.gamble);
      return `<details class="card" data-stage="${i}" ${open ? 'open' : ''}><summary><b>${esc(x.name)}</b>${i === now && !done ? '<span class="chip go">You are here</span>' : ''}<small>${esc(x.now)}</small></summary>${sure.map(line).join('')}${list(x.do)}${bets.length ? `<h4>One gamble at a time</h4>${bets.map(line).join('')}` : ''}<p><b>Stop if:</b> ${esc(x.stop)}</p></details>`; };
    return `<section class="card top"><div><p class="dim">${done ? `${esc(Math.round(mirror).toLocaleString('en'))} div buys a mirror` : `Stage ${now + 1} of ${end}: ${esc(s.name)}`}</p><h2>${done ? 'Buy the mirror today' : esc(s.now)}</h2><div class="steps" role="img" aria-label="Stage ${now + 1} of ${end}">${plan.stages.map((_, i) => `<i ${i <= now || done ? 'class="on"' : ''}></i>`).join('')}</div>${done ? '' : `<p><b>Move on when:</b> ${esc(s.up)}</p>`}${run}</div>${form}</section>
      <div class="stages">${plan.stages.map(stage).join('')}</div>
      <section class="card">${plan.notes.map((n, i) => `<details data-stage="n${i}" ${opened.get('n' + i) ? 'open' : ''}><summary><b>${esc(n.name)}</b></summary>${list(n.list)}</details>`).join('')}</section><p><small>Profits are averages from ${esc(plan.updated)}, after costs. Start prices come from the Crafts pages.</small></p>`; } };
}
