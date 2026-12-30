# ── EsaSim block ──────────────────────────────────────────────────────
# Atlas NY27 · Paper: learn (ws-atlas-ny27-paper-learn) · version 1 · worker block, Python: def run(ctx)
# The trainings of the paper: the dance learned from nothing, with the same pinned simulator on every machine.
# Workspace: Gianluca De Novi's workspace · Author: Gianluca De Novi
# Saved: 2026-12-30
#
# Inputs   ctx.inputs["id"] is a list of files: .path .name .size .read_text() .read_json()
#   files       Files                     Atlas, movements and library · several
#   start       Files                     Policy to go on from · optional
#   after       Anything                  After · optional
# Outputs  ctx.output("id", "name.ext") is the path to write; ctx.write_json / ctx.write_text
#   policy      Files (pt)                Policy
#   curve       Files (json)              Learning curve
#   telemetry   Live telemetry            ctx.telemetry("channel", data) while it runs
# Settings ctx.params["key"]
#   task        select    What it learns = "Copy the movements" of Copy the movements
#   minutes     number    Minutes of learning = 240
#   robots      number    Robots learning at once = 0
#   seed        number    Seed = 1
#   card        number    Graphics card = 0
#   settings    textarea  Settings = ""
# Runs on  NVIDIA GPU. Return a dict to fill the "result" output.
# Packages torch, numpy (installed by the worker with pip when missing)
# EsaSim rewrites these lines from the block's definition each time it is saved: change the definition, not them.
# ── end of EsaSim block header ────────────────────────────────────────

import os
import subprocess
import sys

PINS = ["mujoco==3.17.0", "mujoco-warp==4.0.0", "warp-lang==1.16.0", "absl-py==2.5.1", "etils==1.15.0", "fsspec==2026.9.0", "zipp==4.1.2", "typing_extensions==4.16.0", "glfw==2.11.1", "pyopengl==4.0.0"]


def pinned(log):
    """the simulator of the paper, the same on every machine, beside the worker's own packages"""
    home = os.path.join(os.path.expanduser("~"), ".cache", "esasim", "cache", "atlas-paper", "sim-1")
    if not os.path.exists(os.path.join(home, "ready")):
        log("Installing the paper's simulator: " + ", ".join(PINS[:3]))
        r = subprocess.run([sys.executable, "-m", "pip", "install", "--no-deps", "--upgrade", "--target", home] + PINS, capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError("pip: " + r.stderr[-1500:])
        open(os.path.join(home, "ready"), "w").close()
    for m in [k for k in sys.modules if k.split(".")[0] in ("mujoco", "mujoco_warp", "warp", "absl", "etils")]:
        del sys.modules[m]
    sys.path.insert(0, home)


def run(ctx):
    os.environ["CUDA_VISIBLE_DEVICES"] = str(int(ctx.params.get("card") or 0))
    pinned(ctx.log)
    import importlib
    import mujoco
    import torch
    import warp
    ctx.log("MuJoCo %s, Warp %s, PyTorch %s on %s" % (mujoco.__version__, warp.__version__, torch.__version__, torch.cuda.get_device_name(0)))
    files = [f.path for f in (ctx.inputs.get("files") or [])]
    lib = next(p for p in files if os.path.basename(p) == "atlas_run.py")
    sys.path.insert(0, os.path.dirname(lib))
    for m in [k for k in sys.modules if k.startswith(("rl_", "atlas_"))]:
        del sys.modules[m]
    ctx.params["backend"] = "NVIDIA"
    return importlib.import_module("atlas_run").learn(ctx, files)
