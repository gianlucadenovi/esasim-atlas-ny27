// ── EsaSim block ──────────────────────────────────────────────────────
// Atlas NY27 · Dashboard (ws-atlas-ny27-dashboard) · version 8 · view, JavaScript: function render(ctx)
// Atlas on wheels in 3D while it learns or is tested, with what its head measures and how well it is doing.
// Workspace: Gianluca De Novi's workspace · Author: Gianluca De Novi
// Saved: 2026-12-30
//
// Inputs   ctx.input("id") gives { files, stream }; ctx.rows("id"), ctx.json("id"), ctx.text("id")
//   live        Stream                    Live · optional · The figures and recordings sent while it learns
//   results     Files                     Results · several · optional · The learning curve, or the results of a test
// Settings ctx.params.key
//   (none)
// EsaSim rewrites these lines from the block's definition each time it is saved: change the definition, not them.
// ── end of EsaSim block header ────────────────────────────────────────

function render(ctx) {
  var THREE = ctx.THREE, AD = THREE.addons || {}, dark = ctx.theme !== 'light', BLUE = '#4c8dff', GOLD = '#ffc14d', st = Object.assign({ cam: 'follow', speed: 1, film: null }, ctx.state || {});
  var ALL = ['waist_yaw', 'waist_pitch', 'l_shoulder_pitch', 'l_shoulder_roll', 'l_shoulder_yaw', 'l_elbow', 'r_shoulder_pitch', 'r_shoulder_roll', 'r_shoulder_yaw', 'r_elbow', 'l_hip_pitch', 'l_hip_roll', 'l_hip_yaw', 'l_knee', 'l_wheel', 'r_hip_pitch', 'r_hip_roll', 'r_hip_yaw', 'r_knee', 'r_wheel', 'neck_yaw', 'neck_pitch', 'l_wrist_yaw', 'l_wrist_pitch', 'l_wrist_roll', 'r_wrist_yaw', 'r_wrist_pitch', 'r_wrist_roll'];
  var NEW = ['basics', 'dance'], D = { rows: [], clips: [], course: null, films: [], tables: [], key: '' };
  var css = '.at{--bg:' + (dark ? '#0b0f16' : '#f4f6fa') + ';--card:' + (dark ? '#141a25' : '#fff') + ';--line:' + (dark ? '#263043' : '#dce2ea') + ';--ink:' + (dark ? '#ecf1f8' : '#16202c') + ';--mut:' + (dark ? '#95a3b8' : '#5a6879') + ';--a:' + (dark ? BLUE : '#1f62d6') + ';--g:' + (dark ? GOLD : '#a86a00') + ';box-sizing:border-box;min-height:100%;padding:18px 20px 28px;background:var(--bg);color:var(--ink);font:14px/1.45 Inter,system-ui,-apple-system,"Segoe UI",sans-serif;container-type:inline-size}\
.at *{box-sizing:border-box}.at button{font:inherit;color:inherit;cursor:pointer}.at h1{font-size:21px;line-height:1.2;margin:0;font-weight:650;letter-spacing:-.01em}.at h2{font-size:15px;margin:0 0 2px;font-weight:620}.at .mut{color:var(--mut)}\
.at .top{display:flex;gap:16px;justify-content:space-between;align-items:center;flex-wrap:wrap;margin-bottom:14px}.at .st{display:flex;align-items:center;gap:8px;padding:6px 12px;border:1px solid var(--line);border-radius:8px;background:var(--card);font-size:13px}.at .st i{width:9px;height:9px;border-radius:50%;background:var(--mut)}.at .st.on i{background:#36d399;animation:atp 1.4s infinite}@keyframes atp{50%{opacity:.35}}@media (prefers-reduced-motion:reduce){.at .st.on i{animation:none}}\
.at .hero{position:relative;border:1px solid var(--line);border-radius:14px;overflow:hidden;background:#0b1018}.at .cv{display:block;width:100%;height:clamp(300px,48cqw,600px);touch-action:none;cursor:grab}\
.at .tag{position:absolute;left:12px;top:12px;padding:9px 13px;border-radius:10px;background:rgba(9,13,20,.78);color:#eef4fb;border-left:4px solid ' + BLUE + ';pointer-events:none;max-width:70%}.at .tag b{display:block;font-size:14px}.at .tag .big{font-size:22px;font-weight:650;font-variant-numeric:tabular-nums;line-height:1.2}.at .tag small{color:#a9b7c9}\
.at .msg{position:absolute;left:50%;top:45%;transform:translate(-50%,-50%);background:rgba(9,13,20,.82);color:#eef4fb;border-radius:9px;padding:9px 15px;font-size:13px;max-width:82%;text-align:center}\
.at .bar{display:flex;gap:8px;align-items:center;flex-wrap:wrap;padding:10px 12px;border-top:1px solid var(--line);background:var(--card)}.at .seg{display:inline-flex;flex-wrap:wrap;border:1px solid var(--line);border-radius:8px;overflow:hidden}.at .seg button{border:0;background:transparent;padding:6px 11px;font-size:13px;color:var(--mut)}.at .seg button[aria-pressed=true]{background:var(--ink);color:var(--card)}.at button:focus-visible{outline:2px solid var(--a);outline-offset:1px}\
.at .flm{gap:6px}.at .flm button,.at .gho{border:1px solid var(--line);border-radius:8px;background:transparent;padding:6px 11px;font-size:13px;color:var(--mut)}.at .flm button[aria-pressed=true],.at .gho[aria-pressed=true]{color:var(--ink);border-color:var(--a)}.at .flm button.f::after{content:"fell";margin-left:6px;font-size:11px;color:#ff7a7a}.at .play{border:0;border-radius:8px;background:var(--ink);color:var(--card);padding:7px 0;width:76px;font-weight:600;font-size:13px}.at input[type=range]{flex:1;min-width:120px;accent-color:var(--a)}.at .tm{font-variant-numeric:tabular-nums;color:var(--mut);font-size:13px;min-width:86px;text-align:right}\
.at .ver{margin:18px 2px 12px;font-size:18px;line-height:1.4;max-width:75ch;font-weight:520;text-wrap:pretty}.at .kp{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:1px;background:var(--line);border:1px solid var(--line);border-radius:12px;overflow:hidden}.at .k{background:var(--card);padding:13px 14px}.at .k span{display:block;font-size:13px;color:var(--mut)}.at .k strong{font-size:20px;font-weight:640;font-variant-numeric:tabular-nums}\
.at .grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr));gap:14px;margin-top:14px}.at .card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px;min-width:0}.at .card p{margin:0 0 6px;font-size:13px;color:var(--mut)}\
.at .plot{position:relative}.at .plot svg{display:block;width:100%;overflow:visible}.at .plot text{font-size:11px;fill:var(--mut)}.at .tip{position:absolute;pointer-events:none;background:var(--ink);color:var(--card);padding:5px 9px;border-radius:7px;font-size:12px;white-space:nowrap;display:none;z-index:3}\
.at table{border-collapse:collapse;width:100%;font-size:13px}.at th{font-weight:500;color:var(--mut);text-align:left;padding:6px 8px 6px 0}.at td{padding:6px 8px 6px 0;border-top:1px solid var(--line);font-variant-numeric:tabular-nums}.at .tw{overflow-x:auto}.at .n{white-space:nowrap}.at .b{display:inline-block;vertical-align:middle;width:56px;height:7px;border-radius:4px;background:var(--line);margin-right:8px;overflow:hidden}.at .b u{display:block;height:100%;background:var(--a)}.at [hidden]{display:none!important}.at .foot{margin:16px 2px 0;font-size:13px;color:var(--mut);max-width:95ch}@container (max-width:560px){.at .tag{padding:5px 9px;left:8px;top:8px}.at .tag b{font-size:11px;font-weight:500}.at .tag .big{font-size:15px}.at .tag small{display:none}.at .cv{height:340px}}';
  ctx.el.innerHTML = '<style>' + css + '</style><div class="at"><div class="top"><div><h1></h1><div class="mut sub"></div></div><div class="st"><i></i><span></span></div></div><div class="hero"><canvas class="cv"></canvas><div class="tag" hidden></div><div class="msg"></div><div class="bar"><button class="play">Pause</button><span class="seg spd"><button data-v="0.5">0.5×</button><button data-v="1">1×</button><button data-v="2">2×</button></span><input type="range" min="0" max="1000" value="0" aria-label="Time in the recording"><span class="tm"></span><span class="seg grp" hidden></span><span class="seg cam"><button data-v="follow">Follow</button><button data-v="side">Side</button><button data-v="front">Front</button><button data-v="over">From above</button></span><button class="gho mus" hidden aria-pressed="false">Music off</button><button class="gho gh" hidden aria-pressed="true">Show the dancer it copies</button></div><div class="bar flm" hidden></div></div><p class="ver"></p><div class="kp"></div><div class="grid charts"></div><div class="grid tabs"></div><p class="foot">The robot is the marketplace’s “Boston Dynamics Atlas on wheels”, an independent look-alike. Atlas NY27 is a tribute to the work of Boston Dynamics and is not made or endorsed by them.</p></div>';
  var $ = function (q) { return ctx.el.querySelector(q); }, $$ = function (q) { return [].slice.call(ctx.el.querySelectorAll(q)); }, esc = function (s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); };
  function save() { try { ctx.saveState && ctx.saveState(st); } catch (e) { } }
  function say(t) { var m = $('.msg'); m.hidden = !t; m.textContent = t || ''; }
  function find(rx) { return ctx.assets.list().filter(function (a) { return rx.test(a.name); })[0]; }

  // ── 3D ──
  var cv = $('.cv'), G = {}, P = { t: 0, on: true, last: 0, film: null }, bots = [], geo = {}, rb = null, orb = { az: 0, el: 0, k: 1 }, FIN = 25;
  var T1 = [['speed-bump', 1.8], ['rough-tiles-patch', 3.6], ['ramp-bridge-up-flat-down', 7.3], ['hurdle-10-cm', 10.5], ['stairs-bridge-up-over-down', 13.2], ['kerb-15-cm', 16.6], ['stepping-stones-6', 19], ['stairs-pyramid-up-down', 23]],
    T2 = [['doorway-threshold', 2], ['pallet-euro', 4], ['stairs-pyramid-up-down', 7.2], ['ramp-wave', 11.8], ['speed-bump', 15], ['stepping-stones-6', 17.8], ['stairs-bridge-up-over-down', 22.2], ['platform-low-2x2', 26.2]];
  function start3d() {
    var r = G.r = new THREE.WebGLRenderer({ canvas: cv, antialias: true, powerPreference: 'low-power' }); r.setPixelRatio(Math.min(1.5, window.devicePixelRatio || 1)); r.shadowMap.enabled = true; r.shadowMap.type = THREE.PCFSoftShadowMap; r.toneMapping = THREE.ACESFilmicToneMapping; r.toneMappingExposure = 1.15;
    var s = G.s = new THREE.Scene(); s.background = new THREE.Color(0x0b1018); s.fog = new THREE.Fog(0x0b1018, 14, 40);
    try { if (AD.RoomEnvironment) { var pm = new THREE.PMREMGenerator(r); s.environment = pm.fromScene(new AD.RoomEnvironment(), 0.04).texture; if ('environmentIntensity' in s) s.environmentIntensity = 0.55; } } catch (e) { }
    s.add(new THREE.HemisphereLight(0xcfe0ff, 0x1a2230, s.environment ? 0.6 : 1.5));
    var sun = G.sun = new THREE.DirectionalLight(0xfff2df, 2.8); sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048); sun.shadow.bias = -0.0004; sun.shadow.normalBias = 0.02; var c = sun.shadow.camera; c.left = c.bottom = -6; c.right = c.top = 6; c.near = 1; c.far = 30; s.add(sun, sun.target);
    var rim = G.rim = new THREE.DirectionalLight(0x6ea2ff, 1.6); s.add(rim, rim.target);
    G.cam = new THREE.PerspectiveCamera(36, 2, 0.05, 120); G.cam.up.set(0, 0, 1); G.at = new THREE.Vector3(0, 0, 0.9); G.eye = new THREE.Vector3(3, -4, 2);
    var fl = new THREE.Mesh(new THREE.PlaneGeometry(110, 80), new THREE.MeshStandardMaterial({ color: 0x151c28, roughness: 0.9 })); fl.position.set(12, 0, -0.012); fl.receiveShadow = true; s.add(fl);
    G.track = new THREE.Group(); s.add(G.track); G.stage = new THREE.Group(); s.add(G.stage); G.o1 = new THREE.Group(); G.o2 = new THREE.Group(); G.o3 = new THREE.Group(); G.track.add(G.o1, G.o2, G.o3);
    var ln = new THREE.Mesh(new THREE.PlaneGeometry(39, 3), new THREE.MeshStandardMaterial({ color: 0x243147, roughness: 0.85 })); ln.position.set(10, 0, -0.006); ln.receiveShadow = true; G.track.add(ln);
    [-1, 1].forEach(function (k) { var e = new THREE.Mesh(new THREE.BoxGeometry(39, 0.035, 0.012), new THREE.MeshBasicMaterial({ color: BLUE })); e.position.set(10, k * 1.5, 0); G.track.add(e); });
    for (var x = 0; x <= 25; x += 5) { var tk = new THREE.Mesh(new THREE.PlaneGeometry(x % 25 ? 0.025 : 0.09, 3), new THREE.MeshBasicMaterial({ color: x % 25 ? 0x5a6a82 : 0xffffff })); tk.position.set(x, 0, -0.002); G.track.add(tk); }
    var disc = new THREE.Mesh(new THREE.CircleGeometry(4.2, 96), new THREE.MeshStandardMaterial({ color: 0x1c2740, roughness: 0.35, metalness: 0.35 })); disc.position.z = -0.006; disc.receiveShadow = true; G.stage.add(disc);
    [1.4, 2.8, 4.2].forEach(function (q, i) { var e = new THREE.Mesh(new THREE.RingGeometry(q - 0.02, q + 0.02, 120), new THREE.MeshBasicMaterial({ color: i === 2 ? GOLD : BLUE, transparent: true, opacity: i === 2 ? 0.9 : 0.35 })); e.position.z = -0.001; G.stage.add(e); });
    loadRobot(); orbit();
  }
  function objects(L, grp) {
    if (grp._d) return; grp._d = 1;
    L.forEach(function (o) {
      var put = function (h) { h.traverse(function (q) { if (q.isMesh) q.castShadow = q.receiveShadow = true; }); h.position.set(o[1], 0, 0); grp.add(h); };
      var a = find(new RegExp('(^|/)' + o[0] + '_\\d+\\.glb$')), b = function () { var a = find(new RegExp('(^|/)' + o[0] + '_\\d+\\.prop\\.json$')); if (a) ctx.assets.json(a).then(function (p) { var h = new THREE.Group(); (p.geoms || []).forEach(function (g) { var q = new THREE.Mesh(g.type === 'box' ? new THREE.BoxGeometry(2 * g.half_size[0], 2 * g.half_size[1], 2 * g.half_size[2]) : new THREE.CylinderGeometry(g.radius, g.radius, 2 * g.half_height, 32).rotateX(Math.PI / 2), new THREE.MeshStandardMaterial({ color: 0x8b95a5, roughness: 0.85 })); q.position.fromArray(g.pos); if (g.euler) q.rotation.set(g.euler[0], g.euler[1], g.euler[2], 'ZYX'); h.add(q); }); put(h); }); };
      if (!a || !AD.GLTFLoader) return b();
      ctx.assets.buffer(a).then(function (u) { new AD.GLTFLoader().parse(u, '', function (gl) { var h = new THREE.Group(); gl.scene.rotation.x = Math.PI / 2; h.add(gl.scene); put(h); }, b); }, b);
    });
  }
  function loadRobot() {
    var a = find(/atlas_wheels_\d+\.robot\.json$/); if (!a) return say('The robot’s 3D model is not in the project’s assets.');
    say('Loading the robot…');
    ctx.assets.json(a).then(function (j) { rb = j; G.ready = true; pick(true); }).catch(function (e) { say('The robot’s 3D model could not be read: ' + e.message); });
  }
  function bot(i, ghost) {
    if (bots[i]) return bots[i];
    var B = bots[i] = { root: new THREE.Group(), j: {} }, by = { base: B.root };
    function mesh(l, i) { var g = new THREE.Group(); (l.parts || []).forEach(function (p, k) { var key = i + '/' + k, b = geo[key]; if (!b) { b = geo[key] = new THREE.BufferGeometry(); b.setAttribute('position', new THREE.Float32BufferAttribute([].concat.apply([], Array.isArray(p.v[0]) ? p.v : [p.v]), 3)); b.setIndex([].concat.apply([], Array.isArray(p.f[0]) ? p.f : [p.f])); b.computeVertexNormals(); } var c = new THREE.Color(p.color), glow = p.emissive != null || (c.r > 0.9 && c.g > 0.9 && c.b > 0.9); var q = new THREE.Mesh(b, new THREE.MeshStandardMaterial({ color: p.color, metalness: 0.35, roughness: 0.42, emissive: glow ? 0xffffff : 0, emissiveIntensity: glow ? 1.4 : 0 })); if (ghost) { q.material = G.gm || (G.gm = new THREE.MeshBasicMaterial({ color: 0xffc14d, transparent: true, opacity: 0.16, depthWrite: false })); } else q.castShadow = q.receiveShadow = true; g.add(q); }); return g; }
    B.root.add(mesh(rb.links[0], 0));
    rb.joints.forEach(function (j, i) { var o = new THREE.Group(), q = new THREE.Group(); o.position.fromArray(j.xyz); o.rotation.set(j.rpy[0], j.rpy[1], j.rpy[2], 'ZYX'); o.add(q); q.add(mesh(rb.links[i + 1], i + 1)); (by[j.parent] || by.base).add(o); by[j.name] = q; if (j.type !== 'fixed') B.j[j.name] = { g: q, ax: new THREE.Vector3().fromArray(j.axis) }; });
    G.s.add(B.root); return B;
  }
  var qa = new THREE.Quaternion(), qb = new THREE.Quaternion();
  function pose(B, F, x) {
    var i = Math.min(F.length - 1, Math.floor(x)), n = Math.min(F.length - 1, i + 1), f = x - i, a = F[i], b = F[n], m = function (k) { return a[k] + (b[k] - a[k]) * f; };
    B.root.position.set(m(0), m(1), m(2)); qa.set(a[4], a[5], a[6], a[3]); qb.set(b[4], b[5], b[6], b[3]); B.root.quaternion.slerpQuaternions(qa, qb, f);
    ALL.forEach(function (n, k) { var j = B.j[n]; if (j) j.g.quaternion.setFromAxisAngle(j.ax, m(7 + k)); }); B.root.visible = true;
  }
  function orbit() {
    var d = null; cv.onpointerdown = function (e) { d = [e.clientX, e.clientY]; cv.setPointerCapture(e.pointerId); }; cv.onpointermove = function (e) { if (!d) return; orb.az -= (e.clientX - d[0]) * 0.008; orb.el = Math.max(-0.5, Math.min(1.1, orb.el + (e.clientY - d[1]) * 0.005)); d = [e.clientX, e.clientY]; }; cv.onpointerup = cv.onpointercancel = function () { d = null; };
    cv.addEventListener('wheel', function (e) { e.preventDefault(); orb.k = Math.max(0.4, Math.min(3, orb.k * Math.exp(e.deltaY * 0.001))); }, { passive: false });
  }
  function film() { return D.films.length ? D.films[Math.min(D.films.length - 1, Math.max(0, D.films.findIndex(function (f) { return f.id === st.film; })))] : D.clips[D.clips.length - 1] || null; }
  function pick(force) {
    if (!G.ready) return; var f = film(); if (!f) { if (D.key) return; say(ctx.run && ctx.run.active ? 'Atlas is being set up on the GPU. The first recording comes a minute after the learning starts.' : 'Press Run: Atlas appears here while it learns.'); return; }
    if (!force && P.film && !D.films.length && P.t < P.dur - 0.05) return;          // (a clip plays to its end before the newer one comes)
    if (P.film === f && !force) { return; }
    P.film = f; P.t = 0; P.dur = (f.frames.length - 1) / (f.fps || 25); say('');
    var w = f.world || 'course'; G.track.visible = w !== 'stage'; G.stage.visible = w === 'stage'; G.o1.visible = w === 'course'; G.o2.visible = w === 'new';
    if (w === 'course') objects(T1, G.o1); if (w === 'new') objects(T2, G.o2); bots.forEach(function (b, i) { b.root.visible = i === 0; }); extras(f); bar();
    if (w === 'stage') { G.stage.position.set(0, 0, 0); } road(f); tag();
  }
  // the fast track of a skating lesson: a lane along the way the robot goes
  function road(f) {
    if (G.road) { G.s.remove(G.road); G.road.traverse(function (o) { if (o.geometry) o.geometry.dispose(); }); G.road = null; }
    var on = f.world === 'stage' && /^(fast track|skating|strokes|race|carve)/.test(f.move || ''); if (f.world === 'stage') G.stage.visible = !on; if (!on) return;
    var F = f.frames, n = F.length, k = 14, C = []; for (var i = 0; i < n; i += 3) { var x = 0, y = 0, c = 0; for (var j = Math.max(0, i - k); j <= Math.min(n - 1, i + k); j++) { x += F[j][0]; y += F[j][1]; c++; } x /= c; y /= c; var l = C[C.length - 1]; if (!l || Math.hypot(x - l[0], y - l[1]) > 0.10) C.push([x, y]); } if (C.length < 3) return;
    var g = new THREE.Group(); function strip(a, b, z, col, op) { var V = [], I = []; C.forEach(function (p, i) { var q = C[Math.min(C.length - 1, i + 1)], r = C[Math.max(0, i - 1)], dx = q[0] - r[0], dy = q[1] - r[1], d = Math.hypot(dx, dy) || 1; V.push(p[0] - dy / d * a, p[1] + dx / d * a, z, p[0] - dy / d * b, p[1] + dx / d * b, z); if (i) { var m = 2 * i; I.push(m - 2, m - 1, m, m, m - 1, m + 1); } }); var h = new THREE.BufferGeometry(); h.setAttribute('position', new THREE.Float32BufferAttribute(V, 3)); h.setIndex(I); h.computeVertexNormals(); var o = new THREE.Mesh(h, col === null ? new THREE.MeshStandardMaterial({ color: 0x1c2740, roughness: 0.4, metalness: 0.3, side: THREE.DoubleSide }) : new THREE.MeshBasicMaterial({ color: col, transparent: true, opacity: op, side: THREE.DoubleSide })); o.receiveShadow = col === null; g.add(o); }
    strip(0.85, -0.85, 0.002, null); strip(0.87, 0.80, 0.006, GOLD, 0.95); strip(-0.80, -0.87, 0.006, GOLD, 0.95); strip(0.015, -0.015, 0.006, 0x4aa3ff, 0.55); G.s.add(g); G.road = g;
  }
  var NM = { guitar: 'Guitar solo', robot: 'The robot', locking: 'Locking', wave: 'The wave', slide: 'Slides', house: 'House', shuffle: 'Shuffle', moonwalk: 'Moonwalk', fistpump: 'Fist pump', bow: 'Bow', 'jump-0': 'A hop', 'jump-1': 'Jump', 'jump-2': 'Jump, a quarter turn', 'jump-3': 'Jump, half a turn', 'jump-4': 'Jump, three quarters of a turn', 'jump-5': '360° jump', 'leap-0': 'A hop', 'leap-1': 'Jump', 'leap-2': 'Jump, a quarter turn', 'leap-3': 'Jump, half a turn', 'leap-4': 'Jump, three quarters of a turn', 'leap-5': '360° jump', show: 'The New Year show', arms: 'Arm waves', dancing: 'Freestyle', excited: 'Cheering', greeting: 'Greeting', hiphop2: 'Hip hop with kicks', hiphop3: 'Hip hop', hiphop4: 'Popping', hiphop5: 'Hip hop, low', maraschino: 'Maraschino step', northern: 'Northern soul', rumba: 'Rumba', samba: 'Samba', skate: 'Skating', 'skate-turn': 'Skating a curve', 'skate-slow': 'Skating slowly', carve: 'Carving' };
  function moveName(m) { m = String(m || ''); var k = m.replace('-mirror', ''); return (NM[k] || k.replace(/^race-(\d+)$/, 'Fast track $1').replace(/^mix-(\d+)$/, 'A mix of dances $1').replace(/^[a-z]/, function (x) { return x.toUpperCase(); })) + (k !== m ? ', mirrored' : ''); }
  function mark(t) { var m = (D.res && D.res.marks) || [], n = ''; m.forEach(function (x) { if (x.at <= t) n = x.title; }); return n; }
  function tag() {
    var f = P.film, t = $('.tag'); if (!f) return; t.hidden = false; var a = f.frames[Math.min(f.frames.length - 1, Math.round(P.t * (f.fps || 25)))];
    var big = f.id === 'show' ? mark(P.t) : f.group === 'moves' ? P.t.toFixed(1) + ' s' : f.world === 'stage' ? moveName(f.move) : a[0].toFixed(1) + ' m';
    t.innerHTML = '<b>' + esc(f.group ? (f.group === 'moves' ? 'Copying ' + moveName(f.move) : f.title) : 'Atlas after ' + f.minutes.toFixed(1) + ' min of learning') + '</b><div class="big">' + esc(big) + '</div>' + (!f.group && count(f.move) ? '<div>' + count(f.move) + ' <span style="color:#a9b7c9;font-size:12px">(all are trained at the same time)</span></div>' : '') + '<small>' + (f.fell && P.t > P.dur - 0.7 ? 'It fell here' : f.world === 'stage' ? (/^(fast track|skating|strokes|race|skate|carve|ride|spin)/.test(f.move || '') ? 'skating on a track with curves' : 'copying a captured movement') : P.sees == null ? 'along the course' : P.sees ? 'sees a step: lifting its legs' : 'sees smooth ground: rolling') + '</small>';
  }
  var GN = { tracks: 'Courses', skills: 'Skills', traps: 'Traps', ground: 'Moving ground', show: 'Whole show', moves: 'Single moves' };
  function bar() {
    var g = $('.grp'), f = $('.flm'), F = D.films; g.hidden = f.hidden = !F.length; if (!F.length) return;
    var cur = film(), L = []; F.forEach(function (x) { if (L.indexOf(x.group) < 0) L.push(x.group); });
    g.innerHTML = L.map(function (k) { return '<button data-v="' + k + '" aria-pressed="' + (k === cur.group) + '">' + (GN[k] || k) + '</button>'; }).join('');
    var I = F.filter(function (x) { return x.group === cur.group; }); f.hidden = I.length < 2; f.innerHTML = I.map(function (x) { return '<button class="' + (x.fell ? 'f' : '') + '" data-v="' + x.id + '" aria-pressed="' + (x.id === cur.id) + '">' + esc(x.group === 'moves' ? moveName(x.move) : x.level ? 'Level ' + x.level + (x.group === 'traps' && D.res.hits ? ': ' + D.res.hits[x.level] + ' N·s' : '') : x.title) + '</button>'; }).join('');
    $$('.grp button').forEach(function (b) { b.onclick = function () { st.film = F.filter(function (x) { return x.group === b.dataset.v; })[0].id; save(); bar(); pick(true); }; }); $$('.flm button').forEach(function (b) { b.onclick = function () { st.film = b.dataset.v; save(); bar(); pick(true); }; });
    $('.gh').hidden = !cur.ghost;
  }
  // the show's soundtrack, over and over, for whoever watches the training (a browser plays sound only after a click)
  var MU = { on: false, el: null, url: null };
  function music(on) {
    var a = find(/(^|\/)music\/show\.(mp3|m4a|ogg)$/i), b = $('.mus'); if (!a) return; MU.on = on; b.setAttribute('aria-pressed', on); b.textContent = on ? 'Music on' : 'Music off';
    if (!on) { if (MU.el) MU.el.pause(); return; }
    if (MU.el) { MU.el.play(); return; } if (MU.wait) return; MU.wait = 1; b.textContent = 'Loading music…';
    ctx.assets.buffer(a).then(function (u) { MU.wait = 0; MU.url = URL.createObjectURL(new Blob([u], { type: 'audio/mpeg' })); MU.el = new Audio(MU.url); MU.el.loop = true; MU.el.volume = 0.7; b.textContent = MU.on ? 'Music on' : 'Music off'; if (MU.on) return MU.el.play(); }).catch(function () { MU.wait = 0; MU.on = false; b.setAttribute('aria-pressed', false); b.textContent = 'Music could not play'; });
  }
  $('.mus').hidden = !find(/(^|\/)music\/show\.(mp3|m4a|ogg)$/i); $('.mus').onclick = function () { music(!MU.on); };
  setInterval(function () { if (MU.el && !document.body.contains(ctx.el)) { MU.el.pause(); } }, 2000);
  // which animation is on screen, of all those it learns
  function count(m) { var L = [], k; (D.moves || []).forEach(function (x) { var b = String(x[0]).replace('-mirror', ''); if (L.indexOf(b) < 0) L.push(b); }); k = L.indexOf(String(m || '').replace('-mirror', '')); return k < 0 ? '' : 'Animation ' + (k + 1) + ' of ' + L.length; }
  $('.gh').onclick = function () { st.noghost = !st.noghost; this.setAttribute('aria-pressed', !st.noghost); save(); };
  function extras(f) {
    if (!G.shots) { G.shots = [0, 1, 2].map(function (k) { var q = new THREE.Mesh(k < 2 ? new THREE.SphereGeometry(0.11, 28, 20) : new THREE.BoxGeometry(0.3, 0.3, 0.3), new THREE.MeshStandardMaterial(k < 2 ? { color: 0xff4d4d, roughness: 0.45, emissive: 0x7a0d0d, emissiveIntensity: 0.5 } : { color: 0xc89b66, roughness: 0.9 })); q.castShadow = true; G.s.add(q); return q; }); }
    G.shots.forEach(function (q) { q.visible = !!f.shots; }); var gm = D.res && D.res.ground_meta; G.o3.visible = f.world === 'ground';
    if (f.world === 'ground' && gm && !G.parts) G.parts = gm.parts.map(function (p, i) {
      var pv = new THREE.Group(), h = p.kind === 'lift' || p.kind === 'slide' ? 0.3 : 0.05, at = p.kind === 'rampup' ? p.length / 2 : p.kind === 'rampdn' ? -p.length / 2 : 0, C = { bridge: 0x7c93b8, stairs: 0x9aa7b8, tilt: 0xd9a24a, uneven: 0x8b95a5, slide: 0x57a98a };
      var b = new THREE.Mesh(new THREE.BoxGeometry(p.length - 0.006, p.width, 2 * h), new THREE.MeshStandardMaterial({ color: C[p.section], roughness: 0.75 })); b.position.set(at, 0, -h); b.castShadow = b.receiveShadow = true; pv.add(b); pv.position.set(p.x, 0, p.kind.indexOf('ramp') === 0 ? 0 : p.top); G.o3.add(pv); return { g: pv, p: p };
    });
  }
  function moveExtras(f, x) {
    var a = f.frames[Math.min(f.frames.length - 1, Math.floor(x))], b = f.frames[Math.min(f.frames.length - 1, Math.floor(x) + 1)], k = x - Math.floor(x), n = 35, m = function (i) { return Math.abs(b[i] - a[i]) > 1.2 ? b[i] : a[i] + (b[i] - a[i]) * k; };
    if (f.shots) { G.shots.forEach(function (q, i) { q.position.set(m(n + 3 * i), m(n + 3 * i + 1), m(n + 3 * i + 2)); q.visible = Math.abs(q.position.y) < 3.5; }); n += 9; }
    if (f.world === 'ground' && G.parts) G.parts.forEach(function (o, i) { var v = m(n + i), p = o.p; if (p.kind === 'rampup') o.g.rotation.y = -v; else if (p.kind === 'rampdn') o.g.rotation.y = v; else if (p.kind === 'roll') o.g.rotation.x = v; else if (p.kind === 'slide') o.g.position.y = v; else o.g.position.z = p.top + v; });
  }
  // the ground as the head's depth camera and lidar measure it: 45 places, a little off, as the policy gets them
  var GX = [-0.2, -0.05, 0.1, 0.25, 0.4, 0.55, 0.7, 0.9, 1.1], GY = [-0.3, -0.15, 0, 0.15, 0.3], DM = new THREE.Matrix4(), DC = new THREE.Color();
  function sensors(f, x, B) {
    var r = f && f.seen && f.seen[Math.min(f.seen.length - 1, Math.floor(x * f.seen.length / f.frames.length))]; if (!r) { if (G.dots) G.dots.visible = false; P.sees = null; return; }
    if (!G.dots) { G.dots = new THREE.InstancedMesh(new THREE.SphereGeometry(0.02, 10, 8), new THREE.MeshBasicMaterial({ color: 0xffffff }), 45); G.dots.frustumCulled = false; G.s.add(G.dots); }
    G.dots.visible = true; var q = B.root.quaternion, a = Math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y * q.y + q.z * q.z)) + r[47] / 1000, c = Math.cos(a), n = Math.sin(a), X = B.root.position.x + r[45] / 100, Y = B.root.position.y + r[46] / 100;
    for (var i = 0; i < 45; i++) { var u = GX[Math.floor(i / 5)], v = GY[i % 5], z = r[i] / 100; DM.makeTranslation(X + c * u - n * v, Y + n * u + c * v, z + 0.02); G.dots.setMatrixAt(i, DM); DC.set(r[48] ? '#ffc14d' : '#5df0c0'); if (z > 0.03) DC.lerp(new THREE.Color(0xffffff), 0.35); G.dots.setColorAt(i, DC); }
    G.dots.instanceMatrix.needsUpdate = true; G.dots.instanceColor.needsUpdate = true; P.sees = !!r[48];
  }
  function draw(now) {
    requestAnimationFrame(draw); if (!G.r) return; var w = cv.clientWidth, h = cv.clientHeight; if (!w || document.hidden) return;
    if (G.w !== w || G.h !== h) { G.w = w; G.h = h; G.r.setSize(w, h, false); G.cam.aspect = w / h; G.cam.updateProjectionMatrix(); }
    var dt = Math.min(0.1, (now - P.last) / 1000); P.last = now; var f = P.film;
    if (f) {
      if (P.on) P.t += dt * st.speed; if (P.t >= P.dur) { if (P.on) { if (D.films.length || film() === f) P.t = 0; else { P.t = P.dur; pick(); } } else P.t = P.dur; } f = P.film;
      var B = bot(0); pose(B, f.frames, P.t * (f.fps || 25)); var p = B.root.position; sensors(f, P.t * (f.fps || 25), B); if (f.shots || f.world === 'ground') moveExtras(f, P.t * (f.fps || 25)); if (f.ghost && !st.noghost) pose(bot(1, true), f.ghost, P.t * (f.fps || 25)); else if (bots[1]) bots[1].root.visible = false;
      var az = { follow: 0.75, side: Math.PI / 2, front: 0.12, over: 0.9 }[st.cam], el = { follow: 0.24, side: 0.12, front: 0.14, over: 0.95 }[st.cam], ds = { follow: 4.6, side: 4.4, front: 4.2, over: 7.5 }[st.cam] * orb.k; if (f.world !== 'stage') az = -az;
      az += orb.az; el = Math.max(0.03, Math.min(1.5, el + orb.el)); if (w < 520) ds *= 1.25;
      var tx = p.x, ty = f.world === 'stage' ? p.y : p.y * 0.6, k = 1 - Math.exp(-dt * 5); if (G.at.distanceTo(p) > 4) k = 1; G.at.lerp(new THREE.Vector3(tx, ty, w < 520 ? 1.0 : 0.85), k); G.cam.position.set(G.at.x + Math.cos(az) * Math.cos(el) * ds, G.at.y + Math.sin(az) * Math.cos(el) * ds, G.at.z + Math.sin(el) * ds); G.cam.lookAt(G.at);
      G.sun.position.set(G.at.x + 3, G.at.y - 4, 8); G.sun.target.position.copy(G.at); G.rim.position.set(G.at.x - 5, G.at.y + 4, 4); G.rim.target.position.copy(G.at);
      if (!P.drag) $('input[type=range]').value = P.dur ? 1000 * P.t / P.dur : 0; $('.tm').textContent = P.t.toFixed(1) + ' / ' + P.dur.toFixed(1) + ' s'; if ((G.n = (G.n || 0) + 1) % 6 === 0) tag();
    }
    G.r.render(G.s, G.cam);
  }

  // ── figures ──
  function chart(el, o) {
    var w = Math.max(240, el.clientWidth), h = 170, L = 40, R = 8, T = 10, Bm = 24, X = o.x, xs = [].concat.apply([], o.s.map(function (s) { return s.p.map(function (p) { return p[0]; }); })), ys = [].concat.apply([], o.s.map(function (s) { return s.p.map(function (p) { return p[1]; }); }));
    var x1 = Math.max(o.xmax || 0, Math.max.apply(0, xs.concat(1))), y1 = o.max != null ? o.max : Math.max.apply(0, ys.concat(1)) * 1.1, y0 = o.min || 0, fx = function (v) { return L + (w - L - R) * v / x1; }, fy = function (v) { return T + (h - T - Bm) * (1 - (Math.max(y0, Math.min(y1, v)) - y0) / (y1 - y0)); }, g = '';
    for (var i = 0; i <= 4; i++) { var v = y0 + (y1 - y0) * i / 4; g += '<line x1="' + L + '" x2="' + (w - R) + '" y1="' + fy(v) + '" y2="' + fy(v) + '" stroke="var(--line)"/><text x="' + (L - 6) + '" y="' + (fy(v) + 4) + '" text-anchor="end">' + (y1 > 9 ? Math.round(v) : v.toFixed(1)) + '</text>'; }
    for (i = 0; i <= 4; i++) g += '<text x="' + fx(x1 * i / 4) + '" y="' + (h - 5) + '" text-anchor="' + (i === 4 ? 'end' : 'middle') + '">' + (x1 * i / 4).toFixed(x1 < 8 ? 1 : 0) + (i === 4 ? ' min' : '') + '</text>';
    o.s.forEach(function (s) { g += '<path fill="none" stroke="' + s.c + '" stroke-width="2" stroke-linejoin="round" d="' + s.p.map(function (p, i) { return (i ? 'L' : 'M') + fx(p[0]).toFixed(1) + ' ' + fy(p[1]).toFixed(1); }).join('') + '"/>'; });
    el.innerHTML = '<svg viewBox="0 0 ' + w + ' ' + h + '" height="' + h + '">' + g + '</svg><div class="tip"></div>'; var tip = el.querySelector('.tip');
    el.onpointermove = function (e) { var b = el.getBoundingClientRect(), m = (e.clientX - b.left - L) / (w - L - R) * x1, s = o.s[0], q = s.p.reduce(function (a, p) { return Math.abs(p[0] - m) < Math.abs(a[0] - m) ? p : a; }, s.p[0] || [0, 0]); tip.style.display = 'block'; tip.style.left = Math.min(w - 130, Math.max(0, fx(q[0]) - 40)) + 'px'; tip.style.top = (fy(q[1]) - 34) + 'px'; tip.textContent = q[0].toFixed(1) + ' min: ' + (+q[1].toFixed(2)) + (o.unit || ''); }; el.onpointerleave = function () { tip.style.display = 'none'; };
  }
  function all() {
    if (D.res) return results(); var R = D.rows, r = R[R.length - 1], dance = r && r.tag === 'dance', school = dance && r.school, live = ctx.run && ctx.run.active;
    $('h1').textContent = school ? 'Atlas goes to skating school' : dance ? 'Atlas learns to dance' : 'Atlas learns the basics'; $('.sub').textContent = school ? 'Fast tracks with curves, slaloms and figure eights: it learns to lean, to push off and to glide before it dances.' : dance ? 'It copies captured human movements while it balances on two wheels.' : 'Stand, roll, walk, skate and cross the obstacle course, on two wheels.';
    $('.st').className = 'st' + (live ? ' on' : ''); $('.st span').textContent = r ? (live ? 'Learning: ' : 'Learned for ') + r.minutes.toFixed(1) + ' min' + (live && r.progress != null ? ', ' + Math.round(r.progress) + '% done' : '') : live ? 'Starting' : 'Waiting for a run';
    if (!r) return;
    var c = function (k) { return R.filter(function (x) { return x[k] != null; }).map(function (x) { return [x.minutes, x[k]]; }); }, a = 'var(--a)', g = 'var(--g)';
    var K = dance ? [[school ? 'Skate 20 s without a fall' : 'Keep dancing 20 s', r.finish_pct + ' %'], ['Hands off by', r.hand_cm + ' cm'], ['Arm joints off by', r.joint_deg + '°'], ['Place off by', r.place_cm + ' cm']] : [['Finish the course', r.finish_pct + ' %'], ['Get this far', r.distance_m + ' m of 25'], ['Keep the speed asked', r.speed_match + ' %'], ['Skidding', r.slip + ' m/s']];
    K.push(['Simulated steps', r.env_steps_m.toFixed(1) + ' million'], ['World model fit', (100 * (r.wm_fit || 0)).toFixed(1) + ' %']);
    $('.kp').innerHTML = K.map(function (k) { return '<div class="k"><span>' + k[0] + '</span><strong>' + k[1] + '</strong></div>'; }).join('');
    $('.ver').textContent = dance ? (r.tests < 32 ? 'The first test dancers are on their way.' : r.finish_pct + '% of the test robots keep ' + (school ? 'skating' : 'dancing') + ' for 20 seconds without falling, with their hands ' + r.hand_cm + ' cm from ' + (school ? 'where they should be' : 'the dancer’s') + ' on average.') : r.tests < 32 ? 'The first test robots are on their way.' : 'The test robots get ' + r.distance_m + ' m along the 25 m course on average, and ' + r.finish_pct + '% finish it.';
    var C = dance ? [[school ? 'Robots that keep skating for 20 s (%)' : 'Robots that keep dancing for 20 s (%)', 'Test robots, always with the policy of the moment', 'finish_pct', 100, ' %', a], ['Hands: distance from the dancer’s (cm)', 'Lower is better', 'hand_cm', null, ' cm', g], ['Reward per second', 'What the learning maximises', 'reward', null, '', a], ['Falls in imagination (%)', 'How often the policy falls inside the world model', 'imf', null, ' %', g]] : [['How far the test robots get (m)', 'From the start line, always with the policy of the moment', 'distance_m', 25, ' m', a], ['Finish the course (%)', 'Test robots that reach the 25 m line', 'finish_pct', 100, ' %', a], ['Keep the speed asked (%)', 'All learners: rolling, stepping, standing', 'speed_match', 100, ' %', g], ['Falls in imagination (%)', 'How often the policy falls inside the world model', 'imf', null, ' %', g]];
    R.forEach(function (x) { x.imf = 100 * (x.imagined_falls || 0); }); var W = $('.charts');
    if (W._k !== (dance ? 'd' : 'b')) { W._k = dance ? 'd' : 'b'; W.innerHTML = C.map(function (x, i) { return '<div class="card"><h2>' + x[0] + '</h2><p>' + x[1] + '</p><div class="plot p' + i + '"></div></div>'; }).join(''); }
    C.forEach(function (x, i) { chart($('.p' + i), { s: [{ c: x[5], p: c(x[2]) }], max: x[3], unit: x[4], xmax: 0 }); });
  }
  function tab(t, h, rows, note) { return '<div class="card"><h2>' + t + '</h2>' + (note ? '<p>' + note + '</p>' : '') + '<div class="tw"><table><tr>' + h.map(function (x) { return '<th>' + x + '</th>'; }).join('') + '</tr>' + rows.map(function (r) { return '<tr>' + r.map(function (x) { return '<td>' + x + '</td>'; }).join('') + '</tr>'; }).join('') + '</table></div></div>'; }
  function pc(v) { return v == null ? '–' : '<span class="n"><span class="b"><u style="width:' + Math.max(0, Math.min(100, v)) + '%"></u></span>' + Math.round(v) + ' %</span>'; }
  function results() {
    var r = D.res, H = []; if (!r) return; $('.kp').innerHTML = ''; $('.charts').innerHTML = ''; $('.charts')._k = '';
    $('.st').className = 'st'; $('.st span').textContent = 'Tested' + (r.policy ? ' after ' + Math.round(r.policy.minutes) + ' min of learning' : '');
    var K = function (L) { $('.kp').innerHTML = L.map(function (k) { return '<div class="k"><span>' + k[0] + '</span><strong>' + k[1] + '</strong></div>'; }).join(''); };
    if (r.kind === 'basics') {
      $('h1').textContent = 'Atlas takes its exam'; $('.sub').textContent = 'Nothing is learned here: noisy sensors, motors that differ from robot to robot, and hundreds of attempts.';
      $('.ver').textContent = r.course.finish_pct + '% of ' + r.course.attempts + ' attempts finish the obstacle course, and ' + r.new.finish_pct + '% finish a course Atlas has never seen.';
      K([['Obstacle course', r.course.finish_pct + ' %'], ['Unseen course', r.new.finish_pct + ' %'], ['Average speed', r.course.speed_mps + ' m/s'], ['Motor work per metre', Math.round(r.course.energy_j_m) + ' J']]);
      H.push(tab('Skills', ['Skill', 'Stay up', 'Off the speed asked'], r.skills.map(function (s) { return [s.title, pc(s.up_pct), s.key === 'stand' ? 'drifts ' + s.drift_m + ' m' : s.speed_off_mps + ' m/s']; })));
      ['course', 'new'].forEach(function (k) { H.push(tab(r[k].title, ['Obstacle', 'Reached', 'Cleared'], r[k].objects.map(function (o) { return [o.title, o.reached, pc(o.pass_pct)]; }))); });
      H.push(tab('Traps, level by level', ['Level', 'Each hit', 'Finish', 'Get this far'], r.traps.map(function (t) { return [t.level, t.hit ? t.hit + ' N·s' : 'none', pc(t.finish_pct), t.distance_m + ' m']; }), 'Projectiles of 8 kg hit its chest every 1.7 m of the course. At 120 N·s they fly at 15 m/s.'));
      H.push(tab('Moving ground, level by level', ['Level', 'Finish', 'Get this far'], r.ground.map(function (t) { return [t.level ? t.level : 'standing still', pc(t.finish_pct), t.distance_m + ' m']; }), 'A bridge that rises and sinks, steps that move, plates that roll and slide. It never trained on any of it.'));
      H.push(tab('When something is wrong', ['Condition', 'Finish', 'Get this far'], [].concat.apply([], r.conditions.map(function (c) { return c.rows.slice(1).map(function (x) { return [c.title + ': ' + (x.value < 1 ? Math.round(x.value * 100) + ' % ' : x.value + ' ') + c.unit, pc(x.finish_pct), x.distance_m + ' m']; }); }))));
    } else {
      var a = r.show[0]; $('h1').textContent = 'Atlas dances for its judges'; $('.sub').textContent = 'The yellow figure is the captured human movement on Atlas’s body. The blue one is the simulated robot trying to follow it.';
      $('.ver').textContent = a.done_pct + '% of ' + a.attempts + ' attempts dance the whole ' + Math.round(a.of) + '-second show without falling, with the hands ' + a.hand_cm + ' cm from the dancer’s on average.';
      K([['Dance the whole show', a.done_pct + ' %'], ['Hands off by', a.hand_cm + ' cm'], ['Place off by', a.place_cm + ' cm'], ['Moves in the library', r.moves.length]]);
      H.push(tab('Move by move', ['Move', 'To the end', 'Hands off', 'Joints off'], r.moves.map(function (m) { return [moveName(m.key) + ' (' + m.seconds + ' s)', pc(m.done_pct), m.hand_cm + ' cm', m.arm_deg + '°']; })));
      H.push(tab('The show, when things go wrong', ['Case', 'To the end', 'Dances for', 'Hands off'], r.show.map(function (m) { return [m.title, pc(m.done_pct), m.seconds + ' of ' + m.of + ' s', m.hand_cm + ' cm']; })));
    }
    $('.tabs').innerHTML = H.join('');
  }
  function ingest() {
    var i = ctx.input('live') || {}, seen = 0; D.rows = []; D.clips = []; (i.stream || []).forEach(function (e) { var d = e.data || {}; if (e.channel === 'dance' && d.moves) D.moves = d.moves; if (e.channel === 'race') D.rows.push(d); if (e.channel === 'clip' && d.frames && d.frames.length > 10) { d.id = d.minutes; D.clips.push(d); } });
    if (P.film && !D.films.length) { var same = D.clips.filter(function (c) { return c.id === P.film.id; })[0]; if (same) { same.frames = P.film.frames; D.clips[D.clips.indexOf(same)] = P.film; } }
    var rs = ((ctx.input('results') || {}).files || []).filter(function (x) { return /^results_.*json$/.test(x.name); })[0], ky = rs ? (rs.id || rs.name) + ':' + rs.size : ''; if (rs && D.key !== ky) { D.key = ky; say('Loading the recordings…'); ctx.files.json(rs).then(function (q) { D.res = q; D.films = q.films; results(); bar(); pick(true); }).catch(function (e) { say('The results could not be read: ' + e.message); }); }
    if (!D.rows.length && !rs) { var f = ((ctx.input('results') || {}).files || []).filter(function (x) { return /^curve_.*json$/.test(x.name); })[0]; if (f) ctx.files.json(f).then(function (c) { D.rows = c.rows || []; all(); }); }
  }
  $$('.spd button').forEach(function (b) { b.onclick = function () { st.speed = +b.dataset.v; press(); save(); }; }); $$('.cam button').forEach(function (b) { b.onclick = function () { st.cam = b.dataset.v; orb.az = orb.el = 0; orb.k = 1; press(); save(); }; });
  function press() { $$('.spd button').forEach(function (b) { b.setAttribute('aria-pressed', +b.dataset.v === st.speed); }); $$('.cam button').forEach(function (b) { b.setAttribute('aria-pressed', b.dataset.v === st.cam); }); }
  $('.play').onclick = function () { P.on = !P.on; this.textContent = P.on ? 'Pause' : 'Play'; }; var sl = $('input[type=range]'); sl.oninput = function () { P.drag = 1; P.t = P.dur * sl.value / 1000; }; sl.onchange = function () { P.drag = 0; };
  press(); ingest(); all(); try { start3d(); requestAnimationFrame(draw); } catch (e) { say('This browser cannot draw in 3D: ' + e.message); }
  var tm = null; ctx.on('update', function () { if (tm) return; tm = setTimeout(function () { tm = null; ingest(); all(); pick(); }, 500); }); ctx.on('run', function () { ingest(); all(); pick(); }); ctx.on('resize', all);
  if (ctx.debug) ctx.debug.G = G, ctx.debug.P = P, ctx.debug.D = D;
}
