# ── EsaSim block ──────────────────────────────────────────────────────
# Music apart: drums, bass, guitar (ws-music-apart-drums-bass-guitar) · version 1 · worker block, Python: def run(ctx)
# Separates finished music into drums, bass, guitar, piano, voice and the rest with Demucs, to arrange a soundtrack anew from several takes.
# Workspace: Gianluca De Novi's workspace · Author: Gianluca De Novi
# Saved: 2026-12-30
#
# Inputs   ctx.inputs["id"] is a list of files: .path .name .size .read_text() .read_json()
#   music       Files                     Music · several · mp3, wav, flac or m4a
# Outputs  ctx.output("id", "name.ext") is the path to write; ctx.write_json / ctx.write_text
#   stems       Files (mp3)               The parts
#   telemetry   Live telemetry            ctx.telemetry("channel", data) while it runs
# Settings ctx.params["key"]
#   (none)
# Runs on  Any worker, NVIDIA GPU. Return a dict to fill the "result" output.
# EsaSim rewrites these lines from the block's definition each time it is saved: change the definition, not them.
# ── end of EsaSim block header ────────────────────────────────────────

"""Takes finished music apart into drums, bass, guitar, piano, voice and the rest, with Demucs (htdemucs_6s, MIT), so that a soundtrack can be arranged anew from the best parts of several takes.
Demucs lives in a Python of its own in the worker's cache: nothing changes for the other blocks."""
import glob
import os
import shutil
import subprocess
import sys


def run(ctx):
    home = os.path.join(os.path.expanduser("~"), ".cache", "esasim", "cache", "demucs")
    os.makedirs(home, exist_ok=True)
    env = dict(os.environ, UV_CACHE_DIR=os.path.join(home, "uv"), UV_PYTHON_INSTALL_DIR=os.path.join(home, "python"), TORCH_HOME=os.path.join(home, "torch"), PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    for k in ("PYTHONPATH", "PYTHONHOME"):
        env.pop(k, None)

    def sh(cmd, note):
        ctx.log("$ " + " ".join(str(c) for c in cmd)[:300])
        q = subprocess.run([str(c) for c in cmd], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env, text=True, encoding="utf-8", errors="replace")
        if q.returncode:
            raise RuntimeError(note + " did not work:\n" + q.stdout[-2500:])
        return q.stdout

    venv = os.path.join(home, "env2")
    py = os.path.join(venv, "Scripts", "python.exe") if os.name == "nt" else os.path.join(venv, "bin", "python")
    if not os.path.exists(os.path.join(venv, "ready")):
        ctx.progress(2, "Getting Demucs (once, about 3 GB)")
        uv = shutil.which("uv")
        if not uv:
            sh([sys.executable, "-m", "pip", "install", "--target", os.path.join(home, "uvpkg"), "uv"], "Getting uv")
            uv = next(iter(glob.glob(os.path.join(home, "uvpkg", "bin", "uv*")) + glob.glob(os.path.join(home, "uvpkg", "Scripts", "uv*"))))
        sh([uv, "venv", "--clear", "--python", "3.11", "--python-preference", "only-managed", venv], "Making its Python")
        sh([uv, "pip", "install", "--python", py, "torch==2.6.0", "torchaudio==2.6.0", "--index-url", "https://download.pytorch.org/whl/cu124"], "Getting PyTorch")
        sh([uv, "pip", "install", "--python", py, "demucs==4.0.1", "numpy<2", "imageio-ffmpeg", "soundfile"], "Getting Demucs")
        open(os.path.join(venv, "ready"), "w").close()
    code = os.path.join(home, "part.py")
    open(code, "w").write('''
import sys, subprocess, numpy as np, torch, imageio_ffmpeg
from demucs.pretrained import get_model
from demucs.apply import apply_model
ff = imageio_ffmpeg.get_ffmpeg_exe(); src, out = sys.argv[1:3]; dev = "cuda" if torch.cuda.is_available() else "cpu"
x = np.frombuffer(subprocess.run([ff, "-v", "error", "-i", src, "-f", "f32le", "-ac", "2", "-ar", "44100", "-"], capture_output=True).stdout, np.float32).reshape(-1, 2).T
m = get_model("htdemucs_6s"); m.eval(); w = torch.tensor(x.copy()); r = w.mean(0); mu, sd = r.mean(), r.std()
s = apply_model(m, ((w - mu) / sd)[None], device=dev, shifts=2, overlap=0.25, split=True)[0] * sd
for n, y in zip(m.sources, s):
    p = subprocess.Popen([ff, "-v", "error", "-y", "-f", "f32le", "-ac", "2", "-ar", "44100", "-i", "-", "-b:a", "192k", out + "__" + n + ".mp3"], stdin=subprocess.PIPE); p.communicate(y.T.contiguous().cpu().numpy().astype("float32").tobytes())
    print(n, round(float(y.pow(2).mean().sqrt()), 4))
''')
    F = [f.path for f in ctx.inputs.get("music") or [] if f.path.lower().endswith((".mp3", ".wav", ".flac", ".m4a"))]
    res = {}
    for i, f in enumerate(F):
        k = os.path.splitext(os.path.basename(f))[0]
        ctx.progress(10 + 88 * i / len(F), "Taking %s apart (%d of %d)" % (k, i + 1, len(F)))
        tmp = os.path.join(home, "out")
        os.makedirs(tmp, exist_ok=True)
        t = sh([py, code, f, os.path.join(tmp, k)], k)
        ctx.log(k + ": " + " ".join(t.split()[-12:]))
        for q in glob.glob(os.path.join(tmp, glob.escape(k) + "__*.mp3")):
            shutil.move(q, ctx.output("stems", os.path.basename(q)))
        res[k] = 1
    return {"pieces": len(res)}
