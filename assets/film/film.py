"""Atlas and the red button: the film. The recording of the simulated robot (show.json.gz), drawn by Blender's path tracer.
   python film.py out_dir first last step width samples [CPU|GPU]      (frames of 30 a second)"""
import bpy, bmesh, json, gzip, math, random, sys, os, numpy as np
from mathutils import Matrix, Vector, Quaternion, Euler
from film_base import *
from film_house import *
from film_roof import *
# ══ the film ═════════════════════════════════════════════════════════════════════════════════════════════════════════
def ease(x): x = min(max(x, 0.0), 1.0); return x * x * (3 - 2 * x)
def mixv(a, b, k): return [x + (y - x) * k for x, y in zip(a, b)]
LOOK = {'Guitar solo': ('#ff3048', '#2f6bff'), 'Locking': ('#10b8a0', '#2f7bff'), 'The robot': ('#3f8cff', '#b0d4ff'), 'Skating': ('#6cc8ff', '#1d5cff'), 'House': ('#ff2f3c', '#ff8a3d'), '360° in the air': ('#ffc766', '#ff3048'), 'Shuffle': ('#14c8b0', '#ff4a4a'), 'To the button': ('#ff2a24', '#2f6bff'), 'The red button': ('#ff2018', '#ff2018'), 'Countdown': ('#ff2018', '#ffb95a')}; REST = (('#ffc766', '#ff4a4a'), ('#3f8cff', '#14c8b0'), ('#ff8a3d', '#c2244a'))
CUT = [[0, 'photo'], [10, 'chase'], [16, 'shelf'], [24.5, 'lowrun'], [32, 'stop'], [40, 'groove'], [45.5, 'blast'], [54, 'reveal'], [60, 'orbit'], [64, 'low'], [72, 'close'], [80, 'track'], [88, 'top'], [92, 'back'], [96, 'dolly'], [104, 'jump'], [108, 'jump2'], [112, 'wheels'], [116, 'close'], [120.4, 'ride'], [128, 'button'], [130.8, 'press'], [133.6, 'digits'], [139, 'count'], [144, 'mid'], [152, 'jump'], [156, 'jump2'], [160, 'orbit'], [168, 'low'], [174, 'track'], [182, 'far'], [187, 'back'], [192, 'close'], [200, 'low'], [204, 'last']]
def shot(t, x, y):
    """-> eye, target, lens (mm, 36 mm wide), aperture, number of the cut"""
    b = t / BEAT; k = max(i for i, c in enumerate(CUT) if b >= c[0] - 1e-6); n = CUT[k + 1][0] if k + 1 < len(CUT) else 214; u = min(max((b - CUT[k][0]) / (n - CUT[k][0]), 0), 1); q = CUT[k][1]; C, S = math.cos, math.sin
    if q == 'photo': r = ((-10.9, .15, 1.62 - .12 * u), (x - .4, y * .8, .78 + .12 * u), 24, 4.0)
    elif q == 'chase': r = ((x - 3.3, y - .9, 1.55), (x + 1.8, y + .2, .92), 26, 3.5)
    elif q == 'shelf': a = .05 + .75 * u; r = ((x + 2.7 * C(a), y + 2.4 * S(a) - .3, 1.35), (x + .1, y + .1, 1.06), 34, 2.8)
    elif q == 'lowrun': r = ((x + 3.1, y * .5 - .8, .30), (x, y, .85), 27, 3.2)
    elif q == 'stop': r = ((6.6 - 1.4 * u, -1.6 + 2.0 * u, 2.9 - 1.5 * ease(u)), (x, y, .95), 32, 3.5)
    elif q == 'groove': a = .5 - .6 * u; r = ((x + 3.0 * C(a), y + 3.0 * S(a), 1.2), (x, y, 1.0), 34, 2.8)
    elif q == 'blast': r = ((7.2 + 2.6 * ease(u * 1.2 - .2), -.8 - 1.6 * u, 1.25 + .9 * ease(u)), (x * .5, y * .5, 1.35 + .5 * u), 25, 6.0)
    elif q == 'reveal': a = -.35 + .95 * ease(u); d = 9.0 + 2.6 * u; r = ((.6 + d * C(a), d * S(a), 1.5 + 2.4 * ease(u)), (x * .6, y * .6, 1.35 - .3 * u), 26, 5.6)
    elif q == 'low': r = ((x + 4.2 - .5 * u, y - 1.7 + 1.9 * u, .34), (x - .6, y * .9, 1.25), 27, 3.5)
    elif q == 'close': a = -.55 + .9 * u; r = ((x + 2.7 * C(a), y + 2.7 * S(a), 1.25), (x, y, 1.02), 34, 2.8)
    elif q == 'wheels': a = .8 - 1.2 * u; r = ((x + 3.0 * C(a), y + 3.0 * S(a), .20), (x, y, .88), 28, 3.2)
    elif q == 'orbit': a = -1.1 + 2.0 * u; r = ((x + 5.6 * C(a), y + 5.6 * S(a), 1.45), (x, y, 1.12), 32, 3.5)
    elif q == 'track': a = .75 - 1.5 * u; r = ((x + 4.3 * C(a), y + 4.3 * S(a), .55), (x, y, 1.0), 26, 3.5)
    elif q == 'jump': r = ((x + 3.7, y - 1.5 + .5 * u, .32), (x, y, 1.22), 25, 3.5)
    elif q == 'jump2': r = ((x + 3.0, y + 2.6 - .5 * u, .60), (x, y, 1.18), 25, 3.5)
    elif q == 'dolly': r = ((x + 5.2, y - 3.6 + 7.2 * ease(u), .95), (x, y, 1.05), 32, 3.2)
    elif q == 'top': a = .6 * u; r = ((x + 4.6 * C(a) + .6, y + 4.6 * S(a) - .6, 5.4 + 1.4 * u), (x - .9, y * .8, .2), 27, 4.5)
    elif q == 'back': r = ((x - 3.4, y + 1.6 - 2.6 * u, 1.75), (x + 2.6, y * .6, .75), 26, 3.5)
    elif q == 'ride': r = ((3.9 - .5 * u, min(y + 2.6, -3.2), .75), (x, y - .4, .98), 27, 3.5)
    elif q == 'button': r = ((3.0 - .5 * u, -9.5 + .4 * u, 1.30), (.42, -8.55, .98), 36, 2.6)
    elif q == 'press': r = ((1.20 - .12 * u, -9.36 + .05 * u, 1.00), (.35, -8.82, .915), 46, 2.6)
    elif q == 'digits': r = ((3.9 - .5 * u, -9.4 + .5 * u, .85), (-6, -5.6 + .6 * u, 3.1), 24, 5.6)
    elif q == 'count': r = ((6.4 + .5 * u, .5 - .9 * u, .42), (-6, 0, 3.7), 24, 5.6)
    elif q == 'mid': r = ((7.6 + 2.6 * ease(u), -2.4 + 3.8 * u, .62 + .4 * u), (-6, 0, 4.1), 22, 5.6)
    elif q == 'mid2': r = ((8.6 - 1.5 * u, 3 - 4.5 * u, .5), (-6, 0, 3.4), 23, 5.6)
    elif q == 'far': a = .5 - .9 * ease(u); r = ((23 * C(a), 23 * S(a), 6.4), (-8, 0, 2.6), 28, 8.0)
    else: u = ease(u); r = ((7.0 + 13 * u, .6 - .6 * u, .9 + 3.0 * u), (-2 - 4 * u, 0, 1.8 + 4.4 * u), 25, 8.0)
    if b >= 48 and q not in ('button', 'press', 'digits', 'count', 'mid', 'far', 'last'):                                                    # the camera stays on the pad
        (ex, ey, ez), h = r[0], math.hypot(r[0][0], r[0][1]); m = min(1, 12.2 / max(h, .1)); r = ((ex * m, ey * m, ez),) + r[1:]
    return r + (k,)
class Film:
    def __init__(s, show, frames, night=None):
        reset(); s.A = Atlas_after(show); t = [f / FPS for f in frames]; s.house = any(a < BLAST + 6 for a in t); s.night = any(a >= BLAST - .1 for a in t)
        if s.house: K, I = pieces(); swarm(K, I); light_house()
        NIGHT['show'] = s.A.d; h = s.A.palm(PRESS_B * .6 + .1); s.A.d['button'].update(x=h.x, y=h.y, z=h.z)          # the post stands where the robot's palm comes down
        if s.night: roof(); NIGHT['key'].visible_glossy = False; drones(); sparks_(); s.pool = [point('burst%d' % i) for i in range(9)]
        s.flash = point('flash'); s.flash.data.shadow_soft_size = .5; S = bpy.context.scene; c = bpy.data.cameras.new('cam'); s.cam = obj(c, None, 'cam'); S.camera = s.cam; c.clip_end = 6000; c.clip_start = .05; c.sensor_width = 36; c.dof.use_dof = True; c.dof.aperture_blades = 8; s.cam.rotation_mode = 'QUATERNION'; s.path(); fr = sorted({g for f in frames for g in (f - 1, f, f + 1)}); s.A.key(fr)
        if len(frames): s.camkeys(frames)
    def path(s):
        """the camera, smoothed, for every frame of the film"""
        N = int(136 * FPS) + 4; s.C = []; ls = None; was = None; e = g = None
        for f in range(-2, N):
            t = max(0, f / FPS); r = s.A.row(t); p = (r[0], r[1]); ls = p if ls is None else mixv(ls, p, 1 - math.exp(-9 / FPS)); E_, T_, L_, F_, k = shot(t, *ls)
            if CUT[k][1] in ('button', 'press'): h = NIGHT['show']['button']; o = (h['x'] - .298, h['y'] + 8.865, h['z'] - .891); E_, T_ = tuple(a + c for a, c in zip(E_, o)), tuple(a + c for a, c in zip(T_, o))          # (these two are framed on the button)
            if k != was: e, g = E_, T_
            else: e, g = mixv(e, E_, 1 - math.exp(-9 / FPS)), mixv(g, T_, 1 - math.exp(-9 / FPS))
            was = k; q = t - BLAST; sh = (.010 * ease((q + 2.4) / 2.4) if q < 0 else .055 * math.exp(-q * 2.4)) if -2.4 < q < 1.8 else .022 * math.exp(-(t - MID) * 4) if MID < t < MID + 1 else 0.0; w = lambda a, b: math.sin(t * a + b)
            h = Vector((0, .0055 * (w(1.7, 0) + .6 * w(3.1, 2)) + sh * w(71, 0), .0045 * (w(2.1, 1) + .5 * w(4.3, 0)) + sh * w(93, 1))); s.C.append((Vector(e) + h, Vector(g) + h * .5, L_, F_, k, (r[0], r[1], 1.0)))
    def camkeys(s, frames):
        c = s.cam; last = None
        for f in sorted({g for f in frames for g in (f - 1, f, f + 1)}):
            e, g, *_ , k, p = s.C[f + 2]; q = (g - e).to_track_quat('-Z', 'Y')
            if last and q.dot(last) < 0: q.negate()
            last = q; c.location, c.rotation_quaternion = e, q; c.keyframe_insert('location', frame=f); c.keyframe_insert('rotation_quaternion', frame=f)
        linear(c)
        for cu in curves(c):                                            # a cut is a cut: no motion between two shots
            for k in cu.keyframe_points:
                i = int(k.co[0]) + 2
                if i + 1 < len(s.C) and s.C[i][4] != s.C[i + 1][4]: k.interpolation = 'CONSTANT'
    def set(s, f):
        """everything that changes and is not a key: lights, colours, the lens, the drones"""
        t = f / FPS; b = t / BEAT; beat = b % 1; a = t - BLAST; out = a >= 0; S = bpy.context.scene; S.frame_set(f); e, g, L_, F_, k, p = s.C[f + 2]; c = s.cam.data; c.lens = L_; c.dof.aperture_fstop = F_; look = max(.4, (Vector(p) - e).length); c.dof.focus_distance = look; cut = s.C[f + 1][4] != k; S.render.use_motion_blur = not cut
        kick = (1 - beat) ** 2.5; trem = 1.0 if a < -2.4 or out else (1 - .5 * ease((a + 2.4) / 1.6)) * (1.0 if math.sin(t * 57) * math.sin(t * 23.7) > .1 else .22); bang = math.exp(-a * 4.2) if out else 0.0
        if s.house:
            for n, o in HOUSE.items(): o.data.energy = s.base.setdefault(n, o.data.energy) * (trem if not out else 0.0)
            for n, m in (('lamp', 9), ('panel', .9), ('trees', 1.3), ('tubel', 22), ('corrw', 1.5)):
                for nd in MAT[n].node_tree.nodes:
                    if nd.type == 'EMISSION': nd.inputs[1].default_value = m * (trem if not out else 0.0)
            q = bpy.data.collections.get('pieces'); q.hide_render = a > 7.0
        if s.night: NIGHT['col'].hide_render = not out
        if s.night and out and s.w != 1: world(True); s.w = 1
        if not out and s.w != 0: world(False); s.w = 0
        s.flash.location = (0, 0, 1.9); s.flash.data.energy = 52000 * math.exp(-a * 9) if out and a < .9 else 0; s.flash.data.color = (1, .80, .55)
        mk = [m for m in s.A.d['marks'] if m['at'] <= t + .01][-1]['title']; lk = [lin(h) for h in LOOK.get(mk, REST[int(b / 8) % 3])]; nt = ease(a / .8) if out else 0; dim = .5 if PRESS * BEAT < t < MID else 1.0
        if s.night:
            for i, o in enumerate(NIGHT['rim']): o.data.energy = nt * dim * (330 + 420 * kick); o.data.color = lk[i]; o.rotation_euler = (Vector((p[0], p[1], .9)) - o.location).to_track_quat('-Z', 'Y').to_euler()
            q = Vector((e[0] - p[0], e[1] - p[1])); q = q.normalized() if q.length > .3 else Vector((1, 0)); o = NIGHT['key']; o.location = (p[0] + 3.6 * (q.x * .78 + q.y * .62), p[1] + 3.6 * (q.y * .78 - q.x * .62), 3.5); o.data.energy = nt * 60 * dim; o.rotation_euler = (Vector((p[0], p[1], 1.0)) - o.location).to_track_quat('-Z', 'Y').to_euler()          # a soft light that walks with the camera, on the robot only
            NIGHT['fill'].data.energy = nt * 430 * dim; NIGHT['fill'].rotation_euler = (Vector((p[0], p[1], .8)) - NIGHT['fill'].location).to_track_quat('-Z', 'Y').to_euler(); NIGHT['warm'].data.energy = 60 * nt; NIGHT['moon'].data.energy = .14 * nt
            nd = MAT['gled'].node_tree.nodes['e']; nd.inputs[1].default_value = 14 + 22 * kick; bc = .5 + .5 * math.sin(t * 2.6); [setattr(n.inputs[1], 'default_value', 4 + 40 * bc ** 3) for n in MAT['beacon'].node_tree.nodes if n.type == 'EMISSION']
            NIGHT['sock'].rotation_euler = (0, .05 * math.sin(t * 1.9), .55 + .10 * math.sin(t * 1.1) + .05 * math.sin(t * 2.7))
            nb = MAT['button'].node_tree.nodes['b']; lit = PRESS_B - .05 < b < 144; nb.inputs['Emission Strength'].default_value = .9 if lit else .25 + .3 * kick; NIGHT['button'].location.z = NIGHT['rest'] - .008 * (ease((b - PRESS_B + .12) / .12) - ease((b - PRESS_B - 1.0) / .3))
            drones_at(b); live = sorted(((t - q[0], q) for q in BOOM if 0 <= t - q[0] < 1.5), key=lambda z: z[0])[:9]
            for i, o in enumerate(s.pool):
                if i < len(live): d, q = live[i]; o.location = q[1]; o.data.color = q[2]; o.data.energy = 9.0e4 * q[3] * math.exp(-d * 2.6)
                else: o.data.energy = 0
        ring = MAT['ring'].node_tree.nodes['ring']; ring.inputs[1].default_value = 10.0 + 4 * kick * out; S.view_settings.exposure = -.20 + (1.10 if out else 0) - .5 * bang
    base = {}; w = None
PRESS_B = 132
def Atlas_after(show): materials(); cell_materials(); a = Atlas(show); a.name(); return a
def point(n): l = bpy.data.lights.new(n, 'POINT'); l.energy = 0; l.shadow_soft_size = 1.2; return obj(l, None, n)
# ── fireworks: every spark's path is a formula of the time ──
BOOM = []
def sparks_():
    r = np.random.default_rng(2027); pal = [lin(h) for h in ('#ffcf66', '#ffffff', '#ff3d4e', '#3c8bff', '#2fd98a', '#ff8d2d', '#b97bff', '#4fe0ff')]; P, U, C, T, K, D = [], [], [], [], [], []; BOOM.clear()          # each spark is drawn as the piece of its path of the last D seconds: a streak of light
    def burst(t, x, y, z, c, n, sp, c2, big=1.0):
        kind = r.random(); ring, wil = kind < .13, kind > .66; BOOM.append((t, (x, y, z), c if not wil else pal[0], (sp / 26) ** 1.5 * big)); a = r.random(n) * 2 * np.pi; b = .06 * (r.random(n) - .5) if ring else np.arcsin(2 * r.random(n) - 1); v = sp * (1.05 if ring else .70 + .34 * r.random(n)); u = np.stack([v * np.cos(b) * np.cos(a), v * np.cos(b) * np.sin(a), v * (.5 * np.sin(a) if ring else np.sin(b))], 1); k1 = .62 + .3 * r.random(n) if wil else .95 + .7 * r.random(n); t1 = t + r.random(n) * .05; pick = r.random(n) < .25
        seg, dt = (6, .085) if wil else (3, .050)
        for j in range(seg): br = (.66 if wil else .42) ** j; D.append(np.full(n, dt)); P.append(np.tile((x, y, z), (n, 1))); U.append(u); C.append(np.where((pick & (not wil))[:, None], c2, pal[0] if wil else c) * br); T.append(t1 + j * dt); K.append(np.stack([k1, np.full(n, 1.35), np.full(n, 5.0 if wil else 3.2)], 1))
        m = 12; D.append(np.full(m, .05)); P.append(np.tile((x, y, z - 30), (m, 1))); U.append(np.c_[np.zeros((m, 2)), np.full(m, 38.5)]); C.append(np.tile(np.array(pal[0]) * .5, (m, 1)) * (.8 ** np.arange(m))[:, None]); T.append(t - 1.15 + np.arange(m) * .05); K.append(np.tile((1.7, .75, 0), (m, 1)))
    pk = lambda: pal[r.integers(8)]
    for i in range(9): burst(MID + .03 + (i % 5) * .12, -66 - r.random() * 25, (i - 4) * 15, 7 + r.random() * 5 if i % 2 else 43 + r.random() * 9, pk(), 130, 24 + r.random() * 9, (1, 1, 1), 1.2)
    t, i, end = MID + 1.2, 0, END + 5
    while t < end:
        bar, fin = (t / BEAT) % 4 < .7, t > end - 8; sd = 1 if i % 2 else -1; wr = t < MID + 25; hi = wr and r.random() < .35; i += 1; burst(t, -52 - r.random() * 62, sd * (r.random() * 45 if hi else 46 + r.random() * 30 if wr else 4 + r.random() * 62), 45 + r.random() * 12 if hi else 6 + r.random() * 38, pk(), 120 if fin else 100, 19 + r.random() * 14, pk())
        if i % 5 == 0: burst(t + .1, 45 + r.random() * 40, (r.random() - .5) * 120, 12 + r.random() * 26, pk(), 90, 20 + r.random() * 8, pk())
        t += .17 if fin else .2 if bar else .42
    P, U, C, T, K, D = map(np.concatenate, (P, U, C, T, K, D)); me = bpy.data.meshes.new('sparks'); me.from_pydata(P.tolist(), [], [])
    for k, a in {'vel': U, 'col': C, 'k': K}.items(): at = me.attributes.new(k, 'FLOAT_VECTOR', 'POINT'); at.data.foreach_set('vector', np.asarray(a, np.float32).ravel())
    at = me.attributes.new('t0', 'FLOAT', 'POINT'); at.data.foreach_set('value', np.asarray(T, np.float32)); at = me.attributes.new('dt', 'FLOAT', 'POINT'); at.data.foreach_set('value', np.asarray(D, np.float32)); bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1); src = bpy.data.meshes.new('spark'); bm.to_mesh(src); bm.free()
    MAT['spark'] = material('spark', lambda t: t.add('ShaderNodeAddShader', _0=t.add('ShaderNodeEmission', Color=t.attr('glow'), Strength=38.0), _1=t.add('ShaderNodeBsdfDiffuse', Color=(.8, .8, .8, 1))));          # (a little diffuse white, so that the noise filter sees the thin streaks as things of their own)
    src.materials.append(MAT['spark']); so = bpy.data.objects.new('spark', src)
    g = bpy.data.node_groups.new('sparks', 'GeometryNodeTree'); g.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry'); g.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry'); t = Tree(g); gi, go = t.n.new('NodeGroupInput'), t.n.new('NodeGroupOutput')
    def na(name, ty): n = t.n.new('GeometryNodeInputNamedAttribute'); n.data_type = ty; n.inputs[0].default_value = name; return n.outputs[0]
    age = t.m('SUBTRACT', t.add('GeometryNodeInputSceneTime', out='Seconds'), na('t0', 'FLOAT')); de = t.n.new('GeometryNodeDeleteGeometry'); de.domain = 'POINT'; t.l.new(gi.outputs[0], de.inputs[0]); k = t.sep(na('k', 'FLOAT_VECTOR')); fade = t.m('EXPONENT', t.m('MULTIPLY', t.m('MULTIPLY', k[0], age), -1.0)); t.put(de.inputs['Selection'], t.m('MAXIMUM', t.m('LESS_THAN', age, 0.0), t.m('LESS_THAN', fade, .05)))
    def off(ag): dr = t.m('DIVIDE', t.m('SUBTRACT', 1.0, t.m('EXPONENT', t.m('MULTIPLY', t.m('MULTIPLY', k[1], ag), -1.0))), k[1]); return t.vm('ADD', t.vm('SCALE', na('vel', 'FLOAT_VECTOR'), scale=dr), t.com(0.0, 0.0, t.m('MULTIPLY', t.m('MULTIPLY', k[2], t.m('MULTIPLY', ag, ag)), -.5)))
    o1, o0 = off(t.m('ADD', age, na('dt', 'FLOAT'))), off(t.m('MAXIMUM', age, 0.0)); way = t.vm('SUBTRACT', o1, o0); ln = t.n.new('ShaderNodeVectorMath'); ln.operation = 'LENGTH'; t.put(ln.inputs[0], way); sp = t.n.new('GeometryNodeSetPosition'); t.l.new(de.outputs[0], sp.inputs['Geometry']); t.put(sp.inputs['Offset'], t.vm('SCALE', t.vm('ADD', o1, o0), scale=.5))
    def keep(geo, name, ty, v): q = t.n.new('GeometryNodeStoreNamedAttribute'); q.data_type = ty; q.domain = 'POINT'; t.l.new(geo, q.inputs[0]); q.inputs['Name'].default_value = name; t.put(q.inputs['Value'], v); return q.outputs[0]
    al = t.n.new('FunctionNodeAlignRotationToVector'); al.axis = 'Z'; t.put(al.inputs['Vector'], na('way', 'FLOAT_VECTOR')); before = keep(keep(de.outputs[0], 'way', 'FLOAT_VECTOR', way), 'long', 'FLOAT', ln.outputs['Value']); t.l.new(before, sp.inputs['Geometry'])
    oi = t.n.new('GeometryNodeObjectInfo'); oi.inputs[0].default_value = so; mp = t.n.new('GeometryNodeMeshToPoints'); t.l.new(sp.outputs[0], mp.inputs[0]); st_ = t.n.new('GeometryNodeStoreNamedAttribute'); st_.data_type = 'FLOAT_VECTOR'; st_.domain = 'POINT'; t.l.new(mp.outputs[0], st_.inputs[0]); st_.inputs['Name'].default_value = 'glow'; t.put(st_.inputs['Value'], t.vm('SCALE', na('col', 'FLOAT_VECTOR'), scale=fade)); io = t.n.new('GeometryNodeInstanceOnPoints'); t.l.new(st_.outputs[0], io.inputs['Points']); t.l.new(oi.outputs['Geometry'], io.inputs['Instance']); sz = t.m('ADD', .050, t.m('MULTIPLY', fade, .085)); t.put(io.inputs['Scale'], t.com(sz, sz, t.m('ADD', sz, t.m('MULTIPLY', na('long', 'FLOAT'), .5)))); t.l.new(al.outputs[0], io.inputs['Rotation']); t.l.new(io.outputs[0], go.inputs[0]); o = obj(me, NIGHT['col'], 'sparks'); m = o.modifiers.new('fly', 'NODES'); m.node_group = g
# ── a thousand drones that write in the sky ──
DR = {}
def drones():
    import cv2
    n = 1000; rn = np.random.default_rng(4)
    def word(w, size, wide):
        im = np.zeros((200, 480), np.uint8); f = cv2.FONT_HERSHEY_SIMPLEX; sc = size / 30.; th = max(1, int(size * .115)); (a, b), _ = cv2.getTextSize(w, f, sc, th); cv2.putText(im, w, ((480 - a) // 2, (200 + b) // 2), f, sc, 255, th, cv2.LINE_AA); g = 3.0
        while True:
            g += .1; yy, xx = np.meshgrid(np.arange(0, 200, g), np.arange(0, 480, g), indexing='ij'); on = im[yy.astype(int), xx.astype(int)] > 128
            if on.sum() <= n: break
        q = np.stack([xx[on], yy[on]], 1)[np.arange(n) % on.sum()]; return np.stack([np.full(n, -58.), (q[:, 0] - 240) * wide / 480, 23 + (100 - q[:, 1]) * wide / 480], 1)
    gr = np.stack([-70 - rn.random(n) * 30, (rn.random(n) - .5) * 150, -45 - rn.random(n) * 40], 1); i = np.arange(n); a = i * 2.39996; rr = 24 * np.sqrt(i / n); cl = np.stack([np.full(n, -58.), rr * np.cos(a) * 1.35, 23 + rr * np.sin(a) * .55], 1); c0 = 134
    DR['at'] = [(0, gr), (118, gr), (127, cl)] + [(c0 + k * 2 + .7, word(d, 148, 62)) for k, d in enumerate('54321')] + [(145.2, word('2027', 118, 78)), (184, word('2027', 118, 78)), (190, gr)]
    b = Build(); bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0); u = np.array([v.co for v in bm.verts]); F = [[v.index for v in f.verts] for f in bm.faces]; bm.free(); DR['u'] = u; V = np.zeros((n * len(u), 3)); me = mesh('drones', V, [[q + k * len(u) for q in f] for k in range(n) for f in F]); 
    def dm(t): e = t.n.new('ShaderNodeEmission'); e.name = 'e'; return e.outputs[0]
    MAT['drone'] = material('drone', dm); me.materials.append(MAT['drone']); DR['o'] = obj(me, NIGHT['col'], 'drones')
def drones_at(b):
    o = DR['o']; on = 118 < b < 190; o.hide_render = not on
    if not on: return
    A = DR['at']; k = max(i for i in range(len(A)) if A[i][0] <= b); a, c = A[k], A[min(k + 1, len(A) - 1)]; sp = c[0] - a[0]; u = 0.0 if k == 8 else ease((b - (c[0] - .8)) / .8) if 2 < k < 8 else ease((b - a[0]) / max(.01, sp)); P = a[1] + (c[1] - a[1]) * u; P = P + np.stack([np.zeros(len(P)), .05 * np.sin(b * 1.1 + np.arange(len(P)) * 1.7), .07 * np.sin(b * 1.3 + np.arange(len(P)))], 1); V = (P[:, None] + DR['u'][None] * .165).reshape(-1, 3); o.data.vertices.foreach_set('co', V.astype(np.float32).ravel()); o.data.update()
    e = MAT['drone'].node_tree.nodes['e']; kk = (1 - b % 1) ** 3; e.inputs[0].default_value = (1.0, .62, .16, 1) if b >= 144 else (1.0, .045, .02, 1) if b > 133 else (.35, .70, 1.0, 1); e.inputs[1].default_value = (20 + 14 * kk if b >= 144 else 22 + 16 * (1 - (b % 2) / 2) ** 3 if b > 133 else 13) * min(1, (190 - b) / 4, (b - 118) / 3)
# ── how it is rendered ──
def setup(w, h, samples, gpu):
    S = bpy.context.scene; S.render.engine = 'CYCLES'; S.render.fps = FPS; S.render.resolution_x, S.render.resolution_y, S.render.resolution_percentage = w, h, 100; c = S.cycles; c.samples = samples; c.use_adaptive_sampling = True; c.adaptive_threshold = .02; c.use_denoising = True; c.max_bounces = 7; c.diffuse_bounces = 3; c.glossy_bounces = 4; c.transmission_bounces = 4; c.transparent_max_bounces = 18; c.sample_clamp_indirect = 6; c.sample_clamp_direct = 0; c.caustics_reflective = c.caustics_refractive = False; c.blur_glossy = .6; S.render.use_persistent_data = False
    try: c.denoiser = 'OPENIMAGEDENOISE'; c.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; c.denoising_prefilter = 'ACCURATE'; c.denoising_use_gpu = gpu
    except Exception: pass
    S.render.motion_blur_shutter = .5; S.view_settings.view_transform = 'AgX'; S.view_settings.look = 'AgX - Medium High Contrast'; S.render.image_settings.file_format = 'JPEG'; S.render.image_settings.quality = 96; c.device = 'GPU' if gpu else 'CPU'
    if gpu:
        p = bpy.context.preferences.addons['cycles'].preferences; ok = False
        for k in ('OPTIX', 'CUDA'):
            try: p.compute_device_type = k; p.get_devices(); [setattr(d, 'use', d.type == k) for d in p.devices]; ok = any(d.use for d in p.devices)
            except Exception as e: print(k, e)
            if ok: print('Rendering on', [d.name for d in p.devices if d.use], k); break
        if not ok: raise RuntimeError('Blender finds no GPU')
    glow(S)
def glow(S):
    """lights bloom a little, as they do in a lens"""
    g = bpy.data.node_groups.new('glow', 'CompositorNodeTree'); g.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor'); n, l = g.nodes, g.links; r = n.new('CompositorNodeRLayers'); o = n.new('NodeGroupOutput'); b = n.new('CompositorNodeGlare')
    for k, v in (('Type', 'Bloom'), ('Quality', 'High'), ('Threshold', 1.2), ('Smoothness', .4), ('Strength', .38), ('Saturation', 1.0), ('Size', .62), ('Clamp', True), ('Maximum', 12.0)):
        try: b.inputs[k].default_value = v
        except Exception as e: print('glare', k, e)
    l.new(r.outputs[0], b.inputs[0]); l.new(b.outputs[0], o.inputs[0]); S.compositing_node_group = g; S.render.use_compositing = True
def render(show, frames, out, w, h, samples, gpu, note=print):
    import time; os.makedirs(out, exist_ok=True)
    if not frames: return
    F = Film(show, frames); setup(w, h, samples, gpu)
    for i, f in enumerate(frames):
        p = os.path.join(out, 'f%05d.jpg' % f)
        if os.path.exists(p) and os.path.getsize(p) > 1000: continue
        t = time.time(); F.set(f); bpy.context.scene.render.filepath = p; bpy.ops.render.render(write_still=True); note(f, i + 1, len(frames), time.time() - t)
if __name__ == '__main__' and len(sys.argv) > 6:
    a = sys.argv; fr = [int(float(x) * FPS) for x in a[2].split(',')] if a[3] == 's' else [f for f in range(int(a[2]), int(a[3]) + 1, int(a[4]))]; w = int(a[5]); say = lambda f, i, n, t: print('FRAME %d %d %d %.1f' % (f, i, n, t), flush=True)
    render(os.path.join(HERE, 'show.json.gz'), [f for f in fr if not os.path.exists(os.path.join(a[1], 'f%05d.jpg' % f))], a[1], w, int(w * 9 / 16) // 2 * 2, int(a[6]), len(a) > 7 and a[7] == 'GPU', say)
