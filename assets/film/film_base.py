"""Atlas and the red button: the film. The recording of the simulated robot (show.json.gz), drawn by Blender's path tracer.
   python film.py out_dir first last step width samples [CPU|GPU]      (frames of 30 a second)"""
import bpy, bmesh, json, gzip, math, random, sys, os, numpy as np
from mathutils import Matrix, Vector, Quaternion, Euler
HERE = os.path.dirname(os.path.abspath(__file__)); FPS, BEAT = 30, 0.6; BLAST, PRESS, MID, END = 48 * BEAT, 132 * BEAT, 144 * BEAT, 208 * BEAT
R = random.Random(27)
import addon_utils; addon_utils.enable('cycles', default_set=True)

# ── small tools ──────────────────────────────────────────────────────────────────────────────────────────────────────
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True); addon_utils.enable('cycles', default_set=True)
def lin(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]; return tuple(((x + .055) / 1.055) ** 2.4 if x > .04045 else x / 12.92 for x in c)
class Tree:
    """a node tree written as expressions"""
    def __init__(s, t): s.t, s.n, s.l = t, t.nodes, t.links; s.n.clear()
    def add(s, kind, props=None, out=0, **ins):
        n = s.n.new(kind)
        for k, v in (props or {}).items(): setattr(n, k, v)
        for k, v in ins.items():
            k = int(k[1:]) if k[0] == '_' and k[1:].isdigit() else k.replace('_', ' ')
            s.put(n.inputs[k], v)
        return n if out is None else n.outputs[out]
    def put(s, sock, v):
        if hasattr(v, 'is_output') or isinstance(v, bpy.types.NodeSocket): s.l.new(v, sock)
        elif v is not None:
            try: sock.default_value = v
            except Exception: sock.default_value = tuple(v) + (1.0,)
    def img(s, name, vec, data=False, proj='FLAT'):
        im = bpy.data.images.load(os.path.join(HERE, 'tex', name + '.jpg'), check_existing=True); im.colorspace_settings.name = 'Non-Color' if data else 'sRGB'
        n = s.n.new('ShaderNodeTexImage'); n.image = im; n.projection = proj; n.projection_blend = .15; s.l.new(vec, n.inputs[0]); return n.outputs[0]
    def m(s, op, a, b=0.0, c=0.0, clamp=False):
        n = s.n.new('ShaderNodeMath'); n.operation = op; n.use_clamp = clamp
        for i, v in enumerate((a, b, c)): s.put(n.inputs[i], v)
        return n.outputs[0]
    def vm(s, op, a, b=(0, 0, 0), scale=None):
        n = s.n.new('ShaderNodeVectorMath'); n.operation = op; s.put(n.inputs[0], a); s.put(n.inputs[1], b)
        if scale is not None: s.put(n.inputs['Scale'], scale)
        return n.outputs['Value' if op in ('LENGTH', 'DOT_PRODUCT', 'DISTANCE') else 'Vector']
    def mix(s, f, a, b, blend='MIX'):
        n = s.n.new('ShaderNodeMix'); n.data_type = 'RGBA'; n.blend_type = blend; n.clamp_factor = True; s.put(n.inputs[0], f); s.put(n.inputs[6], a); s.put(n.inputs[7], b); return n.outputs[2]
    def sep(s, v): return s.add('ShaderNodeSeparateXYZ', out=None, _0=v).outputs
    def com(s, x=0.0, y=0.0, z=0.0): return s.add('ShaderNodeCombineXYZ', _0=x, _1=y, _2=z)
    def noise(s, vec, scale, detail=4.0, rough=.55, out=0): return s.add('ShaderNodeTexNoise', out=out, Vector=vec, Scale=scale, Detail=detail, Roughness=rough)
    def attr(s, name, kind='INSTANCER', out='Vector'): n = s.n.new('ShaderNodeAttribute'); n.attribute_type = kind; n.attribute_name = name; return n.outputs[out]
    def step(s, x, a, b): n = s.n.new('ShaderNodeMapRange'); n.interpolation_type = 'SMOOTHSTEP'; s.put(n.inputs[0], x); n.inputs[1].default_value = a; n.inputs[2].default_value = b; return n.outputs[0]
    def bump(s, h, strength=.2, dist=.01, normal=None): return s.add('ShaderNodeBump', Strength=strength, Distance=dist, Height=h, Normal=normal)
    def nmap(s, col, strength=1.0): return s.add('ShaderNodeNormalMap', Strength=strength, Color=col)
def material(name, f):
    m = bpy.data.materials.new(name); m.use_nodes = True; t = Tree(m.node_tree); o = t.n.new('ShaderNodeOutputMaterial'); r = f(t); t.l.new(r, o.inputs[0]); return m
def pbsdf(t, **k):
    n = t.n.new('ShaderNodeBsdfPrincipled')
    for a, v in k.items(): t.put(n.inputs[a.replace('_', ' ')], v)
    return n.outputs[0]
def mesh(name, V, F, mats=(), uv=None, midx=None, smooth=False):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in V], [], [tuple(f) for f in F])
    if uv is not None: l = me.uv_layers.new(name='UVMap'); l.data.foreach_set('uv', np.asarray(uv, np.float32).ravel())
    for m in mats: me.materials.append(m)
    if midx is not None: me.polygons.foreach_set('material_index', midx)
    if smooth: me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    me.update(); return me
def obj(me, col=None, name=None):
    o = bpy.data.objects.new(name or me.name, me); (col or bpy.context.scene.collection).objects.link(o); return o
class Build:
    """boxes, bars and tubes into one mesh with box-mapped coordinates in metres"""
    def __init__(s): s.V, s.F, s.U, s.M = [], [], [], []
    def box(s, c, d, rot=None, mat=0, bev=0.0, uvscale=1.0, uvoff=None):
        x, y, z = d[0] / 2, d[1] / 2, d[2] / 2; bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); bmesh.ops.scale(bm, vec=(2 * x, 2 * y, 2 * z), verts=bm.verts)
        if bev: bmesh.ops.bevel(bm, geom=bm.edges[:], offset=min(bev, x * .9, y * .9, z * .9), segments=2, affect='EDGES', profile=.5)
        s.take(bm, c, rot, mat, uvscale, uvoff)
    def tube(s, a, b, r, n=6, mat=0, uvscale=1.0):
        a, b = Vector(a), Vector(b); L = (b - a).length; bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=n > 5, segments=n, radius1=r, radius2=r, depth=L); s.take(bm, (a + b) / 2, (b - a).to_track_quat('Z', 'Y').to_matrix(), mat, uvscale)
    def take(s, bm, c, rot, mat, uvscale, uvoff=None):
        o = len(s.V); bm.verts.index_update(); off = uvoff or (R.random() * 7, R.random() * 7); M = rot if rot is not None else Matrix.Identity(3); c = Vector(c); bm.normal_update()
        for v in bm.verts: s.V.append(M @ v.co + c)
        for f in bm.faces:
            s.F.append([o + v.index for v in f.verts]); s.M.append(mat); n = [abs(q) for q in f.normal]; k = n.index(max(n))
            for v in f.verts: p = v.co; q = ((p.y, p.z), (p.x, p.z), (p.x, p.y))[k]; s.U.append((q[0] / uvscale + off[0], q[1] / uvscale + off[1]))
        bm.free()
    def done(s, name, mats, smooth=False): return mesh(name, s.V, s.F, mats, s.U, s.M, smooth)

# ── materials ────────────────────────────────────────────────────────────────────────────────────────────────────────
MAT = {}
def materials():
    uv = lambda t: t.add('ShaderNodeTexCoord', out='UV'); ob = lambda t: t.add('ShaderNodeTexCoord', out='Object')
    def concrete(t):
        w = t.vm('ADD', ob(t), t.attr('rest')); a = t.vm('SCALE', w, scale=1 / 5.0); b = t.add('ShaderNodeVectorRotate', {'rotation_type': 'Z_AXIS'}, Vector=t.vm('SCALE', w, scale=1 / 7.3), Angle=.8); f = t.step(t.noise(w, .22, 3), .42, .58)
        c = t.mix(f, t.img('concrete_color', a), t.img('concrete_color', b)); r = t.mix(f, t.img('concrete_rough', a, True), t.img('concrete_rough', b, True)); n = t.nmap(t.mix(f, t.img('concrete_normal', a, True), t.img('concrete_normal', b, True)), .8); x, y, z = t.sep(w)
        ln = t.step(t.m('ABSOLUTE', t.m('SUBTRACT', t.m('ABSOLUTE', y), 2.75)), .052, .046); worn = t.m('MULTIPLY', ln, t.step(t.noise(w, 5.5, 6, .7), .36, .50)); c = t.mix(t.m('MULTIPLY', worn, .88), c, t.mix(.35, lin('#d9a514'), c, 'MULTIPLY')); c = t.mix(1.0, c, (.80, .81, .80, 1), 'MULTIPLY')
        return pbsdf(t, Base_Color=c, Roughness=t.m('MULTIPLY', r, .82), Normal=n, Specular_IOR_Level=.5)
    MAT['concrete'] = material('concrete', concrete)
    def painted(base, rgh=.42):
        def f(t):
            v = uv(t); k = t.sep(t.img('paint_mask', t.vm('SCALE', v, scale=.5), True)); j = t.attr('rnd', out='Fac'); b = t.mix(t.m('MULTIPLY', j, .16), lin(base), (.02, .02, .02, 1)); b = t.mix(t.m('MULTIPLY', k[2], .55), b, (.055, .048, .040, 1)); b = t.mix(k[0], b, (.33, .32, .31, 1))
            return pbsdf(t, Base_Color=b, Roughness=t.m('ADD', t.m('MULTIPLY', k[1], .8), rgh - .32), Metallic=t.m('MULTIPLY', k[0], .85), Normal=t.nmap(t.img('paint_normal', t.vm('SCALE', v, scale=.5), True), .7))
        return f
    for n, c in (('green', '#14613c'), ('orange', '#c8371a'), ('yellow', '#e08f0c'), ('grey', '#8d949a'), ('dark', '#2b2f34'), ('bluep', '#1c47a8')): MAT[n] = material(n, painted(c))
    def wood(tint):
        def f(t): v = uv(t); c = t.img('wood_color', v); c = t.mix(1.0, c, tint, 'MULTIPLY'); return pbsdf(t, Base_Color=c, Roughness=t.img('wood_rough', v, True), Normal=t.nmap(t.img('wood_normal', v, True), 1.0), Specular_IOR_Level=.25)
        return f
    MAT['wood'] = material('wood', wood((.95, .93, .90, 1))); MAT['woodred'] = material('woodred', wood((.62, .13, .08, 1)))
    def carton(t):
        v = uv(t); c = t.img('carton_color', v); c = t.mix(1.0, c, t.attr('tint', out='Color'), 'MULTIPLY'); return pbsdf(t, Base_Color=c, Roughness=t.img('carton_rough', v, True), Normal=t.nmap(t.img('carton_normal', v, True), 1.1), Specular_IOR_Level=.3)
    MAT['carton'] = material('carton', carton)
    def film_(t):                                                      # stretch film: mostly clear, wrinkled, catching the lights
        v = ob(t); w = t.noise(t.vm('MULTIPLY', v, (2.2, 2.2, 13)), 2.6, 7, .62); n = t.bump(w, .9, .03); g = t.add('ShaderNodeBsdfGlossy', Color=(.9, .93, .96, 1), Roughness=.10, Normal=n); d = t.add('ShaderNodeBsdfTransparent', Color=(.93, .95, .96, 1)); fr = t.add('ShaderNodeFresnel', IOR=1.5, Normal=n); dif = t.add('ShaderNodeBsdfTranslucent', Color=(.75, .8, .85, 1))
        a = t.add('ShaderNodeMixShader', _0=t.m('ADD', t.m('MULTIPLY', fr, 1.3), .05, clamp=True), _1=d, _2=g); return t.add('ShaderNodeMixShader', _0=t.m('MULTIPLY', t.step(w, .5, .8), .22), _1=a, _2=dif)
    MAT['film'] = material('film', film_)
    MAT['wire'] = material('wire', lambda t: pbsdf(t, Base_Color=(.42, .43, .44, 1), Metallic=1.0, Roughness=.42))
    MAT['mesh'] = material('mesh', lambda t: pbsdf(t, Base_Color=(.025, .027, .03, 1), Roughness=.5))
    MAT['steel'] = material('steel', lambda t: pbsdf(t, Base_Color=(.55, .56, .57, 1), Metallic=1.0, Roughness=t.m('ADD', .22, t.m('MULTIPLY', t.noise(t.vm('MULTIPLY', ob(t), (3, 3, 60)), 6, 5), .16))))
    def wall(t): v = ob(t); w = t.vm('ADD', v, t.attr('rest')); d = t.noise(t.vm('MULTIPLY', w, (1.2, 1.2, .35)), 1.6, 8, .62); x, y, z = t.sep(w); low = t.step(z, 1.4, .1); return pbsdf(t, Base_Color=t.mix(t.m('ADD', t.m('MULTIPLY', t.step(d, .45, .75), .5), t.m('MULTIPLY', low, .35)), (.52, .535, .54, 1), (.20, .185, .165, 1)), Roughness=.46, Metallic=.0)
    MAT['wall'] = material('wall', wall)
    MAT['deck'] = material('deck', lambda t: pbsdf(t, Base_Color=t.mix(t.step(t.noise(ob(t), 1.5, 6), .4, .7), (.24, .25, .26, 1), (.12, .12, .125, 1)), Roughness=.5, Metallic=.4))
    def lamp(t): e = t.n.new('ShaderNodeEmission'); e.inputs[0].default_value = (1.0, .95, .88, 1); e.inputs[1].default_value = 30; e.name = 'lamp'; return e.outputs[0]
    MAT['lamp'] = material('lamp', lamp)
    MAT['white'] = material('white', lambda t: pbsdf(t, Base_Color=(.80, .80, .78, 1), Roughness=.55))
    # Atlas
    bev = lambda t, r=.0022: t.add('ShaderNodeBevel', {'samples': 5}, Radius=r)
    def shell(t):
        o = ob(t); n = t.bump(t.noise(o, 420, 2), .035, .002, bev(t)); s = t.step(t.noise(t.vm('MULTIPLY', o, (9, 40, 14)), 7, 8, .7), .62, .78); return pbsdf(t, Base_Color=t.mix(t.m('MULTIPLY', s, .20), (.026, .115, .42, 1), (.10, .19, .42, 1)), Roughness=t.m('ADD', .30, t.m('MULTIPLY', s, .22)), Coat_Weight=.35, Coat_Roughness=.12, Normal=n)
    def black(t):
        o = ob(t); n = t.bump(t.noise(o, 650, 2), .07, .002, bev(t)); d = t.step(t.noise(o, 9, 7, .65), .5, .85); return pbsdf(t, Base_Color=t.mix(t.m('MULTIPLY', d, .4), (.012, .0125, .014, 1), (.05, .047, .043, 1)), Roughness=t.m('ADD', .36, t.m('MULTIPLY', d, .28)), Metallic=.25, Normal=n)
    MAT['shell'], MAT['black'] = material('shell', shell), material('black', black)
    def print_(t): k = t.sep(t.img('chest', uv(t), True))[0]; return t.add('ShaderNodeMixShader', _0=k, _1=t.add('ShaderNodeBsdfTransparent'), _2=pbsdf(t, Base_Color=(.80, .81, .82, 1), Roughness=.38))
    MAT['print'] = material('print', print_)
    MAT['tyre'] = material('tyre', lambda t: pbsdf(t, Base_Color=t.mix(t.step(t.noise(ob(t), 14, 7, .7), .45, .75), (.012, .012, .012, 1), (.06, .056, .05, 1)), Roughness=.82, Normal=t.bump(t.noise(ob(t), 300, 3), .25, .002, bev(t)))); MAT['rim'] = material('rim', lambda t: pbsdf(t, Base_Color=(.62, .63, .64, 1), Metallic=1.0, Roughness=.28, Normal=bev(t, .0012)))
    def ring(t): e = t.n.new('ShaderNodeEmission'); e.name = 'ring'; e.inputs[0].default_value = (.92, .96, 1.0, 1); e.inputs[1].default_value = 5.0; return e.outputs[0]
    MAT['ring'] = material('ring', ring); MAT['face'] = material('face', lambda t: pbsdf(t, Base_Color=(.004, .004, .005, 1), Roughness=.06, Coat_Weight=1.0, Coat_Roughness=.02)); MAT['led'] = material('led', lambda t: t.add('ShaderNodeEmission', Color=(.15, 1.0, .45, 1), Strength=6.0))

# ── the pieces of the warehouse, and where each of them stands ───────────────────────────────────────────────────────


def swarm(K, I):
    """every piece as an instance whose flight is a formula of the scene's time (so the motion blur is right)"""
    col = bpy.data.collections.new('pieces'); bpy.context.scene.collection.children.link(col)
    for kind, L in I.items():
        src = bpy.data.objects.new('src_' + kind, K[kind]); n = len(L); P = np.array([l[0] for l in L], np.float32); me = bpy.data.meshes.new('pts_' + kind); me.from_pydata(P.tolist(), [], []); rnd = np.random.default_rng(abs(hash(kind)) % 1000 if False else sum(map(ord, kind)))
        d = P.copy(); d[:, 2] = 0; r = np.linalg.norm(d, axis=1); d[:, :2] += rnd.uniform(-1, 1, (n, 2)); d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), .1); far = rnd.uniform(15, 40, n)
        up = {'slab': (2.5, 8), 'deck': (18, 34), 'truss': (12, 22), 'lamp': (8, 22)}.get(kind, (4, 18)); top = kind in ('deck', 'truss', 'lamp')
        v = d * far[:, None]; v[:, 2] = rnd.uniform(*up, n); wait = r / 34 + rnd.uniform(0, .13, n) + (.22 if kind == 'slab' else 0 if top else .06); ax = rnd.normal(size=(n, 3)); ax /= np.linalg.norm(ax, axis=1, keepdims=True); w = rnd.uniform(1.5, 7.5, n) * (.45 if kind in ('slab', 'truss', 'frame', 'deck', 'wall') else 1)
        A = {'rest': P, 'rot': np.array([l[1] for l in L]), 'scl': np.array([l[2] for l in L]), 'tint': np.array([l[3] for l in L]), 'vel': v, 'axis': ax}
        if kind == 'wrap': pass
        for k, a in A.items(): at = me.attributes.new(k, 'FLOAT_VECTOR', 'POINT'); at.data.foreach_set('vector', np.asarray(a, np.float32).ravel())
        for k, a in {'wait': wait, 'spin': w, 'rnd': rnd.random(n)}.items(): at = me.attributes.new(k, 'FLOAT', 'POINT'); at.data.foreach_set('value', np.asarray(a, np.float32))
        o = obj(me, col, 'sw_' + kind); m = o.modifiers.new('fly', 'NODES'); m.node_group = flight(src)
def flight(src):
    g = bpy.data.node_groups.new('flight', 'GeometryNodeTree'); g.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry'); g.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry'); t = Tree(g); gi, go = t.n.new('NodeGroupInput'), t.n.new('NodeGroupOutput')
    def na(name, ty): n = t.n.new('GeometryNodeInputNamedAttribute'); n.data_type = ty; n.inputs[0].default_value = name; return n.outputs[0]
    sec = t.add('GeometryNodeInputSceneTime', out='Seconds'); a = t.m('SUBTRACT', sec, BLAST); s = t.m('MAXIMUM', t.m('SUBTRACT', a, na('wait', 'FLOAT')), 0.0); u = t.m('SUBTRACT', 1.0, t.m('EXPONENT', t.m('MULTIPLY', s, -1.5))); drop = t.m('MULTIPLY', t.m('POWER', t.m('MAXIMUM', t.m('SUBTRACT', s, .75), 0.0), 2.0), -5.2)
    P = t.vm('ADD', t.vm('ADD', na('rest', 'FLOAT_VECTOR'), t.vm('SCALE', na('vel', 'FLOAT_VECTOR'), scale=t.m('ADD', u, t.m('MULTIPLY', s, .25)))), t.com(0.0, 0.0, drop))
    # trembling before the blast
    pre = t.m('MULTIPLY', t.m('MULTIPLY', t.step(a, -2.4, -.1), t.m('LESS_THAN', s, 1e-5)), .010); i = na('rnd', 'FLOAT'); q = lambda f, k: t.m('MULTIPLY', t.m('SINE', t.m('ADD', t.m('MULTIPLY', sec, f), t.m('MULTIPLY', i, k))), pre); P = t.vm('ADD', P, t.com(q(61.0, 97.0), q(53.0, 61.0), t.m('ABSOLUTE', q(47.0, 83.0))))
    sp = t.n.new('GeometryNodeSetPosition'); t.l.new(gi.outputs[0], sp.inputs['Geometry']); t.put(sp.inputs['Position'], P); rot0 = t.add('FunctionNodeEulerToRotation', _0=na('rot', 'FLOAT_VECTOR')); aa = t.add('FunctionNodeAxisAngleToRotation', _0=na('axis', 'FLOAT_VECTOR'), _1=t.m('MULTIPLY', na('spin', 'FLOAT'), t.m('ADD', t.m('MULTIPLY', u, .55), t.m('MULTIPLY', s, .35)))); rr = t.n.new('FunctionNodeRotateRotation'); t.put(rr.inputs[0], rot0); t.put(rr.inputs[1], aa)
    de = t.n.new('GeometryNodeDeleteGeometry'); de.domain = 'POINT'; t.l.new(sp.outputs[0], de.inputs[0]); t.put(de.inputs['Selection'], t.m('GREATER_THAN', s, 5.0)); oi = t.n.new('GeometryNodeObjectInfo'); oi.inputs[0].default_value = src; m2p = t.n.new('GeometryNodeMeshToPoints'); t.l.new(de.outputs[0], m2p.inputs[0])
    io = t.n.new('GeometryNodeInstanceOnPoints'); t.l.new(m2p.outputs[0], io.inputs['Points']); t.l.new(oi.outputs['Geometry'], io.inputs['Instance']); t.put(io.inputs['Rotation'], rr.outputs[0]); t.put(io.inputs['Scale'], na('scl', 'FLOAT_VECTOR')); t.l.new(io.outputs[0], go.inputs[0]); return g

# ── Atlas ────────────────────────────────────────────────────────────────────────────────────────────────────────────
ALL = ['waist_yaw', 'waist_pitch', 'l_shoulder_pitch', 'l_shoulder_roll', 'l_shoulder_yaw', 'l_elbow', 'r_shoulder_pitch', 'r_shoulder_roll', 'r_shoulder_yaw', 'r_elbow', 'l_hip_pitch', 'l_hip_roll', 'l_hip_yaw', 'l_knee', 'l_wheel', 'r_hip_pitch', 'r_hip_roll', 'r_hip_yaw', 'r_knee', 'r_wheel', 'neck_yaw', 'neck_pitch', 'l_wrist_yaw', 'l_wrist_pitch', 'l_wrist_roll', 'r_wrist_yaw', 'r_wrist_pitch', 'r_wrist_roll']
class Atlas:
    def __init__(s, path):
        s.j = json.load(open(os.path.join(HERE, 'robot.json'))); s.o = []; names = ['base'] + [q['name'] for q in s.j['joints']]; col = bpy.data.collections.new('Atlas'); bpy.context.scene.collection.children.link(col)
        for n, l in zip(names, s.j['links']):
            V, F, M = [], [], []
            for p in l.get('parts', []):
                v = np.array(p['v'], float).reshape(-1, 3); f = np.array(p['f'], int).reshape(-1, 3); c = p['color']; wheel = 'wheel' in n
                # the face: the dark parts at the front of the head
                k = 'ring' if c > 14000000 else 'shell' if c == 4814779 else 'tyre' if c == 1118481 else 'rim' if c == 12040895 else 'led' if c == 1700441 else 'black'; mats = ['shell', 'black', 'tyre', 'rim', 'ring', 'led', 'face']; mi = mats.index(k); m = np.full(len(f), mi)
                if n == 'neck_pitch' and k == 'black': ce = v[f].mean(1); nn = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]); nn /= np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-9); m[(ce[:, 0] > .055) & (nn[:, 0] > .3)] = 6
                o = len(V); V += v.tolist(); F += (f + o).tolist(); M += m.tolist()
            me = mesh('A_' + n, V, F, [MAT[k] for k in ('shell', 'black', 'tyre', 'rim', 'ring', 'led', 'face')], None, M); bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
            for f in bm.faces: f.smooth = True
            for e in bm.edges: e.smooth = len(e.link_faces) == 2 and e.calc_face_angle(3.0) < .55
            bm.to_mesh(me); bm.free(); o = obj(me, col, n); o.rotation_mode = 'QUATERNION'; s.o.append(o)
        d = json.load(gzip.open(path, 'rt')); a = np.vstack([np.array(d['first'][0])[None], np.array(d['steps'][0])]).cumsum(0) / 1000.0; s.f, s.fps, s.d = a, d['fps'], d
        s.names = names; s.par = [0] + [names.index(q['parent']) for q in s.j['joints']]; s.loc = [Matrix.Translation(q['xyz']) @ Euler(q['rpy'], 'XYZ').to_matrix().to_4x4() for q in s.j['joints']]; s.idx = [ALL.index(q['name']) if q['name'] in ALL else -1 for q in s.j['joints']]; s.axis = [Vector(q.get('axis', (0, 0, 1))) for q in s.j['joints']]
    def row(s, t):
        x = min(max(t * s.fps, 0), len(s.f) - 1.0001); i = int(x); w = x - i; a, b = s.f[i], s.f[i + 1]; r = a * (1 - w) + b * w; r[3:7] /= np.linalg.norm(r[3:7]); return r
    def name(s):
        """EsaSim on the chest: a thin print that follows the shell"""
        from mathutils.bvhtree import BVHTree
        o = s.o[s.names.index('waist_pitch')]; me = o.data; b = BVHTree.FromPolygons([v.co for v in me.vertices], [p.vertices for p in me.polygons]); nx, nz, w, h, z0 = 48, 12, .160, .040, .3255; V, U = [], []
        for k in range(nz + 1):
            for i in range(nx + 1): u, v = i / nx, k / nz; y, z = (u - .5) * w, z0 + (v - .5) * h; p = b.ray_cast(Vector((1, y, z)), Vector((-1, 0, 0)))[0]; V.append((p.x + .0007, y, z)); U.append((u, v))
        F = [(k * (nx + 1) + i, k * (nx + 1) + i + 1, (k + 1) * (nx + 1) + i + 1, (k + 1) * (nx + 1) + i) for k in range(nz) for i in range(nx)]; q = obj(mesh('print', V, F, [MAT['print']], [U[i] for f in F for i in f], None, True), o.users_collection[0], 'print'); q.parent = o
    def pose(s, t):
        r = s.row(t); W = [Matrix.LocRotScale(Vector(r[:3]), Quaternion(r[3:7]), None)]
        for k, q in enumerate(s.j['joints']): W.append(W[s.par[k + 1]] @ s.loc[k] @ (Matrix.Rotation(r[7 + s.idx[k]], 4, s.axis[k]) if s.idx[k] >= 0 else Matrix.Identity(4)))
        return W
    def palm(s, t):
        """the middle of the right palm"""
        return s.pose(t)[s.names.index('r_wrist_roll')] @ Vector((0, .042, -.035))
    def key(s, frames):
        last = [None] * len(s.o)
        for f in frames:
            for i, (o, W) in enumerate(zip(s.o, s.pose(f / FPS))):
                l, q, _ = W.decompose()
                if last[i] is not None and q.dot(last[i]) < 0: q.negate()
                last[i] = q; o.location, o.rotation_quaternion = l, q; o.keyframe_insert('location', frame=f); o.keyframe_insert('rotation_quaternion', frame=f)
        for o in s.o: linear(o)
def curves(o):
    ad = o.animation_data; a = ad and ad.action
    if not a: return []
    if hasattr(a, 'fcurves'): return list(a.fcurves)
    out = []
    for l in a.layers:
        for st in l.strips:
            for cb in st.channelbags: out += list(cb.fcurves)
    return out
def linear(o):
    for c in curves(o):
        for k in c.keyframe_points: k.interpolation = 'LINEAR'

# ── the sky ──
def world(night):
    w = bpy.data.worlds.get('sky') or bpy.data.worlds.new('sky'); bpy.context.scene.world = w; w.use_nodes = True; t = Tree(w.node_tree); o = t.n.new('ShaderNodeOutputWorld')
    if not night: t.l.new(t.add('ShaderNodeBackground', Color=(.05, .06, .08, 1), Strength=.1), o.inputs[0]); return
    im = bpy.data.images.load(os.path.join(HERE, 'tex', 'sky.hdr'), check_existing=True); e = t.n.new('ShaderNodeTexEnvironment'); e.image = im; v = t.add('ShaderNodeTexCoord', out='Generated'); t.l.new(v, e.inputs[0]); lp = t.n.new('ShaderNodeLightPath'); b = t.add('ShaderNodeBackground', Color=e.outputs[0], Strength=t.m('SUBTRACT', 1.15, t.m('MULTIPLY', lp.outputs['Is Camera Ray'], .15))); t.l.new(b, o.inputs[0])

# ── a light ──
def area(name, loc, to, size, power, color=(1, 1, 1), sizey=None, spread=math.pi):
    l = bpy.data.lights.new(name, 'AREA'); l.shape = 'RECTANGLE' if sizey else 'SQUARE'; l.size = size; l.energy = power; l.color = color; l.spread = spread
    if sizey: l.size_y = sizey
    o = obj(l, None, name); o.location = loc; o.rotation_euler = (Vector(to) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); o.visible_camera = False; return o
