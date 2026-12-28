"""Atlas NY27 · the basics: stand, roll, walk, and cross the obstacle course the G1 learned on.

Atlas has wheels for feet. Where the ground is smooth it rolls; where a step is too tall for a wheel of 12 cm to climb, it
lifts its legs and steps. Its wheels go on turning while it steps, so it can also do both at once and skate: stepping while
it rolls at up to 1.6 m/s.

It knows the ground only through its sensors, the ones such robots carry:
    head         depth camera and lidar: a map of the ground around its wheels (45 places, 0.3 m behind to 1.1 m ahead), which sits
                 up to a few centimetres beside the truth, drifts, and is noisy. The step it sees in that map (a rise or drop of
                 more than 6.5 cm close ahead or under it) is what makes it lift its legs; nobody tells it where the obstacles are
    pelvis       inertial unit: how fast it turns and which way is down; with the wheels' odometry, how fast it goes
    joints       encoders (angles, speeds) and torque sensors in all 20 motors it commands
    wheels       load: which wheel is on the ground
How to roll, step, skate and cross is learned."""
import collections
import math

import torch
import torch.nn.functional as F

from atlas_body import ALL, DT, HOME, NJ, NW, JOINTS, rotmat, mv, qyaw

PROPS = [("Speed bump", "speed-bump", 1.8), ("Rough tiles", "rough-tiles-patch", 3.6), ("Ramp bridge", "ramp-bridge-up-flat-down", 7.3),
         ("Hurdle 10 cm", "hurdle-10-cm", 10.5), ("Stairs up and down", "stairs-bridge-up-over-down", 13.2), ("Kerb 15 cm", "kerb-15-cm", 16.6),
         ("Stepping stones", "stepping-stones-6", 19.0), ("Step pyramid", "stairs-pyramid-up-down", 23.0)]
NEW = [("Doorway", "doorway-threshold", 2.0), ("Euro pallet", "pallet-euro", 4.0), ("Step pyramid", "stairs-pyramid-up-down", 7.2), ("Wave ramp", "ramp-wave", 11.8),
       ("Speed bump", "speed-bump", 15.0), ("Stepping stones", "stepping-stones-6", 17.8), ("Stairs up and down", "stairs-bridge-up-over-down", 22.2), ("Platform 25 cm", "platform-low-2x2", 26.2)]
FINISH, NEW_FINISH = 25.0, 27.6
SWING = 0.20                               # the full height of a step: the tallest riser of the track is 15 cm
STRIDE = 0.65                              # up to this speed (m/s) a step is a stride: the leg swings ahead while the wheel that carries stays put, as a foot. Faster than that, it rolls as well: it skates
LEGS = ((10, 13), (15, 18))                 # hip pitch and knee, left and right
W = dict(copy=1.6, lin=1.5, ang=0.75, alive=0.5, gait=2.0, wxy=-0.05, rate=-0.015, acc=-6e-8, tau=-5e-7, slip=-0.25, legs=-0.25, limits=-1.0,
         hips=-0.3, arms=-0.2, waist=-0.3, tilt=-1.5, fall=-200.0)


class Course:
    """the height map of a track, where a robot can start on it, and where it has to step"""
    X0, X1, Y0, Y1, RES = -9.0, 31.0, -1.6, 1.6, 0.02

    def __init__(self, m, props, finish, dev):
        import mujoco
        import numpy as np
        d = mujoco.MjData(m)
        mujoco.mj_kinematics(m, d)
        self.finish = finish
        nx, ny = int(round((self.X1 - self.X0) / self.RES)) + 1, int(round((self.Y1 - self.Y0) / self.RES)) + 1
        xs, ys = self.X0 + self.RES * np.arange(nx), self.Y0 + self.RES * np.arange(ny)
        H = np.zeros((ny, nx), dtype=np.float32)
        gx, gy = np.meshgrid(xs, ys)
        for g in range(m.ngeom):
            b = int(m.geom_bodyid[g])
            if not (m.body(b).name or "").startswith("prop_"):
                continue
            p, R, s = d.geom_xpos[g], d.geom_xmat[g].reshape(3, 3), m.geom_size[g]
            o = np.stack([gx - p[0], gy - p[1], np.full_like(gx, 3.0 - p[2])], -1) @ R
            v = np.array([0.0, 0.0, -1.0]) @ R
            if int(m.geom_type[g]) == int(mujoco.mjtGeom.mjGEOM_BOX):
                iv = 1.0 / np.where(np.abs(v) < 1e-9, 1e-9, v)
                a, c = (-s - o) * iv, (s - o) * iv
                t0, t1 = np.minimum(a, c).max(-1), np.maximum(a, c).min(-1)
                t = np.where((t1 >= np.maximum(t0, 0)) & (3.0 - t1 < 1.5), t0, np.inf)          # (what hangs overhead is no ground)
            else:
                A = v[0] ** 2 + v[1] ** 2
                B, C = o[..., 0] * v[0] + o[..., 1] * v[1], o[..., 0] ** 2 + o[..., 1] ** 2 - s[0] ** 2
                disc = B * B - A * C
                t = np.where(disc >= 0, (-B - np.sqrt(np.maximum(disc, 0))) / max(A, 1e-9), np.inf)
                t = np.where(np.abs(o[..., 2] + v[2] * t) <= s[1], t, np.inf)
            H = np.maximum(H, np.where(np.isfinite(t), 3.0 - t, 0.0))
        self.H = torch.tensor(H, device=dev, dtype=torch.float32)
        self.flat, self.nx, self.ny = self.H.reshape(-1), nx, ny
        y = torch.arange(ny, device=dev) * self.RES + self.Y0
        x = torch.arange(nx, device=dev) * self.RES + self.X0
        k = int(round(0.24 / self.RES))
        T = self.H[None, None]
        lvl = (F.max_pool2d(T, 2 * k + 1, 1, k) + F.max_pool2d(-T, 2 * k + 1, 1, k))[0, 0] < 0.012
        self.starts = x[lvl[y.abs() <= 0.15].all(0) & (x > -4.0) & (x < finish - 1.0)]
        # and in the middle of a climb: on the treads of the stairs, one step up or down on either side
        k = int(round(0.10 / self.RES))
        lvl = (F.max_pool2d(T, 2 * k + 1, 1, k) + F.max_pool2d(-T, 2 * k + 1, 1, k))[0, 0] < 0.012
        t = x[lvl[y.abs() <= 0.25].all(0) & (self.H[ny // 2] > 0.06) & (x > 8.0) & (x < finish - 1.0)]
        self.treads = t[~torch.isin(t, self.starts)]
        # where it has to step: a rise or drop of more than 6.5 cm within 4 cm, close ahead or still under the wheels
        lane = self.H[y.abs() <= 0.35]
        jump = torch.zeros(nx, device=dev, dtype=torch.bool)
        jump[2:] = ((lane[:, 2:] - lane[:, :-2]).abs() > 0.065).any(0)
        a, b = int(round(0.55 / self.RES)), int(round(0.35 / self.RES))
        self.steps = F.max_pool1d(F.pad(jump.float()[None, None], (b, a)), a + b + 1, 1)[0, 0]
        self.props = []
        for i, (t, name, px) in enumerate(props):
            b = m.body("prop_%d" % i).id
            lo, hi = 1e9, -1e9
            for g in range(m.ngeom):
                if int(m.geom_bodyid[g]) == b:
                    c, h = m.geom_aabb[g][:3], m.geom_aabb[g][3:]
                    R = d.geom_xmat[g].reshape(3, 3)
                    cx, ex = (d.geom_xpos[g] + R @ c)[0], (np.abs(R) @ h)[0]
                    lo, hi = min(lo, cx - ex), max(hi, cx + ex)
            self.props.append({"title": t, "name": name, "x": px, "from": round(float(lo), 2), "to": round(float(hi), 2)})

    def h(self, x, y):
        u = ((x - self.X0) / self.RES).clamp(0, self.nx - 1.001)
        v = ((y - self.Y0) / self.RES).clamp(0, self.ny - 1.001)
        i, j = u.detach().long(), v.detach().long()
        fu, fv = u - i, v - j
        k, f = j * self.nx + i, self.flat
        a, b, c, d = f[k], f[k + 1], f[k + self.nx], f[k + self.nx + 1]
        return (a * (1 - fu) + b * fu) * (1 - fv) + (c * (1 - fu) + d * fu) * fv

    def step_here(self, x):
        return self.steps[((x.detach() - self.X0) / self.RES).clamp(0, self.nx - 1).long()]


ROLL, STEP, WALK, PH, DPH, EX, EY, EZ, EA = range(9)           # aux: speed on smooth ground, speed over steps, how high it steps even on smooth ground (0 to 1, a share of SWING), gait clock, its pace; how far its map is off (m, m, m, rad)
OFF = (0.03, 0.025, 0.015, 0.03)            # the usual size of these errors
SLOW = 0.996                                # how slowly they drift, per control step


class CourseTask:
    name, naux, push, tall = "course", 9, 0.7, 0.065

    def __init__(self, new=False, extra_scene=None):
        self.props_, self.finish = (NEW, NEW_FINISH) if new else (PROPS, FINISH)
        self.extra_scene = extra_scene or {}
        self.before_ = 0           # rounds it had already learned when this training began
        self.grown = 1.0           # how high the steps are asked now, as a share of the full height: training begins with low ones (see grow)
        self.exam = None           # an exam: {roll, step, walk, x}: every robot starts from the line and gets this command

    def scene(self):
        return dict(props=self.props_, **self.extra_scene)

    def grow(self, rounds):
        """lifting a leg is easier to discover low: steps of 14 cm at first, of the full 20 cm from round 5000 on"""
        self.grown = 0.70 + 0.30 * min(1.0, max(0.0, (rounds + self.before_ - 2000) / 3000))

    def attach(self, w):
        self.w, self.body, self.dev = w, w.body, w.dev
        dev = self.dev
        self.course = Course(w.m, self.props_, self.finish, dev)
        t = lambda x: torch.tensor(x, device=dev, dtype=torch.float32)   # noqa: E731
        gx, gy = torch.meshgrid(t([-0.25, -0.1, 0.05, 0.2, 0.35, 0.5, 0.65, 0.85, 1.05]), t([-0.3, -0.15, 0.0, 0.15, 0.3]), indexing="ij")
        self.gx, self.gy = gx.reshape(-1) + 0.05, gy.reshape(-1)
        fx, fy = torch.meshgrid(t([-0.36 + 0.04 * i for i in range(24)]), t([-0.3, -0.15, 0.0, 0.15, 0.3]), indexing="ij")          # the map read closely, for steps
        self.fx, self.fy = fx.reshape(-1), fy.reshape(-1)
        self.offs = t(OFF)
        self.nobs = 3 + 3 + 3 + 3 + 18 + NJ + NJ + 4 + 45 + NJ + 2
        self.ncrit = self.nobs + 3 + 14
        self.nwm = 3 + 3 + 3 + 18 + NJ + NJ + NJ + 1 + 14 + 45 + (3 * NJ + 1)
        self.wd = torch.zeros(NJ, device=dev)
        for i, j in enumerate(JOINTS):
            self.wd[i] = W["arms"] if "shoulder" in j or "elbow" in j else W["waist"] if "waist" in j else W["hips"] if "hip_roll" in j or "hip_yaw" in j else 0.0
        self.legp = t([1.0 if j[2:] in ("hip_pitch", "knee") else 0.0 for j in JOINTS])
        n = lambda k, v: torch.full((k,), v, device=dev)   # noqa: E731
        self.nz = torch.cat([n(3, 0.1), n(3, 0.05), n(3, 0.03), n(3, 0.0), n(18, 0.01), n(NJ, 0.05), n(NJ, 0.0), n(4, 0.0), n(45, 0.02), n(NJ, 0.04), n(2, 0.1)])
        self.rest = w.body.default_all[NJ:].expand(w.n, -1)
        self.x0 = torch.zeros(w.n, device=dev)
        self.far = torch.zeros(w.n, device=dev)

    # ── starting ──
    def place(self, w, idx, t):
        k, dev = idx.numel(), self.dev
        U = lambda a, b: a + (b - a) * torch.rand(k, device=dev)   # noqa: E731
        c = self.course
        if self.exam:
            t = torch.ones_like(t)
        P = torch.rand(k, device=dev)
        x = torch.where(P < 0.35, U(-7.5, 0.2), c.starts[torch.randint(0, len(c.starts), (k,), device=dev)])
        if len(c.treads):
            x = torch.where((P > 0.35) & (P < 0.55), c.treads[torch.randint(0, len(c.treads), (k,), device=dev)], x)
        x = torch.where(t, U(-0.3, 0.0), x)
        y, yaw = torch.where(t, U(-0.05, 0.05), U(-0.15, 0.15)), torch.where(t, U(-0.05, 0.05), U(-0.3, 0.3))
        kind = torch.rand(k, device=dev)
        roll, step = U(0.4, 1.6), U(0.35, 0.80)
        walk = ((kind < 0.45) & ~t).float() * U(0.2, 1.0)          # from small lifts, easy to find, to the full height that the obstacles ask for
        roll = torch.where(walk > 0, U(0.1, 1.6), roll)          # stepping slowly, up to skating
        still = (kind > 0.88) & ~t
        back = (kind > 0.80) & (kind <= 0.88) & ~t & (x < -2.0)
        roll = torch.where(still, torch.zeros_like(roll), torch.where(back, U(-0.8, -0.3), roll))
        step = torch.where(still, torch.zeros_like(step), step)
        roll, step = torch.where(t, torch.full_like(roll, 1.2), roll), torch.where(t, torch.full_like(step, 0.6), step)
        ph = math.pi * (torch.rand(k, device=dev) < 0.5).float()
        aux = torch.stack([roll, step, walk, ph, 2 * math.pi * DT * torch.where(t, torch.full_like(x, 1.3), U(1.15, 1.45))] + list((torch.randn(k, 4, device=dev) * self.offs).unbind(-1)), -1)
        if self.exam:
            x = x + self.exam.get("x", 0.0)
            for i, n in ((ROLL, "roll"), (STEP, "step"), (WALK, "walk")):
                aux[:, i] = self.exam[n]
        q = torch.zeros(k, 7 + len(ALL), device=dev)
        q[:, 0], q[:, 1] = x, y
        q[:, 2] = self.body.stand + 0.005 + c.h(x, y)
        q[:, 3:7] = qyaw(yaw)
        q[:, 7:] = self.body.default_all
        jn = 0.08 * (2 * torch.rand(k, len(NW), device=dev) - 1) * (~t)[:, None]
        q[:, 7 + self.body.nw] += jn
        qv = torch.zeros(k, 6 + len(ALL), device=dev)
        m = c.step_here(x)
        go = torch.where(m > 0.5, step, roll) * torch.rand(k, device=dev) * (torch.rand(k, device=dev) < 0.5) * (~t)
        qv[:, 0], qv[:, 1] = go * torch.cos(yaw), go * torch.sin(yaw)
        qv[:, 6 + JOINTS.index("l_wheel")] = qv[:, 6 + JOINTS.index("r_wheel")] = go / 0.121925
        self.midstep(q, qv, aux, yaw, torch.where(m > 0.5, step, roll), (torch.rand(k, device=dev) < 0.7) & ~t & (torch.maximum(aux[:, WALK], m) > 0) & (aux[:, STEP] > 0), torch.maximum(aux[:, WALK], m) * self.grown)
        self.x0[idx], self.far[idx] = x, x
        return q, qv, aux

    def midstep(self, q, qv, aux, yaw, v, who, h):
        """some robots begin in the middle of a step: one leg already up, the body swaying over the other as an inverted pendulum does.
        From standing still, lifting a leg is hard to discover; from here it is felt at once"""
        ph = torch.where(who, 2 * math.pi * torch.rand(q.shape[0], device=self.dev), aux[:, PH])
        aux[:, PH] = ph
        r = self.step_ref(ph, h, aux[:, DPH], v)
        for i, (hip, knee) in enumerate(LEGS):
            q[:, 7 + knee] = torch.where(who, r["knee"][:, i], q[:, 7 + knee])
            q[:, 7 + hip] = torch.where(who, r["hip"][:, i], q[:, 7 + hip])
        y, v = r["y"] * who, r["vy"] * who
        q[:, 0], q[:, 1] = q[:, 0] - torch.sin(yaw) * y, q[:, 1] + torch.cos(yaw) * y
        qv[:, 0], qv[:, 1] = qv[:, 0] - torch.sin(yaw) * v, qv[:, 1] + torch.cos(yaw) * v

    def step_ref(self, ph, h, dph, v):
        """the ideal step at phase ph and height h (0 to 1): how high each wheel is, the hips and knees that lift it, and the sway of the body
        over the leg that stands (an inverted pendulum). A step of any height needs about the same sway"""
        up = torch.sin(torch.stack([ph, ph + math.pi], -1)).clamp(min=0)
        lift = h[:, None] * SWING * up * (2 - up) ** 0.5
        d = self.body.default
        L1, L2 = 0.332, 0.368
        off = lambda x: torch.atan2(L2 * torch.sin(x), L1 + L2 * torch.cos(x))          # noqa: E731
        k0, h0 = d[LEGS[0][1]], d[LEGS[0][0]]
        r0 = torch.sqrt(L1 ** 2 + L2 ** 2 + 2 * L1 * L2 * torch.cos(k0))
        w, half = 3.4, math.pi / (dph / DT) / 2                              # the pendulum's pace, half of one step
        # the stride: in the air the wheel goes from behind the hip to ahead of it, fastest at its highest; on the ground it stays where it is while the body passes over it
        p = torch.remainder(torch.stack([ph, ph + math.pi], -1), 2 * math.pi) / math.pi
        x = (v.clamp(-STRIDE, STRIDE) * half)[:, None] * torch.where(p < 1, -torch.cos(math.pi * p), 3 - 2 * p)
        down = r0 - 0.8 * lift
        kn = torch.acos(((down ** 2 + x ** 2 - L1 ** 2 - L2 ** 2) / (2 * L1 * L2)).clamp(-0.999, 0.999))
        s = torch.where(torch.sin(ph) >= 0, -1.0, 1.0)                        # the leg that stands: the right one (-1) while the left is up
        tau = (torch.remainder(ph, math.pi) / math.pi * 2 - 1) * half
        c = torch.cosh(w * half)
        return dict(lift=lift, knee=kn, hip=h0 + off(kn) - off(k0) + torch.atan2(x, down), x=x, y=s * 0.145 * (1 - torch.cosh(w * tau) / c), vy=-s * 0.145 * w * torch.sinh(w * tau) / c)

    def limit(self, aux, t):
        return torch.where(t, 3000, 1000)

    def extra(self, aux, n):
        return self.rest

    def before(self, w):
        pass

    def advance(self, aux):
        e = aux[:, EX:] * SLOW + math.sqrt(1 - SLOW ** 2) * self.offs * torch.randn_like(aux[:, EX:])          # the map drifts
        return torch.cat([aux[:, :3], torch.remainder(aux[:, 3:4] + aux[:, 4:5], 2 * math.pi), aux[:, 4:5], e], -1)

    # ── what it senses ──
    def look(self, s, aux=None):
        R = rotmat(s.quat)
        c, rim, ax, fw = self.body.wheels(s, R)
        cy, sy = R[:, 0, 0], R[:, 1, 0]
        n = torch.sqrt(cy * cy + sy * sy + 1e-6)
        cy, sy = cy / n, sy / n
        px = s.pos[:, 0:1] + cy[:, None] * self.gx - sy[:, None] * self.gy
        py = s.pos[:, 1:2] + sy[:, None] * self.gx + cy[:, None] * self.gy
        # what the head sees: the same places, read from a map that is a little off
        off = aux[:, EX:] if aux is not None else torch.zeros(s.pos.shape[0], 4, device=self.dev)
        ca, sa = cy - sy * off[:, 3], sy + cy * off[:, 3]
        qx = s.pos[:, 0:1] + off[:, 0:1] + ca[:, None] * self.gx - sa[:, None] * self.gy
        qy = s.pos[:, 1:2] + off[:, 1:2] + sa[:, None] * self.gx + ca[:, None] * self.gy
        with torch.no_grad():
            f = self.course.h(s.pos[:, 0:1] + off[:, 0:1] + ca[:, None] * self.fx - sa[:, None] * self.fy, s.pos[:, 1:2] + off[:, 1:2] + sa[:, None] * self.fx + ca[:, None] * self.fy).view(-1, 24, 5)
            step = ((f[:, 1:] - f[:, :-1]).abs().amax((1, 2)) > self.tall).float()
        hh = self.course.h(torch.cat([rim[..., 0].flatten(1), px, qx], 1), torch.cat([rim[..., 1].flatten(1), py, qy], 1))
        clear = rim[..., 2] - hh[:, :14].view(-1, 2, 7)
        scan = s.pos[:, 2:3] - hh[:, 14:59] - self.body.stand
        seen = s.pos[:, 2:3] - hh[:, 59:] - self.body.stand + off[:, 2:3]
        return dict(R=R, mid=c, ax=ax, fw=fw, clear=clear, low=clear.amin(-1), scan=scan.clamp(-1, 1), seen=seen.clamp(-1, 1), step=step, under=scan[:, 5:15].mean(1), c=cy, sn=sy, g=-R[:, 2, :], up=R[:, 2, 2])

    def ground(self, s):
        return self.look(s)

    def command(self, s, L, aux):
        """the speed asked (rolling or stepping), the turn that brings it back to the middle line, and whether to step"""
        yaw = torch.atan2(L["sn"], L["c"])
        z = L["step"]                                             # seen by the head, not told
        m = torch.maximum(aux[:, WALK], z) * (aux[:, STEP] > 0) * self.grown
        v = z * aux[:, STEP] + (1 - z) * aux[:, ROLL]
        w = ((-1.2 * yaw - 0.9 * (s.pos[:, 1] + aux[:, EY]) * torch.sign(v + 1e-3)) * (v.abs() > 0.05)).clamp(-0.6, 0.6)
        return torch.stack([v, w, m], -1)

    def obs(self, s, L, cmd, ap, aux):
        off = torch.stack([aux[:, PH], aux[:, PH] + math.pi], -1)
        on = (cmd[:, 2:] > 0).float()
        nw = self.body.nw
        return torch.cat([s.vb, s.wb * 0.25, L["g"], cmd, (s.q - self.body.default)[:, nw], s.jv * 0.05, ap, torch.cos(off) * on, torch.sin(off) * on, L["seen"], self.felt(s, ap), torch.sigmoid((0.008 - L["low"]) / 0.003)], -1)

    def felt(self, s, ap):
        """the motors' torque sensors, as a share of their peak"""
        return self.body.torque(s, ap) / self.body.peak0

    def seen(self, i):
        """for a picture: the height of the ground (cm) at each of the 45 places the head measures, where it believes it is, and whether it sees a step"""
        L, s, a = self.w.L, self.w.s, self.w.aux[i]
        z = (s.pos[i, 2] - L["seen"][i] - self.body.stand) * 100
        return z.round().int().cpu().tolist() + [round(float(a[EX]) * 100), round(float(a[EY]) * 100), round(float(a[EA]) * 1000), int(L["step"][i])]

    def noise(self, o):
        return o + (2 * torch.rand_like(o) - 1) * self.nz

    def critic(self, o, s, L, aux):
        return torch.cat([o, L["under"][:, None], s.pos[:, 1:2], L["up"][:, None], L["clear"].flatten(1).clamp(-0.1, 0.4)], -1)

    def wm_in(self, s, L, a, ap, ctx):
        return torch.cat([L["g"], s.vb, s.wb * 0.25, (s.q - self.body.default)[:, self.body.nw], s.jv * 0.05, a, ap, L["under"][:, None], (L["clear"].flatten(1) * 10).clamp(-1.0, 1.5), L["scan"], ctx], -1)

    # ── what it is paid ──
    def fallen(self, s, L, aux):
        return (L["under"] < -0.36) | (L["up"] < 0.5) | (s.pos[:, 1].abs() > 1.0)

    def fall_soft(self, s, L, aux):
        a, b = torch.sigmoid((-0.36 - L["under"]) / 0.03), torch.sigmoid((0.5 - L["up"]) / 0.05)
        c = torch.sigmoid((s.pos[:, 1].abs() - 1.0) / 0.03)
        return 1 - (1 - a) * (1 - b) * (1 - c)

    def reward(self, s0, L0, s, L, a, ap, cmd, aux, fall, parts=False):
        B = self.body
        v = mv(L["R"], s.vb)
        vx, vy = L["c"] * v[:, 0] + L["sn"] * v[:, 1], -L["sn"] * v[:, 0] + L["c"] * v[:, 1]
        h = cmd[:, 2]                    # how high it should step now, 0 to 1
        m = (h > 0).float()
        r = self.step_ref(aux[:, PH], h, aux[:, DPH], cmd[:, 0])
        lin = torch.exp(-((cmd[:, 0] - vx) ** 2 + (vy - m * r["vy"]) ** 2) / 0.2)          # (stepping sways from side to side: that is not an error)
        ang = torch.exp(-(cmd[:, 1] - s.wb[:, 2]) ** 2 / 0.25)
        want = r["lift"]                  # stepping: one wheel goes up and comes down while the other carries the robot, then they change; rolling: both stay down
        e2 = ((L["low"] - want) ** 2).sum(-1)
        # stepping pays only if the wheels really leave the ground, measured against the height asked for: a wide slope to find it, a narrow one to do it well
        er = e2 / (h * SWING).clamp(min=0.03) ** 2
        gait = (1 - m) * torch.exp(-e2 / 0.004) + m * (0.9 * torch.exp(-er / 0.5) + 0.9 * torch.exp(-er / 0.12))
        # the wheels should roll, not skid: sideways, and ahead of how fast they turn
        vc = (L["mid"] - L0["mid"]) / DT
        on = torch.sigmoid((0.010 - L["low"]) / 0.004)
        spin = torch.stack([s.jv[:, 14], s.jv[:, 19]], -1) * 0.121925
        side, ahead = (vc * L["ax"]).sum(-1), (vc * L["fw"]).sum(-1) - spin
        slip = (torch.sqrt(side ** 2 + 0.25 * ahead ** 2 + 1e-4) * on).sum(-1)
        dq = s.q - B.default
        tau = B.torque(s, a)
        legs = ((dq * self.legp) ** 2).sum(-1) * (1 - m) + (s.q[:, 13] - s.q[:, 18]).abs() * (1 - m)
        # while stepping, the hips and knees are shown how: like the ideal step, but free to do better
        ej = sum((s.q[:, hip] - r["hip"][:, i]) ** 2 + (s.q[:, knee] - r["knee"][:, i]) ** 2 for i, (hip, knee) in enumerate(LEGS))
        copy = m * (0.7 * torch.exp(-ej / 0.30) + 0.3 * torch.exp(-(vy - r["vy"]) ** 2 / 0.03))
        # stepping on the spot in front of a staircase is safe, and must not pay: while it steps, most of the reward comes only as fast as it gets ahead
        go = torch.where(m * (cmd[:, 0] > 0.1) > 0, 0.25 + 0.75 * (vx / cmd[:, 0].clamp(min=0.1)).clamp(0, 1), torch.ones_like(vx))
        gait, copy = gait * go, copy * go
        T = dict(lin=lin, ang=ang, alive=go, gait=gait, wxy=(s.wb[:, :2] ** 2).sum(-1), rate=((a - ap) ** 2).sum(-1), acc=(((s.jv - s0.jv) / DT) ** 2).sum(-1), tau=(tau ** 2).sum(-1),
                 slip=slip, legs=legs, copy=copy, limits=(F.relu(B.slo - s.q) + F.relu(s.q - B.shi)).sum(-1), tilt=(L["g"][:, :2] ** 2).sum(-1), fall=fall)
        out = DT * (sum(W[k] * T[k] for k in T) + (dq.abs() * self.wd).sum(-1) * (1 - 0.6 * m))
        return (out, T) if parts else out

    def there(self, w):
        self.far = torch.maximum(self.far, w.s.pos[:, 0])
        return w.s.pos[:, 0] > self.finish

    # ── for the dashboard ──
    def announce(self):
        return {"course": {"props": self.course.props, "finish": self.finish, "steps": [[round(a, 2), round(b, 2)] for a, b in self.zones()]}}

    def zones(self):
        s, out, on = self.course.steps.cpu().tolist(), [], None
        for i, v in enumerate(s + [0]):
            x = Course.X0 + i * Course.RES
            if v and on is None:
                on = x
            if not v and on is not None:
                out.append((on, x))
                on = None
        return out

    def clip_info(self, w, i):
        return {"world": "course"}

    def board(self, w):
        return Board(w)


class Board:
    """what the test robots do: the whole course from the start line, always with the policy of the moment"""

    def __init__(self, w):
        self.tests, self.sum, self.k = collections.deque(maxlen=max(64, w.nt)), collections.defaultdict(float), 0
        self.at = torch.tensor([p[2] for p in w.task.props_], device=w.dev, dtype=torch.float32)          # the obstacles: how many robots get past each, of those that come to it
        self.met, self.past = torch.zeros(len(self.at), device=w.dev), torch.zeros(len(self.at), device=w.dev)

    def step(self, w, rew, done, T):
        for k in ("lin", "gait", "slip"):
            self.sum[k] = self.sum[k] + T[k][w.nt:].mean()
        m = w.cmd[w.nt:, 2]
        self.sum["m"], self.sum["up"] = self.sum["m"] + (m > 0).sum(), self.sum["up"] + ((m > 0) & (w.L["low"][w.nt:].amax(-1) > 0.35 * SWING * m)).sum()
        self.sum["rew"] = self.sum["rew"] + rew[w.nt:].mean()
        self.k += 1
        e = done.nonzero().flatten()
        if e.numel():
            a, b = w.task.x0[e][:, None], torch.maximum(w.task.far[e], w.s.pos[e, 0])[:, None]
            c = torch.tensor([0.9, 1.4, 2.4, 0.6, 2.6, 0.8, 2.2, 2.0], device=w.dev)[:len(self.at)]          # half their length
            m = (a < self.at - c) & (b > self.at - c)
            self.met, self.past = self.met * 0.999 + m.sum(0), self.past * 0.999 + (m & (b > self.at + c)).sum(0)
        i = done[:w.nt].nonzero().flatten()
        if i.numel():
            for f, ok in zip(w.task.far[i].tolist(), w.there[i].tolist()):
                self.tests.append((f, ok))

    def row(self, w):
        g = {a: float(b) / max(1, self.k) for a, b in self.sum.items()}
        self.sum, self.k = collections.defaultdict(float), 0
        ts, F_ = list(self.tests), w.task.finish
        fin = 100 * sum(1 for t in ts if t[1]) / max(1, len(ts))
        dist = sum(max(0.0, min(F_, t[0])) for t in ts) / max(1, len(ts))
        r = {"finish_pct": round(fin, 1), "distance_m": round(dist, 2), "tests": len(ts), "reward": round(g.get("rew", 0) / DT, 3), "speed_match": round(100 * g.get("lin", 0), 1),
             "gait_match": round(100 * g.get("gait", 0), 1), "slip": round(g.get("slip", 0), 3), "lifts": round(100 * g.get("up", 0) / max(1e-6, g.get("m", 0)), 1)}
        r["past"] = " ".join("%.0f" % (100 * float(b) / max(1.0, float(a))) for a, b in zip(self.met, self.past))          # % of robots past each obstacle, in order
        return r, ((r["finish_pct"], r["distance_m"]) if len(ts) >= 32 else None)

    def words(self, r):
        return "%.1f of %.0f m · %.0f%% finish" % (r["distance_m"], FINISH, r["finish_pct"])
