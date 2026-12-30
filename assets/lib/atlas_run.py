"""Atlas NY27 · what the project's blocks run.

The blocks themselves only find this library among the files wired to them and call it, so everything the project does can be
read here, in assets/lib:

    atlas_body    the robot: its MuJoCo model, motors and kinematics
    atlas_learn   SuperMimic: a learned world model, and a policy improved through imagined steps
    atlas_course  the basics: stand, roll, walk, and the obstacle course
    atlas_dance   copying captured movements while balancing
    atlas_tests   the exams: skills, levels, traps, bad conditions, and how well the movements are copied
"""
import json
import os

import torch

FROM = {"Stand, roll, walk and obstacles": "basics", "Skate on fast tracks": "skate", "Copy the movements": "dance"}


def learn(ctx, files):
    import atlas_learn as L
    p = ctx.params
    what = FROM.get(p.get("task"), "basics")
    cfg = json.loads(p["settings"]) if str(p.get("settings") or "").strip() else {}
    old = [f.path for f in (ctx.inputs.get("start") or []) if f.path.endswith(".pt")]
    old = sorted(old, key=os.path.basename)[-1:]                  # (atlas_skate before an older safety copy)
    start = torch.load(old[0], map_location="cpu", weights_only=False)["keep_going"] if old else None
    copy = os.path.join(os.path.expanduser("~"), ".cache", "esasim", "cache", "atlas-policies", "%s.pt" % cfg.pop("go_on_from", "-"))
    if os.path.exists(copy):                                      # the safety copy an earlier training left on this machine
        old, start = [copy], torch.load(copy, map_location="cpu", weights_only=False)["keep_going"]
    if start:
        ctx.log("Going on from %s." % os.path.basename(old[0]))
    if what == "basics":
        import atlas_course
        task, wk = atlas_course.CourseTask(), {}
        task.before_ = 6000 if start else 0
    else:
        import atlas_dance
        task = atlas_dance.school(files, int(cfg.pop("rung", 0))) if what == "skate" else atlas_dance.task(files, cfg.pop("only", None))
        wk = dict(ncon=24, njmax=110)
    wk.update(cfg.pop("world", {}))
    st, rows = L.train(ctx, files, task, float(p.get("minutes") or 60), int(p.get("robots") or 0), int(p.get("seed") or 1), (p.get("backend") or "NVIDIA").lower(), cfg, start, "dance" if what == "skate" else what, **wk)
    torch.save(st, ctx.output("policy", "atlas_%s.pt" % what))
    ctx.write_json("curve", "curve_%s.json" % what, {"task": what, "rows": rows, "info": {k: st[k] for k in ("minutes", "env_steps_m", "updates", "device", "robots", "seed", "stopped", "config", "best_in_training")}})
    r = rows[-1] if rows else {}
    ctx.log("Done: %s" % json.dumps(r))
    return {k: r.get(k) for k in ("finish_pct", "distance_m", "tracking_pct", "env_steps_m", "minutes")}


def exam(ctx, files):
    """the exams of a policy: of the basics or of the dance, whichever it learned"""
    import atlas_tests as X
    p = ctx.params
    pol = [f.path for f in (ctx.inputs.get("policy") or []) if f.path.endswith(".pt")]
    if not pol:
        raise RuntimeError("Wire a trained policy (.pt) to Policy.")
    st = torch.load(pol[0], map_location="cpu", weights_only=False)
    a = st["last"] if p.get("which") == "Last of the training" else st["best"]
    back = (p.get("backend") or "NVIDIA").lower()
    ctx.log("The %s policy, learned in %.0f minutes and %.1f million steps." % (st["task"], st["minutes"], st["env_steps_m"]))
    out = (X.basics if st["task"] == "course" else X.dance)(ctx, files, a, back, log=ctx.log)
    out["policy"] = {k: st[k] for k in ("task", "minutes", "env_steps_m", "device", "robots", "seed")}
    ctx.write_json("results", "results_%s.json" % out["kind"], out)
    small = {k: v for k, v in out.items() if k not in ("films", "ground_meta")}
    ctx.write_json("summary", "summary_%s.json" % out["kind"], small)
    return {"kind": out["kind"], "films": len(out["films"])}


def show(ctx, files):
    """the New Year show, or any list of moves on its own (param plan)"""
    import gzip
    import atlas_tests as X
    import numpy as np
    p = ctx.params
    pol = [f.path for f in (ctx.inputs.get("policy") or []) if f.path.endswith(".pt")]
    if str(p.get("what") or "").startswith("Rehearsal"):
        return rehearsal(ctx, files)
    if not pol:
        raise RuntimeError("Wire the trained dance policy (policies/dance/*.pt) to Policy: run the flow that trains the dance first.")
    # the same policy, movements and settings give the performance already recorded on this machine: a film goes on where it stopped
    import hashlib
    import shutil
    h = hashlib.sha256(json.dumps([str(p.get(k) or "") for k in ("before", "after", "plan", "seed")]).encode())
    for f in sorted(files, key=os.path.basename) + pol:
        h.update(open(f, "rb").read())
    kept = os.path.join(os.path.expanduser("~"), ".cache", "esasim", "cache", "atlas-shows", h.hexdigest()[:16] + ".json.gz")
    if os.path.exists(kept):
        ctx.log("This performance is already recorded on this machine: used again.")
        shutil.copyfile(kept, ctx.output("results", "moves.json.gz" if str(p.get("plan") or "").strip() else "show.json.gz"))
        return {"recorded_before": True}
    st = torch.load(pol[0], map_location="cpu", weights_only=False)
    text = lambda k: (str(p.get(k) or "")).strip() or None          # noqa: E731
    out = X.premiere(ctx, files, st["best"], (p.get("backend") or "NVIDIA").lower(), int(p.get("seed") or 2027), ctx.log, text("before"), text("after"), text("plan"))
    # small enough for a phone: whole numbers, each the change since the frame before
    small = lambda k: [np.round(np.array(r) * 1000).astype(np.int32) for r in out.pop(k)]          # noqa: E731
    A, G = small("robots"), small("ghost")
    out["first"], out["steps"] = [a[0].tolist() for a in A], [np.diff(a, axis=0).tolist() for a in A]
    if text("plan"):
        out["ghost_first"], out["ghost_steps"] = [a[0].tolist() for a in G], [np.diff(a, axis=0).tolist() for a in G]
    dest = ctx.output("results", "moves.json.gz" if text("plan") else "show.json.gz")
    with gzip.open(dest, "wt", compresslevel=9) as f:
        json.dump(out, f, separators=(",", ":"))
    os.makedirs(os.path.dirname(kept), exist_ok=True)
    shutil.copyfile(dest, kept)
    return {k: out[k] for k in ("seconds", "takes", "takes_ok", "take", "hand_cm")}


def rehearsal(ctx, files):
    """the choreography as it is asked of the robot, without physics: to try the set and the cameras before the training is done"""
    import gzip
    import numpy as np
    import atlas_dance as D
    p = ctx.params
    task = D.task(files, before=str(p.get("before") or "") or None, after=str(p.get("after") or "") or None)
    m = task.moves[0][1]
    a = np.round(torch.cat([m.p, m.u, m.q], 1).numpy() * 1000).astype(np.int32)
    out = {"format": "atlas.show/1", "rehearsal": True, "fps": 50, "marks": task.marks, "beat": D.BEAT, "seconds": len(a) / 50, "takes": 1, "takes_ok": 0, "take": 1, "fell": [False], "hand_cm": 0.0, "button": D.button_place(m),
           "first": [a[0].tolist()], "steps": [np.diff(a, axis=0).tolist()]}
    with gzip.open(ctx.output("results", "show_rehearsal.json.gz"), "wt", compresslevel=9) as f:
        json.dump(out, f, separators=(",", ":"))
    return {"seconds": out["seconds"], "rehearsal": True}
