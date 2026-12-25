"""Paints the two foliage atlases: every leaf is a small modelled leaf (outline, veins, curl, its own autumn), photographed from above.
blender -b --factory-startup -P tools/blender/build_leaves.py  -> game/assets/foliage/leaves_c.png  colour + coverage   leaves_n.png  slope xy, hollow, thinness
sprays (4 x 4, a twig growing up from the middle of the lower edge) and far (4 x 2 crown clumps, 16 fallen leaves, 4 dead stalks)"""
import bpy, math, pathlib, random, sys, numpy as np
R = pathlib.Path(__file__).resolve().parents[2]; OUT = R / "game/assets/foliage"; pi = math.pi
def lin(c): c = np.asarray(c, float); return np.where(c < .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
# ---- autumn, sRGB: what late October has left on each
PAL = {"maple": [(.71, .50, .19), (.70, .41, .17), (.55, .28, .15), (.42, .29, .18), (.60, .53, .24), (.66, .47, .20)], "beech": [(.55, .37, .21), (.63, .45, .26), (.46, .30, .18), (.60, .50, .27), (.52, .35, .20)],
       "lilac": [(.31, .36, .20), (.37, .39, .21), (.28, .32, .18), (.50, .44, .23), (.36, .27, .16)], "privet": [(.23, .29, .16), (.29, .33, .18), (.25, .27, .16), (.33, .24, .17), (.44, .40, .20)],
       "pine": [(.21, .29, .19), (.27, .34, .21), (.24, .30, .20), (.50, .39, .21)], "creeper": [(.46, .13, .10), (.36, .10, .10), (.54, .24, .11), (.33, .20, .12), (.50, .34, .14)], "sweet": [(.70, .58, .22), (.62, .54, .25), (.50, .39, .19), (.55, .52, .27)],
       "dead": [(.45, .31, .19), (.36, .25, .16), (.54, .38, .22), (.30, .21, .15), (.58, .44, .25), (.50, .27, .16)]}
WOOD = lin((.30, .25, .21)); STALK = lin((.42, .34, .23))
MAPLE = [(0, 0), (.10, -.07), (.27, -.10), (.45, -.05), (.34, .05), (.29, .14), (.43, .19), (.54, .28), (.50, .36), (.60, .48), (.65, .62), (.50, .57), (.40, .60), (.24, .50), (.20, .54), (.24, .66), (.34, .77), (.21, .80), (.17, .92), (.07, .98), (0, 1.10)]
def fbm(p, seed, f):
    r = np.random.default_rng(seed); v = 0.
    for k in range(4): d = r.normal(size=(2, 2)) * f * 1.8 ** k; o = r.random(2) * 6.28; v = v + np.sin(p @ d[0] + o[0]) * np.sin(p @ d[1] + o[1]) / 1.6 ** k
    return v / 2.2
_o = {}
def outline(half, n=72):
    P = np.array(half + [(-x, y) for x, y in half[-2:0:-1]], float); Q = np.vstack([P, P[:1]]); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))]; t = np.linspace(0, s[-1], n, endpoint=False); return np.stack([np.interp(t, s, Q[:, k]) for k in (0, 1)], 1)
def blade(kind, r, lod=1.):
    """one leaf, a unit long: points, faces, colours; base at the origin, growing +y"""
    if kind == "maple":
        n = int(72 * lod); o = outline(MAPLE, n); c = np.array([0, .2]); f = np.array([0., .3, .6, .85, 1.]); P = (c + (o - c)[None] * f[:, None, None]).reshape(-1, 2); F = [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for k in range(4) for i in range(n)]
        v = 9.
        for e in ((0, 1.08), (.62, .60), (-.62, .60), (.43, -.05), (-.43, -.05)): e = np.array(e); t = np.clip(P @ e / (e @ e), 0, 1); v = np.minimum(v, np.linalg.norm(P - t[:, None] * e, axis=1) + t * .006)
        edge = np.repeat(f, n); asp = 1.
    else:
        nu, nv = (9, 15) if lod > .6 else (5, 8); u = np.linspace(-1, 1, nu); t = np.linspace(0, 1, nv); U, T = np.meshgrid(u, t)
        W = {"beech": .30 * np.sin(pi * T ** .92) ** .82, "lilac": .44 * np.sin(pi * np.clip(T, 0, 1) ** .62) ** .75 * (1 - .25 * T), "privet": .19 * np.sin(pi * T ** .95) ** .7, "sweet": .40 * np.sin(pi * T ** .85) ** .62, "creeper": .25 * np.sin(pi * T ** 1.15) ** .8, "strap": .05 * (1 - T ** 2) + .004}[kind]
        if kind in ("beech", "creeper"): W = W * (1 + .07 * np.sin(T * (55 if kind == "beech" else 34)))
        P = np.stack([U * W, T - (.10 * np.abs(U) ** 1.5 * np.exp(-T * 9) if kind == "lilac" else 0)], -1).reshape(-1, 2); F = [(j * nu + i, j * nu + i + 1, (j + 1) * nu + i + 1, (j + 1) * nu + i) for j in range(nv - 1) for i in range(nu - 1)]
        k = {"beech": 8, "lilac": 5, "privet": 5, "sweet": 5, "creeper": 6, "strap": 1}[kind]; s = (T - np.abs(U) * W * .9) * k; v = np.minimum(np.abs(U) * W, np.abs(s - np.round(s)) / k * .8 + .010).ravel(); edge = np.maximum(np.abs(U), T ** 6).ravel()
    seed = r.randrange(1 << 30); pal = PAL["dead" if kind == "strap" else kind] if kind in PAL or kind == "strap" else PAL["dead"]; return P, F, v, edge, seed, pal
class Scene:
    def __init__(s): s.v = []; s.f = []; s.c = []; s.n = 0; s.g = []
    def add(s, V, F, C, thin):
        s.v.append(V); s.f.append(np.array([q if len(q) == 4 else (*q, q[-1]) for q in F]) + s.n); s.c.append(np.c_[C, np.full(len(V), thin)]); s.n += len(V)
    def cut(s, k): out = (np.concatenate(s.v[k:]), s.f[k:], s.c[k:]); return out
def rot(yaw, tilt, roll): c, z = math.cos, math.sin; return np.array([[c(yaw), -z(yaw), 0], [z(yaw), c(yaw), 0], [0, 0, 1]]) @ np.array([[1, 0, 0], [0, c(tilt), -z(tilt)], [0, z(tilt), c(tilt)]]) @ np.array([[c(roll), 0, z(roll)], [0, 1, 0], [-z(roll), 0, c(roll)]])
def leaf(S, r, kind, at, yaw, size, lod=1., flat=1., pal=None, dead=.0):
    P, F, v, edge, seed, pl = blade(kind, r, lod); pl = pal or pl; x, y = P[:, 0], P[:, 1]; a, b = r.choice(pl), r.choice(pl); m = np.clip(.5 + fbm(P, seed, 5.) * .9 + (edge - .6) * .5, 0, 1)[:, None]
    C = lin(a) * (1 - m) + lin(b) * m; C = C * (1 + .22 * fbm(P, seed + 1, 14.))[:, None] * r.uniform(.78, 1.12); vein = np.clip(1 - v / .020, 0, 1)[:, None]; C = C * (1 - vein * .7) + (C * 1.5 + .03) * vein * .7
    burn = np.clip((edge - .78 + fbm(P, seed + 2, 7.) * .35 + dead) * 3., 0, 1)[:, None] * r.choice((0, .35, .8)); C = C * (1 - burn) + lin((.30, .20, .13)) * burn
    cup, bend, tw = r.gauss(.0, .55), r.gauss(-.28, .30) * (1 + dead * 2), r.gauss(0, .5); Z = cup * x * x + bend * y * y * .8 + tw * x * y * .7 + .05 * fbm(P, seed + 3, 6.) - .012 * vein[:, 0] + .03 * np.abs(np.sin(v * 0))
    V = np.c_[x, y, Z] * size @ rot(yaw, r.gauss(-.25, .42) * flat, r.gauss(0, .55) * flat).T + at; S.add(V, F, C, 1.)
def tube(S, pts, r0, r1, col, n=5):
    p = np.array(pts, float); d = np.gradient(p, axis=0); d /= np.linalg.norm(d, axis=1)[:, None] + 1e-9; up = np.array([0, 0, 1.]); a = np.cross(d, up); a /= np.linalg.norm(a, axis=1)[:, None] + 1e-9; b = np.cross(d, a); t = np.linspace(0, 2 * pi, n, endpoint=False); rr = np.linspace(r0, r1, len(p))
    V = (p[:, None] + (a[:, None] * np.cos(t)[None, :, None] + b[:, None] * np.sin(t)[None, :, None]) * rr[:, None, None]).reshape(-1, 3); F = [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(len(p) - 1) for i in range(n)]
    S.add(V, F, np.tile(col, (len(V), 1)) * (1 + .15 * np.sin(V[:, 1:2] * 90)), 0.)
def shoot(r, at, yaw, L, n=8, wob=.10, lift=.05):
    p = [np.array(at, float)]; a = yaw; z = r.gauss(0, lift)
    for i in range(n): a += r.gauss(0, wob); p.append(p[-1] + np.array([-math.sin(a), math.cos(a), z]) * L / n); z += r.gauss(0, lift)
    return p, a
# kind: leaf length in cells, pairs of leaves per shoot, side shoots, how the leaves sit
SP = {"maple": (.20, 1, 3, 1.0), "beech": (.185, 0, 4, .7), "lilac": (.21, 1, 2, .9), "privet": (.115, 1, 5, .7), "sweet": (.13, 0, 3, .9), "creeper": (.17, 0, 2, .5)}
def spray(S, r, kind, full=1., lod=1., at=(0, 0, 0), yaw0=0., k=1.):
    size, pair, sides, ang = SP[kind]; tw = .0055 * k
    def go(at, yaw, L, lv):
        p, _ = shoot(r, at, yaw, L, 7, .09 if kind != "sweet" else .22); tube(S, p, tw * (.8 if lv else 1.4), tw * .35, WOOD if kind != "creeper" else lin((.36, .20, .15)), 5 if lod > .6 else 3)
        for i in range(1, len(p)):
            d = p[i] - p[i - 1]; a = math.atan2(-d[0], d[1])
            for sg in ((-1, 1) if pair else ((-1) ** i,)):
                if (lv == 0 and i < 3 and sides) or r.random() > full * (.80 if pair else .95): continue
                y = a + sg * r.uniform(.55, 1.25) * ang * (1 - .5 * (i == len(p) - 1)); s = size * k * r.uniform(.62, 1.12); st = s * (.45 if kind == "maple" else .16); e = p[i] + np.array([-math.sin(y), math.cos(y), r.uniform(-.5, .5)]) * st
                tube(S, [p[i], (p[i] + e) / 2 + (0, 0, .01 * k), e], tw * .28, tw * .22, lin((.45, .28, .16)), 3)
                if kind == "creeper":
                    for q in (-1.25, -.62, 0, .62, 1.25): leaf(S, r, "creeper", e, y + q, s * (1 - .16 * abs(q)), lod, .45)
                else: leaf(S, r, kind, e, y + r.gauss(0, .25), s, lod)
        if kind == "sweet" and lv:
            for q in range(4): berry(S, p[r.randrange(2, 7)] + np.array([r.gauss(0, .02), r.gauss(0, .02), .02]) * k, .011 * k)
        if lv == 0:
            for j in range(sides): i = 1 + int((j + r.random()) / sides * 5); go(p[i], yaw + (-1) ** j * r.uniform(.5, .95), L * r.uniform(.42, .62) * (1.1 - i * .06), 1)
    go(at, yaw0, .80 * k, 0)
def berry(S, at, rad):
    n = 8; t = np.linspace(0, pi, 6)[:, None]; a = np.linspace(0, 2 * pi, n, endpoint=False)[None]; V = np.stack([np.sin(t) * np.cos(a), np.sin(t) * np.sin(a), np.cos(t) * np.ones_like(a)], -1).reshape(-1, 3) * rad + at; F = [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(5) for i in range(n)]; S.add(V, F, np.tile(lin((.78, .28, .08)), (len(V), 1)), .2)
def pine(S, r, at=(0, 0, 0), yaw=0., k=1., lod=1.):
    def tuft(p, a, L, sp, nn):
        for q in range(nn):
            y = a + r.gauss(0, sp); c = lin(r.choice(PAL["pine"][:3] if r.random() < .93 else PAL["pine"][3:])) * r.uniform(.7, 1.2); z = r.gauss(0, .55); l = L * r.uniform(.75, 1.05); d = np.array([-math.sin(y), math.cos(y), z]); sag = r.uniform(.0, .25); w = .0030 * k * (1.6 if lod < .6 else 1); s = np.array([d[1], -d[0], 0]) * w; P = [p + d * l * t - np.array([0, 0, sag * l * t * t]) for t in (0, .35, .7, 1)]
            V = np.array([P[0] - s, P[0] + s, P[1] - s, P[1] + s, P[2] - s, P[2] + s, P[3], P[3]]); S.add(V, [(0, 1, 3, 2), (2, 3, 5, 4), (4, 5, 7, 6)], np.tile(c, (8, 1)), .5)
    p, a = shoot(r, at, yaw, .62 * k, 8, .06); tube(S, p, .011 * k, .005 * k, WOOD)
    for i in range(3, len(p)): tuft(p[i], a, .22 * k, .75, int(16 * lod) + 4)
    for j in range(5): i = 1 + j; y = yaw + (-1) ** j * r.uniform(.55, .9); q, b = shoot(r, p[i], y, .34 * k, 5, .08); tube(S, q, .006 * k, .003 * k, WOOD, 4); [tuft(q[m], b, .20 * k, .65, int(13 * lod) + 3) for m in range(2, 6)]
def twigs(S, r, at=(0, 0, 0), yaw=0., k=1.):
    def go(p, a, L, w, lv):
        q, _ = shoot(r, p, a, L, 7, .11, .08); tube(S, q, w, w * .4, WOOD * r.uniform(.8, 1.3), 5)
        if lv < 3:
            for j in range([7, 4, 2][lv]): i = 1 + int((j + r.random()) / [7, 4, 2][lv] * 6); go(q[i], a + (-1) ** j * r.uniform(.4, .85), L * r.uniform(.34, .55), w * .62, lv + 1)
        else: berry_bud(q[-1], a, w)
    def berry_bud(p, a, w): d = np.array([-math.sin(a), math.cos(a), 0]); tube(S, [p, p + d * .008 * k, p + d * .018 * k], w * 1.3, w * .3, WOOD * .8, 4)
    go(np.array(at, float), yaw, .74 * k, .0085 * k, 0)
def clump(S, r, kind, n, full):
    for i in range(3): p, _ = shoot(r, (0, -.42, -.05), r.uniform(-.7, .7), .75, 8, .12); tube(S, p, .0055, .002, WOOD, 4)
    for i in range(n):
        a = r.uniform(0, 2 * pi); q = .33 * math.sqrt(r.random()); at = np.array([math.cos(a) * q, math.sin(a) * q * .9 - .06, r.uniform(-.24, .24)]); y = math.atan2(-at[0], at[1] + .30) + r.gauss(0, .5)
        if kind == "pine": pine(S, r, at, y, .30, .4)
        else: spray(S, r, kind, full, .4, at, y, .30)
# ---- photograph
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; sc.render.engine = "CYCLES"; sc.cycles.samples = 48; sc.cycles.use_denoising = False; sc.render.film_transparent = True; sc.view_settings.view_transform = "Standard"; sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGBA"; sc.cycles.max_bounces = 1; sc.render.use_persistent_data = True; sc.cycles.filter_width = 1.2
cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); cam.data.type = "ORTHO"; cam.location = (0, 0, 5); sc.collection.objects.link(cam); sc.camera = cam
def shader(mode, dist):
    m = bpy.data.materials.new(mode); m.use_nodes = True; n = m.node_tree.nodes; l = m.node_tree.links; n.clear(); e = n.new("ShaderNodeEmission"); o = n.new("ShaderNodeOutputMaterial"); l.new(e.outputs[0], o.inputs[0]); a = n.new("ShaderNodeAttribute"); a.attribute_name = "col"
    if mode == "c": l.new(a.outputs["Color"], e.inputs[0])
    elif mode == "n":
        g = n.new("ShaderNodeNewGeometry"); q = n.new("ShaderNodeVectorMath"); q.operation = "MULTIPLY_ADD"; q.inputs[1].default_value = (.5, .5, .5); q.inputs[2].default_value = (.5, .5, .5); l.new(g.outputs["Normal"], q.inputs[0]); l.new(q.outputs[0], e.inputs[0])
    else:
        q = n.new("ShaderNodeAmbientOcclusion"); q.inputs["Distance"].default_value = dist; q.samples = 8; c = n.new("ShaderNodeCombineColor"); l.new(q.outputs["AO"], c.inputs[0]); l.new(a.outputs["Alpha"], c.inputs[1]); l.new(c.outputs[0], e.inputs[0])
    return m
def spread(a, al):       # colour under the holes, so far mips never go black round the edge
    out = a * al[..., None]; w = al.copy(); lv = []
    while min(w.shape) > 1: lv.append((out, w)); out = (out[::2, ::2] + out[1::2, ::2] + out[::2, 1::2] + out[1::2, 1::2]) / 4; w = (w[::2, ::2] + w[1::2, ::2] + w[::2, 1::2] + w[1::2, 1::2]) / 4
    c = out / np.maximum(w, 1e-6)[..., None]
    for o, q in lv[::-1]: up = c.repeat(2, 0).repeat(2, 1); k = np.clip(q * 1.0001, 0, 1)[..., None]; c = np.where(k > 1e-5, (o / np.maximum(q, 1e-6)[..., None]) * k + up * (1 - k), up)
    return c
def shot(name, cells, W, H, sizes, dist):
    """cells: [(Scene, x0, y0, side)] in units of the atlas width"""
    V, F, C, n = [], [], [], 0
    for S, x0, y0, side in cells:
        v = np.concatenate(S.v); lo, hi = v[:, :2].min(0), v[:, :2].max(0); base = S.g[0] if S.g else None; k = min(1., .97 / max(hi - lo)) if base != "clump" else .96 / max(hi - lo); c = (lo + hi) / 2
        if base == "root": v = v * k; mx = max(abs(v[:, 0]).max(), .001); v[:, 0] *= min(1, .485 / mx); v[:, 1] *= min(1, .97 / v[:, 1].max()); v[:, 1] += .012 - min(0, v[:, 1].min()); v[:, 1] = np.minimum(v[:, 1], .99); off = (.5, 0)
        else: v = (v - (c[0], c[1], 0)) * k; off = (.5, .5)
        V.append(np.c_[(v[:, 0] + off[0]) * side + x0, (v[:, 1] + off[1]) * side + y0, v[:, 2] * side]); F.append(np.concatenate(S.f) + n); C.append(np.concatenate(S.c)); n += len(v)
    V, F, C = np.concatenate(V), np.concatenate(F), np.concatenate(C); me = bpy.data.meshes.new(name); me.from_pydata(V.tolist(), [], [tuple(dict.fromkeys(q)) for q in F.tolist()]); at = me.color_attributes.new("col", "FLOAT_COLOR", "POINT"); at.data.foreach_set("color", C.astype("f4").ravel()); me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), "?")); o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); print(name, len(V), "points", flush=True)
    cam.data.ortho_scale = 1; cam.location = (.5, H / W / 2, 5); sc.render.resolution_x, sc.render.resolution_y = W, H; got = {}
    for mode in "cnd":
        me.materials.clear(); me.materials.append(shader(mode, dist)); sc.view_settings.view_transform = "Standard" if mode == "c" else "Raw"; sc.render.filepath = f"{bpy.app.tempdir}/{name}_{mode}.png"; bpy.ops.render.render(write_still=True); im = bpy.data.images.load(sc.render.filepath); im.colorspace_settings.name = "Non-Color"; p = np.empty(W * H * 4, "f4"); im.pixels.foreach_get(p); got[mode] = p.reshape(H, W, 4)
    al = got["c"][..., 3]; col = spread(got["c"][..., :3], al); nr = spread(got["n"][..., :3], al); d = spread(got["d"][..., :3], al)
    for nm, px in (("c", np.dstack([col, al])), ("n", np.dstack([nr[..., 0], nr[..., 1], d[..., 0], d[..., 1]]))):
        im = bpy.data.images.new(name + nm, W, H, alpha=True, is_data=True); im.alpha_mode = "CHANNEL_PACKED"; im.pixels.foreach_set(np.clip(px, 0, 1).astype("f4").ravel()); im.filepath_raw = str(OUT / f"{name}_{nm}.png"); im.file_format = "PNG"; im.save()
    bpy.data.objects.remove(o); print("wrote", name, "covered", [round(float((al[int(y * W):int((y + s) * W), int(x * W):int((x + s) * W)] > .4).mean()), 2) for _, x, y, s in cells], flush=True)
def cell(fn, *a, root="root", seed=1, **k): S = Scene(); S.g = [root]; fn(S, random.Random(seed), *a, **k); return S
# row by row from the bottom: 0-3 maple, 4-6 beech, 7 bittersweet, 8-9 lilac, 10-11 privet, 12-13 white pine, 14 creeper, 15 bare twigs
L = [cell(spray, "maple", .95, seed=3), cell(spray, "maple", .75, seed=11), cell(spray, "maple", .55, seed=6), cell(spray, "maple", .30, seed=8), cell(spray, "beech", 1., seed=5), cell(spray, "beech", .8, seed=12), cell(spray, "beech", .5, seed=7), cell(spray, "sweet", .8, seed=9),
     cell(spray, "lilac", 1., seed=2), cell(spray, "lilac", .6, seed=14), cell(spray, "privet", 1., seed=4), cell(spray, "privet", .7, seed=13), cell(pine, seed=5), cell(pine, seed=8), cell(spray, "creeper", 1., seed=10), cell(twigs, seed=3)]
def single(S, r, kind): leaf(S, r, kind, np.zeros(3), 0, 1., 1., 1.1, PAL["dead"] if r.random() < .75 else None, .25); tube(S, [(0, 0, 0), (.02, -.12, .01), (r.gauss(0, .06), -.26, .02)], .010, .007, lin((.35, .23, .14)), 4)
def stalk(S, r, kind):
    for q in range({"rod": 7, "fern": 5, "bramble": 5, "aster": 8}[kind]):
        a = r.gauss(0, .16 if kind != "fern" else .42); L_ = r.uniform(.6, .92); p, e = shoot(r, (r.gauss(0, .06), 0, r.gauss(0, .04)), a, L_, 12, .05 if kind != "bramble" else .17, .03); tube(S, p, .0045, .0018, STALK * r.uniform(.6, 1.1) if kind != "bramble" else lin((.36, .20, .18)), 4)
        for i in range(2, 13):
            if kind == "rod":       # goldenrod gone to grey fluff, leaves hanging on like rags
                if i < 9 and r.random() < .75: leaf(S, r, "strap", p[i], a + (-1) ** i * r.uniform(1.2, 2.6), r.uniform(.07, .15), .4)
                elif i >= 9: [leaf(S, r, "privet", p[i] + np.array([r.gauss(0, .02), r.gauss(0, .015), 0]), a + (-1) ** i * r.uniform(.3, 1.4), r.uniform(.018, .034), .4, 1., [(.62, .55, .43), (.52, .45, .34), (.42, .34, .24)]) for _ in range(9)]
            elif kind == "fern": [leaf(S, r, "strap", p[i], a + s * r.uniform(1.0, 1.5), .20 * math.sin(pi * min(1, (i + 1) / 13.5)) * r.uniform(.7, 1.1), .4) for s in (-1, 1) for _ in (0, 1)]
            elif kind == "bramble" and r.random() < .7: [leaf(S, r, "beech", p[i], a + (-1) ** i * .9 + g, r.uniform(.07, .11), .6, 1., PAL["creeper"] + PAL["dead"][:3]) for g in (-.7, 0, .7)]
            elif kind == "aster" and i > 3: q2, _ = shoot(r, p[i], a + (-1) ** i * r.uniform(.4, .9), r.uniform(.06, .16), 4, .2); tube(S, q2, .002, .001, STALK * .8, 3); [leaf(S, r, "privet", q2[-1], r.uniform(0, 6.28), r.uniform(.012, .022), .4, 1., [(.60, .54, .44), (.46, .36, .24)]) for _ in range(5)]
FAR = [cell(clump, "maple", 26, .9, root="clump", seed=1), cell(clump, "maple", 20, .6, root="clump", seed=2), cell(clump, "beech", 28, 1., root="clump", seed=3), cell(clump, "beech", 22, .75, root="clump", seed=4), cell(clump, "pine", 24, 1., root="clump", seed=5), cell(clump, "privet", 30, 1., root="clump", seed=6), cell(clump, "lilac", 20, .8, root="clump", seed=7), cell(twigs, seed=9)]
KD = ["maple", "beech", "maple", "beech", "maple", "beech", "maple", "beech", "maple", "lilac", "maple", "beech", "maple", "sweet", "beech", "maple"]
if __name__ == "__main__":
    which = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["leaves", "far"]
    if "leaves" in which: shot("leaves", [(S, (i % 4) / 4, (i // 4) / 4, .25) for i, S in enumerate(L)], 2048, 2048, 0, .022)
    if "far" in which: shot("far", [(S, (i % 4) / 4, .5 + (i // 4) / 4, .25) for i, S in enumerate(FAR)] + [(cell(single, k, root="mid", seed=40 + i), (i % 8) / 8, .25 + (i // 8) / 8, .125) for i, k in enumerate(KD)] + [(cell(stalk, k, seed=60 + i), i / 4, 0, .25) for i, k in enumerate(("rod", "fern", "bramble", "aster"))], 2048, 2048, 0, .045)
