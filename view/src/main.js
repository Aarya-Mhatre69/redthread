import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { buildCloth } from './cloth.js';

const $ = id => document.getElementById(id);
const data = JSON.parse($('data').textContent);
const major = data.findings.filter(f => f.kind !== 'added'), calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e; };
const count = (n, one, many = one + 's') => `${n} ${n === 1 ? one : many}`;
const short = key => key.split('::')[1].replace(/\.<locals>/g, '') + '()';

const places = f => [[f.tests.length - (f.fixtures || 0), 'test'], [f.fixtures || 0, 'shared fixture']].filter(p => p[0]).map(p => count(...p)).join(' and ');
const says = f => {
  const n = places(f), t = f.tests[0], most = f.tests.length > 1 ? 'up to ' : '';
  return { gone: `No longer runs in ${n}`, new: `Now also runs in ${n}`, added: `New function, used by ${n}`,
    more: `Was ${count(t.before, 'call')}, now ${most}${t.after}, in ${n}`, fewer: `Was ${count(t.before, 'call')}, now ${t.after}, in ${n}` }[f.kind];
};

// Words
const allPass = data.passed === data.total;
$('title').append(el('span', { textContent: allPass ? `${count(data.total, 'test')} pass${data.total === 1 ? 'es' : ''}.` : `${data.passed} of ${data.total} tests pass.` }),
  el('span', { className: major.length ? 'red' : '', textContent: major.length ? `${count(major.length, 'behaviour')} changed.` : 'The same functions ran.' }));
const kinds = new Set(major.map(f => f.kind));
$('legend').append(el('span', { textContent: 'Each thread is a test, woven through the functions it calls.' }),
  el('span', { textContent: [kinds.has('gone') && 'Tear: a function stopped running.', kinds.has('more') && 'Coil: it runs more often.'].filter(Boolean).join(' ') }));
const removed = data.testsRemoved.length;
if (removed) $('legend').append(el('span', { className: 'warn', textContent: `${count(removed, 'test')} from the old version ${removed === 1 ? 'is' : 'are'} gone.` }));
const skipped = new Set([...data.broken.before, ...data.broken.after]).size;
if (skipped) $('legend').append(el('span', { className: 'warn', textContent: `${count(skipped, 'test file')} could not be loaded, so ${skipped === 1 ? 'it was' : 'they were'} skipped.` }));
if (!major.length && data.same.length + data.outside.length) $('legend').append(el('span', { className: 'warn', textContent: 'Some were edited, so what they return may differ.' }));

// Scene
const GROUND = '#e9e3d6';
const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap; renderer.shadowMap.autoUpdate = false;
renderer.toneMapping = THREE.NeutralToneMapping; renderer.toneMappingExposure = .9;
document.body.prepend(renderer.domElement);
const canvas = renderer.domElement;
canvas.setAttribute('role', 'img');
canvas.setAttribute('aria-label', `Woven cloth of ${data.rows.length} tests and ${data.cols.length} functions. The changes are listed in the buttons that follow.`);
const scene = new THREE.Scene(); scene.background = new THREE.Color(GROUND);
const cloth = buildCloth(data); scene.add(cloth.mesh);
scene.add(new THREE.HemisphereLight('#ffffff', '#dcc7a2', 2.1));
const size = Math.max(cloth.W, cloth.D), sun = new THREE.DirectionalLight('#fff3df', 3.3);
sun.position.set(-size * .55, size * .48, -size * .3); sun.castShadow = true;
Object.assign(sun.shadow.camera, { left: -size * .8, right: size * .8, top: size * .7, bottom: -size * .7, near: .1, far: size * 3 });
sun.shadow.mapSize.set(4096, 4096); sun.shadow.normalBias = .02; sun.shadow.radius = 3; scene.add(sun);
const floor = new THREE.Mesh(new THREE.PlaneGeometry(400, 400), new THREE.ShadowMaterial({ opacity: .4, color: '#3a2a18' }));
floor.rotation.x = -Math.PI / 2; floor.position.y = -.9; floor.receiveShadow = true; scene.add(floor);
// Blocks sunlight that would otherwise speckle the floor under the weave
const shade = new THREE.Mesh(new THREE.PlaneGeometry(cloth.W, cloth.D), new THREE.MeshBasicMaterial({ colorWrite: false, depthWrite: false, side: THREE.DoubleSide }));
shade.rotation.x = -Math.PI / 2; shade.position.y = -.7; shade.castShadow = true; scene.add(shade);

const camera = new THREE.PerspectiveCamera(30, 1, .1, 400), controls = new OrbitControls(camera, canvas);
Object.assign(controls, { enableDamping: true, dampingFactor: .08, maxPolarAngle: 1.42, minDistance: 3, maxDistance: size * 3 });
let dirty = true, W = 0, H = 0, panelOpen = false, shift = 0, flight = null;
controls.addEventListener('change', () => { dirty = true; });
controls.addEventListener('start', () => { flight = null; });

const home = () => {
  const s = Math.max(cloth.W / 24.5, cloth.D / 21, .5) * Math.max(1, Math.min(2.4, 1.95 / (W / H)));
  return { target: new THREE.Vector3(1.1 * s, .1, .6 * s), pos: new THREE.Vector3(-1.4 * s, 12.6 * s, 18.6 * s) };
};
const frame = () => camera.setViewOffset(W, H, -W * .02 + shift, -H * .125, W, H);
function resize() {
  const first = !W; W = innerWidth; H = innerHeight;
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2)); renderer.setSize(W, H); camera.aspect = W / H; frame();
  if (first) { const h = home(); camera.position.copy(h.pos); controls.target.copy(h.target); controls.update(); }
  dirty = true;
}
addEventListener('resize', resize); resize();

const ease = t => t < .5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2;
function fly(target, pos, toShift) {
  flight = { t0: performance.now(), ms: calm ? 1 : 900, a: controls.target.clone(), b: target, c: camera.position.clone(), d: pos, s0: shift, s1: toShift };
}

// Before and after
let T = 0, pull = null;
function setT(v) {
  T = v; cloth.mesh.morphTargetInfluences[0] = v; renderer.shadowMap.needsUpdate = true; dirty = true;
  $('t').value = Math.round(v * 1000); $('b0').ariaPressed = String(v < .02); $('b1').ariaPressed = String(v > .98);
}
const go = to => { if (calm) return setT(to); pull = { from: T, to, t0: performance.now(), ms: 1300 }; };
$('t').addEventListener('input', e => { pull = null; clearTimeout(opening); setT(e.target.value / 1000); });
$('b0').onclick = () => { clearTimeout(opening); go(0); }; $('b1').onclick = () => { clearTimeout(opening); go(1); };
cloth.mesh.updateMorphTargets(); setT(0);
const opening = setTimeout(() => go(1), calm ? 0 : 1100);

// Labels
const rope = cloth.loose[0], ropes = data.untested.length;
if (rope) cloth.anchors.splice(Math.min(cloth.anchors.length, 4), 0, { x: rope.x, z: rope.z0 + (rope.z1 - rope.z0) * .35, y: -.5, flat: true, side: 'rope' });
const NS = 'http://www.w3.org/2000/svg';
const tags = cloth.anchors.slice(0, 5).filter((a, i) => i < 4 || a.side === 'rope').map(a => {
  const f = data.findings[a.id], isRope = a.side === 'rope';
  const b = el('button', { className: 'tag', onclick: () => isRope ? openAll(b) : openFinding(a.id, b) },
    el('code', { textContent: isRope ? (ropes === 1 ? short(rope.fn) : `${ropes} functions`) : short(f.fn) }), el('span', { textContent: isRope ? 'Edited, but no test runs ' + (ropes === 1 ? 'it' : 'them') : says(f) }));
  const line = document.createElementNS(NS, 'line'), dot = document.createElementNS(NS, 'circle'); dot.setAttribute('r', 4);
  $('lines').append(line, dot); $('tags').append(b);
  return { a, b, line, dot };
});
const v = new THREE.Vector3();
function layLabels() {
  const show = Math.max(0, (T - .55) / .45), placed = [], small = W < 760, right = panelOpen && !small ? W - 500 : W;
  const head = document.querySelector('header').getBoundingClientRect();
  for (const { a, b, line, dot } of tags) {
    v.set(a.x, a.y + (a.flat ? 0 : cloth.wave(a.x, a.z)), a.z).project(camera);
    const x = (v.x + 1) / 2 * W, y = (1 - v.y) / 2 * H, w = b.offsetWidth, h = b.offsetHeight;
    let lx = x + (small ? 20 : a.side === 'tear' ? 190 : 90), ly = a.side === 'tear' ? y + (small ? 60 : 70) : y - h - 45;
    if (lx + w > right - 14) lx = right - 14 - w;
    lx = Math.max(14, lx); ly = Math.max(14, Math.min(H - h - 90, ly));
    if (lx < head.right && ly < head.bottom + 8) ly = head.bottom + 8;
    for (const p of placed) if (lx < p.x + p.w + 10 && lx + w + 10 > p.x && ly < p.y + p.h + 10 && ly + h + 10 > p.y) ly = p.y + p.h + 12;
    if (ly > H - h - 90) ly = Math.max(14, Math.min(...placed.map(p => p.y)) - h - 12);
    placed.push({ x: lx, y: ly, w, h });
    const off = panelOpen && small || x < 0 || x > right || y < 0 || y > H || v.z > 1, o = off ? 0 : a.flat ? 1 : show;
    b.style.transform = `translate(${lx}px,${ly}px)`; b.style.opacity = o; b.style.visibility = o > .01 ? 'visible' : 'hidden';
    const ex = Math.max(lx, Math.min(lx + w, x)), ey = Math.max(ly, Math.min(ly + h, y));
    line.setAttribute('x1', x); line.setAttribute('y1', y); line.setAttribute('x2', ex); line.setAttribute('y2', ey);
    dot.setAttribute('cx', x); dot.setAttribute('cy', y); line.style.opacity = dot.style.opacity = o;
  }
}

// Panel
const panel = $('panel'); let opener = null;
function showPanel(from, ...kids) {
  if (from) opener = from;
  panel.replaceChildren(el('button', { id: 'close', textContent: '×', ariaLabel: 'Close details', onclick: closePanel }), ...kids);
  panel.scrollTop = 0; panel.classList.add('open'); panelOpen = true; document.body.classList.add('reading'); dirty = true; $('close').focus({ preventScroll: true });
  $('more').style.visibility = 'hidden';
}
function closePanel() {
  if (!panelOpen) return;
  panel.classList.remove('open'); panelOpen = false; document.body.classList.remove('reading'); $('more').style.visibility = ''; dirty = true;
  const h = home(); fly(h.target, h.pos, 0); opener?.focus({ preventScroll: true });
}
addEventListener('keydown', e => { if (e.key === 'Escape') closePanel(); });
const where = (fn, line) => `${fn.split('::')[0]}${line ? ':' + line : ''}`;
const code = rows => el('pre', { tabIndex: 0 }, ...rows.map(r => el('div', { className: r[0] === '-' ? 'del' : r[0] === '+' ? 'add' : '', textContent: r || ' ' })));
const list = (items, max = 60) => el('ul', {}, ...items.slice(0, max), ...(items.length > max ? [el('li', { textContent: `and ${items.length - max} more` })] : []));

function openFinding(id, from) {
  const f = data.findings[id], a = cloth.anchors.find(x => x.id === id), kids = [el('h2', { textContent: short(f.fn) })];
  kids.push(el('p', { className: 'big', textContent: says(f) + '.' }), el('p', { className: 'where', textContent: where(f.fn, f.line) + (f.deleted ? ' (deleted)' : '') }));
  kids.push(el('h3', { textContent: f.causes.length > 1 ? 'The edits that likely caused it' : 'The edit that likely caused it' }));
  const edit = c => [el('p', { className: 'where', style: 'margin:0 0 6px', textContent: `${short(c.fn)}  ${where(c.fn, c.line)}` }), code(c.diff)];
  if (f.causes.length) {
    kids.push(...edit(f.causes[0]));
    if (f.causes.length > 1) kids.push(el('details', {}, el('summary', { textContent: `Also edited: ${f.causes.slice(1).map(c => short(c.fn)).join(', ')}` }), ...f.causes.slice(1).flatMap(edit)));
  }
  else kids.push(el('p', { textContent: data.outside.length ? `No edited function leads here. These files were edited outside their functions: ${data.outside.slice(0, 5).join(', ')}.` : 'No edited function leads here. Look at changed settings or data.' }));
  if (f.kind === 'more' && f.tests[0].after > 60) kids.push(el('p', { style: 'margin-top:10px', textContent: 'The coil shows 60 loops at most.' }));
  if (f.follows.length) kids.push(el('h3', { textContent: 'Changed along with it' }), list(f.follows.map(x => el('li', { textContent: short(x) }))));
  kids.push(el('h3', { textContent: places(f) + ' affected' }), list(f.tests.map(t => el('li', {}, el('span', { textContent: t.id }), el('b', { textContent: `${t.before} → ${t.after}` })))));
  showPanel(from, ...kids);
  if (a) {
    const s = Math.min(1, size / 24), p = new THREE.Vector3(a.x, a.side === 'coil' ? 1 : 0, a.z), small = W < 760;
    fly(p, p.clone().add(new THREE.Vector3(-2 * s, 8.5 * s, 12 * s).multiplyScalar(small ? 1.5 : 1)), small ? 0 : 250);
  }
  if (T < 1) go(1);
}

function openAll(from) {
  const kids = [el('h2', { textContent: 'Everything that changed', style: 'font-family:var(--ui)' })];
  const link = (i, f) => el('li', {}, el('button', { textContent: `${short(f.fn)}  ${says(f).toLowerCase()}`, onclick: () => openFinding(i) }));
  const items = data.findings.map((f, i) => [i, f]);
  const put = (title, rows, note) => { if (rows.length) kids.push(el('h3', { textContent: title }), ...(note ? [el('p', { textContent: note, style: 'margin-bottom:8px' })] : []), list(rows)); };
  put('Behaviour', items.filter(([, f]) => f.kind !== 'added').map(([i, f]) => link(i, f)));
  put('Tests that now fail', data.newlyFailing.map(t => el('li', { textContent: t })));
  const edits = (title, note, rows) => {
    if (!rows.length) return;
    kids.push(el('h3', { textContent: title }), el('p', { textContent: note, style: 'margin-bottom:10px' }));
    for (const u of rows.slice(0, 20)) kids.push(el('p', { className: 'where', style: 'margin:12px 0 6px', textContent: `${short(u.fn)}  ${where(u.fn, u.line)}${u.was ? `  (was ${short(u.was)})` : ''}` }), code(u.diff));
    if (rows.length > 20) kids.push(el('p', { textContent: `and ${rows.length - 20} more` }));
  };
  edits('Edited, but no test runs it', 'Redthread cannot see what these edits do. They lie beside the cloth as loose yarn.', data.untested);
  edits('Edited, but runs as often as before', 'Redthread counts calls. It does not compare what these functions return, so read these edits yourself.', data.same);
  put('Edited outside functions', data.outside.map(t => el('li', { textContent: t })), 'Constants, settings or class fields changed in these files.');
  put('Test files that could not be loaded', ['before', 'after'].flatMap(s => data.broken[s].map(f => el('li', { textContent: `${f} (${s})` }))));
  put('Tests that no longer exist', data.testsRemoved.map(t => el('li', { textContent: t })));
  put('New functions', items.filter(([, f]) => f.kind === 'added').map(([i, f]) => link(i, f)));
  const notes = [`Before: ${data.labels.before}`, `After: ${data.labels.after}`];
  if (data.rows.length < data.allRows || data.cols.length < data.allCols) notes.push(`The cloth shows ${data.rows.length} of ${data.allRows} tests and ${data.cols.length} of ${data.allCols} functions, chosen around the changes.`);
  if (data.testsAdded) notes.push(`${count(data.testsAdded, 'test')} only in the new version.`);
  if (data.testsEdited) notes.push(`${count(data.testsEdited, 'test function')} edited.`);
  if (data.unrepeatable) notes.push(`${count(data.unrepeatable, 'difference')} ignored because ${data.unrepeatable === 1 ? 'it' : 'they'} did not repeat on a second run.`);
  kids.push(el('h3', { textContent: 'What was compared' }), ...notes.map(n => el('p', { textContent: n })));
  showPanel(from, ...kids);
}
$('more').textContent = major.length > tags.length ? `See all ${major.length} changes` : 'See everything';
$('more').onclick = () => openAll($('more'));

// Pointing at the cloth names the test and the function. Clicking a change opens it.
const ray = new THREE.Raycaster(), plane = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0), hit = new THREE.Vector3(), tip = $('tip');
function pick(e) {
  const m = new THREE.Vector2(e.clientX / W * 2 - 1, 1 - e.clientY / H * 2);
  camera.updateMatrixWorld(); ray.setFromCamera(m, camera); plane.constant = 0;
  let ok = ray.ray.intersectPlane(plane, hit);
  if (ok) { plane.constant = -cloth.wave(hit.x, hit.z); ok = ray.ray.intersectPlane(plane, hit); }
  const u = ok && cloth.loose.find(l => Math.abs(hit.x - l.x) < .35 && hit.z > l.z0 && hit.z < l.z1);
  return { ok, u, id: T > .5 ? cloth.findingAt(ray.ray, ok ? hit : null) : undefined };
}
let down = null;
canvas.addEventListener('pointerdown', e => { down = [e.clientX, e.clientY]; });
canvas.addEventListener('click', e => {
  if (down && Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 5) return; // that was a drag
  const { u, id } = pick(e);
  if (id !== undefined) openFinding(id); else if (u) openAll();
  tip.style.opacity = 0;
});
canvas.addEventListener('pointermove', e => {
  if (e.buttons) { tip.style.opacity = 0; return; }
  const { ok, u, id } = pick(e), kids = [];
  canvas.style.cursor = id !== undefined || u ? 'pointer' : '';
  if (id !== undefined) kids.push(el('code', { textContent: short(data.findings[id].fn) }), ' ' + says(data.findings[id]).toLowerCase(), el('i', { textContent: 'Click to see the edit' }));
  else if (ok) {
    const i = Math.round((hit.x - cloth.X0) / cloth.DX), j = Math.round((hit.z - cloth.Z0) / cloth.DZ);
    if (i >= 0 && j >= 0 && i < cloth.NC && j < cloth.NR) {
      const c = cloth.calls[j].get(i), n = c ? c[T > .5 ? 1 : 0] : 0;
      kids.push(el('code', { textContent: short(data.cols[i]) }), n ? ` runs ${n === 1 ? 'once' : n + ' times'} in` : c && c[0] ? ' no longer runs in' : ' is not used by', el('i', { textContent: data.rows[j].split('::').slice(1).join(' ') }));
    } else if (u) kids.push(el('code', { textContent: short(u.fn) }), ' was edited, but no test runs it');
  }
  tip.replaceChildren(...kids); tip.style.opacity = kids.length ? 1 : 0;
  const r = tip.getBoundingClientRect();
  tip.style.transform = `translate(${Math.min(e.clientX + 16, W - r.width - 10)}px,${Math.min(e.clientY + 18, H - r.height - 10)}px)`;
});
canvas.addEventListener('pointerleave', () => { tip.style.opacity = 0; });

function tick(now) {
  requestAnimationFrame(tick);
  if (pull) { const k = Math.min(1, (now - pull.t0) / pull.ms); setT(pull.from + (pull.to - pull.from) * ease(Math.max(0, k))); if (k >= 1) pull = null; }
  if (flight) {
    const f = flight, k = ease(Math.max(0, Math.min(1, (now - f.t0) / f.ms)));
    controls.target.lerpVectors(f.a, f.b, k); camera.position.lerpVectors(f.c, f.d, k); shift = f.s0 + (f.s1 - f.s0) * k; frame(); dirty = true;
    if (k >= 1) flight = null;
  }
  controls.update();
  if (dirty) { dirty = false; renderer.render(scene, camera); layLabels(); }
}
requestAnimationFrame(tick);
// report.html#change-1 opens straight on the first change
const link = /^#change-(\d+)$/.exec(location.hash);
if (link && data.findings[link[1] - 1]) openFinding(link[1] - 1);
window.redthread = { setT, renderer, scene, camera, controls, cloth, openFinding, draw() { renderer.render(scene, camera); layLabels(); } };
