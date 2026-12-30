# ── EsaSim block ──────────────────────────────────────────────────────
# Music: go on from a take (ws-music-go-on-from-a-take) · version 1 · worker block, Python: def run(ctx)
# Continues a piece of music: what is there stays, and the empty window is composed so that it is the same song, by ACE-Step 1.5 SFT on every NVIDIA card of the worker.
# Workspace: Gianluca De Novi's workspace · Author: Gianluca De Novi
# Saved: 2026-12-30
#
# Inputs   ctx.inputs["id"] is a list of files: .path .name .size .read_text() .read_json()
#   files       Files                     Music and jobs.json · several
# Outputs  ctx.output("id", "name.ext") is the path to write; ctx.write_json / ctx.write_text
#   music       Files (m4a)               The music
#   telemetry   Live telemetry            ctx.telemetry("channel", data) while it runs
# Settings ctx.params["key"]
#   (none)
# Runs on  NVIDIA GPU. Return a dict to fill the "result" output.
# Packages torch[cuda], numpy, soundfile>=0.12, imageio-ffmpeg (installed by the worker with pip when missing)
# EsaSim rewrites these lines from the block's definition each time it is saved: change the definition, not them.
# ── end of EsaSim block header ────────────────────────────────────────

"""Goes on from a piece of music: what is there stays, and the empty window is composed by ACE-Step 1.5 SFT so that it continues the same song (its "repaint"). Every NVIDIA card of the worker takes its share.
It uses the music model and the Python packages that the block Text to music has already put on this worker."""
import glob
import json
import os
import shutil
import subprocess
import sys
import threading

CHILD = r'''
import json, os, sys, subprocess, numpy as np, torch, soundfile as sf, time
from diffusers import AceStepPipeline
job = json.load(open(sys.argv[1])); gpu = int(sys.argv[2]); out = sys.argv[3]
pipe = AceStepPipeline.from_pretrained("ACE-Step/acestep-v15-xl-sft-diffusers", torch_dtype=torch.bfloat16)
pipe.vae.enable_tiling(); pipe.enable_model_cpu_offload(gpu_id=gpu); pipe.set_progress_bar_config(disable=True); print("ready on card", gpu, flush=True)
for t in job["tasks"][gpu::job["cards"]]:
    t0 = time.time(); x = np.frombuffer(open(t["raw"], "rb").read(), np.float32).reshape(-1, 2).T.copy(); a = dict(prompt=t.get("prompt") or job["prompt"], lyrics=t["lyrics"], num_inference_steps=job["steps"], guidance_scale=job["guidance"], shift=3.0, vocal_language="en", bpm=job["bpm"], keyscale=job["key"], generator=torch.Generator("cpu").manual_seed(t["seed"]), audio_duration=x.shape[1] / 48000)
    if t.get("reference"): a.update(reference_audio=torch.tensor(x))
    else: a.update(task_type="repaint", src_audio=torch.tensor(x), repainting_start=t["start"], repainting_end=t["end"])
    if t.get("seconds"): a["audio_duration"] = t["seconds"]
    with torch.inference_mode(): y = pipe(**a).audios[0]
    y = y.detach().float().cpu().numpy() if hasattr(y, "detach") else np.asarray(y); y = y / max(1e-6, np.abs(y).max()) * .92
    w = os.path.join(out, "%s_%d.wav" % (t["name"], t["seed"])); sf.write(w, y.T, 48000, subtype="PCM_16"); print("made %s seed %d in %.0f s" % (t["name"], t["seed"], time.time() - t0), flush=True)
'''


def run(ctx):
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    src = {os.path.basename(f.path): f.path for f in ctx.inputs.get("files") or []}
    J = json.load(open(src["jobs.json"], encoding="utf-8"))
    bases = [os.path.join(os.environ.get("ESASIM_DATA_DIR") or "-", "cache"), os.path.join(os.path.expanduser("~"), ".cache", "esasim", "cache"), os.path.join(os.path.abspath(os.path.join(os.getcwd(), "..", "..", "..")), "cache")]
    site = next((s for b in bases for s in sorted(glob.glob(os.path.join(b, "text-to-music-runtime", "site-*"))) if os.path.exists(os.path.join(s, ".ready.json"))), None)
    if not site:
        raise RuntimeError("Run the block Text to music once on this worker first: it brings the model.")
    hf = os.path.join(os.path.dirname(os.path.dirname(site)), "huggingface")
    work = os.path.abspath("grow")
    os.makedirs(work, exist_ok=True)
    T = []
    for j in J["jobs"]:
        raw = os.path.join(work, j["name"] + ".raw")
        subprocess.run([ff, "-v", "error", "-y", "-i", src[j["src"]], "-f", "f32le", "-ac", "2", "-ar", "48000", raw], check=True)
        T += [dict(j, raw=raw, seed=s) for s in j["seeds"]]
    import torch
    cards = max(1, torch.cuda.device_count())
    job = dict(J, tasks=T, cards=cards)
    open(os.path.join(work, "job.json"), "w").write(json.dumps(job))
    open(os.path.join(work, "child.py"), "w").write(CHILD)
    env = dict(os.environ, PYTHONPATH=os.pathsep.join([site] + [p for p in sys.path if p and os.path.isdir(p)]), PYTHONNOUSERSITE="1", PYTHONUNBUFFERED="1", PYTHONIOENCODING="utf-8", HF_HOME=hf, HF_HUB_DISABLE_PROGRESS_BARS="1", TOKENIZERS_PARALLELISM="false")
    ctx.log("%d windows to compose on %d cards" % (len(T), cards))
    done, fail = [], []

    def one(g):
        q = subprocess.Popen([sys.executable, "-u", os.path.join(work, "child.py"), os.path.join(work, "job.json"), str(g), work], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", env=env)
        tail = []
        for l in q.stdout:
            l = l.strip()
            tail = (tail + [l])[-12:]
            if l.startswith(("made", "ready")):
                ctx.log(l)
            if l.startswith("made"):
                done.append(l)
                ctx.progress(5 + 90 * len(done) / len(T), "%d of %d composed" % (len(done), len(T)))
        if q.wait():
            fail.append("card %d: %s" % (g, "\n".join(tail)))
    th = [threading.Thread(target=one, args=(g,), daemon=True) for g in range(cards)]
    [t.start() for t in th]
    [t.join() for t in th]
    for w in sorted(glob.glob(os.path.join(work, "*_*.wav"))):
        subprocess.run([ff, "-v", "error", "-y", "-i", w, "-c:a", "aac", "-b:a", "256k", ctx.output("music", os.path.basename(w)[:-4] + ".m4a")], check=True)
    if fail:
        raise RuntimeError("\n".join(fail)[-3000:])
    return {"takes": len(done)}
