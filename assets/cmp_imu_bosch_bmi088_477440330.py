# ── EsaSim block ──────────────────────────────────────────────────────
# IMU · Bosch BMI088 (ws-imu-bosch-bmi088) · version 3 · sensor, Python: class Component(Sensor)
# Bosch Sensortec BMI088
# 6-axis IMU (gyro + accelerometer) with the robot's attitude filter: angular speed and tilt as the firmware reports them.
# Workspace: Gianluca De Novi's workspace · Author: Gianluca De Novi
# Saved: 2026-12-03
#
# A part: it runs inside the blocks that hold it (ctx.parts["name"] there), batched over the copies of a robot.
# Settings self.s["key"] (in a Component), or the settings given to the functions
#   gyro_range  number    Gyro range = 2000 deg/s (datasheet)
#   accel_range number    Accelerometer range = 24 g (datasheet)
#   gyro_noise_density number    Gyro noise density = 0.014 deg/s/√Hz (datasheet)
#   accel_noise_density number    Accelerometer noise density = 175 µg/√Hz (datasheet)
#   gyro_zero_offset number    Gyro zero offset = 1 deg/s (datasheet)
#   accel_zero_offset number    Accelerometer zero offset = 20 mg (datasheet)
#   gyro_bias_instability number    Gyro bias instability = 2 deg/h (datasheet)
#   accel_bias_instability number    Accelerometer bias instability = 30 µg (measured)
#   bias_averaging_s number    Bias averaging time = 100 s (assumed)
#   gyro_sensitivity_error_pct number    Gyro scale error = 1 % (assumed)
#   accel_sensitivity_error_pct number    Accelerometer scale error = 0.5 % (assumed)
#   cross_axis_deg number    Axis misalignment = 0.5 deg (datasheet)
#   bandwidth_hz number    Filter bandwidth = 116 Hz (assumed)
#   output_rate_hz number    Output rate = 500 Hz (assumed)
#   latency_ms  number    Latency = 1 ms (assumed)
#   mount_pos   text      Mount position (base frame) = "-0.02557, 0, 0.04232" m (datasheet)
#   filter_kp   number    Attitude filter Kp = 1 1/s (assumed)
#   filter_ki   number    Attitude filter Ki = 0.02 1/s² (assumed)
# EsaSim rewrites these lines from the block's definition each time it is saved: change the definition, not them.
# ── end of EsaSim block header ────────────────────────────────────────

"""Bosch Sensortec BMI088 · 6-axis IMU (3-axis gyroscope + 3-axis accelerometer), with the robot's attitude filter.

Settings (self.s): the datasheet's numbers (each with its source in the block's settings), the robot's choices
(bandwidth, output rate, mount) and the attitude filter's gains. Truth it needs: base_ang_vel_b, base_lin_vel_w,
base_quat (see esasim_component.Truth).

What the real part does, and so what this does, per copy of the robot:

    gyro    the base's angular velocity at the mount, x its own scale error and axis misalignment, + its zero offset
            (one per unit, within the datasheet's lifetime spread) + a bias that wanders (bias instability) + white
            noise (noise density x sqrt(bandwidth)), clipped to its range and rounded to its 16-bit steps
    accel   the specific force at the mount (what an accelerometer feels: the acceleration minus gravity, including
            the spin of the mount round the base's centre), with the same kinds of errors
    attitude: the robot does not get its tilt from the chip; its firmware fuses gyro and accel (a Mahony filter here,
            the usual one on legged robots): projected_gravity comes from that filter, so it lags in fast turns,
            leans when the robot accelerates, and drifts in yaw, as on the real robot
    timing: samples at its output data rate, read latency_ms late

Gives: base_ang_vel (rad/s, base frame), projected_gravity (unit vector, base frame), gyro, accel (m/s², base frame),
quat (w x y z, the filter's attitude).
"""
import math

import esasim_component as ec

G = 9.80665


class Component(ec.Sensor):
    gives = ("base_ang_vel", "projected_gravity", "gyro", "accel", "quat")
    needs = ("base_ang_vel_b", "base_lin_vel_w", "base_quat")

    def __init__(self, s, n, dev, dt, g, train, robot):
        import torch
        super().__init__(s, n, dev, dt, g, train, robot)
        d2r = math.pi / 180.0
        bw = float(s["bandwidth_hz"])
        self.g_sigma = ec.white(s["gyro_noise_density"] * d2r, bw)                 # rad/s per sample
        self.a_sigma = ec.white(s["accel_noise_density"] * 1e-6 * G, bw)           # m/s² per sample
        self.g_range = float(s["gyro_range"]) * d2r
        self.a_range = float(s["accel_range"]) * G
        self.g_lsb = self.g_range / 32768.0
        self.a_lsb = self.a_range / 32768.0
        # bias instability as a slow random walk: over the datasheet's averaging time it moves by the instability
        tau = float(s["bias_averaging_s"])
        self.g_walk = float(s["gyro_bias_instability"]) * d2r / 3600.0 / math.sqrt(tau)     # rad/s per sqrt(s)
        self.a_walk = float(s["accel_bias_instability"]) * 1e-6 * G / math.sqrt(tau)
        mp = s.get("mount_pos") or "0, 0, 0"
        self.mount = torch.tensor([float(v) for v in (mp.replace(",", " ").split() if isinstance(mp, str) else mp)][:3], **self.f)
        z = lambda *sh: torch.zeros(n, *sh, **self.f)   # noqa: E731
        self.g_bias, self.a_bias = z(3), z(3)
        self.g_M = torch.eye(3, **self.f).repeat(n, 1, 1)       # scale + misalignment, per unit
        self.a_M = torch.eye(3, **self.f).repeat(n, 1, 1)
        self.q = torch.tensor([1.0, 0, 0, 0], **self.f).repeat(n, 1)    # the filter's attitude
        self.ebias = z(3)                                             # the filter's gyro bias estimate (integral term)
        self.prev_v = None
        self.prev_w = None
        lat = float(s["latency_ms"]) / 1000.0
        self.tm = ec.Timing(n, 16, dt, float(s["output_rate_hz"]), lat, dev)
        self.kp, self.ki = float(s["filter_kp"]), float(s["filter_ki"])
        self.reset(torch.arange(n, device=dev))

    def reset(self, idx):
        import torch
        k = idx.numel()
        if k == 0:
            return
        d2r = math.pi / 180.0
        s = self.s
        # a new unit: its zero offsets, scale errors and misalignment within the datasheet's spread (1 sigma = spread/3)
        self.g_bias[idx] = self.normal(k, 3) * float(s["gyro_zero_offset"]) * d2r / 3.0
        self.a_bias[idx] = self.normal(k, 3) * float(s["accel_zero_offset"]) * 1e-3 * G / 3.0
        for M, sens in ((self.g_M, s["gyro_sensitivity_error_pct"]), (self.a_M, s["accel_sensitivity_error_pct"])):
            mis = float(s["cross_axis_deg"]) * d2r / 3.0
            E = self.normal(k, 3, 3) * mis
            E = E - torch.diag_embed(torch.diagonal(E, dim1=-2, dim2=-1))
            E = E + torch.diag_embed(self.normal(k, 3) * float(sens) / 100.0 / 3.0)
            M[idx] = torch.eye(3, **self.f) + E
        self.ebias[idx] = 0.0

    def update(self, tr):
        import torch
        tr.need(self.needs, "IMU BMI088")
        dt = tr.dt
        fresh = tr.fresh
        q_true = tr.base_quat
        w = tr.base_ang_vel_b
        v = tr.base_lin_vel_w
        if self.prev_v is None:
            self.prev_v, self.prev_w = v.clone(), w.clone()
        self.prev_v[fresh], self.prev_w[fresh] = v[fresh], w[fresh]
        # the specific force at the mount, in the base's frame: (a - g) + alpha x r + w x (w x r)
        a_w = (v - self.prev_v) / dt
        g_w = torch.tensor([0.0, 0.0, -G], **self.f)
        f_b = ec.quat_rotate_inv(q_true, a_w - g_w)
        alpha = (w - self.prev_w) / dt
        r = self.mount.expand_as(w)
        f_b = f_b + torch.cross(alpha, r, dim=-1) + torch.cross(w, torch.cross(w, r, dim=-1), dim=-1)
        self.prev_v, self.prev_w = v.clone(), w.clone()
        # the bias wanders
        sq = math.sqrt(dt)
        self.g_bias += self.normal(self.n, 3) * self.g_walk * sq
        self.a_bias += self.normal(self.n, 3) * self.a_walk * sq
        gyro = torch.einsum("nij,nj->ni", self.g_M, w) + self.g_bias + self.normal(self.n, 3) * self.g_sigma
        acc = torch.einsum("nij,nj->ni", self.a_M, f_b) + self.a_bias + self.normal(self.n, 3) * self.a_sigma
        gyro = ec.quantize(gyro.clamp(-self.g_range, self.g_range), self.g_lsb)
        acc = ec.quantize(acc.clamp(-self.a_range, self.a_range), self.a_lsb)
        # the robot's attitude filter (Mahony): a copy that starts again starts level with the truth's tilt
        if bool(fresh.any()):
            self.q[fresh] = q_true[fresh]
            self.ebias[fresh] = 0.0
        a_n = acc / acc.norm(dim=-1, keepdim=True).clamp(min=1e-6)
        up = ec.quat_rotate_inv(self.q, torch.tensor([0.0, 0.0, 1.0], **self.f).expand(self.n, 3))   # where "up" should read
        e = torch.cross(a_n, up, dim=-1)
        # trust the accelerometer only near 1 g (a robot that lands hard is not tilting)
        trust = (1.0 - ((acc.norm(dim=-1, keepdim=True) / G - 1.0).abs() / 0.3)).clamp(0.0, 1.0)
        e = e * trust
        self.ebias = self.ebias + self.ki * e * dt
        wc = gyro + self.kp * e + self.ebias
        dq = torch.cat([torch.zeros(self.n, 1, **self.f), wc], -1)
        self.q = self.q + 0.5 * ec.quat_mul(self.q, dq) * dt
        self.q = self.q / self.q.norm(dim=-1, keepdim=True)
        pg = ec.quat_rotate_inv(self.q, torch.tensor([0.0, 0.0, -1.0], **self.f).expand(self.n, 3))
        self.tm.push(torch.cat([gyro, pg, gyro, acc, self.q], -1), fresh)
        self.t += dt

    def read(self):
        x = self.tm.get()
        out = {"base_ang_vel": x[:, 0:3], "projected_gravity": x[:, 3:6], "gyro": x[:, 6:9], "accel": x[:, 9:12], "quat": x[:, 12:16]}
        for k, sd in self.extra_noise.items():
            if k in out and sd:
                out[k] = out[k] + (2 * self.uniform(0.0, 1.0, *out[k].shape) - 1) * float(sd)
        return out
