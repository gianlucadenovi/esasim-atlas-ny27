"""Atlas NY27 · the robot: its MuJoCo model, its motors, and its body as pure functions of batches of states.

The model is the marketplace's "Boston Dynamics Atlas on wheels" (an independent look-alike, not made or endorsed by Boston
Dynamics): its joints, masses, ranges and motor limits are used as published there. Here its fingers are held still, its
collision meshes become capsules and boxes (faster on a GPU), and its motors get software gains a learned policy can use.

    build()     the MuJoCo model: robot, floor, obstacles, projectiles
    Drive       the motors, for rl_sim (torque limits that fall with speed, delay, strength that varies from robot to robot)
    Body        kinematics that can be differentiated: wheels, hands, head; the same code reads MuJoCo's states and imagined ones
"""
import collections
import json
import math
import os
import re
import xml.etree.ElementTree as ET

import torch
import torch.nn.functional as F

DT, SUB = 0.02, 5
RW, WY = 0.121925, 0.0585           # the wheel's radius; how far inside its joint's frame the wheel stands
SIDE = ["shoulder_pitch", "shoulder_roll", "shoulder_yaw", "elbow"]
LEG = ["hip_pitch", "hip_roll", "hip_yaw", "knee", "wheel"]
JOINTS = ["waist_yaw", "waist_pitch"] + ["l_" + j for j in SIDE] + ["r_" + j for j in SIDE] + ["l_" + j for j in LEG] + ["r_" + j for j in LEG]
EXTRA = ["neck_yaw", "neck_pitch"] + ["%s_wrist_%s" % (s, k) for s in "lr" for k in ("yaw", "pitch", "roll")]          # moved by their own controllers, not by the policy
ALL = JOINTS + EXTRA
NJ, NX = len(JOINTS), len(EXTRA)
WH = [JOINTS.index("l_wheel"), JOINTS.index("r_wheel")]
NW = [i for i in range(NJ) if i not in WH]          # every policy joint but the wheels
HOME = {"waist_pitch": 0.1, "l_shoulder_roll": 0.1, "r_shoulder_roll": 0.1, "l_elbow": 0.7, "r_elbow": 0.7,
        "l_hip_pitch": 0.4904, "r_hip_pitch": 0.4904, "l_knee": 1.0, "r_knee": 1.0}
#            stiffness, damping, peak N·m, full torque up to rad/s, no torque at rad/s, action scale
MOTOR = {"waist": (900.0, 45.0, 360.0, 12.0, 20.0, 0.30), "hip": (900.0, 45.0, 360.0, 12.0, 20.0, 0.35), "knee": (900.0, 45.0, 360.0, 12.0, 20.0, 0.40),
         "shoulder": (260.0, 13.0, 160.0, 25.0, 35.0, 0.45), "elbow": (260.0, 13.0, 160.0, 25.0, 35.0, 0.45), "neck": (150.0, 8.0, 160.0, 25.0, 35.0, 0.0),
         "wrist": (120.0, 6.0, 160.0, 25.0, 35.0, 0.0), "wheel": (0.1, 8.0, 160.0, 25.0, 60.0, 5.0)}
WMAX = 48.0          # rad/s: 5.9 m/s on the flat; the torque falls from 25 rad/s on


def motor(j):
    return next(v for k, v in MOTOR.items() if k in j)


# ── quaternions (w, x, y, z) ─────────────────────────────────────────────────────────────────────────────────────────
def rotmat(q):
    w, x, y, z = q.unbind(-1)
    return torch.stack([1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y),
                        2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x),
                        2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)], -1).view(q.shape[:-1] + (3, 3))


def qmul(a, b):
    aw, ax, ay, az = a.unbind(-1)
    bw, bx, by, bz = b.unbind(-1)
    return torch.stack([aw * bw - ax * bx - ay * by - az * bz, aw * bx + ax * bw + ay * bz - az * by,
                        aw * by - ax * bz + ay * bw + az * bx, aw * bz + ax * by - ay * bx + az * bw], -1)


def qexp(r):
    h = 0.5 * r
    return F.normalize(torch.cat([1 - 0.5 * (h * h).sum(-1, keepdim=True), h], -1), dim=-1)


def qyaw(y):
    return torch.stack([torch.cos(y / 2), torch.zeros_like(y), torch.zeros_like(y), torch.sin(y / 2)], -1)


def mv(R, v):
    return (R @ v.unsqueeze(-1)).squeeze(-1)


def tmv(R, v):
    return (R.transpose(-1, -2) @ v.unsqueeze(-1)).squeeze(-1)


# ── the model ────────────────────────────────────────────────────────────────────────────────────────────────────────
#        body: what touches; capsules by their two ends, boxes by their middle and half sizes
SHAPES = {"pelvis": [("box", (-0.02, 0, 0), (0.10, 0.10, 0.075))], "torso": [("box", (-0.03, 0, 0.16), (0.13, 0.14, 0.24))], "head": [("sphere", (-0.01, 0, 0.115), 0.125)]}
for _s, _k in (("l", 1), ("r", -1)):
    SHAPES[_s + "_upper_arm"] = [("capsule", (0, 0.03 * _k, 0.0), (0, 0.07 * _k, -0.17), 0.06)]
    SHAPES[_s + "_forearm"] = [("capsule", (0, 0.035 * _k, 0.02), (0, 0.04 * _k, -0.12), 0.05)]
    SHAPES[_s + "_hand"] = [("capsule", (0.0, -0.005 * _k, -0.01), (0.01, -0.02 * _k, -0.13), 0.045)]
    SHAPES[_s + "_thigh"] = [("capsule", (0, 0.01 * _k, -0.03), (0, 0.02 * _k, -0.32), 0.07)]
    SHAPES[_s + "_shin"] = [("capsule", (0, 0.032 * _k, 0.0), (0, 0.045 * _k, -0.32), 0.055)]
PAIRS = [(a + "_" + p, b) for a in "lr" for p in ("hand", "forearm") for b in ("torso", "pelvis", a + "_thigh")] + [("l_hand", "head"), ("r_hand", "head"), ("l_hand", "r_hand"), ("l_forearm", "r_forearm"),
                                                                                                         ("l_shin", "r_shin"), ("l_thigh", "r_thigh"), ("l_wheel", "r_wheel"), ("l_hand", "r_forearm"), ("r_hand", "l_forearm")]


def find(files, stem, end):
    return next(f for f in files if os.path.basename(f).startswith(stem) and f.endswith(end))


def _f(v):
    return " ".join("%g" % x for x in v)


def build(files, props=(), shots=(), extra=None, timestep=DT / SUB, limit=None):
    """props: [(title, name, x)] fixed obstacles; shots: kinds of projectile (ball, box); extra: a function given the world's XML"""
    import mujoco
    x = open(find(files, "atlas_wheels_", ".xml"), encoding="utf-8").read()
    r = ET.fromstring(re.sub(r"<!--.*?-->", "", x, flags=re.S))
    for tag in ("asset", "actuator", "sensor", "keyframe", "contact", "default", "visual", "option"):
        for e in r.findall(tag):
            r.remove(e)
    wb = r.find("worldbody")
    parent = {c: p for p in r.iter() for c in p}
    for e in list(r.iter()):
        if e.tag in ("geom", "camera", "site"):
            parent[e].remove(e)
        elif e.tag == "joint" and re.search("thumb|index|middle", e.get("name")):
            parent[e].remove(e)
        elif e.tag == "body":
            e.attrib.pop("childclass", None)
        elif e.tag == "joint":          # (the motors' own damping is in the actuator)
            pass
    robot = {b.get("name"): b for b in wb.iter("body")}
    # what can touch what: wheels and shins meet floor and obstacles, the rest of the body the floor only (faster), projectiles everything
    kw = dict(contype="4", conaffinity="2", mass="0", friction="0.8 0.01 0.001", condim="3", solref="0.02 1")
    for b, L in SHAPES.items():
        for i, s in enumerate(L):
            g = dict(kw, **dict(name=b + "_c%d" % i, contype="1" if b.endswith("shin") else "4"))
            if s[0] == "capsule":
                g.update(type="capsule", fromto=_f(s[1] + s[2]), size="%g" % s[3])
            else:
                g.update(type=s[0], pos=_f(s[1]), size=_f(s[2]) if s[0] == "box" else "%g" % s[2])
            ET.SubElement(robot[b], "geom", g)
    for s, k in (("l", 1), ("r", -1)):
        ET.SubElement(robot[s + "_wheel"], "geom", dict(kw, **dict(name=s + "_wheel_c0", type="ellipsoid", contype="1", pos=_f((0, -WY * k, 0)), size=_f((RW, 0.045, RW)), friction="1.0 0.01 0.0005", priority="1")))
    env = dict(contype="0", conaffinity="1", condim="3")
    ET.SubElement(wb, "geom", dict(env, **dict(name="floor", conaffinity="5", type="plane", size="0 0 1", friction="1 0.005 0.0001")))
    for i, (_, name, px) in enumerate(props):
        p = json.load(open(find(files, name + "_", ".prop.json")))
        b = ET.SubElement(wb, "body", name="prop_%d" % i, pos=_f((px, 0, 0)))
        for k, g in enumerate(p["geoms"]):
            a = dict(env, name="prop_%d_g%d" % (i, k), type=g["type"], pos=_f(g["pos"]), friction=_f(g.get("friction", (1, 0.005, 0.0001))), solref=_f(g.get("solref", (0.02, 1))))
            if g.get("euler"):
                a["euler"] = _f(g["euler"])
            a["size"] = _f(g["half_size"]) if g["type"] == "box" else _f((g["radius"], g["half_height"]))
            ET.SubElement(b, "geom", a)
    for i, kind in enumerate(shots):
        b = ET.SubElement(wb, "body", name="shot_%d" % i, pos=_f((-8, 5 + i, 0.3)))
        ET.SubElement(b, "freejoint", name="shot_%d_free" % i)
        ET.SubElement(b, "geom", name="shot_%d_g" % i, type="sphere" if kind == "ball" else "box", size="0.11" if kind == "ball" else "0.15 0.15 0.15",
                      mass={"ball": "8", "box": "8"}[kind], contype="3", conaffinity="0", condim="3", friction="0.6 0.01 0.001", solref="0.02 0.7")
    if extra:
        extra(wb)
    c = ET.SubElement(r, "contact")
    for a, b in PAIRS:
        ET.SubElement(c, "pair", geom1=a + "_c0", geom2=b + "_c0", condim="3", friction="0.5 0.5 0.005 0.0001 0.0001")
    act = ET.SubElement(r, "actuator")
    for j in ALL:
        ET.SubElement(act, "general", name=j, joint=j, gaintype="fixed", gainprm="1", biastype="affine", biasprm="0 0 %g" % -motor(j)[1])
    o = ET.SubElement(r, "option", timestep="%g" % timestep, integrator="implicitfast", iterations="8", ls_iterations="12", cone="pyramidal")
    ET.SubElement(o, "flag", eulerdamp="disable")
    xml = ET.tostring(r, encoding="unicode")
    m = mujoco.MjModel.from_xml_string(xml)
    q = {j: HOME.get(j, 0.0) for j in ALL}
    return m, q


class Drive:
    """what rl_sim needs to know of the motors, and how they differ from robot to robot"""

    def __init__(self, m, n, dev, default):
        T = lambda k: torch.tensor([motor(j)[k] for j in ALL], device=dev, dtype=torch.float32)   # noqa: E731
        self.nu, self.n, self.dev = len(ALL), n, dev
        self.kp0, self.kd0, self.peak0, self.wk, self.w0, self.scale = T(0), T(1), T(2), T(3), T(4), T(5)
        R = lambda x: x.repeat(n, 1).contiguous()   # noqa: E731
        self.kp, self.kd, self.peak = R(self.kp0), R(self.kd0), R(self.peak0)
        self.target, self.prev = R(default), R(default)
        self.is_motor = torch.ones(self.nu, dtype=torch.int32, device=dev)
        self.delay = torch.ones(n, dtype=torch.int32, device=dev)
        self.wheel = torch.tensor([ALL.index(j) for j in ("l_wheel", "r_wheel")], device=dev)

    def vary(self, idx, amount=1.0):
        k = idx.numel()
        U = lambda s: 1 + amount * s * (2 * torch.rand(k, self.nu, device=self.dev) - 1)   # noqa: E731
        self.kp[idx], self.kd[idx], self.peak[idx] = self.kp0 * U(0.1), self.kd0 * U(0.1), self.peak0 * U(0.15)
        self.delay[idx] = torch.randint(0, 3, (k,), device=self.dev, dtype=torch.int32) if amount > 0 else 1

    def command(self, tgt):
        self.prev.copy_(self.target)
        self.target.copy_(tgt)


S = collections.namedtuple("S", "pos quat vb wb q jv")       # vb, wb: linear and angular velocity in the pelvis' frame; q, jv: the policy's joints


def smap(f, s):
    return S(*[f(x) for x in s])


class Kin:
    """forward kinematics of chains, batched"""

    def __init__(self, m, chains, dev):
        """chains: lists of bodies from the pelvis out, equally long, side by side"""
        P, Q, K, ids = [], [], [], []
        for ch in chains:
            for b in ch:
                B = m.body(b)
                j = int(m.body_jntadr[B.id])
                P.append(m.body_pos[B.id].tolist()), Q.append(m.body_quat[B.id].tolist())
                ax = m.jnt_axis[j]
                K.append([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]])
                ids.append(ALL.index(m.joint(j).name))
        t = lambda x: torch.tensor(x, device=dev, dtype=torch.float32)   # noqa: E731
        c, n = len(chains), len(chains[0])
        self.ix, self.P = torch.tensor(ids, device=dev).view(c, n), t(P).view(c, n, 3)
        self.Q = rotmat(t(Q)).view(c, n, 3, 3)
        self.K = t(K).view(c, n, 3, 3)
        self.QK, self.QKK = self.Q @ self.K, self.Q @ self.K @ self.K

    def __call__(self, q, A=None, p=None):
        """(rotations, places) of every body of every chain, in the pelvis' frame (or from A, p)"""
        q = q[:, self.ix]
        si, co = torch.sin(q)[..., None, None], (1 - torch.cos(q))[..., None, None]
        L = self.Q + si * self.QK + co * self.QKK
        Rs, ps = [], []
        for k in range(q.shape[2]):
            pk = self.P[:, k].expand(q.shape[0], -1, 3)
            if A is None:
                A, p = L[:, :, k], pk
            else:
                p = p + (A @ pk.unsqueeze(-1)).squeeze(-1)
                A = A @ L[:, :, k]
            Rs.append(A), ps.append(p)
        return Rs, ps


class Body:
    """Atlas as pure functions of its state"""

    def __init__(self, m, q0, dev):
        t = lambda x: torch.tensor(x, device=dev, dtype=torch.float32)   # noqa: E731
        self.dev = dev
        self.default_all = t([q0[j] for j in ALL])
        self.default = self.default_all[:NJ]
        self.legs = Kin(m, [[s + "_" + b for b in ("hip", "hip_yoke", "thigh", "shin")] for s in "lr"], dev)
        self.arms = Kin(m, [["waist", "torso"] + [s + "_" + b for b in ("shoulder", "shoulder_yoke", "upper_arm", "forearm")] for s in "lr"], dev)
        self.wheel = t(m.body_pos[[m.body("l_wheel").id, m.body("r_wheel").id]].tolist()) + t([[0, -WY, 0], [0, WY, 0]])          # the wheels' middles, in the shins
        # the hands' middles, in the forearms, with the wrists straight
        h = [0.0, 0.0, 0.0]
        import numpy as np
        for b in ("l_wrist", "l_wrist_housing", "l_hand"):
            h = np.add(h, m.body_pos[m.body(b).id])
        h = np.add(h, [0.0, -0.01, -0.06])
        self.hand = t([[h[0], h[1], h[2]], [h[0], -h[1], h[2]]])
        self.head = t([-0.004, 0, 0.60])                                           # in the torso
        lo, hi = m.jnt_range[:, 0], m.jnt_range[:, 1]
        jid = [m.joint(j).id for j in ALL]
        self.lo, self.hi = t([lo[i] if m.jnt_limited[i] else -1e9 for i in jid]), t([hi[i] if m.jnt_limited[i] else 1e9 for i in jid])
        mid, half = (self.lo + self.hi) / 2, (self.hi - self.lo) / 2
        self.slo, self.shi = (mid - 0.95 * half)[:NJ], (mid + 0.95 * half)[:NJ]
        M = lambda k: t([motor(j)[k] for j in JOINTS])   # noqa: E731
        self.kp0, self.kd0, self.peak0, self.wk, self.w0, self.act_scale = M(0), M(1), M(2), M(3), M(4), M(5)
        self.isw = t([1.0 if i in WH else 0.0 for i in range(NJ)])
        self.nw = torch.tensor(NW, device=dev)
        th = torch.deg2rad(t([-75, -45, -20, 0, 20, 45, 75]))
        self.rim_c, self.rim_s = torch.cos(th) * RW, torch.sin(th) * RW
        z = torch.zeros(1, 3, device=dev)
        s0 = S(z, t([[1, 0, 0, 0.0]]), z, z, self.default[None], torch.zeros(1, NJ, device=dev))
        R0 = rotmat(s0.quat)
        self.stand = -float(self.wheels(s0, R0)[1][0, :, :, 2].min())               # the pelvis above the ground, at home

    def wheels(self, s, R):
        """the wheels' middles (n, 2, 3), 7 points along the lower rim of each (n, 2, 7, 3; the 4th is the lowest) and their axles (n, 2, 3), in the world"""
        Rs, ps = self.legs(s.q)
        c = ps[-1] + torch.einsum("nfij,fj->nfi", Rs[-1], self.wheel)
        c = s.pos[:, None] + torch.einsum("nij,nfj->nfi", R, c)
        ax = torch.einsum("nij,nfj->nfi", R, Rs[-1][..., 1])
        dn = ax * ax[..., 2:3]                                                      # straight down, as seen in the wheel's plane
        dn = torch.stack([dn[..., 0], dn[..., 1], dn[..., 2] - 1.0], -1)
        dn = dn / torch.sqrt((dn * dn).sum(-1, keepdim=True) + 1e-6)
        fw = torch.linalg.cross(dn, ax, dim=-1)                                      # forward along the rim (the wheels roll this way when they turn on +)
        rim = c[:, :, None] + dn[:, :, None] * self.rim_c[:, None] + fw[:, :, None] * self.rim_s[:, None]
        return c, rim, ax, fw

    def upper(self, q):
        """hands, elbows and shoulders (n, 2, 3), head (n, 3), and the torso's rotation, in the pelvis' frame"""
        Rs, ps = self.arms(q)
        T, pt = Rs[1][:, 0], ps[1][:, 0]
        hand = ps[5] + torch.einsum("nfij,fj->nfi", Rs[5], self.hand)
        return dict(hand=hand, elbow=ps[5], shoulder=ps[3], head=pt + mv(T, self.head.expand(q.shape[0], 3)), torso=T, fore=Rs[5])

    def targets(self, a, q):
        """what the motors are asked: joints by place, wheels by speed (written as a place their weak spring turns into a torque)"""
        w = (a * self.act_scale).clamp(-WMAX, WMAX)
        return torch.where(self.isw > 0, q + self.kd0 * w / self.kp0, self.default + a * self.act_scale)

    def torque(self, s, a):
        """about what the motors give for action a in state s"""
        w = (a * self.act_scale).clamp(-WMAX, WMAX)
        tau = torch.where(self.isw > 0, self.kd0 * (w - s.jv), self.kp0 * (self.default + a * self.act_scale - s.q) - self.kd0 * s.jv)
        return torch.maximum(torch.minimum(tau, self.peak0), -self.peak0)
