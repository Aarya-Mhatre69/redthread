// Turns the recorded calls into woven yarn. Every yarn has a "before" and an "after"
// shape with the same number of points, so the cloth can be pulled between the two.
import * as THREE from 'three';

const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const C = Object.fromEntries(Object.entries({
  red: '#d3202b', stitch: '#d0b98f', loose: '#8b7a5c', bare: '#8d8067',
}).map(([k, v]) => [k, new THREE.Color(v)]));
const CREAM = ['#f3ecdd', '#efe6d4', '#f6f0e4', '#eae0cc'].map(c => new THREE.Color(c));
const WARP = ['#cdc1a8', '#c6b99f', '#d3c8b1'].map(c => new THREE.Color(c));

let seed = 7;
const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;

class Yarns {
  constructor() { this.a = { p: [], n: [], c: [], P: [], N: [], K: [], uv: [], ix: [] }; this.count = 0; }

  // before/after: arrays of {v: Vector3, r: radius, c: Color}, same length
  add(before, after, sub, sides) {
    const n = (before.length - 1) * sub + 1, base = this.count;
    const B = sweep(before, n, sub, sides), A = sweep(after, n, sub, sides);
    const o = this.a;
    push(o.p, B.p); push(o.n, B.n); push(o.c, B.c); push(o.P, A.p); push(o.N, A.n); push(o.K, A.c);
    push(o.uv, B.len > A.len ? B.uv : A.uv);
    const w = sides + 1;
    for (let i = 0; i < n - 1; i++) for (let j = 0; j < sides; j++) {
      const q = base + i * w + j;
      o.ix.push(q, q + 1, q + w, q + 1, q + w + 1, q + w);
    }
    this.count += n * w;
  }

  mesh(material) {
    const g = new THREE.BufferGeometry(), o = this.a, f = (x, k) => new THREE.Float32BufferAttribute(x, k);
    g.setAttribute('position', f(o.p, 3)); g.setAttribute('normal', f(o.n, 3));
    g.setAttribute('color', f(o.c, 3)); g.setAttribute('uv', f(o.uv, 2)); g.setIndex(o.ix);
    g.morphAttributes.position = [f(o.P, 3)]; g.morphAttributes.normal = [f(o.N, 3)]; g.morphAttributes.color = [f(o.K, 3)];
    const m = new THREE.Mesh(g, material);
    m.castShadow = m.receiveShadow = true; m.frustumCulled = false;
    return m;
  }
}
const push = (to, from) => { for (let i = 0; i < from.length; i++) to.push(from[i]); };

function sweep(pts, n, sub, sides) {
  const out = { p: [], n: [], c: [], uv: [], len: 0 };
  const at = i => pts[clamp(i, 0, pts.length - 1)];
  const path = [], rad = [], col = [];
  for (let k = 0; k < n; k++) {
    const i = Math.min(Math.floor(k / sub), pts.length - 2), t = k / sub - i;
    const p0 = at(i - 1).v, p1 = at(i).v, p2 = at(i + 1).v, p3 = at(i + 2).v, t2 = t * t, t3 = t2 * t;
    const h = q => .5 * (2 * p1[q] + (p2[q] - p0[q]) * t + (2 * p0[q] - 5 * p1[q] + 4 * p2[q] - p3[q]) * t2 + (3 * p1[q] - p0[q] - 3 * p2[q] + p3[q]) * t3);
    path.push(new THREE.Vector3(h('x'), h('y'), h('z')));
    rad.push(at(i).r + (at(i + 1).r - at(i).r) * t);
    col.push((t < .5 ? at(i) : at(i + 1)).c);
  }
  const T = new THREE.Vector3(), N = new THREE.Vector3(0, 1, 0), S = new THREE.Vector3(), d = new THREE.Vector3();
  let last = new THREE.Vector3(1, 0, 0);
  for (let k = 0; k < n; k++) {
    T.subVectors(path[Math.min(k + 1, n - 1)], path[Math.max(k - 1, 0)]);
    if (T.lengthSq() < 1e-12) T.copy(last); else T.normalize();
    last = T.clone();
    N.addScaledVector(T, -N.dot(T));
    if (N.lengthSq() < 1e-6) N.set(T.z, T.x, T.y).addScaledVector(T, -(T.z * T.x + T.x * T.y + T.y * T.z));
    N.normalize(); S.crossVectors(T, N);
    if (k) out.len += path[k].distanceTo(path[k - 1]);
    for (let j = 0; j <= sides; j++) {
      const a = j / sides * Math.PI * 2;
      d.copy(N).multiplyScalar(Math.cos(a)).addScaledVector(S, Math.sin(a));
      out.p.push(path[k].x + d.x * rad[k], path[k].y + d.y * rad[k], path[k].z + d.z * rad[k]);
      out.n.push(d.x, d.y, d.z); out.c.push(col[k].r, col[k].g, col[k].b);
      out.uv.push(out.len * 1.5, j / sides * 2);
    }
  }
  return out;
}

function yarnTexture() {
  const c = document.createElement('canvas'); c.width = c.height = 128;
  const g = c.getContext('2d'), im = g.createImageData(128, 128);
  for (let y = 0; y < 128; y++) for (let x = 0; x < 128; x++) {
    const v = 135 + 108 * Math.pow(Math.sin(((x + y) % 64) / 64 * Math.PI), .7) + (rnd() - .5) * 34;
    im.data.set([v, v, v, 255], (y * 128 + x) * 4);
  }
  g.putImageData(im, 0, 0);
  const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = 8;
  return t;
}

export function buildCloth(data) {
  const NC = data.cols.length, NR = data.rows.length;
  const DX = clamp(24.5 / NC, .3, .62), DZ = clamp(20 / NR, .2, .4);
  const W = NC * DX, D = NR * DZ, X0 = -W / 2 + DX / 2, Z0 = -D / 2 + DZ / 2;
  const rw = DZ * .47, rp = Math.min(DX * .29, DZ * .42), lift = (rw + rp) * .34;
  const colX = i => X0 + i * DX, rowZ = j => Z0 + j * DZ;

  const calls = data.cells.map(row => new Map(row.map(([c, b, a]) => [c, [b, a]])));
  const rowOf = new Map(data.rows.map((r, i) => [r, i])), colOf = new Map(data.cols.map((c, i) => [c, i]));

  // What happens where: tears (runs of neighbouring rows), coils and new stitches.
  const tears = [], coils = [], marks = new Map(), torn = new Map(), anchors = [];
  data.findings.forEach((f, id) => {
    if (f.kind === 'added') return;
    const col = colOf.get(f.fn); if (col === undefined) return;
    const rows = f.tests.map(t => ({ ...t, row: rowOf.get(t.id) })).filter(t => t.row !== undefined).sort((a, b) => a.row - b.row);
    if (!rows.length) return;
    if (f.kind === 'gone') {
      const runs = [];
      for (const r of rows) { const l = runs[runs.length - 1]; if (l && r.row === l[1] + 1) l[1] = r.row; else runs.push([r.row, r.row]); torn.set(r.row, [...(torn.get(r.row) || []), col]); }
      runs.sort((a, b) => (b[1] - b[0]) - (a[1] - a[0]));
      for (const [r0, r1] of runs) tears.push({ id, x: colX(col), a: rowZ(r0) - DZ, b: rowZ(r1) + DZ, g: Math.min(1.4, .3 + .06 * (r1 - r0 + 1)) });
      anchors.push({ id, x: colX(col), z: (rowZ(runs[0][0]) + rowZ(runs[0][1])) / 2, y: 0, side: 'tear' });
    } else {
      const top = rows.reduce((m, r) => Math.abs(r.after - r.before) > Math.abs(m.after - m.before) ? r : m);
      for (const r of rows) marks.set(`${r.row}:${col}`, id);
      if (f.kind === 'more' && top.after - top.before > 2) {
        const loops = Math.min(top.after, 60), R = clamp(.12 + loops * .0075, .16, .42), span = clamp(loops * .115, .8, 4.8), h = span * .5;
        coils.push({ id, x: colX(col), z: rowZ(top.row), row: top.row, loops, R, span, h });
        anchors.push({ id, x: colX(col) + span * .3, z: rowZ(top.row), y: h * .85 + R, side: 'coil' });
      } else anchors.push({ id, x: colX(col), z: rowZ(top.row), y: .3, side: 'coil' });
    }
  });

  const wave = (x, z) => .3 * Math.sin(x * .42 + z * .2) + .18 * Math.sin(z * .5 - x * .15);
  const place = (after, x, y, z) => {
    let X = x, up = 0;
    if (after) for (const t of tears) {
      const u = (z - t.a) / (t.b - t.a); if (u <= 0 || u >= 1) continue;
      const G = t.g * Math.pow(Math.sin(Math.PI * u), .7), R = t.g * 2.8, d = X - t.x;
      if (Math.abs(d) > DX * .1 && Math.abs(d) < R) { X = t.x + Math.sign(d) * (G + Math.abs(d) * (1 - G / R)); up += .35 * G * Math.exp(-(((Math.abs(X - t.x) - G) / .5) ** 2)); }
    }
    return new THREE.Vector3(X, y + up + wave(x, z), z);
  };
  // A thread goes over a function it calls. Otherwise it follows a plain weave.
  const over = (j, i, s) => { const c = calls[j].get(i); return c && c[s] > 0 ? 1 : (i + j) % 2 ? 1 : -1; };

  const yarns = new Yarns();
  const heavy = NC * NR > 5500, sub = heavy ? 2 : 3, sides = heavy ? 5 : 7;

  // Functions
  for (let i = 0; i < NC; i++) {
    const c = WARP[i % 3], e0 = .3 + rnd() * .7, e1 = .3 + rnd() * .7, w0 = (rnd() - .5) * .2, w1 = (rnd() - .5) * .2;
    const side = s => {
      const pts = [{ v: place(s, colX(i) + w0, -.12, rowZ(0) - DZ / 2 - e0), r: rp * .5, c }];
      for (let j = 0; j < NR; j++) {
        const open = s && torn.get(j)?.includes(i);
        pts.push({ v: place(s, colX(i), open ? 0 : -over(j, i, s) * lift, rowZ(j)), r: open ? rp * .85 : rp, c: open ? C.bare : c });
      }
      pts.push({ v: place(s, colX(i) + w1, -.15, rowZ(NR - 1) + DZ / 2 + e1), r: rp * .5, c });
      return pts;
    };
    yarns.add(side(0), side(1), sub, sides);
  }

  // Tests
  for (let j = 0; j < NR; j++) {
    const cream = CREAM[Math.floor(rnd() * 4)], z = rowZ(j), e = [.25 + rnd() * .6, .25 + rnd() * .6];
    const cuts = [...(torn.get(j) || [])].sort((a, b) => a - b);
    const reach = cuts.map(() => 3 + rnd() * 3), marked = [...Array(NC).keys()].filter(i => marks.has(`${j}:${i}`));
    const point = (s, i) => {
      const hot = s && (cuts.some((c, k) => Math.abs(i - c) <= reach[k]) || marked.some(m => Math.abs(i - m) <= (coils.some(k => k.row === j) ? 6 : 1)));
      const c = calls[j].get(i), called = c && c[s] > 0;
      const raised = s && marked.includes(i) && !coils.some(k => k.row === j && k.x === colX(i));
      return { v: place(s, colX(i), over(j, i, s) * lift + (raised ? rw * 2.2 : 0), z), r: rw, c: hot ? C.red : called ? C.stitch : cream };
    };
    const edges = [-1, ...cuts, NC];
    for (let k = 0; k < edges.length - 1; k++) {
      const from = edges[k], to = edges[k + 1];
      const jag = [rnd(), rnd(), rnd(), rnd()];
      const tail = (s, col, dir, q) => {
        if (!s) return { v: place(0, colX(col), over(j, col, 0) * lift, z), r: rw, c: C.stitch };
        const v = place(1, colX(col - dir), 0, z); // the neighbouring column, pushed back by the tear
        v.x += dir * (.08 + q * .12); v.y += .1 + q * .16; return { v, r: rw * .8, c: C.red };
      };
      const make = s => {
        const pts = [];
        if (from < 0) pts.push({ v: place(s, X0 - DX / 2 - e[0], -.1, z), r: rw * .5, c: cream }); else pts.push(tail(s, from, -1, jag[0]));
        for (let i = from + 1; i < to; i++) pts.push(point(s, i));
        if (to >= NC) pts.push({ v: place(s, X0 + (NC - .5) * DX + e[1], -.1, z), r: rw * .5, c: cream }); else pts.push(tail(s, to, 1, jag[1]));
        return pts;
      };
      const b = make(0), a = make(1);
      if (b.length > 1) yarns.add(b, a, sub, sides);
      // Loose fibres at each broken end
      for (const [col, dir, q] of [[from, -1, jag[0]], [to, 1, jag[1]]]) {
        if (col < 0 || col >= NC) continue;
        const end = tail(1, col, dir, q).v, start = tail(0, col, dir, q).v;
        for (let f = 0; f < 7; f++) {
          const an = rnd() * 6.28, sp = (.3 + rnd() * .65) * DZ, l = .16 + rnd() * .26;
          const go = (x, y, w) => ({ v: end.clone().add(new THREE.Vector3(dir * l * x, Math.cos(an) * sp * y + .16 * y, Math.sin(an) * sp * w)), r: rw * .19, c: C.red });
          const hid = { v: start, r: .0001, c: C.stitch };
          yarns.add([hid, hid, hid, hid], [go(0, 0, 0), go(.45, .35, .5), go(.8, .8, .9), { ...go(1, 1.1, 1.1), r: rw * .08 }], 2, 4);
        }
      }
    }
  }

  // Repeated calls: one loop of the coil is one call
  for (const k of coils) {
    const steps = k.loops * 12, A = [], B = [], y0 = wave(k.x, k.z) + lift;
    for (let i = 0; i <= steps; i++) {
      const t = i / steps, a = t * k.loops * Math.PI * 2, th = Math.PI * t, rr = k.R * Math.min(1, Math.min(t, 1 - t) * 12 + .12);
      const tx = Math.sin(th) * k.span / 2, ty = Math.cos(th) * k.h, L = Math.hypot(tx, ty) || 1;
      const x = k.x - Math.cos(th) * k.span / 2, foot = wave(x, k.z) - wave(k.x, k.z);
      A.push({ v: new THREE.Vector3(x - ty / L * Math.cos(a) * rr, y0 + foot + Math.sin(th) * k.h + tx / L * Math.cos(a) * rr, k.z + Math.sin(a) * rr), r: rw * .5, c: C.red });
      B.push({ v: new THREE.Vector3(k.x, y0 - rw * .6, k.z), r: .0001, c: C.stitch });
    }
    yarns.add(B, A, 2, 6);
  }

  // Changed code that no test touches: yarn lying beside the cloth, not woven in
  const loose = data.untested.slice(0, 6).map((u, k) => {
    const x = X0 + (NC - .5) * DX + 1.15 + k * .4, pts = [], ph = rnd() * 6;
    for (let i = 0; i <= 14; i++) { const z = D * (-.12 + i / 14 * .3); pts.push({ v: new THREE.Vector3(x + Math.sin(i * .9 + ph) * .13 * (1 + i / 9), -.5, z), r: i % 14 ? rp * .85 : rp * .3, c: C.loose }); }
    yarns.add(pts, pts, 4, 7);
    return { x, z0: D * -.12, z1: D * .18, fn: u.fn };
  });

  const map = yarnTexture();
  const material = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: .92, map, bumpMap: map, bumpScale: 1.8 });
  // Which change is under the pointer? hit is where the ray meets the cloth, if it does.
  const arch = new THREE.Vector3(), upright = new THREE.Plane(new THREE.Vector3(0, 0, 1));
  const findingAt = (ray, hit) => {
    for (const k of coils) {
      upright.constant = -k.z;
      if (!ray.intersectPlane(upright, arch)) continue;
      const y = arch.y - wave(k.x, k.z) - lift, r = Math.hypot(arch.x - k.x, y);
      if (y > -.1 && Math.abs(r - k.h) < k.R * 1.3) return k.id;
    }
    if (!hit) return;
    const j = Math.round((hit.z - Z0) / DZ), i = Math.round((hit.x - X0) / DX);
    if (marks.has(`${j}:${i}`)) return marks.get(`${j}:${i}`);
    const near = tears.filter(t => hit.z > t.a && hit.z < t.b && Math.abs(hit.x - t.x) < t.g * Math.sin(Math.PI * (hit.z - t.a) / (t.b - t.a)) ** .7 + DX * 4);
    return near.sort((a, b) => Math.abs(hit.x - a.x) - Math.abs(hit.x - b.x))[0]?.id;
  };
  return { findingAt, mesh: yarns.mesh(material), anchors, loose, calls, W, D, X0, Z0, DX, DZ, NC, NR, wave };
}
