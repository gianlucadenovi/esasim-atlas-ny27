"""Boston Dynamics Atlas (electric) · its battery, as the robot monitors it.

Published: 4 h of typical use, 2 h with heavy lifting, swapped by the robot itself in under 3 minutes (Boston Dynamics);
70 Samsung SDI 2170 cells, about 1.3 kWh (reported by TheElec). Derived: 14 cells in series x 5 in parallel. The pack's
wiring, resistance and the robot's standing load are not published.

Every control step: power = the joints' mechanical work (what braking gives back returns with regen_efficiency) + the
windings' heat (loss_w_per_nm2 x torque^2) + aux_load_w (computer, sensors, drives' electronics); then charge and voltage
(a typical Li-ion curve less the sag through the pack's resistance).

Gives: battery_v, battery_a, battery_w, soc, minutes_left, low. Truth it needs: joint_tau, joint_vel.
"""
import esasim_component as ec

OCV = [(0.0, 3.00), (0.05, 3.25), (0.10, 3.38), (0.20, 3.50), (0.40, 3.63), (0.60, 3.80), (0.80, 3.98), (1.0, 4.18)]     # V per cell


class Component(ec.Sensor):
    gives = ("battery_v", "battery_a", "battery_w", "soc", "minutes_left", "low")
    needs = ("joint_tau", "joint_vel")

    def __init__(self, s, n, dev, dt, g, train, robot):
        import torch
        super().__init__(s, n, dev, dt, g, train, robot)
        self.series = float(s["cells_in_series"])
        self.e_full = float(s["energy_wh"]) * 3600.0
        self.reserve = float(s["reserve_pct"]) / 100.0
        self.e = torch.full((n,), self.e_full, **self.f)
        self.xs = torch.tensor([p[0] for p in OCV], **self.f)
        self.ys = torch.tensor([p[1] for p in OCV], **self.f)
        self.p_avg = None
        self.tm = ec.Timing(n, 5, dt, float(s["output_rate_hz"]), 0.0, dev)
        self.reset(torch.arange(n, device=dev))

    def reset(self, idx):
        if idx.numel():
            self.e[idx] = self.e_full * float(self.s["start_soc_pct"]) / 100.0

    def _ocv(self, soc):
        import torch
        i = torch.bucketize(soc.clamp(0, 1).contiguous(), self.xs).clamp(1, len(OCV) - 1)
        x0, x1, y0, y1 = self.xs[i - 1], self.xs[i], self.ys[i - 1], self.ys[i]
        return (y0 + (y1 - y0) * (soc.clamp(0, 1) - x0) / (x1 - x0)) * self.series

    def update(self, tr):
        import torch
        tr.need(self.needs, "Atlas battery")
        s = self.s
        w = tr.joint_tau * tr.joint_vel
        mech = (w.clamp(min=0) / float(s["drive_efficiency"]) + w.clamp(max=0) * float(s["regen_efficiency"])).sum(-1)
        p = torch.nan_to_num(mech + float(s["loss_w_per_nm2"]) * (tr.joint_tau ** 2).sum(-1) + float(s["aux_load_w"]))
        self.p_avg = p.clone() if self.p_avg is None else self.p_avg + (p - self.p_avg) * min(1.0, tr.dt / 10.0)
        v0 = self._ocv(self.e / self.e_full)
        v = v0 - p / v0 * float(s["resistance_ohm"])
        self.e = (self.e - p * tr.dt).clamp(min=0.0, max=self.e_full)
        soc = self.e / self.e_full
        left = (soc - self.reserve).clamp(min=0) * self.e_full / self.p_avg.clamp(min=1.0) / 60.0
        self.tm.push(torch.stack([v, p / v.clamp(min=1.0), p, soc, left], -1), tr.fresh)

    def read(self):
        x = self.tm.get()
        return {"battery_v": x[:, 0], "battery_a": x[:, 1], "battery_w": x[:, 2], "soc": x[:, 3], "minutes_left": x[:, 4],
                "low": x[:, 3] < self.reserve}
