"""The cut of the film: cover, what you are about to see, the tribute, the show, the wishes, where to run it, the credits, the closing clip; with its sound, and the cover also as the file's own picture."""
import os
import subprocess

COVER, CARDS_IN, CARDS_OUT, SUB, CREDITS, CLOSING = 3.6, (("1_not_an_animation", 9.0), ("2_tribute", 6.0)), (("3_wishes", 5.5), ("4_live", 6.5)), 5.5, (("5_creditsc", 9.0),), 10.0


def cut(ctx, ff, lst, W, H, FPS, NF, src, home):
    import cv2
    import numpy as np
    k = "t_" if H > W else "w_"

    def still(name):
        p = src.get(k + name + ".png") or src.get(k + name + ".jpg")
        im = cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_COLOR)
        return cv2.resize(im, (W, H), interpolation=cv2.INTER_AREA if im.shape[1] > W else cv2.INTER_CUBIC) if im.shape[1] != W else im

    enc = ["-c:v", "libx264", "-preset", "fast", "-crf", "10", "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"]

    def cards(out, L, first=False):
        q = subprocess.Popen([ff, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "%dx%d" % (W, H), "-r", str(FPS), "-i", "-", "-vf", "scale=out_color_matrix=bt709:out_range=tv"] + enc + [out], stdin=subprocess.PIPE)
        for i, (name, s) in enumerate(L):
            im, n = still(name), int(round(s * FPS))
            for f in range(n):
                t = f / FPS
                z = 1 + 0.022 * f / n                                # a slow step forward
                a = min(1, (s - t) / 0.7) * (1 if first and i == 0 else min(1, t / 0.7))
                a = a * a * (3 - 2 * a)
                M = np.array([[z, 0, (1 - z) * W / 2], [0, z, (1 - z) * H / 2]], np.float32)
                y = cv2.warpAffine(im, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
                q.stdin.write((y if a > 0.999 else cv2.convertScaleAbs(y, alpha=a)).tobytes())
            ctx.log("card " + name)
        q.stdin.close()
        if q.wait():
            raise RuntimeError("The cards could not be written")

    a, z, y = os.path.join(home, "in.mp4"), os.path.join(home, "out.mp4"), os.path.join(home, "credits.mp4")
    ctx.progress(93, "The titles")
    cards(a, (("0_cover", COVER),) + CARDS_IN, True)
    cards(z, CARDS_OUT)
    cards(y, CREDITS)
    sub = src["sub_t.mp4" if H > W else "sub_w.mp4"]                 # like, subscribe, bell: a small animation
    def whole(name):                                                # large files come in parts: name.part0, name.part1 ...
        o = os.path.join(home, name)
        with open(o, "wb") as w:
            for n in sorted(n for n in src if n.startswith(name + ".part")):
                w.write(open(src[n], "rb").read())
        return o

    snd = whole("film-sound.m4a")
    jpg = os.path.join(home, "cover.jpg")
    im = still("0_cover")
    s = 1280 / max(W, H)
    cv2.imencode(".jpg", cv2.resize(im, (int(W * s), int(H * s)), interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 92])[1].tofile(jpg)
    clip = whole("closing_t.mp4" if H > W else "closing_w.mp4")
    # Every part of the film is written on its own, read back to its last frame, and written again if anything is wrong with it; then they are joined without touching them.
    pieces = [l.split("'")[1] for l in open(lst) if "'" in l]
    n_in, n_out, n_sub, n_cred, n_clip = [sum(int(round(s * FPS)) for _, s in L) for L in (((0, COVER),) + CARDS_IN, CARDS_OUT, ((0, SUB),), CREDITS, ((0, CLOSING),))]
    parts = [(a, n_in, "")] + [(p, min(300, NF - 300 * j), "") for j, p in enumerate(pieces)] + [(z, n_out, ""), (sub, n_sub, ""), (y, n_cred, ""), (clip, n_clip, "trim=0:%.2f,setpts=PTS-STARTPTS," % CLOSING)]

    def run(cmd):
        return subprocess.run([ff, "-v", "error"] + cmd, capture_output=True, text=True, errors="replace")

    def count(v):
        q = run(["-i", v, "-map", "0:v:0", "-f", "null", "-progress", "pipe:1", "-"])
        n = [int(x[6:]) for x in q.stdout.splitlines() if x.startswith("frame=")]
        return (n[-1] if n else 0) if not q.returncode and not q.stderr.strip() else -1

    for name, w, h, crf in (("4K", W, H, 17), ("HD", W // 2, H // 2, 18)) if max(W, H) > 2000 else (("HD", W, H, 18),):
        shape = "mobile" if H > W else "wide"
        out = ctx.output("film", "Atlas NY27 %s %s.mp4" % (shape, name))
        done = []
        for i, (p, n, pre) in enumerate(parts):
            ctx.progress((94 if name == "4K" else 97.5) + 3 * i / len(parts), "Writing the %s film, part %d of %d" % (name, i + 1, len(parts)))
            o = os.path.join(home, "part-%s-%02d.mp4" % (name, i))
            for t in range(6):
                r = run(["-y", "-i", p, "-an", "-vf", pre + "scale=%d:%d:flags=lanczos,setsar=1,fps=%d,format=yuv420p" % (w, h, FPS), "-frames:v", str(n), "-c:v", "libx264", "-preset", "medium", "-crf", str(crf), "-maxrate", "70M" if name == "4K" else "24M", "-bufsize", "120M" if name == "4K" else "48M",
                         "-profile:v", "high", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-video_track_timescale", "15360", o])
                ok = not r.returncode and not r.stderr.strip()
                got = count(o) if ok else None
                if ok and got == n:
                    break
                ctx.log("part %d of the %s film: code %s, %s frames of %d %s: once more" % (i + 1, name, r.returncode, got, n, r.stderr.strip()[-300:]))
            else:
                raise RuntimeError("Part %d of the %s film (%s) could not be written" % (i + 1, name, os.path.basename(p)))
            done.append(o)
        l2 = os.path.join(home, "parts-%s.txt" % name)
        open(l2, "w").write("".join("file '%s'\n" % o.replace("\\", "/") for o in done))
        total = sum(n for _, n, _ in parts)
        for t in range(4):
            r = run(["-y", "-f", "concat", "-safe", "0", "-i", l2, "-i", snd, "-i", jpg, "-map", "0:v", "-map", "1:a", "-map", "2:v", "-c", "copy", "-disposition:v:1", "attached_pic",
                     "-metadata", "title=Atlas NY27: Happy 2027", "-metadata", "artist=Gianluca De Novi, PhD", "-metadata", "comment=Trained policies in a physics simulation. Run it live on EsaSim: esacode.com", "-movflags", "+faststart", out])
            got = count(out)
            if not r.returncode and got == total:
                break
            ctx.log("joining the %s film: code %s, %s frames of %d %s: once more" % (name, r.returncode, got, total, r.stderr.strip()[-300:]))
        else:
            raise RuntimeError("The %s film could not be joined" % name)
        for o in done:
            os.remove(o)
        ctx.log("%s: %d frames, %.0f MB" % (os.path.basename(out), total, os.path.getsize(out) / 1e6))
        if name == "HD":                                                 # to look at from a phone: a small copy, and one picture every five seconds
            small = ctx.output("film", "Atlas NY27 %s preview.mp4" % shape)
            run(["-y", "-i", out, "-map", "0:v:0", "-map", "0:a", "-vf", "scale=%s,fps=30" % ("-2:360" if W > H else "-2:480"), "-c:v", "libx264", "-preset", "slow", "-b:v", "112k", "-maxrate", "400k", "-bufsize", "2M", "-c:a", "aac", "-b:a", "64k", "-movflags", "+faststart", small])
            run(["-y", "-i", out, "-map", "0:v:0", "-vf", "select='not(mod(n,%d))',scale=%d:-2,tile=%s" % (5 * FPS, 480 if W > H else 270, "6x11" if W > H else "11x6"), "-frames:v", "1", "-fps_mode", "vfr", "-q:v", "4", ctx.output("pictures", "%s, every five seconds.jpg" % shape)])
