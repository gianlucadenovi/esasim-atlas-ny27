"""Boston Dynamics Atlas (electric) · one of its joint actuators, as it drives the joints it is held for.

Boston Dynamics says the product Atlas uses two kinds of body actuator and a third in the hands, sealed, backdrivable and
supplied by Hyundai Mobis. It publishes no torque, speed, inertia or thermal data: the torques here are derived from the
published payloads (50 kg instant, 30 kg sustained) on the MuJoCo model, the rest is assumed; each setting says which.

    fast (every physics step): the torque given for the controller's command, inside the torque-speed envelope
         (motor_model(), an esasim.actuator/1 model): full torque up to max_speed_rad_s, none speed_margin above it
    slow (every control step, here): heat in a two-node model (winding, housing) per joint; at protect_c the drive stops
         giving torque until the robot starts again (latched). update() returns that limit (peak_scale)

Gives: winding_temp_c, housing_temp_c, derate, tripped. The robot says which joints: robot={"columns": [i, ...]}.
"""
import esasim_component as ec


class Component(ec.Actuator):
    gives = ("winding_temp_c", "housing_temp_c", "derate", "tripped")
    needs = ("joint_tau",)

    def __init__(self, s, n, dev, dt, g, train, robot):
        import torch
        super().__init__(s, n, dev, dt, g, train, robot)
        self.cols = list(robot.get("columns") or [])
        nj = len(self.cols) or 1
        self.cont = float(s["continuous_torque_nm"])
        self.amb, rise = float(s["ambient_c"]), float(s["rated_rise_k"])
        self.r_wh, self.r_ha = 0.3 * rise, 0.7 * rise                    # K per unit of loss (1 at continuous torque)
        self.c_w = float(s["winding_time_constant_s"]) / self.r_wh
        self.c_h = float(s["housing_time_constant_s"]) / self.r_ha
        self.protect = float(s["protect_c"])
        self.tw = torch.full((n, nj), self.amb, **self.f)
        self.th = torch.full((n, nj), self.amb, **self.f)
        self.tripped = torch.zeros((n, nj), dtype=torch.bool, device=dev)
        self.max_tw, self.trips = self.amb, 0

    def motor_model(self, joint=None):
        s = self.s
        v = float(s["max_speed_rad_s"])
        cid = getattr(self, "id", None) or "boston-dynamics-atlas-actuator"
        return {"format": "esasim.actuator/1", "id": cid, "name": "Atlas actuator (%s)" % cid, "maker": "Boston Dynamics / Hyundai Mobis",
                "torque": {"peak_nm": float(s["peak_torque_nm"]), "continuous_nm": self.cont},
                "speed": {"full_torque_rad_s": v, "no_load_rad_s": round(v * float(s["speed_margin"]), 4)},
                "rotor_inertia_kgm2": float(s["rotor_inertia_kgm2"]), "friction_nm": float(s["friction_nm"]),
                "damping_nms": float(s["damping_nms"]), "delay_ms": float(s["command_delay_ms"]),
                "variation": {"strength_pct": float(s["strength_spread_pct"]), "kp_pct": 10, "kd_pct": 10,
                              "delay_ms": [0, float(s["command_delay_jitter_ms"])]},
                "source": {"kind": "component", "note": "derived from Atlas's published payloads, see the block's settings"}}

    def reset(self, idx):
        self.tw[idx] = self.amb
        self.th[idx] = self.amb
        self.tripped[idx] = False

    def update(self, tr):
        tr.need(self.needs, "Atlas actuator")
        tau = tr.joint_tau[:, self.cols] if self.cols else tr.joint_tau
        q_wh = (self.tw - self.th) / self.r_wh
        q_ha = (self.th - self.amb) / self.r_ha
        self.tw = self.tw + ((tau / self.cont) ** 2 - q_wh) / self.c_w * tr.dt
        self.th = self.th + (q_wh - q_ha) / self.c_h * tr.dt
        self.reset(tr.fresh)
        new = (self.tw >= self.protect) & ~self.tripped
        self.trips += int(new.sum())
        self.tripped |= new
        self.max_tw = max(self.max_tw, float(self.tw.max()))
        self.derate = (~self.tripped).float()
        return {"peak_scale": self.derate}

    def read(self):
        return {"winding_temp_c": self.tw, "housing_temp_c": self.th, "derate": getattr(self, "derate", None), "tripped": self.tripped}

    def report(self):
        return {"hottest_winding_c": round(self.max_tw, 1), "protection_trips": self.trips}
