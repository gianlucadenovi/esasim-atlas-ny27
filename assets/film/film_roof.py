"""Atlas and the red button: the helipad on the skyscraper, the city around it, the night sky"""
import bpy, bmesh, json, gzip, math, random, sys, os, numpy as np
from mathutils import Matrix, Vector, Quaternion, Euler
from film_base import *
from film_city import *
# ── the roof and the city ────────────────────────────────────────────────────────────────────────────────────────────
def roof_materials():
    city_materials()
    MAT['anod'] = material('anod', lambda t: pbsdf(t, Base_Color=(.02, .022, .026, 1), Metallic=.9, Roughness=.32))
    def btn(t): n = t.n.new('ShaderNodeBsdfPrincipled'); n.name = 'b'; n.inputs['Base Color'].default_value = (.62, .008, .006, 1); n.inputs['Roughness'].default_value = .20; n.inputs['Coat Weight'].default_value = 1; n.inputs['Coat Roughness'].default_value = .05; n.inputs['Emission Color'].default_value = (1, .03, .015, 1); n.inputs['Emission Strength'].default_value = .5; return n.outputs[0]
    MAT['button'] = material('button', btn)
def lathe(prof, n=64, mat=0): V = [(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n), z) for r, z in prof for i in range(n)]; F = [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for k in range(len(prof) - 1) for i in range(n)]; return V, F
NIGHT = {}



# ══ the helipad ══════════════════════════════════════════════════════════════════════════════════════════════════════
def roof():
    roof_materials(); uv = lambda t: t.add('ShaderNodeTexCoord', out='UV'); ob = lambda t: t.add('ShaderNodeTexCoord', out='Object'); X = 0.0; R_ = 9.7
    def pad(t):
        v = t.vm('ADD', t.vm('SCALE', ob(t), scale=1 / 19.4), (.5, .5, 0)); n = t.nmap(t.img('pad_normal', v, True), .9); w = t.img('pad_water', v, True); rip = t.bump(t.noise(ob(t), 26, 3), .012, .01); nn = t.n.new('ShaderNodeMix'); nn.data_type = 'VECTOR'; t.put(nn.inputs[0], w); t.put(nn.inputs[4], n); t.put(nn.inputs[5], rip)
        return pbsdf(t, Base_Color=t.img('pad_color', v), Roughness=t.img('pad_rough', v, True), Normal=nn.outputs[1], Specular_IOR_Level=t.m('ADD', .45, t.m('MULTIPLY', w, .15)))
    MAT['pad'] = material('pad', pad); MAT['gravel'] = material('gravel', lambda t: pbsdf(t, Base_Color=t.mix(t.noise(ob(t), 40, 3), (.03, .03, .032, 1), (.10, .10, .098, 1)), Roughness=.7, Normal=t.bump(t.noise(ob(t), 60, 2), .8, .02)))
    MAT['galv'] = material('galv', lambda t: pbsdf(t, Base_Color=t.mix(t.step(t.noise(ob(t), 2.2, 6, .65), .45, .7), (.36, .37, .38, 1), (.17, .17, .17, 1)), Metallic=.85, Roughness=.46, Normal=t.bump(t.noise(ob(t), 30, 3), .08, .003))); MAT['redp'] = material('redp', lambda t: pbsdf(t, Base_Color=(.42, .02, .012, 1), Roughness=.35)); MAT['sock'] = material('sock', lambda t: (lambda z: pbsdf(t, Base_Color=t.mix(t.m('GREATER_THAN', t.m('FRACT', t.m('MULTIPLY', z, 1.6)), .5), (.80, .17, .02, 1), (.75, .75, .73, 1)), Roughness=.8, Transmission_Weight=.0))(t.sep(ob(t))[0]))
    for n, c, k in (('gled', (.10, 1.0, .42, 1), 26), ('wled', (1.0, .86, .66, 1), 16), ('bled', (.12, .30, 1.0, 1), 20)):
        def f(t, c=c, k=k): e = t.n.new('ShaderNodeEmission'); e.name = 'e'; e.inputs[0].default_value = c; e.inputs[1].default_value = k; return e.outputs[0]
        MAT[n] = material(n, f)
    MAT['door'] = material('door', lambda t: pbsdf(t, Base_Color=(.16, .17, .18, 1), Roughness=.5, Metallic=.3))
    col = bpy.data.collections.new('night'); bpy.context.scene.collection.children.link(col); NIGHT['col'] = col
    # the pad stands a little above the roof; its floor is at height 0
    V = [(-R_, -R_, 0), (R_, -R_, 0), (R_, R_, 0), (-R_, R_, 0)]; o = obj(mesh('pad', V, [(0, 1, 2, 3)], [MAT['pad']]), col); o.location = (X, 0, -.004)
    b = Build(); b.box((X, 0, -.33), (2 * R_, 2 * R_, .62), mat=0); b.box((-3.4, 0, -.95), (37, 32, .30), mat=1); obj(b.done('padbody', [MAT['plasterd'] if 'plasterd' in MAT else MAT['galv'], MAT['gravel']]), col)
    b, g, w, m_ = Build(), Build(), Build(), Build(); rr = random.Random(3)
    for k in range(4):
        M = Matrix.Rotation(k * math.pi / 2, 3, 'Z'); T = lambda p: M @ Vector(p) + Vector((X, 0, 0))
        b.box(T((0, R_ + .06, .02)), (2 * R_ + .24, .12, .06), M, 0, .01)                               # kerb
        for i in range(8):                                                                             # edge lights: a base, a cage, a green dome
            x = -R_ + .55 + i * (2 * R_ - 1.1) / 7; p = T((x, R_ - .30, 0)); b.tube(p, p + Vector((0, 0, .035)), .105, 20, 1); g.tube(p + Vector((0, 0, .035)), p + Vector((0, 0, .095)), .052, 16, 0); b.tube(p + Vector((0, 0, .095)), p + Vector((0, 0, .108)), .060, 16, 1); [b.tube(p + Vector((.062 * math.cos(a), .062 * math.sin(a), .03)), p + Vector((.062 * math.cos(a), .062 * math.sin(a), .10)), .004, 5, 1) for a in np.arange(0, 6.28, 1.047)]
        # the safety net on arms, sloping up and out
        for i in range(14): x = -R_ + .4 + i * (2 * R_ - .8) / 13; b.tube(T((x, R_ + .1, -.18)), T((x, R_ + 1.55, .10)), .022, 8, 1)
        b.tube(T((-R_ + .2, R_ + 1.55, .10)), T((R_ - .2, R_ + 1.55, .10)), .024, 8, 1)
        for i in range(int((2 * R_ - .6) / .10)): x = -R_ + .3 + i * .10; m_.tube(T((x, R_ + .12, -.17)), T((x, R_ + 1.54, .095)), .0035, 3)
        for i in range(15): y = .12 + i * .10; m_.tube(T((-R_ + .3, R_ + y, -.17 + .186 * y)), T((R_ - .3, R_ + y, -.17 + .186 * y)), .0035, 3)
    # floodlights low at two corners
    for x, y in ((-8.9, -8.9), (-8.9, 8.9)): c = Vector((X + x, y, 0)); b.box(c + Vector((0, 0, .17)), (.16, .42, .26), Matrix.Rotation(math.atan2(-y, -x), 3, 'Z'), 1, .01); w.box(c + Matrix.Rotation(math.atan2(-y, -x), 3, 'Z') @ Vector((.083, 0, .17)), (.004, .36, .20), Matrix.Rotation(math.atan2(-y, -x), 3, 'Z'), 0)
    obj(b.done('edge', [MAT['anod'], MAT['galv']]), col); obj(g.done('greens', [MAT['gled']]), col); obj(w.done('floods', [MAT['wled']]), col); obj(m_.done('net', [MAT['mesh']]), col)
    # behind the pad: the stairhead, air units, ducts, tanks, dishes, a lattice mast, the windsock
    b, w = Build(), Build(); c = Vector((-14.2, -7.2, -.8)); b.box(c + Vector((0, 0, 1.75)), (3.4, 4.6, 3.5), mat=2, bev=.01); b.box(c + Vector((0, 0, 3.56)), (3.7, 4.9, .14), mat=0, bev=.01); b.box(c + Vector((1.72, .9, 1.25)), (.05, 1.05, 2.15), mat=3, bev=.004); b.box(c + Vector((1.76, 1.28, 1.2)), (.04, .05, .16), mat=1); w.box(c + Vector((1.80, .9, 2.52)), (.12, .30, .07)); w.box(c + Vector((1.722, -1.2, 1.9)), (.01, 1.3, .55)); b.box(c + Vector((1.75, -1.2, 1.9)), (.05, 1.4, .06), mat=0)
    for i in range(3):
        c = Vector((-13.8, -1.4 + i * 3.1, -.8)); b.box(c + Vector((0, 0, 1.15)), (2.3, 2.5, 2.0), mat=1, bev=.015); [b.box(c + Vector((1.16, 0, .35 + j * .115)), (.03, 2.2, .035), Matrix.Rotation(.5, 3, 'Y'), mat=0) for j in range(14)]; [b.tube(c + Vector((x, y, 2.15)), c + Vector((x, y, 2.38)), .46, 24, 1) for x in (0,) for y in (-.6, .6)]; [b.tube(c + Vector((0, y, 2.36)), c + Vector((0, y, 2.40)), .42, 24, 0) for y in (-.6, .6)]; [b.box(c + Vector((x, y, .08)), (.12, .12, .16), mat=0) for x in (-1, 1) for y in (-1.1, 1.1)]
    [b.box((-12.15, y, -.35), (.55, 1.95, .42), mat=1, bev=.01) for y in np.arange(-3, 8.5, 2.0)]; b.box((-12.15, 9.0, .5), (.55, .55, 2.1), mat=1, bev=.01)
    for y, r_ in ((10.6, .9), (12.8, .75)): b.tube((-14.0, y, -.8), (-14.0, y, 1.5), r_, 32, 1); b.tube((-14.0, y, 1.5), (-14.0, y, 1.62), r_ * .85, 32, 1)
    for y in (-11.4, -12.6): b.tube((-13.2, y, -.8), (-13.2, y, 1.0), .035, 10, 1); d = Matrix.Rotation(1.0, 3, 'Y') @ Matrix.Rotation(.3, 3, 'Z'); [b.tube(Vector((-13.1, y, 1.0)) + d @ Vector((0, 0, q * .03)), Vector((-13.1, y, 1.0)) + d @ Vector((0, 0, q * .03 + .02)), .22 + .10 * q ** .6, 24, 0) for q in range(4)]
    mx, my = -14.8, 6.6
    for x, y in ((-.35, -.35), (.35, -.35), (.35, .35), (-.35, .35)): b.tube((mx + x, my + y, -.8), (mx + x * .25, my + y * .25, 13.5), .032, 8, 1)
    for i in range(18):
        z0, z1 = -.6 + i * .78, .18 + i * .78; f = lambda z: .35 * (1 - .75 * (z + .8) / 14.3)
        for (ax, ay), (bx_, by_) in (((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1))): b.tube((mx + ax * f(z0), my + ay * f(z0), z0), (mx + bx_ * f(z1), my + by_ * f(z1), z1), .013, 5, 1); b.tube((mx + ax * f(z1), my + ay * f(z1), z1), (mx + bx_ * f(z1), my + by_ * f(z1), z1), .011, 5, 1)
    b.tube((mx, my, 13.5), (mx, my, 17), .03, 8, 1); [b.box((mx + .25 * math.cos(a), my + .25 * math.sin(a), 11.6), (.07, .24, 1.5), Matrix.Rotation(a, 3, 'Z'), 4, .01) for a in (0, 2.09, 4.19)]
    [b.box((-10.2 + X, y, .55), (.42, .62, 1.0), mat=5, bev=.01) for y in (11.0, -3.9)]
    obj(b.done('plant', [MAT['anod'], MAT['galv'], MAT['wall'], MAT['door'], MAT['white'], MAT['redp']]), col); obj(w.done('doorlight', [MAT['wled']]), col)
    r = Build(); [r.box(p, (.16, .16, .20)) for p in ((mx, my, 17.1), (mx, my, 8.0), (-14.2, -9.2, 2.95), (-9.1 + X, 9.45, .45), (-9.1 + X, -9.45, .45))]; obj(r.done('reds', [MAT['beacon']]), col)
    # windsock: a pole and a swaying cone of cloth
    b = Build(); b.tube((-11.2, 8.6, -.8), (-11.2, 8.6, 4.6), .05, 12, 0); obj(b.done('pole', [MAT['white']]), col); V, F = [], []
    for i in range(22):
        q = i / 21; r_ = .34 - .20 * q
        for k in range(20): a = k * math.pi / 10; V.append((q * 2.3, r_ * math.cos(a) + .10 * math.sin(q * 5) * q, r_ * math.sin(a) * (1 - .10 * q) - .55 * q * q + .03 * math.sin(q * 14)))
    F = [(i * 20 + k, i * 20 + (k + 1) % 20, (i + 1) * 20 + (k + 1) % 20, (i + 1) * 20 + k) for i in range(21) for k in range(20)]; o = obj(mesh('sock', V, F, [MAT['sock']], smooth=True), col); o.location = (-11.2, 8.6, 4.4); o.rotation_euler = (0, 0, .55); NIGHT['sock'] = o
    city(col); NIGHT['warm'] = area('warm', (-12.4, -6.4, 1.9), (-9.6, -6, 0), .5, 60, (1.0, .76, .48))
    # the red button: an ordinary one, on a control post at the edge of the pad
    B = NIGHT['show']['button']; bx, by, bz, yw = B['x'], B['y'], B['z'], B['yaw']; NIGHT['btn'] = (bx, by); p = bpy.data.objects.new('post', None); col.objects.link(p); p.location = (bx, by, 0); p.rotation_euler = (0, 0, yw + math.pi / 2); top = bz - .036
    def child(me): o = obj(me, col); o.parent = p; return o
    MAT['plate'] = material('plate', lambda t: pbsdf(t, Base_Color=t.img('plate', uv(t)), Roughness=.38, Coat_Weight=.3)); MAT['boxgrey'] = material('boxgrey', lambda t: pbsdf(t, Base_Color=(.30, .31, .32, 1), Roughness=.42, Normal=t.bump(t.noise(ob(t), 260, 3), .12, .001, t.add('ShaderNodeBevel', {'samples': 4}, Radius=.004))))
    b = Build(); b.box((0, -.02, top / 2 - .04), (.050, .050, top - .09), mat=0, bev=.004); b.box((0, -.02, .006), (.17, .17, .012), mat=0, bev=.003); [b.tube((x, y - .02, .010), (x, y - .02, .030), .008, 6, 2) for x in (-.065, .065) for y in (-.065, .065)]; b.box((0, 0, top - .055), (.150, .165, .108), mat=1, bev=.006); b.box((0, 0, top - .108), (.152, .167, .004), mat=3); [b.tube((x, y, top - .002), (x, y, top + .003), .0055, 8, 2) for x in (-.062, .062) for y in (-.069, .069)]
    b.tube((.05, -.03, top - .10), (.05, -.05, .05), .010, 8, 3); b.tube((.05, -.05, .05), (.05, -.9, -.12), .010, 8, 3); b.tube((.052, .085, top - .04), (.052, .090, top - .04), .006, 10, 4); child(b.done('controlpost', [MAT['galv'], MAT['boxgrey'], MAT['steel'], MAT['mesh'], MAT['gled']])); w_ = .064
    child(mesh('plate', [(-w_, -w_ - .006, top + .0012), (w_, -w_ - .006, top + .0012), (w_, w_ + .006, top + .0012), (-w_, w_ + .006, top + .0012)], [(0, 1, 2, 3)], [MAT['plate']], [(1, 1), (0, 1), (0, 0), (1, 0)]))
    def turned(prof, m, name): V, F = lathe(prof, 48); o = child(mesh(name, V, F, [MAT[m]], smooth=True)); md = o.modifiers.new('e', 'EDGE_SPLIT'); md.split_angle = .6; return o
    turned([(.0255, top), (.0255, top + .010), (.0225, top + .013), (.0165, top + .013), (.0165, top)], 'steel', 'collar'); NIGHT['button'] = turned([(.0135, 0), (.0135, .014), (.0285, .016), (.0305, .020), (.0300, .026), (.0250, .033), (.0140, .0375), (0, .0385)], 'button', 'mushroom'); NIGHT['button'].location.z = NIGHT['rest'] = top + .006
    m = bpy.data.lights.new('moon', 'SUN'); m.energy = .14; m.color = (.74, .84, 1.0); m.angle = .02; o = obj(m, col, 'moon'); o.rotation_euler = Vector((.55, -.42, -.55)).to_track_quat('-Z', 'Y').to_euler(); NIGHT['moon'] = o
    NIGHT['rim'] = [area('rim%d' % s, (-8.4, s * 9.3, 1.2 + (s > 0) * 1.0), (0, 0, .9), 1.0, 0, (1, 1, 1), .45) for s in (-1, 1)]; NIGHT['key'] = area('key', (4, 0, 4), (0, 0, 1), 1.5, 0, (1.0, .95, .88), None, .75); NIGHT['fill'] = area('fill', (10.5, -5, 6.5), (0, 0, .8), 4.0, 0, (.82, .90, 1.0))
