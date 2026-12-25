"""Makes every picture the explorers wear, from MakeHuman's own (CC0) and from arithmetic.
blender --factory-startup -b --python tools/blender/build_character_textures.py -- <mh_data_dir> <out_dir> [skins,masks,hair,cloth,tiles,eyes]
skins/<sex>_<face>.jpg  one skin per face, mixed from the painted sets by ancestry and age, and brought to a measured brightness
tex/skin_a.png  red lips, green shine (forehead, nose, chin), blue flush (cheeks, nose, ears);  tex/skin_b.png  red beard, green scalp hair, blue thin skin (ears, lids, nostrils)
tex/hair_*.png  strands with the painted-on light taken out;  tex/w_*.png  weave, knit, leather and pore tiles: red green normal, blue height"""
import bpy, sys, os, importlib, math
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import mh
arg = sys.argv[sys.argv.index("--") + 1:]; DATA, OUT = arg[:2]; WHAT = arg[2].split(",") if len(arg) > 2 else ["skins", "masks", "hair", "cloth", "tiles", "eyes"]; os.makedirs(OUT + "/tex", exist_ok=True); os.makedirs(OUT + "/skins", exist_ok=True)
D = lambda *p: os.path.join(DATA, *p)
IMPORT = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "texture.import.txt")).read()
def load(p, size=0):
    """rows from the top, 0..1 as stored"""
    im = bpy.data.images.load(p); im.alpha_mode = 'CHANNEL_PACKED'; w, h = im.size; a = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(a); bpy.data.images.remove(im); a = a.reshape(h, w, 4)[::-1]
    return shrink(a, size) if size else a
def shrink(a, n):
    k = a.shape[0] // n
    if k <= 1: return a
    if a.shape[2] == 4 and a[..., 3].min() < .999: c = a[..., :3] * a[..., 3:]; f = lambda x: x.reshape(n, k, n, k, -1).mean((1, 3)); al = f(a[..., 3:]); m = f(a[..., :3]); return np.dstack([np.where(al > .02, f(c) / np.maximum(al, 1e-4), m), al])
    return a.reshape(n, k, n, k, -1).mean((1, 3))
def save(a, name, q=90, sharp=False, cover=False):
    """writes the picture and tells the engine how to pack it: sharp = the better block format, cover = keep hair from thinning out far away"""
    p = f"{OUT}/{name}"; a = np.clip(a, 0, 1).astype(np.float32); h, w = a.shape[:2]; al = a.shape[2] == 4; b = np.ones((h, w, 4), np.float32); b[..., :a.shape[2]] = a; im = bpy.data.images.new("o", w, h, alpha=al); im.alpha_mode = 'CHANNEL_PACKED'; im.pixels.foreach_set(b[::-1].ravel()); im.filepath_raw = p; im.file_format = 'JPEG' if name.endswith("jpg") else 'PNG'
    im.save(quality=q) if name.endswith("jpg") else im.save(); bpy.data.images.remove(im); ip = p + ".import"; keep = [l for l in open(ip) if l.startswith("uid=")] if os.path.exists(ip) else []
    t = IMPORT.replace("@FILE@", "res://assets/characters/" + name).replace("@HQ@", "true" if sharp else "false").replace("@COVER@", "true" if cover else "false"); open(ip, "w").write(t.replace("@UID@\n", keep[0] if keep else "")); print("TEX", name, a.shape, os.path.getsize(p) // 1024, "KB")
def blur(a, s, wrap=False):
    if a.ndim == 3: return np.dstack([blur(a[..., i], s, wrap) for i in range(a.shape[2])])
    p = 0 if wrap else int(s * 3) + 1; b = np.pad(a, p, mode="edge") if p else a; fy = np.fft.fftfreq(b.shape[0])[:, None]; fx = np.fft.rfftfreq(b.shape[1])[None]; r = np.fft.irfft2(np.fft.rfft2(b) * np.exp(-2 * (math.pi * s) ** 2 * (fx * fx + fy * fy)), b.shape); return r[p:p + a.shape[0], p:p + a.shape[1]] if p else r
lum = lambda c: c[..., 0] * .30 + c[..., 1] * .59 + c[..., 2] * .11
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
B = mh.Base(); BODY = 13380; TRI, TUV = mh.tris(B.F, B.body)
def raster(vals, n):
    """paints per-vertex values into the skin's own layout"""
    out = np.zeros((n, n, vals.shape[1]), np.float32); hit = np.zeros((n, n), bool); T = B.T[TUV].copy(); T[..., 1] = 1 - T[..., 1]; T = T * n - .5
    for t, tr in zip(T, TRI):
        x0, y0 = np.maximum(np.floor(t.min(0)).astype(int) - 1, 0); x1, y1 = np.minimum(np.ceil(t.max(0)).astype(int) + 2, n)
        if x1 <= x0 or y1 <= y0: continue
        gx, gy = np.meshgrid(np.arange(x0, x1), np.arange(y0, y1)); a, b, c = t; d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(d) < 1e-9: continue
        u = ((b[1] - c[1]) * (gx - c[0]) + (c[0] - b[0]) * (gy - c[1])) / d; v = ((c[1] - a[1]) * (gx - c[0]) + (a[0] - c[0]) * (gy - c[1])) / d; w = 1 - u - v; m = (u > -.35) & (v > -.35) & (w > -.35); s = m & ((u >= 0) & (v >= 0) & (w >= 0) | ~hit[y0:y1, x0:x1])
        q = u[..., None] * vals[tr[0]] + v[..., None] * vals[tr[1]] + w[..., None] * vals[tr[2]]; out[y0:y1, x0:x1][s] = q[s]; hit[y0:y1, x0:x1] |= s
    return out, hit
def neutral():
    bpy.ops.preferences.addon_enable(module="bl_ext.blender_org.mpfb"); TS = importlib.import_module("bl_ext.blender_org.mpfb.services.targetservice").TargetService; m = TS.get_default_macro_info_dict(); m.update(gender=1., age=.5, muscle=.6, weight=.48, proportions=.6, height=.55, cupsize=.4); m["race"] = {"african": .2, "asian": .2, "caucasian": .6}
    V = B.V0 + B.mix(TS.calculate_target_stack_from_macro_info_dict(m)); V[:, 1] -= V[:BODY, 1].min(); return V
MP = os.path.join(bpy.utils.user_resource('EXTENSIONS'), "blender_org", "mpfb", "data", "textures")
# ---------- skins ----------
SKIN = {"male": [((0, 0, 1), 0, "2"), ((1, 0, 0), 0, ""), ((0, 1, 0), 0, ""), ((.5, 0, .5), 0, ""), ((.12, .38, .5), .55, ""), ((0, 0, 1), 1.4, ""), ((.9, 0, .1), 1.1, ""), ((.04, .92, .04), 1.2, "")],
        "female": [((0, 0, 1), 0, ""), ((1, 0, 0), 0, ""), ((0, 1, 0), 0, ""), ((.46, .1, .44), 0, "2"), ((.15, .35, .5), .5, "2"), ((0, 0, 1), 1.5, ""), ((.9, 0, .1), 1.1, ""), ((.03, .94, .03), 1.25, "")]}
# cheek colours as a camera would record them (sRGB), from published skin reflectance: light, deep, light-medium, medium, olive, weathered light, deep, medium
TONE = {"male": [(203, 160, 138), (104, 69, 52), (196, 154, 124), (155, 110, 84), (182, 137, 107), (196, 150, 130), (92, 62, 48), (178, 134, 104)], "female": [(212, 171, 151), (112, 74, 56), (204, 164, 136), (164, 118, 91), (190, 145, 115), (202, 160, 142), (99, 66, 51), (188, 146, 117)]}
if "skins" in WHAT:
    cen = lambda i: B.T[TUV[(TRI == i).any(1)]].reshape(-1, 2).mean(0); V = neutral(); eye = V[B.idx("joint-l-eye")].mean(0); sel = np.where((np.abs(V[:BODY, 0] - eye[0] - .008) < .012) & (np.abs(V[:BODY, 1] - eye[1] + .036) < .010) & (V[:BODY, 2] > eye[2] - .03))[0]; cu = B.T[TUV[np.isin(TRI, sel).all(1)]].reshape(-1, 2); cu0, cu1 = cu.min(0), cu.max(0)
    for sex, L in SKIN.items():
        for i, (race, age, alt) in enumerate(L):
            out = 0; ag = [("young", max(0, 1 - age)), ("middleage", 1 - abs(age - 1)), ("old", max(0, age - 1))]
            for r, wr in zip(("african", "asian", "caucasian"), race):
                for a, wa in ag:
                    if wr * wa <= 0: continue
                    f = D("skins", f"{a}_{r}_{sex}" + (alt if r == "caucasian" and a == "young" else "")); png = [x for x in os.listdir(f) if x.endswith("png")][0]; out = out + load(f + "/" + png)[..., :3] * wr * wa
            n = out.shape[0]; p = out[int((1 - cu1[1]) * n):int((1 - cu0[1]) * n), int(cu0[0] * n):int(cu1[0] * n)].reshape(-1, 3).mean(0); want = np.array(TONE[sex][i]) / 255; lin = lambda x: x ** 2.2; k = lin(want) / lin(p); out = np.clip(lin(out) * k, 0, .92) ** (1 / 2.2)
            print("SKIN", sex, i, "cheek was", (p * 255).astype(int), "now", TONE[sex][i], "gain", k.round(2)); save(out, f"skins/{sex}_{i}.jpg", 88)
# ---------- where lips, beard, shine and thin skin are ----------
if "masks" in WHAT:
    V = neutral(); N = 1024; P = V[:BODY]; nn = mh.normals(P, TRI); eye = V[B.idx("joint-l-eye")].mean(0); lipim = load(MP + "/mpfb_lips.jpg")[..., 0]; n = lipim.shape[0]
    uvv = np.zeros((BODY, 2)); uvv[TRI.ravel()] = B.T[TUV.ravel()]; lp = lipim[np.clip(((1 - uvv[:, 1]) * n).astype(int), 0, n - 1), np.clip((uvv[:, 0] * n).astype(int), 0, n - 1)]; L = P[(lp > .5) & (P[:, 2] > eye[2] - .02)]; ym = L[:, 1].mean(); xm = np.abs(L[:, 0]).max(); zm = L[:, 2].max()
    hd = (P[:, 1] > eye[1] - .13) & (np.abs(P[:, 0]) < .1); mid = hd & (np.abs(P[:, 0]) < .004) & (P[:, 1] < ym - .02) & (P[:, 2] > zm - .045); chin = P[mid][:, 1].min(); tip = P[hd & (np.abs(P[:, 0]) < .01) & (P[:, 1] > ym + .012)]; tip = tip[tip[:, 2].argmax()]; print("LANDMARKS eye", eye.round(3), "mouth", ym.round(4), "halfwidth", xm.round(4), "chin", chin.round(3), "nose", tip.round(3))
    c = mh.Cloth(D("hair", "short02")); hp = c.fit(V); ht = mh.tris(c.F)[0]; bv = BVHTree.FromPolygons([Vector(p) for p in hp], [tuple(map(int, t)) for t in ht]); sc = np.zeros(BODY)
    for i in np.where((P[:, 1] > eye[1] - .11) & (np.abs(P[:, 0]) < .1))[0]: h = bv.ray_cast(Vector(P[i] - nn[i] * .006), Vector(nn[i]), .035); sc[i] = h[0] is not None
    earz = P[np.abs(P[:, 0]) > np.abs(P[hd][:, 0]).max() - .012]; ear = np.where(hd & (np.abs(P[:, 0]) > .070) & (P[:, 1] < eye[1] + .02) & (P[:, 1] > eye[1] - .065) & (P[:, 2] < eye[2] - .06) & (P[:, 2] > eye[2] - .125), 1., 0.); sc *= 1 - ear
    q, hit = raster(np.c_[P, sc, ear, nn[:, 1:]].astype(np.float32), N); x, y, z, sc, ear, ny, nz = [q[..., i] for i in range(7)]; ax = np.abs(x); G = lambda px, py, pz, r: np.exp(-((ax - px) ** 2 + (y - py) ** 2 + (z - pz) ** 2) / r ** 2); face = ss(eye[1] - .20, eye[1] - .14, y) * (ax < .12)
    lips = np.repeat(np.repeat(lipim, max(1, N // n), 0), max(1, N // n), 1) if n < N else lipim.reshape(N, n // N, N, n // N).mean((1, 3)); lips = lips * ((y > ym - .03) & (y < ym + .03) & (ax < .04))
    line = ym + .006 + (eye[1] - .030 - ym) * ss(.030, .074, ax) - .010 * np.exp(-((ax - .045) / .012) ** 2); beard = ss(line + .007, line - .005, y) * ss(chin - .050, chin - .012, y); tach = ss(.034, .024, ax) * ss(ym - .002, ym + .006, y) * ss(tip[1] - .006, tip[1] - .013, y); side = ss(.066, .072, ax) * ss(eye[1] + .012, eye[1] - .004, y) * ss(eye[2] - .092, eye[2] - .078, z) * ss(eye[2] - .045, eye[2] - .060, z)
    front = ss(eye[2] - .100, eye[2] - .080, z); beard = np.clip(np.maximum(np.maximum(beard, tach), side) * front, 0, 1) * (1 - ear) * face; beard *= 1 - .75 * np.exp(-((ax - .012) / .006) ** 2) * ss(ym - .006, ym - .012, y) * ss(ym - .022, ym - .015, y)
    oil = np.clip(G(0, eye[1] + .045, eye[2] + .01, .040) + G(0, tip[1], tip[2], .020) + G(0, tip[1] + .025, tip[2] - .010, .018) + .6 * G(0, chin + .012, zm, .020) + .35 * G(.035, eye[1] - .025, eye[2], .022), 0, 1); flush = np.clip(.8 * G(.040, eye[1] - .040, eye[2] - .008, .026) + G(0, tip[1], tip[2], .015) + ear * .8 + .35 * G(0, chin + .006, zm, .014), 0, 1)
    lid = load(MP + "/mpfb_eyelids.jpg")[..., 0]; k = lid.shape[0] // N; lid = lid.reshape(N, k, N, k).mean((1, 3)) if k >= 1 else np.repeat(np.repeat(lid, N // lid.shape[0], 0), N // lid.shape[0], 1); thin = np.clip(ear + lid * .6 + .7 * G(.013, tip[1] - .002, tip[2] - .014, .009), 0, 1)
    save(np.dstack([blur(lips, 1.5), oil, blur(flush, 3)]), "tex/skin_a.png"); save(np.dstack([blur(beard, 2.5) * (1 - np.clip(lips * 1.6, 0, 1)), blur(sc, 7), blur(thin, 3)]), "tex/skin_b.png")
# ---------- hair: keep the strands, drop the studio light somebody painted on ----------
if "hair" in WHAT:
    def strands(src, name, n, keep=.30, sharp=7):
        a = load(src); al = a[..., 3]; l = np.maximum(lum(a), .004); s = a.shape[0] / 2048; w = blur(al, 38 * s) + 1e-3; m = np.clip(blur(l * al, 38 * s) / w, .012, 1); g = (l * al).sum() / max(al.sum(), 1); r = (l / m); sd = math.sqrt((((r - 1) ** 2) * al).sum() / al.sum()); r = 1 + (r - 1) * min(2.0, .30 / max(sd, .01)); r = r * (m / g) ** keep; print("HAIR", name, "mean", round(float(g), 3), "contrast", round(sd, 2)); v = np.clip(r * .5, .04, .80); e = np.clip(blur((al < .85).astype(np.float32), 9 * s) * 2.2, 0, 1); v = v + (np.minimum(v, .42) - v) * e; save(shrink(np.dstack([v, v, v, al]), n), name, cover=True)      # skin painted behind the ends would read as white hair
    for h, f in (("short01",) * 2, ("short02",) * 2, ("short03",) * 2, ("short04",) * 2, ("afro01", "afro"), ("bob01",) * 2, ("bob02",) * 2, ("long01",) * 2, ("ponytail01",) * 2, ("braid01",) * 2): strands(D("hair", h, f + "_diffuse.png"), f"tex/hair_{h}.png", 1024)
    for i, b in enumerate(["eyebrow001", "eyebrow009", "eyebrow012", "eyebrow004", "eyebrow010", "eyebrow003"]):
        a = load([D("eyebrows", b, x) for x in os.listdir(D("eyebrows", b)) if x.endswith("png")][0]); v = np.clip(.5 * lum(a) / max(1e-3, (lum(a) * a[..., 3]).sum() / a[..., 3].sum()), .1, 1); save(np.dstack([v, v, v, a[..., 3]]), f"tex/brow{i}.png", cover=True)
    for b, m in (("eyelashes01", "lashes"), ("eyelashes02", "lashes_long")): a = load([D("eyelashes", b, x) for x in os.listdir(D("eyelashes", b)) if x.endswith("png")][0]); save(shrink(np.dstack([a[..., :3] * 0 + .5, a[..., 3]]), min(1024, a.shape[0])), f"tex/{m}.png", cover=True)
if "hair" in WHAT or "cards" in WHAT:
    def cards(n=1024, k=8):
        """eight locks side by side, roots at the top: four full ones, two thin, two of a few loose hairs. Every hair is drawn, ends at its own length and leans in with its neighbours toward the tip"""
        r = np.random.RandomState(12); L = np.full((n, n), .44, np.float32); A = np.zeros((n, n), np.float32); cw = n // k; Y = np.arange(n); t = Y / (n - 1)
        for c in range(k):
            m = (150, 150, 150, 150, 74, 60, 9, 6)[c]; cl = r.uniform(.12, .88, (9, 9, 9, 9, 6, 5, 3, 2)[c])
            for h in range(m):
                x0 = r.uniform(.05, .95); g = cl[np.argmin(np.abs(cl - x0))] + r.normal(0, .022); pull = (.62 if c < 6 else .35) * r.uniform(.3, 1.); end = 1 - abs(r.normal(0, .085)) - .05 * abs(x0 * 2 - 1) if c < 6 else r.uniform(.55, .98); end = min(end, .985); x = x0 + (g - x0) * pull * np.clip((t - .25) / .75, 0, 1) ** 1.6 + .012 * np.sin(t * r.uniform(3, 9) + r.uniform(0, 6)) + (.05 * np.sin(t * r.uniform(2, 5) + r.uniform(0, 6)) * t if c > 5 else 0); w = r.uniform(.9, 1.7) * np.clip((end - t) / .22, 0, 1) ** .6; v = np.clip(r.normal(.50, .13), .16, .92) * (1 - .22 * np.exp(-t / .06)) * (1 + .10 * np.sin(t * r.uniform(4, 14) + r.uniform(0, 6)))
                xc = (c + np.clip(x, .015, .985)) * cw; a0 = np.where(t < end, 1., 0) * np.clip((t - r.uniform(0, .030)) / .015, 0, 1) if c < 6 else np.where(t < end, 1., 0) * np.clip(t / .08, 0, 1)
                for d in (-1, 0, 1):
                    xi = np.floor(xc).astype(int) + d; cv = np.clip(w / 2 + .5 - np.abs(xi + .5 - xc), 0, 1) * a0; ok = (xi >= c * cw) & (xi < (c + 1) * cw); q = (Y[ok], xi[ok]); o = cv[ok]; L[q] = L[q] * (1 - o) + v[ok] * o; A[q] = np.maximum(A[q], o)
        f = blur(A, 5); f2 = blur(L * A, 5) / np.maximum(f, .02); L = np.where(A > .05, L, np.where(f > .02, f2, .44)); return np.dstack([L, L, L, A])
    save(cards(), "tex/hair_cards.png", cover=True)
# ---------- clothes ----------
if "cloth" in WHAT:
    C = lambda *p: D("clothes", *p); one = lambda f, e: [C(f, x) for x in sorted(os.listdir(C(f))) if e in x and x.endswith("png")]
    def pad(a):      # spread the garment's edge colours into the empty parts, so far-off mip levels do not turn the seams black
        m = (a[..., 3] > .5).astype(np.float32); c = a[..., :3] * m[..., None]; o = c.copy()
        for s in (2, 6, 20, 60): b = blur(m, s) + 1e-5; q = blur(c, s) / b[..., None]; f = (m < .5) & (b > .02); o[f] = q[f]; c = np.where(f[..., None], q, c); m = np.where(f, 1, m)
        return o
    def solid(a, dark=.02): a = a.copy(); a[..., 3] = np.minimum(a[..., 3], (lum(a) > dark)); return a
    def ratio(a, area=None):
        """what is left of the photograph once its own colour is divided out; the game puts the chosen dye back"""
        m = (a[..., 3] > .5) if area is None else area; g = a[..., :3][m].mean(0); return g
    done = {}
    for name, f, n, dark in (("jacket", "male_casualsuit05", 2048, .02), ("work", "male_casualsuit01", 2048, 0), ("stripe", "male_casualsuit03", 2048, .02), ("tee", "male_casualsuit06", 1024, 0), ("overalls", "male_worksuit01", 2048, .02), ("sweater", "toigo_fisherman_sweater", 2048, .02), ("wool", "toigo_wool_pants", 1024, 0), ("shoes", "shoes01", 1024, .02), ("trainers", "shoes02", 1024, .02), ("ankle", "toigo_ankle_boots_male", 1024, 0), ("gloves", "toigo_gloves_short", 1024, 0), ("cap", "jujube_newsboy_cap", 1024, .02), ("polo", "namuhekam_male_polo_shirt", 1024, 0)):
        p = [x for x in one(f, "") if not any(k in x.lower() for k in ("norm", "_ao", "spec", "bump", "rough", "height", "metal"))][0]; a = load(p); h = a.shape[0]
        if name == "tee":      # the maker's badge comes off the shirt
            r = int(h * .40); t = a[:r, :, :3]; s = np.ptp(t, axis=2) > .035; s = blur(s.astype(np.float32), 5) > .04; f0 = (~s).astype(np.float32); fill = blur(t * f0[..., None], 40) / (blur(f0, 40)[..., None] + 1e-4); a[:r, :, :3] = np.where(s[..., None], fill, t)
        a[-int(h * .035):, int(h * .82):, 3] = 0; a[:int(h * .035), int(h * .82):, 3] = 0 if name in ("jacket", "stripe") else a[:int(h * .035), int(h * .82):, 3]
        save(shrink(pad(solid(a, dark))[..., :3], min(n, h)), f"tex/{name}_c.jpg", 90)
        q = [x for x in one(f, "") if "norm" in x.lower()] + [x for x in one(f, "") if "bump" in x.lower()]
        if q: b = load(q[0]); save(shrink(b[..., :3], min(n, b.shape[0])), f"tex/{name}_n.jpg", 92, True)
# ---------- close-up tiles ----------
def ntile(h, k, name, hh=None):
    """height (0..1, wraps) to a normal map with the height kept in blue"""
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * k; dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * k; l = np.sqrt(dx * dx + dy * dy + 1); save(np.dstack([.5 - .5 * dx / l, .5 + .5 * dy / l, hh if hh is not None else (h - h.min()) / (h.max() - h.min())]), "tex/w_" + name + ".png", sharp=True)
def cells(n, k, seed, jit=.9):
    """distance to the nearest and second nearest of k*k scattered points, wrapping"""
    r = np.random.RandomState(seed); g = (np.stack(np.meshgrid(np.arange(k), np.arange(k)), -1) + .5 + (r.rand(k, k, 2) - .5) * jit) / k; yy, xx = np.meshgrid((np.arange(n) + .5) / n, (np.arange(n) + .5) / n, indexing="ij"); a = np.full((n, n), 9.); b = np.full((n, n), 9.); who = np.zeros((n, n), int); cx = (xx * k).astype(int); cy = (yy * k).astype(int)
    for j in range(-2, 3):
        for i in range(-2, 3):
            qx, qy = cx + i, cy + j; p = g[qy % k, qx % k]; d = np.hypot(xx - p[..., 0] - np.floor(qx / k), yy - p[..., 1] - np.floor(qy / k)) * k; m = d < a; b = np.where(m, a, np.minimum(b, d)); who = np.where(m, (qy % k) * k + qx % k, who); a = np.where(m, d, a)
    return a, b, who
def noise(n, s, seed): h = blur(np.random.RandomState(seed).rand(n, n), s, True); return (h - h.mean()) / h.std()
if "tiles" in WHAT:
    n = 512; a, b, w = cells(n, 46, 1); fur = np.clip((b - a) / .22, 0, 1); a2, b2, _ = cells(n, 17, 2, 1.); pore = np.exp(-(a2 / .16) ** 2); h = blur(fur * .30 + noise(n, 9, 4) * .05 - pore * .85, .8, True); ntile(h, 2.2, "skin", np.clip(1 - .9 * blur(pore, 1.2, True) - .25 * (1 - fur), 0, 1))
    yy, xx = np.meshgrid(np.arange(n), np.arange(n), indexing="ij"); t = n / 32      # twill: warp floats over two, steps one each pick
    def yarn(u): return np.sqrt(np.clip(1 - (2 * (u % 1) - 1) ** 2, 0, 1))
    wx, wy = xx / t, yy / t; over = ((np.floor(wx) + np.floor(wy)) % 4) < 2.6; slub = 1 + .10 * noise(n, 5, 7); h = np.where(over, .55 + .45 * yarn(wx) * (.7 + .3 * np.sin(math.pi * ((wx + wy) % 4) / 2.6)), .45 * yarn(wy)) * slub; ntile(blur(h, .9, True), 3.0, "twill")
    over = ((np.floor(wx) + np.floor(wy)) % 2) < 1; h = np.where(over, .5 + .5 * yarn(wx) * yarn(wy * 1.), .5 + .42 * yarn(wy) * yarn(wx)) * (1 + .12 * noise(n, 6, 8)); ntile(blur(h, 1.1, True), 2.6, "plain")
    # rib knit, two up two down: every stitch is a V of two leaning strands
    W_, R_ = 4, 6; u = xx / n * W_; v = yy / n * R_; fu = u % 1; col = np.floor(u).astype(int); h = np.zeros((n, n))
    for s in (0, 1): c = .27 + s * .46; lean = (1 if s == 0 else -1) * .20 * ((v % 1) - .5); d = (fu - c - lean) / .235; along = .80 + .20 * np.cos(2 * math.pi * ((v % 1) - .5)); ply = .06 * np.sin(2 * math.pi * (v * 3 + fu * 2.2 * (1 if s == 0 else -1))); h = np.maximum(h, np.sqrt(np.clip(1 - d * d, 0, 1)) * along + ply * (np.abs(d) < 1))
    pr = col >= 2; vv = (v * 2) % 1; bump_ = np.sqrt(np.clip(1 - (2 * vv - 1) ** 2, 0, 1)) * (.55 + .25 * np.cos(2 * math.pi * (fu - .5 + .5 * np.floor(v * 2 % 2)))); h = np.where(pr, bump_ * .75, h); rib = .5 + .5 * np.cos(2 * math.pi * (u - 1) / 4); h = blur(h * .55 + rib * .9 + .03 * noise(n, 1.2, 9), 1.6, True); ntile(h, 9.0, "knit")
    a, b, w = cells(n, 34, 11); a3, b3, _ = cells(n, 11, 12); h = np.clip((b - a) / .3, 0, 1) ** .6 * .6 + np.clip((b3 - a3) / .12, 0, 1) * .25 + .08 * noise(n, 14, 13); ntile(blur(h, 1.1, True), 3.0, "leather")
    # short hairs, each with its own number: a beard fills in as the number is passed
    out = np.zeros((n, n)); val = np.zeros((n, n)); r = np.random.RandomState(5)
    for i in range(1900):
        x0, y0 = r.rand(2) * n; an = math.pi / 2 + r.normal() * .55; ln = r.uniform(9, 20); num = r.rand(); steps = int(ln * 2)
        for k in range(steps):
            q = k / steps; px, py = x0 + math.cos(an) * ln * q, y0 + math.sin(an) * ln * q; ix, iy = int(px), int(py); fx, fy = px - ix, py - iy
            for j, m, ww in ((0, 0, (1 - fx) * (1 - fy)), (0, 1, fx * (1 - fy)), (1, 0, (1 - fx) * fy), (1, 1, fx * fy)):
                w = ww * (1 - .5 * q); at = ((iy + j) % n, (ix + m) % n)
                if w > .15: out[at] = max(out[at], w); val[at] = num
    save(np.dstack([out, val, noise(n, 24, 6) * .16 + .5]), "tex/w_stubble.png", sharp=True)
# ---------- eyes ----------
if "eyes" in WHAT:
    a = load(D("eyes", "materials", "grey_eye.png"))[..., :3]; h = a.shape[0]; k = h / 400; cx, cy, ir = 117 * k, 283 * k, 45.5 * k
    dark = lum(a) < .10; yy, xx = np.meshgrid(np.arange(h), np.arange(h), indexing="ij"); m = dark & (np.hypot(xx - cx, yy - cy) < ir * .6); cx, cy = xx[m].mean(), yy[m].mean()
    def polar(r, t): x, y = cx + r * np.cos(t), cy + r * np.sin(t); return a[np.clip(y, 0, h - 1).astype(int), np.clip(x, 0, h - 1).astype(int)]
    prof = [lum(polar(np.full(360, q), np.linspace(0, 6.28, 360))).mean() for q in np.arange(ir * .7, ir * 1.4)]; edge = ir * .7 + float(np.argmax(np.diff(np.convolve(prof, np.ones(5) / 5, "same"))[4:-4]) + 4); print("EYE centre", cx / k, cy / k, "iris radius", edge / k)
    n = 256; yy, xx = np.meshgrid((np.arange(n) + .5) / n * 2 - 1, (np.arange(n) + .5) / n * 2 - 1, indexing="ij"); r = np.hypot(xx, yy); t = np.arctan2(yy, xx); f = lum(polar(np.clip(r, .33, .93) * edge, t)); mean = np.array([f[(np.abs(r - q) < .02)].mean() if (np.abs(r - q) < .02).any() else 1 for q in np.linspace(0, 1.42, 72)]); f = f / np.interp(r, np.linspace(0, 1.42, 72), mean) * .5
    fine = np.zeros((n, n)); rg = np.random.RandomState(3); ph = rg.rand(40) * 6.28; fq = rg.randint(20, 90, 40)
    for p, q in zip(ph, fq): fine += np.sin(q * t + p + 3 * np.sin(r * 5 + p))
    save(np.dstack([np.clip(f, 0, 1), np.clip(.5 + fine / 40, 0, 1), f * 0 + .5]), "tex/iris.png", sharp=True)      # red: photographed fibres, green: finer ones
    n = 512; yy, xx = np.meshgrid((np.arange(n) + .5) / n * 2 - 1, (np.arange(n) + .5) / n * 2 - 1, indexing="ij"); r = np.hypot(xx, yy) * 16 / 5.9; t = np.arctan2(yy, xx); s = polar(np.maximum(r, 1.16) * edge, t); s = np.where((r > 2.35)[..., None], polar(np.minimum(r, 2.35) * edge, t), s); g = s[(r > 1.2) & (r < 2)].mean(0); save(np.clip(s / g * np.array([.80, .775, .74]), 0, 1), "tex/sclera.jpg", 92)
    a = load(D("teeth", "teeth_base", "teeth.png")); save(shrink(a[..., :3], 512), "tex/teeth.jpg", 88)
