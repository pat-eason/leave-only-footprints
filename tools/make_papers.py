"""Victorian wallpaper prints, drawn from scratch: one 21-inch (0.53 m) repeat each, hung with a half drop.
R = main figure, G = second colour (flowers, buds), B = the dark key line. Colours come from the stage's styles.
Run with a Python that has numpy (Blender's own does):  make_papers.py <out folder>"""
import numpy as np, struct, sys, zlib
from math import sin, cos, pi, tau
N = 1024
class Print:
    def __init__(s, drop=True): s.l = np.zeros((3, N, N), np.float32); s.drop = drop
    def disc(s, k, x, y, r, v=1.0):
        for dx, dy in ([(0, 0), (.5, .5)] if s.drop else [(0, 0)]):
            cx, cy = ((x + dx) % 1) * N, ((y + dy) % 1) * N; R = r * N; m = int(R + 2)
            ix = np.arange(int(cx) - m, int(cx) + m + 1); iy = np.arange(int(cy) - m, int(cy) + m + 1)
            d = np.hypot(ix[None] - cx, iy[:, None] - cy); a = np.clip(R - d + .5, 0, 1) * v; g = np.ix_(iy % N, ix % N); s.l[k][g] = np.maximum(s.l[k][g], a)
    def wipe(s, x, y, r):       # clear the ground under a flower so the leaves pass behind it
        for dx, dy in ([(0, 0), (.5, .5)] if s.drop else [(0, 0)]):
            cx, cy = ((x + dx) % 1) * N, ((y + dy) % 1) * N; R = r * N; m = int(R + 2); ix = np.arange(int(cx) - m, int(cx) + m + 1); iy = np.arange(int(cy) - m, int(cy) + m + 1)
            a = np.clip(R - np.hypot(ix[None] - cx, iy[:, None] - cy) + .5, 0, 1); g = np.ix_(iy % N, ix % N)
            for k in range(3): s.l[k][g] *= 1 - a
    def stroke(s, k, p, w, v=1.0):
        for (x, y), r in zip(p, w): s.disc(k, x, y, r, v)
    def leaf(s, x, y, a, L, W, curl=0.0, k=0, lobes=0, mirror=False, vein=True):
        for sg in ([1, -1] if mirror else [1]):
            n = max(12, int(L * N / 2.5)); t = np.linspace(0, 1, n); an = a + curl * t ** 1.3; px = np.cumsum(np.sin(an)) * L / n; py = -np.cumsum(np.cos(an)) * L / n
            w = W * np.sin(pi * np.clip(t, 0, 1) ** .72) ** .85 + .0012
            if lobes: w = w * (.74 + .26 * np.abs(np.sin(t * lobes * pi)))
            P = [(sg * (x + px[i]) if mirror else x + px[i], y + py[i]) for i in range(n)]; s.stroke(k, P, w)
            if vein:
                j = int(n * .86); s.stroke(2, P[:j], np.linspace(.0024, .0008, j))
                for q in np.linspace(.2, .72, 4 if W > .02 else 0):
                    i = int(q * n); b = an[i]
                    for side in (1, -1):
                        m = 12; u = np.linspace(0, 1, m) * w[i] * .8; ba = b + side * .75; s.stroke(2, [(P[i][0] + sg * sin(ba) * z, P[i][1] - cos(ba) * z) for z in u], np.linspace(.0013, .0006, m))
    def flower(s, x, y, r, petals=6, turn=0.0, rings=2):
        s.wipe(x, y, r * 1.10)
        for q in range(rings):
            rr = r * (1 - q * .42)
            for i in range(petals):
                a = turn + i * tau / petals + q * pi / petals; cx, cy = x + sin(a) * rr * .62, y - cos(a) * rr * .62; s.disc(1, cx, cy, rr * .37)
                for z in np.linspace(-1.1, 1.1, 26): s.disc(2, cx + sin(a + z) * rr * .36, cy - cos(a + z) * rr * .36, .0014)
        s.disc(1, x, y, r * .3)
        for i in range(9): s.disc(2, x + sin(i * tau / 9) * r * .12, y + cos(i * tau / 9) * r * .12, .0022)
    def png(s, path):
        im = (np.clip(np.moveaxis(s.l, 0, 2), 0, 1) * 255 + .5).astype(np.uint8); raw = b"".join(b"\0" + r.tobytes() for r in im); ch = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
        open(path, "wb").write(b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", N, N, 8, 2, 0, 0, 0)) + ch(b"IDAT", zlib.compress(raw, 9)) + ch(b"IEND", b""))
def damask():
    p = Print(); t = np.linspace(0, 1, 420)
    for sg in (1, -1):          # the ogee frame
        P = [(sg * (.25 - .235 * cos(tau * z) * .98), z) for z in t]; p.stroke(0, P, .0055 + .0035 * np.sin(t * tau * 8) ** 2)
        for i in range(12):
            z = (i + .5) / 12; x = .25 - .235 * cos(tau * z) * .98; d = .235 * tau * sin(tau * z); a = np.arctan2(-d, 1.0) * (1 if sg > 0 else -1)
            for q in (1, -1): p.leaf(sg * x, z, -a + q * .85, .044, .0085, -q * .7, vein=False)
    y = .20                      # the palmette: overlapping broad leaves inside a pointed shield, as on a woven damask
    for i, (a, L, W, cu) in enumerate([(1.75, .125, .030, -1.1), (1.25, .170, .036, -1.0), (.80, .225, .040, -.85), (.40, .275, .042, -.5), (0, .310, .046, 0)]): p.leaf(.006 * (4 - i), y, a, L, W, cu, lobes=3, mirror=a > 0)
    t = np.linspace(0, 1, 300)
    for sg in (1, -1):
        P = [(sg * .148 * sin(pi * z ** .80) ** .9, y + .075 - .455 * z) for z in t]; p.stroke(0, P, np.full(300, .0034))
        for i in range(9): z = .10 + i * .09; p.disc(1, sg * (.148 * sin(pi * z ** .80) ** .9 + .013), y + .075 - .455 * z, .0046)
        c = np.linspace(0, 1, 150); an = 2.6; ax, ay = 0., y + .03; Q = []
        for q in c: an -= .045 * (.3 + q * 1.4); ax += sin(an) * .0017; ay -= cos(an) * .0017; Q.append((sg * ax, ay))
        p.stroke(0, Q, .0062 - c * .0040); p.disc(1, *Q[-1], .0085)
    p.leaf(0, y + .03, pi, .115, .016); p.flower(0, y + .012, .040, 7)
    return p
def foliage():
    p = Print(); t = np.linspace(0, 1, 460); f = lambda z: .14 * sin(tau * z)
    for ph in (0,): p.stroke(0, [(f(z) + .012 * sin(tau * 2 * z), z) for z in t], np.full(460, .0052))
    rng = np.random.default_rng(11)
    for i in range(10):
        z = (i + .3) / 10; x = f(z) + .012 * sin(tau * 2 * z); sd = 1 if i % 2 else -1; tilt = -np.arctan(.14 * tau * cos(tau * z)); L = .175 + .04 * rng.random()
        p.leaf(x, z, tilt + sd * (.85 + .2 * rng.random()), L, .030 + .006 * rng.random(), sd * (1.0 + .5 * rng.random()), lobes=6)
        p.leaf(x, z + .03, tilt - sd * .7, .085, .013, -sd * .9)
        c = np.linspace(0, 1, 90); ax, ay = x, z + .05; pts = []; an = tilt + sd * .4
        for q in c: an += sd * .085 * (.4 + q * 1.5); ax += sin(an) * .0021; ay -= cos(an) * .0021; pts.append((ax, ay))
        p.stroke(0, pts, .0026 - c * .0014); p.disc(1, *pts[-1], .0062)
    
    for a, L, W, cu in [(.2, .17, .030, .9), (1.35, .16, .028, .9), (2.5, .17, .030, .9), (3.6, .16, .028, .9), (4.9, .17, .030, .9), (.8, .11, .012, -.8), (3.05, .11, .012, -.8), (5.5, .11, .012, -.8)]: p.leaf(.25, .75, a, L, W, cu, lobes=5)
    p.flower(.25, .75, .064, 9, .1, 3); p.flower(.145, .245, .058, 8, .2, 3); p.flower(-.15, .74, .046, 6, .5, 2); return p
def stripe():
    p = Print(False); x = (np.arange(N) + .5) / N
    for c in (.125, .625):       # satin bands, each edged by a pair of fine lines
        p.l[0] = np.maximum(p.l[0], np.clip((.078 - np.abs(x - c)) * N, 0, 1)[None] * .42)
        for e in (-.094, .094): p.l[0] = np.maximum(p.l[0], np.clip((.0022 - np.abs(x - c - e)) * N + .5, 0, 1)[None])
    t = np.linspace(0, 1, 400)
    for k, c in enumerate((.375, .875)):
        p.stroke(0, [(c + .021 * sin(tau * 2 * z + k * pi), z) for z in t], np.full(400, .0021))
        for i in range(12): z = i / 12; sd = 1 if i % 2 else -1; p.leaf(c + .021 * sin(tau * 2 * z + k * pi), z, sd * .95, .036, .0072, sd * .5, vein=False)
        for i in range(2): z = (i * .5 + .125 + k * .25) % 1; p.flower(c, z, .024, 6, .3, 2)
    return p
def trellis():
    p = Print(); t = np.linspace(0, .5, 260)
    for sg in (1, -1): p.stroke(0, [(sg * z + sg * .006 * sin(z * tau * 6), z) for z in t], .0017 + .0010 * np.sin(t * tau * 12) ** 2); p.stroke(0, [(sg * z + sg * .006 * sin(z * tau * 6), z + .0) for z in t + .5], np.full(260, .0017))
    for i in range(6): p.leaf(0, 0, i * tau / 6 + .5, .055, .0085, .5, vein=False)
    p.flower(0, 0, .025, 5, 0, 2)
    for a in (-.5, 0, .5): p.leaf(0, .53, a, .062, .0085, a * .8, vein=False)
    p.flower(0, .462, .014, 5, 0, 1); p.disc(1, .034, .478, .0065); p.disc(1, -.034, .478, .0065); return p
if __name__ == "__main__":
    for f in (damask, foliage, stripe, trellis): f().png("%s/paper_%s.png" % (sys.argv[1], f.__name__))
