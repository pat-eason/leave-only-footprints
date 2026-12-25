"""The small wares of the house: transfer-printed china whole, stacked, dirty and smashed, bottles, preserving jars, the medicine shelf, food tins, an enamel basin, coal.
Everything is drawn here: prints, labels, rust and stains in numpy, shapes as turned profiles, the breakage as real pieces of the same plates. Millimetres until the very end. -> game/assets/kit/china.glb
blender -b --factory-startup -P tools/blender/build_china.py            (LOOK=<folder> also writes the painted sheets there; needs the Mac's fonts for the labels)"""
import bpy, bmesh, math, os, random, pathlib, tempfile, time
import numpy as np
from mathutils import Vector as V, Matrix as M, Euler, geometry, noise
from mathutils.bvhtree import BVHTree
from math import pi, tau, sin, cos, hypot, atan2, ceil
R = pathlib.Path(__file__).resolve().parents[2]; bpy.ops.wm.read_factory_settings(use_empty=True); T0 = time.time(); LOOK = os.environ.get("LOOK", ""); f4 = np.float32
def ss(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
# ================================================================ painting
def N(h, w, s, o=4, seed=0, wrap=False, g=.5, st=1.):
    """noise, mean 0, spread 1; s = size of the biggest blobs in pixels, o octaves below it, st stretches them along x. Made from its spectrum, so it has no grid and always joins up"""
    W = w if wrap else w + int(min(w, s * st)); H = h + int(min(h, s)); rng = np.random.default_rng(seed + 7919); F = np.fft.rfft2(rng.standard_normal((H, W))); f = np.hypot(np.fft.rfftfreq(W)[None] * st, np.fft.fftfreq(H)[:, None]) + 1e-9; A = np.zeros_like(f)
    for i in range(o):
        if s / 2 ** i < 1.6: break
        A += g ** i * np.exp(-(np.log(f * s * 1.6 / 2 ** i) / .55) ** 2) / f
    a = np.fft.irfft2(F * A, (H, W))[:h, :w]; return ((a - a.mean()) / (a.std() + 1e-9)).astype(f4)
def cells(h, w, s, seed=0, wrap=False, jit=.9):
    """distance to the nearest seed and to the border between two cells, and which cell (0..1)"""
    rng = np.random.default_rng(seed + 31); gx = max(3, round(w / s)); sx = w / gx; gy = int(ceil(h / s)) + 1; J = rng.random((gy + 4, gx + 4, 3)).astype(f4)
    if wrap: J[:, -4:] = J[:, :4]
    y, x = np.mgrid[0:h, 0:w].astype(f4); y /= s; x /= sx; iy = y.astype(int); ix = x.astype(int); F1 = np.full((h, w), 9, f4); F2 = F1.copy(); I = F1.copy()
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            jx = (ix + dx) % gx if wrap else ix + dx + 1; q = J[iy + dy + 1, jx]; d = np.hypot(ix + dx + .5 + (q[..., 0] - .5) * jit - x, iy + dy + .5 + (q[..., 1] - .5) * jit - y); n = d < F1; F2 = np.where(n, F1, np.minimum(F2, d)); I = np.where(n, q[..., 2], I); F1 = np.where(n, d, F1)
    return F1 * s, (F2 - F1) * s * .5, I
def blur(a, s):
    r = max(1, int(s * 2.5)); k = np.exp(-.5 * (np.arange(-r, r + 1) / s) ** 2); k /= k.sum()
    for ax in (0, 1): p = np.pad(a, [(r, r) if i == ax else (0, 0) for i in range(a.ndim)], "edge"); a = sum(k[i] * np.take(p, np.arange(i, i + a.shape[ax]), ax) for i in range(2 * r + 1))
    return a.astype(f4)
def seg(m, x0, y0, x1, y1, w0, w1=None, v=1.):
    """a stroke with round ends into mask m (y up)"""
    w1 = w0 if w1 is None else w1; p = max(w0, w1) + 1.5; a, b = max(0, int(min(x0, x1) - p)), min(m.shape[1], int(max(x0, x1) + p) + 1); c, d = max(0, int(min(y0, y1) - p)), min(m.shape[0], int(max(y0, y1) + p) + 1)
    if a >= b or c >= d: return
    y, x = np.mgrid[c:d, a:b].astype(f4); dx, dy = x1 - x0, y1 - y0; L = dx * dx + dy * dy; t = np.clip(((x - x0) * dx + (y - y0) * dy) / L, 0, 1) if L > 0 else 0 * x
    e = np.hypot(x - x0 - t * dx, y - y0 - t * dy); w = w0 + (w1 - w0) * t; m[c:d, a:b] = np.maximum(m[c:d, a:b], np.clip(w - e + .5, 0, 1) * np.minimum(1, w * 2) * v)
def line(m, pts, w0, w1=None, v=1.):
    n = len(pts) - 1; w1 = w0 if w1 is None else w1
    for i in range(n): seg(m, *pts[i], *pts[i + 1], w0 + (w1 - w0) * i / n, w0 + (w1 - w0) * (i + 1) / n, v)
def dot(m, x, y, r, v=1., ry=None, rot=0.):
    ry = ry or r; q = max(r, ry) + 1.5; a, b = max(0, int(x - q)), min(m.shape[1], int(x + q) + 1); c, d = max(0, int(y - q)), min(m.shape[0], int(y + q) + 1)
    if a >= b or c >= d: return
    Y, X = np.mgrid[c:d, a:b].astype(f4); X -= x; Y -= y; u = X * cos(rot) + Y * sin(rot); w = Y * cos(rot) - X * sin(rot); e = np.hypot(u / r, w / ry); m[c:d, a:b] = np.maximum(m[c:d, a:b], np.clip((1 - e) * min(r, ry) + .5, 0, 1) * v)
def rub(m, x, y, r, ry=None, rot=0.): k = np.zeros_like(m); dot(k, x, y, r, 1., ry, rot); m *= 1 - k
def leaf(m, x, y, a, L, W, v=1., vein=None):
    n = max(5, int(L / 2)); P = []
    for i in range(n + 1): t = i / n; b = a + .5 * t; x += cos(b) * L / n; y += sin(b) * L / n; dot(m, x, y, max(.4, W * sin(pi * min(1, t * .92 + .06)) ** .8), v); P.append((x, y))
    if vein is not None: line(vein, P[:-1], .5, .25)
def tris(m, P, T, v=1., q=3):
    """triangles, sampled q x q per pixel"""
    P = np.asarray(P, f4); a, b = max(0, int(P[:, 0].min()) - 1), min(m.shape[1], int(P[:, 0].max()) + 2); c, d = max(0, int(P[:, 1].min()) - 1), min(m.shape[0], int(P[:, 1].max()) + 2)
    if a >= b or c >= d: return
    S = np.zeros(((d - c) * q, (b - a) * q), bool); K = (P - (a, c)) * q
    for t in T:
        A, B, C = K[t[0]], K[t[1]], K[t[2]]; x0 = max(0, int(min(A[0], B[0], C[0]))); x1 = min(S.shape[1], int(max(A[0], B[0], C[0])) + 2); y0 = max(0, int(min(A[1], B[1], C[1]))); y1 = min(S.shape[0], int(max(A[1], B[1], C[1])) + 2)
        if x0 >= x1 or y0 >= y1: continue
        x = np.arange(x0, x1)[None] + .5; y = np.arange(y0, y1)[:, None] + .5; e = [(Q[0] - p[0]) * (y - p[1]) - (Q[1] - p[1]) * (x - p[0]) for p, Q in ((A, B), (B, C), (C, A))]; S[y0:y1, x0:x1] |= ((e[0] >= 0) & (e[1] >= 0) & (e[2] >= 0)) | ((e[0] <= 0) & (e[1] <= 0) & (e[2] <= 0))
    k = S.reshape(d - c, q, b - a, q).mean((1, 3)).astype(f4); m[c:d, a:b] = np.maximum(m[c:d, a:b], k * v)
def poly(m, pts, v=1.): tris(m, pts, geometry.tessellate_polygon([[V((x, y, 0)) for x, y in pts]]), v)
SF = "/System/Library/Fonts/"; SU = SF + "Supplemental/"; FONT = {"times": SU + "Times New Roman Bold.ttf", "georgia": SU + "Georgia Bold.ttf", "script": SU + "Brush Script.ttf", "snell": SU + "SnellRoundhand.ttc", "narrow": SU + "Arial Narrow Bold.ttf", "sans": SU + "Arial Bold.ttf", "impact": SU + "Impact.ttf", "courier": SU + "Courier New Bold.ttf", "slab": SU + "Rockwell.ttc", "caslon": SU + "BigCaslon.ttf", "copper": SU + "Copperplate.ttc", "futura": SU + "Futura.ttc", "hand": SU + "Bradley Hand Bold.ttf", "italic": SU + "Georgia Italic.ttf", "didot": SU + "Didot.ttc"}
_gl = {}
def glyphs(s, font, extrude=0., bevel=0., res=3):
    k = (s, font, extrude, bevel)
    if k not in _gl:
        cu = bpy.data.curves.new("t", "FONT"); cu.body = s; cu.resolution_u = res; cu.extrude = extrude; cu.bevel_depth = bevel; cu.bevel_resolution = 0
        if os.path.exists(FONT[font]): cu.font = bpy.data.fonts.load(FONT[font], check_existing=True)
        o = bpy.data.objects.new("t", cu); bpy.context.collection.objects.link(o); dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); me.calc_loop_triangles()
        P = np.array([v.co for v in me.vertices], f4).reshape(-1, 3); T = [tuple(t.vertices) for t in me.loop_triangles]; bpy.data.objects.remove(o); P[:, 0] -= (P[:, 0].min() + P[:, 0].max()) / 2; _gl[k] = (P, T)
    return _gl[k]
def text(m, s, font, size, x, y, fit=None, sx=1., rot=0., arc=None, v=1.):
    """centred on x, standing on y; fit = widest it may get; arc = radius it is bent up over"""
    P, T = glyphs(s, font); w = float(np.ptp(P[:, 0])) * size * sx
    if fit and w > fit: sx *= fit / w
    p = P[:, :2] * (size * sx, size)
    if arc: a = p[:, 0] / arc; rr = arc + p[:, 1]; p = np.stack([rr * np.sin(a), rr * np.cos(a) - arc], 1)
    p = p @ np.array([[cos(rot), sin(rot)], [-sin(rot), cos(rot)]], f4); tris(m, p + (x, y), T, v)
class Rg:
    """one painted patch: colour (sRGB), height in mm, roughness, metal, occlusion"""
    def __init__(s, w, h, mm, col, ro=.5, me=0.): s.w, s.h, s.k = w, h, mm / w; s.c = np.ones((h, w, 3), f4) * np.array(col, f4); s.z = np.zeros((h, w), f4); s.r = np.full((h, w), ro, f4); s.m = np.full((h, w), me, f4); s.a = np.ones((h, w), f4)
    def mask(s): return np.zeros((s.h, s.w), f4)
    def put(s, col, a, ro=None, me=None, z=None):
        a = np.clip(a, 0, 1); s.c += (np.asarray(col, f4) - s.c) * a[..., None]
        if ro is not None: s.r += (ro - s.r) * a
        if me is not None: s.m += (me - s.m) * a
        if z is not None: s.z += z * a
    def mul(s, col, a): s.c *= 1 - (1 - np.array(col, f4)) * np.clip(a, 0, 1)[..., None]
    def over(s, o, a): a = np.clip(a, 0, 1); s.c += (o.c - s.c) * a[..., None]; [setattr(s, k, getattr(s, k) + (getattr(o, k) - getattr(s, k)) * a) for k in "zrma"]
    def cavity(s, k=.6, rad=4): d = blur(s.z, rad) - s.z; s.a *= 1 - np.clip(d / .6, 0, 1) * k
class Atlas:
    """packs patches in shelves and turns heights into normals"""
    def __init__(s, name, w, h): s.n, s.w, s.h, s.q, s.at = name, w, h, {}, {}
    def add(s, k, r): s.q[k] = r; return r
    def pack(s, pad=6):
        c = np.full((s.h, s.w, 3), .5, f4); n = np.ones((s.h, s.w, 3), f4) * np.array((.5, .5, 1), f4); o = np.ones((s.h, s.w, 3), f4); fr = []; y = 0      # fr: shelves [x, y, height]
        for k, r in sorted(s.q.items(), key=lambda t: (-t[1].h, -t[1].w)):
            W, H = r.w + 2 * pad, r.h + 2 * pad; sh = next((f for f in fr if f[0] + W <= s.w and f[2] >= H), None)
            if sh is None: sh = [0, y, H]; y += H; fr.append(sh); assert y <= s.h, "%s is full at %s (%d of %d)" % (s.n, k, y, s.h)
            x0, y0 = sh[0], sh[1]; sh[0] += W; s.at[k] = (x0 + pad, y0 + pad, r.w, r.h); gy, gx = np.gradient(r.z); nn = np.stack([-gx / r.k, -gy / r.k, np.ones_like(gx)], 2); nn /= np.linalg.norm(nn, axis=2, keepdims=True); P = lambda a: np.pad(a, [(pad, pad), (pad, pad)] + [(0, 0)] * (a.ndim - 2), "edge"); q = np.s_[y0:y0 + H, x0:x0 + W]
            c[q] = P(np.clip(r.c, 0, 1)); n[q] = P(nn * .5 + .5); o[q] = P(np.clip(np.stack([r.a, r.r, r.m], 2), 0, 1))
        print("%s: %d of %d rows, %.0fs" % (s.n, y, s.h, time.time() - T0), flush=True); s.im = (c, n, o); s.q = {}; return s
    def uv(s, k, u, v): x, y, w, h = s.at[k]; u, v = np.broadcast_arrays(u, v); return np.stack([(x + .5 + np.asarray(u, f4) * (w - 1)) / s.w, (y + .5 + np.asarray(v, f4) * (h - 1)) / s.h], -1)
    def material(s):
        d = LOOK or tempfile.mkdtemp(); ma = bpy.data.materials.new("own_" + s.n); ma.use_nodes = True; nt = ma.node_tree; ma.use_backface_culling = True; b = nt.nodes["Principled BSDF"]; T = []
        for a, k, ext in zip(s.im, ("alb", "nor", "orm"), ("jpg", "png", "png")):
            im = bpy.data.images.new("%s_%s" % (s.n, k), s.w, s.h, alpha=False); im.colorspace_settings.name = "sRGB" if k == "alb" else "Non-Color"; im.pixels.foreach_set(np.concatenate([a, np.ones((s.h, s.w, 1), f4)], 2).ravel()); im.file_format = "JPEG" if ext == "jpg" else "PNG"; im.filepath_raw = "%s/%s_%s.%s" % (d, s.n, k, ext); im.save(quality=93)
            j = bpy.data.images.load(im.filepath_raw); j.name = "%s_%s" % (s.n, k) + "_t"; j.colorspace_settings.name = im.colorspace_settings.name; t = nt.nodes.new("ShaderNodeTexImage"); t.image = j; T.append(t)
        nt.links.new(T[0].outputs[0], b.inputs["Base Color"]); nm = nt.nodes.new("ShaderNodeNormalMap"); nt.links.new(T[1].outputs[0], nm.inputs["Color"]); nt.links.new(nm.outputs[0], b.inputs["Normal"]); sp = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(T[2].outputs[0], sp.inputs[0]); nt.links.new(sp.outputs[1], b.inputs["Roughness"]); nt.links.new(sp.outputs[2], b.inputs["Metallic"])
        gt = bpy.data.node_groups.get("glTF Material Output") or bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree"); "Occlusion" in [i.name for i in gt.interface.items_tree] or gt.interface.new_socket("Occlusion", in_out="INPUT", socket_type="NodeSocketFloat"); g = nt.nodes.new("ShaderNodeGroup"); g.node_tree = gt; nt.links.new(sp.outputs[0], g.inputs["Occlusion"]); s.im = None; return ma
# ---------------------------------------------------------------- china
BODY = (.855, .830, .750); BISC = (.80, .73, .60); COB = np.array((.095, .150, .365), f4); COB2 = np.array((.40, .50, .69), f4)
def border_tile(w=380, h=200, seed=1):
    """one repeat of the printed border: 1 = full ink. A dark ground with a big flower, leaves and scrolls left white, and dentils along the inner edge"""
    r = random.Random(seed); L = np.zeros((h, w), f4); D = np.zeros((h, w), f4)
    for sg in (-1, 1):       # scrolls either side
        P = []; x, y, a = w / 2, h * .22, 0
        for i in range(46): a = 1.1 - i * .062 if i < 26 else a - .22; x += sg * cos(a) * 5.2; y += sin(a) * 5.2; P.append((x, y))
        line(L, P, 4.2, 1.6)
        for i in range(4, 40, 5): leaf(L, *P[i], (.5 if sg > 0 else pi - .5) + sg * (r.random() * .5 + (1.2 if i % 2 else -.9)), 37, 8.5, .95, D)
    for x, y, q in ((w * .5, h * .55, 40), (w * .02, h * .60, 27), (w * .98, h * .60, 27)):
        rub(L, x, y, q * 1.12)
        for i in range(8): a = tau * i / 8 + .2; dot(L, x + cos(a) * q * .62, y + sin(a) * q * .62, q * .36, 1., q * .30, a); line(D, [(x + cos(a) * q * .3, y + sin(a) * q * .3), (x + cos(a) * q * .82, y + sin(a) * q * .82)], 1.1, .5)
        dot(L, x, y, q * .30); dot(D, x, y, q * .16)
        for i in range(8): a = tau * (i + .5) / 8 + .2; line(D, [(x + cos(a) * q * .34, y + sin(a) * q * .34), (x + cos(a) * q * .95, y + sin(a) * q * .95)], 1.5, 2.2)
    for i in range(26): x, y = r.random() * w, h * r.uniform(.3, .88); dot(L, x, y, r.uniform(1.5, 3.2), .8 if L[int(y), int(x) % w] < .1 else 0)
    Y, X = np.mgrid[0:h, 0:w].astype(f4); hatch = .5 + .5 * np.sin((X + Y) * tau / 7.); ink = (.93 - .16 * hatch) * (1 - L) + .16 * L * (.5 + .5 * np.sin(Y * tau / 6)) ; ink = np.maximum(ink, D * .85)
    t = Y / h; ink = np.where(t > .955, .95, ink); ink = np.where((t > .915) & (t < .945), .04, ink); u = (X / w * 9) % 1; ink = np.where(t < .15, np.where(((u - .5) / .36) ** 2 + ((t - .15) / .12) ** 2 < 1, .93, .03), ink); ink = np.where((t > .125) & (t < .165), np.maximum(ink, .9), ink); return blur(ink, .9)
TILE = [border_tile(seed=i) for i in (1, 2)]
def wrap_tile(a, t, n, join=None):
    """a angle, t 0..1 across the band"""
    x = (a / tau) % 1; x = x if join is None else x * (n - .37) / n; x = x * n; k = x.astype(int) % 2; h, w = TILE[0].shape; ix = np.clip((x % 1) * w, 0, w - 1).astype(int); iy = np.clip(t * h, 0, h - 1).astype(int); return np.where(k == 0, TILE[0][iy, ix], TILE[1][iy, ix])
def scene(S):
    """the print in the middle: a domed house and spires over water, a big tree, a bank with two people. Square, the scene inside the unit circle"""
    m = np.zeros((S, S), f4); r = random.Random(5); q = S / 2; P = lambda x, y: (q + x * q, q + y * q); Y, X = np.mgrid[0:S, 0:S].astype(f4) / q - 1; f = S / 380.
    cl = N(S, S, S * .28, 4, 3, st=2.2); hat = .5 + .5 * np.sin(Y * q * tau / (3.4 * f)); m = np.where(Y > .06, np.clip(.42 * hat * ss(-.3, .9, cl) + .10 * ss(.4, 1, Y), 0, 1), m); hl = -.02 + .10 * np.sin(X * 3.1 + 1) + .05 * np.sin(X * 8) + .1; m = np.where((Y < hl) & (Y > -.05), .30 + .16 * (.5 + .5 * np.sin((X * .6 + Y) * q * tau / (4 * f))), m)
    wv = .5 + .5 * np.sin(Y * q * tau / (5.5 * f) + 1.6 * N(S, S, 30 * f, 2, 8, st=4)); m = np.where(Y < -.05, .16 + .42 * wv * ss(.05, -.5, Y + .3 * X), m)
    def quad(x0, y0, x1, y1, v): a, b = P(x0, y0), P(x1, y1); s = np.zeros_like(m); poly(s, [a, (b[0], a[1]), b, (a[0], b[1])]); np.copyto(m, m * (1 - s) + s * v)
    def tri(ps, v): s = np.zeros_like(m); poly(s, [P(*p) for p in ps]); np.copyto(m, m * (1 - s) + s * v)
    def arch(x, y, w, h, v=.95): quad(x - w, y, x + w, y + h, v); s = np.zeros_like(m); dot(s, *P(x, y + h), w * q); np.copyto(m, m * (1 - s) + s * v)
    for x, w, h in ((-.52, .055, .34), (-.36, .05, .46), (-.08, .05, .42)):       # towers, lit from the left
        quad(x - w, -.05, x + w, h, .10); quad(x + w * .25, -.05, x + w, h, .62); tri([(x - w * 1.3, h), (x + w * 1.3, h), (x, h + .30)], .70); tri([(x - w * 1.3, h), (x - w * .2, h), (x, h + .30)], .25); quad(x - w * 1.25, h - .02, x + w * 1.25, h + .012, .85)
        for k in range(3): arch(x - w * .3, h - .09 - k * .10, .012, .035)
    quad(-.66, -.08, .16, .16, .08); quad(.02, -.08, .16, .16, .55); quad(-.68, .15, .18, .175, .8); tri([(-.40, .175), (-.10, .175), (-.25, .27)], .22); s = np.zeros_like(m); dot(s, *P(-.25, .27), .095 * q); np.copyto(m, m * (1 - s) + s * .34); quad(-.255, .35, -.245, .45, .9)
    for k in range(9): arch(-.62 + k * .085, -.06, .020, .10)
    for k in range(6): x = .22 + k * .05; line(m, [P(x, -.02), P(x + .01, .12 + .04 * (k % 3))], 1.2 * f, .6 * f, .7); [dot(m, *P(x + r.gauss(0, .025), .10 + r.gauss(0, .035)), .018 * q, .6) for _ in range(16)]
    line(m, [P(-.1, -.30), P(.02, -.31), P(.14, -.29)], 4 * f, 2.5 * f, .9); line(m, [P(.02, -.30), P(.03, -.10)], .9 * f, .6 * f, .9); tri([(.035, -.12), (.035, -.27), (.12, -.26)], .12)      # a boat
    b = -.42 + .10 * np.sin(X * 4 + .5) + .16 * np.clip(X, 0, 1) + .05 * np.sin(X * 11); g = N(S, S, 14 * f, 3, 4); m = np.where(Y < b, np.clip(.62 + .22 * g, .1, 1), m); pth = np.exp(-((X + .12 - .5 * (Y + .7)) / (.07 + .3 * np.clip(-Y - .5, 0, 1))) ** 2) * (Y < b - .03); m = m * (1 - .82 * pth) + .05 * pth
    for x in (-.17, -.10): line(m, [P(x, -.62), P(x, -.50)], 4 * f, 2 * f, .95); dot(m, *P(x, -.475), 2.6 * f, .95)
    line(m, [P(*p) for p in ((.56, -.62), (.50, -.30), (.54, -.02), (.47, .22), (.40, .42))], 11 * f, 4 * f, .97); [line(m, [P(*p) for p in ps], 4 * f, 1.5 * f, .97) for ps in (((.52, -.1), (.68, .14), (.74, .3)), ((.49, .12), (.33, .26), (.20, .33)), ((.44, .3), (.52, .5), (.56, .62)))]
    for cx, cy, w in ((.20, .36, .13), (.34, .50, .15), (.50, .64, .16), (.66, .50, .15), (.76, .32, .13), (.46, .36, .13), (.60, .24, .11), (.28, .64, .10), (.80, .10, .10), (.12, .48, .08)):
        rub(m, *P(cx - .02, cy + .02), w * .8 * q)
        for _ in range(95): a = r.random() * tau; e = math.sqrt(r.random()) * w; x, y = cx + cos(a) * e, cy + sin(a) * e * .8; lit = ((x - cx) * -.6 + (y - cy) * .8) / w; leaf(m, *P(x, y), r.random() * tau, 9 * f, 2.3 * f, .95 if lit < .15 + r.gauss(0, .25) else .40)
    for _ in range(420): a = r.uniform(pi * .92, tau + .35); e = r.uniform(.80, .99); x, y = cos(a) * e, sin(a) * e; leaf(m, *P(x, y), r.random() * pi, 13 * f, 2.6 * f, r.choice((.95, .95, .6, .2)))
    rr = np.hypot(X, Y) + .035 * np.sin(np.arctan2(Y, X) * 13) + .02 * np.sin(np.arctan2(Y, X) * 29); return blur(m * ss(1.0, .955, rr), .55)
def sprig(R, x, y, s, rot, seed):
    """a spray of small enamelled flowers"""
    r = random.Random(seed); g = R.mask(); k = R.mask(); d = R.mask(); y2 = R.mask(); c, q = cos(rot), sin(rot); P = lambda a, b: (x + (a * c - b * q) * s, y + (a * q + b * c) * s)
    for sg in (-1, 1): line(g, [P(sg * t * 1.0, .12 * sin(t * 3) - .10 * t) for t in np.linspace(0, 1, 9)], .035 * s, .015 * s); [leaf(g, *P(sg * t, .1 * sin(t * 3) - .1 * t), rot + (0 if sg > 0 else pi) + w * .9, .26 * s, .055 * s) for t, w in ((.25, 1), (.4, -1), (.6, 1), (.75, -1), (.95, .2))]
    for a, b, w in ((0, .05, .21), (-.46, .10, .13), (.47, .08, .14), (.80, -.05, .08), (-.82, -.02, .08)):
        for i in range(5): t = tau * i / 5 + seed; dot(k, *(np.array(P(a, b)) + (cos(t) * w * .6 * s, sin(t) * w * .6 * s)), w * .52 * s); line(d, [P(a, b), tuple(np.array(P(a, b)) + (cos(t) * w * .9 * s, sin(t) * w * .9 * s))], .012 * s + .3)
        dot(y2, *P(a, b), w * .24 * s)
    R.put((.36, .49, .33), g * .85); R.put((.76, .47, .44), k * .85); R.put((.58, .26, .27), d * .55); R.put((.80, .62, .25), y2 * .9)
def crack(R, x, y, a, L, seed, w=.6, col=(.36, .25, .14)):
    r = random.Random(seed); m = R.mask(); h = R.mask(); P = [(x, y)]
    for i in range(int(L / 5)): a += r.gauss(0, .16); x += cos(a) * 5; y += sin(a) * 5; P.append((x, y))
    line(m, P, w, .35); line(h, P, 5, 2); R.mul((.80, .68, .50), blur(h, 2.5) * .55); R.put(col, m * .8, ro=.4, z=-.05)
def glaze(R, seed, cell=8., craze=.5, stain=.5, spots=14):
    """seventy years of use under and in the glaze: a net of fine cracks gone brown, tea-coloured patches, pinholes, and a sheen that is never quite even"""
    h, w = R.h, R.w; k = R.k; n1 = N(h, w, 60 / k, 4, seed, g=.42); n2 = N(h, w, 9 / k, 3, seed + 1); R.c *= (1 + .012 * n1 + .008 * n2)[..., None]; st = ss(.0, 2.6, n1 + .30 * n2) * stain * .85; R.mul((.80, .69, .50), st)
    e = cells(h, w, cell / k, seed + 2)[1]; e2 = cells(h, w, cell * .42 / k, seed + 5)[1]; wd = max(.09 / k, .42); net = np.clip(1.15 - e / wd, 0, 1) * ss(-1.2, .8, n1) + .6 * np.clip(1 - e2 / wd, 0, 1) * ss(.3, 1.6, n1); R.mul((.62, .50, .35), net * craze * .8 * (.45 + .55 * ss(-.5, 1.5, n1 + .4 * n2)))
    r = random.Random(seed); m = R.mask(); [dot(m, r.random() * w, r.random() * h, r.uniform(.5, 1.2)) for _ in range(spots)]; R.put((.30, .22, .16), m * .75); R.r += .025 * n1 + .015 * n2 + .10 * st; R.z += .010 * n1 + .004 * n2
def disc(R): Y, X = np.mgrid[0:R.h, 0:R.w].astype(f4); X = (X + .5) / R.w * 2 - 1; Y = (Y + .5) / R.h * 2 - 1; return np.hypot(X, Y), np.arctan2(Y, X), X, Y
CHIPS = {"p1": ((.62, 3.4), (2.35, 1.9), (4.4, 2.6)), "p2": ((1.2, 2.4), (3.7, 4.0)), "p3": ((.2, 2.2), (2.9, 3.2), (5.2, 1.7))}      # angle, half length in mm: the shape is cut to match
def plate_top(kind, S, A, seed, dirt=0):
    """A = radius along the surface in mm"""
    R = Rg(S, S, 2 * A, BODY if kind != "p2" else (.865, .850, .790), .115); rr, th, X, Y = disc(R); r = random.Random(seed); n1 = N(S, S, S * .2, 3, seed); px = R.k
    if kind == "p1":
        ink = np.where((rr > .69) & (rr < .992), wrap_tile(th, (rr - .69) / .302, 10, 1), 0); q = int(S * .54); q -= (S - q) % 2; o = (S - q) // 2; s = np.zeros((S, S), f4); s[o:o + q, o:o + q] = scene(q); ink = np.maximum(ink, s); d = np.abs(rr - .585); ink = np.maximum(ink, np.clip(1.2 - d / .0045, 0, 1) * .8)
        ink = np.where((rr > .592) & (rr < .625), np.maximum(ink, .85 * (np.abs((th / tau * 90) % 1 - .5) < .5 * (.625 - rr) / .033)), ink); ink = np.clip(ink * (1 + .10 * n1 + .10 * N(S, S, 5, 2, seed + 4)), 0, 1); fl = blur(ink, 5); R.mul(COB2 * 1.18, fl * .22)       # the blue bleeds a little into the glaze
        R.c = R.c * (1 - ink[..., None]) + ink[..., None] * (COB2 + (COB - COB2) * ss(.1, .85, ink)[..., None])
    elif kind == "p2":       # white ironstone, wheat ears moulded round the rim
        for i in range(6):
            a0 = tau * i / 6 + .3
            for sg in (-1, 1):
                P = [((1 + cos(a0 + sg * t) * (.80 + .05 * sin(t * 5))) * S / 2, (1 + sin(a0 + sg * t) * (.80 + .05 * sin(t * 5))) * S / 2) for t in np.linspace(0, .40, 12)]; m = R.mask(); line(m, P, .9 / px, .5 / px); R.z += .45 * m
                for j in range(4, 12):
                    d = atan2(P[j][1] - P[j - 1][1], P[j][0] - P[j - 1][0])
                    for w in (-1, 1): g = R.mask(); dot(g, P[j][0] + cos(d + w * 1.5) * 2.0 / px, P[j][1] + sin(d + w * 1.5) * 2.0 / px, 3.0 / px, 1, 1.35 / px, d + w * .5); R.z = np.maximum(R.z, .75 * g)
                line(m, [P[-1], (P[-1][0] + cos(d) * 9 / px, P[-1][1] + sin(d) * 9 / px)], .3 / px)
        R.z = blur(R.z, .45 / px); R.z += .5 * np.exp(-((rr - .955) / .008) ** 2) * (.6 + .4 * np.sin(th * 120)); d = blur(R.z, 1.4 / px) - R.z; R.mul((.80, .72, .56), np.clip(d * 3.2, 0, 1) * .6)
    else:
        for a, b, c in ((.962, .016, (.27, .43, .33)), (.925, .004, (.27, .43, .33)), (.665, .004, (.36, .50, .40))): R.put(c, np.clip(1.5 - np.abs(rr - a) / b * 1.5, 0, 1) * (.86 + .08 * n1))
        [sprig(R, (1 + cos(a) * .795) * S / 2, (1 + sin(a) * .795) * S / 2, .20 * S / 2, a - pi / 2, i + seed) for i, a in enumerate(np.arange(4) * tau / 4 + .4)]; sprig(R, S * .5, S * .49, .24 * S / 2, .3, 9)
    k = R.mask()       # knife marks in the well
    for _ in range(46): a = r.gauss(.5, .5); x, y = S / 2 + r.gauss(0, .20) * S / 2, S / 2 + r.gauss(0, .20) * S / 2; L = r.uniform(5, 26) / px; line(k, [(x - cos(a) * L / 2, y - sin(a) * L / 2), (x + r.gauss(0, 1.5), y + r.gauss(0, 1.5)), (x + cos(a) * L / 2, y + sin(a) * L / 2)], .32, .2, r.uniform(.2, .7))
    R.put((.47, .46, .44), k * .30, ro=.35); R.r += .10 * ss(.62, .3, rr); glaze(R, seed, 8.5, .62 if kind != "p1" else .5, .55 if kind != "p1" else .4)
    R.mul((.74, .62, .43), np.exp(-((rr - .655 - .012 * n1) / .020) ** 2) * .38 * ss(-1, 1.2, n1)); R.mul((.72, .60, .42), ss(.978, 1.0, rr) * .30)      # brown where a cloth never got
    if kind != "p3": a = 4.05 if kind == "p1" else 1.9; crack(R, (1 + cos(a) * .995) * S / 2, (1 + sin(a) * .995) * S / 2, a + pi + .2, S * .36, seed + 6)
    if dirt:
        n = N(S, S, 34 / px, 5, seed + 11); sm = N(S, S, 60 / px, 4, seed + 12, st=2.2); g = ss(.62, .20, np.hypot(X + .10, Y - .06) + .11 * n); film = g * (.45 + .20 * sm); R.mul((.70, .52, .28), film); R.r += .30 * film       # gravy dried to a film with a dark edge
        ed = np.exp(-((g - .32) / .16) ** 2) * ss(-1.4, .6, sm); R.put((.27, .165, .075), ed * .80, ro=.5, z=.18); cl = ss(.75, 1.25, n + .5 * sm) * ss(.60, .25, rr); lump = cl * (.6 + .3 * N(S, S, 9 / px, 3, seed + 13)); R.put((.26, .165, .085), cl * .93, ro=.78, z=0); R.c *= (1 + .10 * cl * N(S, S, 4 / px, 3, seed + 15))[..., None]; R.z += blur(np.clip(lump, 0, 2), 1.0 / px) * .75; mo = cl * ss(.4, 1.4, N(S, S, 9 / px, 4, seed + 14)); R.put((.40, .43, .36), mo * .75, ro=.95)
        m = R.mask(); [dot(m, S / 2 + r.gauss(0, .30) * S / 2, S / 2 + r.gauss(0, .30) * S / 2, r.uniform(.4, 1.6) / px, 1, r.uniform(.4, 1.3) / px, r.random() * 3) for _ in range(60)]; R.put((.26, .16, .08), blur(m, .5) * .9, ro=.85, z=.3); s = R.mask()
        for _ in range(9): a = r.gauss(2.3, .25); x, y = S / 2 + r.gauss(-.05, .22) * S / 2, S / 2 + r.gauss(.02, .22) * S / 2; L = r.uniform(20, 50) / px; line(s, [(x, y), (x + cos(a) * L, y + sin(a) * L)], .8 / px, .25 / px)
        R.put(BODY, s * film * .5)
    for a, l in CHIPS[kind]:
        d = np.hypot(((th - a + pi) % tau - pi) * A, (1.004 - rr) * A * 1.25) / l + .20 * N(S, S, 2.4 / px, 2, seed + 20); m = np.clip((1 - d) * l / px * .8 + .5, 0, 1); R.put((.55, .42, .27), np.clip((1.22 - d) * 4, 0, 1) * .45); R.put(BISC, m, ro=.85, z=-.45); R.mul((.62, .50, .36), m * ss(-.6, 1.4, N(S, S, 3 / px, 3, seed + 21)) * .6)
    R.cavity(.5, 1.2 / px); return R
def under(S, A, foot, fw, seed, mark="blue"):
    """the back of a plate: foot = radius of the foot ring along the surface, over A"""
    R = Rg(S, S, 2 * A, (.845, .815, .725), .13); rr, th, X, Y = disc(R); q = S / 2
    if mark:
        m = R.mask(); c = COB if mark == "blue" else np.array((.20, .30, .24)); text(m, "ORIENTA", "caslon", .088 * q, q, q * 1.13, sx=1.05); text(m, "HOLLIS & PRYCE", "copper", .060 * q, q, q * .93); text(m, "BURSLEM", "copper", .046 * q, q, q * .85); a, b = q * .30, q * .10
        for sg in (0, 1): line(m, [(q + cos(t) * q * .34, q * 1.03 + sin(t) * q * .19) for t in np.linspace(0, tau, 50)], .9 + sg * .3)
        R.put(c, blur(m, .5) * .8)
    glaze(R, seed, 9., .7, .7); d = np.abs(rr - foot) * A; R.put((.66, .57, .43), np.clip((fw / 2 - d) / .3, 0, 1), ro=.85); R.mul((.42, .33, .22), np.exp(-((d - fw * .62) / 1.1) ** 2) * .5); R.a *= 1 - .45 * np.exp(-(np.abs(rr - foot + .03) / .05) ** 2); return R
def strip(kind, w, h, mm, seed, inside=False):
    """the wall of a cup laid flat, lip at the top"""
    R = Rg(w, h, mm, BODY, .115); Y, X = np.mgrid[0:h, 0:w].astype(f4); t = (Y + .5) / h; th = X / w * tau; H = h * R.k; d = (1 - t) * H; n1 = N(h, w, 30 / R.k, 4, seed, True)      # d = mm below the lip
    if kind == "c1":
        b = 20. if not inside else 11.; ink = np.where((d > .6) & (d < b), wrap_tile(th, 1 - (d - .6) / (b - .6), 8 if not inside else 14), 0)
        if not inside:
            sc = scene(int(h * .60)); q = sc.shape[0]
            for cx in (w * .25, w * .75): x0 = int(cx - q / 2); y0 = int(h * .06); ink[y0:y0 + q, x0:x0 + q] = np.maximum(ink[y0:y0 + q, x0:x0 + q], sc * .9)
        ink = np.clip(ink * (1 + .1 * n1), 0, 1); R.c = R.c * (1 - ink[..., None]) + ink[..., None] * (COB2 + (COB - COB2) * ss(.1, .85, ink)[..., None])
    else:
        for a, b in ((2.0, 1.1), (5.2, .35)) + (() if inside else ((h * R.k * .86, .4),)): R.put((.27, .43, .33), np.clip(1.4 - np.abs(d - a) / b, 0, 1) * .9)
        if not inside: [sprig(R, w * x, h * .52, h * .22, .1, i + seed) for i, x in enumerate((.12, .37, .63, .88))]
    glaze(R, seed, 7., .55, .45)
    if inside:       # what was left in the bottom crept down year by year and left its rings
        lv = 21 + 1.2 * np.sin(th + 1); wet = ss(lv - .6, lv + .8, d); R.mul((.66, .47, .27), wet * (.55 + .12 * n1)); R.r += .22 * wet
        for a, v in ((0, .9), (4.5, .45), (9, .6), (15, .5)): R.put((.26, .15, .07), np.exp(-((d - lv - a - .5 * n1) / (.55 if a else .8)) ** 2) * v, ro=.5)
        R.put((.20, .115, .055), ss(H * .62, H * .86, d + 2.0 * n1) * .92, ro=.42)
    else: R.mul((.72, .60, .42), np.exp(-((d - H * .93) / 3.) ** 2) * .5); s = R.mask(); r = random.Random(seed); line(s, [(w * .43 + r.gauss(0, 1.5), y) for y in np.linspace(h - 2, h * .25, 12)], 2.4, 1.2); R.mul((.62, .42, .22), blur(s, .9) * .6)      # a run of tea
    R.mul((.72, .6, .42), ss(1.2, .0, d) * .5); return R
def plain(w, h, mm, col, ro, seed, n=.03): R = Rg(w, h, mm, col, ro); a = N(h, w, w * .3, 5, seed); R.c *= (1 + n * a)[..., None]; R.r += .05 * a; R.z += .03 * N(h, w, 8, 3, seed + 1); return R
def china_sheet():
    A = Atlas("china", 2048, 2048); A.add("p1", plate_top("p1", 700, 125.5, 3)); A.add("p2", plate_top("p2", 620, 125.5, 4)); A.add("p3", plate_top("p3", 640, 125.5, 5)); A.add("d1", plate_top("p1", 520, 125.5, 6, 1)); A.add("d3", plate_top("p3", 520, 125.5, 7, 2)); A.add("u", under(440, 128, .57, 4.6, 8)); A.add("bu", under(330, 94, .39, 4.6, 9, None))
    b = plate_top("p3", 380, 92, 10); A.add("b3", b); b = plate_top("p2", 380, 92, 13, 1); A.add("bd", b)
    for k in ("c1", "c3"): A.add(k + "o", strip(k, 940, 200, 286, 14 if k == "c1" else 15)); A.add(k + "i", strip(k, 760, 172, 286, 16 if k == "c1" else 17, True))
    g = Rg(300, 72, 80, BODY, .12); m = g.mask(); [leaf(m, 8 + i * 21, 36, .3 * (-1) ** i, 22, 6) for i in range(14)]; g.put(COB * 1.3, m * .85); glaze(g, 18, 6, .5, .6); A.add("h1", g); g = Rg(300, 72, 80, BODY, .12); m = g.mask(); line(m, [(0, 36), (299, 36)], 3); g.put((.27, .43, .33), m * .85); glaze(g, 19, 6, .5, .6); A.add("h3", g)
    g = Rg(420, 96, 60, BISC, .88); a = N(96, 420, 14, 4, 20); b = N(96, 420, 3, 2, 21); g.c *= (1 + .035 * a + .035 * b)[..., None]; g.z += .10 * a + .06 * b; Y = np.mgrid[0:96, 0:420][0] / 95.; e = np.minimum(Y, 1 - Y) * 13.7; g.put((.88, .86, .79), ss(.75, .35, e + .06 * b), ro=.2); g.mul((.66, .52, .36), ss(.3, 1.8, a) * .5); A.add("bisc", g); return A.pack()
if os.environ.get("ONLY") == "china": A = china_sheet(); LOOK and A.material(); raise SystemExit
# ---------------------------------------------------------------- paper, tin, glassware's paper, what is in the jars
RUST = ((.105, .058, .036), (.215, .108, .055), (.345, .180, .085), (.470, .275, .130))
def rust(R, a, seed, s=26):
    """a = how much, 0..1. Dark scale in the middle, orange powder at the edge, pitted"""
    n = N(R.h, R.w, s, 5, seed, g=.6); f = N(R.h, R.w, 5, 3, seed + 1); k = ss(-.12, .16, a * 2.4 - 1.2 + .42 * n + .10 * f); v = np.clip(.5 + .30 * f + .25 * n - .25 * (a - .5), 0, 1)[..., None] * 3; i = np.minimum(v.astype(int), 2); q = np.array(RUST, f4); c = q[i[..., 0]] * (1 - v + i) + q[i[..., 0] + 1] * (v - i)
    halo = ss(-.55, .0, a * 2.4 - 1.2 + .42 * n) * (1 - k); R.mul((.78, .56, .34), halo * .55); R.c += (c - R.c) * k[..., None]; R.r += (.92 - R.r) * k; R.m *= 1 - k; R.z += k * (.10 + .10 * R.k * f); return k
def tinplate(w, h, mm, seed, wrap=True):
    R = Rg(w, h, mm, (.545, .535, .505), .42, .60); a = N(h, w, 40, 4, seed, wrap); b = N(h, w, 8, 3, seed + 1, wrap, st=4); R.c *= (1 + .07 * a + .04 * b)[..., None]; R.r += .07 * a + .04 * b; e = cells(h, w, 9, seed + 2, wrap)[2]; R.c *= (1 + .05 * (e - .5))[..., None]; return R
def aged(R, seed, fade=.35, damp=.5, fox=.5, dirt=.5):
    """printed paper: bleached, yellowed, foxed, water marks, rubbed"""
    h, w = R.h, R.w; n = N(h, w, w * .22, 4, seed); f = N(h, w, 4, 3, seed + 1); g = R.c.mean(2, keepdims=True); R.c += (g * .6 + np.array((.72, .66, .52), f4) * .4 - R.c) * fade * (.85 + .15 * n[..., None]); R.mul((.90, .81, .62), np.full((h, w), .55, f4) + .12 * n)
    fx = R.mask(); r = random.Random(seed); [dot(fx, r.random() * w, r.random() * h, r.uniform(.6, 2.6), r.uniform(.3, 1)) for _ in range(int(w * h / 900 * fox))]; R.mul((.62, .44, .26), blur(fx, .7) * .8)
    lv = N(h, w, h * .7, 3, seed + 2, st=1.6); tide = np.exp(-((lv - .55) / .035) ** 2); R.mul((.80, .67, .45), ss(.5, .7, lv) * damp * .45); R.mul((.52, .36, .20), tide * damp * .75); R.mul((.60, .52, .42), ss(.4, 2.4, N(h, w, 22, 4, seed + 3)) * dirt * .7); wo = ss(1.7, 2.5, N(h, w, 26, 5, seed + 4, g=.62)); R.put((.74, .69, .56), wo * .55); R.c *= (1 + .018 * f)[..., None]; R.r = np.clip(R.r + .04 * f + .12 * wo, .3, 1); R.z += .035 * R.k * f
    cr = R.mask()
    for _ in range(4): x, y = r.random() * w, r.random() * h; a = r.gauss(1.4, .8); L = r.uniform(.2, .7) * h; line(cr, [(x, y), (x + cos(a) * L * .5 + r.gauss(0, 3), y + sin(a) * L * .5), (x + cos(a) * L, y + sin(a) * L)], .6, .3)
    R.put((.76, .70, .57), cr * .55, z=-.08); R.z += .07 * N(h, w, 40, 2, seed + 5, st=.4) * damp
def ball(R, x, y, r, col, ry=None, rot=0., hi=.35):
    m = R.mask(); dot(m, x, y, r, 1, ry, rot); Y, X = np.mgrid[0:R.h, 0:R.w].astype(f4); e = np.hypot((X - x) / r, (Y - y) / (ry or r)); l = np.clip(1.08 - .62 * e ** 2.2 + .30 * ((Y - y) / (ry or r) - (X - x) / r) * .6, .25, 1.25)[..., None]; R.c += (np.clip(np.array(col, f4) * l, 0, 1) - R.c) * m[..., None]; h = R.mask(); dot(h, x - r * .32, y + (ry or r) * .36, r * .20, 1, (ry or r) * .12, .6); R.put((1, .98, .9), blur(h, max(.6, r * .05)) * hi)
def pic(R, kind, x, y, s):
    r = random.Random(3); m = R.mask()
    if kind == "tomato":
        for dx, dy, q in ((-.55, -.05, .62), (.52, .02, .60), (0, -.18, .70)): ball(R, x + dx * s, y + dy * s, q * s, (.74, .13, .07), q * s * .86); k = R.mask(); [leaf(k, x + dx * s, y + (dy + q * .62) * s, .3 + i * 1.25, s * .34, s * .06) for i in range(5)]; R.put((.20, .33, .12), k)
    elif kind == "peach":
        for dx, dy, q in ((-.5, .1, .58), (.5, .1, .58)): ball(R, x + dx * s, y + dy * s, q * s, (.86, .52, .17), q * s * .95); k = R.mask(); dot(k, x + dx * s + q * s * .35, y + dy * s, q * s * .55); R.put((.78, .26, .12), blur(k, s * .12) * .55); k = R.mask(); line(k, [(x + dx * s + .05 * s, y + dy * s + q * s * .9), (x + dx * s + .16 * s, y + dy * s), (x + dx * s, y + dy * s - q * s * .9)], 1.1); R.put((.55, .22, .08), blur(k, .8) * .7)
        ball(R, x, y - .35 * s, .5 * s, (.90, .60, .20), .32 * s); ball(R, x + .03 * s, y - .33 * s, .20 * s, (.50, .20, .10), .13 * s, hi=0); k = R.mask(); [leaf(k, x + a * s, y + .62 * s, b, s * .6, s * .13) for a, b in ((-.1, .4), (.1, 2.2))]; R.put((.22, .36, .15), k)
    elif kind == "corn":
        for sg in (-1, 1): k = R.mask(); [leaf(k, x + sg * .1 * s, y - .85 * s, pi / 2 - sg * (.25 + i * .28), s * (1.7 - i * .3), s * .15) for i in range(3)]; R.put((.30, .43, .16), k); R.mul((.6, .7, .5), blur(k, 2) * .3)
        ball(R, x, y, .34 * s, (.90, .70, .20), .98 * s, hi=0)
        for j in range(-9, 10):
            for i in range(-3, 4): u = i / 3.4; v = j / 10; w = math.sqrt(max(0, 1 - v * v)); ball(R, x + u * .31 * s * w, y + v * .95 * s + (i % 2) * .04 * s, .052 * s, (.93, .74, .24), .046 * s, hi=.5) if s > 26 else None
    elif kind in ("peas", "beans"):
        c = (.38, .55, .18) if kind == "peas" else (.58, .30, .15); [ball(R, x + a * s, y + b * s, .20 * s, c, (.20 if kind == "peas" else .14) * s, 0 if kind == "peas" else r.random() * 3) for a, b in sorted([(r.gauss(0, .42), r.gauss(0, .26)) for _ in range(26)], key=lambda q: -q[1])]
        if kind == "peas": k = R.mask(); leaf(k, x - .95 * s, y - .5 * s, -.15, 1.95 * s, .22 * s); R.put((.24, .42, .13), k); [ball(R, x + (i - 2.5) * .27 * s, y - (.48 - .012 * (i - 2.5) ** 2) * s, .135 * s, (.47, .64, .22)) for i in range(6)]
    elif kind == "soup": ball(R, x, y - .25 * s, 1.0 * s, (.84, .80, .70), .62 * s, hi=.2); k = R.mask(); dot(k, x, y + .05 * s, .98 * s, 1, .34 * s); R.put((.90, .87, .78), k); ball(R, x, y + .05 * s, .84 * s, (.72, .36, .12), .27 * s, hi=0); [ball(R, x + r.gauss(0, .38) * s, y + (.05 + r.gauss(0, .09)) * s, .075 * s, r.choice([(.82, .42, .12), (.42, .55, .20), (.80, .22, .10), (.90, .80, .50)]), hi=.2) for _ in range(26)]
    elif kind == "beet": [(ball(R, x + a * s, y + b * s, q * s, (.42, .07, .15), q * s * .94), [dot(m, x + a * s, y + b * s, q * s * t, .35) or rub(m, x + a * s, y + b * s, q * s * (t - .06)) for t in (.8, .55, .3)]) for a, b, q in ((-.5, .1, .5), (.5, .05, .52), (0, -.2, .55))]; R.put((.72, .30, .38), m)
    elif kind == "fish": k = R.mask(); leaf(k, x - .95 * s, y - .05 * s, -.2, 1.9 * s, .34 * s); poly(k, [(x + .75 * s, y), (x + 1.2 * s, y + .38 * s), (x + 1.08 * s, y), (x + 1.2 * s, y - .36 * s)]); R.put((.40, .50, .52), k); R.put((.82, .60, .50), k * ss(y - .05 * s, y - .4 * s, np.mgrid[0:R.h, 0:R.w][0])); d = R.mask(); [seg(d, x + a * s, y + .2 * s, x + (a + .06) * s, y - .1 * s, .5) for a in np.arange(-.5, .6, .13)]; dot(d, x - .72 * s, y + .06 * s, .045 * s); R.put((.12, .16, .18), d * .7)
TINS = [dict(g=(.78, .60, .16), b=(.14, .27, .14), i=(.93, .90, .78), n="HARVEST", n2="MOON", p="GOLDEN CORN", k="corn", f="slab", s="CREAM STYLE"), dict(g=(.62, .10, .07), b=(.90, .86, .74), i=(.62, .10, .07), n="BELLWETHER", n2="", p="TOMATOES", k="tomato", f="caslon", s="SOLID PACK"), dict(g=(.10, .20, .38), b=(.88, .82, .66), i=(.10, .20, .38), n="Old Orchard", n2="", p="CLING PEACHES", k="peach", f="script", s="IN HEAVY SYRUP"), dict(g=(.84, .81, .69), b=(.17, .33, .19), i=(.92, .90, .80), n="MERRIMEAD", n2="", p="GARDEN PEAS", k="peas", f="copper", s="SWEET TENDER"),
        dict(g=(.12, .30, .32), b=(.90, .85, .70), i=(.48, .10, .07), n="Dunmore's", n2="", p="VEGETABLE SOUP", k="soup", f="script", s="CONDENSED"), dict(g=(.45, .20, .09), b=(.86, .66, .24), i=(.30, .11, .06), n="PRAIRIE", n2="BELL", p="PORK & BEANS", k="beans", f="slab", s="IN TOMATO SAUCE"), dict(g=(.86, .82, .72), b=(.40, .06, .14), i=(.92, .87, .76), n="BLUE HERON", n2="", p="CUT BEETS", k="beet", f="futura", s="FANCY"), dict(g=(.80, .42, .32), b=(.11, .17, .28), i=(.92, .88, .78), n="TIDEWELL", n2="", p="PINK SALMON", k="fish", f="georgia", s="PACKED IN MAINE")]
WORDS = "INGREDIENTS WATER SALT SUGAR PACKED UNDER LICENCE BY HOLLIS CANNING COMPANY NET WT 1 LB STORE IN A COOL DRY PLACE EMPTY CONTENTS INTO SAUCEPAN HEAT SLOWLY DO NOT BOIL SERVES FOUR".split()
def small(m, x, y, w, n, lh, seed, font="narrow"):
    r = random.Random(seed)
    for i in range(n): k = r.randrange(len(WORDS)); text(m, " ".join(WORDS[(k + j) % len(WORDS)] for j in range(3)), font, lh * .95, x, y - i * lh, fit=w * (1 if i < n - 1 else .6))
def tin_label(d, seed, W=512, H=222):
    R = Rg(W, H, 254, d["g"], .62); m = R.mask(); b = R.mask(); n = R.mask(); w = R.mask(); Y, X = np.mgrid[0:H, 0:W].astype(f4); R.put(d["b"], ((Y < 58) | (Y > H - 9)).astype(f4)); R.put((.80, .64, .28), ((np.abs(Y - 61) < 1.6) | (np.abs(Y - H + 12) < 1.2)).astype(f4)); lite = sum(d["g"]) > 1.5; ink = d["b"] if lite else (.93, .89, .76)
    for cx in (W * .25, W * .75):
        if d["k"] in ("tomato", "beans"): q = R.mask(); dot(q, cx, 100, 62, 1, 36); R.put((.80, .64, .28), q); q = R.mask(); dot(q, cx, 100, 59, 1, 33.5); R.put((.88, .83, .68), q)
        pic(R, d["k"], cx, 102, {"corn": 40, "tomato": 33, "beans": 40}.get(d["k"], 44))
        if d["n2"]: text(n, d["n"], d["f"], 42, cx, H - 45, fit=180, sx=.9); text(n, d["n2"], d["f"], 27, cx - (0 if d["k"] != "corn" else 56), H - 72 if d["k"] != "corn" else 98, fit=110 if d["k"] != "corn" else 58)
        else: text(n, d["n"], d["f"], 60 if d["f"] == "script" else 42, cx, H - 60, fit=198, arc=170 if d["f"] != "script" else None, rot=.06 if d["f"] == "script" else 0)
        text(b, d["p"], "impact" if d["k"] in ("corn", "beans", "tomato") else "sans", 30, cx, 27, fit=186, sx=.95); text(b, d["s"], "narrow", 11, cx, 11, fit=120)
    for cx in (W * .5, 3., W - 3.): small(m, cx, 128, 46, 8, 8., seed + int(cx)) if cx == W * .5 else None
    text(b, "NET WT 1 LB", "narrow", 10, W * .5, 34); sh = np.roll(np.roll(n, 2, 1), -2, 0); R.put(np.array(d["b"]) * .45 if not lite else (.80, .64, .28), sh * .8 * (1 - n)); R.put(ink, n); R.put(ink, m * .85); R.put(d["i"], b); return R
def tin_wall(i, wear, seed, W=512, H=222):
    """a tin's side: plate, soldered seam, rust from the rims, and what is left of the paper"""
    T = tinplate(W, H, 254, seed); r = random.Random(seed); Y, X = np.mgrid[0:H, 0:W].astype(f4); e = np.minimum(Y, H - Y) * T.k; sm = np.exp(-((X - 9) / 4.) ** 2) ; T.z += .4 * sm; T.r += .15 * sm
    if i is None:
        for j in range(7): T.z -= .45 * np.exp(-((Y * T.k - 30 - j * 8) / 1.5) ** 2)
    lo = N(H, W, 70, 3, seed + 5, True); rust(T, np.clip(.18 + wear * .55 + .55 * np.exp(-e / 7) + .30 * sm + .16 * lo + (.25 if i is None else 0) * ss(.6, 0, Y / H), 0, 1), seed + 6)
    if i is None: return T
    L = tin_label(TINS[i], seed, W, H); aged(L, seed + 9, .16 + .30 * r.random(), .3 + wear, .5, .4 + .4 * wear); n = N(H, W, 60, 5, seed + 10, True, g=.55); bl = ss(26 * wear + 4, 1, e + 4 * n); L.mul((.60, .37, .19), bl * .9); mo = ss(.9, 2.2, N(H, W, 34, 5, seed + 12, True)) * wear; L.mul((.35, .36, .30), mo * .9); L.put((.62, .56, .42), np.exp(-((X - 3) / 2.) ** 2) * .3)
    lose = n - (1.75 - 1.25 * wear) + 1.1 * ss(9, 1.2, e + 1.2 * N(H, W, 10, 3, seed + 11, True)); k = ss(-.03, .03, lose); fib = ss(-.13, -.05, lose) * (1 - k); L.put((.74, .67, .52), fib * .9, ro=.95); L.z += .22 * (1 - k); T.over(L, 1 - k); T.mul((.55, .45, .35), ss(.10, .0, lose) * k * .6); return T
def tin_end(seed, wear, S=176, mm=81):
    R = tinplate(S, S, mm, seed, False); rr, th, X, Y = disc(R); [None for _ in ()]; z = R.z
    for a, b, h in ((.86, .012, -.5), (.74, .010, .45), (.62, .010, .45), (.33, .010, .35)): z += h * ss(-b, b, a - rr)
    T = R.mask(); text(T, "48 L 07", "sans", 14, S / 2, S * .52); text(T, "HC 3", "sans", 12, S / 2, S * .40); z += .35 * blur(T, .5); d = np.minimum.reduce([np.abs(rr - a) for a in (.86, .74, .62)]); rust(R, np.clip(.14 + .62 * wear + .28 * ss(.80, 1., rr) + .22 * np.exp(-(d / .03) ** 2), 0, 1), seed + 3, 30); R.cavity(.5, 3); return R
def label(w, h, mm, col, seed, draw, fade=.2, damp=.5, fox=.6, ro=.80):
    R = Rg(w, h, mm, col, ro); draw(R); aged(R, seed, fade, damp, fox); Y, X = np.mgrid[0:h, 0:w].astype(f4); e = np.minimum(np.minimum(X, w - X), np.minimum(Y, h - Y)) * R.k + .5 * N(h, w, 14, 3, seed + 8); R.mul((.56, .42, .26), ss(4.5, .3, e) * .55); return R
def frame(m, w, h, o, t, r=0): [seg(m, *a, *b, t) for a, b in (((o + r, o), (w - o - r, o)), ((w - o, o + r), (w - o, h - o - r)), ((w - o - r, h - o), (o + r, h - o)), ((o, h - o - r), (o, o + r)))]
def claret(R):
    m = R.mask(); w, h = R.w, R.h; c = w / 2; frame(m, w, h, 8, 1.2); frame(m, w, h, 13, .5); s = scene(150); q = R.mask(); a = int(c - 75); b = int(h * .40); v = np.minimum(1, s); q[b:b + 100, a:a + 150] = v[25:125]; m = np.maximum(m, q * .85); text(m, "VALE HOUSE", "caslon", 36, c, h * .245, fit=w * .8); text(m, "GRAND VIN DE TABLE", "copper", 13, c, h * .17, fit=w * .6); text(m, "Bottled at the Estate, Ashby Falls", "italic", 12, c, h * .095, fit=w * .62); R.put((.16, .12, .10), m * .88); k = R.mask(); text(k, "1948", "didot", 24, c, h * .84); R.put((.50, .10, .08), k * .9)
def whiskey(R):
    w, h = R.w, R.h; c = w / 2; m = R.mask(); k = R.mask(); frame(m, w, h, 6, 3); frame(m, w, h, 13, .7); [dot(k, x, y, 7) for x in (22, w - 22) for y in (22, h - 22)]; text(m, "OLD DOVER", "slab", 44, c, h * .66, fit=w * .74); text(k, "STRAIGHT RYE", "caslon", 28, c, h * .46, fit=w * .62); text(k, "WHISKEY", "caslon", 32, c, h * .28, fit=w * .5); text(m, "DISTILLED AND BOTTLED BY J. T. PRYCE & SONS", "narrow", 12, c, h * .17, fit=w * .74); text(m, "90 PROOF", "slab", 13, c, h * .085); R.put((.10, .085, .07), m * .9); R.put((.52, .12, .08), k * .9)
def beer(R):
    w, h = R.w, R.h; c = w / 2; m = R.mask(); k = R.mask(); rr = np.hypot((np.mgrid[0:h, 0:w][1] - c) / (w * .47), (np.mgrid[0:h, 0:w][0] - h / 2) / (h * .46)); R.put((.12, .24, .17), (rr < 1).astype(f4)); R.put((.78, .62, .28), (np.abs(rr - .96) < .025).astype(f4)); R.put((.86, .80, .62), (rr < .66).astype(f4)); text(m, "LOCKE'S", "slab", 40, c, h * .47, fit=w * .52); text(k, "Lager Beer", "script", 27, c, h * .30, rot=.05); text(m, "BREWED FROM PURE SPRING WATER", "narrow", 10, c, h * .24, fit=w * .42); R.put((.55, .10, .07), m); R.put((.12, .20, .14), k)
    for t, y in (("EXTRA PALE", h * .80), ("12 FL OZ", h * .11)): q = R.mask(); text(q, t, "copper", 15, c, y); R.put((.86, .76, .46), q)
def cough(R):
    w, h = R.w, R.h; c = w / 2; m = R.mask(); k = R.mask(); frame(m, w, h, 6, 1.6); text(k, "Dr. Pell's", "snell", 42, c, h * .82, fit=w * .8); text(k, "COUGH", "impact", 40, c, h * .64, fit=w * .7); text(k, "SYRUP", "impact", 40, c, h * .50, fit=w * .7); seg(m, 20, h * .47, w - 20, h * .47, .8); small(m, c, h * .42, w * .78, 9, 11, 5); text(m, "SHAKE WELL", "narrow", 17, c, h * .05); R.put((.12, .11, .10), m * .85); R.put((.47, .10, .08), k * .9)
def sauce(R): w, h = R.w, R.h; c = w / 2; R.put((.60, .13, .07), (np.abs(np.mgrid[0:h, 0:w][0] - h * .52) < h * .20).astype(f4)); m = R.mask(); k = R.mask(); text(k, "OLD MILL", "slab", 42, c, h * .44, fit=w * .8); text(m, "TABLE SAUCE", "caslon", 24, c, h * .18, fit=w * .7); text(m, "FOR STEAKS CHOPS & GRAVIES", "narrow", 12, c, h * .07, fit=w * .7); text(m, "The Original", "italic", 19, c, h * .82); R.put((.12, .09, .07), m * .9); R.put((.90, .84, .68), k)
def typed(a, b, col):
    def f(R):
        w, h = R.w, R.h; c = w / 2; m = R.mask(); k = R.mask(); t = R.mask(); text(k, "ASHBY FALLS PHARMACY", "sans", 15, c, h * .86, fit=w * .9); text(k, "14 MILL ST.   R. HALE, REG. PH.", "narrow", 11, c, h * .775, fit=w * .8); seg(k, 6, h * .75, w - 6, h * .75, .7); [text(t, s, "courier", 17, c + random.Random(i).uniform(-3, 3), h * (.63 - i * .125), fit=w * .9) for i, s in enumerate((a, b, "TAKE ONE TABLET", "TWICE DAILY"))]; text(m, "KEEP OUT OF REACH", "sans", 11, c, h * .045, fit=w * .7); R.put(col, k); R.put((.62, .10, .07), (np.mgrid[0:h, 0:w][0] < h * .15).astype(f4)); R.put((.92, .88, .8), m); R.put((.16, .15, .17), t * (.62 + .2 * N(h, w, 4, 2, 4)))
    return f
def hand(s): return lambda R: (lambda m, k: (frame(k, R.w, R.h, 6, 1.1), [seg(k, 16, R.h * y, R.w - 16, R.h * y, .5) for y in (.30, .55)], R.put((.60, .16, .12), k * .7), text(m, s, "hand", 38, R.w / 2, R.h * .38, fit=R.w * .8, rot=.03), R.put((.13, .15, .30), m * .75)))(R.mask(), R.mask())
def cola(R):
    w, h = R.w, R.h; m = R.mask(); text(m, "Mapleton", "script", 58, w / 2, h * .42, fit=w * .84, rot=.05); text(m, "GINGER BEER", "narrow", 21, w / 2, h * .18); R.put((.90, .84, .70), m)
def rubl(R): w, h = R.w, R.h; m = R.mask(); k = R.mask(); frame(m, w, h, 5, 1.4); text(k, "WINTER BALM", "slab", 30, w / 2, h * .46, fit=w * .8); text(m, "FOR COLDS & CHEST COMPLAINTS", "narrow", 13, w / 2, h * .24, fit=w * .78); R.put((.10, .16, .30), m * .9); R.put((.10, .16, .30), k * .92)
def stuff(w, h, mm, seed, kind):
    """what is left in a preserving jar, pressed against the glass"""
    c1, c2, dk, s = {"peach": ((.55, .30, .10), (.42, .19, .06), (.13, .06, .03), 30), "beans": ((.36, .32, .17), (.27, .20, .10), (.09, .065, .035), 11), "tomato": ((.40, .11, .05), (.27, .075, .04), (.10, .035, .025), 25), "beet": ((.17, .045, .055), (.12, .03, .035), (.05, .02, .02), 18)}[kind]
    R = Rg(w, h, mm, dk, .42); q = s / R.k; F1, E, I = cells(h, w, q, seed, True); n = N(h, w, q, 4, seed + 1, True); b = ss(0, 4.5 / R.k * (s / 25) ** .5, E + n * .6); R.c = R.c * (1 - b[..., None]) + b[..., None] * (np.array(c1, f4) + (np.array(c2, f4) - np.array(c1, f4)) * np.clip(I + .25 * n, 0, 1)[..., None]); R.c *= (1 + .10 * N(h, w, 6, 3, seed + 2, True) * b)[..., None]; R.z = blur(b, 2) * 2.2; R.a = .45 + .55 * b
    Y = np.mgrid[0:h, 0:w][0] / h; e = N(h, w, 40, 4, seed + 3, True); R.mul((.50, .42, .32), ss(.62, .97, Y + .06 * e)); R.put((.50, .44, .32), ss(.11, .03, Y + .03 * e) * .75, ro=.8); mo = ss(.8, 1.7, N(h, w, 20, 5, seed + 5, True) + 2.2 * (Y - .8)); R.put((.50, .52, .45), mo * .75, ro=.95); return R
def ware_sheet():
    A = Atlas("ware", 2048, 2048); [A.add("t%d" % i, tin_wall(i, (.20, .45, .30, .55, .15, .35, .50, .25)[i], 40 + i * 7)) for i in range(8)]; [A.add("tb%d" % i, tin_wall(None, (.55, .85)[i], 110 + i)) for i in range(2)]; [A.add("e%d" % i, tin_end(120 + i, (.1, .4, .75)[i])) for i in range(3)]
    PA = (.86, .81, .68); A.add("claret", label(400, 230, 160, PA, 130, claret, .15, .8)); A.add("whiskey", label(400, 220, 165, (.84, .78, .62), 131, whiskey, .25, .4)); A.add("beer", label(330, 190, 130, PA, 132, beer, .25, .5)); A.add("cough", label(216, 290, 44, (.88, .84, .73), 133, cough, .2, .6)); A.add("sauce", label(330, 180, 115, (.86, .78, .56), 134, sauce, .3, .5))
    A.add("rx1", label(250, 190, 62, (.88, .87, .82), 135, typed("MRS R ASHBY  #20814", "PHENOBARB. 30MG", (.10, .20, .42)), .1, .5, .3)); A.add("rx2", label(250, 190, 62, (.88, .86, .78), 136, typed("T. ASHBY    #19377", "DIGITOXIN 0.1MG", (.10, .30, .22)), .2, .3, .5)); [A.add("j" + k, label(230, 120, 60, (.88, .84, .74), 137 + i, hand(k), .1, .7, .8)) for i, k in enumerate(("Peaches", "Tomatoes", "Wax beans"))]; A.add("rub", label(250, 110, 88, (.86, .82, .70), 142, rubl, .2, .5)); A.add("cola", label(300, 170, 120, (.42, .10, .06), 141, cola, .25, .3, .2, .5))
    [A.add("s" + k, stuff(420, 180, 280, 150 + i, k)) for i, k in enumerate(("peach", "beans", "tomato", "beet"))]
    g = plain(200, 60, 80, (.70, .63, .48), .95, 160, .06); A.add("back", g)
    Z = Rg(420, 46, 230, (.47, .475, .47), .60, .45); a = N(46, 420, 30, 4, 161, True); Z.c *= (1 + .08 * a)[..., None]; Z.put((.70, .70, .66), ss(.5, 1.6, a + .5 * N(46, 420, 7, 3, 162, True)) * .75, ro=.9, me=.05); Z.mul((.4, .38, .35), ss(-1.0, -2.0, a) * .5); Z.z += .12 * np.sin(np.mgrid[0:46, 0:420][1] / 420 * tau * 120) * (np.mgrid[0:46, 0:420][0] > 34); A.add("zs", Z)
    Z = Rg(170, 170, 74, (.48, .485, .48), .58, .45); rr, th, X, Y = disc(Z); a = N(170, 170, 40, 5, 163); Z.c *= (1 + .08 * a)[..., None]; Z.put((.72, .72, .68), ss(.3, 1.7, a) * .75, ro=.9, me=.05); T = Z.mask(); text(T, "KEEPWELL", "copper", 17, 85, 118, arc=60); text(T, "FOR MASON JARS", "copper", 11, 85, 42); Z.z += .4 * blur(T, .6) + .7 * ss(.012, -.012, rr - .62); Z.mul((.3, .28, .25), np.exp(-((rr - .63) / .025) ** 2) * .5); A.add("zt", Z)
    B = tinplate(170, 170, 70, 164, False); rr = disc(B)[0]; B.c *= np.array((1.05, .86, .52), f4); B.z += .5 * ss(.01, -.01, rr - .80) - .4 * ss(.01, -.01, rr - .55); rust(B, np.clip(.22 + .35 * ss(.7, 1, rr), 0, 1), 165); A.add("bt", B); B = tinplate(420, 46, 225, 166); B.c *= np.array((1.05, .86, .52), f4); rust(B, np.clip(.25 + .4 * ss(.4, 0, np.mgrid[0:46, 0:420][0] / 46), 0, 1), 167); A.add("bs", B)
    g = Rg(300, 40, 107, (.84, .81, .72), .42); x = np.mgrid[0:40, 0:300][1] / 300 * 36 % 1; g.z += .5 * np.sqrt(np.maximum(0, 1 - ((x - .5) / .42) ** 2)); g.a = .55 + .45 * ss(.0, .25, .5 - np.abs(x - .5)); g.mul((.6, .5, .38), (np.abs(x - .5) > .40) * .45); A.add("cs", g); g = plain(96, 96, 34, (.85, .82, .73), .40, 168, .02); m = g.mask(); text(m, "PUSH DOWN", "sans", 8, 48, 66, arc=30); text(m, "& TURN", "sans", 8, 48, 22); line(m, [(30, 48), (64, 48)], 1.4); poly(m, [(72, 48), (60, 55), (60, 41)]); g.z += .35 * blur(m, .5); g.mul((.75, .64, .48), ss(-.2, 2, N(96, 96, 30, 4, 169)) * .6); A.add("ct", g)
    g = Rg(128, 128, 60, (.115, .062, .035), .34); a = N(128, 128, 30, 5, 170); g.c *= (1 + .25 * a)[..., None]; g.z += .09 * a + .05 * N(128, 128, 9, 3, 172); e = cells(128, 128, 15, 171)[1] + .8 * N(128, 128, 8, 2, 173); g.z -= .16 * blur(ss(1.3, 0, e) * ss(-.4, .8, a), .8); g.put((.30, .24, .15), ss(.3, 1.8, a) * .55, ro=.8); A.add("dreg", g); g = Rg(128, 128, 44, (.40, .235, .115), .62); a = N(128, 128, 40, 4, 176); g.c *= (1 + .20 * a + .10 * N(128, 128, 7, 3, 177))[..., None]; g.z += .16 * N(128, 128, 14, 4, 178); A.add("crust", g)
    g = Rg(300, 70, 190, (.55, .53, .47), .30, .5); a = N(70, 300, 40, 5, 172); g.put((.16, .125, .085), ss(-.3, 1.6, a) * .75, ro=.55, me=.35); g.put((.25, .22, .25), ss(.8, 1.6, -a) * .4); m = g.mask(); r = random.Random(1); [seg(m, x, y, x + r.gauss(0, 14), y + r.gauss(0, 5), .3, .1, .5) for x, y in ((r.random() * 300, r.random() * 70) for _ in range(120))]; g.put((.70, .68, .62), m * .4); A.add("silver", g)
    A.add("cobalt", plain(96, 64, 60, (.020, .038, .135), .09, 173, .14)); A.add("ink", plain(96, 64, 60, (.055, .052, .05), .42, 174, .10)); g = plain(140, 64, 60, (.80, .77, .68), .55, 175, .04); A.add("white", g); A.add("wire", plain(64, 32, 30, (.24, .20, .165), .5, 176, .2))
    g = plain(200, 142, 45, (.72, .60, .20), .35, 177, .02); m = g.mask(); k = g.mask(); frame(k, 200, 142, 9, 2, 6); poly(k, [(14, 48), (186, 48), (186, 98), (14, 98)]); text(m, "SOLACE", "futura", 40, 100, 59, fit=150); q = g.mask(); text(q, "ASPIRIN", "slab", 25, 100, 107); text(q, "12 TABLETS 5 GRAINS", "narrow", 14, 100, 26); g.put((.45, .09, .06), k); g.put((.88, .82, .62), m); g.put((.40, .08, .05), q); w = N(142, 200, 20, 5, 178); Y, X = np.mgrid[0:142, 0:200]; ed = np.minimum(np.minimum(X, 200 - X), np.minimum(Y, 142 - Y)); g.put((.50, .48, .44), ss(1.2, 1.7, w + 1.4 * ss(12, 0, ed)), ro=.45, me=.6); rust(g, np.clip(.12 + .5 * ss(10, 0, ed), 0, 1), 179); A.add("asp", g)
    g = plain(300, 90, 120, (.62, .64, .60), .45, 180, .05); m = g.mask(); k = g.mask(); poly(k, [(70, 0), (270, 0), (270, 89), (70, 89)]); g.put((.13, .30, .36), k); text(m, "Verity", "script", 50, 170, 40, fit=150); text(m, "TOOTH PASTE", "narrow", 17, 170, 16); g.put((.90, .86, .74), m); w = N(90, 300, 26, 5, 181, st=.35); g.put((.55, .54, .50), ss(.9, 1.15, w), ro=.4, me=.6); g.z += .035 * w; A.add("tube", g)
    g = plain(48, 48, 10, (.85, .82, .74), .75, 182, .03); m = g.mask(); seg(m, 6, 24, 42, 24, 1.2); g.z -= .5 * m; g.mul((.6, .5, .4), blur(m, 1.2) * .5); A.add("pill", g); return A.pack()
if os.environ.get("ONLY") == "ware": A = ware_sheet(); LOOK and A.material(); raise SystemExit
def basin_sheet():
    """white enamel on sheet iron: inside and outside of the basin, each flattened to a disc. Chips only where it was knocked"""
    A = Atlas("basin", 2048, 1024); S = 1000
    for side in ("in", "out"):
        R = Rg(S, S, 2 * BA, (.835, .825, .770), .115); rr, th, X, Y = disc(R); s = rr * BA; r = random.Random(31 if side == "in" else 32); px = R.k; n1 = N(S, S, 150, 5, 200 + len(side)); n2 = N(S, S, 14, 4, 203); R.c *= (1 + .014 * n1 + .006 * n2)[..., None]; R.r += .02 * n1; R.z += .02 * N(S, S, 40, 3, 204)
        R.put((.070, .095, .215), ss(-.5, .5, (s - (BA - 13 + .5 * n1))) * .97, ro=.14)      # the navy line on the rolled rim
        if side == "in":
            t = np.exp(-((s - 146 - 1.2 * n1) / 1.3) ** 2) * ss(-1.6, .6, n1); R.put((.55, .47, .34), t * .65, ro=.55, z=.05); [R.put((.62, .55, .42), np.exp(-((s - q - 1.5 * n1) / .8) ** 2) * v, ro=.5) for q, v in ((138, .3), (127, .35), (119, .2))]; w = ss(150, 143, s + 2 * n1); R.mul((.87, .81, .67), w * (.55 + .25 * n1)); R.r += w * (.24 + .06 * n2); R.mul((.66, .56, .40), ss(.6, 2.2, n1 + .3 * n2) * w * .6); k = R.mask()
            [line(k, [(S / 2 + cos(a) * d / px, S / 2 + sin(a) * d / px), (S / 2 + cos(a + e) * d2 / px, S / 2 + sin(a + e) * d2 / px)], .4, .25, .6) for a, d, e, d2 in ((r.random() * tau, r.uniform(0, 100), r.gauss(0, .3), r.uniform(20, 115)) for _ in range(60))]; R.put((.52, .50, .46), k * .35, ro=.35)
            C = [(ang, BA - 7 - q * .6, q) for ang, q in ((.5, 7.), (1.05, 3.6), (2.2, 10.), (2.36, 3.4), (3.6, 5.), (4.75, 12.), (5.05, 4.4), (5.9, 4.6))] + [(1.9, 46, 11.), (4.3, 101, 5.)]
        else: C = [(ang, BA - r.uniform(1, 9), q) for ang, q in ((.4, 7), (2.2, 11), (4.8, 10), (3.3, 5))] + [(ang, 118 + r.gauss(0, 2), q) for ang, q in ((.2, 7), (1.1, 5), (1.9, 10), (3.2, 6), (4.1, 9), (5.4, 5))]; R.mul((.70, .60, .46), ss(1, 2.4, n1) * .5)
        for a, d0, q in C:
            x, y = S / 2 + cos(a) * d0 / px, S / 2 + sin(a) * d0 / px; Y2, X2 = np.mgrid[0:S, 0:S].astype(f4); e = np.hypot(X2 - x, Y2 - y) * px / q + .16 * N(S, S, q / px * 1.2, 4, int(a * 100)) + .06 * n2; cr = R.mask()
            for i in range(4 if q > 4 else 2): b = r.random() * tau; L = q * r.uniform(1.6, 3.2) / px; line(cr, [(x + cos(b) * q * .8 / px, y + sin(b) * q * .8 / px), (x + cos(b + .1) * L, y + sin(b + .1) * L), (x + cos(b + .25) * L * 1.3, y + sin(b + .25) * L * 1.3)], .5, .25)
            R.put((.33, .20, .12), cr * .75, z=-.05); R.mul((.70, .47, .27), ss(1.7, .95, e) * .65); lip = np.exp(-((e - 1.03) / .05) ** 2); R.c += (lip * .05)[..., None]; g = ss(1.02, .98, e); R.put((.125, .135, .165), g, ro=.36, z=-.30); core = ss(.80, .66, e); R.put((.155, .085, .052), core, ro=.9, z=-.10); R.put((.33, .175, .085), core * ss(-.3, 1.3, N(S, S, 7, 3, int(d0 * 9))) * .9, ro=.92); 
            if side == "in" and d0 > 150:       # rust weeps down the wall below a chip
                da = ((th - a + pi) % tau - pi) * s; ln = d0 - s; R.mul((.66, .40, .20), np.exp(-(da / (1.6 + .02 * np.abs(ln))) ** 2) * ss(-2, 4, ln) * ss(26 + q * 7, 6, ln) * .55 * (1 + .3 * n2))
        A.add(side, R)
    return A.pack(8)
BA = 266.       # mm along the wall from the middle to the rim
def coal_sheet():
    """left half: the faces across the beds, bands like tar between duller ones; right half: the bedding faces, dull with bright flakes. 90 mm each way.
    Marked mostly metal: with so dark a colour that only takes the grey sheen of the room off it"""
    A = Atlas("coal", 1024, 512)
    for k in ("band", "bed"):
        R = Rg(496, 496, 90, (.040, .040, .043), .42, .7); Y, X = np.mgrid[0:496, 0:496].astype(f4); n = N(496, 496, 90, 5, 220, st=1.2); f = N(496, 496, 9, 3, 221); e = cells(496, 496, 60, 222); sh = .5 + .5 * np.sin(e[0] * .55 + 2 * n)
        if k == "band": w = .7 * N(496, 496, 22, 4, 223, st=9.) + .5 * N(496, 496, 7, 3, 226, st=12.) + .55 * n; b = ss(-.9, 1.1, w); R.r = .27 + .24 * b + .05 * f; R.c = (np.array((.034, .034, .037), f4) * (1 - b[..., None]) + b[..., None] * np.array((.056, .055, .055), f4)) * (1 + .12 * f)[..., None]; R.z = .055 * blur(b, 1.2) + .012 * f * b + .018 * blur(sh, 1.5) * (1 - b); j = ss(1.0, 0, cells(496, 496, 95, 224)[1] + .5 * f) * ss(-.3, .8, n); R.z -= .10 * blur(j, .8); R.a = .92 * (1 - .3 * j)       # dark hollows draw the shader's dust, so hardly any are painted; R.put((.13, .115, .098), ss(1.3, 2.6, n) * .4, ro=.7)
        else: b = ss(-1.1, 1.2, n + .3 * f); R.r = .30 + .26 * b; R.c = (np.array((.034, .034, .038), f4) * (1 - b[..., None]) + b[..., None] * np.array((.085, .082, .080), f4)) * (1 + .12 * f)[..., None]; R.z = .05 * blur(b, 1.5) + .022 * f + .020 * blur(sh, 1.5) * (1 - b); R.put((.18, .155, .125), ss(1.0, 2.2, N(496, 496, 60, 4, 225)) * .55, ro=.85)
        A.add(k, R)
    return A.pack(4)
# ================================================================ shapes, in mm
def X(x=0, y=0, z=0, rx=0, ry=0, rz=0): return np.array(M.Translation((x, y, z)) @ Euler((rx, ry, rz)).to_matrix().to_4x4())
def smooth(P, T):
    _, inv = np.unique(np.round(P, 3), axis=0, return_inverse=True); inv = inv.ravel(); c = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]); n = np.zeros((inv.max() + 1, 3)); [np.add.at(n, inv[T[:, i]], c) for i in range(3)]; n = n[inv]; return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
class Me:
    """pieces of one object: points, normals, uv, tint, triangles by material"""
    def __init__(s): s.q = []
    def add(s, P, Nn, U, T, mat, tint=(1, 1, 1)):
        P = np.asarray(P, float).reshape(-1, 3); T = np.asarray(T, int).reshape(-1, 3); U = np.asarray(U, float).reshape(-1, 2); c = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]); T = T[np.linalg.norm(c, axis=1) > 1e-5]
        if Nn is None: Nn = smooth(P, T)
        Nn = np.asarray(Nn, float).reshape(-1, 3); c = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]); f = (c * Nn[T].sum(1)).sum(1) < 0; T[f] = T[f][:, ::-1]; s.q.append([P, Nn, U, T, mat, np.tile(np.array(tint, float), (len(P), 1))]); return s
    def join(s, o, x=None, tint=None):
        x = np.eye(4) if x is None else x; [s.q.append([P @ x[:3, :3].T + x[:3, 3], n @ x[:3, :3].T, U, T, m, c if tint is None else c * tint]) for P, n, U, T, m, c in o.q]; return s
    def P(s): return np.concatenate([q[0] for q in s.q])
    def tree(s, glass=True):
        P = []; T = []; k = 0
        for q in s.q:
            if glass or not q[4].startswith("glass"): P.append(q[0]); T.append(q[3] + k); k += len(q[0])
        return BVHTree.FromPolygons(np.concatenate(P).tolist(), np.concatenate(T).tolist()) if P else None
    def rest(s, o, x, tint=None):
        """lower o until it touches what is already there (or the floor): nothing cuts through anything"""
        W = Me().join(o, x); Q = W.P(); g = Q[:, 2].min()      # gap to the floor
        if s.q:
            t = s.tree(); step = max(1, len(Q) // 6000)
            for p in Q[::step]:
                h = t.ray_cast(V((p[0], p[1], 5000)), V((0, 0, -1)))
                if h[0]: g = min(g, p[2] - h[0].z)
            t = W.tree(); lo, hi = Q.min(0), Q.max(0); E = s.P(); E = E[(E[:, 0] > lo[0]) & (E[:, 0] < hi[0]) & (E[:, 1] > lo[1]) & (E[:, 1] < hi[1])]
            for p in E:
                h = t.ray_cast(V((p[0], p[1], -5000)), V((0, 0, 1)))
                if h[0]: g = min(g, h[0].z - p[2])
        x = x.copy(); x[2, 3] -= g; s.join(o, x, tint); return x
    def cull(s, reach=260., n=44):
        """drops what no eye can ever reach: the plates inside a stack, the inside of a closed cap"""
        t = s.tree(False); z0 = s.P()[:, 2].min(); rng = np.random.default_rng(7); D = rng.standard_normal((900, 3)); D /= np.linalg.norm(D, axis=1, keepdims=True); a = b = 0
        for q in s.q:
            P, T = q[0], q[3]; a += len(T)
            if not q[4].startswith("own_") or not len(T): continue
            c = P[T]; N1 = np.cross(c[:, 1] - c[:, 0], c[:, 2] - c[:, 0]); N1 /= np.linalg.norm(N1, axis=1, keepdims=True) + 1e-12; keep = np.zeros(len(T), bool)
            for i in range(len(T)):
                for w in ((1 / 3, 1 / 3, 1 / 3), (.8, .1, .1), (.1, .8, .1), (.1, .1, .8)):
                    o = V(w @ c[i] + N1[i] * .15)
                    for d in D[(i * 13) % 850:(i * 13) % 850 + n]:
                        d = d if d @ N1[i] > 0 else -d
                        if d[2] < -.02 and (o.z - z0) / -d[2] < reach: continue
                        if t.ray_cast(o, V(d), reach)[0] is None: keep[i] = True; break
                    if keep[i]: break
            q[3] = T[keep]; b += keep.sum()
        s.q = [q for q in s.q if len(q[3])]; print("  hidden: %d of %d left" % (b, a)); return s
    def done(s, name, dirt=.62, reach=55.):
        """floor at the lowest point; what little light gets into the gaps goes into the vertex colour"""
        Q = s.P(); z0 = Q[:, 2].min(); t = s.tree(False); rng = np.random.default_rng(1); D = rng.standard_normal((400, 3)); D /= np.linalg.norm(D, axis=1, keepdims=True); mats = []; cat = []
        for P, n, U, T, m, c in s.q:
            if not m.startswith("own_"): continue
            for i in range(len(P)):
                p = P[i] + n[i] * .25; o = 0.; k = 0
                for d in D[(i * 7) % 380:(i * 7) % 380 + 18]:
                    d = d + n[i] * 1.02; L = math.sqrt(d @ d); 
                    if L < .05: continue
                    d /= L; h = t.ray_cast(V(p), V(d), reach); e = h[3] if h[0] else reach
                    if d[2] < -1e-3: e = min(e, max(0., (p[2] - z0) / -d[2]))
                    o += (1 - min(1, e / reach)) ** 1.5; k += 1
                c[i] *= 1 - dirt * min(1, 1.25 * o / max(k, 1))
        for q in s.q:
            if q[4] not in mats: mats.append(q[4])
        mats.sort(key=lambda m: not m.startswith("own_")); q = sorted(s.q, key=lambda q: mats.index(q[4])); me = bpy.data.meshes.new(name); P = np.concatenate([a[0] for a in q]) * .001; nn = np.concatenate([a[1] for a in q]); nn /= np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-9); U = np.concatenate([a[2] for a in q]); C = np.concatenate([a[5] for a in q]); T = []; mi = []; k = 0
        for a in q: T.append(a[3] + k); k += len(a[0]); mi += [mats.index(a[4])] * len(a[3])
        T = np.concatenate(T); used = np.zeros(len(P), bool); used[T.ravel()] = True; ix = np.cumsum(used) - 1; P, nn, U, C, T = P[used], nn[used], U[used], C[used], ix[T]
        me.vertices.add(len(P)); me.vertices.foreach_set("co", P.ravel().astype(f4)); me.loops.add(T.size); me.loops.foreach_set("vertex_index", T.ravel().astype(np.int32)); me.polygons.add(len(T)); me.polygons.foreach_set("loop_start", np.arange(0, T.size, 3, dtype=np.int32)); me.polygons.foreach_set("material_index", np.array(mi, np.int32)); me.polygons.foreach_set("use_smooth", np.ones(len(T), bool))
        [me.materials.append(bpy.data.materials.get(m) or bpy.data.materials.new(m)) for m in mats]; uv = me.uv_layers.new(name="UVMap"); uv.data.foreach_set("uv", U[T.ravel()].ravel().astype(f4)); me.update(calc_edges=True); me.normals_split_custom_set_from_vertices(nn.tolist()); ca = me.color_attributes.new("Color", "FLOAT_COLOR", "POINT"); ca.data.foreach_set("color", np.concatenate([C, np.ones((len(C), 1))], 1).ravel().astype(f4)); me.color_attributes.active_color = ca
        o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o); lo, hi = P.min(0), P.max(0); print("%-18s %6d tris  x %.3f..%.3f  y %.3f..%.3f  z %.3f..%.3f  %.0fs" % (name, len(T), lo[0], hi[0], lo[1], hi[1], lo[2], hi[2], time.time() - T0), {k_: sum(len(a[3]) for a in q if a[4] == k_) for k_ in mats}, flush=True)
def fil(cs, seg=3):
    """corners (r, z, radius) -> points, normals (to the left of the way it runs) and where each corner went"""
    Q = [np.array(c[:2], float) for c in cs]; P = []; n = []; at = []; d = [(Q[i + 1] - Q[i]) / max(np.linalg.norm(Q[i + 1] - Q[i]), 1e-9) for i in range(len(Q) - 1)]; L = [np.linalg.norm(Q[i + 1] - Q[i]) for i in range(len(Q) - 1)]; nl = lambda v: np.array((-v[1], v[0]))
    for i, c in enumerate(cs):
        a = len(P)
        if i == 0: P.append(Q[0]); n.append(nl(d[0]))
        elif i == len(cs) - 1: P.append(Q[-1]); n.append(nl(d[-1]))
        else:
            r = c[2] if len(c) > 2 else 0; th = math.acos(max(-1, min(1, d[i - 1] @ d[i])))
            if seg == 1 and 0 < r < 1.8: v = nl(d[i - 1]) + nl(d[i]); P.append(Q[i]); n.append(v / np.linalg.norm(v))      # a coarse one: a soft corner
            elif r <= 0 or th < .02: P += [Q[i], Q[i]]; n += [nl(d[i - 1]), nl(d[i])]
            else:
                t = min(r * math.tan(th / 2), .49 * L[i - 1], .49 * L[i]); r = t / math.tan(th / 2); sg = 1 if d[i - 1][0] * d[i][1] - d[i - 1][1] * d[i][0] > 0 else -1; o = Q[i] - d[i - 1] * t + nl(d[i - 1]) * r * sg; k = max(1, min((1 if r < 1.7 and seg < 3 else seg) if r < 6 else min(3, seg + 1), int(ceil(th / .20))))
                for j in range(k + 1): b = th * j / k * sg; v = nl(d[i - 1]); v = np.array((v[0] * cos(b) - v[1] * sin(b), v[0] * sin(b) + v[1] * cos(b))); n.append(v); P.append(o - v * r * sg)
        at.append((a, len(P) - 1))
    return np.array(P), np.array(n), at
def cols(n, extra=(), rot=0.):
    a = list(np.arange(n) / n * tau + rot)
    for x, w in extra: a = [q for q in a if abs((q - x + pi) % tau - pi) > w * 1.15] + [x + w * k for k in (-1.1, -.8, -.45, -.15, .15, .45, .8, 1.1)]
    a = np.sort(np.array(a) % tau); return np.append(a, a[0] + tau)
def lathe(m, P, n, A, uv, mat, disp=None, tint=(1, 1, 1)):
    """uv(u, s, r, a): u round 0..1, s mm along the profile from its start"""
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]); k, c = len(P), len(A); a = np.tile(A, (k, 1)); r = np.tile(P[:, :1], (1, c)); z = np.tile(P[:, 1:], (1, c)); S = np.tile(s[:, None], (1, c)); Q = np.stack([r * np.cos(a), r * np.sin(a), z], 2); nn = np.stack([n[:, :1] * np.cos(a), n[:, :1] * np.sin(a), np.tile(n[:, 1:], (1, c))], 2); U = uv(a / tau, S, r, a)
    i, j = np.mgrid[0:k - 1, 0:c - 1]; q = (i * c + j).ravel(); T = np.concatenate([np.stack([q, q + 1, q + c + 1], 1), np.stack([q, q + c + 1, q + c], 1)], 1).reshape(-1, 3)
    if disp:       # new normals for the dented shape, on the same side as before
        Q = disp(Q, r, a, z, S); g = smooth(Q.reshape(-1, 3), T); nn = g * (1 if (g * nn.reshape(-1, 3)).sum() > 0 else -1)
    return m.add(Q, nn, U, T, mat, tint)
def dsk(key, A, top=1.):       # polar mapping onto a round patch; top = longest way (mm) it covers, A = at the patch's edge
    return lambda sheet, cx=0.: (lambda u, s, r, a: sheet.uv(key, .5 + .5 * np.clip((s + cx) / A, 0, 1) * np.cos(a), .5 + .5 * np.clip((s + cx) / A, 0, 1) * np.sin(a)))
def tube(m, path, wa, wb, uv, mat, side=None, n=10, cap=True, tint=(1, 1, 1)):
    """a bent rod, wa wide along `side` and wb thick; carries its frame along so it never twists"""
    p = np.array(path, float); k = len(p); t = np.gradient(p, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True); wa = np.broadcast_to(wa, k); wb = np.broadcast_to(wb, k); u = np.array(side if side is not None else np.array(V(t[0]).orthogonal()), float); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]); Q = []; nn = []; U = []
    for i in range(k):
        u = u - t[i] * (u @ t[i]); u /= np.linalg.norm(u); v = np.cross(t[i], u)
        for j in range(n + 1): a = tau * j / n; Q.append(p[i] + u * cos(a) * wa[i] + v * sin(a) * wb[i]); q = u * cos(a) / max(wa[i], .01) + v * sin(a) / max(wb[i], .01); nn.append(q / np.linalg.norm(q)); U.append((L[i] / L[-1], j / n))
    i, j = np.mgrid[0:k - 1, 0:n]; q = (i * (n + 1) + j).ravel(); T = np.concatenate([np.stack([q, q + 1, q + n + 2], 1), np.stack([q, q + n + 2, q + n + 1], 1)], 1).reshape(-1, 3).tolist(); U = np.array(U)
    if cap:
        for i, sg in ((0, -1), (k - 1, 1)): b = len(Q); Q.append(p[i] + t[i] * sg * min(wa[i], wb[i]) * .5); nn.append(t[i] * sg); U = np.concatenate([U, U[i * (n + 1)][None]]); T += [(b, i * (n + 1) + j, i * (n + 1) + j + 1) for j in range(n)]
    return m.add(Q, nn, uv(U[:, 0], U[:, 1]), T, mat, tint)
def spline(ps, n):
    p = np.array([2 * np.array(ps[0], float) - ps[1]] + list(ps) + [2 * np.array(ps[-1], float) - ps[-2]], float); out = []
    for i in range(1, len(p) - 2):
        for j in range(n): t = j / n; out.append(.5 * (2 * p[i] + (p[i + 1] - p[i - 1]) * t + (2 * p[i - 1] - 5 * p[i] + 4 * p[i + 1] - p[i + 2]) * t * t + (3 * p[i] - p[i - 1] - 3 * p[i + 1] + p[i + 2]) * t ** 3))
    return np.array(out + [p[-2]])
CH = china_sheet(); WA = ware_sheet(); CHM, WAM = "own_china", "own_ware"; CH.material(); WA.material()
cu = lambda k: (lambda u, v: CH.uv(k, u, v)); wu = lambda k, su=1., sv=1., ou=0., ov=0.: (lambda u, v: WA.uv(k, np.clip(ou + np.asarray(u) * su, 0, 1), np.clip(ov + np.asarray(v) * sv, 0, 1)))
# ---- plates, bowls, cups. Each: inside from the middle out, round the lip, back underneath to the foot and the middle
DIN = [(0, 9.0), (72, 9.0, 18), (84, 15.2, 16), (119.3, 23.8, 1.4), (120.2, 21.6, 1.2), (85.5, 11.4, 16), (77, 4.6, 10), (72.6, 4.2, 1), (72, 0, .9), (68, 0, .9), (67, 3.6, 1.6), (0, 2.6)]
SAU = [(0, 6.2), (22.5, 6.2, 2), (24.5, 7.6, 3), (41, 9.4, 20), (68.9, 19.2, 1.3), (70, 17.6, 1.2), (43, 6.0, 20), (34, 3.8, 3), (33, 0, .8), (29.6, 0, .8), (29, 2.9, 1), (0, 2.2)]
BOW = [(0, 7.5), (34, 7.5, 16), (62, 27, 42), (74.0, 49.8, 1.3), (76.2, 49.0, 1.2), (65, 24, 42), (41, 5, 9), (38.6, 0, .9), (34.6, 0, .9), (33.4, 3.6, 1.6), (0, 3)]
CUP = [(0, 6), (20, 6, 12), (37, 24, 30), (43.4, 57.9, 1.0), (45.8, 57.6, 1.1), (39.6, 23, 30), (24.5, 5.2, 8), (23.6, 0, .8), (19.6, 0, .8), (19, 3.4, 1), (0, 3.2)]
def ware(prof, key, A, back, B, f=1., n=56, cut=0., chips=(), rot=0., seg=None, tint=(1, 1, 1)):
    """a plate or bowl. cut: leave out what lies under the next one in a pile (nearer the middle than this, as a share)"""
    m = Me(); seg = seg or (1 if cut else 2); P, nn, at = fil([(c[0] * f, c[1] * f) + ((c[2] * f,) if len(c) > 2 else ()) for c in prof], seg); k = at[[i for i, c in enumerate(prof) if c[0] == max(c[0] for c in prof)][0]][1] - 1; R0 = P[:, 0].max(); s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]); C = cols(n, [(a, l / R0 * 1.0) for a, l in chips], .0)
    def bite(Q, r, a, z, S):
        d = np.zeros_like(r)
        for x, l in chips: e = np.abs((a - x + pi) % tau - pi) * R0 / l; d += np.clip(1 - e ** 2, 0, 1) ** .7 * l * .42
        w = np.clip((r - (R0 - 3.0)) / 2.4, 0, 1); q = (r - d * w) / np.maximum(r, 1e-6); Q = Q.copy(); Q[..., 0] *= q; Q[..., 1] *= q; return Q
    a = np.nonzero(P[:, 0] > R0 * cut)[0]; i0 = max(0, a[0] - 1) if cut else 0; i1 = min(len(P), a[-1] + 2) if cut else len(P); uvt = dsk(key, A * f)(CH); uvb = dsk(back, B * f)(CH)
    lathe(m, P[i0:k + 1], nn[i0:k + 1], C, lambda u, S, r, a: uvt(u, S + s[i0], r, a), CHM, bite if chips else None, tint); E = s[-1]; lathe(m, P[k:i1], nn[k:i1], C, lambda u, S, r, a: uvb(u, E - (S + s[k]), r, a), CHM, None, tint); return m
def plate(kind="p1", f=1., **k): return ware(DIN, kind, 125.5, "u", 128, f, chips=[(a, l) for a, l in CHIPS.get({"d1": "p1", "d3": "p3"}.get(kind, kind), ())] if k.pop("chip", False) else (), **k)
def saucer(kind, f=1., **k): return ware(SAU, kind, 75.4, "u", 76, f, **k)
def bowl(kind="b3", f=1., **k): return ware(BOW, kind, 92, "bu", 94, f, **k)
def cup(kind="c1", n=40, tint=(1, 1, 1), handle=True):
    m = Me(); P, nn, at = fil(CUP, 2); k = at[4][0]; e = at[6][1]; C = cols(n); s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    lathe(m, P[:k + 1], nn[:k + 1], C, lambda u, S, r, a: CH.uv(kind + "i", u, S / s[k]), CHM, None, tint); lathe(m, P[k:e + 1], nn[k:e + 1], C, lambda u, S, r, a: CH.uv(kind + "o", u, 1 - S / (s[e] - s[k])), CHM, None, tint); b = dsk("bu", 60)(CH); lathe(m, P[e:], nn[e:], C, lambda u, S, r, a: b(u, s[-1] - s[e] - S, r, a), CHM, None, tint)
    if handle: p = spline([(42.0, 0, 44.5), (49, 0, 48.6), (59, 0, 48.4), (66, 0, 41), (64.5, 0, 31), (55, 0, 21.5), (44, 0, 16.5), (32.5, 0, 14.5)], 3); t = np.linspace(0, 1, len(p)); fl = 1 + .9 * np.exp(-(t / .07) ** 2) + .7 * np.exp(-((1 - t) / .10) ** 2); tube(m, p, 4.1 * fl, 2.5 * (1 + (fl - 1) * .9), cu("h1" if kind == "c1" else "h3"), CHM, (0, 1, 0), 8, False, tint)
    return m
def fork():
    m = Me(); t = np.linspace(0, 1, 9); tube(m, [(-78 + 118 * q, 0, 6 * sin(q * 2.6) + 1.5) for q in t], 3.0 + 5.2 * (1 - t) ** 2.2, 1.3 + .3 * (1 - t), wu("silver", .55), WAM, (0, 1, 0), 8); tube(m, [(38, 0, 4.0), (43, 0, 2.6), (49, 0, 1.6), (56, 0, 1.0), (62, 0, .9)], [3.2, 6, 10.2, 11.6, 11.2], 1.0, wu("silver", .3, 1, .55), WAM, (0, 1, 0), 10)
    for y in (-9.4, -3.2, 3.2, 9.4): tube(m, [(60, y, .9), (74, y * .99, 1.4), (90, y * .97, 3.8), (103, y * .95, 7.4)], [1.7, 1.45, 1.2, .5], [.9, .85, .75, .4], wu("silver", .3, .3, .6, .3), WAM, (0, 1, 0), 6)
    return m
def spoon():
    m = Me(); t = np.linspace(0, 1, 9); tube(m, [(-85 + 112 * q, 0, 5.5 * sin(q * 2.5) + 5.2) for q in t], 2.6 + 5.4 * (1 - t) ** 2.2, 1.4, wu("silver", .55), WAM, (0, 1, 0), 8)
    for off, sg in ((0, 1), (-1.1, -1)):
        A = cols(24); r = np.array((0, .25, .5, .72, .88, 1.)); a, q = np.meshgrid(A, r); x = 47 + q * np.cos(a) * 23 - 2.5 * q * np.sin(a) ** 2; y = q * np.sin(a) * 15.5; z = 8.5 - 7.4 * (1 - q ** 2.2) + off * (1 - .8 * q ** 6); i, j = np.mgrid[0:5, 0:24]; k = (i * 25 + j).ravel(); T = np.concatenate([np.stack([k, k + 1, k + 26], 1), np.stack([k, k + 26, k + 25], 1)], 1).reshape(-1, 3); Q = np.stack([x, y, z], 2).reshape(-1, 3); c = np.array((47, 0, 60. if sg > 0 else -200)); n = smooth(Q, T); n *= np.sign((n * (c - Q)).sum(1, keepdims=True)); m.add(Q, n, WA.uv("silver", .55 + .4 * (.5 + .5 * q * np.cos(a)), .5 + .48 * q * np.sin(a)), T, WAM)
    return m
# ---------------------------------------------------------------- breakage: real plates cut up along cracks that run from where they hit
def inside(p, L):
    x, y = p[:, 0][:, None], p[:, 1][:, None]; a = L; b = np.roll(L, -1, 0); c = (a[:, 1] > y) != (b[:, 1] > y); return ((c & (x < (b[:, 0] - a[:, 0]) * (y - a[:, 1]) / (b[:, 1] - a[:, 1] + 1e-12) + a[:, 0])).sum(1) % 2) == 1
def shell(L, rim, tops, unds, uvt, uvb, key):
    """one piece: outline L in plan (rim: which of its points lie on the lip), its upper and under side taken from the plate's profile, and the raw edge between them"""
    m = Me(); n = len(L)
    for sg, (r, z, nr, nz, rho), uv in ((1, tops, uvt), (-1, unds, uvb)):
        I = []
        for q in key[sg]:       # points on the turned rings, joined along them so the foot and the shoulder stay round
            c = 2 * int(tau * (q if q < 66 * key[0] or q > 80 * key[0] else 70 * key[0]) / 12.) + 1; a = np.arange(c) / c * tau; I.append(np.stack([q * np.cos(a), q * np.sin(a), a * 0 + q, np.arange(c), a * 0 + c], 1))
        I = np.concatenate(I); I = I[inside(I, L)]
        if len(I): I = I[np.hypot(I[:, None, 0] - L[None, :, 0], I[:, None, 1] - L[None, :, 1]).min(1) > 1.3]
        at = {(q[2], int(q[3])): n + i for i, q in enumerate(I)}; E = [(i, at[(q, (j + 1) % int(c))]) for (q, j), i in at.items() for c in (I[i - n][4],) if (q, (j + 1) % int(c)) in at and q > 60 * key[0]]
        W = [V(p) for p in L] + [V(p[:2]) for p in I]; vs, _, fs, *_ = geometry.delaunay_2d_cdt(W, E, [list(range(n))], 1, 1e-4); p = np.array([tuple(v) for v in vs]); R0 = np.hypot(p[:, 0], p[:, 1]); a = np.arctan2(p[:, 1], p[:, 0]); g = lambda y: np.interp(R0, r, y)
        if len(fs): m.add(np.stack([p[:, 0], p[:, 1], g(z)], 1), np.stack([g(nr) * np.cos(a), g(nr) * np.sin(a), g(nz)], 1), uv(g(rho), a), fs, CHM)
    e = np.roll(L, -1, 0) - L; ln = np.hypot(e[:, 0], e[:, 1]); s = np.concatenate([[0], np.cumsum(ln)]); area = (L[:, 0] * np.roll(L, -1, 0)[:, 1] - np.roll(L, -1, 0)[:, 0] * L[:, 1]).sum(); no = np.stack([e[:, 1], -e[:, 0]], 1) / np.maximum(ln, 1e-9)[:, None] * (1 if area > 0 else -1); vn = no + np.roll(no, 1, 0); vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-9); R0 = np.hypot(L[:, 0], L[:, 1]); zt = np.interp(R0, tops[0], tops[1]); zb = np.interp(R0, unds[0], unds[1]); Q = []; N_ = []; U = []; T = []
    for i in range(n):
        j = (i + 1) % n
        if rim[i] and rim[j]: continue
        k = len(Q); Q += [(*L[i], zb[i]), (*L[j], zb[j]), (*L[j], zt[j]), (*L[i], zt[i])]; N_ += [(*vn[i], 0), (*vn[j], 0), (*vn[j], 0), (*vn[i], 0)]; w = [abs((x / 60 + 1) % 2 - 1) for x in (s[i], s[i + 1])]; U += [(w[0], 0), (w[1], 0), (w[1], 1), (w[0], 1)]; T += [(k, k + 1, k + 2), (k, k + 2, k + 3)]
    U = np.array(U); m.add(Q, N_, CH.uv("bisc", U[:, 0], U[:, 1]), T, CHM); return m
def shatter(kind, f, seed, hit, rays=9):
    r = random.Random(seed); P, nn, at = fil([(c[0] * f, c[1] * f) + ((c[2] * f,) if len(c) > 2 else ()) for c in DIN], 3); k = int(P[:, 0].argmax()); s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]); R0 = P[k, 0]
    def side(a, b, rho): o = np.argsort(P[a:b, 0], kind="stable"); return [P[a:b, 0][o], P[a:b, 1][o], nn[a:b, 0][o], nn[a:b, 1][o], rho[a:b][o]]
    tops = side(0, k + 1, s / (125.5 * f)); unds = side(k, len(P), (s[-1] - s) / (128 * f)); uvt = lambda q, a: CH.uv(kind, .5 + .5 * q * np.cos(a), .5 + .5 * q * np.sin(a)); uvb = lambda q, a: CH.uv("u", .5 + .5 * q * np.cos(a), .5 + .5 * q * np.sin(a)); key = {0: f, 1: [q * f for q in (18, 42, 62, 70, 76, 82, 88, 103, 116, 119.2)], -1: [q * f for q in (25, 50, 66.2, 67.6, 68.6, 71.4, 72.5, 75.5, 82, 92, 108, 118.8)]}; marks = np.array([q * f for q in (67.4, 68.4, 71.6, 72.7, 118.8, 119.7)])
    h = np.array(hit, float) * f; A = sorted((tau * i / rays + r.gauss(0, .17)) for i in range(rays)); ray = []
    def wob(a, b, amp, sd):       # a crack: straight on the whole, never exactly
        L = np.linalg.norm(b - a); n = max(2, int(L / .7)); t = np.linspace(0, 1, n); g = np.random.default_rng(sd); w = sum(amp / (i + 1) * np.sin(t * pi * (i + 1)) * g.normal() for i in range(5)) + np.convolve(g.normal(0, .5, n + 6), np.ones(7) / 7, "valid") * np.minimum(1, np.minimum(t, 1 - t) * 12); d = (b - a) / L; return a + (b - a) * t[:, None] + np.array((-d[1], d[0])) * w[:, None]
    for i, a in enumerate(A): d = np.array((cos(a), sin(a))); b = h @ d; L = -b + math.sqrt(b * b - h @ h + R0 * R0); ray.append(wob(h, h + d * L, 2.6 * f, seed * 50 + i)); ray[-1][-1] *= R0 / np.linalg.norm(ray[-1][-1])
    def thin(q):       # few points where nothing happens, one exactly where the profile turns
        o = [0]; R1 = np.hypot(q[:, 0], q[:, 1])
        for i in range(1, len(q) - 1):
            if ((R1[i] - marks) * (R1[i - 1] - marks) < 0).any() or np.linalg.norm(q[i] - q[o[-1]]) > 4.5: o.append(i)
        return o + [len(q) - 1]
    ray = [q[thin(q)] for q in ray]; out = []
    for i in range(rays):
        a, b = ray[i], ray[(i + 1) % rays]; la = np.linalg.norm(a - h, axis=1); lb = np.linalg.norm(b - h, axis=1); w = min(la[-1], lb[-1]); cut = [(6 + r.random() * 5) * f] + ([w * r.uniform(.30, .44)] if r.random() < .75 else []) + ([w * r.uniform(.62, .80)] if w > 105 * f and r.random() < .75 else []); K = [(int(np.abs(la - c * r.uniform(.85, 1.15)).argmin()), int(np.abs(lb - c * r.uniform(.85, 1.15)).argmin())) for c in cut]; br = [wob(a[x], b[y], 1.6 * f, seed * 90 + i * 7 + j) for j, (x, y) in enumerate(K)]; br = [q[thin(q)] for q in br]
        for j in range(len(K)):
            x0, y0 = K[j]; last = j == len(K) - 1; x1, y1 = (len(a) - 1, len(b) - 1) if last else K[j + 1]
            if x1 <= x0 or y1 <= y0: continue
            if last: a0 = atan2(a[-1][1], a[-1][0]); a1 = atan2(b[-1][1], b[-1][0]); a1 += tau * (a1 < a0); e = np.linspace(a0, a1, max(3, int((a1 - a0) * R0 / 4.5))); far = np.stack([np.cos(e), np.sin(e)], 1) * R0
            else: far = br[j + 1]
            L = np.concatenate([a[x0:x1 + 1], far[1:-1], b[y0:y1 + 1][::-1], br[j][::-1][1:-1]]); rim = np.zeros(len(L), bool); nf = x1 - x0
            if last: rim[nf:nf + len(far)] = True
            m = shell(L, rim, tops, unds, uvt, uvb, key); c = L.mean(0); out.append((m, c, abs((L[:, 0] * np.roll(L[:, 1], -1) - np.roll(L[:, 0], -1) * L[:, 1]).sum()) / 2))
    return out
def poses(Q, com, flat=.5):
    """every way this piece can lie still: [(share of the hull, rotation)]"""
    bm = bmesh.new(); [bm.verts.new(q) for q in Q[np.unique(np.round(Q * 2).astype(int), axis=0, return_index=True)[1]]]; bmesh.ops.convex_hull(bm, input=bm.verts); out = []; bm.normal_update()
    for f in bm.faces:
        n = np.array(f.normal); v = [np.array(l.vert.co) for l in f.loops]
        if len(v) != 3: continue
        if n @ (v[0] - com) < 0: n = -n
        p = com + n * (n @ (v[0] - com)); a = [np.cross(v[(i + 1) % 3] - v[i], p - v[i]) @ n for i in range(3)]
        if min(a) >= 0 or max(a) <= 0:
            W = Q @ np.array(V(n).rotation_difference(V((0, 0, -1))).to_matrix()).T; e = np.ptp(W, axis=0)
            if e[2] < flat * max(e[0], e[1]): out.append((f.calc_area(), np.array(V(n).rotation_difference(V((0, 0, -1))).to_matrix())))
    bm.free(); return out
def lie(piece, r, up=None):
    """turn a piece so that it lies still. up: prefer the pose nearest to this side up"""
    Q = piece.P(); T = [(q[0][q[3]]) for q in piece.q]; T = np.concatenate(T); a = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1); com = (T.mean(1) * a[:, None]).sum(0) / a.sum(); po = poses(Q, com) or poses(Q, com, 9)
    if not po: return np.eye(4)
    R3 = max(po, key=lambda q: q[1][2, 2] * up)[1] if up else r.choices([q[1] for q in po], [q[0] for q in po])[0]; x = np.eye(4); x[:3, :3] = R3; x[:3, 3] = -R3 @ com; return x
class Ground:
    """keeps scattered things off each other"""
    def __init__(s, g=3.): s.g = g; s.m = set()
    def cells(s, P): q = np.round(P[:, :2] / s.g).astype(int); return {(a + i, b + j) for a, b in map(tuple, np.unique(q, axis=0)) for i in (0, 1) for j in (0, 1)}
    def place(s, m, o, x, r, at, spread, tries=60, tint=None, turn=None):
        for t in range(tries):
            y = X(*at(r, spread * (1 + t * .03)), 0, 0, 0, r.random() * tau if turn is None else turn + r.gauss(0, .25)) @ x; Q = o.P(); C = np.concatenate([Q] + [q[0][q[3]].mean(1) for q in o.q]) @ y[:3, :3].T + y[:3, 3]; c = s.cells(C)
            if not c & s.m: s.m |= c; y[2, 3] -= C[:, 2].min(); m.join(o, y, tint); return y
def crumb(r, s, t=4.4):
    """a chip: one face glazed, or both, the rest raw"""
    k = r.randint(4, 6); a = sorted(r.random() * tau for _ in range(k)); L = np.array([(cos(q) * s * r.uniform(.6, 1.1), sin(q) * s * r.uniform(.4, .9)) for q in a]); m = Me(); u, v = r.uniform(.1, .9), r.uniform(.1, .9); B = L * r.uniform(.7, 1.15); g = lambda P: CH.uv(r.choice(["p1", "p3"]) if s > 3 else "h3", .5 + (u - .5) * .6 + P[:, 0] * .002, .5 + (v - .5) * .6 + P[:, 1] * .002); fan = [(0, i, i + 1) for i in range(1, k - 1)]; t *= min(1, s / 5)
    m.add(np.c_[L, np.full(k, t)], np.tile((0, 0, 1.), (k, 1)), g(L), fan, CHM); m.add(np.c_[B, np.zeros(k)], np.tile((0, 0, -1.), (k, 1)), g(B), fan, CHM)
    for i in range(k): j = (i + 1) % k; Q = np.array([(*B[i], 0), (*B[j], 0), (*L[j], t), (*L[i], t)]); n = np.cross(Q[1] - Q[0], Q[2] - Q[0]); n /= np.linalg.norm(n) + 1e-9; n *= 1 if n[:2] @ L[i] > 0 else -1; m.add(Q, np.tile(n, (4, 1)), CH.uv("bisc", [u, u + .05, u + .05, u], [.2, .2, .97, .97]), [(0, 1, 2), (0, 2, 3)], CHM)
    return m
def cup_bits(kind, r):
    """a cup in five: the foot with a ragged stump of wall, and four pieces of the side, one with the handle"""
    P, nn, at = fil(CUP, 2); k = at[4][0]; s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]); e = at[6][1]; Si, So = s[k], s[e] - s[k]; g = np.random.default_rng(4); ph = g.random(6) * tau; H = lambda a: 22 + 7 * np.sin(a * 2 + ph[0]) + 4 * np.sin(a * 5 + ph[1]) + 1.6 * np.sin(a * 13 + ph[2]) + .8 * np.sin(a * 29 + ph[3])      # height where the wall let go
    def wall(sg):       # height -> r, distance along the profile; inner or outer
        a, b = (0, k + 1) if sg > 0 else (k, e + 1); z = P[a:b, 1]; o = np.argsort(z, kind="stable"); return lambda q: (np.interp(q, z[o], P[a:b, 0][o]), np.interp(q, z[o], (s[a:b] - (0 if sg > 0 else s[k]))[o]), np.interp(q, z[o], nn[a:b, 0][o]), np.interp(q, z[o], nn[a:b, 1][o]))
    wi, wo = wall(1), wall(-1); top = P[k, 1]; out = []
    def piece(a0, a1, lo, hi, full):
        m = Me(); nu = max(5, int((a1 - a0) / tau * 56)); nv = 7; u, v = np.meshgrid(np.linspace(0, 1, nu + 1), np.linspace(0, 1, nv + 1)); jag = lambda t, q: (0 if full else (.9 * np.sin(t * 7 + q) + .5 * np.sin(t * 19 + q * 2)) / 42.); A = (a0 + jag(v, a0 * 9)) * (1 - u) + (a1 + jag(v, a1 * 9)) * u; Z = lo(A) * (1 - v) + hi(A) * v; edge = []
        for w, sg in ((wi, 1), (wo, -1)):
            rr, sp, nr, nz = w(np.clip(Z, 0, top)); Q = np.stack([rr * np.cos(A), rr * np.sin(A), Z], 2); i, j = np.mgrid[0:nv, 0:nu]; q = (i * (nu + 1) + j).ravel(); T = np.concatenate([np.stack([q, q + 1, q + nu + 2], 1), np.stack([q, q + nu + 2, q + nu + 1], 1)], 1).reshape(-1, 3); a = (A / tau) % 1 if a0 >= 0 and a1 <= tau else A / tau % 1
            if (a1 - a0) < tau - .1 and np.ptp(a) > .7: a = np.where(a < .5, 1., a)
            m.add(Q, np.stack([nr * np.cos(A), nr * np.sin(A), nz], 2), CH.uv(kind + ("i" if sg > 0 else "o"), np.clip(a if not full else A / tau, 0, 1), sp / Si if sg > 0 else 1 - sp / So), T, CHM); edge.append(Q)
        i, o = edge; L = [(i[0], o[0])] if full else [(i[0], o[0]), (i[:, 0], o[:, 0]), (i[:, -1], o[:, -1])]; L = [(i[-1], o[-1])] if full else L
        for a, b in L:
            c = len(a); q = np.arange(c - 1); T = np.concatenate([np.stack([q, q + 1, q + c + 1], 1), np.stack([q, q + c + 1, q + c], 1)]); d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(a, axis=0), axis=1))]) / 180; m.add(np.concatenate([a, b]), None, CH.uv("bisc", np.concatenate([d % 1, d % 1]), np.repeat((0., 1.), c)), T, CHM)
        return m, i, o
    cu_ = sorted(ph[4] * .1 + x for x in (.25, 1.9, 3.2, 4.9)); cup0 = cup(kind)
    for i in range(4):
        a0, a1 = cu_[i], cu_[(i + 1) % 4] + (tau if i == 3 else 0); m, _, _ = piece(a0 + .004, a1 - .004, lambda a: H(a) + .4, lambda a: np.full_like(a, top - .05), False)
        if i == 3: h = cup0.q[-1]; m.q.append([h[0].copy(), h[1].copy(), h[2].copy(), h[3].copy(), h[4], h[5].copy()])
        out.append(m)
    b, i, o = piece(0, tau, lambda a: np.full_like(a, 6.3), H, True); C = cols(48); a = at[1][1] + 1; lathe(b, P[:a], nn[:a], C, lambda u, S, r, q: CH.uv(kind + "i", u, S / Si), CHM); z0 = at[6][0]; u = dsk("bu", 60)(CH); lathe(b, P[z0:], nn[z0:], C, lambda q, S, r, a: u(q, s[-1] - s[z0] - S, r, a), CHM); return [b] + out
# ================================================================ the china
plate("p1", .985, n=80, chip=True).done("plate")
m = Me(); m.rest(saucer("p1", .985, n=64), X()); m.rest(cup("c1", 56), X(1.2, -.6, 60, 0, 0, .55)); m.done("teacup")
m = Me(); r = random.Random(85)
for i, (k, last) in enumerate(zip(("p1", "p1", "p2", "p1", "p2", "p1", "p1"), (0,) * 6 + (1,))): m.rest(plate(k, 1.03 * r.uniform(.992, 1.008), n=56, cut=0 if last else .66, chip=bool(last)), X(r.gauss(0, 1.5), r.gauss(0, 1.5), 400, 0, 0, r.random() * tau), tuple(np.array((1, r.uniform(.97, 1), r.uniform(.92, 1))) * r.uniform(.93, 1)))
for i in range(6): m.rest(plate("p3", .76 * r.uniform(.99, 1.01), n=48, cut=0 if i == 5 else .66), X(236 + r.gauss(0, 1.6), 10 + r.gauss(0, 1.6), 400, 0, 0, r.random() * tau), tuple(np.array((1, r.uniform(.97, 1), r.uniform(.92, 1))) * r.uniform(.93, 1)))
for i in range(4): m.rest(bowl("b3", .985 * r.uniform(.99, 1.01), n=44, cut=0 if i == 3 else .45), X(-222 + r.gauss(0, 1.5), 10 + r.gauss(0, 1.5), 400, r.gauss(0, .008), r.gauss(0, .008), r.random() * tau), tuple(np.array((1, r.uniform(.97, 1), r.uniform(.92, 1))) * r.uniform(.93, 1)))
m.cull().done("plates_stack")
def crust(m, x, y, R0, seed):
    """a dried lump of dinner"""
    g = np.random.default_rng(seed + 40).random(6) * tau; h = 1.1 + R0 * .20; P, nn, _ = fil([(0, h), (R0 * .45, h * .9, 2), (R0 * .85, h * .45, 1), (R0, 0)], 2); o = Me(); lathe(o, P, nn, cols(14), lambda u, s, r_, a: WA.uv("crust", .5 + r_ / 22 * np.cos(a + g[0]), .5 + r_ / 22 * np.sin(a + g[0])), WAM, lambda Q, r_, a, zz, S: Q * np.stack([1 + .28 * np.sin(a * 2 + g[1]) + .16 * np.sin(a * 5 + g[2])] * 2 + [1 + .35 * np.sin(a * 3 + g[3] + r_ * .5) * (zz > .1)], 2), (1, 1, 1)); m.rest(o, X(x, y, 400, -.030, .030, 0))
m = Me(); z = lambda s=1.: X(r.gauss(0, 3), r.gauss(0, 3), 400, r.gauss(0, .010) * s, r.gauss(0, .010) * s, r.random() * tau)
for k, f, c, s in (("d1", 1.03, .6, 0), ("p1", 1.02, .6, 1), ("d3", 1.03, .5, 1.5), ("p2", 1.02, .3, 2.6), ("p1", 1.03, .3, 1.5)): m.rest(plate(k, f, n=56, cut=c), z(s))
m.rest(fork(), X(-30, 62, 400, 0, .05, 2.5)); m.rest(plate("d3", 1.02, n=64, chip=True), X(4, -3, 400, -.030, .030, 2.0)); [crust(m, 4 + cos(a) * d, -3 + sin(a) * d, q, i) for i, (a, d, q) in enumerate(((2.6, 34, 10), (3.0, 20, 7), (2.2, 47, 5), (3.6, 40, 6.5), (4.4, 30, 4), (1.2, 38, 5.5), (5.3, 44, 3.5), (.4, 22, 3), (3.3, 56, 3), (4.9, 14, 2.5), (1.9, 26, 3.5), (5.8, 52, 2.6)))]; m.rest(fork(), X(-8, 10, 400, .03, .02, -.5)); m.rest(bowl("bd", .92, n=56), X(203, 58, 400, 0, 0, .7)); m.rest(spoon(), X(196, 60, 400, 0, .40, .5))
m.rest(cup("c3"), X(182, -66, 400, 0, 0, 3.9), (1, .97, .92)); m.rest(saucer("p3", 1.), X(284, -56, 400)); m.rest(cup("c1"), X(285, -55, 400, .02, 0, 5.2)); m.rest(cup("c1"), X(330, 62, 400, pi / 2 + .185, 0, 1.1) @ X(0, 0, 0, 0, 0, 1.9), (.98, .95, .9)); m.cull().done("dishes_dirty")
m = Me()
for i in range(5): k = i % 5 in (0, 1, 3); x, y = -300 + i * 150 + r.gauss(0, 3), r.gauss(0, 3); m.rest(saucer("p1" if k else "p3", .975, n=56), X(x, y, 400, 0, 0, r.random() * 6)); i == 3 or m.rest(cup("c1" if k else "c3", 30), X(x + r.gauss(0, 1), y + r.gauss(0, 1), 400, 0, 0, r.random() * 6), tuple(np.array((1, r.uniform(.97, 1), r.uniform(.92, 1))) * r.uniform(.93, 1)))
m.rest(cup("c1", 30), X(158, 6, 400, pi, 0, .8)) ; m.cull().done("cups_row")
m = Me(); G = Ground(); r = random.Random(88); big = shatter("p1", 1., 3, (-34, 22)); B2 = shatter("p3", .78, 5, (30, 12), 7); C2 = cup_bits("c1", r)
for o, c, a in sorted(big, key=lambda q: -q[2]):       # the plate lies where it hit, its pieces flung apart
    x = lie(o, r, 1 if r.random() < .84 else -1); G.place(m, o, x, r, lambda r, s, c=c: (c[0] * (1.30 + s * .25) + r.gauss(0, 7 * s), c[1] * (1.30 + s * .25) + r.gauss(0, 7 * s)), 1.0, turn=r.gauss(0, .2), tries=140)
for o, c, a in sorted(B2, key=lambda q: -q[2]): G.place(m, o, lie(o, r), r, lambda r, s: (120 + r.gauss(0, 95 * s), -190 + r.gauss(0, 70 * s)), 1.0)
for i, o in enumerate(C2): G.place(m, o, lie(o, r, 1 if i == 0 else None), r, lambda r, s: ((235, 150)[0] + r.gauss(0, 50 * s), 150 + r.gauss(0, 50 * s)), .7)
for i in range(46): s = min(11, 1.6 + r.expovariate(.42)); o = crumb(r, s); a = r.random() * tau; G.place(m, o, X(0, 0, 0, pi * (r.random() < .3)), r, lambda r, q: (lambda d: (30 + cos(a) * d * 1.1, sin(a) * d))(abs(r.gauss(40, 165)) * q), 1.0)
m.done("crockery_smashed", .5, 40.)
# ================================================================ glass. The far wall's inside comes first in each surface, the outside last, so one shows through the other
GA, GG, GC, GQ = "glass_amber", "glass_bottle", "glass_clear", "glass_aqua"
def seams(n): return cols(n, [(pi / 2, .02), (3 * pi / 2, .02)])
FINE = [0]
def glass(m, cs, mat, n=28, form=None, seam=.22, words=None, seg=1):
    """cs: one line from the middle of the inside, up over the lip, down the outside to the middle of the base. form(a, r, z) -> x, y share"""
    n, seg = (max(44, n), 2) if FINE[0] else (n, seg); P, nn, at = fil(cs, seg); C = seams(n) if seam and not form else cols(n); o = int(P[:, 1].argmax()); H = P[o, 1]; k = P[:o, 1] < H - 22; q = np.argsort(P[o:, 1], kind="stable"); P[:o][k, 0] = np.where(P[:o][k, 0] > 12, np.maximum(P[:o][k, 0], np.interp(P[:o][k, 1], P[o:, 1][q], P[o:, 0][q]) - 1.3), P[:o][k, 0])
    if mat in (GA, GG): i = np.nonzero(P[:o, 1] < H - 16)[0][-1]; P, nn = P[i:].copy(), nn[i:]; P[0, 1] = H - 16; P[0, 0] = P[1, 0]; o -= i      # dark glass: the far wall adds nothing but murk
    def sm(Q, r, a, z, S):
        if form: x, y = form(a, r, z); Q = np.stack([x, y, z], 2)
        elif seam: w = sum(np.exp(-(((a - s + pi) % tau - pi) * r / .5) ** 2) for s in (pi / 2, 3 * pi / 2)); Q = Q * np.stack([1 + w * seam / np.maximum(r, 1) * (Q[..., 2] < H)] * 2 + [np.ones_like(r)], 2)
        return Q
    uv = lambda u, S, r, a: np.stack([u, S * .001], 2); lathe(m, P[:o + 1], nn[:o + 1], C, uv, mat, sm); words and words(); lathe(m, P[o:], nn[o:], C, uv, mat, sm); return m
def flat(hx, hy, z0, z1, p=6.):       # a flat bottle: the round neck runs out into a box with soft corners. r of the profile is the half width
    def f(a, r, z): k = 1 - ss(z0, z1, z); e = 2 / (2 + (p - 2) * k); t = r / hx; ry = r * (1 - k) + k * np.minimum(r, np.maximum(hy - (hx - r) * (r > hx * .75), r * hy / hx)); return np.sign(np.cos(a)) * np.abs(np.cos(a)) ** e * r, np.sign(np.sin(a)) * np.abs(np.sin(a)) ** e * ry
    return f
def eight(z0, z1, z2, z3):       # eight flat sides between two round ends
    def f(a, r, z): k = np.minimum(ss(z0, z1, z), 1 - ss(z2, z3, z)); q = (a + pi / 8) % (pi / 4) - pi / 8; e = (1 / np.cos(q)) * cos(pi / 8) * 1.03; e = np.minimum(e, 1.0); d = r * (1 - k + k * e); return d * np.cos(a), d * np.sin(a)
    return f
def paper(m, key, w, h, at, seed, tear=.25, lift=2.2, thick=.28, back=True, nx=0, ny=4):
    """a label stuck on: at(u, v) -> place and outward normal, u and v in mm from its middle. Torn at a corner, its edges coming away"""
    nx, ny = (36, 10) if FINE[0] else (max(8, int(w / 4.2)), ny); r = random.Random(seed); g = np.random.default_rng(seed); ph = g.random(8) * tau; u, v = np.meshgrid(np.linspace(-1, 1, nx + 1), np.linspace(-1, 1, ny + 1)); rag = lambda t, k: .5 * np.sin(t * 5 + ph[k]) + .3 * np.sin(t * 13 + ph[k + 1]) + (.2 if FINE[0] else 0) * np.sin(t * 31 + ph[k + 2]); sx, sy = r.choice((-1, 1)), r.choice((-1, 1)); cu_ = np.clip((u * sx - (1 - tear * 1.6)) / (tear * 1.6 + 1e-6), 0, 1) if tear else 0 * u; lim = 1 - cu_ ** .8 * tear * 3.0 * (1 + .25 * rag(u, 0)) - .012 * (1 + rag(u, 3))      # how far v may go on the torn side
    vv = np.where(v * sy > 0, v * lim, v * (1 - .010 * (1 + rag(u, 4)))); uu = u * (1 - .008 * (1 + rag(vv, 2))); e = np.maximum(0, np.abs(uu) - .80) / .20; q = np.where(uu > 0, r.random(), r.random()) * lift; off = thick + q * e ** 2 * (.4 + .6 * np.abs(vv)) + lift * .8 * cu_ * np.clip(v * sy - .6, 0, 1) * 1.5 + .12 * (1 + rag(vv * 1.7 + uu, 1)) * lift * .15
    p, n = at(uu * w / 2, vv * h / 2); Q = p + n * off[..., None]; i, j = np.mgrid[0:ny, 0:nx]; k = (i * (nx + 1) + j).ravel(); T = np.concatenate([np.stack([k, k + 1, k + nx + 2], 1), np.stack([k, k + nx + 2, k + nx + 1], 1)], 1).reshape(-1, 3); Q = Q.reshape(-1, 3); ns = smooth(Q, T); ns *= np.sign((ns * n.reshape(-1, 3)).sum(1, keepdims=True)); U = WA.uv(key, .5 + .5 * uu, .5 + .5 * vv); m.add(Q, ns, U, T, WAM)
    if back: m.add(Q - ns * .05, -ns, WA.uv("back", .5 + .48 * uu, .5 + .48 * vv), T, WAM)
def rnd(R0, z, a0=-pi / 2): return lambda u, v: (np.stack([R0 * np.cos(a0 + u / R0), R0 * np.sin(a0 + u / R0), z + v], -1), np.stack([np.cos(a0 + u / R0), np.sin(a0 + u / R0), 0 * u], -1))
def face(y, z, sg=-1): return lambda u, v: (np.stack([-sg * u, 0 * u + sg * y, z + v], -1), np.stack([0 * u, 0 * u + sg, 0 * u], -1))
def dregs(m, R0, z0, h, seed, tilt=.0, key="dreg", n=24, punt=0):
    """what dried in the bottom"""
    P, nn, _ = fil([(R0 * .40, z0 + punt), (R0 * .72, z0 + h * .7, 4), (R0 * .93, z0 + h, 1.5), (R0, z0 + h * 1.5), (R0, z0)] if punt else [(0, z0 + h * .7), (R0 * .6, z0 + h * .75, 4), (R0 * .93, z0 + h, 1.5), (R0, z0 + h * 1.5), (R0, z0)], 1); lathe(m, P, nn, cols(n), lambda u, s, r, a: WA.uv(key, .5 + s / (R0 + h * 2.2) * .48 * np.cos(a), .5 + s / (R0 + h * 2.2) * .48 * np.sin(a)), WAM, lambda Q, r, a, z, S: Q + np.stack([0 * r, 0 * r, h * .5 * np.sin(a * 2 + seed) * (r / R0) + tilt * Q[..., 0]], 2) * (z > z0 + .1)[..., None], (.62, .58, .50) if key == "white" else (1, 1, 1))
def run(m, at, L, w, seed):
    """a dried dribble down the outside"""
    n = 14; t = np.linspace(0, 1, n + 1); g = np.random.default_rng(seed).random(3) * tau; c = 1.4 * np.sin(t * 5 + g[0]); W = w * (.55 + .25 * np.sin(t * 9 + g[1]) + .5 * np.exp(-((t - .97) / .05) ** 2)) * np.minimum(1, (1.02 - t) * 14); u = np.stack([c - W, c - W * .5, c + W * .5, c + W], 1); v = np.tile(-t[:, None] * L, (1, 4)); p, q = at(u, v); Q = (p + q * np.array((.08, .7, .7, .08))[None, :, None]).reshape(-1, 3); i, j = np.mgrid[0:n, 0:3]; k = (i * 4 + j).ravel(); T = np.concatenate([np.stack([k, k + 1, k + 5], 1), np.stack([k, k + 5, k + 4], 1)], 1).reshape(-1, 3); ns = smooth(Q, T); ns *= np.sign((ns * q.reshape(-1, 3)).sum(1, keepdims=True)); m.add(Q, ns, WA.uv("crust", np.tile((.2, .4, .6, .8), n + 1), np.repeat(t * .8 + .1, 4)), T, WAM, (.75, .45, .40))
def emboss(m, s, font, size, at, mat, z=0., high=.8, sx=1., arc=None):
    """raised letters, bent onto the glass"""
    P, T = glyphs(s, font, .030, 0., 2 if font == "script" else 1); P = P.copy(); P[:, 0] *= size * sx; P[:, 1] *= size; h = (P[:, 2] - P[:, 2].min()) / max(np.ptp(P[:, 2]), 1e-6)
    if arc: a = P[:, 0] / arc; rr = arc + P[:, 1]; P[:, 0], P[:, 1] = rr * np.sin(a), rr * np.cos(a) - arc
    p, n = at(P[:, 0], P[:, 1] + z); Q = p + n * (h * high - .15)[:, None]; T = np.array(T); T = T[(h[T].max(1) > .02)]; m.add(Q, None, np.zeros((len(Q), 2)), T, mat)
def wine(lab, w, h, mat=GG, H=276., seed=0, tear=.3, dreg=9):
    m = Me(); f = H / 276; k = Me(); at = rnd(37.0, 88 * f); paper(m, lab, w, h, at, seed, tear); dreg and dregs(m, 35.0, 3, dreg, seed, punt=19); 
    return glass(m, [(0, 33), (7, 31, 6), (25, 12, 8), (33.8, 12, 5), (33.8, 176 * f, 24), (10.2, 205 * f, 20), (9.3, H - .5, .8), (10.4, H, .7), (13.2, H, 1.2), (13.2, H - 5, .6), (14.8, H - 5.6, 1.0), (14.8, H - 11, 1.2), (13.2, H - 12.4, .8), (14.2, 207 * f, 22), (37, 182 * f, 26), (37, 0, 6), (31, 0, 2), (24, 6, 8), (6, 28, 7), (0, 30)], mat)
def beer_b(seed, lab="beer", H=232., cap=False):
    m = Me(); paper(m, lab, 118, 66, rnd(31.0, 62), seed, .22, 1.6); dregs(m, 29.4, 2.5, 6, seed)
    if cap: P, nn, _ = fil([(0, H + 2), (11.5, H + 2, 2.5), (14.6, H - 5, .5), (13.8, H - 5)], 2); lathe(m, P, nn, cols(42), lambda u, s, r, a: WA.uv("bt", .5 + s / 24 * .5 * np.cos(a), .5 + s / 24 * .5 * np.sin(a)), WAM, lambda Q, r, a, z, S: Q * np.stack([1 + .045 * np.sin(a * 21) * ss(H + 1, H - 5, z)] * 2 + [np.ones_like(r)], 2))
    return glass(m, [(0, 9), (22, 7, 6), (28.2, 8, 5), (28.2, 128, 32), (10.4, 172, 60), (8.6, H - .5, .8), (9.6, H, .8), (12.6, H, 1.6), (13.3, H - 5, 1.0), (12.0, H - 7.5, .8), (13.6, H - 10, 1), (13.4, H - 17, 1.2), (11.9, H - 19, 1), (13.6, 172, 60), (31, 130, 34), (31, 0, 5), (25, 0, 2), (18, 3, 5), (0, 4)], GA)
def milk(seed):
    m = Me(); H = 238.; at = rnd(48.6, 66); dregs(m, 46.6, 3, 4, seed, key="white"); W = lambda: (emboss(m, "ASHBY FALLS", "copper", 11, at, GC, 20, arc=60), emboss(m, "DAIRY", "copper", 14, at, GC, 2), emboss(m, "ONE QUART", "sans", 7.5, at, GC, -22))
    glass(m, [(0, 6), (36, 4, 8), (47, 5, 6), (45, 118, 60), (21.5, 196, 60), (20.6, H - 8, 1), (24, H - 7.5, .8), (24, H - .5, .7), (25, H, .8), (27, H, 2), (27.2, H - 10, 2.5), (23.6, H - 14, 2), (24.8, 196, 60), (48.6, 118, 60), (48.6, 0, 7), (40, 0, 2), (32, 4, 6), (0, 6)], GC, 36, words=W); return m
def pop(seed):
    m = Me(); H = 198.; paper(m, "cola", 112, 52, rnd(29.6, 72), seed, .12, 1.2); dregs(m, 27.4, 2.5, 5, seed); return glass(m, [(0, 5), (18, 4, 5), (27.8, 4, 5), (26.6, 100, 30), (9.6, 150, 50), (8.6, H - .5, .7), (9.6, H, .7), (12.6, H, 1.6), (13.2, H - 5, 1), (11.8, H - 7, .8), (13.2, H - 10, 1), (13.0, H - 15, 1), (11.8, H - 17, 1), (13.0, 150, 50), (29.6, 102, 30), (29.2, 44, 6), (28.4, 40, 4), (29.4, 36, 4), (29.4, 0, 5), (23, 0, 2), (16, 3, 4), (0, 3.5)], GQ)
def flask(lab, seed, hx=29., hy=15.5, H=150., mat=GA, w=43., h=62., cap="ink", words=None):
    m = Me(); f = H / 150; F = flat(hx, hy, 98 * f, 122 * f); at = face(hy, 50 * f)
    if lab: paper(m, lab, w, h, at, seed, .18, 1.4)
    W = lambda: words and [emboss(m, s, "sans", q, face(hy - .1, 50 * f), mat, z, .7) for s, q, z in words]
    glass(m, [(0, 5), (hx - 9, 4, 3), (hx - 2.6, 5, 3), (hx - 2.6, 104 * f, 12), (8.4, 118 * f, 5), (8.4, H - 1, .6), (9.4, H, .6), (11.4, H, 1), (11.4, H - 11, 1), (10.6, H - 13, .8), (10.6, 121 * f, 5), (hx, 107 * f, 13), (hx, 0, 3.5), (hx - 6, 0, 2), (hx - 12, 1.6, 3), (0, 2)], mat, 40, F, words=W)
    if cap: screwcap(m, 13.0, 13, H - 11.5, cap)
    return m
def screwcap(m, R0, h, z, key="ink", top=None, n=40, side=None):
    P, nn, at = fil([(0, z + h), (R0, z + h, 1.4), (R0 + .5, z, .5), (R0 - 1.4, z), (R0 - 1.4, z + 3)], 2); k = at[1][1]; lathe(m, P[:k + 1], nn[:k + 1], cols(n), lambda u, s, r, a: WA.uv(top or key, .5 + r / R0 * .47 * np.cos(a), .5 + r / R0 * .47 * np.sin(a)), WAM); lathe(m, P[k:], nn[k:], cols(n), lambda u, s, r, a: WA.uv(side or key, u, np.clip(1 - s / h, 0, 1)), WAM, None if side else lambda Q, r, a, zz, S: Q * np.stack([1 + .014 * np.sin(a * n / 2 * .999)] * 2 + [np.ones_like(r)], 2)); return m
def sauce_b(seed):
    m = Me(); H = 215.; paper(m, "sauce", 100, 58, rnd(28.0, 74), seed, .25, 2.0); dregs(m, 26.0, 2.5, 11, seed); glass(m, [(0, 4), (18, 3.5, 4), (28, 3.5, 4), (25, 124, 20), (10, 160, 30), (9.4, H - .5, .7), (10.4, H, .7), (12.6, H, 1), (12.6, H - 14, .8), (14.6, H - 15, 1), (14.6, H - 18, 1), (13, H - 19.5, .8), (13.4, 160, 30), (29.5, 126, 20), (29.5, 0, 5), (22, 0, 2), (0, 3)], GC, 32, eight(20, 32, 112, 128)); screwcap(m, 14.4, 13, H - 12, "bs", "bt"); return m
FINE[0] = 1; m = Me(); paper_k = wine("claret", 164, 82, seed=2, tear=.34); m.join(paper_k, X(0, 0, 0, 0, 0, .25)); m.done("bottle"); FINE[0] = 0
def set_out(parts, W, D, gap, r):
    """stand things about without touching: [(part, radius)] -> places"""
    P = []
    for o, q in sorted(parts, key=lambda t: -t[1]):
        for _ in range(4000):
            p = (r.uniform(-W, W), r.uniform(-D, D))
            if all(hypot(p[0] - a, p[1] - b) > q + c + gap for a, b, c, _ in P): P.append((*p, q, o)); break
        else: print("  no room for one")
    return P
r = random.Random(82); m = Me()
for x, y, q, o in set_out([(wine("claret", 160, 80, seed=4, tear=.2), 38), (wine("whiskey", 160, 84, GG, 262, 5, .38, 5), 38), (beer_b(6), 32), (beer_b(7, cap=True), 32), (milk(8), 49), (pop(9), 30), (flask(None, 10, 31, 17, 172, GQ, words=(("DR. PELL'S", 9, 22), ("COUGH", 11, 2), ("SYRUP", 11, -14)), cap=None), 32), (sauce_b(11), 30), (flask("cough", 12, H=158), 30)], 205, 74, 3, r): m.join(o, X(x - 45, y, 0, 0, 0, r.gauss(0, .55)))
o = wine("whiskey", 160, 84, GA, 250, 15, .3, 0); m.rest(o, X(262, -52, 200, 0, pi / 2, -.10) @ X(0, 0, 0, 0, 0, 2.9)); m.cull().done("bottles_group")
# ---- preserving jars
def jar(R0=47.5, H=169., kind="peach", fill=.8, seed=0, mat=GQ, cap="zinc", words=True, tag=None, tilt=.05, leak=False):
    m = Me(); r = random.Random(seed); zs = H - 48; Ri = R0 - 1.5; nk = 36.5
    if kind:       # the preserve has shrunk from the lid and slumped
        L = 9 + (zs - 16) * fill; P, nn, at = fil([(0, L - 5), (Ri * .5, L - 3, 12), (Ri - 3, L, 3), (Ri - .5, L + 3.5, .8), (Ri - .5, 8, 6), (Ri - 9, 4), (0, 4)], 2); k = at[3][1]; g = np.random.default_rng(seed).random(6) * tau; C = cols(28)
        def lump(Q, rr, a, z, S): w = ss(L - 14, L, z); d = 2.6 * np.sin(a * 3 + g[0] + rr * .12) + 2.0 * np.sin(a * 5 + g[1] - rr * .2) + 1.6 * np.sin(a * 2 + g[2] + rr * .31); Q = Q.copy(); Q[..., 2] += w * (d * ss(Ri, Ri * .7, rr) + tilt * Q[..., 0]); return Q
        key = "s" + kind; lathe(m, P[:k], nn[:k], C, lambda u, s, q, a: WA.uv(key, .5 + q * np.cos(a) / 290, .52 + q * np.sin(a) / 125), WAM, lump); sb = np.linalg.norm(np.diff(P[k - 1:], axis=0), axis=1).sum() - (Ri - 9); P2 = np.concatenate([P[k - 1:k + 1], np.stack([np.full(3, Ri - .5), np.array((L - 8, L * .62, L * .36))], 1), P[k + 1:]]); lathe(m, P2, np.concatenate([nn[k - 1:k + 1], np.tile((1., 0), (3, 1)), nn[k + 1:]]), C, lambda u, s, q, a: WA.uv(key, u, np.clip((sb - s) / 122, 0, .99)), WAM, lump)
    else: dregs(m, Ri - .6, 4, 2.5, seed)
    zt = H - 5; zb = H - 28
    def thread(Q, rr, a, z, S): h = np.maximum.reduce([np.exp(-((z - (zb + 4 + 6.2 * (a / tau) + 6.2 * i)) / 1.2) ** 2) for i in (0, 1)]) * (rr > 33.5) * (z > zb + 2) * (z < zt - 1.5); return Q * np.stack([1 + h * 1.6 / np.maximum(rr, 1)] * 2 + [np.ones_like(rr)], 2)
    cs = [(0, 3.4), (Ri - 9, 3.4, 5), (Ri, 8, 6), (Ri, zs, 24), (32.5, zs + 19, 5), (32.5, zt - .7, .8), (33.3, zt, .7), (35.2, zt, 1.2)] + ([(35.2, q) for q in np.linspace(zt - 2, zb + 2, 18)] if cap is None else []) + [(35.2, zb + 1, .6), (39.2, zb, 1.3), (39.2, zb - 4, 1.3), (36.6, zb - 5.4, 1), (R0, zs + 1, 22), (R0, 0, 6.5), (R0 - 9, 0, 2), (R0 - 16, 3, 5), (0, 4)]
    P, nn, at = fil(cs, 1); o = int(P[:, 1].argmax()); uv = lambda u, S, q, a: np.stack([u, S * .001], 2); lathe(m, P[:o + 1], nn[:o + 1], seams(32), uv, mat)
    if words: at = rnd(R0, zs * .56); emboss(m, "Keepwell", "script", 25, at, mat, 4, .9); emboss(m, "PERFECT", "sans", 7.5, at, mat, -7); emboss(m, "MASON", "sans", 11, at, mat, -21)
    lathe(m, P[o:], nn[o:], seams(32), uv, mat, thread if cap is None else None)
    if tag: paper(m, tag, 58, 30, rnd(R0, zs * .55, pi / 2 if words else -pi / 2), seed, .15, 2.5)
    if cap in ("zinc", "brass"):
        t, s1 = ("zt", "zs") if cap == "zinc" else ("bt", "bs"); T = H; rib = [(37.0, T - 5.5, .8), (36.4, T - 7, .8), (37.0, T - 8.5, .8), (36.4, T - 10, .8), (37.0, T - 11.5, .8)] if cap == "zinc" else [(36.8, T - 8)]; P, nn, at = fil([(0, T - .6), (30, T - .6, 1), (31, T, .8), (35.2, T, 2.0)] + rib + [(37.0, T - 21, .6), (37.8, T - 22.5, .5), (37.6, T - 23.6, .3), (36.0, T - 23.4), (36.0, T - 16)], 1); k = at[3][1]; g = np.random.default_rng(seed + 5).random(3) * tau
        def ding(Q, q, a, z, S): Q = Q.copy(); Q[..., 2] -= 1.1 * np.exp(-((((a - g[0] + pi) % tau) - pi) / .35) ** 2) * ss(20, 36, q) * (z > T - 8); d = .5 * np.sin(a * 2 + g[1]) * (q > 30); Q[..., 0] *= 1 + d / 60; Q[..., 1] *= 1 - d / 60; return Q
        lathe(m, P[:k + 1], nn[:k + 1], cols(36), lambda u, s, q, a: WA.uv(t, .5 + s / 40 * .5 * np.cos(a), .5 + s / 40 * .5 * np.sin(a)), WAM, ding); lathe(m, P[k:], nn[k:], cols(36), lambda u, s, q, a: WA.uv(s1, u, np.clip(1 - s / 25, 0, 1)), WAM, ding)
    if cap == "bail":       # glass lid on a rubber ring, held by a wire
        P, nn, _ = fil([(0, zt + 1), (30, zt + 1, 1), (36, zt + 1.6, 1), (36, zt, .3), (30, zt - .2)], 2); lathe(m, P, nn, cols(40), lambda u, s, q, a: WA.uv("dreg", .3 + .3 * u, .5), WAM, None, (3.2, 1.6, 1.1)); glass(m, [(0, zt + 2), (34, zt + 2, .5), (36.6, zt + 2, 1), (36.6, zt + 5.5, 1.5), (28, zt + 7.5, 3), (13, zt + 9, 2), (10, zt + 12, 2), (0, zt + 12)][::-1], mat, 40, None, 0); z = zb - 2
        tube(m, [(40.3 * cos(a), 40.3 * sin(a), z) for a in np.linspace(0, tau, 33)], 1.1, 1.1, wu("wire"), WAM, (0, 0, 1), 6, False); tube(m, spline([(0, -41, z), (0, -43.5, zt - 6), (0, -38, zt + 6), (0, -20, zt + 12), (0, 0, zt + 13.4), (0, 20, zt + 12), (0, 38, zt + 6), (0, 43.5, zt - 6), (0, 41, z)], 3), 1.2, 1.2, wu("wire"), WAM, (1, 0, 0), 6); tube(m, spline([(0, -43, z + 1), (14, -45, z - 9), (30, -36, z - 14), (40, -18, z - 16), (43, 0, z - 17), (40, 18, z - 16), (30, 36, z - 14), (14, 45, z - 9), (0, 43, z + 1)], 3), 1.1, 1.1, wu("wire"), WAM, (0, 0, 1), 6)
    if leak: run(m, rnd(R0 + .1, zs - 4, -1.15), 92, 2.3, seed); run(m, rnd(R0 + .1, zs - 8, -.85), 60, 1.5, seed + 1)
    return m
m = Me(); r = random.Random(83); x = -408.
for R0, H, kind, fill, seed, mat, cap, words, tag, leak in ((47.5, 169, "peach", .86, 1, GQ, "zinc", True, None, False), (40, 131, "beans", .80, 2, GC, "zinc", False, "jWax beans", False), (47.5, 168, "tomato", .70, 3, GC, "brass", False, "jTomatoes", True), (47.5, 166, None, 0, 4, GQ, None, True, None, False), (40, 129, "beet", .84, 5, GC, "brass", False, None, False), (47.5, 160, "peach", .62, 6, GC, "bail", False, "jPeaches", False), (47.5, 169, "beans", .90, 7, GQ, "zinc", False, None, False)): x += R0; m.join(jar(R0, H, kind, fill, seed, mat, cap, words, tag, r.gauss(0, .07), leak), X(x, r.gauss(0, 7), 0, 0, 0, r.gauss(0, .3))); x += R0 + r.uniform(5, 13)
m.cull().done("jars_row")
# ---- the medicine shelf
def tablet(m, x, s=1., tint=(1, 1, 1)): P, nn, _ = fil([(0, 3.2), (3.2, 2.9, 2), (4.4, 2.1, .6), (4.4, 1.0, .6), (3.2, .2, 2), (0, 0)], 1); o = Me(); lathe(o, P * s, nn, cols(9), lambda u, q, r, a: WA.uv("pill", .5 + r / 4.6 / s * .5 * np.cos(a), .5 + r / 4.6 / s * .5 * np.sin(a)), WAM, None, tint); m.join(o, x); return o
def vial(seed, lab, R0=15., H=66., pills=8, cap=True):
    m = Me(); r = random.Random(seed); [(lambda a, d: tablet(m, X(cos(a) * d, sin(a) * d, 2.6 + i * 1.5, max(-.5, min(.5, r.gauss(0, .3))), max(-.5, min(.5, r.gauss(0, .3))), 0)))(i * 2.4, (R0 - 6.6) * (.9 if i % 3 else .2)) for i in range(pills + 4)]
    paper(m, lab, 60 * R0 / 15, 40 * H / 66, rnd(R0, H * .47), seed, .1, .9); glass(m, [(0, 2), (R0 - 1.4, 2, 1.5), (R0 - 1.4, H - .4, .4), (R0 - .2, H, .4), (R0, H, .4), (R0, H - 6, .5), (R0 + 1.2, H - 7, .5), (R0 + 1.2, H - 8.5, .5), (R0, H - 9.5, .5), (R0, 0, 1.5), (0, 0)], GA, 32, None, 0); cap and screwcap(m, R0 + 2, 14, H - 6.5, "white", "ct", 40, "cs"); return m
def round_b(seed, R0, H, lab, mat, capk, wl, hl, col=None):
    """a squat round bottle; col: painted patch for glass so dark it shows nothing through"""
    m = Me(); cs = [(0, 3), (R0 - 3, 3, 2), (R0 - 2, H * .70, 7), (R0 * .60, H * .82, 3), (R0 * .60, H - .4, .4), (R0 * .62, H, .4), (R0 * .72, H, .8), (R0 * .72, H * .84, 2), (R0, H * .72, 7), (R0, 0, 3), (R0 - 5, 0, 1.5), (0, 1.5)]
    if col: P, nn, _ = fil(cs, 2); lathe(m, P, nn, cols(40), lambda u, s, r, a: WA.uv(col, np.abs(u * 2 - 1), np.clip(s / 160, 0, 1)), WAM)
    else: dregs(m, R0 - 1.7, 2, 4, seed, 0, "white"); glass(m, cs, mat, 36)
    if lab: paper(m, lab, wl, hl, rnd(R0, H * .36), seed, .2, 1.2)
    capk and screwcap(m, R0 * .72 + 2, H * .17, H * .85, capk, "bt" if capk == "bs" else None); return m
def tin_flat():
    m = Me(); F = flat(23, 16.5, 1e3, 2e3, 9.); P, nn, at = fil([(0, 9.6), (21.4, 9.6, 1), (23.2, 8.6, .8), (23.2, 4.6, .3), (22.4, 4.4, .3), (22.4, 0, 1), (0, 0)], 2); lathe(m, P, nn, cols(48), lambda u, s, r, a: WA.uv("asp", .5 + np.sign(np.cos(a)) * np.abs(np.cos(a)) ** .222 * r / 23.6 * .47, .5 + np.sign(np.sin(a)) * np.abs(np.sin(a)) ** .222 * r / 23.6 * .47), WAM, lambda Q, r, a, z, S: np.stack([*F(a, r, z), z], 2)); return m
def squeezed():       # a tube, rolled up from its end
    m = Me(); n = 28; L = 100.; u, v = np.meshgrid(np.linspace(0, 1, n + 1), np.linspace(0, 1, 13)); A = u * tau; w = 13.5 + 6.5 * (1 - v); t = 10.5 * v ** .8 + .6 + 1.5 * np.sin(v * 13) * (1 - v) * np.cos(A * 2) + 1.2 * np.sin(v * 9 + 1) * (v < .9); Q = np.stack([-L / 2 + v * L, np.cos(A) * w, 11.5 * v + 3 * (1 - v) + np.sin(A) * t + 9 * np.exp(-(v / .10) ** 2)], 2); i, j = np.mgrid[0:12, 0:n]; k = (i * (n + 1) + j).ravel(); T = np.concatenate([np.stack([k, k + 1, k + n + 2], 1), np.stack([k, k + n + 2, k + n + 1], 1)], 1).reshape(-1, 3); q = Q.reshape(-1, 3); ns = smooth(q, T); ns *= np.sign((ns * np.stack([0 * A, np.cos(A), np.sin(A)], 2).reshape(-1, 3)).sum(1, keepdims=True)); m.add(q, ns, WA.uv("tube", v, np.abs(((u * 2 + .5) % 2) - 1)), T, WAM); o = Me(); P, nn, _ = fil([(0, 14), (6, 14, 1), (7, 3, .5), (6, 3, .5), (5, 1), (13.4, -3, 1), (13.6, -6)], 2); lathe(o, P, nn, cols(24), lambda u_, s, r, a: WA.uv("white", u_ * .8, np.clip(s / 40, 0, 1)), WAM); m.join(o, X(L / 2 + 1, 0, 11.5, 0, pi / 2, 0)); return m
def tumbler(seed):
    m = Me(); dregs(m, 24.6, 3, 1.6, seed, 0, "white"); return glass(m, [(0, 3.4), (23, 3.4, 4), (30.8, 88.4, .7), (32.0, 88.4, .7), (26.2, 0, 2.5), (20, 0, 1), (0, 1.5)], GC, 40, None, 0)
def spool():
    m = Me(); P, nn, _ = fil([(14, 25), (24, 25, .5), (24, 24, .5), (21, 23.4), (21, 1.6), (24, 1, .5), (24, 0, .5), (14, 0)], 2); lathe(m, P, nn, cols(36), lambda u, s, r, a: WA.uv("white", np.abs(u * 2 - 1), np.clip(s / 50, 0, 1)), WAM, None, (.92, .80, .66)); P, nn, _ = fil([(14, 0), (14, 25)], 1); lathe(m, P, nn, cols(20), lambda u, s, r, a: WA.uv("ink", u, s / 26), WAM); return m
m = Me(); r = random.Random(81); L = [(vial(1, "rx1"), -128, 34, .2), (vial(2, "rx2", 13.5, 58, 5), -88, -4, -.5), (flask("cough", 3, H=140, w=42, h=58), 158, 2, -.25), (round_b(4, 25, 74, "rub", None, "bs", 88, 36, "cobalt"), 20, 46, 0), (round_b(5, 19, 82, "rx2", GA, "ink", 50, 30), 74, 22, .3), (tumbler(6), -162, -36, 0), (round_b(7, 27, 112, None, None, "bs", 0, 0, "cobalt"), -34, 38, 0), (tin_flat(), 24, -44, .5), (spool(), 116, 48, 0), (flask(None, 9, 22, 12.5, 118, GC, words=(("TINCTURE", 6, 14), ("IODINE", 8, 0)), cap="ink"), 206, 22, .3)]
[m.rest(o, X(x, y, 300, 0, 0, a)) for o, x, y, a in L]; o = vial(8, "rx1", 14, 62, 0, False); m.rest(o, X(52, -104, 200, 0, pi / 2, .16) @ X(0, 0, 0, 0, 0, 2.7)); c = Me(); screwcap(c, 16, 14, 0, "white", "ct", 40, "cs"); m.rest(c, X(168, -62, 200, pi, 0, 0)); m.rest(squeezed(), X(-62, -78, 200, 0, 0, .25 + pi))
for i in range(13): a = .16 + r.gauss(0, .30); d = 58 + abs(r.gauss(0, 24)); q = Me(); tablet(q, X()); m.rest(q, X(52 + cos(a) * d, -104 + sin(a) * d, 200, 0, 0, r.random() * 6))
m.cull().done("medicine")
# ---- food tins
def tin(i, end=0, dents=(), lying=False, swell=0., opened=False, R0=40., H=111., n=36):
    m = Me(); wall = "t%d" % i if i < 8 else "tb%d" % (i - 8); e = "e%d" % end; b = [(R0, q) for q in np.linspace(H - 12, 12, 9)] if dents else []; r = random.Random(i * 9 + end)
    top = [(0, H - 3.2 + swell), (R0 - 14, H - 3.2 + swell * .6, 9), (R0 - 3.0, H - 3.6, .8)] if not opened else [(0, 5), (R0 - 6, 5, 4), (R0 - 1.2, 9, 3), (R0 - 1.2, H - 4, .5), (R0 - 2.4, H - 3.4, .3)]
    cs = top + [(R0 - 2.4, H, .5), (R0 + 1.2, H, .6), (R0 + 1.2, H - 3.2, .4), (R0, H - 4, .4)] + b + [(R0, 4, .4), (R0 + 1.2, 3.2, .4), (R0 + 1.2, 0, .6), (R0 - 2.4, 0, .5)] + ([(R0 - 3, 3.6, .8), (0, 3.2)] if lying else [(R0 - 4, 1)]); P, nn, at = fil(cs, 1); a0 = at[len(top) + 2][0] + 1; a1 = at[len(top) + 4 + len(b)][1]
    def dent(Q, r_, a, z, S):
        Q = Q.copy()
        for x, zz, w, d in dents: k = np.exp(-(((a - x + pi) % tau - pi) * R0 / w) ** 2 - ((z - zz) / (w * .8)) ** 2) * d; k = k * (1 + .35 * np.cos(((a - x + pi) % tau - pi) * R0 / w * 3)); q = 1 - k * (r_ > R0 - 3) / np.maximum(r_, 1); Q[..., 0] *= q; Q[..., 1] *= q
        return Q
    D = dent if dents else None; C = cols(n); ed = lambda s, r_, a: WA.uv(e, .5 + np.clip(r_ / (R0 + 1.4), 0, 1) * .5 * np.cos(a), .5 + np.clip(r_ / (R0 + 1.4), 0, 1) * .5 * np.sin(a)); lathe(m, P[:a0 + 1], nn[:a0 + 1], C, lambda u, s, r_, a: ed(s, r_, a) if not opened else np.where((s < at[4][1] * 0 + H + 30)[..., None], WA.uv("dreg", .5 + np.clip(r_ / R0, 0, 1) * .48 * np.cos(a), .5 + np.clip(r_ / R0, 0, 1) * .48 * np.sin(a)), ed(s, r_, a)), WAM, D)
    lathe(m, P[a0:a1 + 1], nn[a0:a1 + 1], C, lambda u, s, r_, a: WA.uv(wall, u, np.clip(1 - s / (H - 8), 0, 1)), WAM, D); lathe(m, P[a1:], nn[a1:], C, lambda u, s, r_, a: ed(s, r_, a), WAM, D)
    if opened:       # the lid was cut round and bent back
        k = 40; a = np.linspace(.35, tau - .35, k + 1); q = R0 - 4 + np.array([r.uniform(-.9, .5) for _ in a]); q[0] = q[-1] = R0 - 4; x = q * np.cos(a); y = q * np.sin(a); hx = x[0]; th = 1.25; d = np.maximum(0, hx - x); Z = H - 3 + d * sin(th) + 2.5 * np.sin(d / 14); Q = np.stack([hx - d * cos(th), y, Z], 1); c = np.array([(hx - hx * cos(th), 0, H - 3 + hx * sin(th))]); Q = np.concatenate([c, Q]); T = [(0, i_, i_ + 1) for i_ in range(1, k + 1)] + [(0, k + 1, 1)]; no = np.array((sin(th), 0, cos(th))); U = WA.uv(e, .5 + .46 * np.concatenate([[0], x / R0]), .5 + .46 * np.concatenate([[0], y / R0])); m.add(Q, np.tile(no, (k + 2, 1)), U, T, WAM); m.add(Q - no * .4, np.tile(-no, (k + 2, 1)), U, T, WAM, (.7, .65, .6))
    return m
r = random.Random(84); m = Me(); G = Ground(6.); K = [(1, 1, 0, ((1.6, 60, 22, 6.),)), (2, 0, 0, ()), (3, 2, 0, ((-1.2, 40, 18, 5.),)), (9, 2, 0, ((-1.5, 70, 26, 8.), (.4, 30, 15, 4.))), (0, 0, 0, ()), (5, 1, 0, ()), (6, 2, 0, ((-2., 55, 20, 5.),))]
for i, e, _, d in K:
    S = r.uniform(.93, 1.0); o = tin(i, e, d, True, R0=40 * S if i % 3 else 36, H=111 * S if i % 3 else 101); f = r.random() * tau; G.place(m, o, X(0, 0, 0, pi / 2) @ X(0, 0, 0, 0, 0, r.gauss(-.0, .8) + (pi / 2 if i % 2 else -pi / 2)), r, lambda r, s: (-150 + r.gauss(0, 250 * s), 40 + r.gauss(0, 190 * s)), 1.0)
for i, e, sw, op in ((4, 0, 0, False), (7, 1, 4., False), (8, 2, 0, True), (6, 1, 0, False)): G.place(m, tin(i, e, (), False, sw, op, 40 if i != 4 else 34, 111 if i != 4 else 101), X(), r, lambda r, s: (-140 + r.gauss(0, 180 * s), 40 + r.gauss(0, 140 * s)), 1.0)
m.done("tins_spill")
r = random.Random(86); m = Me(); x = -414.; row = []
for i in range(9):
    if i == 5: x += 78; continue
    S = r.choice((1., 1., .9)); R0 = 40 * S; x += R0 + 1.4; k = (0, 3, 1, 4, 6, 0, 2, 7, 5)[i]; H = 111. if S == 1 else 101.; m.rest(tin(k, r.choice((0, 0, 1, 2)), (), False, 3. if i == 7 else 0, False, R0, H), X(x, r.gauss(0, 6), 400, 0, 0, -pi / 2 - (.25 if r.random() < .5 else .75) * tau + r.gauss(0, .35))); row.append((x, H)); x += R0 + r.uniform(2, 8)
for a, k in ((0, 5), (3, 2), (6, 1)): m.rest(tin(k, 1, (), False, 0, False, 37, 98), X((row[a][0] + row[a + 1][0]) / 2 if row[a][1] == row[a + 1][1] else row[a][0] + 4, 4, 500, 0, 0, -pi / 2 - .25 * tau + r.gauss(0, .3)))
m.done("tins_row")
# ---- the enamel basin
BS = basin_sheet(); BS.material(); m = Me(); P, nn, at = fil([(0, 14.0), (116, 14.0, 58), (196, 106, 26), (214, 117.4, 6), (217, 120.0, 2.2), (221.6, 119.6, 2.4), (222, 114.4, 2.4), (217.6, 113.6, 2), (214, 115.2, 5), (197.2, 104.6, 26), (118, 12.8, 58), (113, 12.0, 3), (110, 0, 1.4), (104, 0, 1.4), (102, 11, 3), (0, 11.6)], 3); k = at[5][1]; s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]); print("basin wall", round(s[k]), round(s[-1] - s[k])); C = cols(96); g = np.random.default_rng(3).random(3) * tau
sag = lambda Q, r, a, z, S: Q + np.stack([0 * r, 0 * r, (.9 * np.sin(a * 2 + g[0]) + .5 * np.sin(a * 3 + g[1])) * ss(150, 222, r)], 2)
lathe(m, P[:k + 1], nn[:k + 1], C, lambda u, S, r, a: BS.uv("in", .5 + np.clip(S / BA, 0, 1) * .5 * np.cos(a), .5 + np.clip(S / BA, 0, 1) * .5 * np.sin(a)), "own_basin", sag); lathe(m, P[k:], nn[k:], C, lambda u, S, r, a: BS.uv("out", .5 + np.clip((s[-1] - s[k] - S) / (s[-1] - s[k]), 0, 1) * .5 * np.cos(a), .5 + np.clip((s[-1] - s[k] - S) / (s[-1] - s[k]), 0, 1) * .5 * np.sin(a)), "own_basin", sag); m.done("enamel_basin")
# ---- coal: blocks split along their beds, with shell-shaped bites
CS = coal_sheet(); CS.material()
def lump(sx, sy, sz, seed, bites=2, parts=6):
    """several blocks grown into one another along the same beds: flat glassy breaks with ledges and notches between them"""
    r = random.Random(seed); me = bpy.data.meshes.new("c"); o = bpy.data.objects.new("c", me); bpy.context.collection.objects.link(o); kill = [o]
    def block(sx, sy, sz, cuts):
        bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
        def cut(n, d): n = V(n).normalized(); g = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=n * d, plane_no=n, clear_outer=True); e = [q for q in g["geom_cut"] if isinstance(q, bmesh.types.BMEdge)]; e and bmesh.ops.edgenet_fill(bm, edges=e)
        for i in range(cuts): a = r.random() * tau; t = r.choice((r.gauss(0, .2), r.uniform(-1.1, 1.1))); n = V((cos(a) * cos(t), sin(a) * cos(t), sin(t))); sup = abs(n.x) * sx / 2 + abs(n.y) * sy / 2 + abs(n.z) * sz / 2; cut(n, sup * r.uniform(.60, .82))
        for s in (-1, 1): cut((r.gauss(0, .10), r.gauss(0, .10), s), sz * r.uniform(.40, .46))
        a0 = r.random() * tau
        for i in range(3): a = a0 + i * 2.1 + r.gauss(0, .3); t = r.uniform(.55, .95); n = (cos(a) * cos(t), sin(a) * cos(t), sin(t)); cut(n, (abs(n[0]) * sx / 2 + abs(n[1]) * sy / 2 + abs(n[2]) * sz / 2) * r.uniform(.54, .68))      # the top is broken too, no table left on it
        bmesh.ops.triangulate(bm, faces=bm.faces[:]); q = bpy.data.meshes.new("b"); bm.to_mesh(q); bm.free(); return q
    o.data = block(sx * .84, sy * .84, sz * .80, 10)
    for i in range(parts):
        k = r.uniform(.42, .66); w = bpy.data.objects.new("b", block(sx * k * 1.05, sy * k * 1.05, sz * k * r.uniform(.6, 1.), 7)); a = i * 2.4 + r.random(); w.location = (cos(a) * sx * .5 * (1 - k) * .95, sin(a) * sy * .5 * (1 - k) * .95, r.uniform(-.5, .5) * sz * (1 - k)); w.rotation_euler = (r.gauss(0, .05), r.gauss(0, .05), r.uniform(-.5, .5)); bpy.context.collection.objects.link(w); kill.append(w); z = o.modifiers.new("x", "BOOLEAN"); z.operation = "UNION"; z.object = w; z.solver = "EXACT"
    for i in range(bites):       # a bite: the piece minus a big ball that only just reaches in
        a = r.random() * tau; t = r.uniform(-.5, .9); d = V((cos(a) * cos(t), sin(a) * cos(t), sin(t))); R1 = max(sx, sy) * r.uniform(.30, .55); sup = min(sx / 2 / max(abs(d.x), .01), sy / 2 / max(abs(d.y), .01), sz / 2 / max(abs(d.z), .01)) * .80; b2 = bmesh.new(); bmesh.ops.create_icosphere(b2, subdivisions=2, radius=R1); q = bpy.data.meshes.new("b"); b2.to_mesh(q); b2.free(); w = bpy.data.objects.new("b", q); w.location = d * (sup + R1 - min(sx, sy, sz) * r.uniform(.05, .12)); bpy.context.collection.objects.link(w); kill.append(w); z = o.modifiers.new("x", "BOOLEAN"); z.operation = "DIFFERENCE"; z.object = w; z.solver = "EXACT"
    bv = o.modifiers.new("v", "BEVEL"); bv.width = .010 * max(sx, sy, sz); bv.segments = 1; bv.limit_method = "ANGLE"; bv.angle_limit = .5; bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); e = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); e.calc_loop_triangles(); Pv = np.array([v.co for v in e.vertices], float); T = np.array([t.vertices for t in e.loop_triangles]); [bpy.data.objects.remove(x) for x in kill]
    # every corner keeps its own normal where the break is sharp, shares it where the face curves
    fn = np.cross(Pv[T[:, 1]] - Pv[T[:, 0]], Pv[T[:, 2]] - Pv[T[:, 0]]); ar = np.linalg.norm(fn, axis=1); keep = ar > 1e-6; T, fn, ar = T[keep], fn[keep], ar[keep]; un = fn / ar[:, None]; by = {}
    for i, t in enumerate(T): [by.setdefault(v, []).append(i) for v in t]
    Q = Pv[T].reshape(-1, 3); N1 = np.zeros_like(Q)
    for i, t in enumerate(T):
        for j, v in enumerate(t): f = [q for q in by[v] if un[q] @ un[i] > .86]; n = fn[f].sum(0); N1[i * 3 + j] = n / (np.linalg.norm(n) + 1e-12)
    U = np.zeros((len(Q), 2)); w = 104.; f = lambda x, o: np.clip(.5 + x / w + o, .004, .996); ou, ov, oz = [r.uniform(-1, 1) * max(0, .5 - np.abs(Q[:, k]).max() / w) for k in range(3)]      # each face is mapped flat, once across the patch: nothing folds or repeats
    for i in range(len(T)):
        q = Q[i * 3:i * 3 + 3]; n = un[i]; a = V((-n[1], n[0], 0)); a = np.array(a.normalized() if a.length > .01 else (1, 0, 0)); U[i * 3:i * 3 + 3] = CS.uv("bed", f(q[:, 0], ou), f(q[:, 1], ov)) if abs(n[2]) > .72 else CS.uv("band", f(q @ a, ou), f(q[:, 2] / max(.6, math.sqrt(1 - n[2] ** 2)), oz))
    return Me().add(Q, N1, U, np.arange(len(Q)).reshape(-1, 3), "own_coal")
m = Me(); r = random.Random(291); G = Ground(2.); m0 = lump(86, 74, 84, 1, 3, 9); G.place(m, m0, lie(m0, r, 1), r, lambda r, s: (4, 0), 0.)
for i, (a, b, c, k) in enumerate(((34, 27, 24, 2), (28, 25, 19, 2), (24, 17, 15, 1), (18, 15, 12, 1), (14, 11, 9, 1), (12, 10, 8, 0), (9, 8, 6, 0), (8, 6, 5, 0))): o = lump(a, b, c, 20 + i, min(k, 1), (3, 2, 2, 1, 0, 0, 0, 0)[i]); G.place(m, o, lie(o, r), r, lambda r, s: (lambda t: (cos(t) * 36 * s, sin(t) * 35 * s))(r.random() * tau), 1.0)
for q in m.q: q[0][:, 2] -= 37.
m.done("coal", .5, 30.)
def export():
    bpy.ops.object.select_all(action="SELECT"); bpy.ops.export_scene.gltf(filepath=str(R / "game/assets/kit/china.glb"), export_format="GLB", export_materials="EXPORT", export_yup=True, export_animations=False, export_image_format="AUTO", export_vertex_color="ACTIVE", export_all_vertex_colors=False, export_tangents=False); print("done %.0fs" % (time.time() - T0))
export()
