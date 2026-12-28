# ── EsaSim block ──────────────────────────────────────────────────────
# Atlas NY27 · Fetch safety copy (ws-atlas-ny27-fetch-safety-copy) · version 1 · worker block, Python: def run(ctx)
# Takes the policy a training keeps on this machine every ten minutes, while the training goes on.
# Workspace: Gianluca De Novi's workspace · Author: Gianluca De Novi
# Saved: 2026-12-28
#
# Inputs   ctx.inputs["id"] is a list of files: .path .name .size .read_text() .read_json()
#   (none)
# Outputs  ctx.output("id", "name.ext") is the path to write; ctx.write_json / ctx.write_text
#   policy      Files (pt)                Policy
#   telemetry   Live telemetry            ctx.telemetry("channel", data) while it runs
# Settings ctx.params["key"]
#   tag         select    Which training = "basics" of basics | dance
#   whole       bool      Also what it needs to go on training = false
# Runs on  Any worker. Return a dict to fill the "result" output.
# Packages torch (installed by the worker with pip when missing)
# EsaSim rewrites these lines from the block's definition each time it is saved: change the definition, not them.
# ── end of EsaSim block header ────────────────────────────────────────

import os
import time


def run(ctx):
    import torch
    tag = ctx.params.get("tag") or "basics"
    p = os.path.join(os.path.expanduser("~"), ".cache", "esasim", "cache", "atlas-policies", tag + ".pt")
    if not os.path.exists(p):
        raise RuntimeError("This machine has no safety copy of that training yet: the first one comes ten minutes after it starts.")
    st = torch.load(p, map_location="cpu", weights_only=False)
    if not ctx.params.get("whole"):
        st.pop("keep_going", None)
    torch.save(st, ctx.output("policy", "atlas_%s.pt" % tag))
    out = {"updates": st["updates"], "minutes": round(st["minutes"], 1), "minutes_ago": round((time.time() - os.path.getmtime(p)) / 60, 1), "best_in_training": st["best_in_training"]}
    ctx.log(str(out))
    return out
