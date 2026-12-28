# ── EsaSim block ──────────────────────────────────────────────────────
# Atlas NY27 · Soundtrack (ws-atlas-ny27-soundtrack) · version 1 · worker block, Python: def run(ctx)
# Mixes the composed takes on the show's clock and adds the sounds of the story: the blast, the button, the countdown, the fireworks.
# Workspace: Gianluca De Novi's workspace · Author: Gianluca De Novi
# Saved: 2026-12-28
#
# Inputs   ctx.inputs["id"] is a list of files: .path .name .size .read_text() .read_json()
#   files       Files                     Files · several · music/*.py
#   takes       Files                     Takes · several · The composed takes, MP3
# Outputs  ctx.output("id", "name.ext") is the path to write; ctx.write_json / ctx.write_text
#   music       Files (mp3)               The soundtrack
#   telemetry   Live telemetry            ctx.telemetry("channel", data) while it runs
# Settings ctx.params["key"]
#   (none)
# Runs on  Any worker. Return a dict to fill the "result" output.
# Packages numpy, scipy, imageio-ffmpeg (installed by the worker with pip when missing)
# EsaSim rewrites these lines from the block's definition each time it is saved: change the definition, not them.
# ── end of EsaSim block header ────────────────────────────────────────

"""Puts the chosen takes on the show's clock (100 beats a minute) and adds the sounds of the story."""
import os
import re
import sys


def run(ctx):
    import imageio_ffmpeg
    os.environ["FFMPEG"] = imageio_ffmpeg.get_ffmpeg_exe()
    lib = next((os.path.dirname(f.path) for f in (ctx.inputs.get("files") or []) if os.path.basename(f.path) == "sound_show.py"), None)
    if not lib:
        raise RuntimeError("Wire music/*.py to Files.")
    for m in ("sound_mix", "sound_show"):
        sys.modules.pop(m, None)
    sys.path.insert(0, lib)
    import sound_show
    takes = {}
    for f in ctx.inputs.get("takes") or []:
        s = re.search(r"seed(\d+)\.mp3$", os.path.basename(f.path))
        if s and (s[1] not in takes or "__" in os.path.basename(takes[s[1]])):
            takes[s[1]] = f.path
    need = sorted({p[1][1:] for p in sound_show.PLAN})
    lost = [n for n in need if n not in takes]
    if lost:
        raise RuntimeError("These takes are missing: seeds " + ", ".join(lost) + ". The mix uses the takes of the seeds set in this flow.")
    ctx.progress(20, "Mixing")
    out = ctx.output("music", "show.mp3")
    sound_show.main(out, lambda k: takes[k[1:]], wav=os.path.join(os.path.dirname(out), "..", "show.wav"))
    return {"takes": need, "bytes": os.path.getsize(out)}
