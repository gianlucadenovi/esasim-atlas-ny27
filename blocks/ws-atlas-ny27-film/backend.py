# ── EsaSim block ──────────────────────────────────────────────────────
# Atlas NY27 · Film (ws-atlas-ny27-film) · version 8 · worker block, Python: def run(ctx)
# Films the recorded show frame by frame in 4K: every frame is the mean of dozens of pictures, with motion blur, depth of field and soft shadows. Then cuts the film, wide or tall.
# Workspace: Gianluca De Novi's workspace · Author: Gianluca De Novi
# Saved: 2026-12-30
#
# Inputs   ctx.inputs["id"] is a list of files: .path .name .size .read_text() .read_json()
#   files       Files                     Set, robot and recording · several · cinema/*, warehouse/set-* and the robot of the project's assets
#   after       Anything                  After · optional · Starts when this is done; not read
# Outputs  ctx.output("id", "name.ext") is the path to write; ctx.write_json / ctx.write_text
#   film        Files (mp4)               The film
#   pictures    Files (jpg)               Pictures
#   telemetry   Live telemetry            ctx.telemetry("channel", data) while it runs
# Settings ctx.params["key"]
#   size        select    Picture = "4K wide (3840 x 2160)" of 4K wide (3840 x 2160) | 4K tall (2160 x 3840) | HD wide (1920 x 1080) | …
#   pictures    number    Pictures in each frame = 32
#   only        text      Only these seconds = ""
#   from_s      number    From (s) = 0
#   to_s        number    To (s), 0: the end = 0
#   every       number    One frame every = 1
# Runs on  NVIDIA GPU. Return a dict to fill the "result" output.
# Packages imageio-ffmpeg, pillow, opencv-python-headless (installed by the worker with pip when missing)
# EsaSim rewrites these lines from the block's definition each time it is saved: change the definition, not them.
# ── end of EsaSim block header ────────────────────────────────────────

"""Films the show: a browser on this computer draws every frame of it with the same models, light and recorded simulation as the show's own view, but off line: each frame is the mean of
dozens of pictures (motion blur, depth of field, soft shadows). The frames are kept in the worker's cache in pieces of ten seconds, so a run that stops goes on where it was. Then the film
is cut: cover, titles, show, wishes, credits, closing clip, sound."""
import base64
import glob
import hashlib
import http.server
import io
import json
import os
import queue
import shutil
import subprocess
import tempfile
import threading
import time

FPS, PIECE = 30, 300
SIZES = {"test (640 x 360)": (640, 360), "4K wide (3840 x 2160)": (3840, 2160), "4K tall (2160 x 3840)": (2160, 3840), "HD wide (1920 x 1080)": (1920, 1080), "HD tall (1080 x 1920)": (1080, 1920)}


def browser():
    c = [r"%s\Google\Chrome\Application\chrome.exe" % os.environ.get(k, "-") for k in ("ProgramFiles", "ProgramFiles(x86)", "LocalAppData")]
    c += [r"%s\Microsoft\Edge\Application\msedge.exe" % os.environ.get(k, "-") for k in ("ProgramFiles(x86)", "ProgramFiles")]
    c += [shutil.which(n) or "-" for n in ("google-chrome", "chromium", "chromium-browser", "microsoft-edge")]
    c = [p for p in c if os.path.exists(p)]
    if not c:
        raise RuntimeError("This computer has neither Chrome nor Edge: the film is drawn by one of them.")
    return c[0]


def rd(p):
    for k in range(20):                                          # a file that another task is just writing: wait a moment
        try:
            with open(p, "rb") as f:
                return f.read()
        except PermissionError:
            time.sleep(1.5)
    with open(p, "rb") as f:
        return f.read()


def run(ctx):
    import imageio_ffmpeg
    from PIL import Image
    p, ff = ctx.params, imageio_ffmpeg.get_ffmpeg_exe()
    W, H = SIZES[p.get("size") or "4K wide (3840 x 2160)"]
    n, step = int(p.get("pictures") or 32), max(1, int(p.get("every") or 1))
    src = {os.path.basename(f.path): f.path for f in (ctx.inputs.get("files") or [])}
    need = [k for k in ("film.html", "film.js", "walk.js", "assets.json", "three.module.js", "set-atlas-50.gz") if k not in src]
    if need:
        raise RuntimeError("Missing in Files: " + ", ".join(need))
    h = hashlib.sha256()
    for k in sorted(src):
        if k.startswith("set-") and k != "set-song.mp3" or k in ("film.js", "walk.js", "film.html"):
            h.update(k.encode() + rd(src[k]))
    home = os.path.join(os.path.expanduser("~"), ".cache", "esasim", "cache", "atlas-film", "takes", "%s-%dx%d-%d" % (h.hexdigest()[:12], W, H, n))
    os.makedirs(home, exist_ok=True)
    alias = {"set-atlas.gz": "set-atlas-50.gz", "GLTFLoader.js": "GLTFLoader.js"}
    done, st = threading.Event(), {"jobs": queue.Queue(), "br": None, "prof": None, "opened": 0, "t": time.time(), "last": 0, "k": 0, "err": None, "enc": None, "ready": None, "lens": 0, "beat": time.time()}
    lock = threading.Condition()

    class S(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):
            pass

        def send(self, code, body=b"", kind="text/plain"):
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            k = self.path.split("?")[0].rsplit("/", 1)[-1]
            if k == "next":
                st["beat"] = time.time()
                return self.send(200, json.dumps(st["jobs"].get()).encode(), "application/json")
            f = src.get(alias.get(k, k))
            if not f:
                return self.send(404)
            kind = {"js": "text/javascript", "html": "text/html; charset=utf-8", "json": "application/json", "jpg": "image/jpeg"}.get(k.rsplit(".", 1)[-1], "application/octet-stream")
            self.send(200, rd(f), kind)

        def do_POST(self):
            b = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            st["beat"] = time.time()
            self.send(200)
            if self.path.startswith("/log"):
                t = b.decode("utf-8", "replace")
                ctx.log(t[:1500])
                if t.startswith("error"):
                    st["err"] = t[:1500]
                    done.set()
                if t.startswith("ready"):
                    st["ready"] = json.loads(t[6:])
                    done.set()
            elif self.path.startswith("/frame"):
                with lock:
                    st["got"] = (int(self.path.split("f=")[1]), b)
                    lock.notify_all()

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), S)
    srv.daemon_threads = True
    srv.handle_error = lambda *a: None                            # the browser goes away at the end: nothing to say about it
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    exe = browser()
    cmd = [exe, "--headless=new", "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--force-device-scale-factor=1", "--window-size=1280,900", "--ignore-gpu-blocklist",
           "--disable-background-timer-throttling", "--disable-renderer-backgrounding", "--disable-gpu-watchdog", "--force_high_performance_gpu", "--disable-features=msEdgeSidebarV2"]
    cmd += ["--use-angle=d3d11"] if os.name == "nt" else ["--no-sandbox", "--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"]
    cmd += ["http://127.0.0.1:%d/film.html?drive=1&w=%d&h=%d&n=%d&fps=%d" % (srv.server_address[1], W, H, n, FPS)]
    ctx.log(os.path.basename(exe) + " draws the film")
    ctx.progress(1, "Opening the set")

    def shut():
        if st["br"]:
            if os.name == "nt":                                   # with its helper processes: one of them may be the one that hangs
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(st["br"].pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            try:
                st["br"].kill()
                st["br"].wait(20)
            except Exception:
                pass
            time.sleep(1)
            shutil.rmtree(st["prof"], ignore_errors=True)
        st["br"] = None

    def launch():
        """a new browser, with a queue of its own: what the one before still waits for is not taken from this one"""
        shut()
        done.clear()
        st.update(jobs=queue.Queue(), err=None, ready=None, got=None, prof=tempfile.mkdtemp(prefix="atlasfilm"), fresh=True)
        st["br"] = subprocess.Popen(cmd[:1] + ["--user-data-dir=" + st["prof"]] + cmd[1:], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if not done.wait(300):
            raise RuntimeError("The browser did not open the set in five minutes")
        if st["err"]:
            raise RuntimeError(st["err"])

    def ask(f, n, c):
        with lock:
            st["got"] = None
            st["jobs"].put({"f": f, "n": n or 0, "c": c})
            t, most = time.time(), 300 if st["fresh"] else 120
            while not st["got"] or st["got"][0] != f:
                lock.wait(5)
                if st["err"]:
                    raise RuntimeError("the browser stopped: " + st["err"])
                if st["br"].poll() is not None:
                    raise RuntimeError("the browser closed by itself (code %s)" % st["br"].returncode)
                if time.time() - t > most:
                    raise RuntimeError("no answer for %d seconds" % most)
            b = st["got"][1]
        if len(b) != W * H * 4:
            raise RuntimeError("%d bytes" % len(b))
        st["fresh"] = False
        return b

    def frame(f, n=None, c=0):
        for k in range(5):
            try:
                if not st["br"]:
                    launch()
                return ask(f, n, c)
            except RuntimeError as e:
                why = str(e)
                ctx.log("Frame %d: %s. A new browser goes on from here (%d of 5)." % (f, why, k + 1))
                shut()
                time.sleep(3 + 10 * k)
        raise RuntimeError("Frame %d could not be drawn: %s" % (f, why))

    def sound(v, frames):
        """nothing when a piece can be read to its last frame; else what is wrong with it (asked three times: the fault may be the reading)"""
        for k in range(3):
            q = subprocess.run([ff, "-v", "error", "-i", v, "-map", "0:v", "-f", "null", "-progress", "pipe:1", "-"], capture_output=True, text=True, errors="replace")
            n = [int(x[6:]) for x in q.stdout.splitlines() if x.startswith("frame=")]
            if not q.returncode and not q.stderr.strip() and n and n[-1] == frames:
                return ""
            time.sleep(1)
        return ("%s frames; code %s; " % (n[-1] if n else 0, q.returncode) + q.stderr.strip())[:200]

    def show(b, f, i, total, secs):
        im = Image.frombuffer("RGBA", (W, H), b, "raw", "RGBA", 0, -1).convert("RGB")
        im.thumbnail((800, 800))
        for ql in (80, 62, 45, 30):
            o = io.BytesIO()
            im.save(o, "JPEG", quality=ql)
            if len(o.getvalue()) < 40000:
                break
        ctx.telemetry("render", {"image": "data:image/jpeg;base64," + base64.b64encode(o.getvalue()).decode(), "label": "%.1f s of the show" % (f / FPS), "i": i, "of": total, "secs": round(secs, 1)})

    try:
        launch()
        NF = int(st["ready"]["frames"])
        a, z = int(float(p.get("from_s") or 0) * FPS), int(float(p.get("to_s") or 0) * FPS) or NF
        z = min(z, NF)
        if step > 1 or p.get("only"):                              # only pictures, for a quick look
            L = [(int(float(x.strip().lstrip("c")) * FPS), "c" in x) for x in str(p.get("only")).split(",")] if p.get("only") else [(f, False) for f in range(a, z, step)]          # c248: the cover's camera
            T = []
            for i, (f, c) in enumerate(L):
                t = time.time()
                b = frame(f, c=int(c))
                T.append(time.time() - t)
                show(b, f, i + 1, len(L), T[-1])
                ctx.log("frame %d in %.2f s" % (f, T[-1]))
                Image.frombuffer("RGBA", (W, H), b, "raw", "RGBA", 0, -1).convert("RGB").save(ctx.output("pictures", "%s_%06.2fs.jpg" % ("cover" if c else "atlas", f / FPS)), quality=95, subsampling=0)
                ctx.progress(3 + 95 * (i + 1) / len(L), "Picture %d of %d, %.1f s each" % (i + 1, len(L), sum(T) / len(T)))
            return {"pictures": len(L), "seconds_a_frame": round(sum(T[1:] or T) / max(1, len(T[1:] or T)), 2)}
        pieces = [(s, min(s + PIECE, NF)) for s in range(0, NF, PIECE) if s < z and s + PIECE > a]
        path = lambda s: os.path.join(home, "p%05d.mp4" % s)          # noqa: E731
        total = sum(e - s for s, e in pieces)
        for s, e in pieces:                                       # the pieces kept from before: whole, and readable to the last frame?
            if os.path.exists(path(s)) and not os.path.exists(path(s) + ".ok"):
                ctx.progress(2, "Checking the frames drawn before, %.0f s" % (s / FPS))
                bad = sound(path(s), e - s)
                if bad:
                    ctx.log("The piece from frame %d is damaged (%s): it is drawn again" % (s, bad))
                    os.remove(path(s))
                else:
                    open(path(s) + ".ok", "w").close()
        have = sum(e - s for s, e in pieces if os.path.exists(path(s)))
        ctx.log("%d frames of %d x %d, %d pictures each; %d are done already" % (total, W, H, n, have))
        k, t0, last = 0, time.time(), 0
        for s, e in pieces:
            if os.path.exists(path(s)):
                continue
            tmp = path(s) + ".tmp.mp4"
            k0 = k
            for again in range(4):
                enc = subprocess.Popen([ff, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", "%dx%d" % (W, H), "-r", str(FPS), "-i", "-", "-vf", "vflip,scale=out_color_matrix=bt709:out_range=tv", "-c:v", "libx264", "-preset", "fast", "-crf", "12", "-pix_fmt", "yuv420p",
                                        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", tmp], stdin=subprocess.PIPE)
                try:
                    for f in range(s, e):
                        b = frame(f)
                        enc.stdin.write(b)
                        k += 1
                        if time.time() - last > 5:
                            last = time.time()
                            r = (last - t0) / k
                            left = (total - have - k) * r
                            show(b, f, have + k, total, r)
                            ctx.progress(2 + 90 * (have + k) / total, "Frame %d of %d, %.2f s each, about %d h %02d min left" % (have + k, total, r, left // 3600, left % 3600 // 60))
                except OSError as x:                              # the encoder went away
                    ctx.log("The encoder stopped at frame %d: %s" % (f, x))
                finally:
                    try:
                        enc.stdin.close()
                    except OSError:
                        pass
                    enc.wait()
                bad = "ffmpeg: code %s" % enc.returncode if enc.returncode else sound(tmp, e - s)
                if not bad:
                    break
                k = k0
                ctx.log("The piece from frame %d came out damaged (%s): once more" % (s, bad))
            else:
                raise RuntimeError("The piece from frame %d could not be written: %s" % (s, bad))
            os.replace(tmp, path(s))
            open(path(s) + ".ok", "w").close()
    finally:
        st["jobs"].put({"f": -1})
        time.sleep(0.5)
        shut()
        srv.shutdown()

    # ── the cut ──
    ctx.progress(93, "Cutting the film")
    lst = os.path.join(home, "list.txt")
    open(lst, "w").write("".join("file '%s'\n" % path(s).replace("\\", "/") for s, e in pieces))
    if a > 0 or z < NF:
        o = ctx.output("film", "Atlas NY27 part.mp4")
        subprocess.run([ff, "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", o], check=True)
        subprocess.run([ff, "-v", "error", "-y", "-i", o, "-vf", "scale=%d:-2" % (1280 if W > H else 720), "-crf", "25", "-pix_fmt", "yuv420p", "-movflags", "+faststart", ctx.output("film", "Atlas NY27 part small.mp4")], check=True)
        return {"seconds_a_frame": round((time.time() - t0) / max(1, k), 2)}
    import importlib.util
    spec = importlib.util.spec_from_file_location("atlas_cut", src["atlas_cut.py"])
    cut = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cut)
    cut.cut(ctx, ff, lst, W, H, FPS, NF, src, home)
    return {"frames": NF, "seconds_a_frame": round((time.time() - t0) / max(1, k), 2)}
