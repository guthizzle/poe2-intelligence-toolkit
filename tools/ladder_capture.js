// Collect a poe.ninja ladder snapshot from inside a page of poe.ninja (decision 0008; how to: data/ladder/README.md).
//
// Paste this whole file into the page's console or a browser tool on https://poe.ninja/poe2/builds/<league>, then:
//   ladder.run("<overview slug, e.g. conquerors-of-wraeclast>")   starts; one request at a time, 8.2 s apart, about 30 minutes
//   ladder.state()                                                how far it is; it stops at the first answer that isn't 200
//   ladder.file("meta", {date, raw_id, ...}) / ladder.file("tree", {...})   the text of the two jsonl files
// The search hash is read from the page's own requests. Nothing keeps a character or account name. No other site is called.
window.ladder = (() => {
  const GAP = 8200, td = new TextDecoder(), dicts = {}, out = [], log = [];
  let status = "not started", plan = 0, base = "", started = "", ended = "";
  const sleep = ms => new Promise(r => setTimeout(r, ms));

  // The answers are protobuf: [[field, number or bytes], ...]
  function varint(b, at) {
    let r = 0, m = 1, x;
    do { x = b[at.p++]; r += (x & 127) * m; m *= 128; } while (x & 128);
    return r;
  }
  function fields(b) {
    const at = {p: 0}, o = [];
    while (at.p < b.length) {
      const t = varint(b, at), wire = t & 7, f = Math.floor(t / 8);
      if (wire === 0) o.push([f, varint(b, at)]);
      else if (wire === 2) { const n = varint(b, at); o.push([f, b.subarray(at.p, at.p + n)]); at.p += n; }
      else if (wire === 5) { o.push([f, null]); at.p += 4; }
      else if (wire === 1) { o.push([f, null]); at.p += 8; }
      else throw new Error("unknown wire type " + wire);
    }
    return o;
  }
  const first = (d, f) => (d.find(x => x[0] === f) || [])[1];
  const text = x => x ? td.decode(x) : "";
  function varints(b) { const at = {p: 0}, o = []; while (at.p < b.length) o.push(varint(b, at)); return o; }

  // Name lists: count at byte 12, block count at byte 28, lengths from byte 36 + 8 x blocks, then the names end to end.
  async function dictionary(hash) {
    if (dicts[hash]) return dicts[hash];
    const b = new Uint8Array(await (await fetch("/api/lookup/poe2/builds/dictionary/" + hash)).arrayBuffer());
    const view = new DataView(b.buffer), n = view.getUint32(12, true), at = {p: 36 + 8 * view.getUint32(28, true)};
    const lengths = Array.from({length: n}, () => varint(b, at));
    return dicts[hash] = lengths.map(l => { at.p += l; return td.decode(b.subarray(at.p - l, at.p)); });
  }

  async function parse(b) {
    const top = fields(fields(b)[0][1]), ref = {}, dims = {}, cols = {};
    for (const [f, x] of top) if (f === 6) { const d = fields(x); ref[text(first(d, 1))] = text(first(d, 2)); }
    for (const [f, x] of top) if (f === 2) {
      const d = fields(x), names = await dictionary(ref[text(first(d, 2))]);
      dims[text(first(d, 1))] = d.filter(e => e[0] === 3).map(e => { const c = fields(e[1]); return [names[first(c, 1) || 0], first(c, 2) || 0]; })
        .sort((a, c) => c[1] - a[1]);
    }
    for (const [f, x] of top) if (f === 12) {
      const d = fields(x), name = text(first(d, 1));
      if (name === "name" || name === "account") continue;
      const packed = first(d, 6), key = first(d, 11), strings = d.filter(e => e[0] === 7);
      if (packed) { const v = varints(packed); cols[name] = key ? await dictionary(ref[text(key)]).then(n => v.map(i => n[i])) : v; }
      else if (strings.length) cols[name] = strings.map(e => text(e[1]));
    }
    return {total: first(top, 1), dims, cols};
  }

  const number = s => {
    const m = /^([\d.,]+)([kMBT]?)/.exec(s || "");
    return m ? Math.round(parseFloat(m[1].replace(/,/g, "")) * ({k: 1e3, M: 1e6, B: 1e9, T: 1e12}[m[2]] || 1)) : null;
  };
  const quartiles = a => {
    a = a.filter(x => x !== null).sort((x, y) => x - y);
    return a.length ? [.25, .5, .75].map(f => a[Math.round(f * (a.length - 1))]) : null;
  };
  const LIMITS = {traits: 7, class: 40, skills: 15, allskills: 25, spiritgems: 12, items: 25, keypassives: 15, anointed: 10, weaponmode: 6, squireitems: 6};
  const limit = (p, dim) => p.skills ? (dim.startsWith("linkedgems") ? 20 : LIMITS[dim] || 0) : 200;

  async function one(params) {
    const query = Object.entries(params).map(([k, v]) => `${k}=${encodeURIComponent(v).replace(/%20/g, "+")}`)
      .concat(params.sort ? [] : ["heatmap=true"]).join("&");
    const time = new Date().toISOString(), r = await fetch(`${base}&${query}`);
    log.push([time, r.status, query]);
    if (r.status !== 200) throw new Error("status " + r.status);
    const {total, dims, cols: c} = await parse(new Uint8Array(await r.arrayBuffer()));
    const dps = Object.keys(c).find(k => /^dps.*\.total$/.test(k));
    if (params.sort) {
      out.push({kind: "sorted", params, total, rows: {cls: c.class, level: c.level, life: c.life, es: c.energyshield,
        ehp: c.ehp__str, dps: c[dps] || null, skill: c["dps.skill"] || null}});
      return;
    }
    const rec = {params, total, dims: {}, rows: {n: c.life.length, life: quartiles(c.life), es: quartiles(c.energyshield),
      ehp: quartiles(c.ehp__str.map(number)), dps: dps ? quartiles(c[dps].map(number)) : null,
      esOverLife: +(c.life.filter((l, i) => c.energyshield[i] > l).length / c.life.length).toFixed(2)}};
    for (const [k, v] of Object.entries(dims)) if (k !== "passiveids" && k !== "affinities" && limit(params, k)) rec.dims[k] = v.slice(0, limit(params, k));
    if (c["dps.skill"] && !params.skills) {
      const n = {};
      for (const s of c["dps.skill"]) n[s] = (n[s] || 0) + 1;
      rec.dpsSkills = Object.entries(n).sort((a, b) => b[1] - a[1]);
    }
    const least = Math.max(5, total * 0.002);
    out.push(rec, {kind: "heatmap", params, total, passives: dims.passiveids.filter(x => x[1] >= least)});
    return {rec, classes: dims.class};
  }

  async function run(overview) {
    if (status === "running") throw new Error("already running");
    const seen = performance.getEntriesByType("resource").map(e => /builds\/([0-9a-f]{64})\/search/.exec(e.name)).find(Boolean);
    if (!seen) throw new Error("no search in this page's requests: reload the builds page first");
    base = `/api/protected/poe2/builds/${seen[1]}/search?overview=${overview}`;
    status = "running"; started = new Date().toISOString(); out.length = log.length = 0;
    try {
      const classes = (await one({})).classes.filter(x => x[1] >= 100).map(x => x[0]), builds = [];
      plan = 1 + classes.length;
      for (const c of classes) {
        await sleep(GAP);
        const {rec} = await one({class: c});
        for (const [s, n] of (rec.dpsSkills || []).slice(0, 4)) if (s && n >= 8) builds.push({class: c, skills: s});
      }
      const sorted = [{sort: "dps"}, {sort: "ehp"}, ...classes.flatMap(c => [{class: c, sort: "dps"}, {class: c, sort: "ehp"}])];
      plan += builds.length + sorted.length;
      for (const p of builds) { await sleep(GAP); await one(p); }
      for (const r of out.filter(r => r.dims && r.params.skills && r.total >= 1000)) { sorted.push({...r.params, sort: "dps"}); plan++; }
      for (const p of sorted) { await sleep(GAP); await one(p); }
      status = "done";
    } catch (e) { status = "stopped: " + e; }
    ended = new Date().toISOString();
  }

  function file(which, meta) {
    const rows = out.filter(r => (which === "meta") === !r.kind);
    const count = k => out.filter(r => r.kind === k).length;
    const head = {_meta: true, ...meta, captured: `${started} to ${ended}`, endpoint: base, requests: log.length,
      errors: log.filter(x => x[1] !== 200).length, personal_data: "no account or character names kept"};
    if (which === "tree") Object.assign(head, {heatmap_searches: count("heatmap"), sorted_searches: count("sorted"), characters: 0,
      heatmap_min_share: "0.2% of the search, at least 5 characters", search_log: log});
    return [head, ...rows].map(r => JSON.stringify(r)).join("\n") + "\n";
  }
  return {run, file, state: () => ({status, done: log.length, plan, last: log[log.length - 1]})};
})();
