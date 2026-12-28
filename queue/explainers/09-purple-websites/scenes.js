// Why AI websites come out purple: a paint shop, tins on the shelves, and web pages that stand up like boards.
const cam = (t, a, b, T = 5) => W.view({ hy: .41, ...W.shot([[0, { x: 0, y: 2.2, z: 0, pitch: .1, dist: 9.8, ...a }], [T, { x: 0, y: 2.2, z: 0, pitch: .1, dist: 9.3, ...b }]], t) });
const pop = (t, a, d = .45) => t <= a ? 0 : W.ease('outBack', seg(t, a, a + d));
const IND = '#7A4DFF', PINK = '#C65BFF', STEEL = '#AEBBEE', DARK = '#0A1036', PAPER = '#F4F6FF';
const PAINT = ['#FFB23E', '#4ADE9C', '#FF7A6B', '#35C6E8', '#F4F6FF', '#E8628F', '#B7D84B', '#3F63FF'];
// a tin of paint
const tin = (c, V, at, s, col, o = {}) => { const rz = o.rz || 0, lean = d => [at[0] - Math.sin(rz) * d * s, at[1] + Math.cos(rz) * d * s, at[2]];
  W.solid(c, V, { pts: W.ring(.5, 26), deep: 1.05, axis: 'y', at: lean(.52), rz, scale: s, color: '#C6D0F7', cap: '#8E9CDB', fog: o.fog ?? 0 });
  W.solid(c, V, { pts: W.ring(.512, 26), deep: .56, axis: 'y', at: lean(.5), rz, scale: s, color: col, fog: o.fog ?? 0, glow: o.fog ? 0 : 1 });
  W.solid(c, V, { pts: W.ring(o.shut ? .5 : .42, 26), deep: .02, axis: 'y', at: lean(1.06), rz, scale: s, color: o.shut ? '#C6D0F7' : col, fog: o.fog ?? 0, glow: 1 }); };
// the shop: shelves of tins on the back wall. all: how far the shelves have turned indigo, 0 to 1
const shop = (c, V, o = {}) => { const g = COL.ground, m = COL.main; c.fillStyle = FX.lin(c, 0, 0, 0, 1920, FX.mixHex(g, m, .2), FX.mixHex(g, m, .08)); c.fillRect(0, 0, 1080, 1920);
  W.box(c, V, 0, 0, -4.4, 17, 11, .2, FX.mixHex(g, m, .3), { flat: true });
  const r = FX.rng(12); for (let j = 0; j < 6; j++) { W.box(c, V, 0, .55 + j * 1.55, -3.8, 15, .12, .95, FX.mixHex(g, m, .62), { fog: 0 });
    for (let i = -6; i <= 6; i++) { const q = r(), n = r(), k = clamp01((o.all || 0) * 1.4 - n * .4); const col = FX.mixHex(FX.mixHex(PAINT[Math.floor(q * 8)], IND, k), g, .5); tin(c, V, [i * 1.02 + (n - .5) * .12, .67 + j * 1.55, -3.8], .86, col, { fog: .001 }); } }
  const y0 = V(0, 0, -4.2)[1]; c.fillStyle = FX.lin(c, 0, y0, 0, 1920, FX.mixHex(g, m, .44), [.45, FX.mixHex(g, m, .25)], FX.mixHex(g, m, .1)); c.fillRect(0, y0, 1080, 1920);
  const p = V(0, 0, .4); c.save(); c.translate(p[0], p[1]); c.scale(1, .3); W.light(c, 0, 0, p[3] * 4, o.tint || 'main', .42); c.restore(); };
const grad = (c, P, pts, x, y, a, b, w, h) => { const p = P(x - w / 2, y + h / 2), q = P(x + w / 2, y - h / 2); W.path(c, pts.map(v => P(v[0] + x, v[1] + y))); c.fillStyle = FX.lin(c, p[0], p[1], q[0], q[1], a, b); c.fill(); };
const word = (c, P, s, x, y, h, col, font = 'Sora', align = 'center') => { const p = P(x, y), u = P(x + .01, y), v = P(x, y - .01); c.save(); c.transform((u[0] - p[0]) * 100, (u[1] - p[1]) * 100, (v[0] - p[0]) * 100, (v[1] - p[1]) * 100, p[0], p[1]); c.scale(h / 100, h / 100); c.font = `700 100px ${font}`; c.textAlign = align; c.textBaseline = 'middle'; c.fillStyle = W.col(col); c.fillText(s, 0, 6); c.restore(); };
// a web page standing up. o.a, o.b: its gradient. hot: which part is being talked about
const site = (c, V, at, s, o = {}) => { const a = o.a || IND, b = o.b || PINK, h = o.hot || {}, bg = o.bg || PAPER; if (s <= .01) return; if (o.shade !== 0) W.shade(c, V, at[0], at[2], 2.6 * s, 1.5 * s, .7);
  W.solid(c, V, { pts: W.rrect(2.2, 2.9, .13), deep: .16, at: [at[0], at[1] + 1.45 * s, at[2]], scale: s, ry: o.ry, rz: o.rz, rx: o.rx, color: STEEL, cap: bg, glow: 1, fog: 0, flat: 1, decal: (c, P) => {
    W.poly(c, P, W.rrect(2.12, .22, .08), 0, 1.3, '#C6D0F7'); ['#FF7A6B', '#FFB23E', '#4ADE9C'].forEach((k, i) => W.poly(c, P, W.ring(.045, 10), -.94 + i * .13, 1.3, k)); W.poly(c, P, W.rrect(1.2, .12, .05), .2, 1.3, PAPER);
    if (o.blank) { for (let i = 0; i < 5; i++) W.quad(c, P, -.8, .75 - i * .42, i % 2 ? 1.2 : 1.6, .12, '#D5DDFA'); return; }
    if (o.split) { grad(c, P, W.rrect(.98, 1.5, .06), -.51, .34, a, b, 1, 1.5); word(c, P, o.head || 'Hello', .53, .74, .3, o.ink || 'ground', o.font); for (const [y, w] of [[.42, .8], [.26, .66], [.1, .74]]) W.quad(c, P, .53 - w / 2, y, w, .07, FX.rgba(COL.ground, .28)); W.poly(c, P, W.rrect(.72, .24, .03), .53, -.22, a); }
    else { grad(c, P, W.rrect(2.06, 1.5, .06), 0, .36, a, b, 2.06, 1.5); word(c, P, o.head || 'Build faster', 0, .72, .25 * (1 + .18 * (h.font || 0)), h.font > .5 ? 'accent' : 'second', o.font); W.quad(c, P, -.6, .38, 1.2, .07, FX.rgba(PAPER, .6)); W.quad(c, P, -.42, .24, .84, .07, FX.rgba(PAPER, .6)); W.poly(c, P, W.rrect(.86, .27, .12), 0, -.06, PAPER); word(c, P, 'Get started', 0, -.06, .12, a); }
    const m = 1 + .1 * (h.box || 0); for (const x of [-.7, 0, .7]) { W.poly(c, P, W.rrect(.6 * m, .82 * m, .08), x, -.9, h.box > .5 ? COL.accent : '#DCE3FC'); W.poly(c, P, W.ring(.11, 14), x, -.7, h.box > .5 ? PAPER : a); W.quad(c, P, x - .2, -.98, .4, .06, FX.rgba(COL.ground, .3)); W.quad(c, P, x - .2, -1.12, .28, .06, FX.rgba(COL.ground, .2)); } } }); };
const beat = (t, a, d = .5) => seg(t, a, a + .12) * (1 - seg(t, a + d, a + d + .25));

scene('ask', (t, c, f, at) => { const V = cam(t, { dist: 10.2 }, { dist: 9.5 }); const p = at('same purple') - .1, q = at('same font') - .1, r = at('same boxes') - .1; shop(c, V, { all: seg(t, p, p + .8), tint: IND }); const hot = { font: beat(t, q, .8), box: seg(t, r, r + .15) };
  const X = [[-2.05, -.7, .28], [2.05, -.7, -.28], [0, .6, 0]]; X.forEach(([x, z, ry], i) => { const b = .05 + i * .35, k = seg(t, b, b + .4), y = (1 - W.ease('outCubic', k)) * 5 + Math.abs(Math.sin(seg(t, b + .4, b + .7) * Math.PI)) * .12; if (k > 0) site(c, V, [x, y, z], i === 2 ? 1.12 : 1, { ry: ry + Math.sin(t * .9 + i) * .05, hot }); });
  const g = beat(t, p, .8); if (g > 0) for (const [x, z] of X) { const s = V(x, 2.0, z + .3); W.light(c, s[0], s[1], s[3] * 1.8, PINK, .7 * g); }
  W.title(['Why do AI sites', 'all look purple?'], 1, 205); });

scene('button', (t, c, f, at) => { const V = cam(t, { dist: 9.8 }, { dist: 9.2 }, 8), n = at('years ago') - .1, k = at('called') - .1, e = at('every button') - .1; shop(c, V); W.podium(c, V, 1.9);
  // first the one button, then the kit it came in: a tray of them
  const lone = 1 - W.ease('inOutCubic', seg(t, n, n + .5)), push = Math.max(0, Math.sin(seg(t, 1.35, 1.85) * Math.PI));
  if (lone > .02) { const y = 2.35; W.solid(c, V, { pts: W.rrect(3.7, 1.3, .3), deep: .35, at: [0, y, -.1], scale: lone, color: STEEL, fog: 0, ry: Math.sin(t) * .15 }); W.solid(c, V, { pts: W.rrect(3.4, 1.02, .24), deep: .5, at: [0, y, .32 - push * .28], scale: lone, color: IND, glow: 1, fog: 0, ry: Math.sin(t) * .15, decal: (c, P) => W.text(c, P, 'Get started', 0, 0, .46, 'second') }); const p = V(0, y, .4); W.light(c, p[0], p[1], p[3] * 2.6, IND, .35 + push * .4); }
  const kit = pop(t, n + .35, .5); if (kit > 0) { W.solid(c, V, { pts: W.rrect(4.5, 3.7, .2), deep: .3, at: [0, 2.45, -.1], scale: kit, color: '#33469E', cap: '#22307F', fog: 0 });
    for (let i = 0; i < 6; i++) { const b = e + i * .14, q = seg(t, b, b + .18), s = pop(t, n + .6 + i * .12, .35), x = (i % 2 - .5) * 2.1, y = 3.5 - Math.floor(i / 2) * 1.05; if (s <= 0) continue; W.solid(c, V, { pts: W.rrect(1.85, .72, .18), deep: .3, at: [x, y, .2 - .16 * Math.sin(q * Math.PI)], scale: s, color: FX.mixHex('#AEBBEE', IND, q), glow: 1, fog: 0, decal: (c, P) => W.text(c, P, ['Sign up', 'Buy now', 'Log in', 'Send', 'Save', 'Next'][i], 0, 0, .3, q > .5 ? 'second' : 'ground') }); if (q > 0) { const p = V(x, y, .4); W.light(c, p[0], p[1], p[3] * 1.3, IND, .5 * q); } } }
  W.label('One button', V(0, 3.75, .4), W.pop(t, at('one button') - .1, n), 1.2); W.label('Tailwind UI', V(0, 4.85, .3), W.pop(t, k, e), 1.25); W.label('Every button: indigo', V(0, 4.85, .3), W.pop(t, e + .3), 1.15, 'gold'); });

scene('spread', (t, c, f, at) => { const V = cam(t, { dist: 10.6, y: 2.3 }, { dist: 10, y: 2.3 }, 6), a = at('spread') - .5, T = [at('templates') - .1, at('tutorials') - .1, at('real websites') - .1]; shop(c, V, { all: seg(t, T[0], T[2] + 1), tint: IND });
  const L = [['#FFB23E', '#FF7A6B'], ['#35C6E8', '#3F63FF'], ['#4ADE9C', '#35C6E8'], ['#E8628F', '#FFB23E'], [IND, PINK], ['#B7D84B', '#4ADE9C'], ['#35C6E8', '#4ADE9C'], ['#FF7A6B', '#E8628F'], ['#3F63FF', '#35C6E8']];
  L.forEach(([u, v], i) => { const x = (i % 3 - 1) * 2.0, row = Math.floor(i / 3), y = 3.95 - row * 1.92, b = i === 4 ? 0 : [a, T[0], T[1], T[2]][[3, 1, 3, 2, 0, 1, 2, 1, 3][i]] + (i % 3) * .1, q = i === 4 ? 1 : W.ease('inOutCubic', seg(t, b, b + .45)), s = pop(t, i * .05, .4) * .6 * (1 + .1 * Math.sin(q * Math.PI)); site(c, V, [x, y - .55, -.3 + .5 * Math.sin(q * Math.PI)], s, { a: FX.mixHex(u, IND, q), b: FX.mixHex(v, PINK, q), shade: 0, ry: (i % 3 - 1) * -.12 }); if (q > 0) { const p = V(x, y + .3, .2); W.light(c, p[0], p[1], p[3] * 1.1, PINK, i === 4 ? .35 + .2 * Math.sin(t * 5) : .6 * Math.sin(q * Math.PI)); } });
  ['Templates', 'Tutorials', 'Real websites'].forEach((s, i) => W.label(s, V(0, -.95, .3), W.pop(t, T[i], T[i + 1] ? T[i + 1] - .1 : 99), 1.2, 'gold')); });

// the planet, built from slices, with paint running down it
const globe = (c, V, at, R, level, spin) => { const N = 18, h = 2 * R / N; for (let i = 0; i < N; i++) { const y = -R + (i + .5) * h, r = Math.sqrt(R * R - y * y), k = clamp01((y - lerp(R + .3, -R - .3, level)) / .35), n = 44; const pts = Array.from({ length: n }, (_, j) => { const a = j / n * TAU; return [Math.cos(a) * r, Math.sin(a) * r]; });
    W.solid(c, V, { pts, deep: h * 1.02, axis: 'y', at: [at[0], at[1] + y, at[2]], color: FX.mixHex('#35A6E8', IND, k), fog: 0, flat: 1 });
    // land: patches on the slice's rim, turning
    for (let j = 0; j < n; j++) { const a = j / n * TAU, l = Math.sin(a * 2 + y * 1.3 + 1) + Math.sin(a * 3 - y * 2.1) * .8 + Math.cos(y * 2.6 + a) * .5; if (l < .75) continue; const A = a + spin, B = A + TAU / n * 1.04, z = Math.sin(A + .07); if (z < .02) continue; const u = r * 1.004, q = [[A, h / 2], [B, h / 2], [B, -h / 2], [A, -h / 2]].map(([g, d]) => V(at[0] + Math.cos(g) * u, at[1] + y + d, at[2] + Math.sin(g) * u)); W.path(c, q); c.fillStyle = FX.mixHex(FX.shade('#4ADE9C', -.35 + z * .35 - Math.cos(A) * .15), FX.shade(PINK, -.3 + z * .3), k); c.fill(); } } };
scene('sorry', (t, c, f, at) => { const V = cam(t, { dist: 9.9 }, { dist: 9.4 }, 6), j = at('jokingly') - .1, e = at('for turning') - .15, z = at('on earth') + .5, k = W.ease('inOutSine', seg(t, e, z)); shop(c, V, { all: 1 * k, tint: IND }); W.podium(c, V, 1.5);
  W.solid(c, V, { pts: W.ring(.5, 24), deep: .4, axis: 'y', at: [0, .65, 0], color: STEEL, fog: 0 }); const top = .82 + 3; const tip = W.ease('inOutCubic', seg(t, e - .5, e)), pour = seg(t, e - .1, e + .15) * (1 - seg(t, z - .1, z + .3));
  globe(c, V, [0, 2.3, 0], 1.5, k, -t * .35);
  if (pour > 0) { const p = V(.0, 5.0, .1), q = V(0, 3.72, .1), w = p[3] * .15 * pour; c.fillStyle = FX.lin(c, p[0] - w, 0, p[0] + w, 0, IND, PINK, IND); c.beginPath(); c.moveTo(p[0] - w * .8, p[1]); c.lineTo(p[0] + w * .8, p[1]); c.lineTo(q[0] + w * 1.5, q[1] + 8); c.lineTo(q[0] - w * 1.5, q[1] + 8); c.fill(); }
  tin(c, V, [1.02 - tip * .0, 4.35 + tip * .25, .1], .95, IND, { rz: tip * 1.95 });
  W.label('Adam Wathan', V(-1.35, 4.75, .2), W.pop(t, at('adam') - .1, j), 1.1); W.label('"Sorry" (a joke)', V(-1.6, 4.75, .2), W.pop(t, j, e + .3), 1.05, 'gold'); });

scene('learn', (t, c, f, at) => { const V = cam(t, { dist: 10.3, y: 2.35 }, { dist: 9.7, y: 2.35 }, 7), a = at('if you') - .1, b = at('it leans') - .1; shop(c, V); const H = [3, 2, 9, 4, 2], K = ['#FFB23E', '#4ADE9C', IND, '#35C6E8', '#FF7A6B'], X = i => (i - 2) * 1.18, step = (a - .4) / 9;
  W.box(c, V, 0, 0, 0, 6.2, .3, 1.5, 'steel', { fog: 0 });
  H.forEach((n, i) => { for (let j = 0; j < n; j++) { const s = .1 + j * step * .95 + i * .06, k = seg(t, s, s + .35); if (k <= 0) continue; const lit = i === 2 ? seg(t, b + .5, b + .8) : 0; W.box(c, V, X(i), .3 + j * .36 + (1 - W.ease('inQuad', k)) * 4, 0, 1, .33, 1, K[i], { fog: 0, glow: lit ? 1 : 0, decal: (c, P) => { W.quad(c, P, -.4, .06, .8, .05, FX.rgba(PAPER, .75)); W.quad(c, P, -.4, -.08, .5, .05, FX.rgba(PAPER, .5)); } }); } });
  // the ask, a ball that rolls to the tallest pile
  const q = pop(t, a, .4); if (q > 0) { const go = W.ease('inOutCubic', seg(t, b, b + .75)), x = lerp(-2.36, 0, go), base = lerp(.3 + 3 * .36, .3 + 9 * .36, go), y = base + .42 + Math.sin(go * Math.PI) * 1.0 + (1 - q) * 2; W.solid(c, V, { pts: W.ring(.36, 26), deep: .6, at: [x, y, .1], rz: -go * TAU, color: 'second', glow: 1, fog: 0, decal: (c, P) => W.text(c, P, 'AI', 0, 0, .34, 'ground') }); if (go >= 1) { const p = V(0, y, .2); W.light(c, p[0], p[1], p[3] * 1.6, PINK, .6); } }
  W.label('Web pages (example)', V(0, -.45, .8), 1, .95, 'dark'); W.label('"Make me a website"', V(0, 4.85, .2), W.pop(t, a, b + .3), 1.1); W.label('The most common look', V(0, 4.85, .2), W.pop(t, b + .75), 1.15, 'gold'); });

scene('stamp', (t, c, f, at) => { const V = cam(t, { dist: 9.9 }, { dist: 9.4 }, 7), g = at('with no') - .1, a = at('inter font') - .1, b = at('a purple') + .15; shop(c, V, { tint: t > b ? IND : 'main' });
  W.box(c, V, 0, 0, 0, 7.4, .5, 1.5, 'steel', { fog: 0 }); for (let i = 0; i < 12; i++) { const x = ((i * .7 - Math.min(t, g) * 1.1) % 8.4 + 8.4) % 8.4 - 4.2; W.box(c, V, x, .5, 0, .1, .05, 1.45, '#33469E', { fog: 0 }); }
  const x = lerp(-4.6, 0, W.ease('outCubic', seg(t, .1, 1.4))), done = seg(t, b, b + .1), ink = seg(t, a, a + .1); const down = Math.max(beat(t, a, .15), beat(t, b, .2));
  site(c, V, [x, .55, 0], 1.12, { blank: done < .5, shade: 0 }); if (ink > 0 && done < .5) { const p = V(x, 3.15, .12); W.label('Inter', p, 1, 1.35, 'ink'); }
  if (done > 0) { const p = V(0, 2.2, .3); W.light(c, p[0], p[1], p[3] * 2.4, PINK, .8 * (1 - seg(t, b, b + .7)) + .2); W.crumbs(c, V, [0, 3.4, .5], seg(t, b, b + .8), PINK); }
  // the stamp head comes from above
  const y = 4.2 + .95 * (1 - down) - 0; W.box(c, V, 0, y + .55, .2, .5, 4, .5, STEEL, { fog: 0 }); W.box(c, V, 0, y, .2, 2.7, .6, 1, IND, { fog: 0, glow: 1, decal: (c, P) => W.text(c, P, 'DEFAULT', 0, 0, .34, 'second') });
  W.label('No guidance', V(0, -.45, .8), W.pop(t, g, b), 1.15); W.label('Almost always', V(0, -.45, .8), W.pop(t, b + .2), 1.2, 'gold'); });

const NEW = { a: '#FFB23E', b: '#FF7A6B' };
scene('fix', (t, c, f, at) => { const V = cam(t, { dist: 9.9 }, { dist: 9.4 }, 6), n = at('make it') - .1, a = at('a colour') - .1, b = at('a font') - .1, d = at('a site') - .1; shop(c, V, { all: 1 - seg(t, a, d + .4) }); W.podium(c, V, 2); const k = W.ease('inOutCubic', seg(t, a + .25, a + .6)), F = t > b + .3, S = t > d + .3, w = Math.sin(seg(t, d + .25, d + .7) * Math.PI);
  site(c, V, [0, .5, 0], 1.25, { a: FX.mixHex(IND, NEW.a, k), b: FX.mixHex(PINK, NEW.b, k), font: F ? 'Georgia, "Liberation Serif", "DejaVu Serif", serif' : 'Sora', head: S ? "Ana's" : F ? "Ana's Bakery" : 'Build faster', split: S, bg: S ? '#FFF1DC' : PAPER, ry: Math.sin(t) * .12 + w * .5, shade: 0 });
  const fly = (s, y, side) => { const q = seg(t, s, s + .5); return q <= 0 || q >= 1 ? null : [side * 2.6 * (1 - W.ease('inCubic', q)), lerp(y, 2.6, q), 1.2]; };
  { const p = fly(a, 3.8, -1); if (p) tin(c, V, p, .9, NEW.a, { rz: seg(t, a, a + .5) * 1.2 }); } { const p = fly(b, 3.8, 1); if (p) W.slab(c, V, 'Aa', p, { h: 1, color: 'second' }); } { const p = fly(d, 3.8, -1); if (p) site(c, V, p, .42, { ...NEW, split: 1, bg: '#FFF1DC', shade: 0 }); }
  W.label('"Make it look nice"', V(0, 4.85, .2), W.pop(t, n, a - .05), 1.1, 'bad'); W.label('A colour', V(-2.05, .3, 1.6), W.pop(t, a), .95, 'gold'); W.label('A font', V(0, .3, 1.6), W.pop(t, b), .95); W.label('A site', V(1.95, .3, 1.6), W.pop(t, d), .95, 'good'); });

scene('no', (t, c, f, at) => { const V = cam(t, { dist: 9.9 }, { dist: 9.3 }, 7), a = at("anthropic's") - .1, b = at('no purple') - .1; shop(c, V, {}); W.podium(c, V, 1.7); const sq = W.ease('outBack', seg(t, b, b + .3));
  // the purple tin gets a lid on it and is pushed flat, while other sites light up behind
  [[-2.1, '#4ADE9C', '#35C6E8'], [2.1, '#FFB23E', '#FF7A6B']].forEach(([x, u, v], i) => { const k = pop(t, b + .35 + i * .2, .5); if (k > 0) site(c, V, [x, .1, .2], .95 * k, { a: u, b: v, split: i, ry: -x * .1, head: i ? 'Hello' : 'Fresh' }); });
  const lid = W.ease('inQuad', seg(t, a, a + .6)), y = .5, shake = lid >= 1 && t < b ? Math.sin(t * 22) * Math.max(0, Math.sin((t - a) * 3.4)) : 0; tin(c, V, [0, y, .2], 1.75 - .0 * sq, FX.mixHex(IND, COL.steel, sq * .55)); W.solid(c, V, { pts: W.ring(.56, 28), deep: .16, axis: 'y', at: [0, y + 1.9 + (1 - lid) * 2.6 + Math.abs(shake) * .14, .2], scale: 1.75, color: STEEL, cap: '#D5DDFA', fog: 0, rz: (1 - lid) * .3 + shake * .05 });
  if (sq > 0) { const p = V(0, y + .92, 1.1), r = p[3] * .78 * sq; c.save(); c.lineCap = 'round'; c.strokeStyle = COL.bad; c.lineWidth = p[3] * .17; c.beginPath(); c.arc(p[0], p[1], r, 0, TAU); c.moveTo(p[0] - r * .7, p[1] - r * .7); c.lineTo(p[0] + r * .7, p[1] + r * .7); c.stroke(); c.restore(); }
  W.label("Say what you don't want", V(0, 4.75, .2), W.pop(t, .3, a), 1.1); W.label("Anthropic's guide for Claude", V(0, 4.75, .2), W.pop(t, a + .2, b), 1.05, 'dark'); W.label('No purple gradients', V(0, 4.75, .2), W.pop(t, b), 1.25, 'bad'); });

scene('end', (t, c) => W.endCard(t, 'We build apps with care.', () => { const V = cam(t, { dist: 9.8 }, { dist: 9.8 }); shop(c, V, {}); site(c, V, [-2, 0, 0], 1, { a: '#4ADE9C', b: '#35C6E8', ry: .2 }); site(c, V, [2, 0, 0], 1, { ...NEW, split: 1, ry: -.2 }); }));
