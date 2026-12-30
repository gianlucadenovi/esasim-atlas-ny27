# ── EsaSim block ──────────────────────────────────────────────────────
# Atlas NY27 · Card probe (ws-atlas-ny27-card-probe) · version 1 · worker block, Python: def run(ctx)
# Checks whether PyTorch can compute on this worker's NVIDIA cards.
# Workspace: Gianluca De Novi's workspace · Author: Gianluca De Novi
# Saved: 2026-12-30
#
# Inputs   ctx.inputs["id"] is a list of files: .path .name .size .read_text() .read_json()
#   (none)
# Outputs  ctx.output("id", "name.ext") is the path to write; ctx.write_json / ctx.write_text
#   telemetry   Live telemetry            ctx.telemetry("channel", data) while it runs
# Settings ctx.params["key"]
#   (none)
# Runs on  Any worker, NVIDIA GPU. Return a dict to fill the "result" output.
# EsaSim rewrites these lines from the block's definition each time it is saved: change the definition, not them.
# ── end of EsaSim block header ────────────────────────────────────────

"""What this worker's NVIDIA cards can do: driver, memory, and whether PyTorch (of the worker, and a CUDA 12.4 build of its own) can compute on them."""
import glob
import os
import shutil
import subprocess
import sys


def run(ctx):
    def sh(c, env=None, t=1500):
        q = subprocess.run([str(x) for x in c], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", env=env, timeout=t)
        return q.stdout
    try:
        ctx.log(sh(["nvidia-smi"])[:3500])
    except Exception as e:
        ctx.log("nvidia-smi: %s" % e)
    t = "import torch;print(torch.__version__, torch.cuda.is_available(), torch.cuda.device_count());[print(i, torch.cuda.get_device_name(i), torch.cuda.get_device_properties(i).total_memory//2**20) for i in range(torch.cuda.device_count())];x=torch.randn(3000,3000,device='cuda');print('works', float((x@x).std()))"
    ctx.log("worker: " + sh([sys.executable, "-c", t])[-1500:])
    home = os.path.join(os.path.expanduser("~"), ".cache", "esasim", "cache", "ace-v100")
    os.makedirs(home, exist_ok=True)
    env = dict(os.environ, UV_CACHE_DIR=os.path.join(home, "uv"), UV_PYTHON_INSTALL_DIR=os.path.join(home, "python"), PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    for k in ("PYTHONPATH", "PYTHONHOME"):
        env.pop(k, None)
    uv = shutil.which("uv")
    if not uv:
        sh([sys.executable, "-m", "pip", "install", "--target", os.path.join(home, "uvpkg"), "uv"], env)
        uv = next(iter(glob.glob(os.path.join(home, "uvpkg", "bin", "uv*")) + glob.glob(os.path.join(home, "uvpkg", "Scripts", "uv*"))))
    venv = os.path.join(home, "env")
    py = os.path.join(venv, "Scripts", "python.exe") if os.name == "nt" else os.path.join(venv, "bin", "python")
    if not os.path.exists(py):
        ctx.log(sh([uv, "venv", "--python", "3.12", "--python-preference", "only-managed", venv], env)[-600:])
    ctx.log(sh([uv, "pip", "install", "--python", py, "torch==2.6.0", "torchaudio==2.6.0", "numpy", "--index-url", "https://download.pytorch.org/whl/cu124"], env)[-600:])
    ctx.log("own: " + sh([py, "-c", t], env)[-1500:])
    return {}
