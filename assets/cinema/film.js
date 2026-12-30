// Atlas NY27, the film: the show drawn frame by frame, off line. Every frame is the mean of many pictures taken while the shutter is open: the robot and the camera move between them (motion blur), the
// eye moves over the opening of the lens (depth of field), the picture moves by less than a pixel (smooth edges), and the lamps move over their own size (soft shadows, light from everywhere).
window.film = async function (ctx) {
  var q = new URLSearchParams(location.search), FPS = +q.get('fps') || 30, N = +q.get('n') || 32, W = +q.get('w') || innerWidth, H = +q.get('h') || innerHeight, TALL = H > W, T = ctx.THREE, V = T.Vector3, BEAT = 0.6;
  var wait = function (ms) { return new Promise(function (k) { setTimeout(k, ms); }); }; while (!(ctx.debug.G && ctx.debug.G.ready)) await wait(100);
  var D = ctx.debug, G = D.G, S = D.S, P = D.P, r = G.r; window.requestAnimationFrame = function () { return 0; }; await wait(300);
  document.head.insertAdjacentHTML('beforeend', '<style>.wk>*:not(canvas){display:none!important}</style>');
  [].slice.call(document.querySelectorAll('button')).forEach(function (b) { if (/Pause Atlas/.test(b.textContent)) b.click(); });
  var clamp = function (x, a, b) { return Math.max(a, Math.min(b, x)); }, ease = function (x) { x = clamp(x, 0, 1); return x * x * (3 - 2 * x); }, end = G.end, len = end + 8, NF = Math.round(len * FPS), OFF = [0.97, -2.03], BL = G.lead + 120;
  // ── where the robot is, calm and smooth, for the camera to follow ──
  var M = Math.ceil(len * 50) + 1, rx = new Float32Array(M), ry = rx.slice(), rz = rx.slice(), rh = rx.slice(), i, k; for (i = 0; i < M; i++) { var x = Math.min(G.N - 1.001, i / 50 * G.fps), n = Math.floor(x), u = x - n, a = n * G.w1, g = function (j) { return G.F[a + j] + (G.F[a + j + G.w1] - G.F[a + j]) * u; }, on = i / 50 >= BL; rx[i] = g(0) - (on ? OFF[0] : 0); ry[i] = g(1) - (on ? OFF[1] : 0); rz[i] = g(2); rh[i] = Math.atan2(2 * (g(3) * g(6) + g(4) * g(5)), 1 - 2 * (g(5) * g(5) + g(6) * g(6))); }
  for (i = 1; i < M; i++) rh[i] = rh[i - 1] + Math.atan2(Math.sin(rh[i] - rh[i - 1]), Math.cos(rh[i] - rh[i - 1]));
  var iB = Math.round(BL * 50), smooth = function (A, s) { var o = new Float32Array(M), w = Math.round(s * 50 * 2.5); for (var i = 0; i < M; i++) { var t = 0, c = 0, lo = i < iB ? 0 : iB, hi = i < iB ? iB - 1 : M - 1; for (var j = -w; j <= w; j++) { var k = clamp(i + j, lo, hi), g = Math.exp(-j * j / (2 * (s * 50) * (s * 50))); t += A[k] * g; c += g; } o[i] = t / c; } return o; };
  var sx = smooth(rx, 0.32), sy = smooth(ry, 0.32), sz = smooth(rz, 0.25), sh = smooth(rh, 1.2), at = function (A, t) { var x = clamp(t * 50, 0, M - 1.001), n = Math.floor(x); return A[n] + (A[n + 1] - A[n]) * (x - n); };
  // ── the hall: where a camera may stand, and what would hide the robot ──
  var RACK = [[-20.6, 2.95, 7.95, 4.70], [-20.6, -4.70, 7.95, -2.95], [-0.45, 2.7, 1.55, 4.9], [8.2, 3.45, 9.2, 4.45], [-21.4, -2.85, -17.8, -1.90]];
  var hits = function (ax, ay, bx, by) { return RACK.some(function (q) { var lo = 0, hi = 1, ok = true; [[ax, bx - ax, q[0], q[2]], [ay, by - ay, q[1], q[3]]].forEach(function (z) { if (Math.abs(z[1]) < 1e-6) { if (z[0] < z[2] || z[0] > z[3]) ok = false; return; } var u = (z[2] - z[0]) / z[1], v = (z[3] - z[0]) / z[1]; lo = Math.max(lo, Math.min(u, v)); hi = Math.min(hi, Math.max(u, v)); }); return ok && lo < hi && hi > 0.01; }); };
  var free = function (x, y, out) { if (out) return Math.abs(x) < 9.3 && Math.abs(y) < 9.3; return x > -22.25 && x < 13 && y > -4.6 && y < 6.4 && !RACK.some(function (q) { return x > q[0] - 0.25 && x < q[2] + 0.25 && y > q[1] - 0.25 && y < q[3] + 0.25; }) && !(x < -22.6 && (Math.abs(y - 1) > 0.9 || x < -26.5)); };
  // ── the shots: beat of the music, kind. A kind: far, height of the eye, height it looks at, lens (mm), how much it turns, for the tall picture: far and lens ──
  var KIND = { wide: [4.6, 0.42, 0.95, 22, 0.35, 5.0, 25], low: [3.5, 0.24, 0.98, 21, -0.30, 4.2, 25], mid: [3.3, 1.18, 0.98, 27, 0.55, 3.9, 30], close: [2.35, 1.30, 1.18, 32, -0.35, 2.9, 34], wheels: [2.7, 0.20, 0.72, 23, 0.40, 3.3, 26], high: [4.4, 2.45, 0.80, 23, 0.40, 4.8, 25], orbit: [3.7, 0.95, 0.98, 25, 1.7, 4.4, 28], hero: [3.0, 0.34, 1.10, 22, 0.25, 3.7, 26] };
  var LIST = [[-12, 'enter'], [-7, 'come'], [-2.7, 'press'], [2.2, 'back'], [8, 'mid'], [16, 'low'], [24, 'orbit'], [32, 'wide'], [40, 'low'], [48, 'mid'], [56, 'orbit'], [64, 'hero'], [70, 'close'], [76, 'wide'], [84, 'wheels'], [92, 'low'], [100, 'mid'], [108, 'corr'], [117, 'turn'], [122, 'wide'], [130, 'mid'], [138, 'hero'], [144, 'high'], [152, 'low'], [160, 'wheels'], [166, 'orbit'], [174, 'wide'], [182, 'mid'], [190, 'dare'], [193.4, 'push'], [197.7, 'shake'], [200, 'blast'],
    [208, 'orbit'], [216, 'low'], [222, 'wheels'], [228, 'mid'], [236, 'hero'], [240, 'wide'], [248, 'wheels'], [256, 'orbit'], [264, 'low'], [268, 'wide'], [276, 'wheels'], [282, 'low'], [288, 'hero'], [292, 'high'], [300, 'wheels'], [308, 'orbit'], [316, 'mid'], [324, 'wide'], [331, 'count'], [344, 'wish'], [356, 'skylow'], [364, 'wish2'], [372, 'skyclose'], [380, 'wish'], [388, 'skylow'], [394, 'last']];
  var shots = LIST.map(function (l, i) { var t0 = G.lead + l[0] * BEAT, t1 = i + 1 < LIST.length ? G.lead + LIST[i + 1][0] * BEAT : len + 1; return { t0: t0, t1: t1, k: l[1], i: i }; }), last = null, rnd = (function (s) { return function () { s = (s * 16807) % 2147483647; return s / 2147483647; }; })(2027);
  shots.forEach(function (s) {                                       // for the free ones: the angle from which nothing hides the robot, in front of it, and well away from the angle before
    var K = KIND[s.k]; if (!K) { last = null; return; } var out = s.t0 >= BL - 0.01, best = null, mid = (s.t0 + s.t1) / 2; [1, 0.85, 0.72, 0.6, 0.5].forEach(function (f) { for (var sg = -1; sg < 2; sg += 2) for (var j = 0; j < 36; j++) {
      var a0 = j / 36 * 6.2832, d = (TALL ? K[5] : K[0]) * f, bad = 0, c = 0; for (var t = s.t0; t < s.t1; t += 0.12) { var u = (t - s.t0) / (s.t1 - s.t0), a = a0 + sg * K[4] * (u - 0.5), bx = at(sx, t), by = at(sy, t), ex = bx + d * Math.cos(a), ey = by + d * Math.sin(a); c++; if (!free(ex, ey, out)) bad += 1; if (!out && hits(bx, by, ex, ey)) bad += 2; }
      var h = Math.atan2(Math.sin(a0 - at(sh, mid)), Math.cos(a0 - at(sh, mid))), cost = bad / c * 260 + (1 - f) * 2.2 + Math.max(0, Math.abs(h) - 0.9) * 1.1 + 0.25 * rnd(); if (last !== null) { var z = Math.abs(Math.atan2(Math.sin(a0 - last), Math.cos(a0 - last))); cost += Math.max(0, 0.85 - z) * 3; } if (out) cost += 0.5 * (1 + Math.cos(a0 - Math.PI)) * 0.6; if (!best || cost < best[0]) best = [cost, a0, d, sg, bad / c]; } });
    s.a = best[1]; s.d = best[2]; s.sg = best[3]; s.bad = best[4]; last = s.a + s.sg * K[4] * 0.5;
  });
  window.SHOTS = shots;
  var noise = function (t, k) { return Math.sin(t * 1.7 + k) * 0.5 + Math.sin(t * 2.9 + k * 2.3) * 0.3 + Math.sin(t * 4.7 + k * 5.1) * 0.2; };
  function shotAt(t) { if (window.FORCE) return { t0: 0, t1: len, k: window.FORCE, i: 0 }; var s = shots[0]; for (var i = 0; i < shots.length; i++) if (t >= shots[i].t0 - 1e-6) s = shots[i]; return s; }
  // -> eye, what it looks at, lens (mm for a picture 36 mm wide), radius of the lens' opening (m), what is sharp (m away; 0: the robot)
  function cam(t, s) {
    var u = clamp((t - s.t0) / (s.t1 - s.t0), 0, 1), x = at(sx, t), y = at(sy, t), z = at(sz, t) - 0.83, K = KIND[s.k], e, g, l, ap = 0.012, foc = 0, b = (t - G.lead) / BEAT, dx = x + 58, dy = y, dl = Math.hypot(dx, dy), ux = dx / dl, uy = dy / dl, back = function (d, h, sd) { return [x + ux * d - uy * (sd || 0), y + uy * d + ux * (sd || 0), h]; };
    if (K) { var a = s.a + s.sg * K[4] * (u - 0.5), d = s.d; e = [x + d * Math.cos(a), y + d * Math.sin(a), K[1] + 0.12 * u]; g = [x, y, K[2] + z * 0.55]; l = TALL ? K[6] * 1.2 : K[3]; ap = s.k === 'close' ? 0.022 : 0.014; }
    else if (s.k === 'enter') { e = [-19.6 - 0.5 * u, 2.1 - 0.4 * u, 0.75]; g = [x, y, 1.0]; l = TALL ? 27 : 24; }
    else if (s.k === 'come') { e = [-16.0 - 0.3 * u, 0.6 - 0.35 * u, 1.25]; g = [x * 0.75 - 4.9, y * 0.75 - 0.45, 1.02]; l = TALL ? 28 : 25; }
    else if (s.k === 'press') { e = [-20.10 + 0.05 * u, -1.60, 1.34]; g = [-19.42, -1.97, TALL ? 1.05 : 0.985]; l = TALL ? 25 : 27; ap = 0.007; foc = 0.9; }
    else if (s.k === 'back') { e = [-16.1, 0.9 - 0.5 * u, 1.05]; g = [x - 0.2, y - 0.1, 1.05]; l = TALL ? 28 : 27; }
    else if (s.k === 'corr') { e = [x - (TALL ? 4.6 : 4.0) + 1.0 * u, y + 0.55 - 0.9 * u, 0.30 + 0.25 * u]; g = [x, y, 1.02]; l = TALL ? 31 : 23; ap = 0.014; }
    else if (s.k === 'turn') { var w = ease(u * 1.1); e = [-21.7 + 0.7 * w, 3.2 - 4.5 * w, 0.42 + 0.5 * w]; g = [x, y, 1.0]; l = TALL ? 25 : 21; ap = 0.012; }
    else if (s.k === 'dare') { e = [2.55 - 0.35 * u, 0.55, 1.15]; g = [0.45, 3.05, TALL ? 1.38 : 1.42]; l = TALL ? 30 : 26; }
    else if (s.k === 'push') { e = [1.42 - 0.08 * u, 2.62, 1.60]; g = [0.44, 3.22, 1.42]; l = TALL ? 25 : 27; ap = 0.008; foc = 1.05; }
    else if (s.k === 'shake') { e = [2.9, -0.1, 1.05]; g = [0.4, 2.9, 1.3]; l = TALL ? 25 : 21; }
    else if (s.k === 'blast') { var q = ease(u), a1 = -0.85 + 1.0 * q, d1 = (TALL ? 4.6 : 4.0) + 1.0 * q; e = [x + d1 * Math.cos(a1), y + d1 * Math.sin(a1), 0.7 + 0.9 * q]; g = [x, y, 1.25 - 0.2 * q]; l = TALL ? 22 : 19; }
    else if (s.k === 'cover') { if (TALL) { e = back(5.5, 0.22, 0.05); g = [x - ux * 3, y - uy * 3, 2.75]; l = 24.5; } else { var th = -0.235, vx = -ux * Math.cos(th) + uy * Math.sin(th), vy = -uy * Math.cos(th) - ux * Math.sin(th); e = back(2.6, 0.34, -1.95); g = [e[0] + vx * 5, e[1] + vy * 5, 2.05]; l = 18.5; } ap = 0.003; }
    else if (s.k === 'count') { e = back(6.6, 0.42); g = [x - ux * 3, y - uy * 3, TALL ? 2.45 : 2.55]; l = TALL ? 23 : 18; ap = 0.004; }
    else if (s.k === 'wish' || s.k === 'wish2') { var sd = s.k === 'wish' ? 0 : 1.6 * (u - 0.5); e = back((TALL ? 6.8 : 5.2) - 0.5 * u, 0.40 + 0.25 * u, sd); g = [x - ux * 3, y - uy * 3, TALL ? 2.75 : 2.62]; l = TALL ? 22.5 : 17.5; ap = 0.004; }
    else if (s.k === 'skylow') { e = back(TALL ? 4.3 : 3.5, 0.22, (s.i % 2 ? 1 : -1) * (1.0 - 1.1 * u) * (TALL ? 0.4 : 1)); g = [x - ux, y - uy, 1.45]; l = TALL ? 22 : 18; ap = 0.007; }
    else if (s.k === 'skyclose') { e = back(TALL ? 3.4 : 2.7, 0.75, (-0.9 + 0.9 * u) * (TALL ? 0.4 : 1)); g = [x, y, 1.32]; l = TALL ? 25 : 23; ap = 0.012; }
    else { var v = ease(u * 1.15); e = back((TALL ? 5.6 : 4.4) + 3.0 * v, 0.55 + 0.7 * v); g = [x - ux * 3, y - uy * 3, 1.75 + (TALL ? 1.35 : 1.1) * v]; l = (TALL ? 24 : 20) - (TALL ? 1.5 : 2.0) * v; ap = 0.005; }
    if (!K && t < BL) { /* in the hall these stand where they were put */ } else if (t >= BL) { e[0] = clamp(e[0], -9.35, 9.35); e[1] = clamp(e[1], -9.35, 9.35); }
    var ba = t - BL, sk = ba > -1.75 && ba < 1.8 ? (ba < 0 ? 0.013 * ease((ba + 1.75) / 1.2) : 0.075 * Math.exp(-ba * 2.4)) : 0, c = 0.006; e = [e[0] + c * noise(t, 0) + sk * Math.sin(t * 71), e[1] + c * noise(t, 3) + sk * Math.sin(t * 93 + 1), e[2] + c * noise(t, 7) + sk * Math.sin(t * 83 + 2)];
    return { e: new V(e[0], e[1], Math.max(0.10, e[2])), g: new V(g[0] + 0.5 * c * noise(t, 11), g[1], g[2] + 0.5 * c * noise(t, 13)), l: l, ap: ap, f: foc || Math.hypot(e[0] - x, e[1] - y, e[2] - 1.0) };
  }
  window.CAM = cam; window.SHOTAT = shotAt;
  // ── the light that comes from everywhere: for every picture from another direction ──
  G.r.shadowMap.type = T.PCFShadowMap; G.suns.forEach(function (l, i) { l.shadow.mapSize.set(4096, 4096); if (l.shadow.map) { l.shadow.map.dispose(); l.shadow.map = null; } l.shadow.radius = 1.2; });
  var sky = new T.DirectionalLight(0xffffff, 1); sky.castShadow = true; sky.shadow.mapSize.set(2048, 2048); sky.shadow.bias = -0.0008; sky.shadow.normalBias = 0.012; sky.shadow.autoUpdate = false; var sc = sky.shadow.camera; sc.left = sc.bottom = -8; sc.right = sc.top = 8; sc.near = 0.5; sc.far = 40; G.s.add(sky, sky.target); G.sky = sky;
  D.stand(20); D.frame(performance.now());
  var hal = function (i, b) { var f = 1, r = 0; while (i > 0) { f /= b; r += f * (i % b); i = Math.floor(i / b); } return r; };
  // the sum of the pictures, in light, not in screen values; then the film: contrast, corners, grain
  var HF = T.FloatType, acc = new T.WebGLRenderTarget(W, H, { type: HF, depthBuffer: false }), quad = new T.Mesh(new T.PlaneGeometry(2, 2)), qs = new T.Scene(), qc = new T.OrthographicCamera(-1, 1, 1, -1, 0, 1); quad.frustumCulled = false; qs.add(quad);
  var VS = 'varying vec2 u;void main(){u=uv;gl_Position=vec4(position.xy,0.,1.);}', add = new T.ShaderMaterial({ uniforms: { t: { value: null }, b: { value: null }, k: { value: 1 }, w: { value: 1 } }, vertexShader: VS, fragmentShader: 'uniform sampler2D t,b;uniform float k,w;varying vec2 u;void main(){vec3 c=min(texture2D(t,u).rgb,vec3(40.));gl_FragColor=vec4((c+texture2D(b,u).rgb*k)*w,1.);}', depthTest: false, depthWrite: false, transparent: true, blending: T.CustomBlending, blendSrc: T.OneFactor, blendDst: T.OneFactor });
  var fin = new T.ShaderMaterial({ uniforms: { t: { value: acc.texture }, dark: { value: 0 }, white: { value: 0 }, sd: { value: 0 }, a: { value: W / H } }, vertexShader: VS, fragmentShader: 'uniform sampler2D t;uniform float dark,white,sd,a;varying vec2 u;float h(vec2 p){vec3 q=fract(vec3(p.xyx)*.1031);q+=dot(q,q.yzx+33.33+sd);return fract((q.x+q.y)*q.z);}void main(){vec2 v=(u-.5)*vec2(min(a,1.),min(1./a,1.));vec3 c=texture2D(t,u).rgb;c*=1.-.55*smoothstep(.18,.62,dot(v,v)*2.);gl_FragColor=vec4(c,1.);\n#include <tonemapping_fragment>\n#include <colorspace_fragment>\nvec3 g=gl_FragColor.rgb;g=mix(g,g*g*(3.-2.*g),.16);float l=dot(g,vec3(.3,.6,.1)),n=h(gl_FragCoord.xy)+h(gl_FragCoord.xy+71.)-1.;g+=n*.020*(1.-.6*l);g=mix(g,vec3(1.,.97,.9),white);gl_FragColor=vec4(g*(1.-dark),1.);}', depthTest: false, depthWrite: false });
  function sunJitter(k, out) { G.suns.forEach(function (l) { var a = hal(k + 1, 5) * 6.283, r = Math.sqrt(hal(k + 1, 7)) * (out ? 0.16 : 0.10); l.userData.j = [r * Math.cos(a), r * 0.4 * Math.sin(a), r * Math.sin(a)]; l.position.x += l.userData.j[0]; l.position.y += l.userData.j[1]; l.position.z += l.userData.j[2]; l.updateMatrixWorld(); l.target.updateMatrixWorld(); l.shadow.needsUpdate = l.intensity > 0; }); }
  function still(k, n, t, out) {                                     // the k-th picture of n, at moment t of the shutter
    D.stand(t); G.suns.forEach(function (l) { var z = l.userData; if (!out) l.position.copy(z.p); }); sunJitter(k, out);
    var a = hal(k + 1, 3) * 6.283, z = Math.sqrt(1 - hal(k + 1, 2) * 0.93), h = Math.sqrt(1 - z * z), bp = G.bot.position; sky.target.position.set(bp.x, bp.y, 0.4); sky.position.set(bp.x + 20 * h * Math.cos(a), bp.y + 20 * h * Math.sin(a), 0.4 + 20 * z); sky.target.updateMatrixWorld(); sky.updateMatrixWorld(); sky.shadow.needsUpdate = true;
    if (out) { sky.color.set(0x8ea4dc); sky.intensity = 0.24; G.hemi.intensity = 0.055; } else { sky.color.set(0xe6ecf2); sky.intensity = 0.95; G.hemi.intensity = 0.15; }
  }
  // one frame of the film, posted to the machine as plain pixels
  var buf = new Uint8Array(W * H * 4), bloom = 0.13, prevShot = null;
  async function draw(f, dry) {
    var t0 = f / FPS, s = shotAt(t0), out = t0 >= BL, shut = 0.5 / FPS, n = N; r.setClearColor(0, 1); r.setRenderTarget(acc); r.clear(); r.setRenderTarget(null);
    if (D.st) D.st.lens = true; G.L.has = false; for (var k = 0; k < n; k++) {
      var t = t0 + shut * ((k + 0.5) / n - 0.5); if (t0 >= s.t0 && t < s.t0) t = s.t0; if (out && t < BL) t = BL; t = Math.max(0, t); var c = cam(t, s); P.x = c.e.x; P.y = c.e.y; P.z = c.e.z; still(k, n, t, out);
      var C = G.c, tw = new V().subVectors(c.g, c.e).normalize(), right = new V().crossVectors(tw, new V(0, 0, 1)).normalize(), upv = new V().crossVectors(right, tw), an = hal(k + 1, 2) * 6.2832 * 7, ra = c.ap * Math.sqrt((k + 0.5) / n), e = c.e.clone().addScaledVector(right, ra * Math.cos(an)).addScaledVector(upv, ra * Math.sin(an)), fp = c.e.clone().addScaledVector(tw, c.f);
      C.aspect = W / H; C.fov = 2 * Math.atan(18 / c.l / (TALL ? 1.62 * C.aspect : C.aspect)) * 57.29578; if (TALL) C.fov = 2 * Math.atan(18 / (c.l * 1.62) / C.aspect) * 57.29578; C.position.copy(e); C.up.set(0, 0, 1); C.lookAt(fp); C.setViewOffset(W, H, hal(k + 1, 2) - 0.5, hal(k + 1, 3) - 0.5, W, H); C.updateProjectionMatrix(); C.updateMatrixWorld();
      D.light(); add.uniforms.t.value = G.L.rt.texture; add.uniforms.b.value = G.L.d[0][1].texture; add.uniforms.k.value = bloom; add.uniforms.w.value = 1 / n; quad.material = add; var ac = r.autoClear; r.autoClear = false; r.setRenderTarget(acc); r.render(qs, qc); r.autoClear = ac;
    }
    G.c.clearViewOffset(); var ba = t0 - BL; fin.uniforms.white.value = ba >= 0 && ba < 1.5 ? Math.exp(-ba * 4.6) * 0.85 : 0; fin.uniforms.dark.value = Math.max(ease((t0 - end + 1.6) / 4.2), 1 - ease(t0 / 0.9)); fin.uniforms.sd.value = (f * 0.618) % 1 * 40; r.toneMappingExposure = (out ? 1.14 : 0.74) * (s.k === 'push' ? 0.72 : 1); quad.material = fin; r.setRenderTarget(null); r.render(qs, qc);
    if (dry) return; var gl = r.getContext(); gl.readPixels(0, 0, W, H, gl.RGBA, gl.UNSIGNED_BYTE, buf); await fetch('/frame?f=' + f, { method: 'POST', body: buf });
  }
  window.draw = draw; window.NF = NF; window.LEN = len;
  window.go = async function (a, b, step) { for (var f = a; f <= b; f += step || 1) await draw(f); return 'done'; };
  // driven by the machine: it asks for a frame, draws it, sends it, until there is none
  if (q.get('drive')) { await fetch('/log', { method: 'POST', body: 'ready ' + JSON.stringify({ frames: NF, w: r.domElement.width, h: r.domElement.height, gpu: (function () { var g = r.getContext(), e = g.getExtension('WEBGL_debug_renderer_info'); return e ? g.getParameter(e.UNMASKED_RENDERER_WEBGL) : '?'; })() }) }); for (;;) { var j = await (await fetch('/next')).json(); if (!(j.f >= 0)) break; if (j.n) N = j.n; window.FORCE = j.c ? 'cover' : null; await draw(j.f); } }
  window.READY = true;
};
