"""Atlas and the red button: the edit. Frames, titles, fades and music become one film.
   python film_cut.py frames_dir out.mp4 [music] [first last]"""
import os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); FPS, BEAT = 30, .6
font = lambda w, s: ImageFont.truetype(os.path.join(HERE, 'inter-latin-%s-normal.woff2' % w), int(s))
def ease(x): x = min(max(x, 0.0), 1.0); return x * x * (3 - 2 * x)
# beats from, to, title, words under it
CAPTIONS = [(2.5, 11, 'The last shift of 2026', 'Atlas is on patrol.'), (18, 33, 'This is not an animation', 'It is a real simulation. A trained policy keeps Atlas balanced on two\nwheels and decides every movement, 50 times a second.'), (74, 87, 'It learned to dance by copying people', 'How to do it on wheels, it had to find out by itself.')]
END = 208
def text(d, xy, s, f, fill, anchor='la', track=0.0, gap=1.35):
    y = xy[1]
    for line in s.split('\n'): d.text((xy[0], y), line, font=f, fill=fill, anchor=anchor); y += f.size * gap
def layer(W, H, draw, shade=.75, blur=.012):
    """white words with a soft shadow, as (picture, how much it covers)"""
    im = Image.new('L', (W, H), 0); draw(ImageDraw.Draw(im)); a = np.asarray(im, np.float32) / 255; sh = np.asarray(im.filter(ImageFilter.GaussianBlur(W * blur)), np.float32) / 255; return a, np.clip(sh * 2.2, 0, 1) * shade
def titles(W, H):
    L = []
    for a, b, t, s in CAPTIONS:
        def dr(d, t=t, s=s): text(d, (W * .062, H * .735), t, font('700', H * .060), 255); text(d, (W * .063, H * .735 + H * .082), s, font('500', H * .0285), 225)
        L.append((lambda x, a=a, b=b: min(ease((x - a) / 1.2), ease((b - x) / 1.2)), layer(W, H, dr), (1, 1, 1)))
    def big(d): text(d, (W / 2, H * .29), 'Happy 2027', font('700', H * .205), 255, 'mm')
    def sub(d): text(d, (W / 2, H * .455), 'from EsaSim', font('500', H * .058), 255, 'mm')
    f = lambda x: min(ease((x - (END - 14)) / 2), ease((END + 1.5 - x) / 2)); L += [(f, layer(W, H, big), (1.0, .90, .66)), (lambda x: min(ease((x - (END - 12)) / 2), ease((END + 1.5 - x) / 2)), layer(W, H, sub), (1, 1, 1))]; return L
def card(W, H):
    im = Image.new('RGB', (W, H), (3, 4, 8)); d = ImageDraw.Draw(im); text(d, (W / 2, H * .335), 'Thank you, Boston Dynamics', font('700', H * .078), (244, 246, 250), 'mm'); text(d, (W / 2, H * .475), 'This video is a tribute to the tremendous work done at Boston Dynamics.\nThank you for letting us dream with your incredible robots.', font('500', H * .034), (206, 214, 228), 'mm', gap=1.5)
    text(d, (W / 2, H * .72), 'Every movement of Atlas was simulated and performed by a trained policy in EsaSim.\nIndependent tribute, not made or endorsed by Boston Dynamics.\nMovements captured by Mixamo. Music composed with ACE-Step.', font('500', H * .0195), (128, 140, 160), 'mm', gap=1.6); return np.asarray(im, np.float32) / 255
def grade(x, i, rng, V):
    """the last touch: darker corners and fine grain, so that it feels filmed"""
    g = rng[i % len(rng)]; return np.clip(x * V + g * (.35 + .65 * (1 - x.mean(-1, keepdims=True))), 0, 1)
def cut(frames, out, music=None, first=0, last=None, note=print, crf=16):
    import imageio_ffmpeg
    last = int(((END * BEAT) + 11) * FPS) if last is None else last; names = {int(f[1:6]): os.path.join(frames, f) for f in os.listdir(frames) if f.startswith('f') and f.endswith('.jpg')}; W, H = Image.open(names[min(names)]).size; T, C = titles(W, H), card(W, H); r = np.random.default_rng(1); N = [np.asarray(Image.fromarray(r.normal(128, 30, (H, W)).clip(0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(.6)), np.float32)[..., None] / 255 * .055 - .0276 for _ in range(6)]
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); V = 1 - .30 * np.clip(((xx / W - .5) ** 2 * 1.25 + (yy / H - .5) ** 2) * 1.9 - .10, 0, 1)[..., None] ** 1.3; a = ['-ss', '%.3f' % (first / FPS), '-i', music] if music else []
    p = subprocess.Popen([imageio_ffmpeg.get_ffmpeg_exe(), '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H), '-r', str(FPS), '-i', '-'] + a + ['-c:v', 'libx264', '-preset', 'slow', '-crf', str(crf), '-pix_fmt', 'yuv420p', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-vf', 'scale=out_color_matrix=bt709'] + (['-c:a', 'aac', '-b:a', '256k', '-shortest'] if music else []) + ['-movflags', '+faststart', out], stdin=subprocess.PIPE)
    got = None
    for f in range(first, last + 1):
        x = f / FPS / BEAT; e = ease((x - (END + 1)) / 2.5)
        if f in names: got = np.asarray(Image.open(names[f]).convert('RGB'), np.float32) / 255
        im = grade(got, f, N, V) if e < 1 else C
        if e < 1:
            for w, (t, sh), c in T:
                k = w(x)
                if k > 0: im = im * (1 - (sh * k)[..., None] * .8); im = im * (1 - (t * k)[..., None]) + np.array(c, np.float32) * (t * k)[..., None]
            im = im * ease(f / FPS / 1.2) * (1 - e) + C * e
        im = im * (1 - ease((f - (((END * BEAT) + 11) * FPS - 24)) / 24)); p.stdin.write((np.clip(im, 0, 1) * 255 + .5).astype(np.uint8).tobytes())
        if f % 150 == 0: note('Cutting %d of %d' % (f - first, last - first))
    p.stdin.close(); p.wait(); return out
if __name__ == '__main__': a = sys.argv; cut(a[1], a[2], a[3] if len(a) > 3 and a[3] != '-' else None, int(a[4]) if len(a) > 4 else 0, int(a[5]) if len(a) > 5 else None)
