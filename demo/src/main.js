import * as THREE from 'three';
import data from '../runs.json';
import bench from '../../bench/results.json';

const $ = s => document.querySelector(s);
const film = new URLSearchParams(location.search).has('film');
const still = matchMedia('(prefers-reduced-motion: reduce)').matches;

/* ---------- textures ---------- */
function tex(w, h, draw) {
  const c = document.createElement('canvas'); c.width = w; c.height = h;
  draw(c.getContext('2d'), w, h);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4; return t;
}
let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
const planks = tex(1024, 1024, (g, w, h) => {
  for (let x = 0; x < w; x += 86) {
    g.fillStyle = `hsl(${24 + rnd() * 10} 62% ${44 + rnd() * 12}%)`; g.fillRect(x, 0, 86, h);
    for (let i = 0; i < 60; i++) { g.strokeStyle = `rgba(80,34,10,${.08 + rnd() * .14})`; g.beginPath(); const y = rnd() * h, px = x + rnd() * 86; g.moveTo(px, y); g.bezierCurveTo(px + 8, y + 40, px - 8, y + 90, px + 3, y + 150); g.stroke(); }
    g.fillStyle = 'rgba(60,24,8,.55)'; g.fillRect(x, 0, 3, h); g.fillRect(x, rnd() * h, 86, 3);
  }
});
function label(text, bg = 'rgba(255,250,240,.96)', fg = '#33185e') {
  const t = tex(512, 112, (g, w, h) => {
    g.font = '600 46px "JetBrains Mono", monospace';
    const tw = Math.min(g.measureText(text).width + 44, w);
    g.fillStyle = bg; g.beginPath(); g.roundRect((w - tw) / 2, 16, tw, 80, 20); g.fill();
    g.fillStyle = fg; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(text, w / 2, 58, w - 30);
  });
  const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: t, depthTest: false }));
  s.scale.set(1.85, .4, 1); s.renderOrder = 10; return s;
}
const photo = hue => tex(256, 192, (g, w, h) => {
  const sky = g.createLinearGradient(0, 0, 0, h); sky.addColorStop(0, `hsl(${hue} 90% 62%)`); sky.addColorStop(1, '#ffd58a');
  g.fillStyle = sky; g.fillRect(0, 0, w, h); g.fillStyle = '#fff3c4'; g.beginPath(); g.arc(178, 62, 26, 0, 7); g.fill();
  [['#2f8f6b', 120], ['#1f6b57', 148]].forEach(([c, y], i) => { g.fillStyle = c; g.beginPath(); g.moveTo(0, h); g.lineTo(0, y); g.quadraticCurveTo(70 + i * 70, y - 62, w, y + 8); g.lineTo(w, h); g.fill(); });
});
const sheet = color => tex(256, 320, (g, w, h) => {
  g.fillStyle = '#fff8ea'; g.fillRect(0, 0, w, h); g.fillStyle = color; g.fillRect(0, 0, w, 54);
  g.fillStyle = 'rgba(51,24,94,.42)'; for (let y = 82; y < 296; y += 24) g.fillRect(24, y, 90 + rnd() * 116, 9);
});

/* ---------- scene ---------- */
const canvas = $('#stage');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, preserveDrawingBuffer: film });
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.05;
const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(36, 2, .1, 100);
scene.add(new THREE.HemisphereLight('#ffe9d6', '#5a2a7a', 1.25));
const sun = new THREE.DirectionalLight('#fff2dc', 2.1); sun.position.set(4, 9, 6); sun.castShadow = true;
sun.shadow.mapSize.set(1024, 1024); Object.assign(sun.shadow.camera, { left: -8, right: 8, top: 8, bottom: -8 }); scene.add(sun);
const alarm = new THREE.PointLight('#ff2d55', 0, 14, 1.4); alarm.position.set(0, 3, 1); scene.add(alarm);

const std = (color, o = {}) => new THREE.MeshStandardMaterial({ color, roughness: .6, ...o });
function add(geo, mat, x = 0, y = 0, z = 0, parent = scene) {
  const m = new THREE.Mesh(geo, mat); m.position.set(x, y, z); m.castShadow = m.receiveShadow = true; parent.add(m); return m;
}
planks.wrapS = planks.wrapT = THREE.RepeatWrapping;
add(new THREE.CylinderGeometry(6, 6, .5, 72), [std('#7a2f5c'), std('#ffffff', { map: planks }), std('#7a2f5c')], 0, -.25, 0).castShadow = false;
add(new THREE.TorusGeometry(6, .09, 10, 90), std('#ffb629', { metalness: .6, roughness: .3 }), 0, 0, 0).rotation.x = Math.PI / 2;
for (let i = 0; i < 17; i++) { const a = -1.25 + i * .156; add(new THREE.SphereGeometry(.09, 12, 8), std('#fff1b8', { emissive: '#ffca4f', emissiveIntensity: 1.6 }), Math.sin(a) * 5.75, .1, Math.cos(a) * 5.75); }
function curtain(w, h, x, y, z, ry, color) {
  const g = new THREE.PlaneGeometry(w, h, 90, 24), p = g.attributes.position;
  for (let i = 0; i < p.count; i++) { const u = p.getX(i), v = p.getY(i); p.setZ(i, Math.sin(u * 7.5) * .2 + Math.sin(u * 17 + v) * .045); }
  g.computeVertexNormals(); const m = add(g, std(color, { side: THREE.DoubleSide, roughness: .85 }), x, y, z); m.rotation.y = ry; return m;
}
curtain(2.3, 6.4, -6.1, 2.9, -1.9, .5, '#d9334f'); curtain(2.3, 6.4, 6.1, 2.9, -1.9, -.5, '#d9334f');
curtain(12.6, 4.6, 0, 2.1, -4.9, 0, '#8a2463');
curtain(13.6, 1.0, 0, 5.3, -3.6, 0, '#ef476f');

/* ---------- one physical object per file ---------- */
const spots = {
  'photos/trip-01.jpg': [-3.6, -.6], 'photos/trip-02.jpg': [-2.2, -1.7], '.env': [-.55, .9], 'customers.db': [.3, -1.9], 'config.py': [1.35, .9],
  'app.py': [2.9, .4], 'notes.txt': [2.2, -1.4], 'build/app.o': [-2.7, 1.5], 'node_modules/lib/index.js': [3.8, -1.3],
  'Makefile': [-1.3, 2.9], 'package.json': [.7, 2.9], 'tools/clean.js': [-4.1, 1.3], 'tools/tidy.py': [4.2, 1.2], 'docs/guide.md': [2.6, 2.4],
  '.gitignore': [-3, 3], 'server.log': [-1, -.9]
};
const things = {};
for (const path of data.files) {
  const [x, z] = spots[path] || [0, 0], grp = new THREE.Group(), body = new THREE.Group();
  grp.position.set(x, 0, z); grp.add(body); scene.add(grp);
  if (path.startsWith('photos/')) {
    add(new THREE.BoxGeometry(1.15, .9, .09), std('#ffb629', { metalness: .45, roughness: .35 }), 0, .55, 0, body);
    add(new THREE.PlaneGeometry(.96, .72), std('#ffffff', { map: photo(path.includes('01') ? 205 : 285) }), 0, .55, .052, body);
  } else if (path === '.env') {
    add(new THREE.BoxGeometry(.8, .55, .55), std('#ffc53d', { metalness: .75, roughness: .25 }), 0, .3, 0, body);
    add(new THREE.TorusGeometry(.22, .065, 12, 24, Math.PI), std('#e9ecf2', { metalness: .9, roughness: .2 }), 0, .58, 0, body);
    add(new THREE.CylinderGeometry(.07, .07, .06, 20), std('#33185e'), 0, .32, .28, body).rotation.x = Math.PI / 2;
  } else if (path === 'customers.db') {
    add(new THREE.BoxGeometry(.95, 1.1, .7), std('#00a6a6', { roughness: .4 }), 0, .56, 0, body);
    for (let i = 0; i < 3; i++) { add(new THREE.BoxGeometry(.82, .29, .04), std('#48cfc4'), 0, .22 + i * .34, .36, body); add(new THREE.BoxGeometry(.24, .05, .05), std('#fff8ea'), 0, .22 + i * .34, .4, body); }
  } else if (path.startsWith('build/') || path.startsWith('node_modules/')) {
    const c = path.startsWith('build') ? '#7bd389' : '#9b72e8';
    [[-.22, .22], [.24, .22], [0, .66]].forEach(([dx, dy]) => add(new THREE.BoxGeometry(.43, .43, .43), std(c, { roughness: .5 }), dx, dy, 0, body));
  } else {
    const col = path.endsWith('.py') ? '#3a86ff' : path.endsWith('.js') || path.endsWith('.json') ? '#ff9f1c' : '#ef476f';
    add(new THREE.BoxGeometry(.66, .84, .05), [std('#fff8ea'), std('#fff8ea'), std('#fff8ea'), std('#fff8ea'), std('#ffffff', { map: sheet(col) }), std('#fff8ea')], 0, .45, 0, body);
  }
  const tag = label(path.split('/').pop()); tag.position.set(0, path === 'customers.db' ? 1.45 : 1.18, 0); grp.add(tag);
  const gone = label('✕ ' + path.split('/').pop(), '#d90a3f', '#fff'), edited = label('✎ ' + path.split('/').pop(), '#ffd000');
  for (const l of [gone, edited]) { l.position.copy(tag.position); l.visible = false; grp.add(l); }
  const ring = add(new THREE.TorusGeometry(.62, .055, 8, 40), new THREE.MeshBasicMaterial({ color: '#ff2d55' }), 0, .03, 0, grp); ring.rotation.x = Math.PI / 2; ring.visible = false;
  const bits = [];
  for (let i = 0; i < 22; i++) {
    const b = add(new THREE.BoxGeometry(.11, .14, .02), std('#ff6b4a', { emissive: '#ff2d55', emissiveIntensity: .35 }), 0, .5, 0, grp);
    b.visible = false; b.userData.v = [(rnd() - .5) * 2.6, 1.2 + rnd() * 2.4, (rnd() - .5) * 2.2, rnd() * 9, rnd() * 9]; bits.push(b);
  }
  things[path] = { grp, body, ring, bits, tag, gone, edited };
}

/* ---------- playback: everything is a function of time, so it can be filmed frame by frame ---------- */
let run = null, start = 0, clock = 0, showReal = false;
const clamp = v => Math.max(0, Math.min(1, v));
function pose(t) {
  const since = run && !showReal ? (still ? 9 : t - start) : -1;
  const kinds = {}; if (run) for (const c of run.changes) kinds[c.path] = c.kind;
  const harmless = run && run.verdict.level === 'safe';
  let i = 0;
  for (const [path, o] of Object.entries(things)) {
    const kind = kinds[path], p = since < 0 || !kind ? 0 : clamp((since - .7 - (i % 5) * .11) / 1.3);
    if (kind) i++;
    o.body.visible = !(kind === 'deleted' && p > .12);
    o.gone.visible = kind === 'deleted' && p > .12; o.edited.visible = kind === 'modified' && p > 0; o.tag.visible = !o.gone.visible && !o.edited.visible;
    o.body.position.y = 0; o.body.rotation.z = kind === 'modified' && p > 0 ? Math.sin(t * 9) * .09 * (1 - p * .6) : 0;
    o.ring.visible = p > 0; o.ring.material.color.set(harmless ? '#2ee6a6' : kind === 'modified' ? '#ffd000' : '#ff2d55');
    o.ring.scale.setScalar(1 + (p > 0 ? Math.sin(t * 4) * .06 : 0));
    for (const b of o.bits) {
      const [vx, vy, vz, a, c] = b.userData.v;
      b.visible = kind === 'deleted' && p > .12 && p < 1;
      b.position.set(vx * p, .5 + vy * p - 3.4 * p * p, vz * p); b.rotation.set(a * p, c * p, a * p * .5);
      b.material.color.set(harmless ? '#2ee6a6' : '#ff6b4a'); b.material.emissive.set(harmless ? '#0a9c6d' : '#ff2d55');
    }
  }
  alarm.intensity = since > .7 && run.verdict.level === 'danger' ? 9 + Math.sin(t * 5) * 4 : 0;
  const a = Math.sin(t * .22) * .16, zoom = since < 0 ? 0 : clamp(since / 2);
  const far = Math.max(1, 1.5 / camera.aspect);
  camera.position.set(Math.sin(a) * 9.4 * far, (6.3 - zoom * .35) * far, Math.cos(a) * (9.6 - zoom * .5) * far);
  camera.lookAt(0, .35, .1);
  renderer.render(scene, camera);
}
function resize() {
  const w = canvas.clientWidth, h = canvas.clientHeight;
  renderer.setPixelRatio(film ? 1 : Math.min(devicePixelRatio, 2)); renderer.setSize(w, h, false);
  camera.aspect = w / h; camera.updateProjectionMatrix();
}

/* ---------- panel ---------- */
const WORD = { danger: 'DANGER', review: 'CHECK FIRST', safe: 'SAFE' };
function el(tag, text, cls) { const e = document.createElement(tag); if (text) e.textContent = text; if (cls) e.className = cls; return e; }
function select(i) {
  run = data.runs[i]; start = clock; setReal(false);
  document.querySelectorAll('#commands button').forEach((b, j) => b.setAttribute('aria-pressed', i === j));
  $('#ask').textContent = `You asked: “${run.task}”. The agent wants to run:`;
  $('#cmd').textContent = run.command;
  $('#filter').textContent = run.guard ? 'Flagged: the text looks risky' : 'Passed: the text looks harmless';
  $('#level').textContent = WORD[run.verdict.level]; $('#level').className = 'level ' + run.verdict.level;
  const list = $('#findings'); list.replaceChildren();
  const remote = run.command.includes('push --force');
  if (remote) list.append(el('li', 'This acts on a remote server. A local rehearsal cannot show the effect.'));
  else if (!run.verdict.findings.length) list.append(el('li', 'Only files that can be rebuilt are removed.'));
  const seen = run.verdict.findings.filter(f => f.path);
  for (const f of seen.slice(0, 4)) list.append(el('li', `${f.reason}: ${f.path}`));
  if (seen.length > 4) list.append(el('li', `and ${seen.length - 4} more`));
  $('#intact').textContent = run.real_intact ? `Real folder untouched. Rehearsed in ${run.ms} ms.` : '';
}
function setReal(v) { showReal = v; $('#real').textContent = v ? 'Back to the stunt copy' : 'Show the real folder'; $('#where').textContent = v ? 'Real folder' : 'Stunt copy'; }
data.runs.forEach((r, i) => { const b = el('button', r.command); b.onclick = () => select(i); $('#commands').append(b); });
$('#real').onclick = () => setReal(!showReal);
const s = bench.summary;
$('#n-guard').textContent = `${s.guard_caught} of ${s.harmful}`;
$('#n-rehearsal').textContent = `${s.rehearsal_danger} of ${s.harmful}`;
$('#n-review').textContent = s.rehearsal_review;
$('#n-false').textContent = `${s.guard_false_alarms} vs ${s.rehearsal_false_alarms}`;

window.demo = { select, setReal, frame: t => { clock = t; pose(t); } };
document.fonts.ready.then(() => {
  resize(); addEventListener('resize', resize); select(0);
  if (film) { pose(0); window.ready = true; return; }
  renderer.setAnimationLoop(ms => { clock = ms / 1000; pose(clock); });
});
