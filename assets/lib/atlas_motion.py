"""Atlas NY27 · captured human movement onto Atlas's body.

A person's skeleton (bone places and rotations, 50 a second) becomes Atlas's joints by optimization over the whole clip at
once: the directions of the upper arms and forearms, the attitude of hips and chest, the legs scaled to Atlas's, how high each
foot is above the floor (the wheel's height), and smoothness, all within the joints' ranges."""
import json
import math

import torch
import torch.nn.functional as F

from atlas_body import ALL, NJ, S, rotmat


def bone(d, n):
    i = d["names"].index(n)
    f, r = torch.tensor(d["frames"], dtype=torch.float32)[:, i], torch.tensor(d["rest"], dtype=torch.float32)[i]
    M = torch.tensor([[0, 0, 1.0], [1, 0, 0], [0, 1, 0]])          # Mixamo looks along z with y up; Atlas along x with z up
    p = f[:, :3] @ M.T / 100
    R = rotmat(F.normalize(f[:, 3:], dim=-1)) @ rotmat(F.normalize(r[3:], dim=-1)).T          # the turn since the rest pose
    return p, M @ R @ M.T, r[:3] @ M.T / 100


def smooth(x, k):
    if k < 2:
        return x
    w = torch.hann_window(2 * k + 1, periodic=False)[None, None]
    w = w / w.sum()
    y = x.T[:, None]
    return F.conv1d(F.pad(y, (k, k), mode="replicate"), w)[:, 0].T


def r6(x):
    a = F.normalize(x[..., :3], dim=-1)
    b = F.normalize(x[..., 3:] - (a * x[..., 3:]).sum(-1, keepdim=True) * a, dim=-1)
    return torch.stack([a, b, torch.linalg.cross(a, b, dim=-1)], -1)


def quat(R):
    from scipy.spatial.transform import Rotation
    q = torch.tensor(Rotation.from_matrix(R.double().numpy()).as_quat(), dtype=torch.float32)
    q = torch.cat([q[:, 3:], q[:, :3]], -1)
    for i in range(1, len(q)):
        if float((q[i] * q[i - 1]).sum()) < 0:
            q[i] = -q[i]
    return q


def retarget(d, B, steps=500, lift_gain=1.0, log=print):
    """d: a skeleton's clip; B: atlas_body.Body. Returns pos (T, 3), quat (T, 4), q (T, 28), and how well it fits"""
    P = {n: bone(d, n) for n in d["names"]}
    T = len(d["frames"])
    hips, Rh, h0 = P["Hips"]
    Rc = P["Spine2"][1]
    sides = ("Left", "Right")
    g = lambda n: torch.stack([P[s + n][0] for s in sides], 1)          # noqa: E731   (T, 2, 3)
    dirn = lambda a, b: F.normalize(b - a, dim=-1)   # noqa: E731
    hand = g("HandMiddle1") if "LeftHandMiddle1" in P else g("Hand")
    uarm, farm = dirn(g("Arm"), g("ForeArm")), dirn(g("ForeArm"), 0.5 * (g("Hand") + hand))
    up, knee, foot, toe = g("UpLeg"), g("Leg"), g("Foot"), g("ToeBase")
    Lh = float(((knee - up).norm(dim=-1) + (foot - knee).norm(dim=-1)).mean())
    # the feet above the floor
    rf, rt = torch.stack([P[s + "Foot"][2] for s in sides]), torch.stack([P[s + "ToeBase"][2] for s in sides])
    z = torch.minimum(foot[..., 2] - rf[:, 2], toe[..., 2] - rt[:, 2])
    floor = torch.quantile(z.min(1).values, 0.2)
    lift = smooth(((z - floor - 0.012).clamp(min=0) * lift_gain).reshape(T, 2), 2)
    # Atlas's own measures
    q0 = B.default_all[:NJ].repeat(T, 1)
    s0 = S(torch.zeros(T, 3), torch.tensor([[1.0, 0, 0, 0]]).repeat(T, 1), torch.zeros(T, 3), torch.zeros(T, 3), q0 * 0, q0 * 0)
    U = B.upper(q0 * 0)
    Lu, Lf = float((U["elbow"] - U["shoulder"])[0, 0].norm()), float((U["hand"] - U["elbow"])[0, 0].norm())
    legs = lambda q: B.legs(q)          # noqa: E731
    _, ps = legs(q0 * 0)
    L1, L2 = float((ps[3] - ps[2])[0, 0].norm()), float(B.wheel[0].norm())
    La = L1 + L2
    k = 0.93 * La / Lh
    base = hips.clone()
    base[:, :2] = (hips[:, :2] - hips[:1, :2]) * k
    x = torch.zeros(T, 3)
    x[:, :2], x[:, 2] = smooth(base[:, :2], 3), B.stand
    x6 = torch.cat([Rh[..., 0], Rh[..., 1]], -1).clone()
    q = q0.clone()
    for v in (x, x6, q):
        v.requires_grad_(True)
    opt = torch.optim.Adam([{"params": [q], "lr": 0.03}, {"params": [x6], "lr": 0.01}, {"params": [x], "lr": 0.005}])
    lo, hi = B.slo.clone(), B.shi.clone()
    lo[[B.isw.nonzero().flatten()]], hi[[B.isw.nonzero().flatten()]] = 0, 0
    leg_t = (foot - up) * k                                          # where each ankle is from its hip
    kn_d = dirn(up, knee)
    ank = torch.stack([ps[2][0, 0], ps[2][0, 1]])
    foot_f = toe - foot
    foot_f = F.normalize(foot_f[..., :2], dim=-1)
    for it in range(steps):
        for gr in opt.param_groups:
            gr["lr"] = gr.setdefault("lr0", gr["lr"]) * (1 if it < steps * 0.6 else 0.3)
        R = r6(x6)
        s = S(x, None, None, None, q, None)
        c, rim, ax, fw = B.wheels(s, R)
        Rs, pp = B.legs(q)
        hip = x[:, None] + torch.einsum("nij,nfj->nfi", R, pp[2])
        kne = x[:, None] + torch.einsum("nij,nfj->nfi", R, pp[3])
        u = B.upper(q)
        w = lambda v: torch.einsum("nij,nfj->nfi", R, v)          # noqa: E731
        sh, el, ha = w(u["shoulder"]), w(u["elbow"]), w(u["hand"])
        low = rim[:, :, 3, 2]
        E = {"uarm": ((F.normalize(el - sh, dim=-1) - uarm) ** 2).sum(-1).mean() * 6,
             "farm": ((F.normalize(ha - el, dim=-1) - farm) ** 2).sum(-1).mean() * 6,
             "chest": ((R @ u["torso"] - Rc) ** 2).sum((-1, -2)).mean() * 2,
             "hips": ((R - Rh) ** 2).sum((-1, -2)).mean() * 1.0,
             "legs": (((c - hip) - leg_t - torch.tensor([0, 0, 0.0])) ** 2)[..., :2].sum(-1).mean() * 30,
             "tall": ((c - hip)[..., 2] - leg_t[..., 2]).pow(2).mean() * 12,
             "knee": ((F.normalize(kne - hip, dim=-1) - kn_d) ** 2).sum(-1).mean() * 0.6,
             "turn": ((fw[..., :2] - foot_f) ** 2).sum(-1).mean() * 0.15,
             "floor": ((low - lift) ** 2).sum(-1).mean() * 400,
             "wide": (F.relu(0.22 - (c[:, 0] - c[:, 1]).norm(dim=-1)) ** 2).mean() * 200,
             "place": ((x[:, :2] - base[:, :2]) ** 2).sum(-1).mean() * 4,
             "range": (F.relu(lo - q) + F.relu(q - hi)).pow(2).sum(-1).mean() * 50,
             "calm": ((q[2:] - 2 * q[1:-1] + q[:-2]) ** 2).sum(-1).mean() * 60 + ((x[2:] - 2 * x[1:-1] + x[:-2]) ** 2).sum(-1).mean() * 3000,
             "rest": ((q - q0) ** 2).sum(-1).mean() * 0.003}
        loss = sum(E.values())
        opt.zero_grad()
        loss.backward()
        opt.step()
    with torch.no_grad():
        q.copy_(torch.maximum(torch.minimum(q, hi), lo))
        R = r6(x6)
        u = B.upper(q)
        # the head and hands, seen from chest and forearm
        Rn = (R @ u["torso"]).transpose(1, 2) @ P["Head"][1]
        yaw, pitch = torch.atan2(Rn[:, 1, 0], Rn[:, 0, 0]), torch.asin((-Rn[:, 2, 0]).clamp(-1, 1))
        ex = torch.zeros(T, len(ALL) - NJ)
        ex[:, 0], ex[:, 1] = yaw.clamp(-1.2, 1.2), pitch.clamp(-0.5, 0.6)
        hd = dirn(g("Hand"), hand)
        for f in range(2):
            v = torch.einsum("nij,ni->nj", R @ u["fore"][:, f], hd[:, f])          # the hand's direction, in the forearm (which points along -z)
            o = 2 + 3 * f
            ex[:, o + 1] = torch.atan2(v[:, 0], -v[:, 2]).clamp(-0.7, 0.7)
            ex[:, o + 2] = (torch.asin(v[:, 1].clamp(-1, 1)) * (1 if f == 0 else -1)).clamp(-0.55, 0.55)
        ex = smooth(ex, 4)
        c, rim, _, _ = B.wheels(S(x, None, None, None, q, None), R)
        fit = {k_: round(float(v), 4) for k_, v in E.items()}
        fit["arm_deg"] = round(float(torch.rad2deg(torch.acos((F.normalize(ha - el, dim=-1) * farm).sum(-1).clamp(-1, 1))).mean()), 1)
        fit["lift_max_cm"] = round(100 * float(rim[:, :, 3, 2].max()), 1)
        fit["air_pct"] = round(100 * float((rim[:, :, 3, 2].min(1).values > 0.03).float().mean()), 1)
        fit["one_foot_pct"] = round(100 * float(((rim[:, :, 3, 2] > 0.03).sum(1) == 1).float().mean()), 1)
    return x.detach(), quat(R.detach()), torch.cat([q.detach(), ex], -1), fit
