/* The Tests tab: Views.tests. In-game tests that wait for the owner, and what came out of the ones they ran.
   It holds no tests. They come from tests/tests.json in the private folder, written by tools/owner_tests.py.
   What the owner marks goes to the store: tests/<id> = { runs: { "<run>.<n>": true }, state: "recorded" | "skip" | "", at }. */
{
const esc = t => String(t ?? '').replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const WORD = { pass: ['ok', 'Yes'], fail: ['hot', 'No'], unclear: ['warn', 'Unclear'] };
Views.tests = { mount(el, ctx) {
  let tests = null, failed = false, at = [], tab = 'run', marks = {}, db = null, ready = false;
  const waiting = () => (tests || []).filter(t => !t.result), done = () => (tests || []).filter(t => t.result).sort((a, b) => a.result.at < b.result.at ? 1 : -1);
  const mark = id => marks[id] || {}, open = () => waiting().filter(t => !mark(t.id).state);
  const day = iso => new Date(iso).toLocaleDateString([], { day: 'numeric', month: 'short' });
  const state = t => t.result ? `<span class="chip ${WORD[t.result.verdict]?.[0] || ''}">${WORD[t.result.verdict]?.[1] || esc(t.result.verdict)}</span>`
    : mark(t.id).state === 'recorded' ? '<span class="chip ok">Recorded, being read</span>' : mark(t.id).state === 'skip' ? '<span class="chip">Set aside by you</span>' : '';
  const link = t => ctx.href('tests', t.id);

  const card = (t, first) => `<section class="card"><div class="meta">${state(t)}<span>${esc(t.build)}</span><span>About ${esc(t.minutes)} min</span></div><h2>${esc(t.title)}</h2><p>${esc(t.why)}</p><div class="row"><a class="btn ${first ? 'main' : ''}" href="${link(t)}">Open test</a></div></section>`;
  const found = t => `<section class="card"><div class="meta">${state(t)}<span>${esc(t.build)}</span><span>${esc(day(t.result.at))}</span></div><h2>${esc(t.title)}</h2><p>${esc(t.result.said)}</p><p><b>What it changes:</b> ${esc(t.result.changes)}</p></section>`;
  function list() { ctx.title('Tests'); const order = [...open(), ...waiting().filter(t => mark(t.id).state === 'recorded'), ...waiting().filter(t => mark(t.id).state === 'skip')];
    const rows = tab === 'run' ? order.map((t, i) => card(t, !i && !mark(t.id).state)) : done().map(found);
    return `<div class="tabs" role="tablist"><button role="tab" data-tab="run" aria-selected="${tab === 'run'}">To run (${open().length})</button><button role="tab" data-tab="done" aria-selected="${tab === 'done'}">Results (${done().length})</button></div>
      ${rows.join('') || `<div class="empty"><p>${tab === 'run' ? 'No test is waiting for you.' : 'No result yet. It shows here once a recording has been read.'}</p></div>`}`; }

  const runs = t => (t.runs || []).map((r, i) => `<div class="run"><b>${esc(r.name)}</b><div>${Array.from({ length: r.count }, (_, n) => `<button class="btn" data-run="${i}.${n}" aria-pressed="${!!mark(t.id).runs?.[`${i}.${n}`]}" aria-label="${esc(r.name)}, run ${n + 1}">${n + 1}</button>`).join('')}</div></div>`).join('');
  function one(t) { ctx.title(t.build); const s = mark(t.id).state;
    const act = t.result ? '' : `<section class="card"><h2>${t.runs?.length ? 'Runs' : 'Done?'}</h2>${t.runs?.length ? `<p class="dim">Press a number when that run is recorded.</p>${runs(t)}` : ''}<div class="row">${s ? '<button class="btn" data-state="">Put back</button>' : '<button class="btn main" data-state="recorded">I’ve recorded it</button><button class="btn" data-state="skip">Not worth my time</button>'}</div></section>`;
    return `<div class="head-in"><h2 class="big">${esc(t.title)}</h2><div class="meta">${state(t)}<span>${esc(t.build)}</span><span>About ${esc(t.minutes)} min</span></div><p class="lead">${esc(t.why)}</p></div>
      ${t.result ? `<section class="card"><h2>Result, ${esc(day(t.result.at))}</h2><p>${esc(t.result.said)}</p><p><b>What it changes:</b> ${esc(t.result.changes)}</p></section>` : ''}
      <div class="cols"><div class="side">${t.need?.length ? `<section class="card"><h2>Have ready</h2><ul class="need">${t.need.map(x => `<li>${esc(x)}</li>`).join('')}</ul></section>` : ''}
        <section class="card"><h2>${t.runs?.length ? 'Steps for every run' : 'Steps'}</h2><ol class="steps">${t.steps.map(x => `<li><span>${esc(x)}</span></li>`).join('')}</ol></section>${act}</div>
      <div class="side"><section class="card"><h2>Record</h2><p>${esc(t.record)}</p></section>
        <section class="card"><h2>What counts</h2><div class="means pass"><b>Yes</b><p>${esc(t.pass)}</p></div><div class="means fail"><b>No</b><p>${esc(t.fail)}</p></div>${t.until ? `<p class="dim">Until we know: ${esc(t.until)}</p>` : ''}</section></div></div>`; }

  function draw() { const t = at[0] && tests?.find(x => x.id === at[0]), held = document.activeElement?.closest?.('.tests [data-run], .tests [data-tab]'), key = held && (held.dataset.run ? `[data-run="${held.dataset.run}"]` : `[data-tab="${held.dataset.tab}"]`);
    if (!tests) el.innerHTML = failed ? '<div class="empty"><p>The tests couldn’t be read just now. They show here as soon as the app can read them.</p></div>' : '<div class="skeleton" style="min-height:260px"></div>';
    else if (at[0] && !t) { ctx.title('Tests'); el.innerHTML = '<div class="empty"><p>This test is no longer needed.</p><a class="btn" href="#tests">All tests</a></div>'; }
    else el.innerHTML = t ? one(t) : list();
    if (key) el.querySelector(key)?.focus({ preventScroll: true }); }
  const again = () => { if (!el.hidden) draw(); ctx.changed?.(); };

  // One write at a time per test, always the newest: a quick second press must not overtake the first.
  const queue = {};
  async function save(id, next) { const before = marks[id]; marks = { ...marks, [id]: { ...next, at: new Date().toISOString() } }; again(); const q = queue[id] ||= {}; q.next = marks[id]; if (q.busy) return; q.busy = true;
    while (q.next) { const now = q.next; q.next = null; try { if (!db) throw 0; await db.doc('tests/' + id).set(now); } catch { if (!q.next) { marks = { ...marks, [id]: before }; again(); ctx.toast('That couldn’t be saved. Try again.'); } } } q.busy = false; }
  el.addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; const id = at[0], m = mark(id);
    if (b.dataset.tab) { tab = b.dataset.tab; draw(); return; }
    if (!ready && (b.dataset.run || 'state' in b.dataset)) return ctx.toast('Your marks are still loading. Try again in a moment.');
    if (b.dataset.run) { const runs = { ...m.runs }; if (runs[b.dataset.run]) delete runs[b.dataset.run]; else runs[b.dataset.run] = true; save(id, { ...m, runs }); }
    else if ('state' in b.dataset) { const s = b.dataset.state; save(id, { ...m, state: s }); if (s) ctx.toast(s === 'recorded' ? 'Marked as recorded. Send the recording in the chat.' : 'Set aside. We use our best guess instead.', () => save(id, { ...m, state: '' })); } });

  ctx.watch('tests/tests.json', d => { tests = Array.isArray(d?.tests) ? d.tests : []; failed = false; again(); }).catch(() => { failed = !tests; again(); });
  Promise.resolve(ctx.db).catch(() => null).then(d => { db = d; if (!db) { ready = true; return; }
    db.collection('tests').onSnapshot(s => { if (s.metadata?.fromCache && !ready) return; const now = {}; for (const x of s.docs) now[x.id] = queue[x.id]?.busy ? marks[x.id] : x.data(); marks = now; ready = true; again(); }, () => { ready = false; }); });
  return { route(parts) { at = parts; draw(); }, home: () => ({ title: 'Tests', count: ready ? open().length : 0, parts: ['tests'] }),
    search: () => (tests || []).map(t => ({ title: t.title, sub: t.result ? `Result: ${WORD[t.result.verdict]?.[1]}` : `Test for ${t.build}`, parts: ['tests', t.id] })) }; } };
}
