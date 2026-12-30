/* The passive tree with the game's own art, drawn by the graphics chip. It knows no builds: show() is told what is taken.
   Data and pictures come from tree/, which tools/tree_art.py makes. Nothing is drawn while nothing changes. */
(() => {
const [SMALL, NOTABLE, KEYSTONE, SOCKET, START, ASC_START, PAINTING, REWARD] = [0, 1, 2, 3, 4, 5, 6, 7];
const [ID, X, Y, KIND, ASC, ICON, NAME, LINES, MORE] = [0, 1, 2, 3, 4, 5, 6, 7, 8]; // the columns of a passive in the data
const ICON_HALF = [37, 54, 82, 76, 0, 0, 0, 72], FRAME_HALF = [54, 80, 120, 76, 0, 50, 0, 80]; // half widths on the tree, as the game has them
const WHITE = [255, 255, 255], FOUND = [96, 220, 255], NEW = [96, 200, 255], GONE = [255, 74, 60];
const SETS = [null, [221, 0, 34], [51, 255, 119], [64, 160, 255]]; // weapon sets, in Path of Building's colours
const MAX = 1.1, STRIPS = ['Character', 'CharacterAscendancy', 'CharacterPlanned'], STATES = ['Normal', 'Intermediate', 'Active'];
const key = name => name.toLowerCase().replace(/[^\w]+/g, '-').replace(/^-|-$/g, '');

/* ---- files, each asked for once ---- */
const kept = new Map(), once = (k, make) => { if (!kept.has(k)) kept.set(k, make().catch(e => { kept.delete(k); throw e; })); return kept.get(k); };
const ask = async path => { const r = await fetch('tree/' + path); if (!r.ok) throw Error(`${path}: ${r.status}`); return r; };
const data = version => once(version, async () => {
  if (!/^\d+_\d+$/.test(version)) throw Error('no such tree');
  const d = await (await ask(version + '.json')).json(), N = d.nodes.length;
  d.at = new Map(d.nodes.map((n, i) => [n[ID], i])); d.near = Array.from({ length: N }, () => []);
  for (const [a, b] of d.links) { d.near[a].push(b); d.near[b].push(a); }
  d.words = d.nodes.map(n => [n[NAME], ...n[LINES].map(l => d.lines[l]), ...(n[MORE].o || []).flatMap(o => [o[2], ...o[4].map(l => d.lines[l])])].join('\n').toLowerCase());
  return d;
});
const bitmap = file => once(file, async () => createImageBitmap(await (await ask(file)).blob(), { premultiplyAlpha: 'premultiply', colorSpaceConversion: 'none' }));

/* ---- drawing ---- */
const QUAD = [`#version 300 es
layout(location=0) in vec2 at;layout(location=1) in vec2 size;layout(location=2) in vec4 box;layout(location=3) in vec4 tint;layout(location=4) in vec4 fx;
uniform vec2 cam,view,turn;uniform float zoom;out vec2 uv;out vec4 t;out vec2 f;
void main(){vec2 c=vec2(gl_VertexID&1,gl_VertexID>>1);uv=mix(box.xy,box.zw,c);t=tint;f=fx.xy;vec2 h=size*max(1.,fx.z*255./10./(size.x*zoom)),p=(c*2.-1.)*h;
p=vec2(p.x*turn.x-p.y*turn.y,p.x*turn.y+p.y*turn.x);vec2 s=(at+p-cam)*zoom/view*2.;gl_Position=vec4(s.x,-s.y,0,1);}`, `#version 300 es
precision mediump float;uniform sampler2D art;uniform float dim;in vec2 uv;in vec4 t;in vec2 f;out vec4 o;
void main(){vec4 c=texture(art,uv);c.rgb=mix(c.rgb,vec3(dot(c.rgb,vec3(.3,.59,.11))),f.x)*t.rgb*dim;c*=t.a;c.a*=1.-f.y;o=c;}`];
const LINE = [`#version 300 es
layout(location=0) in vec2 at;layout(location=1) in vec2 side;layout(location=2) in vec2 k;layout(location=3) in vec4 tint;
uniform vec2 cam,view;uniform float zoom,least;out float v;flat out float row;out vec4 t;
void main(){v=k.x;row=k.y;t=tint;vec2 s=(at+side*k.x*max(14.5,least/zoom)-cam)*zoom/view*2.;gl_Position=vec4(s.x,-s.y,0,1);}`, `#version 300 es
precision mediump float;uniform sampler2D art;uniform float dim;in float v;flat in float row;in vec4 t;out vec4 o;
void main(){float w=fwidth(v)*.2;vec4 c=vec4(0);for(int i=-2;i<=2;i++)c+=texture(art,vec2((v+float(i)*w)*.5+.5,(row+.5)/9.));c*=.2;c.rgb*=t.rgb*dim;o=c*t.a;}`];

function painter(canvas, lost) {
  const gl = canvas.getContext('webgl2', { alpha: false, antialias: false, depth: false, stencil: false, powerPreference: 'high-performance' });
  if (!gl) return null;
  const program = ([v, f]) => { const p = gl.createProgram(); for (const [t, s] of [[gl.VERTEX_SHADER, v], [gl.FRAGMENT_SHADER, f]]) { const h = gl.createShader(t); gl.shaderSource(h, s); gl.compileShader(h); gl.attachShader(p, h); }
    gl.linkProgram(p); if (!gl.getProgramParameter(p, gl.LINK_STATUS) && !gl.isContextLost()) throw Error(gl.getProgramInfoLog(p)); const u = {}; for (const n of ['cam', 'view', 'zoom', 'turn', 'dim', 'least']) u[n] = gl.getUniformLocation(p, n); return { p, u }; };
  const quad = program(QUAD), line = program(LINE), art = new Map(), stores = new Map();
  gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.clearColor(8 / 255, 12 / 255, 17 / 255, 1);
  const texture = (name, put, mips) => { const t = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, t); put(); for (const s of [gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T]) gl.texParameteri(gl.TEXTURE_2D, s, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, mips ? gl.LINEAR_MIPMAP_LINEAR : gl.LINEAR); if (mips) gl.generateMipmap(gl.TEXTURE_2D); art.set(name, t); };
  const store = (name, bytes) => { let s = stores.get(name); if (!s) stores.set(name, s = { b: gl.createBuffer(), n: 0 }); gl.bindBuffer(gl.ARRAY_BUFFER, s.b); gl.bufferData(gl.ARRAY_BUFFER, bytes, gl.DYNAMIC_DRAW); };
  canvas.addEventListener('webglcontextlost', e => { e.preventDefault(); lost(); });
  const attribute = (k, n, type, norm, stride, at, each) => { gl.enableVertexAttribArray(k); gl.vertexAttribPointer(k, n, type, norm, stride, at); gl.vertexAttribDivisor(k, each); };
  return { gl, has: n => art.has(n), store,
    image: (name, bitmap) => texture(name, () => gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, bitmap), true),
    pixels: (name, w, h, bytes) => texture(name, () => gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, bytes), false),
    drop: name => { gl.deleteTexture(art.get(name)); art.delete(name); },
    start(cam, w, h, ratio) { gl.viewport(0, 0, w, h); gl.clear(gl.COLOR_BUFFER_BIT); for (const { p, u } of [quad, line]) { gl.useProgram(p); gl.uniform2f(u.cam, cam.x, cam.y); gl.uniform2f(u.view, w, h); gl.uniform1f(u.zoom, cam.s * ratio); } },
    quads(name, picture, from, n, dim = 1, angle = 0) { if (!n || !art.has(picture)) return; gl.useProgram(quad.p); gl.uniform1f(quad.u.dim, dim); gl.uniform2f(quad.u.turn, Math.cos(angle), Math.sin(angle)); gl.bindTexture(gl.TEXTURE_2D, art.get(picture)); gl.bindBuffer(gl.ARRAY_BUFFER, stores.get(name).b);
      const o = from * 40; attribute(0, 2, gl.FLOAT, false, 40, o, 1); attribute(1, 2, gl.FLOAT, false, 40, o + 8, 1); attribute(2, 4, gl.FLOAT, false, 40, o + 16, 1); attribute(3, 4, gl.UNSIGNED_BYTE, true, 40, o + 32, 1); attribute(4, 4, gl.UNSIGNED_BYTE, true, 40, o + 36, 1); gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, 4, n); },
    lines(name, n, least, dim = 1) { if (!n || !art.has('strips')) return; gl.useProgram(line.p); gl.uniform1f(line.u.dim, dim); gl.uniform1f(line.u.least, least); gl.bindTexture(gl.TEXTURE_2D, art.get('strips')); gl.bindBuffer(gl.ARRAY_BUFFER, stores.get(name).b);
      attribute(0, 2, gl.FLOAT, false, 28, 0, 0); attribute(1, 2, gl.FLOAT, false, 28, 8, 0); attribute(2, 2, gl.FLOAT, false, 28, 16, 0); attribute(3, 4, gl.UNSIGNED_BYTE, true, 28, 24, 0); gl.disableVertexAttribArray(4); gl.drawArrays(gl.TRIANGLES, 0, n); } };
}
/* pictures to draw, gathered by the sheet they are on */
class Quads {
  constructor() { this.by = new Map(); }
  add(sheet, box, size, x, y, hx, hy, [r, g, b], a, grey = 0, light = 0, least = 0) { let l = this.by.get(sheet); if (!l) this.by.set(sheet, l = []); l.push(x, y, hx, hy, box[0] / size[0], box[1] / size[1], box[2] / size[0], box[3] / size[1], r | g << 8 | b << 16 | a * 255 << 24, grey * 255 | light * 255 << 8 | least * 10 << 16); }
  pack() { let n = 0; this.runs = []; for (const [sheet, l] of this.by) { this.runs.push([sheet, n, l.length / 10]); n += l.length / 10; } const f = new Float32Array(n * 10), u = new Uint32Array(f.buffer); let o = 0;
    for (const l of this.by.values()) for (let i = 0; i < l.length; i += 10, o += 10) { for (let k = 0; k < 8; k++) f[o + k] = l[i + k]; u[o + 8] = l[i + 8]; u[o + 9] = l[i + 9]; } this.by = null; return f; }
}
function ribbon(out, d, link, row, [r, g, b], a = 1) { // two triangles for each step along a line or an arc
  const [i, j, , cx, cy, rad, from, turn] = link, A = d.nodes[i], B = d.nodes[j], c = (r | g << 8 | b << 16 | a * 255 << 24), p = [];
  if (cx === undefined) { const dx = B[X] - A[X], dy = B[Y] - A[Y], l = Math.hypot(dx, dy) || 1; for (const n of [A, B]) p.push([n[X], n[Y], -dy / l, dx / l]); }
  else for (let k = 0, n = Math.max(1, Math.ceil(Math.abs(turn) / Math.min(.11, Math.sqrt(4 / rad)))); k <= n; k++) { const t = from + turn * k / n, x = Math.cos(t), y = Math.sin(t); p.push([cx + x * rad, cy + y * rad, x, y]); }
  for (let k = 1; k < p.length; k++) for (const [q, v] of [[p[k - 1], -1], [p[k - 1], 1], [p[k], -1], [p[k], -1], [p[k - 1], 1], [p[k], 1]]) out.push(q[0], q[1], q[2], q[3], v, row, c);
}
const packLines = l => { const f = new Float32Array(l), u = new Uint32Array(f.buffer); for (let i = 6; i < l.length; i += 7) u[i] = l[i]; return f; };

/* ---- the view ---- */
/* on: { card(node, pinned) -> html for the tip, picked(id), changed(plan) } */
function create(on) {
const el = document.createElement('div'); el.className = 'pt';
el.innerHTML = `<canvas tabindex="0" role="application" aria-label="Passive tree. Drag to move, scroll or pinch to zoom, arrow keys and plus or minus also work. Every passive the build takes is in the list beside it."></canvas><div class="pt-wait" role="status">Loading the tree…</div><div class="pt-tip" hidden></div>`;
const [canvas, wait, tip] = el.children;
let d = null, want = null, tried = null, P = null, cam = { x: 0, y: 0, s: .05 }, W = 0, H = 0, ratio = 1, least = .02, asked = 0, dirty = false, drawn = 0;
let shown = [], cells = new Map(), look = [], taken = new Map(), base = new Map(), hits = null, hover = -1, sel = -1, plan = false, past = [], roots = [], base_ = null, lit_ = null, glows_ = null, over_ = null, baseLines = 0, litLines = 0, overLines = 0, picks = {};
const touch = matchMedia('(pointer: coarse)');

const draw = () => { if (!dirty) { dirty = true; requestAnimationFrame(paint); } };
function paint() {
  dirty = false; if (!P || !d || !W || P.gl.isContextLost()) return; const t = performance.now(), quiet = hits ? .38 : 1;
  P.start(cam, canvas.width, canvas.height, ratio);
  if (base_) {
    P.quads('middle', want.portrait, 0, 1, quiet); P.quads('middle', 'ring', 2, 1, quiet, want.angle); P.quads('middle', 'ring', 1, 1, quiet);
    for (const [s, from, n] of base_.back) P.quads('back', s, from, n, quiet);
    for (const [s, from, n] of glows_.runs) P.quads('glows', s, from, n, quiet);
    P.lines('base', baseLines, 1.3, quiet); P.lines('lit', litLines, 2.4, quiet); P.lines('over', overLines, 3.4);
    for (const [s, from, n] of base_.runs) P.quads('nodes', s, from, n, quiet);
    for (const [s, from, n] of lit_.runs) P.quads('taken', s, from, n, quiet);
    for (const [s, from, n] of over_.runs) P.quads('top', s, from, n);
  }
  drawn = performance.now() - t; api.frames++;
}

/* what a passive looks like and says for this class, ascendancy and choice */
function dress(i) {
  const n = d.nodes[i], m = n[MORE], sheet = n[ASC] || 'main', out = { icon: n[ICON], sheet, frame: m.f == null ? d.frames.own[n[KIND]] : d.frames.more[m.f], frames: sheet, name: n[NAME], lines: n[LINES].map(l => d.lines[l]) };
  const said = want.texts?.get(n[ID]), pick = picks[n[ID]] ?? (said && m.o?.find(o => said[0] === o[2] || said[0] === o[0])?.[0]), o = m.o?.find(o => o[0] === want.cls || o[0] === want.asc) || (pick && m.o?.find(o => o[0] === pick));
  if (o) { const pack = o[0] === want.asc && d.sheets[o[0]] ? o[0] : sheet; if (o[3] >= 0) { out.icon = o[3]; out.sheet = pack; } if (o[5] != null) { out.frame = d.frames.more[o[5]]; out.frames = pack; } out.name = o[2]; out.effect = o[1]; if (o[4].length) out.lines = o[4].map(l => d.lines[l]); }
  if (said && !picks[n[ID]]) { [out.name, out.lines] = said; }
  return out;
}
const isShown = i => { const n = d.nodes[i], m = n[MORE]; if (n[ASC] && n[ASC] !== want.home) return false; if (n[KIND] === START) return false;
  if (m.hide && !taken.has(i)) return false; if (m.need && !m.need.every(x => taken.has(d.at.get(x)))) return false;
  if (m.when) { const p = d.at.get(m.when[0]), e = taken.has(p) ? look[p]?.effect : undefined; return e === m.when[1]; } return true; };
const iconHalf = n => n[MORE].socket ? 80 : ICON_HALF[n[KIND]], frameHalf = n => n[KIND] === ASC_START ? 0 : n[ASC] ? n[KIND] === SMALL || n[MORE].socket ? 80 : 100 : FRAME_HALF[n[KIND]];
function put(q, i, state, { halo, strong = 1, wide = 1, grey = 0, tint = WHITE, shade = 255, min = 0 } = {}) {
  const n = d.nodes[i], l = look[i], S = d.sheets[l.sheet], F = d.sheets[l.frames], hf = frameHalf(n), hi = iconHalf(n), t = taken.get(i);
  if (n[KIND] === ASC_START) { const s = d.sheets.main; q.add('main', s.at[d.named.middle], s.size, n[X], n[Y], 50, 50, WHITE, 1); return; }
  if (halo) q.add(l.frames, F.at[l.frame[3]], F.size, n[X], n[Y], hf * 1.5 * wide, hf * 1.5 * wide, halo, strong, 0, .6, min * 1.7);
  const icon = () => { if (l.icon >= 0 && n[KIND] !== SOCKET) q.add(l.sheet, S.at[l.icon], S.size, n[X], n[Y], hi, hi, [shade, shade, shade], 1, grey, 0, min * .68); };
  const frame = () => { const amulet = t?.granted && n[KIND] === NOTABLE && !n[ASC] && d.named.anoint != null, s = amulet ? d.sheets.main : F; q.add(amulet ? 'main' : l.frames, s.at[amulet ? d.named.anoint : l.frame[state]], s.size, n[X], n[Y], hf, hf, tint, 1, 0, 0, min); };
  if (n[KIND] === REWARD) { frame(); icon(); } else { icon(); frame(); }
  const jewel = t && want.jewels?.get(n[ID]); if (jewel) { const s = d.sheets.main, k = d.named['jewel ' + jewel.name] ?? d.named['jewel ' + jewel.base]; if (k != null) q.add('main', s.at[k], s.size, n[X], n[Y], hf, hf, WHITE, 1, 0, 0, min); }
}
const glow = (q, i, a) => { const g = d.nodes[i][MORE].g, s = d.sheets.glow; if (g != null) q.add('glow', s.at[g], s.size, d.nodes[i][X], d.nodes[i][Y], 380, 380, WHITE, a); };
const art = link => d.nodes[link[0]][MORE].planned || d.nodes[link[1]][MORE].planned ? 2 : d.nodes[link[0]][ASC] ? 1 : 0;
const linked = (a, b) => { const x = taken.get(a), y = taken.get(b); return x && y && (!x.set || !y.set || x.set === y.set); };

/* The tree as if nothing were taken. It only changes with the class, or when a passive opens or hides others. */
let on_ = null, dressed = '';
function ground() {
  const N = d.nodes.length, on = new Uint8Array(N); let same = on_?.length === N && !dressed; dressed = '';
  for (let i = 0; i < N; i++) { on[i] = isShown(i) ? 1 : 0; if (same && on[i] !== on_[i]) same = false; }
  on_ = on; if (same && base_) return;
  shown = []; cells = new Map(); const back = new Quads(), nodes = new Quads(), lines = [];
  for (let i = 0; i < N; i++) if (on[i]) { const n = d.nodes[i];
    if (n[KIND] === PAINTING) { glow(back, i, .15); continue; }
    glow(back, i, .15);
    if (n[KIND] !== ASC_START) { shown.push(i); const c = Math.floor(n[X] / 300) * 1e4 + Math.floor(n[Y] / 300); cells.has(c) ? cells.get(c).push(i) : cells.set(c, [i]); }
    put(nodes, i, 0, { shade: 128 }); }
  for (const l of d.links) if (!l[2] && on[l[0]] && on[l[1]]) ribbon(lines, d, l, art(l) * 3, WHITE);
  P.store('back', back.pack()); P.store('nodes', nodes.pack()); P.store('base', packLines(lines)); base_ = { back: back.runs, runs: nodes.runs }; baseLines = lines.length / 7;
}
const dressAll = () => { dressed = 'new'; look = d.nodes.map((n, i) => !n[ASC] || n[ASC] === want.home ? dress(i) : null); };
/* what is taken, over it */
function scene() {
  ground(); const glows = new Quads(), lit = new Quads(), lines = [];
  for (const [i, t] of taken) { if (!on_[i]) continue; glow(glows, i, 1); const c = SETS[t.set]; put(lit, i, 2, { tint: c && !d.nodes[i][ASC] ? c : WHITE, min: 3.6 }); }
  for (const l of d.links) if (!l[2] && linked(l[0], l[1]) && on_[l[0]] && on_[l[1]]) { const c = SETS[taken.get(l[0]).set || taken.get(l[1]).set]; ribbon(lines, d, l, art(l) * 3 + 2, c || WHITE); }
  P.store('glows', glows.pack()); P.store('taken', lit.pack()); P.store('lit', packLines(lines)); glows_ = glows; lit_ = lit; litLines = lines.length / 7; top();
}
function middle() { const q = new Quads(), one = (s, k, h) => q.add('m', d.sheets[s].at[k], d.sheets[s].size, 0, 0, h, h, WHITE, 1); one(want.portrait, 0, 1500); one('ring', 0, 2000); one('ring', 1, 2000); P.store('middle', q.pack()); }
/* the pressed and pointed-at passive, what was searched for, and what a change would do */
function top() {
  if (!lit_) return; const q = new Quads(), lines = [], light = (i, c, strong, min) => put(q, i, taken.has(i) ? 2 : 1, { halo: c, strong, min });
  if (hits) for (const i of hits) put(q, i, taken.has(i) ? 2 : 0, { halo: FOUND, strong: 1, tint: FOUND, min: 4.5 });
  if (plan) { for (const i of taken.keys()) if (!base.has(i) && look[i]) put(q, i, 2, { halo: NEW, strong: 1, min: 4 }); for (const i of base.keys()) if (!taken.has(i) && look[i]) put(q, i, 0, { halo: GONE, strong: .8, min: 4, grey: .8, shade: 130 }); }
  if (plan && hover >= 0) { const way = taken.has(hover) ? loses(hover) : route(hover); if (way) { const s = new Set(way), c = taken.has(hover) ? GONE : NEW;
    for (const l of d.links) if (!l[2] && (s.has(l[0]) && (s.has(l[1]) || taken.has(l[1])) || s.has(l[1]) && taken.has(l[0]))) ribbon(lines, d, l, art(l) * 3 + 1, taken.has(hover) ? GONE : WHITE); for (const i of way) if (i !== hover) light(i, c, .9, 4); } }
  if (sel >= 0 && look[sel] && isShown(sel)) { put(q, sel, taken.has(sel) ? 2 : 1, { halo: WHITE, strong: 1, wide: 1.2, min: 6 }); }
  if (hover >= 0 && hover !== sel) light(hover, plan && taken.has(hover) ? GONE : WHITE, 1, 4);
  P.store('top', q.pack()); P.store('over', packLines(lines)); over_ = q; overLines = lines.length / 7; draw();
}

/* ---- points ---- */
const passable = i => { const n = d.nodes[i]; return n[KIND] !== START && n[KIND] !== ASC_START && n[KIND] !== PAINTING && isShown(i); };
function route(to) { // the fewest new passives from what is taken to this one
  if (!passable(to)) return null; if (d.nodes[to][MORE].hide || d.nodes[to][KIND] === REWARD) return [to]; const from = new Map(), queue = [];
  for (const i of [...taken.keys(), ...roots]) if (!from.has(i) && d.nodes[i][ASC] === d.nodes[to][ASC]) { from.set(i, -1); queue.push(i); }
  for (let k = 0; k < queue.length; k++) { const i = queue[k]; if (i === to) { const way = []; for (let x = i; from.get(x) !== -1; x = from.get(x)) way.push(x); return way; }
    for (const j of d.near[i]) if (!from.has(j) && d.nodes[j][ASC] === d.nodes[to][ASC] && passable(j)) { from.set(j, i); queue.push(j); } }
  return null; }
function reached(set) { const seen = new Set(roots), queue = [...roots]; for (let k = 0; k < queue.length; k++) for (const j of d.near[queue[k]]) if (set.has(j) && !seen.has(j) && d.nodes[j][ASC] === d.nodes[queue[k]][ASC]) { seen.add(j); queue.push(j); } return seen; }
function loses(i) { const before = reached(taken), left = new Set(taken.keys()); left.delete(i); const after = reached(left); return [i, ...[...left].filter(j => before.has(j) && !after.has(j))]; }
const keepPast = () => { past.push([new Map(taken), { ...picks }]); if (past.length > 200) past.shift(); };
function toggle(i) {
  if (roots.includes(i)) return; keepPast();
  if (taken.has(i)) { const n = Object.keys(picks).length; for (const j of loses(i)) { taken.delete(j); delete picks[d.nodes[j][ID]]; } if (Object.keys(picks).length !== n) dressAll(); }
  else { const way = route(i); if (!way) { past.pop(); return; } for (const j of way) { taken.set(j, base.get(j) || { set: 0 }); if (d.nodes[j][MORE].option) for (const p of d.near[j]) for (const o of d.near[p]) if (o !== j && d.nodes[o][MORE].option) taken.delete(o); } }
  settle(); }
function settle() { scene(); on.changed?.(state()); if (sel >= 0) tell(); }
const counted = i => { const n = d.nodes[i]; return n[KIND] !== START && n[KIND] !== ASC_START && n[KIND] !== REWARD && !n[MORE].hide && !taken.get(i)?.granted; };
function state() { const c = [...taken.keys()].filter(counted), id = l => l.map(i => d.nodes[i][ID]), main = s => c.filter(i => !d.nodes[i][ASC] && (taken.get(i).set || 0) === s).length; return { points: main(0) + Math.max(main(1), main(2), main(3)), asc: c.filter(i => d.nodes[i][ASC] && !d.nodes[i][MORE].option).length, sets: [1, 2, 3].map(s => c.filter(i => taken.get(i).set === s).length), added: id([...taken.keys()].filter(i => !base.has(i))), cut: id([...base.keys()].filter(i => !taken.has(i))), picks: { ...picks }, undo: past.length, plan }; }

/* ---- moving about ---- */
const clamp = () => { cam.s = Math.min(MAX, Math.max(least, cam.s)); const w = 24600; cam.x = Math.max(-w, Math.min(w, cam.x)); cam.y = Math.max(-w, Math.min(w, cam.y)); };
const place = (x, y) => [(x - cam.x) * cam.s + W / 2, (y - cam.y) * cam.s + H / 2], back = (px, py) => [(px - W / 2) / cam.s + cam.x, (py - H / 2) / cam.s + cam.y];
function zoomAt(f, px = W / 2, py = H / 2) { const [x, y] = back(px, py); cam.s *= f; clamp(); cam.x = x - (px - W / 2) / cam.s; cam.y = y - (py - H / 2) / cam.s; clamp(); moved(); }
// the wheel: runs to its goal in about a tenth of a second round the pointer, and ends exactly there
let goal = null;
function glide(f, px, py) { const from = goal ? goal.left : 0, idle = !goal; goal = { left: from + Math.log(f), px, py, t: idle ? performance.now() : goal.t }; if (idle) requestAnimationFrame(slide); }
function slide(now) {
  if (!goal) return; const step = Math.abs(goal.left) < .004 ? goal.left : goal.left * (1 - Math.exp(-Math.max(now - goal.t, 4) / 35)), was = cam.s;
  goal.left -= step; goal.t = now; zoomAt(Math.exp(step), goal.px, goal.py); if (goal.left && cam.s !== was) return requestAnimationFrame(slide);
  const { px, py } = goal; goal = null; if (!down.size && base_) point(find(px, py, 3));
}
let whole = false; // the view still shows the whole build, so a new size shows it again
function moved() { whole = false; if (!tip.hidden) spot(); draw(); }
function fit() { if (!d || !W) return; let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9; for (const [i, t] of taken) { const n = d.nodes[i]; if (t.granted || n[ASC] || n[KIND] === REWARD) continue; x0 = Math.min(x0, n[X]); x1 = Math.max(x1, n[X]); y0 = Math.min(y0, n[Y]); y1 = Math.max(y1, n[Y]); }
  if (x0 > x1) { x0 = y0 = -4000; x1 = y1 = 4000; } if (want.home) { x0 = Math.min(x0, -1500); y0 = Math.min(y0, -1500); x1 = Math.max(x1, 1500); y1 = Math.max(y1, 1500); } const m = 300; cam = { x: (x0 + x1) / 2, y: (y0 + y1) / 2, s: Math.min(W / (x1 - x0 + 2 * m), H / (y1 - y0 + 2 * m)) }; clamp(); moved(); whole = true; }
function find(px, py, slack) { const [x, y] = back(px, py); let best = -1, near = 1e9; const r = Math.ceil((120 + slack / cam.s) / 300), cx = Math.floor(x / 300), cy = Math.floor(y / 300);
  if (r < 12) for (let a = cx - r; a <= cx + r; a++) for (let b = cy - r; b <= cy + r; b++) for (const i of cells.get(a * 1e4 + b) || []) { const n = d.nodes[i], far = Math.hypot(n[X] - x, n[Y] - y) - frameHalf(n) * .92; if (far * cam.s < slack && far < near) { near = far; best = i; } } return best; }
const size = new ResizeObserver(([e]) => { const first = !W, w = e.contentRect.width, h = e.contentRect.height; if (!w || !h) return; W = w; H = h; ratio = Math.min(2, devicePixelRatio || 1); canvas.width = Math.round(w * ratio); canvas.height = Math.round(h * ratio); least = Math.min(w, h) / 40000; if ((first || whole) && base_) fit(); dirty = true; paint(); }); size.observe(el);

/* the tip: beside the passive, or at the foot of the tree on a touch screen */
let tw = 0, th = 0, tipOf = -1; const docked = () => touch.matches || W < 560;
function tell() { const i = sel >= 0 && (hover < 0 || touch.matches || hover === sel) ? sel : hover; if (i < 0 || !look[i]) { tip.hidden = true; tipOf = -1; return; } const pinned = i === sel, n = d.nodes[i], t = taken.get(i), way = plan && !t && route(i);
  tip.innerHTML = on.card({ id: n[ID], kind: n[KIND], asc: n[ASC], name: look[i].name, lines: look[i].lines, said: n[MORE].said, oils: n[MORE].oils, set: t?.set || 0, granted: !!t?.granted, taken: !!t, fixed: roots.includes(i), plan, cost: way ? way.filter(counted).length : 0, reach: !!way, loses: plan && t ? loses(i).length : 0,
    options: n[MORE].o && !t && !n[MORE].o.some(o => o[0] === want.cls || o[0] === want.asc) ? n[MORE].o.filter(o => o[1] || n[MORE].attr).slice(0, n[MORE].attr ? 3 : 9).map(o => [o[2], o[4].map(l => d.lines[l])]) : [], choose: plan && t && n[MORE].attr ? n[MORE].o.slice(0, 3).map(o => [o[0], look[i].name === o[2]]) : [] }, pinned);
  tip.className = 'pt-tip' + (pinned ? ' pinned' : ''); tip.hidden = false; tipOf = i; tw = tip.offsetWidth; th = tip.offsetHeight; spot(); }
function spot() { if (tipOf < 0) return; if (docked()) { tip.style.transform = tip.style.visibility = ''; return; } const n = d.nodes[tipOf], [x, y] = place(n[X], n[Y]), r = frameHalf(n) * cam.s + 12; tip.style.visibility = x < -r || y < -r || x > W + r || y > H + r ? 'hidden' : ''; const right = x + r + tw < W - 8; tip.style.transform = `translate(${Math.round(Math.max(8, right ? x + r : Math.max(8, x - r - tw)))}px,${Math.round(Math.max(8, Math.min(H - th - 8, y - th / 2)))}px)`; }
const point = i => { if (i !== hover) { hover = i; canvas.style.cursor = i >= 0 ? 'pointer' : ''; if (P) top(); tell(); } };
function press(i, told) { sel = i; if (plan && i >= 0 && !told) toggle(i); if (P && base_) top(); tell(); on.picked?.(i < 0 ? null : d.nodes[i][ID]); }

const down = new Map(); let far = 0, gap = 0, mid = null, box = null;
const here = e => { box ||= canvas.getBoundingClientRect(); return [e.clientX - box.left, e.clientY - box.top]; };
canvas.addEventListener('pointerdown', e => { if (e.button) return; goal = null; box = null; down.set(e.pointerId, here(e)); far = down.size > 1 ? 99 : 0; gap = 0; canvas.setPointerCapture(e.pointerId); });
canvas.addEventListener('pointermove', e => { if (!d || !base_) return; const old = down.get(e.pointerId); if (!old) { if (e.pointerType !== 'touch') { box = null; point(find(...here(e), 3)); } return; }
  const now = here(e); down.set(e.pointerId, now);
  if (down.size === 1) { const dx = now[0] - old[0], dy = now[1] - old[1]; far += Math.hypot(dx, dy); if (far > 5) { cam.x -= dx / cam.s; cam.y -= dy / cam.s; clamp(); if (hover >= 0) point(-1); moved(); } }
  else { const [a, b] = [...down.values()], g = Math.hypot(a[0] - b[0], a[1] - b[1]), mx = (a[0] + b[0]) / 2, my = (a[1] + b[1]) / 2; if (gap) { cam.x -= (mx - mid[0]) / cam.s; cam.y -= (my - mid[1]) / cam.s; zoomAt(g / gap, mx, my); } gap = g; mid = [mx, my]; } });
const up = e => { const at = down.get(e.pointerId); down.delete(e.pointerId); gap = 0; if (at && e.type === 'pointerup' && far <= 5 && base_) press(find(...at, e.pointerType === 'touch' ? 14 : 3)); else if (down.size) far = 99; };
canvas.addEventListener('pointerup', up); canvas.addEventListener('pointercancel', up); canvas.addEventListener('pointerleave', () => point(-1));
canvas.addEventListener('wheel', e => { e.preventDefault(); box = null; glide(Math.exp(-e.deltaY * (e.deltaMode ? 33 : 1) * (e.ctrlKey ? .01 : .0018)), ...here(e)); }, { passive: false });
canvas.addEventListener('keydown', e => { const m = 80 / cam.s, k = { ArrowLeft: [-m, 0], ArrowRight: [m, 0], ArrowUp: [0, -m], ArrowDown: [0, m] }[e.key]; if (k) { cam.x += k[0]; cam.y += k[1]; clamp(); moved(); } else if (e.key === '+' || e.key === '=') zoomAt(1.3); else if (e.key === '-') zoomAt(1 / 1.3); else if (e.key === '0') fit(); else if (e.key === 'Escape' && sel >= 0) press(-1); else return; e.preventDefault(); e.stopPropagation(); });

/* ---- what the page calls ---- */
function begin() { P = painter(canvas, () => { P = null; base_ = lit_ = on_ = null; have.clear(); }); if (!P) return false; const rows = STRIPS.flatMap(a => STATES.map(s => d.strips[a + s])), w = rows[0].length / 4, px = new Uint8Array(w * 9 * 4); rows.forEach((r, y) => { for (let i = 0; i < w * 4; i += 4) { const a = r[i + 3]; for (let k = 0; k < 3; k++) px[y * w * 4 + i + k] = r[i + k] * a / 255; px[y * w * 4 + i + 3] = a; } }); P.pixels('strips', w, 9, px); return true; }
canvas.addEventListener('webglcontextrestored', () => want && api.show(want, true));
const api = { el, frames: 0,
  /* b: { version, cls, asc, taken: [[id, weapon set, from an item]], texts: Map id -> [name, lines], jewels: Map id -> { name, base }, changes } */
  async show(b, still) {
    const turn = ++asked; tried = b; wait.hidden = !!base_; wait.textContent = 'Loading the tree…';
    try {
      const got = await data(b.version); if (turn !== asked) return; const other = d !== got || want?.cls !== b.cls || want?.asc !== b.asc; d = got; want = b; if (!P && !begin()) { wait.textContent = 'This browser can’t draw the tree. The list has every passive.'; return; }
      b.home = d.nodes.some(n => n[ASC] === b.asc) ? b.asc : d.nodes.find(n => n[ASC] && n[MORE].o?.some(o => o[0] === b.asc))?.[ASC] || ''; b.portrait = d.sheets[b.asc] ? b.asc : 'class ' + b.cls;
      const s = d.starts[b.cls], root = d.nodes.findIndex(n => n[KIND] === ASC_START && n[ASC] === b.home); roots = [s, root].filter(i => i >= 0); b.angle = s == null ? 0 : Math.PI / 2 + Math.atan2(d.nodes[s][Y], d.nodes[s][X]);
      base = new Map(b.taken.filter(([id]) => d.at.has(id)).map(([id, set, granted]) => [d.at.get(id), { set, granted }])); for (const r of roots) base.set(r, { set: 0 });
      taken = new Map(base); picks = {}; past = []; hover = -1; const c = b.changes; if (c) { for (const id of c.cut || []) taken.delete(d.at.get(id)); for (const id of c.added || []) if (d.at.has(id)) taken.set(d.at.get(id), { set: 0 }); picks = { ...c.picks }; }
      if (sel >= 0 && !still && other) sel = -1; dressAll(); middle(); scene(); if (hits) { search(words); top(); } if (!still && other) fit(); on.changed?.(state()); tell();
      const need = new Set([b.portrait, 'ring', 'main', ...(b.home ? [b.home] : []), 'glow']); for (const n of [...have]) if (!need.has(n)) { have.delete(n); P.drop(n); }
      await Promise.all([...need].map(async n => { if (P.has(n)) return; const pic = await bitmap(d.sheets[n].file); if (turn !== asked || !P || P.has(n)) return; P.image(n, pic); if (n !== 'main') { pic.close(); kept.delete(d.sheets[n].file); } have.add(n); if (n === 'main') wait.hidden = true; draw(); }));
      wait.hidden = true;
    } catch (e) { if (turn !== asked) return; console.warn(e); wait.hidden = false; wait.innerHTML = 'The tree couldn’t be loaded. <button class="btn" data-tree-again>Try again</button>'; }
  },
  again: () => tried && api.show(tried), zoom: f => zoomAt(f), fit, search: w => { const n = search(w); if (base_) top(); return n; },
  next() { if (!hits?.length) return; const k = (hits.indexOf(sel) + 1) % hits.length; api.focus(d.nodes[hits[k]][ID]); },
  focus(id) { const i = d?.at.get(+id); if (i == null || !look[i]) return false; const n = d.nodes[i]; cam.s = Math.max(cam.s, .32); cam.x = n[X]; cam.y = n[Y] + (docked() ? H * .28 / cam.s : 0); clamp(); hover = -1; press(i, true); moved(); return true; },
  plan(v) { plan = v; if (base_) { top(); tell(); on.changed?.(state()); } }, toggle: id => toggle(d.at.get(+id)), choose(id, to) { keepPast(); picks[id] = to; dressAll(); settle(); }, undo() { const p = past.pop(); if (p) { [taken, picks] = p; dressAll(); settle(); } }, reset() { keepPast(); taken = new Map(base); picks = {}; dressAll(); settle(); },
  close: () => press(-1), get cam() { return { ...cam }; }, get cost() { return drawn; }, where: id => { const n = d.nodes[d.at.get(id)]; return place(n[X], n[Y]); }, state: () => state() };
const have = new Set(); let words = '';
function search(w) { words = w; const all = w.toLowerCase().split(/\s+/).filter(Boolean); hits = all.length && d ? shown.filter(i => { const t = look[i] ? `${d.words[i]}\n${look[i].name}\n${look[i].lines.join('\n')}`.toLowerCase() : ''; return all.every(x => t.includes(x)); }) : null; if (hits?.length > 600) hits.length = 600; return hits ? hits.length : null; }
return api;
}
window.PassiveTree = { create, key, warm: (version, asc) => data(version).then(d => Promise.all(['main', asc].filter(n => d.sheets[n]).map(n => bitmap(d.sheets[n].file)))).catch(() => { }) };
})();
