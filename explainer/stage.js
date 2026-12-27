// The drawing kit for explainer videos: small 3D models on a 2D canvas, seen through one
// camera, every frame a pure function of time. render.py opens stage.html, hands over the
// spoken-word timings and asks for one frame at a time.
const TAU = Math.PI * 2, W = {}, COL = {
  ground: '#0B1240', main: '#3F63FF', second: '#F4F6FF', accent: '#FFB23E', seat: '#2A3AA8',
  steel: '#1A2358', stage: '#5B78FF', bad: '#FF7A6B', good: '#4ADE9C' };
const clamp01 = x => Math.max(0, Math.min(1, x)), lerp = (a, b, k) => a + (b - a) * k;
const kit = { W: 1080, H: 1920, clamp01, lerp, seg: (t, a, b) => clamp01((t - a) / (b - a)), eo: x => 1 - (1 - x) ** 3, ei: x => x ** 3, eio: x => x < .5 ? 4 * x ** 3 : 1 - (-2 * x + 2) ** 3 / 2 };
const { seg, eo, eio } = kit;
const rgb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16)), hex = a => '#' + a.map(v => Math.round(Math.max(0, Math.min(255, v))).toString(16).padStart(2, '0')).join('').toUpperCase();
const FX = {
  TAU, rgba: (h, a) => `rgba(${rgb(h).join(',')},${a})`, mixHex: (a, b, k) => { const p = rgb(a), q = rgb(b); return hex(p.map((v, i) => lerp(v, q[i], k))); },
  shade: (h, k) => FX.mixHex(h, k < 0 ? '#000000' : '#ffffff', Math.abs(k)),
  lin: (c, x0, y0, x1, y1, ...s) => { const g = c.createLinearGradient(x0, y0, x1, y1); s.forEach((v, i) => Array.isArray(v) ? g.addColorStop(v[0], v[1]) : g.addColorStop(i / (s.length - 1), v)); return g; },
  glow: (c, x, y, r, col, a) => { const g = c.createRadialGradient(x, y, 0, x, y, r); [[0, 1], [.25, .55], [.55, .18], [1, 0]].forEach(([p, k]) => g.addColorStop(p, FX.rgba(col, a * k))); c.fillStyle = g; c.fillRect(x - r, y - r, r * 2, r * 2); },
  rng: s => () => { s |= 0; s = s + 0x6D2B79F5 | 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; },
  vignette: (c, f, a) => { const g = c.createRadialGradient(f.W / 2, f.H * .46, f.W * .5, f.W / 2, f.H * .5, f.H * .68); g.addColorStop(0, 'rgba(4,7,28,0)'); g.addColorStop(1, `rgba(4,7,28,${a * 1.6})`); c.fillStyle = g; c.fillRect(0, 0, f.W, f.H); } };
W.col = v => v[0] === '#' ? v : COL[v];
W.ease = (n, x) => {
  const m = /^(in|out|inOut)(Quad|Cubic|Quart|Sine|Expo|Back)$/.exec(n); if (!m) return x;
  const e = { Quad: t => t * t, Cubic: t => t ** 3, Quart: t => t ** 4, Sine: t => 1 - Math.cos(t * Math.PI / 2), Expo: t => t ? 2 ** (10 * t - 10) : 0, Back: t => 2.70158 * t ** 3 - 1.70158 * t * t }[m[2]];
  return m[1] === 'in' ? e(x) : m[1] === 'out' ? 1 - e(1 - x) : x < .5 ? e(2 * x) / 2 : 1 - e(2 - 2 * x) / 2; };
W.key = (v, t) => { if (t <= v[0][0]) return v[0][1]; for (let i = 0; i < v.length - 1; i++) { const [t0, a, e] = v[i], [t1, b] = v[i + 1]; if (t < t1) return lerp(a, b, W.ease(e || 'inOutCubic', (t - t0) / (t1 - t0))); } return v[v.length - 1][1]; };
// camera keys: [[second, {x, y, z, pitch, dist, yaw?, f?, hy?}, ease?], ...]
W.shot = (keys, t) => { const o = {}; for (const n in keys[0][1]) o[n] = W.key(keys.map(k => [k[0], k[1][n], k[2]]), t); return o; };
W.view = (cam, w = kit.W, h = kit.H) => {
  const cy = Math.cos(cam.yaw || 0), sy = Math.sin(cam.yaw || 0), cp = Math.cos(cam.pitch), sp = Math.sin(cam.pitch), F = cam.f || 1500, hy = cam.hy || .42;
  return (x, y, z) => { x -= cam.x; y -= cam.y; z -= cam.z; const x1 = x * cy - z * sy, z1 = x * sy + z * cy, y2 = y * cp - z1 * sp, z2 = y * sp + z1 * cp, d = cam.dist - z2, k = F / Math.max(.05, d); return [w / 2 + x1 * k, h * hy - y2 * k, d, k]; }; };
W.rrect = (w, h, r, n = 5) => { const o = []; for (const [cx, cy, a] of [[w / 2 - r, h / 2 - r, 0], [-w / 2 + r, h / 2 - r, 1], [-w / 2 + r, -h / 2 + r, 2], [w / 2 - r, -h / 2 + r, 3]]) for (let i = 0; i <= n; i++) { const t = (a + i / n) * Math.PI / 2; o.push([cx + Math.cos(t) * r, cy + Math.sin(t) * r]); } return o; };
W.ring = (r, n) => Array.from({ length: n }, (_, i) => [Math.cos(i / n * TAU) * r, Math.sin(i / n * TAU) * r]);
W.path = (c, pts) => { c.beginPath(); pts.forEach((p, i) => i ? c.lineTo(p[0], p[1]) : c.moveTo(p[0], p[1])); c.closePath(); };
W.poly = (c, P, pts, x, y, col) => { W.path(c, pts.map(p => P(p[0] + x, p[1] + y))); c.fillStyle = col; c.fill(); };
W.quad = (c, P, x, y, w, h, col) => W.poly(c, P, [[0, 0], [w, 0], [w, h], [0, h]], x, y, col);
const SUN = [-.42, .74, .52];
// an outline pushed into depth. axis 'z' faces the viewer, 'y' lies flat.
// decal(c, P, k) paints on the face; P maps the face's own coordinates to the screen.
W.solid = (c, V, o) => {
  const { pts, deep, at, axis = 'z', scale = 1 } = o, ry = o.ry || 0, rx = o.rx || 0, rz = o.rz || 0, a = Math.cos(ry), b = Math.sin(ry), e = Math.cos(rx), g = Math.sin(rx), m = Math.cos(rz), n = Math.sin(rz);
  const turn = (x, y, z) => { [x, y] = [x * m - y * n, x * n + y * m]; [y, z] = [y * e - z * g, y * g + z * e]; return [x * a + z * b, y, -x * b + z * a]; };
  const put = (u, v, d) => { const p = axis === 'z' ? turn(u * scale, v * scale, d * scale) : turn(u * scale, d * scale, v * scale); return V(p[0] + at[0], p[1] + at[1], p[2] + at[2]); };
  const N = pts.length, A = pts.map(p => put(p[0], p[1], deep / 2)), B = pts.map(p => put(p[0], p[1], -deep / 2));
  for (const p of A) if (p[2] < .6) return; for (const p of B) if (p[2] < .6) return;
  const lit = (x, y, z) => { const q = turn(x, y, z); return Math.max(0, q[0] * SUN[0] + q[1] * SUN[1] + q[2] * SUN[2]); };
  const fog = Math.min(.72, Math.max(0, (A[0][2] - 14) / 26)) * (o.fog ?? 1), air = FX.mixHex(COL.ground, COL.main, .22);
  const tone = (col, l) => { const k = o.glow ? .05 + l * .3 : -.56 + l * .86; return FX.mixHex(FX.shade(W.col(col), Math.max(-.8, Math.min(.7, k))), air, fog); };
  const area = P => { let s = 0; for (let i = 0; i < P.length; i++) { const p = P[i], q = P[(i + 1) % P.length]; s += p[0] * q[1] - q[0] * p[1]; } return s; };
  c.save(); c.globalAlpha *= o.alpha ?? 1; c.lineJoin = 'round';
  const front = area(A), sign = axis === 'z' ? 1 : -1, faces = [];
  for (let i = 0; i < N; i++) { const j = (i + 1) % N, q = [A[i], A[j], B[j], B[i]]; if (area(q) * sign <= .01) continue; const dx = pts[j][0] - pts[i][0], dy = pts[j][1] - pts[i][1], l = Math.hypot(dx, dy) || 1; faces.push([(q[0][2] + q[1][2] + q[2][2] + q[3][2]) / 4, q, axis === 'z' ? lit(dy / l, -dx / l, 0) : lit(dy / l, 0, -dx / l)]); }
  faces.sort((p, q) => q[0] - p[0]);
  for (const [, q, L] of faces) { c.fillStyle = c.strokeStyle = tone(o.color, L); c.lineWidth = .8; W.path(c, q); c.fill(); c.stroke(); }
  const face = axis === 'z' ? (front < 0 ? A : null) : (front > 0 ? A : null), cap = face || B, up = face ? 1 : -1, col = tone(o.cap || o.color, axis === 'z' ? lit(0, 0, up) : lit(0, up, 0));
  let y0 = 1e9, y1 = -1e9; for (const p of cap) { y0 = Math.min(y0, p[1]); y1 = Math.max(y1, p[1]); }
  c.fillStyle = o.flat ? col : FX.lin(c, 0, y0, 0, y1 + .01, FX.shade(col, .1), FX.shade(col, -.14)); W.path(c, cap); c.fill();
  if (!o.flat) { c.strokeStyle = FX.rgba(FX.shade(col, .5), .5 * (1 - fog)); c.lineWidth = 1.6; c.stroke(); }
  if (o.decal && face) o.decal(c, (u, v) => put(u, v, deep / 2 + .002), A[0][3] * scale);
  c.restore(); };
W.box = (c, V, x, y, z, w, h, d, color, o = {}) => W.solid(c, V, { pts: [[w / 2, h / 2], [-w / 2, h / 2], [-w / 2, -h / 2], [w / 2, -h / 2]], deep: d, at: [x, y + h / 2, z], color, ...o });
W.shade = (c, V, x, z, w, d, a = .5) => { const col = FX.shade(COL.ground, -.7); for (let i = 12; i; i--) { const s = .55 + i * .065, P = []; for (let j = 0; j < 20; j++) { const t = j / 20 * TAU, p = V(x + .15 + Math.cos(t) * w * s / 2, .01, z - .1 + Math.sin(t) * d * s / 2); if (p[2] < .6) return; P.push(p); } W.path(c, P); c.fillStyle = FX.rgba(col, a / 11); c.fill(); } };
W.light = (c, x, y, r, col, a) => { if (a <= 0 || r <= 0) return; c.save(); c.globalCompositeOperation = 'lighter'; FX.glow(c, x, y, r, W.col(col), a); c.restore(); };
W.mix3 = (a, b, k) => a.map((v, i) => v + (b[i] - v) * k);
W.pop = (t, a, b = 1e9) => eo(seg(t, a, a + .3)) * (1 - eio(seg(t, b, b + .25)));
// words on a face of a solid, h tall in the model's units, centered on x, y
W.text = (c, P, s, x, y, h, col, o = {}) => { const p = P(x, y), u = P(x + .01, y), v = P(x, y - .01); c.save(); c.transform((u[0] - p[0]) * 100, (u[1] - p[1]) * 100, (v[0] - p[0]) * 100, (v[1] - p[1]) * 100, p[0], p[1]); c.rotate(o.rot || 0); c.scale(h / 100, h / 100); c.font = `${o.weight || 700} 100px Sora`; c.textAlign = o.align || 'center'; c.textBaseline = 'middle'; c.fillStyle = W.col(col); c.fillText(s, 0, 6); c.restore(); };
// a slab with words on it, sized to them unless w is given
let probe; W.fit = (s, h) => { probe ||= document.createElement('canvas').getContext('2d'); probe.font = '700 100px Sora'; return probe.measureText(s).width / 100 * h; };
W.slab = (c, V, s, at, o = {}) => { const h = o.h || .62, w = o.w || W.fit(s, h * .52) + h * .8, col = o.color || 'second', p = V(...at); if (o.lit !== 0) W.light(c, p[0], p[1], p[3] * w * .62, col, .3 * (o.alpha ?? 1)); W.solid(c, V, { pts: W.rrect(w, h, Math.min(.16, h * .24)), deep: o.deep || .18, at, color: col, glow: 1, fog: 0, rz: o.rz, ry: o.ry, rx: o.rx, scale: o.scale, alpha: o.alpha, decal: (c, P) => { if (s) W.text(c, P, s, 0, 0, h * .52, o.ink || (['main', 'steel'].includes(col) ? 'second' : 'ground')); o.mark?.(c, P); } }); };
// flat labels that ride on a point of the model
W.label = (s, p, show, size = 1, kind = '') => { if (show <= .01) return; const c = W.c, [bg, ink] = { '': ['second', 'ground'], blue: ['main', 'second'], gold: ['accent', 'ground'], dark: ['ground', 'second'], bad: ['bad', 'ground'], good: ['good', 'ground'], bare: [null, 'second'], ink: [null, 'ground'] }[kind.split(' ')[0]]; const k = size * (.8 + .2 * Math.min(1, show)); c.save(); c.globalAlpha = Math.min(1, show); c.translate(p[0], p[1]); c.scale(k, k); c.font = '700 44px Sora'; c.textAlign = 'center'; c.textBaseline = 'middle'; const w = c.measureText(s).width + 52; if (bg) { c.fillStyle = COL[bg]; c.beginPath(); c.roundRect(-w / 2, -38, w, 76, 18); c.fill(); } c.fillStyle = COL[ink]; c.fillText(s, 0, 3); c.restore(); };
W.title = (lines, show = 1, y = 262) => { const c = W.c; c.save(); c.globalAlpha = show; c.font = '800 88px Sora'; c.letterSpacing = '-2px'; c.textAlign = 'center'; c.fillStyle = COL.second; c.shadowColor = FX.rgba(COL.ground, .8); c.shadowBlur = 30; lines.forEach((s, i) => c.fillText(s, 540, y + 70 + i * 98)); c.restore(); };
W.dim = a => { W.c.fillStyle = FX.rgba(COL.ground, a); W.c.fillRect(0, 0, 1080, 1920); };
W.crumbs = (c, V, at, k, color, w = 2.4) => { if (k <= 0 || k >= 1) return; const r = FX.rng(8); for (let i = 0; i < 26; i++) { const x = at[0] + (r() - .5) * w, y = at[1] + (r() - .5) * .5, vx = (r() - .5) * 2.4, vy = 1 + r() * 1.6, s = .1 + r() * .13; W.solid(c, V, { pts: W.rrect(s, s, .02, 1), deep: s, at: [x + vx * k, y + vy * k - 5 * k * k, at[2] + r() * k], ry: i + k * 5, rx: k * 4, color, glow: 1, fog: 0, alpha: 1 - k * k }); } };
// the default place: a lit hall with a panelled back wall
const panels = (() => { const r = FX.rng(21), o = []; for (let j = 0; j < 9; j++) for (let i = -6; i <= 6; i++) o.push({ i, j, n: r() }); return o; })();
W.hall = (c, V, o = {}) => {
  const g = COL.ground, m = W.col(o.tint || 'main'), f = { W: 1080, H: 1920 };
  c.fillStyle = FX.lin(c, 0, 0, 0, f.H, FX.mixHex(g, m, .34), FX.mixHex(g, m, .12)); c.fillRect(0, 0, f.W, f.H);
  for (const q of panels) W.box(c, V, q.i * 1.9, .1 + q.j * 1.45, -6, 1.8, 1.35, .3 + q.n * .5, FX.mixHex(g, m, .5 + q.n * .14), { flat: true });
  const y0 = V(0, 0, -5.6)[1]; c.fillStyle = FX.lin(c, 0, y0, 0, f.H, FX.mixHex(g, m, .5), [.45, FX.mixHex(g, m, .28)], FX.mixHex(g, m, .1)); c.fillRect(0, y0, f.W, f.H);
  for (const x of [-4, 0, 4]) { const p = V(x, 0, -4.6); c.save(); c.translate(p[0], p[1]); c.scale(1, .22); W.light(c, 0, 0, p[3] * 2.8, m, .45); c.restore(); }
  c.save(); c.globalCompositeOperation = 'lighter';
  for (const x of [-3.4, 3.4]) { const a = V(x, 11, -3), b = V(-1.8, .1, 0), d = V(1.8, .1, 0); if (a[2] > 1 && b[2] > 1) { c.fillStyle = FX.lin(c, a[0], a[1], (b[0] + d[0]) / 2, b[1], FX.rgba(FX.shade(m, .55), .3), FX.rgba(m, .02)); W.path(c, [a, b, d]); c.fill(); } }
  c.restore(); };
W.podium = (c, V, r = 1.9) => { const p = V(0, 0, 0); c.save(); c.translate(p[0], p[1]); c.scale(1, .34); W.light(c, 0, 0, p[3] * r * 1.9, 'main', .5); c.restore(); W.solid(c, V, { pts: W.ring(r * 1.25, 40), deep: .16, axis: 'y', at: [0, .08, 0], color: 'steel', cap: FX.shade(COL.steel, .12), fog: 0 }); W.solid(c, V, { pts: W.ring(r, 40), deep: .34, axis: 'y', at: [0, .33, 0], color: '#AEBBEE', cap: '#D5DDFA', fog: 0 }); };
// the AI: a console with gears behind glass, a slot in front
const gear = (R, n) => { const o = []; for (let i = 0; i < n; i++) for (const [k, r] of [[0, .78], [.22, 1], [.5, 1], [.72, .78]]) { const a = (i + k) / n * TAU; o.push([Math.cos(a) * R * r, Math.sin(a) * R * r]); } return o; };
W.machine = (c, V, spin, busy, o = {}) => { const g = COL.ground, m = COL.main, [x, y, z] = o.at || [0, 0, 0]; W.shade(c, V, x, z + .2, 4.6, 3, .8); W.box(c, V, x, y, z, 3.7, .28, 2.3, 'steel', { fog: 0 });
  W.solid(c, V, { pts: W.rrect(3.3, 2.5, .28), deep: 1.8, at: [x, y + 1.5, z], color: '#AEBBEE', cap: '#C6D0F7', fog: 0, decal: (c, P) => { W.poly(c, P, W.rrect(2.7, 1.2, .2), 0, .48, FX.mixHex(g, m, busy ? .34 : .14)); const w = busy ? COL.second : FX.mixHex(g, COL.second, .62); for (const [x, R, n, q] of [[-.62, .5, 10, 1], [.3, .44, 9, -1.11], [.98, .3, 7, 1.6]]) { const a = spin * q, co = Math.cos(a), si = Math.sin(a); W.poly(c, P, gear(R, n).map(p => [p[0] * co - p[1] * si, p[0] * si + p[1] * co]), x, .48, w); W.poly(c, P, W.ring(R * .32, 14), x, .48, FX.mixHex(g, m, .3)); } W.poly(c, P, W.rrect(2.75, .74, .12), 0, -.72, FX.shade(g, -.35)); if (o.name) W.text(c, P, o.name, 0, -.72, .34, 'second'); } }); };
// ---- running a video
const SCENES = {}; let TIMES = {};
const scene = (id, draw) => { SCENES[id] = draw; };
// at('phrase'): the second, inside the scene, when those words are spoken
const cue = id => (phrase, n = 1) => { const T = TIMES[id], words = phrase.toLowerCase().replace(/[^\p{L}\p{N}' ]/gu, '').split(' '); let hits = 0; for (let i = 0; i < T.words.length; i++) if (words.every((w, j) => T.words[i + j]?.[0] === w) && ++hits === n) return T.words[i][1]; throw new Error(`"${phrase}" is not spoken in scene ${id}`); };
W.caption = (id, t) => { const c = W.c, T = TIMES[id], q = T.captions.find(q => t >= q.from && t < q.to); if (!q) return; c.save(); c.font = '700 54px Sora'; c.textBaseline = 'middle'; c.textAlign = 'left'; const sp = c.measureText(' ').width, ws = q.words.map(w => c.measureText(w[0]).width), w = ws.reduce((a, b) => a + b, 0) + sp * (ws.length - 1); let x = 540 - w / 2; const y = 1452; c.fillStyle = FX.rgba(FX.shade(COL.ground, -.35), .9); c.beginPath(); c.roundRect(x - 34, y - 52, w + 68, 104, 24); c.fill(); q.words.forEach((v, i) => { const on = t >= v[1], now = on && (i === ws.length - 1 || t < q.words[i + 1][1]); c.fillStyle = now ? COL.accent : on ? COL.second : FX.rgba(COL.second, .5); c.fillText(v[0], x, y + 3); x += ws[i] + sp; }); c.restore(); };
W.endCard = (t, line, back) => { const c = W.c; back(); W.dim(.62); const q = i => eo(seg(t, .05 + i * .22, .55 + i * .22)); c.save(); c.textAlign = 'center'; c.textBaseline = 'middle'; const put = (s, font, y, i, col = COL.second) => { c.globalAlpha = q(i); c.font = font; c.fillStyle = col; c.fillText(s, 540, y + (1 - q(i)) * 40); }; c.letterSpacing = '-4px'; put('CodeAZ', '800 190px Sora', 800, 0); c.letterSpacing = '0px'; put(line, '700 50px Sora', 960, 1); c.globalAlpha = q(2); c.fillStyle = COL.main; c.beginPath(); c.roundRect(340, 1050 + (1 - q(2)) * 40, 400, 110, 26); c.fill(); put('codeaz.org', '700 52px Sora', 1108, 2); c.restore(); };
window.frame = (id, t) => { const c = W.c ||= document.querySelector('canvas').getContext('2d'); c.save(); c.clearRect(0, 0, 1080, 1920); SCENES[id](t, c, { W: 1080, H: 1920, T: t + TIMES[id].start }, TIMES[id].words.length ? cue(id) : null, TIMES[id].dur); c.restore(); W.caption(id, t); };
