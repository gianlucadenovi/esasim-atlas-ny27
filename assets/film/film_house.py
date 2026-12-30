"""Atlas and the red button: the test cell of the warehouse, piece by piece, and its light"""
import bpy, bmesh, json, gzip, math, random, sys, os, numpy as np
from mathutils import Matrix, Vector, Quaternion, Euler
from film_base import *
# ── the light of the warehouse: a few lamps still on over the aisle, a cold glow from the far end, the rest in shadow ──────────────

HOUSE = []

# ══ the test cell: low racks, loads on the floor, orange cages, an office with windows at the back, one strong light behind ══════
BACK, SIDE, FAR = -22.8, 9.6, 12.2                                    # the office end, the sunny side (-y), the far side of the corridor (+y)
def cell_materials():
    uv = lambda t: t.add('ShaderNodeTexCoord', out='UV'); ob = lambda t: t.add('ShaderNodeTexCoord', out='Object')
    def concrete(t):
        w = t.vm('ADD', ob(t), t.attr('rest')); a = t.vm('SCALE', w, scale=1 / 5.0); b = t.add('ShaderNodeVectorRotate', {'rotation_type': 'Z_AXIS'}, Vector=t.vm('SCALE', w, scale=1 / 6.7), Angle=.12); f = t.step(t.noise(w, .3, 4), .44, .56)
        c = t.mix(f, t.img('concrete_color', a), t.img('concrete_color', b)); r = t.mix(f, t.img('concrete_rough', a, True), t.img('concrete_rough', b, True)); n = t.nmap(t.mix(f, t.img('concrete_normal', a, True), t.img('concrete_normal', b, True)), .8); c = t.mix(t.m('MULTIPLY', t.step(t.noise(w, .45, 5), .4, .7), .35), c, (.62, .60, .55, 1), 'MULTIPLY')
        x, y, z = t.sep(w); k = t.sep(t.img('floor_marks', t.com(t.m('DIVIDE', t.m('ADD', x, 30.0), 44.0), t.m('DIVIDE', t.m('ADD', y, 9.6), 19.2), 0.0), True)); c = t.mix(1.0, c, (.98, 1.0, .93, 1), 'MULTIPLY')
        c = t.mix(t.m('MULTIPLY', k[0], .46), c, (.42, .425, .375, 1)); c = t.mix(t.m('MULTIPLY', k[1], .75), c, (.56, .57, .53, 1)); c = t.mix(t.m('MULTIPLY', k[2], .90), c, (.030, .075, .235, 1))
        return pbsdf(t, Base_Color=c, Roughness=t.m('ADD', t.m('MULTIPLY', r, .80), .26, clamp=True), Normal=n, Specular_IOR_Level=.34)
    MAT['concrete'] = material('concrete2', concrete)
    MAT['plaster'] = material('plaster', lambda t: pbsdf(t, Base_Color=t.mix(t.step(t.noise(t.vm('ADD', ob(t), t.attr('rest')), .9, 8, .65), .5, .8), (.62, .625, .61, 1), (.44, .43, .40, 1)), Roughness=.75, Normal=t.bump(t.noise(ob(t), 55, 4), .10, .004)))
    MAT['brown'] = material('brown', lambda t: pbsdf(t, Base_Color=(.20, .115, .07, 1), Roughness=.6)); MAT['ceil'] = material('ceil', lambda t: pbsdf(t, Base_Color=(.018, .019, .021, 1), Roughness=.7)); MAT['duct'] = material('duct', lambda t: pbsdf(t, Base_Color=(.05, .052, .055, 1), Metallic=.6, Roughness=.45))
    MAT['plastic'] = material('plastic', lambda t: pbsdf(t, Base_Color=(.010, .045, .30, 1), Roughness=.42, Normal=t.bump(t.noise(ob(t), 120, 3), .15, .002))); MAT['plasticb'] = material('plasticb', lambda t: pbsdf(t, Base_Color=(.013, .013, .014, 1), Roughness=.5, Normal=t.bump(t.noise(ob(t), 120, 3), .15, .002))); MAT['plasticy'] = material('plasticy', lambda t: pbsdf(t, Base_Color=(.75, .46, .02, 1), Roughness=.4)); MAT['bag'] = material('bag', lambda t: pbsdf(t, Base_Color=(.75, .76, .77, 1), Roughness=.32, Subsurface_Weight=.2, Normal=t.bump(t.noise(ob(t), 9, 7, .65), .9, .05)))
    MAT['cage'] = material('cage_', lambda t: (lambda k: pbsdf(t, Base_Color=t.mix(t.m('MULTIPLY', k[0], .8), t.mix(t.m('MULTIPLY', k[2], .5), (.83, .33, .012, 1), (.10, .07, .04, 1)), (.12, .11, .10, 1)), Roughness=t.m('ADD', t.m('MULTIPLY', k[1], .7), .10), Normal=t.nmap(t.img('paint_normal', t.vm('SCALE', uv(t), scale=.5), True), .6)))(t.sep(t.img('paint_mask', t.vm('SCALE', uv(t), scale=.5), True))))
    MAT['tag'] = material('tag', lambda t: pbsdf(t, Base_Color=t.img('tags', uv(t)), Roughness=.45)); MAT['cellsign'] = material('cellsign', lambda t: pbsdf(t, Base_Color=t.img('cellsign', uv(t)), Roughness=.4)); MAT['sticker'] = material('sticker', lambda t: pbsdf(t, Base_Color=(.62, .80, .03, 1), Roughness=.5))
    def trees(t): im = t.img('trees', uv(t), True); return t.add('ShaderNodeEmission', Color=t.mix(1.0, im, im, 'MULTIPLY'), Strength=2.6)
    MAT['danger'] = material('danger', lambda t: pbsdf(t, Base_Color=t.img('danger', uv(t)), Roughness=.42)); MAT['bluep_'] = material('bluep_', lambda t: pbsdf(t, Base_Color=t.mix(t.noise(ob(t), 2.2, 4), (.004, .030, .085, 1), (.010, .075, .16, 1)), Roughness=.16, Coat_Weight=.6, Coat_Roughness=.08, Normal=t.bump(t.noise(t.vm('MULTIPLY', ob(t), (3, 3, .6)), 4, 5), .25, .01))); MAT['ladder'] = material('ladder', lambda t: pbsdf(t, Base_Color=(.035, .20, .48, 1), Roughness=.42)); MAT['pipew'] = material('pipew', lambda t: pbsdf(t, Base_Color=t.mix(t.step(t.noise(ob(t), 2.6, 7, .65), .48, .74), (.60, .58, .52, 1), (.25, .22, .18, 1)), Roughness=.62, Normal=t.bump(t.noise(ob(t), 12, 5), .5, .01)))
    def waffle(t):                                                     # old painted concrete: cream, stained, chipped where things hung
        w = t.vm('ADD', ob(t), t.attr('rest')); st_ = t.step(t.noise(w, .55, 7, .62), .42, .70); ch = t.m('MULTIPLY', t.step(t.noise(w, 5.0, 4, .6), .655, .675), t.step(t.noise(w, .9, 2), .42, .55)); c = t.mix(st_, (.52, .475, .375, 1), (.33, .29, .215, 1)); c = t.mix(t.m('MULTIPLY', t.noise(w, 14, 3), .35), c, (.40, .36, .29, 1)); c = t.mix(t.m('MULTIPLY', ch, .9), c, (.060, .048, .038, 1))
        return pbsdf(t, Base_Color=c, Roughness=.82, Normal=t.bump(t.noise(w, 24, 5), .35, .01), Specular_IOR_Level=.25)
    MAT['waffle'] = material('waffle', waffle); MAT['blackp'] = material('blackp', lambda t: pbsdf(t, Base_Color=t.mix(t.step(t.noise(ob(t), 6, 5), .5, .75), (.022, .021, .021, 1), (.10, .07, .05, 1)), Roughness=.55)); MAT['cable'] = material('cable', lambda t: pbsdf(t, Base_Color=(.035, .035, .036, 1), Roughness=.6)); MAT['redc'] = material('redc', lambda t: pbsdf(t, Base_Color=(.38, .035, .02, 1), Roughness=.5)); MAT['exit'] = material('exit', lambda t: t.add('ShaderNodeEmission', Color=(1.0, .006, .003, 1), Strength=2.6))
    MAT['trees'] = material('trees', trees); MAT['panel'] = material('panel', lambda t: t.add('ShaderNodeEmission', Color=(.93, .97, 1.0, 1), Strength=5.0)); MAT['screen'] = material('screen', lambda t: t.add('ShaderNodeEmission', Color=t.mix(t.step(t.noise(ob(t), 7, 1), .56, .565), (.012, .022, .045, 1), t.mix(t.step(t.noise(ob(t), 60, 2), .5, .54), (.03, .07, .13, 1), (.30, .55, .75, 1))), Strength=1.3))
    def foil(t):                                                       # the wrinkled aluminium jacket of the air ducts
        w = t.vm('ADD', ob(t), t.attr('rest')); a = t.noise(t.vm('MULTIPLY', w, (1.0, 1.6, 1.6)), 5.5, 6, .62); n = t.bump(a, 1.0, .16); n = t.bump(t.noise(w, 21, 5, .65), .8, .028, n)
        return pbsdf(t, Base_Color=t.mix(t.step(a, .35, .75), (.95, .95, .94, 1), (.72, .71, .69, 1)), Metallic=1.0, Roughness=.15, Normal=n)
    MAT['foil'] = material('foil', foil); MAT['tubel'] = material('tubel', lambda t: t.add('ShaderNodeEmission', Color=(.88, .94, 1.0, 1), Strength=22.0)); MAT['purple'] = material('purple', lambda t: pbsdf(t, Base_Color=(.30, .06, .42, 1), Roughness=.5)); MAT['warn'] = material('warn', lambda t: pbsdf(t, Base_Color=t.img('warn', uv(t)), Roughness=.45))
    MAT['corrg'] = material('corrg', lambda t: pbsdf(t, Base_Color=t.mix(t.step(t.noise(ob(t), 1.3, 6), .4, .7), (.42, .44, .46, 1), (.26, .27, .29, 1)), Metallic=.25, Roughness=.45)); MAT['corrw'] = material('corrw', lambda t: t.add('ShaderNodeAddShader', _0=t.add('ShaderNodeEmission', Color=t.mix(t.step(t.noise(ob(t), .8, 5), .35, .7), (1.0, .95, .86, 1), (.42, .42, .40, 1)), Strength=1.5), _1=pbsdf(t, Base_Color=(.6, .6, .58, 1), Roughness=.3)))
    MAT['stackb'] = material('stackb', lambda t: pbsdf(t, Base_Color=(.010, .014, .018, 1), Roughness=.20, Coat_Weight=.4)); MAT['machine'] = material('machine', lambda t: pbsdf(t, Base_Color=(.58, .56, .50, 1), Roughness=.45)); MAT['redp'] = material('redp', lambda t: pbsdf(t, Base_Color=(.42, .02, .015, 1), Roughness=.4))
    def ring(t):                                                       # the light around the face: white, and an amber part that says "awake"
        x, y, z = t.sep(ob(t)); am = t.m('MULTIPLY', t.step(t.m('MULTIPLY', y, -1.0), .058, .088), t.step(z, .075, .13)); e = t.n.new('ShaderNodeEmission'); e.name = 'ring'; t.put(e.inputs[0], t.mix(am, (.90, .95, 1.0, 1), (1.0, .36, .03, 1))); e.inputs[1].default_value = 9.0; return e.outputs[0]
    MAT['ring'] = material('ring2', ring)
def pieces():
    cell_materials(); K, I = {}, {}
    def put(kind, p, rz=0.0, rx=0.0, ry=0.0, s=(1, 1, 1), tint=(1, 1, 1)): I.setdefault(kind, []).append((p, (rx, ry, rz), s, tint))
    H, D = 2.78, 1.07; b = Build()
    for y in (-D / 2, D / 2):
        for d in (-1, 1): b.box((d * .040, y, H / 2), (.005, .078, H), mat=0)
        b.box((0, y + (.037 if y < 0 else -.037), H / 2), (.080, .005, H)); b.box((0, y, .005), (.15, .15, .010), mat=0)
        for z in np.arange(.10, H - .05, .0508):
            for q in (-.017, .017): b.box((.0432, y + q, z), (.0016, .0125, .022), mat=2); b.box((-.0432, y + q, z), (.0016, .0125, .022), mat=2)
        for sx, sy in ((-1, -1), (1, 1)): b.tube((sx * .055, y + sy * .055, .008), (sx * .055, y + sy * .055, .034), .011, 6, 1)
    e = D / 2 - .03; Z = [.16, .80, 1.44, 2.08, 2.68]
    for i, (z0, z1) in enumerate(zip(Z, Z[1:])): q = 1 if i % 2 else -1; b.box((0, 0, (z0 + z1) / 2), (.030, math.hypot(2 * e, z1 - z0), .030), Matrix.Rotation(q * math.atan2(z1 - z0, 2 * e), 3, 'X'))
    for z in (.10, 1.12, 2.08, 2.70): b.box((0, 0, z), (.030, 2 * e, .030))
    K['frame'] = b.done('frame', [MAT['green'], MAT['steel'], MAT['mesh']])
    b = Build(); L = 2.62; b.box((0, 0, 0), (L, .042, .110), bev=.006); b.box((0, .012, .064), (L, .020, .020), bev=.003)
    for i in range(44): b.box((-L / 2 + .03 + i * L / 44, -.012, .068), (.022, .018, .024), bev=.002)          # the toothed edge
    for x in (-L / 2 + .006, L / 2 - .006): b.box((x, -.006, -.015), (.012, .060, .22), bev=.003); b.box((x * .985, -.026, -.015), (.05, .010, .20), bev=.003); [b.tube((x * .985, -.030, z), (x * .985, -.037, z), .008, 8, 1) for z in (-.09, .05)]
    K['beam'] = b.done('beam', [MAT['orange'], MAT['steel']]); b = Build(); b.box((0, 0, 0), (.115, .003, .062)); K['sticker'] = b.done('sticker', [MAT['sticker']])
    b = Build(); [b.tube((-1.29 + i * 2.58 / 50, -.52, 0), (-1.29 + i * 2.58 / 50, .52, 0), .0024, 4) for i in range(51)]; [b.tube((-1.30, -.52 + i * .104, .004), (1.30, -.52 + i * .104, .004), .0024, 4) for i in range(11)]; [b.box((x, 0, -.02), (.04, 1.04, .03)) for x in (-.85, 0, .85)]; K['wire'] = b.done('wire', [MAT['mesh']])
    for kind, m in (('pallet', 'wood'), ('palletr', 'woodred')):
        b = Build()
        for i in range(7): b.box((0, -.46 + i * .153, .133), (1.22, .092 if i % 2 else .125, .018), bev=.002)
        for x in (-.57, 0, .57): b.box((x, 0, .075), (.038, 1.02, .092), bev=.002)
        for y in (-.44, 0, .44): b.box((0, y, .012), (1.22, .11, .018), bev=.002)
        K[kind] = b.done(kind, [MAT[m]])
    for kind, m in (('palletb', 'plastic'), ('palletk', 'plasticb')):
        b = Build(); [b.box((-.56 + i * .112, 0, .137), (.070, 1.02, .022), bev=.004) for i in range(11)]; [b.box((0, y, .134), (1.20, .05, .028), bev=.004) for y in (-.49, 0, .49)]; [b.box((x, y, .068), (.17, .14, .11), bev=.012) for x in (-.51, 0, .51) for y in (-.43, 0, .43)]; [b.box((0, y, .012), (1.20, .13, .022), bev=.004) for y in (-.43, 0, .43)]; K[kind] = b.done(kind, [MAT[m]])
    keep = K.copy(); K.update(CARTONS()); b = Build()                          # an open carton: walls and flaps
    for x, y, w, d, r in ((0, -.5, 1, .012, 0), (0, .5, 1, .012, 0), (-.5, 0, .012, 1, 0), (.5, 0, .012, 1, 0)): b.box((x, y, 0), (w, d, 1), uvscale=2.0, uvoff=(.02, .02))
    b.box((0, 0, -.49), (1, 1, .012), uvscale=2.0); b.box((0, -.72, .40), (.98, .44, .012), Matrix.Rotation(.62, 3, 'X'), uvscale=2.0); b.box((0, .70, .55), (.98, .44, .012), Matrix.Rotation(.25, 3, 'X'), uvscale=2.0); b.box((.72, 0, .42), (.44, .98, .012), Matrix.Rotation(.5, 3, 'Y'), uvscale=2.0); b.box((-.68, 0, .60), (.42, .98, .012), Matrix.Rotation(.45, 3, 'Y'), uvscale=2.0); K['open'] = b.done('open', [MAT['carton']])
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=4, radius=.5)
    from mathutils import noise as mn
    for v in bm.verts: q = mn.noise(v.co * 3.1) * .16 + mn.noise(v.co * 8) * .05; v.co *= 1 + q; v.co.z = max(v.co.z * .55, -.16)
    me = bpy.data.meshes.new('bag'); bm.to_mesh(me); bm.free(); me.materials.append(MAT['bag']); me.polygons.foreach_set('use_smooth', [True] * len(me.polygons)); K['bag'] = me
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=14, use_grid_fill=True)
    for v in bm.verts: q = Vector((v.co.x * 5, v.co.y * 5, v.co.z * 2.2)); v.co += v.co.normalized() * (mn.noise(q) * .022 + mn.noise(q * 3) * .008)
    me = bpy.data.meshes.new('wrap'); bm.to_mesh(me); bm.free(); me.materials.append(MAT['film']); me.polygons.foreach_set('use_smooth', [True] * len(me.polygons)); K['wrap'] = me
    b = Build(); b.box((0, 0, -.075), (2.496, 2.496, .15), bev=.003); K['slab'] = b.done('slab', [MAT['concrete']])
    b = Build(); b.box((0, 0, 0), (1.498, .10, 2.748), bev=.002); K['wall'] = b.done('wall', [MAT['plaster']]); b = Build(); cx, cy = 1.20, 1.10                                        # the waffle ceiling, seen from below: big square coffers, some eleven of them in sight between the racks
    for i in range(3):
        for j_ in range(3):
            x, y = -1.8 + cx * (i + .5), -1.65 + cy * (j_ + .5); o_ = len(b.V)
            for q, z in ((0, 0), (.110, 0), (.130, .020), (.205, .300), (.250, .335)): b.V += [Vector((x + sx * (cx / 2 - q), y + sy * (cy / 2 - q), z)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            F_ = [(o_ + k * 4 + n, o_ + (k + 1) * 4 + n, o_ + (k + 1) * 4 + (n + 1) % 4, o_ + k * 4 + (n + 1) % 4) for k in range(4) for n in range(4)] + [(o_ + 19, o_ + 18, o_ + 17, o_ + 16)]; b.F += [list(f) for f in F_]; b.M += [0] * len(F_); b.U += [(0, 0)] * (4 * len(F_))
    b.box((0, 0, .40), (3.6, 3.3, .08)); K['deck'] = b.done('deck', [MAT['waffle']])
    b = Build(); b.tube((0, -1.8, 0), (0, 1.8, 0), .027, 12, 0); [b.tube((0, y, 0), (0, y + .06, 0), .038, 12, 0) for y in (-1.78, -.03, 1.72)]; b.tube((0, .9, 0), (0, .9, -.09), .012, 8, 0); b.tube((0, .9, -.10), (0, .9, -.092), .030, 12, 0); [b.tube((0, y, 0), (0, y, .34), .005, 5, 0) for y in (-1.2, 1.2)]; [b.tube((0, y - .012, 0), (0, y + .012, 0), .036, 12, 0) for y in (-1.2, 1.2)]; K['sprink'] = b.done('sprink', [MAT['blackp']], True)
    for q, (m_, r_, dip) in enumerate((('cable', .006, .10), ('cable', .009, .22), ('redc', .008, .05))):
        b = Build(); L_ = 14; P_ = [Vector((-1.8 + 3.6 * i / L_, .05 * math.sin(i * 1.7 + q), -dip * (1 - ((i - L_ / 2) / (L_ / 2)) ** 2) + .012 * math.sin(i * 2.9))) for i in range(L_ + 1)]; [b.tube(u, v, r_, 6, 0) for u, v in zip(P_, P_[1:])]; b.tube(P_[0], P_[0] + Vector((0, 0, .30)), .004, 4, 0); K['wire%d' % q] = b.done('wire%d' % q, [MAT[m_]], True)
    b = Build(); P_ = [Vector((.05 * math.sin(i * .9), .04 * math.sin(i * 1.3 + 1), -.105 * i)) for i in range(11)]; [b.tube(u, v, .007, 6, 0) for u, v in zip(P_, P_[1:])]; b.box((.05, .04, -1.10), (.05, .05, .09), mat=0); K['drop'] = b.done('drop', [MAT['cable']])
    b = Build(); b.box((0, 0, 0), (.09, .30, .20), mat=0, bev=.01); b.box((.047, 0, 0), (.004, .26, .16), mat=1); b.box((-.047, 0, 0), (.004, .26, .16), mat=1); b.tube((0, 0, .1), (0, 0, .75), .010, 8, 0); K['exit'] = b.done('exit', [MAT['white'], MAT['exit']])
    b = Build(); b.box((0, 0, 0), (.34, .34, .10), mat=0, bev=.03); b.box((0, 0, -.052), (.27, .27, .006), mat=1); b.tube((0, 0, .05), (0, 0, .60), .008, 6, 0); K['hibay'] = b.done('hibay', [MAT['white'], MAT['lamp']])
    b = Build(); [b.box((0, 0, z), (.10, 19.4, .014)) for z in (.24, -.24)]; b.box((0, 0, 0), (.010, 19.4, .48)); K['truss'] = b.done('truss', [MAT['ceil']])
    b = Build(); b.tube((-1.75, 0, 0), (1.75, 0, 0), .24, 20, 0); [b.tube((x, 0, 0), (x + .03, 0, 0), .252, 20, 0) for x in (-1.7, 0, 1.68)]; K['duct'] = b.done('duct', [MAT['duct']], True); b = Build(); b.tube((-1.75, 0, 0), (1.75, 0, 0), .030, 10, 0); b.tube((0, 0, 0), (0, 0, -.10), .010, 8, 0); K['pipe'] = b.done('pipe', [MAT['orange']])
    b = Build(); b.box((0, 0, 0), (1.22, .30, .07), mat=0, bev=.01); b.box((0, 0, -.037), (1.15, .235, .006), mat=1); [b.tube((x, 0, .03), (x, 0, .55), .003, 4, 0) for x in (-.5, .5)]; K['lamp'] = b.done('lamp', [MAT['white'], MAT['lamp']]); b = Build(); b.box((0, 0, 0), (1.22, .30, .07), mat=0, bev=.01); b.box((0, 0, -.037), (1.15, .235, .006), mat=0); K['lampoff'] = b.done('lampoff', [MAT['white']])
    # cage: posts, panels of black wire in an orange frame, the door's head
    b = Build(); b.box((0, 0, 1.70), (.080, .080, 3.4), bev=.006); b.box((0, 0, .006), (.19, .19, .012)); [b.box((sx * .042, sy * .034, z), (.014, .030, .060), mat=1, bev=.002) for z in (.35, 1.05, 1.75, 2.45, 3.12) for sx in (-1, 1) for sy in (-1, 1)]; [b.tube((sx * .07, sy * .07, .01), (sx * .07, sy * .07, .026), .010, 6, 1) for sx in (-1, 1) for sy in (-1, 1)]; K['post'] = b.done('post', [MAT['cage'], MAT['steel']]); b = Build(); W_ = 1.46
    for z in (.16, 1.62, 3.28): b.box((0, 0, z), (.036, W_, .050), bev=.003)
    for y in (-W_ / 2, W_ / 2): b.box((0, y, 1.72), (.036, .036, 3.14), bev=.003)
    [b.tube((0, -W_ / 2 + i * .0486, .17), (0, -W_ / 2 + i * .0486, 3.27), .0021, 4, 1) for i in range(31)]; [b.tube((0, -W_ / 2, .18 + i * .0486), (0, W_ / 2, .18 + i * .0486), .0021, 4, 1) for i in range(64)]; K['cage'] = b.done('cage', [MAT['cage'], MAT['mesh']])
    b = Build(); b.box((0, 0, 2.62), (.08, 2.12, .08), bev=.006); b.box((0, 0, 3.30), (.08, 2.12, .08), bev=.006); K['head'] = b.done('head', [MAT['cage']])
    def board(name, w, h, m, U): V = [(.0, -w / 2, -h / 2), (.0, w / 2, -h / 2), (.0, w / 2, h / 2), (.0, -w / 2, h / 2)]; return mesh(name, V, [(0, 1, 2, 3)], [MAT[m]], [(U[0], U[1]), (U[2], U[1]), (U[2], U[3]), (U[0], U[3])])
    for q in range(4): K['tag%d' % q] = board('tag%d' % q, .30, .30, 'tag', (.5 * (q % 2) + .01, 1 - .5 * (q // 2) - .49, .5 * (q % 2) + .49, 1 - .5 * (q // 2) - .01))
    K['danger'] = board('danger', .50, .70, 'danger', (0, 0, 1, 1)); K['cellsign'] = board('cellsign', 1.60, .60, 'cellsign', (0, 0, 1, 1)); K['view'] = board('view', 3.9, 1.65, 'trees', (0, 0, 1, 1))
    b = Build(); [b.box((0, 0, z), (.12, 4.06, .10), bev=.004) for z in (-.86, .86)]; [b.box((0, y, 0), (.12, .09, 1.75), bev=.004) for y in (-2.0, -.67, .67, 2.0)]; K['sash'] = b.done('sash', [MAT['plasticb']]); b = Build(); b.box((0, 0, 0), (.62, .62, .03)); K['panel'] = b.done('panel', [MAT['panel']])
    b = Build(); b.box((0, 0, .73), (.75, 1.55, .035), mat=0, bev=.004); [b.box((x, y, .36), (.05, .05, .72), mat=1) for x in (-.33, .33) for y in (-.72, .72)]; [(b.box((-.12, y, 1.08), (.025, .56, .34), mat=1, bev=.004), b.box((-.105, y, 1.08), (.004, .53, .31), mat=2), b.box((-.14, y, .86), (.05, .06, .22), mat=1)) for y in (-.36, .30)]; b.box((.15, .05, .755), (.14, .42, .02), mat=1); b.box((-.05, .66, .40), (.42, .19, .42), mat=1, bev=.01); K['desk'] = b.done('desk', [MAT['white'], MAT['plasticb'], MAT['screen']])
    b = Build(); b.box((0, 0, .48), (.50, .50, .08), bev=.03); b.box((.24, 0, .85), (.07, .46, .56), bev=.03); b.tube((0, 0, .10), (0, 0, .46), .03, 10); [b.box((.15 * math.cos(a), .15 * math.sin(a), .08), (.30, .04, .03), Matrix.Rotation(a, 3, 'Z')) for a in (0, 1.26, 2.51, 3.77, 5.03)]; K['chair'] = b.done('chair', [MAT['plasticb']])
    b = Build(); b.box((0, 0, 2.75), (.95, .95, 5.5), bev=.006); K['pillar'] = b.done('pillar', [MAT['plaster']]); b = Build(); b.box((0, 0, 2.75), (.04, .72, 5.5)); K['stripe'] = b.done('stripe', [MAT['brown']])
    b = Build(); b.tube((0, 0, 0), (0, 0, 1.0), .055, 16); b.box((0, 0, .006), (.22, .22, .012)); K['bollard'] = b.done('bollard', [MAT['plasticy']], True); b = Build(); b.box((0, 0, .36), (.42, .60, .60), bev=.03); b.box((0, 0, .70), (.46, .64, .09), bev=.02); K['bin'] = b.done('bin', [MAT['plasticy']])
    # what else stands in the two photographs: a blue step ladder, stacks of blue panels behind the far cage, a lagged pipe, pendant lamps
    b = Build(); T = lambda q, z: q * (.52 - .40 * z / 1.95)
    for q in (-1, 1):
        for y in (-1, 1): b.tube((T(q, 0), y * .27, 0), (T(q, 1.95), y * .17, 1.95), .021, 8, 0)
        [b.box((T(q, z), 0, z), (.085 if q < 0 else .03, .54 - .10 * z / .98, .024), mat=1) for z in ((.30, .60, .90, 1.20, 1.50) if q < 0 else (.45, 1.05, 1.60))]
    b.box((0, 0, 1.97), (.30, .40, .05), mat=2, bev=.01); K['ladder'] = b.done('ladder', [MAT['ladder'], MAT['steel'], MAT['plasticb']])
    b = Build(); [b.box((0, -.60 + i * .0245, 1.22), (1.02, .017, 2.10)) for i in range(50)]; [b.box((0, 0, z), (1.05, 1.25, .03)) for z in (.60, 1.75)]; K['stack'] = b.done('stack', [MAT['bluep_']])
    b = Build(); b.tube((-1.86, 0, 0), (1.86, 0, 0), .17, 24, 0); [b.tube((x, 0, 0), (x + .09, 0, 0), .182, 24, 1 if x in (-1.8, 1.7) else 0) for x in (-1.8, -.6, .6, 1.7)]; b.tube((.2, 0, .1), (.2, 0, .55), .010, 8, 1); K['bigpipe'] = b.done('bigpipe', [MAT['pipew'], MAT['blackp']], True); K['bigpipeb'] = b.done('bigpipeb', [MAT['blackp'], MAT['blackp']], True)
    b = Build(); b.tube((0, 0, .12), (0, 0, 1.4), .008, 6, 0); [b.tube((0, 0, z_), (0, 0, z_ + .022), r_, 24, 0) for r_, z_ in ((.215, -.015), (.185, .006), (.150, .027), (.115, .048), (.085, .069), (.050, .090))]; K['pend'] = b.done('pend', [MAT['plasticb']])
    # what the video shows besides: foil ducts and their elbow, light bars, corrugated sheets, a round column, a stacker, a pallet jack, tapes
    def sweep(name, P, Tn, r_, mat, seg=48, amp=.034):                 # a wrinkled tube along a path
        V, F = [], []
        for i, (p, tn) in enumerate(zip(P, Tn)):
            tn = Vector(tn).normalized(); u = tn.cross(Vector((0, 0, 1))).normalized(); w = Vector((0, 0, 1))
            for k in range(seg): a = 2 * math.pi * k / seg; d = u * math.cos(a) + w * math.sin(a); q = Vector(p) + d * r_; n_ = mn.noise(q * 3.2) + .55 * mn.noise(q * 8.0); V.append(q + d * (amp * n_ + (.012 if i % 12 < 2 else 0)))
        for i in range(len(P) - 1): F += [(i * seg + k, (i + 1) * seg + k, (i + 1) * seg + (k + 1) % seg, i * seg + (k + 1) % seg) for k in range(seg)]
        return mesh(name, V, F, [MAT[mat]], None, None, True)
    n_ = 48; K['foil'] = sweep('foil', [(-1.5 + 3.0 * i / n_, 0, 0) for i in range(n_ + 1)], [(1, 0, 0)] * (n_ + 1), .27, 'foil'); A_ = [math.pi / 2 * i / 20 for i in range(21)]; K['foile'] = sweep('foile', [(.55 * math.sin(a), .55 - .55 * math.cos(a), 0) for a in A_], [(math.cos(a), math.sin(a), 0) for a in A_], .27, 'foil')
    b = Build(); b.box((0, .28, 0), (.62, .50, .56), mat=0, bev=.01); b.tube((0, -.02, 0), (0, .06, 0), .30, 28, 1); K['ductbox'] = b.done('ductbox', [MAT['corrg'], MAT['blackp']]); b = Build(); b.tube((-1.83, 0, 0), (1.83, 0, 0), .075, 16, 0); b.tube((.4, 0, 0), (.52, 0, 0), .088, 16, 1); K['midpipe'] = b.done('midpipe', [MAT['pipew'], MAT['blackp']], True); b = Build(); [b.tube((-1.83, y, 0), (1.83, y, 0), .018, 10, 0) for y in (-.16, 0, .13)]; K['conduit'] = b.done('conduit', [MAT['steel']], True)
    b = Build(); b.tube((0, 0, -.60), (0, 0, .60), .034, 14, 0); b.box((0, -.034, 0), (.064, .014, 1.24), mat=1); K['ledbar'] = b.done('ledbar', [MAT['tubel'], MAT['steel']], True)
    def corr(name, m):
        N_ = 132; V = [(-.61 + 1.22 * i / N_, .020 * math.sin(2 * math.pi * i / 11), z) for z in (0, 3.05) for i in range(N_ + 1)]; return mesh(name, V, [(i, i + 1, N_ + 2 + i, N_ + 1 + i) for i in range(N_)], [MAT[m]], None, None, True)
    K['corrg'], K['corrw'] = corr('corrg', 'corrg'), corr('corrw', 'corrw'); b = Build(); b.tube((0, 0, 0), (0, 0, 4.4), .34, 40, 0); K['round'] = b.done('round', [MAT['plaster']], True); K['stackk'] = K['stack'].copy(); K['stackk'].name = 'stackk'; K['stackk'].materials[0] = MAT['stackb']
    b = Build(); b.box((0, 0, 0), (.088, .088, .050)); K['ptape'] = b.done('ptape', [MAT['purple']]); b = Build(); b.box((0, 0, .001), (.30, .065, .002)); K['ftape'] = b.done('ftape', [MAT['sticker']]); K['warn'] = board('warn', .42, .30, 'warn', (0, 0, 1, 1))
    b = Build(); [b.box((.55, y, .09), (1.15, .16, .06), mat=0, bev=.01) for y in (-.19, .19)]; b.box((-.10, 0, .16), (.22, .56, .16), mat=0, bev=.02); b.tube((-.14, 0, .2), (-.40, 0, 1.12), .020, 10, 1); [b.tube((-.40, y * .02, 1.12), (-.47, y * .13, 1.22), .016, 8, 1) for y in (-1, 1)]; b.tube((-.47, -.13, 1.22), (-.47, .13, 1.22), .018, 8, 1); [b.tube((-.18, y - .03, .09), (-.18, y + .03, .09), .09, 16, 1) for y in (-.1, .1)]; K['jack'] = b.done('jack', [MAT['redp'], MAT['plasticb']])
    b = Build(); b.box((-.45, 0, .55), (.80, .86, .82), mat=0, bev=.06); b.box((-.45, 0, .16), (.88, .90, .16), mat=1, bev=.03); [b.box((.05, y, 1.05), (.09, .10, 2.02), mat=1, bev=.006) for y in (-.34, -.20, .20, .34)]; [b.box((.05, 0, z), (.07, .72, .09), mat=1) for z in (.30, 1.10, 2.02)]; [b.box((.68, y, .11), (1.15, .16, .05), mat=1, bev=.008) for y in (-.26, .26)]; b.box((.12, 0, .42), (.05, .74, .46), mat=1); b.tube((-.85, 0, .55), (-1.20, 0, 1.15), .026, 10, 1); b.tube((-1.20, -.16, 1.15), (-1.20, .16, 1.15), .022, 8, 1); b.tube((-.45, .22, .96), (-.45, .22, 1.03), .045, 14, 2); K['lift'] = b.done('lift', [MAT['machine'], MAT['plasticb'], MAT['redp']])
    # ── where things stand ──
    rr = random.Random(5)
    for i in range(18):
        for j in range(9): put('slab', (-29 + 2.5 * i, -8.75 + 2.5 * j, 0))
    def load(x, y, seed, side, style=None, pal=None):
        r = random.Random(seed); T = lambda: (1 - .20 * r.random(), 1 - .23 * r.random(), 1 - .27 * r.random()); kind = r.choice(['palletr', 'pallet', 'palletk', 'palletb', 'pallet', 'palletr']); a = (r.random() - .5) * .10; kind = pal or kind; put(kind, (x, y, 0), a); z0 = .147; M = Matrix.Rotation(a, 3, 'Z')
        def box(dx, dy, z, w, d, h, rot=0.0, k=None): p = M @ Vector((dx, dy, 0)); put(k or 'carton%d' % r.randrange(4), (x + p.x, y + p.y, z + h / 2 + .001), a + rot + (math.pi if r.random() < .5 else 0), s=(w, d, h), tint=T())
        style = r.random() if style is None else style; j = lambda q=.02: (r.random() - .5) * 2 * q
        if style == 2:                                                 # sacks, and an open box thrown on them
            for q in range(7): put('bag', (x - .62 + .30 * (q % 4) + j(.05), y - .22 + .22 * (q // 4) * 2 + j(.05), z0 + .06 + .11 * (q % 3 > 1)), 1.5 + j(.3), s=(.62, .44, .30))
            box(.38, .06, z0, .46, .62, .60, .04); box(-.34, .10, z0 + .24, .56, .50, .42, .35, 'open'); return
        if style == 3:                                                 # one tall load wrapped in film, small boxes in front
            h = 1.62; box(0, 0, z0, 1.10, .92, h, 0); put('wrap', (x, y, z0 + h / 2), a, s=(1.20, 1.02, h + .06)); return
        if style == 4:                                                 # half wrapped cartons with a carton or two on top
            [[box((i - .5) * .585, (k - .5) * .49, z0 + l * .30, .575, .48, .295, 0) for i in range(2) for k in range(2)] for l in range(3)]; put('wrap', (x, y, z0 + .45), a, s=(1.225, 1.03, .95)); [box(-.3 + .5 * i, j(.1), z0 + .91, .46, .42, .36, j(.1)) for i in range(2)]; return
        if style < .36:                                                # big boxes below, smaller ones thrown on top
            h1 = .36 + r.random() * .12; hs = [h1 * (.86 + .14 * r.random()) for _ in range(4)]; [box((i - .5) * .60 + j(), (k - .5) * .50 + j(), z0, .57, .47, hs[2 * i + k], j(.04)) for i in range(2) for k in range(2)]; z = z0 + max(hs); h2 = .26 + r.random() * .08; n = r.randrange(2, 4); [box(-.38 + i * .42 + j(.04), j(.12), z, .40, .50, h2 * (.9 + .1 * r.random()), j(.16)) for i in range(n)]
            if r.random() < .7: box(j(.2), j(.1), z + h2, .46, .38, .27, .3 + j(.3))
            if r.random() < .35: put('bag', (x + j(.3), y + j(.2), z + h2 + .12), r.random() * 6, s=(.62, .48, .55))
        elif style < .62:                                              # wrapped in film
            h, z, n = .30 + r.random() * .10, z0, r.randrange(2, 5); [[box((i - .5) * .585, (k - .5) * .49, z0 + l * h, .575, .48, h * .985, 0) for i in range(2) for k in range(2)] for l in range(n)]; put('wrap', (x, y, z0 + n * h / 2 + .005), a, s=(1.225, 1.03, n * h + .05))
        elif style < .84:                                              # one row of tall boxes, and an open one
            h = .52 + r.random() * .22; [box(-.42 + i * .42, .18 + j(.03), z0, .40, .56, h * (.8 + .2 * r.random()), j(.05)) for i in range(3)]; box(-.25, -.36, z0, .55, .34, .30, j(.08)); box(.32, -.34, z0, .50, .34, .26, j(.1), 'open' if r.random() < .7 else None)
        else: [box(-.40 + i * .41, (k - .5) * .5, z0, .39, .47, .24 + .03 * r.random(), j(.03)) for i in range(3) for k in range(2)]; box(j(.3), j(.2), z0 + .27, .55, .45, .32, j(.3))
    sd = 0; bays = [-19.9 + 2.72 * i for i in range(11)]
    PLAN = {1: ['stack', (.2, 'pallet'), 'col', (.5, 'palletb'), (2, 'pallet'), (.1, 'palletk'), (.5, 'palletb'), 'col', (3, 'pallet'), (.2, 'pallet')], -1: [(.9, 'palletr'), (.5, 'palletb'), (.1, 'palletk'), (.7, 'pallet'), (4, 'pallet'), (.9, 'palletr'), None, (.1, 'palletr'), (.2, 'palletr'), (.5, 'palletb')]}
    for s in (-1, 1):
        Y = 3.75
        for i, x in enumerate(bays):
            put('frame', (x, s * Y, 0)); tg = (i * 3 + (s > 0)) % 4
            if i in ((0, 3, 7) if s < 0 else (2, 8)): put('tag%d' % tg, (x + .049, s * (Y - D / 2 + .01), 1.62)); s < 0 and put('tag%d' % ((tg + 1) % 4), (x - .049, s * (Y - D / 2 + .01), 1.95), math.pi)
            if s > 0 and i not in (3, 7): put('ledbar', (x, Y + D / 2 + .055, 1.86), math.pi)          # the light bars on the corridor side
            if i == len(bays) - 1: continue
            for h in (2.22, 2.67):
                for d in (-1, 1): put('beam', (x + 1.36, s * Y + d * (D / 2 - .012), h), 0 if d < 0 else math.pi)
                put('wire', (x + 1.36, s * Y, h + .085))
            if i % 2 == 0: put('sticker', (x + .62, s * (Y - D / 2) - s * .012, 2.22), 0)
            sd += 1; r = random.Random(sd * 31 + 8); p = PLAN[s][i]; cx_ = x + 1.36
            if p == 'stack':                                           # the tower of empty pallets
                for q in range(13): put('pallet', (cx_ - .1 + (r.random() - .5) * .07, s * Y + (r.random() - .5) * .06, .147 * q), (r.random() - .5) * .07)
            elif p == 'col': put('pillar', (cx_, s * (Y + .30), 0), s=(.84, .84, 1))
            elif p: load(cx_ + (r.random() - .5) * .5, s * (Y + (r.random() - .5) * .12), sd, s, *p)
    put('round', (8.7, 3.95, 0)); put('danger', (bays[6] - .055, 3.75 - D / 2 - .012, 1.52), math.pi); put('danger', (bays[2] + .055, 3.75 - D / 2 - .012, 1.55)); put('danger', (bays[8] + .055, -(3.75 - D / 2) + .012, 1.55))
    put('ladder', (-.9, -2.62, 0), 1.45)
    # above: the lagged pipe runs with the aisle to the big cross pipe; the foil duct beside it turns off across the aisle
    [put('bigpipe' if i < 7 else 'bigpipeb', (-22.5 + 3.62 * i, -1.55, 3.86)) for i in range(10)]; [put('bigpipe', (1.45, -7.75 + 3.68 * i, 3.60), math.pi / 2) for i in range(6)]; [put('midpipe', (.98, -7.75 + 3.64 * i, 3.92), math.pi / 2) for i in range(6)]; [put('conduit', (.45, -7.75 + 3.64 * i, 4.22), math.pi / 2) for i in range(6)]
    [put('foil', (-19.0 + 3.0 * i, -.72, 3.76)) for i in range(5)]; put('foile', (-5.5, -.72, 3.76)); put('foil', (-4.95, 1.33, 3.76), math.pi / 2); put('ductbox', (-4.95, 2.83, 3.76)); [put('foil', (-20.5 + 3.0 * i, 5.75, 3.76)) for i in range(5)]; put('ductbox', (-7.5, 5.75, 3.76), -math.pi / 2); [put('foil', (-11.0 + 3.0 * i, -7.1, 3.76)) for i in range(4)]; [put('midpipe', (-20.5 + 3.64 * i, -1.13, 3.98), s=(1, .5, .5)) for i in range(6)]
    [put('pend', (-19.5 + 4.4 * i, (-1) ** i * 2.0, 3.35)) for i in range(8)]
    for i, y in enumerate((-7.6, -6.2, -4.7, -3.2, -1.7, -.3, 1.1, 2.6, 4.1, 5.6)): put('palletb' if i % 3 else 'palletk', (14.75, y, 0), math.pi / 2); put('stack' if i in (0, 1, 6, 7, 9) else 'stackk', (14.75, y, 0), .02 * ((i * 7) % 5 - 2), s=(1, 1.14, .86 + .04 * ((i * 3) % 5))); i in (6, 7, 9) and put('wrap', (14.75, y, 1.05), 0, s=(1.12, 1.34, 1.95))
    for i in range(11): put('post', (13.35, -8.5 + 1.55 * i, 0)); i < 10 and put('cage', (13.35, -8.5 + 1.55 * i + .775, 0))
    put('warn', (13.29, -.75, 1.62), math.pi)
    # the corridor's fence, and what is parked behind it
    n = 23
    for i in range(n + 1): x = 13.35 - 1.55 * i; put('post', (x, 7.0, 0)); i < n and put('cage', (x - .775, 7.0, 0), math.pi / 2)
    for z in (1.18, 1.36): put('ptape', (13.35 - 1.55 * 12, 7.0, z))
    [put('ftape', (x, y, 0), a) for x, y, a in ((-6.6, 6.35, 1.1), (-13.0, 6.3, 1.4), (1.2, 6.4, 1.2), (-9.4, -2.3, .3), (3.4, 2.2, 1.3))]
    put('lift', (-8.6, 9.3, 0), -.5); put('lift', (4.6, 10.2, 0), 2.6); put('jack', (-13.6, 8.7, 0), 2.5); put('pallet', (-12.2, 9.8, 0), .4); put('bag', (-12.2, 9.8, .24), .4, s=(1.0, .8, .5)); put('jack', (.4, 8.9, 0), .8)
    for q, (x, y, st__, pk) in enumerate(((-5.4, 10.0, .2, 'palletk'), (-3.4, 9.6, .5, 'palletb'), (-17.4, 9.8, .1, 'pallet'), (7.8, 9.0, 3, 'pallet'), (2.6, 9.0, .7, 'palletb'))): load(x, y, 200 + q, 1, st__, pk)
    for q, (x, y) in enumerate(((-15.4, 10.6), (-1.0, 10.8), (9.8, 10.6), (11.4, 10.4))): put('stackk', (x, y, 0), .3 * q)
    [put('corrg', (-20.5 + 1.2 * i, 11.95, .35)) for i in range(26)]
    # behind the cage of the sunny side: bright corrugated sheets with the daylight on them, and cartons
    [put('corrw' if 3 < i < 17 and i % 7 != 5 else 'corrg', (-20.5 + 1.2 * i, -9.35, .30)) for i in range(28)]
    for q, (x, st__, pk) in enumerate(((-15.6, .1, 'pallet'), (-9.6, .5, 'palletb'), (-5.6, .2, 'pallet'), (-2.6, 4, 'palletb'), (2.6, .5, 'palletr'), (6.5, 3, 'pallet'))): load(x, -7.3, 300 + q, -1, st__, pk)
    # the cage along the left side, and across the back with its door
    n = int((14.5 - BACK) / 1.55)
    for i in range(n + 1): put('post', (BACK + i * 1.55, -5.25, 0)); i < n and put('cage', (BACK + i * 1.55 + .775, -5.25, 0), math.pi / 2)
    ys = [-5.65 + 1.55 * i for i in range(11)]
    for i, y in enumerate(ys):
        if i != 4: put('post', (BACK, y, 0))
        if i < 10 and i not in (3, 4): put('cage', (BACK, y + .775, 0))
    put('head', (BACK, ys[4], 0), s=(1, 1.47, 1)); put('cellsign', (BACK + .06, ys[5] + .9, 2.98)); [put('bollard', (BACK + .55, y, 0)) for y in (ys[3] - .15, ys[5] + .15)]
    # the office
    for i in range(15): y = -9 + 1.5 * i; [put('wall', (-29.9, y, z), -math.pi / 2) for z in ((1.375 - 1.05, 4.2) if -7 < y < 7 else (1.375, 4.125))]; [put('wall', (16.4, y, z), math.pi / 2) for z in (1.375, 4.125)]
    for i in range(31): x = -29.45 + 1.5 * i; [put('wall', (x, y, z), 0 if y < 0 else math.pi) for y in (-SIDE, FAR) for z in (1.375, 4.125)]
    for y in (-4.6, 0, 4.6): put('view', (-30.4, y, 2.28)); put('sash', (-29.86, y, 2.28))
    for x, y in ((-24.6, -2.9), (-24.6, -.9), (-24.9, 2.6), (-24.9, 4.5), (-27.4, 1.0)): put('desk', (x, y, 0), rr.choice([0, .05, -.04])); put('chair', (x + .85, y + rr.random() * .5 - .2, 0), rr.random() * 1.2 - .6)
    for x, y in ((-23.4, -7.3), (-23.4, 6.9), (-13, -8.2), (4.6, -8.4)): put('pillar', (x, y, 0)); put('stripe', (x + .49, y - .1, 0))
    [put('panel', (x, y, 4.33)) for x in (-23.2, -26.2, -28.2) for y in (-6, -3, 0, 3, 6)]; put('bin', (-15.2, 8.0, 0), .3); put('bin', (-1.9, 8.0, 0), -.2)
    for i in range(13):
        for j in range(7): put('deck', (-28.4 + 3.6 * i, -8.25 + 3.3 * j, 4.35))
    for i in range(15): x = -27.0 + 3.0 * i; [put('sprink', (x, -7.2 + 3.6 * j, 4.10)) for j in range(6)]
    for i in range(12):
        x = -27 + 3.6 * i; [put('wire%d' % ((i + k) % 3), (x, y, 4.26), .10 * ((i * 5 + k) % 5 - 2)) for k, y in enumerate((-2.6, -.9, 1.1, 2.9))]
        put('wire%d' % (i % 3), (x + .8, (-1) ** i * .8, 4.24), 1.2 + .25 * (i % 4))
    for x, y in ((-15.2, -1.5), (-12.4, 1.2), (-8.6, -.4), (-5.1, 1.9), (-1.2, -1.7), (3.0, .6), (7.5, -1.2)): put('drop', (x, y, 4.32), x)
    put('exit', (-12.2, 2.75, 3.45)); put('exit', (5.4, 2.85, 3.45)); put('exit', (3.0, 6.4, 3.3)); put('exit', (12.8, -4.4, 3.3)); [put('hibay', p) for p in ((-18.3, 0, 3.90), (-8.0, .2, 3.90), (4.0, 0, 3.90), (11.2, 0, 3.90))]
    for i in range(7):
        for y in (-7.2, 7.2): put('lampoff', (-14.5 + 4.8 * i, y, 3.90))
    [put('lamp', (-18.3, y, 3.90)) for y in (-7.2, 7.2)]
    return K, I
def CARTONS():
    K = {}
    for q in range(4):
        bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=5, use_grid_fill=True)
        for v in bm.verts:                                             # carton walls belly out a little, the lid sinks
            c = v.co; k = [c.x * 2, c.y * 2, c.z * 2]
            for a in range(3):
                if abs(abs(k[a]) - 1) < 1e-4: o = [i for i in range(3) if i != a]; f = (1 - k[o[0]] ** 2) * (1 - k[o[1]] ** 2); c[a] += math.copysign(.014 if a < 2 else -.010, k[a]) * f
        ed = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > .8]; bmesh.ops.bevel(bm, geom=ed, offset=.008, segments=2, affect='EDGES', profile=.6); V = [v.co.copy() for v in bm.verts]; bm.verts.index_update(); bm.normal_update(); F, U = [], []; side = {(0, 1): q, (0, -1): (q + 1) % 4, (1, 1): (q + 3) % 4, (1, -1): (q + 2) % 4, (2, 1): 0, (2, -1): 2}
        for f in bm.faces:
            F.append([v.index for v in f.verts]); n = f.normal; k = max(range(3), key=lambda i: abs(n[i])); sg = 1 if n[k] > 0 else -1; u = side[(k, sg)]
            for v in f.verts: p = v.co; a, c = ((p.y * sg, p.z), (-p.x * sg, p.z), (p.x, p.y))[k]; a, c = max(-.5, min(.5, a)), max(-.5, min(.5, c)); U.append(((a + .5) * .5 * .985 + .004 + .5 * (u % 2), 1 - .5 * (u // 2) - .5 + (c + .5) * .5 * .985 + .004))
        bm.free(); K['carton%d' % q] = mesh('carton%d' % q, V, F, [MAT['carton']], U, None, True)
    return K
HOUSE = {}
def light_house():
    """as in the video: the hall is dark. A low sun comes through the cage on one side and paints stripes on the floor, light bars stand along the corridor, the far end glows cyan"""
    HOUSE['key'] = area('key', (-18.3, 0, 3.80), (-14.5, 0, 0), .55, 60, (.95, 1.0, .97), .5, 2.7); HOUSE['office'] = area('office', (-25.5, 0, 4.22), (-25.5, 0, 0), 12, 70, (.93, 1.0, .95), 6.0)
    for n, x, tx, p in (('sun', -9.6, -6.6, 1500), ('sun2', -2.2, .2, 800), ('sun3', -16.4, -14.2, 700)): HOUSE[n] = area(n, (x, -9.15, 2.75), (tx, .6, .0), .15, p * 1.5, (1.0, .92, .80), .15, 1.35)
    HOUSE['up'] = area('up', (-7.5, -1.2, 1.9), (-7.0, 0, 5), 15, 30, (1.0, .93, .82), 4.0)          # what the sunlit floor throws back at the ceiling
    HOUSE['side'] = area('side', (-6, -8.9, 1.9), (-6, 0, 1.4), 17, 48, (1.0, .95, .88), 2.0)          # the bright sheets behind the cage
    HOUSE['hall'] = area('hall', (-5, 9.0, 4.1), (-5, 9.0, 0), 26, 42, (.86, .93, 1.0), 4.0); HOUSE['bars'] = area('bars', (-7, 4.55, 1.9), (-7, 7.0, .8), 22, 60, (.88, .94, 1.0), 1.0)
    HOUSE['cyan'] = area('cyan', (13.7, -.8, 4.1), (16.6, -.8, 1.6), 15, 430, (.0, .60, 1.0), .4); HOUSE['cyan2'] = area('cyan2', (12.9, .2, 3.9), (8.8, .2, 0), 10, 46, (.0, .50, 1.0), .5); HOUSE['green'] = area('green', (13.2, -7.6, 2.2), (15.2, -8.2, 1.0), 1.6, 130, (.10, 1.0, .25), .4); HOUSE['green2'] = area('green2', (11.6, -8.4, 2.6), (8.5, -5.2, 1.4), 1.4, 60, (.10, 1.0, .25), .4)
    world(False)
