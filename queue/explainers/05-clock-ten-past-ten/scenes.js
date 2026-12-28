// Why AI clocks say 10:10: one big clock, a wall of them, watches on show, a pile of pictures.
const cam = (t, a, b, T = 5) => W.view({ hy: .41, ...W.shot([[0, { x: 0, y: 2.2, z: 0, pitch: .1, dist: 9.8, ...a }], [T, { x: 0, y: 2.2, z: 0, pitch: .1, dist: 9.2, ...b }]], t) });
const TEN = 10 + 10 / 60, ASKED = 2 + 35 / 60;
const wedge = (len, w, a, back = .16) => [[-w, -back], [w, -back], [w * .55, len], [-w * .55, len]].map(([x, y]) => [x * Math.cos(a) + y * Math.sin(a), -x * Math.sin(a) + y * Math.cos(a)]);
const angles = h => [h / 12 * TAU, h % 1 * TAU];
// the face: ticks and two hands, drawn on whatever flat thing is given. R is the radius of the dial
const dial = (c, P, R, h, o = {}) => {
  const g = COL.ground, ink = o.ink || g, q = o.hands || ink, [x0, y0] = o.at || [0, 0], a = o.angles || angles(h);
  W.poly(c, P, W.ring(R, 40), x0, y0, W.col(o.face || 'second'));
  for (let i = 0; i < 12; i++) { const b = i / 12 * TAU, big = i % 3 === 0, r = R * .84, w = R * (big ? .035 : .02), l = R * (big ? .09 : .05); W.poly(c, P, [[-w, -l], [w, -l], [w, l], [-w, l]].map(([x, y]) => [x * Math.cos(b) + (y + r) * Math.sin(b), -x * Math.sin(b) + (y + r) * Math.cos(b)]), x0, y0, FX.rgba(W.col(ink), big ? .9 : .45)); }
  if (o.under) o.under(c, P);
  if (o.ghost != null) angles(o.ghost).forEach((b, i) => W.poly(c, P, wedge(R * (i ? .72 : .48), R * (i ? .04 : .055), b, R * .12), x0, y0, FX.rgba(COL.good, .55)));
  a.forEach((b, i) => W.poly(c, P, wedge(R * (i ? .74 : .5), R * (i ? .042 : .06), b, R * .13), x0, y0, W.col(q)));
  W.poly(c, P, W.ring(R * .075, 16), x0, y0, W.col(q)); };
const clock = (c, V, at, R, h, o = {}) => { if (o.glow) { const p = V(...at); W.light(c, p[0], p[1], p[3] * R * 2, o.rim || 'second', o.glow); }
  W.solid(c, V, { pts: W.ring(R, 44), deep: R * .3, at, color: o.rim || '#AEBBEE', fog: 0, ry: o.ry, rx: o.rx, rz: o.rz, scale: o.scale, alpha: o.alpha, decal: (c, P) => dial(c, P, R * .88, h, o) }); };

scene('ask', (t, c, f, at) => { const V = cam(t, { dist: 10 }, { dist: 9.4 }); W.hall(c, V); W.podium(c, V);
  const a = at('ten past') - .1, k = W.ease('outBack', seg(t, a - .5, a + .15)), spin = 3.2 + t * 2.3, h = lerp(spin, Math.ceil((3.2 + a * 2.3) / 12) * 12 + TEN, k);
  clock(c, V, [0, 2.25, 0], 1.62, k < 1 ? h : TEN, { rim: k > .6 ? 'accent' : '#AEBBEE', ry: Math.sin(t * .8) * .22, glow: .25 + .25 * k, angles: k < 1 ? [h / 12 * TAU, h * TAU].map((b, i) => k > 0 ? lerp([spin / 12 * TAU, spin * TAU][i], angles(TEN)[i] + Math.round([spin / 12, spin][i]) * TAU, k) : b) : null });
  for (const s of [-1, 1]) { const b = a + .35 + (s > 0 ? .18 : 0), q = W.ease('outBack', seg(t, b, b + .4)); if (q > 0) clock(c, V, [s * 2.12, 1.05, 1.5], .54 * q, TEN, { rim: 'main', ry: -s * .25 }); }
  W.title(['Why do AI clocks', 'say 10:10?'], 1, 205); });

// 25 clocks, 18 of them at ten past ten: 72 in 100
const wall = (() => { const r = FX.rng(5), odd = new Set([1, 5, 9, 13, 16, 20, 23]), o = []; for (let i = 0; i < 25; i++) o.push({ i, x: (i % 5 - 2) * 1.16, y: 4.75 - Math.floor(i / 5) * 1.12, odd: odd.has(i), h: odd.has(i) ? 1 + Math.floor(r() * 7) + [.25, .5, .75, .08][i % 4] : TEN, s: 1 + r() * 11, n: r() }); return o; })();
scene('wall', (t, c, f, at) => { const V = cam(t, { y: 2.35, pitch: .03, dist: 10.4 }, { y: 2.35, pitch: .03, dist: 9.7 }, 7); W.hall(c, V); const a = at('72 percent') - .5, open = at('52 image') - .3;
  for (const q of wall) { const show = W.ease('outBack', seg(t, .1 + q.n * open, .5 + q.n * open)); if (show <= 0) continue; const b = a + q.n * .9, k = W.ease('outCubic', seg(t, b, b + .5)), s = q.s + t * 1.6, h = k <= 0 ? s : null, z = angles(q.h), from = [s / 12 * TAU, s * TAU], hit = k > .8 && !q.odd;
    clock(c, V, [q.x, q.y, -.2], .5 * show, s, { rim: hit ? 'accent' : '#8E9CDB', glow: hit ? .22 : 0, angles: h == null ? from.map((v, i) => { const e = z[i] + Math.ceil(v / TAU) * TAU; return lerp(v, e, k); }) : null }); }
  W.label('52 image models', V(0, -.55, 0), W.pop(t, open, a - .1), 1.05); W.label('No time given', V(0, -.55, 0), W.pop(t, at('with no'), a + .7), 1.05, 'dark'); W.label('72% say 10:10', V(0, -.55, 0), W.pop(t, a + 1), 1.3, 'gold'); });

// a wristwatch: a clock with a strap, standing on its block
const watch = (c, V, x, z, y, h, col, o = {}) => { const R = .74, s = o.s || 1; W.shade(c, V, x, z, 1.9 * s, 1.5 * s, .7); W.box(c, V, x, 0, z, 1.5 * s, .9, 1.1 * s, '#AEBBEE', { fog: 0 }); const cy = .9 + 1.45 * s + y;
  for (const d of [1, -1]) W.solid(c, V, { pts: [[.29, .4 + d * 1.02], [-.29, .4 + d * 1.02], [-.29, -.4 + d * 1.02], [.29, -.4 + d * 1.02]].map(p => p.map(v => v * s)), deep: .12, at: [x, cy, z], color: col, fog: 0 });
  clock(c, V, [x, cy, z + .05], R * s, h, { rim: col, ry: o.ry }); };
scene('ads', (t, c, f, at) => { const V = cam(t, { y: 2.3, pitch: .13, dist: 10.2 }, { y: 2.2, pitch: .13, dist: 9.4 }, 6); W.hall(c, V); const T = [.05, at('is adverts') + .05, at('in watch')], set = at('usually set') - .1;
  [[-2.05, -.6, 'main', 7.4], [0, .5, 'accent', 3.55], [2.05, -.6, 'good', 5.2]].forEach(([x, z, col, h], i) => { const k = seg(t, T[i], T[i] + .45); if (k <= 0) return; const b = set + i * .22, q = W.ease('outBack', seg(t, b, b + .5)), s = i === 1 ? 1.2 : 1; const n = lerp(h, 10.1667, q); watch(c, V, x, z, (1 - W.ease('outCubic', k)) * 4.5, n, col, { s, ry: Math.sin(t * 1.3 + i) * .28 }); if (q >= 1) { const p = V(x, .9 + 1.45 * s, z + .4); W.light(c, p[0], p[1], p[3] * 1.5, col, .3 * (1 - seg(t, b + .5, b + 1.3))); } });
  W.label('Watch adverts', V(0, 4.85, .4), W.pop(t, at('is adverts'), set), 1.15); W.label('All at 10:10', V(0, 4.85, .4), W.pop(t, set + .8), 1.2, 'gold'); });

scene('smile', (t, c, f, at) => { const V = cam(t, { dist: 8.6, pitch: .05 }, { dist: 8, pitch: .05 }, 4.5); W.hall(c, V); const a = at('look') + .05, b = at('leave') + .2, k = W.ease('outCubic', seg(t, a, a + .4)) * (1 - seg(t, b, b + .25)), n = W.ease('outBack', seg(t, b + .25, b + .6)), hot = t > at('hands') - .1 ? FX.mixHex(COL.ground, '#E08A00', seg(t, at('hands') - .1, at('hands') + .3)) : 'ground';
  clock(c, V, [0, 2.25, 0], 2.05, TEN, { hands: hot, ry: Math.sin(t * .7) * .1, glow: .3, under: (c, P) => {
    if (k > 0) { for (const s of [-1, 1]) W.poly(c, P, W.ring(.17 * k, 20), s * .5, 1.02, COL.ground);
      const L = 24, q = []; for (let i = 0; i <= L; i++) { const u = (i / L * 2 - 1) * k; q.push(P(u * 1.05, -.62 + u * u * .5)); } c.save(); c.strokeStyle = '#E08A00'; c.lineWidth = P(0, 0)[3] * .13; c.lineCap = c.lineJoin = 'round'; c.beginPath(); q.forEach((p, i) => i ? c.lineTo(p[0], p[1]) : c.moveTo(p[0], p[1])); c.stroke(); c.restore(); }
    if (n > .02) { W.poly(c, P, W.rrect(1.5 * n, .5 * n, .1), 0, .92, COL.main); W.text(c, P, 'BRAND', 0, .92, .32 * n, 'second'); } } });
  W.label('Like a smile', V(0, -.45, .3), W.pop(t, a + .1, b), 1.2); W.label('Name stays clear', V(0, -.45, .3), W.pop(t, b + .5), 1.2, 'blue'); });

const card = (c, V, at, h, o = {}) => W.solid(c, V, { pts: W.rrect(1.5, 1.5, .12), deep: .07, at, color: o.color || 'second', fog: 0, glow: 1, ry: o.ry, rz: o.rz, rx: o.rx, scale: o.scale, alpha: o.alpha, decal: (c, P) => dial(c, P, .6, h, { face: o.face || '#C9D2F7', ...o.dial }) });
scene('learn', (t, c, f, at) => { const V = cam(t, { y: 2.3, dist: 9.8 }, { y: 2.3, dist: 9.3 }, 7); W.hall(c, V); W.podium(c, V, 2); const r = FX.rng(9), a = at('so they') - .1, z = at('not the same') - .1, N = 16, sp = (a - .2) / N, col = ['second', 'main', 'good', 'accent'];
  let n = 0; for (let i = 0; i < N; i++) if (t > i * sp + .55) n++;
  for (let i = 0; i < n; i++) W.box(c, V, (r() - .5) * .2, .5 + i * .075, .1, 1.7, .065, 1.5, col[i % 4], { fog: 0, flat: i < n - 1, ry: (r() - .5) * .14 });
  for (let i = n; i < N; i++) { const k = seg(t, i * sp, i * sp + .55); if (k <= 0) continue; const s = i % 2 ? 1 : -1, e = W.ease('inQuad', k); card(c, V, [s * 2.4 * (1 - e), .7 + n * .075 + (1 - e) * 2.6 + Math.sin(k * Math.PI) * .7, .1 + (1 - e) * .8], i % 5 === 3 ? 3.5 : TEN, { color: col[i % 4], rx: -e * 1.35, rz: s * .15 * (1 - e) }); }
  const k = W.ease('outBack', seg(t, a, a + .5)), bad = seg(t, z, z + .3); if (k > 0) clock(c, V, [0, 1.75 + 1.55 * k, .2], 1.18 * k, TEN, { rim: 'accent', glow: .35, ry: Math.sin(t) * .2 });
  W.label('Huge piles of pictures', V(0, 5.3, 0), W.pop(t, at('huge'), a - .1), 1.1); W.label('How a clock looks', V(0, 5.05, 0), W.pop(t, at('usually') - .2), 1.15, 'gold'); W.label('Not: what time it is', V(0, .35, 1.9), bad, 1.1, 'bad'); });

scene('stuck', (t, c, f, at) => { const V = cam(t, { y: 2.3, dist: 9.6 }, { y: 2.3, dist: 9 }); W.hall(c, V); W.podium(c, V, 2); const a = at('two thirty') - .1, b = at('still give') - .1, go = W.ease('inOutCubic', seg(t, a, b - .25)), back = W.ease('outBack', seg(t, b, b + .45)), T = angles(TEN), G = angles(ASKED), full = [G[0] + TAU, G[1]];
  const h = T.map((v, i) => { const e = lerp(v, full[i], go * .82); return lerp(e, v, back); }), shake = back > 0 && back < 1 ? Math.sin(t * 60) * .05 : 0;
  clock(c, V, [shake, 2.2, 0], 1.62, TEN, { angles: h, ghost: t > a ? ASKED : null, rim: back > .5 ? 'bad' : '#AEBBEE', glow: .3 });
  W.slab(c, V, 'Draw a clock at 2:35', [0, 4.7, .2], { h: .72, color: 'main', scale: Math.max(.01, W.ease('outBack', seg(t, .1, .5))) }); W.label('Asked: 2:35', V(-1.45, .15, 1.6), W.pop(t, a + .3), 1.05, 'good'); W.label('Got: 10:10', V(1.45, .15, 1.6), W.pop(t, b + .3), 1.05, 'bad'); });

scene('fix', (t, c, f, at) => { const V = cam(t, { y: 2.3, dist: 9.8 }, { y: 2.3, dist: 9.4 }, 7); W.hall(c, V); const a = at('for the others') - .1, b = a + .3, d = at('drawing') - .5, go = W.ease('inOutCubic', seg(t, d + .55, d + 1.3)), n = W.ease('inOutCubic', seg(t, .1, .65)), T = angles(TEN), G = angles(ASKED), full = [G[0] + TAU, G[1]], swap = W.ease('inOutCubic', seg(t, a, a + .4));
  const mv = k => T.map((v, i) => lerp(v, full[i], k)), y = 2.5;
  if (swap < 1) clock(c, V, [-6 * swap, y, 0], 1.62, TEN, { angles: mv(n), rim: n > .9 ? 'good' : '#AEBBEE', glow: .3 });
  if (swap > 0) { const x = lerp(6, 1.5, swap); clock(c, V, [x, y, 0], 1.3, TEN, { angles: mv(go + .3 * Math.sin(Math.PI * seg(t, b + .7, b + 1.3)) + .3 * Math.sin(Math.PI * seg(t, b + 1.9, b + 2.4)) * (t < d ? 1 : 0)), rim: go > .9 ? 'good' : 'bad', glow: .3 });
    const w = W.pop(t, b, d - .15); if (w > 0) W.slab(c, V, '2:35', [-1.6, y, .3], { h: 1, color: 'main', alpha: w });
    const k = W.ease('outBack', seg(t, d, d + .45)); if (k > 0) W.solid(c, V, { pts: W.rrect(2.3, 2.3, .16), deep: .1, at: [-1.6 - (1 - k) * 4, y, .3], color: 'second', glow: 1, fog: 0, ry: .12, decal: (c, P) => angles(ASKED).forEach((g, i) => { W.poly(c, P, wedge(i ? .85 : .58, i ? .05 : .07, g, .06), 0, 0, COL.ground); W.poly(c, P, W.ring(.1, 16), 0, 0, COL.ground); }) }); }
  W.label('Newest: 2:35', V(0, .25, .3), W.pop(t, .55, a), 1.15, 'good'); W.label('Test average, typed: 43%', V(0, .35, .3), W.pop(t, b + .2, d + .4), 1.1, 'bad'); W.label('Test average, drawn: 83%', V(0, .35, .3), W.pop(t, d + 1.1), 1.1, 'good'); });
scene('end', (t, c) => W.endCard(t, 'How AI really works.', () => { const V = cam(t, { y: 2.6, dist: 9.6 }, { y: 2.6, dist: 9.6 }); W.hall(c, V); for (const q of wall) if (q.i < 5 || q.i > 19) clock(c, V, [q.x, q.i < 5 ? 4.9 : -1.1, -.2], .5, q.h); }));
