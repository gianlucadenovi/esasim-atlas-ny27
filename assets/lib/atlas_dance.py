"""Atlas NY27 · copying captured movements while balancing on two wheels.

The movements were captured from people (Mixamo) and put onto Atlas's body beforehand (atlas_motion). Here they become
references: at every moment where the pelvis, joints, hands, head and wheels should be. The policy senses its own body and
the reference a little ahead; it is paid for following it and for staying up. How to balance is not in the reference (a
person has feet, Atlas has wheels): that part it must find by itself.

    Moves       the library: clips, cut, mirrored, joined, sped to a beat, carried along a path by the wheels
    show()      the New Year show: one long sequence of moves on a 100-beats-a-minute clock
    DanceTask   the task for atlas_learn"""
import base64
import collections
import json
import math
import os
import zlib

import torch
import torch.nn.functional as F

from atlas_body import ALL, DT, JOINTS, NJ, RW, S, WH, mv, qmul, qyaw, rotmat

BEAT = 0.6                         # 100 beats a minute
FWD = [1, 6, 15]                   # how far ahead the policy sees the reference, in control steps
SIGN = [-1.0 if j in ("waist_yaw", "neck_yaw") else 1.0 for j in ALL]
SWAP = [ALL.index({"l_": "r_", "r_": "l_"}.get(j[:2], j[:2]) + j[2:]) for j in ALL]


# ── the library of moves ─────────────────────────────────────────────────────────────────────────────────────────────
def pack(clips, fps=25):
    """{name: (pos, quat, q)} at 50 a second -> text"""
    import numpy as np
    out = {}
    for n, (p, u, q) in clips.items():
        a = torch.cat([p, u, q], 1)[::int(50 / fps)].numpy()
        k = np.round(a * 2000).astype(np.int32)
        d = np.diff(np.vstack([np.zeros((1, k.shape[1]), np.int32), k]), axis=0).astype(np.int16)
        first = k[0].tolist()
        d[0] = 0
        out[n] = {"n": len(k), "first": first, "d": base64.b85encode(zlib.compress(d.T.tobytes(), 9)).decode()}
    return json.dumps({"format": "atlas.moves/1", "fps": fps, "joints": ALL, "clips": out}, separators=(",", ":"))


def unpack(files):
    import numpy as np
    parts = sorted(f for f in files if os.path.basename(f).startswith("moves-") and f.endswith(".json"))
    out = {}
    for f in parts:
        t = json.load(open(f, encoding="utf-8"))
        for n, c in t["clips"].items():
            d = np.frombuffer(zlib.decompress(base64.b85decode(c["d"])), np.int16).reshape(-1, c["n"]).T.astype(np.int64)
            a = torch.tensor((np.cumsum(d, 0) + np.array(c["first"])) / 2000.0, dtype=torch.float32)
            out[n] = stretch(M(a[:, :3], F.normalize(a[:, 3:7], dim=-1), a[:, 7:]), t["fps"] / 50.0)
    return out


M = collections.namedtuple("M", "p u q")          # places (T, 3), attitudes (T, 4), joints (T, 28), 50 a second


def yaw_of(u):
    R = rotmat(u)
    return torch.atan2(R[..., 1, 0], R[..., 0, 0])


def stretch(m, speed):
    """the same move, faster (speed > 1) or slower: cubic between the frames"""
    T = len(m.p)
    n = int(round((T - 1) / speed)) + 1
    t = torch.linspace(0, T - 1, n)
    i = t.long().clamp(0, T - 2)
    f = (t - i)[:, None]

    def cub(x):
        a, b, c, d = x[(i - 1).clamp(min=0)], x[i], x[i + 1], x[(i + 2).clamp(max=T - 1)]
        return b + 0.5 * f * (c - a + f * (2 * a - 5 * b + 4 * c - d + f * (3 * (b - c) + d - a)))
    return M(cub(m.p), F.normalize(cub(m.u), dim=-1), cub(m.q))


def cut(m, a, b=None):
    """seconds a to b"""
    a, b = int(a * 50), None if b is None else int(b * 50)
    return M(m.p[a:b], m.u[a:b], m.q[a:b])


def mirror(m):
    f = torch.tensor([1.0, -1, 1])
    return M(m.p * f, m.u * torch.tensor([1.0, -1, 1, -1]), m.q[:, SWAP] * torch.tensor(SIGN))


def moved(m, xy, yaw):
    """the move, starting at xy facing yaw"""
    y = torch.as_tensor(yaw, dtype=torch.float32) - yaw_of(m.u[:1])[0]
    R = rotmat(qyaw(y[None]))[0]
    p = (m.p - m.p[:1] * torch.tensor([1.0, 1, 0])) @ R.T + torch.tensor([xy[0], xy[1], 0.0])
    return M(p, qmul(qyaw(y[None]).expand(len(p), 4), m.u), m.q)


def join(ms, over=0.5):
    """one after the other, each starting where the last one ends, melting into each other over `over` seconds"""
    out = ms[0]
    for m in ms[1:]:
        k = min(int(over * 50), len(out.p) - 2, len(m.p) - 2)
        # (the next one starts where the last one is k frames before its end, and faces the same way)
        m = moved(m, out.p[-k, :2].tolist(), yaw_of(out.u[-k:-k + 1])[0])
        w = torch.linspace(0, 1, k)[:, None]
        w = w * w * (3 - 2 * w)
        ub = m.u[:k] * torch.sign((m.u[:k] * out.u[-k:]).sum(-1, keepdim=True))
        mid = M(out.p[-k:] * (1 - w) + m.p[:k] * w, F.normalize(out.u[-k:] * (1 - w) + ub * w, dim=-1), out.q[-k:] * (1 - w) + m.q[:k] * w)
        out = M(*[torch.cat([a[:-k], b, c[k:]]) for a, b, c in zip(out, mid, m)])
    return out


def turned(m, extra):
    """the same move while it also turns by extra(t) (rad, one per frame): the wheels turn the robot on the spot, its path turns with it"""
    R = rotmat(qyaw(extra))
    d = torch.zeros_like(m.p)
    d[1:, :2] = m.p[1:, :2] - m.p[:-1, :2]
    d = torch.einsum("nij,nj->ni", R, d)
    p = torch.cumsum(d, 0) + m.p[:1] * torch.tensor([1.0, 1, 0])
    p[:, 2] = m.p[:, 2]
    return M(p, F.normalize(qmul(qyaw(extra), m.u), dim=-1), m.q)


def wrap(x):
    return math.remainder(float(x), 2 * math.pi)


def facing(ms, over=0.5, rate=2.2):
    """joined like join(), every move turning back towards the audience (heading 0) as it begins; ms: (move, heading or None: as it comes)"""
    out = ms[0][0]
    for m, want in ms[1:]:
        if callable(want):                                        # a way through the building: built from where it really stands
            k = min(int(over * 50), len(out.p) - 2)
            m = want(m, out.p[-k, :2], float(yaw_of(out.u[-k:-k + 1])[0]))
        elif isinstance(want, tuple):          # ride to a place on the floor (backwards if the ride is backwards)
            k = min(int(over * 50), len(out.p) - 2)
            to = torch.tensor(want[:2]) - out.p[-k, :2]
            if len(want) > 2:                                     # a dance that crosses the floor: the wheels do the way, the clip its own steps
                m = want[2](m, float(to.norm()))
            way = m.p[-1, :2] - m.p[0, :2]
            f = float(to.norm() / way.norm().clamp(min=0.1))
            m = M(torch.cat([m.p[:, :2] * f, m.p[:, 2:]], 1), m.u, m.q)
            now = float(yaw_of(out.u[-k:-k + 1])[0])
            d = wrap(math.atan2(float(to[1]), float(to[0])) - math.atan2(float(way[1]), float(way[0])) - now)
            t = (torch.arange(len(m.p)) * DT / max(0.7, abs(d) / rate)).clamp(0, 1)
            m = turned(m, d * t * t * (3 - 2 * t))
        elif want is not None:
            y = yaw_of(m.u)
            y = y[0] + torch.cat([y[:1] * 0, torch.cumsum(torch.remainder(y[1:] - y[:-1] + math.pi, 2 * math.pi) - math.pi, 0)]) - y[0]
            k = min(int(over * 50), len(out.p) - 2)
            now = float(yaw_of(out.u[-k:-k + 1])[0])
            d = wrap(want - float(y.median()) - now)
            t = torch.arange(len(m.p)) * DT / max(0.7, abs(d) / rate)
            e = t.clamp(0, 1)
            m = turned(m, d * e * e * (3 - 2 * e))
        out = join([out, m], over)
    return out


def hold(q0, seconds, z=None, q=None):
    n = int(round(seconds * 50))
    u = torch.tensor([[1.0, 0, 0, 0]]).repeat(n, 1)
    p = torch.zeros(n, 3)
    p[:, 2] = z
    return M(p, u, (q0 if q is None else q).repeat(n, 1))


def ride(m, home, z, speed=0.0, turn=0.0, ease=0.5, down=0.0, lean=True):
    """a move of the upper body while the wheels carry the robot: speed (m/s) and turning (rad/s), eased in and out"""
    n = len(m.p)
    t = torch.arange(n) * DT
    e = (t / ease).clamp(0, 1) * ((t[-1] - t) / ease).clamp(0, 1)
    e = e * e * (3 - 2 * e)
    v, w = speed * e, turn * e
    yaw = torch.cumsum(w, 0) * DT
    p = torch.stack([torch.cumsum(v * torch.cos(yaw), 0) * DT, torch.cumsum(v * torch.sin(yaw), 0) * DT, z - down * e], -1)
    q = m.q.clone()
    legs = [i for i, j in enumerate(ALL) if "hip" in j or "knee" in j or "wheel" in j]
    q[:, legs] = home[legs]
    # crouch: thighs and shins of about the same length fold, the wheels stay under the pelvis
    if down:
        L1, L2 = 0.332, 0.368
        h0, k0 = float(home[ALL.index("l_hip_pitch")]), float(home[ALL.index("l_knee")])
        r = math.sqrt(L1 ** 2 + L2 ** 2 + 2 * L1 * L2 * math.cos(k0))
        rr = (r - down * e).clamp(0.3, 0.69)
        k = torch.acos(((rr ** 2 - L1 ** 2 - L2 ** 2) / (2 * L1 * L2)).clamp(-1, 1))
        off = lambda kn: torch.atan2(L2 * torch.sin(kn), L1 + L2 * torch.cos(kn))          # noqa: E731   (the leg's line against the thigh)
        dh = off(k) - off(torch.tensor(k0))
        for s in "lr":
            q[:, ALL.index(s + "_knee")] = k
            q[:, ALL.index(s + "_hip_pitch")] = h0 + dh
    R = rotmat(m.u)
    pitch = torch.asin((-R[:, 2, 0]).clamp(-1, 1)) * 0.0
    u = qyaw(yaw)
    if lean:                                  # into the curve
        roll = -(v * w / 9.81).clamp(-0.2, 0.2) * 0.0
        u = qmul(u, torch.stack([torch.cos(roll / 2), torch.sin(roll / 2), torch.sin(pitch / 2), torch.zeros_like(roll)], -1))
    return M(p, F.normalize(u, dim=-1), q)


def skate(home, z, beats, speed=1.0, turn=0.0, stand=0.0):
    """skating: the legs take turns, two beats a stride, while the wheels carry the robot; the arms swing against them"""
    n = int(round((beats * BEAT + OVER) * 50))
    t = torch.arange(n) * DT
    e = (t / 0.8).clamp(0, 1) * ((t[-1] - t) / 0.8).clamp(0, 1)
    e = e * e * (3 - 2 * e)
    ph = math.pi * t / BEAT                                       # one leg a beat
    q = home.repeat(n, 1)
    J = ALL.index
    for s, k in (("l", 1.0), ("r", -1.0)):
        up = (k * torch.sin(ph)).clamp(min=0) * e                 # this leg in the air
        q[:, J(s + "_knee")] += 0.75 * up
        q[:, J(s + "_hip_pitch")] += 0.42 * up
        q[:, J(s + "_hip_roll")] += 0.10 * up + 0.08 * e          # a little apart
        a = -k * torch.sin(ph) * e
        q[:, J(s + "_shoulder_pitch")] += 0.75 * a
        q[:, J(s + "_shoulder_roll")] += 0.18 * e
        q[:, J(s + "_elbow")] += 0.5 * e
    q[:, J("waist_yaw")] += 0.22 * torch.sin(ph) * e
    q[:, J("waist_pitch")] += 0.10 * e
    v, w = speed * e, turn * e
    yaw = torch.cumsum(w, 0) * DT
    side = 0.05 * torch.sin(ph - 0.3) * e * -1.0                   # the body over the leg that stands
    x, y = torch.cumsum(v * torch.cos(yaw), 0) * DT, torch.cumsum(v * torch.sin(yaw), 0) * DT
    p = torch.stack([x - side * torch.sin(yaw), y + side * torch.cos(yaw), z - 0.02 * e], -1)
    return M(p, qyaw(yaw), q)


def leap(home, z, height=0.24, spin=2 * math.pi, speed=0.0, seconds=2.4, land=1.8):
    """a jump with a turn in the air: down, off the ground so that gravity alone does the rest (height, m), around by `spin` (rad), and down on
    its wheels `land` seconds in. It starts to turn on the ground, draws its arms in to turn faster, and opens them to land"""
    n = int(round(seconds * 50))
    t = torch.arange(n) * DT
    J, L1, L2 = ALL.index, 0.332, 0.368
    ext = lambda k: torch.sqrt(L1 ** 2 + L2 ** 2 + 2 * L1 * L2 * torch.cos(torch.as_tensor(k)))          # noqa: E731
    k0 = torch.tensor(float(home[J("l_knee")]))
    v0 = math.sqrt(2 * 9.81 * height)
    fly, top, deep = 2 * v0 / 9.81, float(ext(0.40) - ext(k0)), -0.15          # the legs' reach at take-off and at the bottom of the crouch, from standing
    push = 2 * (top - deep) / v0                                   # an even push
    up = land - fly
    a = up - push                                                  # the bottom of the crouch
    y = torch.zeros(n)
    f = lambda x: x * x * (3 - 2 * x)          # noqa: E731
    down = 0.55
    y += deep * f(((t - (a - down)) / down).clamp(0, 1)) * (t < a)
    x = (t - a).clamp(0, push)
    y = torch.where((t >= a) & (t < up), deep + 0.5 * v0 / push * x ** 2, y)
    x = t - up
    air = (t >= up) & (t < land)
    y = torch.where(air, top + v0 * x - 0.5 * 9.81 * x ** 2, y)
    soft = 2 * (top - deep) / v0                                   # the landing takes the speed out again, then it stands up
    x = (t - land).clamp(0, soft)
    y = torch.where((t >= land) & (t < land + soft), top - v0 * x + 0.5 * v0 / soft * x ** 2, y)
    rest = max(0.2, seconds - land - soft - 0.02)
    y = torch.where(t >= land + soft, deep * (1 - f(((t - land - soft) / rest).clamp(0, 1))), y)
    tuck = torch.sin(math.pi * ((t - up) / fly).clamp(0, 1)) * air
    leg = torch.where(air, torch.full_like(y, top) - 0.16 * min(1.0, height / 0.3) * tuck, y)          # the wheels come up under it
    r = (ext(k0) + 0.82 * leg).clamp(0.40, 0.695)            # (the wheel stands a little ahead of the shin's line)
    k = torch.acos(((r ** 2 - L1 ** 2 - L2 ** 2) / (2 * L1 * L2)).clamp(-1, 1))
    off = lambda kn: torch.atan2(L2 * torch.sin(kn), L1 + L2 * torch.cos(kn))          # noqa: E731
    q = home.repeat(n, 1)
    lo, hi = 0.35, 0.40                                            # it turns up on the ground, and out of the turn
    wz = (f(((t - (up - lo)) / lo).clamp(0, 1)) * (1 - f(((t - land) / hi).clamp(0, 1))))
    wz = wz * spin / float(wz.sum() * DT)
    in_ = smooth(((t >= up - 0.10) & (t < land - 0.12)).float(), 7) * min(1.0, abs(spin) / 3)          # arms drawn in
    out = smooth(((t >= a - 0.45) & (t < up - 0.10)).float(), 10) + smooth(((t >= land - 0.12) & (t < land + 0.35)).float(), 8)
    wind = smooth(((t >= a - 0.5) & (t < a + 0.02)).float(), 9)
    for g, sg in (("l", 1.0), ("r", -1.0)):
        q[:, J(g + "_knee")] = k
        q[:, J(g + "_hip_pitch")] += off(k) - off(k0)
        q[:, J(g + "_shoulder_roll")] += 0.65 * out - 0.05 * in_
        q[:, J(g + "_elbow")] += 0.9 * in_
        q[:, J(g + "_shoulder_pitch")] += -0.35 * in_ + 0.30 * wind
    q[:, J("waist_yaw")] += -0.30 * math.copysign(min(1.0, abs(spin) / 3), spin or 1.0) * wind
    q[:, J("waist_pitch")] += 0.12 * (-y / 0.15).clamp(0, 1)
    v = speed * f((t / 0.5).clamp(0, 1)) * f(((t[-1] - t) / 0.5).clamp(0, 1))
    p = torch.stack([torch.cumsum(v, 0) * DT, v * 0, z + y], -1)
    return M(p, qyaw(torch.cumsum(wz, 0) * DT), q)


def busy(m, arms, a):
    """a jump whose arms and waist dance on (clip `arms` from second a) while it rolls up to it and after it has landed"""
    if arms is None:
        return m
    t = torch.arange(len(m.p)) * DT
    f = lambda x: x.clamp(0, 1) ** 2 * (3 - 2 * x.clamp(0, 1))          # noqa: E731
    w = (1 - f((t - 0.55) / 0.35)) + f((t - 2.0) / 0.30)
    J = [i for i, n in enumerate(ALL) if "shoulder" in n or "elbow" in n or "wrist" in n or n == "waist_yaw"]
    q = m.q.clone()
    q[:, J] = q[:, J] * (1 - w[:, None]) + arms.q[int(a * 50):int(a * 50) + len(t)][:, J] * w[:, None]
    return M(m.p, m.u, q)


OVER = 0.4                                                        # one section melts into the next, s


def bars(m, b):
    """cut to a whole number of beats, and the bit that melts into the next section: so each one starts on its beat"""
    return M(*[x[:int(round((b * BEAT + OVER) * 50))] for x in m])


def carve(home, z, legs, start=0.0, down=0.03, still=0.0):
    """rolling like a skater: legs = [(seconds, speed m/s, turning rad/s, look: (head yaw, head pitch, waist yaw))]; it leans into its
    turns as much as they ask for (tan = v w / g), the inner leg shorter than the outer one, the arms out to the side"""
    n = int(round(sum(l[0] for l in legs) * 50))
    t = torch.arange(n) * DT
    edges = [0.0]
    for l in legs:
        edges.append(edges[-1] + l[0])
    keys = torch.zeros(n, 5)
    for i, l in enumerate(legs):
        keys[(t >= edges[i] - 1e-6) & (t < edges[i + 1] - 1e-6)] = torch.tensor([l[1], l[2], *l[3]], dtype=torch.float32)

    def soft(x, k):                                               # no corners
        w = torch.hann_window(2 * k + 1, periodic=False)
        w = w / w.sum()
        y = torch.cat([x[:1].repeat(k, 1), x, x[-1:].repeat(k, 1)]).T[:, None]
        return F.conv1d(y, w[None, None])[:, 0].T
    v, w = soft(keys[:, :1], 45)[:, 0], soft(keys[:, 1:2], 30)[:, 0]
    look = soft(keys[:, 2:], 28)
    e = (t / 0.8).clamp(0, 1) * ((t[-1] - t) / 0.8).clamp(0, 1)
    e = e * e * (3 - 2 * e)
    v, w = v * (e if start == 0 else ((t[-1] - t) / 0.8).clamp(0, 1)), w * e
    J = ALL.index
    q = home.repeat(n, 1)
    phi = -torch.atan(v * w / 9.81)                               # leaning left (< 0) in a left turn
    L1, L2, hip = 0.332, 0.368, 0.145
    h0, k0 = float(home[J("l_hip_pitch")]), float(home[J("l_knee")])
    r0 = math.sqrt(L1 ** 2 + L2 ** 2 + 2 * L1 * L2 * math.cos(k0))
    off = lambda kn: torch.atan2(L2 * torch.sin(kn), L1 + L2 * torch.cos(kn))          # noqa: E731
    d = down * e
    for s, y in (("l", hip), ("r", -hip)):
        rr = (r0 - d + y * torch.tan(phi)).clamp(0.3, 0.69)
        k = torch.acos(((rr ** 2 - L1 ** 2 - L2 ** 2) / (2 * L1 * L2)).clamp(-1, 1))
        q[:, J(s + "_knee")] = k
        q[:, J(s + "_hip_pitch")] = h0 + off(k) - off(torch.tensor(k0))
        out = -phi if s == "r" else phi                           # the outer arm reaches out
        q[:, J(s + "_shoulder_roll")] += 0.16 * (v.abs() / 1.5).clamp(0, 1) + 1.3 * out.clamp(-0.1, 0.4)
        q[:, J(s + "_elbow")] += 0.25 * (v.abs() / 1.5).clamp(0, 1)
        q[:, J(s + "_shoulder_pitch")] += 0.10 * torch.sin(2 * math.pi * t / 2.4 + (0 if s == "l" else math.pi)) * (v.abs() / 1.5).clamp(0, 1)
    q[:, J("neck_yaw")] += look[:, 0] + 0.35 * w
    q[:, J("neck_pitch")] += look[:, 1]
    q[:, J("waist_yaw")] += look[:, 2] + 0.12 * w
    yaw = torch.cumsum(w, 0) * DT
    x, y = torch.cumsum(v * torch.cos(yaw), 0) * DT, torch.cumsum(v * torch.sin(yaw), 0) * DT
    h = z - d
    side = -h * torch.sin(phi)                                    # the wheels keep to the path, the body leans inside it
    p = torch.stack([x - side * torch.sin(yaw), y + side * torch.cos(yaw), h * torch.cos(phi)], -1)
    roll = torch.stack([torch.cos(phi / 2), torch.sin(phi / 2), phi * 0, phi * 0], -1)
    return M(p, F.normalize(qmul(qyaw(yaw), roll), dim=-1), q)


def travel(m, v, w, home, z, grip=4.5):
    """the same move while it also travels: v (m/s along the way it faces) and w (rad/s), one per frame. It leans into the curves, as much as they ask for"""
    n = len(m.p)
    y0 = yaw_of(m.u)
    y0 = y0[0] + torch.cat([y0[:1] * 0, torch.cumsum(torch.remainder(y0[1:] - y0[:-1] + math.pi, 2 * math.pi) - math.pi, 0)])
    add = torch.cumsum(w, 0) * DT
    yaw = y0 + add
    # a wheel goes only where it points: while the move spins the body around, the way slows down, so that no curve asks for more than `grip` (m/s2; the tyres hold about 9)
    wt = smooth(torch.gradient(yaw, spacing=DT)[0], 8)
    v = smooth(v * (grip / (v * wt).abs().clamp(min=grip)) / (1 + (wt.abs() - 2.2).clamp(min=0)), 8)
    d = torch.zeros(n, 3)
    d[1:, :2] = m.p[1:, :2] - m.p[:-1, :2]
    d = torch.einsum("nij,nj->ni", rotmat(qyaw(add)), d)[:, :2] + (v * DT)[:, None] * torch.stack([torch.cos(yaw), torch.sin(yaw)], -1)
    phi = -smooth(torch.atan(v * wt / 9.81), 8)
    J = ALL.index
    q = m.q.clone()
    L1, L2, hip = 0.332, 0.368, 0.145
    off = lambda kn: torch.atan2(L2 * torch.sin(kn), L1 + L2 * torch.cos(kn))          # noqa: E731
    for s, y in (("l", hip), ("r", -hip)):                        # the inner leg shorter, the outer one longer
        k0 = q[:, J(s + "_knee")].clone()
        r0 = torch.sqrt(L1 ** 2 + L2 ** 2 + 2 * L1 * L2 * torch.cos(k0))
        rr = (r0 - 0.02 * (phi.abs() / 0.1).clamp(0, 1) + y * torch.tan(phi)).clamp(0.3, 0.69)
        k = torch.acos(((rr ** 2 - L1 ** 2 - L2 ** 2) / (2 * L1 * L2)).clamp(-1, 1))
        q[:, J(s + "_knee")] = k
        q[:, J(s + "_hip_pitch")] += off(k) - off(k0)
    q[:, J("neck_yaw")] += 0.25 * w.clamp(-1.2, 1.2)
    h = m.p[:, 2] - 0.02 * (phi.abs() / 0.1).clamp(0, 1)
    side = -h * torch.sin(phi)
    p = torch.cumsum(d, 0) + m.p[:1, :2]
    p = torch.cat([p + side[:, None] * torch.stack([-torch.sin(yaw), torch.cos(yaw)], -1), (h * torch.cos(phi))[:, None]], 1)
    roll = torch.stack([torch.cos(phi / 2), torch.sin(phi / 2), phi * 0, phi * 0], -1)
    own = qmul(qyaw(-y0), m.u)                                    # how the move itself tilts the body, seen the way it faces
    return M(p, F.normalize(qmul(qmul(qyaw(yaw), roll), own), dim=-1), q)


def smooth(x, k):
    """no corners: the mean over 2k + 1 frames, weighted to the middle"""
    w = torch.hann_window(2 * k + 1, periodic=False)
    return F.conv1d(torch.cat([x[:1].repeat(k), x, x[-1:].repeat(k)])[None, None], (w / w.sum())[None, None])[0, 0]


def path(kind, n):
    """the ways a move can cross the floor in n frames -> speed, turning. Each begins and ends slowly"""
    t, T = torch.arange(n) * DT, n * DT
    e = ((t / 1.0).clamp(0, 1) * ((T - t) / 0.9).clamp(0, 1))
    e = e * e * (3 - 2 * e)
    run = float(e.sum()) * DT
    if kind == "circle":                                          # once around, about 2.6 m wide each way
        w = 2 * math.pi * max(1, round(T / 4.6)) / run            # a lap in less than five seconds
        return min(2.7 * w, 4.0) * e, w * e
    if kind == "eight":                                           # a figure eight: once to the left, once to the right
        w = 4 * math.pi / run
        way = smooth(torch.where(t < T / 2, 1.0, -1.0), 14)
        return min(3.0 * w, 4.2) * e, w * e * way
    if kind == "weave":                                           # facing the audience: forward and back in long S curves
        P = T / max(1, round(T / 4.8))
        return 2.6 * torch.sin(2 * math.pi * t / P) * e, 1.0 * torch.cos(4 * math.pi * t / P) * e
    if kind == "slalom":                                          # down the aisle: quick S curves, the way it faces
        return 2.35 * e, 1.25 * torch.cos(2 * math.pi * t / (4 * BEAT)) * e
    raise ValueError("There is no path called \"%s\". There are: circle, eight, weave, slalom" % kind)


def route(points, n, grip=4.6):
    """a smooth way through `points` (the first is where it stands) in n frames: speed and turning, one per frame. Slower where it is tight"""
    P = [torch.as_tensor(p, dtype=torch.float64) for p in points]
    L = []
    for a, b, c, d in zip([2 * P[0] - P[1]] + P[:-2], P[:-1], P[1:], P[2:] + [2 * P[-1] - P[-2]]):          # centripetal curves through every point
        t = [0.0]
        for u, v in ((a, b), (b, c), (c, d)):
            t.append(t[-1] + max(1e-3, float((v - u).norm()) ** 0.5))
        x = torch.linspace(t[1], t[2], 200, dtype=torch.float64)[:-1, None]
        mix = lambda p, q, i, j: (t[j] - x) / (t[j] - t[i]) * p + (x - t[i]) / (t[j] - t[i]) * q          # noqa: E731
        A1, A2, A3 = mix(a, b, 0, 1), mix(b, c, 1, 2), mix(c, d, 2, 3)
        L.append(mix(mix(A1, A2, 0, 2), mix(A2, A3, 1, 3), 1, 2))
    C = torch.cat(L + [P[-1][None]])
    s = torch.cat([torch.zeros(1, dtype=torch.float64), torch.cumsum((C[1:] - C[:-1]).norm(dim=1), 0)])
    g = torch.linspace(0, float(s[-1]), max(50, int(float(s[-1]) / 0.02)), dtype=torch.float64)
    i = torch.searchsorted(s, g).clamp(1, len(s) - 1)
    f = ((g - s[i - 1]) / (s[i] - s[i - 1]).clamp(min=1e-9))[:, None]
    C = C[i - 1] * (1 - f) + C[i] * f
    d = C[1:] - C[:-1]
    y = torch.atan2(d[:, 1], d[:, 0])
    y = y[0] + torch.cat([y[:1] * 0, torch.cumsum(torch.remainder(y[1:] - y[:-1] + math.pi, 2 * math.pi) - math.pi, 0)])
    y = smooth(y.float(), 14)
    ds = float(g[1] - g[0])
    kap = smooth((torch.gradient(y, spacing=ds)[0]).abs(), 10).clamp(min=1e-3)
    top = lambda c: torch.minimum(torch.sqrt(grip / kap), torch.full_like(kap, c))          # noqa: E731
    T = n * DT - OVER                                             # it is there when the next move begins

    def when(c):                                                  # how long it takes with cruising speed c, speeding up and braking gently
        v = top(c)
        for w, a in ((range(len(v)), 2.6), (range(len(v) - 1, -1, -1), 2.6)):
            now = 0.15
            for j in w:
                now = min(float(v[j]), (now * now + 2 * a * ds) ** 0.5)
                v[j] = now
        return v, torch.cumsum(ds / v, 0)
    lo, hi = 0.3, 6.5
    for _ in range(18):
        c = (lo + hi) / 2
        lo, hi = (lo, c) if float(when(c)[1][-1]) < T else (c, hi)
    v, t = when(hi)
    late = float(t[-1]) / T
    x = torch.arange(n) * DT * late
    j = torch.searchsorted(t, x).clamp(0, len(t) - 1)
    yaw, sp = y[j], v[j] * late * (x <= t[-1])
    if late > 1.02:
        print("a way of %.1f m needs %.1f s, it has %.1f s" % (float(g[-1]), float(t[-1]), T))
    return smooth(sp, 5), smooth(torch.gradient(yaw, spacing=DT)[0], 5), float(y[0]), float(g[-1])


def way_through(points, home, z, feet, end=None):
    """skating (feet) or rolling with the arms dancing, through the places `points`"""
    def go(m, at, yaw):
        n = len(m.p)
        v, w, y0, far = route([at.tolist()] + points, n)
        d = wrap(y0 - yaw)                                        # turn to the way first, while it gathers speed
        t = (torch.arange(n) * DT / max(0.6, abs(d) / 2.6)).clamp(0, 1)
        turn = smooth(torch.gradient(d * t * t * (3 - 2 * t), spacing=DT)[0], 4)
        if feet:
            x = hold(home, n * DT + 0.001, z)
            x = M(x.p[:n], x.u[:n], x.q[:n])
            b = torch.arange(n) * DT / BEAT
            x = stroke(travel(x, v, w + turn, home, z, grip=9.0), v, (v.abs() / 0.8).clamp(0, 1), smooth(((b % 8 >= 2) & (v > 1.0)).float(), 5))
        else:
            x = ride(m, home, z, down=0.05)
            x = travel(x, v, w + turn, home, z, grip=9.0)
        return moved(x, at.tolist(), yaw)
    return go


def stroke(m, v, amount, quick=None):
    """skating strokes on top of a glide: one leg a beat pushes and comes up, the body over the other, the arms swing against them"""
    n = len(m.p)
    t = torch.arange(n) * DT
    ph = math.pi * torch.cumsum(1.0 + (torch.zeros(n) if quick is None else quick), 0) * DT / BEAT          # quick = 1: two pushes a beat
    e = amount
    q, J = m.q.clone(), ALL.index
    for s, k in (("l", 1.0), ("r", -1.0)):
        up = (k * torch.sin(ph)).clamp(min=0) * e
        q[:, J(s + "_knee")] += 0.75 * up
        q[:, J(s + "_hip_pitch")] += 0.42 * up
        q[:, J(s + "_hip_roll")] += 0.10 * up + 0.08 * e
        q[:, J(s + "_shoulder_pitch")] += -0.80 * k * torch.sin(ph) * e
        q[:, J(s + "_elbow")] += 0.45 * e
    q[:, J("waist_yaw")] += 0.22 * torch.sin(ph) * e
    q[:, J("waist_pitch")] += 0.12 * e
    side = -0.05 * torch.sin(ph - 0.3) * e
    yaw = yaw_of(m.u)
    p = m.p.clone()
    p[:, 0] -= side * torch.sin(yaw)
    p[:, 1] += side * torch.cos(yaw)
    return M(p, m.u, q)


def race(home, z, seed, seconds=40.0, top=2.6, grip=3.4):
    """a fast track with curves, drawn at random: straights with skating strokes, long arcs, slaloms, tight turns, now and then backwards or to a stop"""
    import random
    r = random.Random(seed)
    legs, t, way = [], 0.0, 1.0
    side = r.choice((-1, 1))
    while t < seconds:
        kind = r.choice(("straight", "arc", "arc", "slalom", "tight", "stop", "back") if top < 3 else ("straight", "straight", "straight", "arc", "arc", "arc", "arc", "slalom", "slalom", "tight", "stop", "back"))
        v = r.uniform(0.6 if top < 3 else 0.75, 1.0) * top
        if kind == "straight":
            add = [(r.uniform(2.4, 3.6), v, 0.0, 1.0)]
        elif kind == "arc":
            rad = r.uniform(2.2, 5.0)
            side = -side
            add = [(r.uniform(1.6, 3.4), v, side * min(v / rad, grip / v), r.choice((0.0, 0.0, 0.7)))]
        elif kind == "slalom":
            add = [(1.0, 0.85 * v, (1 if i % 2 else -1) * min(1.5 + 0.2 * (grip - 3.4), (grip - 0.4) / v), 0.0) for i in range(r.choice((4, 6)))]
        elif kind == "tight":
            side = -side
            add = [(r.uniform(1.0, 1.8), 1.2 * max(1.0, grip / 3.4), side * 2.0, 0.0)]
        elif kind == "stop":
            add = [(0.9, 0.0, r.choice((-1, 0, 1)) * 2.0, 0.0)]
        else:
            add = [(r.uniform(1.6, 2.6), -r.uniform(0.6, 1.3) * max(1.0, top / 2.7), r.uniform(-0.6, 0.6), 0.0)]
        legs += add
        t += sum(a[0] for a in add)
    n = int(t * 50)
    T = torch.arange(n) * DT
    K, a = torch.zeros(n, 3), 0.0
    for d, v, w, s in legs:
        K[(T >= a - 1e-6) & (T < a + d - 1e-6)] = torch.tensor([v, w, s])
        a += d
    e = (T / 1.0).clamp(0, 1) * ((T[-1] - T) / 1.0).clamp(0, 1)
    k = 40 if top < 3 else 50                                     # nor may it start or stop harder than the tyres hold
    v, w, s = smooth(K[:, 0], k) * e, smooth(K[:, 1], 24) * e, smooth(K[:, 2], 26) * e * (smooth(K[:, 0], 40) > 0.5)
    m = hold(home, t + 0.001, z)
    m = M(m.p[:n], m.u[:n], m.q[:n])
    J, fast = ALL.index, (v.abs() / 1.6).clamp(0, 1)
    phi = -torch.atan(v * w / 9.81)
    for k, sg in (("l", 1.0), ("r", -1.0)):                       # the arms balance: out in the curves, easy on the straights
        m.q[:, J(k + "_shoulder_roll")] += 0.18 * fast + 1.4 * (sg * phi).clamp(-0.1, 0.4)
        m.q[:, J(k + "_elbow")] += 0.25 * fast
    m.q[:, J("waist_yaw")] += 0.12 * w.clamp(-1.5, 1.5)
    quick = smooth(((v.abs() > 0.72 * top) & (top > 2.5) & (torch.floor(T / (8 * BEAT)) % 3 > 0)).float(), 6)
    k = float(home[J("l_knee")]) + 0.22 * fast * (1 - s)          # and low when it is fast
    L1, L2 = 0.332, 0.368
    off = lambda kn: torch.atan2(L2 * torch.sin(kn), L1 + L2 * torch.cos(kn))          # noqa: E731
    k0 = torch.tensor(float(home[J("l_knee")]))
    ext = lambda kn: torch.sqrt(L1 ** 2 + L2 ** 2 + 2 * L1 * L2 * torch.cos(kn))          # noqa: E731
    for q in "lr":
        m.q[:, J(q + "_knee")] = k
        m.q[:, J(q + "_hip_pitch")] += off(k) - off(k0)
    m.p[:, 2] = z - (ext(k0) - ext(k))
    return stroke(travel(m, v, w, home, z, grip=max(3.0, grip)), v, s, quick)


def patrol(home, z):
    """24 seconds of an ordinary night shift: between the racks in long curves, a stop to look at a shelf, and on"""
    look = lambda *a: a                                            # noqa: E731
    return carve(home, z, [(1.2, 0.0, 0.0, look(0.5, 0.0, 0.2)), (1.6, 1.4, 0.0, look(-0.3, 0.0, 0)), (1.2, 2.0, 0.95, look(0, 0.05, 0)), (2.4, 2.1, -0.95, look(0, 0.05, 0)), (1.2, 2.0, 0.95, look(0, 0, 0)),
                           (1.2, 1.2, 0.0, look(0.5, -0.1, 0.1)), (1.2, 0.5, 0.80, look(0.5, -0.2, 0.2)), (1.4, 0.0, 0.0, look(0.35, -0.35, 0.3)), (1.4, 0.0, 0.0, look(-0.1, 0.25, -0.1)), (1.0, 0.0, 0.0, look(0.3, 0.0, 0.2)),
                           (1.2, 0.5, -0.80, look(-0.6, 0.0, -0.2)), (1.2, 1.5, -0.90, look(0, 0, 0)), (2.4, 1.9, 0.90, look(0, 0, 0)), (1.2, 1.8, -0.90, look(0, 0, 0)), (1.2, 1.0, 0.0, look(0.4, 0, 0)), (3.4, 0.0, 0.0, look(0, 0.1, 0))])


BUTTON_AT = (0.9, -9.1)                                           # where the robot stands for it: at the edge of the helipad, facing out (heading -90 degrees)
BUTTON = (0.68, -0.24, 0.06)                                      # where the palm meets the button, seen from the pelvis (forward, left, up)
# the right arm with the palm flat, facing the ground, fingers ahead: on the button, and 15 cm above it (solved on the robot's own geometry; the palm stays within 1 degree
# of level all the way down)
ARM = ("waist_pitch", "r_shoulder_pitch", "r_shoulder_roll", "r_shoulder_yaw", "r_elbow", "r_wrist_yaw", "r_wrist_pitch", "r_wrist_roll")
ON = (0.612, 1.400, -0.144, -0.265, 0.259, -1.340, -0.224, 0.581)
OVER_IT = (0.360, 1.451, -0.144, -0.356, 0.133, -1.228, -0.191, 0.439)
RAISED = (0.042, 0.176, 0.006, -0.050, 1.977, -1.541, -0.021, -0.520)  # beside the chest: the hand goes up before it goes ahead, so that it never crosses the console


PUSH_AT = (0.30, 2.97)                                            # where it stands for the button on the white column (heading +90 degrees)
WALL = (0.555, -0.199, 0.563)                                     # where the palm meets it, fingers up, seen from the pelvis
WALL_ON = (0.1696, 1.1509, -0.1545, -0.1955, 1.4152, -1.9030, 0.0008, 0.5909)
WALL_OVER = (0.0950, 0.8866, 0.0334, -0.3019, 1.9913, -1.8854, 0.2587, 0.4172)


def reach(home, on=None, over=None):
    """the whole body with the palm on the button and above it"""
    out = {}
    for name, pose in (("on", on or ON), ("over", over or OVER_IT)):
        out[name] = home.clone()
        for j, v in zip(ARM, pose):
            out[name][ALL.index(j)] = v
    return out


def press(home, z, body, beats=8, at=4):
    """the red button: the right hand opens flat above it, the palm comes straight down on the beat `at`, stays a moment and lets go"""
    r = reach(home)
    n = int(round((beats * BEAT + OVER) * 50))
    t = torch.arange(n) * DT
    T = at * BEAT
    r["up"] = reach(home, RAISED)["on"]
    keys = [(0.0, r["up"]), (T - 1.45, r["up"]), (T - 0.62, r["over"]), (T - 0.34, r["over"]), (T, r["on"]), (T + 0.45, r["on"]), (T + 0.80, r["over"]), (T + 1.35, r["up"]), (T + 2.1, home), (1e3, home)]
    q = home.repeat(n, 1).clone()
    for (a, qa), (b, qb) in zip(keys, keys[1:]):
        i = (t >= a) & (t < b)
        w = ((t[i] - a) / (b - a)).clamp(0, 1)[:, None]
        w = w * w if qb is r["on"] and qa is r["over"] else w * w * (3 - 2 * w)
        q[i] = qa * (1 - w) + qb * w
    q[:, ALL.index("neck_pitch")] += 0.35 * ((t / 0.8).clamp(0, 1) * ((T + 1.6 - t) / 0.8).clamp(0, 1))
    p = torch.zeros(n, 3)
    p[:, 2] = z
    return M(p, torch.tensor([[1.0, 0, 0, 0]]).repeat(n, 1), q)


def dare(home, z, beats=8, at=5):
    """"Do not push": it reads the sign, looks over its shoulder to one side and the other, the hand comes up, waits, and pushes on the beat `at`; then the hall begins to shake and it looks around, until everything blows up"""
    r = reach(home, WALL_ON, WALL_OVER)
    n = int(round((beats * BEAT + OVER) * 50))
    t = torch.arange(n) * DT
    T = at * BEAT
    keys = [(0.0, home), (T - 1.70, home), (T - 0.95, r["over"]), (T - 0.30, r["over"]), (T, r["on"]), (T + 0.30, r["on"]), (T + 0.9, home), (1e3, home)]
    q = home.repeat(n, 1).clone()
    for (a, qa), (b, qb) in zip(keys, keys[1:]):
        i = (t >= a) & (t < b)
        w = ((t[i] - a) / (b - a)).clamp(0, 1)[:, None]
        w = w * w if qb is r["on"] and qa is r["over"] else w * w * (3 - 2 * w)
        q[i] = qa * (1 - w) + qb * w
    bump = lambda a, b, e=0.22: smooth(((t >= a) & (t < b)).float(), int(e * 50))          # noqa: E731
    q[:, ALL.index("neck_pitch")] += -0.30 * bump(0.3, 1.05) - 0.12 * bump(2.6, T)
    q[:, ALL.index("neck_yaw")] += 0.95 * bump(1.15, 1.65, 0.16) - 0.95 * bump(1.85, 2.40, 0.16) - 0.15 * bump(2.6, T)
    q[:, ALL.index("neck_yaw")] += 0.75 * bump(T + 0.55, T + 1.00, 0.16) - 0.75 * bump(T + 1.15, T + 1.60, 0.16)
    q[:, ALL.index("neck_pitch")] += -0.22 * bump(T + 0.5, T + 1.6)
    q[:, ALL.index("waist_yaw")] += 0.22 * bump(1.15, 1.65, 0.2) - 0.22 * bump(1.85, 2.40, 0.2)
    p = torch.zeros(n, 3)
    p[:, 2] = z
    return M(p, torch.tensor([[1.0, 0, 0, 0]]).repeat(n, 1), q)


# the goodbye: the right hand at the temple, the same hand flicked out to the audience, and a fist on each hip (solved on the robot's own geometry)
AT_TEMPLE = dict(r_shoulder_pitch=1.9930, r_shoulder_roll=0.9287, r_shoulder_yaw=-1.0117, r_elbow=2.4135, r_wrist_yaw=0.2664, r_wrist_pitch=-0.2907, r_wrist_roll=-0.1835)
FLICKED = dict(r_shoulder_pitch=1.4975, r_shoulder_roll=0.5424, r_shoulder_yaw=-0.5321, r_elbow=1.7055, r_wrist_yaw=-0.4993, r_wrist_pitch=-0.5541, r_wrist_roll=-0.3611)
ON_HIP_L = dict(l_shoulder_pitch=-0.9020, l_shoulder_roll=0.7714, l_shoulder_yaw=-1.1987, l_elbow=2.0706, l_wrist_yaw=0.4640, l_wrist_pitch=0.2676, l_wrist_roll=0.5809)
ON_HIP_R = dict(r_shoulder_pitch=-0.9020, r_shoulder_roll=0.7714, r_shoulder_yaw=-1.1987, r_elbow=2.0706, r_wrist_yaw=0.4640, r_wrist_pitch=0.2676, r_wrist_roll=0.5809)


def salute(home, z, beats=8):
    """the last thing it does: it stands tall with a hand on the hip, salutes the audience, flicks the hand out with a nod, and stays there, sure of itself"""
    n = int(round((beats * BEAT + OVER) * 50))
    t = torch.arange(n) * DT

    def pose(*parts):
        q = home.clone()
        q[ALL.index("waist_pitch")] = -0.06
        q[ALL.index("neck_pitch")] = -0.12
        for d in parts:
            for k, v in d.items():
                q[ALL.index(k)] = v
        return q
    hip, up, out, end = pose(ON_HIP_L), pose(ON_HIP_L, AT_TEMPLE), pose(ON_HIP_L, FLICKED), pose(ON_HIP_L, ON_HIP_R)
    keys = [(0.0, home), (0.75, hip), (1.30, up), (2.55, up), (2.85, out), (3.15, out), (3.95, end), (1e3, end)]
    q = home.repeat(n, 1).clone()
    for (a, qa), (b, qb) in zip(keys, keys[1:]):
        i = (t >= a) & (t < b)
        w = ((t[i] - a) / (b - a)).clamp(0, 1)[:, None]
        q[i] = qa * (1 - w * w * (3 - 2 * w)) + qb * w * w * (3 - 2 * w)
    bump = lambda a, b, e=0.16: smooth(((t >= a) & (t < b)).float(), int(e * 50))          # noqa: E731
    q[:, ALL.index("neck_pitch")] += 0.30 * bump(2.60, 2.95)
    q[:, ALL.index("waist_yaw")] += 0.10 * bump(1.2, 2.7, 0.3)
    q[:, ALL.index("neck_yaw")] += -0.10 * bump(1.2, 2.7, 0.3)
    p = torch.zeros(n, 3)
    p[:, 2] = z
    return M(p, torch.tensor([[1.0, 0, 0, 0]]).repeat(n, 1), q)


#         the opening: it comes in by the door, presses "play" on the player and dances down the aisle (44 beats after the press); then the roof until the button (72
#         beats) and after midnight (64 beats). name[@from second][/way]:beats
HALL = "warm:8, house@8.64/to -16.8 0.4:8, locking@10.84/to -12.4 -0.5:8, skate/slalom:8, hiphop2@1.22/to -2.6 -0.6:8, shuffle@0.14/to 0 0:8, skate/route 5 -0.4 9.8 -0.9:8, wave@10.16~180:8, jump~180:4, locking@0.74~180:8, hiphop5@0.24~180:4, maraschino@0.22~180:4, skate/route 11.2 1.0 11.1 4.3 9.2 5.75 4 5.7 -4 5.7 -11.5 5.7:16, shuffle@0.74~180:8, skate/route -17 5.7 -20.6 5.5 -21.5 3.8 -20.4 1.2 -16.5 0:12, house@15.54~0:8, hiphop5@3.32~0:8, wave@2.28/route -12 0.9 -6.5 -0.7 -1.2 0.3:12, locking@5.48~0:8, skate/route 5 0.9 9.8 1.4 11.2 -0.6 9.8 -2.4 5 -1.2 -1.5 -0.6:16, hiphop2@1.76~0:8"
ROOF = "jump:4, wave@7.64/route 1.7 1.3 0.6 -0.2 -0.6 0:8, locking@8.46~0:8, hiphop5@0.92/weave~0:8, jump~0:8, skate/eight:16, house@2.82/weave~0:8, jump:4, skate/route 5.5 0 5.5 5.5 0 6.6 -5.5 5.5 -6.6 0 -5.5 -5.5 0 -6 1.5 -1:20, jump:4, skate/eight:16, house@11.94/weave~0:8, shuffle@0.14~0:8, wave@6.20/circle:8, arms@16.14/to 1.99 -1.92:8, samba@13.94~0:4, excited@1.94~0:4"
FINALE = "hiphop2@0.66~0:8, jump~0:8, house@5.98~0:8, locking@1.92~0:8, hiphop5@0.92~0:8, wave@8.82~0:8, shuffle@1.32~0:4, jump~0:4, salute~0:8"          # (midnight: it stays on the emblem in the middle of the pad)
DOOR, PLAYER_AT, LEAD = (-25.3, 1.0), (-19.3, -1.45), 12
PUSHB, BLASTB, COUNTB, MIDB, ENDB = 197, 200, 332, 344, 408          # beats of the music: the palm on "Do not push", the warehouse gone, the countdown, midnight, the end
# where it comes in; where it stands to press play (heading -90 degrees); beats before the music
TITLES = {"guitar": "Guitar solo", "robot": "The robot", "locking": "Locking", "wave": "The wave", "slide": "Slides", "house": "House", "shuffle": "Shuffle", "moonwalk": "Moonwalk", "fistpump": "Fist pump", "bow": "Thank you", "arms": "Arm waves", "dancing": "Freestyle", "excited": "Cheering", "greeting": "Greeting", "hiphop2": "Hip hop with kicks", "hiphop3": "Hip hop", "hiphop4": "Popping", "hiphop5": "Down low",
          "maraschino": "Maraschino step", "northern": "Northern soul", "rumba": "Rumba", "samba": "Samba", "ride": "Riding the beat", "skate": "Skating", "spin": "Spin", "jump": "360° in the air", "warm": "Feeling the beat", "salute": "See you in 2027", "carve": "Carving"}


def warm(L, home, z, b):
    """the music has just begun: first only the head nods, then the knees and the shoulders join in, and in the end the whole body dances"""
    m = bars(cut(L["hiphop3"], 0.0), b)
    n = len(m.p)
    t = torch.arange(n) * DT
    x = (t / (b * BEAT)).clamp(0, 1)
    w = 0.08 + 0.92 * x ** 1.15
    beat = torch.sin(math.pi * t / BEAT) ** 2                     # down on every beat
    q = home + (m.q - home) * w[:, None]
    a = (t / 0.8).clamp(0, 1)
    q[:, ALL.index("neck_pitch")] += 0.20 * beat * a
    k = 0.10 * beat * a * (0.35 + 0.65 * x)
    for s in "lr":
        q[:, ALL.index(s + "_knee")] += k
        q[:, ALL.index(s + "_hip_pitch")] -= 0.0 * k
        q[:, ALL.index(s + "_shoulder_pitch")] += 0.12 * torch.sin(math.pi * t / BEAT + (0 if s == "l" else math.pi)) * a * (1 - 0.5 * x)
        q[:, ALL.index(s + "_elbow")] += 0.25 * a * (1 - x)
    q[:, ALL.index("waist_yaw")] += 0.10 * torch.sin(math.pi * t / BEAT) * a * (1 - 0.5 * x)
    y = yaw_of(m.u)
    y = y[0] + torch.cat([y[:1] * 0, torch.cumsum(torch.remainder(y[1:] - y[:-1] + math.pi, 2 * math.pi) - math.pi, 0)])
    dy = torch.cat([y[:1] * 0, y[1:] - y[:-1]])
    yaw = torch.cumsum(dy * w, 0)
    own = qmul(qyaw(-y), m.u)
    own = F.normalize(torch.tensor([[1.0, 0, 0, 0]]) * (1 - w[:, None]) + own * w[:, None], dim=-1)
    d = torch.zeros_like(m.p)
    d[1:, :2] = m.p[1:, :2] - m.p[:-1, :2]
    fwd = d[:, 0] * torch.cos(y) + d[:, 1] * torch.sin(y)
    fwd = fwd * w
    p = torch.stack([torch.cumsum(fwd * torch.cos(yaw), 0), torch.cumsum(fwd * torch.sin(yaw), 0), z + (m.p[:, 2] - z) * w - 0.10 * k], -1)
    return M(p, F.normalize(qmul(qyaw(yaw), own), dim=-1), q)


def section(L, home, z, word, room=None):
    """one entry of a play list -> (title, move, heading, beats). name[@from second][/path across the floor][:beats]"""
    name, _, b = word.strip().partition(":")
    name, _, face = name.partition("~")                           # name~180: facing that way (degrees; 0 = the audience)
    name, _, way = name.partition("/")
    name, _, a = name.partition("@")
    mir = name.endswith("-mirror")
    key = name.replace("-mirror", "")
    full = lambda b, ease: 2 * math.pi / (b * BEAT + OVER - ease)          # a whole circle in b beats          # noqa: E731
    a = float(a) if a else 0.0
    if key in L:
        have = int(((len(L[key].p) * DT - a) - OVER) / BEAT + 0.12)
        b = min(int(float(b)) if b else have // 4 * 4 or have, room or 10 ** 6)
        m, need = cut(L[key], a), b * BEAT + OVER
        while len(m.p) * DT < need - 0.35:                      # a short move goes round again
            m = join([m, cut(L[key], a)], OVER)
        if len(m.p) * DT < need:
            m = stretch(m, (len(m.p) - 1) * DT / (need + 0.01))
        m, want = bars(m, b), 0
    else:
        b = min(int(float(b)) if b else 16, room or 10 ** 6)
        n = b * BEAT + OVER
        if key == "ride":                                         # a full circle, the arms dancing
            m, want, way = ride(bars(L["arms"], b), home, z, down=0.05), None, way or "circle"
        elif key == "skate":                                      # and a circle the other way, stepping while it rolls
            v, w = path("circle" if not way or way.startswith("route") else way, int(round(n * 50)))
            m, want = race_skate(home, z, v, -w), 0 if way == "slalom" else None
            way = way if way.startswith("route") else ""
        elif key == "warm":
            m, want = warm(L, home, z, b), 0
        elif key == "spin":
            m, want = ride(bars(L["excited"], b), home, z, turn=max(1, round(b / 4)) * full(b, 0.6), down=0.10, ease=0.6), None
        elif key == "jump":                                       # one every four beats, each landing on the third
            m, want = bars(join([busy(leap(home, z, seconds=4 * BEAT + OVER, land=3 * BEAT, spin=2 * math.pi * (1 if i % 2 == 0 else -1)), L.get("arms"), 18.6 - 2.4 * (i % 2)) for i in range(max(1, b // 4))], OVER), b), None
        elif key == "salute":
            m, want = salute(home, z, b), 0
        elif key == "carve":
            k = max(1, round(n / 2.6))
            m, want = carve(home, z, [(n / k, 1.7, 1.25 if i % 2 else -1.25, (0, 0, 0)) for i in range(k)]), None
        else:
            raise ValueError("There is no move called \"%s\". There are: %s" % (key, ", ".join(sorted(list(L) + ["ride", "skate", "spin", "jump", "salute", "carve"]))))
    if way.startswith("route "):                                  # skate/route x y x y ... or, with the arms of a captured move, wave/route x y x y ...
        c = [float(q) for q in way.split()[1:]]
        return TITLES.get(key, key), m, way_through([c[i:i + 2] for i in range(0, len(c), 2)], home, z, key == "skate"), b
    if way.startswith("to "):                                     # to a place on the floor: name/to x y
        x, y = (float(q) for q in way.split()[1:3])

        def across(m, far):
            t = torch.arange(len(m.p)) * DT
            e = (t / 0.8).clamp(0, 1) * ((t[-1] - t) / 0.7).clamp(0, 1)
            e = e * e * (3 - 2 * e)
            own = m.p[-1, :2] - m.p[0, :2]
            f = yaw_of(m.u).median()
            own = float(own[0] * torch.cos(f) + own[1] * torch.sin(f))
            return travel(m, (far - own) / float(e.sum() * DT) * e, 0 * e, home, z)
        return TITLES.get(key, key), mirror(m) if mir else m, (x, y, across), b
    if way:
        v, w = path(way, len(m.p))
        v = v * (1.0 if key == "ride" else 0.75)
        m = travel(m, v, w, home, z)
        want = None if way == "circle" else want
    if face:
        want = math.radians(float(face))
    return TITLES.get(key, key), mirror(m) if mir else m, want, b


def race_skate(home, z, v, w):
    """skating strokes along a path"""
    m = hold(home, len(v) * DT, z)
    e = (v.abs() / 0.8).clamp(0, 1)
    m = M(m.p[:len(v)], m.u[:len(v)], m.q[:len(v)])
    t = torch.arange(len(v)) * DT / BEAT
    return stroke(travel(m, v, w, home, z, grip=5.5), v, e, smooth((t % 8 >= 2).float(), 5))          # two easy pushes, then double time


def playlist(L, home, z, text, total=None):
    """the moves of a list, joined on the beat: [(title, move, heading, beats)]; with `total` beats it is cut, or goes round again, to fill them"""
    words = [w for w in text.replace(";", ",").replace("\n", ",").split(",") if w.strip()]
    if not words:
        raise ValueError("The list of moves is empty.")
    out, k, i = [], 0, 0
    while (i < len(words)) if total is None else k < total:
        s = section(L, home, z, words[i % len(words)], None if total is None else total - k)
        out.append(s)
        k += s[3]
        i += 1
    return out


def chain(parts):
    """[(title, move, heading, beats)] -> the whole sequence and its marks"""
    seq = facing([(m, w) for _, m, w, _ in parts], OVER)
    marks, k = [], 0
    for name, _, _, b in parts:
        marks.append({"title": name, "at": round(k * BEAT, 2), "beats": b})
        k += b
    return seq, marks


def show(L, home, z, body, before=None, after=None, hall=None):
    """the New Year show, 12 beats and then 408 with the music, at 100 a minute: it comes in, presses play, dances and skates all around the hall and the blue room, finds the button that says
    "Do not push" (beat 197), lands on the helipad and dances there until the countdown, midnight (beat 344) and the fireworks"""
    still = hold(home, 30, z)
    way = math.atan2(PLAYER_AT[1] - DOOR[1], PLAYER_AT[0] - DOOR[0])
    come = moved(ride(bars(still, 8), home, z, speed=math.dist(DOOR, PLAYER_AT) / 4.05, ease=1.0, down=0.03), DOOR, way)
    t = torch.arange(len(come.q)) * DT                             # its hand is already up as it arrives at the console
    w = ((t - (8 * BEAT - 1.75)) / 0.85).clamp(0, 1)[:, None]
    w = w * w * (3 - 2 * w)
    come = M(come.p, come.u, come.q * (1 - w) + reach(home, RAISED)["on"][None] * w)
    parts = [("Good evening", come, None, 8), ("Play", press(home, z, body), -math.pi / 2, 8)] + playlist(L, home, z, hall or HALL, 180)
    x, y = PUSH_AT
    parts += [("What is this?", bars(cut(L["arms"], 16.4), 8), way_through([[x - 0.1, y - 1.5], [x, y]], home, z, False), 8), ("Do not push", dare(home, z), math.pi / 2, 8)]
    return chain(parts + playlist(L, home, z, before or ROOF, 144) + playlist(L, home, z, after or FINALE, 64))


class Reference:
    """many moves end to end in one table on the learner's device; a robot holds its row, and where on the floor its move began"""

    def __init__(self, moves, body, dev, weight=None):
        self.names, self.start, self.len, rows, end = [], [], [], [], []
        n0 = 0
        for name, m in moves:
            T = len(m.p)
            q = m.q.to(dev)
            p, u = m.p.to(dev), m.u.to(dev)
            z = torch.zeros(T, 3, device=dev)
            yaw = yaw_of(u)
            y = torch.cat([yaw[:1], yaw[:1] + torch.cumsum(torch.remainder(yaw[1:] - yaw[:-1] + math.pi, 2 * math.pi) - math.pi, 0)])
            grad = lambda x: torch.gradient(x, spacing=DT, dim=0)[0]          # noqa: E731
            vel, wz, qd = grad(p), grad(y), grad(q[:, :NJ])
            s = S(p, u, z, z, q[:, :NJ], q[:, :NJ] * 0)
            R = rotmat(u)
            Y = rotmat(qyaw(yaw))
            loc = lambda x: torch.einsum("nji,nfj->nfi", Y, x - p[:, None])          # noqa: E731   (seen from the pelvis, facing its way)
            c, rim, _, _ = body.wheels(s, R)
            up = body.upper(q[:, :NJ])
            W = lambda x: torch.einsum("nij,nfj->nfi", torch.einsum("nji,njk->nik", Y, R), x)          # noqa: E731
            pts = torch.cat([W(up["hand"]), W(up["elbow"]), W(up["head"][:, None]), loc(c)], 1)          # 7 points
            fwd = (tmvY(Y, vel))[:, 0]
            hip = 0.1449
            qd[:, WH[0]], qd[:, WH[1]] = (fwd - wz * hip) / RW, (fwd + wz * hip) / RW
            low = (rim[:, :, 3, 2] - torch.quantile(rim[:, :, 3, 2].min(1).values, 0.2)).clamp(min=0)
            low = (low - 0.01).clamp(min=0)
            rows.append(torch.cat([p, y[:, None], tmvY(Y, vel), wz[:, None], -R[:, 2, :], q, qd, pts.flatten(1), low, u], 1))
            self.names.append(name), self.start.append(n0), self.len.append(T)
            end.append(torch.full((T,), n0 + T - 1, device=dev, dtype=torch.long))
            n0 += T
        self.T, self.end = torch.cat(rows), torch.cat(end)
        self.n = n0
        self.split = (3, 1, 3, 1, 3, len(ALL), NJ, 21, 2, 4)

    def __call__(self, k, ahead=0):
        i = torch.minimum(k.long() + ahead, self.end[k.long()])
        r = self.T[i].split(self.split, -1)
        return dict(pos=r[0], yaw=r[1][:, 0], vel=r[2], wz=r[3][:, 0], g=r[4], q=r[5], qd=r[6], pts=r[7], low=r[8], quat=r[9])


def tmvY(Y, v):
    return torch.einsum("nji,nj->ni", Y, v)


W = dict(alive=0.6, arms=1.4, trunk=0.7, legs=0.5, hands=1.8, tall=0.7, lean=0.9, face=0.8, place=0.9, pace=0.6, feet=0.9, speed=0.5,
         rate=-0.10, acc=-2e-7, tau=-4e-7, limits=-1.0, slip=-0.15, fall=-150.0, fly=2.5)
K, OX, OY, OYAW = range(4)


class DanceTask:
    name, naux, push, finish = "dance", 4, 0.35, 0.0

    def __init__(self, moves, marks=None, share=0.55, extra_scene=None):
        """moves: [(name, M)], the first `len(shows)` of them the show"""
        self.moves, self.marks, self.share, self.extra_scene = moves, marks or [], share, extra_scene or {}
        self.whole = None                 # an exam: the row of the table each robot starts from; it goes on to the end of that move
        self.rungs, self.rung = None, 0   # a ladder: the rung each move belongs to; the next one opens when this one is mastered
        self.spot = None                  # an exam: where on the floor each robot begins and which way it faces (x, y, yaw)

    def scene(self):
        return dict(self.extra_scene)

    def attach(self, w):
        self.w, self.body, self.dev = w, w.body, w.dev
        dev = self.dev
        self.ref = Reference(self.moves, w.body, dev)
        R = self.ref
        self.nobs = 3 + 3 + 3 + 18 + NJ + NJ + 1 + len(FWD) * (18 + 3 + 2 + 3 + 3) + 18 + 2 * 2 + NJ + 2
        self.ncrit = self.nobs + 14 + 3
        self.nwm = 3 + 3 + 3 + 18 + 3 * NJ + 1 + 14 + 3 * NJ + 1
        # where a learner may start: the show as often as `share`, the clips the rest of the time
        p = torch.zeros(R.n, device=dev)
        for (name, m), a, T in zip(self.moves, R.start, R.len):
            p[a:a + max(1, T - 60)] = 1.0 if name.startswith("show") else 0.0
        sh = p.sum().clamp(min=1)
        o = torch.zeros(R.n, device=dev)
        for (name, m), a, T in zip(self.moves, R.start, R.len):
            if not name.startswith("show"):
                o[a:a + max(1, T - 60)] = 6.0 if name.startswith("leap") else 1.0          # (short and hard: it counts for more)
        s = self.share if float(o.sum()) > 0 and float(p.sum()) > 0 else (1.0 if float(p.sum()) > 0 else 0.0)
        self.p = s * p / sh + (1 - s) * o / o.sum().clamp(min=1)
        self.climb(self.rung)
        n = lambda k, v: torch.full((k,), v, device=dev)   # noqa: E731
        self.nz = torch.cat([n(3, 0.08), n(3, 0.05), n(3, 0.03), n(18, 0.01), n(NJ, 0.05), n(NJ, 0.0), n(1, 0.01), n(len(FWD) * 29, 0.0), n(18, 0.01), n(4, 0.0), n(NJ, 0.04), n(2, 0.1)])
        t = lambda f: torch.tensor([i for i, j in enumerate(JOINTS) if f(j)], device=dev)   # noqa: E731
        self.i_arm, self.i_leg = t(lambda j: "shoulder" in j or "elbow" in j), t(lambda j: "hip" in j or "knee" in j)
        self.err = {k: torch.zeros(w.n, device=dev) for k in ("arm", "hand", "place")}

    def climb(self, k):
        """open rung k: more than half of the starts on it, the rest on what it knows already"""
        if self.rungs is None:
            return
        self.rung, R = k, self.ref
        a, b = torch.zeros(R.n, device=self.dev), torch.zeros(R.n, device=self.dev)
        for g, i, T, name in zip(self.rungs, R.start, R.len, R.names):          # (a jump is short: it counts for more)
            (a if g == k else b)[i:i + max(1, T - 60)] = (12.0 if name.startswith("jump") else 1.0) if g <= k else 0.0
        self.top = round(max(float(R.T[i:i + T, 4].abs().max()) for g, i, T in zip(self.rungs, R.start, R.len) if g == k), 1)
        self.p = (0.6 * a / a.sum() + 0.4 * b / b.sum()) if float(b.sum()) > 0 else a / a.sum()

    def place(self, w, idx, t):
        k, dev, R = idx.numel(), self.dev, self.ref
        if self.whole is not None:
            row = self.whole[idx]
        else:
            row = torch.multinomial(self.p, k, replacement=True)
        r = R(row.float())
        yaw0 = 2 * math.pi * torch.rand(k, device=dev)
        sx, sy = torch.zeros(k, device=dev), torch.zeros(k, device=dev)
        if self.spot is not None:
            sx, sy, yaw0 = self.spot[idx].unbind(-1)
        n = 0.0 if self.whole is not None else 1.0
        # the origin of its floor, so that the reference starts under the robot at (0, 0)
        c, s = torch.cos(yaw0), torch.sin(yaw0)
        ox, oy = sx - (c * r["pos"][:, 0] - s * r["pos"][:, 1]), sy - (s * r["pos"][:, 0] + c * r["pos"][:, 1])
        aux = torch.stack([row.float(), ox, oy, yaw0], -1)
        q = torch.zeros(k, 7 + len(ALL), device=dev)
        no = ~t[:, None] * n
        q[:, :2] = torch.stack([sx, sy], -1) + 0.03 * (2 * torch.rand(k, 2, device=dev) - 1) * no
        q[:, 3:7] = qmul(qyaw(yaw0), r["quat"])
        q[:, 7:] = r["q"]
        q[:, 7 + self.body.nw] += 0.05 * (2 * torch.rand(k, 18, device=dev) - 1) * no
        q[:, 7 + WH[0]] = q[:, 7 + WH[1]] = 0.0
        # stand on the wheels, whatever the reference's height
        Rm = rotmat(q[:, 3:7])
        z = torch.zeros(k, 3, device=dev)
        _, rim, _, _ = self.body.wheels(S(z, q[:, 3:7], z, z, q[:, 7:7 + NJ], q[:, 7:7 + NJ] * 0), Rm)
        air = r["low"].amin(-1)                                    # or in the air, if the move is
        q[:, 2] = -rim[:, :, 3, 2].amin(1) + 0.003 + air
        qv = torch.zeros(k, 6 + len(ALL), device=dev)
        v = r["vel"]
        yw = yaw0 + r["yaw"]
        qv[:, 0], qv[:, 1] = torch.cos(yw) * v[:, 0] - torch.sin(yw) * v[:, 1], torch.sin(yw) * v[:, 0] + torch.cos(yw) * v[:, 1]
        qv[:, 2] = v[:, 2] * (air > 0.01)
        qv[:, 5] = r["wz"]
        qv[:, 6:6 + NJ] = r["qd"].clamp(-15, 15)
        return q, qv, aux

    def limit(self, aux, t):
        left = self.ref.end[aux[:, K].long()] - aux[:, K].long()
        return left if self.whole is not None else torch.minimum(left, torch.full_like(left, 1000))

    def extra(self, aux, n):
        return self.ref(aux[:, K], 1)["q"][:, NJ:]

    def before(self, w):
        pass

    def advance(self, aux):
        k = torch.minimum(aux[:, :1] + 1, self.ref.end[aux[:, 0].long()].float()[:, None])
        return torch.cat([k, aux[:, 1:]], -1)

    def world(self, aux, r):
        """the reference's place and heading on this robot's floor"""
        c, s = torch.cos(aux[:, OYAW]), torch.sin(aux[:, OYAW])
        p = r["pos"]
        return torch.stack([aux[:, OX] + c * p[:, 0] - s * p[:, 1], aux[:, OY] + s * p[:, 0] + c * p[:, 1], p[:, 2]], -1), aux[:, OYAW] + r["yaw"]

    # ── what it senses ──
    def ground(self, s):
        R = rotmat(s.quat)
        c, rim, ax, fw = self.body.wheels(s, R)
        clear = rim[..., 2]
        cy, sy = R[:, 0, 0], R[:, 1, 0]
        n = torch.sqrt(cy * cy + sy * sy + 1e-6)
        return dict(R=R, mid=c, ax=ax, fw=fw, clear=clear, low=clear.amin(-1), under=s.pos[:, 2] - self.body.stand, c=cy / n, sn=sy / n, g=-R[:, 2, :], up=R[:, 2, 2])

    def look(self, s, aux):
        L = self.ground(s)
        L["r"] = self.ref(aux[:, K])
        return L

    def command(self, s, L, aux):
        return aux[:, :1] * 0

    def rel(self, L, x):
        """a horizontal vector, seen facing the robot's way"""
        return torch.stack([L["c"] * x[:, 0] + L["sn"] * x[:, 1], -L["sn"] * x[:, 0] + L["c"] * x[:, 1]], -1)

    def obs(self, s, L, cmd, ap, aux):
        nw = self.body.nw
        out = [s.vb, s.wb * 0.25, L["g"], (s.q - self.body.default)[:, nw], s.jv * 0.05, ap, L["under"][:, None] * 3]
        yaw = torch.atan2(L["sn"], L["c"])
        lows, first = [], None
        for a in FWD:
            r = self.ref(aux[:, K], a)
            p, y = self.world(aux, r)
            d = y - yaw
            rv = r["vel"]
            v = torch.stack([torch.cos(d) * rv[:, 0] - torch.sin(d) * rv[:, 1], torch.sin(d) * rv[:, 0] + torch.cos(d) * rv[:, 1]], -1)
            e = self.rel(L, (p - s.pos)[:, :2]).clamp(-1.0, 1.0)
            out += [(r["q"][:, :NJ] - self.body.default)[:, nw], e * 2, (p[:, 2:3] - self.body.stand) * 3, torch.sin(d)[:, None], torch.cos(d)[:, None], v, r["wz"][:, None] * 0.25, r["g"]]
            if a != FWD[1]:
                lows.append(r["low"] * 5)
            if first is None:
                first = (r["q"][:, :NJ] - s.q)[:, nw]
        # its own senses again: torque sensors in the motors, load on the wheels
        return torch.cat(out + [first] + lows + [self.body.torque(s, ap) / self.body.peak0, torch.sigmoid((0.008 - L["low"]) / 0.003)], -1)

    def noise(self, o):
        return o + (2 * torch.rand_like(o) - 1) * self.nz

    def critic(self, o, s, L, aux):
        return torch.cat([o, L["clear"].flatten(1).clamp(-0.1, 0.4) * 3, L["r"]["g"] - L["g"]], -1)

    def wm_in(self, s, L, a, ap, ctx):
        return torch.cat([L["g"], s.vb, s.wb * 0.25, (s.q - self.body.default)[:, self.body.nw], s.jv * 0.05, a, ap, L["under"][:, None], (L["clear"].flatten(1) * 10).clamp(-1.0, 1.5), ctx], -1)

    # ── what it is paid ──
    def off(self, s, L, aux):
        r = L["r"]
        p, y = self.world(aux, r)
        return r, p, y, torch.sqrt(((p - s.pos)[:, :2] ** 2).sum(-1) + 1e-6), ((r["g"] - L["g"]) ** 2).sum(-1)

    def fallen(self, s, L, aux):
        r, p, y, d, tilt = self.off(s, L, aux)
        return (s.pos[:, 2] < 0.42) | (tilt > 0.6) | (d > 1.0) | (self.missed(s, r, p) > 0)

    def missed(self, s, r, p):
        """a jump that stays on the ground is a failure too: more than 0 when the body is far below where the jump should have it"""
        return torch.where(r["low"].amin(-1) > 0.12, p[:, 2] - s.pos[:, 2] - 0.17, torch.full_like(p[:, 2], -1.0))

    def fall_soft(self, s, L, aux):
        r, p, y, d, tilt = self.off(s, L, aux)
        a, b, c = torch.sigmoid((0.42 - s.pos[:, 2]) / 0.03), torch.sigmoid((tilt - 0.6) / 0.06), torch.sigmoid((d - 1.0) / 0.04)
        return 1 - (1 - a) * (1 - b) * (1 - c) * (1 - torch.sigmoid(self.missed(s, r, p) / 0.015))

    def reward(self, s0, L0, s, L, a, ap, cmd, aux, fall, parts=False):
        B = self.body
        r, p, y, d, tilt = self.off(s, L, aux)
        q = r["q"][:, :NJ]
        e2 = (s.q - q) ** 2
        yaw = torch.atan2(L["sn"], L["c"])
        # hands, elbows, head and wheels, seen from the pelvis facing its way
        c, sn = L["c"], L["sn"]
        u = B.upper(s.q)
        w = torch.einsum("nij,nfj->nfi", L["R"], torch.cat([u["hand"], u["elbow"], u["head"][:, None]], 1))
        w = torch.cat([w, L["mid"] - s.pos[:, None]], 1)
        w = torch.stack([c[:, None] * w[..., 0] + sn[:, None] * w[..., 1], -sn[:, None] * w[..., 0] + c[:, None] * w[..., 1], w[..., 2]], -1)
        D = ((w - r["pts"].view(-1, 7, 3)) ** 2).sum(-1)
        v = self.rel(L, mv(L["R"], s.vb)[:, :2])
        dy = y - yaw
        rv = r["vel"]
        vr = torch.stack([torch.cos(dy) * rv[:, 0] - torch.sin(dy) * rv[:, 1], torch.sin(dy) * rv[:, 0] + torch.cos(dy) * rv[:, 1]], -1)
        low, want = L["low"], r["low"]
        vc = (L["mid"] - L0["mid"]) / DT
        on = torch.sigmoid((0.010 - low) / 0.004)
        side = (vc * L["ax"]).sum(-1)
        dv = ((s.jv - r["qd"]) ** 2)[:, self.i_arm].mean(-1)
        tau = B.torque(s, a)
        up = (want.amin(-1) > 0.03).float()
        T = dict(fly=up * torch.exp(-(p[:, 2] - s.pos[:, 2]) ** 2 / 0.02), alive=torch.ones_like(d), arms=torch.exp(-e2[:, self.i_arm].mean(-1) / 0.08), trunk=torch.exp(-e2[:, :2].mean(-1) / 0.04), legs=torch.exp(-e2[:, self.i_leg].mean(-1) / 0.06),
                 hands=torch.exp(-(D[:, :2].mean(-1) + 0.5 * D[:, 2:4].mean(-1) + 0.5 * D[:, 4]) / 0.03), tall=torch.exp(-(p[:, 2] - s.pos[:, 2]) ** 2 / 0.004), lean=torch.exp(-tilt / 0.04),
                 face=torch.exp(-(1 - torch.cos(dy)) / 0.06), place=torch.exp(-d ** 2 / 0.06), pace=torch.exp(-((v - vr) ** 2).sum(-1) / 0.15), feet=torch.exp(-((low - want) ** 2).sum(-1) / 0.001 - D[:, 5:].mean(-1) / 0.04),
                 speed=torch.exp(-dv / 4.0), rate=((a - ap) ** 2).sum(-1), acc=(((s.jv - s0.jv) / DT) ** 2).sum(-1), tau=(tau ** 2).sum(-1), limits=(F.relu(B.slo - s.q) + F.relu(s.q - B.shi)).sum(-1),
                 slip=(torch.sqrt(side ** 2 + 1e-4) * on).sum(-1), fall=fall)
        out = DT * sum(W[k] * T[k] for k in T)
        if not parts:
            return out
        self.err = {"arm": torch.rad2deg(e2[:, self.i_arm].mean(-1).sqrt()), "hand": 100 * D[:, :2].mean(-1).sqrt(), "place": 100 * d}
        return out, T

    def there(self, w):
        return self.w.aux[:, K].long() >= self.ref.end[self.w.aux[:, K].long()]

    def ghost(self, i):
        """where robot i should be now, as a frame for a picture"""
        aux = self.w.aux[i:i + 1]
        r = self.ref(aux[:, K])
        p, _ = self.world(aux, r)
        u = qmul(qyaw(aux[:, OYAW]), r["quat"])
        return [round(x, 3) for x in torch.cat([p, u, r["q"]], -1)[0].cpu().tolist()]

    def announce(self):
        return {"dance": {"marks": self.marks, "moves": [[n, round(t * DT, 1)] for n, t in zip(self.ref.names, self.ref.len)]}}

    def name_at(self, row):
        i = max(j for j, a in enumerate(self.ref.start) if a <= row)
        return self.ref.names[i], (row - self.ref.start[i]) * DT

    def clip_info(self, w, i):
        n, t = self.name_at(int(w.aux[i, K]))
        return {"world": "stage", "move": n, "at": round(t, 2)}

    def board(self, w):
        return Board(w)


class Board:
    """what the test robots do: 20 seconds from anywhere in the moves, always with the policy of the moment"""

    def __init__(self, w):
        self.tests, self.sum, self.k = collections.deque(maxlen=max(256, w.nt)), collections.defaultdict(float), 0

    def step(self, w, rew, done, T):
        nt = w.nt
        for k in ("arm", "hand", "place"):
            self.sum[k] = self.sum[k] + w.task.err[k][:nt].mean()
        self.sum["rew"] = self.sum["rew"] + rew[nt:].mean()
        self.k += 1
        i = done[:nt].nonzero().flatten()
        for ok, st in zip((w.there[i] | (w.steps[i] >= w.limit[i])).tolist(), w.steps[i].tolist()):
            self.tests.append((ok, st))

    def row(self, w):
        g = {a: float(b) / max(1, self.k) for a, b in self.sum.items()}
        self.sum, self.k = collections.defaultdict(float), 0
        t = list(self.tests)
        fin = 100 * sum(1 for x in t if x[0]) / max(1, len(t))
        r = {"finish_pct": round(fin, 1), "tests": len(t), "reward": round(g.get("rew", 0) / DT, 3), "joint_deg": round(g.get("arm", 0), 1), "hand_cm": round(g.get("hand", 0), 1), "place_cm": round(g.get("place", 0), 1)}
        T, key = w.task, (round(fin - 1.5 * r["hand_cm"], 2),)
        if T.rungs is not None:
            r["speed_ms"], key = T.top, (T.rung,) + key
            if len(t) >= 64 and fin >= 92 and r["place_cm"] < 14 and T.rung + 1 < len(LADDER):
                T.climb(T.rung + 1)
                self.tests.clear()
        return r, (key if len(t) >= 64 else None)

    def words(self, r):
        if "speed_ms" in r:
            return "Tracks at up to %.1f m/s · %.0f%% stay up · hands within %.0f cm" % (r["speed_ms"], r["finish_pct"], r["hand_cm"])
        return "%.0f%% keep dancing · hands within %.0f cm" % (r["finish_pct"], r["hand_cm"])


def library(files, body, before=None, after=None):
    """(moves for training, the show, its marks)"""
    L = unpack(files)
    seq, marks = show(L, body.default_all.cpu(), body.stand, body, before, after)
    return L, seq, marks


def button_place(seq, beat=0):
    """where the red button stands in the show: under the palm of the robot as it is asked to press (x, y, z), and the beats (of the music) of the button and of midnight.
    beat=0: the player whose button starts the music"""
    i = int((LEAD + beat) * BEAT * 50)
    a = float(yaw_of(seq.u[i:i + 1])[0])
    c, s = math.cos(a), math.sin(a)
    BUTTON = WALL if beat == PUSHB else globals()["BUTTON"]
    x, y, z = [float(v) for v in seq.p[i]]
    return {"x": round(x + c * BUTTON[0] - s * BUTTON[1], 3), "y": round(y + s * BUTTON[0] + c * BUTTON[1], 3), "z": round(z + BUTTON[2], 3), "yaw": round(a, 3), "beat": beat, "midnight": MIDB, "lead": round(LEAD * BEAT, 3)}


def mixes(L, home, z, k=4, beats=96, seed=5):
    """other shows, drawn at random: so that any play list can be danced, not only the one of the night"""
    import random
    r, out = random.Random(seed), []
    names = [n + e for n in L for e in ("", "-mirror")] + ["ride", "skate", "spin", "carve", "carve"]
    for i in range(k):
        seq, _ = chain(playlist(L, home, z, ", ".join("%s:%d" % (n, r.choice((8, 8, 12))) for n in r.sample(names, 14)), beats))
        out.append(("mix-%d" % (i + 1), seq))
    return out


def task(files, only=None, before=None, after=None, plan=None):
    """plan: a play list to dance instead of the show"""
    import atlas_body as A
    m, home = A.build(files)
    B = A.Body(m, home, torch.device("cpu"))
    h, z = B.default_all, B.stand
    if plan:
        L = unpack(files)
        seq, marks = chain([("Ready", hold(h, 2 * BEAT + OVER, z), 0, 2)] + playlist(L, h, z, plan))
        return DanceTask([("show", seq)], marks)
    L, seq, marks = library(files, B, before, after)
    moves = [("show", seq), ("show-mirror", mirror(seq))]
    clips = [(n, c) for n, c in L.items() if only is None or n in only]
    moves += [("skate", skate(h, z, 16, speed=1.3)), ("skate-turn", skate(h, z, 16, speed=0.9, turn=0.7)), ("skate-slow", skate(h, z, 12, speed=0.4))]
    moves += [("race-%d" % i, race(h, z, i, top=(3.2, 4.0, 4.7, 5.4)[i - 1], grip=(4.2, 5.0, 5.8, 6.3)[i - 1])) for i in range(1, 5)]          # (it keeps on skating while it learns to dance)
    moves += [("carve", carve(h, z, [(1.0, 0.0, 0.0, (0, 0, 0))] + [(2.0, 1.8, 1.1 if i % 2 else -1.1, (0, 0, 0)) for i in range(6)] + [(1.5, 0.0, 0.0, (0, 0, 0))]))]
    for i, (hh, sp) in enumerate(JUMPS):          # jumps, from a hop to a whole turn in the air
        moves += [("leap-%d" % i, leap(h, z, hh, 2 * math.pi * sp)), ("leap-%d-mirror" % i, mirror(leap(h, z, hh, 2 * math.pi * sp)))]
    moves += clips + [(n + "-mirror", mirror(c)) for n, c in clips] + mixes(L, h, z)
    return DanceTask(moves, marks)


JUMPS = [(0.06, 0.0), (0.12, 0.0), (0.14, 0.25), (0.18, 0.5), (0.21, 0.75), (0.24, 1.0), (0.26, 1.0)]          # height (m), turns in the air: a little more on every rung
LADDER = [(2.2, 3.4), (2.7, 3.4), (3.2, 4.2), (3.7, 4.8), (4.2, 5.3), (4.7, 5.8), (5.4, 6.3)]          # the skating school: top speed (m/s), sideways pull in the curves (m/s2)


def school(files, rung=0):
    """the skating school: fast tracks with curves, before any dance. Here it learns to be at ease on its wheels: to lean, to push off, to glide"""
    import atlas_body as A
    m, home = A.build(files)
    B = A.Body(m, home, torch.device("cpu"))
    h, z = B.default_all, B.stand
    moves, level = [], []
    for k, (top, grip) in enumerate(LADDER):                      # every rung: faster, and with sharper curves
        moves += [("track at %.1f m/s, %d" % (top, i), race(h, z, 100 + 10 * k + i, top=top, grip=grip)) for i in range(8)]
        level += [k] * 8
        j = leap(h, z, JUMPS[k][0], 2 * math.pi * JUMPS[k][1])
        moves += [("jump %d" % k, j), ("jump %d, mirrored" % k, mirror(j))]
        level += [k] * 2
    moves += [("strokes", skate(h, z, 16, speed=1.3)), ("strokes, slow", skate(h, z, 12, speed=0.5)), ("strokes in a curve", skate(h, z, 16, speed=1.1, turn=0.6))]
    for way in ("circle", "eight"):
        v, w = path(way, 500)
        moves += [("skating a " + way, race_skate(h, z, v, w)), ("skating a %s, mirrored" % way, race_skate(h, z, v, -w))]
    moves += [("stand", hold(h, 6.0, z))]
    T = DanceTask(moves)
    T.rung = rung
    T.school, T.rungs = True, level + [2 if n.startswith("skating a") else 0 for n, _ in moves[len(level):]]
    return T
