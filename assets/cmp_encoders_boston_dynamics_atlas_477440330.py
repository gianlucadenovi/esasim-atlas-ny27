"""Boston Dynamics Atlas (electric) · the joint positions and speeds as the robot reports them (body, hands, wheels), each
through its encoder and gearbox. Boston Dynamics publishes nothing on them: every setting is assumed.

Per copy and per joint: a zero offset (calibration), the encoder's quantisation through the gear (one step is
2 pi / (2^bits x gear ratio) at the joint), the speed as the drive works it out (differences of positions at its loop rate,
through a first-order filter, noisy from the quantisation), and timing (output_rate_hz, latency_ms late).

Where the sensor sits: on the motor before the gearbox (link_side = 0; the robot gives each joint's reduction:
robot={"gear_ratio": [per joint]}) or on the link (link_side = 1). speed_counts_per_rev > 0 rounds the speed to integer
steps; 0 sends it as it is.

Gives: joint_pos (rad), joint_vel (rad/s), in the robot's joint order. The robot says how many: robot={"joints": n}.
"""
import math

import esasim_component as ec


class Component(ec.Sensor):
    gives = ("joint_pos", "joint_vel")
    needs = ("joint_pos", "joint_vel")

    def __init__(self, s, n, dev, dt, g, train, robot):
        import torch
        super().__init__(s, n, dev, dt, g, train, robot)
        self.nj = int(robot.get("joints") or 42)
        if float(s["link_side"]) >= 0.5:
            ratios = [1.0] * self.nj
        else:
            ratios = list(robot.get("gear_ratio") or [])[:self.nj]
            ratios += [float(s["gear_ratio"])] * (self.nj - len(ratios))
        self.step = torch.tensor([2 * math.pi / (2 ** int(s["encoder_bits"]) * float(r)) for r in ratios], **self.f)
        loop_dt = 1.0 / float(s["driver_loop_hz"])
        fc = float(s["velocity_filter_hz"])
        self.v_sigma = self.step / (loop_dt * math.sqrt(6.0)) * math.sqrt(min(1.0, 2 * fc * loop_dt))
        self.alpha = 1.0 - math.exp(-2 * math.pi * fc * dt)
        spc = float(s["speed_counts_per_rev"] or 0)
        self.vstep = torch.tensor([2 * math.pi / spc / float(r) for r in ratios], **self.f) if spc > 0 else None
        self.offset = torch.zeros(n, self.nj, **self.f)
        self.v_f = None
        self.tm = ec.Timing(n, 2 * self.nj, dt, float(s["output_rate_hz"]), float(s["latency_ms"]) / 1000.0, dev)
        self.reset(torch.arange(n, device=dev))

    def reset(self, idx):
        if idx.numel():
            self.offset[idx] = self.normal(idx.numel(), self.nj) * math.radians(float(self.s["zero_offset_deg"])) / 3.0

    def update(self, tr):
        import torch
        tr.need(self.needs, "Atlas joint encoders")
        q, v = tr.joint_pos[:, :self.nj], tr.joint_vel[:, :self.nj]
        if self.v_f is None:
            self.v_f = v.clone()
        self.v_f[tr.fresh] = v[tr.fresh]
        self.v_f = self.v_f + self.alpha * (v - self.v_f)
        pos = torch.round((q + self.offset) / self.step) * self.step
        vel = self.v_f + self.normal(self.n, self.nj) * self.v_sigma
        if self.vstep is not None:
            vel = torch.round(vel / self.vstep) * self.vstep
        self.tm.push(torch.cat([pos, vel], -1), tr.fresh)

    def read(self):
        x = self.tm.get()
        out = {"joint_pos": x[:, :self.nj], "joint_vel": x[:, self.nj:]}
        for k, sd in self.extra_noise.items():
            if k in out and sd:
                out[k] = out[k] + (2 * self.uniform(0.0, 1.0, *out[k].shape) - 1) * float(sd)
        return out
