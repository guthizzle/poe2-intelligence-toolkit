// Collect what characters wear from inside a page of poe.ninja: the lines on rare items per base, and creators' exact items.
//
// Paste this whole file into a browser tool on https://poe.ninja/poe2/builds/<league> (rules: data/ladder/README.md), then:
//   gear.worn("<overview slug>", [...])      how many level 95+ characters wear a rare kind, base or combination of lines, 8 s apart
//   gear.creators([...], "<league name>")    on https://poe.ninja/poe2/builds/streamers: creators' current characters, 20 s apart
//                                            `python tools/top_gear.py plan` prints both calls, filled in
//   gear.ladder("<overview slug>", 14, 3)    the exact items of the 3 highest characters of each of the 14 most played ascendancies, 20 s apart
//   gear.state()                       how far it is; it stops at the first answer that isn't 200
//   gear.text()                        the rows as jsonl, for tools/top_gear.py
// Counts name no player, and neither do ladder characters: they are kept as class, level, skill and place. Creators' characters are public
// ones they show on stream; keep that file in the private folder.
window.gear = (() => {
  const GAP = 8200, SLOW = 20000, td = new TextDecoder(), dicts = {}, out = [], log = [];
  let status = "not started", plan = 0;
  // A page in the background gets its own timers slowed to one a minute; a worker's keep time.
  const clock = new Worker(URL.createObjectURL(new Blob(["onmessage=e=>setTimeout(()=>postMessage(e.data[0]),e.data[1])"]))), waiting = {};
  let ticket = 0;
  clock.onmessage = e => { waiting[e.data](); delete waiting[e.data]; };
  const sleep = ms => new Promise(r => { waiting[++ticket] = r; clock.postMessage([ticket, ms]); });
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
  async function dictionary(hash) {  // the same name lists as in ladder_capture.js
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
      const d = fields(x), name = text(first(d, 1)), packed = first(d, 6), key = first(d, 11), strings = d.filter(e => e[0] === 7);
      if (packed) { const v = varints(packed); cols[name] = key ? await dictionary(ref[text(key)]).then(n => v.map(i => n[i])) : v; }
      else if (strings.length) cols[name] = strings.map(e => text(e[1]));
    }
    return {total: first(top, 1) || 0, dims, cols};
  }
  const hash = () => {
    const seen = performance.getEntriesByType("resource").map(e => /builds\/([0-9a-f]{64})\/search/.exec(e.name)).find(Boolean);
    if (!seen) throw new Error("no search in this page's requests: reload the builds page first");
    return seen[1];
  };
  async function get(url) {
    const r = await fetch(url);
    log.push([new Date().toISOString(), r.status]);
    if (r.status !== 200) throw new Error("status " + r.status);
    return r;
  }
  // A list as a value repeats the parameter: every line in it has to be on the item.
  const search = async (overview, params) => parse(new Uint8Array(await (await get(`/api/protected/poe2/builds/${hash()}/search?overview=${overview}&` +
    Object.entries(params).flatMap(([k, v]) => [].concat(v).map(x => `${k}=${encodeURIComponent(x).replace(/%20/g, "+")}`)).join("&"))).arrayBuffer()));

  async function guard(job) {
    if (status === "running") throw new Error("already running");
    status = "running";
    try { await job(); status = "done"; } catch (e) { status = "stopped: " + e; }
  }

  const SLOT = {"Body Armour": "BodyArmour", Amulet: "Amulet", Belt: "Belt", Boots: "Boots", Focus: "Focus", Gloves: "Gloves", Helmet: "Helmet",
    Quiver: "Quiver", Ring: "Ring", Shield: "Shield", Buckler: "Buckler"};
  const ask = (overview, item, base, lines) => {
    const slot = SLOT[item] || "Weapon";
    return search(overview, {items: "Rare " + item, "min-level": LEVEL, ...(base ? {["itembasetypes-" + slot]: base} : {}), ...(lines.length ? {["itemmods-" + slot]: lines} : {})});
  };
  const LEVEL = 95;  // who pays for dear gear
  const top = (r, name, n) => (r.dims[Object.keys(r.dims).find(k => k.startsWith(name))] || []).slice(0, n);

  // list: [[item, base or ""], ...] or, for an exact combination, [item, base or "", [lines], id]; `tools/top_gear.py plan` prints it.
  const worn = (overview, list) => guard(async () => {
    plan = list.length;
    for (const [item, base, lines, id] of list) {
      const r = await ask(overview, item, base, lines || []);
      out.push({kind: lines ? "combo" : "worn", time: new Date().toISOString(), id, item, base, asked: lines, level: LEVEL, total: r.total,
        lines: top(r, "itemmods-", 80), bases: top(r, "itembasetypes-", 40), classes: r.dims.class.slice(0, 6), skills: r.dims.skills.slice(0, 8)});
      await sleep(GAP);
    }
  });

  // An item with its lines by where they come from (I implicit, E enchantment, F fractured, D desecrated, C crafted) and each line's internal id.
  function slim(x, slot) {
    const m = x.itemData || x, all = k => m[k] || [], ids = k => ((m.mods || {})[k] || []).map(e => e.id);
    return {inv: slot || m.inventoryId, r: m.rarity, n: m.name, b: m.baseType, t: m.typeLine, il: m.ilvl, c: m.corrupted, s: m.sanctified, so: (m.sockets || []).length,
      ru: all("socketedItems").map(s => s.typeLine || s.baseType), p: all("properties").filter(p => (p.values || []).length).map(p => [p.name, p.values.map(v => v[0]).join("/")]),
      imp: all("implicitMods"), ench: all("enchantMods"), fr: all("fracturedMods"), ex: all("explicitMods"), de: all("desecratedMods"), cr: all("craftedMods"),
      ids: {ex: ids("explicit"), fr: ids("fractured"), de: ids("desecrated"), cr: ids("crafted")}};
  }

  // A creator's current characters: trade league, level 90 and up, seen within a week. The league's name is the one most rows show.
  const creators = (names, league, least = 90) => guard(async () => {
    plan = names.length;
    const found = [];
    for (const n of names) {
      const {cols: c} = await search("streamers", {streamername: n});
      (c.name || []).forEach((name, i) => {
        if (c.league[i] === league && c.level[i] >= least && !/^>/.test(c.seen[i])) found.push({creator: n, name, account: c.account[i], cls: c.class[i],
          level: c.level[i], skill: (c["dps.skill"] || [])[i]});
      });
      await sleep(GAP);
    }
    await wear(found, "streamers", f => ({kind: "character", creator: f.creator, name: f.name}));
  });

  async function wear(found, overview, who) {
    plan += found.length;
    for (const f of found) {
      const r = await (await get(`/api/protected/characters/poe2/builds/${hash()}/character?account=${encodeURIComponent(f.account)}&name=${
        encodeURIComponent(f.name)}&overview=${overview}`)).json();
      out.push({...who(f), cls: f.cls, level: f.level, skill: f.skill, items: [...r.items.map(x => slim(x)), ...(r.jewels || []).map(x => slim(x, "Jewel"))]});
      await sleep(SLOW);
    }
  }

  // The site lists each ascendancy's characters highest level first. Damage isn't used to choose: some players inflate it (data/ladder/README.md).
  const ladder = (overview, classes = 14, each = 3) => guard(async () => {
    const all = (await search(overview, {})).dims.class.slice(0, classes), found = [];
    plan = 1 + all.length;
    await sleep(GAP);
    for (const [cls] of all) {
      const {cols: c} = await search(overview, {class: cls});
      for (let i = 0; i < Math.min(each, (c.name || []).length); i++)
        found.push({name: c.name[i], account: c.account[i], cls, level: c.level[i], skill: (c["dps.skill"] || [])[i], place: i + 1});
      await sleep(GAP);
    }
    await wear(found, overview, f => ({kind: "ladder", place: f.place}));
  });
  return {worn, creators, ladder, search, get, out, state: () => ({status, done: log.length, plan, rows: out.length, last: log[log.length - 1]}),
    text: () => out.map(r => JSON.stringify(r)).join("\n") + "\n"};
})();
