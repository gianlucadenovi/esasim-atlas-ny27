"""Atlas NY27 · the exams of the basics. Nothing is learned here.

    skills       stand (and be shoved), roll, roll backwards, walk on the flat
    course       the G1's obstacle course, and one it has never seen
    traps        projectiles of 8 kg that hit it at the same places of the course, at five levels
    conditions   slippery ground, weak motors, extra weight, late commands
    ground       a course whose bridge, steps and plates move, at five levels"""
import gc
import math
import xml.etree.ElementTree as ET

import torch

import atlas_course as C
from atlas_body import DT, ALL, NJ, mv
from atlas_learn import Policy, World

HITS = [0, 30, 60, 90, 120]                       # N·s at each level
STATIONS = [1.2 + 1.7 * k for k in range(16)]
TAU = 0.24


def wilson(k, n):
    p, z = k / max(1, n), 1.96
    c, h = (p + z * z / (2 * n)) / (1 + z * z / n), z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return [round(100 * (c - h), 1), round(100 * (c + h), 1)]


class Arena:
    """robots that take an exam: noisy sensors, motors that differ, no restarts"""

    def __init__(self, files, n, seed, backend, log, task, exam):
        task.exam = exam
        self.shots = task.extra_scene.get("shots", ())
        self.w = w = World(files, task, n, 0, seed, backend, log, ncon=48, njmax=240)
        w.kicks = False
        self.n, self.dev, self.task, self.finish = w.n, w.dev, task, task.finish
        self.all = torch.arange(w.n, device=w.dev)
        self.qa = [int(w.m.joint("shot_%d_free" % i).qposadr[0]) for i in range(len(self.shots))]
        self.va = [int(w.m.joint("shot_%d_free" % i).dofadr[0]) for i in range(len(self.shots))]
        self.torso = int(w.m.body("torso").id)

    def grip(self, scale):
        """each robot's grip; False on a CPU"""
        import numpy as np
        s = self.w.sim
        if not hasattr(s, "mjw"):
            return False
        wp, arr = s.wp, s.m.geom_friction
        base = np.repeat(arr.numpy()[:1], self.n, axis=0)
        base[..., 0] *= scale.cpu().numpy()[:, None]
        with wp.ScopedDevice(s.dev):
            s.m.geom_friction = wp.array(base, dtype=arr.dtype)
            if s.cuda:
                wp.synchronize()
                with wp.ScopedCapture() as cap:
                    s._substeps()
                s.graph = cap.graph
        return True

    def fire(self, rows, slot, az, J):
        """a projectile that meets the chest TAU from now with the momentum J (N·s, relative to the robot), travelling at az from where it faces"""
        w = self.w
        s, L = w.s, w.L
        R = L["R"][rows]
        v = mv(R, s.vb[rows])
        tgt = s.pos[rows] + R[:, :, 2] * 0.38 + R[:, :, 0] * -0.02
        c, sn = L["c"][rows], L["sn"][rows]
        d = torch.stack([c * torch.cos(az) - sn * torch.sin(az), sn * torch.cos(az) + c * torch.sin(az)], -1)
        for k in range(len(self.shots)):
            m = slot == k
            if not bool(m.any()):
                continue
            V = (J[m] / 8.0).clamp(min=0.5)
            vel = torch.cat([d[m] * V[:, None] + v[m][:, :2], torch.full((int(m.sum()), 1), 9.81 * TAU / 2, device=self.dev)], 1)
            pos = tgt[m].clone()
            pos[:, :2] -= d[m] * (V * TAU + 0.24)[:, None]
            r, sim = rows[m], w.sim
            if hasattr(sim, "datas"):
                for a, i in enumerate(r.tolist()):
                    D = sim.datas[i]
                    D.qpos[self.qa[k]:self.qa[k] + 7] = pos[a].tolist() + [1, 0, 0, 0]
                    D.qvel[self.va[k]:self.va[k] + 6] = vel[a].tolist() + [0, 0, 0]
                    sim.qpos_np[i], sim.qvel_np[i] = D.qpos, D.qvel
                sim._pull()
            else:
                Q = torch.cat([pos, torch.tensor([1.0, 0, 0, 0], device=self.dev).expand(len(r), 4)], 1)
                sim.qpos[r, self.qa[k]:self.qa[k] + 7] = Q.to(sim.qpos.dtype)
                sim.qvel[r, self.va[k]:self.va[k] + 6] = torch.cat([vel, torch.zeros_like(vel)], 1).to(sim.qvel.dtype)

    def frame(self, i):
        q = self.w.sim.qpos[i].float()
        f = self.w.frame(i) + [round(float(q[a + k]), 3) for a in self.qa for k in range(3)]
        return f + (self.task.parts_now(i) if hasattr(self.task, "parts_now") else [])

    def run(self, pi, steps, note, film=(), hit=None, lag=None, load=None, strength=None, shove=None, seed=77, still=False):
        """everybody goes; how far, whether they got there, whether they fell, and the energy they took"""
        w, n, dev = self.w, self.n, self.dev
        torch.manual_seed(seed)
        w.reset(self.all)
        w.look()
        w.limit[:] = 10 ** 6
        if strength is not None:
            w.drive.peak *= strength[:, None]
        if load is not None:
            f = torch.zeros(n, 3, device=dev)
            f[:, 2] = -9.81 * load
            w.sim.set_force(self.torso, f)
        g = torch.Generator().manual_seed(seed + 1)
        dirs = (2 * math.pi * torch.rand(n, 16, generator=g)).to(dev)
        spot, nxt = torch.tensor(STATIONS + [1e9], device=dev), torch.zeros(n, dtype=torch.long, device=dev)
        when, how = (100 + 200 * torch.rand(n, generator=g)).long().to(dev), (2 * math.pi * torch.rand(n, generator=g)).to(dev)
        going, there = torch.ones(n, dtype=torch.bool, device=dev), torch.zeros(n, dtype=torch.bool, device=dev)
        x0 = w.s.pos[:, 0].clone()
        far = x0.clone()
        E, T, off, drift = torch.zeros(n, device=dev), torch.zeros(n, device=dev), torch.zeros(n, device=dev), torch.zeros(n, device=dev)
        frames, seen, stop, queue = {i: [] for i in film}, {i: [] for i in film}, {}, None
        for t in range(steps):
            if hit is not None:
                v = mv(w.L["R"], w.s.vb)[:, 0].clamp(min=0)
                due = (w.s.pos[:, 0] + v * TAU >= spot[nxt]) & going & (hit > 0)
                rows = due.nonzero().flatten()
                if rows.numel():
                    k = nxt[rows]
                    self.fire(rows, k % len(self.shots), dirs[rows, k], hit[rows])
                    nxt[rows] += 1
            if shove is not None:
                k = (when == t) * shove
                if bool((k > 0).any()):
                    w.sim.kick(torch.stack([torch.cos(how) * k, torch.sin(how) * k], -1))
            o, _ = w.observe()
            a = pi(o)
            if lag is not None:
                queue = [a] * 5 if queue is None else [a] + queue[:4]
                a = torch.stack(queue)[lag, self.all]
            w.step(a)
            gf = going.float()
            tau = w.sim.tq.float()[:, :NJ]
            E += (tau * w.s.jv).clamp(min=0).sum(-1) * gf * DT
            T += gf * DT
            vx = mv(w.L["R"], w.s.vb)[:, 0]
            off += (vx - w.cmd[:, 0]).abs() * gf * DT
            drift = torch.where(going, torch.maximum(drift, (w.s.pos[:, 0] - x0).abs()), drift)
            far = torch.where(going, torch.maximum(far, w.s.pos[:, 0]), far)
            fell = self.task.fallen(w.s, w.L, w.aux) | ~torch.isfinite(w.sim.qpos.float()).all(-1)
            end = (w.s.pos[:, 0] > self.finish) & (not still)
            there |= going & end & ~fell
            going &= ~(fell | end)
            if t % 2 == 0:
                for i in film:
                    if i not in stop and not bool(going[i]):
                        stop[i] = t
                    if i not in stop or t < stop[i] + 50:
                        frames[i].append(self.frame(i))
                        seen[i].append(self.task.seen(i))
            if t % 100 == 0:
                note("%d of %d still going" % (int(going.sum()), n))
                if not bool(going.any()) and all(t >= x + 50 for x in stop.values()):
                    break
        w.sim.set_force(self.torso, torch.zeros(n, 3, device=dev))
        return dict(far=far, there=there, up=going | there, energy=E, time=T, off=off / T.clamp(min=0.02), drift=drift, dist=(far - x0).clamp(min=0.01), frames=frames, seen=seen)

    def close(self):
        del self.w
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()


def score(R, s, finish):
    k, n = int(R["there"][s].sum()), int(R["there"][s].numel())
    return {"attempts": n, "finish_pct": round(100 * k / n, 1), "ci": wilson(k, n), "distance_m": round(float(R["far"][s].clamp(0, finish).mean()), 2), "progress_pct": round(100 * float(R["far"][s].clamp(0, finish).mean()) / finish, 1),
            "energy_j_m": round(float(R["energy"][s].sum() / R["dist"][s].sum()), 1), "speed_mps": round(float(R["dist"][s].sum() / R["time"][s].sum()), 2)}


def by_object(R, props, finish):
    far = R["far"].cpu()
    out = []
    for p in props:
        came, past = int((far >= p["from"] - 0.4).sum()), int((far >= min(finish, p["to"] + 0.4)).sum())
        out.append({"title": p["title"], "reached": came, "passed": past, "pass_pct": round(100 * past / came, 1) if came else None})
    return out


# ── ground that moves (the G1's, after g1ground) ─────────────────────────────────────────────────────────────────────
WID = 1.9
AMP = {"bridge": [0, 0.12, 0.20, 0.28, 0.32], "stairs": [0, 0.04, 0.06, 0.08, 0.10], "tilt": [0, 8.0, 12.0, 16.0, 20.0], "uneven": [0, 0.03, 0.05, 0.07, 0.09], "slide": [0, 0.10, 0.16, 0.22, 0.28]}
PERIOD = {"bridge": [4, 4.0, 2.8, 2.0, 1.6], "stairs": [3, 3.0, 2.2, 1.6, 1.3], "tilt": [3, 3.0, 2.2, 1.7, 1.4], "uneven": [1, 1, 1, 1, 1], "slide": [2, 2.2, 1.6, 1.3, 1.1]}
WORDS = {"bridge": "Bridge that rises and sinks", "stairs": "Stairs with moving steps", "tilt": "Plates that roll sideways", "uneven": "Stairs of uneven steps", "slide": "Plates that slide sideways"}


def layout():
    P, S = [], []
    L, Z, x = 2.0, 0.36, 1.6
    far = L * math.cos(math.asin((Z + AMP["bridge"][-1]) / L))
    P += [("bridge", "rampup", x, L, Z, 0.0), ("bridge", "lift", x + far + 0.6, 1.2, Z, 0.0), ("bridge", "rampdn", x + 2 * far + 1.2, L, Z, 0.0)]
    S.append(("bridge", x, x + 2 * far + 1.2))
    for name, x in (("stairs", 8.0), ("uneven", 15.6)):
        a = x
        for k in range(1, 4):
            P.append((name, "lift", x + 0.19, 0.38, 0.11 * k, 1.9 * k))
            x += 0.38
        P.append((name, "lift", x + 0.45, 0.9, 0.44, 1.9 * 4))
        x += 0.9
        for k in range(3, 0, -1):
            P.append((name, "lift", x + 0.19, 0.38, 0.11 * k, 1.9 * (8 - k)))
            x += 0.38
        S.append((name, a, x))
        if name == "stairs":
            x = 12.3
            for k in range(2):
                P.append(("tilt", "roll", x + 0.6, 1.2, 0.20, math.pi * k))
                x += 1.2
            S.append(("tilt", 12.3, x))
    x = 20.2
    for k in range(3):
        P.append(("slide", "slide", x + 0.4, 0.8, 0.06, math.pi * k))
        x += 0.8
    S.append(("slide", 20.2, x))
    return P, sorted(S, key=lambda s: s[1])


PARTS, SECTIONS = layout()


def part_xml(wb):
    for i, (sec, kind, x, L, z, _) in enumerate(PARTS):
        ax, jt, at, h = {"lift": ("0 0 1", "slide", (0, 0), 0.3), "rampup": ("0 -1 0", "hinge", (L / 2, 0), 0.05), "rampdn": ("0 1 0", "hinge", (-L / 2, 0), 0.05),
                         "roll": ("1 0 0", "hinge", (0, 0), 0.05), "slide": ("0 1 0", "slide", (0, 0), 0.3)}[kind]
        b = ET.SubElement(wb, "body", name="part_%d" % i, pos="%g 0 %g" % (x, 0.0 if kind.startswith("ramp") else z), gravcomp="1")
        ET.SubElement(b, "joint", name="part_%d_j" % i, type=jt, axis=ax, damping="0", armature="0", frictionloss="0", limited="false")
        ET.SubElement(b, "geom", name="part_%d_g" % i, type="box", pos="%g 0 %g" % (at[0], -h), size="%g %g %g" % (L / 2, WID / 2, h), mass="1000", contype="0", conaffinity="1", friction="1 0.005 0.0001", condim="3")


class GroundTask(C.CourseTask):
    name, tall = "ground", 0.055

    def __init__(self, level):
        super().__init__(extra_scene={"extra": part_xml})
        self.props_, self.finish, self.level = [], 24.0, level

    def attach(self, w):
        super().attach(w)
        dev, m = self.dev, w.m
        self.qa = [int(m.joint("part_%d_j" % i).qposadr[0]) for i in range(len(PARTS))]
        self.va = [int(m.joint("part_%d_j" % i).dofadr[0]) for i in range(len(PARTS))]
        T = lambda v: torch.tensor(v, device=dev, dtype=torch.float32)   # noqa: E731
        lv = self.level.to(dev)
        self.amp, self.om = torch.stack([T(AMP[p[0]])[lv] for p in PARTS], 1), torch.stack([2 * math.pi / T(PERIOD[p[0]])[lv] for p in PARTS], 1)
        self.shift = T([p[5] for p in PARTS])
        self.begin = T([next(s[1] for s in SECTIONS if s[0] == p[0]) for p in PARTS]) - 0.8
        self.ptx, self.pl, self.pz, self.kind = T([p[2] for p in PARTS]), T([p[3] for p in PARTS]), T([p[4] for p in PARTS]), [p[1] for p in PARTS]
        self.uneven = torch.tensor([p[0] == "uneven" for p in PARTS], device=dev)
        g = torch.Generator().manual_seed(4321)
        self.ph = (2 * math.pi * torch.rand(w.n, 1, generator=g)).to(dev)
        self.rnd = (2 * torch.rand(w.n, len(PARTS), generator=g) - 1).to(dev)
        self.t = torch.full((w.n, len(PARTS)), -1.0, device=dev)
        self.q = self.where(self.t)
        c = self.course
        x = torch.arange(c.nx, device=dev) * c.RES + c.X0
        z = torch.zeros(1, c.nx, device=dev)
        rest = self.q[:1] * 0
        for i, k in enumerate(self.kind):          # the course as it stands still says where the steps are
            rest[:, i] = torch.asin(self.pz[i] / self.pl[i]) if k.startswith("ramp") else 0.0
        z = self.height(x[None], x[None] * 0, rest)[0]
        jump = torch.zeros_like(z, dtype=torch.bool)
        jump[2:] = (z[2:] - z[:-2]).abs() > 0.055
        a, b = int(round(0.55 / c.RES)), int(round(0.35 / c.RES))
        c.steps = torch.nn.functional.max_pool1d(torch.nn.functional.pad(jump.float()[None, None], (b, a)), a + b + 1, 1)[0, 0]
        c.h = self.h
        c.starts = x[(x > -1) & (x < 0)]

    def where(self, t):
        e = (t.clamp(0, 0.6) / 0.6)
        e = e * e * (3 - 2 * e)
        s = torch.where(self.uneven, self.rnd, e * torch.sin(self.om * t.clamp(min=0) + self.ph + self.shift)) * self.amp
        return torch.stack([torch.asin(((self.pz[i] + s[:, i]) / self.pl[i]).clamp(0, 0.9)) if k.startswith("ramp") else torch.deg2rad(s[:, i]) if k == "roll" else s[:, i] for i, k in enumerate(self.kind)], 1)

    def h(self, x, y):
        return self.height(x, y, self.q) if x.shape[0] == self.w.n and x.dim() == 2 else torch.zeros_like(x)

    def height(self, x, y, Q):
        z = torch.zeros_like(x)
        for i, k in enumerate(self.kind):
            q, px, L = Q[:, i:i + 1], self.ptx[i], self.pl[i]
            on = y.abs() <= WID / 2
            if k == "rampup":
                on, t = on & (x >= px) & (x <= px + L * torch.cos(q)), (x - px) * torch.tan(q)
            elif k == "rampdn":
                on, t = on & (x <= px) & (x >= px - L * torch.cos(q)), (px - x) * torch.tan(q)
            else:
                on = on & ((x - px).abs() <= L / 2)
                t = self.pz[i] + (y * torch.tan(q) if k == "roll" else q if k == "lift" else 0 * q)
            z = torch.where(on, torch.maximum(z, t.expand_as(x)), z)
        return z

    def place(self, w, idx, t):
        self.t[idx] = -1.0
        self.q = self.where(self.t)
        return super().place(w, idx, t)

    def put(self, w, q, v):
        s = w.sim
        if hasattr(s, "datas"):
            for i, d in enumerate(s.datas):
                d.qpos[self.qa], d.qvel[self.va] = q[i].cpu().numpy(), v[i].cpu().numpy()
                s.qpos_np[i], s.qvel_np[i] = d.qpos, d.qvel
            s._pull()
        else:
            s.qpos[:, self.qa[0]:self.qa[-1] + 1], s.qvel[:, self.va[0]:self.va[-1] + 1] = q.to(s.qpos.dtype), v.to(s.qvel.dtype)

    def before(self, w):
        t1 = torch.where(self.t >= 0, self.t + DT, torch.where(w.s.pos[:, 0:1] >= self.begin, torch.zeros_like(self.t), self.t))
        q1 = self.where(t1)
        self.put(w, self.q, (q1 - self.q) / DT)
        self.t, self.q = t1, q1

    def parts_now(self, i):
        return [round(x, 4) for x in self.q[i].cpu().tolist()]


def ground_meta():
    return {"finish": 24.0, "parts": [{"section": p[0], "kind": p[1], "x": round(p[2], 3), "length": p[3], "top": round(p[4], 3), "width": WID} for p in PARTS],
            "sections": [{"section": s[0], "title": WORDS[s[0]], "from": round(s[1], 2), "to": round(s[2], 2)} for s in SECTIONS]}


# ── all of it ────────────────────────────────────────────────────────────────────────────────────────────────────────
GO = dict(roll=1.2, step=0.6, walk=0.0)
SKILLS = [("stand", "Stand, and take a shove", dict(roll=0.0, step=0.0, walk=0.0, x=-5.0), 1000, 0.6), ("roll", "Roll at 1.2 m/s", dict(roll=1.2, step=0.6, walk=0.0, x=-8.0), 300, 0.0),
          ("back", "Roll backwards", dict(roll=-0.6, step=0.6, walk=0.0, x=-1.5), 450, 0.0), ("walk", "Walk at 0.5 m/s", dict(roll=0.5, step=0.6, walk=1.0, x=-7.5), 600, 0.0),
          ("skate", "Skate: step while rolling at 1.3 m/s", dict(roll=1.3, step=0.6, walk=1.0, x=-8.5), 320, 0.0)]


def basics(ctx, files, actor, backend, seed=2000, log=print):
    cuda = torch.cuda.is_available() and backend != "cpu"
    big = lambda k: k if cuda else 4          # noqa: E731
    pc = [0.0]

    def note(t):
        pc[0] = min(98.0, pc[0] + 0.9)
        ctx.progress(pc[0], t)
    out = {"format": "atlas.results/1", "kind": "basics", "films": [], "skills": [], "hits": HITS}
    film = lambda id, title, group, world, R, i, **k: out["films"].append(dict(id=id, title=title, group=group, world=world, fps=25, fell=not bool(R["up"][i]), frames=R["frames"][i], seen=R["seen"][i], **k))   # noqa: E731
    # skills
    for key, title, exam, steps, shove in SKILLS:
        A = Arena(files, big(256), seed, backend, log, C.CourseTask(), exam)
        pi = Policy(actor, A.dev)
        A.finish = 99.0
        R = A.run(pi, steps if cuda else 60, note, film=(0,), shove=torch.full((A.n,), shove, device=A.dev) if shove else None, still=True)
        k = int(R["up"].sum())
        out["skills"].append({"key": key, "title": title, "attempts": A.n, "up_pct": round(100 * k / A.n, 1), "ci": wilson(k, A.n), "speed_off_mps": round(float(R["off"].mean()), 3), "drift_m": round(float(R["drift"].mean()), 2) if key == "stand" else None})
        log("%s: %s" % (title, out["skills"][-1]))
        film(key, title, "skills", "course", R, 0)
        A.close()
    # the courses
    for key, new, title in (("course", False, "Obstacle course"), ("new", True, "Course it has never seen")):
        A = Arena(files, big(512), seed + 1, backend, log, C.CourseTask(new=new), GO)
        pi = Policy(actor, A.dev)
        R = A.run(pi, 3000 if cuda else 60, note, film=(0,), shove=torch.full((A.n,), 0.3, device=A.dev))
        out[key] = dict(score(R, slice(None), A.finish), title=title, objects=by_object(R, A.task.course.props, A.finish), finish=A.finish)
        log("%s: %s" % (title, {k: v for k, v in out[key].items() if k != "objects"}))
        film(key, title, "tracks", key, R, 0)
        A.close()
    # traps, level by level
    e = big(128)
    A = Arena(files, e * len(HITS), seed + 2, backend, log, C.CourseTask(extra_scene={"shots": ("ball", "ball", "box")}), GO)
    pi = Policy(actor, A.dev)
    hit = torch.tensor(HITS, dtype=torch.float32, device=A.dev).repeat_interleave(e)
    R = A.run(pi, 3000 if cuda else 60, note, film=[e * i for i in range(1, len(HITS))], hit=hit)
    out["traps"] = [dict(score(R, slice(i * e, i * e + e), A.finish), level=i, hit=h) for i, h in enumerate(HITS)]
    for i in range(1, len(HITS)):
        film("trap%d" % i, "Traps, level %d: hits of %d N·s" % (i, HITS[i]), "traps", "course", R, e * i, shots=3, level=i)
    log("Traps: %s" % [(r["hit"], r["finish_pct"], r["progress_pct"]) for r in out["traps"]])
    A.close()
    # bad conditions
    AX = [("grip", "Slippery ground", "of the grip", [1.0, 0.7, 0.5, 0.35]), ("strength", "Weak motors", "of the strength", [1.0, 0.8, 0.6, 0.4]), ("load", "Extra weight", "kg", [0, 10, 20, 30, 40]), ("lag", "Late commands", "ms late", [0, 20, 40, 60])]
    AX = AX if cuda else AX[1:]
    cells = [(a[0], i, v) for a in AX for i, v in enumerate(a[3])]
    e = big(96)
    A = Arena(files, e * len(cells), seed + 3, backend, log, C.CourseTask(), GO)
    pi = Policy(actor, A.dev)
    V = {k: torch.full((A.n,), d, device=A.dev) for k, d in (("grip", 1.0), ("strength", 1.0), ("load", 0.0), ("lag", 0.0))}
    for c, (k, i, v) in enumerate(cells):
        V[k][c * e:(c + 1) * e] = float(v)
    if cuda:
        A.grip(V["grip"])
    R = A.run(pi, 3000 if cuda else 60, note, lag=(V["lag"] / 20).long(), load=V["load"], strength=V["strength"])
    out["conditions"] = [{"key": a[0], "title": a[1], "unit": a[2], "rows": [dict(score(R, slice(c * e, (c + 1) * e), A.finish), value=v) for c, (k, i, v) in enumerate(cells) if k == a[0]]} for a in AX]
    log("Conditions: %s" % {a["key"]: [(r["value"], r["progress_pct"]) for r in a["rows"]] for a in out["conditions"]})
    A.close()
    # the ground moves
    e = big(128)
    A = Arena(files, e * 5, seed + 4, backend, log, GroundTask(torch.arange(5).repeat_interleave(e)), GO)
    pi = Policy(actor, A.dev)
    R = A.run(pi, 3000 if cuda else 60, note, film=[e * i for i in range(1, 5)])
    far = R["far"].cpu()
    out["ground"] = []
    for i in range(5):
        f = far[i * e:(i + 1) * e]
        out["ground"].append(dict(score(R, slice(i * e, i * e + e), A.finish), level=i, sections=[{"title": WORDS[n], "reached": int((f >= a - 0.4).sum()), "passed": int((f >= b + 0.4).sum())} for n, a, b in SECTIONS]))
        if i:
            film("ground%d" % i, "Moving ground, level %d" % i, "ground", "ground", R, e * i, level=i)
    out["ground_meta"] = ground_meta()
    log("Moving ground: %s" % [(r["level"], r["finish_pct"], r["progress_pct"]) for r in out["ground"]])
    A.close()
    return out


# ── the dance ────────────────────────────────────────────────────────────────────────────────────────────────────────
def perform(w, pi, steps, note, film=(), ghosts=(), strength=None, load=None, shove=None, seed=5, every=2):
    """every robot goes through the move it was given; how long it stays up and how closely it follows"""
    n, dev, T = w.n, w.dev, w.task
    torch.manual_seed(seed)
    w.kicks = False
    w.reset(torch.arange(n, device=dev))
    w.look()
    w.limit[:] = 10 ** 6
    torso = int(w.m.body("torso").id)
    if strength is not None:
        w.drive.peak *= strength[:, None]
    f = torch.zeros(n, 3, device=dev)
    if load is not None:
        f[:, 2] = -9.81 * load
    w.sim.set_force(torso, f)
    going, there = torch.ones(n, dtype=torch.bool, device=dev), torch.zeros(n, dtype=torch.bool, device=dev)
    Z = lambda: torch.zeros(n, device=dev)          # noqa: E731
    secs, sums = Z(), {k: Z() for k in ("arm", "hand", "place")}
    films, gh, stop, track = {i: [] for i in film}, {i: [] for i in ghosts}, {}, []
    for t in range(steps):
        if shove is not None and t % 150 == 75:          # one every 3 seconds
            th = 2 * math.pi * torch.rand(n, device=dev)
            w.sim.kick(torch.stack([torch.cos(th) * shove, torch.sin(th) * shove], -1))
        o, _ = w.observe()
        w.step(pi(o))
        g = going.float()
        secs += g * DT
        for k in sums:
            sums[k] += T.err[k] * g
        if t % 25 == 0:
            m = going.float().sum().clamp(min=1)
            track.append([round(t * DT, 1), round(float(going.float().mean()) * 100, 1), round(float((T.err["hand"] * g).sum() / m), 1)])
        there |= going & T.there(w)
        fell = T.fallen(w.s, w.L, w.aux) | ~torch.isfinite(w.sim.qpos.float()).all(-1)
        going &= ~(fell & ~there) & ~there
        if t % every == 0:
            for i in film:
                if i not in stop and not bool(going[i]):
                    stop[i] = t
                if i not in stop or (t < stop[i] + 60 and not bool(there[i])):
                    films[i].append(w.frame(i))
                    if i in gh:
                        gh[i].append(T.ghost(i))
        if t % 100 == 0:
            note("%d of %d still dancing, %.0f s" % (int(going.sum()), n, t * DT))
            if not bool(going.any()):
                break
    w.sim.set_force(torso, torch.zeros(n, 3, device=dev))
    c = (secs / DT).clamp(min=1)
    return dict(done=there, secs=secs, films=films, ghosts=gh, track=track, **{k: v / c for k, v in sums.items()})


def dance(ctx, files, actor, backend, seed=3000, log=print):
    import atlas_dance as D
    cuda = torch.cuda.is_available() and backend != "cpu"
    pc = [0.0]

    def note(t):
        pc[0] = min(98.0, pc[0] + 0.8)
        ctx.progress(pc[0], t)
    task = D.task(files)
    names = [n for n, _ in task.moves]
    single = [n for n in names if not n.startswith("show") and not n.endswith("-mirror")]
    out = {"format": "atlas.results/1", "kind": "dance", "films": [], "moves": [], "marks": task.marks}
    e = 64 if cuda else 1
    w = World(files, task, e * len(single), 0, seed, backend, log, ncon=24, njmax=110)
    pi = Policy(actor, w.dev)
    R_ = task.ref
    first = {n: R_.start[i] for i, n in enumerate(R_.names)}
    long_ = {n: R_.len[i] for i, n in enumerate(R_.names)}
    task.whole = torch.tensor([first[n] for n in single for _ in range(e)], device=w.dev)
    task.spot = torch.zeros(w.n, 3, device=w.dev)
    r = perform(w, pi, max(long_[n] for n in single) + 5 if cuda else 40, note, film=[i * e for i in range(len(single))], ghosts=[i * e for i in range(len(single))])
    for i, n in enumerate(single):
        s = slice(i * e, i * e + e)
        k = int(r["done"][s].sum())
        out["moves"].append({"key": n, "seconds": round(long_[n] * DT, 1), "attempts": e, "done_pct": round(100 * k / e, 1), "ci": wilson(k, e), **{a + u: round(float(r[a][s].mean()), 1) for a, u in (("arm", "_deg"), ("hand", "_cm"), ("place", "_cm"))}})
        out["films"].append({"id": n, "title": n, "move": n, "group": "moves", "world": "stage", "fps": 25, "fell": not bool(r["done"][i * e]), "frames": r["films"][i * e], "ghost": r["ghosts"][i * e]})
    log("Moves: %s" % [(m["key"], m["done_pct"], m["hand_cm"]) for m in out["moves"]])
    del w
    gc.collect()
    # the whole show, and the show when things go wrong
    CASES = [("clean", "As rehearsed", {}), ("shove", "Shoved every 3 s (0.4 m/s)", {"shove": 0.4}), ("hard", "Shoved hard every 3 s (0.8 m/s)", {"shove": 0.8}), ("weak", "Motors at 70 %", {"strength": 0.7}), ("load", "Carrying 15 kg", {"load": 15.0})]
    e = 64 if cuda else 1
    w = World(files, task, e * len(CASES), 0, seed + 1, backend, log, ncon=24, njmax=110)
    task.whole = torch.full((w.n,), R_.start[0], device=w.dev)
    task.spot = torch.zeros(w.n, 3, device=w.dev)
    V = {k: torch.full((w.n,), d, device=w.dev) for k, d in (("shove", 0.0), ("strength", 1.0), ("load", 0.0))}
    for i, (_, _, c) in enumerate(CASES):
        for k, v in c.items():
            V[k][i * e:(i + 1) * e] = v
    r = perform(w, pi, long_["show"] + 5 if cuda else 40, note, film=[0], ghosts=[0], **V)
    out["show"] = []
    for i, (key, title, _) in enumerate(CASES):
        s = slice(i * e, i * e + e)
        k = int(r["done"][s].sum())
        out["show"].append({"key": key, "title": title, "attempts": e, "done_pct": round(100 * k / e, 1), "ci": wilson(k, e), "seconds": round(float(r["secs"][s].mean()), 1), "of": round(long_["show"] * DT, 1), "hand_cm": round(float(r["hand"][s].mean()), 1), "place_cm": round(float(r["place"][s].mean()), 1)})
    out["films"].insert(0, {"id": "show", "title": "The whole show", "move": "show", "group": "show", "world": "stage", "fps": 25, "fell": not bool(r["done"][0]), "frames": r["films"][0], "ghost": r["ghosts"][0]})
    log("Show: %s" % [(m["title"], m["done_pct"], m["seconds"]) for m in out["show"]])
    return out


def premiere(ctx, files, actor, backend, seed=2027, log=print, before=None, after=None, plan=None):
    """the New Year show (or, with plan, any list of moves): simulated in full, take after take; the first one that stays up to the end is kept"""
    import atlas_dance as D
    cuda = torch.cuda.is_available() and backend != "cpu"
    task = D.task(files, before=before, after=after, plan=plan)
    takes = 64 if cuda else 1
    w = World(files, task, takes, 0, seed, backend, log, ncon=24, njmax=110)
    pi = Policy(actor, w.dev)
    start = task.moves[0][1].p[0]
    task.whole = torch.full((takes,), task.ref.start[0], device=w.dev)
    task.spot = torch.tensor([[float(start[0]), float(start[1]), 0.0]] * takes, device=w.dev)
    n = task.ref.len[0] + 5 if cuda else 40
    note = lambda t: ctx.progress(50, t)          # noqa: E731
    r = perform(w, pi, n, note, seed=seed)
    good = r["done"].nonzero().flatten().tolist()
    pick = min(good, key=lambda i: float(r["hand"][i])) if good else int(r["secs"].argmax())          # (of those that stay up, the one closest to the dancer)
    log("Takes that stay up to the end: %d of %d. Take %d is shown." % (len(good), takes, pick + 1))
    hands = float(r["hand"][pick])
    r = perform(w, pi, n, note, film=[pick], ghosts=[pick], seed=seed, every=1)          # (the same draws again, now filmed)
    films, gh = r["films"][pick], r["ghosts"][pick]
    m = min(len(films), len(gh))
    return {"format": "atlas.show/1", "fps": 50, "marks": task.marks, "beat": D.BEAT, "seconds": round(m / 50, 2), "takes": takes, "takes_ok": len(good), "take": pick + 1,
            "fell": [not bool(r["done"][pick])], "hand_cm": round(hands, 1), "button": D.button_place(task.moves[0][1]) if not plan else None, "plan": plan or "",
            "robots": [films[:m]], "ghost": [gh[:m]]}
