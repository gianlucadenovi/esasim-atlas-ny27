"""The cut of the film: cover, what you are about to see, the tribute, the show, the wishes, where to run it, the credits, the closing clip; with its sound, and the cover also as the file's own picture."""
import os
import subprocess

COVER, CARDS_IN, CARDS_OUT, CLOSING = 3.6, (("1_not_an_animation", 9.0), ("2_tribute", 6.0)), (("3_wishes", 5.5), ("4_live", 6.5), ("5_creditsc", 9.0)), 10.0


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

    a, z = os.path.join(home, "in.mp4"), os.path.join(home, "out.mp4")
    ctx.progress(93, "The titles")
    cards(a, (("0_cover", COVER),) + CARDS_IN, True)
    cards(z, CARDS_OUT)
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
    for name, w, h, crf in (("4K", W, H, 17), ("HD", W // 2, H // 2, 18)) if max(W, H) > 2000 else (("HD", W, H, 18),):
        shape = "mobile" if H > W else "wide"
        out = ctx.output("film", "Atlas NY27 %s %s.mp4" % (shape, name))
        ctx.progress(95 if name == "4K" else 98, "Writing the %s film" % name)
        f = "scale=%d:%d:flags=lanczos,setsar=1,fps=%d,format=yuv420p" % (w, h, FPS)
        g = "[0:v]%s[a];[1:v]%s[b];[2:v]%s[c];[3:v]trim=0:%.2f,setpts=PTS-STARTPTS,%s[d];[a][b][c][d]concat=n=4:v=1[v]" % (f, f, f, CLOSING, f)
        r = subprocess.run([ff, "-v", "error", "-y", "-i", a, "-f", "concat", "-safe", "0", "-i", lst, "-i", z, "-i", clip, "-i", snd, "-i", jpg, "-filter_complex", g, "-map", "[v]", "-map", "4:a", "-map", "5:v", "-c:v:0", "libx264", "-preset", "medium", "-crf", str(crf),
                            "-maxrate", "70M" if name == "4K" else "24M", "-bufsize", "120M" if name == "4K" else "48M", "-profile:v:0", "high", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-c:a", "copy", "-c:v:1", "copy", "-disposition:v:1", "attached_pic",
                            "-metadata", "title=Atlas NY27: Happy 2027", "-metadata", "artist=Gianluca De Novi, PhD", "-metadata", "comment=Trained policies in a physics simulation. Run it live on EsaSim: esacode.com", "-movflags", "+faststart", out], capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError("ffmpeg: " + r.stderr[-1500:])
        ctx.log("%s: %.0f MB" % (os.path.basename(out), os.path.getsize(out) / 1e6))
