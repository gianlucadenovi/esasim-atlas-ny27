"""Atlas and the red button: the city. A few towers designed one by one, with real frames, floors that can be looked into and
finished tops; far below them the rest of the city, in the haze"""
import bpy, bmesh, math, random, numpy as np
from mathutils import Matrix, Vector
from film_base import *
G0 = -300.0                                                        # the street, below the helipad
HAZE = (.0085, .0080, .0115, 1)
def hazy(t, shader, k=1 / 1500.):
    lp = t.n.new('ShaderNodeLightPath'); d = t.m('MULTIPLY', lp.outputs['Ray Length'], lp.outputs['Is Camera Ray']); f = t.m('SUBTRACT', 1.0, t.m('EXPONENT', t.m('MULTIPLY', d, -k))); return t.add('ShaderNodeMixShader', _0=f, _1=shader, _2=t.add('ShaderNodeEmission', Color=HAZE, Strength=1.0))
def rand(t, *v):
    n = t.n.new('ShaderNodeTexWhiteNoise'); n.noise_dimensions = '3D'; t.put(n.inputs[0], t.com(*v)); return n.outputs
def rooms(name, mod=1.5, fl=3.9, span=3, depth=6.5, lit=.42, tint=(.010, .016, .022, 1), far=False, strength=1.0, warm=.7):
    """a glass wall with rooms behind it: for every ray, the wall, floor, ceiling or back wall it meets inside is worked out, so the rooms have real depth"""
    def f(t):
        uv = t.sep(t.add('ShaderNodeTexCoord', out='UV')); g = t.n.new('ShaderNodeNewGeometry'); at = t.sep(t.attr('bid', 'GEOMETRY', 'Vector')); bid = at[0]; w = mod * span; M, F, S, m = 'MULTIPLY', 'FLOOR', 'SUBTRACT', t.m
        u, v = m('DIVIDE', uv[0], w), m('DIVIDE', uv[1], fl); ru, rv = m(F, u), m(F, v); x, y = m(S, u, ru), m(S, v, rv); N = g.outputs['True Normal']; I = g.outputs['Incoming']; T = t.vm('CROSS_PRODUCT', (0, 0, 1), N); dx = m('DIVIDE', m(M, t.vm('DOT_PRODUCT', I, T), -1.0), w); dy = m('DIVIDE', m(M, t.sep(I)[2], -1.0), fl); dz = m('DIVIDE', m('MAXIMUM', t.vm('DOT_PRODUCT', I, N), .02), depth); sgn = lambda d: m('ADD', d, m(M, m('LESS_THAN', m('ABSOLUTE', d), 1e-4), 2e-4))
        dx, dy = sgn(dx), sgn(dy); tx = m('DIVIDE', m(S, m('GREATER_THAN', dx, 0.0), x), dx); ty = m('DIVIDE', m(S, m('GREATER_THAN', dy, 0.0), y), dy); tz = m('DIVIDE', 1.0, dz); tt = m('MINIMUM', m('MINIMUM', tx, ty), tz); qx, qy, qz = (m('ADD', a, m(M, tt, b)) for a, b in ((x, dx), (y, dy), (0.0, dz)))
        hy = m('LESS_THAN', ty, m('ADD', tt, 1e-4)); ceil = m(M, hy, m('GREATER_THAN', dy, 0.0)); flo = m(M, hy, m('LESS_THAN', dy, 0.0)); back = m('LESS_THAN', tz, m('ADD', tt, 1e-4)); r = rand(t, m('ADD', ru, m(M, bid, 917.0)), rv, 1.0); rc = t.sep(r['Color']); rf = rand(t, m(M, bid, 311.0), rv, 5.0)['Value']; rb = t.sep(rand(t, m('ADD', m(F, m('DIVIDE', uv[0], mod)), m(M, bid, 517.0)), rv, 9.0)['Color'])
        # whole floors are at work, others dark; single rooms besides
        on = m('LESS_THAN', rc[0], m('ADD', m(M, at[1], .55), m(M, m('LESS_THAN', rf, m(M, at[1], .55)), .62))); lamp = m(M, ceil, m(M, m('GREATER_THAN', m('FRACT', m(M, qx, 2.0)), .36), m('GREATER_THAN', m('FRACT', m(M, qz, 3.0)), .62))); part = m(M, back, m('LESS_THAN', qy, m('ADD', .28, m(M, m('GREATER_THAN', t.noise(t.com(m(M, qx, 5.0), 0.0, m(M, rc[1], 40.0)), 1.0, 1), .52), .24)))); desk = m(M, m('LESS_THAN', qy, .27), m('GREATER_THAN', m('FRACT', m('ADD', m(M, qz, 2.5), rc[2])), .45))
        lum = m('ADD', m('ADD', m(M, back, .34), m(M, ceil, .46)), m('ADD', m(M, flo, .10), m(M, m(S, 1.0, m('MAXIMUM', back, hy)), .27))); lum = m(M, lum, m(S, 1.0, m(M, m('MAXIMUM', part, m(M, desk, m(S, 1.0, hy))), .72))); lum = m(M, lum, m(S, 1.12, m(M, qz, .42))); lum = m('ADD', lum, m(M, lamp, 5.5)); col = t.mix(m('GREATER_THAN', rc[2], warm), (1.0, .70, .42, 1), (.80, .92, 1.0, 1)); wal = t.mix(rc[1], (.92, .90, .86, 1), (.74, .66, .56, 1)); lvl = m('ADD', .35, m(M, rc[1], .9)); E = t.vm('SCALE', t.mix(1.0, col, wal, 'MULTIPLY'), scale=m(M, m(M, lum, lvl), on))
        # blinds, half down here and there; screens left on in dark rooms
        bl = m(M, m('LESS_THAN', rb[0], .30), m('GREATER_THAN', y, m(S, 1.0, m(M, rb[1], .8)))); slat = m('ADD', .55, m(M, m('GREATER_THAN', m('FRACT', m(M, uv[1], 14.0)), .35), .45)); E = t.mix(bl, E, t.vm('SCALE', col, scale=m(M, m(M, slat, .20), m(M, lvl, on)))); scr = m(M, m(M, back, m('LESS_THAN', rc[0], .97)), m(M, m('GREATER_THAN', rb[2], .965), m('LESS_THAN', m('ABSOLUTE', m(S, qy, .38)), .06))); E = t.mix(m(M, scr, m(S, 1.0, on)), E, (.10, .20, .42, 1))
        til = t.vm('SCALE', t.vm('SUBTRACT', rand(t, m(F, m('DIVIDE', uv[0], mod)), m(F, m('DIVIDE', uv[1], fl)), m(M, bid, 77.0))['Color'], (.5, .5, .5)), scale=.010); nn = t.vm('NORMALIZE', t.vm('ADD', N, til))
        return hazy(t, pbsdf(t, Base_Color=tint, Roughness=.03, Specular_IOR_Level=.85, Normal=nn, Emission_Color=E, Emission_Strength=strength))
    return material(name, f)
def city_materials():
    MAT['rooms'] = rooms('rooms'); MAT['roomsw'] = rooms('roomsw', 1.5, 3.9, 2, 5.0, warm=.95); MAT['homes'] = rooms('homes', 1.8, 3.3, 3, 5.5, warm=.97, tint=(.014, .014, .015, 1)); obj_ = lambda t: t.add('ShaderNodeTexCoord', out='Object')
    MAT['fin'] = material('fin', lambda t: hazy(t, pbsdf(t, Base_Color=(.23, .24, .25, 1), Metallic=.9, Roughness=.34))); MAT['findark'] = material('findark', lambda t: hazy(t, pbsdf(t, Base_Color=(.030, .032, .036, 1), Metallic=.7, Roughness=.36))); MAT['bronze'] = material('bronze', lambda t: hazy(t, pbsdf(t, Base_Color=(.20, .115, .060, 1), Metallic=.9, Roughness=.36)))
    MAT['lime'] = material('lime', lambda t: hazy(t, pbsdf(t, Base_Color=t.mix(t.step(t.noise(t.vm('MULTIPLY', obj_(t), (.35, .35, .05)), 1.0, 8, .65), .40, .70), (.46, .42, .355, 1), (.27, .245, .21, 1)), Roughness=.82, Normal=t.bump(t.noise(obj_(t), 2.2, 5), .25, .05)))); MAT['conc'] = material('conc', lambda t: hazy(t, pbsdf(t, Base_Color=t.mix(t.noise(obj_(t), .25, 7, .6), (.36, .36, .35, 1), (.52, .52, .50, 1)), Roughness=.7)))
    MAT['crownl'] = material('crownl', lambda t: hazy(t, t.add('ShaderNodeEmission', Color=(1.0, .74, .45, 1), Strength=5.0))); MAT['crownc'] = material('crownc', lambda t: hazy(t, t.add('ShaderNodeEmission', Color=(.66, .86, 1.0, 1), Strength=5.0))); MAT['beacon'] = material('beacon', lambda t: t.add('ShaderNodeEmission', Color=(1.0, .05, .02, 1), Strength=28))
class Tower:
    """one building: rings of walls whose picture runs on in metres, and the parts added to them"""
    def __init__(s, x, y, lit, seed, turn=0.0): s.at, s.lit, s.id, s.turn = Vector((x, y, 0)), lit, random.Random(seed).random(), turn; s.V, s.F, s.U, s.M, s.mats = [], [], [], [], []; s.b = {}
    def mi(s, m):
        if m not in s.mats: s.mats.append(m)
        return s.mats.index(m)
    def wall(s, P, z0, z1, m, Q=None):
        """a wall around the outline P, from z0 to z1 (its top outline may be another one, Q)"""
        Q = Q or P; n, o, u, k = len(P), len(s.V), 0.0, s.mi(m); s.V += [(x, y, z0) for x, y in P] + [(x, y, z1) for x, y in Q]
        for i in range(n): j = (i + 1) % n; L = math.dist(P[i], P[j]); s.F.append((o + i, o + j, o + n + j, o + n + i)); s.M.append(k); s.U += [(u, z0 - G0), (u + L, z0 - G0), (u + L, z1 - G0), (u, z1 - G0)]; u += L
    def lid(s, P, z, m): o = len(s.V); s.V += [(x, y, z) for x, y in P]; s.F.append(tuple(range(o, o + len(P)))); s.M.append(s.mi(m)); s.U += [(0, 0)] * len(P)
    def bars(s, m): return s.b.setdefault(m, [])
    def bar(s, m, a, b, w, d, n=None):
        """a straight bar from a to b, w wide and d deep, its depth along n"""
        a, b = Vector(a), Vector(b); z = (b - a); L = z.length; z.normalize(); n = Vector(n) if n else Vector((1, 0, 0)); n = (n - z * n.dot(z)).normalized(); q = z.cross(n); s.bars(m).append(((a + b) / 2, Matrix((q, n, z)).transposed(), (w, d, L)))
    def fins(s, P, z0, z1, m, step, w, d, out=0.0, skip=lambda i: False):
        for i in range(len(P)):
            a, b = Vector((*P[i], 0)), Vector((*P[(i + 1) % len(P)], 0)); e = b - a; L = e.length; e.normalize(); N = Vector((e.y, -e.x, 0)); k = max(1, round(L / step))
            for j in range(k):
                if not skip(j): p = a + e * (L * j / k) + N * (d / 2 + out); s.bar(m, p + Vector((0, 0, z0)), p + Vector((0, 0, z1)), w, d, N)
    def belts(s, P, zs, m, h, d, out=0.0):
        for i in range(len(P)):
            a, b = Vector((*P[i], 0)), Vector((*P[(i + 1) % len(P)], 0)); e = b - a; e.normalize(); N = Vector((e.y, -e.x, 0))
            for z in zs: s.bar(m, a + N * (d / 2 + out) - e * d * .5 + Vector((0, 0, z)), b + N * (d / 2 + out) + e * d * .5 + Vector((0, 0, z)), h, d, N)
    def done(s, col, name):
        me = mesh(name, s.V, s.F, [MAT[m] for m in s.mats], s.U, s.M); a = me.attributes.new('bid', 'FLOAT_VECTOR', 'POINT'); a.data.foreach_set('vector', np.tile([s.id, s.lit, 0], (len(s.V), 1)).astype(np.float32).ravel()); os_ = [obj(me, col)]
        cube = np.array([(x, y, z) for x in (-.5, .5) for y in (-.5, .5) for z in (-.5, .5)]); fc = np.array([(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
        for m, L in s.b.items(): V = np.concatenate([(cube * np.array(d)) @ np.array(r).T + np.array(c) for c, r, d in L]); F = np.concatenate([fc + 8 * i for i in range(len(L))]); os_.append(obj(mesh(name + '_' + m, V, F, [MAT[m]]), col))
        for o in os_: o.location = s.at; o.rotation_euler = (0, 0, s.turn)
def box(w, d, x=0, y=0): return [(x + w / 2, y - d / 2), (x + w / 2, y + d / 2), (x - w / 2, y + d / 2), (x - w / 2, y - d / 2)]
def rounded(w, d, r, n=7):
    P = []
    for cx, cy, a0 in ((w / 2 - r, -d / 2 + r, -90), (w / 2 - r, d / 2 - r, 0), (-w / 2 + r, d / 2 - r, 90), (-w / 2 + r, -d / 2 + r, 180)): P += [(cx + r * math.cos(math.radians(a0 + 90 * i / n)), cy + r * math.sin(math.radians(a0 + 90 * i / n))) for i in range(n + 1)]
    return P
def cham(w, d, c): return [(w / 2, -d / 2 + c), (w / 2, d / 2 - c), (w / 2 - c, d / 2), (-w / 2 + c, d / 2), (-w / 2, d / 2 - c), (-w / 2, -d / 2 + c), (-w / 2 + c, -d / 2), (w / 2 - c, -d / 2)]
def roofkit(T, w, d, z, r):
    """what stands on a flat roof: parapet, plant, a window-cleaning crane, pipes"""
    P = box(w, d); T.belts(P, [z + .7], 'findark', 1.4, .35, -.35); T.lid(P, z + .05, 'findark')
    for _ in range(5): a, b, h = r.uniform(3, w * .28), r.uniform(3, d * .28), r.uniform(2, 4.5); x, y = r.uniform(-w * .3, w * .3), r.uniform(-d * .3, d * .3); T.bar('fin' if r.random() < .5 else 'findark', (x, y, z), (x, y, z + h), a, b)
    x = w * .28; T.bar('fin', (x, 0, z), (x, 0, z + 5.5), 1.2, 1.2); T.bar('fin', (x, 0, z + 5.3), (x + w * .35, -3, z + 6.6), .5, .6, (0, 0, 1)); T.bar('beacon', (x, 0, z + 5.6), (x, 0, z + 6.0), .4, .4)
FL = 3.9
def zr(a, b): return [G0 + FL * k for k in range(int(a), int(b))]
# ── the towers ──
def glasshouse(col, x, y, turn, floors, lit, seed, name):              # sharp glass prism: slim steel fins, two dark plant floors, a lantern on top
    T = Tower(x, y, lit, seed, turn); r = random.Random(seed); P = cham(39, 39, 4.5); H = G0 + FL * floors; T.wall(P, G0, H, 'rooms'); T.fins(P, G0, H + 9, 'fin', 1.5, .07, .28); T.belts(P, zr(1, floors + 1), 'findark', .95, .07)
    for k in (int(floors * .38), int(floors * .72)): T.belts(P, [G0 + FL * k + FL / 2 + j * .32 - 3.4 for j in range(22)], 'findark', .16, .20, .05); T.belts(P, [G0 + FL * k + FL / 2], 'findark', 7.4, .06)
    T.belts(P, [H + 9.1], 'fin', .5, .55); T.belts(P, [H + .4], 'fin', .5, .55); Q = cham(30, 30, 3.5); T.wall(Q, H, H + 6.5, 'crownc'); T.fins(Q, H, H + 7, 'findark', 1.5, .5, .2); T.lid(P, H + .1, 'findark'); T.lid(Q, H + 6.6, 'findark'); T.bar('fin', (0, 0, H + 6), (0, 0, H + 30), .9, .9); T.bar('fin', (0, 0, H + 30), (0, 0, H + 47), .35, .35); T.bar('beacon', (0, 0, H + 47), (0, 0, H + 47.9), .7, .7); T.bar('beacon', (.7, 0, H + 28), (.7, 0, H + 28.7), .5, .5); T.done(col, name)
def limestone(col, x, y, turn, floors, lit, seed, name):               # stepped stone tower with piers, warm light washing its crown
    T = Tower(x, y, lit, seed, turn); w, d, k = 46., 34., 0; parts = [(.52, 1.0), (.22, .82), (.15, .64), (.11, .46)]; z = 0
    for i, (f, q) in enumerate(parts):
        n = round(floors * f); P = box(w * q, d * q + (w - d) * (1 - q) * .3); a, b = G0 + FL * z, G0 + FL * (z + n); T.wall(P, a, b, 'roomsw'); T.fins(P, a, b + 1.6, 'lime', 3.0, 1.15, .75); T.fins(P, a, b, 'lime', 3.0, .34, .40, 0, lambda j: False); T.belts(P, [a + FL * j for j in range(1, n + 1)], 'bronze', 1.35, .22); T.belts(P, [b + .9], 'lime', 1.8, 1.0); T.lid(P, b + .2, 'findark')
        for c in P: T.bar('lime', (c[0] * .985, c[1] * .985, a), (c[0] * .985, c[1] * .985, b + 3.2), 2.6, 2.6)
        if i: T.belts(P, [a + .5], 'crownl', .16, .16, 1.0)
        z += n
    H = G0 + FL * z; q = .46
    for i in range(5): s_ = q * (1 - .17 * i); P = box(w * s_, (d * q + 6) * (1 - .17 * i)); T.wall(P, H + i * 3.4, H + (i + 1) * 3.4, 'bronze'); T.fins(P, H + i * 3.4, H + (i + 1) * 3.4 + .5, 'lime', 2.4, .5, .45); T.belts(P, [H + i * 3.4 + .25], 'crownl', .20, .14, .5); T.lid(P, H + (i + 1) * 3.4, 'findark')
    for i in range(7): T.bar('bronze', (0, 0, H + 17 + i * 4), (0, 0, H + 21 + i * 4), 3.2 - i * .42, 3.2 - i * .42)
    T.bar('beacon', (0, 0, H + 45), (0, 0, H + 45.8), .6, .6); T.done(col, name)
def ribbon(col, x, y, turn, floors, lit, seed, name):                  # soft corners, white sunshades around every floor, a garden terrace cut into it
    T = Tower(x, y, lit, seed, turn); r = random.Random(seed); P = rounded(44, 30, 9); cut = int(floors * .66); H = G0 + FL * floors; T.wall(P, G0, G0 + FL * cut, 'rooms'); Q = rounded(36, 23, 7); T.wall(Q, G0 + FL * cut, G0 + FL * (cut + 2), 'roomsw'); T.lid(P, G0 + FL * cut + .02, 'conc'); T.wall(P, G0 + FL * (cut + 2), H, 'rooms'); T.lid([(a, -b) for a, b in P], G0 + FL * (cut + 2), 'conc')
    zs = [z for z in zr(1, floors + 1) if not (G0 + FL * cut + 1 < z < G0 + FL * (cut + 2) - 1)]; T.belts(P, zs, 'conc', .55, 1.05, -.2); T.fins(P, G0, G0 + FL * cut, 'findark', 3.0, .06, .10); T.fins(P, G0 + FL * (cut + 2), H, 'findark', 3.0, .06, .10); T.belts(P, [G0 + FL * (cut + 2) - .35], 'crownl', .10, .25, -.5)
    [T.bar('conc', (a * .93, b * .93, G0 + FL * cut), (a * .93, b * .93, G0 + FL * (cut + 2)), .8, .8) for a, b in P[::4]]; roofkit(T, 30, 18, H, r); T.belts(P, [H + .6], 'conc', 1.2, .5, -.3); T.lid(P, H + .02, 'findark'); T.done(col, name)
def pencil(col, x, y, turn, floors, lit, seed, name):                  # very slender: a white concrete grid with big square windows
    T = Tower(x, y, lit, seed, turn); f = 3.3; w = 21.6; P = box(w, w); H = G0 + f * floors; T.wall(P, G0, H, 'homes'); T.fins(P, G0, H + 5, 'conc', w / 4, 1.15, .85); T.belts(P, [G0 + f * k for k in range(1, floors + 1)], 'conc', .95, .85)
    for c in P: T.bar('conc', (*c, G0), (*c, H + 5), 2.0, 2.0)
    for k in range(12, floors, 24): Q = box(w - 3, w - 3); T.belts(P, [G0 + f * k + f / 2 + f * j for j in (0, 1)], 'findark', f, .10, .1)
    T.belts(P, [H + 5], 'conc', 1.2, 1.2); Q = box(w - 4, w - 4); T.wall(Q, H, H + 4, 'crownl'); T.fins(Q, H, H + 4, 'conc', 1.0, .55, .3); T.lid(P, H, 'findark'); T.lid(Q, H + 4.2, 'findark'); T.bar('beacon', (8, 8, H + 6), (8, 8, H + 6.8), .5, .5); T.done(col, name)
def diagrid(col, x, y, turn, floors, lit, seed, name):                 # tapers upwards, held by a steel lattice on the outside
    T = Tower(x, y, lit, seed, turn); n = floors // 6; S_ = lambda z: 1 - .42 * max(0, z) ** 1.5
    for i in range(n):
        a, b = S_(i / n), S_((i + 1) / n); P, Q = cham(47 * a, 47 * a, 9 * a), cham(47 * b, 47 * b, 9 * b); z0, z1 = G0 + FL * 6 * i, G0 + FL * 6 * (i + 1); T.wall(P, z0, z1, 'rooms', Q)
        for j in range(6): c = S_((i + j / 6) / n); T.belts(cham(47 * c, 47 * c, 9 * c), [z0 + FL * j], 'findark', .85, .10)
        for k in range(8):
            A, B_, C_, D_ = (Vector((*P[k], z0)), Vector((*P[(k + 1) % 8], z0)), Vector((*Q[k], z1)), Vector((*Q[(k + 1) % 8], z1))); e = (B_ - A); N = Vector((e.y, -e.x, 0)).normalized(); m = 2 if e.length > 15 else 1; o = N * .45
            for q in range(m): p0, p1, q0, q1 = A.lerp(B_, q / m), A.lerp(B_, (q + 1) / m), C_.lerp(D_, q / m), C_.lerp(D_, (q + 1) / m); mid = (q0 + q1) / 2; T.bar('fin', p0 + o, mid + o, .75, .75, N); T.bar('fin', p1 + o, mid + o, .75, .75, N)
            T.bar('fin', C_ + o, D_ + o, .55, .55, N)
    c = S_(1); P = cham(47 * c, 47 * c, 9 * c); H = G0 + FL * 6 * n; T.fins(P, H, H + 13, 'fin', 2.4, .35, .5); T.belts(P, [H + 13], 'fin', .7, .8); T.belts(P, [H + 1.0, H + 12.2], 'crownc', .14, .10, .6); T.lid(P, H + .1, 'findark'); T.bar('findark', (0, 0, H), (0, 0, H + 8), 15, 15); T.bar('beacon', (0, 0, H + 13), (0, 0, H + 14), .8, .8); T.done(col, name)
def slabs(col, x, y, turn, floors, lit, seed, name):                   # two thin slabs sliding past each other, bronze frames
    r = random.Random(seed)
    for i, (ox, oy, f) in enumerate(((0, -8, floors), (9, 8, floors - 9))):
        c, s_ = math.cos(turn), math.sin(turn); T = Tower(x + c * ox - s_ * oy, y + s_ * ox + c * oy, lit, seed + i, turn); P = box(48, 15.6); H = G0 + FL * f; T.wall(P, G0, H, 'rooms'); T.fins(P, G0, H + 4, 'bronze', 1.5, .09, .42); T.fins(P, G0, H + 4, 'bronze', 6.0, .42, .60); T.belts(P, zr(1, f + 1), 'bronze', .75, .10); T.belts(P, [H + 4], 'bronze', .5, .7); roofkit(T, 40, 12, H, r); T.lid(P, H, 'findark'); T.done(col, name + str(i))
def city(col):
    f = lambda m: round((m - G0) / FL)                  # tops are given in metres above the helipad
    # behind the stage (-x): leave the middle of the sky to the drones
    glasshouse(col, -128, 74, .32, f(112), .52, 3, 'glasshouse'); limestone(col, -150, -84, -.22, f(48), .46, 5, 'limestone'); pencil(col, -215, 22, .15, round((58 - G0) / 3.3), .36, 7, 'pencil'); ribbon(col, -118, -8, .10, f(-22), .50, 9, 'ribbon'); diagrid(col, -245, -52, .4, f(20), .48, 11, 'diagrid'); slabs(col, -290, 118, -.3, f(66), .42, 13, 'slabs')
    # to the sides, and in front of it (+x)
    slabs(col, -18, 142, .08, f(18), .50, 17, 'slabs2'); limestone(col, 104, 118, .5, f(34), .44, 19, 'limestone2'); diagrid(col, 6, -128, .2, f(38), .50, 21, 'diagrid2'); pencil(col, 72, -104, -.3, round((86 - G0) / 3.3), .34, 23, 'pencil2'); glasshouse(col, 156, 28, -.25, f(52), .50, 25, 'glasshouse2'); ribbon(col, 132, -52, .55, f(-6), .52, 27, 'ribbon2'); pencil(col, -84, -176, .5, round((26 - G0) / 3.3), .36, 29, 'pencil3')
    # the city below and far away: simple blocks, seen from above through the haze
    r = random.Random(12); T = Tower(0, 0, .40, 33); keep = [(-128, 74), (-150, -84), (-215, 22), (-118, -8), (-245, -52), (-290, 118), (-18, 142), (104, 118), (6, -128), (72, -104), (156, 28), (132, -52), (-84, -176), (0, 0)]; ids = []
    for gx in range(-34, 35):
        for gy in range(-34, 35):
            x, y = gx * 46 + r.uniform(-4, 4), gy * 46 + r.uniform(-4, 4); d = math.hypot(x, y)
            if d > 1560 or min(math.dist((x, y), k) for k in keep) < 44: continue
            top = min(-70 + (d > 420) * r.random() ** 3 * 150 * min(1, d / 900), G0 + 38 + r.random() * 85 + math.exp(-d / 500) * 95 * r.random() + (d > 420 and r.random() < .16) * r.uniform(60, 250)); w, l = r.uniform(24, 34), r.uniform(24, 34); n = len(T.V); m = r.choice(['rooms', 'roomsw', 'homes', 'homes']); P = box(w, l, x, y); h = round((top - G0) / FL) * FL; T.wall(P, G0, G0 + h, m); T.lid(P, G0 + h, 'findark')
            if r.random() < .7: a, b = w * r.uniform(.3, .6), l * r.uniform(.3, .6); T.wall(box(a, b, x, y), G0 + h, G0 + h + r.uniform(3, 6), 'findark'); T.lid(box(a, b, x, y), G0 + h + 5, 'findark')
            if h > 250: T.bar('beacon', (x, y, G0 + h + 6), (x, y, G0 + h + 7), 1.0, 1.0)
            ids.append((n, len(T.V), r.random(), r.uniform(.25, .55)))
    T.done(col, 'below'); me = next(o for o in bpy.data.objects if o.name.startswith('below')).data; a = np.zeros((len(me.vertices), 3), np.float32)
    for n0, n1, q, l in ids: a[n0:n1] = (q, l, 0)
    me.attributes['bid'].data.foreach_set('vector', a.ravel())
    def street(t):
        o = t.vm('SCALE', t.add('ShaderNodeNewGeometry', out='Position'), scale=1 / 46.); x, y, z = t.sep(o); fx, fy = (t.m('ABSOLUTE', t.m('SUBTRACT', t.m('FRACT', t.m('ADD', q, .5)), .5)) for q in (x, y)); ln = lambda q: t.step(q, .40, .44); s = t.m('MAXIMUM', ln(fx), ln(fy)); dots = t.m('GREATER_THAN', t.m('FRACT', t.m('MULTIPLY', t.m('ADD', x, y), 7.0)), .80); car = t.step(t.noise(t.vm('SCALE', o, scale=11.0), 8, 1), .62, .66)
        return hazy(t, t.add('ShaderNodeAddShader', _0=t.add('ShaderNodeEmission', Color=t.mix(car, (1.0, .50, .18, 1), (1.0, .84, .66, 1)), Strength=t.m('MULTIPLY', s, t.m('ADD', t.m('ADD', .10, t.m('MULTIPLY', dots, 1.2)), t.m('MULTIPLY', car, 3.0)))), _1=t.add('ShaderNodeBsdfDiffuse', Color=(.012, .012, .013, 1))))
    MAT['street'] = material('street', street); q = 4200; obj(mesh('street', [(-q, -q, G0), (q, -q, G0), (q, q, G0), (-q, q, G0)], [(0, 1, 2, 3)], [MAT['street']]), col)
    # the tower under the helipad
    T = Tower(-3.4, 0, .5, 41); P = rounded(39, 34, 6); T.wall(P, G0, -5.0, 'rooms'); T.fins(P, G0, -4.0, 'fin', 1.5, .08, .30); T.belts(P, [G0 + FL * k for k in range(1, int((-5 - G0) / FL) + 1)], 'findark', .95, .08); T.belts(P, [-4.4], 'fin', 1.2, .6); T.lid(P, -4.9, 'findark'); T.done(col, 'own')
