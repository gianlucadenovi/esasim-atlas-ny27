# ── EsaSim block ──────────────────────────────────────────────────────
# Atlas NY27 · Look at a film (ws-atlas-ny27-look-at-a-film) · version 3 · worker block, Python: def run(ctx)
# A small copy of a finished film and one picture every five seconds, to check it from afar; or full-size pictures at the seconds you name.
# Workspace: Gianluca De Novi's workspace · Author: Gianluca De Novi
# Saved: 2026-12-30
#
# Inputs   ctx.inputs["id"] is a list of files: .path .name .size .read_text() .read_json()
#   (none)
# Outputs  ctx.output("id", "name.ext") is the path to write; ctx.write_json / ctx.write_text
#   files       Files (mp4, jpg)          Preview and pictures
#   telemetry   Live telemetry            ctx.telemetry("channel", data) while it runs
# Settings ctx.params["key"]
#   folder      text      Folder = "C:\\EsaSim\\worker1\\data\\jobs"
#   film        text      Film = "Atlas NY27 wide HD.mp4"
#   seconds     text      Only full-size pictures at these seconds = ""
# Runs on  Any worker. Return a dict to fill the "result" output.
# Packages imageio-ffmpeg (installed by the worker with pip when missing)
# EsaSim rewrites these lines from the block's definition each time it is saved: change the definition, not them.
# ── end of EsaSim block header ────────────────────────────────────────

"""a small copy of a finished film, and one picture every five seconds, to check it from afar"""
import glob
import os
import subprocess


def run(ctx):
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    v = max(glob.glob(os.path.join(ctx.params["folder"], "**", ctx.params["film"]), recursive=True), key=os.path.getmtime)
    ctx.log("%s, %.0f MB" % (v, os.path.getsize(v) / 1e6))
    tall = "mobile" in v
    if ctx.params.get("seconds"):                               # only full-size pictures, as they are in the film
        for s in str(ctx.params["seconds"]).split(","):
            subprocess.run([ff, "-v", "error", "-y", "-ss", s.strip(), "-i", v, "-map", "0:v:0", "-frames:v", "1", "-q:v", "2", ctx.output("files", "at_%s.jpg" % s.strip())])
        return {"ok": True}
    r = subprocess.run([ff, "-v", "error", "-y", "-threads", "4", "-i", v, "-map", "0:v:0", "-map", "0:a", "-vf", "scale=%s" % ("-2:480" if tall else "-2:360"), "-c:v", "libx264", "-preset", "medium", "-b:v", "112k", "-maxrate", "400k", "-bufsize", "2M", "-c:a", "aac", "-b:a", "64k", "-movflags", "+faststart", ctx.output("files", "preview.mp4")], capture_output=True, text=True)
    ctx.log("%s %s" % (r.returncode, r.stderr[-500:]))
    for k in range(3):
        subprocess.run([ff, "-v", "error", "-y", "-threads", "4", "-ss", str(k * 105), "-t", "105", "-i", v, "-map", "0:v:0", "-vf", "fps=1/5,scale=%s:-2,tile=%s" % (("300", "7x3") if tall else ("520", "4x6")), "-frames:v", "1", "-q:v", "4", ctx.output("files", "sheet%d.jpg" % k)])
    return {"ok": True}
