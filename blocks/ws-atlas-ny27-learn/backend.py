# ── EsaSim block ──────────────────────────────────────────────────────
# Atlas NY27 · Learn (ws-atlas-ny27-learn) · version 2 · worker block, Python: def run(ctx)
# The Atlas on wheels learns with SuperMimic in MuJoCo: to stand, roll, walk and cross obstacles; to skate on fast tracks with curves; or to copy captured movements while it balances.
# Workspace: Gianluca De Novi's workspace · Author: Gianluca De Novi
# Saved: 2026-12-28
#
# Inputs   ctx.inputs["id"] is a list of files: .path .name .size .read_text() .read_json()
#   files       Files                     Files · several · lib/*.py, the robot, the objects, the movements
#   start       Files                     Start from · several · optional · A policy of this block, to go on training it
#   after       Anything                  After · several · optional · Only an order: this block starts when what is wired here is done
# Outputs  ctx.output("id", "name.ext") is the path to write; ctx.write_json / ctx.write_text
#   policy      Files (pt)                Policy · The best and the last policy, and what it needs to go on training
#   curve       Files (json)              Learning curve · How it learned
#   telemetry   Live telemetry            ctx.telemetry("channel", data) while it runs
# Settings ctx.params["key"]
#   task        select    What it learns = "Stand, roll, walk and obstacles" of Stand, roll, walk and obstacles | Skate on fast tracks …
#   minutes     number    Minutes of learning = 60
#   robots      number    Robots learning at once = 0
#   seed        number    Seed = 1
#   backend     select    Backend = "NVIDIA" of NVIDIA | CPU
#   settings    textarea  Settings of SuperMimic = ""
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
    return R.learn(ctx, files)
