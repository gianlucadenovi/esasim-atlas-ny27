"""Atlas and the red button: the test cell of the warehouse, piece by piece, and its light"""
import bpy, bmesh, json, gzip, math, random, sys, os, numpy as np
from mathutils import Matrix, Vector, Quaternion, Euler
from film_base import *
# ── the light of the warehouse: a few lamps still on over the aisle, a cold glow from the far end, the rest in shadow ──────────────

HOUSE = []

# ══ the test cell: low racks, loads on the floor, orange cages, an office with windows at the back, one strong light behind ══════
BACK, SIDE = -22.8, 9.6
def cell_materials():
    uv = lambda t: t.add('ShaderNodeTexCoord', out='UV'); ob = lambda t: t.add('ShaderNodeTexCoord', out='Object')
    def concrete(t):
        w = t.vm('ADD', ob(t), t.attr('rest')); a = t.vm('SCALE', w, scale=1 / 5.0); b = t.add('ShaderNodeVectorRotate', {'rotation_type': 'Z_AXIS'}, Vector=t.vm('SCALE', w, scale=1 / 6.7), Angle=.12); f = t.step(t.noise(w, .3, 4), .44, .56)
        c = t.mix(f, t.img('concrete_color', a), t.img('concrete_color', b)); r = t.mix(f, t.img('concrete_rough', a, True), t.img('concrete_rough', b, True)); n = t.nmap(t.mix(f, t.img('concrete_normal', a, True), t.img('concrete_normal', b, True)), .8); c = t.mix(t.m('MULTIPLY', t.step(t.noise(w, .45, 5), .4, .7), .35), c, (.62, .60, .55, 1), 'MULTIPLY')
        return pbsdf(t, Base_Color=c, Roughness=t.m('MULTIPLY', r, .95), Normal=n, Specular_IOR_Level=.45)
    MAT['concrete'] = material('concrete2', concrete)
    MAT['plaster'] = material('plaster', lambda t: pbsdf(t, Base_Color=t.mix(t.step(t.noise(t.vm('ADD', ob(t), t.attr('rest')), .9, 8, .65), .5, .8), (.62, .625, .61, 1), (.44, .43, .40, 1)), Roughness=.75, Normal=t.bump(t.noise(ob(t), 55, 4), .10, .004)))
    MAT['brown'] = material('brown', lambda t: pbsdf(t, Base_Color=(.20, .115, .07, 1), Roughness=.6)); MAT['ceil'] = material('ceil', lambda t: pbsdf(t, Base_Color=(.018, .019, .021, 1), Roughness=.7)); MAT['duct'] = material('duct', lambda t: pbsdf(t, Base_Color=(.05, .052, .055, 1), Metallic=.6, Roughness=.45))
    MAT['plastic'] = material('plastic', lambda t: pbsdf(t, Base_Color=(.010, .045, .30, 1), Roughness=.42, Normal=t.bump(t.noise(ob(t), 120, 3), .15, .002))); MAT['plasticb'] = material('plasticb', lambda t: pbsdf(t, Base_Color=(.013, .013, .014, 1), Roughness=.5, Normal=t.bump(t.noise(ob(t), 120, 3), .15, .002))); MAT['plasticy'] = material('plasticy', lambda t: pbsdf(t, Base_Color=(.75, .46, .02, 1), Roughness=.4)); MAT['bag'] = material('bag', lambda t: pbsdf(t, Base_Color=(.75, .76, .77, 1), Roughness=.32, Subsurface_Weight=.2, Normal=t.bump(t.noise(ob(t), 9, 7, .65), .9, .05)))
    MAT['cage'] = material('cage_', lambda t: (lambda k: pbsdf(t, Base_Color=t.mix(t.m('MULTIPLY', k[0], .8), t.mix(t.m('MULTIPLY', k[2], .5), (.83, .33, .012, 1), (.10, .07, .04, 1)), (.12, .11, .10, 1)), Roughness=t.m('ADD', t.m('MULTIPLY', k[1], .7), .10), Normal=t.nmap(t.img('paint_normal', t.vm('SCALE', uv(t), scale=.5), True), .6)))(t.sep(t.img('paint_mask', t.vm('SCALE', uv(t), scale=.5), True))))
    MAT['tag'] = material('tag', lambda t: pbsdf(t, Base_Color=t.img('tags', uv(t)), Roughness=.45)); MAT['cellsign'] = material('cellsign', lambda t: pbsdf(t, Base_Color=t.img('cellsign', uv(t)), Roughness=.4)); MAT['sticker'] = material('sticker', lambda t: pbsdf(t, Base_Color=(.62, .80, .03, 1), Roughness=.5))
    def trees(t): im = t.img('trees', uv(t), True); return t.add('ShaderNodeEmission', Color=t.mix(1.0, im, im, 'MULTIPLY'), Strength=2.6)
    MAT['trees'] = material('trees', trees); MAT['panel'] = material('panel', lambda t: t.add('ShaderNodeEmission', Color=(.93, .97, 1.0, 1), Strength=5.0)); MAT['screen'] = material('screen', lambda t: t.add('ShaderNodeEmission', Color=t.mix(t.step(t.noise(ob(t), 7, 1), .56, .565), (.012, .022, .045, 1), t.mix(t.step(t.noise(ob(t), 60, 2), .5, .54), (.03, .07, .13, 1), (.30, .55, .75, 1))), Strength=1.3))
    def ring(t):                                                       # the light around the face: white, and an amber part that says "awake"
        x, y, z = t.sep(ob(t)); am = t.m('MULTIPLY', t.step(t.m('MULTIPLY', y, -1.0), .058, .088), t.step(z, .075, .13)); e = t.n.new('ShaderNodeEmission'); e.name = 'ring'; t.put(e.inputs[0], t.mix(am, (.90, .95, 1.0, 1), (1.0, .36, .03, 1))); e.inputs[1].default_value = 9.0; return e.outputs[0]
    MAT['ring'] = material('ring2', ring)
def pieces():
    cell_materials(); K, I = {}, {}
    def put(kind, p, rz=0.0, rx=0.0, ry=0.0, s=(1, 1, 1), tint=(1, 1, 1)): I.setdefault(kind, []).append((p, (rx, ry, rz), s, tint))
    H, D = 3.05, 1.07; b = Build()
    for y in (-D / 2, D / 2):
        for d in (-1, 1): b.box((d * .040, y, H / 2), (.005, .078, H), mat=0)
        b.box((0, y + (.037 if y < 0 else -.037), H / 2), (.080, .005, H)); b.box((0, y, .005), (.15, .15, .010), mat=0)
        for z in np.arange(.10, H - .05, .0508):
            for q in (-.017, .017): b.box((.0432, y + q, z), (.0016, .0125, .022), mat=2); b.box((-.0432, y + q, z), (.0016, .0125, .022), mat=2)
        for sx, sy in ((-1, -1), (1, 1)): b.tube((sx * .055, y + sy * .055, .008), (sx * .055, y + sy * .055, .034), .011, 6, 1)
    e = D / 2 - .03; Z = [.16, .92, 1.68, 2.44, 2.95]
    for i, (z0, z1) in enumerate(zip(Z, Z[1:])): q = 1 if i % 2 else -1; b.box((0, 0, (z0 + z1) / 2), (.030, math.hypot(2 * e, z1 - z0), .030), Matrix.Rotation(q * math.atan2(z1 - z0, 2 * e), 3, 'X'))
    for z in (.10, 1.68, 2.98): b.box((0, 0, z), (.030, 2 * e, .030))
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
    b = Build(); b.box((0, 0, 0), (1.498, .10, 2.748), bev=.002); K['wall'] = b.done('wall', [MAT['plaster']]); b = Build(); b.box((0, 0, 0), (3.58, 3.28, .10)); [b.box((-1.6 + i * .4, 0, -.07), (.12, 3.28, .05)) for i in range(9)]; K['deck'] = b.done('deck', [MAT['ceil']])
    b = Build(); [b.box((0, 0, z), (.10, 19.4, .014)) for z in (.24, -.24)]; b.box((0, 0, 0), (.010, 19.4, .48)); K['truss'] = b.done('truss', [MAT['ceil']])
    b = Build(); b.tube((-1.75, 0, 0), (1.75, 0, 0), .24, 20, 0); [b.tube((x, 0, 0), (x + .03, 0, 0), .252, 20, 0) for x in (-1.7, 0, 1.68)]; K['duct'] = b.done('duct', [MAT['duct']], True); b = Build(); b.tube((-1.75, 0, 0), (1.75, 0, 0), .030, 10, 0); b.tube((0, 0, 0), (0, 0, -.10), .010, 8, 0); K['pipe'] = b.done('pipe', [MAT['orange']])
    b = Build(); b.box((0, 0, 0), (1.22, .30, .07), mat=0, bev=.01); b.box((0, 0, -.037), (1.15, .235, .006), mat=1); [b.tube((x, 0, .03), (x, 0, .55), .003, 4, 0) for x in (-.5, .5)]; K['lamp'] = b.done('lamp', [MAT['white'], MAT['lamp']]); b = Build(); b.box((0, 0, 0), (1.22, .30, .07), mat=0, bev=.01); b.box((0, 0, -.037), (1.15, .235, .006), mat=0); K['lampoff'] = b.done('lampoff', [MAT['white']])
    # cage: posts, panels of black wire in an orange frame, the door's head
    b = Build(); b.box((0, 0, 1.70), (.080, .080, 3.4), bev=.006); b.box((0, 0, .006), (.19, .19, .012)); K['post'] = b.done('post', [MAT['cage']]); b = Build(); W_ = 1.46
    for z in (.16, 1.62, 3.28): b.box((0, 0, z), (.036, W_, .050), bev=.003)
    for y in (-W_ / 2, W_ / 2): b.box((0, y, 1.72), (.036, .036, 3.14), bev=.003)
    [b.tube((0, -W_ / 2 + i * .0486, .17), (0, -W_ / 2 + i * .0486, 3.27), .0021, 4, 1) for i in range(31)]; [b.tube((0, -W_ / 2, .18 + i * .0486), (0, W_ / 2, .18 + i * .0486), .0021, 4, 1) for i in range(64)]; K['cage'] = b.done('cage', [MAT['cage'], MAT['mesh']])
    b = Build(); b.box((0, 0, 2.62), (.08, 2.12, .08), bev=.006); b.box((0, 0, 3.30), (.08, 2.12, .08), bev=.006); K['head'] = b.done('head', [MAT['cage']])
    def board(name, w, h, m, U): V = [(.0, -w / 2, -h / 2), (.0, w / 2, -h / 2), (.0, w / 2, h / 2), (.0, -w / 2, h / 2)]; return mesh(name, V, [(0, 1, 2, 3)], [MAT[m]], [(U[0], U[1]), (U[2], U[1]), (U[2], U[3]), (U[0], U[3])])
    for q in range(4): K['tag%d' % q] = board('tag%d' % q, .30, .30, 'tag', (.5 * (q % 2) + .01, 1 - .5 * (q // 2) - .49, .5 * (q % 2) + .49, 1 - .5 * (q // 2) - .01))
    K['cellsign'] = board('cellsign', 1.60, .60, 'cellsign', (0, 0, 1, 1)); K['view'] = board('view', 3.9, 1.65, 'trees', (0, 0, 1, 1))
    b = Build(); [b.box((0, 0, z), (.12, 4.06, .10), bev=.004) for z in (-.86, .86)]; [b.box((0, y, 0), (.12, .09, 1.75), bev=.004) for y in (-2.0, -.67, .67, 2.0)]; K['sash'] = b.done('sash', [MAT['plasticb']]); b = Build(); b.box((0, 0, 0), (.62, .62, .03)); K['panel'] = b.done('panel', [MAT['panel']])
    b = Build(); b.box((0, 0, .73), (.75, 1.55, .035), mat=0, bev=.004); [b.box((x, y, .36), (.05, .05, .72), mat=1) for x in (-.33, .33) for y in (-.72, .72)]; [(b.box((-.12, y, 1.08), (.025, .56, .34), mat=1, bev=.004), b.box((-.105, y, 1.08), (.004, .53, .31), mat=2), b.box((-.14, y, .86), (.05, .06, .22), mat=1)) for y in (-.36, .30)]; b.box((.15, .05, .755), (.14, .42, .02), mat=1); b.box((-.05, .66, .40), (.42, .19, .42), mat=1, bev=.01); K['desk'] = b.done('desk', [MAT['white'], MAT['plasticb'], MAT['screen']])
    b = Build(); b.box((0, 0, .48), (.50, .50, .08), bev=.03); b.box((.24, 0, .85), (.07, .46, .56), bev=.03); b.tube((0, 0, .10), (0, 0, .46), .03, 10); [b.box((.15 * math.cos(a), .15 * math.sin(a), .08), (.30, .04, .03), Matrix.Rotation(a, 3, 'Z')) for a in (0, 1.26, 2.51, 3.77, 5.03)]; K['chair'] = b.done('chair', [MAT['plasticb']])
    b = Build(); b.box((0, 0, 2.75), (.95, .95, 5.5), bev=.006); K['pillar'] = b.done('pillar', [MAT['plaster']]); b = Build(); b.box((0, 0, 2.75), (.04, .72, 5.5)); K['stripe'] = b.done('stripe', [MAT['brown']])
    b = Build(); b.tube((0, 0, 0), (0, 0, 1.0), .055, 16); b.box((0, 0, .006), (.22, .22, .012)); K['bollard'] = b.done('bollard', [MAT['plasticy']], True); b = Build(); b.box((0, 0, .36), (.42, .60, .60), bev=.03); b.box((0, 0, .70), (.46, .64, .09), bev=.02); K['bin'] = b.done('bin', [MAT['plasticy']])
    # ── where things stand ──
    rr = random.Random(5)
    for i in range(18):
        for j in range(8): put('slab', (-29 + 2.5 * i, -8.75 + 2.5 * j, 0))
    def load(x, y, seed, side):
        r = random.Random(seed); T = lambda: (1 - .20 * r.random(), 1 - .23 * r.random(), 1 - .27 * r.random()); kind = r.choice(['palletr', 'pallet', 'palletk', 'palletb', 'pallet', 'palletr']); a = (r.random() - .5) * .10; put(kind, (x, y, 0), a); z0 = .147; M = Matrix.Rotation(a, 3, 'Z')
        def box(dx, dy, z, w, d, h, rot=0.0, k=None): p = M @ Vector((dx, dy, 0)); put(k or 'carton%d' % r.randrange(4), (x + p.x, y + p.y, z + h / 2 + .001), a + rot + (math.pi if r.random() < .5 else 0), s=(w, d, h), tint=T())
        style = r.random(); j = lambda q=.02: (r.random() - .5) * 2 * q
        if style < .36:                                                # big boxes below, smaller ones thrown on top
            h1 = .36 + r.random() * .12; hs = [h1 * (.86 + .14 * r.random()) for _ in range(4)]; [box((i - .5) * .60 + j(), (k - .5) * .50 + j(), z0, .57, .47, hs[2 * i + k], j(.04)) for i in range(2) for k in range(2)]; z = z0 + max(hs); h2 = .26 + r.random() * .08; n = r.randrange(2, 4); [box(-.38 + i * .42 + j(.04), j(.12), z, .40, .50, h2 * (.9 + .1 * r.random()), j(.16)) for i in range(n)]
            if r.random() < .7: box(j(.2), j(.1), z + h2, .46, .38, .27, .3 + j(.3))
            if r.random() < .35: put('bag', (x + j(.3), y + j(.2), z + h2 + .12), r.random() * 6, s=(.62, .48, .55))
        elif style < .62:                                              # wrapped in film
            h, z, n = .30 + r.random() * .10, z0, r.randrange(2, 5); [[box((i - .5) * .585, (k - .5) * .49, z0 + l * h, .575, .48, h * .985, 0) for i in range(2) for k in range(2)] for l in range(n)]; put('wrap', (x, y, z0 + n * h / 2 + .005), a, s=(1.225, 1.03, n * h + .05))
        elif style < .84:                                              # one row of tall boxes, and an open one
            h = .52 + r.random() * .22; [box(-.42 + i * .42, .18 + j(.03), z0, .40, .56, h * (.8 + .2 * r.random()), j(.05)) for i in range(3)]; box(-.25, -.36, z0, .55, .34, .30, j(.08)); box(.32, -.34, z0, .50, .34, .26, j(.1), 'open' if r.random() < .7 else None)
        else: [box(-.40 + i * .41, (k - .5) * .5, z0, .39, .47, .24 + .03 * r.random(), j(.03)) for i in range(3) for k in range(2)]; box(j(.3), j(.2), z0 + .27, .55, .45, .32, j(.3))
    sd = 0; bays = [-19.9 + 2.72 * i for i in range(13)]
    for s, Y, first in ((-1, 4.15, 0), (1, 4.15, 0), (1, 7.35, 1)):
        for i, x in enumerate(bays):
            put('frame', (x, s * Y, 0)); tg = (i * 3 + (s > 0)) % 4
            if first == 0 and i % 3 == (1 if s > 0 else 2): put('tag%d' % tg, (x + .049, s * (Y - D / 2 + .01), 1.62))
            if i == len(bays) - 1: continue
            for d in (-1, 1): put('beam', (x + 1.36, s * Y + d * (D / 2 - .012), 2.12), 0 if d < 0 else math.pi)
            put('wire', (x + 1.36, s * Y, 2.12 + .085))
            if first == 0 and i % 2 == 0: put('sticker', (x + .62, s * (Y - D / 2) - s * .012, 2.12), 0)
            sd += 1; r = random.Random(sd * 31 + 8)
            if r.random() < (.80 if first == 0 else .5): load(x + 1.36 + (r.random() - .5) * .9, s * (Y + (r.random() - .5) * .16), sd, s)
            if r.random() < .16: put('pallet', (x + 1.3, s * Y, 2.225), .02); put('palletr', (x + 1.3, s * Y, 2.37), -.03)
    # the cage along the left side, and across the back with its door
    n = int((14.5 - BACK) / 1.55)
    for i in range(n + 1): put('post', (BACK + i * 1.55, -5.65, 0)); i < n and put('cage', (BACK + i * 1.55 + .775, -5.65, 0), math.pi / 2)
    ys = [-5.65 + 1.55 * i for i in range(11)]
    for i, y in enumerate(ys):
        if i != 4: put('post', (BACK, y, 0))
        if i < 10 and i not in (3, 4): put('cage', (BACK, y + .775, 0))
    put('head', (BACK, ys[4], 0), s=(1, 1.47, 1)); put('cellsign', (BACK + .06, ys[5] + .9, 2.98)); [put('bollard', (BACK + .55, y, 0)) for y in (ys[3] - .15, ys[5] + .15)]
    # the office
    for i in range(13): y = -9 + 1.5 * i; [put('wall', (-29.9, y, z), -math.pi / 2) for z in ((1.375 - 1.05, 4.2) if -7 < y < 7 else (1.375, 4.125))]; [put('wall', (16.4, y, z), math.pi / 2) for z in (1.375, 4.125)]
    for i in range(31): x = -29.45 + 1.5 * i; [put('wall', (x, s * SIDE, z), 0 if s < 0 else math.pi) for s in (-1, 1) for z in (1.375, 4.125)]
    for y in (-4.6, 0, 4.6): put('view', (-30.4, y, 2.28)); put('sash', (-29.86, y, 2.28))
    for x, y in ((-24.6, -2.9), (-24.6, -.9), (-24.9, 2.6), (-24.9, 4.5), (-27.4, 1.0)): put('desk', (x, y, 0), rr.choice([0, .05, -.04])); put('chair', (x + .85, y + rr.random() * .5 - .2, 0), rr.random() * 1.2 - .6)
    for x, y in ((-23.4, -7.3), (-23.4, 6.9), (-9.5, 9.0), (3, 9.0), (-13, -8.2), (1.5, -8.2)): put('pillar', (x, y, 0)); put('stripe', (x + .49, y - .1, 0))
    [put('panel', (x, y, 5.30)) for x in (-23.2, -26.2, -28.2) for y in (-6, -3, 0, 3, 6)]; put('bin', (-15.2, 8.6, 0), .3); put('bin', (-1.4, 8.7, 0), -.2)
    for i in range(13):
        for j in range(6): put('deck', (-28.4 + 3.6 * i, -8.25 + 3.3 * j, 5.55))
    for i in range(10): put('truss', (-29 + 4.8 * i, 0, 5.25))
    for i in range(13): put('duct', (-28.4 + 3.5 * i, 6.3, 4.65)); put('duct', (-28.4 + 3.5 * i, -2.1, 4.80), s=(1, .7, .7)); put('pipe', (-28.4 + 3.5 * i, 1.6, 4.92)); put('pipe', (-28.4 + 3.5 * i, -7.4, 4.92))
    for i in range(7):
        for y in (-7.2, 0, 7.2): put('lampoff', (-14.5 + 4.8 * i, y, 4.55))
    put('lamp', (-18.3, 0.0, 4.55)); [put('lamp', (-18.3, y, 4.55)) for y in (-7.2, 7.2)]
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
    HOUSE['key'] = area('key', (-18.3, 0, 4.48), (-14.5, 0, 0), .5, 800, (.93, .97, 1.0), .24, 2.6); HOUSE['back'] = area('back', (-20.2, .3, 4.3), (-2, 0, .2), .45, 900, (.90, .96, 1.0), .45, 1.2)
    HOUSE['l'] = area('hl', (-18.3, -7.2, 4.48), (-18.3, -7.2, 0), 1.1, 110, (.95, .97, 1.0), .24); HOUSE['r'] = area('hr', (-18.3, 7.2, 4.48), (-18.3, 7.2, 0), 1.1, 110, (.95, .97, 1.0), .24); HOUSE['office'] = area('office', (-25.5, 0, 5.1), (-25.5, 0, 0), 12, 330, (.95, .98, 1.0), 6.0); HOUSE['front'] = area('front', (15.4, 1.0, 3.4), (-6, 0, .8), 7, 42, (.86, .92, 1.0), 2.4); HOUSE['side'] = area('side', (2, 8.9, 3.2), (-6, 0, .6), 6, 60, (1.0, .93, .82), 1.6)
    world(False)
