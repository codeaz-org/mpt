// Who gets the last ticket? A concert hall, a database on stage, two requests and one lock.
const E3 = (x, y, z) => [x, y, z];
W.PHONE = [E3(-1.45, 1.95, 7), E3(1.45, 1.95, 7)];
W.DESK = 1.95;   // top of the database
W.TICKET = [0, 3.55, 0];
W.SEAT = [0, 5.05, -9.3];
// the aisle each request takes: from the phone, down the floor, to the barrier, to the database
W.aisle = (who, k) => {
  const s = who ? 1 : -1, P = [[s * 1.45, .75, 6.6], [s * 1.75, .42, 5.2], [s * 1.7, .42, 3.6], [s * .62, .42, 2.75]], u = kit.clamp01(k), v = 1 - u;
  return [0, 1, 2].map(i => v * v * v * P[0][i] + 3 * v * v * u * P[1][i] + 3 * v * u * u * P[2][i] + u * u * u * P[3][i]);
};
const ticketPts = (() => { const o = [], w = 1.15, h = .58, r = .17; o.push([w, h], [-w, h]); for (let i = 0; i <= 8; i++) { const a = Math.PI / 2 - i / 8 * Math.PI; o.push([-w + Math.cos(a) * r, Math.sin(a) * r]); } o.push([-w, -h], [w, -h]); for (let i = 0; i <= 8; i++) { const a = -Math.PI / 2 - i / 8 * Math.PI; o.push([w + Math.cos(a) * r, Math.sin(a) * r]); } return o; })();
const quad = (c, P, x, y, w, h, col) => { W.path(c, [P(x, y), P(x + w, y), P(x + w, y + h), P(x, y + h)]); c.fillStyle = col; c.fill(); };
const poly = (c, P, pts, x, y, col) => { W.path(c, pts.map(p => P(p[0] + x, p[1] + y))); c.fillStyle = col; c.fill(); };
const chair = (c, P, x, y, s, col) => { poly(c, P, W.rrect(.36 * s, .4 * s, .07 * s), x, y + .12 * s, col); poly(c, P, W.rrect(.52 * s, .16 * s, .06 * s), x, y - .16 * s, col); quad(c, P, x - .2 * s, y - .38 * s, .06 * s, .18 * s, col); quad(c, P, x + .14 * s, y - .38 * s, .06 * s, .18 * s, col); };
W.ticket = (c, V, at, color, o = {}) => W.solid(c, V, { pts: ticketPts, deep: .1, at, color, fog: 0, glow: 1, ...o, decal: (c, P) => {
  const ink = W.col('ground'), dark = color === W.col('second') ? ink : W.col('second');
  for (let i = 0; i < 7; i++) quad(c, P, .5, -.47 + i * .145, .035, .08, FX.rgba(dark, .8));
  chair(c, P, -.68, 0, 1.15, dark);
  quad(c, P, -.22, .16, .56, .13, dark); quad(c, P, -.22, -.06, .42, .09, FX.rgba(dark, .55)); quad(c, P, -.22, -.26, .5, .09, FX.rgba(dark, .55));
  [.05, .03, .07, .03, .05].reduce((x, w) => { quad(c, P, x, -.36, w, .72, dark); return x + w + .035; }, .64);
} });
const phonePts = W.rrect(1.75, 3.5, .24, 6), screenPts = W.rrect(1.55, 3.28, .17, 6);
W.phone = (c, V, who, s, t) => {
  const at = W.PHONE[who], mine = who ? W.col('accent') : W.col('main'), press = s.press?.[who] || 0, state = s.screen?.[who] || 'buy';
  W.shade(c, V, at[0], at[2], 2.3, 1.1, .8);
  W.box(c, V, at[0], 0, at[2] - .1, 1.25, .22, .9, W.col('steel'), { fog: 0 });
  W.solid(c, V, { pts: phonePts, deep: .2, at, ry: who ? -.1 : .1, color: FX.shade(W.col('steel'), .25), fog: 0, decal: (c, P, k) => {
    const g = W.col('ground'), a = P(0, 1.6), b = P(0, -1.6);
    poly(c, P, screenPts, 0, 0, FX.lin(c, a[0], a[1], b[0], b[1], FX.mixHex(g, mine, .5), FX.mixHex(g, mine, .16)));
    poly(c, P, W.rrect(.42, .1, .05), 0, 1.47, FX.shade(g, -.4));
    const w = W.col('second');
    poly(c, P, W.rrect(1.25, 1.05, .1), 0, .62, state === 'out' ? FX.mixHex(g, w, .25) : state === 'got' ? mine : FX.mixHex(g, w, .92));
    chair(c, P, 0, .64, 1.5, state === 'buy' ? g : w);
    if (state === 'out') { c.strokeStyle = mine; c.lineWidth = .08 * k; c.lineCap = 'round'; const p = P(-.42, .24), q = P(.42, 1.02); c.beginPath(); c.moveTo(p[0], p[1]); c.lineTo(q[0], q[1]); c.stroke(); }
    quad(c, P, -.62, -.18, .95, .12, FX.rgba(w, .9)); quad(c, P, -.62, -.4, .62, .09, FX.rgba(w, .45));
    if (state === 'buy') { const z = 1 - press * .1; poly(c, P, W.rrect(1.25 * z, .52 * z, .16), 0, -1.02, FX.shade(mine, press * .35)); }
    else poly(c, P, W.rrect(1.25, .52, .16), 0, -1.02, state === 'got' ? FX.shade(mine, -.1) : FX.mixHex(g, w, .2));
  } });
  const r = s.wave?.[who];
  if (r > 0 && r < 1) { const p = V(at[0], at[1] - 1.02, at[2] + .15); c.save(); c.strokeStyle = FX.rgba(W.col('second'), (1 - r) * .9); c.lineWidth = 9 * (1 - r) + 1; c.beginPath(); c.ellipse(p[0], p[1], p[3] * (.35 + r * .75), p[3] * (.2 + r * .6), 0, 0, FX.TAU); c.stroke(); c.restore(); }
};
W.request = (c, V, p, who, t, o = {}) => {   // a request: a lit cube with a short tail
  const col = who ? W.col('accent') : W.col('main'), q = V(p[0], p[1], p[2]); if (q[2] < 1.2) return;
  (o.tail || []).forEach((a, i, L) => { const e = V(a[0], a[1], a[2]); if (e[2] > 1.2) W.light(c, e[0], e[1], e[3] * .42 * (1 - i / L.length), col, .3 * (1 - i / L.length)); });
  W.light(c, q[0], q[1], q[3] * 1.25, col, .55);
  W.shade(c, V, p[0], p[2], .75, .75, .4);
  W.solid(c, V, { pts: W.rrect(.58, .58, .1, 3), deep: .58, at: [p[0], p[1] + (o.hop || 0), p[2]], ry: o.ry ?? .5, color: FX.shade(col, .1), glow: 1, fog: 0, decal: (c, P) => poly(c, P, W.rrect(.3, .3, .06, 3), 0, 0, FX.rgba(W.col('second'), .95)) });
};
const shackle = (() => { const o = [], R = .42, r = .27, d = .42; for (let i = 0; i <= 14; i++) { const a = i / 14 * Math.PI; o.push([Math.cos(a) * R, Math.sin(a) * R]); } o.push([-R, -d], [-r, -d]); for (let i = 14; i >= 0; i--) { const a = i / 14 * Math.PI; o.push([Math.cos(a) * r, Math.sin(a) * r]); } o.push([r, -d], [R, -d]); return o; })();
W.padlock = (c, V, at, open, held) => {
  const col = held ? W.col('main') : '#C9D2F2', k = open, [x, y, z] = at;
  const p = V(x, y, z); if (held) W.light(c, p[0], p[1], p[3] * 1.9, W.col('main'), .5);
  W.solid(c, V, { pts: shackle, deep: .16, at: [x - .34 * k, y + .72 + .3 * k, z + .02 - .3 * k], ry: -k * 1.0, color: '#DDE4FA', fog: 0 });
  W.solid(c, V, { pts: W.rrect(1.25, 1, .18), deep: .42, at: [x, y, z], color: col, fog: 0, glow: held, decal: (c, P) => {
    const ink = W.col('ground'); poly(c, P, W.ring(.15, 18), 0, .1, ink); poly(c, P, [[.06, .05], [-.06, .05], [-.1, -.28], [.1, -.28]], 0, 0, ink);
  } });
};
// rows of seats: far, steady, painted once per frame from fixed numbers
const seats = (() => { const r = FX.rng(11), o = []; for (let row = 9; row >= 0; row--) for (let i = -11; i <= 11; i++) { if (Math.abs(i) === 4) continue; const x = i * .98, z = -4.4 - row * 1.22 + x * x * .035; o.push({ x, y: .35 + row * .78, z, row, i, n: r() }); } return o; })();
W.arena = (c, V, s, f, t) => {
  const g = W.col('ground'), m = W.col('main'), st = W.col('seat'), w = W.col('second');
  const far = V(0, 0, -5), hor = Math.max(0, far[1]);
  c.fillStyle = FX.lin(c, 0, 0, 0, f.H, FX.mixHex(g, m, .34), [.32, FX.mixHex(g, m, .2)], [.6, FX.mixHex(g, m, .3)], FX.mixHex(g, m, .1)); c.fillRect(0, 0, f.W, f.H);
  // lamps along the back wall
  for (let i = -9; i <= 9; i++) { const p = V(i * 1.7, 11.2 + Math.cos(i * .3) * .8, -18); if (p[2] < 1) continue; W.light(c, p[0], p[1], 60, FX.shade(m, .5), .5); c.fillStyle = FX.shade(m, .8); c.beginPath(); c.arc(p[0], p[1], 5, 0, FX.TAU); c.fill(); }
  // rows
  let row = -1;
  for (const q of seats) {
    if (q.row !== row) { row = q.row; const T = [], B = []; for (let i = -12; i <= 12; i++) { const x = i * .98, z = -3.95 - row * 1.22 + x * x * .035; T.push(V(x, .3 + row * .78, z)); B.push(V(x, -.6 + row * .78, z)); } const L = [...T, ...B.reverse()]; if (L.every(p => p[2] > 1)) { c.fillStyle = FX.lin(c, 0, T[12][1], 0, B[12][1] + 30, FX.mixHex(g, m, .3 - row * .012), FX.mixHex(g, m, .06)); W.path(c, L); c.fill(); } }
    const last = row === 3 && q.i === 5, a = V(q.x, q.y, q.z); if (a[2] < 2 || a[0] < -90 || a[0] > f.W + 90 || a[1] < -90 || a[1] > f.H + 90) continue;
    const col = last ? (s.seat ? m : w) : FX.shade(st, -.12 + q.n * .2);
    if (last) { W.light(c, a[0], a[1] - 10, a[3] * 1.5, s.seat ? m : w, .55); }
    W.box(c, V, q.x, q.y + .22, q.z - .22, .68, .74, .13, col, { flat: !last, glow: last, fog: last ? 0 : 1 });
    W.box(c, V, q.x, q.y + .1, q.z + .08, .68, .16, .5, col, { flat: !last, glow: last, fog: last ? 0 : 1 });
  }
  // the floor
  const F = []; for (let i = -10; i <= 10; i++) F.push(V(i * 1.1, 0, -3.2 + i * i * .04)); const y0 = Math.min(...F.map(p => p[1]));
  c.beginPath(); F.forEach((p, i) => i ? c.lineTo(p[0], p[1]) : c.moveTo(p[0], p[1])); c.lineTo(f.W + 900, f.H + 10); c.lineTo(-900, f.H + 10); c.closePath();
  c.fillStyle = FX.lin(c, 0, y0, 0, f.H, FX.mixHex(g, m, .42), [.45, FX.mixHex(g, m, .26)], FX.mixHex(g, m, .1)); c.fill();
  // the two aisles, each in its buyer's color
  for (const who of [0, 1]) {
    const col = who ? W.col('accent') : m, L = [], R = [];
    for (let i = 0; i <= 22; i++) { const p = W.aisle(who, i / 22), q = W.aisle(who, i / 22 + .01), dx = q[0] - p[0], dz = q[2] - p[2], l = Math.hypot(dx, dz) || 1, a = V(p[0] - dz / l * .36, .015, p[2] + dx / l * .36), b = V(p[0] + dz / l * .36, .015, p[2] - dx / l * .36); if (a[2] > 1 && b[2] > 1) { L.push(a); R.push(b); } }
    if (L.length > 2) { W.path(c, [...L, ...R.reverse()]); c.fillStyle = FX.rgba(col, .2); c.fill(); c.strokeStyle = FX.rgba(FX.shade(col, .25), .75); c.lineWidth = 3; c.stroke(); }
  }
};
// the database: three stacked drums with lit seams, on a low round stage
W.database = (c, V, s) => {
  const p = V(0, 0, 0), m = W.col('main'); c.save(); c.translate(p[0], p[1]); c.scale(1, .34); W.light(c, 0, 0, p[3] * 4, m, .55); c.restore();
  W.solid(c, V, { pts: W.ring(2.25, 40), deep: .16, axis: 'y', at: [0, .08, 0], color: W.col('steel'), cap: FX.shade(W.col('steel'), .12), fog: 0 });
  for (let i = 0; i < 3; i++) {
    W.solid(c, V, { pts: W.ring(1.5, 36), deep: .5, axis: 'y', at: [0, .43 + i * .58, 0], color: '#AEBBEE', cap: '#D5DDFA', fog: 0 });
    if (i < 2) W.solid(c, V, { pts: W.ring(1.42, 36), deep: .09, axis: 'y', at: [0, .72 + i * .58, 0], color: s.busy ? W.col('second') : W.col('stage'), glow: 1, fog: 0 });
  }
};
W.barrier = (c, V, down) => {
  const st = '#8E9CDB';
  W.shade(c, V, -1.55, 2.35, .7, .6, .5); W.shade(c, V, 1.55, 2.35, .7, .6, .5);
  W.box(c, V, 1.55, 0, 2.35, .24, 1.05, .24, st, { fog: 0 });
  const L = 3.1, a = (1 - down) * 1.32, cx = -1.55 + Math.cos(a) * L / 2, cy = .92 + Math.sin(a) * L / 2;
  W.solid(c, V, { pts: W.rrect(L, .2, .08), deep: .14, at: [cx, cy, 2.42], rz: a, color: W.col('second'), fog: 0, decal: (c, P) => { for (let i = 0; i < 5; i++) quad(c, P, -L / 2 + .3 + i * .58, -.1, .29, .2, W.col('accent')); } });
  W.box(c, V, -1.55, 0, 2.35, .3, 1.15, .3, st, { fog: 0 });
};
// the whole set for one moment; s says how things stand
W.set = (c, f, s) => {
  const V = W.view(s.cam, f.W, f.H), t = f.T;
  W.arena(c, V, s, f, t);
  // spotlights
  c.save(); c.globalCompositeOperation = 'lighter';
  for (const x of [-3.4, 3.4]) { const a = V(x, 10.5, -5), b = V(-1.4, .1, 0), d = V(1.4, .1, 0); if (a[2] > 1 && b[2] > 1) { c.fillStyle = FX.lin(c, a[0], a[1], (b[0] + d[0]) / 2, b[1], FX.rgba(FX.shade(W.col('main'), .55), .34), FX.rgba(W.col('main'), .02)); W.path(c, [a, b, d]); c.fill(); } }
  c.restore();
  W.database(c, V, s);
  for (const k of s.tickets || []) { const p = V(...k.at); W.light(c, p[0], p[1], p[3] * 2.1, k.color || W.col('second'), .28 * (k.alpha ?? 1)); W.ticket(c, V, k.at, k.color || W.col('second'), { ry: k.ry || 0, rz: k.rz || 0, scale: k.scale || 1, alpha: k.alpha ?? 1 }); }
  if (s.lock) W.padlock(c, V, s.lock.at || [0, W.DESK + .5, 1], s.lock.open || 0, s.lock.held);
  const things = [];
  if (s.gate != null) things.push([2.4, () => W.barrier(c, V, s.gate)]);
  for (const r of s.requests || []) things.push([r.at[2], () => W.request(c, V, r.at, r.who, t, r)]);
  if (!s.noPhones) for (const w of [0, 1]) things.push([7, () => W.phone(c, V, w, s, t)]);
  things.sort((a, b) => a[0] - b[0]).forEach(q => q[1]());
  for (const k of s.over || []) W.ticket(c, V, k.at, k.color, { ry: k.ry || 0, scale: k.scale || 1 });
  if (s.dim) { c.fillStyle = FX.rgba(W.col('ground'), s.dim); c.fillRect(0, 0, f.W, f.H); }
  FX.vignette(c, f, .22); 
};
W.tail = (who, k, gap = .035) => k <= 0 || k >= 1.02 ? [] : [1, 2, 3, 4, 5].map(i => W.aisle(who, k - i * gap));
// one scene on the set: at(t) gives how things stand, words(kit, box) makes the labels, pins(t, V, labels) places them
// each scene was drawn against its own length; the spoken line sets the real one
const DRAWN = {"two": 4.6, "race": 4.8, "trap": 6.2, "lock": 5, "first": 5.8, "wait": 2.9, "sold": 4.4, "turn": 7.2, "reach": 6.4};
W.tag = (_, box, text, kind = '') => ({ text, kind, style: {} });
W.pin = (e, p, show, size = 1) => W.label(e.text, p, show, size, e.kind === 'bare' && e.style.color === 'var(--ground)' ? 'ink' : e.kind);
W.buyTags = () => [0, 1].map(i => ({ text: 'Buy', kind: 'bare', style: { color: i ? 'var(--ground)' : '' } }));
W.pinBuy = (V, L, on = [1, 1]) => L.forEach((e, i) => { const q = W.PHONE[i], p = V(q[0], q[1] - 1.02, q[2] + .12); W.pin(e, p, on[i] && p[2] > 1.2 ? 1 : 0, p[3] / 170); });
W.play = (id, state, words, pins) => { const w = words(kit, null); scene(id, (t, c, f, at, dur) => { const u = t * DRAWN[id] / dur, s = state(u); s.cam.hy -= .055; W.set(c, f, s); pins(u, W.view(s.cam), w, s); }); };
{ const CAM = [[0, { x: 0, y: 2.2, z: 5, pitch: .33, dist: 10.6 }], [4.4, { x: 0, y: 2.2, z: 5, pitch: .35, dist: 10 }]];
W.play('two', t => {
  const hit = 1.75, p = Math.max(0, 1 - Math.abs(t - hit) / .18), r = kit.seg(t, hit, hit + .8);
  return { cam: { ...W.shot(CAM, t), hy: .5 }, press: [p, p], wave: [r, r], tickets: [{ at: W.TICKET, ry: Math.sin(t * .9) * .22 }] };
}, (kit, g) => {

  return { a: W.tag(kit, g, 'Buy', 'bare'), b: W.tag(kit, g, 'Buy', 'bare') };
}, (t, V, w) => { W.title(['Who gets the', 'last ticket?'], 1, 205); for (const [e, i] of [[w.a, 0], [w.b, 1]]) { const q = W.PHONE[i], p = V(q[0], q[1] - 1.02, q[2] + .12); e.style.color = i ? 'var(--ground)' : 'var(--second)'; W.pin(e, p, 1, p[3] / 170); } }); }
{ const CAM = [[0, { x: 0, y: 2.2, z: 5, pitch: .35, dist: 10, f: 1500 }, 'inOutSine'], [3.6, { x: 0, y: 1.75, z: 1.3, pitch: .36, dist: 5.6, f: 1000 }]];
W.play('race', t => {
  const a = W.ease('inOutSine', kit.seg(t, .3, 3.5)), b = W.ease('inOutSine', kit.seg(t, .32, 3.55));
  return { cam: { ...W.shot(CAM, t), hy: .5 - .04 * kit.eio(kit.seg(t, 0, 3)) }, busy: t > 3.5, tickets: [{ at: W.TICKET, ry: Math.sin((t + 4.6) * .9) * .22 }],
    requests: t < .3 ? [] : [{ who: 0, at: W.aisle(0, a), ry: .5 + a * 5, tail: W.tail(0, a) }, { who: 1, at: W.aisle(1, b), ry: -.5 - b * 5, tail: W.tail(1, b) }] };
}, (kit, g) => ({ d: W.tag(kit, g, 'Database', 'dark'), buy: W.buyTags(kit, g) }), (t, V, w) => { W.pinBuy(V, w.buy); const p = V(0, .95, 1.6); W.pin(w.d, p, W.pop(t, 1.9), Math.min(1.15, p[3] / 150)); }); }
{ const CAM = [[0, { x: 0, y: 1.75, z: 1.3, pitch: .36, dist: 6.03, f: 1000 }], [2.2, { x: 0, y: 2.1, z: .8, pitch: .26, dist: 5.90, f: 1000 }], [3.2, { x: 0, y: 2.1, z: .8, pitch: .26, dist: 5.90, f: 1000 }], [5, { x: 0, y: 2.7, z: .2, pitch: .2, dist: 6.29, f: 1000 }]];
W.play('trap', t => {
  const k = W.ease('outBack', kit.seg(t, 3.2, 3.9)), c = kit.seg(t, 4.2, 4.6), y = W.TICKET[1] + .1 * k, m = W.col('main'), a = W.col('accent'), s = W.col('second');
  return { noPhones: 1, cam: { ...W.shot(CAM, t), hy: .46 }, busy: 1, requests: [{ who: 0, at: [...W.aisle(0, 1)], ry: .5, hop: .12 * Math.abs(Math.sin(kit.seg(t, 1.8, 2.4) * Math.PI)) }, { who: 1, at: W.aisle(1, 1), ry: -.5, hop: .12 * Math.abs(Math.sin(kit.seg(t, 1.8, 2.4) * Math.PI)) }],
    tickets: k > 0 ? [{ at: [-1.3 * k, y, .02], ry: .16 * k, color: FX.mixHex(s, m, c) }, { at: [1.3 * k, y, 0], ry: -.16 * k, color: FX.mixHex(s, a, c) }] : [{ at: W.TICKET }] };
}, (kit, g) => ({ a: W.tag(kit, g, '1 left', 'blue'), b: W.tag(kit, g, '1 left', 'gold'), c: W.tag(kit, g, 'Same seat, sold twice') }), (t, V, w) => {
  const p = V(-1.35, 1.35, 2.75), q = V(1.35, 1.35, 2.75), r = V(0, W.TICKET[1] + 1.35, 0);
  W.pin(w.a, p, W.pop(t, 1.9), 1.15); W.pin(w.b, q, W.pop(t, 1.95), 1.15); W.pin(w.c, r, W.pop(t, 4.1), 1.15);
}); }
{ const CAM = [[0, { x: 0, y: 2.9, z: .2, pitch: .2, dist: 5.90, f: 1000 }], [2.8, { x: 0, y: 2.7, z: .5, pitch: .18, dist: 4.98, f: 1000 }]];
W.play('lock', t => {
  const d = kit.seg(t, 2.45, 3), y = W.DESK + .5 + (1 - W.ease('inCubic', d)) * 6, b = t > 3 ? .16 * Math.abs(Math.cos((t - 3) * 9)) * Math.exp(-(t - 3) * 7) * (t > 3.02 ? 1 : 0) : 0, open = 1 - W.ease('inCubic', kit.seg(t, 3.35, 3.6));
  return { noPhones: 1, cam: { ...W.shot(CAM, t), hy: .47 }, tickets: [{ at: W.TICKET, ry: Math.sin(t * .9) * .2 }], lock: d > 0 ? { at: [0, y + b, 1], open } : null };
}, (kit, g) => ({ a: W.tag(kit, g, '1 left', 'dark'), b: W.tag(kit, g, 'Lock') }), (t, V, w) => {
  const p = V(0, .95, 1.6); W.pin(w.a, p, W.pop(t, -.4), 1.1); const q = V(1.75, W.DESK + .6, 1); W.pin(w.b, q, W.pop(t, 3.5), 1.2);
}); }
{ const CAM = [[0, { x: 0, y: 1.2, z: 3.4, pitch: .52, dist: 5.63, f: 1000 }], [1.5, { x: 0, y: 1.4, z: 2.4, pitch: .42, dist: 5.50, f: 1000 }], [2.8, { x: 0, y: 2.2, z: 1, pitch: .26, dist: 5.63, f: 1000 }]];
W.play('first', t => {
  const a = W.ease('outSine', kit.seg(t, -.8, 1.35)), b = W.ease('outSine', kit.seg(t, -.62, 1.62)), up = W.ease('inOutCubic', kit.seg(t, 1.45, 2.2)), A = W.aisle(0, a), dock = [0, W.DESK + .52, 1.75];
  const at = up > 0 ? W.mix3(A, dock, up).map((v, i) => i === 1 ? v + Math.sin(up * Math.PI) * .5 : v) : A, B = W.aisle(1, b);
  const req = [{ who: 1, at: B, ry: -.5, tail: W.tail(1, b < .97 ? b : 2) }]; if (up < 1) req.push({ who: 0, at, ry: .5 + up * 5.8, tail: up > 0 ? [] : W.tail(0, a < .97 ? a : 2) });
  return { noPhones: 1, cam: { ...W.shot(CAM, t), hy: .46 }, tickets: [{ at: W.TICKET }], lock: { open: 0, held: up >= 1 }, gate: W.ease('inOutCubic', kit.seg(t, 2, 2.6)), requests: req };
}, (kit, g) => ({ a: W.tag(kit, g, 'Lock taken', 'blue'), b: W.tag(kit, g, '0.001 s behind', 'gold') }), (t, V, w) => {
  const p = V(0, W.TICKET[1] + 1.15, 0); W.pin(w.a, p, W.pop(t, 2.2), 1.2); const B = V(.75, 1.75, 2.9); W.pin(w.b, B, W.pop(t, 3.4), 1.05);
}); }
{ const CAM = [[0, { x: .5, y: 1.1, z: 2.4, pitch: .3, dist: 4.19, f: 1000 }], [2.9, { x: .4, y: 1.15, z: 2.4, pitch: .28, dist: 3.93, f: 1000 }]];
W.play('wait', t => ({ noPhones: 1, cam: { ...W.shot(CAM, t), hy: .5 }, tickets: [{ at: W.TICKET }], lock: { open: 0, held: 1 }, gate: 1,
  requests: [{ who: 1, at: W.aisle(1, 1), ry: -.5 + Math.sin(t * 3) * .25, hop: .18 * Math.abs(Math.sin(t * 3.2)) }] }),
(kit, g) => ({ a: W.tag(kit, g, 'Waiting', 'gold') }), (t, V, w) => { const p = V(.62, 1.62, 2.9); W.pin(w.a, p, W.pop(t, .8), 1.2); }); }
{ const CAM = [[0, { x: 0, y: 2.5, z: .8, pitch: .2, dist: 5.9, f: 1000 }], [3, { x: 0, y: 2.6, z: .6, pitch: .18, dist: 5.6, f: 1000 }]];
W.play('sold', t => {
  const k = kit.eio(kit.seg(t, 1.5, 2)), open = W.ease('outBack', kit.seg(t, 3, 3.4)), flip = W.ease('inOutCubic', kit.seg(t, 1.4, 2.1));
  return { noPhones: 1, cam: { ...W.shot(CAM, t), hy: .44 }, seat: t > 1.9, tickets: [{ at: [0, W.TICKET[1] + .1 * Math.sin(flip * Math.PI), 0], ry: Math.sin(flip * Math.PI) * .9, color: FX.mixHex(W.col('second'), W.col('main'), k) }], lock: { open, held: t < 3 }, gate: 1 - kit.eio(kit.seg(t, 3.4, 4)), requests: [{ who: 1, at: W.aisle(1, 1), ry: -.5 }] };
}, (kit, g) => ({ a: W.tag(kit, g, 'Sold', 'blue'), b: W.tag(kit, g, '1 left', 'dark'), c: W.tag(kit, g, '0 left', 'dark') }), (t, V, w) => {
  const p = V(0, W.TICKET[1] + 1.15, 0); W.pin(w.a, p, W.pop(t, 1.8), 1.3); const q = V(-1.02, .95, 1.6); W.pin(w.b, q, 1 - kit.seg(t, 2, 2.15), 1.1); W.pin(w.c, q, kit.seg(t, 2.15, 2.35), 1.1);
}); }
{ const CAM = [[0, { x: 0, y: 2, z: 1.2, pitch: .28, dist: 5.5, f: 1000 }], [4.9, { x: 0, y: 2, z: 1.2, pitch: .28, dist: 5.2, f: 1000 }], [6.2, { x: 0, y: 2.3, z: 5, pitch: .3, dist: 9.6, f: 1500 }]];
W.play('turn', t => {
  const go = W.ease('inOutCubic', kit.seg(t, .8, 1.8)), back = W.ease('inOutSine', kit.seg(t, 5, 6.1)), n = [.62, .62, 1.95], A = W.aisle(1, 1), at = back > 0 ? (back < .15 ? W.mix3(n, A, back / .15) : W.aisle(1, 1 - (back - .15) / .85)) : W.mix3(A, n, go);
  return { cam: { ...W.shot(CAM, t), hy: .46 }, seat: 1, busy: t > 2.4 && t < 4.2, over: t < 5.1 ? [] : [{ at: [-1.45, 4.25, 7], color: W.col('main'), scale: .68 }], lock: { open: 1 }, gate: 0, screen: ['got', t > 6.15 ? 'out' : 'buy'], requests: back >= 1 ? [] : [{ who: 1, at, ry: -.5 - go * 1.57, hop: t > 1.8 && t < 4.4 ? .1 * Math.abs(Math.sin((t - 1.8) * 4)) : 0, tail: back > 0 ? W.tail(1, 2) : [] }] };
}, (kit, g) => ({ a: W.tag(kit, g, '0 left', 'gold'), b: W.tag(kit, g, 'Sold out', 'bare'), c: W.tag(kit, g, 'Yours', 'bare'), buy: W.buyTags(kit, g) }), (t, V, w) => {
  W.pinBuy(V, w.buy, [0, t < 6.15]);
  const p = V(0, 4.1, .9); W.pin(w.a, p, W.pop(t, 4.05, 5.1), 1.5);
  const q = V(1.45, .93, 7.12), r = V(-1.45, .93, 7.12); W.pin(w.b, q, W.pop(t, 6.15), q[3] / 190); W.pin(w.c, r, W.pop(t, 5.6), q[3] / 170);
}); }
{ const CAM = [[0, { x: 0, y: 2.2, z: 5, pitch: .36, dist: 10.6, f: 1500 }], [2, { x: 0, y: 2.1, z: 4.6, pitch: .42, dist: 10.2, f: 1500 }, 'inOutSine'], [4.2, { x: 0, y: 2.1, z: 1.2, pitch: .3, dist: 5.7, f: 1000 }]];
W.play('reach', t => {
  const tap = 1.15, tb = 1.5, pr = x => Math.max(0, 1 - Math.abs(t - x) / .16), a = W.ease('inOutSine', kit.seg(t, tb + .1, 4.05)), b = W.ease('inOutSine', kit.seg(t, tap + .1, 5.2)), up = W.ease('inOutCubic', kit.seg(t, 4.05, 4.65)), A = W.aisle(0, a), at = W.mix3(A, [0, W.DESK + .52, 1.75], up);
  const req = []; if (t > tap + .1) req.push({ who: 1, at: W.aisle(1, b), ry: -.5 - b * 4, tail: W.tail(1, b) }); if (t > tb + .1 && up < 1) req.push({ who: 0, at, ry: .5 + a * 5, tail: up > 0 ? [] : W.tail(0, a) });
  return { cam: { ...W.shot(CAM, t), hy: .49 }, press: [pr(tb), pr(tap)], wave: [kit.seg(t, tb, tb + .7), kit.seg(t, tap, tap + .7)], tickets: [{ at: W.TICKET, color: FX.mixHex(W.col('second'), W.col('main'), kit.seg(t, 4.9, 5.2)) }], lock: { open: 0, held: up >= 1 }, gate: kit.eio(kit.seg(t, 4.6, 5)), requests: req };
}, (kit, g) => ({ a: W.tag(kit, g, 'Tapped first', 'gold'), b: W.tag(kit, g, 'Reached the lock first', 'blue'), c: W.tag(kit, g, 'Buy', 'bare'), d: W.tag(kit, g, 'Buy', 'bare') }), (t, V, w) => {
  const p = V(1.45, 4.15, 7); W.pin(w.a, p, W.pop(t, 1.2, 2.7), .95); const q = V(0, W.TICKET[1] + 1.2, 0); W.pin(w.b, q, W.pop(t, 4.7), 1.15);
  for (const [e, i] of [[w.c, 0], [w.d, 1]]) { const h = W.PHONE[i], r = V(h[0], h[1] - 1.02, h[2] + .12); e.style.color = i ? 'var(--ground)' : 'var(--second)'; W.pin(e, r, r[2] > 1 ? 1 : 0, r[3] / 170); }
}); }
scene('end', (t, c, f) => W.endCard(t, 'We build systems like this.', () => W.set(c, f, { cam: { x: 0, y: 4.5, z: -4, pitch: .16, dist: 11, hy: .5 }, seat: 1, noPhones: 1 })));
