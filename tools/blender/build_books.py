"""Books, papers, post, cardboard and shoes the Ashbys left behind -> game/assets/kit/books.glb
blender -b --factory-startup -P tools/blender/build_books.py -- [set,set]      sets: book paper news card shoe (textures), geo (pieces); no names = all
Pages, spines, covers, addresses and box print are typeset here from fonts on the machine; every name, title and firm is made up.
Five painted atlases (own_book, own_paper, own_news, own_card, own_shoe). Hard things are dropped with rigid bodies, sheets are bent over
whatever lies under them (thin plate on an obstacle), so nothing passes through anything. Z up, metres, floor at 0. $BOOKS_CACHE keeps the paintings."""
import bpy, blf, imbuf, bmesh, math, random, pathlib, os, sys, time, json, struct
import numpy as np
from mathutils import Vector as V, Matrix as M, Euler, noise
from mathutils.bvhtree import BVHTree
R = pathlib.Path(__file__).resolve().parents[2]; T0 = time.time(); pi = math.pi; F32 = np.float32
CACHE = os.environ.get("BOOKS_CACHE", "/tmp/books_cache"); os.makedirs(CACHE, exist_ok=True)
ARG = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []; ONLY = ARG[0].split(",") if ARG else ["book", "paper", "news", "card", "shoe", "geo"]
bpy.ops.wm.read_factory_settings(use_empty=True)
def log(*a): print("%5.0fs" % (time.time() - T0), *a, flush=True)
# ==== noise =========================================================================================================================
def rs(seed): return np.random.default_rng(seed)
def up(g, h, w):      # smooth enlargement of a small grid
    def ax(a, n):
        k = a.shape[0] - 3; t = np.linspace(0, k, n, endpoint=False); i = t.astype(int); f = (t - i).astype(F32).reshape(-1, *[1] * (a.ndim - 1)); p0, p1, p2, p3 = a[i], a[i + 1], a[i + 2], a[i + 3]
        return p1 + .5 * f * (p2 - p0 + f * (2 * p0 - 5 * p1 + 4 * p2 - p3 + f * (3 * (p1 - p2) + p3 - p0)))
    return ax(ax(g, h).swapaxes(0, 1), w).swapaxes(0, 1)
def nz(h, w, cy, cx=None, seed=0, o=1, gain=.5):      # value noise -1..1, cells in pixels
    cx = cx or cy; out = np.zeros((h, w), F32); a = 1.; s = 0; r = rs(seed)
    for k in range(o):
        gy, gx = max(1, int(round(h / cy))), max(1, int(round(w / cx))); out += a * up((r.random((gy + 3, gx + 3)) * 2 - 1).astype(F32), h, w); s += a; a *= gain; cy = max(1., cy / 2); cx = max(1., cx / 2)
    return out / s
def sm(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def blur(a, k):
    if k < 1: return a
    k = int(k)
    for ax in (0, 1):
        for _ in range(2): p = np.pad(a, [(k + 1, k) if i == ax else (0, 0) for i in range(a.ndim)], mode='edge').cumsum(ax, dtype=np.float64); n = a.shape[ax]; a = ((np.take(p, range(2 * k + 1, 2 * k + 1 + n), ax) - np.take(p, range(0, n), ax)) / (2 * k + 1)).astype(F32)
    return a
def lum(c): return c @ np.array([.3, .59, .11], F32)
# ==== type ==========================================================================================================================
SY = "/System/Library/Fonts/"; SU = SY + "Supplemental/"; _F = {}; _W = {}
FN = dict(bask=SU + "Baskerville.ttc", bod=SU + "Bodoni 72.ttc", bodsc=SU + "Bodoni 72 Smallcaps Book.ttf", cas=SU + "BigCaslon.ttf", coch=SU + "Cochin.ttc", tnr=SU + "Times New Roman.ttf", tnrb=SU + "Times New Roman Bold.ttf", tnri=SU + "Times New Roman Italic.ttf", geo=SU + "Georgia.ttf", geob=SU + "Georgia Bold.ttf", clar=SU + "SuperClarendon.ttc", rock=SU + "Rockwell.ttc", fut=SU + "Futura.ttc", gill=SU + "GillSans.ttc",
          cop=SU + "Copperplate.ttc", typ=SU + "AmericanTypewriter.ttc", cour=SU + "Courier New.ttf", courb=SU + "Courier New Bold.ttf", brad=SU + "Bradley Hand Bold.ttf", snell=SU + "SnellRoundhand.ttc", sav=SU + "Savoye LET.ttc", sign=SU + "SignPainter.ttc", mark=SY + "MarkerFelt.ttc", dinc=SU + "DIN Condensed Bold.ttf", imp=SU + "Impact.ttf", brush=SU + "Brush Script.ttf", did=SU + "Didot.ttc", ari=SU + "Arial.ttf", arib=SU + "Arial Bold.ttf", arin=SU + "Arial Narrow.ttf", arinb=SU + "Arial Narrow Bold.ttf", eng=SU + "Academy Engraved LET Fonts.ttf", acan=SU + "Hoefler Text.ttc", note=SY + "Noteworthy.ttc", mono=SY + "Courier.ttc")
def fnt(n):
    if n not in _F: i = blf.load(FN[n]); assert i >= 0, n; _F[n] = i
    return _F[n]
def tw(s, f, px):
    k = (s, f, round(px, 2))
    if k not in _W: i = fnt(f); blf.size(i, px); _W[k] = blf.dimensions(i, s)[0] if s.strip() else px * .25 * len(s)
    return _W[k]
class Ink:
    """a layer of type on a page: millimetres, from the top left corner"""
    def __init__(s, w, h, k): s.X, s.Y = max(1, int(round(w * k))), max(1, int(round(h * k))); s.w, s.h, s.k = w, h, k * 2; s.nx, s.ny = s.X * 2, s.Y * 2; s.b = imbuf.new((s.nx, s.ny))      # twice as fine, so the letters sit where they should
    def put(s, x, y, t, f="tnr", e=3.5, al="l", sp=0.):      # y = baseline, e = size in mm
        px = e * s.k; i = fnt(f); W = tw(t, f, px) + sp * s.k * max(0, len(t) - 1); X = x * s.k - (W / 2 if al == "c" else W if al == "r" else 0); blf.size(i, px); blf.color(i, 1, 1, 1, 1)
        with blf.bind_imbuf(i, s.b):
            if sp:
                for ch in t: blf.position(i, X, s.ny - y * s.k, 0); blf.draw_buffer(i, ch); X += (tw(ch + "n", f, px) - tw("n", f, px) if ch != " " else px * .28) + sp * s.k
            else: blf.position(i, X, s.ny - y * s.k, 0); blf.draw_buffer(i, t)
        return W / s.k
    def fit(s, x, y, w, t, f, e, al="c"):      # shrink to a width
        q = tw(t, f, e * s.k) / s.k; e = min(e, e * w / max(q, .01)); s.put(x, y, t, f, e, al); return e
    def para(s, x, y, w, t, f="tnr", e=3.5, ld=4.2, ind=4., just=True, y1=1e9, rag=0., r=None):      # returns the next baseline
        i = fnt(f); px = e * s.k; sw = px * .26
        for p in t.split("\n"):
            ws = p.split(); k = 0; first = True
            while k < len(ws):
                if y > y1: return y
                x0 = x + (ind if first else 0); W = (w - (ind if first else 0)) * s.k; l = [ws[k]]; q = tw(ws[k], f, px); k += 1
                while k < len(ws) and q + sw + tw(ws[k], f, px) <= W: q += sw + tw(ws[k], f, px); l.append(ws[k]); k += 1
                g = sw + ((W - q) / (len(l) - 1) if just and k < len(ws) and len(l) > 1 and (W - q) < W * .4 else 0); X = x0 * s.k; blf.size(i, px); blf.color(i, 1, 1, 1, 1)
                with blf.bind_imbuf(i, s.b):
                    for wd in l: blf.position(i, X, s.ny - (y + (r.gauss(0, rag) if r else 0)) * s.k, 0); blf.draw_buffer(i, wd); X += tw(wd, f, px) + g
                y += ld; first = False
            if not ws: y += ld
        return y
    def rule(s, x, y, w, h): s._x().append((x, y, w, h))
    def _x(s):
        if not hasattr(s, "r"): s.r = []
        return s.r
    def cov(s):
        with s.b.with_buffer() as m: a = np.array(m)[::-1, :, 0].astype(F32) / 255
        for x, y, w, h in getattr(s, "r", []): a[max(0, int(round(y * s.k))):max(int(round((y + h) * s.k)), int(round(y * s.k)) + 1), max(0, int(round(x * s.k))):max(int(round((x + w) * s.k)), int(round(x * s.k)) + 1)] = 1
        return a.reshape(s.Y, 2, s.X, 2).mean((1, 3))
# ==== a painted patch: colour, height (m), roughness, metal, hollow ===================================================================
class Pt:
    def __init__(s, w, h, k, col, ro=.85, seed=0):      # w, h in mm, k pixels per mm
        s.w, s.h, s.k, s.seed = w, h, k, seed; s.nx, s.ny = int(round(w * k)), int(round(h * k)); s.c = np.ones((s.ny, s.nx, 3), F32) * np.array(col, F32); s.z = np.zeros((s.ny, s.nx), F32); s.ro = np.full((s.ny, s.nx), ro, F32); s.me = np.zeros((s.ny, s.nx), F32); s.ao = np.ones((s.ny, s.nx), F32)
        s.x, s.y = np.meshgrid((np.arange(s.nx, dtype=F32) + .5) / k, (np.arange(s.ny, dtype=F32) + .5) / k)
    def n(s, mm, o=3, q=0, mx=None, gain=.5): s.seed += 7; return nz(s.ny, s.nx, mm * s.k, (mx or mm) * s.k, s.seed + q, o, gain)
    def mix(s, col, a): a = np.clip(a, 0, 1)[..., None]; s.c = s.c * (1 - a) + np.array(col, F32) * a; return s
    def mul(s, col, a): a = np.clip(a, 0, 1)[..., None]; s.c = s.c * (1 - a + np.array(col, F32) * a); return s
    def ink(s, i, col=(.15, .13, .12), a=.88, wear=.25, mm=6, dz=0., bleed=0.):
        c = i.cov()[:s.ny, :s.nx]
        if bleed: c = np.maximum(c, blur(c, bleed * s.k) * .9)
        c = c * (1 - wear * sm(-.1, .6, s.n(mm, 4))); s.mix(col, c * a); s.z += c * dz; return c
    def pic(s, x, y, w, h, im, gray=None, tint=(1, 1, 1), grain=.05, dots=0.):      # a photograph fitted (cropped) into a box
        i0, j0, i1, j1 = [int(round(q * s.k)) for q in (x, y, x + w, y + h)]; i1, j1 = min(i1, s.nx), min(j1, s.ny); nx, ny = i1 - i0, j1 - j0; H, W = im.shape[:2]; q = min(W / nx, H / ny); X = ((np.arange(nx) + .5 - nx / 2) * q + W / 2).clip(0, W - 1).astype(int); Y = ((np.arange(ny) + .5 - ny / 2) * q + H / 2).clip(0, H - 1).astype(int)
        b = blur(im, max(0, q * .5))[Y][:, X]
        if gray is not None:      # ink on paper: gray = strength
            l = np.clip((lum(b) - .04) / .86, 0, 1); l = np.clip(l + rs(s.seed + 5).normal(0, grain, l.shape), 0, 1)[..., None]; old = s.c[j0:j1, i0:i1]; s.c[j0:j1, i0:i1] = old * (1 - gray + gray * (np.array([.16, .145, .13], F32) * (1 - l) + l))
        else: s.c[j0:j1, i0:i1] = np.clip(b * np.array(tint, F32) + rs(s.seed + 5).normal(0, grain, b.shape[:2])[..., None], .02, 1)
        return s
    def edge(s): return np.minimum(np.minimum(s.x, s.w - s.x), np.minimum(s.y, s.h - s.y))
    def tide(s, cx, cy, r, a=.35, rim=2.):      # an old water stain with its darker rim
        d = np.hypot(s.x - cx, (s.y - cy)) - r * (1 + .30 * s.n(r * .9, 4)); s.mul((.80, .68, .50), a * sm(1.5, -2, d)); s.mul((.55, .40, .25), a * 1.1 * np.exp(-((d + rim * .5) / rim) ** 2)); s.z += .00002 * sm(2, -2, d) * s.n(12, 3); return s
    def crease(s, x0, y0, x1, y1, w=.5, h=.00025, dark=.25, jit=.4):      # a sharp fold: raised ridge, rubbed or dirty line
        dx, dy = x1 - x0, y1 - y0; L = math.hypot(dx, dy); d = ((s.x - x0) * dy - (s.y - y0) * dx) / L + jit * s.n(18, 3); t = ((s.x - x0) * dx + (s.y - y0) * dy) / L; m = sm(-1, 1, t) * sm(L + 1, L - 1, t); s.z += h * np.exp(-(d / (w * 1.6)) ** 2) * m; s.mul((.62, .52, .40), dark * np.exp(-(d / w) ** 2) * m * (.6 + .6 * s.n(5, 2))); return s
    def old(s, brown=.6, band=16, fox=.5, dirt=.3):      # how paper ages: from the edge inward, foxing, hands
        d = s.edge() + s.n(50, 3) * 9 + s.n(9, 3) * 2; s.mul((.80, .66, .47), brown * np.exp(-np.maximum(d, 0) / band)); s.mul((.95, .92, .86), .6 * sm(-.3, .6, s.n(70, 3)))
        f = s.n(3.2, 4); s.mul((.76, .58, .38), fox * .6 * sm(.34, .75, f) * sm(-.1, .5, s.n(45, 2))); s.mul((.72, .68, .61), dirt * sm(-.1, .8, s.n(24, 6, gain=.65)) * .7); s.c *= (1 + .045 * s.n(.5, 2))[..., None]; s.z += .000012 * s.n(.6, 2) + .00006 * s.n(14, 3); return s
class Atlas:
    def __init__(s, name, W, H, nd=1, od=2, bg=(.4, .35, .28)): s.name, s.W, s.H, s.nd, s.od = name, W, H, nd, od; s.a = np.ones((H, W, 3), F32) * np.array(bg, F32); s.n = np.zeros((H, W, 3), F32); s.n[...] = (.5, .5, 1); s.o = np.ones((H, W, 3), F32) * np.array([1, .85, 0], F32); s.x = s.y = s.rh = 0; s.cells = {}
    def add(s, key, p, pad=4):
        w, h = p.nx + pad * 2, p.ny + pad * 2
        if s.x + w > s.W: s.x = 0; s.y += s.rh; s.rh = 0
        if s.y + h > s.H: raise SystemExit("atlas %s full at %s (%d+%d)" % (s.name, key, s.y, h))
        e = lambda a: np.pad(a, [(pad, pad), (pad, pad)] + [(0, 0)] * (a.ndim - 2), mode='edge'); q = (slice(s.y, s.y + h), slice(s.x, s.x + w)); gy, gx = np.gradient(p.z, .001 / p.k) if not hasattr(p, 'g') else p.g; nr = np.stack([-gx, gy, np.ones_like(gx)], -1); nr /= np.linalg.norm(nr, axis=-1, keepdims=True)      # rows run down, V runs up
        s.a[q] = e(p.c); s.n[q] = e(nr * .5 + .5); s.o[q] = e(np.stack([p.ao, p.ro, p.me], -1)); s.cells[key] = [s.x + pad, s.y + pad, p.nx, p.ny, p.w, p.h]; s.x += w; s.rh = max(s.rh, h)
    def save(s):
        def dn(a, k): return a if k == 1 else a[:s.H // k * k, :s.W // k * k].reshape(s.H // k, k, s.W // k, k, 3).mean((1, 3))
        for t, a, k, q in (("albedo", s.a, 1, 93), ("normal", s.n, s.nd, 95), ("orm", s.o, s.od, 90)): jpg(dn(a, k), f"{CACHE}/{s.name}_{t}.jpg", q)
        json.dump({"W": s.W, "H": s.H, "c": s.cells}, open(f"{CACHE}/{s.name}.json", "w")); log(s.name, "rows used", s.y + s.rh, "of", s.H)
def jpg(a, f, q=92):
    h, w = a.shape[:2]; i = bpy.data.images.new("t", w, h, alpha=False); i.colorspace_settings.name = 'Non-Color'; b = np.ones((h, w, 4), F32); b[..., :3] = np.clip(a[::-1], 0, 1); i.pixels.foreach_set(b.ravel()); i.file_format = 'JPEG'; i.filepath_raw = f; i.save(filepath=f, quality=q); bpy.data.images.remove(i)
def img(f):      # sRGB values as painted, top row first
    i = bpy.data.images.load(str(f)); i.colorspace_settings.name = 'Non-Color' if not i.is_float else i.colorspace_settings.name; w, h = i.size; a = np.empty(w * h * 4, F32); i.pixels.foreach_get(a); bpy.data.images.remove(i); return a.reshape(h, w, 4)[::-1, :, :3].copy()
# ==== photographs for the covers and the paper: views out of the skies on disk, still lifes of the house's own furniture =================
def photos():
    P = {}; SK = {"hill": ("autumn_hill_view", ((20, 2, 62), (110, 0, 50), (200, 3, 60), (290, 0, 55))), "pine": ("misty_pines", ((0, 4, 60), (90, 2, 55), (180, 6, 60), (270, 3, 60))), "snow": ("rural_winter_roadside", ((0, 3, 60), (90, 2, 55), (180, 3, 60), (270, 2, 55)))}
    for k, (f, vs) in SK.items():
        e = None
        for q, (yaw, pit, fov) in enumerate(vs):
            n = f"{k}{q}"; p = f"{CACHE}/ph_{n}.jpg"
            if not os.path.exists(p):
                if e is None: i = bpy.data.images.load(str(R / f"game/assets/hdri/{f}.hdr")); w, h = i.size; e = np.empty(w * h * 4, F32); i.pixels.foreach_get(e); e = e.reshape(h, w, 4)[::-1, :, :3].copy(); bpy.data.images.remove(i)
                nx, ny = 720, 900; t = math.tan(math.radians(fov / 2)); X, Y = np.meshgrid(np.linspace(-t, t, nx), np.linspace(t * ny / nx, -t * ny / nx, ny)); a, b = math.radians(yaw), math.radians(pit); d = np.stack([X, Y * math.cos(b) + math.sin(b), math.cos(b) - Y * math.sin(b)], -1); d /= np.linalg.norm(d, axis=-1, keepdims=True); lo = np.arctan2(d[..., 0], d[..., 2]) + a; la = np.arcsin(d[..., 1])
                u = (lo / (2 * pi) % 1) * e.shape[1]; v = (.5 - la / pi) * e.shape[0]; c = e[np.clip(v, 0, e.shape[0] - 1).astype(int), u.astype(int) % e.shape[1]]; c = c / (np.percentile(lum(c), 92) + 1e-6) * .85; c = c * (1 + c / 4) / (1 + c); jpg(np.where(c < .0031308, c * 12.92, 1.055 * np.clip(c, 0, 9) ** (1 / 2.4) - .055), p)
            P[n] = img(p)
    ST = [("tea", ["tea_set_01"], .5, 30), ("phone", ["vintage_telephone_wall_clock"], .6, 10), ("camera", ["Camera_01"], .4, 40), ("rocker", ["Rockingchair_01"], .8, 35), ("chess", ["chess_set"], .5, 40), ("clock", ["mantel_clock_01"], .5, 25), ("uke", ["Ukulele_01"], .5, 30), ("chair", ["ArmChair_01"], .8, 30), ("tv", ["Television_01"], .7, 30), ("lamp", ["vintage_oil_lamp"], .5, 20), ("wheel", ["spinning_wheel_01"], .8, 40), ("basket", ["wicker_basket_01"], .6, 30)]
    for n, ms, ex, yaw in ST:
        p = f"{CACHE}/ph_{n}.jpg"
        if not os.path.exists(p):
            sc = bpy.data.scenes.new(n); bpy.context.window.scene = sc; f = R / f"game/assets/models/{ms[0]}/{ms[0]}.gltf"
            if not f.exists(): log("no model", f); continue
            bpy.ops.import_scene.gltf(filepath=str(f)); ob = [o for o in sc.objects if o.type == 'MESH']; bpy.context.view_layer.update(); c = np.array([(o.matrix_world @ V(b))[:] for o in ob for b in o.bound_box]); lo, hi = c.min(0), c.max(0); L = float(np.linalg.norm(hi - lo)); mid = V((lo + hi) / 2)
            me = bpy.data.meshes.new("fl"); q = L * 14; pr = [(-q, 0), (L * 1.4, 0), (L * 2.0, L * .25), (L * 2.3, L * .9), (L * 2.4, q)]; me.from_pydata([(x, y, z + lo[2]) for y, z in pr for x in (-q, q)], [], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(4)]); fo = bpy.data.objects.new("fl", me); sc.collection.objects.link(fo); mt = bpy.data.materials.new("fl"); mt.use_nodes = True; bs = next(x for x in mt.node_tree.nodes if x.type == 'BSDF_PRINCIPLED'); r = random.Random(n); bs.inputs["Base Color"].default_value = (*[r.uniform(.12, .55) for _ in range(3)], 1); bs.inputs["Roughness"].default_value = .8; me.materials.append(mt)
            la = bpy.data.lights.new("k", 'AREA'); la.size = L * .7; la.energy = 60 * L * L; lo_ = bpy.data.objects.new("k", la); lo_.location = mid + V((-L * 1.2, -L * 1.0, L * 1.4)); lo_.rotation_euler = (mid - lo_.location).to_track_quat('-Z', 'Y').to_euler(); sc.collection.objects.link(lo_); w = bpy.data.worlds.new("w"); w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.5, .55, .65, 1); w.node_tree.nodes["Background"].inputs[1].default_value = .25; sc.world = w
            ca = bpy.data.cameras.new("c"); ca.lens = 70; co = bpy.data.objects.new("c", ca); a = math.radians(yaw); co.location = mid + V((math.sin(a) * L * 2.2, -math.cos(a) * L * 2.2, L * .7)); co.rotation_euler = (mid + V((0, 0, L * .10)) - co.location).to_track_quat('-Z', 'Y').to_euler(); ca.dof.use_dof = True; ca.dof.focus_distance = (co.location - mid).length - L * .2; ca.dof.aperture_fstop = 2.8; sc.collection.objects.link(co); sc.camera = co
            sc.render.engine = 'CYCLES'; sc.cycles.samples = 48; sc.cycles.use_denoising = True; sc.render.resolution_x = 600; sc.render.resolution_y = 750; sc.view_settings.view_transform = 'AgX'; sc.render.image_settings.file_format = 'JPEG'; sc.render.filepath = p; bpy.ops.render.render(write_still=True, scene=n); bpy.context.window.scene = bpy.data.scenes[0]
            for o in list(sc.objects): bpy.data.objects.remove(o)
            bpy.data.scenes.remove(sc); log("photo", n)
        P[n] = img(p)
    for n in ("cora", "edmund", "ruth_old", "ruth_young", "thomas"): P[n] = img(R / f"game/assets/generated/portrait_{n}.png")
    return P
# ==== words (all made up here) ========================================================================================================
NOVEL = """The rain had not let up since the ferry, and by the time the carter set them down at the gate the lane was running like a brook.|She counted the windows, as she always did, and there was one more lit than there ought to have been.|Nobody at the mill would speak of it before the dinner whistle.|He kept the key on a bootlace round his neck, where the doctor's widow could not help but see it.|It was a plain room, with a plain bed, and a chair that had been mended by somebody who did not know how.|"You will want the lamp," said Mrs. Orrin, "and you will want it trimmed before dark, not after."|All that winter the river talked under the ice.|There are people who can sit in a silent house and hear only silence; Hannah was not one of them.|The letter lay on the hall table for nine days, and each of them walked round it.|He had walked from the junction, eleven miles, with his good shoes tied over his shoulder.|In the orchard the ladders were still standing in the trees, just as the pickers had left them.|She did not cry then, nor at the station, nor for some years afterwards.|"That is not a thing one asks a miller," he said, and went on cutting the bread.|The clock on the landing had been wrong for so long that the household had learned to add twenty minutes.|By the second week they had stopped setting a place for him.|Snow came down off the Notch in the night and by morning the wall was gone.|What he remembered best was the smell of wet wool and lamp oil, and his mother's hand flat on the door.|The boy looked at the river, and at the bridge, and then very carefully at nothing.|It had been a good farm once, and in certain lights it was a good farm still.|Old Merrill took off his hat to the horse, which was more than he had done for the minister.|She folded the sheet in half, and in half again, until it was no bigger than a prayer card.|From the attic one could see the whole of the valley, and be seen by none of it.|"I never said he was dead," Aunt Lavinia replied. "I said that he was not expected."|There was a light rain, and somewhere a gate that nobody had latched.|They ate in the kitchen after that, with the door shut and the good plates in the cupboard.|He wound his watch, set it by the noon train, and wound it again.|The house settled at night the way a cow settles, with a good deal of sighing.|Three of the hives had failed, and the fourth was so loud that you could hear it from the road.|"If you go now," she told him, "you will be there before the mail, and nobody need know who came first."|It takes a long time to learn a staircase, but she had been given a long time.|The schoolmaster wrote it on the slate, looked at it, and rubbed it out with his sleeve.|So they buried the box, and said the words, and went home by different roads.|At the turning he looked back, and the lamp was there, no larger than a seed.|A man may be sorry for a thing and glad of it on the same afternoon.|She had her father's way of closing a book, as if there were something asleep in it.|The wind went round to the north and stayed there until March.""".split("|")
NEWS = """The Selectmen met on Tuesday evening and voted {n} dollars toward the repair of the {p} bridge.|Mr. and Mrs. {a} of {p} are receiving congratulations on the birth of a daughter.|The {b} Mill will run a full week for the first time since {m}, the superintendent said yesterday.|Fire of unknown origin destroyed the barn of {a} on the {p} road late Friday, with a loss of {n} dollars and nine head of stock.|{a} has returned from a visit to a brother in Troy, who is much improved.|Snow to a depth of {k} inches was measured at the depot Thursday morning, and the up train was {k} hours late.|The ladies of the {p} church will serve a chicken pie supper on Saturday; adults forty cents, children half.|No one was injured, although the window of {b} & Son was broken and a quantity of hats was spoiled.|"We shall open in the spring, water or no water," said {a}, who has charge of the work.|Butter was firm at the creamery this week and eggs were in short supply.|The Board of Health asks that all wells below the {p} dam be boiled until further notice.|A handsome clock has been presented to {a}, who retires after {k} years as station agent.|The Road Commissioner wishes it known that the {p} hill is closed to motor traffic until the mud is out.|{a}, aged {n2}, a lifelong resident of {p}, died at home on Monday after a long illness.|Burial was in the {p} cemetery, the Rev. {a} officiating.|The potato crop is the best in {k} years, but there are no cars to carry it.|A deer entered the {b} dry goods store by the front door on Wednesday and left by the same way.|School closes on Friday at noon and the scholars are said to be bearing up well.|A reward is offered for the return of a brown mare, blind of the left eye, answering to Duchess.|The Grange will hold its regular meeting at {k2} o'clock, with a paper on bees by {a}.|Work on the new telephone line has reached the {p} schoolhouse and will go on when the frost allows.|{a} fell from a load of hay last week and is resting comfortably.|Counsel for the {b} Company asked for a delay of {k} weeks, which was granted.|The river rose {k} feet between noon and midnight and carried away the footbridge at {p}.|Members are reminded that dues for the year are payable to {a} at the bank.|It is understood that the State will bear one half of the cost.|The house on Mill Road has been shut since {m}, and callers are asked not to trouble the family.|A large number attended and a pleasant evening was had by all.""".split("|")
PPL = ["Orrin Tuttle", "Mrs. Lottie Beamis", "Amos Pruitt", "Hiram Colby Stearns", "Eunice Varnum", "Dr. W. L. Pell", "Asa Goodenow", "Miss Delia Marsh", "Horace Whitlow", "Clement Durkee", "Ida Pomfret", "Judge Ansel Rowe", "Walter Coyle", "Mrs. J. T. Leavitt", "Everett Sawtell"]; PLC = ["Harrow's End", "East Merrow", "Coldwater", "North Notch", "Pell's Mills", "Tamsworth", "Sable Corner", "Upper Gilead"]; BIZ = ["Harrow Woolen", "Coldwater", "Durkee", "Sawtell", "Merrow Valley", "Pomfret"]; MON = ["January", "last April", "October", "the thaw", "Thanksgiving", "August"]
def say(pool, r, n):
    o = []; last = []
    while len(o) < n:
        q = r.choice(pool)
        if q in last: continue
        last = (last + [q])[-14:]; o.append(q.format(n=r.choice(["200", "1,400", "350", "2,600", "80"]), n2=r.randint(61, 97), k=r.choice(["three", "six", "nine", "eleven", "fourteen", "twenty"]), k2=r.choice(["seven", "eight"]), a=r.choice(PPL), p=r.choice(PLC), b=r.choice(BIZ), m=r.choice(MON)) if "{" in q else q)
    return o
def pars(pool, r, n, a=2, b=5): s = say(pool, r, n); o = []; i = 0; return "\n".join(iter(lambda: (o.append(0), " ".join(s[sum(o[:-1]):sum(o[:-1]) + o.__setitem__(-1, r.randint(a, b)) or sum(o)]))[1], ""))
def pars(pool, r, n, a=2, b=5):
    s = say(pool, r, n); o = []
    while s: k = r.randint(a, b); o.append(" ".join(s[:k])); s = s[k:]
    return "\n".join(o)
# ==== own_book: twenty cases laid flat (back, joint, spine, joint, front) and the page edges ==========================================
COL = dict(navy=(.16, .20, .31), green=(.17, .27, .21), maroon=(.36, .13, .13), brown=(.35, .24, .16), tan=(.58, .46, .31), blue=(.33, .40, .45), red=(.50, .16, .13), black=(.13, .12, .12), olive=(.33, .33, .20), cream=(.70, .62, .47), slate=(.28, .30, .31), rust=(.52, .29, .16)); GILT = (.66, .50, .22)
#        key    w    h    t  colour  cloth    title                          author               publisher          style
BOOKS = [("b00", 152, 229, 38, "navy", "weave", "THE NOTCH|ROAD", "SILAS BURBANK", "CORLISS & HALE", "gilt"), ("b01", 137, 203, 30, "maroon", "weave", "THE DYER'S|SEVENTH|SON", "M. A. TOLLIVER", "HALLAM", "gilt"), ("b02", 159, 241, 44, "brown", "leather", "HOUSEHOLD|PHYSIC", "L. AMORY PIKE, M.D.", "WHITLOW", "bands"), ("b03", 127, 187, 24, "green", "rib", "THE ORCHARD|IN WINTER", "ADELA CRANE MOFFAT", "CORLISS & HALE", "gilt"),
         ("b04", 137, 203, 33, "tan", "weave", "WEIRS AND|WATER-|WHEELS", "J. H. PENHALLOW", "STRAND", "ink"), ("b05", 127, 190, 19, "red", "weave", "Wayside Botany", "C. Lyle", "HALLAM", "down"), ("b06", 152, 229, 28, "slate", "weave", "GLASS HARBOR", "Irene Colby", "MARL & FINCH", "jacket"), ("b07", 146, 216, 36, "black", "leather", "SERMONS|FOR|SHORT DAYS", "REV. A. THACKETT", "TRACT HOUSE", "bands"),
         ("b08", 137, 203, 26, "blue", "weave", "THE CLOCK AT|MERROW HOUSE", "D. FINCH-HALE", "HALLAM", "gilt"), ("b09", 152, 235, 40, "olive", "rib", "ACROSS THE|GRAND PLATEAU|BY SLEDGE", "CAPT. R. STANNARD", "CORLISS & HALE", "gilt"), ("b10", 127, 187, 32, "rust", "weave", "COLLECTED|VERSES", "HESTER VANE ALLARD", "STRAND", "label"), ("b11", 152, 222, 22, "green", "weave", "Poultry for Profit & Pleasure", "N. Goss", "FARM PRESS", "down"),
         ("b12", 137, 203, 29, "cream", "weave", "NIGHT TRAIN|TO SAVOY", "Paul Marchetti", "MARL & FINCH", "jacket"), ("b13", 159, 241, 30, "maroon", "ledger", "LEDGER|1911", "HARROW WOOLEN MILL", "", "ledger"), ("b14", 127, 187, 27, "navy", "rib", "WHAT THE|MILLER KNEW", "G. ALDER", "HALLAM", "gilt"), ("b15", 137, 203, 21, "brown", "weave", "Elements of Arithmetic", "Whitlow & Strand", "STRAND", "down"),
         ("b16", 146, 216, 34, "red", "weave", "THE YOUNG|WIRELESS|BUILDER", "T. ACKLEY", "FARM PRESS", "ink"), ("b17", 137, 208, 37, "slate", "rib", "A HILL FARM|ALMANACK", "E. WARRENDER", "WHITLOW", "gilt"), ("b18", 127, 187, 18, "tan", "weave", "Letters to a Sister", "R. Orne", "HALLAM", "down"), ("b19", 152, 229, 31, "green", "weave", "THE LAST|OF THE ICE", "Agnes Thorley", "MARL & FINCH", "jacket")]
BD = {b[0]: b for b in BOOKS}; JG = 7.
def arc_len(t): return t * 1.075      # spine rises 0.17 of the thickness
def paint_books(P):
    A = Atlas("own_book", 4096, 4096, 1, 2); K = 2.85
    for bi, (key, w, h, t, cn, cloth, title, author, pub, style) in enumerate(sorted(BOOKS, key=lambda b: -b[2])):
        r = random.Random(key); S = arc_len(t); W = 2 * w + 2 * JG + S; xs = w + JG; xc = xs + S / 2; xf = xs + S + JG; base = np.array(COL[cn], F32); jk = style == "jacket"; p = Pt(W, h, K, base, .78, 100 + bi * 50); X, Y = p.x, p.y
        sp = sm(xs - 3, xs + 1, X) * sm(xs + S + 3, xs + S - 1, X); hinge = np.minimum(abs(X - (xs - JG / 2)), abs(X - (xs + S + JG / 2)))
        d_out = np.minimum(np.minimum(Y, h - Y), np.minimum(X, W - X)); cor = np.minimum(np.hypot(np.minimum(X, W - X), Y), np.hypot(np.minimum(X, W - X), h - Y)); cap = np.where((X > xs) & (X < xs + S), np.minimum(Y, h - Y), 99.)
        gold = lambda i, a=1., wear=.5, col=GILT, dz=-.00011: _gild(p, i, a, wear, col, dz)
        if jk:      # printed paper jacket: a picture front, plain spine band, chipped at the head
            pic, tint = {"b06": ("hill2", (.62, .80, .95)), "b12": ("snow2", (1.05, .86, .62)), "b19": ("pine1", (.80, .95, 1.05))}[key]; b2 = {"b06": (.11, .17, .23), "b12": (.62, .17, .11), "b19": (.80, .76, .64)}[key]; p.c[:] = b2
            p.pic(xf - 4, 0, w + 4, h, P[pic], tint=tint, grain=.04); i = Ink(W, h, K); lt = (.90, .85, .70); T = title.split("|"); f = {"b06": "fut", "b12": "did", "b19": "bask"}[key]; q = 26 if key != "b19" else 30
            for k, l in enumerate(T): q = i.fit(xf + w / 2, 36 + k * 25, w - 24, l, f, 25)
            i.put(xf + w / 2, h - 18, author, f, 9, "c"); i.put(xf + w / 2, h - 28, "a novel", "tnri", 6, "c"); p.ink(i, lt, .95, .15); dk = lt if key != "b19" else (.10, .20, .16)
            j = Ink(h, S, K); L = " ".join(T); j.fit(h * .37, S * .5 + 3.6, h * .54, L, f, 11); j.put(h * .80, S * .5 + 2, author.split()[-1].upper(), f, 5.5, "c"); _rot(p, j, xs, dk, 1.); i = Ink(W, h, K); i.fit(xc, h - 9, S - 6, "M & F", "fut", 5); i.put(12, 24, L, f, 8); i.para(12, 36, w - 26, " ".join(say(NOVEL, r, 7)), "bask", 4.0, 5.4, 0, y1=h * .62); i.para(12, h * .72, w - 26, "\u201cI read it in one night, with the door locked.\u201d\nThe Merrow Valley Standard", "tnri", 4.4, 5.8, 0, False); i.put(12, h - 12, "MARL & FINCH   $2.75", "fut", 3.6); p.ink(i, dk if key != "b06" else lt, .9, .1); p.ro[:] = .50
            p.z += .00001 * p.n(.7, 2)
        else:
            if cloth in ("weave", "ledger"): u = np.sin(X * 2 * pi / 1.05) * np.sin(Y * 2 * pi / 1.05); fine = rs(bi).normal(0, 1, u.shape).astype(F32); p.z += .000035 * u + .00002 * blur(fine, 1); p.c *= (1 + .07 * u + .085 * fine)[..., None]
            elif cloth == "rib": u = np.sin(X * 2 * pi / 1.4 + .3 * p.n(20, 2)); fine = rs(bi).normal(0, 1, u.shape).astype(F32); p.z += .00006 * u; p.c *= (1 + .12 * u + .06 * fine)[..., None]
            else: g = p.n(2.2, 3); g2 = 1 - abs(p.n(4.5, 2)) * 2; p.z += .00010 * g + .00008 * sm(.7, 1, g2); p.c *= (1 + .10 * g - .16 * sm(.75, 1, g2))[..., None]; p.ro[:] = .52
            p.c *= (1 + .11 * p.n(60, 4))[..., None]
            if style == "ledger":      # marbled boards, red leather spine and corners
                m = p.n(26, 5); vein = np.exp(-(np.sin(m * 9 + 2 * p.n(9, 3)) / .35) ** 2); bd = ((X < w - 28) | (X > xf + 28)) & (cor > 34); q = np.array((.36, .38, .36), F32) * (1 + .3 * m)[..., None] * (1 - vein[..., None]) + np.array((.60, .47, .33), F32) * vein[..., None]; p.c = np.where(bd[..., None], q, p.c); p.z += np.where(bd, 0, .0002)
            if style == "bands":      # raised bands and a label on a calf spine
                for q in (.13, .30, .52, .72, .88): e = np.exp(-((Y - h * q) / 1.7) ** 2) * sp; p.z += .0009 * e; p.mul((.70, .60, .5), .5 * np.exp(-((abs(Y - h * q) - 3.2) / 1.) ** 2) * sp)
                lb = sp * (Y > h * .32) * (Y < h * .50); p.mix((.24, .07, .06), lb * .9)
            i = Ink(W, h, K); T = title.split("|"); f = r.choice(["bask", "bodsc", "clar", "cas", "cop"]); gi = style in ("gilt", "bands", "ledger", "label")
            if style == "label": lb = (abs(X - xc) < S / 2 - 3) * (abs(Y - h * .22) < 22); p.mix((.74, .66, .50), lb * .95); p.z += lb * .0001; i.rule(xs + 4.5, h * .22 - 20, S - 9, .4); i.rule(xs + 4.5, h * .22 + 19.6, S - 9, .4)
            if style == "down":
                j = Ink(h, S, K); f = r.choice(["bask", "gill", "rock"]); j.fit(h * .40, S * .5 + 2.6, h * .62, title, f, 8.5); j.put(h * .84, S * .5 + 1.6, author.split()[-1], f, 5, "c"); _rot(p, j, xs, GILT if cn != "tan" else (.16, .10, .08), .8, metal=cn != "tan")
                i.rule(xs + 1.5, 9, S - 3, .7); i.rule(xs + 1.5, h - 9.7, S - 3, .7); i.fit(xf + w / 2, h * .30, w - 34, title, f, 10); i.put(xf + w / 2, h * .30 + 13, author, f, 5.5, "c")
            else:
                y = h * (.22 if style == "label" else .37 if style == "bands" else .17); ld = min(8.5, (S - 6) * .34); y -= (len(T) - 1) * ld / 2 * (1 if style == "label" else .2)
                for l in T: i.fit(xc, y + 2, S - 7, l, f, 7.5); y += ld
                if style != "label": i.fit(xc, h * (.47 if style == "bands" else .50), S - 8, author.split()[-1] if style != "ledger" else "No. 14", f, 5)
                else: i.fit(xc, y + 5, S - 9, author.split()[-1], f, 4)
                i.fit(xc, h - 14, S - 9, pub, "cop", 4.2) if pub else 0
                if style in ("gilt", "ink"):
                    for q in (7, 8.6, h - 8.6, h - 10.2 + 0): i.rule(xs + 1.2, q, S - 2.4, .55)
                    orn(i, xc, h * .60, min(9, S * .28), r)
                if style == "ledger": i.fit(xf + w / 2, h * .28, w - 80, "LEDGER", "cop", 13); i.put(xf + w / 2, h * .28 + 13, "1911", "cop", 9, "c"); lb = (abs(X - xf - w / 2) < 38) * (abs(Y - h * .30) < 20); p.mix((.62, .52, .36), lb * .92); p.z += lb * .00012
                elif style != "bands":
                    y = h * .24
                    for l in T: i.fit(xf + w / 2, y, w - 36, l.rstrip("-") if l != "WATER-" else "WATER-", f, 13); y += 15
                    i.fit(xf + w / 2, h * .80, w - 60, author, f, 6); orn(i, xf + w / 2, h * .57, 17, r)
                    fr = Ink(W, h, K)      # blind frame pressed into both boards
                    for x0 in (0, xf):
                        for q, g in ((8, .8), (11, .4)): fr.rule(x0 + q, q, w - 2 * q, g); fr.rule(x0 + q, h - q - g, w - 2 * q, g); fr.rule(x0 + q, q, g, h - 2 * q); fr.rule(x0 + w - q - g, q, g, h - 2 * q)
                    c = blur(fr.cov(), 1); p.z -= .00016 * c; p.mul((.70, .66, .6), .55 * c)
            if style == "ink" or key == "b18": p.ink(i, (.12, .09, .08), .9, .35, dz=-.00008)
            elif style == "label": c = i.cov(); on = (X > xs) & (X < xs + S); p.mix((.16, .12, .10), c * on * .9); _gild(p, i, 1. * ~on, .5, GILT, -.0001)
            elif style == "ledger": p.ink(i, (.13, .10, .08), .9, .2)
            else: gold(i)
        # ---- years: sun on the spine and beside it, thumbs at the edges, bumped corners, water, a cup
        sun = r.uniform(.35, .75) * (.4 if jk else 1); g = lum(p.c)[..., None]; k = (sun * (sp + .55 * np.exp(-np.maximum(np.minimum(abs(X - xs + JG), abs(X - xf)) - 1, 0) / r.uniform(4, 8)) * (1 - sp)) * (.8 + .3 * p.n(30, 3)))[..., None]; k = np.clip(k, 0, .9); tgt = np.clip((p.c * .55 + g * .45) * 1.10 + np.array((.105, .085, .05), F32), 0, 1); p.me *= 1 - .35 * k[..., 0]; p.c = p.c * (1 - k) + tgt * k
        nn = p.n(7, 4); n2 = p.n(2.2, 4); rub = np.clip(sm(1.7, .1, d_out + nn * 1.1 + n2 * .9) * .85 + sm(8, 1.5, cor + nn * 5 + n2 * 3) + sm(3.4, .4, cap + nn * 3 + n2 * 2) + .55 * sm(1.7, .2, abs(hinge - JG * .45) + nn * 1.6) * (.4 + p.n(40, 2)), 0, 1); inside = (.74, .70, .60) if jk else (.56, .47, .35); p.mix(np.array(inside) * .9, rub * (.80 if not jk else .7)); p.me *= 1 - rub; p.z -= .00012 * rub; p.ro += .12 * rub
        deep = sm(5.5, 1, cor + nn * 4); p.mix((.47, .41, .33), deep * .85); p.z += .00015 * deep * p.n(.9, 2)
        p.mul((.55, .47, .38), .55 * np.exp(-(hinge / 1.6) ** 2)); p.ao *= 1 - .45 * np.exp(-(hinge / 2.6) ** 2); p.mul((.66, .60, .52), .42 * sm(.1, .8, p.n(46, 6, gain=.65))); p.c *= (1 + .07 * p.n(3, 3))[..., None]
        if not jk: p.c = p.c * .80 + lum(p.c)[..., None] * np.array((.205, .20, .185), F32)
        sc = np.zeros_like(X)
        for _ in range(r.randint(10, 20)): x0, y0, a, L = r.uniform(0, W), r.uniform(0, h), r.gauss(.5, .8), r.uniform(6, 42); dx, dy = math.cos(a), math.sin(a); u = (X - x0) * dx + (Y - y0) * dy; vv = (X - x0) * dy - (Y - y0) * dx; sc = np.maximum(sc, np.exp(-(vv / r.uniform(.15, .45)) ** 2) * sm(0, 3, u) * sm(L, L - 3, u))
        p.mix(np.array(inside) * .85 + base * .15, sc * (.35 + .3 * nn)); 
        if r.random() < .45: p.tide(r.choice([0, W]) + r.gauss(0, 20), r.choice([0, h]), r.uniform(35, 85), .5)
        if r.random() < .3: d = np.hypot(X - (xf + w * r.uniform(.4, .7)), Y - h * r.uniform(.4, .7)); p.mul((.55, .45, .33), .55 * np.exp(-((d - 38) / 1.3) ** 2) * sm(-.5, .2, p.n(30, 2)))
        p.ro = np.clip(p.ro + .10 * p.n(25, 3), .3, .95); A.add(key, p)
    for q in range(4):      # page edges: leaves a tenth of a millimetre thick, sewn in signatures
        p = Pt(250, 48, 4., [(.74, .65, .48), (.68, .56, .38), (.78, .71, .56), (.62, .50, .34)][q], .92, 900 + q * 40); X, Y = p.x, p.y; wv = Y + .35 * p.n(60, 2) + .10 * p.n(9, 2); l = np.zeros_like(X); y1 = rs(q).normal(0, 1, 4000).astype(F32)
        for f, a in ((5.2, .55), (2.3, .30), (.8, .22)): t = wv * f + 40; i = t.astype(int); u = t - i; l += a * (y1[i] * (1 - u) + y1[i + 1] * u)
        l *= .75 + .5 * p.n(24, 2, mx=60); sig = abs(((wv / r.uniform(2.6, 3.4)) % 1) - .5) * 2; gap = sm(.90, 1, sig) * (.5 + .5 * p.n(20, 2)); p.c *= (1 + .085 * l - .20 * gap)[..., None]; p.z += .00005 * l - .00010 * gap; p.mul((.70, .52, .33), .75 * sm(6, 0, np.minimum(Y, 48 - Y) + 2 * p.n(12, 2)) + .35 * sm(.0, .8, p.n(5, 5, mx=60, gain=.6))); p.mul((.70, .60, .46), .45 * sm(-.2, .8, p.n(8, 5, mx=90, gain=.6)) + .3)
        if q == 3: p.mul((.74, .36, .28), .6 * sm(.45, .7, p.n(1.6, 2)))
        if q == 1: p.tide(60, 48, 26, .6)
        A.add("edge%d" % q, p)
    p = Pt(44, 5, 6, (.74, .66, .50), .9, 77); st = np.sin(p.x * 2 * pi / 2.0) > 0; p.c = np.where((st & (p.x < 21))[..., None], np.array((.46, .24, .19), F32), p.c); p.c = np.where((st & (p.x > 23))[..., None], np.array((.33, .38, .29), F32), p.c); p.z += .0002 * np.sin(p.x * 2 * pi / 1.); p.mul((.7, .6, .5), .5 * sm(-.2, .6, p.n(4, 2))); A.add("band", p)
    A.save()
def _gild(p, i, a, wear, col, dz):
    c = i.cov()[:p.ny, :p.nx] * a; w = sm(-.45, .30, p.n(9, 6, gain=.65) + .08) * (1 - wear * .30); k = c * np.clip(w * 1.1, .12, 1); p.mix(np.array(col, F32), k); p.me = np.maximum(p.me, k * .85); p.ro = p.ro * (1 - k) + .36 * k; p.z += dz * blur(c, 1); p.mul((.62, .55, .5), .35 * np.clip(blur(c, 2) - c, 0, 1))
def _rot(p, j, x0, col, a, metal=0):      # type that reads down the spine
    c = np.rot90(j.cov(), -1); i0 = int(round(x0 * p.k)); h, w = min(c.shape[0], p.ny), min(c.shape[1], p.nx - i0); q = np.zeros((p.ny, p.nx), F32); q[:h, i0:i0 + w] = c[:h, :w]; k = q * np.clip(sm(-.35, .35, p.n(8, 4) + .12), .2, 1) * a; p.mix(col, k); p.z -= .0001 * q
    if metal: p.me = np.maximum(p.me, .85 * k); p.ro = p.ro * (1 - k) + .38 * k
def orn(i, x, y, s, r):      # a stamped device: lozenge, leaf spray or lamp, drawn with rules and glyphs
    q = r.randint(0, 2)
    if q == 0:
        n = int(s * (i.k))
        for k in range(-n, n + 1): t = k / (i.k); g = s - abs(t); i.rule(x - g, y + t, .5, 1 / (i.k)); i.rule(x + g - .5, y + t, .5, 1 / (i.k)); (i.rule(x - g * .45, y + t * .45, g * .9, 1 / (i.k)) if abs(t) < s else 0)
    elif q == 1:
        for k in range(5): e = s * (1 - k * .17); i.rule(x - .25, y - s, .5, s * 2) if k == 0 else 0; i.put(x, y - s + k * s * .48, "*", "bod", e * 1.1, "c")
    else: i.rule(x - s * .5, y + s * .8, s, .8); i.rule(x - s * .22, y + s * .2, s * .44, s * .6); i.rule(x - s * .34, y + s * .1, s * .68, .7); [i.rule(x - s * .30 * math.sqrt(max(0, 1 - (k / 10) ** 2)), y - s * .35 + k * s * .042, s * .60 * math.sqrt(max(0, 1 - (k / 10) ** 2)), .5) for k in range(-10, 10)]; [i.rule(x + math.cos(a) * s * .75 - .3, y - s * .35 + math.sin(a) * s * .75 - .3, .7, .7) for a in [k * pi / 6 for k in range(12)]]
# ==== own_paper: letters, forms, book pages, post =======================================================================================
def stamp(p, x, y, kind, r, val):      # 22 x 26, perforated, with a small engraved picture
    w, h = 20, 24; dx, dy = p.x - x, p.y - y; e = np.minimum(np.minimum(dx, w - dx), np.minimum(dy, h - dy)); u = np.where(np.minimum(dx, w - dx) < np.minimum(dy, h - dy), dy, dx); on = e > .45 * (np.sin(u * 2 * pi / 1.7) > .2); on &= e > -.0; p.mix((.80, .77, .67), on * 1.); col = {"tree": (.20, .36, .28), "ship": (.24, .30, .48), "lamp": (.60, .22, .17), "mill": (.42, .28, .42)}[kind]; ins = e > 2.0; q = (dx - w / 2, dy - h / 2)
    p.mix(col, ins * .88); lin = .5 + .5 * np.sin(dy * 2 * pi / .8); lt = (.84, .80, .69)
    sh = {"tree": lambda a, b: (abs(a) < (b + 7) * .42) & (b > -7) & (b < 5) | (abs(a) < .7) & (b < 8) & (b > 4), "ship": lambda a, b: (abs(a) < 6 - (b - 4) * .8) & (b > 3) & (b < 6) | (abs(a + 1) < (b + 7) * .4) & (b > -7) & (b < 2.4), "lamp": lambda a, b: np.hypot(a, (b + 2) * .8) < 3.6, "mill": lambda a, b: (abs(np.hypot(a, b) - 4.6) < .7) | (abs(a) < .4) & (abs(b) < 4.6) | (abs(b) < .4) & (abs(a) < 4.6)}[kind](*q); p.mix(lt, (ins & sh) * .85); p.mix(lt, (ins & ~sh) * lin * .28); p.mix(col, (ins & sh) * lin * .25)
    i = Ink(p.w, p.h, p.k); i.put(x + 3, y + h - 3, val, "tnrb", 4.2); i.put(x + w - 3, y + 5, "POSTAGE", "tnrb", 2.2, "r"); p.ink(i, lt, .95, 0); p.z += on * .00008
def postmark(p, x, y, town, date, r, rr=11.):
    i = Ink(p.w, p.h, p.k); i.put(x, y - 1.2, date.split("|")[0], "arib", 3.0, "c"); i.put(x, y + 2.4, date.split("|")[1], "arib", 2.6, "c"); i.put(x, y + 5.8, date.split("|")[2], "arib", 2.8, "c"); i.put(x, y - 5.4, town.split("|")[0], "arinb", 2.7, "c"); i.put(x, y + 9.2, town.split("|")[1], "arinb", 2.4, "c")
    c = i.cov(); d = np.hypot(p.x - x, p.y - y); c = np.maximum(c, np.exp(-((d - rr) / .28) ** 2)); a = (p.x > x + rr + 1) & (p.x < x + rr + 42)
    for k in range(6): c = np.maximum(c, np.exp(-((p.y - y + 8 - k * 3.2 - .9 * np.sin((p.x - x) * .28)) / .25) ** 2) * a)
    p.mix((.13, .13, .15), c * .8 * sm(-.5, .25, p.n(9, 4) + r.uniform(-.1, .15)))
CREAM = (.76, .71, .59)
def sheet(w, h, k, seed, col=CREAM, ro=.88, **o): p = Pt(w, h, k, col, ro, seed); return p.old(**{**dict(brown=.55, band=13, fox=.5, dirt=.35), **o})
def hand(p, x, y, w, t, f, e, ld, col=(.15, .15, .27), r=None, a=.85):
    i = Ink(p.w, p.h, p.k); y = i.para(x, y, w, t, f, e, ld, 6, False, p.h - 12, rag=.35, r=r); p.ink(i, col, a, .45, 22, bleed=.12); return y
ADDR = [("Miss Ruth Ashby", "Mill Road", "Harrow's End, Vermont"), ("Mr. Edmund Ashby", "Harrow Woolen Mill", "Harrow's End, Vt."), ("Mrs. E. Ashby", "Mill Road", "Harrow's End", "Vermont"), ("THE ASHBY ESTATE", "MILL RD", "HARROWS END  VT  05099")]
def paint_paper(P):
    A = Atlas("own_paper", 4096, 4096, 2, 4); r = random.Random(7); PG = []
    # book pages, 10 on 12 point
    for q in range(8):
        k = 3.6; w, h = 146, 216; p = Pt(w, h, k, [(.77, .69, .53), (.75, .66, .49), (.79, .72, .57), (.73, .64, .47)][q // 2], .9, 300 + q * 60); i = Ink(w, h, k); lf = q % 2 == 0; x = 19 if lf else 24; W = 103; hd = ["THE NOTCH ROAD", "THE KEEPER OF THE GATE", "HOUSEHOLD PHYSIC", "OF FEVERS", "THE NOTCH ROAD", "THE NOTCH ROAD", "WAYSIDE BOTANY", "THE COMMON FERNS"][q]; n = 112 + q * 23
        i.put(x + W / 2, 17, hd, "bask", 2.9, "c", .35); i.put(x if lf else x + W, 17, str(n + (0 if (n % 2 == 0) == lf else 1)), "bask", 3.3, "l" if lf else "r"); y = 26
        if q in (1, 5): i.put(x + W / 2, 52, "CHAPTER " + ("NINE" if q == 1 else "TWENTY-TWO"), "bask", 4.2, "c", .8); i.put(x + W / 2, 61, "In which a Lamp is left Burning" if q == 1 else "The Ice Goes Out", "tnri", 4.6, "c"); y = 76
        if q in (3, 7):      # a plate with its caption
            im = P["pine3"] if q == 7 else P["lamp"]; p.pic(x + 12, 30, W - 24, 92, im, gray=.86, grain=.09); i.put(x + W / 2, 128, "Plate XIV. The cinnamon fern in its usual company" if q == 7 else "Fig. 31. Lamp for the sick-room, shaded", "tnri", 3.5, "c"); y = 138
        t = pars(NOVEL, r, 60)
        if q in (2, 3): t = ("For a low fever, keep the room at an even warmth and the window open two inches at the top. Give barley water by the spoonful, and nothing cold.\nThe attendant should note the pulse at morning, noon and lamp-lighting, and should not discuss the figures within the patient's hearing. " * 2) + "\n" + ("Of plasters there is no end, and of the plasters there is little use; but a hot brick in flannel has never yet done harm. The patient who asks for bread is to be given bread. The patient who asks what day it is may be told.\nBroth: take a shin of beef, a carrot, a little thyme, and as much patience as the house affords. " * 6)
        i.para(x, y, W, t, "bask", 3.75, 4.23, 4.5, y1=h - 19); p.ink(i, (.16, .14, .12), .87, .12, dz=-.00002); g = p.x if not lf else w - p.x; p.old(brown=.5, band=9, fox=.45, dirt=.15); p.z -= .0; A.add("page%d" % q, p)
    # loose sheets, 216 x 279
    T1 = "Mr. Edmund Ashby\nHarrow Woolen Mill\nHarrow's End, Vermont\n\nDear Sir:\n\nWe have your favor of the 9th and regret that we cannot extend the note beyond the first of the month. The directors feel that the woolen trade in your district does not at present justify it.\n\nYou will recall that the machinery in the lower carding room stands as security. Our Mr. Rowe will call on Thursday to make a list, and would be obliged if the room could be unlocked.\n\nWith regard to the house on Mill Road, we have no instructions, and would prefer to have none.\n\nTrusting this finds Mrs. Ashby improved, we remain,\n\n                         Yours very truly,\n\n\n\n                         A. C. Whitlow\n                         Cashier"
    T2 = "Dear Miss Ashby:\n\nThank you for your letter of October 3rd with regard to the street light at the foot of Mill Road.\n\nThe Department has no objection to your lamp. The driver of the late plow has asked me to say that he steers by it.\n\nWe are sorry to report that the road above the bridge will not be paved this year. If the water comes over the culvert again please telephone the garage and let it ring.\n\nAs to the matter of the tower stairs, that is not a matter for this Department, but the undersigned would urge you to be careful.\n\n                         Very truly yours,\n\n\n\n                         E. Sawtell\n                         Road Commissioner"
    k = 3.0
    for q in range(3):      # typed
        p = sheet(216, 279, k, 700 + q * 70, [(.77, .72, .59), (.72, .66, .52), (.79, .73, .58)][q], fox=.35 + .2 * q); i = Ink(216, 279, k)
        if q == 0: i.put(108, 24, "MERCHANTS BANK OF HARROW'S END", "cop", 6.6, "c"); i.put(108, 31, "A. C. WHITLOW, CASHIER      ESTABLISHED 1871      CAPITAL $50,000", "cop", 2.6, "c"); i.rule(24, 34, 168, .3); i.rule(24, 35, 168, .3); i.put(192, 46, "February 11, 1921", "cour", 4.23, "r"); y, t = 58, T1
        elif q == 1: i.put(24, 24, "TOWN OF HARROW'S END", "gill", 6); i.put(24, 30, "Highway Department   \u00b7   Town Garage, River Street", "gill", 3.2); i.put(192, 46, "Oct. 21, 1958", "cour", 4.23, "r"); y, t = 58, T2
        else: i.put(24, 30, "Inventory of the lower carding room, page 3", "courb", 4.23); y = 42; t = ""
        if q == 2:
            for l in range(46): a = r.choice(["Card, 48 in., worn", "Belting, leather, 3 in.", "Bobbins, maple", "Spindle oil", "Lamp, bracket", "Fire pail", "Wool sack, burlap", "Picker teeth", "Reed hook", "Shuttle, dogwood", "Scale, platform", "Ladder, 14 ft."]); i.put(24, y, "%2d  %s %s" % (l + 61, a, "." * (34 - len(a))), "cour", 4.0); i.put(166, y, str(r.choice([1, 2, 4, 6, 12, 40, 144])), "cour", 4.0, "r"); i.put(192, y, "%d.%02d" % (r.randint(0, 90), r.choice([0, 25, 50, 75])), "cour", 4.0, "r"); y += 4.6
        else:
            for l in t.split("\n"): y = i.para(24, y, 168, l, "cour", 4.23, 4.6, 0, False) if l.strip() and not l.startswith("     ") else (i.put(108, y, l.strip(), "cour", 4.23), y + 4.6)[1]
        p.ink(i, (.17, .16, .19), .84, .4, 3, dz=-.00003)
        if q < 2: hand(p, 106, 205 if q == 0 else 178, 90, ["A. C. Whitlow", "E. Sawtell"][q], ["snell", "sav"][q], 11, 9)
        for f in (93, 186): p.crease(0, f + r.gauss(0, 2), 216, f + r.gauss(0, 2), .45, .0003, .35)
        if q == 1: p.tide(200, 279, 70, .6)
        A.add("let%d" % q, p)
    LT = ["Dear Mama,\nIt is cold but the stove draws and Mrs. Beamis gives us eggs. I have mended the grey stockings twice and they are now more mend than stocking.\nThe children here do not know what a mill is for. I drew one on the board and a boy asked where the people went when the water stopped, and I said that is the right question.\nTell Papa I have his watch safe. Tell him I wind it.\nPlease do not send the blue coat, somebody ought to be wearing it.\n" + "I will come on the Friday train if the snow allows and if it does not I will come on the Saturday one.\nYour loving daughter,\nRuth", "March 4th\nPaid Durkee for 2 cord maple & stacking. He would not come in.\nRoof over the back stair is worse. Basins: three.\nWrote to the State again about the culvert.\nLit the lamp 5:35, clear, wind W.\nMarch 5th\nSnow till noon. No mail. Moved the good chairs out of the front parlor and shut the door on it, that is one room less to worry about.\nLit 5:36.\nMarch 6th\nA man came about the piano. I told him it was not for sale and gave him some pie.\nLit 5:38. Stairs bad.\nMarch 7th\nThaw. The brook is talking. Cellar wet to the second step.\nLit 5:39."]
    for q in range(2):      # written, on ruled and plain paper
        p = sheet(216, 279, k, 950 + q * 70, [(.78, .72, .57), (.74, .70, .58)][q], fox=.6); 
        if q: [p.mul((.62, .68, .74), .5 * np.exp(-((p.y - y) / .16) ** 2)) for y in np.arange(34, 270, 8.7)]; p.mul((.8, .45, .42), .6 * np.exp(-((p.x - 30) / .18) ** 2))
        hand(p, 34 if q else 22, 33 if q else 30, 168, LT[q], ["snell", "brad"][q], [8.2, 6.4][q], 8.7, [(.20, .15, .12), (.15, .16, .30)][q], r)
        for f in (93, 186) if q == 0 else (140,): p.crease(0, f, 216, f + 2, .5, .0003, .4)
        A.add("han%d" % q, p)
    for q in range(3):      # forms: a tax bill, a mill order, a page torn from a catalogue
        p = sheet(216, 279, k, 1100 + q * 70, [(.74, .66, .47), (.72, .64, .55), (.78, .71, .55)][q], fox=.4); i = Ink(216, 279, k); H = Ink(216, 279, k)
        if q < 2:
            i.fit(108, 24, 170, ["TOWN OF HARROW'S END, VERMONT", "HARROW WOOLEN MILL"][q], ["clar", "cop"][q], 8); i.put(108, 32, ["COLLECTOR'S NOTICE OF TAXES DUE", "Shipping Order   \u00b7   Blankets, Flannels & Yarns"][q], "tnr", 4.6, "c"); i.put(190, 42, ["No. 0417", "No. 2283"][q], "tnrb", 5, "r")
            for j, l in enumerate([["Owner", "Property", "List value", "Rate"], ["Consigned to", "At", "Via", "Terms"]][q]): i.put(22, 54 + j * 9, l, "tnr", 3.6); i.rule(48, 55 + j * 9, 146, .2); H.put(52, 53.5 + j * 9, [["Ashby, Edmund (Est. of)", "House, barn & 11 acres, Mill Road", "$6,200", "2.85 on the hundred"], ["Pomfret Dry Goods", "Troy, N.Y.", "Merrow Valley R.R.", "30 days"]][q][j], ["cour", "brad"][q], 4.6)
            x = [22, 40, 138, 164, 194]; [i.rule(v, 96, .25, 130) for v in x]; [i.rule(22, 96 + j * 6.5, 172, .2) for j in range(21)]; [i.put((x[j] + x[j + 1]) / 2, 101, l, "tnr", 3, "c") for j, l in enumerate(["Qty.", "Description", "Each", "Amount"])]
            for j in range(12): H.put(31, 107.4 + j * 6.5, str(r.randint(1, 48)), ["cour", "brad"][q], 4.2, "c"); H.put(43, 107.4 + j * 6.5, r.choice(["Blanket, grey, 5 lb.", "Flannel, red, bolt", "Yarn, 3 ply, natural", "Lap robe, plaid", "Highway tax", "School tax", "Interest to date", "Blanket, camp, seconds", "Collector's fee"]), ["cour", "brad"][q], 4.2); H.put(192, 107.4 + j * 6.5, "%d.%02d" % (r.randint(1, 140), r.randint(0, 99)), ["cour", "brad"][q], 4.2, "r")
            i.para(22, 236, 172, "Interest at one per cent per month will be added to all sums unpaid on the first of November. Payment may be left with the Collector at the bank or in the box at the Town House door." if q == 0 else "Claims for shortage must be made within five days of receipt. Goods marked seconds are sold as seen.", "tnr", 3.4, 4.2, 0)
        else:
            i.put(108, 20, "CORLISS SEED CO.   SPRING LIST   1937", "clar", 5, "c"); i.rule(18, 23, 180, .5); y0 = 30
            for c in range(2):
                y = 32
                for j in range(4): im = [["basket", "hill3"], ["tea", "clock"], ["pine0", "rocker"], ["lamp", "hill0"]][j][c]; p.pic(20 + c * 90, y, 34, 40, P[im], gray=.8, grain=.09); i.put(57 + c * 90, y + 5, r.choice(["No. 114 POLE BEAN", "No. 220 HUBBARD", "No. 87 EARLY PEA", "No. 340 SWEET WM.", "No. 19 BEET, DARK", "No. 402 MARIGOLD"]), "tnrb", 3.3); i.para(57 + c * 90, y + 10, 47, r.choice(["A heavy cropper that asks for very little. Hardy to the hill towns. Vines to seven feet.", "Keeps till April in a dry cellar. Flesh deep orange and sweet. Our customers write to us about it.", "First to the table and last to give up. Sow as soon as the ground can be worked."]) + " Packet 10 cents, pound 85 cents, postpaid.", "tnr", 3.2, 4., 0); y += 60
        p.ink(i, [(.17, .22, .30), (.16, .15, .14), (.15, .14, .12)][q], .85, .25); p.ink(H, (.16, .16, .26), .85, .35)
        if q == 0: s2 = Ink(216, 279, k); s2.put(108, 170, "PAST DUE", "imp", 22, "c", 2); s2.rule(58, 148, 100, 1.2); s2.rule(58, 175, 100, 1.2); p.ink(s2, (.55, .15, .13), .55, .7, 9)
        [p.crease(0, f, 216, f + 1, .5, .0003, .35) for f in ((139,) if q else (93, 186))]; A.add("form%d" % q, p)
    # post: fronts, two backs
    k = 3.0; S = [(165, 92), (241, 105), (162, 114)]; FR = [("green notch", 1, "Green Notch Light & Power Co.|9 Depot Street, Merrow, Vermont", 3, 1), ("hand", 0, "", 2, 0), ("bank", 1, "Merchants Bank of Harrow's End|Harrow's End, Vermont", 0, 1), ("hand", 2, "", 0, 0), ("air", 0, "", 0, 0), ("seed", 1, "CORLISS SEED CO.|Growers since 1884   East Merrow, Vt.", 0, 0), ("county", 1, "MERROW COUNTY|OFFICE OF THE TAX COLLECTOR|OFFICIAL BUSINESS", 3, 1), ("hand", 2, "", 1, 0), ("hand", 0, "", 0, 0), ("ins", 1, "SAWTELL & ROWE, INSURANCE|Main Street, Tamsworth, Vt.", 3, 1)]
    for q, (kd, si, ret, ad, win) in enumerate(FR):
        w, h = S[si]; col = [(.74, .68, .52), (.76, .71, .58), (.68, .55, .36), (.72, .68, .60), (.76, .73, .66)][q % 5]; p = sheet(w, h, k, 1300 + q * 40, col, .86, brown=.6, band=9, fox=.45); i = Ink(w, h, k); r = random.Random(q)
        if kd == "air":
            e = p.edge(); st = ((p.x + p.y) % 12); p.mix((.62, .20, .17), (e < 4) * (st < 4) * .85); p.mix((.20, .27, .48), (e < 4) * (st > 6) * (st < 10) * .85); i.put(12, h - 12, "VIA AIR MAIL", "gill", 4.4)
        if ret:
            for j, l in enumerate(ret.split("|")): i.put(8, 11 + j * 4.2, l, "tnrb" if j == 0 else "tnr", 3.7 if j == 0 else 3.0)
        a = ADDR[ad]
        if win:      # glassine window with the bill behind it
            x0, y0, ww, hh = w * .30, h * .50, 92, 27; d = np.maximum(abs(p.x - x0 - ww / 2) - ww / 2 + 4, 0) ** 2 + np.maximum(abs(p.y - y0 - hh / 2) - hh / 2 + 4, 0) ** 2 < 16; p.mix((.70, .66, .55), d * .75); p.ro = np.where(d, .32, p.ro); p.z -= d * .00015; p.mul((.6, .55, .48), .5 * np.exp(-((blur(d.astype(F32), 2) - .5) / .28) ** 2))
            for j, l in enumerate(a): i.put(x0 + 7, y0 + 8 + j * 5.2, l.upper(), "mono", 3.9)
        else:
            f, e, ld = [("snell", 9, 9.5), ("brad", 7.2, 8.6), ("sav", 11, 9), ("cour", 4.3, 5.2)][[0, 1, 2, 0, 1, 3, 3, 2, 1, 3][q]]; x0, y0 = w * .36, h * .54
            hi = Ink(w, h, k); [hi.put(x0 + j * (7 if f != "cour" else 0), y0 + j * ld, l, f, e) for j, l in enumerate(a)]; p.ink(hi, [(.16, .15, .28), (.14, .14, .17), (.22, .15, .11)][q % 3], .88, .35, 12, bleed=.1)
        p.ink(i, [(.16, .28, .24), (.15, .15, .18), (.17, .18, .30)][q % 3], .85, .25)
        if q in (2, 9): m = Ink(w, h, k); m.put(w - 12, 12, "POSTAGE PAID", "arib", 3.6, "r"); m.put(w - 12, 17, "PERMIT No. 11", "arib", 3, "r"); p.ink(m, (.55, .2, .2), .8, .4)
        else: stamp(p, w - 30, 7, ["tree", "ship", "lamp", "mill"][q % 4], r, ["3\u00a2", "6\u00a2", "2\u00a2", "10\u00a2", "8\u00a2"][q % 5]); postmark(p, w - 52, 20, ["MERROW|VT.", "TROY|N.Y.", "TAMSWORTH|VT.", "EAST MERROW|VT."][q % 4], ["MAR 11|9 AM|1953", "NOV 2|4 PM|1921", "SEP 28|11 AM|1964", "JAN 6|2 PM|1972"][q % 4], r)
        if q in (1, 6): p.tide(20, h, 34, .7)
        if q in (0, 3, 7): f = Ink(w, h, k); [f.rule(0, 0, .1, .1)]; tr = sm(.0, .5, p.n(16, 4)) * sm(38, 26, np.hypot((p.x - w * .4) * .8, (p.y - h * .45) * 1.6)) * (np.sin(p.y * 2 * pi / 7 + .6 * np.sin(p.x * .5)) > .1); p.mul((.60, .54, .46), blur(tr, 1) * .75)      # trodden on
        A.add("env%d" % q, p)
    for q, (w, h) in enumerate(((165, 92), (241, 105))):      # backs: side seams, a deep flap, gum
        p = sheet(w, h, k, 1800 + q * 40, [(.74, .68, .52), (.70, .60, .43)][q], .86, brown=.6, band=9, fox=.5); fl = 40 if q == 0 else 44; ln = fl - abs(p.x - w / 2) * (fl - 7) / (w / 2) * (1 if q == 0 else .25); ln = np.minimum(ln, fl - 2) if q == 0 else ln; d = p.y - ln; p.z += .00022 * sm(.25, -.25, d); p.mul((.55, .45, .34), .6 * np.exp(-((d - .5) / .6) ** 2)); p.ao *= 1 - .4 * np.exp(-((d - .4) / .7) ** 2)
        for s in (-1, 1): d2 = (p.x if s < 0 else w - p.x) - (9 + (h - p.y) * .55); g = (p.y > ln); p.z += g * .00012 * sm(.25, -.25, d2); p.mul((.62, .52, .40), g * .45 * np.exp(-((d2 - .4) / .5) ** 2))
        p.mul((.80, .68, .48), .5 * sm(0, -3, d) * sm(-14, -8, d) * sm(-.2, .4, p.n(14, 3))); i = Ink(w, h, k); hand(p, w * .3, fl * .42, 90, "R. Orne, East Merrow", "snell", 6, 6) if q == 0 else (i.put(w / 2, h - 9, "If not delivered in ten days return to sender", "tnri", 3.2, "c"), p.ink(i)); A.add("envb%d" % q, p)
    # the letter nobody opened
    w, h = 165, 92; k = 5.; p = sheet(w, h, k, 1950, (.77, .73, .62), .84, brown=.45, band=8, fox=.2, dirt=.25); e = p.edge(); st = (p.x + p.y) % 13; p.mix((.60, .19, .16), (e < 3.4) * (st < 4.4) * .85); p.mix((.19, .26, .47), (e < 3.4) * (st > 6.5) * (st < 10.9) * .85); hi = Ink(w, h, k); [hi.put(44 + j * 5, 48 + j * 10, l, "brad", 8.2) for j, l in enumerate(("Miss Ruth Ashby", "Mill Road, Harrow's End", "Vermont, U.S.A."))]; p.ink(hi, (.13, .15, .32), .9, .3, 12, bleed=.08); r = random.Random(3); stamp(p, w - 28, 7, "ship", r, "43"); i = Ink(w, h, k); i.put(9, 11, "PAR AVION \u00b7 AIR MAIL", "gill", 3.3); i.put(9, 16, "A. Martin, Verdun, Qu\u00e9.", "brad", 4.6); p.ink(i, (.15, .17, .33), .85, .2); postmark(p, w - 50, 21, "MONTR\u00c9AL|QC", "17 I|14 H|1989", r); A.add("envR", p)
    p = sheet(230, 300, 2.0, 2000, (.72, .64, .48), .9, fox=.6); A.add("blank", p)      # the backs of things
    A.save()
# ==== own_news: three front pages, an inside page, twelve magazine covers ===============================================================
def newspage(p, P, r, name, date, sub, heads, pics, cols=8, mast="eng", m=9, big=None):
    w, h, k = p.w, p.h, p.k; i = Ink(w, h, k); y = 0
    if name:
        i.fit(w / 2, 30, w - 2 * m - 6, name, mast, 27); i.rule(m, 34, w - 2 * m, .35); i.rule(m, 40, w - 2 * m, .35); i.put(m + 1, 38.4, sub[0], "tnr", 3.2); i.put(w / 2, 38.4, date, "tnrb", 3.4, "c"); i.put(w - m - 1, 38.4, sub[1], "tnr", 3.2, "r"); y = 42
    else: i.put(m, 9, "8", "tnrb", 4); i.put(w / 2, 9, "MERROW VALLEY STANDARD", "tnr", 3.4, "c"); i.rule(m, 11, w - 2 * m, .35); y = 13
    g = 2.6; cw = (w - 2 * m - g * (cols - 1)) / cols; top = [y + 1.] * cols; X = lambda c: m + c * (cw + g)
    if big: i.fit(w / 2, y + 15, w - 2 * m - 4, big, "dinc", 24); i.rule(m, y + 19, w - 2 * m, .3); top = [y + 20.] * cols
    for (c, n, hh, im, cap) in pics: ww = n * cw + (n - 1) * g; y0 = top[c]; p.pic(X(c), y0 + 1, ww, hh, P[im], gray=.84, grain=.13); i.put(X(c) + ww / 2, y0 + hh + 4.4, cap, "tnrb", 2.7, "c"); [top.__setitem__(j, y0 + hh + 6.5) for j in range(c, c + n)]
    hs = list(heads)
    for c in range(cols):
        y = top[c]
        while y < h - m - 4:
            if y > h * .72 and r.random() < .30 and h - m - y > 22:      # an advertisement in a rule box
                H = min(h - m - y, r.uniform(26, 46)); t = r.choice([("DURKEE'S", "Hats Blocked", "While You Wait"), ("COAL", "by the ton or sack", "Sawtell, Depot St."), ("EGGS WANTED", "Cash Paid", "Merrow Creamery"), ("DR. PELL", "Teeth", "Tuesdays only"), ("FLANNEL", "Mill Seconds", "Harrow Woolen"), ("LAMP OIL", "9c the gallon", "Beamis General Store"), ("RADIO", "Repaired", "T. Ackley, Pell's Mills")])
                for a in ((X(c), y, cw, .35), (X(c), y + H - 1, cw, .35), (X(c), y, .35, H - 1), (X(c) + cw - .35, y, .35, H - 1)): i.rule(*a)
                i.fit(X(c) + cw / 2, y + H * .36, cw - 4, t[0], r.choice(["clar", "arib", "bodsc"]), 7.5); i.fit(X(c) + cw / 2, y + H * .60, cw - 5, t[1], "tnri", 4.6); i.fit(X(c) + cw / 2, y + H * .82, cw - 5, t[2], "tnrb", 3.6); y += H + 2; continue
            hd = hs.pop(0) if hs and y < h * .55 else r.choice(["LOCAL BREVITIES", "AT THE GRANGE", "FROM NORTH NOTCH", "ROAD NOTES", "THE MARKETS", "CHURCH SUPPER", "DEPOT WINDOW BROKEN", "COLDWATER ITEMS", "MARE STRAYED", "WANTS NEW BRIDGE", "SNOW DELAYS TRAIN", "PERSONAL MENTION", "SCHOOL TO CLOSE"]); lead = r.random() < .4
            y += 1.5
            for ln in hd.split("|"):
                e = 5.6 if "|" in hd else 3.6; e = min(e, e * cw / max(.1, tw(ln, "tnrb", e * i.k) / i.k)); y += e * .95; i.put(X(c) + cw / 2, y, ln, "tnrb", e, "c")
            y += 1.4; i.rule(X(c) + cw * .36, y, cw * .28, .25); y += 3.4; y = i.para(X(c), y, cw, OBIT if hd.startswith("ASHBY") else pars(NEWS, r, r.randint(3, 9), 2, 4), "tnr", 2.75, 3.05, 2.2, y1=h - m) + .2; i.rule(X(c) + cw * .3, y - 1.6, cw * .4, .2)
        if c: i.rule(X(c) - g / 2, top[c], .18, h - m - top[c])
    p.ink(i, (.17, .155, .14), .86, .22, 4); return p
OBIT = "Pvt. Thomas E. Ashby, 22, only son of Mr. and Mrs. Edmund Ashby of Mill Road, succumbed Monday to the influenza now sweeping Camp Devens. He had been due to sail for France within the week.\nBy order of the Board of Health the casket will remain closed and services are private. The Harrow Woolen Mill will stand idle one hour on Tuesday.\nThe family asks that no callers come to the house."
NEWSP = (.70, .62, .46)
def yellow(p, amt=1.): return p.old(brown=.85 * amt, band=20, fox=.25, dirt=.45).mul((.80, .66, .46), .35 * sm(-.4, .5, p.n(120, 3)))
MAGS = [("HEARTH & FIELD", "did", "tea", (1, 1, 1), "October 1948   25 cents", ["Supper for the threshers", "A quilt to finish by snow"], (.55, .13, .10)), ("NORTH COUNTRY", "fut", "hill0", (1.05, .95, .8), "Autumn 1956", ["Forty miles of back road", "The last covered bridge at Coldwater"], (.90, .84, .68)), ("LENS", "fut", "camera", (1, .95, .85), "June 1952   35\u00a2", ["Six cameras under $40", "Print your own Christmas cards"], (.92, .88, .76)), ("The Country Month", "coch", "snow3", (.85, .95, 1.1), "February 1939", ["What the ice men left", "A story by Irene Colby"], (.16, .22, .30)),
        ("PARLOR", "bod", "chair", (1, .95, .9), "Spring 1961   40\u00a2", ["Re-cover it yourself", "The small house grows up"], (.93, .88, .78)), ("FARM WIRELESS", "gill", "phone", (1, 1, .95), "March 1934   15c", ["Hear Montreal on one tube", "A crystal set for a boy"], (.93, .84, .55)), ("HEARTH & FIELD", "did", "basket", (1.05, 1, .85), "July 1951   25 cents", ["Forty ways with berries", "Is your well safe?"], (.18, .30, .22)), ("WEEKEND GARDENER", "rock", "pine3", (1.1, 1.05, .8), "May 1966", ["Ferns for the north side", "Beat the cutworm"], (.95, .90, .74)),
        ("FIRESIDE STORIES", "clar", "hill2", (1.15, .85, .6), "December 1936   10\u00a2", ["THE CLOCK AT MERROW HOUSE", "Complete in this issue"], (.93, .80, .42)), ("NORTH COUNTRY", "fut", "pine2", (.85, 1.05, 1), "Winter 1959", ["Snowshoes from ash and rawhide", "A lamp in the tower: a Vermont road"], (.88, .86, .74)), ("HOME MUSIC", "bask", "uke", (1, .95, .8), "August 1949   20\u00a2", ["Ten easy waltzes", "Tune it by ear"], (.50, .14, .11)), ("PARLOR", "bod", "rocker", (1, .97, .85), "Fall 1958   40\u00a2", ["The rocker comes back", "Paint that covers in one"], (.16, .20, .17))]
def paint_news(P):
    A = Atlas("own_news", 4096, 4096, 2, 4); r = random.Random(3)
    k = 2.75; SP = [("Harrow's End Courier", "eng", "SATURDAY, OCTOBER 19, 1918", 300, 400, 6), ("Merrow Valley Standard", "eng", "THURSDAY, MARCH 12, 1936", 380, 578, 8), ("The North Notch Telegraph", "bask", "WEDNESDAY, NOVEMBER 9, 1955", 380, 578, 8), (None, "", "", 380, 578, 8)]
    HD = [["ASHBY SON|TAKEN BY|INFLUENZA", "MILL TO STAND|IDLE ONE HOUR", "HEALTH BOARD|SHUTS SCHOOLS", "LIBERTY LOAN|OVER THE TOP", "TWO MORE CASES|AT COLDWATER", "NURSES|ARE WANTED"], ["RIVER RISES|ELEVEN FEET", "DAM HOLDS AT|PELL'S MILLS", "FAMILIES TAKEN|OUT BY BOAT", "NO TRAINS|SINCE TUESDAY", "GOVERNOR IS|ASKED FOR AID", "MILL LOSES|ITS FLOOR", "COWS SWIM|TO SAFETY", "BREAD COMES|BY SLEDGE"], ["TOWN VOTES|ON NEW ROAD", "WOOLEN MILL|TO CLOSE", "FIRST SNOW|BLOCKS NOTCH", "LAST TRAIN|RUNS FRIDAY", "HUNTER FOUND|SAFE IN BARN", "TELEPHONE GOES|TO THE DIAL", "DAIRY MEN|MEET TONIGHT", "WHO LIGHTS|THE TOWER?"], ["LETTERS TO|THE EDITOR", "A RECIPE FOR|HARD TIMES"]]
    PC = [[(2, 2, 62, "thomas", "PVT. THOMAS E. ASHBY")], [(2, 4, 112, "snow2", "The river road below East Merrow, as it looked Wednesday noon")], [(0, 3, 88, "pine0", "Where the new road will go, if it goes"), (5, 2, 60, "clock", "Depot clock, to be sold")], [(1, 2, 58, "wheel", "Shown at the Fair"), (4, 3, 84, "hill3", "Upper Gilead from the Notch road")]]
    for q, (nm, f, dt, w, h, c) in enumerate(SP): p = Pt(w, h, k if q else 3.3, [NEWSP, (.68, .59, .43), (.71, .64, .49), (.67, .58, .42)][q], .92, 2100 + q * 80); newspage(p, P, r, nm, dt, [("VOL. XLI  No. 42", "TWO CENTS"), ("ESTABLISHED 1868", "THREE CENTS"), ("EIGHTY-FIRST YEAR", "FIVE CENTS"), ("", "")][q], HD[q], PC[q], c, f, big=[None, "FLOOD SWEEPS THE MERROW VALLEY", None, None][q]); yellow(p, [1, 1.1, .7, 1][q]); p.crease(0, h / 2, w, h / 2 + .5, .7, .0004, .4); p.crease(w / 2, 0, w / 2, h, .6, .0003, .25) if q else 0; A.add("news%d" % q, p)
    k = 2.45; w, h = 206, 275
    for q, (nm, f, im, tint, dt, ls, tc) in enumerate(MAGS):
        p = Pt(w, h, k, (.8, .75, .65), .36, 2500 + q * 60); r = random.Random(q + 40); bar = q in (0, 5, 6, 10); col = {0: (.80, .74, .60), 5: (.55, .16, .12), 6: (.83, .77, .60), 10: (.84, .76, .58)}.get(q)
        if bar: p.c[:] = col; p.pic(12, 62, w - 24, 168, P[im], tint=tint, grain=.025)
        else: p.pic(0, 0, w, h, P[im], tint=tint, grain=.025)
        i = Ink(w, h, k); i.fit(w / 2, 44, w - 22, nm, f, 46); i.put(w / 2, 56, dt, "fut" if q % 2 else "tnri", 5, "c"); y = h - (30 if bar else 40); i.put(14, y, ls[0], "fut" if q % 3 else "bask", 9); i.put(14, y + 11, ls[1], "fut" if q % 3 else "bask", 7); p.ink(i, tc, .95, .08)
        p.c = np.clip((p.c - .5) * .84 + .47, 0, 1) * np.array((1.02, .96, .84), F32); d = p.x + 2.4 * p.n(14, 5, gain=.6); p.mix((.80, .76, .67), .75 * sm(2.2, .3, d)); e = p.edge() + p.n(16, 5, gain=.6) * 2.2; p.mix((.76, .70, .58), .6 * sm(.7, .0, e)); cr = np.minimum(np.hypot(w - p.x, p.y), np.hypot(w - p.x, h - p.y)); p.crease(w - 34, h, w, h - 26 - q, .35, .0003, 0); a = np.exp(-(((p.x - w + 34) * -(26 + q) - (p.y - h) * 34) / math.hypot(34, 26 + q) / .7) ** 2) * sm(-.3, .4, p.n(4, 3)); p.mix((.80, .76, .68), a * .75)
        for _ in range(9): x0, y0, an, L = r.uniform(0, w), r.uniform(0, h), r.random() * 3.1, r.uniform(8, 60); u = (p.x - x0) * math.cos(an) + (p.y - y0) * math.sin(an); v = (p.x - x0) * math.sin(an) - (p.y - y0) * math.cos(an); s = np.exp(-(v / .22) ** 2) * sm(0, 4, u) * sm(L, L - 4, u); p.mix((.80, .75, .66), s * .5); p.z -= s * .00003
        p.mul((.78, .66, .47), .45 * sm(-.1, .7, p.n(70, 4))); p.z += .00010 * p.n(28, 3); p.ro += .10 * p.n(20, 4) + .06; 
        if q in (3, 7): p.tide(r.choice([0, w]), h, 60, .55); p.ro += .15 * sm(70, 40, np.hypot(p.x - w / 2, p.y - h))
        for sy in (.27, .73): d = (p.x < 1.6) & (abs(p.y - h * sy) < 6); p.mix((.42, .26, .16), d * .8); p.mul((.62, .40, .24), .6 * np.exp(-(np.hypot(p.x, (p.y - h * sy) * .5) / 2.4) ** 2))
        A.add("mag%d" % q, p)
    p = Pt(330, 14, 4, (.69, .58, .41), .93, 2990); X, Y = p.x, p.y; l = rs(4).normal(0, 1, (p.ny, 1)).astype(F32) * (.7 + .5 * p.n(18, 2, mx=60)) + .5 * blur(rs(5).normal(0, 1, (p.ny, p.nx)).astype(F32), 1); p.c *= (1 + .13 * l)[..., None]; p.z += .00006 * l; p.mul((.62, .46, .30), .65 * sm(-.1, .7, p.n(26, 4))); A.add("nedge", p)
    p = Pt(200, 60, 2, (.50, .38, .24), .95, 3001); tw_ = np.sin((p.x * 1.2 + p.y * 2.) * 2); p.c *= (1 + .16 * tw_ + .12 * p.n(1.2, 2))[..., None]; p.z += .0003 * tw_; A.add("jute", p)
    A.save()
# ==== own_card: four printed cartons (long side, short side, lid), plain board, flutes, tape ===============================================
KR = (.545, .405, .265)
def board(w, h, k, seed, col=KR, age=1.):      # kraft liner over vertical flutes
    p = Pt(w, h, k, col, .86, seed); fb = blur(rs(seed).normal(0, 1, (p.ny, p.nx)).astype(F32), 1); p.c *= (1 + .10 * p.n(130, 4) + .055 * p.n(1.6, 3, mx=7) + .05 * fb + .04 * sm(.5, .9, p.n(1.2, 2)))[..., None]; fl = np.sin(p.x * 2 * pi / 7.8 + .6 * p.n(90, 2)); p.z += .00005 * fl + .00012 * p.n(45, 3) + .00002 * fb; p.c *= (1 + .018 * fl)[..., None]
    p.mul((.74, .66, .55), age * .55 * sm(-.15, .7, p.n(60, 6, gain=.62))); p.mix((.66, .55, .42), .35 * sm(.25, .8, p.n(24, 5, gain=.7))); return p
def scuff(p, r, n=14, col=(.68, .56, .42)):      # rubbed to the paler under-layer, dents
    for _ in range(n):
        x0, y0, a, L, b = r.uniform(0, p.w), r.uniform(0, p.h), r.gauss(0, .7), r.uniform(10, 90), r.uniform(.3, 1.6); u = (p.x - x0) * math.cos(a) + (p.y - y0) * math.sin(a); v = (p.x - x0) * math.sin(a) - (p.y - y0) * math.cos(a) + 1.5 * np.sin(u * .1); s = np.exp(-(v / b) ** 2) * sm(0, 6, u) * sm(L, L - 6, u) * sm(-.4, .3, p.n(3, 3)); p.mix(col, .55 * s); p.z -= .00025 * s
CART = [("harrow", 520, 360, 400), ("soap", 460, 330, 360), ("milk", 440, 300, 360), ("corn", 420, 300, 320)]
def paint_card(P):
    A = Atlas("own_card", 4096, 2048, 1, 2, (.45, .33, .21)); k = 1.7
    for q, (nm, W, H, D) in enumerate(CART):
        for side, w in (("L", W), ("S", D)):
            p = board(w, H, k, 3100 + q * 100 + (50 if side == "S" else 0), [KR, (.56, .43, .29), (.52, .375, .235), (.57, .42, .27)][q]); r = random.Random(q * 9 + len(side) + w); i = Ink(w, H, k); c = [(.13, .18, .27), (.40, .13, .11), (.12, .24, .20), (.15, .14, .13)][q]; m = w / 2
            if nm == "harrow":
                i.fit(m, 112, w - 90, "HARROW", "clar", 70); i.fit(m, 150, w - 110, "WOOLEN MILL", "clar", 34); i.rule(45, 163, w - 90, 1.6); i.rule(45, 166.5, w - 90, .7); i.fit(m, 194, w - 120, "BLANKETS \u00b7 FLANNELS \u00b7 YARNS" if side == "L" else "ONE DOZ. GREY 5 LB.", "gill", 17); i.fit(m, 225, w - 150, "Harrow's End, Vermont", "coch", 20); i.put(m, 300, "THIS SIDE UP", "arib", 18, "c"); [i.rule(m + s * w * .33 - 1.8, 278, 3.6, 26) or [i.rule(m + s * w * .33 - j * .55, 268 + j, 1.1 * j, 1.1) for j in range(1, 13)] for s in (-1, 1)]
            elif nm == "soap":
                n = int(150 * k) if side == "L" else int(120 * k); R_ = 105 if side == "L" else 92
                for j in range(-n, n): t = j / k; g = math.sqrt(max(0, 1 - (t / R_) ** 2)) * R_ * 1.35 if abs(t) < R_ else 0; i.rule(m - g, 128 + t, 2 * g, 1 / k) if g else 0
                p.ink(i, c, .82, .35, 14); i = Ink(w, H, k); i.fit(m, 128, R_ * 2.2, "Larksong", "brush", 74); i.fit(m, 160, R_ * 1.7, "SOAP FLAKES", "gill", 26); p.ink(i, (.70, .58, .42), .95, .2); i = Ink(w, H, k); i.fit(m, 270, w - 90, "36 PKGS.   KEEP DRY", "arinb", 24); i.put(m, 296, "Durkee Soap Works, Troy, N.Y.", "arin", 11, "c")
            elif nm == "milk":
                i.fit(m, 80, w - 60, "GREEN NOTCH", "rock", 48); i.fit(m, 140, w - 60, "CREAMERY", "rock", 62); i.rule(30, 156, w - 60, 3); i.fit(m, 190, w - 120, "48 TALL CANS  EVAPORATED MILK", "arinb", 24); i.put(m, 214, "Merrow, Vt.", "tnri", 15, "c"); i.put(40, 270, "LOT 1184", "cour", 14)
            else:
                i.put(30, 70, "CORLISS SEED CO.", "arinb", 28); i.rule(30, 80, w - 60, 1.5); i.fit(m, 150, w - 70, "No. 2 CAN" if side == "L" else "CORN", "imp", 62); i.fit(m, 190, w - 110, "FANCY GOLDEN CORN" if side == "L" else "24 / No. 2", "arinb", 30); i.put(30, 262, "PACKED AT EAST MERROW, VT.", "arin", 12)
            p.ink(i, c, .80, .42, 10); j = Ink(w, H, k)      # the box maker's round stamp, then a marker
            if side == "S":
                X0, Y0 = w - 52, H - 48; d = np.hypot(p.x - X0, p.y - Y0); [j.put(X0, Y0 + o, t, "arinb", e, "c") for o, t, e in ((-14, "MERROW BOX", 7), (-5, "CERTIFICATE", 5), (3, "BURSTING TEST 200 LBS", 4.4), (10, "PER SQ. INCH", 4.4), (18, "TROY, N.Y.", 5.4))]; p.mix(c, .7 * np.maximum(np.exp(-((d - 33) / .5) ** 2), np.exp(-((d - 30.5) / .3) ** 2)) * sm(-.6, .2, p.n(9, 3)))
            p.ink(j, c, .75, .4); j = Ink(w, H, k); t = {("harrow", "L"): "KITCHEN", ("harrow", "S"): "Mama's good plates", ("soap", "S"): "XMAS", ("milk", "L"): "attic", ("corn", "S"): "books - R.A."}.get((nm, side))
            if t: j.put(w * .20, H * (.93 if side == "L" else .74), t, "mark", 44 if side == "L" else min(40, 300 / len(t) * 1.6)); p.ink(j, (.12, .11, .13), .86, .2, 20)
            scuff(p, r, 16); d = np.minimum(p.x, w - p.x); n3 = p.n(14, 5, gain=.6); rub = sm(7, 1, d + n3 * 6); p.mix((.66, .53, .39), rub * .55); e2 = np.minimum(p.y, H - p.y); p.mix((.65, .52, .38), .6 * sm(7, .5, e2 + n3 * 7)); p.mul((.60, .52, .43), .55 * sm(60, 0, H - p.y + 30 * p.n(50, 3)))
            for s in (-1, 1): p.crease(w / 2 + s * (w / 2 - r.uniform(50, 100)), r.uniform(0, H * .3), w / 2 + s * (w / 2 - r.uniform(40, 110)), H * r.uniform(.6, 1), 1.3, -.0008, .18, 3)
            if q in (0, 3): b = 78 + 26 * p.n(80, 4) + 6 * p.n(10, 3) - (H - p.y); p.mul((.66, .60, .52), .85 * sm(-1.5, 2, b)); p.mul((.50, .40, .30), .75 * np.exp(-((b - 1) / 1.8) ** 2)); p.mix((.62, .56, .47), .30 * np.exp(-((b + 4) / 2.5) ** 2)); p.z += .0004 * sm(0, 10, b) * p.n(16, 3)
            if q == 1: p.tide(w * .85, 0, 90, .75, 3)
            A.add("%s%d" % (side, q), p)
    for q in range(2):      # lids: two flaps that meet in the middle, brown paper tape over the gap
        W, D = 520, 400; p = board(W, D, k, 3700 + q * 50); r = random.Random(q); scuff(p, r, 26); n3 = p.n(20, 5); g = abs(p.y - D / 2); tp = (g < 24 + .4 * p.n(8, 2)) & (p.x > 0); p.mul((.55, .45, .35), .8 * np.exp(-(g / 1.4) ** 2) * ~tp); p.mix((.50, .37, .22), tp * .82); p.z += tp * .00022 + tp * .00016 * p.n(9, 3); p.ro = np.where(tp, .50 + .12 * n3, p.ro); p.mul((.62, .50, .38), .5 * np.exp(-((g - 24.6) / .8) ** 2)); p.z -= .0007 * np.exp(-(g / 1.8) ** 2); p.mul((.75, .65, .52), .45 * np.exp(-(g / 1.6) ** 2)); p.c *= (1 - .10 * tp * sm(.2, .6, p.n(7, 4)))[..., None]; p.mix((.66, .53, .39), .6 * sm(7, .5, p.edge() + n3 * 7))
        if q: p.tide(380, 90, 95, .7, 3)
        A.add("lid%d" % q, p)
    p = board(700, 400, k, 3900); r = random.Random(5); scuff(p, r, 20); A.add("plain", p); p = board(420, 400, k, 3990, (.58, .45, .31), .7); scuff(p, r, 8); A.add("in", p)
    p = Pt(420, 50, k, (.50, .37, .22), .48, 4050); p.mul((.7, .6, .46), .6 * sm(0, .6, p.n(16, 5))); p.z += .0002 * p.n(9, 3); p.mix((.62, .50, .35), .5 * sm(2, .2, p.edge() + p.n(4, 3) * 1.4)); A.add("tape", p)
    p = Pt(350, 6, 4, (.52, .39, .25), .92, 4001); y = p.y - 3; wv = 1.75 * np.sin(p.x * 2 * pi / 7.8); on = (abs(abs(y) - 2.5) < .42) | (abs(y - wv) < .42 + .35 * abs(np.cos(p.x * 2 * pi / 7.8))); hole = ~on & (abs(y) < 2.5); p.mul((.30, .25, .20), hole * .9); p.ao = np.where(hole, .35, 1.); p.z -= hole * .0006; p.c *= (1 + .1 * p.n(2, 2))[..., None]; A.add("flute", p)
    A.save()
# ==== shoes =========================================================================================================================
def crv(P, t):      # Catmull-Rom through rows of P (first column = parameter), evaluated at t
    P = np.asarray(P, float); k, Y = P[:, 0], P[:, 1:]; t = np.asarray(t, float); m = np.gradient(Y, k, axis=0); i = np.clip(np.searchsorted(k, t) - 1, 0, len(k) - 2); h = (k[i + 1] - k[i])[..., None]; u = ((t - k[i]) / (k[i + 1] - k[i]))[..., None]; return (2 * u ** 3 - 3 * u ** 2 + 1) * Y[i] + (u ** 3 - 2 * u ** 2 + u) * h * m[i] + (3 * u ** 2 - 2 * u ** 3) * Y[i + 1] + (u ** 3 - u ** 2) * h * m[i + 1]
OUTER = [(0, 0), (1, -9), (5, -18), (15, -27), (35, -32), (65, -33), (100, -33.5), (140, -38), (175, -47), (205, -52), (230, -50), (255, -42.5), (275, -31), (288, -15), (294, 4)]; INNER = [(0, 0), (1, 9), (5, 17), (15, 26), (35, 30), (65, 29), (90, 26), (115, 27), (150, 36), (185, 47), (215, 50), (245, 46), (268, 39.5), (284, 26), (294, 4)]
def _arc(P): P = np.array(P, float); d = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))]); return np.column_stack([d / d[-1], P])
_O, _I = _arc(OUTER), _arc(INNER)
KIND = {"ox": dict(heel=22, sole=5.5, spring=21, top=[(0, 7, 0, 96), (.06, 9, 12, 95), (.12, 17, 20, 90), (.2, 36, 24, 75), (.3, 60, 25, 65), (.4, 82, 22, 69), (.5, 97, 16, 80), (.65, 106, 9, 89), (.8, 110, 4, 92), (1, 111, 0, 93)], ridge=[(60, 110), (82, 88), (105, 70), (130, 59), (160, 51), (190, 45), (215, 40), (238, 36), (254, 32), (268, 26.5), (278, 20), (285, 13), (290.5, 0)], eye=(116, 13.5, 5, 10.5), gap=2.6),
        "bo": dict(heel=27, sole=9, spring=13, top=[(0, 14, 0, 152), (.06, 15, 12, 152), (.12, 22, 21, 151), (.2, 38, 27, 149), (.3, 58, 28, 147), (.4, 76, 24, 147), (.5, 88, 17, 149), (.65, 94, 10, 151), (.8, 97, 5, 152), (1, 98, 0, 152)], ridge=[(60, 160), (82, 136), (98, 116), (108, 96), (122, 76), (145, 62), (170, 55), (200, 49), (228, 45), (248, 40), (264, 33), (276, 25), (285, 15), (290.5, 0)], eye=(100, 0, 8, 12), gap=5.)}
def zb(K, x): return K["heel"] * (1 - sm(76, 172, x)) + K["spring"] * np.clip((x - 200) / 94, 0, 2) ** 2      # underside of the sole over the ground
def outline(u, ins=0.):      # u 0 heel, .25 outer side, .5 toe, .75 inner side
    u = np.asarray(u, float) % 1; b = np.where(u <= .5, u * 2, 2 - u * 2); p = np.where((u <= .5)[..., None], crv(_O, b), crv(_I, b)); e = 1e-3; q = lambda w: (lambda w: np.where((w <= .5)[..., None], crv(_O, np.clip(w * 2, 0, 1)), crv(_I, np.clip(2 - w * 2, 0, 1))))(w % 1); d = q(u + e) - q(u - e); d /= np.linalg.norm(d, axis=-1, keepdims=True) + 1e-9; n = np.stack([-d[..., 1], d[..., 0]], -1); return p + n * np.asarray(ins)[..., None], -n      # inset point, outward normal
def upper(kd, u, v, dense=160):
    """surface of the leather: u round the foot, v from the welt (0) to the top edge (1), equal steps along the leather; mm"""
    K = KIND[kd]; u = np.asarray(u, float) % 1; b = np.where(u <= .5, u * 2, 2 - u * 2); sd = np.where(u <= .5, -1., 1.); x0 = outline(u)[0][:, 0]; B, n = outline(u, 1.5 + 3.5 * sm(70, 190, x0)); T = crv(K["top"], b); T[:, 1] *= sd; w = np.linspace(0, 1, dense); zt = lambda x: zb(K, x) + K["sole"]
    e = (w ** 1.25)[None, :, None]; A = np.zeros((len(u), dense, 3)); A[..., :2] = B[:, None] * (1 - e) + T[:, None, :2] * e + n[:, None] * (np.sin(pi * w ** .75) * (4.5 if kd == "ox" else 5.5))[None, :, None]; A[..., 2] = zt(B[:, 0])[:, None] * (1 - w) + T[:, 2][:, None] * w
    wf = (w ** 1.7)[None, :, None]; ct = B - n * np.minimum(.62 * np.linalg.norm(B - T[:, :2], axis=1), 30.)[:, None]; P2 = B[:, None] * (1 - wf) ** 2 + 2 * ct[:, None] * wf * (1 - wf) + T[:, None, :2] * wf ** 2; x = P2[..., 0]; xx = np.linspace(0, 294, 600); oo, ii = np.interp(xx, *np.array(OUTER, float).T), np.interp(xx, *np.array(INNER, float).T); ins = 1.5 + 3.5 * sm(70, 190, xx); yo, yi = np.interp(x, xx, oo + ins), np.interp(x, xx, ii - ins); c = (yo + yi) / 2; hw = np.maximum((yi - yo) / 2, 1.); R_ = np.maximum(np.interp(x, *np.array(K["ridge"], float).T), 0)
    yn = np.clip(abs(P2[..., 1] - c * (1 - .0)) / hw, 0, 1); f = (1 - yn ** 2.3) ** .55; cap = np.minimum(1, f / .5); C = np.zeros_like(A); h = R_ * f; h[:, 0] = 0; C[..., :2] = P2 + n[:, None] * (3.6 * np.sin(pi * np.clip(h / 34, 0, 1)) * (1 - w[None]))[..., None]; C[..., 2] = zt(P2[..., 0]) + h; C[..., 2] += (T[:, 2] - C[:, -1, 2])[:, None] * w[None] ** 3
    g = sm(.32, .58, b)[:, None, None]; S = A * (1 - g) + C * g
    if kd == "bo": z = S[..., 2]; S[..., 0] += 9 * sm(80, 150, z) ** 1.5; q = np.exp(-((z - 92 + .10 * S[..., 0]) / 9) ** 2) - .8 * np.exp(-((z - 108 + .06 * S[..., 0]) / 8) ** 2); S[..., :2] -= n[:, None] * (q * 2.6 * (1 - sm(110, 150, S[..., 0])))[..., None]; S[..., 1] += 5 * sm(90, 150, z)      # the shaft sags at the ankle
    else: S[..., 1] -= 2.5 * sm(50, 95, S[..., 2]) * (S[..., 0] < 100)
    x = S[..., 0]; top_ = sm(8, 26, S[..., 2] - zt(x)); S[..., 2] -= top_ * (1.8 * np.exp(-((x - 203) / 7) ** 2) + 1.3 * np.exp(-((x - 188) / 5) ** 2) - 1.0 * np.exp(-((x - 195.5) / 4) ** 2) - 1.2 * np.exp(-((x - 214) / 6) ** 2))
    L = np.concatenate([np.zeros((len(u), 1)), np.cumsum(np.linalg.norm(np.diff(S, axis=1), axis=-1), 1)], 1); v = np.asarray(v, float); O = np.stack([np.stack([np.interp(v * L[i, -1], L[i], S[i, :, k]) for k in range(3)], -1) for i in range(len(u))], 1); return O, L[:, -1]      # [v, u, 3]
def n3(p, mm, seed, o=3):      # value noise in space, so the grain does not stretch with the pattern
    r = rs(seed); out = np.zeros(p.shape[:-1], F32); a = 1.; s = 0
    for k in range(o):
        G_ = r.random((32, 32, 32)).astype(F32) * 2 - 1; q = p / mm + 100; i = np.floor(q).astype(int); f = (q - i).astype(F32); f = f * f * (3 - 2 * f); c = 0
        for e in range(8): w = 1; j = [(e >> d) & 1 for d in range(3)]; w = np.prod([f[..., d] if j[d] else 1 - f[..., d] for d in range(3)], 0); c = c + w * G_[(i[..., 0] + j[0]) % 32, (i[..., 1] + j[1]) % 32, (i[..., 2] + j[2]) % 32]
        out += a * c; s += a; a *= .5; mm = mm / 2
    return out / s
def leather(kd, W, H, seed, col):
    """the painted hide: everything is measured on the shoe itself, in mm"""
    p = Pt(W, H, 1, col, .56, seed); u, v = (np.arange(W) + .5) / W, 1 - (np.arange(H) + .5) / H; S, L = upper(kd, u, v); K = KIND[kd]; x, y, z = S[..., 0], S[..., 1], S[..., 2]; zz = z - zb(K, x) - K["sole"]; Lv = L[None] * v[:, None]; Lt = L[None] - Lv; h = np.zeros((H, W)); sg = np.sign(y); ay = abs(y); N = lambda mm, q, o=3: n3(S, mm, seed + q, o); ox = kd == "ox"; bb = np.where(u <= .5, u * 2, 2 - u * 2)[None]
    def seam(d, s, rows=(2., 4.6), step=.7, pitch=3.1, on=1.):      # d mm from the cut edge, + on the piece that lies on top
        nonlocal h; h += step * sm(-.35, .35, d) * np.exp(-np.maximum(d, 0) / 14) * on; p.mul((.42, .38, .36), .75 * np.exp(-((d + .6) / .9) ** 2) * on); p.mix(np.array(col) * 1.55, .35 * np.exp(-((d - .7) / .7) ** 2) * on)
        for q in rows: st = np.exp(-((d - q) / .42) ** 2) * on; dash = sm(.12, .25, abs((s / pitch) % 1 - .5)); dash = 1 - sm(.36, .46, abs((s / pitch) % 1 - .5)); h += st * (dash * .35 - .28); p.mix((.50, .42, .30), st * dash * .62); p.mul((.35, .32, .3), st * (1 - dash) * .7)
    p.c *= (1 + .16 * N(26, 1, 4) + .10 * N(5, 2))[..., None]; g1 = N(1.5, 3, 2); g2 = N(.7, 4, 2); h += .055 * g1 + .035 * g2; pore = sm(.35, .7, N(1.1, 5, 1)); h -= .05 * pore; p.mul((.7, .68, .66), .35 * pore)
    s = ay + zz
    if ox:
        cap = x - (236 - 5 * (y / 45) ** 2); seam(cap, s, (2., 4.4)); vamp = x - (166 - 1.05 * np.maximum(ay - 9, 0) ** 1.02 - .30 * np.maximum(35 - zz, 0) * (ay > 20)); on = sm(.24, .30, bb); seam(-vamp, s, (1.9, 4.2), on=on * (1 - .0)); ct = 52 + 14 * np.sin(np.clip(zz / 55, 0, 1) * pi / 2) - x; seam(ct, zz, (2.,), step=.5, on=sm(74, 60, zz) * (bb < .5))
    else: vamp = x - (158 - .95 * np.maximum(ay - 11, 0) - .1 * np.maximum(40 - zz, 0)); seam(-vamp, s, (2., 4.6, 9.), step=1.1, on=sm(.24, .30, bb)); ct = 58 + 6 * np.sin(np.clip(zz / 60, 0, 1) * pi) - x; seam(ct, zz, (2., 4.6), step=.8, on=sm(72, 66, zz) * (bb < .5)); seam(Lt * 0 + (zz - 104), x + ay, (2.,), step=.4, on=sm(.02, .06, bb) * (bb < .5))
    d = np.exp(-((Lt - 3.4) / .4) ** 2); dash = 1 - sm(.36, .46, abs((((x + 2 * ay) / 3.1) % 1) - .5)); h += d * (.3 * dash - .22) + .5 * np.exp(-(Lt / 1.6) ** 2); p.mix((.50, .42, .30), d * dash * .55)      # row under the top edge
    h += .5 * np.exp(-((ay - 5) / 1.) ** 2) * (bb < .2) * (x < 40); p.mul((.5, .46, .42), .5 * np.exp(-((ay - 6) / .8) ** 2) * (bb < .2) * (x < 40))      # back strap
    e0, pit, ne, ey = K["eye"]; thr = (166 if ox else 158); gp = K["gap"] * (1 if ox else sm(158, 130, x) * .5 + .6); fa = (bb > .55) * sm(thr - 2, thr - 5, x); tn = fa * sm(gp + .4, gp - .4, ay); h -= 2.0 * tn; p.mul((.42, .40, .38), tn * .8); p.ao *= 1 - .6 * tn; seam(ay - gp - .3, x + z, (2.2,), step=.5, on=fa); 
    for i in range(ne):
        dd = np.minimum(np.linalg.norm(S - eyelet(kd, i, 1), axis=-1), np.linalg.norm(S - eyelet(kd, i), axis=-1)); ring = sm(3.4, 3.0, dd) * sm(1.5, 1.9, dd); hole = sm(1.9, 1.5, dd); p.mix((.40, .32, .20) if not ox else (.12, .09, .07), ring * .9); h += .55 * ring - 1.2 * hole; p.mix((.03, .025, .02), hole); p.me = np.maximum(p.me, ring * (0 if ox else .75)); p.ro -= ring * .12; p.mul((.6, .56, .5), .45 * np.exp(-((dd - 4.) / 1.) ** 2))
    # use: folds over the ball, cracks in them, knocks at the toe and heel, dry upper edges, the line the wet left
    on = sm(9, 24, zz) * sm(170, 182, x) * sm(232, 222, x); cr = 0
    for k, (q, a, dp) in enumerate(((184, .10, .8), (191, -.05, 1.1), (199, .04, 1.4), (207, -.09, 1.3), (216, .12, .8))): d = x - q - a * y - 2.2 * n3(S, 16, seed + 20 + k, 2) - .0016 * y * y; m = np.exp(-(d / 1.25) ** 2) * on * sm(-.5, .2, n3(S, 30, seed + 30 + k, 1) + .3); h -= dp * m; h += dp * .5 * (np.exp(-((d - 3) / 1.7) ** 2) + np.exp(-((d + 3) / 1.7) ** 2)) * on; cr = np.maximum(cr, m)
    net = np.minimum(abs(N(5, 40, 2)), abs(N(3.4, 41, 2))); crack = sm(.05, .012, net) * np.clip(on * sm(.0, .6, N(18, 42)) + .8 * cr + .5 * sm(.25, .6, N(34, 43)), 0, 1); h -= .30 * crack; p.mix(np.array(col) * 1.9 + .05, .45 * cr * sm(-.2, .5, N(4, 44))); p.mul((.35, .30, .27), .7 * crack); p.ro += .22 * cr
    if not ox: m = sm(66, 80, zz) * sm(118, 104, zz) * (x < 130); w_ = np.sin((z + .08 * x + 5 * N(24, 45, 2)) * .62); h += .55 * w_ * m; p.mix(np.array(col) * 1.6, .25 * m * sm(.5, 1, w_))
    sc = sm(.18, .55, N(7, 46, 4)) * np.clip(sm(258, 284, x) * sm(34, 8, zz) + .6 * sm(26, 6, x) * sm(40, 5, zz) + .20, 0, 1); p.mix(np.array(col) * 1.75 + .06, sc * .7); p.ro += .24 * sc; h -= .10 * sc; scr = sm(.80, .92, n3(S * np.array([1, .12, .5]), 1.6, seed + 47, 1)) * sm(.1, .5, N(22, 48)); p.mix(np.array(col) * 2. + .05, .4 * scr); h -= .07 * scr
    lo = sm(16, 0, zz + 5 * N(14, 49)); p.mul((.62, .56, .50), .55 * lo); p.mix((.40, .345, .27), .5 * sm(9, 0, zz + 4 * N(8, 50)) * sm(-.3, .5, N(6, 51))); sl = zz - (21 if ox else 30) - 7 * N(46, 52, 3); p.mix((.62, .585, .52), (.50 * np.exp(-(sl / 1.3) ** 2) + .16 * sm(-9, -1, sl) * (sl < 0)) * sm(-.35, .35, N(12, 53))); p.mul((.80, .76, .72), .5 * sm(3, -3, sl))
    dry = sm(-.1, .6, N(30, 54, 4)); p.mix((.42, .385, .34), .20 * dry); p.ro += .12 * dry + .05 * g1; mo = sm(.42, .62, N(3.2, 55, 3)) * sm(.1, .5, N(40, 56)); p.mix((.60, .61, .54), .30 * mo); p.ro += .2 * mo; p.c *= (1 + .05 * g2)[..., None]; p.ao *= 1 - .45 * sm(4, 0, zz)
    p.z = (h * .001).astype(F32); p.c = np.clip(p.c, .02, 1).astype(F32); p.ro = np.clip(p.ro, .34, .95).astype(F32); p.ao = p.ao.astype(F32); p.me = p.me.astype(F32); Sv, Su = np.gradient(S, axis=0) * MM, np.gradient(S, axis=1) * MM; lu = np.maximum(np.linalg.norm(Su, axis=-1), 1e-5); T = Su / lu[..., None]; k = (Sv * T).sum(-1); lv = np.maximum(np.linalg.norm(Sv - T * k[..., None], axis=-1), 4e-5); hv, hu = np.gradient(p.z); gx = hu / lu; p.g = np.clip((hv - k * gx) / lv, -1.6, 1.6), np.clip(gx, -1.6, 1.6); return p      # slopes along and square to the U direction: the pattern is skewed
def eyelet(kd, i, sd=-1):      # -1 the outer facing, 1 the inner one
    e0, pit, ne, ey = KIND[kd]["eye"]; k = ("e", kd)
    if k not in _M: _M[k] = upper(kd, np.linspace(.28, .72, 240), np.linspace(0, 1, 160))[0]
    G_ = _M[k]; mid = G_[:, 120]; j = np.argsort(abs(mid[:, 0] - (e0 + pit * .72 * i)) if kd == "ox" else abs(mid[:, 2] - np.interp(i / (ne - 1), [0, 1], [zb(KIND[kd], 142) + 80, 141])))[0]; row = G_[j]; h = row[120:] if sd > 0 else row[:121][::-1]; L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(h, axis=0), axis=1))]); return np.array([np.interp(ey, L, h[:, q]) for q in range(3)])
def paint_shoe(P):
    A = Atlas("own_shoe", 2048, 2048, 1, 2, (.2, .14, .1)); A.add("ox", leather("ox", 2036, 540, 7100, (.235, .150, .104))); A.add("bo", leather("bo", 2036, 640, 7200, (.335, .238, .156)))
    for q, (c, cw) in enumerate((((.20, .135, .09), (.30, .22, .14)), ((.235, .17, .115), (.42, .32, .20)))):      # welt with its stitches above, the trimmed edge of the sole below
        p = Pt(320, 13, 6.3, c, .72, 7300 + q); m = p.y < 5.5; p.mix(cw, m * .9); st = np.exp(-((p.y - 2.6) / .62) ** 2) * m; f = (p.x / 3.6) % 1; dash = 1 - sm(.34, .46, abs(f - .5)); p.z += (st * (dash * .55 - .45)) * .001; p.mix((.62, .54, .40), st * dash * .7); p.mul((.4, .35, .3), st * (1 - dash) * .8); p.mul((.35, .3, .27), .8 * sm(1.4, 0, p.y))
        for yl in ((8.3,) if q == 0 else (7.6, 9.8)): p.mul((.40, .35, .3), .7 * np.exp(-((p.y - yl - .12 * p.n(9, 2)) / .22) ** 2)); p.z -= .00025 * np.exp(-((p.y - yl) / .3) ** 2)
        p.c *= (1 + .16 * p.n(9, 4) + .10 * p.n(.8, 2, mx=6))[..., None]; w = sm(.0, .55, p.n(5, 4)); p.mix(np.array(cw) * 1.45, .45 * w * sm(5, 6, p.y)); p.mix((.42, .37, .30), .40 * sm(-.1, .5, p.n(7, 4))); p.z += .00010 * p.n(1., 3) - .0002 * w; A.add("welt%d" % q, p)
    p = Pt(150, 27, 5, (.215, .145, .095), .7, 7310)      # heel: lifts of leather, a rubber top piece
    for i, yl in enumerate((4.6, 9.2, 13.8, 18.4)): d = p.y - yl - .15 * p.n(12, 2); p.mul((.35, .3, .26), .8 * np.exp(-(d / .28) ** 2)); p.z -= .0003 * np.exp(-(d / .35) ** 2); p.c *= (1 + (.06 if i % 2 else -.04) * ((p.y > yl) & (p.y < yl + 4.6)))[..., None]
    p.mix((.10, .095, .09), .92 * sm(20.6, 20.9, p.y)); p.c *= (1 + .16 * p.n(7, 4) + .06 * p.n(.7, 2, mx=40))[..., None]; w = sm(.05, .5, p.n(6, 4)); p.mix((.46, .36, .25), .42 * w); p.mix((.42, .37, .30), .45 * sm(0, .5, p.n(8, 3)) * sm(10, 26, p.y)); p.z += .0001 * p.n(1, 3) - .00025 * w; A.add("heel", p)
    p = Pt(100, 60, 5, (.42, .33, .235), .9, 7320); p.c *= (1 + .12 * p.n(20, 4) + .06 * p.n(.6, 2))[..., None]; p.mul((.5, .44, .38), .7 * sm(-.1, .5, p.n(16, 4))); p.mul((.55, .48, .42), .8 * sm(14, 0, p.y)); tw_ = np.sin(p.x * 5.2) * np.sin(p.y * 5.2); p.z += .00007 * tw_; p.c *= (1 + .05 * tw_)[..., None]; A.add("lining", p)
    p = Pt(80, 60, 5, (.215, .14, .095), .62, 7330); p.c *= (1 + .16 * p.n(12, 4))[..., None]; p.z += .00006 * p.n(1.4, 2) + .0002 * p.n(9, 3); ed = p.edge(); p.mul((.4, .36, .33), .7 * np.exp(-((ed - 3) / .4) ** 2)); p.mix((.44, .34, .24), .5 * sm(1.4, .3, ed) + .25 * sm(.1, .6, p.n(6, 4))); A.add("tongue", p)
    p = Pt(40, 5, 8, (.17, .13, .10), .85, 7340); tw_ = np.sin((p.x * 1.0 + p.y * 1.3) * 5) * np.sin((p.x * 1.0 - p.y * 1.3) * 5); p.c *= (1 + .30 * tw_ + .16 * p.n(5, 3))[..., None]; p.z += .00018 * tw_; p.mix((.42, .37, .31), .35 * sm(-.1, .5, p.n(4, 3))); A.add("lace", p)
    p = Pt(294, 104, 3.2, (.40, .295, .19), .82, 7350); hp = ((p.x - 42) / 34) ** 2 + ((p.y - 52) / 25) ** 2; bp = ((p.x - 205) / 46) ** 2 + ((p.y - 52 - .1 * (p.x - 205)) / 36) ** 2; p.c *= (1 + .10 * p.n(24, 4))[..., None]; p.mul((.42, .36, .31), .75 * sm(1.25, .5, hp + .3 * p.n(12, 3)) + .7 * sm(1.3, .5, bp + .3 * p.n(12, 3))); p.mul((.4, .35, .3), .6 * sm(6, 0, p.edge())); p.z += .00008 * p.n(1.2, 3) - .0004 * sm(1.3, .4, hp)
    j = Ink(60, 34, 3.2); j.put(30, 13, "Hale & Son", "snell", 11, "c"); j.put(30, 21, "BOOTMAKERS", "gill", 4, "c", .6); j.put(30, 27, "MERROW, VERMONT", "gill", 3.2, "c", .4); m = np.rot90(j.cov()[:int(34 * 3.2), :int(60 * 3.2)], 1); y0, x0 = p.ny // 2 - m.shape[0] // 2, int(24 * 3.2); q = p.c[y0:y0 + m.shape[0], x0:x0 + m.shape[1]]; a = (m * (.62 - .45 * sm(-.2, .4, p.n(5, 4)[y0:y0 + m.shape[0], x0:x0 + m.shape[1]])))[..., None]; q[:] = q * (1 - a) + np.array([.66, .54, .28], F32) * a; A.add("insole", p)
    p = Pt(294, 104, 3.2, (.36, .27, .18), .8, 7360); p.c *= (1 + .16 * p.n(28, 4) + .10 * p.n(1.2, 3))[..., None]; bp = ((p.x - 212) / 58) ** 2 + ((p.y - 52) / 40) ** 2; w = sm(1.5, .3, bp + .4 * p.n(14, 4)); p.mix((.27, .225, .18), .75 * w); p.z -= .0006 * w; h_ = sm(.10, .0, ((p.x - 214) / 40) ** 2 + ((p.y - 56) / 34) ** 2 + .10 * p.n(9, 3) - .02); p.mix((.10, .08, .065), h_); p.z -= .0016 * h_; ed = p.edge()
    s_ = sm(.45, .85, n_ := p.n(1.3, 2, mx=16)); p.mix((.52, .43, .32), .35 * s_); p.z -= .0002 * s_; p.mix((.44, .39, .32), .45 * sm(0, .5, p.n(18, 4)))
    for a in np.linspace(0, 2 * pi, 15)[:-1]:      # nails of the heel
        for (cx, rx, ry, k) in ((36, 27, 24, 1),): d = np.hypot(p.x - cx - rx * math.cos(a), p.y - 52 - ry * math.sin(a)); p.mix((.30, .22, .15), sm(1.7, 1.3, d)); p.me = np.maximum(p.me, sm(1.6, 1.3, d) * .5); p.z += .0003 * sm(1.7, 1., d); p.mul((.4, .3, .24), .6 * np.exp(-((d - 1.9) / .7) ** 2))
    A.add("under", p); A.save()
# ==== shapes ============================================================================================================================
MM = .001; CELL = {}
def cell(a, k):
    if a not in CELL: CELL[a] = json.load(open(f"{CACHE}/{a}.json"))
    j = CELL[a]; x, y, w, h, wm, hm = j["c"][k]; return x / j["W"], 1 - (y + h) / j["H"], w / j["W"], h / j["H"], wm, hm
def cuv(a, k, u, v): x, y, w, h, _, _ = cell(a, k); return np.stack(np.broadcast_arrays(x + np.clip(u, 0, 1) * w, y + np.clip(v, 0, 1) * h), -1).astype(F32)
def X(x=0, y=0, z=0, rx=0, ry=0, rz=0): return M.Translation((x, y, z)) @ Euler((rx, ry, rz)).to_matrix().to_4x4()
def lines(P, tol, ax=0):      # which rows (ax 0) or columns of a grid are worth keeping: drops the straightest first while nothing moves more than tol
    L = P if ax == 0 else np.swapaxes(P, 0, 1); n = len(L); k = list(range(n)); s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(L, axis=0), axis=-1).mean(1) + 1e-9)])
    def e(a, b): f = ((s[a:b + 1] - s[a]) / (s[b] - s[a]))[:, None, None]; return np.linalg.norm(L[a:b + 1] - L[a] * (1 - f) - L[b] * f, axis=-1).max()
    while len(k) > 2:
        c = [e(k[i - 1], k[i + 1]) for i in range(1, len(k) - 1)]; i = int(np.argmin(c))
        if c[i] > tol: break
        k.pop(i + 1)
    return np.array(k)
def thin(tol, P, *o): j, i = lines(P, tol), lines(P, tol, 1); return [q[j][:, i] if q is not None else None for q in (P, *o)]
class G:
    """a piece: arrays of vertices and faces, joined at the end"""
    def __init__(s, name, seed=1): s.n = name; s.v = []; s.f = []; s.uv = []; s.m = []; s.t = []; s.nv = 0; s.mats = []; s.q = []; s.r = random.Random(seed)
    def add(s, v, f, uv, m, tint=(1, 1, 1), x=None, nrm=None):      # v (n,3) metres, f list of index tuples, uv per vertex
        v = np.asarray(v, float).reshape(-1, 3)
        if x is not None: q = np.array(x); v = v @ q[:3, :3].T + q[:3, 3]
        if m not in s.mats: s.mats.append(m)
        f = np.asarray(f, int); s.v.append(v); s.f.append(f + s.nv); s.uv.append(np.asarray(uv, F32).reshape(-1, 2)); s.m.append(np.full(len(f), s.mats.index(m))); s.t.append(np.broadcast_to(np.array(tint, F32), (len(v), 3))); s.q.append(np.zeros((len(v), 3)) if nrm is None else np.broadcast_to(np.asarray(nrm, float) @ (np.eye(3) if x is None else np.array(x)[:3, :3].T), (len(v), 3))); s.nv += len(v); return s
    def grid(s, P, uv, m, tint=(1, 1, 1), x=None, flip=False, mask=None, tol=0, nrm=None):      # P[j, i] ; faces look along di x dj
        if tol:
            if not isinstance(flip, bool): P, uv, flip = thin(tol, np.asarray(P, float), uv, np.broadcast_to(flip, P.shape))
            else: P, uv = thin(tol, np.asarray(P, float), uv)
        ny, nx = P.shape[:2]; j, i = np.mgrid[0:ny - 1, 0:nx - 1]; a = (j * nx + i).ravel()
        if mask is not None: a = a[mask.ravel()]
        f = np.stack([a, a + 1, a + nx + 1, a + nx], 1)
        if not isinstance(flip, bool):      # given as a field of outward directions
            p = np.asarray(P, float).reshape(-1, 3); o = np.broadcast_to(flip, P.shape).reshape(-1, 3); n = np.cross(p[f[:, 2]] - p[f[:, 0]], p[f[:, 3]] - p[f[:, 1]]); flip = float((n * o[f].mean(1)).sum()) < 0
        return s.add(P, f[:, ::-1] if flip else f, uv, m, tint, x, nrm)
    def put(s, o, x=None, tint=None):      # another piece, moved
        for v, f, uv, m, t, nq in zip(o.v, o.f, o.uv, o.m, o.t, o.q):
            k = sum(len(q) for q in o.v[:next(i for i, w in enumerate(o.v) if w is v)]); s.add(v, f - k, uv, o.mats[m[0]], t if tint is None else t * np.array(tint, F32), x, nq)
        return s
    def verts(s): return np.concatenate(s.v)
    def tris(s): return np.concatenate([np.concatenate([f[:, [0, 1, 2]], f[:, [0, 2, 3]]]) for f in s.f])
    def bvh(s): return BVHTree.FromPolygons([tuple(v) for v in s.verts()], [tuple(int(q) for q in f) for f in np.concatenate(s.f)])
    def shift(s, d): s.v = [v + np.array(d) for v in s.v]; return s
    def done(s, ao=.09, floor=True, rays=20, low=.42):
        v = s.verts(); f = np.concatenate(s.f); uv = np.concatenate(s.uv); t = np.concatenate(s.t); me = bpy.data.meshes.new(s.n); me.from_pydata(v.tolist(), [], [list(dict.fromkeys(q)) for q in f.tolist()]); me.polygons.foreach_set("material_index", np.concatenate(s.m)); me.polygons.foreach_set("use_smooth", np.ones(len(f), bool)); li = np.empty(len(me.loops), int); me.loops.foreach_get("vertex_index", li); u = me.uv_layers.new(name="UVMap"); u.data.foreach_set("uv", uv[li].ravel())
        me.update(); nr = np.empty(len(v) * 3, F32); me.vertices.foreach_get("normal", nr); nr = nr.reshape(-1, 3)
        if ao:      # what touches or leans over a surface keeps it dark: a few rays per vertex
            bv = BVHTree.FromPolygons([tuple(q) for q in v] + ([(-9, -9, 0), (9, -9, 0), (9, 9, 0), (-9, 9, 0)] if floor else []), [tuple(q) for q in f.tolist()] + ([(len(v), len(v) + 1, len(v) + 2, len(v) + 3)] if floor else [])); g = (1 + 5 ** .5) / 2; D = []
            for i in range(rays): z = 1 - (i + .5) / rays; a = 2 * pi * i / g; q = math.sqrt(1 - z * z); D.append((math.cos(a) * q, math.sin(a) * q, z))
            thinm = np.zeros(len(v), bool); thinm[f[np.array([q in ('own_paper', 'own_news') for q in s.mats])[np.concatenate(s.m)]].ravel()] = True; occ = np.ones(len(v), F32); W = sum(d[2] for d in D)
            for i in range(len(v)):
                n = V(nr[i].tolist()); e = n.orthogonal().normalized(); b = n.cross(e); o = V(v[i].tolist()) + n * .0007; h = 0.
                for d in D:
                    q = bv.ray_cast(o, e * d[0] + b * d[1] + n * d[2], ao)
                    if q[0] is not None: h += d[2] * (1 - .6 * q[3] / ao)
                occ[i] = 1 - h / W if n.z > -.3 or not thinm[i] else max(.7, 1 - h / W)      # light comes through a sheet
            t = t * (low + (1 - low) * np.clip(occ * 1.12, 0, 1))[:, None]
        bpy.data.meshes.remove(me); np.savez(f"{CACHE}/p_{s.n}.npz", v=v, f=f, uv=uv, m=np.concatenate(s.m), c=np.clip(t, 0, 1), q=np.concatenate(s.q), mats=np.array(s.mats))
        lo, hi = v.min(0), v.max(0); log("PIECE %-15s %6d tris  x %.3f %.3f  y %.3f %.3f  z %.4f %.3f  %s" % (s.n, sum(len(set(q)) - 2 for q in f.tolist()), lo[0], hi[0], lo[1], hi[1], lo[2], hi[2], " ".join(s.mats)))
def mesh(n):      # a finished piece out of the cache
    d = np.load(f"{CACHE}/p_{n}.npz"); v, f, uv = d["v"], d["f"], d["uv"]; me = bpy.data.meshes.new(n); me.from_pydata(v.tolist(), [], [list(dict.fromkeys(q)) for q in f.tolist()]); me.polygons.foreach_set("material_index", d["m"]); me.polygons.foreach_set("use_smooth", np.ones(len(f), bool)); li = np.empty(len(me.loops), int); me.loops.foreach_get("vertex_index", li); me.uv_layers.new(name="UVMap").data.foreach_set("uv", uv[li].ravel())
    for m in d["mats"]: me.materials.append(MATS(str(m)))
    ca = me.color_attributes.new("Color", "FLOAT_COLOR", "POINT"); c = np.ones((len(v), 4), F32); c[:, :3] = d["c"]; ca.data.foreach_set("color", c.ravel()); me.color_attributes.active_color = ca; me.update(); q = d['q']; k = abs(q).sum(1) > 0; n0 = np.empty(len(v) * 3, F32); me.vertices.foreach_get('normal', n0); n0 = n0.reshape(-1, 3); n0[k] = q[k] / np.linalg.norm(q[k], axis=1, keepdims=True); me.normals_split_custom_set_from_vertices(n0.tolist()) if k.any() else None; o = bpy.data.objects.new(n, me); bpy.context.collection.objects.link(o)
_M = {}
def MATS(n):
    if n in _M: return _M[n]
    m = _M[n] = bpy.data.materials.new(n); m.use_nodes = True; nt = m.node_tree; bs = next(q for q in nt.nodes if q.type == 'BSDF_PRINCIPLED'); L = nt.links.new; T = {}
    for k in ("albedo", "normal", "orm"): T[k] = nt.nodes.new("ShaderNodeTexImage"); T[k].image = bpy.data.images.load(f"{CACHE}/{n}_{k}.jpg"); T[k].image.name = f"{n[4:]}_{k}"; T[k].image.colorspace_settings.name = 'sRGB' if k == "albedo" else 'Non-Color'
    nm = nt.nodes.new("ShaderNodeNormalMap"); sp = nt.nodes.new("ShaderNodeSeparateColor"); L(T["albedo"].outputs[0], bs.inputs["Base Color"]); L(T["normal"].outputs[0], nm.inputs["Color"]); L(nm.outputs[0], bs.inputs["Normal"]); L(T["orm"].outputs[0], sp.inputs[0]); L(sp.outputs[1], bs.inputs["Roughness"]); L(sp.outputs[2], bs.inputs["Metallic"]); return m
# ---- a bound book: the case is one sheet (boards 2.4 mm, sunk joints, rounded back), the leaves a block hollow at the front edge
def _case(path, th, s, h, key, bump, g, x, tint, r, inner=True, W=None, warp=None, tol=.1):      # path (x, z) in mm along s, outside to the right of travel
    ys = np.array([0, 2.2, 8, h / 2, h - 8, h - 2.2, h]); n = len(s); d = np.gradient(path, axis=0); d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-9; nr = np.stack([-d[:, 1], d[:, 0]], 1); W = W or s[-1]
    P = np.zeros((7, n, 3)); I = np.zeros((7, n, 3)); P[..., 0] = path[:, 0]; P[..., 2] = path[:, 1]; P[..., 1] = ys[:, None] - h / 2; q = path - nr * th[:, None]; I[..., 0] = q[:, 0]; I[..., 2] = q[:, 1]; I[..., 1] = P[..., 1]
    N = np.zeros((7, n, 3)); N[..., 0] = nr[:, 0]; N[..., 2] = nr[:, 1]; T3 = np.zeros((n, 3)); T3[:, 0] = d[:, 0]; T3[:, 2] = d[:, 1]
    for a, (j, js) in enumerate(((0, 1), (6, -1))):      # corners: rounded, knocked in and mushroomed; the caps of the spine give way
        for e, (i, is_) in enumerate(((0, 1), (n - 1, -1))):
            b = min(1.2, bump[a * 2 + e]); 
            for A in (P, I): A[j, i] += T3[i] * is_ * (.7 + b) + np.array([0, js * (.7 + b), 0]); A[j, i + is_] += np.array([0, js * (.15 + .35 * b), 0]); A[j + js, i] += T3[i] * is_ * (.15 + .35 * b)
            P[j, i] += N[j, i] * b * .35; P[j + js, i + is_] += N[j, i] * b * .22
        k = (s > s[0] + 30) & (abs(s - W / 2) < th[n // 2] * 0 + (s[-1] - s[0]) * .5 - 60) & (th < 2); c = r.uniform(.2, 1.4)
        for A in (P, I): A[j, k, 1] += js * c * (.6 + .4 * np.sin(np.arange(k.sum()) * 1.7))
    if warp is not None: P[..., 2] += warp(P); I[..., 2] += warp(I)
    U = cuv("own_book", key, np.broadcast_to(s / W, (7, n)), np.broadcast_to((ys / h)[:, None], (7, n))); Z = np.concatenate([P, I], -1).reshape(7, n, 2, 3); ri, ci = lines(Z.reshape(7, -1, 3), tol), lines(np.swapaxes(Z, 1, 2).reshape(14, n, 3), tol, 1); ci = np.array(sorted({*ci, 0, n - 1} | ({int(np.argmax(th < 2)), n - 1 - int(np.argmax(th[::-1] < 2))})))
    P, I, U, th, T3 = P[ri][:, ci], I[ri][:, ci], U[ri][:, ci], th[ci], T3[ci]; m, n = len(ri), len(ci); g.grid(P * MM, U, "own_book", tint, x); keep = np.broadcast_to((th[:-1] > 2) & (th[1:] > 2) | (inner == 2), (m - 1, n - 1)); g.grid(I * MM, U, "own_book", tint, x, True, keep) if inner else None; e = m - 1
    ring = [(0, i) for i in range(n)] + [(j, n - 1) for j in range(1, m)] + [(e, i) for i in range(n - 2, -1, -1)] + [(j, 0) for j in range(m - 2, 0, -1)]; jj, ii = np.array(ring).T; o, q = P[jj, ii], I[jj, ii]; mid = (o + q) / 2; out = np.zeros_like(o); out[jj == 0, 1] -= .6; out[jj == e, 1] += .6; e0, e1 = ii == 0, ii == n - 1; out[e0] -= T3[0] * .6; out[e1] += T3[n - 1] * .6
    R_ = np.stack([o, mid + out + (o - mid) * .45, mid + out - (o - mid) * .45, q] if tol < .15 else [o, mid + out, q] if tol < .28 else [o, q]); R_ = np.concatenate([R_, R_[:, :1]], 1); u = U[jj, ii]; u = np.concatenate([u, u[:1]]); uin = np.stack([np.where(ii == 0, 1, np.where(ii == n - 1, -1, 0)), np.where(jj == 0, 1, np.where(jj == e, -1, 0))], 1); uin = np.concatenate([uin, uin[:1]]) * (np.array(cell("own_book", key)[2:4]) / np.array([W, h]))[None]; g.grid(R_ * MM, np.stack([u + uin * q for q in np.linspace(0, 2.8, len(R_))]), "own_book", tint, x, np.concatenate([out, out[:1]]))
def _spine(t, S, w):      # stations along the flat case: s (atlas mm), x, z of a closed book
    rise = .17 * t if t > 20 else .05 * t; xf = (w + JG + rise) / 2; xb = xf - w; xs = xb - JG; a = np.linspace(-1, 1, 9); a = np.sign(a) * abs(a) ** .8; z = t / 2 + a * (t / 2 - .5); arcx = xs - rise * np.sqrt(np.clip(1 - abs(a) ** 2.3, 0, 1))
    lo = [(0, xf, 0), (2.2, xf - 2.2, 0), (8, xf - 8, 0), (w * .5, xf - w * .5, 0), (w - 6, xb + 6, 0), (w - .6, xb + .6, .05), (w + 1.4, xb - 1.4, 1.35), (w + 3.6, xb - 3.6, 1.75), (w + 5.6, xb - 5.6, 1.1)]; mid = [(w + JG + (q + 1) / 2 * S, x_, z_) for q, x_, z_ in zip(a, arcx, z)]; hi = [(2 * w + 2 * JG + S - s_, x_, t - z_) for s_, x_, z_ in lo[::-1]]; return np.array(lo + mid + hi), xf, xb, xs, rise
def closed(key, r, warp=1., q=1, tint=None, tol=.1):
    """lying on its back cover, spine to -x, head to +y; millimetres scaled to metres"""
    _, w, h, t = BD[key][:4]; g = G(key); S = arc_len(t); A, xf, xb, xs, rise = _spine(t, S, w); th = np.where((A[:, 0] < w - .1) | (A[:, 0] > w + 2 * JG + S + .1), 2.4, 1.1); v = r.uniform(.90, 1.0); tint = tint or (v, v * r.uniform(.96, 1.0), v * r.uniform(.92, 1.0)); lift = warp * r.uniform(.4, 2.0); tw_ = r.uniform(-1, 1) * warp
    wf = lambda P: np.where(P[..., 2] > t / 2, np.clip((P[..., 0] - xb) / w, 0, 1) ** 2 * (lift + tw_ * P[..., 1] / h * 2), 0)
    _case(A[:, 1:], th, A[:, 0], h, key, [max(0, r.gauss(.8, 1.3)) for _ in range(4)], g, None, tint, r, inner=q > 0, warp=wf, tol=tol)
    a = np.linspace(-1, 1, 11); z = 2.4 + (a + 1) / 2 * (t - 4.8); xl = xs + 1.6 - rise * np.sqrt(np.clip(1 - abs(a) ** 2.3, 0, 1)); xr = xf - 3.2 - rise * .85 * (1 - a * a) + np.array([r.gauss(0, .16 if t > 24 else .08) for _ in a]); y0, y1 = -h / 2 + 3, h / 2 - 3; e = edge_(key); vs = np.linspace(.02, .98, 11) if r.random() < .5 else np.linspace(.98, .02, 11); u0 = r.uniform(0, .10)
    zr = z + (a + 1) / 2 * lift * .5      # the fanning at the front follows the bowed board
    yy = np.array([y0, 0, y1]); F = np.zeros((11, 3, 3)); F[..., 0] = xr[:, None] + np.array([0, .5, 0]); F[..., 1] = yy; F[..., 2] = zr[:, None]; g.grid(F * MM, cuv("own_book", e, u0 + (yy - y0)[None] / 250 * np.ones((11, 1)), vs[:, None] * np.ones((1, 3))), "own_book", tint, None, np.array([1., 0, 0]), tol=tol * MM) if q else None
    for y_, fl in ((y1, True), (y0, False))[:1 + q]:
        k = np.array([0, .12, .5, 1.]); H = np.zeros((11, 4, 3)); H[..., 0] = xl[:, None] * (1 - k) + xr[:, None] * k; H[..., 1] = y_; H[..., 2] = z[:, None] * (1 - k) + zr[:, None] * k; g.grid(H * MM, cuv("own_book", e, u0 + (H[..., 0] + w / 2) / 250, vs[:, None] * np.ones((1, 4))), "own_book", (np.array(tint) * .93), None, np.array([0, y_, 0.]), tol=tol * MM * 1.5)
        if q and tol < .4:      # head band
            b = np.linspace(-.93, .93, 9); bx = xs + 1.3 - rise * np.sqrt(np.clip(1 - abs(b) ** 2.3, 0, 1)); bz = t / 2 + b * (t / 2 - 2); c = np.array([(-.6, -.6), (-.2, .9), (1.0, .9), (1.6, -.4)]); s_ = 1 if y_ > 0 else -1; B = np.zeros((9, 4, 3)); B[..., 0] = bx[:, None] + c[:, 0]; B[..., 1] = y_ + s_ * c[:, 1]; B[..., 2] = bz[:, None]; hb = hash_(key + "b") % 2; g.grid(B * MM, cuv("own_book", "band", (.02 + .53 * hb + np.linspace(0, .40, 9))[:, None] * np.ones((1, 4)), np.linspace(.1, .9, 4)[None] * np.ones((9, 1))), "own_book", tint, None, np.array([0, y_, 0.]), tol=tol * MM * 1.5)
    g.dim = (w + JG + rise, h, t); g.xs = xf; return g
def hash_(s): return sum(ord(c) * (i * 7 + 3) for i, c in enumerate(s))
def edge_(key): return "edge%d" % (1 if key == "b03" else (0, 2, 3)[hash_(key) % 3])      # the water-stained one only now and then
def rotY(p, c, a): ca, sa = math.cos(a), math.sin(a); q = p - c; return np.stack([q[..., 0] * ca - q[..., 1] * sa, q[..., 0] * sa + q[..., 1] * ca], -1) + c      # in (x, z)
def opened(key, r, at=.5, al=0., ar=0., pg=("page0", "page1"), leaves=3, sag=1., tol=.08):
    """open, face up, gutter on x = 0; al, ar = how far each half is folded up. The left hand is the front board"""
    _, w, h, t = BD[key][:4]; g = G(key); S = arc_len(t); W = 2 * w + 2 * JG + S; v = r.uniform(.9, 1); tint = (v, v, v * .97); ph = min(h, 222) - 6; tb = t - 5
    s = np.array([0, 2.2, 8, w * .5, w - 6, w - .6, w + 1.4, w + 3.6, w + 5.6] + [w + JG + q * S for q in np.linspace(0, 1, 9)]); s = np.concatenate([s, W - s[:9][::-1]]); x_ = W / 2 - s; z_ = np.where(abs(x_) < S / 2, -.0 + 1.5 * (1 - (x_ / (S / 2)) ** 2) * 0, 0) + np.interp(abs(x_), [S / 2 + 1, S / 2 + 2.6, S / 2 + 5, S / 2 + JG], [.2, 1.5, 1.5, 0]) * (abs(x_) > S / 2) * (abs(x_) < S / 2 + JG)
    path = np.stack([x_, z_], 1); cR, cL = np.array([S / 2 + JG / 2, 1.]), np.array([-S / 2 - JG / 2, 1.])      # s runs from the back board (right) to the front board (left)
    bend = lambda p: np.where((p[..., :1] > S / 2 + JG / 2), rotY(p, cR, ar), np.where(p[..., :1] < -S / 2 - JG / 2, rotY(p, cL, -al), p)); th = np.where(abs(x_) > S / 2 + JG - .2, 2.4, 1.1)
    _case(bend(path), th, s, h, key, [max(0, r.gauss(.8, 1.3)) for _ in range(4)], g, None, tint, r, inner=2, W=W, tol=tol); e = edge_(key); bw = w + JG + S / 2 - 6 - S / 2; y0, y1 = -ph / 2, ph / 2; yy = np.linspace(y0, y1, 5)
    for sd in (-1, 1):
        T = tb * (at if sd < 0 else 1 - at); u = np.linspace(0, 1, 22) ** 1.5; x0 = .15; L = bw + S / 2 - 3; xx = x0 + u * (L - x0); f = (.22 + .78 * np.sin(np.clip(xx / 27, 0, 1) * pi / 2) ** .9) * (1 - .20 * sag * u ** 1.6) + .03 * np.sin(u * 5 + sd); top = np.stack([sd * xx, 2.6 + T * f], 1); bot = np.stack([sd * np.clip(xx, x0, L - T * .22), np.full(22, 2.6)], 1); ang = ar if sd > 0 else -al; c = cR if sd > 0 else cL
        # leaves near the gutter stay where they are sewn, the rest turn with the board
        k = sm(0, 30, xx)[:, None]; top = top * (1 - k) + rotY(top, c, ang) * k; bot = bot * (1 - k) + rotY(bot, c, ang) * k; arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(top, axis=0), axis=1))]); arc /= arc[-1]; pu = arc if sd > 0 else 1 - arc; name = pg[0 if sd < 0 else 1]
        P = np.zeros((5, 22, 3)); P[..., 0] = top[:, 0]; P[..., 2] = top[:, 1]; P[..., 1] = yy[:, None]; P[..., 2] += .5 * np.sin(yy[:, None] / 40 + sd) * u; g.grid(P * MM, cuv("own_paper", name, np.broadcast_to(pu, (5, 22)), np.broadcast_to(((yy - y0) / ph)[:, None], (5, 22))), "own_paper", (1, 1, 1), None, sd < 0, tol=tol * MM)
        for y_, fl in ((y1, sd > 0), (y0, sd < 0)):
            z5 = np.linspace(0, 1, 4); H = np.zeros((4, 22, 3)); H[..., 0] = bot[:, 0] * (1 - z5[:, None]) + top[:, 0] * z5[:, None]; H[..., 2] = bot[:, 1] * (1 - z5[:, None]) + top[:, 1] * z5[:, None]; H[-1, :, 2] = P[0 if y_ < 0 else -1, :, 2]; H[..., 1] = y_; g.grid(H * MM, cuv("own_book", e, xx[None] / 250 * np.ones((4, 1)), (.03 + .94 * z5 * T / 40)[:, None] * np.ones((1, 22))), "own_book", (.97, .95, .92), None, np.array([0, y_, 0.]), tol=tol * MM)
        z5 = np.linspace(0, 1, 7); F = np.zeros((7, 5, 3)); jit = np.array([0] + [r.gauss(0, .5) for _ in range(5)] + [0])[:, None] * MM; F[..., 0] = (bot[-1, 0] * (1 - z5) + top[-1, 0] * z5)[:, None] + jit * 1000 * sd; F[..., 1] = yy; F[..., 2] = (bot[-1, 1] * (1 - z5) + top[-1, 1] * z5)[:, None]; F[-1, :, 2] = P[:, -1, 2]; g.grid(F * MM, cuv("own_book", e, ((yy - y0) / 250)[None] * np.ones((7, 1)), (.03 + .94 * z5 * T / 40)[:, None] * np.ones((1, 5))), "own_book", (1, .98, .95), None, np.array([sd * 1., 0, 0]), tol=tol * MM * 2)
        for l in range(leaves if sd > 0 else leaves - 1):      # leaves that will not lie down
            up_ = (2 + 6 * l + r.uniform(0, 2)) * (1 if sd > 0 else .6); cv = u ** 1.6 * up_ + .25 + .25 * l; nd = np.array([0, 1.]); tp = top + cv[:, None] * nd - np.stack([sd * u ** 2 * up_ * .16, 0 * u], 1); Q = np.zeros((5, 22, 3)); Q[..., 0] = tp[:, 0]; Q[..., 2] = tp[:, 1] + np.abs(yy[:, None] - r.uniform(-60, 60)) / ph * up_ * .5 * u ** 2 + .5 * np.sin(yy[:, None] / 40 + sd) * u; Q[..., 1] = yy[:, None]
            last = l == (leaves if sd > 0 else leaves - 1) - 1; n2 = name if last else "page%d" % r.randint(4, 7); U = lambda q, m_: cuv("own_paper", q, np.broadcast_to(m_, (5, 22)), np.broadcast_to(((yy - y0) / ph)[:, None], (5, 22))); g.grid(Q * MM, U(n2, pu), "own_paper", (1, 1, 1), None, sd < 0, tol=tol * MM); g.grid((Q - np.array([0, 0, .12])) * MM, U("page4", 1 - pu), "own_paper", (.94, .92, .88), None, sd > 0, tol=tol * MM)
    g.dim = (W, h, t); return g
# ---- falling: rigid bodies on whatever is already lying there
def drop(still, moving, frames=170, fr=.7):
    """still: [G], moving: [(G, matrix)] -> matrices at rest"""
    sc = bpy.data.scenes.new("drop"); bpy.context.window.scene = sc; sc.gravity = (0, 0, -9.81); bpy.ops.rigidbody.world_add(); w = sc.rigidbody_world; w.substeps_per_frame = 40; w.solver_iterations = 60; sc.frame_end = frames; w.point_cache.frame_end = frames; obs = []
    def mk(v, f, x, kind, shape, mass=1.):
        me = bpy.data.meshes.new("d"); me.from_pydata([tuple(q) for q in v], [], [tuple(int(a) for a in q) for q in f]); o = bpy.data.objects.new("d", me); o.matrix_world = x; sc.collection.objects.link(o); bpy.context.view_layer.objects.active = o; o.select_set(True); bpy.ops.rigidbody.object_add(type=kind); b = o.rigid_body; b.collision_shape = shape; b.friction = fr; b.restitution = .02; b.use_margin = True; b.collision_margin = .0003; b.mass = mass; b.linear_damping = .08; b.angular_damping = .25; o.select_set(False); return o
    mk([(-4, -4, -.2), (4, -4, -.2), (4, 4, -.2), (-4, 4, -.2), (-4, -4, 0), (4, -4, 0), (4, 4, 0), (-4, 4, 0)], [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], M(), 'PASSIVE', 'BOX')
    for g in still: mk(g.verts(), np.concatenate(g.f), M(), 'PASSIVE', 'MESH')
    for g, x in moving:
        v = g.verts(); lo, hi = v.min(0), v.max(0); obs.append(mk(v, np.concatenate(g.f), x, 'ACTIVE', 'CONVEX_HULL', float(np.prod(hi - lo)) * 600))
    for f in range(1, frames + 1): sc.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get(); out = [o.evaluated_get(dg).matrix_world.copy() for o in obs]; bpy.context.window.scene = bpy.data.scenes[0]
    for o in list(sc.objects): bpy.data.objects.remove(o)
    bpy.data.scenes.remove(sc); return out
# ---- sheets: a thin plate with a memory of how it was folded, lying under its own weight on whatever is below
class Field:
    def __init__(s, r=1.6, d=.003, base=0.): s.d = d; s.n = int(2 * r / d) + 1; s.r = r; s.h = np.full((s.n, s.n), base, F32)
    def solid(s, g):      # tops of a piece, by rays from above
        v = g.verts(); lo, hi = v.min(0), v.max(0); b = g.bvh(); i0, i1 = [int(np.clip((q + s.r) / s.d + e, 0, s.n - 1)) for q, e in ((lo[0], -1), (hi[0], 2))]; j0, j1 = [int(np.clip((q + s.r) / s.d + e, 0, s.n - 1)) for q, e in ((lo[1], -1), (hi[1], 2))]
        for j in range(j0, j1 + 1):
            for i in range(i0, i1 + 1):
                q = b.ray_cast(V((i * s.d - s.r, j * s.d - s.r, 5)), V((0, 0, -1)))
                if q[0] is not None: s.h[j, i] = max(s.h[j, i], q[0].z)
        return s
    def at(s, x, y, k=1):      # highest point within k cells
        i, j = np.clip(np.round((x + s.r) / s.d).astype(int), k, s.n - 1 - k), np.clip(np.round((y + s.r) / s.d).astype(int), k, s.n - 1 - k); return np.max([s.h[j + b, i + a] for a in range(-k, k + 1) for b in range(-k, k + 1)], 0)
    def lay(s, P):      # P[j, i] world points of a sheet's upper side: raise the field under them
        ny, nx = P.shape[:2]; m = 1 + int(max(np.linalg.norm(np.diff(P[..., :2], axis=1), axis=-1).max(), np.linalg.norm(np.diff(P[..., :2], axis=0), axis=-1).max()) / s.d * 1.6); a = np.linspace(0, 1, m + 1)
        A, B, C, D = P[:-1, :-1], P[:-1, 1:], P[1:, :-1], P[1:, 1:]
        for u in a:
            for v in a: q = A * (1 - u) * (1 - v) + B * u * (1 - v) + C * (1 - u) * v + D * u * v; i, j = np.clip(np.round((q[..., 0] + s.r) / s.d).astype(int), 0, s.n - 1).ravel(), np.clip(np.round((q[..., 1] + s.r) / s.d).astype(int), 0, s.n - 1).ravel(); np.maximum.at(s.h, (j, i), q[..., 2].ravel())
def clear(P, F, gap=.00025):      # after thinning: raise the corners of any cell that dips into what lies below
    P = P.copy(); m = 1 + int(max(np.linalg.norm(np.diff(P[..., :2], axis=1), axis=-1).max(), np.linalg.norm(np.diff(P[..., :2], axis=0), axis=-1).max()) / F.d)
    for _ in range(8):
        up_ = np.zeros(P.shape[:2]); bad = 0
        for u in np.linspace(0, 1, m + 1):
            for v in np.linspace(0, 1, m + 1):
                w = np.array([(1 - u) * (1 - v), u * (1 - v), (1 - u) * v, u * v]); q = P[:-1, :-1] * w[0] + P[:-1, 1:] * w[1] + P[1:, :-1] * w[2] + P[1:, 1:] * w[3]; d = np.maximum(F.at(q[..., 0], q[..., 1], 0) + gap - q[..., 2], 0); bad = max(bad, d.max()); d = d / (w @ w)
                for a, (j, i) in enumerate(((0, 0), (0, 1), (1, 0), (1, 1))): s = up_[j:up_.shape[0] - 1 + j, i:up_.shape[1] - 1 + i]; np.maximum(s, d * w[a], out=s)
        if bad < 5e-5: break
        P[..., 2] += up_
    return P
_K = {}
def bendK(ny, nx, dy, dx):
    k = (ny, nx, round(dy, 5), round(dx, 5))
    if k not in _K:
        n = ny * nx; I = lambda j, i: j * nx + i; R_ = []
        for j in range(ny):
            for i in range(1, nx - 1): r = np.zeros(n); r[I(j, i - 1)] = r[I(j, i + 1)] = 1; r[I(j, i)] = -2; R_.append(r / dx ** 2)
        for j in range(1, ny - 1):
            for i in range(nx): r = np.zeros(n); r[I(j - 1, i)] = r[I(j + 1, i)] = 1; r[I(j, i)] = -2; R_.append(r / dy ** 2)
        for j in range(ny - 1):
            for i in range(nx - 1): r = np.zeros(n); r[I(j, i)] = r[I(j + 1, i + 1)] = 1; r[I(j, i + 1)] = r[I(j + 1, i)] = -1; R_.append(r * math.sqrt(2) / dx / dy)
        A = np.array(R_); _K[k] = A.T @ A
    return _K[k]
def settle(rest, x, F, load=2600., gap=.00035, k=1):
    """rest[j, i] = the sheet as it would like to be (z small), x = placement; returns world points lying on F"""
    ny, nx = rest.shape[:2]; q = np.array(x); P = rest.copy(); P[..., 2] = 0; P = P @ q[:3, :3].T + q[:3, 3]; H = (F.at(P[..., 0], P[..., 1], k) + gap).ravel().astype(float); z0 = rest[..., 2].ravel(); dx = np.linalg.norm(rest[0, -1, :2] - rest[0, 0, :2]) / (nx - 1); dy = np.linalg.norm(rest[-1, 0, :2] - rest[0, 0, :2]) / (ny - 1); K = bendK(ny, nx, dy, dx); n = ny * nx; c = K.diagonal().mean(); rhs = K @ z0 - load; z = np.maximum(H, z0 + (H - z0).max()); act = z - H < 1e-4; best = None
    for it in range(60):
        fr = ~act; z = np.where(act, H, 0.)
        if act.sum() < 3: act = act | (np.argsort(H - z0)[::-1].argsort() < 4); continue
        z[fr] = np.linalg.solve(K[np.ix_(fr, fr)] + 1e-3 * np.eye(fr.sum()) * c * 1e-6, rhs[fr] - K[np.ix_(fr, act)] @ H[act]); lam = K @ z - rhs; new = np.where(act, lam > 0, z < H - 1e-6)
        if (new == act).all(): break
        act = new
    P[..., 2] = np.maximum(z, H).reshape(ny, nx); return P
def curl(P, r, w, h, n=1, lift=(6, 22), soft=2.):      # rolls corners and edges up; P local metres, origin in the middle
    for _ in range(n):
        a = r.choice([r.uniform(.5, 1.1), pi - r.uniform(.5, 1.1), pi + r.uniform(.5, 1.1), -r.uniform(.5, 1.1)] if r.random() < .75 else [0, pi / 2, pi, -pi / 2]); d = np.array([math.cos(a), math.sin(a)]); e = abs(d[0]) * w / 2 + abs(d[1]) * h / 2; D = r.uniform(.25, .55) * e; L = r.uniform(*lift) * MM; R_ = D * D / (2 * L); t = np.maximum(P[..., 0] * d[0] + P[..., 1] * d[1] - (e - D), 0); th = t / R_; P[..., 2] += R_ * (1 - np.cos(np.minimum(th, 2.6))); P[..., :2] -= ((t - R_ * np.sin(np.minimum(th, 2.6)))[..., None] * d)
    return P
def flat(w, h, nx, ny, r, wave=2.): x, y = np.meshgrid(np.linspace(-w / 2, w / 2, nx + 1), np.linspace(-h / 2, h / 2, ny + 1)); s = r.random() * 50; z = np.array([[noise.noise(V((a * 9 + s, b * 9, s))) for a in x[0]] for b in y[:, 0]]) * wave * MM; return np.stack([x, y, z], -1)
def page(g, F, r, x, w, h, front, back="blank", nx=8, ny=11, atlas="own_paper", batlas="own_paper", wave=2.5, curls=1, lift=(6, 22), folds=0, torn=0, dog=0, load=2600., tint=None, under=None, span=(0, 0, 1, 1), tol=.0005):
    """one loose sheet, both sides"""
    P = flat(w, h, nx, ny, r, wave); u0, v0, u1, v1 = span; U = np.stack(np.meshgrid(np.linspace(u0, u1, nx + 1), np.linspace(v0, v1, ny + 1)), -1)
    if folds:      # letter folds that never went flat again: crisp, alternating
        for q in range(folds): t = P[..., 1] / h + .5 - (q + 1) / (folds + 1); a = r.uniform(.12, .30) * (1 if q % 2 else -1) * h / (folds + 1); P[..., 2] += np.maximum(0, t) * a * (folds + 1) * .6
        P[..., 2] -= P[..., 2].min()
    if curls: curl(P, r, w, h, curls, lift)
    if torn: t = np.linspace(-1, 1, nx + 1); cut = np.array([.5 + .16 * noise.noise(V((q * 2.2, r.random(), 3))) + r.gauss(0, .012) for q in t]) * 1.; v = np.linspace(0, 1, ny + 1)[:, None] * cut; P[..., 1] = (v - .25) * h; U[..., 1] = v0 + (1 - v) * (v1 - v0) if torn == 2 else v0 + v * (v1 - v0); P[..., 1] *= -1 if torn == 2 else 1; 
    if dog:      # a corner folded right over
        d = (P[..., 0] / w + .5) + (P[..., 1] / h + .5) - 1.78; k = d > 0; P[..., 0] -= np.where(k, d * w * .9, 0); P[..., 1] -= np.where(k, d * h * .9, 0); P[..., 2] += np.where(k, .0012 + d * .02, 0)
    Q = settle(P, x, F, load); Q, U = thin(tol, Q, U); Q = clear(Q, F); F.lay(Q); v = r.uniform(.84, 1.0); tint = tint or (v, v * r.uniform(.955, 1.0), v * r.uniform(.88, .98)); fl = torn == 2
    g.grid(Q, cuv(atlas, front, U[..., 0], U[..., 1]), atlas, tint, None, fl)
    if under or under is None and Q[..., 2].max() - Q[..., 2].min() > .007: g.grid(Q - np.array([0, 0, .00014]), cuv(batlas, back, 1 - U[..., 0], U[..., 1]), batlas, tuple(.95 * q for q in tint), None, not fl)
    return Q
def slab(g, F, r, x, w, h, top, bot, edge, t0, t1, nx=8, ny=10, load=1400., wave=1.5, curls=0, lift=(5, 14), tint=None, side=1, steps=3, uvt=None, uvb=None, pillow=False, gap=.0004, uveb=.5, tol=.0004):
    """a folded newspaper, magazine or filled envelope: thick at the fold (local -x), leaf edges on the other sides. top, bot = (atlas, cell), edge = (atlas, cell)"""
    P = flat(w, h, nx, ny, r, wave); u = np.linspace(0, 1, nx + 1); v = np.linspace(0, 1, ny + 1)
    if curls: curl(P, r, w, h, curls, lift)
    Q = settle(P, x, F, load, gap); UU, VV = np.meshgrid(u, v)
    if pillow: T = t1 + (t0 - t1) * (np.clip(1 - (2 * UU - 1) ** 4, 0, 1) * np.clip(1 - (2 * VV - 1) ** 2, 0, 1)) ** .7
    else: T = (t0 + (t1 - t0) * UU ** .7) * (1 - .12 * abs(2 * VV - 1) ** 3); T[:, 0] *= .55
    Q, T, UU, VV = thin(tol, Q, T, UU, VV) if not pillow else thin(tol * .6, Q + np.stack([T * 0, T * 0, T], -1), T, UU, VV); Q = Q if not pillow else Q - np.stack([T * 0, T * 0, T], -1); Q = clear(Q, F, -.0010); ny, nx = Q.shape[0] - 1, Q.shape[1] - 1; Q[..., 2] += .6 * (T.max() - T) if pillow else 0; A = Q.copy(); A[..., 2] += T; F.lay(A);      # a filled envelope is round on both sides
    vv = r.uniform(.86, 1.); tint = tint or (vv, vv * r.uniform(.96, 1), vv * r.uniform(.9, 1)); ut = uvt or (lambda a, b: (a, b)); ub = uvb or (lambda a, b: (1 - a, b)); g.grid(A, cuv(*top, *ut(UU, VV)), top[0], tint); g.grid(Q, cuv(*bot, *ub(UU, VV)), bot[0], tuple(.9 * q for q in tint), None, True)
    ring = [(0, i) for i in range(nx + 1)] + [(j, nx) for j in range(1, ny + 1)] + [(ny, i) for i in range(nx - 1, -1, -1)] + [(j, 0) for j in range(ny - 1, 0, -1)]; jj, ii = np.array(ring).T; lo, hi = Q[jj, ii], A[jj, ii]; c = Q.reshape(-1, 3).mean(0); out = lo - c; out[:, 2] = 0; q = np.array(x)[:3, :3]; nrm = np.zeros((len(ring), 3)); nrm[jj == 0, 1] -= 1; nrm[jj == ny, 1] += 1; nrm[ii == 0, 0] -= 1; nrm[ii == nx, 0] += 1; nrm /= np.linalg.norm(nrm, axis=1, keepdims=True); nrm = nrm @ q.T; fold = (ii == 0)
    if pillow: rows = [lo, hi]
    else:
        rows = []
        for k in range(steps + 1): f = k / steps; o = np.where(fold, math.sin(f * pi) * min(.0045, t0 * .42), 0 if k in (0, steps) else r.uniform(-.0012, .0022)); rows.append(lo * (1 - f) + hi * f + nrm * np.asarray(o)[..., None])
    Rw = np.stack(rows); Rw = np.concatenate([Rw, Rw[:, :1]], 1); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(Rw[0], axis=0), axis=1))]); _, _, _, _, wm, hm = cell(*edge); uu = np.abs(((L / MM / wm + r.random()) % 2) - 1); vs = np.linspace(0, 1, len(rows)) * min(1, t0 / MM / hm * 1.6) + r.uniform(0, .1); g.grid(Rw, cuv(*edge, np.broadcast_to(uu, Rw.shape[:2]), np.broadcast_to(vs[:, None], Rw.shape[:2])), edge[0], tuple(.97 * q for q in tint), None, np.concatenate([nrm, nrm[:1]]))
    return A
# ==== the pieces ========================================================================================================================
PIECES = {}
def piece(*names):
    def d(f): [PIECES.__setitem__(n, (f, k)) for k, n in enumerate(names)]; return f
    return d
AIR = .0024      # a loose sheet on boards touches here and there and stands this far off elsewhere; it also keeps it above the game's contact shadow, which is drawn 2 mm over the floor
def touch(g):      # the lowest corner comes down to the floor
    v = g.verts(); p = v[v[:, 2].argmin()]
    if p[2] > 1e-5:
        for q in g.v: q[np.linalg.norm(q[:, :2] - p[:2], axis=1) < .0004, 2] -= p[2]
    return g
def rest(g): z = g.verts()[:, 2].min(); return g.shift((0, 0, -z))
@piece("books_stack_a", "books_stack_b", "books_stack_c")
def stack(g, k, r):      # as someone would stack them: big ones low, backs mostly one way, the whole pile leaning a little
    ks = [["b13", "b19", "b05", "b12"], ["b02", "b00", "b06", "b16", "b04", "b05", "b08", "b14", "b18"], ["b13", "b02", "b09", "b00", "b19", "b16", "b08", "b10", "b04", "b03", "b05", "b18"]][k]; z = 0; lx = ly = 0
    ln = [.004, .012, .020][k]; dirs = [[0, 0, pi, 0], [0, 0, pi / 2, 0, 0, pi, 0, 0, 0], [0, 0, pi, 0, 0, pi, 0, 0, 0, 0, pi, 0]][k]
    for i, q in enumerate(ks): top = i == len(ks) - 1; b = closed(q, r, warp=1. if top else .12, tol=.12 if top and k < 2 else [.15, .2, .2][k]); a = pi / 2 * 0 + dirs[i] + r.gauss(0, .06 if i else .02) + (.10 if k == 1 and i == 3 else 0); g.put(b, X(r.gauss(0, .005) + ln * z / .3, r.gauss(0, .006) - ln * .5 * z / .3, z, 0, 0, a)); z += b.dim[2] * MM + .0002 + (.0006 if i < len(ks) - 1 else 0)
    rest(g)
@piece("book_open")
def bopen(g, k, r): g.put(opened("b00", r, .46, .02, .05)); rest(g)
def fallen(g, r, F, keys, poses, spots, height=.42, spread=(.34, .22)):
    st = []
    for (q, p, x) in poses:
        if p == "down": b = opened(q, r, r.uniform(.4, .6), .10, .14, leaves=0, sag=.4, tol=.7); m = X(0, 0, 0, 0, pi, 0)
        elif p == "tent": b = opened(q, r, r.uniform(.4, .6), .62, .55, leaves=0, sag=.4, tol=.7); m = X(0, 0, 0, 0, pi, 0)
        else: b = opened(q, r, r.uniform(.35, .65), .02, r.uniform(.03, .16), ("page6", "page7") if len(st) % 2 else ("page4", "page5"), leaves=2, tol=.4); m = M()
        n = G("s"); n.put(b, X(x[0], x[1], 0, 0, 0, x[2]) @ m); rest(n); n.shift((0, 0, .0002)); st.append(n); g.put(n)
    mv = []
    for i, q in enumerate(keys): b = closed(q, r, warp=.8, tol=.3 if len(keys) < 14 else .52); cx, cy = spots[i % len(spots)]; mv.append((b, X(cx + r.gauss(0, spread[0]) * .5, cy + r.gauss(0, spread[1]) * .5, .20 + height * i, r.gauss(0, .5), r.gauss(0, .5) + (pi if r.random() < .3 else 0), r.random() * 6.28)))
    for _ in range(6):      # one that shoots off sideways spoils the throw: throw again
        ms = drop(st, mv, 150 + 12 * len(mv)); z = [(b.verts() @ np.array(m)[:3, :3].T + np.array(m)[:3, 3]) for (b, _), m in zip(mv, ms)]
        if all(abs(q[:, 0]).max() < 1.25 and abs(q[:, 1]).max() < .75 and q[:, 2].min() > -.002 for q in z): break
        mv = [(b, m @ X(0, 0, 0, 0, 0, r.uniform(.3, 1))) for b, m in mv]; log("again")
    for (b, _), m in zip(mv, ms): g.put(b, m)
@piece("books_spill_a", "books_spill_b")
def spill(g, k, r):
    F = Field()
    if k == 0: poses = [("b03", "down", (-.52, .16, .5)), ("b08", "open", (.30, .30, -.35)), ("b10", "tent", (-.98, -.12, 1.3))]; ks = ["b00", "b05", "b14", "b16", "b11", "b01", "b17", "b12", "b04", "b19", "b07"]; sp = [(-.05, -.05), (-.25, .10), (.22, -.20), (-.10, -.30)]
    else: poses = [("b11", "open", (.52, -.12, .5)), ("b14", "down", (-.52, .26, -.6)), ("b17", "down", (.12, .44, 1.9)), ("b01", "tent", (-.42, -.30, .4)), ("b15", "open", (-.74, -.02, 2.4))]; ks = ["b00", "b05", "b16", "b04", "b09", "b19", "b10", "b03", "b13", "b08", "b02", "b18", "b12", "b07", "b06", "b14", "b05"]; sp = [(0, 0), (.12, .10), (-.18, .05), (.10, -.24), (-.10, -.10)]
    fallen(g, r, F, ks, poses, sp, .13); z = g.verts()[:, 2].min(); log("lowest", round(z * 1000, 2), "mm"); g.shift((0, 0, max(0, -z))); F.solid(g); F.h = np.maximum(F.h, AIR)
    for i in range(7):      # leaves shaken out of them
        for _ in range(60):
            a, q = r.random() * 6.28, r.uniform(.3, .62 + .1 * k); x = X(math.cos(a) * q * 1.1 - (.15 if not k else 0), math.sin(a) * q * .72, 0, 0, 0, r.random() * 6.28); c = np.array(x) @ np.array([[u, v, 0, 1] for u in (-.07, 0, .07) for v in (-.1, 0, .1)]).T
            if (F.at(c[0], c[1]) > .012).sum() == 0: break
        page(g, F, r, x, .146, .216, "page%d" % r.randint(0, 7), "page%d" % r.randint(4, 7), 6, 9, curls=r.choice([0, 1, 1]), lift=(4, 14), torn=2 if i == 5 else 0, tol=.0008)
@piece("books_row_a", "books_row_b", "books_row_c")
def row(g, k, r):      # on a shelf, backs to -y: runs that stand, a gap, the ones beyond it leaning into it
    ks = [b[0] for b in BOOKS]; r.shuffle(ks); x = -.39; i = 0; up = M(((0, 0, 1, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1)))      # spine to -y, head up, front cover to +x
    while x < .37:
        n = r.randint(4, 7); 
        for _ in range(n):
            b = closed(ks[i % len(ks)], r, warp=.15, q=0, tol=.3); i += 1; w, h, t = [q * MM for q in b.dim]
            if x + t > .392: x = 9; break
            y = -.012 + r.uniform(-.004, .004) - (r.uniform(.012, .022) if r.random() < .14 else 0); g.put(b, X(x, y - .095 + w / 2, h / 2, 0, 0, 0) @ up); x += t + r.uniform(.0003, .0010)
        if x > .30: break
        gap = r.uniform(.035, .075); nl = r.randint(1, 3); a = None; X0 = x; x += gap + .002
        for j in range(nl):      # leaning left against the last one that stands, foot out by the gap
            b = closed(ks[i % len(ks)], r, warp=.1, q=0, tol=.3); i += 1; w, h, t = [q * MM for q in b.dim]
            if a is None: a = math.asin(min(.35, gap / h))
            if x + t * math.cos(a) > .392: x = 9; break
            g.put(b, X(x, -.012 - .095 + w / 2, 0, 0, -a, 0) @ X(0, 0, h / 2) @ up); x += t / math.cos(a) + .0006
        x += .004 + (t * 0 if x > 1 else .0) 
        if x < .37: x += .0
    rest(g)
# ---- loose paper
def crumple(g, F, x, y, R_, r, tex="page4"):      # a sheet screwed up and thrown: hollows between sharp folds, every facet flat
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.); v = np.array([q.co[:] for q in bm.verts]); f = np.array([[q.index for q in p.verts] for p in bm.faces]); bm.free(); rv = lambda n: np.array([V((r.gauss(0, 1), r.gauss(0, 1), r.gauss(0, 1))).normalized()[:] for _ in range(n)])
    v += np.array([[r.gauss(0, .035) for _ in range(3)] for _ in v]); v /= np.linalg.norm(v, axis=1, keepdims=True); n = rv(20); d = np.array([r.uniform(.66, .95) for _ in n]); c = v @ n.T; h = np.minimum(np.min(np.where(c > .3, d / np.maximum(c, .3), 9), 1), 1.02); e = np.min(np.abs(v @ rv(9).T), 1); h *= 1 - .26 * np.exp(-(e / .07) ** 2) + np.array([r.gauss(0, .035) for _ in v]); p = v * h[:, None] * np.array([1.12, .94, .84]) * R_
    z = p[:, 2].min(); p[:, 2] = np.maximum(p[:, 2], z + .14 * R_); p[:, 2] -= z + .14 * R_; p[:, :2] += (x, y); p[:, 2] += float(F.at(np.array([x]), np.array([y]), 6)[0]) + .0002; U = np.stack([.5 + .30 * v[:, 0] + .16 * v[:, 2], .5 + .30 * v[:, 1] - .18 * v[:, 2]], 1); k = np.arange(len(f) * 3).reshape(-1, 3)
    g.add(p[f].reshape(-1, 3), np.concatenate([k, k[:, 2:]], 1), cuv("own_paper", tex, U[f, 0].ravel(), U[f, 1].ravel()), "own_paper", (.80, .75, .66))
LETS = ["let0", "let1", "let2", "han0", "han1", "form0", "form1", "form2"]
def litter(g, F, r, n, sx, sy, cx=0, cy=0, balls=0, ang=0., hx=.42, hy=.50, tol=.0005):
    """n sheets in a drift that shares a direction; early ones are trodden flat, the last ones curl"""
    for i in range(n):
        q = r.random(); up_ = i / max(1, n - 1); a = ang + r.gauss(0, .55) + r.choice([0, 0, pi, pi / 2]); 
        for _ in range(40):
            px, py = cx + r.gauss(0, sx), cy + r.gauss(0, sy)
            if abs(px) < hx and abs(py) < hy: break
        x = X(px, py, 0, 0, 0, a); c = r.choice([0, 1, 1]) if up_ < .6 else r.choice([1, 1, 2]); lf = (3, 9) if up_ < .5 else (6, 18) if r.random() < .85 else (18, 30); o = dict(tol=tol * (2.8 if up_ < .5 else 1.1), curls=c, lift=lf)
        if q < .60: k = r.random(); page(g, F, r, x, .216, .279, r.choice(LETS), "blank" if k < .8 else r.choice(LETS), 8, 10, **o, folds=r.choice([0, 0, 1, 2]) if up_ > .3 else 0, torn=r.choice([0, 0, 0, 0, 1, 2]), dog=r.random() < .16, under=up_ > .5)
        elif q < .80: page(g, F, r, x, .146, .216, "page%d" % r.randint(0, 7), "page%d" % r.randint(0, 7), 7, 9, **o, dog=r.random() < .15, under=up_ > .5)
        elif q < .90: page(g, F, r, x, .127, .076, "env%d" % r.choice([1, 3, 7]), "blank", 6, 4, curls=min(1, c), lift=(1, 5), wave=1, load=900)
        else: page(g, F, r, x, .19, .28, "news%d" % r.randint(1, 3), "news3", 7, 9, atlas="own_news", batlas="own_news", **o, span=(0, .52, .5, 1.) if r.random() < .5 else (.5, 0, 1, .48), torn=r.choice([0, 1]), load=3400, under=True)
    for i in range(balls): crumple(g, F, r.uniform(-1, 1) * hx * .75, r.uniform(-1, 1) * hy * .75, r.uniform(.028, .040), r, r.choice(["page4", "let0", "han1"]))
@piece("papers_a", "papers_b", "papers_c")
def papers(g, k, r):
    F = Field(1.7, base=AIR)
    if k == 2:      # some have been wet and are part of the floor now
        for _ in range(7): v = r.uniform(.42, .55); page(g, F, r, X(r.gauss(0, .55), r.gauss(0, .5), 0, 0, 0, r.random() * 6.28), .216, .279, r.choice(LETS), "blank", 6, 8, curls=0, wave=.3, tint=(v, v * .86, v * .66), torn=r.choice([0, 1]))
    if k == 0: litter(g, F, r, 15, .17, .22, .04, -.03, ang=.3, hx=.29, hy=.40, balls=1, tol=.0003)
    elif k == 1: litter(g, F, r, 14, .24, .24, -.30, .12, ang=.5, hx=.78, hy=.52); litter(g, F, r, 17, .28, .30, .25, -.32, ang=.9, hx=.78, hy=.85, balls=2)
    else: litter(g, F, r, 16, .30, .26, -.55, -.20, ang=.2, hx=1.15, hy=.85); litter(g, F, r, 20, .26, .32, .28, .25, ang=1.0, hx=.88, hy=.88); litter(g, F, r, 14, .30, .22, .1, -.55, ang=.6, hx=.88, hy=.88, balls=3)
    touch(g)
# ---- newspapers, magazines, post
NE = ("own_news", "nedge")
def paperfold(g, F, r, x, q, w=.289, h=.380, t=.010, nx=6, ny=6, **o): slab(g, F, r, x, w, h, ("own_news", "news%d" % q), ("own_news", "news%d" % (q if q != 3 else 1)), NE, t, t * .55, nx, ny, load=900., uvt=lambda a, b: (1 - b, .5 + .5 * a), uvb=lambda a, b: (1 - b, .5 - .5 * a), **o)
@piece("newspaper")
def newspaper(g, k, r):
    F = Field(.5); slab(g, F, r, M(), .300, .400, ("own_news", "news3"), ("own_news", "news3"), NE, .0085, .0042, 10, 12, load=900., wave=2.5, curls=1, lift=(6, 10), steps=4, tol=.0001); page(g, F, r, X(-.0006, .0012, 0, 0, 0, .004), .2995, .3985, "news0", "news3", 12, 16, atlas="own_news", batlas="own_news", curls=2, lift=(14, 24), wave=3.2, load=900, tint=(1, .98, .94), under=True, tol=.0001)
    rest(g); 
@piece("newspapers_a", "newspapers_b")
def newspapers(g, k, r):
    F = Field(.5); n = [13, 29][k]
    for i in range(n): last = i == n - 1; paperfold(g, F, r, X(r.gauss(0, .006) + (.010 * i / n if k else 0), r.gauss(0, .006) + (-.012 * i / n if k else 0), 0, 0, 0, (pi if (i // r.choice([1, 2])) % 2 else 0) + r.gauss(0, .045 if not k else .03)), 1 + (i * 5 + k) % 3 if not last else [1, 2][k], t=r.uniform(.0095, .0145), nx=10 if last else 5, ny=12 if last else 5, wave=2. if last else 1., curls=0, steps=3 if last else 2, tol=.0003 if last else .0008)
    rest(g)
    if k:      # jute, both ways round, knotted on top
        v = g.verts()      # drawn tight: round the hull of the pile, biting into nothing
        for ax in (0, 1):
            near = v[abs(v[:, ax]) < .03][:, [1 - ax, 2]]; near = near[np.lexsort((near[:, 1], near[:, 0]))]; H_ = []
            for q in (near, near[::-1]):
                c = []
                for p in q:
                    while len(c) > 1 and (c[-1][0] - c[-2][0]) * (p[1] - c[-2][1]) - (c[-1][1] - c[-2][1]) * (p[0] - c[-2][0]) <= 0: c.pop()
                    c.append(p)
                H_ += c[:-1]
            H_ = np.array(H_); H_ = H_[[i for i in range(len(H_)) if np.linalg.norm(H_[i] - H_[i - 1]) > .003]]; m = H_.mean(0); H_ += (H_ - m) / np.linalg.norm(H_ - m, axis=1, keepdims=True) * (.0010 + .0018 * ax); H_[:, 1] = np.maximum(H_[:, 1], .0012); L = []
            for i in range(len(H_)):
                p, q = H_[i], H_[(i + 1) % len(H_)]; k = 1 + int(np.linalg.norm(q - p) / .06); L += [p + (q - p) * j / k for j in range(k)]
            tube(g, [V((0, a, z)) if ax == 0 else V((a, 0, z)) for a, z in L], .00125, closed=True, n=5)
        z = float(F.at(np.array([0.]), np.array([0.]), 4)[0]) + .004; tube(g, [V((.006 * math.cos(a) * (1 - a * .04), .005 * math.sin(a), z + .0022 * math.sin(a * 1.5))) for a in np.linspace(0, 11, 26)], .0013); tube(g, [V((.004 + .05 * t, .01 * math.sin(t * 5) + .004, z + .002 * math.cos(t * 4) - .0032 * min(1, t * 2))) for t in np.linspace(0, 1, 9)], .00125); tube(g, [V((-.004 - .035 * t, .02 * t * t - .003, z + .008 * math.sin(t * pi) - .003 * t)) for t in np.linspace(0, 1, 9)], .00125)
def tube(g, P, r_, closed=False, n=6, atlas="own_news", key="jute", rep=.06):
    P = [V(p) for p in P]; N = len(P); rows = []; up_ = V((.3, .2, .9)); L = 0; ls = []
    for i in range(N + (1 if closed else 0)):
        p = P[i % N]; a = P[(i + 1) % N] if closed or i < N - 1 else p; b = P[(i - 1) % N] if closed or i > 0 else p; d = (a - b).normalized(); u = d.cross(up_).normalized() if abs(d.dot(up_)) < .97 else d.cross(V((1, 0, 0))).normalized(); w = u.cross(d); rows.append([(p + (u * math.cos(2 * pi * k / n) + w * math.sin(2 * pi * k / n)) * r_)[:] for k in range(n + 1)]); ls.append(L); L += (P[(i + 1) % N] - p).length
    Q = np.array(rows); c = Q[:, :-1].mean(1, keepdims=True); t = np.array(ls) / rep; t = abs((t % 2) - 1); g.grid(Q, cuv(atlas, key, t[:, None] * np.ones((1, n + 1)), np.linspace(.1, .5, n + 1)[None] * np.ones((len(Q), 1))), atlas, (1, 1, 1), None, Q - c)
@piece("magazines")
def magazines(g, k, r):
    F = Field(.8); o = list(range(12)) + [3, 9]; r.shuffle(o); o = [q for q in o if q not in (2, 1)] + [1, 2]; n = len(o)
    for i, q in enumerate(o): t = r.uniform(.0030, .0056); last = i > n - 5; sp = 1 if i else .5; slab(g, F, r, X(r.gauss(0, .030) * sp, r.gauss(0, .024) * sp, 0, 0, 0, r.gauss(0, .24) + (pi / 2 if i in (4, 9) else 0)), .206, .275, ("own_news", "mag%d" % q), ("own_news", "mag%d" % ((q + 5) % 12)), NE, t, t * .72, 10 if last else 7, 12 if last else 8, load=[700, 1100, 1500][i % 3], wave=2.0, curls=1 if last else 0, lift=(4, 12), steps=3)
    rest(g)
def envelope(g, F, r, x, q, w, h, fat=1.2, back=False, big=0, **o):
    b = "envb1" if w > .2 else "envb0"; t, u = (b, q) if back else (q, b); slab(g, F, r, x, w, h, ("own_paper", t), ("own_paper", u), ("own_paper", "blank"), fat * MM, .00035, 12 if big else 8, 8 if big else 5, load=1100., wave=1.6, pillow=True, gap=.0003, **o)
@piece("envelope")
def envelope1(g, k, r): F = Field(.3); envelope(g, F, r, M(), "envR", .165, .092, 3.3, big=1, curls=1, lift=(2, 4), tint=(1, .99, .96), tol=.0001); rest(g)
@piece("mail_pile")
def mail(g, k, r):
    F = Field(.7); S = [(.241, .105), (.165, .092), (.241, .105), (.162, .114), (.165, .092), (.241, .105), (.241, .105), (.162, .114), (.165, .092), (.241, .105)]
    b = G("roll"); n = 28; a = np.linspace(0, 2 * pi, n + 1); R_ = .021      # one paper still rolled in its wrapper
    for (y0, y1, rr, c, m) in ((-.145, .145, R_, "news1", "own_news"), (-.05, .05, R_ + .0007, "env2", "own_paper")): yy = np.linspace(y0, y1, 5); P = np.zeros((5, n + 1, 3)); e = rr * (1 + .05 * np.cos(2 * a + .6)); P[..., 0] = np.cos(a) * e; P[..., 2] = np.sin(a) * e * .90; P[..., 1] = yy[:, None]; b.grid(P, cuv(m, c, np.broadcast_to(np.linspace(0, 1, n + 1), (5, n + 1)) if m == "own_paper" else np.broadcast_to(((yy - y0) / (y1 - y0))[:, None], (5, n + 1)), np.broadcast_to(((yy - y0) / (y1 - y0))[:, None], (5, n + 1)) if m == "own_paper" else np.broadcast_to(np.linspace(.1, .4, n + 1), (5, n + 1))), m, (1, 1, 1), None, P * np.array([1, 0, 1]))
    for s in (-1, 1):
        q = np.linspace(1, .12, 9); P = np.zeros((9, n + 1, 3)); P[..., 0] = np.cos(a) * R_ * q[:, None] * (1 + .05 * np.cos(2 * a + .6)); P[..., 2] = np.sin(a) * R_ * q[:, None] * .9; P[..., 1] = s * (.145 - .0016 * (np.arange(9) % 2)[:, None] - .008 * (1 - q[:, None]) ** 2); b.grid(P, cuv("own_news", "nedge", np.broadcast_to(np.linspace(0, .5, n + 1), (9, n + 1)), np.broadcast_to(np.linspace(0, 1, 9)[:, None], (9, n + 1))), "own_news", tuple([.8] * 3), None, np.array([0, s * 1., 0]))
    b2 = G("r2"); b2.put(b, X(.17, .13, 0, 0, 0, 1.15)); rest(b2); g.put(b2); F.solid(b2); F.h = np.maximum(F.h, AIR)
    for i in range(22):
        for _ in range(50):
            px, py = r.gauss(0, .105), r.gauss(0, .090)
            if math.hypot(px - .17, py - .13) > .10 and abs(px) < .17 and abs(py) < .16: break
        x = X(px, py, 0, 0, 0, r.gauss(0, .5) + r.choice([0, 0, pi, 1.2]))
        if i in (2, 9): page(g, F, r, x, .19, .10, "form2", "form2", 8, 5, span=(0, .55, 1, .95), curls=1, lift=(3, 10), under=True)
        elif i in (5, 13, 17): page(g, F, r, x, .216, .093, ["form0", "let1", "form1"][i % 3], "blank", 9, 5, span=(0, .66, 1, 1), curls=1, lift=(3, 9), under=True, folds=0)
        elif i in (0, 7): slab(g, F, r, x, .140, .205, ("own_paper", "form2"), ("own_paper", "page7"), NE, .004, .003, 7, 9, load=1100., wave=1.5, curls=1, lift=(3, 8))
        else: q = (i * 7 + 3) % 10; w, h = S[q]; envelope(g, F, r, x, "env%d" % q, w, h, r.uniform(.8, 2.6), back=i % 5 == 1, curls=r.choice([0, 1]), lift=(1, 4))
    rest(g)
# ---- cardboard: 4 mm board, rounded creases, flutes on every cut edge
def plate(g, P, U, a, V2=None, th=.004, edges="nesw", tint=(1, 1, 1), m2=None, tol=.0006, two=False):
    """a bent piece of board: P = outer side, faces along di x dj; thickness goes to the other side"""
    P, U, V2 = thin(tol, P, U, V2); di, dj = np.gradient(P, axis=1), np.gradient(P, axis=0); n = np.cross(di, dj); n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-12; Q = P - n * th; g.grid(P, U, a, tint); g.grid(Q, V2 if V2 is not None else U, m2 or a, tint, None, True); E_ = {"s": (P[0], Q[0], -dj[0]), "n": (P[-1], Q[-1], dj[-1]), "w": (P[:, 0], Q[:, 0], -di[:, 0]), "e": (P[:, -1], Q[:, -1], di[:, -1])}
    for k in edges:
        p, q, o = E_[k]; o = o / (np.linalg.norm(o, axis=1, keepdims=True) + 1e-12); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]) / .350; u = abs(((L + .13) % 2) - 1); i = lines(np.stack([p, q]), tol, 1); p, q, o, u = p[i], q[i], o[i], u[i]; R_ = np.stack([p, (p + q) / 2 - o * .0012, q] if two else [p, q]); g.grid(R_, cuv("own_card", "flute", np.broadcast_to(u, R_.shape[:2]), np.array([0, 1, 0] if two else [0, 1])[:, None] * np.ones((1, len(u)))), "own_card", tint, None, np.broadcast_to(o, R_.shape))
    return Q
def carton(g, x, q, W, D, H, r, flaps=None, bulge=4., crush=(), sag=8., tint=None, still=(), lift=.02, tape=True, tol=.0004):
    """q = print design; flaps = None (shut) or four angles (front, right, back, left): 0 stands up, + opens outward. crush = [(corner, top 0/1, mm)]; still = sides that must stay flat"""
    B = G("box"); v = r.uniform(.92, 1.); tint = tint or (v, v * .985, v * .96); hw, hd = W / 2, D / 2; rc = .004; ph = r.random() * 9; zt = H - (0 if flaps else .004); zs = np.concatenate([[0, .004, .02], np.linspace(.06, zt - .05, 7), [zt - .02, zt - .004, zt]])
    cor = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    def dent(p):      # bulge, buckles and knocked corners; p in box coordinates
        p = p.copy(); u, w, t = p[..., 0] / hw, p[..., 1] / hd, np.clip(p[..., 2] / H, 0, 1); hump = np.sin(pi * np.clip(t, 0, 1)) ** .8; out = np.stack([np.sign(u) * (1 - w * w) * np.clip((abs(u) - .90) / .1, 0, 1), np.sign(w) * (1 - u * u) * np.clip((abs(w) - .90) / .1, 0, 1)], -1)
        for i, (a, s) in enumerate(((1, -1), (0, 1), (1, 1), (0, -1))):
            if i in still: out[..., a] = np.where(np.sign(out[..., a]) == s, 0, out[..., a])
        wob = 1 + .35 * np.sin(p[..., 0] * 13 + ph) + .35 * np.sin(p[..., 1] * 15 + p[..., 2] * 9 + ph * 2); p[..., :2] += out * (hump * wob)[..., None] * bulge * MM
        for c, top, mm in crush:
            C = np.array([cor[c][0] * hw, cor[c][1] * hd, H if top else 0]); d = np.linalg.norm((p - C) * np.array([1, 1, .8]), axis=-1); k = np.exp(-(d / (.018 + mm * .0024)) ** 2); inw = -np.array([cor[c][0], cor[c][1], (.9 if top else -.35)]); p += k[..., None] * inw * mm * MM * .75; d2 = abs(d - .035 - mm * .0016); p[..., :2] -= (np.exp(-(d2 / .008) ** 2) * mm * .10 * MM)[..., None] * inw[:2]
        p[..., 2] = np.maximum(p[..., 2], 0); return p
    nu = 13; wall = []
    for i, L in enumerate((W, D, W, D)):
        s = np.concatenate([[0, .0012, .0040], np.linspace(.03, L - .03, nu - 6), [L - .004, L - .0012, L]]); s = np.sort(s); e = np.minimum(s, L - s); th = np.clip(1 - e / .004, 0, 1); ins = rc * (1 - np.cos(th * pi / 4)) * 1.; al = np.where(s < L / 2, -1, 1) * th * pi / 4; loc = np.where(e < .004, np.where(s < L / 2, rc - rc * np.sin(th * pi / 4) , L - rc + rc * np.sin(th * pi / 4)), s); P = np.zeros((len(zs), nu, 3)); a, b = [(loc - hw, -hd + ins), (hw - ins, loc - hd), (hw - loc, hd - ins), (-hw + ins, hd - loc)][i]; P[..., 0], P[..., 1], P[..., 2] = a, b, zs[:, None]; wall.append((s, dent(P)))
    zi = lines(np.concatenate([p for _, p in wall], 1), tol); zs = zs[zi]
    for i, (L, k) in enumerate(((W, "L"), (D, "S"), (W, "L"), (D, "S"))):
        s, P = wall[i]; P = P[zi]; ci = lines(P, tol, 1); s, P = s[ci], P[:, ci]; U = cuv("own_card", "%s%d" % (k, q), np.broadcast_to(s / L, P.shape[:2]), np.broadcast_to((zs / H)[:, None], P.shape[:2])); B.grid(P, U, "own_card", tint)
        if flaps:      # inside and flap
            nrm = np.array([(0, -1, 0), (1, 0, 0), (0, 1, 0), (-1, 0, 0)][i], float); I = P - nrm * .004; tn = np.array([(1, 0, 0), (0, 1, 0), (-1, 0, 0), (0, -1, 0)][i], float); lim = L / 2 - .004; c = I @ tn; I -= (c - np.clip(c, -lim, lim))[..., None] * tn; I[..., 2] = np.maximum(I[..., 2], .004); B.grid(I, cuv("own_card", "in", np.broadcast_to(s / L, P.shape[:2]), np.broadcast_to((zs / H)[:, None], P.shape[:2])), "own_card", tuple(.92 * t for t in tint), None, True, tol=tol)
            an = flaps[i]; rch = D / 2 - .002; st = np.concatenate([[0, .003, .006, .010, .016], np.linspace(.04, rch, 7)]); Y = np.linspace(.004, L - .004, 11); cv = r.uniform(.15, .75) * (1 if an > .3 else -.3); ang = an * sm(0, .012, st) + cv * np.clip(st / rch, 0, 1) ** 1.4 * .5; dx = np.concatenate([[0], np.cumsum(np.sin((ang[1:] + ang[:-1]) / 2) * np.diff(st))]); dz = np.concatenate([[0], np.cumsum(np.cos((ang[1:] + ang[:-1]) / 2) * np.diff(st))]); base = np.stack([np.interp(Y, s, P[-1, :, j]) for j in range(3)], 1); tw_ = r.gauss(0, .12) * (0 if i in still else 1); F_ = base[None] + nrm * dx[:, None, None] + np.array([0, 0, 1.]) * dz[:, None, None]; F_ += nrm * ((Y / L - .5)[None] * tw_ * st[:, None])[..., None] + nrm * (.006 * np.sin(Y / L * pi * 1.3 + ph)[None] * (st / rch)[:, None])[..., None] * (0 if i in still else 1)
            lid = "lid0"; vv = (st / rch * .5) if i in (0, 2) else (.02 + st / rch * .40); UU = np.broadcast_to(Y / L, F_.shape[:2]); plate(B, F_, cuv("own_card", "plain", (.04 + .90 * UU * L / .70), (.03 + .45 * st / rch)[:, None] * np.ones_like(UU)), "own_card", cuv("own_card", "in", UU, (.5 + .45 * st / rch)[:, None] * np.ones_like(UU)), edges="nwe", tint=tint, tol=tol * 1.3)
    bz = np.linspace(-1, 1, 5); P = np.stack([np.broadcast_to(bz * (hw - .003), (5, 5)), np.broadcast_to((bz * (hd - .003))[:, None], (5, 5)), np.zeros((5, 5))], -1); P = dent(P); P[..., 2] = 0.; B.grid(P, cuv("own_card", "plain", (P[..., 0] + hw) / .7, (P[..., 1] + hd) / .4 * .95), "own_card", tint, None, True, tol=tol)
    if flaps: P2 = P.copy(); P2[..., 2] = .005; B.grid(P2, cuv("own_card", "in", (P[..., 0] + hw) / W, (P[..., 1] + hd) / D), "own_card", tuple(.85 * t for t in tint), tol=tol)
    else:
        yy = np.concatenate([[-hd, -hd + .0012, -hd + .004], np.linspace(-hd + .03, -.03, 5), [-.012, -.002, .002, .012], np.linspace(.03, hd - .03, 5), [hd - .004, hd - .0012, hd]]); xx = np.concatenate([[-hw + .0002], np.linspace(-hw + .02, hw - .02, 11), [hw - .0002]]); e = np.minimum(yy + hd, hd - yy); z = np.where(e < .004, H - .004 + np.sqrt(np.clip(.004 ** 2 - (.004 - e) ** 2, 0, 1)), H); P = np.stack(np.broadcast_arrays(xx[None], yy[:, None], z[:, None]), -1).copy(); uu, ww = P[..., 0] / hw, P[..., 1] / hd; P[..., 2] -= sag * MM * (1 - uu ** 4) * (1 - ww ** 2) ** .8 * (1 + .25 * np.sin(uu * 4 + ph)); P[..., 2] -= .0010 * np.exp(-((P[..., 1]) / .004) ** 2); P = dent(P); lid = "lid%d" % (q % 2); B.grid(P, cuv("own_card", lid, (uu + 1) / 2, (ww + 1) / 2), "own_card", tint, tol=tol)
        for s_, c in ((-1, 0), (1, -1)):      # the cut ends of the lid flaps
            p = P[:, c]; q_ = p - np.array([0, 0, .0042]); o = np.array([s_ * 1., 0, 0]); u = np.linspace(.1, .1 + D / .35, len(p)); u = abs((u % 2) - 1); B.grid(np.stack([p, q_]), cuv("own_card", "flute", np.broadcast_to(u, (2, len(u))), np.array([0, 1])[:, None] * np.ones((1, len(u)))), "own_card", tint, None, o, tol=tol)
            if tape:      # tape end over the short side, one of them come unstuck
                ln = r.uniform(.055, .085); free = lift if s_ > 0 else 0; t = np.linspace(0, 1, 9); w_ = np.linspace(-.024, .024, 5); d = t * ln; T = np.zeros((9, 5, 3)); T[..., 0] = s_ * (hw + .0008); T[..., 1] = w_ + .001; T[..., 2] = np.array(H + .0004 - d)[:, None]; T[0, :, 0] = s_ * (hw - .012); T[1, :, 0] = s_ * (hw + .0006); T[1:, :, 2] += ln / 8 * .8; T[0, :, 2] = np.interp(w_, P[:, c, 1], P[:, 1 if c == 0 else -2, 2]) + .0006; T[1, :, 2] = np.minimum(T[1, :, 2], H + .0002); k = np.clip((t - .45) / .55, 0, 1); T[..., 0] += s_ * (free * k ** 2)[:, None]; T[..., 2] += (free * .55 * k ** 2)[:, None]
                bl = dent(np.stack([np.full(9, s_ * hw), np.zeros(9), np.clip(T[:, 2, 2], 0, H)], 1)); T[2:, :, 0] += (bl[2:, 0] - s_ * hw)[:, None]; U = cuv("own_card", "tape", (.05 + .2 * t)[:, None] * np.ones((1, 5)), np.linspace(0, 1, 5)[None] * np.ones((9, 1))); B.grid(T, U, "own_card", tint, None, np.array([s_ * 1., 0, .2]), tol=.0002); B.grid(T - np.array([s_ * .0002, 0, 0]), U, "own_card", tuple(.8 * q for q in tint), None, np.array([-s_ * 1., 0, -.2]), tol=.0002) if free else None
    g.put(B, x); return B
@piece("box_shut")
def box_shut(g, k, r): carton(g, M(), 1, .46, .36, .322, r, bulge=6, crush=[(1, 1, 9), (3, 0, 7), (0, 0, 5)], sag=13, lift=.028); rest(g)
@piece("box_open")
def box_open(g, k, r):
    carton(g, M(), 0, .50, .38, .33, r, flaps=(2.05, 1.72, 1.45, 2.55), bulge=6, crush=[(1, 0, 8), (2, 1, 5)]); F = Field(.6); b = G("b")
    for c, (cx, ks, a) in enumerate(((-.128, ["b13", "b00", "b16", "b06", "b08"], 0), (.112, ["b09", "b19", "b17", "b12"], pi))):
        z = .072 + .012 * c
        for q in ks: o = closed(q, r, warp=.2, tol=.2 if q == ks[-1] else .6); b.put(o, X(cx + r.gauss(0, .002), r.gauss(0, .010), z, 0, 0, a + r.gauss(0, .035))); z += o.dim[2] * MM + .0004
    F.solid(b); g.put(b); P = page(g, F, r, X(.09, -.01, 0, 0, 0, .25), .24, .25, "news2", "news3", 10, 10, atlas="own_news", batlas="own_news", curls=1, lift=(8, 16), span=(0, .56, .62, 1), under=True); rest(g)
@piece("boxes_stack")
def boxes_stack(g, k, r):
    carton(g, X(0, 0, 0, 0, 0, .05), 0, .52, .40, .352, r, bulge=13, crush=[(1, 0, 11), (0, 0, 7), (2, 1, 5)], sag=15, lift=.0); carton(g, X(.03, .015, .3522, 0, 0, -.10), 2, .44, .36, .296, r, bulge=6, crush=[(0, 0, 4), (1, 1, 8)], sag=10, lift=.022); carton(g, X(-.035, 0, .6484, 0, 0, .2), 3, .36, .30, .235, r, flaps=(1.5, 2.3, 1.75, 1.25), bulge=4, crush=[(0, 0, 4)]); F = Field(.5); F.h[:] = .70; page(g, F, r, X(-.035, 0, 0, 0, 0, .25), .30, .24, "news1", "news3", 10, 10, atlas="own_news", batlas="own_news", curls=2, lift=(20, 40), wave=14, span=(0, .5, .5, 1), under=True); rest(g)
@piece("boxes_heap")
def boxes_heap(g, k, r):
    carton(g, X(0, .10, 0, 0, 0, .3), 0, .52, .40, .355, r, bulge=10, crush=[(0, 0, 10), (1, 1, 7)], sag=16); carton(g, X(.55, -.06, 0, 0, 0, -.4), 1, .46, .36, .30, r, flaps=(2.0, 1.5, 2.4, 1.9), bulge=5, crush=[(1, 0, 8), (2, 1, 8)]); carton(g, X(.10, .13, .3554, 0, 0, .8), 3, .40, .32, .26, r, bulge=4, crush=[(3, 0, 5), (0, 1, 10)], sag=9, lift=.03)
    b = G("side"); carton(b, M(), 2, .42, .30, .30, r, flaps=(.0, 1.1, -.55, .75), bulge=4, crush=[(3, 1, 6)], still=(0,)); g.put(b, X(-.47, -.10, .150, pi / 2, 0, .5)); F = Field(1.3)
    for v in g.v: v[:, 2] = np.maximum(v[:, 2], 0)
    F.solid(g); F.h = np.maximum(F.h, AIR)
    for (w, h, *o), kw in (((.216, .279, "let2", "blank", 8, 10), dict(curls=1)), ((.19, .28, "news1", "news3", 8, 10), dict(atlas="own_news", batlas="own_news", span=(.5, .5, 1, 1), curls=1, torn=1, under=True))):
        for _ in range(300):      # where the floor is bare
            x = X(r.uniform(-.1, .4), r.uniform(-.52, -.25), 0, 0, 0, r.random() * 6.28); c = np.array(x) @ np.array([[u, v, 0, 1] for u in np.linspace(-w, w, 5) / 2 for v in np.linspace(-h, h, 6) / 2]).T
            if (F.at(c[0], c[1], 3) > .01).sum() == 0: break
        page(g, F, r, x, w, h, *o, **kw)
    rest(g)
@piece("card_flat")
def card_flat(g, k, r):
    F = Field(1.)
    for i, (q, W, D, H, fl) in enumerate(((3, .42, .36, .30, .10), (2, .44, .36, .29, .11), (1, .46, .34, .30, .10), (3, .42, .37, .30, .105))):      # cartons slit and folded flat: two panels, slotted flaps top and bottom, doubled
        w, h = W + D, H + 2 * fl; nx, ny = 16, 12; x = X([0, .03, -.05, .06][i] + r.gauss(0, .02), [.0, .03, -.04, .02][i], 0, 0, 0, [.06, -.16, .30, -.05][i]); P = flat(w, h, nx, ny, r, 6); xc = P[..., 0] + w / 2 - W; P[..., 2] += .006 * np.exp(-(xc / .03) ** 2)
        for s in (-1, 1): t = np.maximum(s * P[..., 1] - H / 2, 0); P[..., 2] += t * r.uniform(.02, .16)
        curl(P, r, w, h, 2, (8, 26)); Q = settle(P, x, F, [260, 420, 420, 500][i], .0004, 2); T = Q + np.array([0, 0, .0082]); F.lay(T); v = r.uniform(.86, 1); tint = (v, v * .97, v * .93)
        def S(u, v_): a, b = np.clip(u, 0, 1) * nx, np.clip(v_, 0, 1) * ny; i0, j0 = np.minimum(a.astype(int), nx - 1), np.minimum(b.astype(int), ny - 1); f_, e_ = (a - i0)[..., None], (b - j0)[..., None]; return (T[j0, i0] * (1 - f_) + T[j0, i0 + 1] * f_) * (1 - e_) + (T[j0 + 1, i0] * (1 - f_) + T[j0 + 1, i0 + 1] * f_) * e_
        v0, v1, um = fl / h, 1 - fl / h, W / w; sl = .003 / w
        for (ua, ub, key, L) in ((0, um, "L%d" % q, W), (um, 1, "S%d" % q, D)):
            a, b = np.meshgrid(np.linspace(ua, ub, 9), np.linspace(v0, v1, 7)); P1 = S(a, b); cr = np.exp(-((a - um) * w / .003) ** 2); P1[..., 2] -= cr * .0016; dbl(g, P1, cuv("own_card", key, (a - ua) / (ub - ua), (b - v0) / (v1 - v0)), tint, ("w" if ua == 0 else "e"))
            for lo, hi, top in ((0, v0, 0), (v1, 1, 1)):
                a, b = np.meshgrid(np.linspace(ua + (sl if ua else 0), ub - (sl if ub < 1 else 0), 9), np.linspace(lo - .002 / h * top, hi + .002 / h * (1 - top), 5)); P1 = S(a, b); P1[..., 2] -= np.exp(-((b - (hi if not top else lo)) * h / .004) ** 2) * .0018; dbl(g, P1, cuv("own_card", "plain", .05 + (a * w) / .70 * .85, (.1 + .15 * i) + (b - lo) * h / .4), tint, ("n" if top else "s") + "we")
    rest(g)
def dbl(g, P, U, tint, edges): plate(g, P, U, "own_card", th=.0080, edges=edges, tint=tint, tol=.0003, two=True)      # two boards face to face: the seam between them shows on the cut edges
# ---- shoes: a leather sheet drawn over the last, lining, welt, sole and a heel of five lifts
def shoe(kd, r, left=False, laces=1):
    K = KIND[kd]; g = G("shoe"); ox = kd == "ox"; hz = K["sole"]; A = "own_shoe"; q = 0 if ox else 1; hs = np.interp(np.linspace(0, 1, 25), [0, .16, .55, 1], [0, .11, .60, 1]) / 2; un = np.concatenate([hs, 1 - hs[::-1][1:]]); vn = np.array([0, .045, .11, .19, .28, .38, .48, .58, .68, .78, .87, .94, 1.]); my = np.array([1, -1, 1]) if left else np.ones(3); mm = lambda P: np.asarray(P) * my * MM; tint = (1, 1, 1)
    S, L = upper(kd, un, vn); C = S.mean((0, 1)) * np.array([1, 1, 0]) + np.array([0, 0, 40]); du, dv = np.gradient(S, axis=1), np.gradient(S, axis=0); du[:, 0] = du[:, -1] = (S[:, 1] - S[:, -2]) / 2; N = np.cross(du, dv); N /= np.linalg.norm(N, axis=-1, keepdims=True) + 1e-9; N *= np.sign((N * (S - np.array([120, 0, 30]))).sum(-1).mean()); U, W = np.meshgrid(un, vn)
    J, u2, w2, n2 = thin(.00035 if ox else .0005, S * MM, U, W, N); g.grid(mm(J / MM), cuv(A, kd, u2, w2), A, tint, None, mm(n2), nrm=(n2 * my).reshape(-1, 3))
    sel = np.arange(0, len(un), 2); I = S - N * 2.4; I[:, :, 2] = np.maximum(I[:, :, 2], zb(K, I[..., 0]) + hz + 1); I[-1] = S[-1] - N[-1] * 2.6; rows = [12, 9, 6, 3, 0] if ox else [12, 8, 4, 0]; g.grid(mm(I[rows][:, sel]), cuv(A, "lining", abs((U[rows][:, sel] * 6) % 2 - 1), W[rows][:, sel]), A, tint, None, mm(-N[rows][:, sel]), nrm=(-N[rows][:, sel] * my).reshape(-1, 3))
    rim = np.stack([S[-1], (S[-1] * .75 + I[-1] * .25) + (0, 0, .9), (S[-1] * .25 + I[-1] * .75) + (0, 0, .9), I[-1]]); g.grid(mm(rim), cuv(A, kd, np.broadcast_to(un, (4, len(un))), np.array([.995, .97, .97, .995])[:, None] * np.ones((1, len(un)))), A, (.9, .88, .86), None, np.array([0, 0, 1.]))
    # sole: welt, edge, underside
    ho = np.interp(np.linspace(0, 1, 31), [0, .17, .45, .62, 1], [0, .11, .58, .80, 1]) / 2; uo = np.concatenate([ho, 1 - ho[::-1][1:]]); x0 = outline(uo)[0][:, 0]; ou = -(.8 * sm(60, 40, x0) * 0 + (1.2 if not ox else 0) * sm(80, 180, x0)) * 1.; O, n = outline(uo, ou); B, _ = outline(uo, 3.2 + 3.5 * sm(70, 190, x0)); z = zb(K, O[:, 0]); zB = zb(K, B[:, 0]); ln = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(O, axis=0).T))]) / 320; ln = abs((ln + .37) % 2 - 1); Rn = lambda p, z_: np.column_stack([p, z_])
    st = np.stack([Rn(B, zB + hz + .3), Rn(O - n * .7, z + hz), Rn(O, z + hz - .9), Rn(O - n * .5, z)]); g.grid(mm(st), cuv(A, "welt%d" % q, np.broadcast_to(ln, st.shape[:2]), np.array([1, .60, .56, .02])[:, None] * np.ones((1, len(uo)))), A, tint, None, mm(np.stack([Rn(n * .2, 1 + 0 * z), Rn(n * .5, 1 + 0 * z), Rn(n, .3 + 0 * z), Rn(n, -.3 + 0 * z)])))
    def bed(ins, dz, cell_, up_, tn=(1, 1, 1), n_=22, nrm=None):      # a filled outline, heel to toe
        b = np.linspace(0, 1, n_); a, _ = outline(b / 2, ins * np.ones(n_)); c, _ = outline(1 - b / 2 - 1e-9, ins * np.ones(n_)); P = np.stack([a, a * .5 + c * .5, c]); P = np.concatenate([P, np.zeros((3, n_, 1))], -1); P[..., 2] = zb(K, P[..., 0]) + dz(P[..., 0]); g.grid(mm(P), cuv(A, cell_, P[..., 0] / 294, (P[..., 1] + 52) / 104 if up_ else (52 - P[..., 1]) / 104), A, tn, None, np.array([0, 0, 1. if up_ else -1.]), nrm=nrm)
    bed(.9 if ox else -.3, lambda x: 0 * x, "under", False, n_=22 if ox else 19); bed(4., lambda x: hz + 1.6, "insole", True, n_=14, nrm=(.9, 0, .45))      # deep in a shoe no light falls straight and no dust gets in: its normals lean to the toe
    # heel
    b = uo[(x0 <= 73)]; b1, b2 = b[b < .5], b[b > .5]; h1, _ = outline(np.append(b1, np.interp(74, x0[:31], uo[:31])), .4); h2, _ = outline(np.append(np.interp(-74, -x0[30:], uo[30:]), b2), .4); br = [(71, y_) for y_ in np.linspace(h1[-1, 1], h2[0, 1], 5)[1:-1]]; H_ = np.concatenate([h1, br, h2]); c = H_.mean(0); wear = 3.2 * np.exp(-(((H_[:, 0] - 2) / 20) ** 2 + ((H_[:, 1] + 16) / 22) ** 2)); lo = c + (H_ - c) * .965; m_ = len(H_); ll = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(H_, axis=0).T))]) / 150; ll = abs((ll + .2) % 2 - 1); st = np.stack([Rn(H_, np.full(m_, K["heel"] + .1)), Rn(H_ * .4 + lo * .6, np.full(m_, K["heel"] * .4)), Rn(lo, wear)]); o3 = np.concatenate([H_ - c, np.zeros((m_, 1))], 1); g.grid(mm(st), cuv(A, "heel", np.broadcast_to(ll, (3, m_)), np.array([1, .4, .0])[:, None] * np.ones((1, m_))), A, tint, None, mm(np.broadcast_to(o3, st.shape)))
    k = len(h1); a = np.concatenate([lo[:k], ]); d = lo[::-1][:k]; f = np.stack([Rn(a, wear[:k]), Rn(d, wear[::-1][:k])]); g.grid(mm(f), cuv(A, "under", f[..., 0] / 294, (52 - f[..., 1]) / 104), A, (.62, .60, .58), None, np.array([0, 0, -1.]))
    # tongue, a finger above the top edge
    D = upper(kd, np.linspace(.36, .64, 60), np.linspace(0, 1, 120))[0]; F_ = D.reshape(-1, 3); T = K["top"][-1]; tz = T[3]; w_ = np.linspace(-1, 1, 7); tl = np.array([(-26, -2.5), (-12, -2.2), (0, -1.8), (5, .5), (10, 3.5)]) if ox else np.array([(-26, -2.2), (-10, -2.5), (0, -2), (9, 1), (17, 7)]); TP = np.zeros((5, 7, 3)); hwid = (15 if ox else 19) * np.array([.95, 1, .97, .88, .62]); lean = np.array([.62, .62, .6, .5, .3]) if ox else np.array([.1, .05, 0, 0, .0]); by = S[-1, len(un) // 2]; TP[..., 1] = by[1] + hwid[:, None] * w_; TP[..., 0] = by[0] + tl[:, 1][:, None] - 3 - (hwid[:, None] * w_) ** 2 * (.030 if ox else .022) - tl[:, 0][:, None] * lean[:, None]; TP[..., 2] = by[2] + tl[:, 0][:, None]; TP[-1, :, 2] -= 3.5 * w_ ** 2
    tu = cuv(A, "tongue", (w_ + 1)[None] / 2 * np.ones((5, 1)), np.linspace(.2, 1, 5)[:, None] * np.ones((1, 7))); g.grid(mm(TP), tu, A, tint, None, np.array([1., 0, .3])); g.grid(mm(TP - np.array([2.2, 0, .4])), tu, A, (.8, .78, .75), None, np.array([-1., 0, -.3])); ed = np.stack([TP[-1], TP[-1] - np.array([2.2, 0, .4])]); g.grid(mm(ed), np.stack([tu[-1], tu[-1]]), A, tint, None, np.array([0, 0, 1.]))
    # laces: over the facings from eye to eye
    def on(p, up_=1.4):      # nearest leather, lifted
        i = np.argmin(((F_ - p) ** 2).sum(1)); j, k_ = divmod(i, 60); j, k_ = min(max(j, 1), 118), min(max(k_, 1), 58); n_ = np.cross(D[j, k_ + 1] - D[j, k_ - 1], D[j + 1, k_] - D[j - 1, k_]); n_ /= np.linalg.norm(n_) + 1e-9; n_ *= 1 if n_ @ np.array([.5, 0, 1]) > 0 else -1; return F_[i] + n_ * up_
    ne = K["eye"][2]; E, E2 = [[eyelet(kd, i, s) for i in range(ne)] for s in (-1, 1)]; lace = lambda P, n=5 if ox else 4: tube(g, [V(mm(p)) for p in P], .00145, n=n, atlas=A, key="lace", rep=.055); use = list(range(ne)) if laces else list(range(ne - 2)); 
    for i in use:
        a, b = E[i], E2[i]
        if ox or i == 0: lace([on(a, .2)] + [on(a * (1 - f) + b * f, 1.7) for f in (.2, .5, .8)] + [on(b, .2)])
        if not ox and i + 1 in use: c, d = E[i + 1], E2[i + 1]; lace([on(a, .2)] + [on(a * (1 - f) + d * f, 1.6) for f in (.25, .75)] + [on(d, .2)]); lace([on(b, .2)] + [on(b * (1 - f) + c * f, 1.6 + 1.9 * (f == .5)) for f in (.2, .5, .8)] + [on(c, .2)])
    top = use[0] if ox else use[-1]; g.ends = [mm(E[top]), mm(E2[top])]
    for s in (-1, 1) if laces else ():      # the two ends, never tied again: down the side, over the welt, along the floor
        p0 = (E2 if s > 0 else E)[top]; ue = (.215 + .03 * r.random()) if ox else (.20 + .04 * r.random()); ue = 1 - ue if s > 0 else ue; col, _ = upper(kd, np.array([ue]), np.linspace(.96 if ox else .86, .03, 7)); col = col[:, 0]; nn = outline(np.array([ue]))[1][0]; w0 = outline(np.array([ue]))[0][0]; pts = [p0 + (0, 0, .5), p0 + (0, s * 3, 2.4), (p0 + col[0]) / 2 + np.array([1, s * 3, 3])] + [c_ + np.append(nn, .15) * 1.7 for c_ in col] + [np.append(w0 + nn * 2.4, zb(K, w0[0]) + hz * .6)]
        a = math.atan2(nn[1], nn[0]); q0 = w0 + nn * 9; pts.append(np.append(q0, 1.5)); 
        for j in range(9 if s < 0 else 6): a += r.uniform(-.45, .45) + .16 * s; q0 = q0 + np.array([math.cos(a), math.sin(a)]) * 9; pts.append(np.append(q0, 1.45))
        lace(pts)
    log('one shoe', sum(len(q) for q in g.f) * 2)
    return g
@piece("shoes_a", "shoes_b")
def shoes(g, k, r):
    kd = ("ox", "bo")[k]; Z = lambda x, y, a: X(x, y, 0, 0, 0, a) @ X(-.147, 0, 0)
    if k == 0: g.put(shoe(kd, r), Z(-.062, -.012, -pi / 2 - .10)); g.put(shoe(kd, r, True), Z(.066, -.040, -pi / 2 + .16)); return rest(g)
    g.put(shoe(kd, r), Z(-.045, 0, -pi / 2 - .06)); b = G("lying"); c = shoe(kd, r, True, 0); P = np.concatenate(c.v[:9]); o = P.mean(0) * (1, 1, .55); bm = bmesh.new(); [bm.verts.new(p) for p in P[::2]]; bmesh.ops.convex_hull(bm, input=bm.verts); best = None      # it lies on the side of the hull that carries its weight
    for f_ in bm.faces:
        n = f_.normal; q = V(o) - n * (V(o) - f_.verts[0].co).dot(n); w = [(f_.verts[(e + 1) % 3].co - f_.verts[e].co).cross(q - f_.verts[e].co).dot(n) for e in range(3)]
        if min(w) > 0 or max(w) < 0: best = max(best or (-9,), (abs(n.y), n[:])); log("could rest on", [round(e, 2) for e in n])
    n = V(best[1]); m = M.Translation((.150, -.035, 0)) @ Euler((0, 0, 1.2)).to_matrix().to_4x4() @ n.rotation_difference(V((0, 0, -1))).to_matrix().to_4x4() @ M.Translation(-V(o)); bm.free(); b.put(c, m); b.dz = -np.concatenate(b.v[:9])[:, 2].min(); b.shift((0, 0, b.dz))
    for v in b.v: v[:, 2] = np.maximum(v[:, 2], .0002)
    g.put(b); up_ = np.array(m)[:3, 2]; hd = math.atan2(up_[1], up_[0])
    for e, (p, l) in enumerate(zip(c.ends, (7, 11))):      # its laces hang out and lie on the floor
        p = np.array(m)[:3, :3] @ p + np.array(m)[:3, 3]; p[2] = max(p[2] + b.dz, .003); a = hd + (.5 if e else -.4); d = lambda a: np.array([math.cos(a), math.sin(a), 0]); q = p + d(a) * .006 + (0, 0, .003); L = [p, q]; fall = .010 + p[2] * .35
        for f_ in (.4, .75, 1.): z = p + d(a) * (.006 + fall * f_ ** .7); z[2] = max((p[2] + .003) * (1 - f_ ** 2), .00145); L.append(z)
        for _ in range(l): a += r.uniform(-.5, .5) + (.2 if e else -.1); z = L[-1] + d(a) * .010; z[2] = .00145; L.append(z)
        tube(g, [V(z) for z in L], .00145, n=5, atlas="own_shoe", key="lace", rep=.055)
    rest(g)
def export():
    out = R / "game/assets/kit/books.glb"; bpy.ops.export_scene.gltf(filepath=str(out), export_format='GLB', export_yup=True, export_apply=False, export_tangents=False, export_image_format='AUTO', export_animations=False, export_vertex_color="ACTIVE", export_all_vertex_colors=False)
    d = open(out, "rb").read(); n = struct.unpack("<I", d[12:16])[0]; j = json.loads(d[20:20 + n])      # red of ORM is occlusion: the exporter has no slot for it
    for m in j["materials"]: m["occlusionTexture"] = {"index": m["pbrMetallicRoughness"]["metallicRoughnessTexture"]["index"]}; m["doubleSided"] = False
    t = json.dumps(j, separators=(",", ":")).encode(); t += b" " * (-len(t) % 4); b = d[20 + n:]; open(out, "wb").write(struct.pack("<III", 0x46546C67, 2, 20 + len(t) + len(b)) + struct.pack("<II", len(t), 0x4E4F534A) + t + b); log("written", out, len(b) // 1024, "KB")
def keep_size():      # the project shrinks textures to 2048 on import; type needs all of it
    for f in (R / "game/assets/kit").glob("books_own_*.jpg.import"):
        t = f.read_text(); f.write_text(t.replace("process/size_limit=2048", "process/size_limit=0"))
def main():
    todo = [q for q in ("book", "paper", "news", "card", "shoe") if q in ONLY or not os.path.exists(f"{CACHE}/own_{q}.json")]
    if todo:
        P = photos(); [({"book": "paint_books"}.get(q, "paint_" + q), globals()[{"book": "paint_books"}.get(q, "paint_" + q)](P)) for q in todo if {"book": "paint_books"}.get(q, "paint_" + q) in globals()]
    if "geo" in ONLY:
        pick = os.environ.get("PIECES", ""); pick = pick.split(",") if pick else list(PIECES)
        for n in PIECES:      # every finished piece is kept, so one can be redone alone
            if n in pick or not os.path.exists(f"{CACHE}/p_{n}.npz"): f, k = PIECES[n]; g = G(n, 50 + hash_(n)); f(g, k, g.r); g.done()
        for n in PIECES: mesh(n)
        export(); keep_size()
if __name__ == "__main__" and "none" not in ONLY: main()
