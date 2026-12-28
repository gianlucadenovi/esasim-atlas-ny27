# ── EsaSim block ──────────────────────────────────────────────────────
# Atlas NY27 · Test (ws-atlas-ny27-test) · version 1 · worker block, Python: def run(ctx)
# Puts a trained Atlas policy through its exam in MuJoCo: skills, courses, traps, bad conditions and moving ground, or every dance move and the whole show. Nothing is learned.
# Workspace: Gianluca De Novi's workspace · Author: Gianluca De Novi
# Saved: 2026-12-28
#
# Inputs   ctx.inputs["id"] is a list of files: .path .name .size .read_text() .read_json()
#   files       Files                     Files · several · lib/*.py, the robot, the objects, the movements
#   policy      Files                     Policy · several · The trained policy (.pt)
# Outputs  ctx.output("id", "name.ext") is the path to write; ctx.write_json / ctx.write_text
#   results     Files (json)              Results · Scores and recordings, for the dashboard
#   summary     Files (json)              Scores only · The scores without the recordings
#   telemetry   Live telemetry            ctx.telemetry("channel", data) while it runs
# Settings ctx.params["key"]
#   which       select    Policy tested = "Best in training" of Best in training | Last of the training
#   backend     select    Backend = "NVIDIA" of NVIDIA | CPU
# Runs on  Any worker, NVIDIA GPU. Return a dict to fill the "result" output.
# Packages torch, mujoco>=3.3,<4, mujoco-warp>=3.5,<4, warp-lang (installed by the worker with pip when missing)
# EsaSim rewrites these lines from the block's definition each time it is saved: change the definition, not them.
# ── end of EsaSim block header ────────────────────────────────────────

def _lib(ctx):
    """the project's library (assets/lib), as wired in for this run"""
    import importlib
    import os
    import sys
    files = [f.path for f in (ctx.inputs.get("files") or [])]
    lib = next((p for p in files if os.path.basename(p) == "atlas_run.py"), None)
    if not lib:
        raise RuntimeError("Wire a Project assets block with lib/*.py, the robot and the objects to Files.")
    if os.path.dirname(lib) not in sys.path:
        sys.path.insert(0, os.path.dirname(lib))
    for m in [k for k in sys.modules if k.startswith(("rl_", "atlas_"))]:
        del sys.modules[m]
    return importlib.import_module("atlas_run"), files


def run(ctx):
    R, files = _lib(ctx)
    return R.exam(ctx, files)
