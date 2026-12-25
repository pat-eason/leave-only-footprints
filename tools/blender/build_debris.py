"""What falls off a house and what is left lying about: plaster in heaps, slabs and chips, broken lath and boards, hanging ceiling, dead wires, curling wallpaper, coal, a child's blocks and tin engine, a gravestone.
Plaster pieces are dropped with real physics, then the small stuff is photographed from above into one skin, so a heap is thousands of bits for a few thousand triangles. Millimetres until the very end. -> game/assets/kit/debris.glb
blender -b --factory-startup -P tools/blender/build_debris.py            (LOOK=<folder> also writes the painted sheets there; DEB_CACHE=<folder> keeps the dropped heaps between runs, delete a file there to drop it again)"""
import bpy, bmesh, math, os, pickle, random, pathlib, tempfile, time
import numpy as np
import OpenImageIO as oiio
from mathutils import Vector as V, Matrix as M, Euler, geometry, noise
from mathutils.bvhtree import BVHTree
from math import pi, tau, sin, cos, hypot, atan2, ceil, floor
R = pathlib.Path(__file__).resolve().parents[2]; bpy.ops.wm.read_factory_settings(use_empty=True); T0 = time.time(); LOOK = os.environ.get("LOOK", ""); CACHE = os.environ.get("DEB_CACHE", ""); f4 = np.float32; TX = R / "game/assets/textures"
def ss(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def log(*a): print("%4.0fs" % (time.time() - T0), *a, flush=True)
# ================================================================ painting
def N(h, w, s, o=4, seed=0, wrap=False, g=.5, st=1.):
    """noise, mean 0, spread 1; s = size of the biggest blobs in pixels, o octaves below it, st stretches them along x. Made from its spectrum, so it has no grid and always joins up"""
    W = w if wrap else w + int(min(w, s * st)); H = h + int(min(h, s)); rng = np.random.default_rng(seed + 7919); F = np.fft.rfft2(rng.standard_normal((H, W))); f = np.hypot(np.fft.rfftfreq(W)[None] * st, np.fft.fftfreq(H)[:, None]) + 1e-9; A = np.zeros_like(f)
    for i in range(o):
        if s / 2 ** i < 1.6: break
        A += g ** i * np.exp(-(np.log(f * s * 1.6 / 2 ** i) / .55) ** 2) / f
    a = np.fft.irfft2(F * A, (H, W))[:h, :w]; return ((a - a.mean()) / (a.std() + 1e-9)).astype(f4)
def cells(h, w, s, seed=0, jit=.9):
    """distance to the nearest seed and to the border between two cells, and which cell (0..1)"""
    rng = np.random.default_rng(seed + 31); J = rng.random((int(ceil(h / s)) + 5, int(ceil(w / s)) + 5, 3)).astype(f4); y, x = np.mgrid[0:h, 0:w].astype(f4); y /= s; x /= s; iy = y.astype(int); ix = x.astype(int); F1 = np.full((h, w), 9, f4); F2 = F1.copy(); I = F1.copy()
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1): q = J[iy + dy + 1, ix + dx + 1]; d = np.hypot(ix + dx + .5 + (q[..., 0] - .5) * jit - x, iy + dy + .5 + (q[..., 1] - .5) * jit - y); n = d < F1; F2 = np.where(n, F1, np.minimum(F2, d)); I = np.where(n, q[..., 2], I); F1 = np.where(n, d, F1)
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
    Y, X_ = np.mgrid[c:d, a:b].astype(f4); X_ -= x; Y -= y; u = X_ * cos(rot) + Y * sin(rot); w = Y * cos(rot) - X_ * sin(rot); e = np.hypot(u / r, w / ry); m[c:d, a:b] = np.maximum(m[c:d, a:b], np.clip((1 - e) * min(r, ry) + .5, 0, 1) * v)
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
SU = "/System/Library/Fonts/Supplemental/"; FONT = {"times": SU + "Times New Roman Bold.ttf", "roman": SU + "Times New Roman.ttf", "slab": SU + "Rockwell.ttc", "italic": SU + "Times New Roman Italic.ttf"}; _gl = {}      # only read as shapes for carved and printed letters
def text(m, s, font, size, x, y, fit=None, sx=1., arc=None, v=1.):
    """centred on x, standing on y; fit = widest it may get; arc = radius it is bent up over"""
    if (s, font) not in _gl:
        cu = bpy.data.curves.new("t", "FONT"); cu.body = s; cu.resolution_u = 4
        if os.path.exists(FONT[font]): cu.font = bpy.data.fonts.load(FONT[font], check_existing=True)
        o = bpy.data.objects.new("t", cu); bpy.context.collection.objects.link(o); me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); me.calc_loop_triangles(); P = np.array([q.co for q in me.vertices], f4).reshape(-1, 3); T = [tuple(t.vertices) for t in me.loop_triangles]; bpy.data.objects.remove(o); P[:, 0] -= (P[:, 0].min() + P[:, 0].max()) / 2; _gl[(s, font)] = (P, T)
    P, T = _gl[(s, font)]; w = float(np.ptp(P[:, 0])) * size * sx; sx = sx * fit / w if fit and w > fit else sx; p = P[:, :2] * (size * sx, size)
    if arc: a = p[:, 0] / arc; rr = arc + p[:, 1]; p = np.stack([rr * np.sin(a), rr * np.cos(a) - arc], 1)
    tris(m, p + (x, y), T, v)
_ph = {}
def photo(n, k="diff"):
    """a scan the game already ships, as numbers"""
    if (n, k) not in _ph: im = bpy.data.images.load(str(TX / n / (k + ".jpg"))); w, h = im.size; a = np.empty(w * h * 4, f4); im.colorspace_settings.name = "Non-Color"; im.pixels.foreach_get(a); bpy.data.images.remove(im); _ph[(n, k)] = a.reshape(h, w, 4)[..., :3]
    return _ph[(n, k)]
def take(a, h, w, y0, x0, z=1., rot=False):
    """a piece of a scan, z = scan pixels per ours, rot turns it a quarter"""
    a = np.swapaxes(a, 0, 1) if rot else a; a = blur(a, z * .42) if z > 1.3 else a; y = ((np.arange(h) * z + y0).astype(int)) % a.shape[0]; x = ((np.arange(w) * z + x0).astype(int)) % a.shape[1]; return a[y][:, x]
def grain(n, h, w, y0, x0, z=1., rot=False, k=30, amt=1.):
    """the fine light and dark of a scan with its broad colour taken out, around 1"""
    a = take(photo(n), h, w, y0, x0, z, rot); l = a.mean(2); return np.clip((a / np.maximum(blur(a, k), .02)) ** amt, .25, 2.2), np.clip((l / np.maximum(blur(l, k), .02)) ** amt, .25, 2.2)
def relief(n, h, w, y0, x0, z=1., rot=False, k=30): a = take(photo(n, "disp"), h, w, y0, x0, z, rot).mean(2); a = a - blur(a, k); return a / (a.std() + 1e-6)
class Rg:
    """one painted patch, pp pixels to the millimetre: colour (sRGB), height in mm, roughness, metal, occlusion, cover"""
    def __init__(s, wm, hm, pp, col, ro=.5, me=0., seed=0): s.w, s.h, s.k, s.mm = int(round(wm * pp)), int(round(hm * pp)), 1 / pp, (wm, hm); w, h = s.w, s.h; s.c = np.ones((h, w, 3), f4) * np.array(col, f4); s.z = np.zeros((h, w), f4); s.r = np.full((h, w), ro, f4); s.m = np.full((h, w), me, f4); s.a = np.ones((h, w), f4); s.l = np.ones((h, w), f4); s.n = None
    def mask(s): return np.zeros((s.h, s.w), f4)
    def xy(s): Y, X_ = np.mgrid[0:s.h, 0:s.w].astype(f4); return (X_ + .5) * s.k, (Y + .5) * s.k
    def N(s, mm, o=4, seed=0, **k): return N(s.h, s.w, mm / s.k, o, seed, **k)
    def put(s, col, a, ro=None, me=None, z=None):
        a = np.clip(a, 0, 1); s.c += (np.asarray(col, f4) - s.c) * a[..., None]
        if ro is not None: s.r += (ro - s.r) * a
        if me is not None: s.m += (me - s.m) * a
        if z is not None: s.z += z * a
    def mul(s, col, a): s.c *= 1 - (1 - np.array(col, f4)) * np.clip(a, 0, 1)[..., None]
    def cavity(s, k=.7, mm=3., deep=1.5): d = blur(s.z, mm / s.k) - s.z; s.a *= 1 - np.clip(d / deep, 0, 1) * k; return np.clip(d / deep, 0, 1)
class Atlas:
    """packs patches in shelves and turns heights into normals"""
    def __init__(s, name, w, h, alpha=False): s.n, s.w, s.h, s.q, s.at, s.al = name, w, h, {}, {}, alpha
    def add(s, k, r): s.q[k] = r; return r
    def place(s, pad):
        """where each patch goes: fits them one by one into what is left, in different orders until all are in"""
        q = {k: (r.w + 2 * pad, r.h + 2 * pad) for k, r in s.q.items()}; rnd = random.Random(1); orders = [lambda t: -max(t[1]), lambda t: -t[1][0] * t[1][1], lambda t: -t[1][1], lambda t: -t[1][0]] + [lambda t: -t[1][0] * t[1][1] * rnd.uniform(.5, 1.6)] * 1500
        for o in orders:
            fr = [(0, 0, s.w, s.h)]; at = {}
            for k, (W, H) in sorted(q.items(), key=o):
                f = min((f for f in fr if f[2] >= W and f[3] >= H), key=lambda f: (min(f[2] - W, f[3] - H), f[1]), default=None)
                if not f: break
                x0, y0 = at[k] = f[:2]; nf = []
                for a, b, w, h in fr: nf += [(a, b, w, h)] if x0 >= a + w or x0 + W <= a or y0 >= b + h or y0 + H <= b else [t for t in ((a, b, x0 - a, h), (x0 + W, b, a + w - x0 - W, h), (a, b, w, y0 - b), (a, y0 + H, w, b + h - y0 - H)) if t[2] > 8 and t[3] > 8]
                fr = [t for i, t in enumerate(nf) if not any(j != i and o_[0] <= t[0] and o_[1] <= t[1] and o_[0] + o_[2] >= t[0] + t[2] and o_[1] + o_[3] >= t[1] + t[3] and (o_ != t or j < i) for j, o_ in enumerate(nf))]
            if len(at) == len(q): return at
        raise SystemExit("%s is full: %.2f of the sheet" % (s.n, sum(a * b for a, b in q.values()) / s.w / s.h))
    def pack(s, pad=6):
        c = np.full((s.h, s.w, 4), .5, f4); c[..., 3] = 0 if s.al else 1; n = np.ones((s.h, s.w, 3), f4) * np.array((.5, .5, 1), f4); o = np.ones((s.h, s.w, 3), f4); s.mm = {}; y = 0; spot = s.place(pad)
        for k, r in s.q.items():
            W, H = r.w + 2 * pad, r.h + 2 * pad; x0, y0 = spot[k]; y = max(y, y0 + H); s.at[k] = (x0 + pad, y0 + pad, r.w, r.h); s.mm[k] = r.mm; gy, gx = np.gradient(r.z); nn = np.stack([-gx / r.k, -gy / r.k, np.ones_like(gx)], 2); nn /= np.linalg.norm(nn, axis=2, keepdims=True); nn = nn if r.n is None else r.n; P = lambda a: np.pad(a, [(pad, pad), (pad, pad)] + [(0, 0)] * (a.ndim - 2), "edge"); q = np.s_[y0:y0 + H, x0:x0 + W]
            c[q] = P(np.clip(np.concatenate([r.c, r.l[..., None]], 2), 0, 1)); n[q] = P(nn * .5 + .5); o[q] = P(np.clip(np.stack([r.a, r.r, r.m], 2), 0, 1))
        if s.al:       # what is see-through carries the colour next to it, or the edges go grey when seen from far off
            a = c[..., 3:]; f = c[..., :3] * a; w = a.copy()
            for q in (2, 6, 18): f2, w2 = blur(f, q), blur(w, q); g = a < .02; f = np.where(g, f2, f); w = np.where(g, w2, w)
            c[..., :3] = np.where(a > .02, c[..., :3], np.where(w > 1e-4, f / np.maximum(w, 1e-4), .5))
        log("%s: %d of %d rows" % (s.n, y, s.h)); s.im = (c, n, o); s.q = {}; return s
    def uv(s, k, x, y):
        """from millimetres on the patch"""
        X0, Y0, w, h = s.at[k]; W, H = s.mm[k]; x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float)); return np.stack([(X0 + np.clip(x / W, .002, .998) * w) / s.w, (Y0 + np.clip(y / H, .004, .996) * h) / s.h], -1)
    def material(s, names):
        """names: material -> cut-out or not"""
        d = LOOK or tempfile.mkdtemp(); I = []
        for a, k, ext in zip(s.im, ("alb", "nor", "orm"), ("png" if s.al else "jpg", "png", "png")):
            im = bpy.data.images.new("%s_%s" % (s.n, k), s.w, s.h, alpha=a.shape[2] == 4 and s.al); im.colorspace_settings.name = "sRGB" if k == "alb" else "Non-Color"; im.alpha_mode = "CHANNEL_PACKED" if s.al and k == "alb" else im.alpha_mode; im.pixels.foreach_set((a if a.shape[2] == 4 else np.concatenate([a, np.ones((s.h, s.w, 1), f4)], 2)).ravel()); im.file_format = "JPEG" if ext == "jpg" else "PNG"; im.filepath_raw = "%s/%s_%s.%s" % (d, s.n, k, ext); im.save(quality=93)
            j = bpy.data.images.load(im.filepath_raw); j.name = "%s_%s" % (s.n, k) + "_t"; j.colorspace_settings.name = im.colorspace_settings.name; I.append(j)
        for name, blend in names.items():
            ma = bpy.data.materials.new(name); ma.use_nodes = True; nt = ma.node_tree; ma.use_backface_culling = True; b = nt.nodes["Principled BSDF"]; T = []
            for j in I: t = nt.nodes.new("ShaderNodeTexImage"); t.image = j; T.append(t)
            nt.links.new(T[0].outputs[0], b.inputs["Base Color"]); nm = nt.nodes.new("ShaderNodeNormalMap"); nt.links.new(T[1].outputs[0], nm.inputs["Color"]); nt.links.new(nm.outputs[0], b.inputs["Normal"]); sp = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(T[2].outputs[0], sp.inputs[0]); nt.links.new(sp.outputs[1], b.inputs["Roughness"]); nt.links.new(sp.outputs[2], b.inputs["Metallic"])
            if blend: nt.links.new(T[0].outputs[1], b.inputs["Alpha"]); ma.surface_render_method = "BLENDED"
            gt = bpy.data.node_groups.get("glTF Material Output") or bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree"); "Occlusion" in [i.name for i in gt.interface.items_tree] or gt.interface.new_socket("Occlusion", in_out="INPUT", socket_type="NodeSocketFloat"); g = nt.nodes.new("ShaderNodeGroup"); g.node_tree = gt; nt.links.new(sp.outputs[0], g.inputs["Occlusion"])
        s.im = None
# ---------------------------------------------------------------- the sheets
HAIR = (.605, .565, .490); LIME = (.70, .675, .605); PP = 1.68
def wallprint(R0, kind, ground, a, b, x0=0., y0=0., wear=.8):
    """the same print the room's wall carries, 530 mm to the repeat"""
    im = bpy.data.images.load(str(R / ("game/assets/generated/paper_%s.png" % kind))); w, h = im.size; q = np.empty(w * h * 4, f4); im.colorspace_settings.name = "Non-Color"; im.pixels.foreach_get(q); q = q.reshape(h, w, 4); X_, Y = R0.xy(); k = blur(q[..., :3], .8)[(((Y + y0) / 530 * h).astype(int)) % h, (((X_ + x0) / 530 * w).astype(int)) % w]; c = R0.c; g = np.array(ground, f4); l = g @ np.array((.3, .55, .15), f4); wr = wear * (.75 + .25 * R0.N(60, 3, 5)[..., None])
    A = np.array(a, f4) * (.35 + l); B = np.array(b, f4) * (.35 + l); m = lambda q_: q_ * .72 + .28 * (q_ @ np.array((.3, .55, .15), f4)); t = np.ones_like(c) * g; t2 = t + (m(A) - t) * k[..., :1] * .85; t2 = t2 + (m(B) - t2) * k[..., 1:2] * .9; t2 *= 1 - k[..., 2:3] * .45; R0.c = t + (t2 - t) * np.clip(wr, 0, 1)
def cracks(r, mm, seed, w=.9): e = cells(r.h, r.w, mm / r.k, seed)[1]; Y, X_ = np.mgrid[0:r.h, 0:r.w]; a = 5 / r.k; return np.clip(1.25 - e[np.clip(Y + a * r.N(30, 4, seed + 1), 0, r.h - 1).astype(int), np.clip(X_ + a * r.N(30, 4, seed + 2), 0, r.w - 1).astype(int)] / w, 0, 1)
def deb_sheet():
    A = Atlas("debris", 2048, 2048); rnd = random.Random(3)
    def finish(kind, wm, seed):       # the white coat, trowelled hard, under old distemper or paper
        r = Rg(wm, 340, PP, (.735, .708, .640), .72); h, w = r.h, r.w; gc, gl = grain("white_plaster_rough_01", h, w, 100 + 700 * seed, 60, 1., k=24, amt=.38); n1 = r.N(130, 5, seed, g=.55); n2 = r.N(14, 3, seed + 1); tr = r.N(26, 3, seed + 2, st=7.)
        r.c *= gl[..., None]; r.c *= (1 + .035 * n1 + .02 * n2)[..., None]; r.z = .10 * tr + .05 * n2 + .13 * relief("white_plaster_rough_01", h, w, 100 + 700 * seed, 60, k=20)
        if kind == "paper":
            wallprint(r, "foliage", (.60, .475, .435), (.4, .19, .16), (.72, .55, .32), 40, 90, .75); r.c *= (gl ** .4)[..., None]; r.r[:] = .85; e = ss(.55, .62, r.N(120, 5, seed + 5, g=.6) * .5 + .28); r.put((.70, .665, .585), e, .8, z=-.35); rim = np.clip(blur(e, 1.6) * 4 * (1 - e), 0, 1); r.put((.66, .60, .49), rim * .7)
        ck = cracks(r, 105, seed + 9) * ss(-.7, .6, n1); r.put((.33, .29, .23), ck * .7, z=-.45)
        st = ss(.75, 1.7, n1); ring = np.exp(-((n1 - .75) / .05) ** 2) * ss(-.5, .8, r.N(70, 3, seed + 12)); r.mul((.84, .73, .55), st * .45 + ring * .6); r.mul((.70, .64, .55), ss(.2, 2.4, r.N(50, 5, seed + 4)) * .55)
        sc = r.mask(); [seg(sc, *(p := (rnd.random() * w, rnd.random() * h)), p[0] + rnd.gauss(0, 60), p[1] + rnd.gauss(0, 60), .5) for _ in range(26)]; r.put((.50, .46, .39), sc * .5, z=-.15); pit = np.clip(r.N(5, 2, seed + 6) - 2.2, 0, 1); r.put((.52, .47, .39), pit, z=-.6); r.cavity(.6, 2, .8); return r
    A.add("fin", finish("lime", 450, 1)); A.add("pap", finish("paper", 270, 2))
    def coat(r, seed, sand=1.):       # lime, sand and cattle hair
        h, w = r.h, r.w; gc, gl = grain("rough_plaster_broken", h, w, 300 * seed, 1500, 1., k=18, amt=.7); s1 = r.N(3.2, 3, seed + 20); s2 = r.N(1.6, 2, seed + 21); b = r.N(60, 4, seed + 22); r.c *= gl[..., None]; r.c *= (1 + .05 * b + .045 * s1 + .05 * s2)[..., None]; r.z += (.15 * s1 + .10 * s2) * sand + .22 * r.N(12, 3, seed + 23)
        g = np.clip(s2 - 2.0, 0, 1); r.put((.42, .37, .30), g * .8); r.put((.74, .72, .66), np.clip(-s2 - 2.1, 0, 1) * .8); hr = r.mask(); q = random.Random(seed)
        for _ in range(int(h * w / 2600)):
            x, y, a = q.random() * w, q.random() * h, q.random() * tau; P = [(x, y)]
            for i in range(9): a += q.gauss(0, .35); x += cos(a) * 4.5; y += sin(a) * 4.5; P.append((x, y))
            line(hr, P, .55, .4, q.uniform(.5, 1))
        r.put((.20, .145, .09), hr * .62, z=.25)
    def back():       # flat channels the lath left, with its grain printed in them, and the broken keys between
        r = Rg(450, 340, PP, HAIR, .95); X_, Y = r.xy(); coat(r, 2, .5); v = (Y / 44) % 1; row = np.floor(Y / 44); wob = .035 * N(r.h, r.w, 60, 3, 77, st=6.); key = ss(.105, .075, np.abs(((Y / 44 + .5 + wob) % 1) - .5)); g = grain("rough_wood", r.h, r.w, 500, 200, 1., True, 14, .8)[1]; ch = 1 - key; r.c *= (1 + (g - 1) * .55 * ch)[..., None]; r.put((.52, .455, .36), ch * .35 * ss(-.5, 1.5, N(r.h, r.w, 90, 3, 78, st=4.)))
        kn = r.N(11, 3, 79); r.z += key * (5.5 + 1.6 * kn) + (g - 1) * .8 * ch; r.put((.665, .63, .555), key * .55); lip = ss(.16, .11, np.abs(((Y / 44 + .5 + wob) % 1) - .5)) * ch; r.put((.40, .36, .29), lip * .45); r.cavity(.75, 4, 3.); return r
    A.add("back", back())
    def section(seed):       # the broken edge: 19 mm of brown stuff, 3 of white
        r = Rg(520, 26, PP, HAIR, .95); X_, Y = r.xy(); coat(r, seed, 1.4); t = Y / 26 + .02 * r.N(9, 3, seed + 60); fin = ss(.835, .865, t); r.put((.745, .725, .665), fin, .8); r.z += .55 * r.N(9, 3, seed + 61) + fin * .5; lay = np.exp(-((t - .44) / .03) ** 2); r.mul((.72, .70, .66), lay * .6); r.mul((.80, .77, .72), ss(.8, .0, t) * .5); r.cavity(.8, 2.5, 1.2); return r
    A.add("sec0", section(5)); A.add("sec1", section(6)); r = A.add("coat", Rg(290, 200, PP, HAIR, .95)); coat(r, 8, 1.5); r.z += .9 * r.N(18, 4, 90); r.cavity(.8, 3, 1.5)
    def lathe_(seed, front):       # sawn lath, 36 mm wide with a little spare
        r = Rg(1210, 36, PP, (.47, .385, .285), .9); X_, Y = r.xy(); h, w = r.h, r.w; gc, gl = grain("rough_wood", h, w, 140 * seed + 30, 260 * seed, 1., True, 22, 1.05); b = N(h, w, 160, 3, seed + 100, st=5.); r.c *= gl[..., None]; r.c *= (1 + .10 * b)[..., None]; gy = ss(-.4, 1.5, N(h, w, 120, 4, seed + 101, st=4.)); r.put((.43, .41, .375), .22 + gy * .5)
        ph = (X_ + Y * (.55 if seed % 2 else -.5) + 9 * np.sin(Y / 30 + seed)) / 3.1; kf = (.5 + .5 * np.sin(ph * tau + .8 * N(h, w, 40, 2, seed + 102))) ** 3 * ss(-1.0, .6, N(h, w, 130, 2, seed + 103, st=2.)); r.c *= (1 - .15 * kf)[..., None]; r.z = .16 * relief("rough_wood", h, w, 140 * seed + 30, 260 * seed, 1., True, 16) - .22 * kf
        if front:       # lime where the plaster gripped it, thickest along both edges
            e = np.minimum(Y, 36 - Y); lm = np.maximum(ss(8.5, 5.5, e + 2.4 * N(h, w, 34, 4, seed + 104, st=2.)), ss(1.1, 1.6, N(h, w, 60, 5, seed + 105, st=2.2))); r.put((.66, .635, .575), lm * (.46 + .16 * N(h, w, 9, 3, seed + 106)), z=.35)
        else: r.put((.30, .235, .165), ss(-.2, 1.8, N(h, w, 140, 3, seed + 107, st=3.)) * .45); e = np.minimum(Y, 36 - Y); r.put((.64, .615, .56), ss(3.4, 1.8, e + 1.6 * N(h, w, 30, 3, seed + 108, st=2.)) * .6, z=.3)
        q = random.Random(seed); rs = r.mask(); hd = r.mask()
        for x in range(3): cx = (60 + 406 * x + q.gauss(0, 8)) * PP; [(dot(rs, cx + q.gauss(0, 5), y * PP, 7, 1, 4.5), dot(hd, cx + q.gauss(0, 3), y * PP, 3.2)) for y in (11 + q.gauss(0, 1.5), 25 + q.gauss(0, 1.5))]
        r.put((.115, .085, .065), blur(rs, 4) * .75); r.put((.17, .09, .05), hd, .8, z=.7); r.cavity(.5, 1.5, .5); return r
    for i in range(3): A.add("lf%d" % i, lathe_(i + 1, True)); A.add("lb%d" % i, lathe_(i + 5, False))
    pp = 1.26
    def plank(top):
        r = Rg(1600, 136, pp, (.505, .405, .295), .88); X_, Y = r.xy(); h, w = r.h, r.w; s = 700 if top else 1250; gc, gl = grain("rough_wood", h, w, s, 90, 1., True, 34, 1.0); b = N(h, w, 200, 4, 130 + top, st=4.); r.c *= gl[..., None]; r.c *= (1 + .07 * b)[..., None]; r.put((.40, .375, .335), ss(-.3, 1.6, N(h, w, 170, 4, 134 + top, st=3.)) * .5); z = relief("rough_wood", h, w, s, 90, 1., True, 24); r.z = .32 * z
        if top:      # shellac and dirt gone nearly black, worn through down the middle
            wr = ss(.15, 1.1, N(h, w, 120, 5, 140, st=4.) * .6 + .8 * np.exp(-((Y - 70) / 34) ** 2) - .25 + .30 * (gl - 1) * 3); r.put((.235, .150, .090), (1 - wr) * .88, .55); r.c *= (1 + .10 * (gl - 1))[..., None]; r.z -= .10 * wr
        else:
            for x in range(4): cx = 118 + x * 406; r.put((.60, .505, .385), ss(26, 22, np.abs(X_ - cx) + 2 * r.N(20, 3, 150 + x)) * .65)
        q = random.Random(9 + top); rs = r.mask(); hd = r.mask()
        for x in range(4): cx = (118 + 406 * x) * pp; [(dot(rs, cx + q.gauss(0, 3), y * pp, 11, 1, 8), dot(hd, cx + q.gauss(0, 3), y * pp, 3.4)) for y in (30 + q.gauss(0, 5), 106 + q.gauss(0, 5))]
        r.put((.085, .070, .060), blur(rs, 5) * .8); r.put((.15, .085, .05), hd, .75, z=-.8); r.cavity(.65, 2.5, .9); return r
    A.add("ptop", plank(1)); A.add("pbot", plank(0))
    r = A.add("fresh", Rg(130, 60, 3., (.60, .435, .275), .9)); gc, gl = grain("rough_wood", r.h, r.w, 900, 400, .8, True, 14, 1.3); fb = N(r.h, r.w, 7, 3, 160, st=14.); r.c *= gl[..., None]; r.c *= (1 + .13 * fb)[..., None]; r.put((.44, .375, .29), ss(-.6, 1.6, r.N(40, 3, 161)) * .55); r.z = .30 * fb; r.cavity(.6, 1, .5)      # where it tore: pale, stringy, greying since
    r = A.add("braid", Rg(120, 19, 4., (.105, .092, .078), .92)); X_, Y = r.xy(); u, v = (X_ / 1.6 + Y / 1.6), (X_ / 1.6 - Y / 1.6); th = .5 + .5 * np.where((np.floor(u) + np.floor(v)) % 2 > 0, np.abs(np.sin(u * pi)), np.abs(np.sin(v * pi))); r.z = .22 * th; r.c *= (.72 + .5 * th)[..., None]; r.c *= (1 + .13 * r.N(9, 3, 170))[..., None]; r.put((.33, .30, .25), ss(.7, 2., r.N(24, 4, 171)) * .7); r.cavity(.6, .5, .15)
    for k, c, ro, me, a in (("porc", (.80, .78, .72), .22, 0., .02), ("copper", (.36, .215, .13), .5, .85, .12), ("rust", (.185, .105, .065), .85, .25, .22), ("rubber", (.16, .13, .11), .8, 0., .1)): r = A.add(k, Rg(20, 20, 4., c, ro, me)); n = r.N(7, 3, 180); r.c *= (1 + a * n)[..., None]; r.r += .06 * n; r.z = .04 * n * (k == "rust") * 3; k == "porc" and r.put((.34, .29, .22), ss(.6, 2., r.N(9, 3, 181)) * .7, .6)
    r = A.add("paint", Rg(230, 130, PP, (.625, .635, .555), .5)); d, e, i = cells(r.h, r.w, 11, 190); w = r.N(3, 2, 191); g = np.clip(1.4 - e + .5 * w, 0, 1); r.c *= (1 + .07 * (i - .5) + .03 * w)[..., None]; r.z = .22 * np.clip(e / 3, 0, 1); r.put((.40, .36, .28), g * .7); r.mul((.82, .74, .58), ss(.3, 2, r.N(50, 4, 192)) * .7); r.cavity(.5, 1.5, .3)      # oil paint gone to scales
    return A.pack()
# ================================================================ shapes, in mm
def X(x=0, y=0, z=0, rx=0, ry=0, rz=0): return np.array(M.Translation((x, y, z)) @ Euler((rx, ry, rz)).to_matrix().to_4x4())
def smooth(P, T):
    _, inv = np.unique(np.round(P, 3), axis=0, return_inverse=True); inv = inv.ravel(); c = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]); n = np.zeros((inv.max() + 1, 3)); [np.add.at(n, inv[T[:, i]], c) for i in range(3)]; n = n[inv]; return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
class Me:
    """pieces of one object: points, normals, uv, tint, triangles by material"""
    def __init__(s): s.q = []
    def add(s, P, Nn, U, T, mat, tint=(1, 1, 1)):
        P = np.asarray(P, float).reshape(-1, 3); T = np.asarray(T, int).reshape(-1, 3); U = np.asarray(U, float).reshape(-1, 2); c = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]); T = T[np.linalg.norm(c, axis=1) > 1e-5]
        if not len(T): return s
        if Nn is None: Nn = smooth(P, T)
        s.q.append([P, np.asarray(Nn, float).reshape(-1, 3), U, T, mat, np.tile(np.array(tint, float), (len(P), 1))]); return s
    def join(s, o, x=None, tint=None):
        x = np.eye(4) if x is None else x; [s.q.append([P @ x[:3, :3].T + x[:3, 3], n @ x[:3, :3].T, U, T.copy(), m, c.copy() if tint is None else c * tint]) for P, n, U, T, m, c in o.q]; return s
    def move(s, f):
        """bend it; normals are worked out again"""
        for q in s.q: q[0] = f(q[0]); q[1] = smooth(q[0], q[3])
        return s
    def P(s): return np.concatenate([q[0] for q in s.q])
    def n(s): return sum(len(q[3]) for q in s.q)
    def tree(s, skip=()):
        P = []; T = []; k = 0
        for q in s.q:
            if q[4] in skip: continue
            P.append(q[0]); T.append(q[3] + k); k += len(q[0])
        return BVHTree.FromPolygons(np.concatenate(P).tolist(), np.concatenate(T).tolist()) if P else None
    def cull(s, reach=400., n=40, up=-.05, skip=("own_powder",), keep=()):
        """drops what no eye can ever reach: undersides, the insides of a heap. up = how far below the level an eye may be"""
        t = s.tree(); rng = np.random.default_rng(7); D = rng.standard_normal((900, 3)); D /= np.linalg.norm(D, axis=1, keepdims=True); a = b = 0
        for q in s.q:
            P, T = q[0], q[3]; a += len(T)
            if q[4] in skip or q[4] in keep: b += len(T); continue
            c = P[T]; N1 = np.cross(c[:, 1] - c[:, 0], c[:, 2] - c[:, 0]); N1 /= np.linalg.norm(N1, axis=1, keepdims=True) + 1e-12; ok = np.zeros(len(T), bool)
            for i in range(len(T)):
                for w in ((1 / 3, 1 / 3, 1 / 3), (.8, .1, .1), (.1, .8, .1), (.1, .1, .8)):
                    o = V(w @ c[i] + N1[i] * .15)
                    for d in D[(i * 13) % 850:(i * 13) % 850 + n]:
                        d = d if d @ N1[i] > 0 else -d
                        if d[2] < up: continue
                        if t.ray_cast(o, V(d), reach)[0] is None: ok[i] = True; break
                    if ok[i]: break
            q[3] = T[ok]; b += ok.sum()
        s.q = [q for q in s.q if len(q[3])]; log("  seen: %d of %d" % (b, a)); return s
    def done(s, name, dirt=.62, reach=55., floor=None, at=(0, 0, 0)):
        """what little light gets into the gaps goes into the vertex colour. floor = height of what it stands on, None for nothing"""
        t = s.tree(); rng = np.random.default_rng(1); D = rng.standard_normal((400, 3)); D /= np.linalg.norm(D, axis=1, keepdims=True); mats = []
        for P, n, U, T, m, c in s.q:
            if dirt <= 0: break
            us = np.unique(T); k_ = .5 if m == "own_powder" else 1.
            for i in us:
                p = P[i] + n[i] * .4; o = 0.; k = 0
                for d in D[(i * 7) % 380:(i * 7) % 380 + 18]:
                    d = d + n[i] * 1.02; L = math.sqrt(d @ d)
                    if L < .05: continue
                    d = d / L; h = t.ray_cast(V(p), V(d), reach); e = h[3] if h[0] else reach
                    if floor is not None and d[2] < -1e-3: e = min(e, max(0., (p[2] - floor) / -d[2]))
                    o += (1 - min(1, e / reach)) ** 1.5; k += 1
                c[i] *= 1 - k_ * dirt * min(1, 1.25 * o / max(k, 1))
        for q in s.q:
            if q[4] not in mats: mats.append(q[4])
        q = sorted(s.q, key=lambda q: mats.index(q[4])); me = bpy.data.meshes.new(name); P = (np.concatenate([a[0] for a in q]) + np.array(at)) * .001; nn = np.concatenate([a[1] for a in q]); nn /= np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-9); U = np.concatenate([a[2] for a in q]); C = np.concatenate([a[5] for a in q]); T = []; mi = []; k = 0
        for a in q: T.append(a[3] + k); k += len(a[0]); mi += [mats.index(a[4])] * len(a[3])
        T = np.concatenate(T); used = np.zeros(len(P), bool); used[T.ravel()] = True; ix = np.cumsum(used) - 1; P, nn, U, C, T = P[used], nn[used], U[used], C[used], ix[T]
        me.vertices.add(len(P)); me.vertices.foreach_set("co", P.ravel().astype(f4)); me.loops.add(T.size); me.loops.foreach_set("vertex_index", T.ravel().astype(np.int32)); me.polygons.add(len(T)); me.polygons.foreach_set("loop_start", np.arange(0, T.size, 3, dtype=np.int32)); me.polygons.foreach_set("material_index", np.array(mi, np.int32)); me.polygons.foreach_set("use_smooth", np.ones(len(T), bool))
        [me.materials.append(bpy.data.materials.get(m) or bpy.data.materials.new(m)) for m in mats]; uv = me.uv_layers.new(name="UVMap"); uv.data.foreach_set("uv", U[T.ravel()].ravel().astype(f4)); me.update(calc_edges=True); me.normals_split_custom_set_from_vertices(nn.tolist()); ca = me.color_attributes.new("Color", "FLOAT_COLOR", "POINT"); ca.data.foreach_set("color", np.concatenate([C, np.ones((len(C), 1))], 1).ravel().astype(f4)); me.color_attributes.active_color = ca
        o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o); lo, hi = P.min(0), P.max(0); log("%-16s %6d tris  x %.3f..%.3f  y %.3f..%.3f  z %.3f..%.3f" % (name, len(T), lo[0], hi[0], lo[1], hi[1], lo[2], hi[2]), {k_: sum(len(a[3]) for a in q if a[4] == k_) for k_ in mats}); return o
def orient(P, T, out):
    """faces turned so they look away from a point (or along a direction given as a 1-tuple)"""
    c = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]); d = np.array(out[0]) if len(out) == 1 else P[T].mean(1) - np.array(out); f = (c * d).sum(1) < 0; T = T.copy(); T[f] = T[f][:, ::-1]; return T
def grid(nu, nv, wrap=False): a = np.arange(nu - (0 if wrap else 1))[:, None]; b = np.arange(nv - 1)[None]; i = lambda x, y: ((x % nu) * nv + y).ravel(); a, b = np.broadcast_arrays(a, b); return np.concatenate([np.stack([i(a, b), i(a + 1, b), i(a + 1, b + 1)], 1), np.stack([i(a, b), i(a + 1, b + 1), i(a, b + 1)], 1)])
# ---------------------------------------------------------------- plaster
def outline(rx, ry, r, step=22.):
    """a break: a few straight runs, each crumbled a little. Counter-clockwise, convex enough to see its middle from every point"""
    P = [(-rx * 1.2, -ry * 1.2), (rx * 1.2, -ry * 1.2), (rx * 1.2, ry * 1.2), (-rx * 1.2, ry * 1.2)]; a0 = r.random() * tau; n = r.choice((4, 4, 5, 5, 6))
    for i in range(n):
        a = a0 + tau * i / n + r.gauss(0, .30); d = hypot(rx * cos(a), ry * sin(a)) * r.uniform(.58, 1.0); nx, ny = cos(a), sin(a); O = []
        for j in range(len(P)):
            p, q = P[j], P[(j + 1) % len(P)]; dp, dq = p[0] * nx + p[1] * ny - d, q[0] * nx + q[1] * ny - d
            if dp <= 0: O.append(p)
            if dp * dq < 0: t = dp / (dp - dq); O.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
        P = O if len(O) > 2 else P
    O = []
    for j in range(len(P)):
        p, q = np.array(P[j]), np.array(P[(j + 1) % len(P)]); L = np.linalg.norm(q - p); k = max(1, int(round(L / step))); e = (q - p) / max(L, 1e-6)
        if L < step * .3: continue
        for i in range(k): t = (i + (r.uniform(-.25, .25) if i else 0)) / k; O.append(p + (q - p) * t + np.array((e[1], -e[0])) * (r.gauss(0, .13) * step if i else -r.random() * .12 * step))
    return np.array(O)
def frag(rx, ry, t, seed, top="fin", hi=0, keys=False):
    """one piece of ceiling, white side up (+z), its back at z = 0. hi 0: three rings, 1: a ledge where the white coat broke away first"""
    r = random.Random(seed); O = outline(rx, ry, r, (15 if min(rx, ry) < 45 else 24 if min(rx, ry) < 110 else 34) * (1. if hi else 1.25)); n = len(O); c = O.mean(0); d = np.linalg.norm(O - c, axis=1); m = Me(); W, H = {"fin": (450, 340), "pap": (270, 340)}[top]; sz = min(rx, ry)
    ins = lambda k: c + (O - c) * (1 - np.clip(k, 0, d * .5) / d)[:, None]
    g = np.array([abs(r.gauss(0, 1)) for _ in range(n)]); g = (g + np.roll(g, 1) + np.roll(g, -1)) / 3; k1 = np.clip(sz * .035 + g * (8 if hi else 4), 1, sz * .30); F1 = ins(k1); z3 = t - 3.2; bump = lambda P, z, j=1.: np.concatenate([P, (z + np.array([r.gauss(0, .5) * j for _ in range(n)]))[:, None]], 1)
    f1 = bump(F1, t, .3); f3 = bump(O, t * (.62 if not hi else .70), 2. if t > 12 else .5); b1 = bump(ins(np.array([r.uniform(0, .16) * min(t * 1.6, sz * .5) for _ in range(n)])), 0, 0); a = r.random() * tau; rot = np.array([[cos(a), sin(a)], [-sin(a), cos(a)]])
    def cap(P, k, flip, wm, hm, rt, tint=1.):
        Q = P[:, :2] - c; Q = Q @ rt; e = np.abs(Q).max(0); ox, oy = r.uniform(e[0], max(e[0], wm - e[0])), (r.uniform(e[1], max(e[1], hm - e[1])) if k != "back" else 22 + 44 * r.randint(int(ceil(max(0, e[1] - 22) / 44)), max(int(ceil(max(0, e[1] - 22) / 44)), int((hm - 22 - e[1]) / 44)))); T = np.array([(0, i, i + 1) for i in range(1, n - 1)]); T = np.array([t_ for t_ in geometry.tessellate_polygon([[V((*p, 0)) for p in Q]])]); T = orient(P, T, ((0, 0, -1 if flip else 1),)); m.add(P, np.tile((0., 0., -1. if flip else 1.), (n, 1)), DS.uv(k, Q[:, 0] * (1 if not flip else 1) + ox, Q[:, 1] + oy), T, "own_debris", (tint,) * 3); return ox, oy
    tw = r.uniform(.90, 1.04); cap(f1, top, False, W, H, rot, tw); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.roll(O, -1, 0) - O, axis=1))]); so = r.uniform(0, max(0, 520 - L[-1])); sk = "sec%d" % r.randint(0, 1); sc = min(1, 520 / L[-1])
    def ring(A, B, va, vb): P = np.concatenate([np.concatenate([A, A[:1]]), np.concatenate([B, B[:1]])]); T = np.array([(i, i + 1, n + 2 + i) for i in range(n)] + [(i, n + 2 + i, n + 1 + i) for i in range(n)]); T = orient(P, T, (c[0], c[1], t / 2)); U = np.concatenate([DS.uv(sk, so + L * sc, va * 26), DS.uv(sk, so + L * sc, vb * 26)]); m.add(P, None, U, T, "own_debris", (tw,) * 3)
    if hi: f2 = bump(ins(k1 * .82), z3, .6); f2b = bump(ins(np.clip(k1 * .25, 0, 6)), z3 - 1.5, 1.); ring(f1, f2, .995, .86); ring(f2, f2b, .85, .62); ring(f2b, f3, .62, .48); ring(f3, b1, .48, .01)
    else: ring(f1, f3, .97, .52); ring(f3, b1, .52, .01)
    I = np.eye(2); ox, oy = cap(b1, "back", True, 450, 340, I, tw)
    if keys:       # the stuff that had squeezed through between the laths and hooked over them
        lo, hi_ = (b1[:, 1] - c[1]).min(), (b1[:, 1] - c[1]).max()
        for k in range(-12, 13):
            y = 44. * k
            if y < lo + 9 or y > hi_ - 9: continue
            xs = []
            for i in range(n):
                p, q = b1[i, :2] - c, b1[(i + 1) % n, :2] - c
                if (p[1] - y) * (q[1] - y) < 0: xs.append(p[0] + (q[0] - p[0]) * (y - p[1]) / (q[1] - p[1]))
            if len(xs) < 2: continue
            xa, xb = min(xs) + 3, max(xs) - 3; x = xa
            while x < xb - 14:
                e = min(xb, x + r.uniform(25, 130)); st = max(1, int((e - x) / 30)); lean = r.choice((-1, 1)) * r.uniform(1, 6); G = []
                for i in range(st + 1): s_ = .25 if i in (0, st) else 1; h = r.uniform(6, 15) * s_; w = r.uniform(4.2, 6.) ; xx = x + (e - x) * i / st + (r.gauss(0, 3) if 0 < i < st else 0); yy = y + r.gauss(0, .8); G.append([(xx, yy - w, .5), (xx, yy - w * .8 + lean, -h), (xx, yy + w * .8 + lean, -h * r.uniform(.6, 1.)), (xx, yy + w, .5)])
                P = np.array(G).reshape(-1, 3); T = grid(st + 1, 4); nn = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]); cc = P[T].mean(1) - (0, y + lean * .4, 0); cc[:, 0] = 0; fl = (nn * cc).sum(1) < 0; T[fl] = T[fl][:, ::-1]; U = DS.uv("back", P[:, 0] + ox, oy + P[:, 1] - lean * (P[:, 2] < 0) * .8); P = P + (c[0], c[1], 0); m.add(P, None, U, T, "own_debris", (tw * r.uniform(.96, 1.08),) * 3); x = e + r.uniform(4, 40)
    return m
def lumpy(s, seed, k="coat", tint=1.):
    """a crumb of the brown stuff"""
    r = random.Random(seed); bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=1, radius=s); q = [r.uniform(.6, 1.1) for _ in range(3)]
    for i in range(4): a, b = r.random() * tau, r.uniform(-1, 1); n = V((cos(a) * cos(b), sin(a) * cos(b), sin(b))); d = s * r.uniform(.35, .75); [setattr(v, "co", v.co - n * max(0, v.co @ n - d)) for v in bm.verts]
    P = np.array([v.co for v in bm.verts]) * q; T = np.array([[v.index for v in f.verts] for f in bm.faces]); bm.free(); T = orient(P, T, (0, 0, 0)); P = P[T].reshape(-1, 3); T = np.arange(len(P)).reshape(-1, 3); ox, oy = r.uniform(s, 290 - s), r.uniform(s, 200 - s); return Me().add(P, None, DS.uv(k, ox + P[:, 0] + P[:, 2] * .4, oy + P[:, 1] + P[:, 2] * .3), T, "own_debris", (tint,) * 3)
# ---------------------------------------------------------------- wood
def board(L, w, t, seed, tex, x0=0., ends=("saw", "break"), bow=3., twist=.03, cup=0., seg_=5, bevel=1., shear=60., strips=9, nails=(), W=36.):
    """along x from 0 to L, top at z = t. tex = (top, bottom); x0 = where along the painted board it was cut from. A broken end is a bundle of splinters, not a saw blade"""
    r = random.Random(seed); m = Me(); rag = {e: shear * 1.0 if ends[e] == "break" else 0 for e in (0, 1)}; xa, xb = rag[0], L - rag[1]; xs = np.linspace(xa, xb, seg_ + 1); b = bevel; pr = [(-w / 2 + b, 0), (w / 2 - b, 0), (w / 2, b), (w / 2, t - b), (w / 2 - b, t), (-w / 2 + b, t), (-w / 2, t - b), (-w / 2, b)] if b else [(-w / 2, 0), (w / 2, 0), (w / 2, t), (-w / 2, t)]; ph = [r.random() * tau for _ in range(4)]; vm = lambda y: W / 2 + y
    tb, bb = tex; yo = (W - w) / 2
    def side(P, k, u, v): return DS.uv(k, u + x0, v)
    if cup:       # enough lines across for the board to dish
        k = [(-w / 2 + b + (w - 2 * b) * j / 5) for j in range(1, 5)]; pr = pr[:1] + [(y, 0) for y in k] + pr[1:]; j = pr.index((w / 2 - b, t)); pr = pr[:j + 1] + [(y, t) for y in k[::-1]] + pr[j + 1:]
    faces = [(i, (i + 1) % len(pr)) for i in range(len(pr))]
    for i, j in faces:
        p, q = pr[i], pr[j]; n = np.array((q[1] - p[1], -(q[0] - p[0]))); n = n / np.linalg.norm(n); P = np.array([(x, *s) for x in xs for s in (p, q)]); T = grid(len(xs), 2); dn = np.array((0, *n)); T = orient(P, T, (dn,)); kx = tb if n[1] > .3 else bb; V_ = np.where(True, P[:, 1] + W / 2, 0) if abs(n[1]) > .3 else (6 + P[:, 2] if n[0] < 0 else W - 6 - P[:, 2])
        def nrm(s_): a = np.array((s_[0] / (w / 2), (s_[1] - t / 2) / (t / 2))); a = np.where(np.abs(a) > .999, a, 0) if b else a; return a / (np.linalg.norm(a) + 1e-9)
        Nn = np.tile(np.array([(0, *(n if abs(n[0] * n[1]) < .1 else n)) for _ in (0, 1)]), (len(xs), 1)); m.add(P, Nn, side(P, kx, P[:, 0], V_), T, "own_debris", (1. if abs(n[1]) > .3 else .86,) * 3)
    for e in (0, 1):
        sg = -1 if e == 0 else 1; x_ = xa if e == 0 else xb
        if ends[e] == "saw":
            P = np.array([(x_, *s) for s in pr]); T = np.array([(0, i, i + 1) for i in range(1, len(pr) - 1)]); T = orient(P, T, ((sg, 0, 0),)); m.add(P, np.tile((sg, 0., 0.), (len(P), 1)), DS.uv("fresh", 20 + P[:, 2] * 2, 30 + P[:, 1] * .4), T, "own_debris", (.62,) * 3); continue
        cut = sorted([-w / 2 + .0] + [-w / 2 + w * (i + r.uniform(-.38, .38)) / strips for i in range(1, strips)] + [w / 2]); slope = r.choice((-1, 1)) * r.uniform(.35, .8); mid = r.random() * tau
        for i in range(strips):
            y0, y1 = cut[i], cut[i + 1]; c = (y0 + y1) / w; ln = shear * min(1., max(.05, .48 + slope * c + .13 * sin(mid + i * 1.3) + r.gauss(0, .13))); ln2 = ln * r.uniform(.6, 1.15); zt = t * r.uniform(.55, 1.); zb = t * r.uniform(0, .45) * (zt / t); yt = y0 + (y1 - y0) * r.uniform(.05, .45); yt2 = y0 + (y1 - y0) * r.uniform(.60, .98); lift = r.gauss(0, .035) * ln
            A = np.array([(x_, y0, 0), (x_, y1, 0), (x_, y1, t), (x_, y0, t)]); mf = r.uniform(.6, .8); B = np.array([(x_ + sg * ln2 * mf, y0 + (yt - y0) * .22, zb * .5), (x_ + sg * ln2 * mf, y1 - (y1 - yt2) * .22, zb * .5), (x_ + sg * ln * mf, y1 - (y1 - yt2) * .22, t - (t - zt) * .15 + lift * .3), (x_ + sg * ln * mf, y0 + (yt - y0) * .22, t - (t - zt) * .15 + lift * .3)]); C = np.array([(x_ + sg * ln2, yt, zb + lift), (x_ + sg * ln2, yt2, zb + lift), (x_ + sg * ln, yt2, zt + lift), (x_ + sg * ln, yt, zt + lift)]); cc = (A.mean(0) + C.mean(0)) / 2
            for F, (a, b_) in (("t", (2, 3)), ("b", (0, 1)), ("s", (1, 2)), ("s", (3, 0))):
                P = np.array([A[a], A[b_], B[a], B[b_], C[a], C[b_]]); T = orient(P, np.array([(0, 1, 3), (0, 3, 2), (2, 3, 5), (2, 5, 4)]), tuple(cc)); U = side(P, tb if F == "t" else bb, P[:, 0], P[:, 1] + W / 2) if F != "s" else DS.uv("fresh", 10 + np.abs(P[:, 0] - x_) % 110, 8 + 40 * r.random() + P[:, 2] * .3); old = F == "s" and (i == strips - 1 if a == 1 else i == 0); U = side(P, bb, P[:, 0], 6 + P[:, 2]) if old else U; m.add(P, None, U, T, "own_debris", (1. if F != "s" else .86 if old else .92,) * 3)      # the board's own old edge stays old
            T = orient(C, np.array([(0, 1, 2), (0, 2, 3)]), tuple(cc)); m.add(C, None, DS.uv("fresh", 60 + C[:, 2], 20 + C[:, 1] * .3), T, "own_debris")
    for x, y, h, tilt in nails:       # cut nails still in it, points up: point down it would stand off the floor
        q = nail(h); m.join(q, X(x, y, t - .5, tilt, tilt * .6, 0))
    bw, tws = bow, twist
    def bend(P):
        u = P[:, 0] / L * 2 - 1; z = P[:, 2] + bw * (1 - u * u) * (.75 + .25 * np.sin(u * 3 + ph[0])) - cup * (1 - (P[:, 1] / (w / 2)) ** 2); y = P[:, 1] + bw * .4 * np.sin(u * 2 + ph[1]); a = tws * np.sin(u * 1.4 + ph[2]) - tws * sin(ph[2]); return np.stack([P[:, 0], y * np.cos(a) - (z - t / 2) * np.sin(a), y * np.sin(a) + (z - t / 2) * np.cos(a) + t / 2], 1)
    for q in m.q:
        P1 = bend(q[0]); e = 1e-2; J = np.stack([(bend(q[0] + d) - P1) / e for d in (np.eye(3) * e)], 2); q[1] = np.einsum("nij,nj->ni", J, q[1]); q[1] /= np.linalg.norm(q[1], axis=1, keepdims=True); q[0] = P1
    return m
def nail(h=28., s=1.3):
    m = Me(); b = np.array([(-1, -1), (1, -1), (1, 1), (-1, 1)]) * s; bx = random.random() * 6; P = np.concatenate([np.c_[b, np.zeros(4)], np.c_[b * .85 + (bx * .3, 0), np.full(4, h * .6)], np.c_[b * .25 + (bx, 0), np.full(4, h)]]); T = np.array([t for j in (0, 4) for i in range(4) for t in ((j + i, j + (i + 1) % 4, j + 4 + (i + 1) % 4), (j + i, j + 4 + (i + 1) % 4, j + 4 + i))]); T = orient(P, T, (bx * .4, 0, h * .4)); return m.add(P, None, DS.uv("rust", 5 + P[:, 0], 3 + P[:, 2] * .3), T, "own_debris")
def lath(L, seed, ends=("saw", "break"), hi=False, **k):
    r = random.Random(seed); i = r.randint(0, 2); return board(L, r.uniform(32, 35), 7., seed, ("lf%d" % i, "lb%d" % r.randint(0, 2)), r.uniform(0, max(1, 1200 - L)), ends, **{**dict(bow=r.uniform(2, 7), twist=r.uniform(0, .07), seg_=max(2, int(L / 160)), bevel=.8 if hi else 0, shear=min(L * .25, r.uniform(28, 75)), strips=r.randint(5, 7) if hi else 4), **k})
# ================================================================ dropping things
def drop(items, hill, frames=150):
    """items: [Me, 4x4 start, may it still move]. Let go, wait, read where they came to rest"""
    sc = bpy.context.scene; bpy.ops.rigidbody.world_add(); sc.rigidbody_world.substeps_per_frame = 12; sc.rigidbody_world.solver_iterations = 20; sc.rigidbody_world.point_cache.frame_end = frames + 5; O = []; S = .01      # a hundredth: the solver is unhappy with things as small as these at their real size
    def obj(P, T, passive, mass=1.):
        me = bpy.data.meshes.new("d"); me.from_pydata((P * S).tolist(), [], T.tolist()); o = bpy.data.objects.new("d", me); bpy.context.collection.objects.link(o); bpy.context.view_layer.objects.active = o; bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.ops.rigidbody.object_add(type="PASSIVE" if passive else "ACTIVE"); b = o.rigid_body; b.collision_shape = "MESH" if passive else "CONVEX_HULL"; b.use_margin = True; b.collision_margin = .008 if not passive else .01; b.friction = 1.; b.restitution = 0.; b.linear_damping = .35; b.angular_damping = .6
        if not passive: b.mass = mass; b.use_deactivation = True; b.deactivate_linear_velocity = .15; b.deactivate_angular_velocity = .2
        return o
    f = np.array([(-9000, -9000, 0), (9000, -9000, 0), (9000, 9000, 0), (-9000, 9000, 0)], float); obj(f, np.array([(0, 1, 2), (0, 2, 3)]), True); hill and obj(*hill, True); sc.gravity = (0, 0, -9.81 * 1.5)
    for m, x in items: P = m.P(); c = P.mean(0); lo, hi = P.min(0), P.max(0); o = obj(P - c, np.concatenate([q[3] + k for q, k in zip(m.q, np.cumsum([0] + [len(q[0]) for q in m.q[:-1]]))]), False, max(.02, float(np.prod(np.maximum(hi - lo, 3))) * 4e-6)); w = x.copy(); w[:3, 3] = (x[:3, :3] @ c + x[:3, 3]) * S; o.matrix_world = M(w.tolist()); O.append((o, c))
    for i in range(1, frames + 1): sc.frame_set(i)
    dg = bpy.context.evaluated_depsgraph_get(); out = []
    for o, c in O: w = np.array(o.evaluated_get(dg).matrix_world); w = w.copy(); w[:3, 3] = w[:3, 3] / S - w[:3, :3] @ c; out.append(w)
    bpy.ops.rigidbody.world_remove(); [bpy.data.objects.remove(o) for o in list(bpy.data.objects)]; sc.frame_set(1); return out
def above(wm, hm, pp, scene, samples=1, mode="look", hide=(), zoff=0.):
    """a straight-down picture of a pile: colour, normal, height; or how much sky each spot sees. scene: {name: Me}"""
    sc = bpy.context.scene; O = []
    for n, m in scene.items(): o = m.done("_" + n, 0); O.append(o); o.visible_camera = n not in hide
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (1, 1, 1, 1); ca = bpy.data.cameras.new("c"); ca.type = "ORTHO"; ca.ortho_scale = max(wm, hm) * .001; ca.clip_end = 10; co = bpy.data.objects.new("c", ca); sc.collection.objects.link(co); co.location = (0, 0, 2.); sc.camera = co; sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = samples; sc.cycles.use_denoising = mode == "sky"; sc.cycles.use_adaptive_sampling = False; sc.cycles.pixel_filter_type = "BLACKMAN_HARRIS"; sc.cycles.max_bounces = 0 if mode == "sky" else 1; sc.render.resolution_x = int(round(wm * pp)); sc.render.resolution_y = int(round(hm * pp)); sc.render.film_transparent = False; vl = bpy.context.view_layer; vl.use_pass_normal = vl.use_pass_z = vl.use_pass_diffuse_color = mode == "look"; vl.material_override = None
    if mode == "sky": g = bpy.data.materials.new("g"); g.use_nodes = True; g.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (1, 1, 1, 1); g.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 1; g.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0; vl.material_override = g
    f = tempfile.mkdtemp() + "/a.exr"; sc.render.image_settings.media_type = "MULTI_LAYER_IMAGE"; sc.render.image_settings.file_format = "OPEN_EXR_MULTILAYER"; sc.render.image_settings.color_depth = "32"; sc.render.filepath = f; bpy.ops.render.render(write_still=True); b = oiio.ImageBuf(f); ch = [q for i in range(b.nsubimages) for q in oiio.ImageBuf(f, i, 0).spec().channelnames]; a = np.concatenate([oiio.ImageBuf(f, i, 0).get_pixels(oiio.FLOAT)[::-1] for i in range(b.nsubimages)], -1); vl.material_override = None
    [bpy.data.objects.remove(o) for o in O + [co]]; g = lambda *k: np.stack([a[..., next(i for i, c in enumerate(ch) if c.endswith(q))] for q in k], -1).astype(f4)
    return g("Combined.R")[..., 0] if mode == "sky" else (g("Diffuse Color.R", "Diffuse Color.G", "Diffuse Color.B"), g("Normal.X", "Normal.Y", "Normal.Z"), 2000. - g("Depth.Z")[..., 0] * 1000. if any(c.endswith("Depth.Z") for c in ch) else 2000. - g("Depth.V")[..., 0] * 1000.)
def srgb(a): a = np.clip(a, 0, 1); return np.where(a < .0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - .055).astype(f4)
def sample(z, x, y, wm, hm, pp): i = np.clip(((y + hm / 2) * pp), 0, z.shape[0] - 1).astype(int); j = np.clip(((x + wm / 2) * pp), 0, z.shape[1] - 1).astype(int); return z[i, j]
def heap(name, rx, ry, h, seed, pieces, laths, crumbs, pp, skirt=150., nt=1000, dust=1., faceup=.62, extra=()):
    """pieces: (count, smallest, biggest half size, real geometry?). Gives the real pieces as Me and the skin as a patch + mesh"""
    fc = pathlib.Path(CACHE) / ("%s.pkl" % name) if CACHE else None
    if fc and fc.exists(): log("kept", name); return pickle.load(open(fc, "rb"))
    r = random.Random(seed); wm, hm = 2 * (rx + skirt), 2 * (ry + skirt); log("drop", name)
    ang = lambda x, y: np.arctan2(y / ry, x / rx); e_ = np.random.default_rng(seed).random(6) * tau; rim = lambda a: .86 + .13 * np.sin(a * 2 + e_[0]) + .10 * np.sin(a * 3 + e_[1]) + .07 * np.sin(a * 5 + e_[2]) + .04 * np.sin(a * 9 + e_[3])
    def hill(x, y): q = np.hypot(x / rx, y / ry) / (rim(ang(x, y)) * .93); k = np.clip(1 - q, 0, 1); return h * .70 * (k ** 1.05) * (1 + .22 * np.sin(x / rx * 5 + e_[4]) * np.cos(y / ry * 4 + e_[5]))
    n = 40; gx, gy = np.meshgrid(np.linspace(-rx * 1.3, rx * 1.3, n), np.linspace(-ry * 1.3, ry * 1.3, n), indexing="ij"); HP = np.stack([gx, gy, hill(gx, gy) - .5 * (hill(gx, gy) <= 0)], 2).reshape(-1, 3); HT = orient(HP, grid(n, n), ((0, 0, 1),)); items = []; real = []; order = []; small = Me()
    for cnt, a, b, rl in pieces:
        for i in range(cnt):
            s = a + (b - a) * r.random() ** 1.7; t = r.uniform(18, 21) if s > 60 else r.uniform(13, 18) if s > 26 else r.uniform(5, 13); t = r.uniform(4, 7) if r.random() < .22 and s < 60 else t; up = r.random() < faceup; q = math.sqrt(r.random()) * (.86 if s < 60 else .72); an = r.random() * tau; kk = frag(s, s * r.uniform(.42, .95), t, seed * 1000 + len(items), "pap" if r.random() < .16 and up else "fin", 1 if s > 100 or extra else 0, s > 58 and not up); 
            if not rl:       # too small to fall by itself: pressed into the bed where it lies
                q = math.sqrt(r.random()) * 1.02; x, y = cos(an) * q * rx, sin(an) * q * ry; small.join(kk, X(x, y, float(hill(np.array(x), np.array(y))) + t * r.uniform(.1, .7), (0 if up else pi) + r.gauss(0, .30), r.gauss(0, .30), r.random() * tau) @ X(0, 0, -t / 2)); continue
            order.append((-s, len(items))); items.append([kk, X(cos(an) * q * rx, sin(an) * q * ry, 0, (0 if up else pi) + r.gauss(0, .35), r.gauss(0, .35), r.random() * tau)]); real.append(rl)
    for i in range(laths): L = r.uniform(260, 820) if rx > 700 else r.uniform(200, 560); an = r.random() * tau; q = math.sqrt(r.random()) * .75; k = lath(L, seed * 77 + i, r.choice((("break", "break"), ("saw", "break"))), nails=[(L * .4 + r.gauss(0, 30), r.uniform(-8, 8), r.uniform(14, 26), r.gauss(0, .3))] if r.random() < .6 else ()); order.append((-r.uniform(30, 260), len(items))); items.append([k, X(cos(an) * q * rx, sin(an) * q * ry, 0, r.choice((0, pi)) + r.gauss(0, .1), r.gauss(0, .15), r.random() * tau) @ X(-L / 2)]); real.append(2)
    for k, x in extra: items.append([k, x]); real.append(2)
    z = 40 + h if not extra else 480
    for s, j in sorted(order): z += 24 - s * .30; items[j][1][2, 3] += z      # big ones first, so they lie lowest and widest
    W = drop(items, (HP, HT) if h > 20 else None, 260); top = Me(); lost = 0
    for (k, _), x, rl in zip(items, W, real):
        p = x[:3, 3]
        if rl == 2 and h > 20 and (k.P() @ x[:3, :3].T + p)[:, 2].max() > h * 1.25: lost += 1; continue      # a lath left standing on end looks placed
        if abs(p[0]) > rx + skirt * .8 or abs(p[1]) > ry + skirt * .8 or p[2] < -30: lost += 1; continue
        (top if rl else small).join(k, x)
    # crumbs: they lie on whatever is there, thinning out past the edge
    base = Me().add(HP, None, np.zeros((len(HP), 2)), HT, "own_debris"); sk = Me().join(small).join(base) if h > 20 else Me().join(small).join(Me().add([(-9e3, -9e3, 0), (9e3, -9e3, 0), (9e3, 9e3, 0), (-9e3, 9e3, 0)], None, np.zeros((4, 2)), [(0, 1, 2), (0, 2, 3)], "own_debris")); tr = sk.tree(); lib = [lumpy(1., 900 + i, "coat") for i in range(9)] + [frag(1. * 10, 7., 4., 800 + i, "fin") for i in range(9)]; gr = Me(); P9 = {}
    for i in range(crumbs):
        an = r.random() * tau; q = abs(r.gauss(0, .52)) + (.25 if r.random() < .5 else 0); x, y = cos(an) * q * rx * rim(np.array(an)) * 1.0, sin(an) * q * ry * rim(np.array(an)); s = 1.5 + 9 * r.random() ** 4; j = r.randrange(18); s = s if j < 9 else s * .13
        if abs(x) > rx + skirt * .85 or abs(y) > ry + skirt * .85: continue
        g = tr.ray_cast(V((x, y, 3000)), V((0, 0, -1))); z = max(g[0].z if g[0] else 0, 0); w = X(x, y, z + (s * .35 if j < 9 else .3), r.gauss(0, .3) + (pi if j >= 9 and r.random() < .4 else 0), r.gauss(0, .3), r.random() * tau); w[:3, :3] *= s; P9.setdefault(j, []).append((w, r.uniform(.86, 1.14)))
    for j, l in P9.items():
        for q in lib[j].q:
            A = np.array([w for w, _ in l]); nP = len(q[0]); P = np.einsum("kij,nj->kni", A[:, :3, :3], q[0]) + A[:, None, :3, 3]; Nn = np.einsum("kij,nj->kni", A[:, :3, :3], q[1]); T = (q[3][None] + (np.arange(len(l)) * nP)[:, None, None]).reshape(-1, 3); gr.q.append([P.reshape(-1, 3), Nn.reshape(-1, 3), np.tile(q[2], (len(l), 1)), T, q[4], np.repeat(np.array([[c] * 3 for _, c in l], float), nP, 0) * np.tile(q[5], (len(l), 1))])
    # the bed itself: broken fine, seen between the crumbs
    g = Rg(wm, hm, pp, LIME, .97); X_, Y = g.xy(); X_ -= wm / 2; Y -= hm / 2; bed = Me(); m_ = 90; ux, uy = np.meshgrid(np.linspace(-wm / 2, wm / 2, m_), np.linspace(-hm / 2, hm / 2, m_), indexing="ij"); BP = np.stack([ux, uy, hill(ux, uy)], 2).reshape(-1, 3); bed.add(BP, None, np.zeros((len(BP), 2)), orient(BP, grid(m_, m_), ((0, 0, 1),)), "own_debris"); low = {"bed": bed, "gr": gr}
    if small.q: low["small"] = small
    col, nor, z = above(wm, hm, pp, low, 24); full = dict(low); full["top"] = top; ao = above(wm, hm, pp, full, 48, "sky", hide=("top",)); bz = hill(X_, Y); piece = ss(.5, 1.3, z - bz)
    f1 = g.N(5, 3, seed + 1); f2 = g.N(2.4, 2, seed + 2); f3 = g.N(70, 4, seed + 3); vt = .9 + .14 * f3; g.c = np.ones_like(g.c) * np.array((.655, .625, .555), f4) * (1 + .045 * f1 + .035 * f2 + .05 * f3)[..., None]; pc = srgb(col); g.c = g.c + (pc - g.c) * piece[..., None]; g.put((.655, .625, .555), piece * ss(-.4, 1.6, f3 + .4 * f1) * .42)      # dust has settled over some of it
    g.z = .13 * f1 + .07 * f2 + .5 * g.N(16, 3, seed + 4); gy_, gx_ = np.gradient(g.z); fine = np.stack([-gx_ / g.k, -gy_ / g.k], 2) * (1 - piece * .85)[..., None]; g.a = .30 + .70 * np.clip(ao * 1.05, 0, 1) ** 1.1; g.r = .97 - .06 * piece
    q = np.hypot(X_ / rx, Y / ry) / rim(ang(X_, Y)); dst = (q - 1) * min(rx, ry); fan = 1 - ss(-.45 * skirt, .62 * skirt, dst + 20 * g.N(110, 5, seed + 6, g=.6) + 5 * f1); e = np.minimum(wm / 2 - np.abs(X_), hm / 2 - np.abs(Y)); g.l = np.maximum(np.clip(fan ** 1.6 * dust * (1 + .25 * f1 * (1 - fan)), 0, 1), piece * ss(1.35, 1.0, dst / skirt * .6 + .55)) * ss(8, 95, e + 16 * g.N(60, 4, seed + 8)); g.l = np.maximum(g.l, 0)
    # the skin that carries it
    zs = blur(z, 9 * pp); zs = np.maximum(zs, 0) + 2.2; nx, ny = max(24, int(wm / 22)), max(24, int(hm / 22)); ux, uy = np.meshgrid(np.linspace(-wm / 2, wm / 2, nx), np.linspace(-hm / 2, hm / 2, ny), indexing="ij"); P = np.stack([ux, uy, sample(zs, ux, uy, wm, hm, pp)], 2).reshape(-1, 3); T = orient(P, grid(nx, ny), ((0, 0, 1),)); la = blur(g.l, 14 * pp); keep = sample(np.maximum(la, blur(g.l, 5 * pp)), P[T].mean(1)[:, 0], P[T].mean(1)[:, 1], wm, hm, pp) > .012; T = T[keep]
    me = bpy.data.meshes.new("s"); me.from_pydata(P.tolist(), [], T.tolist()); o = bpy.data.objects.new("s", me); bpy.context.collection.objects.link(o); d = o.modifiers.new("d", "DECIMATE"); d.ratio = min(1, nt / len(T)); me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); me.calc_loop_triangles(); P = np.array([q_.co for q_ in me.vertices], float); T = np.array([t.vertices for t in me.loop_triangles]); bpy.data.objects.remove(o); T = orient(P, T, ((0, 0, 1),)); skin = [P, smooth(P, T), T]
    sm = Me().add(P, skin[1], np.zeros((len(P), 2)), T, "own_debris"); sm.add([(-9e3, -9e3, -50), (9e3, -9e3, -50), (9e3, 9e3, -50), (-9e3, 9e3, -50)], None, np.zeros((4, 2)), [(0, 1, 2), (0, 2, 3)], "own_debris"); _, ln, lz = above(wm, hm, pp, {"skin": sm}, 4); ln = np.where((lz < -20)[..., None], np.array((0, 0, 1), f4), ln); ln /= np.maximum(np.linalg.norm(ln, axis=2, keepdims=True), 1e-6)
    hn = nor / np.maximum(np.linalg.norm(nor, axis=2, keepdims=True), 1e-6); hn = hn + np.concatenate([fine, 0 * fine[..., :1]], 2); hn /= np.linalg.norm(hn, axis=2, keepdims=True); tx = np.array((1, 0, 0), f4) - ln * ln[..., :1]; tx /= np.linalg.norm(tx, axis=2, keepdims=True); ty = np.cross(ln, tx); g.n = np.stack([(hn * tx).sum(2), (hn * ty).sum(2), np.maximum((hn * ln).sum(2), .12)], 2); g.n /= np.linalg.norm(g.n, axis=2, keepdims=True); g.n = g.n.astype(f4)
    log("%s: %d real pieces, %d lost, %d tris" % (name, sum(1 for q_ in real if q_), lost, top.n())); out = (g, skin, top); fc and pickle.dump(out, open(fc, "wb")); return out
# ================================================================ the sheet of see-through things: heap skins, bare patches, coal dust
DS = deb_sheet(); DS.material({"own_debris": False}); log("sheet")
ONLY = [q for q in os.environ.get("ONLY", "").split(",") if q]; want = lambda *n: not ONLY or any(k in ONLY for k in n)
HEAPS = {"plaster_heap_a": dict(rx=430, ry=330, h=130, seed=11, pieces=[(2, 85, 115, 1), (10, 50, 82, 1), (28, 24, 48, 1), (230, 9, 27, 0)], laths=5, crumbs=5200, pp=.60, skirt=130),
    "plaster_heap_b": dict(rx=800, ry=540, h=325, seed=12, pieces=[(5, 110, 165, 1), (17, 58, 105, 1), (24, 30, 56, 1), (12, 28, 40, 0), (620, 10, 30, 0)], laths=8, crumbs=11000, pp=.58, skirt=160, nt=860),
    "plaster_heap_c": dict(rx=310, ry=760, h=190, seed=13, pieces=[(3, 95, 130, 1), (13, 52, 88, 1), (26, 26, 50, 1), (340, 9, 28, 0)], laths=5, crumbs=7500, pp=.58, skirt=130, nt=1100),
    "plaster_slab_a": dict(rx=300, ry=230, h=6, seed=14, pieces=[(4, 28, 46, 1), (70, 7, 20, 0)], laths=1, crumbs=2400, pp=.62, skirt=170, nt=220, dust=.9),
    "plaster_slab_b": dict(rx=310, ry=230, h=6, seed=15, pieces=[(4, 28, 46, 1), (70, 7, 20, 0)], laths=0, crumbs=2400, pp=.62, skirt=170, nt=220, dust=.9)}
SLABS = {"plaster_slab_a": (False, 270, 185, 4), "plaster_slab_b": (True, 285, 200, 9)}      # keys up; white side up
PW = Atlas("powder", 2048, 2048, True); HP_ = {}
def slab(up, rx, ry, seed):
    """one sheet that came down whole and snapped where it hit: the parts of one outline, a little apart, a little tipped"""
    r = random.Random(seed); return [[frag(rx * a, ry * b, 22., seed * 50 + i, "fin", 1, not up), X(x, y, 200 + 60 * i, (0 if up else pi) + r.gauss(0, .05), r.gauss(0, .05), r.gauss(0, .12))] for i, (a, b, x, y) in enumerate(((.62, .92, -rx * .42, -5), (.50, .62, rx * .50, ry * .38), (.42, .50, rx * .52, -ry * .52), (.26, .30, rx * .16, ry * 1.05)))]
for n, k in HEAPS.items(): HP_[n] = heap(n, extra=slab(*SLABS[n]) if n in SLABS else (), **k); PW.add(n, HP_[n][0])
def lath_void(wm, hm, seed):
    """what shows where the plaster has gone: laths, black between them, grey keys still hooked over, a torn white rim. Lath runs along x"""
    r = Rg(wm, hm, .75, (.40, .33, .245), .92); X_, Y = r.xy(); h, w = r.h, r.w; row = np.floor(Y / 44).astype(int); v = Y - row * 44; gc, gl = grain("rough_wood", h, w, 200, 700, 2., True, 14, 1.1); sh = np.random.default_rng(seed).random((99, 3)); r.c *= gl[..., None]; r.c *= (.82 + .30 * sh[row, 0])[..., None]; r.put((.42, .40, .365), .25 + .5 * ss(-.3, 1.2, N(h, w, 90, 3, seed, st=4.)))
    lo = 2 + 1.5 * N(h, w, 200, 2, seed + 1, st=6.); r.put((.62, .59, .53), ss(9, 5, np.minimum(v - lo, 37 - v + lo * .5) + 2.5 * N(h, w, 26, 4, seed + 2, st=1.6)) * .6); gap = np.maximum(ss(1.2, -.4, v - lo), ss(36.2, 37.8, v - lo * .3)); r.put((.045, .038, .032), gap, .95, z=-9.); ky = gap * ss(.3, .9, N(h, w, 40, 4, seed + 3, st=2.5)); r.put(HAIR, ky * .9, z=6)
    jx = np.abs(((X_ + 40) % 406) - 60); r.put((.55, .52, .465), ss(26, 18, jx + 3 * r.N(20, 3, seed + 4)) * gap * .8); q = random.Random(seed); hd = r.mask(); [dot(hd, (x * 406 + 20 + q.gauss(0, 5)) * .75, (y * 44 + 20 + q.gauss(0, 7)) * .75, 1.8) for x in range(5) for y in range(20)]; r.put((.13, .08, .05), hd)
    d = np.minimum(np.minimum(X_, wm - X_), np.minimum(Y, hm - Y)) - 34 + 15 * r.N(130, 4, seed + 5, g=.42) + 1. * r.N(9, 3, seed + 6); r.put(HAIR, ss(26, 18, d), z=4); r.put((.44, .40, .33), np.exp(-((d - 24) / 4) ** 2) * .7); r.put((.735, .712, .65), ss(9, 6, d + 2 * r.N(12, 3, seed + 7)), z=3); r.l = ss(-1.2, .8, d); shd = ss(48, 20, d) * ss(16, 24, d); r.mul((.45, .43, .40), shd * .8); r.a *= 1 - .6 * gap; r.cavity(.7, 4, 3); return r
PW.add("void_a", lath_void(500, 900, 31)); PW.add("void_b", lath_void(420, 1160, 32))
def bare(wm, hm, seed):
    """the wall where a strip let go: brown paste, bits of an older paper, plaster"""
    r = Rg(wm, hm, .75, (.70, .672, .598), .93); n1 = r.N(80, 5, seed, st=.6); n2 = r.N(12, 3, seed + 1); r.c *= (1 + .05 * n1 + .035 * n2)[..., None]; r.c *= grain("white_plaster_rough_01", r.h, r.w, 300, 400, 2., k=20, amt=.5)[1][..., None]; r.put((.52, .43, .30), ss(-.3, 1.8, n1) * .38); r.put((.66, .61, .51), ss(.75, 1.0, r.N(85, 5, seed + 2, st=.5)) * .6, z=.2); r.put((.44, .395, .32), cracks(r, 300, seed + 3, 1.1) * .6 * ss(-.4, .8, n1), z=-.4); X_, Y = r.xy(); d = np.minimum(np.minimum(X_, wm - X_), np.minimum(Y, hm - Y)) - 36 + 20 * r.N(190, 4, seed + 5, g=.42) + .5 * r.N(7, 2, seed + 6); r.l = ss(-1, .8, d); r.mul((.62, .57, .48), ss(9, 1, d) * .7); r.put((.72, .67, .56), np.exp(-((d - 1) / 1.2) ** 2) * .7); return r
PW.add("bare", bare(300, 860, 41))
def coaldust(wm, hm, seed, half):       # slack: black fines, thinning out
    r = Rg(wm, hm, .16 if half else .32, (.052, .050, .050), .8, .3); X_, Y = r.xy(); q = np.hypot((X_ / wm - .5) * 2, (1 - Y / hm) if half else (Y / hm - .5) * 2); n = r.N(300 if half else 160, 5, seed, g=.6); f = r.N(12 if half else 6, 2, seed + 1); r.c *= (1 + .16 * f)[..., None]; r.z = (.7 if half else .25) * f; a = 1 - ss(.62 if half else .10, .96, q + (.07 if half else .13) * n); r.l = np.clip(a ** 1.3 * (1 + .5 * f * (1 - a)) * (.93 if half else .80 + .10 * n), 0, 1) * (1 if half else ss(1., .9, np.hypot((X_ / wm - .5) * 2, (Y / hm - .5) * 2))); return r
PW.add("slack", coaldust(3640, 2050, 51, True)); PW.add("slack2", coaldust(1360, 1360, 52, False))
for k, r in PW.q.items():       # the game lays dust and shade on the solid pieces but not on this sheet, so it starts that much darker
    if not k.startswith("slack"): r.c *= .84 if k.startswith("void") else np.array((.67, .645, .60), f4) if k == "bare" else .78
PW.pack(); PW.material({"own_powder": True}); log("powder")
def flat(m, k, x, y, z, sx=1., mat="own_powder", nx=1, ny=1, back=False, tint=1., fn=None):
    """a patch from the see-through sheet laid at z"""
    W, H = PW.mm[k]; ux, uy = np.meshgrid(np.linspace(0, W, nx + 1), np.linspace(0, H, ny + 1), indexing="ij"); P = np.stack([(ux - W / 2) * sx + x, (uy - H / 2) + y, np.full_like(ux, z)], 2).reshape(-1, 3); T = orient(P, grid(nx + 1, ny + 1), ((0, 0, -1. if back else 1.),)); U = PW.uv(k, ux.ravel(), uy.ravel()); m.add(P, np.tile((0., 0., -1. if back else 1.), (len(P), 1)), U, T, mat, (tint,) * 3); return m
if want("plaster_heap_a", "plaster_heap_b", "plaster_heap_c", "plaster_slab_a", "plaster_slab_b"):
    for n, (g, (P, Nn, T), top) in HP_.items(): W, H = PW.mm[n]; m = Me().add(P, Nn, PW.uv(n, P[:, 0] + W / 2, P[:, 1] + H / 2), T, "own_powder"); m.join(top).cull(500., 26); m.done(n, .62, 70., 0)
# ---- single pieces for the scatter. The game turns half of them over about their middle, so they are centred on z = 0
if want("chip_0", "chip_1", "chip_2", "chip_3"):
    for i, (a, b, t, sd, top) in enumerate(((52, 40, 17, 3, "fin"), (44, 28, 15, 8, "fin"), (34, 30, 19, 21, "fin"), (58, 34, 16, 30, "pap"))): m = frag(a, b, t, sd, top, 1); c = m.P(); m.done("chip_%d" % i, .25, 20., 0, (-(c[:, 0].min() + c[:, 0].max()) / 2, -(c[:, 1].min() + c[:, 1].max()) / 2, -t / 2))
def flake(w, h, seed, curl):
    r = random.Random(seed); n = 7; m = Me(); e = [r.random() * 9 for _ in range(4)]; G = []; ox, oy = r.uniform(5, 225 - w), r.uniform(5, 125 - h)
    for i in range(n + 1):
        for j in range(n + 1): u, v = i / n * 2 - 1, j / n * 2 - 1; k = max(abs(u), abs(v)); a = atan2(v, u); q = (1 / max(abs(cos(a)), abs(sin(a)))) ** -.55 * (1 + .16 * noise.noise(V((cos(a) * 1.9 + e[0], sin(a) * 1.9 + e[1], seed))) * 2 * k); G.append((u * w / 2 * q, v * h / 2 * q))
    G = np.array(G); x, y = G.T; ax = (x * cos(e[2]) + y * sin(e[2])) / (w / 2); z = curl * ax ** 2 + curl * .35 * (y / h * 2) ** 2 * np.sin(e[3]); z -= (z.min() + z.max()) / 2; P = np.c_[x, y, z]; T = orient(P, grid(n + 1, n + 1), ((0, 0, 1),)); nn = smooth(P, T); m.add(P, nn, DS.uv("paint", x + ox + w / 2, y + oy + h / 2), T, "own_debris"); m.add(P - nn * .7, -nn, DS.uv("fin", x + 100 + 60 * seed, y + 150), T[:, ::-1], "own_debris", (.9, .86, .78)); return m
if want("flake_0", "flake_1"): flake(52, 66, 1, 5.5).done("flake_0", .2, 20.); flake(82, 104, 2, 6).done("flake_1", .2, 20.)
if want("lath_stick"): lath(600, 5, ("saw", "break"), True, bow=4., twist=.05, nails=[(62, 7, 14, 1.25), (466, -6, 17, -1.3)]).join(Me()).done("lath_stick", .25, 25., 0, (-300, 0, 0))
# ---- floor boards, tongue on one side, broken across the joists
def plank(L, seed, x0, ends, shear, split=None, **k):
    if not split: return board(L, 130, 22, seed, ("ptop", "pbot"), x0, ends, shear=shear, strips=15, W=136., bevel=1.6, seg_=max(4, int(L / 140)), cup=2.5, **k)
    m = Me(); a = board(L, 130 * split, 22, seed, ("ptop", "pbot"), x0, ends, shear=shear, strips=8, W=136. - 130 * (1 - split), bevel=1.6, seg_=9, **k); b = board(L * .97, 130 * (1 - split), 22, seed + 1, ("ptop", "pbot"), x0, ends, shear=shear * .8, strips=9, W=136. + 130 * split, bevel=1.6, seg_=9, bow=k.get("bow", 3) * .6, twist=.02); m.join(a, X(0, -65 + 65 * split)); return m.join(b, X(0, 65 * split + 1.5, .5, 0, 0, .0052))      # one crack that opens towards the broken end
if want("plank_broken_0", "plank_broken_1", "plank_broken_2"):
    tng = lambda m, L, x0: m.add(*(lambda P: (P, None, DS.uv("pbot", P[:, 0] + x0, 60 + P[:, 2])))(np.array([(x, 64 + y, z) for x in (0, L) for y, z in ((0, 8), (6, 8.6), (6, 13.4), (0, 14))], float)), np.array([(0, 4, 5), (0, 5, 1), (1, 5, 6), (1, 6, 2), (2, 6, 7), (2, 7, 3), (0, 1, 2), (0, 2, 3)]), "own_debris", (.8,) * 3)
    a = plank(1000, 61, 90, ("saw", "break"), 190, nails=[(28, -38, 30, .25), (30, 40, 24, -.5)]); tng(a, 780, 90).done("plank_broken_0", .35, 40., 0, (-500, 0, 0)); b = plank(560, 62, 760, ("saw", "break"), 330, bow=2.); tng(b, 210, 760).done("plank_broken_1", .35, 40., 0, (-280, 0, 0)); c = plank(1600, 63, 0, ("break", "break"), 170, split=.42, bow=7., nails=[(520, -14, 24, .9), (930, 12, 34, -.7)]); c.done("plank_broken_2", .35, 40., 0, (-800, 0, 0))
# ---- ceiling that let go and has not finished falling: origin at the ceiling, the sound part at -x, the tear towards +x, laths along x
def tube(m, pts, rad, k, sides=8, cap=True, rep=60.):
    pts = [np.array(p, float) for p in pts]; up = np.array((.31, .95, .05)); R_ = []; N_ = []; L = 0.; Ls = []
    for i, p in enumerate(pts):
        d = pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]; d /= np.linalg.norm(d) + 1e-9; u = up - d * (up @ d); u /= np.linalg.norm(u); up = u; w = np.cross(d, u); L += np.linalg.norm(p - pts[i - 1]) if i else 0; Ls.append(L); rr = rad(i / (len(pts) - 1)) if callable(rad) else rad; a = np.arange(sides + 1) / sides * tau; N_.append(np.cos(a)[:, None] * u + np.sin(a)[:, None] * w); R_.append(p + N_[-1] * rr)
    W, H = DS.mm[k]
    for i in range(len(pts) - 1):       # every length gets its own stretch of the painted braid, so nothing has to repeat across the sheet's edge
        l = min(Ls[i + 1] - Ls[i], W * .96); o = (Ls[i] * 1.0) % max(1e-3, W - l); P = np.concatenate([R_[i], R_[i + 1]]); n = np.concatenate([N_[i], N_[i + 1]]); v = np.tile(np.arange(sides + 1) / sides * H, 2); T = np.array([t for j in range(sides) for t in ((j, j + 1, sides + 2 + j), (j, sides + 2 + j, sides + 1 + j))]); T = orient(P, T, tuple((pts[i] + pts[i + 1]) / 2)); m.add(P, n, DS.uv(k, np.repeat([o, o + l], sides + 1), v), T, "own_debris")
    if cap:
        for i, s in ((0, -1), (-1, 1)): c = R_[i][:-1]; d = pts[1] - pts[0] if i == 0 else pts[-1] - pts[-2]; T = orient(c, np.array([(0, j, j + 1) for j in range(1, sides - 1)]), (d * s,)); m.add(c, np.tile(d * s / np.linalg.norm(d), (len(c), 1)), DS.uv(k, np.full(len(c), W / 2), np.full(len(c), H / 2)), T, "own_debris")
    return m
def hang(vk, y1, rows, seed, sheets):
    r = random.Random(seed); W, H = PW.mm[vk]; m = Me(); flat(m, vk, -W / 2 + 40, 0, -2.5, back=True); n = int(H * .82 / 44); ys = [(i - (n - 1) / 2) * 44 for i in range(n)]
    for i, y in enumerate(ys):
        if r.random() < .22 or abs(y) > H * .41: continue
        k = r.random(); L = r.uniform(70, 160) if k < .34 else r.uniform(260, rows); a = r.uniform(.02, .16) if L < 170 else r.uniform(.16, .62) * (1.25 if r.random() < .2 else 1); x0 = r.uniform(-120, -20); m.join(lath(L, seed * 31 + i, ("saw", "break"), True, bow=r.uniform(3, 11), shear=min(80, L * .3), strips=5), X(x0, y + r.gauss(0, 2), -7 - r.uniform(0, 5), pi, a, r.gauss(0, .03)))      # lime side down, still nailed at the joist
    for x, y, s, t, a, b, tz in sheets:      # plaster that hangs by its paint and its hair
        m.join(frag(s, s * t, 20, seed * 7 + int(x) % 97, "fin", 1, False), X(x, y, -28, pi + a, b, tz) @ X(0, 0, 0))
    q = random.Random(seed + 5)
    for x, y, s, t, a, b, tz in sheets:      # a rag of paint film from the sound edge to the sheet
        for j in range(2): w = q.uniform(30, 70); p0 = np.array((x - s * .75 + q.gauss(0, 10), y + q.uniform(-.5, .5) * s, -3)); p1 = np.array((x - s * .35, p0[1] + q.gauss(0, 12), -34 - s * .5 * abs(sin(b)))); u = np.linspace(0, 1, 6); C = p0 + (p1 - p0) * u[:, None] - np.array((0, 0, 1)) * (np.sin(u * pi) * 14)[:, None]; ww = w * (1 - .5 * np.sin(u * pi)); G = np.stack([C + np.c_[0 * u, -ww / 2, 0 * u], C + np.c_[0 * u, ww / 2, 0 * u]], 1).reshape(-1, 3); T = orient(G, grid(6, 2), ((0, 0, -1),)); nn = smooth(G, T); U = DS.uv("fin", 40 + np.repeat(u, 2) * 90 + j * 120, 60 + np.tile([0, 1], 6) * w); m.add(G, nn, U, T, "own_debris"); m.add(G - nn * .6, -nn, U, T[:, ::-1], "own_debris", (.8, .77, .7))
    return m
if want("ceiling_hang_a", "ceiling_hang_b"):
    hang("void_a", 0, 760, 71, ((-60, -300, 120, .8, .10, .35, .4), (110, 60, 150, .75, -.12, .55, .1), (-190, 250, 105, .9, .22, -.16, 1.2))).cull(2500., 40, up=-2).done("ceiling_hang_a", .55, 90.); hang("void_b", 0, 900, 72, ((-20, 380, 165, .7, .08, .50, .2), (-150, -80, 120, .85, -.25, .10, .9), (60, -420, 130, .8, .15, .75, -.2), (-230, 160, 95, .8, -.2, -.1, 2.))).cull(2500., 40, up=-2).done("ceiling_hang_b", .55, 90.)
# ---- old wires: rubber in cotton braid, through a porcelain tube, ends stripped
if want("wires_hang"):
    m = Me(); r = random.Random(122)
    for q, (x, y, L, bx, by) in enumerate(((-26, 4, 950, -150, 60), (22, -8, 620, 170, -40), (4, 22, 380, 40, 85))):
        n = 30; P = []
        for i in range(n + 1): t = i / n; k = 9 * sin(t * 17 + q * 2) * sin(t * pi) + 6 * noise.noise(V((t * 6, q * 3., 0))); P.append((x + bx * t ** 2 + k + 26 * sin(t * 5 + q) * t, y + by * t ** 1.7 + k * .7 + 20 * cos(t * 4 + q * 2) * t * .8, 14 - (L - 20) * t + (26 * ss(.8, 1, t) if q == 1 else 0)))
        tube(m, P, 2.9, "braid", 7); e = np.array(P[-1]); d = e - np.array(P[-2]); d /= np.linalg.norm(d); s = np.cross(d, (0, 1, 0)); tube(m, [e - d * 2, e + d * 7], 2.1, "rubber", 8); tube(m, [e + d * 5, e + d * 14 + s * 1.5, e + d * 24 + s * 5, e + d * 31 + s * 11], .95, "copper", 6)
        for j in range(9): a = j * tau / 9 + r.random(); o = s * cos(a) + np.cross(d, s) * sin(a); tube(m, [e + o * 2.5, e + o * 4.2 + d * r.uniform(3, 9), e + o * r.uniform(4, 9) + d * r.uniform(7, 14)], .32, "braid", 3, False)
        o = np.array(P[0]); tube(m, [(o[0], o[1], 10), (o[0], o[1], -26)], 7.6, "porc", 18); tube(m, [(o[0], o[1], -.0), (o[0], o[1], -2.5), (o[0], o[1], -9), (o[0], o[1], -10)], lambda t: 11.5 if .1 < t < .9 else 9.5, "porc", 18)
    m.done("wires_hang", .4, 25.)
# ---- wallpaper curling off a wall: origin at the wall, top of the strip, wall behind at +y. Printed like the room it is meant for
def curl_sheet():
    A = Atlas("curl", 2048, 1024)
    for k, (w, h, kind, g, a, b, sd) in {"a": (270, 900, "trellis", (.60, .64, .64), (.30, .40, .48), (.60, .32, .32), 1), "b": (310, 700, "foliage", (.62, .50, .46), (.40, .19, .16), (.72, .55, .32), 2), "c": (350, 640, "damask", (.66, .63, .55), (.50, .43, .30), (.55, .34, .22), 3)}.items():
        r = Rg(w, h, 1.1, g, .88); wallprint(r, kind, g, a, b, 60 * sd, 100 * sd, .9); n1 = r.N(110, 5, 200 + sd, st=.6); n2 = r.N(5, 3, 210 + sd); r.c *= .90 * (1 + .035 * n1 + .025 * n2)[..., None]; r.mul((.80, .68, .48), ss(.3, 1.8, n1) * .6 + np.exp(-((n1 - .6) / .06) ** 2) * .4); r.z = .02 * n2 + .13 * r.N(46, 2, 220 + sd, st=.35); r.put((.66, .60, .49), np.clip(r.N(26, 5, 230 + sd, g=.7) - 2., 0, 1) * .8); A.add(k, r)
    r = Rg(360, 900, 1.1, (.545, .465, .345), .93); n1 = r.N(120, 5, 240, st=.7); n2 = r.N(6, 3, 241); br = r.N(30, 4, 242, st=.12); r.c *= (1 + .07 * n1 + .03 * n2 + .05 * br)[..., None]; r.put((.665, .635, .555), ss(.5, 1.0, r.N(70, 6, 243, g=.65)) * .45, z=.1); r.mul((.72, .60, .45), ss(.5, 2., r.N(150, 4, 244)) * .7); r.z += .05 * br + .02 * n2 + .13 * r.N(46, 2, 245, st=.35); A.add("back", r); return A.pack()
def curl(k, W, L, fold, n, th, seed, vary=0., nu=9, nv=26):
    """the paper lies flat up to a line through fold square to n, then leaves the wall along a bend th(distance)"""
    m = Me(); n = np.array(n, float); n /= np.linalg.norm(n); al = np.array((-n[1], n[0])); u, v = np.meshgrid(np.linspace(0, 1, nu + 1), np.linspace(0, 1, nv + 1), indexing="ij"); nz = lambda a, b: np.array([noise.noise(V((x * b, seed, y))) for x, y in zip(a.ravel(), np.zeros(a.size))]).reshape(a.shape)
    s = (u - .5) * W * (1 + .10 * nz(v * 5 + 3 * (u > .5), 1.) + .05 * nz(v * 17 + 9 * (u > .5), 1.)) ; t = v * L + (1 - v) ** 6 * 34 * nz(u * 4, 1.) + v ** 6 * 40 * nz(u * 5 + 7, 1.); p = np.stack([s - fold[0], t - fold[1]], -1); a = p @ al; d = p @ n - vary * nz(a / 110, 1.); D = np.linspace(0, max(1., d.max()), 400); H = th(D); cx = np.concatenate([[0], np.cumsum(np.cos(H[:-1]) * np.diff(D))]); cy = np.concatenate([[0], np.cumsum(np.sin(H[:-1]) * np.diff(D))]); dn = d - np.interp(np.maximum(d, 0), D, D - cx) * (d > 0); out = np.where(d > 0, np.interp(np.maximum(d, 0), D, cy), 0); q = np.array(fold) + al * a[..., None] + n * (dn + (p @ n - d))[..., None]
    out = out + 2.5 + (d <= 0) * 2.2 * np.abs(nz(t / 90 + u, 1.)) + ss(0, 60, d) * 5 * nz(a / 70 + 3, 1.); P = np.stack([q[..., 0], -np.maximum(out, 1.6), -q[..., 1]], -1).reshape(-1, 3); T = grid(nu + 1, nv + 1); e = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]); fl = np.argmin(d[:-1, :-1].ravel()); T = T if e[fl, 1] < 0 else T[:, ::-1]; Nn = smooth(P, T); PWc, PHc = CS_.mm[k]; bw, bh = CS_.mm["back"]
    m.add(P, Nn, CS_.uv(k, (s / W + .5).ravel() * PWc, (1 - t / L).ravel() * PHc), T, "own_curl"); m.add(P - Nn * .6, -Nn, CS_.uv("back", 8 + (s + W / 2).ravel(), bh - 8 - t.ravel()), T[:, ::-1], "own_curl"); return m
def patch(m, W, L, z0): q = Me(); w, h = PW.mm["bare"]; flat(q, "bare", 0, 0, 0); x = X(0, -1.1, -z0 - L / 2, pi / 2) @ np.diag((W / w, L / h, 1., 1.)); return m.join(q, x)
if want("paper_curl_a", "paper_curl_b", "paper_curl_c"):
    CS_ = curl_sheet(); CS_.material({"own_curl": False})
    patch(curl("a", 250, 880, (0, 400), (.20, -.98), lambda D: np.minimum(D / 44, pi * 1.02) + ss(250, 460, D) * 1.5, 3, 26), 285, 460, -18).done("paper_curl_a", .45, 90.)
    patch(curl("b", 290, 680, (0, 250), (-.16, .98), lambda D: D / 150 + (D / 430) ** 2.4 * 8.5, 5, 34, 9, 34), 325, 480, 215).done("paper_curl_b", .45, 90.)
    patch(curl("c", 330, 620, (-40, 330), (.80, -.60), lambda D: D / 120 + (D / 330) ** 2 * 5.2, 8, 24, 16, 22), 350, 560, -10).done("paper_curl_c", .45, 90.)
# ================================================================ toys
WOOD = (.735, .590, .415); INK = {"r": (.52, .115, .085), "b": (.115, .205, .40), "g": (.115, .31, .185), "k": (.10, .09, .085), "y": (.72, .52, .16)}
def picture(m, k, c, q):
    P = lambda *a: poly(m, [(c + x * q, c + y * q) for x, y in a])
    if k == "boat": P((-1, -.45), (1, -.45), (.62, -.9), (-.62, -.9)); P((-.06, -.35), (-.06, 1), (-.85, -.35)); P((.06, -.35), (.06, .75), (.72, -.35))
    if k == "house": P((-.7, -.9), (.7, -.9), (.7, .15), (-.7, .15)); P((-1, .2), (1, .2), (0, 1)); P((.35, .5), (.6, .5), (.6, 1), (.35, 1))
    if k == "star": P(*[((1 if i % 2 == 0 else .42) * sin(i * pi / 5), (1 if i % 2 == 0 else .42) * cos(i * pi / 5)) for i in range(10)])
    if k == "tree": P((-.12, -1), (.12, -1), (.12, -.5), (-.12, -.5)); [P((-w, y), (w, y), (0, y + .75)) for w, y in ((.85, -.55), (.68, -.1), (.48, .32))]
    if k == "fish": P(*[(.62 * cos(a) - .2, .46 * sin(a)) for a in np.linspace(0, tau, 22)[:-1]]); P((.3, 0), (1, .55), (.82, 0), (1, -.55))
    if k == "duck": P(*[(.72 * cos(a), .42 * sin(a) - .4) for a in np.linspace(0, tau, 22)[:-1]]); P(*[(.32 * cos(a) + .45, .32 * sin(a) + .35) for a in np.linspace(0, tau, 16)[:-1]]); P((.28, -.2), (.28, .3), (.68, .2), (.6, -.3)); P((.72, .42), (1.08, .3), (.72, .2)); P((-.6, -.35), (-1, .1), (-.4, -.1))
def toy_sheet():
    A = Atlas("toys", 2048, 1024); q = random.Random(4)
    for b, (L_, c1, c2, num, p1, p2) in enumerate((("T", "r", "b", "1", "boat", "star"), ("H", "b", "g", "2", "house", "duck"), ("O", "g", "r", "3", "tree", "fish"), ("M", "r", "g", "4", "duck", "house"), ("A", "b", "r", "5", "star", "boat"), ("S", "g", "b", "6", "fish", "tree"))):
        for f in range(6):
            r = Rg(44, 44, 3.6, WOOD, .72); S = r.w; Y, X_ = r.xy(); X_, Y = r.xy(); gr_, gl = grain("rough_wood", S, S, 80 * b + 7, 150 * b + 40 * f, 2.2, True, 9, .55); r.c *= gl[..., None]; r.c *= (1 + .05 * r.N(20, 3, b * 9 + f))[..., None]; m = r.mask(); up = 0.
            if f in (2, 3): d = np.hypot(X_ - 10 + 9 * b, Y + 26); r.c *= (1 - .15 * (.5 + .5 * np.sin(d * 2.1 + 1.2 * r.N(16, 2, b))) ** 2)[..., None]; r.c *= .93      # the ends of the grain
            c_ = S / 2; ed = np.minimum(np.minimum(X_, 44 - X_), np.minimum(Y, 44 - Y))
            if f in (0, 1): m = np.maximum(m, ss(2.6, 3.0, ed) * ss(6.0, 5.6, ed)); text(m, L_, "slab", S * .74, c_, S * .235, fit=S * .60); up = .9
            elif f == 2: text(m, num, "slab", S * .74, c_, S * .235)
            elif f == 3: text(m, L_.lower(), "slab", S * .78, c_, S * (.30 if L_ in "OMAS" else .22))
            else: picture(m, p1 if f == 4 else p2, c_, S * .33)
            col = INK[c1 if f in (0, 4) else c2]; wn = r.N(9, 5, 40 + b * 7 + f, g=.7); wear = ss(-.75 if up else -1.2, .35, wn) * (1 - .75 * ss(.9, 1.35, wn)); r.put(col, m * (.25 + .67 * wear), .55, z=up); r.mul((.62, .50, .37), ss(3.4, .2, ed + .9 * r.N(8, 3, b + f)) * .55 + ss(.6, 2.2, r.N(22, 4, 60 + b * 6 + f)) * .5); r.z -= .05 * (1 - gl); r.z += .03 * wn; r.cavity(.5, .8, .5); A.add("%d%d" % (b, f), r)
    def tin(w, h, col, seed, pp=3., edge=1.):       # printed tin: lacquer, scratches to bright then brown metal, rust creeping from every fold
        r = Rg(w, h, pp, col, .36, .0); X_, Y = r.xy(); r.c *= (1 + .035 * r.N(30, 4, seed))[..., None]; r.n0 = seed; return r, X_, Y
    def age(r, X_, Y, seed, edge=1.):
        ed = np.minimum(np.minimum(X_, r.mm[0] - X_), np.minimum(Y, r.mm[1] - Y)); n = r.N(7, 5, seed + 1, g=.7); rs = np.maximum(ss(.9, 1.5, n + 1.7 * ss(3.2, 0, ed) * edge), ss(2.2, 2.6, n)); r.mul((.70, .52, .38), ss(.3, 1.3, n + 1.5 * ss(5, 0, ed) * edge) * .6); r.put((.30, .165, .095), rs * .92, .88, z=.05); m = r.mask(); qq = random.Random(seed)
        for _ in range(int(r.w * r.h / 3400)): x, y, a, l = qq.random() * r.w, qq.random() * r.h, qq.gauss(.3, .5), qq.uniform(4, 34); seg(m, x, y, x + cos(a) * l, y + sin(a) * l, .55, .3)
        r.put((.50, .47, .43), m * .8, .4, .7); r.r += .05 * r.N(16, 3, seed + 3) + .12 * ss(0, 2, n); r.z += .012 * n; return r
    RED = (.53, .105, .075); YEL = (.74, .56, .22); BLK = (.085, .080, .078)
    r, X_, Y = tin(110, 140, RED, 1); m = r.mask(); pk = r.k
    for x in (6, 37, 71, 104): m = np.maximum(m, ss(1.3, .9, np.abs(X_ - x)))
    r.put(YEL, m * .9); d = r.mask(); [dot(d, x / pk, (4 + 7 * j) / pk, 2.) for x in (11.5, 31.5, 42.5, 65.5, 76.5, 98.5) for j in range(20)]; r.put((.30, .05, .04), d * .8); m2 = r.mask(); text(m2, "7", "slab", 20 / pk, 54 / pk, 28 / pk); m2 = m2[:, ::-1]; m3 = r.mask(); text(m3, "7", "slab", 20 / pk, 54 / pk, 28 / pk); r.put(YEL, np.maximum(m2, m3[::-1])); A.add("boiler", age(r, X_, Y, 11, .8))      # the number is mirrored on the sheet, right way round on each flank
    r, X_, Y = tin(54, 62, (.105, .20, .155), 2); m = r.mask(); ed = np.minimum(np.minimum(X_, 54 - X_), np.minimum(Y, 62 - Y)); m = ss(1.0, .6, np.abs(ed - 3.6)); r.put(YEL, m * .9); w_ = r.mask(); poly(w_, [(x / pk, y / pk) for x, y in ((13, 32), (41, 32), (41, 49), (36, 54), (18, 54), (13, 49))]); d = r.mask(); poly(d, [(x / pk, y / pk) for x, y in ((11, 30), (43, 30), (43, 50), (37, 56), (17, 56), (11, 50))]); r.put(YEL, d); r.put((.035, .032, .030), w_, .7); t = r.mask(); text(t, "407", "slab", 15 / pk, 27 / pk, 10 / pk); r.put(YEL, t); A.add("cab", age(r, X_, Y, 12))
    for k, c, s_, w, h in (("red", RED, 13, 60, 60), ("black", BLK, 14, 60, 60), ("yel", YEL, 15, 40, 40)): r, X_, Y = tin(w, h, c, s_, 2.6); A.add(k, age(r, X_, Y, s_, .5))
    r, X_, Y = tin(160, 14, BLK, 16); r.put(YEL, ss(.8, .4, np.abs(Y - 10.5)) + ss(.8, .4, np.abs(Y - 3))); A.add("frame", age(r, X_, Y, 17, .6))
    r, X_, Y = tin(36, 36, RED, 18, 4.); d = np.hypot(X_ - 18, Y - 18); a = np.arctan2(Y - 18, X_ - 18); sp = np.abs(((a / tau * 8) % 1) - .5) * tau / 8 * d; gap = ss(1.3, 1.7, sp) * ss(5., 5.6, d) * ss(11.6, 11., d); r.put((.045, .04, .038), gap, .8, z=-1.); r.put((.42, .40, .37), ss(12.2, 12.8, d), .4, .8); r.put(YEL, ss(.5, .2, np.abs(d - 11.9)) * .9); r.put((.42, .40, .37), ss(2.2, 1.8, d), .4, .8); r.cavity(.7, .8, .8); A.add("wheel", age(r, X_, Y, 19, 0)); return A.pack(4)
def turn(m, prof, n, A, k, x=None, mat="own_toys", V_=None, U_=None, sharp=.7):
    """turned about z: prof = (radius, height) from bottom to top"""
    p = np.array(prof, float); d = np.diff(p, axis=0); L = np.linalg.norm(d, axis=1); nl = np.stack([d[:, 1], -d[:, 0]], 1) / np.maximum(L, 1e-9)[:, None]; W, H = A.mm[k]; s = np.concatenate([[0], np.cumsum(L)]) / L.sum(); a = np.arange(n + 1) / n * tau; x = np.eye(4) if x is None else x; q = Me()
    for i in range(len(d)):
        nn = []
        for j, o in ((i, i - 1), (i + 1, i + 1)): v = nl[i] + (nl[o] if 0 <= o < len(nl) and nl[o] @ nl[i] > sharp else 0); nn.append(v / np.linalg.norm(v))
        P = np.array([(p[j][0] * cos(b), p[j][0] * sin(b), p[j][1]) for b in a for j in (i, i + 1)]); Nn = np.array([(v[0] * cos(b), v[0] * sin(b), v[1]) for b in a for v in nn]); T = grid(n + 1, 2); f = (np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]) * Nn[T].sum(1)).sum(1) < 0; T[f] = T[f][:, ::-1]; u = np.repeat(a / tau, 2); h = np.tile([s[i], s[i + 1]], n + 1)
        U = A.uv(k, W * (h if V_ is None else V_[0] + (V_[1] - V_[0]) * h), H * u) if U_ is None else A.uv(k, W / 2 + P[:, 0] * U_, H / 2 + P[:, 1] * U_); q.add(P, Nn, U, T, mat)
    return m.join(q, x)
def rbox(m, c, d, b, uvf, mat, x=None, tint=1., seg_=1, jag=0., seed=0):
    """a box with softened edges; uvf(axis, sign, point from its middle) -> uv"""
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); bmesh.ops.scale(bm, vec=d, verts=bm.verts)
    if jag: bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=3, use_grid_fill=True)
    if b: bmesh.ops.bevel(bm, geom=[e for e in bm.edges if e.calc_face_angle(0) > .5], offset=b, segments=seg_, profile=.5, affect="EDGES")
    for v in bm.verts:
        if jag: v.co += V([noise.noise(v.co * .012 + V((seed, i * 5., 0))) * jag for i in range(3)])
    bmesh.ops.triangulate(bm, faces=bm.faces[:]); bm.normal_update(); P = []; Nn = []; U = []; big = {}
    for f in bm.faces:
        for v in f.verts: w = f.calc_area(); w = w if w > b * b * 3 else w * .02; big[v.index] = big.get(v.index, V((0, 0, 0))) + f.normal * w
    for f in bm.faces:
        a = max(range(3), key=lambda i: abs(f.normal[i])); sg = 1 if f.normal[a] > 0 else -1
        for v in f.verts: P.append(v.co[:]); Nn.append(big[v.index].normalized()[:]); U.append(uvf(a, sg, v.co))
    bm.free(); P = np.array(P) + np.array(c); q = Me().add(P, Nn, np.array(U).reshape(-1, 2), np.arange(len(P)).reshape(-1, 3), mat, (tint,) * 3); return m.join(q, x)
if want("toy_block", "toy_train"):
    TS = toy_sheet(); TS.material({"own_toys": False})
    for b, n in enumerate(("toy_block", "toy_block_b", "toy_block_c", "toy_block_d", "toy_block_e", "toy_block_f")):
        F = [0, 1, 2, 3, 4, 5]; order = ((0, 2, 4, 5, 1, 3), (4, 0, 2, 1, 3, 5), (0, 4, 3, 2, 5, 1), (2, 0, 1, 5, 4, 3), (1, 5, 0, 4, 2, 3), (3, 1, 4, 0, 5, 2))[b]      # which face lies up: +z -y +x -x +y -z
        def uvf(a, sg, p): i = {(2, 1): 0, (1, -1): 1, (0, 1): 2, (0, -1): 3, (1, 1): 4, (2, -1): 5}[(a, sg)]; u, v = {2: (p.x * sg, p.y), 1: (-p.x * sg, p.z), 0: (p.y * sg, p.z)}[a]; return TS.uv("%d%d" % (b, order[i]), 22 + u, 22 + v)
        rbox(Me(), (0, 0, 22), (44, 44, 44), 1.7, uvf, "own_toys", None, 1., 2).done(n, .25, 25., 0)
    m = Me(); ry = X(0, 0, 0, 0, pi / 2); sw = lambda k: (lambda a, s, p: TS.uv(k, TS.mm[k][0] / 2 + (p.x if a != 0 else p.y), TS.mm[k][1] / 2 + (p.z if a != 2 else p.y)))
    turn(m, [(0, 0), (21, .3), (22, 2), (22, 14), (23.1, 14.6), (23.1, 17), (22, 17.6), (22, 46), (23.1, 46.6), (23.1, 49), (22, 49.6), (22, 80), (23.1, 80.6), (23.1, 83), (22, 83.6), (22, 98), (21, 99.6)], 30, TS, "boiler", X(-31, 0, 45, 0, pi / 2)); turn(m, [(21, 0), (19.6, 1.4), (18, 1.8), (17.4, .9), (6, .9), (5, 2.6), (0, 3.2)], 30, TS, "black", X(68.6, 0, 45, 0, pi / 2), U_=1.2)
    turn(m, [(9.5, 60), (9.5, 64), (6.8, 66.5), (6.2, 70), (6.6, 86), (8.2, 92), (10.4, 95.4), (10.4, 97), (9.2, 97), (6.4, 90), (0, 88)], 20, TS, "black", X(44)); turn(m, [(8.4, 63), (8, 69), (6.6, 73.5), (3.4, 76.2), (0, 77)], 16, TS, "yel", X(12), U_=1.6); turn(m, [(2.6, 60), (2.6, 74), (3.6, 75), (3.6, 77), (1, 79.4), (0, 79.4)], 12, TS, "yel", X(-10), U_=2.)
    for s in (-1, 1): rbox(m, (-62, s * 24.6, 52), (52, 1.2, 62), .4, lambda a, sg, p: TS.uv("cab", 27 + (-s * p.x if a == 1 else 26 - p.y) * (.98), 31 + p.z * .97), "own_toys")      # folded sheet, not a block: two sides, a front, a back rail, and an empty cab between
    rbox(m, (-37, 0, 52), (1.2, 48, 62), .4, sw("red"), "own_toys"); rbox(m, (-87, 0, 36), (1.2, 48, 30), .4, sw("red"), "own_toys"); rbox(m, (-62, 0, 24), (50, 48, 1.4), .3, sw("black"), "own_toys", None, .8)
    n = 12; G = np.array([(x, y, z) for x in (-92, -34) for j in range(n + 1) for a in [(j / n - .5) * 1.5] for y, z in [(sin(a) * 41.5, 58 + cos(a) * 40.5)]]); T = grid(2, n + 1); T = orient(G, T, (-62, 0, 40)); Nn = smooth(G, T); U = TS.uv("black", 30 + (G[:, 0] + 63) * .9, 30 + G[:, 1] * .85); m.add(G, Nn, U, T, "own_toys"); m.add(G - Nn * 1.1, -Nn, U, T[:, ::-1], "own_toys", (.6,) * 3)
    for s in (-1, 1): turn(m, [(0, -29.5), (1.3, -28), (1.3, 28), (0, 29.5)], 8, TS, "black", X(-63, s * 28.2, 84, 0, pi / 2))      # the roof's rolled lip
    rbox(m, (-7, 0, 21), (162, 30, 13), 1.2, lambda a, sg, p: TS.uv("frame", 80 + p.x * .97, 7 + (p.z if a != 2 else p.y * .3)), "own_toys"); rbox(m, (71, 0, 21), (3, 50, 11), .8, sw("red"), "own_toys"); [turn(m, [(2.2, 0), (2.2, 5), (4.6, 5.6), (4.6, 7), (0, 7.6)], 14, TS, "black", X(72.5, s * 17, 21, 0, pi / 2), U_=2.) for s in (-1, 1)]
    for x in (-60, -10, 40):
        turn(m, [(1.5, -25), (1.5, 25)], 8, TS, "black", X(x, 0, 16.2, pi / 2))
        for s in (-1, 1): turn(m, [(0, -2.4), (16.4, -2.2), (16.4, -.6), (14.4, -.2), (14.4, 2.2), (12, 1.8), (2.6, 1.7), (2.2, 3.4), (0, 3.6)], 24, TS, "wheel", X(x, s * 24, 16.4, -s * pi / 2), U_=1.12)
    for s in (-1, 1): rbox(m, (-10, s * 29.2, 11.5), (106, 1., 3.4), .3, sw("yel"), "own_toys"); [turn(m, [(1.8, 0), (1.8, 2.2), (0, 2.6)], 10, TS, "black", X(x, s * 28, 11.5, -s * pi / 2), U_=2.) for x in (-60, -10, 40)]
    tw = lambda P, rr, k: [turn(m, [(rr, 0), (rr, float(np.linalg.norm(np.subtract(b, a))) + rr * .5)], 7, TS, k, np.array(M.Translation(a) @ V(np.subtract(b, a)).to_track_quat("Z", "X").to_matrix().to_4x4())) for a, b in zip(P, P[1:])]
    tw([(-87, 0, 19), (-93, 0, 18.5), (-97, 1, 15), (-101, 2, 15.5), (-102, 2.5, 20)], 1.1, "black"); [tw([(-28, s * 24, 57), (30, s * 24.2, 58.5), (60, s * 23, 56)], .7, "yel") for s in (-1, 1)]; turn(m, [(5.5, 0), (5.5, 1.2), (3, 1.4), (2.6, -1.5), (0, -1.5)], 16, TS, "yel", X(-20, -21.6, 45, pi / 2), U_=2.); q = m.P()[:, 2].min(); m.done("toy_train", .5, 28., q, (0, 0, -q))
# ================================================================ the stone under the trees
def grave_sheet():
    A = Atlas("grave", 1024, 1024)
    for k in ("front", "rear"):
        r = Rg(500, 1040, .955, (.700, .682, .622), .82); X_, Y = r.xy(); n1 = r.N(260, 5, 300 + (k == "rear")); n2 = r.N(26, 4, 302); g = r.N(2.4, 2, 303); gc, gl = grain("white_plaster_rough_01", r.h, r.w, 200, 900, 1.4, k=30, amt=.5); r.c *= gl[..., None] ** .7; r.c *= (1 + .04 * n1 + .03 * n2 + .035 * g)[..., None]; r.z = .16 * g + .22 * n2; q = random.Random(7 + (k == "rear")); hi = 1 - np.hypot(np.maximum(np.abs(X_ - 250) - 0, 0), np.maximum(Y - 780, 0)) / 250
        if k == "front":
            m = r.mask(); pk = 1 / r.k; T_ = lambda t, f, s, y, **kw: text(m, t, f, s * pk * 1.4, r.w / 2, y * pk, **{**dict(fit=330 * pk), **kw}); T_("THOMAS", "times", 62, 628); T_("EDMUND", "times", 62, 546); T_("ASHBY", "times", 62, 464); T_("1896  -  1918", "times", 42, 388); T_("Asleep", "italic", 44, 300); seg(m, 175 * pk, 366 * pk, 325 * pk, 366 * pk, 1.2)
            lf = r.mask()      # a sprig of laurel bent into a ring
            for s in (-1, 1):
                for i in range(13): a = -pi / 2 + s * (.15 + i * .215); x, y = 250 + 62 * cos(a), 800 + 62 * sin(a); t = a + s * pi / 2; [dot(lf, (x + cos(t + w) * 11) * pk, (y + sin(t + w) * 11) * pk, 10.5, 1., 3.6, t + w) for w in (-.65, .65)]
                line(m, [((250 + 62 * cos(-pi / 2 + s * a)) * pk, (800 + 62 * sin(-pi / 2 + s * a)) * pk) for a in np.linspace(.05, 2.75, 24)], .9)
            cut = np.maximum(m, lf * .8); wr = np.clip(.72 + .22 * n1 + .12 * n2, .25, 1); r.z -= blur(cut, .7) * 3.4 * wr; r.put((.42, .40, .345), blur(cut, .8) * .75 * wr); r.put((.255, .255, .215), blur(cut, .8) * ss(.0, 1.4, r.N(40, 4, 305)) * .7)
        st = r.N(24, 4, 306, st=.12); r.mul((.60, .58, .52), ss(-.2, 1.8, st + .5 * n1) * ss(200, 900, Y) * .75); r.mul((.52, .50, .46), ss(120, 20, 1040 - Y + 25 * n2) * .5)      # rain has run soot down it
        pep = r.mask(); [dot(pep, q.random() * r.w, r.h * (1 - q.random() ** 1.6 * .75), q.uniform(.8, 3.4), q.uniform(.5, 1)) for _ in range(900)]; pep = np.maximum(pep * ss(-.9, .5, n1), ss(1.0, 2.0, r.N(16, 5, 307, g=.7) + .9 * ss(500, 1040, Y) - .3) * .85); r.put((.105, .105, .095), pep * .80, .9, z=.12)
        ros = r.mask(); rim_ = r.mask()
        for _ in range(17): x, y, s = q.random() * r.w, r.h * q.random() ** .8, q.uniform(6, 29); Yp, Xp = np.mgrid[0:r.h, 0:r.w]; a = np.arctan2(Yp - y, Xp - x); d = np.hypot(Xp - x, Yp - y) / (s * (1 + .16 * np.sin(a * 5 + _) + .09 * np.sin(a * 11 + 2 * _))); ros = np.maximum(ros, ss(1.0, .86, d)); rim_ = np.maximum(rim_, np.exp(-((d - .88) / .10) ** 2))
        lobes = .5 + .5 * r.N(5, 3, 308); r.put((.560, .590, .500), ros * (.60 + .28 * lobes) * .92, .95, z=.45); r.put((.66, .69, .61), rim_ * ros * .7); r.put((.33, .36, .27), ros * ss(.5, .1, lobes) * .3)
        al = ss(230, 30, Y + 45 * n2 + 30 * n1); r.put((.225, .260, .150), al * .72, .95); r.put((.16, .15, .115), ss(75, 10, Y + 12 * n2) * .75); r.cavity(.6, 4, 2); r.c *= np.array((.66, .66, .64), f4); A.add(k, r)      # a century of weather; anything paler burns out in the sun
    return A.pack(8)
if want("gravestone"):
    GS = grave_sheet(); GS.material({"own_grave": False}); m = Me(); half = 230.; zc = 840.; arc = [(half * cos(a), zc + half * sin(a)) for a in np.linspace(0, pi, 33)]
    def ring_(o): h = half - o; return np.array([(h, 40 + 0 * o), (h, 300), (h, 580)] + [(h * cos(a), zc + h * sin(a)) for a in np.linspace(0, pi, 33)] + [(-h, 580), (-h, 300), (-h, 40)])
    prof = [(0, 24.), (1.6, 28.2), (5, 31.), (24, 31.), (28, 28.), (33, 25.6), (37, 26.6), (41, 28.), (45, 26.8), (49, 23.4), (54, 22.6)]; q = []      # double moulding round the arch, the face set back inside it
    for s in (-1, 1):
        pr = prof if s < 0 else prof[:4]; Rr = [ring_(o) for o, _ in pr]; P = np.concatenate([np.c_[r_[:, 0], np.full(len(r_), s * d), r_[:, 1]] for r_, (_, d) in zip(Rr, pr)]); n = len(Rr[0]); T = grid(len(pr), n); T = np.concatenate([T, np.array([(i, j, k) for i, j, k in geometry.tessellate_polygon([[V((*p, 0)) for p in Rr[-1]]])]) + (len(pr) - 1) * n]); e = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]); f = e[:, 1] * s < 0; T[f] = T[f][:, ::-1]; Nn = smooth(P, T); Nn[(len(pr) - 1) * n:] = (0, s, 0); m.add(P, Nn, GS.uv("front" if s < 0 else "rear", 250 - P[:, 0] * s, P[:, 2] - 40), T, "own_grave")
    r0 = ring_(0); P = np.array([(x, y, z) for x, z in r0 for y in (-24., 24.)]); T = grid(len(r0), 2); T = orient(P, T, (0, 0, 600)); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(r0, axis=0), axis=1))]); zz = np.repeat(np.where(np.arange(len(r0)) <= len(r0) // 2, np.minimum(L, 1030), np.minimum(L[-1] - L, 1030)), 2); m.add(P, None, GS.uv("rear", 30 + P[:, 1] + 25 + 330 * (P[:, 0] > 0), zz), T, "own_grave")
    st = Me().join(m, X(0, -4, 0, -.030, .046, 0))
    rbox(st, (0, 0, 30), (660, 220, 140), 13, lambda a, sg, p: GS.uv("rear", 60 + (p.x + 330) * .55 if a != 0 else 60 + (p.y + 110), 20 + (p.z + 70 if a != 2 else p.y + 230)), "own_grave", None, .92, 2, 14., 3)
    q = random.Random(12)      # grass has come up round the foot
    for i in range(150):
        a = q.random() * tau; x, y = 345 * max(-1, min(1, 1.35 * cos(a))) + q.gauss(0, 14), 125 * max(-1, min(1, 1.35 * sin(a))) + q.gauss(0, 12) ; h = q.uniform(50, 190); w = q.uniform(1.6, 3.2); d = q.random() * tau; l = h * q.uniform(.15, .8); C = [np.array((x + cos(d) * l * t ** 2, y + sin(d) * l * t ** 2, -30 + (h + 30) * (t - .22 * t ** 3))) for t in (0, .4, .75, 1)]; sd = np.array((-sin(d + .4), cos(d + .4), 0)); P = np.array([C[0] - sd * w, C[0] + sd * w, C[1] - sd * w, C[1] + sd * w, C[2] - sd * w * .7, C[2] + sd * w * .7, C[3]]); T = np.array([(0, 1, 3), (0, 3, 2), (2, 3, 5), (2, 5, 4), (4, 5, 6)]); col = q.choice(((1.2, 1.1, .74), (1.0, 1.05, .55), (1.3, 1.15, .82), (.80, .92, .45))); nn = np.tile((cos(d) * .3, sin(d) * .3, .9), (7, 1)); U = GS.uv("front", 60 + x * .1 + np.arange(7) * .4, 330 + P[:, 2] * .2); st.add(P, nn, U, T, "own_grave", col); st.add(P, nn, U, T[:, ::-1], "own_grave", col)
    st.done("gravestone", .5, 60., 0)
# ================================================================ coal, from the painted coal of the china sheet
def coal_mat():
    d = R / "game/assets/kit"; ma = bpy.data.materials.new("own_coal"); ma.use_nodes = True; ma.use_backface_culling = True; nt = ma.node_tree; b = nt.nodes["Principled BSDF"]; T = []
    for k, e in (("alb", "jpg"), ("nor", "png"), ("orm", "png")): j = bpy.data.images.load(str(d / ("china_coal_%s.%s" % (k, e)))); j.name = "coal_" + k; j.colorspace_settings.name = "sRGB" if k == "alb" else "Non-Color"; t = nt.nodes.new("ShaderNodeTexImage"); t.image = j; T.append(t)
    nt.links.new(T[0].outputs[0], b.inputs["Base Color"]); nm = nt.nodes.new("ShaderNodeNormalMap"); nt.links.new(T[1].outputs[0], nm.inputs["Color"]); nt.links.new(nm.outputs[0], b.inputs["Normal"]); sp = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(T[2].outputs[0], sp.inputs[0]); nt.links.new(sp.outputs[1], b.inputs["Roughness"]); nt.links.new(sp.outputs[2], b.inputs["Metallic"]); gt = bpy.data.node_groups["glTF Material Output"]; g = nt.nodes.new("ShaderNodeGroup"); g.node_tree = gt; nt.links.new(sp.outputs[0], g.inputs["Occlusion"])
COAL = {"band": 4, "bed": 508}
def cuv(k, u, v): return np.stack([(COAL[k] + .5 + np.clip(u, .004, .996) * 495) / 1024, (4.5 + np.clip(v, .004, .996) * 495) / 512], -1)
def nut(seed, cuts=4, bev=0.):
    """a lump of unit size, split flat along its beds, broken across them"""
    r = random.Random(seed); bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); sc = V((1, r.uniform(.72, .95), r.uniform(.55, .85))); bmesh.ops.scale(bm, vec=sc, verts=bm.verts)
    def cut(n, d): n = V(n).normalized(); g = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=n * d, plane_no=n, clear_outer=True); e = [q for q in g["geom_cut"] if isinstance(q, bmesh.types.BMEdge)]; e and bmesh.ops.edgenet_fill(bm, edges=e)
    a0 = r.random() * tau
    for i in range(cuts): a = a0 + tau * i / cuts + r.gauss(0, .3); t = r.choice((-1, 1)) * r.uniform(.25, .85); n = V((cos(a) * cos(t), sin(a) * cos(t), sin(t))); cut(n, sum(abs(n[k]) * sc[k] / 2 for k in range(3)) * r.uniform(.60, .82))
    cut((r.gauss(0, .15), r.gauss(0, .15), 1), sc.z * r.uniform(.36, .45)); bmesh.ops.dissolve_limit(bm, angle_limit=.06, verts=bm.verts, edges=bm.edges)
    if bev: bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bev, segments=1, affect="EDGES")
    bmesh.ops.triangulate(bm, faces=bm.faces[:]); P = np.array([v.co for v in bm.verts]); T = np.array([[v.index for v in f.verts] for f in bm.faces]); bm.free(); return P, orient(P, T, (0, 0, 0))
def lump(m, lib, x, s, tint, r):
    P, T = lib; Q = P[T].reshape(-1, 3); e = np.cross(Q[1::3] - Q[::3], Q[2::3] - Q[::3]); ar = np.linalg.norm(e, axis=1); e /= np.maximum(ar, 1e-12)[:, None]; U = np.zeros((len(Q), 2)); q = Q * s / 90; ou, ov = r.uniform(.42, .58), r.uniform(.42, .58)
    for i in range(len(T)): p = q[i * 3:i * 3 + 3]; n = e[i]; a = np.array((-n[1], n[0], 0)); a = a / np.linalg.norm(a) if np.linalg.norm(a) > .01 else np.array((1., 0, 0)); U[i * 3:i * 3 + 3] = cuv("bed", p[:, 0] + ou, p[:, 1] + ov) if abs(n[2]) > .72 else cuv("band", p @ a + ou, p[:, 2] / max(.6, math.sqrt(1 - n[2] ** 2)) + ov)
    N1 = np.repeat(e, 3, 0); x = x.copy(); x[:3, :3] = x[:3, :3] * s; W = Q @ x[:3, :3].T + x[:3, 3]; m.q.append([W, N1 @ (x[:3, :3] / s).T, U, np.arange(len(Q)).reshape(-1, 3), "own_coal", np.full((len(Q), 3), tint)])
def lying(P, T, r):       # turned so that one of its broad faces is underneath
    e = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]); a = np.linalg.norm(e, axis=1); n = V(e[r.choice(np.argsort(-a)[:5].tolist())]).normalized(); return np.array((M.Rotation(r.random() * tau, 4, "Z") @ n.rotation_difference(V((0, 0, -1))).to_matrix().to_4x4()))
if want("coal_heap", "coal_scatter"):
    coal_mat(); LIB = [nut(700 + i, 3) for i in range(16)]; r = random.Random(77); rk = 450.
    def pile(x, y):       # tipped down the chute, so it stands at its own angle; a shovel has been at the right side
        x, y = np.asarray(x, float), np.asarray(y, float); wv = 60 * np.sin(x / 310 + 1) + 40 * np.sin(x / 140 + y / 260) + 25 * np.sin(y / 120 + 2); d = np.hypot(np.maximum(np.abs(x + 80) - rk, 0) * .98, y) + wv * .7; h = 750 - d * math.tan(math.radians(35.5)); h = 60 * np.log1p(np.exp(np.clip(h / 60, -30, 30))); h = np.minimum(h, 715 + 20 * np.sin(x / 90)) * ss(1560, 1150, d); q = np.hypot((x - 720) / 500, (y + 820) / 520); return np.minimum(h, np.maximum(0, (q - .62) * 520))
    n = 40; ux, uy = np.meshgrid(np.linspace(-1720, 1700, n), np.linspace(-1650, 0, n // 2 + 1), indexing="ij"); hh = pile(ux, uy); P = np.stack([ux, uy, hh - 7 - 60 * ss(-110, 0, uy) - 75 * (1 - ss(45, 150, hh))], 2).reshape(-1, 3); T = orient(P, grid(n, n // 2 + 1), ((0, 0, 1),)); T = T[(hh.ravel()[T] > 25).all(1)]; Q = P[T].reshape(-1, 3); core = Me().add(Q, np.repeat(smooth(P, T)[T].mean(1), 3, 0), cuv("bed", np.tile([.1, .9, .5], len(T)), np.tile([.1, .1, .9], len(T))), np.arange(len(Q)).reshape(-1, 3), "own_coal", (.42,) * 3)
    m = Me(); grid_ = {}; cnt = 0
    def far(x, y, z, s):       # room for one more?
        i, j, k = int(x // 90), int(y // 90), int(z // 90)
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                for c in (-1, 0, 1):
                    for X0, Y0, Z0, S in grid_.get((i + a, j + b, k + c), ()):
                        if (x - X0) ** 2 + (y - Y0) ** 2 + (z - Z0) ** 2 < ((s + S) * .485) ** 2: return False
        return True
    for i in range(26000):
        x, y = r.uniform(-1650, 1650), -r.random() * 1640; h = float(pile(x, y)); s = r.uniform(130, 190) if i < 60 else r.uniform(78, 105) if i < 1500 else r.uniform(56, 78) if i < 9000 else r.uniform(40, 58)
        if h < s * .45 or y > -s * .4: continue
        if h < 90 and r.random() > h / 90: continue
        z = h - s * .22
        if not far(x, y, z, s): continue
        grid_.setdefault((int(x // 90), int(y // 90), int(z // 90)), []).append((x, y, z, s)); w = X(x, y, z, r.gauss(0, .75), r.gauss(0, .75), r.random() * tau); lump(m, LIB[r.randrange(16)], w, s, r.uniform(.82, 1.25), r); cnt += 1
    for i in range(900):       # the skirt: singles that rolled out, thinning
        a = -r.random() * pi; d = r.uniform(900, 1560) if r.random() < .75 else r.uniform(500, 1500); x, y = -80 + cos(a) * (d + 260), sin(a) * d * 1.05; h = float(pile(x, y)); s = r.choice((r.uniform(22, 45), r.uniform(28, 66)))
        if h > 40 or y > -s or abs(x) > 1690 or y < -1880 or r.random() < ((d - 900) / 760) ** 1. or not far(x, y, 0, s * .8): continue
        k = LIB[r.randrange(16)]; w = lying(*k, r); zb = (k[0] @ w[:3, :3].T)[:, 2].min() * s; w[:3, 3] = (x, y, h * .6 - zb - 1); grid_.setdefault((int(x // 90), int(y // 90), 0), []).append((x, y, 0, s * .8)); lump(m, k, w, s, r.uniform(.8, 1.2), r)
    m.join(core); log("coal lumps", cnt, m.n()); m.cull(1500., 7, up=.12); flat(m, "slack", 0, -1025, 2.4, nx=6, ny=4); m.done("coal_heap", .80, 130., 0)
    m = Me(); LB = [nut(740 + i, 5 + i % 3, .035) for i in range(9)]; grid_ = {}; k0 = 0
    for i in range(400):
        a = r.random() * tau; d = abs(r.gauss(0, 260)); s = r.uniform(88, 120) if k0 < 2 else r.uniform(48, 74) if k0 < 9 else r.uniform(18, 46); x, y = cos(a) * d, sin(a) * d
        if d > 560 or not far(x, y, 0, s * 1.15): continue
        k = LB[r.randrange(9)] if s > 34 else LIB[r.randrange(16)]; w = lying(*k, r); zb = (k[0] @ w[:3, :3].T)[:, 2].min() * s; w[:3, 3] = (x, y, -zb - .8); grid_.setdefault((int(x // 90), int(y // 90), 0), []).append((x, y, 0, s * 1.15)); lump(m, k, w, s, r.uniform(.85, 1.2), r); k0 += 1
        if k0 >= 30: break
    flat(m, "slack2", 0, 0, 2.2); m.cull(600., 30, up=.0).done("coal_scatter", .6, 60., 0)
def export():
    bpy.ops.object.select_all(action="SELECT"); bpy.ops.export_scene.gltf(filepath=os.environ.get("OUT", str(R / "game/assets/kit/debris.glb")), export_format="GLB", export_materials="EXPORT", export_yup=True, export_animations=False, export_image_format="AUTO", export_vertex_color="ACTIVE", export_all_vertex_colors=False, export_tangents=False); log("done")
export()
