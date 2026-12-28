/* The Questions tab: Views.tests, at the address `tests`. What only the owner can answer, one question at a time, and in-game tests that need a recording.
   It holds neither. Questions come from tests/questions.json (tools/owner_questions.py), tests from tests/tests.json (tools/owner_tests.py), both in the private folder.
   What the owner says goes to the store, collection `tests`. A question: q-<id> = { pick: an answer's label | "figure" | "unknown" | "", note, at }; pick and note both
   empty is an answer taken back. A test: <id> = { runs: { "<run>.<n>": true }, state: "recorded" | "skip" | "", at }.
   Addresses: tests, tests--q--<id> (one question), tests--all (the list, for a phone), tests--answered, tests--<id> (one test with its steps). */
{
const esc = t => String(t ?? '').replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const WORD = { pass: ['ok', 'Yes'], fail: ['hot', 'No'], unclear: ['warn', 'Unclear'] }, SAID = { figure: 'Just figure it out', unknown: 'I don’t know' };
Views.tests = { mount(el, ctx) {
  let tests = null, questions = null, failed = false, at = [], marks = {}, db = null, ready = false;
  const drafts = {}; // what is picked or typed and not saved yet, by question id
  const mark = id => marks[id] || {}, said = q => { const m = mark('q-' + q.id); return m.pick || m.note ? m : null; };
  const waiting = () => (tests || []).filter(t => !t.result);
  // Everything that waits for the owner, in one order: questions first, most valuable first, then tests.
  const open = () => [...(questions || []).filter(q => !said(q)), ...waiting().filter(t => !mark(t.id).state)];
  const answered = () => [...(questions || []).filter(said).map(q => ({ q, at: said(q).at })), ...(tests || []).filter(t => t.result || mark(t.id).state).map(t => ({ t, at: t.result?.at || mark(t.id).at }))].sort((a, b) => a.at < b.at ? 1 : -1);
  const find = id => (questions || []).find(q => q.id === id) || (tests || []).find(t => t.id === id), isTest = x => !!x.steps;
  const day = iso => new Date(iso).toLocaleDateString([], { day: 'numeric', month: 'short' });
  const state = t => t.result ? `<span class="chip ${WORD[t.result.verdict]?.[0] || ''}">${WORD[t.result.verdict]?.[1] || esc(t.result.verdict)}</span>`
    : mark(t.id).state === 'recorded' ? '<span class="chip ok">Recorded, being read</span>' : mark(t.id).state === 'skip' ? '<span class="chip">Set aside by you</span>' : '';

  // --- one question ---
  const draft = q => drafts[q.id] || { pick: said(q)?.pick || '', note: said(q)?.note || '' };
  const pick = (value, on, name, then) => `<button class="${then ? 'answer' : 'btn'}" data-pick="${esc(value)}" aria-pressed="${on === value}"><b>${esc(name)}</b>${then ? `<span>${esc(then)}</span>` : ''}</button>`;
  function question(q) { const d = draft(q), old = said(q);
    return `<section class="card one" aria-label="Question"><p class="dim">${esc(q.build)}</p><h2 class="big">${esc(q.title)}</h2><p class="lead">${esc(q.why)}</p>
      <div class="dim"><p><b>Worth:</b> ${esc(q.worth)}</p><p><b>Until you answer:</b> ${esc(q.until)}</p></div>
      <div class="answers" role="group" aria-label="Answers">${q.answers.map(a => pick(a.label, d.pick, a.label, a.then)).join('')}</div>
      <div class="row">${Object.entries(SAID).map(([k, v]) => pick(k, d.pick, v)).join('')}</div>
      <textarea rows="2" maxlength="1000" aria-label="Or say it in your own words" placeholder="Or say it in your own words">${esc(d.note)}</textarea>
      <div class="row ends">${old ? '<button class="btn" data-do="back">Take it back</button><button class="btn main" data-do="save">Save</button>' : '<button class="btn" data-do="skip">Skip</button><button class="btn main" data-do="save">Save and next</button>'}</div></section>`; }
  const summary = t => `<section class="card one"><p class="dim">${esc(t.build)}. A test to record, about ${esc(t.minutes)} min</p><h2 class="big">${esc(t.title)}</h2><p class="lead">${esc(t.why)}</p>${t.until ? `<p class="dim"><b>Until you run it:</b> ${esc(t.until)}</p>` : ''}
      <div class="row ends"><button class="btn" data-do="skip">Skip</button><a class="btn main" href="${ctx.href('tests', t.id)}">Open the steps</a></div></section>`;

  // --- the two lists ---
  const tabs = on => { const tab = (id, name, n) => `<a href="${id ? ctx.href('tests', id) : '#tests'}" ${on === id ? 'aria-current="page"' : ''}>${name} (${n})</a>`; return `<nav class="tabs" aria-label="Questions">${tab('', 'To answer', open().length)}${tab('answered', 'Answered', answered().length)}</nav>`; };
  function ask() { ctx.title('Questions'); const list = open(), picked = at[0] === 'q' && find(at[1]), now = picked || list[0], n = list.indexOf(now), all = at[0] === 'all';
    if (at[0] === 'q' && !picked) return `${tabs('')}<div class="empty"><p>This question is no longer needed.</p><a class="btn" href="#tests">Next question</a></div>`;
    if (!now) return `${tabs('')}<div class="empty"><p>Nothing to answer right now. What you said, and what we did with it, is under Answered.</p></div>`;
    return `<div class="${all ? '' : 'wide'}">${tabs('')}</div>${all ? '' : `<div class="row ends slim"><b>${n < 0 ? 'Answered' : `${n + 1} of ${list.length}`}</b><a class="btn" href="${ctx.href('tests', 'all')}">All questions</a></div>`}
      <div class="ask"><nav class="list ${all ? '' : 'wide'}" aria-label="All questions">${list.map(x => `<a href="${ctx.href('tests', 'q', x.id)}" ${x === now ? 'aria-current="true"' : ''}><b>${esc(x.title)}</b><span>${esc(isTest(x) ? `A test to record, about ${x.minutes} min` : x.worth)}</span></a>`).join('')}</nav>
      <div class="${all ? 'wide' : ''}">${isTest(now) ? summary(now) : question(now)}</div></div>`; }
  function reply(q) { const m = said(q), done = q.done && q.answer?.at === m.at;
    return `<section class="card"><div class="meta">${done ? '<span class="chip ok">Done</span>' : '<span class="chip">Saved</span>'}<span>${esc(q.build)}</span><span>${esc(day(m.at))}</span></div><h2>${esc(q.title)}</h2>
      <p><b>You said:</b> ${esc([SAID[m.pick] || m.pick, m.note].filter(Boolean).join('. '))}</p><p>${done ? `<b>What changed:</b> ${esc(q.done.did)}` : '<span class="dim">We pick up new answers every 3 hours. What changed shows here.</span>'}</p>
      <div class="row"><a class="btn" href="${ctx.href('tests', 'q', q.id)}">Change answer</a></div></section>`; }
  const tested = t => t.result ? `<section class="card"><div class="meta">${state(t)}<span>${esc(t.build)}</span><span>${esc(day(t.result.at))}</span></div><h2>${esc(t.title)}</h2><p>${esc(t.result.said)}</p><p><b>What it changes:</b> ${esc(t.result.changes)}</p></section>`
    : `<section class="card"><div class="meta">${state(t)}<span>${esc(t.build)}</span></div><h2>${esc(t.title)}</h2><div class="row"><a class="btn" href="${ctx.href('tests', t.id)}">Open the steps</a></div></section>`;
  function history() { ctx.title('Questions'); return `${tabs('answered')}${answered().map(x => x.q ? reply(x.q) : tested(x.t)).join('') || '<div class="empty"><p>Nothing yet. Your answers show here, with what we changed because of them.</p></div>'}`; }

  // --- one test with its steps ---
  const runs = t => (t.runs || []).map((r, i) => `<div class="run"><b>${esc(r.name)}</b><div>${Array.from({ length: r.count }, (_, n) => `<button class="btn" data-run="${i}.${n}" aria-pressed="${!!mark(t.id).runs?.[`${i}.${n}`]}" aria-label="${esc(r.name)}, run ${n + 1}">${n + 1}</button>`).join('')}</div></div>`).join('');
  function one(t) { ctx.title(t.build); const s = mark(t.id).state;
    const act = t.result ? '' : `<section class="card"><h2>${t.runs?.length ? 'Runs' : 'Done?'}</h2>${t.runs?.length ? `<p class="dim">Press a number when that run is recorded.</p>${runs(t)}` : ''}<div class="row">${s ? '<button class="btn" data-state="">Put back</button>' : '<button class="btn main" data-state="recorded">I’ve recorded it</button><button class="btn" data-state="skip">Not worth my time</button>'}</div></section>`;
    return `<div class="head-in"><h2 class="big">${esc(t.title)}</h2><div class="meta">${state(t)}<span>${esc(t.build)}</span><span>About ${esc(t.minutes)} min</span></div><p class="lead">${esc(t.why)}</p></div>
      ${t.result ? `<section class="card"><h2>Result, ${esc(day(t.result.at))}</h2><p>${esc(t.result.said)}</p><p><b>What it changes:</b> ${esc(t.result.changes)}</p></section>` : ''}
      <div class="cols"><div class="side">${t.need?.length ? `<section class="card"><h2>Have ready</h2><ul class="need">${t.need.map(x => `<li>${esc(x)}</li>`).join('')}</ul></section>` : ''}
        <section class="card"><h2>${t.runs?.length ? 'Steps for every run' : 'Steps'}</h2><ol class="steps">${t.steps.map(x => `<li><span>${esc(x)}</span></li>`).join('')}</ol></section>${act}</div>
      <div class="side"><section class="card"><h2>Record</h2><p>${esc(t.record)}</p></section>
        <section class="card"><h2>What counts</h2><div class="means pass"><b>Yes</b><p>${esc(t.pass)}</p></div><div class="means fail"><b>No</b><p>${esc(t.fail)}</p></div>${t.until ? `<p class="dim">Until we know: ${esc(t.until)}</p>` : ''}</section></div></div>`; }

  let onShow; // the id of the question on the screen
  function draw() { const held = document.activeElement?.closest?.('.tests [data-run], .tests [data-pick]'), key = held && (held.dataset.run ? `[data-run="${held.dataset.run}"]` : `[data-pick="${CSS.escape(held.dataset.pick)}"]`), listed = el.querySelector('.list')?.scrollTop;
    const t = at[0] && !['q', 'all', 'answered'].includes(at[0]) && tests?.find(x => x.id === at[0]);
    onShow = at[0] === 'q' ? at[1] : !at[0] || at[0] === 'all' ? open()[0]?.id : null;
    if (!tests || !questions || !ready) el.innerHTML = failed ? '<div class="empty"><p>The questions couldn’t be read just now. They show here as soon as the app can read them.</p></div>' : ctx.waiting?.(at) ?? '<div class="skeleton" style="min-height:260px"></div>';
    else if (at[0] === 'answered') el.innerHTML = history();
    else if (!at[0] || at[0] === 'q' || at[0] === 'all') el.innerHTML = ask();
    else if (t) el.innerHTML = one(t);
    else { ctx.title('Questions'); el.innerHTML = '<div class="empty"><p>This test is no longer needed.</p><a class="btn" href="#tests">All questions</a></div>'; }
    if (listed) { const l = el.querySelector('.list'); if (l) l.scrollTop = listed; }
    if (key) el.querySelector(key)?.focus({ preventScroll: true }); }
  // A redraw while the owner types would close a phone's keyboard; whatever is new shows with their next press.
  const again = () => { if (!el.hidden && !(el.contains(document.activeElement) && document.activeElement.tagName === 'TEXTAREA')) draw(); ctx.changed?.(); };

  // One write at a time per document, always the newest: a quick second press must not overtake the first. Says whether the newest was kept.
  const queue = {};
  async function save(id, next) { const before = marks[id]; marks = { ...marks, [id]: { ...next, at: new Date().toISOString() } }; again(); const q = queue[id] ||= {}; q.next = marks[id]; if (q.busy) return; q.busy = true;
    while (q.next) { const now = q.next; q.next = null; try { if (!db) throw 0; await db.doc('tests/' + id).set(now); } catch { if (!q.next) { marks = { ...marks, [id]: before }; const m = id.startsWith('q-') && !drafts[id.slice(2)] && now; if (m) drafts[id.slice(2)] = { pick: m.pick, note: m.note }; again(); ctx.toast('That couldn’t be saved. Try again.'); } } } q.busy = false; }
  // The one after this in the list, or the first again after the last.
  const after = id => { const list = open(), i = list.findIndex(x => x.id === id), next = list[(i + 1) % list.length]; return next && next.id !== id ? next.id : null; };
  const go = id => { const want = id ? ctx.href('tests', 'q', id) : '#tests'; if (location.hash === want) draw(); else location.hash = want; scrollTo(0, 0); };

  el.addEventListener('input', e => { const q = e.target.tagName === 'TEXTAREA' && find(onShow); if (q) drafts[q.id] = { ...draft(q), note: e.target.value }; });
  el.addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; const id = at[0], m = mark(id), q = find(onShow);
    if ('pick' in b.dataset && q) { const d = draft(q); drafts[q.id] = { ...d, pick: d.pick === b.dataset.pick ? '' : b.dataset.pick }; draw(); return; }
    if (b.dataset.do && q) { const next = after(q.id), old = said(q), key = 'q-' + q.id;
      if (b.dataset.do === 'skip') return next ? go(next) : ctx.toast('This is the last one.');
      const d = b.dataset.do === 'back' ? { pick: '', note: '' } : { pick: draft(q).pick, note: draft(q).note.trim() };
      if (b.dataset.do === 'save' && !d.pick && !d.note) return ctx.toast('Pick an answer or write one first.');
      delete drafts[q.id]; save(key, d); const undo = () => save(key, { pick: old?.pick || '', note: old?.note || '' });
      ctx.toast(b.dataset.do === 'back' ? 'Taken back. It’s waiting for you again.' : 'Saved', undo);
      if (old) location.hash = ctx.href('tests', 'answered'); else go(next); return; }
    if (b.dataset.run) { const runs = { ...m.runs }; if (runs[b.dataset.run]) delete runs[b.dataset.run]; else runs[b.dataset.run] = true; save(id, { ...m, runs }); }
    else if ('state' in b.dataset) { const s = b.dataset.state; save(id, { ...m, state: s }); if (s) ctx.toast(s === 'recorded' ? 'Marked as recorded. Send the recording in the chat.' : 'Set aside. We use our best guess instead.', () => save(id, { ...m, state: '' })); } });

  ctx.watch('tests/tests.json', d => { tests = Array.isArray(d?.tests) ? d.tests : []; again(); }).catch(() => { failed = !tests; again(); });
  ctx.watch('tests/questions.json', d => { questions = Array.isArray(d?.questions) ? d.questions : []; again(); }).catch(() => { failed = !questions; again(); });
  Promise.resolve(ctx.db).catch(() => null).then(d => { db = d; if (!db) { ready = true; again(); return; }
    db.collection('tests').onSnapshot(s => { if (s.metadata?.fromCache && !ready) return; const now = {}; for (const x of s.docs) now[x.id] = queue[x.id]?.busy ? marks[x.id] : x.data(); marks = now; ready = true; again(); }, () => { if (!ready) { failed = true; again(); } }); });
  return { route(parts) { at = parts; draw(); }, home: () => ({ title: 'Questions', count: ready && questions ? open().length : 0, parts: ['tests'] }),
    up: parts => ['q', 'all', 'answered'].includes(parts?.[0]) ? null : undefined,
    search: () => [...(questions || []).map(q => ({ title: q.title, sub: `Question for ${q.build}`, parts: ['tests', 'q', q.id] })), ...(tests || []).map(t => ({ title: t.title, sub: t.result ? `Result: ${WORD[t.result.verdict]?.[1]}` : `Test for ${t.build}`, parts: ['tests', t.id] }))] }; } };
}
