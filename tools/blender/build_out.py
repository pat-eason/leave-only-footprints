"""The outside of the house -> game/assets/kit/out.glb (chimneys, porch trim; unwrapped for the traced light) and yard.glb (trees, shrubs, stalks, fallen leaves).
blender -b --factory-startup -P tools/blender/build_out.py [-- yard | house]
Foliage carries no thickness of its own, so each corner knows: NORMAL = out of the crown, COLOR.r = how much sky reaches it, .g = a number per twig, .b = how freely it swings"""
import bpy, math, random, pathlib, sys, numpy as np
R = pathlib.Path(__file__).resolve().parents[2]; KIT = R / "game/assets/kit"; pi = math.pi; WHICH = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["yard", "house"]
bpy.ops.wm.read_factory_settings(use_empty=True)
def mat(n): m = bpy.data.materials.get(n) or bpy.data.materials.new(n); m.use_nodes = True; return m
def obj(name, parts):
    """parts: [(material, verts, faces(quads), uv, normals or None, colours)]"""
    V, F, UV, N, C, M, n = [], [], [], [], [], [], 0; me = bpy.data.meshes.new(name)
    for k, (m, v, f, uv, nr, c) in enumerate(parts): v = np.asarray(v, float); V.append(v); F += [tuple(i + n for i in q) for q in f]; UV.append(uv); N.append(np.zeros((len(v), 3)) if nr is None else nr); C.append(c); M += [k] * len(f); n += len(v); me.materials.append(mat(m))
    V, UV, N, C = map(np.concatenate, (V, UV, N, C)); me.from_pydata(V.tolist(), [], F); li = np.zeros(len(me.loops), int); me.loops.foreach_get("vertex_index", li); me.uv_layers.new(name="UVMap").data.foreach_set("uv", UV[li].astype("f4").ravel()); me.polygons.foreach_set("material_index", M); me.polygons.foreach_set("use_smooth", [True] * len(F))
    a = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT"); a.data.foreach_set("color", np.c_[C, np.ones(len(C))].astype("f4").ravel() if C.shape[1] == 3 else C.astype("f4").ravel()); me.color_attributes.active_color = a; me.update(); own = np.zeros((len(V), 3), "f4").ravel(); me.vertices.foreach_get("normal", own); own = own.reshape(-1, 3); z = np.linalg.norm(N, axis=1) < .5; N[z] = own[z]
    me.normals_split_custom_set_from_vertices(N.tolist()); o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o); print(f"  {name:12s} {sum(len(q) - 2 for q in F):6d} tris", flush=True); return o
def save(f): bpy.ops.export_scene.gltf(filepath=str(KIT / f), export_format="GLB", export_materials="EXPORT", export_yup=True, export_vertex_color="ACTIVE", export_all_vertex_colors=False, export_active_vertex_color_when_no_material=True); [bpy.data.objects.remove(o) for o in list(bpy.data.objects)]
def unit(v): return v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-9)
def turn(v, ax, a): ax = unit(ax); return v * math.cos(a) + np.cross(ax, v) * math.sin(a) + ax * (ax @ v) * (1 - math.cos(a))
def ortho(d): return unit(np.cross(d, (0, 0, 1.) if abs(d[2]) < .9 else (1., 0, 0)))
# ---------------------------------------------------------------- plants
CELL = {"maple": [0, 1, 2, 3], "beech": [4, 5, 6], "sweet": [7], "lilac": [8, 9], "privet": [10, 11], "pine": [12, 13], "creeper": [14], "twig": [15]}      # leaves atlas, 4 x 4
CLUMP = {"maple": [4 * 2, 4 * 2 + 1], "beech": [4 * 2 + 2, 4 * 2 + 3], "pine": [12], "privet": [13], "lilac": [14], "twig": [15]}      # far atlas, upper half
CLUMP["sweet"] = CLUMP["beech"]
class Plant:
    def __init__(s, seed): s.r = random.Random(seed); s.V = []; s.F = []; s.U = []; s.N = []; s.lv = []; s.n = 0; s.card = []; s.big = []
    def tube(s, p, rr, n, lv):
        p = np.array(p); d = unit(np.gradient(p, axis=0)); a = ortho(d[0]); L = 0.; k = max(1, round(rr[0] * 2 * pi / .45))
        for j in range(len(p)):
            a = unit(a - d[j] * (a @ d[j])); b = np.cross(d[j], a); L += np.linalg.norm(p[j] - p[j - 1]) if j else 0; t = np.linspace(0, 2 * pi, n + 1); w = rr[j] * (1 + (.10 * np.sin(t * 3 + j) + .06 * np.sin(t * 5)) * (lv == 0)); w[-1] = w[0]
            s.V.append(p[j] + a * (np.cos(t) * w)[:, None] + b * (np.sin(t) * w)[:, None]); s.U.append(np.c_[t / (2 * pi) * k, np.full(n + 1, L / .9)]); s.N.append(a * np.cos(t)[:, None] + b * np.sin(t)[:, None])
            if j: s.F += [(s.n + (j - 1) * (n + 1) + i, s.n + (j - 1) * (n + 1) + i + 1, s.n + j * (n + 1) + i + 1, s.n + j * (n + 1) + i) for i in range(n)]
        s.lv += [lv] * (len(p) * (n + 1)); s.n += len(p) * (n + 1)
    def path(s, p, d, L, seg, wob, trop):
        P = [np.array(p, float)]; D = [unit(np.array(d, float))]
        for i in range(seg): d = unit(D[-1] + np.array([s.r.gauss(0, wob), s.r.gauss(0, wob), s.r.gauss(0, wob * .6) + trop])); D.append(d); P.append(P[-1] + d * L / seg)
        return P, D
    def grow(s, sp, p, d, L, r, lv=0):
        q = sp[lv]; P, D = s.path(p, d, L, q["seg"], q["wob"], q.get("trop", 0)); m = len(P); rr = [max(.0035, r * (1 - (i / (m - 1)) * q["taper"])) for i in range(m)]
        if lv == 0 and not q.get("stem"): rr[0] *= 1.55; rr[1] *= 1.05
        s.tube(P, rr, q["n"], lv); at = lambda t: (lambda x: (P[int(x)] * (1 - x % 1) + P[min(m - 1, int(x) + 1)] * (x % 1), D[min(m - 1, int(x) + 1)], rr[int(x)]))(t * (m - 1) * .999)
        if "kids" in q:
            for j in range(q["kids"]):
                t = q["from"] + (1 - q["from"]) * (j + s.r.random() * .8) / q["kids"]; c, dd, cr = at(t); ax = ortho(dd); ax = turn(ax, dd, j * (2.4 if "whorl" not in q else 2 * pi / q["whorl"]) + s.r.gauss(0, .3)); nd = turn(dd, ax, s.r.uniform(*q["ang"])); shp = q["shape"](t); s.grow(sp, c, nd, L * q["len"] * shp * s.r.uniform(.75, 1.2), max(.004, cr * s.r.uniform(.42, .62)), lv + 1)
        if "cards" in q:
            nc = max(1, int(L * q["cards"] + s.r.random()))
            for j in range(nc): t = q.get("cfrom", .1) + (1 - q.get("cfrom", .1)) * (j + 1 - s.r.random() * .6) / nc; c, dd, _ = at(min(t, 1)); ax = turn(ortho(dd), dd, j * 2.4 + s.r.gauss(0, .5)); s.card.append((c, unit(turn(dd, ax, s.r.uniform(.25, 1.05) if j < nc - 1 else .1) + np.array([0, 0, q.get("lift", 0)]))))
            c, dd, _ = at(.55); s.big.append((c, dd))
def finish(name, pl, kind, size, big, bare=.15, lean=.45, flat=.6, under=1., mix=None, thin=1.):
    """the full plant, and a cheap one (name + '~') of a few whole boughs for the distance and for shadows"""
    r = pl.r; V = np.concatenate(pl.V); U = np.concatenate(pl.U); NR = np.concatenate(pl.N); lv = np.array(pl.lv); at = np.array([c for c, _ in pl.card]); c0 = (at.min(0) + at.max(0)) / 2; rad = (at.max(0) - at.min(0)) / 2 + .3; top = at[:, 2].max(); low = at[:, 2].min()
    def sky(p):      # leaves overhead and around take the light: summed over every twig near enough to matter
        out = np.zeros(len(p))
        for i in range(0, len(p), 400): d = at[None] - p[i:i + 400, None]; q = (d * d).sum(-1) + .12; w = np.clip(d[..., 2] / np.sqrt(q) * .65 + .45, 0, 1); out[i:i + 400] = (w * size * size * .40 / q).sum(1)
        return .10 + .90 * np.exp(-out * .165 * thin)
    def cards(L, atlas, wide, rows, share=1.):
        vs, fs, uv, nr, col = [], [], [], [], []; n = 0; o = sky(np.array([c + d * wide * .5 for c, d in L]))
        for i, (c, d) in enumerate(L):
            q = np.linalg.norm((c - c0) / rad); up = (c[2] - low) / (top - low + 1e-6); k = kind
            if r.random() < bare * (.35 + 1.3 * up * q): k = "twig"
            elif mix and r.random() < mix[1]: k = mix[0]
            g = atlas[k][min(int(r.random() ** 1.0 * len(atlas[k])), len(atlas[k]) - 1)]; u0, v0 = (g % 4) / 4, (g // 4) / 4; w = wide * r.uniform(.78, 1.18); d = unit(d + np.array([0, 0, -.12])); a = ortho(d); a = turn(a, d, r.gauss(0, 1.) * (1 - flat) + r.choice((0, 0, 1.4)) * (1 - flat) + r.gauss(0, .5)); f = np.cross(a, d); f = -f if f[2] < 0 else f; sg = r.choice((-1, 1))
            P = []
            for j in range(rows + 1):
                t = j / rows
                for e in (-.5, 0, .5): P.append(c + a * e * w * sg + d * w * (t - .04) + f * w * ((.13 if e == 0 else 0) - .10 * t * t) + np.array([0, 0, -.16 * w * t * t])); uv.append((u0 + (.003 + (e + .5) * .994) / 4, v0 + (.002 + t * .996) / 4))
            P = np.array(P); out = unit((P - c0) / rad ** .7); nr.append(unit(out * (1 - lean) + f * lean * .6 + np.array([0, 0, .30]))); vs.append(P); m = o[i] * (.85 + .3 * r.random()); sw = min(1., .25 + .75 * q); rn = r.random(); col.append(np.c_[np.full(len(P), min(1, m)), np.full(len(P), rn), np.repeat([sw * (.4 + .6 * j / rows) for j in range(rows + 1)], 3)])
            fs += [(n + j * 3 + e, n + j * 3 + e + 1, n + j * 3 + e + 4, n + j * 3 + e + 3) for j in range(rows) for e in (0, 1)]; n += len(P)
        return np.concatenate(vs), fs, np.array(uv), np.concatenate(nr), np.concatenate(col)
    bc = np.c_[sky(V) * np.clip(.45 + V[:, 2] / .5, .45, 1), np.full(len(V), {"beech": .9, "pine": .5}.get(kind, .1)), np.clip((lv - .5) * .18, 0, 1)]; obj(name, [("bark_out", V, pl.F, U, NR, bc), ("leaf_near", *cards(pl.card, CELL, size, 2))])
    keep = (lv < 2) if (lv >= 1).any() and not pl.__dict__.get("shrub") else lv < 1; F = [q for q in pl.F if keep[q[0]]]; F = [q for q in F if True]; ix = np.unique(np.array(F).ravel()); re = np.full(len(V), -1); re[ix] = np.arange(len(ix)); B = pl.big if len(pl.big) <= big else [pl.big[int(i * len(pl.big) / big)] for i in range(big)]
    obj(name + "~", [("bark_out", V[ix], [tuple(re[list(q)]) for q in F], U[ix], NR[ix], bc[ix]), ("leaf_far", *cards([(c - d * .45, d) for c, d in B], CLUMP, FARW[kind], 1))])
FARW = {"maple": 2.0, "beech": 1.9, "pine": 1.8, "lilac": 1.25, "privet": 1.1, "sweet": 1.3}
one = lambda t: 1.
def crown(t): return .55 + .9 * math.sin(pi * min(1, .18 + .74 * t)) - .35 * t
def yard():
    for i, (seed, h, r0) in enumerate(((3, 13.5, .27), (18, 11.0, .20), (40, 15., .33))):      # sugar maple: forks low, limbs sweep up into an egg
        p = Plant(seed); p.grow([dict(seg=9, wob=.07, taper=.72, n=11, kids=13, ang=(.60, 1.0), len=.46, shape=crown, trop=.05, **{"from": .20}), dict(seg=6, wob=.13, taper=.8, n=8, kids=8, ang=(.5, .95), len=.44, shape=lambda t: 1.25 - .6 * t, trop=.10, cards=2.0, cfrom=.45, **{"from": .22}), dict(seg=4, wob=.17, taper=.8, n=3, cards=[7.0, 6.2, 5.6][i], trop=.03, cfrom=.12)], (0, 0, -.25), (p.r.gauss(0, .04), p.r.gauss(0, .04), 1), h * .84, r0); finish(f"maple_{i}", p, "maple", .52, 70, [.40, .52, .46][i])
    for i, (seed, h, r0) in enumerate(((7, 13., .26), (21, 10., .18), (33, 15.5, .33))):      # beech: long level branches in storeys, holds its copper leaves
        p = Plant(seed); p.grow([dict(seg=9, wob=.045, taper=.85, n=11, kids=17, ang=(1.0, 1.35), len=.40, shape=lambda t: 1.25 - .95 * t, **{"from": .16}), dict(seg=6, wob=.10, taper=.82, n=8, kids=9, ang=(.55, .9), len=.36, shape=lambda t: 1.3 - .7 * t, trop=.015, cards=2.5, cfrom=.4, **{"from": .15}), dict(seg=3, wob=.12, taper=.8, n=3, cards=7.5, trop=-.01)], (0, 0, -.25), (p.r.gauss(0, .03), p.r.gauss(0, .03), 1), h * .9, r0); finish(f"beech_{i}", p, "beech", .47, 76, [.24, .34, .40][i], flat=.85)
    for i, (seed, h, r0) in enumerate(((5, 17., .30), (9, 14., .24))):      # white pine: whorls of level arms, tips turned up, bare snags below
        p = Plant(seed); p.grow([dict(seg=10, wob=.018, taper=.88, n=10, kids=46, whorl=5, ang=(1.25, 1.6), len=.235, shape=lambda t: (1.35 - 1.05 * t) * (1 if t > .30 else .55), **{"from": .20}), dict(seg=5, wob=.08, taper=.8, n=6, kids=7, ang=(.5, .85), len=.36, shape=lambda t: 1.25 - .5 * t, trop=.05, cards=2.2, cfrom=.55, **{"from": .3}), dict(seg=3, wob=.08, taper=.7, n=3, cards=5.6, trop=.09, lift=.35, cfrom=.2)], (0, 0, -.25), (p.r.gauss(0, .015), p.r.gauss(0, .015), 1), h, r0); finish(f"pine_{i}", p, "pine", .46, 96, .06, flat=.7, thin=1.1)
    p = Plant(55); p.grow([dict(seg=8, wob=.09, taper=.7, n=10, kids=10, ang=(.6, 1.1), len=.42, shape=crown, trop=.03, **{"from": .25}), dict(seg=6, wob=.17, taper=.85, n=8, kids=7, ang=(.5, 1.), len=.45, shape=one, trop=.04, cards=.8, **{"from": .2}), dict(seg=4, wob=.2, taper=.8, n=3, cards=2.8)], (0, 0, -.25), (.05, .03, 1), 9.5, .27); finish("snag_0", p, "sweet", .55, 40, .86)
    for i, (seed, h, k) in enumerate(((61, 3.6, "maple"), (62, 3.0, "beech"), (63, 4.4, "beech"))):
        p = Plant(seed); p.grow([dict(seg=7, wob=.06, taper=.85, n=6, kids=13, ang=(.65, 1.15), len=.36, shape=lambda t: 1.3 - .8 * t, **{"from": .22}), dict(seg=4, wob=.13, taper=.8, n=3, cards=6.0, trop=.04, cfrom=.15)], (0, 0, -.1), (.06, -.04, 1), h, .014 + h * .005); p.shrub = True; finish(f"sapling_{i}", p, k, .40, 13, .22)
    def shrub(name, seed, kind, stems, h, spread, r0, cards, size, bare, sub, big, mix=None, lo=.35, thin=1., arch=0.):
        p = Plant(seed); p.shrub = True
        for j in range(stems): a = j * 2.4; q = .42 * spread * math.sqrt((j + .5) / stems); p.grow([dict(seg=6, wob=.09, taper=.75, n=5, stem=1, kids=sub, ang=(.35, .85), len=.42, shape=lambda t: 1.25 - .55 * t, trop=.02 - arch, cards=cards * .35, cfrom=.6, **{"from": lo}), dict(seg=3, wob=.14, taper=.75, n=3, cards=cards, trop=.03 - arch * 1.6, cfrom=.12)], (math.cos(a) * q, math.sin(a) * q, -.1), (math.cos(a) * spread * .62 * (.35 + .65 * p.r.random()), math.sin(a) * spread * .62 * (.35 + .65 * p.r.random()), 1.), h * p.r.uniform(.72, 1.05), r0 * p.r.uniform(.7, 1.2))
        finish(name, p, kind, size, big, bare, mix=mix, thin=thin, flat=.45)
    shrub("lilac_0", 71, "lilac", 13, 3.5, 1.0, .026, 5.5, .40, .30, 7, 26, lo=.42); shrub("lilac_1", 72, "lilac", 9, 2.7, .9, .021, 5.5, .38, .42, 6, 18, lo=.38)      # suckering clump, bare shins
    shrub("privet_0", 73, "privet", 17, 2.5, .9, .014, 10., .33, .10, 9, 30, lo=.12, thin=1.25); shrub("privet_1", 74, "privet", 12, 1.7, 1.1, .012, 10., .31, .14, 8, 20, lo=.10, thin=1.25)
    shrub("tangle_0", 75, "sweet", 12, 2.3, 1.3, .010, 6., .42, .55, 6, 18, lo=.15, arch=.13); shrub("tangle_1", 76, "beech", 10, 1.6, 1.3, .009, 6., .38, .72, 6, 14, lo=.15, arch=.10)
    # stalks: crossed cards out of the far atlas. fallen: a drift of single curled leaves
    for i, (n, w, k) in enumerate((("rod", .95, 4), ("fern", .80, 4), ("bramble", .95, 3), ("aster", .85, 3))):
        r = random.Random(80 + i); V, F, U, N, C = [], [], [], [], []; m = 0
        for j in range(k):
            a = j * pi / k + r.gauss(0, .2); x = np.array([math.cos(a), math.sin(a), 0]); f = np.array([-x[1], x[0], 0]); o = f * r.gauss(0, .10) + x * r.gauss(0, .06); ww = w * r.uniform(.8, 1.1); sg = r.choice((-1, 1)); ln = r.gauss(0, .16)
            for t in (0, .5, 1):
                for e in (-.5, 0, .5): V.append(o + x * e * ww * sg + np.array([0, 0, t * ww - .03]) + f * (ln * t * t * ww + .06 * (e == 0))); U.append((i / 4 + (.004 + (e + .5) * .992) / 4, (.004 + t * .992) / 4)); N.append(unit(f * .35 + x * e + np.array([0, 0, 1.]))); C.append((.35 + .65 * t, r.random() if e == -.5 and t == 0 else C[-1][1], t))
            F += [(m + q * 3 + e, m + q * 3 + e + 1, m + q * 3 + e + 4, m + q * 3 + e + 3) for q in (0, 1) for e in (0, 1)]; m += 9
        obj(n, [("leaf_far", np.array(V), F, np.array(U), np.array(N), np.array(C))])
    for i in range(3):
        r = random.Random(90 + i); V, F, U, N, C = [], [], [], [], []; m = 0
        for j in range(18):
            a, q = r.uniform(0, 2 * pi), .5 * math.sqrt(r.random()); c = np.array([math.cos(a) * q, math.sin(a) * q, .006 + .016 * r.random()]); g = r.randrange(16); u0, v0 = (g % 8) / 8, .25 + (g // 8) / 8; w = r.uniform(.055, .105); y = r.uniform(0, 2 * pi); x = np.array([math.cos(y), math.sin(y), r.gauss(0, .22)]); d = np.array([-math.sin(y), math.cos(y), r.gauss(0, .22)]); cu = r.uniform(.0, .28); rn = r.random()
            for t in (-.5, 0, .5):
                for e in (-.5, 0, .5): V.append(np.maximum(c + x * e * w + d * t * w + np.array([0, 0, cu * w * (abs(e) * 1.2 + t * t * 2.2)]), (-9, -9, .003))); U.append((u0 + (.004 + (e + .5) * .992) / 8, v0 + (.004 + (t + .5) * .992) / 8)); N.append(unit(np.array([x[2] * -1, d[2] * -1, 1.]))); C.append((.95, rn, 0))
            F += [(m + q_ * 3 + e, m + q_ * 3 + e + 1, m + q_ * 3 + e + 4, m + q_ * 3 + e + 3) for q_ in (0, 1) for e in (0, 1)]; m += 9
        obj(f"fallen_{i}", [("leaf_far", np.array(V), F, np.array(U), np.array(N), np.array(C))])
    # one spray lying against a wall (+Y up it, +Z out): Virginia creeper, and bittersweet beside it
    for n, g in (("creeper", 14), ("creep_sweet", 7)):
        V, U, N, C = [], [], [], []; r = random.Random(5)
        for t in (0, .5, 1):
            for e in (-.5, 0, .5): V.append((e * .5, -(.02 + .055 * (e == 0) + .03 * t), (t - .45) * .5)); U.append(((g % 4) / 4 + (.004 + (e + .5) * .992) / 4, (g // 4) / 4 + (.004 + t * .992) / 4)); N.append(unit(np.array([e * .9, -1., .45]))); C.append((.55 + .4 * t, .5, .15 * t))
        obj(n, [("leaf_near", np.array(V), [(q * 3 + e, q * 3 + e + 1, q * 3 + e + 4, q * 3 + e + 3) for q in (0, 1) for e in (0, 1)], np.array(U), np.array(N), np.array(C))])
    save("yard.glb")
# ---------------------------------------------------------------- porch joinery, 1889: turned posts, a frieze of spindles, fan brackets. x along the porch, z up, -y toward the road
def piece(name, parts):
    """parts: [(material, verts, faces, uv per corner)]; edges sharper than 35 degrees stay crisp"""
    V, F, UV, M, n = [], [], [], [], 0; me = bpy.data.meshes.new(name); ms = list(dict.fromkeys(m for m, *_ in parts))
    for m, v, f, uv in parts: V += [tuple(q) for q in v]; F += [tuple(i + n for i in q) for q in f]; UV += [c for q in uv for c in q]; M += [ms.index(m)] * len(f); n += len(v)
    me.from_pydata(V, [], F); [me.materials.append(mat(m)) for m in ms]; me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.array(UV, "f4").ravel()); me.polygons.foreach_set("material_index", M); me.polygons.foreach_set("use_smooth", [True] * len(F)); me.update(); me.set_sharp_from_angle(angle=math.radians(35)); o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o)
    print(f"  {name:12s} {sum(len(q) - 2 for q in F):6d} tris", flush=True)
def turned(m, prof, n=16, at=(0, 0, 0), off=0.):
    """prof: (height, half width, 1 = square .. 0 = round), bottom to top"""
    V, F, U = [], [], []; k = len(prof)
    for z, r, sq in prof:
        for i in range(n): a = 2 * pi * i / n; c, s_ = math.cos(a), math.sin(a); q = r * (sq / max(abs(c), abs(s_)) + 1 - sq); V.append((at[0] + c * q, at[1] + s_ * q, at[2] + z))
    d = np.r_[0, np.cumsum([math.hypot(prof[j + 1][0] - prof[j][0], prof[j + 1][1] - prof[j][1]) for j in range(k - 1)])]; R = max(q[1] for q in prof) * 2 * pi
    for j in range(k - 1):
        for i in range(n): F.append((j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i)); U.append([(d[j] + off, i / n * R), (d[j] + off, (i + 1) / n * R), (d[j + 1] + off, (i + 1) / n * R), (d[j + 1] + off, i / n * R)])
    for j, o in ((0, -1), (k - 1, 1)): F.append(tuple(range(j * n, j * n + n))[::o]); U.append([(V[q][0] + off, V[q][1]) for q in F[-1]])
    return m, V, F, U
def slab(m, a, z, w, t, off=0.):
    """a board from a to z in the x-z plane, w deep in that plane, t thick"""
    a, z = np.array(a, float), np.array(z, float); d = unit(z - a); s_ = np.array([-d[2], 0, d[0]]); y = np.array([0, 1., 0]); L = np.linalg.norm(z - a); V = [tuple(p + s_ * e * w / 2 + y * g * t / 2) for p in (a, z) for e, g in ((-1, -1), (1, -1), (1, 1), (-1, 1))]; F = [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
    U = [[(off, 0), (off + w, 0), (off + w, t), (off, t)]] * 2 + [[(off, q * .1), (off + L, q * .1), (off + L, q * .1 + x), (off, q * .1 + x)] for q, x in ((0, w), (1, t), (2, w), (3, t))]; return m, V, F, U
def house():
    H = 2.86; post = [(0, .088, 1), (.09, .088, 1), (.105, .075, 1), (.86, .075, 1), (.875, .088, 1), (.93, .088, 1), (.96, .072, 1), (.985, .060, 0), (1.01, .070, 0), (1.035, .070, 0), (1.05, .048, 0), (1.08, .043, 0), (1.18, .058, 0), (1.34, .066, 0), (1.52, .061, 0), (1.74, .049, 0), (1.86, .043, 0), (1.875, .058, 0), (1.905, .062, 0), (1.93, .047, 0), (1.96, .045, 0), (1.99, .062, .2), (2.01, .070, 1), (H - .06, .070, 1), (H - .045, .088, 1), (H, .088, 1)]
    piece("post_out", [turned("paint_ext", post)]); W = 1.44; sp = lambda h: [(0, .010, 0), (h * .12, .010, 0), (h * .20, .016, 0), (h * .27, .010, 0), (h * .42, .013, 0), (h * .50, .021, 0), (h * .58, .013, 0), (h * .73, .010, 0), (h * .80, .016, 0), (h * .88, .010, 0), (h, .010, 0)]; n = 19
    piece("frieze_out", [slab("paint_ext", (-W / 2, 0, .02), (W / 2, 0, .02), .038, .048), slab("paint_ext", (-W / 2, 0, .30), (W / 2, 0, .30), .034, .042, .7), slab("paint_ext", (-W / 2, 0, .335), (W / 2, 0, .335), .03, .07, .3)] + [turned("paint_cream", sp(.246), 8, (-W / 2 + (i + .5) * W / n, 0, .038), i * .37) for i in range(n)])
    # a quarter fan: the arc springs from the post, spindles run from the corner out to it
    c = np.array([.42, 0, -.42]); arc = [c + .385 * np.array([math.cos(a), 0, math.sin(a)]) for a in np.linspace(pi, pi / 2, 9)]; B = [slab("paint_ext", arc[i], arc[i + 1] + unit(arc[i + 1] - arc[i]) * .004, .036, .034, i * .3) for i in range(8)] + [slab("paint_ext", (.013, 0, 0), (.013, 0, -.45), .026, .040), slab("paint_ext", (0, 0, -.012), (.45, 0, -.012), .026, .040, .5)]
    for a in (.62, 1., 1.38): d = np.array([math.sin(a), 0, -math.cos(a)]); e = d * (.42 * math.sqrt(2) - .385 - .01 + .105 * abs(a - pi / 4) ** 1.5); B.append(slab("paint_cream", d * .02, e, .018, .018, a))
    B.append(turned("paint_ext", [(-.05, .004, 0), (-.04, .018, 0), (-.02, .024, 0), (0, .016, 0), (.02, .02, 0)], 10, (.013, 0, -.45))); piece("bracket_out", B)
    h = .74; piece("baluster_out", [turned("paint_cream", [(0, .019, 1), (.10, .019, 1), (.115, .013, 0), (.14, .020, 0), (.16, .013, 0), (.27, .021, 0), (.37, .017, 0), (.53, .011, 0), (.56, .019, 0), (.585, .012, 0), (.60, .019, 1), (h, .019, 1)], 8)])
    piece("newel_ball", [turned("paint_ext", [(0, .030, 0), (.010, .034, 0), (.018, .022, 0), (.030, .024, 0), (.045, .043, 0), (.066, .056, 0), (.088, .056, 0), (.108, .043, 0), (.122, .022, 0), (.128, .004, 0)], 16)])
    save("out.glb")
if "yard" in WHICH: yard()
if "house" in WHICH: house()
