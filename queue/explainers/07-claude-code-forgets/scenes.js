// Why Claude Code forgets: a glass tank that fills with the session, and a press that squeezes it.
const cam = (t, a, b, T = 5) => W.view({ hy: .41, ...W.shot([[0, { x: 0, y: 2.4, z: 0, pitch: .1, dist: 10, ...a }], [T, { x: 0, y: 2.4, z: 0, pitch: .1, dist: 9.5, ...b }]], t) });
const pop = (t, a, d = .45) => t <= a ? 0 : W.ease('outBack', seg(t, a, a + d));
const RULE = "Don't touch the database", ROWS = [[RULE, 'accent'], ['Login.tsx', 'second'], ['npm test', 'main'], ['Its reply', 'good'], ['schema.sql', 'second'], ['npm run build', 'main'], ['Its reply', 'good']];
const TW = 4.3, TD = 1.5, TH = 4.05, RH = .52, FLOOR = .42;
// a block with words, sized for the tank
const block = (c, V, s, col, x, y, z, h = RH, o = {}) => W.solid(c, V, { pts: W.rrect(o.w || TW - .3, h * .93, Math.min(.1, h * .3)), deep: o.deep || TD - .35, at: [x, y + h / 2, z], color: col, glow: 1, fog: 0, rz: o.rz, ry: o.ry, alpha: o.alpha, scale: o.scale, decal: (c, P) => { const a = o.ink ?? 1; if (s && a > .02) { c.save(); c.globalAlpha *= a; W.text(c, P, s, 0, 0, o.size || h * .52, W.col(col) === COL.main ? 'second' : 'ground'); c.restore(); } } });
const pane = (c, V, z, a) => { W.path(c, [V(-TW / 2, FLOOR, z), V(TW / 2, FLOOR, z), V(TW / 2, FLOOR + TH, z), V(-TW / 2, FLOOR + TH, z)]); c.fillStyle = FX.rgba(COL.second, a); c.fill(); };
const post = (c, V, x, z) => W.box(c, V, x, FLOOR, z, .1, TH, .1, '#8E9CDB', { fog: 0 });
// the tank; inside(c) draws what is in it; press is the height of the plate's underside
const tank = (c, V, inside, press, o = {}) => {
  W.shade(c, V, 0, .2, 6, 3.4, .8); W.box(c, V, 0, 0, 0, TW + .5, FLOOR, TD + .5, '#7584CF', { fog: 0 });
  pane(c, V, -TD / 2, .1); for (const s of [-1, 1]) post(c, V, s * TW / 2, -TD / 2);
  inside();
  if (press != null) { W.box(c, V, 0, press + .26, 0, .5, 7, .5, '#AEBBEE', { fog: 0 }); W.box(c, V, 0, press, 0, TW - .16, .3, TD - .12, 'steel', { fog: 0, decal: (c, P) => { for (let i = -6; i <= 6; i++) W.poly(c, P, [[-.1, -.15], [.02, -.15], [.1, .15], [-.02, .15]], i * .33, 0, COL.accent); } }); }
  pane(c, V, TD / 2, .05); for (const s of [-1, 1]) post(c, V, s * TW / 2, TD / 2);
  const p = V(-TW / 2 + .25, FLOOR + TH - .2, TD / 2), q = V(-TW / 2 + .25, FLOOR + .8, TD / 2); c.save(); c.strokeStyle = 'rgba(255,255,255,.22)'; c.lineWidth = 10; c.lineCap = 'round'; c.beginPath(); c.moveTo(p[0], p[1]); c.lineTo(q[0], q[1]); c.stroke(); c.restore();
  if (o.name) { const b = V(0, FLOOR / 2, TD / 2 + .3); W.label('Context window', b, o.name, .95, 'dark'); } };
const drum = (c, V, x, z, s, hurt) => { W.shade(c, V, x, z, 3 * s, 2.4 * s, .7); for (let i = 0; i < 3; i++) { W.solid(c, V, { pts: W.ring(1.15 * s, 34), deep: .48 * s, axis: 'y', at: [x, (.26 + i * .56) * s, z], color: hurt ? FX.mixHex('#AEBBEE', COL.bad, hurt) : '#AEBBEE', cap: hurt ? FX.mixHex('#D5DDFA', COL.bad, hurt * .7) : '#D5DDFA', fog: 0 }); if (i < 2) W.solid(c, V, { pts: W.ring(1.06 * s, 34), deep: .09 * s, axis: 'y', at: [x, (.54 + i * .56) * s, z], color: 'stage', glow: 1, fog: 0 }); } };

scene('ask', (t, c, f, at) => { const V = cam(t, { y: 2.3 }, { y: 2.3, dist: 9.4 }); W.hall(c, V); const a = at('an hour') - .1, b = at('it breaks') - .1, w = at('forget') - .2, k = W.ease('inQuad', seg(t, b, b + .35)), hit = seg(t, b + .35, b + .5), sh = hit > 0 ? Math.sin(t * 55) * .07 * (1 - seg(t, b + .35, b + 1)) : 0;
  drum(c, V, sh, 0, 1.05, hit); W.label('Database', V(0, .45, 1.4), 1 - hit, 1, 'dark');
  const r = seg(t, w, w + .5); block(c, V, RULE, 'accent', 0, 3.3 + Math.sin(t * 1.5) * .06 * (1 - r), .3, .8, { w: 5.3, deep: .25, size: .37, alpha: 1 - r * .75, scale: Math.max(.01, pop(t, -.2)) });
  if (k > 0) block(c, V, 'DELETE FROM users', 'bad', sh, 1.78 + (1 - k) * 5, .5, .72, { w: 4.4, deep: 1, size: .38, rz: -.05 * hit }); W.crumbs(c, V, [0, 1.9, 1], seg(t, b + .33, b + 1.3), 'bad', 3);
  const h = W.pop(t, a, b + .1); if (h > 0) { const p = V(2.15, 1.7, 1); W.label('1 hour later', V(0, 2.75, 1), h, 1.1); } W.label('Forgotten?', V(0, 3.7, .7), r, 1.15, 'dark'); W.title(['Why does Claude', 'Code forget?'], 1, 205); });

scene('space', (t, c, f, at) => { const V = cam(t, { dist: 10.6 }, { dist: 9.7 }); W.hall(c, V); const a = at('limited') - .2, b = at('context window') - .1, k = W.ease('outCubic', seg(t, 0, .7));
  c.save(); tank(c, V, () => { const n = 5; for (let i = 0; i < n; i++) { const s = .5 + i * .32, q = seg(t, s, s + .45); if (q > 0) W.solid(c, V, { pts: W.rrect(.5, .5, .08), deep: .5, at: [(i - 2) * .75, FLOOR + .27 + (1 - W.ease('inQuad', q)) * 5, Math.sin(i * 2) * .2], ry: i + (1 - q) * 3, color: ['main', 'second', 'accent', 'good', 'main'][i], glow: 1, fog: 0 }); } }, null); c.restore();
  // the walls light up: this is all the room there is
  const g = W.pop(t, a), P = [V(-TW / 2, FLOOR, TD / 2), V(TW / 2, FLOOR, TD / 2), V(TW / 2, FLOOR + TH, TD / 2), V(-TW / 2, FLOOR + TH, TD / 2)]; if (g > 0) { c.save(); c.globalAlpha = g * (.65 + .35 * Math.sin((t - a) * 5)); c.strokeStyle = COL.accent; c.lineWidth = 9; c.lineJoin = 'round'; W.path(c, P); c.stroke(); c.restore(); }
  W.label('Limited space', V(0, 2.7, TD / 2), W.pop(t, a + .1, b), 1.15, 'gold'); W.label('Context window', V(0, 2.7, TD / 2), W.pop(t, b + .05), 1.35); });

const full = (c, V, y0, i, s, o) => block(c, V, ROWS[i][0], ROWS[i][1], 0, y0, 0, RH * s, o);
scene('fill', (t, c, f, at, dur) => { const V = cam(t, {}, { dist: 9.4 }); W.hall(c, V); const r = at('your rule') - .05, T = [r, at('files') - .15, at('commands') - .15, at('replies') - .15]; T.push(T[3] + .4, T[3] + .75, T[3] + 1.1);
  tank(c, V, () => ROWS.forEach((q, i) => { const k = seg(t, T[i], T[i] + .4); if (k > 0) full(c, V, FLOOR + .02 + i * RH + (1 - W.ease('inQuad', k)) * 5, i, 1); }), null, { name: 1 });
  W.label('Your rule', V(0, FLOOR + 1.25, .9), W.pop(t, r + .4, T[1] + .1), 1.05, 'gold'); W.label('Nearly full', V(0, 4.95, 0), W.pop(t, T[6] + .4), 1.15, 'bad'); });

const TOP = FLOOR + .02 + 7 * RH, SMALL = .17;
scene('press', (t, c, f, at) => { const V = cam(t, { dist: 9.4 }, { dist: 9.2 }); W.hall(c, V); const a = at('squeezes') - .35, b = at('short summary') - .1, d = W.ease('inOutCubic', seg(t, .1, a)), k = W.ease('inOutQuart', seg(t, a, a + .9)), up = W.ease('inOutCubic', seg(t, b + .2, b + 1)), s = lerp(1, SMALL, k), sh = k > 0 && k < 1 ? Math.sin(t * 60) * .02 : 0, h = 7 * RH * s;
  tank(c, V, () => { if (t < b) ROWS.forEach((q, i) => full(c, V, FLOOR + .02 + i * RH * s + sh, i, s, { ink: 1 - k * 1.6 })); else block(c, V, 'Summary', 'second', 0, FLOOR + .02, 0, h + .12 * Math.sin(seg(t, b, b + .4) * Math.PI), { size: .36 }); }, k > 0 ? lerp(FLOOR + .02 + h, 5.2, up) : lerp(6.4, TOP + .02, d), { name: 1 });
  W.crumbs(c, V, [0, FLOOR + 1, .9], seg(t, a + .75, a + 1.7), 'second', 3.6); W.label('Squeezed', V(0, 2.9, .9), W.pop(t, a + .7, b + .1), 1.1, 'gold'); W.label('Room to work again', V(0, 2.6, .9), W.pop(t, b + .5), 1.1, 'good'); });

scene('lost', (t, c, f, at) => { const V = cam(t, { y: 2.2, dist: 9.6 }, { y: 2.2, dist: 9.1 }, 7); W.hall(c, V); const a = at('your requests') - .1, b = at('key bits') - .1, d = at('detailed') - .1, l = at('get lost') - .1, g = seg(t, l, l + .7);
  // the summary, as a sheet standing up
  const rise = W.ease('outBack', seg(t, 0, .6)), y = 2.35 - (1 - rise) * 1.2; W.shade(c, V, 0, 0, 5.4, 2, .7); W.box(c, V, 0, 0, -.1, 3.4, .32, 1.3, '#8E9CDB', { fog: 0 }); W.solid(c, V, { pts: W.rrect(5, 4, .22), deep: .22, at: [0, y, 0], rx: (1 - rise) * -.9, color: 'second', fog: 0, decal: (c, P) => { W.text(c, P, 'Summary', 0, 1.55, .42, 'ground'); W.poly(c, P, W.rrect(4.4, .04, .02), 0, 1.16, FX.rgba(COL.ground, .3)); } });
  [['Your requests', a, 'main'], ['Key code', b, 'good']].forEach(([s, w, col], i) => { const k = seg(t, w, w + .4); if (k > 0) block(c, V, s, col, 0, 2.55 - i * .95 + (1 - W.ease('outCubic', k)) * .3, .3 + (1 - k) * 2.5, .78, { w: 4.2, deep: .22, size: .4, alpha: k }); });
  const k = seg(t, d, d + .4); if (k > 0 && g < 1) block(c, V, RULE, 'accent', 0, .62 - g * g * 1.4, .35 + (1 - W.ease('outCubic', k)) * 2.5 + g * 1.4, .78, { w: 4.7, deep: .22, size: .33, alpha: k * (1 - g), rz: -g * .35 }); W.crumbs(c, V, [0, 1.3, .8], seg(t, l, l + .9), 'accent', 4);
  if (g > .5) { c.save(); c.globalAlpha = seg(g, .5, 1); c.setLineDash([22, 16]); c.strokeStyle = COL.bad; c.lineWidth = 7; W.path(c, [[-2.1, .64], [2.1, .64], [2.1, 1.38], [-2.1, 1.38]].map(p => V(p[0], p[1], .15))); c.stroke(); c.restore(); W.label('Your early rule', V(0, 1.01, .15), seg(g, .6, 1), 1, 'bad'); } });

// the file: a sheet that stands beside the tank and hands its rule back
const sheet = (c, V, y, k) => W.solid(c, V, { pts: W.rrect(4.7, 1.45, .16), deep: .2, at: [0, y, .2], color: 'second', glow: 1, fog: 0, scale: Math.max(.01, k), decal: (c, P) => { W.poly(c, P, W.rrect(4.7, .56, .16), 0, .445, COL.main); W.text(c, P, 'CLAUDE.md', 0, .445, .34, 'second'); W.text(c, P, RULE, 0, -.27, .32, 'ground'); } });
scene('file', (t, c, f, at) => { const V = cam(t, { y: 2.75, dist: 10.4 }, { y: 2.75, dist: 10 }, 7); W.hall(c, V); const p = at('put the') - .1, q = at('after a') - .1, l = at('loaded again') - .1, k = W.ease('inOutCubic', seg(t, q, q + .7)), s = lerp(.55, SMALL, k), y1 = FLOOR + .02 + 7 * RH * s, d = W.ease('inQuad', seg(t, l, l + .5)), up = W.ease('inOutCubic', seg(t, q + .75, l));
  tank(c, V, () => { if (k < 1) for (let i = 1; i < 7; i++) full(c, V, FLOOR + .02 + (i - 1) * RH * s * 7 / 6, i, s * 7 / 6, { ink: 1 - k * 2 }); else block(c, V, 'Summary', 'second', 0, FLOOR + .02, 0, y1 - FLOOR - .02, { size: .34 }); if (t > l) block(c, V, RULE, 'accent', 0, lerp(4.4, y1, d), 0, .62, { size: .29 }); }, t > q - .5 && up < 1 ? (k > 0 ? lerp(y1, 5.2, up) : lerp(5.2, y1, W.ease('inOutCubic', seg(t, q - .5, q)))) : null, { name: 1 });
  sheet(c, V, 5.05 + Math.sin(t * 1.6) * .04, pop(t, p)); if (d >= 1) { const g = V(0, y1 + .3, .8); W.light(c, g[0], g[1], g[3] * 2.4, 'accent', .4 * (1 - seg(t, l + .5, l + 1.3)) + .12); } W.label('Loaded again', V(0, 2.75, .8), W.pop(t, l + .5), 1.15, 'gold'); });

scene('slip', (t, c, f, at) => { const V = cam(t, { y: 2.2, dist: 9.8 }, { y: 2.2, dist: 9.2 }, 4); W.hall(c, V); const a = at('slip') - .1, b = at('now the') - .1, e = at('in front') - .1, k = W.ease('outCubic', seg(t, .1, a + .3)), stop = pop(t, e - .05), w = pop(t, b);
  drum(c, V, 0, -.6, 1, 0); W.label('Database', V(0, .4, .7), 1, .95, 'dark'); const back = W.ease('outCubic', seg(t, e + .05, e + .7));
  block(c, V, 'DELETE FROM users', 'bad', 0, 2.1 + (1 - k) * 3 + (1 - seg(t, b, b + .3)) * Math.sin(t * 6) * .07 + back * 1.35, .3, .7, { w: 4.3, deep: .5, size: .37, alpha: 1 - back * .55, rz: Math.sin(t * 5) * .03 * (1 - back) });
  if (w > 0) block(c, V, RULE, 'accent', 0, lerp(6.2, 1.95, Math.min(1.05, w)), 1.2, .92, { w: 5.2, deep: .3, size: .36 }); if (stop > 0) { const p = V(0, 2.4, 1.4); W.light(c, p[0], p[1], p[3] * 3, 'accent', .35); }
  W.label('Not a guarantee', V(0, 4.75, .3), W.pop(t, a, b + .1), 1.15, 'bad'); W.label('Rule in view', V(0, 4.75, .3), W.pop(t, e), 1.2, 'gold'); });

scene('keep', (t, c, f, at) => { const V = cam(t, { y: 2.75, dist: 10.4 }, { y: 2.75, dist: 9.9 }, 5); W.hall(c, V); const a = at('yourself') - .3, b = at('say what') - .1, cmd = 'keep the database rule', n = Math.floor(cmd.length * seg(t, b, b + 1)), go = a + .1, k = W.ease('inOutCubic', seg(t, b + .9, b + 1.6)), s = lerp(1, SMALL, k) * .82, y1 = FLOOR + .02 + 7 * RH * s, dn = W.ease('inOutCubic', seg(t, go, b + .85));
  tank(c, V, () => { if (k < 1) ROWS.forEach((q, i) => full(c, V, FLOOR + .02 + i * RH * s, i, s, { ink: 1 - k * 2 })); else { block(c, V, 'Summary', 'second', 0, FLOOR + .02, 0, .52, { size: .32 }); block(c, V, RULE, 'accent', 0, FLOOR + .56, 0, .56, { size: .29 }); } }, k >= 1 ? lerp(FLOOR + 1.14, 3.2, W.ease('inOutCubic', seg(t, b + 1.6, b + 2.2))) : lerp(4.35, y1, k > 0 ? 1 : dn), { name: 1 });
  W.solid(c, V, { pts: W.rrect(5.5, 1.35, .16), deep: .2, at: [0, 5.25, .4], color: '#0A1036', cap: '#0D1547', glow: 1, fog: 0, scale: Math.max(.01, pop(t, .05)), decal: (c, P) => { W.text(c, P, '/compact'.slice(0, Math.ceil(8 * seg(t, .4, at('start')))) + (t < b && t % .6 < .35 ? '_' : ''), -2.45, .3, .4, 'accent', { align: 'left' }); W.text(c, P, cmd.slice(0, n) + (t >= b && t % .6 < .35 ? '_' : ''), -2.45, -.27, .36, 'second', { align: 'left' }); } });
  W.label('Kept', V(0, 2.2, .9), W.pop(t, b + 1.7), 1.2, 'good'); });
scene('end', (t, c) => W.endCard(t, 'How AI really works.', () => { const V = cam(t, { y: 2.6, dist: 9.6 }, { y: 2.6, dist: 9.6 }); W.hall(c, V); tank(c, V, () => {}, null); }));
