"""Atlas NY27 · SuperMimic: one learned world model of the robot, and a policy improved by backpropagation through imagined steps.

After Liao et al., "SuperMimic: Scaling Humanoid Whole-Body Control with One Differentiable World Model" (arXiv 2610.28480);
from the G1 Obstacle Course's re-implementation, made general: a Task says what the robot senses, what it is paid for and
when it has fallen, as pure functions of its state, so the very same code scores real steps in MuJoCo and imagined ones.

    World       n robots in MuJoCo (Warp on NVIDIA, plain MuJoCo on a CPU) doing a Task; the first n_test run its test
    SuperMimic  gather real steps, fit the world model on 8-step sequences, improve the policy through 24 imagined steps
    train()     the loop, its figures and clips for the dashboard
"""
import collections
import copy
import gc
import json
import math
import os
import time

import torch
import torch.nn as nn
import torch.nn.functional as F

import rl_sim
from atlas_body import ALL, DT, NJ, SUB, S, Body, Drive, build, mv, qexp, qmul, rotmat, tmv

ACT = 5.0
NS = 3 + 4 + 3 + 3 + NJ + NJ
ND = 2 * (6 + NJ)


class World:
    """n robots doing a task"""

    def __init__(self, files, task, n, n_test=0, seed=1, backend="auto", log=print, ncon=40, njmax=200):
        torch.manual_seed(seed)
        self.m, home = build(files, **task.scene())
        self.sim, self.label = rl_sim.make_sim(self.m, n, SUB, backend, log=log, cpu_max=512, nconmax=ncon, njmax=njmax)
        self.n, self.dev, self.log = self.sim.n, self.sim.tdev, log
        n = self.n
        self.nt = min(n_test, n)
        self.body = Body(self.m, home, self.dev)
        self.task = task
        A = lambda k: torch.tensor([int(getattr(self.m.joint(j), k)[0]) for j in ALL], device=self.dev)   # noqa: E731
        self.jq, self.jv = A("qposadr"), A("dofadr")
        self.drive = Drive(self.m, n, self.dev, self.body.default_all)
        self.sim.attach_drive(self.drive, self.jq, self.jv)
        z = lambda *s: torch.zeros(n, *s, device=self.dev)   # noqa: E731
        self.test = torch.arange(n, device=self.dev) < self.nt
        self.a_prev, self.steps, self.push_at, self.ret = z(NJ), z().long(), z().long(), z()
        self.limit = z().long() + 1000
        self.q0 = torch.zeros(self.m.nq, device=self.dev)
        self.q0[3] = 1.0
        for i in range(self.m.njnt):
            if self.m.jnt_type[i] == 0 and i > 0:          # projectiles wait beside the track
                a = int(self.m.jnt_qposadr[i])
                self.q0[a:a + 7] = torch.tensor(self.m.qpos0[a:a + 7].tolist())
        self.q0[self.jq] = self.body.default_all
        self.tick, self.noisy, self.kicks = 0, True, True
        task.attach(self)
        self.aux = z(task.naux)
        self.reset(torch.arange(n, device=self.dev))
        self.look()

    def state(self):
        s = self.sim
        q, v = torch.nan_to_num(s.qpos.float()), torch.nan_to_num(s.qvel.float()).clamp(-60, 60)
        quat = F.normalize(q[:, 3:7] + torch.tensor([1e-9, 0, 0, 0], device=self.dev), dim=-1)
        return S(q[:, 0:3].clone(), quat, tmv(rotmat(quat), v[:, 0:3]), v[:, 3:6].clone(), q[:, self.jq[:NJ]], v[:, self.jv[:NJ]])

    def look(self):
        self.s = self.state()
        self.L = self.task.look(self.s, self.aux)
        self.cmd = self.task.command(self.s, self.L, self.aux)

    def reset(self, idx):
        k = idx.numel()
        if k == 0:
            return
        t = self.test[idx]
        self.drive.vary(idx)
        it = idx[t]
        if it.numel():
            self.drive.vary(it, 0.0)
        q, qv, aux = self.task.place(self, idx, t)
        full, fv = self.q0.repeat(k, 1), torch.zeros(k, self.m.nv, device=self.dev)
        full[:, :7], full[:, self.jq] = q[:, :7], q[:, 7:]
        fv[:, :6], fv[:, self.jv] = qv[:, :6], qv[:, 6:]
        self.drive.target[idx] = self.drive.prev[idx] = q[:, 7:]
        self.sim.set_rows(idx, full, fv, torch.zeros(k, self.m.nu, device=self.dev))
        self.aux[idx] = aux
        self.a_prev[idx] = 0.0
        self.steps[idx], self.ret[idx] = 0, 0.0
        self.limit[idx] = self.task.limit(aux, t)
        self.push_at[idx] = (100 + 700 * torch.rand(k, device=self.dev)).long()

    def ctx(self):
        d = self.drive
        return torch.cat([(d.kp / d.kp0 - 1)[:, :NJ] * 5, (d.kd / d.kd0 - 1)[:, :NJ] * 5, (d.peak / d.peak0 - 1)[:, :NJ] * 5, d.delay.float()[:, None] - 1], -1)

    def observe(self):
        o = self.task.obs(self.s, self.L, self.cmd, self.a_prev, self.aux)
        c = self.task.critic(o, self.s, self.L, self.aux)
        if not self.noisy:
            return o, c
        return torch.where(self.test[:, None], o, self.task.noise(o)), c

    def act(self, a):
        """actions to motor targets (the policy's joints), and the head and wrists by their own controllers"""
        tq = self.body.targets(a, self.s.q)
        self.drive.command(torch.cat([tq, self.task.extra(self.aux, self.n)], -1))

    def step(self, act):
        a = torch.nan_to_num(act).clamp(-ACT, ACT)
        s0, L0, cmd = self.s, self.L, self.cmd
        self.act(a)
        pushed = torch.zeros(self.n, dtype=torch.bool, device=self.dev)
        if self.kicks:
            pushed = (self.steps == self.push_at) & ~self.test
            if bool(pushed.any()):
                th = 2 * math.pi * torch.rand(self.n, device=self.dev)
                k = (0.1 + self.task.push * torch.rand(self.n, device=self.dev)) * pushed
                self.sim.kick(torch.stack([torch.cos(th) * k, torch.sin(th) * k], -1))
        self.task.before(self)
        self.sim.step()
        self.steps += 1
        self.tick += 1
        ap = self.a_prev
        self.aux = self.task.advance(self.aux)
        self.look()
        broken = ~torch.isfinite(self.sim.qpos.float()).all(-1) | (self.s.jv.abs().amax(-1) >= 59.9)
        fall = self.task.fallen(self.s, self.L, self.aux) | broken
        rew, T = self.task.reward(s0, L0, self.s, self.L, a, ap, cmd, self.aux, fall.float(), parts=True)
        rew = torch.nan_to_num(rew).clamp(-6, 1)
        self.a_prev = a
        self.ret += rew
        self.there = self.task.there(self) & ~fall
        over = (self.there | (self.steps >= self.limit)) & ~fall
        return rew, fall | over, over, T, pushed | broken

    def frame(self, i):
        """what a picture of robot i needs: place, attitude, and all its joints in the order of ALL"""
        q = self.sim.qpos[i].float()
        return [round(x, 4) for x in torch.cat([q[:7], q[self.jq]]).cpu().tolist()]


# ── learning ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def net(i, sizes, o, act=nn.ELU, norm=False):
    L, d = [], i
    for h in sizes:
        L += [nn.Linear(d, h)] + ([nn.LayerNorm(h)] if norm else []) + [act()]
        d = h
    return nn.Sequential(*L, nn.Linear(d, o))


def integrate(s, R, d):
    """the next state from the velocity changes and the small corrections of the poses"""
    dv, dw, dj, cp, cr, cq = d.split((3, 3, NJ, 3, 3, NJ), -1)
    v0, v1 = mv(R, s.vb), mv(R, s.vb + dv)
    pos = s.pos + DT * 0.5 * (v0 + v1) + mv(R, cp)
    wb, jv = s.wb + dw, s.jv + dj
    quat = F.normalize(qmul(s.quat, qexp(DT * 0.5 * (s.wb + wb) + cr)), dim=-1)
    return S(pos, quat, tmv(rotmat(quat), v1), wb, s.q + DT * 0.5 * (s.jv + jv) + cq, jv)


def differentiate(s, R, n):
    v0, v1 = mv(R, s.vb), mv(rotmat(n.quat), n.vb)
    dv, dw, dj = tmv(R, v1) - s.vb, n.wb - s.wb, n.jv - s.jv
    cp = tmv(R, n.pos - s.pos - DT * 0.5 * (v0 + v1))
    dq = qmul(s.quat * torch.tensor([1.0, -1, -1, -1], device=s.quat.device), n.quat)
    cr = 2 * dq[:, 1:] * torch.sign(dq[:, :1]) - DT * 0.5 * (s.wb + n.wb)
    return torch.cat([dv, dw, dj, cp, cr, n.q - s.q - DT * 0.5 * (s.jv + n.jv)], -1)


class Scale:
    """running mean and variance, kept in place (recorded GPU graphs read these very tensors)"""

    def __init__(self, n, dev):
        self.mean, self.var, self.count = torch.zeros(n, device=dev), torch.ones(n, device=dev), torch.full((), 1e-4, device=dev)

    def update(self, x, w):
        w = (w * torch.isfinite(x).all(-1)).unsqueeze(-1)
        x = torch.nan_to_num(x) * w
        c = w.sum().clamp(min=1)
        m = x.sum(0) / c
        v = (((x - m) * w) ** 2).sum(0) / c
        d, tot = m - self.mean, self.count + c
        self.var.copy_((self.var * self.count + v * c + d * d * self.count * c / tot) / tot)
        self.mean.add_(d * c / tot)
        self.count.copy_(tot)

    def __call__(self, x):
        return ((x - self.mean) / (self.var.sqrt() + 1e-2)).clamp(-5.0, 5.0)


def recorded(fn, warm=3):
    """fn as one recorded CUDA graph"""
    for _ in range(warm):
        fn()
    torch.cuda.synchronize()
    g = torch.cuda.CUDAGraph()
    with torch.cuda.graph(g):
        out = fn()

    def play():
        g.replay()
        return out
    return play


def guard(m, top):
    """gradients that are not numbers become none; the rest are kept to a length"""
    g = [p.grad for p in m.parameters()]
    n = torch.sqrt(sum((x.float() ** 2).sum() for x in g))
    k = torch.nan_to_num(top / (n + 1e-6), nan=0.0, posinf=0.0).clamp(max=1.0) * torch.isfinite(n)
    for x in g:
        x.copy_(torch.nan_to_num(x) * k)
    return n


CFG = dict(lr=3e-4, wm_lr=3e-4, wm_width=1024, wm_batch=1024, wm_steps=8, wm_updates=2, pi_updates=1, batch=1024, horizon=24, env_steps=1, buffer_steps=300, warmup=60,
           warmup_fits=300, critic_updates=4, noise=(0.05, 0.35), gamma=0.99, actor=(512, 256, 128))


class SuperMimic:
    def __init__(self, w, cfg, start=None):
        self.w, self.t, self.c = w, w.task, cfg
        dev, t = w.dev, w.task
        self.cuda = dev.type == "cuda"
        self.actor = net(t.nobs, cfg["actor"], NJ).to(dev)
        with torch.no_grad():
            self.actor[-1].weight.mul_(0.01)
            self.actor[-1].bias.zero_()
        self.critic = net(t.ncrit, (256, 256, 128), 1).to(dev)
        W = cfg["wm_width"]
        self.wm = net(t.nwm, (W, W, W), ND, act=nn.SiLU, norm=True).to(dev)
        with torch.no_grad():
            self.wm[-1].weight.mul_(0.05)
            self.wm[-1].bias.zero_()
        self.lr = {k: torch.tensor(float(cfg[k]), device=dev) for k in ("lr", "wm_lr")}
        A = lambda ps, lr: torch.optim.Adam(list(ps), lr=lr, betas=(0.9, 0.95), capturable=self.cuda, fused=self.cuda)   # noqa: E731
        self.oa, self.oc, self.ow = A(self.actor.parameters(), self.lr["lr"]), A(self.critic.parameters(), self.lr["lr"]), A(self.wm.parameters(), self.lr["wm_lr"])
        self.on, self.cn, self.wn, self.dn = Scale(t.nobs, dev), Scale(t.ncrit, dev), Scale(t.nwm, dev), Scale(ND, dev)
        if start:                       # go on from a saved policy, with the world model and critic it had
            self.load(start)
        k = w.n - w.nt
        self.k, self.cap = k, cfg["buffer_steps"]
        self.nctx = 3 * NJ + 1
        self.B = torch.zeros(self.cap, k, NS + 2 * NJ + self.nctx + t.naux + 2, device=dev)
        self.head = self.size = self.it = 0
        self.old, self.have = torch.zeros((), device=dev), torch.ones((), device=dev)
        self.sig = torch.exp(torch.linspace(math.log(cfg["noise"][0]), math.log(cfg["noise"][1]), k, device=dev))[torch.randperm(k, device=dev), None]
        self.amp = dict(device_type=dev.type, dtype=torch.bfloat16, enabled=self.cuda, cache_enabled=False)
        self.stats, self.ms, self.play, self.frac = {}, collections.defaultdict(float), {}, 0.0
        self.o = w.observe()

    # what is kept of a training, to use or to go on
    def policy(self):
        return {"net": copy.deepcopy(self.actor).cpu().state_dict(), "mean": self.on.mean.cpu().clone(), "std": self.on.var.sqrt().cpu().clone() + 1e-2, "sizes": list(self.c["actor"]), "nobs": self.t.nobs}

    def everything(self):
        half = lambda n: {k: v.detach().float().cpu().clone() for k, v in n.state_dict().items()}   # noqa: E731
        sc = lambda s: [s.mean.cpu().clone(), s.var.cpu().clone(), s.count.cpu().clone()]   # noqa: E731
        return {"actor": half(self.actor), "critic": half(self.critic), "wm": half(self.wm), "on": sc(self.on), "cn": sc(self.cn), "wn": sc(self.wn), "dn": sc(self.dn)}

    def load(self, st):
        for k, n in (("actor", self.actor), ("critic", self.critic), ("wm", self.wm)):
            n.load_state_dict(st[k])
        for k in ("on", "cn", "wn", "dn"):
            s = getattr(self, k)
            s.mean.copy_(st[k][0]), s.var.copy_(st[k][1]), s.count.fill_(min(float(st[k][2]), 2e7))

    def pi(self, o):
        with torch.autocast(**self.amp):
            return self.actor(self.on(o)).float()

    def V(self, c):
        with torch.autocast(**self.amp):
            return self.critic(self.cn(c)).squeeze(-1).float()

    def dscale(self):
        return self.dn.var.sqrt() + 1e-5

    def dyn(self, s, L, a, ap, ctx):
        with torch.autocast(**self.amp):
            d = self.wm(self.wn(self.t.wm_in(s, L, a, ap, ctx))).float()
        return integrate(s, L["R"], d * self.dscale())

    def unpack(self, x):
        p = x.split((3, 4, 3, 3, NJ, NJ, NJ, NJ, self.nctx, self.t.naux, 2), -1)
        return S(*p[:6]), p[6], p[7], p[8], p[9], p[10]

    def gather(self, steps, after):
        w, k = self.w, self.w.nt
        with torch.no_grad():
            for _ in range(steps):
                o, c = self.o
                a = self.pi(o)
                a[k:] += self.sig * torch.randn_like(a[k:])
                a = a.clamp(-ACT, ACT)
                s0, L0, ap, ctx = w.s, w.L, w.a_prev, w.ctx()
                pre = torch.cat([torch.cat(list(s0), -1), a, ap, ctx, w.aux], -1)[k:]
                rew, done, tout, T, bad = w.step(a)
                if self.it < 2000 or self.it % 16 == 0:
                    u = (~(done | bad)).float()
                    u[:k] = 0
                    self.on.update(o, u), self.cn.update(c, u)
                    self.wn.update(self.t.wm_in(s0, L0, a, ap, ctx), u)
                    self.dn.update(differentiate(s0, L0["R"], w.s), u)
                self.B[self.head] = torch.cat([pre, done[k:, None].float(), bad[k:, None].float()], -1)
                self.head = (self.head + 1) % self.cap
                self.size = min(self.cap, self.size + 1)
                after(rew, done, T)
                self.o = w.observe()
            self.old.fill_(self.head if self.size == self.cap else 0)
            self.have.fill_(self.size)

    def rows(self, n, ahead):
        t = self.old + torch.floor(torch.rand(n, device=self.w.dev) * (self.have - ahead))
        return t.long(), torch.randint(0, self.k, (n,), device=self.w.dev)

    def fit_model(self, K):
        n = self.c["wm_batch"]
        t, e = self.rows(n, K)
        seq = self.B[(t[:, None] + torch.arange(K + 1, device=t.device)) % self.cap, e[:, None]]
        self.ow.zero_grad(set_to_none=True)
        s, _, _, _, aux, _ = self.unpack(seq[:, 0])
        alive = torch.ones(n, device=t.device)
        w = self.dscale()
        loss, one, i6 = 0.0, None, 6 + NJ
        for i in range(K):
            _, a, ap, ctx, aux, fl = self.unpack(seq[:, i])
            tgt, *_ = self.unpack(seq[:, i + 1])
            alive = alive * (1 - fl[:, 0]) * (1 - fl[:, 1])
            s = self.dyn(s, self.t.ground(s), a, ap, ctx)
            nw = self.t.body.nw
            e_ = torch.cat([(s.vb - tgt.vb) / w[0:3], (s.wb - tgt.wb) / w[3:6], (s.jv - tgt.jv) / w[6:i6],
                            (s.pos - tgt.pos) / 0.004, (rotmat(s.quat) - rotmat(tgt.quat)).flatten(1) / 0.01, (s.q - tgt.q)[:, nw] / 0.01], -1)
            l = F.smooth_l1_loss(e_, torch.zeros_like(e_), reduction="none", beta=1.0).mean(-1)
            loss = loss + (l * alive).sum() / alive.sum().clamp(min=1)
            if one is None:
                dj = ((s.jv - tgt.jv) ** 2).detach()
                one = 1 - (dj * alive[:, None]).sum() / ((w[6:i6] ** 2) * alive[:, None]).sum().clamp(min=1e-9)
        loss = loss / K
        loss.backward()
        guard(self.wm, 1.0)
        self.ow.step()
        return {"wm_loss": loss.detach(), "wm_fit": one}

    def improve(self):
        """the policy, by backpropagation through H imagined steps; then the critic on what was imagined"""
        c, T = self.c, self.t
        H, n, g_ = c["horizon"], c["batch"], c["gamma"]
        t, e = self.rows(n, 1)
        self.oa.zero_grad(set_to_none=True), self.oc.zero_grad(set_to_none=True)
        s, _, ap, ctx, aux, _ = self.unpack(self.B[t % self.cap, e])
        frozen = list(self.wm.parameters()) + list(self.critic.parameters())
        for p in frozen:
            p.requires_grad_(False)
        L = T.look(s, aux)
        cmd = T.command(s, L, aux)
        o = T.obs(s, L, cmd, ap, aux)
        live, ret = torch.ones(n, device=o.device), 0.0
        C, Rw, D = [T.critic(o, s, L, aux).detach()], [], []
        for i in range(H):
            a = self.pi(T.noise(o)).clamp(-ACT, ACT)
            s1 = self.dyn(s, L, a, ap, ctx)
            aux = T.advance(aux)
            L1 = T.look(s1, aux)
            d = T.fall_soft(s1, L1, aux)
            rw = T.reward(s, L, s1, L1, a, ap, cmd, aux, d)
            ret = ret + (g_ ** i) * live * rw
            live = live * (1 - d)
            s, L, ap = s1, L1, a
            cmd = T.command(s, L, aux)
            o = T.obs(s, L, cmd, ap, aux)
            cr = T.critic(o, s, L, aux)
            C.append(cr.detach()), Rw.append(rw.detach()), D.append(d.detach())
        ret = ret + (g_ ** H) * live * self.V(cr)
        loss = -torch.where(torch.isfinite(ret), ret, torch.zeros_like(ret)).mean()
        loss.backward()
        for p in frozen:
            p.requires_grad_(True)
        gn = guard(self.actor, 1.0)
        for p in self.actor.parameters():
            p.grad.clamp_(-0.1, 0.1)
        self.oa.step()
        C, Rw, D = torch.nan_to_num(torch.stack(C)), torch.nan_to_num(torch.stack(Rw)).clamp(-6, 1), torch.nan_to_num(torch.stack(D), nan=1.0)
        with torch.no_grad():
            v = self.V(C.flatten(0, 1)).view(H + 1, n)
            g, G = v[H], []
            for i in reversed(range(H)):
                g = Rw[i] + g_ * (1 - D[i]) * (0.05 * v[i + 1] + 0.95 * g)
                G.insert(0, g)
            G = torch.stack(G).flatten()
        X = C[:H].flatten(0, 1)
        vl = 0.0
        for _ in range(c["critic_updates"]):
            ix = torch.randint(0, H * n, (min(H * n, 8192),), device=o.device)
            l = F.mse_loss(self.V(X[ix]), G[ix])
            self.oc.zero_grad(set_to_none=True)
            l.backward()
            guard(self.critic, 1.0)
            self.oc.step()
            vl = l.detach()
        return {"imagined_return": -loss.detach(), "value_loss": vl, "grad": gn.detach(), "imagined_falls": (1 - live.detach()).mean()}

    def do(self, name, fn):
        t = time.time()
        if not self.cuda:
            self.stats.update(fn())
        else:
            if name not in self.play:
                if name.startswith("fit"):
                    for k in [k for k in self.play if k.startswith("fit")]:
                        del self.play[k]
                gc.collect()
                torch.cuda.empty_cache()
                self.play[name] = recorded(fn)
                torch.cuda.empty_cache()
            self.stats.update(self.play[name]())
        self.ms[name[:3]] += time.time() - t

    def round(self, after, k=20):
        c = self.c
        if self.size < c["warmup"]:
            self.gather(c["warmup"], after)
            for _ in range(c["warmup_fits"]):
                self.do("fit4", lambda: self.fit_model(4))
        self.ms.clear()
        t0 = time.time()
        for _ in range(k):
            t = time.time()
            self.gather(c["env_steps"], after)
            self.ms["sim"] += time.time() - t
            f = max(0.03, 0.5 * (1 + math.cos(math.pi * min(1.0, self.frac))))
            self.lr["lr"].fill_(c["lr"] * f), self.lr["wm_lr"].fill_(c["wm_lr"] * f)
            K = 4 if self.it < 1000 else c["wm_steps"]
            for _ in range(c["wm_updates"]):
                self.do("fit%d" % K, lambda: self.fit_model(K))
            for _ in range(c["pi_updates"]):
                self.do("improve", self.improve)
            self.it += 1
        out = {a: round(float(v), 4) for a, v in self.stats.items()}
        out.update({"ms_" + a: round(1000 * v / k, 1) for a, v in self.ms.items()}, ms=round(1000 * (time.time() - t0) / k, 1))
        return out


class Policy:
    def __init__(self, a, dev):
        self.f = net(a["nobs"], a["sizes"], NJ).to(dev)
        self.f.load_state_dict(a["net"])
        self.m, self.s = a["mean"].to(dev), a["std"].to(dev)

    def __call__(self, o):
        with torch.no_grad():
            return self.f(((o - self.m) / self.s).clamp(-5, 5)).clamp(-ACT, ACT)


class Clip:
    """one test robot, recorded and sent now and then for the dashboard's 3D view"""

    def send(self, ch, d):
        """a picture that cannot be sent never stops the training"""
        while d["frames"]:
            if len(json.dumps(d)) < 58000:
                try:
                    self.ctx.telemetry(ch, d)
                except Exception as e:
                    self.ctx.log("A recording was not sent: %s" % e)
                return
            k = int(len(d["frames"]) * 0.85)
            d["frames"] = d["frames"][-k:]
            if "seen" in d:
                d["seen"] = d["seen"][-(k // 2):]

    def __init__(self, w, ctx, tag, every=12.0, length=170):
        self.w, self.ctx, self.tag, self.every, self.length, self.last, self.fr, self.i = w, ctx, tag, every, length, 0.0, None, 0

    def step(self, done, minutes):
        w = self.w
        if w.nt == 0:
            return
        if self.fr is None:
            if time.time() - self.last < self.every:
                return
            self.sc, self.fr, self.i = [], [], int(torch.randint(0, w.nt, (1,)))
            self.info = w.task.clip_info(w, self.i)
        if w.tick % 2 == 0:
            self.fr.append(w.frame(self.i))
            if hasattr(w.task, "seen") and len(self.fr) % 2 == 1:          # (every other frame: a message holds 60 KB)
                self.sc.append(w.task.seen(self.i))
        if bool(done[self.i]) or len(self.fr) >= self.length:
            if len(self.fr) > 15:
                self.send("clip", dict(self.info, tag=self.tag, minutes=round(minutes, 2), fps=25, fell=bool(done[self.i]) and not bool(w.there[self.i]), frames=self.fr, **({"seen": self.sc} if self.sc else {})))
                self.last = time.time()
            self.fr = None


PACE = 316          # rounds of learning a minute on an RTX 3070 with nothing else on it


def train(ctx, files, task, minutes, n=0, seed=1, backend="auto", cfg=None, start=None, tag="atlas", **wk):
    torch.manual_seed(seed)
    torch.set_float32_matmul_precision("high")
    cuda = torch.cuda.is_available() and backend != "cpu"
    n = int(n or (2048 if cuda else 48))
    nt = 128 if n >= 1024 else max(2, n // 8)
    w = World(files, task, n + nt, nt, seed, backend, ctx.log, **wk)
    cfg = dict(CFG, **(cfg or {}))
    A = SuperMimic(w, cfg, start)
    board = task.board(w)
    clip = Clip(w, ctx, tag)
    ctx.log("%d robots learning and %d on test, on %s; %.0f minutes. Senses %d numbers, commands %d motors." % (w.n - nt, nt, w.label, minutes, task.nobs, NJ))
    for ch, d in task.announce().items():
        ctx.telemetry(ch, d)
    left = ctx.time_left() if hasattr(ctx, "time_left") else None
    if left:
        left = max(0.5, left / 60 - 4)
    # the training is counted in rounds of learning, not in minutes: when the GPU is shared it takes longer and learns as much
    rounds = int(cfg.pop("rounds", 0) or minutes * PACE)
    longest = min(3.0 * minutes, left or 1e9)
    ctx.log("%d rounds of learning: %.0f minutes on a free RTX 3070, at most %.0f." % (rounds, rounds / PACE, longest))
    t0, last, said, rows, best, best_st, stopped, env = time.time(), 0.0, 0.0, [], (-1e9,), None, "time", 0

    def after(rew, done, T):
        nonlocal env
        env += w.n
        board.step(w, rew, done, T)
        clip.step(done, (time.time() - t0) / 60)
        if bool(done.any()):
            w.reset(done.nonzero().flatten())
            w.look()

    def result():
        return {"format": "atlas.policy/1", "task": task.name, "joints": ALL[:NJ], "last": A.policy(), "best": best_st or A.policy(), "best_in_training": list(best), "minutes": (time.time() - t0) / 60, "env_steps_m": env / 1e6,
               "updates": A.it, "device": w.label, "robots": w.n - nt, "seed": seed, "stopped": stopped, "config": {k: v for k, v in cfg.items()}, "keep_going": A.everything()}

    # a training that was cut off (a power cut, a lost connection) goes on from the copy it left on this machine
    import hashlib
    names = [m[0] for m in getattr(task, "moves", [])] or [task.name]
    sign = hashlib.sha1(json.dumps([tag, bool(getattr(task, "school", False)), names, rounds, seed]).encode()).hexdigest()
    copy = os.path.join(os.path.expanduser("~"), ".cache", "esasim", "cache", "atlas-policies", "%s.pt" % tag)
    late = bool(cfg.pop("take_finished", False))

    def keep(finished=False):
        try:
            os.makedirs(os.path.dirname(copy), exist_ok=True)
            torch.save(dict(result(), sign=sign, finished=finished, rung=getattr(task, "rung", 0)), copy + ".new")
            os.replace(copy + ".new", copy)
        except OSError as e:
            ctx.log("No safety copy this time: %s" % e)

    if os.path.exists(copy) and time.time() - os.path.getmtime(copy) < 86400:
        try:
            old = torch.load(copy, map_location="cpu", weights_only=False)
        except Exception:          # noqa: BLE001   (half a file is no copy)
            old = {}
        if old.get("sign") == sign and (late or not old.get("finished")):
            A.load(old["keep_going"])
            A.it, env, best, best_st = old["updates"], old["env_steps_m"] * 1e6, tuple(old["best_in_training"]), old["best"]
            t0 -= old["minutes"] * 60
            if getattr(task, "rungs", None) is not None:
                task.climb(old["rung"])
            ctx.log("This training was cut off after %d of %d rounds: it goes on from there." % (A.it, rounds))
        del old

    first, kept = True, time.time()
    while True:
        el = (time.time() - t0) / 60
        if A.it >= rounds or el >= longest:
            stopped = "done" if A.it >= rounds else "time"
            break
        msgs = ctx.messages("control") if hasattr(ctx, "messages") else []
        if any(str((m.get("data") or {}).get("control", "")).lower().startswith("finish") for m in msgs if isinstance(m, dict)):
            stopped = "asked"
            break
        A.frac = max(A.it / rounds, el / longest)
        if hasattr(task, "grow"):
            task.grow(A.it)
        st = A.round(after, 20 if cuda else 2)
        if time.time() - last > max(3.0, el * 60 / 400) or first:
            last, first = time.time(), False
            b, key = board.row(w)
            row = dict(tag=tag, **({"school": True} if getattr(task, "school", False) else {}), minutes=round((last - t0) / 60, 3), of_minutes=round((last - t0) / 60 / max(A.frac, 0.002), 1), progress=round(100 * A.frac, 1), updates=A.it, env_steps_m=round(env / 1e6, 3), steps_per_s=round(env / max(1e-3, last - t0)), **b, **st)
            if cuda:
                row["vram_gb"] = round((torch.cuda.mem_get_info()[1] - torch.cuda.mem_get_info()[0]) / 2 ** 30, 2)
            rows.append(row)
            ctx.telemetry("race", row)
            ctx.progress(min(98, 100 * A.frac), board.words(row))
            if len(rows) < 6 or time.time() - said > 45:
                said = time.time()
                ctx.log(json.dumps({k: v for k, v in row.items() if k not in ("tag", "of_minutes")}))
            if key is not None and key >= best:
                best, best_st = key, A.policy()
            if cuda and time.time() - kept > 180:                    # every three minutes, kept on this machine
                kept = time.time()
                keep()
    if cuda:
        keep(True)
    out = result()
    del A, w
    gc.collect()
    if cuda:
        torch.cuda.empty_cache()
    return out, rows
