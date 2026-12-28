# ── EsaSim block ──────────────────────────────────────────────────────
# Atlas NY27 · Film (ws-atlas-ny27-film) · version 1 · worker block, Python: def run(ctx)
# Films the recorded performance with Blender's path tracer: real materials, light and motion blur; adds titles and music. Finished frames are kept, so a run that stops goes on where it was.
# Workspace: Gianluca De Novi's workspace · Author: Gianluca De Novi
# Saved: 2026-12-28
#
# Inputs   ctx.inputs["id"] is a list of files: .path .name .size .read_text() .read_json()
#   files       Files                     Files · several · film/*.py and the robot's .robot.json
#   show        Files                     The performance · several · show.json.gz
#   music       Files                     Music · several · optional · The soundtrack, from the first second of the film
# Outputs  ctx.output("id", "name.ext") is the path to write; ctx.write_json / ctx.write_text
#   film        Files (mp4)               The film
#   pictures    Files (jpg)               Pictures
#   telemetry   Live telemetry            ctx.telemetry("channel", data) while it runs
# Settings ctx.params["key"]
#   quality     select    Quality = "Good (1920 x 1080)" of Draft (960 x 540) | Good (1920 x 1080) | Cinema (1920 x 1080, slow) | 4K (3…
#   from_s      number    From (s) = 0
#   to_s        number    To (s), 0: the end = 0
#   every       number    One frame every = 1
#   samples     number    Samples, 0: from the quality = 0
#   backend     select    Backend = "NVIDIA" of NVIDIA | CPU
# Runs on  Any worker, NVIDIA GPU. Return a dict to fill the "result" output.
# Packages pillow (installed by the worker with pip when missing)
# EsaSim rewrites these lines from the block's definition each time it is saved: change the definition, not them.
# ── end of EsaSim block header ────────────────────────────────────────

"""Renders the film with Blender's path tracer. Blender comes as a Python package into a folder of its own in the worker's cache
(nothing is installed in the system); frames that are done are kept there, so a run that stops goes on where it was."""
import base64
import glob
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import time

PK = ["bpy==5.3.1", "numpy", "scipy", "opencv-python-headless", "pycairo", "imageio-ffmpeg", "pillow"]


def run(ctx):
    p = ctx.params
    home = os.path.join(os.path.expanduser("~"), ".cache", "esasim", "cache", "atlas-film")
    os.makedirs(home, exist_ok=True)
    env = dict(os.environ, UV_CACHE_DIR=os.path.join(home, "uv"), UV_PYTHON_INSTALL_DIR=os.path.join(home, "python"), PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    for k in ("PYTHONPATH", "PYTHONHOME"):
        env.pop(k, None)

    def sh(cmd, note, line=None, cwd=None):
        ctx.log("$ " + " ".join(str(c) for c in cmd)[:300])
        q = subprocess.Popen([str(c) for c in cmd], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env, cwd=cwd, text=True, encoding="utf-8", errors="replace")
        tail = []
        try:
            for l in q.stdout:
                l = l.rstrip()
                if not l:
                    continue
                tail = (tail + [l])[-25:]
                if line:
                    line(l)
        except BaseException:
            q.kill()
            raise
        if q.wait():
            raise RuntimeError(note + " did not work:\n" + "\n".join(tail))
        return tail

    # ── Blender, once ──
    venv = os.path.join(home, "blender-5.3.1")
    py = os.path.join(venv, "Scripts", "python.exe") if os.name == "nt" else os.path.join(venv, "bin", "python")
    if not os.path.exists(os.path.join(venv, "ready")):
        ctx.progress(1, "Getting Blender (once, about 400 MB)")
        uv = shutil.which("uv")
        if not uv:
            sh([sys.executable, "-m", "pip", "install", "--target", os.path.join(home, "uvpkg"), "uv"], "Getting uv")
            uv = next(iter(glob.glob(os.path.join(home, "uvpkg", "bin", "uv*")) + glob.glob(os.path.join(home, "uvpkg", "Scripts", "uv*"))))
        sh([uv, "venv", "--clear", "--python", "3.13", "--python-preference", "only-managed", venv], "Making Blender's own Python")
        sh([uv, "pip", "install", "--python", py] + PK, "Getting Blender")
        open(os.path.join(venv, "ready"), "w").close()

    # ── the scene: the project's film files, the robot and the recording ──
    src = {os.path.basename(f.path): f.path for f in (ctx.inputs.get("files") or [])}
    show = [f.path for f in (ctx.inputs.get("show") or []) if os.path.basename(f.path).startswith("show") and f.path.endswith(".gz")]
    if not show:
        raise RuntimeError("Wire the recorded show (show.json.gz, from the flow of the show) to The performance.")
    robot = next((v for k, v in src.items() if k.endswith(".robot.json")), None)
    names = [k for k in src if k.startswith("film") or k in ("tex.py", "sky.py")]
    if "film.py" not in names or not robot:
        raise RuntimeError("Wire film/*.py and the robot's .robot.json to Files.")
    q = {"Draft (960 x 540)": (960, 24), "Good (1920 x 1080)": (1920, 64), "Cinema (1920 x 1080, slow)": (1920, 160), "4K (3840 x 2160, very slow)": (3840, 96)}[p.get("quality") or "Good (1920 x 1080)"]
    w, spp = q[0], int(p.get("samples") or 0) or q[1]
    h = hashlib.sha256()
    for k in sorted(names):
        if k != "film_cut.py":
            h.update(k.encode() + open(src[k], "rb").read())
    h.update(open(show[0], "rb").read() + open(robot, "rb").read())
    scene = os.path.join(home, "scene-" + h.hexdigest()[:12])
    os.makedirs(scene, exist_ok=True)
    for k in names:
        shutil.copyfile(src[k], os.path.join(scene, k))
    shutil.copyfile(robot, os.path.join(scene, "robot.json"))
    shutil.copyfile(show[0], os.path.join(scene, "show.json.gz"))
    tx = hashlib.sha256(b"".join(open(src[k], "rb").read() for k in ("tex.py", "sky.py"))).hexdigest()[:12]
    tex = os.path.join(home, "tex-" + tx)
    if not os.path.exists(os.path.join(tex, "ready")):
        for k, n in (("tex.py", "Making the materials"), ("sky.py", "Making the sky")):
            ctx.progress(2, n)
            sh([py, os.path.join(scene, k)], n, cwd=scene)
        shutil.rmtree(tex, ignore_errors=True)
        shutil.copytree(os.path.join(scene, "tex"), tex)
        open(os.path.join(tex, "ready"), "w").close()
    if not os.path.isdir(os.path.join(scene, "tex")) or len(os.listdir(os.path.join(scene, "tex"))) < 10:
        shutil.copytree(tex, os.path.join(scene, "tex"), dirs_exist_ok=True)

    # ── the font of the titles: Inter (SIL Open Font License), from its npm package ──
    fonts = os.path.join(home, "inter-6.0.1")
    if not os.path.exists(os.path.join(fonts, "inter-latin-700-normal.woff2")):
        import tarfile
        import urllib.request
        raw = urllib.request.urlopen("https://registry.npmjs.org/@fontsource/inter/-/inter-6.0.1.tgz", timeout=120).read()
        if hashlib.sha256(raw).hexdigest() != "a53299051d3c04d70ed22c02c3aa15365331248c1d1302149dbd0e705315f969":
            raise RuntimeError("The font package is not the one expected.")
        os.makedirs(fonts, exist_ok=True)
        with tarfile.open(fileobj=io.BytesIO(raw)) as t:
            for n in ("inter-latin-500-normal.woff2", "inter-latin-700-normal.woff2"):
                open(os.path.join(fonts, n), "wb").write(t.extractfile("package/files/" + n).read())
    for n in os.listdir(fonts):
        shutil.copyfile(os.path.join(fonts, n), os.path.join(scene, n))

    # ── the frames ──
    FPS, BLAST, LAST = 30, int(28.8 * 30), int(128 * 30)
    a, b = float(p.get("from_s") or 0), float(p.get("to_s") or 0)
    first, last = int(a * FPS), int((b * FPS) if b else LAST)
    step = max(1, int(p.get("every") or 1))
    out = os.path.join(scene, "frames-%d-%d" % (w, spp))
    os.makedirs(out, exist_ok=True)
    want = list(range(first, min(last, LAST) + 1, step))
    have = lambda f: os.path.exists(os.path.join(out, "f%05d.jpg" % f)) and os.path.getsize(os.path.join(out, "f%05d.jpg" % f)) > 1000          # noqa: E731
    left = [f for f in want if not have(f)]
    ctx.log("%d frames of %d x %d with %d samples; %d are already done." % (len(want), w, w * 9 // 16, spp, len(want) - len(left)))
    from PIL import Image
    st = {"n": len(want) - len(left), "t": time.time(), "k": 0, "last": 0.0, "secs": []}

    def seen(l):
        if not l.startswith("FRAME "):
            if any(x in l for x in ("Rendering on", "rror", "Traceback")):
                ctx.log(l)
            return
        f = int(l.split()[1])
        st["n"] += 1
        st["k"] += 1
        st["secs"] = (st["secs"] + [float(l.split()[4])])[-40:]
        s = sum(st["secs"]) / len(st["secs"])
        todo = (len(want) - st["n"]) * (time.time() - st["t"]) / max(1, st["k"])
        ctx.progress(3 + 92 * st["n"] / len(want), "Frame %d of %d, %.1f s each, about %s left" % (st["n"], len(want), s, "%d h %02d min" % (todo // 3600, todo % 3600 // 60)))
        if time.time() - st["last"] > 4:
            st["last"] = time.time()
            im = Image.open(os.path.join(out, "f%05d.jpg" % f))
            im.thumbnail((800, 450))
            for ql in (82, 65, 45):
                o = io.BytesIO()
                im.save(o, "JPEG", quality=ql)
                if len(o.getvalue()) < 40000:
                    break
            ctx.telemetry("render", {"image": "data:image/jpeg;base64," + base64.b64encode(o.getvalue()).decode(), "label": "%.1f s of the film" % (f / FPS), "i": st["n"], "of": len(want), "secs": round(st["secs"][-1], 1)})
        if st["k"] % 25 == 1:
            ctx.log("frame %d in %s s" % (f, l.split()[4]))
    dev = "CPU" if str(p.get("backend")) == "CPU" else "GPU"
    cuts = sorted({first, BLAST, BLAST + 7 * FPS} | set(range(first, last + 1, 300)))          # a fresh Blender every ten seconds of film
    cuts = [c for c in cuts if first <= c <= last] + [last + 1]
    for c0, c1 in zip(cuts, cuts[1:]):
        fr = [f for f in want if c0 <= f < c1]
        if fr and not all(have(f) for f in fr):
            sh([py, os.path.join(scene, "film.py"), out, fr[0], fr[-1], step, w, spp, dev], "Rendering seconds %.0f to %.0f" % (c0 / FPS, c1 / FPS), seen, cwd=scene)
    # ── pictures of the run, and the film ──
    pick = [f for f in want if have(f)]
    for f in pick[:: max(1, len(pick) // 12)][:14]:
        shutil.copyfile(os.path.join(out, "f%05d.jpg" % f), ctx.output("pictures", "atlas_%05.1fs.jpg" % (f / FPS)))
    if step == 1 and len(want) > 20:
        ctx.progress(96, "Cutting the film")
        mus = [f.path for f in (ctx.inputs.get("music") or []) if f.path.lower().endswith((".mp3", ".wav", ".m4a"))]
        mp4 = ctx.output("film", "Atlas NY27.mp4")
        shutil.copyfile(src["film_cut.py"], os.path.join(scene, "film_cut.py"))
        sh([py, os.path.join(scene, "film_cut.py"), out, mp4, mus[0] if mus else "-", first] + ([] if not b else [last]), "Cutting the film", lambda l: ctx.log(l), cwd=scene)
    return {"frames": len(pick), "seconds_a_frame": round(sum(st["secs"]) / max(1, len(st["secs"])), 1), "width": w, "samples": spp}
