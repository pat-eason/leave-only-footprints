"""Cloth that was cut, hung, dropped and slept in: curtains, dust sheets, bedding, clothes, rags, a rug -> game/assets/kit/cloth2.glb
blender -b --factory-startup --python tools/blender/build_cloth2.py -- <out.glb> [piece,piece | tex:set,set]
Every piece is a flat pattern in metres, let fall by the cloth solver, then thinned: the fine folds stay in its normals, hollows and dye go in its
vertex colours, weave, seams and stains are painted flat in the pattern (so they follow the folds). Finished pieces and pictures wait in $CLOTH_CACHE."""
import bpy, bmesh, sys, math, random, os, json, struct, time, pathlib, hashlib
import numpy as np
from mathutils import Vector as V, Matrix, noise, geometry
from mathutils.bvhtree import BVHTree
A = sys.argv[sys.argv.index("--") + 1:]; OUT = A[0]; ONLY = [a for a in (A[1].split(",") if len(A) > 1 else [])]; CACHE = os.environ.get("CLOTH_CACHE", "/tmp/cloth_cache"); os.makedirs(CACHE, exist_ok=True)
ROOT = pathlib.Path(__file__).resolve().parents[2]; bpy.ops.wm.read_factory_settings(use_empty=True); SC = bpy.context.scene; F32 = np.float32; pi = math.pi
PIECES = {}; TEX = {}
def piece(*names):
    def d(f):
        for n in names: PIECES[n] = f
        return f
    return d
def nz(x, y=0., z=0.): return noise.noise(V((x, y, z)))
# ---- meshes ----------------------------------------------------------------------------------------------------------------------
def link(o): bpy.context.collection.objects.link(o); return o
def mesh(name, P, F, uv=None, mi=None):      # uv: one per point, or one per corner
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(map(float, p)) for p in P], [], [tuple(int(i) for i in f) for f in F]); u = me.uv_layers.new(name="UVMap")
    if uv is not None:
        uv = np.asarray(uv, F32)
        if len(uv) != len(me.loops) or len(uv) == len(P) and len(uv) != len(me.loops): k = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", k); uv = uv[k]
        u.data.foreach_set("uv", uv.ravel())
    if mi is not None: me.polygons.foreach_set("material_index", np.asarray(mi, np.int32))
    me.shade_smooth(); return link(bpy.data.objects.new(name, me))
def pts(o): a = np.empty(len(o.data.vertices) * 3, F32); o.data.vertices.foreach_get("co", a); return a.reshape(-1, 3)
def put(o, P): o.data.vertices.foreach_set("co", np.asarray(P, F32).ravel()); o.data.update()
def nors(o): a = np.empty(len(o.data.vertices) * 3, F32); o.data.vertex_normals.foreach_get("vector", a); return a.reshape(-1, 3)
def attr(o, name, val=None, dim=4):
    me = o.data; a = me.attributes.get(name) or me.attributes.new(name, "FLOAT_COLOR", "POINT")
    if val is None: b = np.empty(len(me.vertices) * 4, F32); a.data.foreach_get("color", b); return b.reshape(-1, 4)
    v = np.ones((len(me.vertices), 4), F32); val = np.asarray(val, F32); v[:, :val.shape[1]] = val; a.data.foreach_set("color", v.ravel()); return v
def gone(*l):
    for o in l:
        for q in (o if isinstance(o, (list, tuple)) else [o]): bpy.data.objects.remove(q, do_unlink=True)
def ap(o):
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o
    for m in list(o.modifiers): bpy.ops.object.modifier_apply(modifier=m.name)
def join(obs):
    bpy.ops.object.select_all(action='DESELECT')
    for o in obs: o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    if len(obs) > 1: bpy.ops.object.join()
    return obs[0]
def solid(o, th=.004, fric=25.): o.modifiers.new("col", "COLLISION"); o.collision.thickness_outer = th; o.collision.thickness_inner = .02; o.collision.cloth_friction = fric; return o
def cube(a, b, cut=0):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts: v.co = V([(v.co[i] + .5) * (b[i] - a[i]) + a[i] for i in range(3)])
    if cut: bmesh.ops.bevel(bm, geom=bm.edges[:], offset=cut, segments=3, affect='EDGES')
    me = bpy.data.meshes.new("cube"); bm.to_mesh(me); bm.free(); return link(bpy.data.objects.new("cube", me))
def floor(): return solid(cube((-4, -4, -.3), (4, 4, 0)), .003, 60)
def model(n, tris=6000, th=.006):      # a scanned piece of furniture to throw things over
    b = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=str(ROOT / f"game/assets/models/{n}/{n}.gltf")); new = [o for o in bpy.data.objects if o not in b]; ms = [o for o in new if o.type == "MESH"]; r = []
    for o in ms: M = o.matrix_world.copy(); o.parent = None; o.matrix_world = Matrix(); o.data.transform(M); k = len(o.data.loop_triangles) or len(o.data.polygons); d = o.modifiers.new("d", "DECIMATE"); d.ratio = min(1., tris / max(k, 1)); ap(o); r.append(solid(o, th))
    gone([o for o in new if o not in ms]); return r
# ---- the solver ------------------------------------------------------------------------------------------------------------------
STUFF = {      # per point: weight, stretch, shear, bend, damping of the air
    "cotton": (.12, 22, 6, .10, 1.2), "sheer": (.08, 18, 4, .03, 1.6), "linen": (.16, 24, 7, .22, 1.4), "velvet": (.30, 26, 9, .9, 1.4), "wool": (.30, 24, 9, 1.3, 1.4), "melton": (.34, 30, 12, 3.2, 1.5), "quilt": (.40, 26, 10, 5.0, 1.6), "knit": (.22, 14, 4, .35, 1.4), "blanket": (.36, 24, 9, 3.0, 1.5), "rag": (.12, 20, 6, .14, 1.0), "pillow": (.30, 24, 9, .5, 2.0), "towel": (.20, 24, 7, .30, 7.0), "fallen": (.18, 24, 7, .5, 6.0), "woollen": (.36, 24, 9, 2.0, 6.0)}
def settle(o, frames, stuff, pins=None, selfc=True, gap=.0045, wind=None, moved=None, still=None, quality=6, press=None, shrink=0.):
    """let it fall. pins: held points; moved: where the held points end up (reached at frame still); wind: (strength, size, frames)"""
    me = o.data; w, st, sh, be, ai = STUFF[stuff]; fo = None; h = hashlib.md5(repr((frames, STUFF[stuff], None if pins is None else [int(i) for i in pins], selfc, gap, wind, still, quality, press, shrink)).encode()); [h.update(np.round(a, 4).tobytes()) for a in [pts(o)] + ([np.asarray(moved, F32)] if moved is not None else []) + [pts(q) for q in SC.objects if any(k.type == "COLLISION" for k in q.modifiers)]]; z = f"{CACHE}/{o.name}_{h.hexdigest()[:10]}.npy"      # a fall already computed is not computed twice
    if os.path.exists(z): put(o, np.load(z)); o.data.shade_smooth(); return o
    if moved is not None:
        o.shape_key_add(name="Basis"); k = o.shape_key_add(name="to"); k.data.foreach_set("co", np.asarray(moved, F32).ravel()); k.value = 0; k.keyframe_insert("value", frame=2); k.value = 1; k.keyframe_insert("value", frame=still)
    m = o.modifiers.new("c", "CLOTH"); s = m.settings; c = m.collision_settings; s.quality = quality; s.mass = w; s.tension_stiffness = st; s.compression_stiffness = st * .8; s.shear_stiffness = sh; s.bending_stiffness = be; s.air_damping = ai; s.tension_damping = 9; s.compression_damping = 9; s.shear_damping = 5; s.bending_damping = .6; s.shrink_min = shrink
    c.collision_quality = 4; c.distance_min = .003; c.use_self_collision = selfc; c.self_distance_min = gap; c.self_friction = 8
    if pins is not None: g = o.vertex_groups.new(name="pin"); g.add([int(i) for i in pins], 1., "REPLACE"); s.vertex_group_mass = "pin"
    if press: s.use_pressure = True; s.uniform_pressure_force = press
    if wind:
        fo = link(bpy.data.objects.new("wind", None)); bpy.context.view_layer.objects.active = fo; bpy.ops.object.select_all(action='DESELECT'); fo.select_set(True); bpy.ops.object.forcefield_toggle() if fo.field is None or fo.field.type == 'NONE' else None; f = fo.field; f.type = 'TURBULENCE'; f.strength = wind[0]; f.size = wind[1]; f.keyframe_insert("strength", frame=max(1, wind[2] - 10)); f.strength = 0; f.keyframe_insert("strength", frame=wind[2])
    SC.frame_end = frames + 2; m.point_cache.frame_start = 1; m.point_cache.frame_end = frames; t = time.time()
    for f in range(1, frames + 1): SC.frame_set(f)
    out = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); n = o.name; r = link(bpy.data.objects.new(n, out)); gone(o); o = r; o.name = n; gone(fo) if fo else None; SC.frame_set(1); np.save(z, pts(o)); o.data.shade_smooth(); print("  settled %s %d points %d frames %.0fs" % (n, len(o.data.vertices), frames, time.time() - t), flush=True); return o
# ---- thinning, hollows, edges ----------------------------------------------------------------------------------------------------
def rays(n=26):
    r = []
    for i in range(n): z = 1 - (i + .5) / n * .96; a = i * 2.39996; q = math.sqrt(1 - z * z); r.append(V((q * math.cos(a), q * math.sin(a), z)))
    return r
RAYS = rays()
def tree(obs):
    P = []; F = []
    for o in obs: b = len(P); P += [o.matrix_world @ v.co for v in o.data.vertices]; F += [tuple(b + i for i in p.vertices) for p in o.data.polygons]
    return BVHTree.FromPolygons(P, F)
def hollow(P, N, T, reach=.22, both=True, floor=None):      # how much sky a point sees, from its better side
    o = np.empty(len(P), F32)
    for i, (p, n) in enumerate(zip(P, N)):
        p = V(p); n = V(n); n = n if n.length > .1 else V((0, 0, 1)); best = 0.
        for s in ((1, -1) if both else (1,)):
            q = (n * s).to_track_quat('Z', 'Y'); p0 = p + n * s * .0025; h = 0.
            for d in RAYS:
                w = q @ d
                if floor is not None and w.z < 0 and (p0.z - floor) / -w.z < reach: continue
                a = T.ray_cast(p0, w, reach); h += 1. if a[0] is None else (a[3] / reach) ** 2 * .6
            best = max(best, h / len(RAYS))
        o[i] = best
    return o
def buried(o, T, floor=None, keep=1):      # inner layers nobody will ever see
    bm = bmesh.new(); bm.from_mesh(o.data); dead = []
    for f in bm.faces:
        c = f.calc_center_median(); n = f.normal; hit = 0
        if n.length < .5: continue
        for s in (1, -1):
            q = (n * s).to_track_quat('Z', 'Y')
            for d in RAYS[::2]:
                w = q @ d
                if floor is not None and w.z < .02: continue
                if T.ray_cast(c + n * s * .002, w, .6)[0] is None: hit += 1
        if hit < keep: dead.append(f)
    ds = set(dead); dead = [f for f in dead if all(g in ds for v in f.verts for g in v.link_faces)]      # the row next to what shows stays, so nothing gapes
    n0 = len(bm.faces); bmesh.ops.delete(bm, geom=dead, context='FACES'); bm.to_mesh(o.data); bm.free(); print("  buried %d of %d" % (len(dead), n0))
def tris(o): o.data.calc_loop_triangles(); return len(o.data.loop_triangles)
def thin(o, n):      # fewer triangles; what the fine cloth looked like stays in the normals
    attr(o, "nrm", np.concatenate([nors(o) * .5 + .5, np.ones((len(o.data.vertices), 1), F32)], 1)); t = tris(o)
    if t > n: d = o.modifiers.new("d", "DECIMATE"); d.ratio = n / t; d.use_collapse_triangulate = True; ap(o)
    return o
def soften(o, k=2, f=.5):      # takes the hard kinks out of the settled cloth; an open edge is evened out along itself only
    P = pts(o); m = len(P); bm = bmesh.new(); bm.from_mesh(o.data); I = []; B = []
    for e in bm.edges: (B if len(e.link_faces) == 1 else I).append([v.index for v in e.verts])
    lim = 2 if any(len(f.verts) == 4 for f in bm.faces) else 3; few = np.array([len(v.link_edges) <= lim for v in bm.verts]); bm.free(); E = np.array(I, int).reshape(-1, 2); B = np.array(B, int).reshape(-1, 2); rim = np.zeros(m, bool); rim[B.ravel()] = True; E = np.concatenate([E, B])
    def mean(E, P): S = np.zeros((m, 3)); c = np.zeros(m); [(np.add.at(S, E[:, a], P[E[:, 1 - a]]), np.add.at(c, E[:, a], 1)) for a in (0, 1)]; return np.where((c > 0)[:, None], S / np.maximum(c, 1)[:, None], P), c
    q, c = mean(B, P); corner = rim & few & (np.linalg.norm(q - P, axis=1) > .0056)
    for _ in range(k): q, _c = mean(E, P); r, _c = mean(B, P); P = np.where(corner[:, None], P, P * (1 - f) + np.where(rim[:, None], r, q) * f)
    put(o, P); return o
def edges(o):      # open edges as chains of points, each with the way outward along the cloth
    bm = bmesh.new(); bm.from_mesh(o.data); bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table(); nx = {}
    for e in bm.edges:
        if len(e.link_faces) == 1: l = e.link_loops[0]; nx.setdefault(l.vert.index, []).append((l.link_loop_next.vert.index, l.face.index))
    L = []; out = {}
    for a, q in nx.items():
        for b, f in q: d = (bm.verts[b].co - bm.verts[a].co).normalized(); n = bm.faces[f].normal if bm.faces[f].normal.length > .1 else V((0, 0, 1)); w = d.cross(n); out[a] = out.get(a, V((0, 0, 0))) + w; out[b] = out.get(b, V((0, 0, 0))) + w
    while nx:
        a = next(iter(nx)); c = [a]
        while a in nx:
            b = nx[a].pop()[0]
            if not nx[a]: del nx[a]
            c.append(b); a = b
            if a == c[0]: break
        L.append(c)
    bm.free(); return L, {k: (v.normalized() if v.length > 1e-6 else V((0, 0, 1))) for k, v in out.items()}
def extra(name, P, F, uv, col, mat, nrm=None):      # small added part with its own dye
    if nrm is not None:      # every face wound to agree with the light it was given
        Q = np.asarray([tuple(p) for p in P], float); R = np.asarray([tuple(n) for n in nrm], float); by = len(uv) != len(P); F2 = []; uv2 = []; k = 0
        for f in F:
            f = tuple(f); g = np.cross(Q[f[1]] - Q[f[0]], Q[f[-1]] - Q[f[0]]); t = R[list(f)].sum(0); bad = g.dot(t) < 0; u = list(uv[k:k + len(f)]) if by else []; k += len(f); F2.append(f[::-1] if bad else f); uv2 += u[::-1] if bad else u
        F = F2; uv = uv2 if by else uv
    o = mesh(name, P, F, uv); attr(o, "Color", np.tile(np.asarray(col, F32), (len(P), 1)) if np.ndim(col) == 1 else col); o.data.materials.clear(); o.data.materials.append(bpy.data.materials.get(mat) or bpy.data.materials.new(mat)); attr(o, "nrm", (nors(o) if nrm is None else np.asarray(nrm)) * .5 + .5); return o
FR = {"fine": (0., .25), "long": (.25, .5), "rag": (.5, .75), "fringe": (.75, 1.)}      # rows of the thread picture, one metre of it to a quarter of its width... see tex_fray
def fray(o, kind, wide, sel=None, col=None, rng=None, lift=0., per=.30, start=.0):      # threads hanging off a raw edge
    L, out = edges(o); P = pts(o); C = attr(o, "Color"); N = attr(o, "nrm")[:, :3] * 2 - 1; vs = []; fs = []; uv = []; cs = []; ns = []; a, b = FR[kind]; rng = rng or random.Random(3)
    for c in L:
        s = rng.random(); k0 = None
        for i, j in zip(c, c[1:]):
            d = float(np.linalg.norm(P[j] - P[i]))
            if d < 1e-6: continue
            if sel is None or (sel[i] > .5 and sel[j] > .5):
                k = len(vs); w = [wide * (.75 + .5 * rng.random()) for _ in (0, 1)]
                for q, t, wd in ((i, s, w[0]), (j, s + d / per, w[1])): e = np.array(out[q]); p = P[q] - e * start; r = p + e * wd + np.array((0, 0, lift)); vs += [p, r]; uv += [(t, b - .004), (t, a + .004)]; cs += [C[q], C[q]]; ns += [N[q], N[q]]
                fs.append((k, k + 1, k + 3, k + 2))
            s += d / per
    return extra("fray", vs, fs, uv, np.array(cs) if col is None else col, "own_cloth_fray", ns) if fs else None
def binding(o, r, mat, uvw, col=None, sel=None, sides=3, flat=1.):      # a rounded edge of real thickness: half a cord laid along the open edge. uvw(length, across 0..1)
    L, out = edges(o); P = pts(o); C = attr(o, "Color"); N = attr(o, "nrm")[:, :3] * 2 - 1; vs = []; fs = []; uv = []; cs = []; ns = []
    for c in L:
        s = 0.
        for i, j in zip(c, c[1:]):
            d = float(np.linalg.norm(P[j] - P[i]))
            if d < 1e-6 or sel is not None and not (sel[i] > .5 and sel[j] > .5): s += d; continue
            k = len(vs)
            for q, t in ((i, s), (j, s + d)):
                e = np.array(out[q]); n = N[q] / max(np.linalg.norm(N[q]), 1e-6); e = e - n * e.dot(n); e /= max(np.linalg.norm(e), 1e-6)
                for h in range(sides + 1): f = pi * h / sides; w = n * math.cos(f) + e * math.sin(f); vs.append(P[q] + (n * math.cos(f) + e * math.sin(f) * flat) * r); ns.append(w); uv.append(uvw(t, h / sides)); cs.append(C[q])
            fs += [(k + h, k + h + 1, k + h + sides + 2, k + h + sides + 1) for h in range(sides)]; s += d
    return extra("bind", vs, fs, uv, np.array(cs) if col is None else col, mat, ns) if fs else None
def done(name, obs, seat=None):      # one mesh: colours, custom normals, ready to export
    obs = [o for o in obs if o]; mats = [o.data.materials[0].name if o.data.materials else "?" for o in obs]; o = join(obs); me = o.data; n = attr(o, "nrm")[:, :3] * 2 - 1; n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-6)
    if seat is not None: P = pts(o); P[:, 2] += seat - P[:, 2].min(); P[:, :2] -= (P[:, :2].min(0) + P[:, :2].max(0)) / 2 if name.startswith(("rag", "clothes", "blanket")) else 0; put(o, P)
    me.shade_smooth(); me.normals_split_custom_set_from_vertices([tuple(map(float, v)) for v in n]); me.attributes.remove(me.attributes["nrm"]); [me.attributes.remove(a) for a in list(me.attributes) if a.name in ("raw", "part", "flat")]; me.color_attributes.active_color_name = "Color"; me.color_attributes.render_color_index = me.color_attributes.active_color_index
    o.name = name + "__"; o.vertex_groups.clear(); P = pts(o); print("PIECE %s tris %d  x %.3f %.3f  y %.3f %.3f  z %.3f %.3f" % ((name, tris(o)) + tuple(f(P[:, i]) for i in range(3) for f in (np.min, np.max))), flush=True); return o
def mat(o, n): o.data.materials.clear(); o.data.materials.append(bpy.data.materials.get(n) or bpy.data.materials.new(n)); return o
def lathe(prof, n, M, uv=(.5, .5)):      # small turned things: (radius, height)
    P = []; F = []
    for r, z in prof: P += [M @ V((r * math.cos(2 * pi * i / n), r * math.sin(2 * pi * i / n), z)) for i in range(n)]
    for k in range(len(prof) - 1): F += [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for i in range(n)]
    return P, F
def tube(L, r, n=8, uvs=(.01, .01), closed=False):      # cord along points -> P, F, uv
    L = [V(p) for p in L]; P = []; F = []; U = []; T = [((L[(i + 1) % len(L)] if closed or i < len(L) - 1 else L[i]) - (L[i - 1] if closed or i else L[i])).normalized() for i in range(len(L))]; u = T[0].orthogonal().normalized(); s = 0.
    for i, p in enumerate(L):
        u = (u - T[i] * u.dot(T[i])).normalized(); v = T[i].cross(u); s += (p - L[i - 1]).length if i else 0; P += [p + (u * math.cos(2 * pi * k / n) + v * math.sin(2 * pi * k / n)) * (r(i / (len(L) - 1)) if callable(r) else r) for k in range(n)]; U += [(s, k / n) for k in range(n)]
    m = len(L); F = [(i * n + k, i * n + (k + 1) % n, ((i + 1) % m) * n + (k + 1) % n, ((i + 1) % m) * n + k) for i in range(m if closed else m - 1) for k in range(n)]; return P, F, U
def cat(*g):      # several (P,F,uv) into one
    P = []; F = []; U = []
    for p, f, u in g: b = len(P); P += list(p); F += [tuple(b + i for i in q) for q in f]; U += list(u)
    return P, F, U
# ==== curtains: origin on the rod's axis, room towards -Y, window towards +Y, jamb at -X ==============================================
def folds(W, span, n, rng, spread=.45):      # a gathered heading: arc length kept, folds of every width and depth -> x(s), y(s), ends of folds
    l = np.array([math.exp(rng.gauss(0, spread)) for _ in range(n)]); l = np.clip(l, .55, 1.9); l *= W / l.sum(); e = np.concatenate([[0], np.cumsum(l)]); amp = np.array([rng.uniform(.72, 1.14) for _ in range(n)]); s = np.linspace(0, W, 1601); j = np.clip(np.searchsorted(e, s, side="right") - 1, 0, n - 1); ph = (s - e[j]) / l[j]; skew = np.array([rng.uniform(.8, 1.25) for _ in range(n)])[j]; ph = ph ** skew
    def curve(k): th = np.clip(k * amp[j], 0, 2.15) * np.sin(2 * pi * ph); d = s[1] - s[0]; return np.concatenate([[0], np.cumsum(np.cos(th)[1:] * d)]), np.concatenate([[0], np.cumsum(np.sin(th)[1:] * d)])
    a, b = .1, 2.4
    for _ in range(40):
        k = (a + b) / 2
        if curve(k)[0][-1] > span: a = k
        else: b = k
    x, y = curve(k); y -= np.interp(s, e, np.interp(e, s, y)); return s, x, y, e
def curtain(name, W, H, span, n, stuff, seed, lost=(), splits=(), torn=None, tie=None, pocket=False, top=.045, frames=95, cell=(.0125, .0165), wind=(2.2, .35, 45), gmat="own_cloth_velvet", budget=4560, uv0=(0, 0, 1, 1), hem=0.):
    rng = random.Random(seed); s, x, y, e = folds(W, span, n, rng); nx = int(W / cell[0]); ny = int(H / cell[1]); us = np.linspace(0, W, nx + 1); X = np.interp(us, s, x); Y = -np.interp(us, s, y); Y = Y - Y.max() - .004; y0 = Y.max() if pocket else 0; X = X - .0
    zz = np.linspace(0, H, ny + 1); P = np.empty((ny + 1, nx + 1, 3), F32); wob = np.array([[nz(u * 5 + seed, v * 1.1, 3.) for u in us] for v in zz])
    P[..., 0] = X[None]; P[..., 1] = Y[None] * (1 + .25 * wob * np.minimum(zz / .3, 1)[:, None]) if not pocket else (Y * .9)[None]; P[..., 2] = -zz[:, None] - (0 if pocket else top)
    if pocket: P[..., 2] += top      # a ruffle stands above the rod
    idx = np.arange((ny + 1) * (nx + 1)).reshape(ny + 1, nx + 1); co = list(P.reshape(-1, 3)); uv = [(u / W, v / H) for v in zz for u in us]; raw = [0.] * len(co); right = {}      # splits: the column to the right of the cut gets points of its own
    for k, (su, z0, z1) in enumerate(splits):
        c = int(round(su / W * nx)); r0, r1 = int(z0 / H * ny), int(round(z1 / H * ny)); r1 = min(r1, ny)
        for r in range(r0, r1 + 1):
            i = idx[r, c]; raw[i] = 1.
            if r == r0 or r == r1 and r1 < ny: continue
            q = len(co); co.append(co[i].copy()); uv.append(uv[i]); raw.append(1.); right[(r, c)] = q
    hole = set()
    if torn:      # the corner that went first: (from s, up to z) with a wandering line
        for r in range(ny):
            for c in range(nx):
                u, v = us[c] / W, zz[r] / H; q = (torn[0] - u) if torn[0] < .5 else (u - torn[0]); d = q / (torn[0] if torn[0] < .5 else 1 - torn[0]) - (1 - v) / torn[1] + .35 * nz(u * 9, v * 14, seed) + .12 * nz(u * 40, v * 30, seed)
                if d > 0: hole.add((r, c))
    F = []
    for r in range(ny):
        for c in range(nx):
            if (r, c) in hole: continue
            a, b, d, g = idx[r, c], idx[r, c + 1], idx[r + 1, c + 1], idx[r + 1, c]; F.append((right.get((r, c), a), b, d, right.get((r + 1, c), g)))
    if hole:
        for r, c in hole:
            for i in (idx[r, c], idx[r, c + 1], idx[r + 1, c + 1], idx[r + 1, c]): raw[i] = 1.
    use = sorted({i for f in F for i in f}); m = {i: k for k, i in enumerate(use)}; co = np.array([co[i] for i in use]); uv = np.array([uv[i] for i in use]); raw = np.array([raw[i] for i in use]); F = [tuple(m[i] for i in f) for f in F]
    o = mesh(name, co, F, uv); hk = []; pins = []; heads = []
    for j in range(n + 1):
        c = int(round(e[j] / W * nx)); c = min(max(c, 1), nx - 1)
        if j in lost: continue
        heads.append(c); pins += [m[idx[r, q]] for r in ((0, 1) if not pocket else (int(top / H * ny), int(top / H * ny) + 1)) for q in (c - 1, c, c + 1)]
    if pocket: r = int(top / H * ny); pins = [m[idx[r, c]] for c in range(nx + 1)] + [m[idx[r + 1, c]] for c in range(nx + 1)]
    moved = None; wall = [solid(cube((-1.2, .078, -4), (2, .5, .5)), .003, 5), solid(cube((-1.2, .012, -.915 * (H + top) - .036), (2, .3, -.915 * (H + top)), .006), .003, 5)]; band = None
    if tie:      # (how far below the heading, where along the rail, width and depth of the bunch): the held row walks to the jamb while the cloth follows
        zt, xt, bw = tie; moved = co.copy(); ac = np.interp(us, s, np.interp(s, e, np.arange(n + 1))); fl = ac % 1; j = np.clip(ac.astype(int), 0, n - 1); dep = (e[1:] - e[:-1])[j] * .47 * (1 - np.abs(2 * fl - 1)); xb = xt + us / W * bw; band = []
        for c in range(nx + 1):
            L = math.hypot(xb[c] - X[c], zt) * 1.012 + .012 * (1 - abs(2 * fl[c] - 1)); r = int(L / H * ny)
            for q in (r, r + 1):
                i = m.get(idx[min(q, ny), c])
                if i is None: continue
                moved[i] = (xb[c], -.010 - dep[c] * .92, -top - zt - (q - r) * H / ny); pins.append(i); band.append(i)
    o = settle(o, frames, stuff, pins, True, .004, wind, moved, 45 if moved is not None else None); gone(wall); P = pts(o); parts = []
    fine = tree([o]); attr(o, "Color", np.stack([raw, raw * 0 + 1, raw * 0, raw * 0 + 1], 1)); thin(o, budget); C = attr(o, "Color"); raw = C[:, 0].copy(); Q = pts(o); N = attr(o, "nrm")[:, :3] * 2 - 1; me = o.data
    ao = hollow(Q, N, fine, .16); lay = np.empty(len(Q), F32); wr = np.empty(len(Q), F32)
    for i, p in enumerate(Q):      # how many more thicknesses stand between this point and the window, and is it the crest of a fold
        h = 0; q = V(p); k = 0
        while k < 6:
            a = fine.ray_cast(q + V((0, .004, 0)), V((0, 1, .10)).normalized(), .3)
            if a[0] is None: break
            h += 1; q = a[0]; k += 1
        lay[i] = .62 ** h
    bmx = nors(o); L0 = np.zeros(len(Q), F32); cnt = np.zeros(len(Q), F32); ed = np.empty(len(me.edges) * 2, np.int32); me.edges.foreach_get("vertices", ed); ed = ed.reshape(-1, 2); d = Q[ed[:, 1]] - Q[ed[:, 0]]; ln = np.maximum(np.linalg.norm(d, axis=1), 1e-5); cv = ((N[ed[:, 1]] - N[ed[:, 0]]) * d).sum(1) / ln ** 2
    np.add.at(L0, ed[:, 0], cv); np.add.at(L0, ed[:, 1], cv); np.add.at(cnt, ed[:, 0], 1); np.add.at(cnt, ed[:, 1], 1); wr = np.clip(np.abs(L0 / np.maximum(cnt, 1)) / 45., 0, 1) * np.clip((ao - .35) * 2, 0, 1)
    attr(o, "Color", np.stack([ao, lay, wr, np.ones(len(Q))], 1)); mat(o, gmat); parts.append(o)
    fr = fray(o, "rag", .008 if "voile" in gmat else .013, raw, rng=rng, per=.40); parts.append(fr)
    u = me.uv_layers[0]; a = np.empty(len(me.loops) * 2, F32); u.data.foreach_get("uv", a); a = a.reshape(-1, 2); a = np.array(uv0[:2], F32) + a * np.array(uv0[2:], F32); u.data.foreach_set("uv", a.ravel())
    if not pocket:      # rings on the rod, and those that lost their hook, slid along to wherever they stopped
        g = []; mm = [m[idx[0, c]] for c in heads]
        for i in mm: p = P[i]; a = rng.uniform(-.35, .35); R = .0215; g.append(ring((p[0], 0, -.0085), R, a))
        for j in lost:
            if rng.random() < .7: g.append(ring((np.interp(e[j], s, x) + rng.uniform(-.03, .03), 0, -.0085), .0215, rng.uniform(-.7, .7)))
        a, b, c = cat(*g); parts.append(extra("rings", a, b, c, (1, 1, 1, 1), "brass"))
    if band: parts.append(tieback(P[band], tie, top, rng))
    return done(name, parts)
def ring(c, R, a, r=.0024, n=10, k=4):
    M = Matrix.Translation(V(c)) @ Matrix.Rotation(a, 4, 'Z'); L = [M @ V((0, R * math.cos(2 * pi * i / n), R * math.sin(2 * pi * i / n))) for i in range(n)]; return tube(L, r, k, closed=True)
def tieback(B, tie, top, rng):      # a twisted cord round the bunch, back to its hook on the casing, one tassel end
    c = B.mean(0); a = np.ptp(B[:, 0]) / 2 + .010; b = np.ptp(B[:, 1]) / 2 + .008; L = []
    for i in range(22): t = -.35 * pi + 2.0 * pi * i / 21 * .94; L.append((c[0] - a * math.cos(t) * (1 + .04 * math.sin(3 * t)), c[1] - b * math.sin(t), c[2] - .012 * math.cos(t) + .004 * math.sin(5 * t)))
    hook = (c[0] - a - .035, .062, c[2] + .055); L = [hook, tuple((np.array(hook) + L[0]) / 2 + (0, 0, -.012))] + L + [tuple((np.array(hook) + L[-1]) / 2 + (0, -.006, -.016)), (hook[0] + .004, hook[1] - .006, hook[2] - .004)]
    g = []
    for q in range(2):      # two strands laid up together
        M = []; s = 0.
        for i, p in enumerate(L): s += math.dist(p, L[i - 1]) if i else 0; th = s / .030 * 2 * pi / 1.6 + q * pi; M.append(V(p) + V((math.cos(th) * .0022, math.sin(th) * .0022, math.sin(th + 1) * .0024)))
        g.append(tube(M, .0042, 5))
    e = V(hook) + V((.006, -.012, -.02)); g.append(tube([e, e + V((.004, -.004, -.05)), e + V((.006, -.004, -.11))], .0036, 5)); g.append(tube([e + V((.006, -.004, -.105)), e + V((.006, -.004, -.12)), e + V((.007, -.004, -.128)), e + V((.007, -.004, -.20))], lambda t: .006 if t < .1 else .0125 if t < .5 else .009 if t < .8 else .015, 8))
    P, F, U = cat(*g); U = [(.50 + u[0] * .3 % .2, .5 + u[1] * .02) for u in U]; return extra("cord", P, F, U, (.95, 1., .55, 1), "own_cloth_velvet")
VEL = dict(stuff="velvet", gmat="own_cloth_velvet")
@piece("curtain_tied_a")
def f(n): return curtain(n, 1.24, 2.33, .54, 9, seed=3, tie=(1.38, .025, .085), lost=(4,), splits=((.83, 1.62, 2.33),), uv0=(0, 0, .5, 1), frames=105, **VEL)
@piece("curtain_tied_b")
def f(n): return curtain(n, 1.18, 2.33, .52, 8, seed=8, tie=(1.52, .035, .125), lost=(2,), torn=(.86, .11), uv0=(.5, 0, .5, 1), frames=105, wind=(3., .3, 60), **VEL)
@piece("curtain_straight_a")
def f(n): return curtain(n, 1.18, 2.32, .51, 9, seed=21, lost=(3, 6), splits=((.31, .95, 1.75), (.72, 1.30, 2.32)), uv0=(.5, 0, .5, 1), **VEL)
@piece("curtain_straight_b")
def f(n): return curtain(n, 1.10, 2.32, .47, 8, seed=33, lost=(5, 6), torn=(.80, .20), splits=((.44, .60, 1.30),), uv0=(0, 0, .5, 1), wind=(3., .4, 50), **VEL)
COT = dict(stuff="cotton", gmat="own_cloth_voile", budget=4600)
@piece("curtain_cotton_a")
def f(n): return curtain(n, 1.04, 2.05, .53, 9, seed=5, lost=(3, 6), splits=((.27, 1.12, 2.05), (.66, .40, 1.02)), uv0=(0, 0, .5, 1), **COT)
@piece("curtain_cotton_b")
def f(n): return curtain(n, 1.00, 2.05, .50, 8, seed=14, lost=(5,), torn=(.18, .16), splits=((.60, .85, 1.72), (.81, 1.55, 2.05)), uv0=(0, 0, .5, 1), wind=(3., .3, 50), **COT)
SHE = dict(stuff="sheer", gmat="own_cloth_voile", pocket=True, top=.028, budget=4900)
@piece("curtain_sheer_a")
def f(n): return curtain(n, 1.15, 2.13, .56, 14, seed=40, splits=((.38, .95, 2.13), (.90, 1.30, 1.95)), uv0=(.5, 0, .5, 1), wind=(1.2, .35, 45), **SHE)
@piece("curtain_sheer_b")
def f(n): return curtain(n, 1.10, 2.13, .53, 13, seed=52, torn=(.22, .24), splits=((.70, 1.20, 2.13),), uv0=(.5, 0, .5, 1), wind=(1.5, .3, 45), **SHE)
#@@TEX
# ==== pictures: painted flat, in metres; row 0 is v = 0. Never light or shadow, only dye, dirt, wear and relief ========================
def ss(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def C3(*c): return np.array(c, F32)
def fbm(h, w, beta, seed, lo=1., ax=1., ay=1., hi=1e9):      # cloudy noise that tiles, 0..1 about .5; lo: largest blotch in cycles per picture; ax, ay > 1 draw it out along the other way
    r = np.random.default_rng(seed); n = np.fft.rfft2(r.standard_normal((h, w)).astype(F32)); fy = np.fft.fftfreq(h)[:, None] * h * ay; fx = np.fft.rfftfreq(w)[None] * w * ax; f = np.hypot(fx, fy); g = np.where((f >= lo) & (f <= hi), np.maximum(f, 1e-6) ** (-beta), 0); a = np.fft.irfft2(n * g, s=(h, w)).astype(F32); return np.clip(.5 + .19 * (a - a.mean()) / (a.std() + 1e-9), 0, 1)
class Pic:      # a rectangle of cloth w x h metres, with its colour, relief and shine
    def __init__(s, H, W, h, w, col, rough=.95, seed=1): s.H, s.W, s.h, s.w, s.seed = H, W, h, w, seed; s.x, s.y = np.meshgrid(((np.arange(W) + .5) * w / W).astype(F32), ((np.arange(H) + .5) * h / H).astype(F32)); s.c = np.ones((H, W, 3), F32) * C3(*col); s.z = np.zeros((H, W), F32); s.r = np.full((H, W), rough, F32); s.b = np.zeros((H, W), F32); s.o = np.ones((H, W), F32); s.k = 0
    def n(s, size, beta=1.6, ax=1., ay=1.): s.k += 1; M = max(s.w, s.h); return fbm(s.H, s.W, beta, s.seed * 100 + s.k, M / size / 2, ax * M / s.w, ay * M / s.h)      # size: the largest blotch in metres
    def mul(s, m, k): s.c *= 1 - np.clip(m, 0, 1)[..., None] * (1 - C3(*k)); return s
    def mix(s, m, k): m = np.clip(m, 0, 1)[..., None]; s.c[:] = s.c * (1 - m) + C3(*k) * m; return s
    def edge(s): return np.minimum(np.minimum(s.x, s.w - s.x), np.minimum(s.y, s.h - s.y))
    def weave(s, amp=.10, d=.00008, size=.02): t = s.n(size, .5, 14, 1) * .5 + s.n(size, .5, 1, 14) * .5; s.c *= (1 + (t - .5) * amp * 2)[..., None]; s.z += (t - .5) * d * 2; return s
    def creases(s, size, wide, deep, amt=.5, seedn=3):      # sharp wandering lines where it was once crushed, fading in and out
        wide *= 1.7; deep *= .55
        for i in range(seedn): a = s.n(size, 2.0); m = ss(.42, .66, s.n(size * 1.4, 1.8)) * amt * 2; s.z += np.exp(-np.abs(a - .5) / wide) * m * deep * (1 if i % 2 else -1)
        return s
    def tide(s, lvl, k=(.70, .56, .36), amt=.6, seedn=1):      # a dried water mark: pale inside, dark rim. lvl: field that is > 0 where it was wet
        n1 = s.n(.10, 1.9); n2 = s.n(.02, 1.5); f = lvl + (n1 - .5) * .10 + (n2 - .5) * .02; rim = np.exp(-np.abs(f) / .0035) * .9 + np.exp(-np.abs(f - .028) / .003) * .45 * ss(.4, .6, n1); s.mul(ss(0, .02, f) * .35 * amt * (.5 + n1), k); s.mul(rim * amt * (.4 + 1.1 * n1), k); return s
    def fox(s, n, k=(.62, .43, .25), rng=None, q=(.0015, .005)):      # rusty dots, in drifts
        rng = rng or random.Random(s.seed); sp = np.zeros((s.H, s.W), F32); cs = [(rng.random() * s.w, rng.random() * s.h, rng.uniform(.05, .22)) for _ in range(max(3, n // 40))]
        for _ in range(n):
            a, b, g = rng.choice(cs); a, b, r = rng.gauss(a, g), rng.gauss(b, g), q[0] + (q[1] - q[0]) * rng.random() ** 2.5; s.dab(sp, a, b, r, .35 + .65 * rng.random())
        s.mul(sp * .75, k); return s
    def dab(s, f, a, b, r, v, p=.9):
        i, j = int(a / s.w * s.W), int(b / s.h * s.H); u, t = int(r * 3 / s.w * s.W) + 2, int(r * 3 / s.h * s.H) + 2; g = (slice(max(j - t, 0), max(j + t, 0)), slice(max(i - u, 0), max(i + u, 0)))
        if f[g].size: f[g] = np.maximum(f[g], v * np.exp(-(((s.x[g] - a) ** 2 + (s.y[g] - b) ** 2) / (r * r)) ** p))
    def holes(s, n, q, rng, box=None, cl=5):      # moth and rot: ragged little holes with a thin rim
        cs = [(rng.random() * s.w, rng.random() * s.h, rng.uniform(.03, .12)) for _ in range(cl)]; f = np.zeros((s.H, s.W), F32)
        for _ in range(n): a, b, g = rng.choice(cs); s.dab(f, rng.gauss(a, g), rng.gauss(b, g), rng.uniform(*q), 1., 1.4)
        f += (s.n(.008, 1.2) - .5) * .5 * (f > .05); s.b = np.maximum(s.b, ss(.34, .50, f)); s.mul(ss(.08, .4, f) * .4, (.75, .66, .52)); return s
    def seam(s, d, wide=.0014, deep=.0010, pitch=.0032, along=None, thread=None):      # a stitched line where |d| = 0
        a = np.abs(d); s.z -= np.exp(-(a / (wide * 2.2)) ** 2) * deep; al = s.y if along is None else along; st = ss(wide, wide * .5, a) * (np.sin(al * 2 * pi / pitch) > -.2); s.z += st * deep * .6; s.mul(ss(wide * 4, 0, a) * .22, (.72, .66, .58)); s.mix(st * .5, thread or (.70, .66, .56)); return s
    def hem(s, d, wide, thick=.0005): s.z += ss(wide + .0012, wide - .0012, d) * thick; return s.seam(d - wide + .003, along=s.x + s.y)
    def nor(s, k=1.): gy, gx = np.gradient(s.z * k); gx *= s.W / s.w; gy *= s.H / s.h; n = np.stack([-gx, -gy, np.ones_like(gx)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True); return n * .5 + .5
def atlas(name, px, items, png=False, bg=(.4, .37, .32), k=1.):      # (Pic, x, y) in pixels -> three pictures; a border of itself round each
    H, W = px; a = np.ones((H, W, 4 if png else 3), F32); a[..., :3] = C3(*bg); n = np.ones((H, W, 3), F32) * C3(.5, .5, 1); o = np.ones((H, W, 3), F32) * C3(1, .95, 0)
    if png: a[..., 3] = 0
    for p, x, y in items:
        j0, i0 = max(y - 4, 0), max(x - 4, 0); j = np.clip(np.arange(j0, min(y + p.H + 4, H)) - y, 0, p.H - 1); i = np.clip(np.arange(i0, min(x + p.W + 4, W)) - x, 0, p.W - 1); g = (slice(j0, j0 + len(j)), slice(i0, i0 + len(i))); ix = np.ix_(j, i)
        a[g][..., :3] = p.c[ix]; n[g] = p.nor(k)[ix]; o[g] = np.stack([p.o, p.r, p.b], -1)[ix]
        if png: a[g][..., 3] = getattr(p, "a", p.o * 0 + 1)[ix]
    n[..., 2] = 1.; picture(name + "_albedo", np.clip(a, .012, .97) if not png else a, png); picture(name + "_normal", n, False, True, 93); picture(name + "_orm", o, False, True, 90)
def rosette(x, y, r, n=8, a0=0.): d = np.hypot(x, y) / r; t = np.arctan2(y, x) + a0; return d / (.72 + .28 * np.abs(np.cos(t * n / 2)))      # < 1 inside the petals
def leafy(x, y, a, b, w): d = C3(b[0] - a[0], b[1] - a[1]); L = float(np.hypot(*d)); d /= L; u = ((x - a[0]) * d[0] + (y - a[1]) * d[1]) / L; v = (y - a[1]) * d[0] - (x - a[0]) * d[1]; return np.where((u > 0) & (u < 1), np.abs(v) / (w * np.sin(pi * np.clip(u, 0.001, .999) ** .8)), 9.)
def tex_velvet(name):      # two lengths of figured curtain velvet; greys, the dye comes from the room
    it = []
    for k in range(2):
        p = Pic(2048, 1024, 2.33, 1.2, (.60, .585, .56), .96, 11 + k); rg = random.Random(5 + k); n1, n2, n3 = p.n(.5, 1.8), p.n(.06, 1.7), p.n(.006, 1.0)
        u = (p.x / .30 + .5 * (np.floor(p.y / .42) % 2)) % 1 - .5; v = (p.y / .42) % 1 - .5; X, Y = np.abs(u) * .30, v * .42; og = np.abs(X - .075 * (1 + np.cos(v * 2 * pi)) * 1.0 + .0); f = ss(.008, .005, og); f = np.maximum(f, ss(1.05, .95, rosette(X, Y, .045))); f = np.maximum(f, ss(1.1, .9, np.minimum(leafy(X, Y, (.004, .05), (.045, .13), .017), leafy(X, Y, (.004, -.05), (.045, -.13), .017)))); f = np.maximum(f, ss(1.1, .9, np.minimum(leafy(X, Y, (.0, .06), (.0, .15), .012), leafy(X, Y, (.0, -.06), (.0, -.17), .012)))); f -= ss(.55, .45, rosette(X, Y, .045)) * .9; f = np.clip(f, 0, 1)
        p.c *= (1 - .17 * f * (.6 + .8 * n1) + (n3 - .5) * .22 + (n1 - .5) * .16)[..., None]; p.z += f * .0004 + (n3 - .5) * .00022 + (n2 - .5) * .0006; p.r -= .06 * f
        sun = ss(.52, .80, p.n(.10, 1.6, 1, 9) * .7 + n1 * .3); p.c *= (1 + sun * .55)[..., None]; p.mul(sun * .6, (1., .93, .74))      # bleached in long streaks, where a fold always faced the window
        bald = ss(.60, .72, n2 * .55 + p.n(.02, 1.4) * .25 + ss(.35, .0, np.minimum(p.x, 1.2 - p.x)) * .18 + ss(2.1, 2.33, p.y) * .16); p.mix(bald * .62, (.72, .64, .50)); p.z -= bald * .0005; p.b = np.maximum(p.b, bald * .22)
        p.tide(p.y - 2.02 + .10 * np.sin(p.x * 7 + k * 2), (.62, .47, .33), .8); p.tide(.16 - p.y + .07 * np.sin(p.x * 9 + k), (.66, .52, .38), .5); p.mul(ss(2.18, 2.33, p.y + (n2 - .5) * .12) * .55, (.50, .42, .34)); p.mul(ss(.04, 0, p.y) * .3, (.7, .62, .5))
        p.hem(2.33 - p.y, .052, .0014); p.hem(np.minimum(p.x, 1.2 - p.x), .018, .0008); p.seam(p.y - .012, thread=(.5, .46, .38)); p.seam(p.y - .075, thread=(.5, .46, .38)); p.holes(40, (.0022, .0060), rg, cl=7); it.append((p, k * 1024, 0))
    atlas(name, (2048, 2048), it)
def tex_voile(name):      # left: unbleached cotton with a woven stripe. right: net curtain with a darned border
    p = Pic(2048, 1024, 2.05, 1.04, (.80, .76, .66), .95, 21); rg = random.Random(9); n1, n2 = p.n(.5, 1.8), p.n(.05, 1.6); p.weave(.12, .00010, .012); st = (p.x / .065) % 1; w = ss(.03, .05, st) * ss(.13, .11, st) + ss(.17, .18, st) * ss(.21, .20, st); p.mul(w * .32, (.62, .62, .66)); p.c *= (1 + (n1 - .5) * .2)[..., None]
    p.creases(.22, .012, .0011, .5); p.creases(.07, .02, .0004, .5, 2); p.mul(ss(.5, .9, n1 + p.y * .10) * .4, (.86, .76, .56)); p.tide(p.y - 1.72 + .10 * np.sin(p.x * 6 + 1), (.70, .55, .34), .95); p.tide(.10 - np.hypot(p.x - .28, (p.y - .85) * .5), (.72, .58, .38), .7); p.tide(.20 - p.y + .05 * np.sin(p.x * 11), (.72, .58, .38), .5); p.fox(300); p.mul(ss(1.95, 2.05, p.y + (n2 - .5) * .08) * .5, (.56, .48, .38))
    p.hem(2.05 - p.y, .05, .0009); p.hem(np.minimum(p.x, 1.04 - p.x), .012, .0006); p.seam(p.y - .03); p.b = np.maximum(p.b, ss(.52, .8, n2) * .12 + ss(.45, .75, p.n(.08, 1.6, 1, 8)) * .22); p.holes(60, (.0015, .0065), rg, cl=8)
    q = Pic(2048, 1024, 2.13, 1.14, (.84, .80, .70), .95, 23); n1, n2 = q.n(.5, 1.8), q.n(.04, 1.5); q.weave(.10, .00006, .010); d = 2.13 - q.y; al = (q.x / .19) % 1 * .19 - .095; m = ss(1.05, .95, rosette(np.abs(al), d - .13, .040)); m = np.maximum(m, ss(1.1, .9, np.minimum(leafy(np.abs(al), d, (.012, .175), (.080, .235), .015), leafy(np.abs(al), d, (.040, .10), (.092, .065), .011)))); m = np.maximum(m, ss(.004, .002, np.abs(d - .040 - .010 * np.cos(al * 2 * pi / .095)))); m = np.maximum(m, ss(.004, .002, np.abs(d - .255 - .014 * np.cos(al * 2 * pi / .19)))); m = np.maximum(m, ss(1.05, .9, rosette(np.abs((q.x / .19 + .5 * (np.floor((d - .4) / .19) % 2)) % 1 - .5) * .19, (d - .4) % .19 - .095, .014, 5)) * (d > .33)); m = np.maximum(m, ss(.052, .049, q.edge()) * (q.y > .06))
    q.o[:] = 1; q.b = .40 - .34 * m + (n2 - .5) * .10 - .16 * ss(.5, .8, n1); q.c *= (1 + (n1 - .5) * .15 + m * .06)[..., None]; q.z += m * .0005; q.creases(.16, .015, .0009, .5); q.mul(ss(.45, .9, n1) * .5, (.90, .80, .58)); q.tide(q.y - 1.80 + .08 * np.sin(q.x * 7), (.74, .58, .36), .95); q.tide(.12 - np.hypot(q.x - .75, (q.y - 1.05) * .6), (.76, .62, .40), .6); q.fox(200); q.mul(ss(2.02, 2.13, q.y) * .45, (.6, .52, .42)); q.holes(80, (.002, .010), rg, cl=8); q.seam(q.y - .028); q.seam(q.y - .052)
    atlas(name, (2048, 2048), [(p, 0, 0), (q, 1024, 0)])
def tex_sheet(name):      # one cotton sheet 2.4 m square, two loom widths sewn together, folded away for years, then used as a dust sheet
    p = Pic(2048, 2048, 2.4, 2.4, (.74, .70, .60), .94, 31); n1, n2, n3 = p.n(.8, 1.8), p.n(.12, 1.7), p.n(.025, 1.4); p.weave(.10, .00012, .012); p.c *= (1 + (n1 - .5) * .14 + (n3 - .5) * .05)[..., None]; rg = random.Random(4)
    for a, L in ((p.x, 2.4), (p.y, 2.4)):
        for i in range(1, 6): d = a - i * .4 + (n2 - .5) * .008; w = (.35 + n1) * (.8 if i % 2 else 1.1); p.z += (1 if i % 2 else -1) * np.exp(-np.abs(d) / .004) * .0010 * w; p.mul(np.exp(-(d / .0028) ** 2) * .38 * w, (.74, .66, .52))
    p.creases(.30, .010, .0020, .6, 4); p.creases(.10, .015, .0010, .6, 4); p.creases(.04, .03, .0004, .5, 2)
    p.hem(p.edge(), .026, .0007); p.seam(p.x - 1.2, .0016, .0014); p.mul(ss(.45, .9, n1) * .45, (.90, .80, .62)); p.tide(.30 - np.hypot(p.x - 1.75, p.y - .7), (.72, .58, .38), .75); p.tide(.20 - np.hypot(p.x - .55, p.y - 1.65), (.74, .60, .40), .7); p.tide(p.x * .3 + p.y - 2.52, (.70, .56, .38), .8); p.fox(900); p.mul(ss(.10, 0, p.edge() + (n2 - .5) * .1) * .45, (.66, .58, .46)); p.mul(ss(.60, .80, n2 * .6 + n1 * .4) * .35, (.76, .68, .54)); p.holes(14, (.002, .007), rg)
    p.b[:] = 0; atlas(name, (2048, 2048), [(p, 0, 0)])
CALICO = [(.27, .31, .42), (.50, .23, .18), (.40, .29, .20), (.78, .72, .60), (.55, .63, .50), (.70, .50, .46), (.74, .66, .48), (.33, .38, .36), (.62, .58, .52), (.45, .20, .24)]
def print_(x, y, k):      # a little cotton print: which threads of the patch are inked, 0..1
    t = k % 5; c = .017 + .004 * (k % 3); u = (x / c + .5 * (np.floor(y / c) % 2)) % 1 - .5; v = (y / c) % 1 - .5
    if t == 0: return ss(.22, .14, np.hypot(u, v))
    if t == 1: return ss(.18, .12, np.abs((x / .008) % 1 - .5)) * .8
    if t == 2: return ss(1.1, .8, rosette(u, v, .36, 5)) - ss(.35, .2, np.hypot(u, v) / .36) * .8
    if t == 3: return np.maximum(ss(.10, .05, np.abs((x / .012) % 1 - .5)), ss(.10, .05, np.abs((y / .012) % 1 - .5))) * .7
    return ss(.9, .6, np.hypot(u * 2.4 + .3 * np.sin(v * 9), v * 1.3) / .4)
def tex_quilt(name):      # patchwork: eight by eight blocks, two patterns taking turns, a border, lines of quilting that draw it in
    p = Pic(2048, 2048, 2.2, 2.2, (.74, .69, .57), .95, 41); rg = np.random.default_rng(7); n1, n2, n3 = p.n(.6, 1.8), p.n(.05, 1.6), p.n(.008, 1.0); B = .24; bx, by = (p.x - .14) / B, (p.y - .14) / B; inn = (bx > 0) & (bx < 8) & (by > 0) & (by < 8); i, j = np.clip(bx, 0, 7.999).astype(int), np.clip(by, 0, 7.999).astype(int); u, v = (bx - i), (by - j); alt = (i + j) % 2 == 0
    dye = rg.integers(0, 10, (8, 8, 2)); dye[..., 1] = np.where(dye[..., 1] == dye[..., 0], (dye[..., 1] + 3) % 10, dye[..., 1]); d0, d1 = dye[j, i, 0], dye[j, i, 1]; a, b = np.clip(u * 3, 0, 2.999).astype(int), np.clip(v * 3, 0, 2.999).astype(int); fu, fv = u * 3 - a, v * 3 - b      # nine-patch
    idx = np.where((a + b) % 2 == 0, d0, 3); q4 = np.where(np.abs(fu - .5) > np.abs(fv - .5), 1, 0); star = np.where((a == 1) & (b == 1), d1, np.where((a == 1) | (b == 1), np.where(q4 == (1 if True else 0) * np.where(b == 1, 1, 0), 3, d1), 6)); idx = np.where(alt, idx, star); idx = np.where(inn, idx, 1); col = np.array(CALICO, F32)[idx]; ink = np.zeros_like(p.x)
    for k in range(10): m = idx == k; ink[m] = print_(p.x[m], p.y[m], k)
    pale = col.mean(-1) > .5; p.c = col * np.where(pale[..., None], 1 - ink[..., None] * C3(.45, .55, .55), 1 + ink[..., None] * C3(.9, .85, .8)); lum = p.c.mean(-1, keepdims=True); age = (.18 + .30 * n1 + .15 * (rg.random((8, 8))[j, i]))[..., None]; p.c = p.c * (1 - age) + (lum * .85 + .09) * C3(1.05, .99, .84) * age; p.weave(.10, .00008, .010)
    sm = np.minimum(np.minimum(np.abs(fu), np.abs(1 - fu)), np.minimum(np.abs(fv), np.abs(1 - fv))) * .08; dg = np.abs(np.abs(fu - .5) - np.abs(fv - .5)) * .057; sm = np.where(~alt & ((a == 1) ^ (b == 1)), np.minimum(sm, dg), sm); sm = np.where(inn, sm, np.minimum(np.abs(np.abs(p.x - 1.1) - .96), np.abs(np.abs(p.y - 1.1) - .96)))
    g = .045; l1, l2 = ((p.x + p.y) / g / 1.414) % 1, ((p.x - p.y) / g / 1.414) % 1; ql = np.minimum(np.minimum(l1, 1 - l1), np.minimum(l2, 1 - l2)) * g; puff = 1 - np.exp(-ql / .0075); p.z += puff * .0032 + (n2 - .5) * .0010 * puff - np.exp(-sm / .0014) * .0007; al = np.where(np.minimum(l1, 1 - l1) < np.minimum(l2, 1 - l2), p.x - p.y, p.x + p.y); p.z += np.cos(al * 2 * pi / .0085 + n2 * 9) * .00042 * np.exp(-ql / .006); st = ss(.0011, .0006, ql) * (np.sin(al * 2 * pi / .0060) > .1); p.mix(st * .55, (.76, .71, .60)); p.mul(np.exp(-ql / .003) * .30, (.66, .60, .52)); p.mul(np.exp(-sm / .0014) * .35, (.6, .55, .48)); p.o = 1 - .45 * np.exp(-ql / .0045)
    e = p.edge(); m = ss(.0125, .0105, e); p.mix(m, (.36, .19, .16)); p.z += m * .0012; wr = ss(.60, .74, n2 * .5 + n1 * .3 + p.n(.012, 1.2) * .3) * inn; p.mix(wr * .55, (.70, .66, .56)); p.tide(.34 - np.hypot(p.x - .7, p.y - 1.4), (.72, .57, .36), .85); p.tide(.22 - np.hypot(p.x - 1.7, p.y - .5), (.74, .60, .40), .7); p.fox(350); p.mul(ss(.5, .9, n1) * .3, (.86, .76, .60)); p.b[:] = 0; atlas(name, (2048, 2048), [(p, 0, 0)])
def stripes(p, x):      # ticking: a broad indigo stripe between two hairlines, in a herringbone twill
    t = (x / .025) % 1 * 25; m = np.maximum(ss(9.6, 10., t) * ss(16., 15.6, t), np.maximum(ss(6.6, 6.9, t) * ss(8.1, 7.8, t), ss(17.6, 17.9, t) * ss(19.1, 18.8, t))); h = np.abs((x / .010) % 1 - .5) * .010; tw = np.sin((p.y + h) * 2 * pi / .0026) * .5 + .5; p.c *= (1 - tw * .07)[..., None]; p.z += tw * .00012; f = .55 + .45 * p.n(.25, 1.7); p.mix(m * .80 * f, (.24, .28, .39)); return p
TUFTS = [(x, y) for j in range(7) for x, y in [((.145 + .285 * i + (.1425 if j % 2 else 0)) , .155 + .258 * j) for i in range(3)] if x < .80]
def tex_tick(name):      # mattress .86 x 1.86: its top, its underside, one long border
    it = []
    for k in range(2):
        p = Pic(1953, 903, 1.86, .86, (.72, .66, .54), .95, 51 + k); n1, n2 = p.n(.5, 1.8), p.n(.05, 1.6); stripes(p, p.x); p.c *= (1 + (n1 - .5) * .16)[..., None]; p.weave(.08, .00006, .01); p.creases(.18, .012, .0012, .45); p.creases(.05, .02, .0005, .5, 2); f = np.zeros_like(p.x)
        for a, b in TUFTS: d = np.hypot(p.x - a, p.y - b); t = np.arctan2(p.y - b, p.x - a); f = np.maximum(f, np.exp(-d / .012)); p.z += (np.abs(np.sin(t * 4.5 + a * 40 + (n2 - .5) * 3)) - .5) * .0045 * np.exp(-((d - .030) / .026) ** 2); s_ = ss(.0085, .0065, d); p.mix(s_, (.62, .57, .47)); p.mul(ss(.05, .008, d) * ss(.35, .6, p.n(.06, 1.5)) * .7, (.60, .42, .26)); p.mul(ss(.02, .007, d) * .45, (.5, .42, .34))
        if k == 0: p.tide(.26 - np.hypot(p.x - .42, (p.y - .95) * .62), (.66, .48, .26), 1.); p.tide(.17 - np.hypot(p.x - .50, (p.y - .75) * .8), (.70, .52, .30), .9); p.tide(.15 - np.hypot(p.x - .22, p.y - 1.55), (.70, .54, .34), .8); p.mul(ss(.40, .10, np.hypot(p.x - .43, (p.y - 1.62) * 1.3)) * .35, (.80, .68, .48))
        else: p.tide(p.y - 1.5 + .1 * np.sin(p.x * 8), (.70, .52, .32), .9)
        p.fox(260); p.mul(ss(.05, .0, p.edge() + (n2 - .5) * .05) * .45, (.60, .50, .38)); p.holes(5, (.003, .008), random.Random(2 + k)); p.b[:] = 0; it.append((p, 6 + k * 912, 6))
    p = Pic(1953, 200, 1.86, .19, (.70, .64, .52), .95, 55); n1 = p.n(.3, 1.8); stripes(p, p.x); p.weave(.08, .00006, .01); p.creases(.08, .02, .0012, .5); [p.seam(p.x - .19 * f, .0016, .0016, .010) for f in (.17, .36, .64, .83)]; p.mul(ss(.4, .8, n1) * .5, (.72, .58, .40)); p.mul(ss(.06, 0, p.x) * .4, (.6, .5, .4)); p.tide(.05 - np.abs(p.y - .9) * .15, (.66, .48, .28), .8); it.append((p, 1836, 6)); atlas(name, (2048, 2048), it)
def tex_small(name):      # pillows, a towel, rags
    it = []
    for k in range(2):      # the ticking pillow, both sides
        p = Pic(660, 510, .66, .51, (.72, .66, .55), .95, 61 + k); n2 = p.n(.05, 1.6); stripes(p, p.x); p.creases(.12, .02, .0014, .55, 4); p.tide((.15 if k == 0 else .10) - np.hypot(p.x - .25, (p.y - .33) * .8), (.66, .49, .28), 1.); p.tide(.07 - np.hypot(p.x - .36, p.y - .40), (.64, .46, .28), .8); p.fox(90); p.mul(ss(.05, 0, p.edge() + (n2 - .5) * .04) * .45, (.62, .52, .40)); it.append((p, 2 + k * 514, 4))
    for k in range(2):      # the pillowcase: a deep hem at its open end
        p = Pic(740, 510, .74, .51, (.77, .73, .64), .93, 63 + k); n1, n2 = p.n(.3, 1.8), p.n(.04, 1.6); p.weave(.06, .00006, .01); p.creases(.16, .012, .0016, .6, 4); p.creases(.05, .02, .0006, .6, 3); p.seam(p.y - .65); p.seam(p.y - .656); p.mul(ss(.35, .8, n1) * .5, (.90, .80, .60)); p.tide(.14 - np.hypot(p.x - .27, (p.y - .30) * .8), (.70, .54, .33), .9); p.fox(70); p.mul(ss(.04, 0, p.edge()) * .4, (.7, .6, .48)); it.append((p, 1032 + k * 510, 4))
    p = Pic(870, 460, .87, .46, (.70, .65, .54), .97, 66); n1, n2 = p.n(.3, 1.8), p.n(.03, 1.5); g = np.sin(p.x * 2 * pi / .0045) * np.sin(p.y * 2 * pi / .0045); p.z += g * .0004 + (p.n(.004, .8) - .5) * .0004; p.c *= (1 + g * .05)[..., None]; e = np.minimum(p.y, .87 - p.y); [p.mix(ss(w_ + .0008, w_ - .0008, np.abs(e - q)) * .75, (.44, .19, .16)) for q, w_ in ((.060, .0075), (.085, .0075), (.0725, .0015))]; p.hem(e, .012); p.tide(.045 - np.hypot(p.x - .06, p.y - .06), (.60, .36, .18), 1.2); p.mul(ss(.35, .9, p.y + (n1 - .5) * .4) * .55, (.62, .55, .44)); p.tide(p.y - .55 + .06 * np.sin(p.x * 14), (.66, .54, .38), .8); p.fox(60); p.creases(.12, .02, .0012, .5); it.append((p, 4, 760))
    for k, (c, st) in enumerate((((.70, .65, .54), 0), ((.42, .20, .16), 1), ((.36, .40, .45), 2))):
        p = Pic(420, 420, .42, .42, c, .96, 70 + k); n1, n2 = p.n(.2, 1.8), p.n(.03, 1.5); p.weave(.16, .00016, .008); p.c *= (1 + (n1 - .5) * .35)[..., None]
        if st == 1: a, b = ss(.45, .5, (p.x / .03) % 1), ss(.45, .5, (p.y / .03) % 1); p.mul(a * .35, (.35, .3, .3)); p.mul(b * .35, (.35, .3, .3)); p.mix(ss(.46, .48, np.abs((p.x / .03) % 1 - .5)) * .4, (.72, .64, .5))
        if st == 2: p.mul(ss(.55, .6, (p.x / .006) % 1) * .2, (1.5, 1.5, 1.4))
        for i in range(5): a, b, r = rg_(k * 9 + i); p.mix(ss(1., .55, np.hypot(p.x - a * .42, p.y - b * .42) / (r * .10) + (n2 - .5) * 1.6) * (.75 if i < 3 else .5), (.16, .125, .09) if i % 2 == 0 else (.74, .72, .66))
        p.creases(.10, .02, .0016, .7, 4); p.creases(.03, .04, .0006, .6, 2); it.append((p, 476 + k * 428, 760))
    atlas(name, (2048, 2048), it)
def rg_(k): r = random.Random(k); return r.random(), r.random(), r.uniform(.3, 1.)
GS = .86      # one square of clothing cloth is this many metres
def tex_garb(name):      # shirting, knit, flannel, a print frock
    a = Pic(1024, 1024, GS, GS, (.80, .79, .77), .93, 81); n = a.n(.4, 1.8); a.weave(.12, .00008, .008); t = (a.x / .0105) % 1; a.mul(ss(.0, .06, t) * ss(.30, .24, t) * .35, (.70, .72, .78)); a.c *= (1 + (n - .5) * .22)[..., None]; a.creases(.16, .013, .0016, .6, 5); a.creases(.05, .02, .0006, .6, 3); a.mul(ss(.5, .85, n) * .4, (.88, .80, .64)); a.fox(120)
    b = Pic(1024, 1024, GS, GS, (.78, .76, .73), .98, 82); n = b.n(.4, 1.8); px = GS / 1024; g = np.abs((b.x / (px * 6)) % 1 - .5) * 2; v = (b.y / (px * 5) + g * .75) % 1; rib = np.sin(v * pi) * (1 - .55 * ss(.72, 1., g)); b.z += rib * .0011; b.c *= (.70 + .36 * rib + (n - .5) * .25)[..., None]; b.z += (b.n(.10, 1.8) - .5) * .004; bob = ss(.72, .80, b.n(.007, .9)); b.z += bob * .0008; b.c *= (1 + bob * .12)[..., None]; b.o = .72 + .28 * rib
    c = Pic(1024, 1024, GS, GS, (.74, .735, .72), .97, 83); n = c.n(.4, 1.8); tw = np.sin((c.x + c.y) * 2 * pi / (px * 5)); c.z += tw * .00010; c.c *= (1 + tw * .05 + (c.n(.004, .7) - .5) * .55 + (n - .5) * .2)[..., None]; c.creases(.20, .014, .0018, .5, 4); c.creases(.07, .03, .0008, .5, 2); s = (c.x / .062) % 1; c.mul(ss(.0, .02, s) * ss(.05, .03, s) * .4, (1.35, 1.32, 1.25))
    d = Pic(1024, 1024, GS, GS, (.62, .46, .43), .93, 84); n = d.n(.4, 1.8); d.weave(.10, .00006, .008); r = random.Random(3); cell = GS / 15
    for i in range(16):
        for j in range(16):
            x0, y0 = ((i + .5 * (j % 2) + r.uniform(-.18, .18)) * cell) % GS, ((j + r.uniform(-.18, .18)) * cell) % GS; a0 = r.random() * 6.28; k = r.choice(((.80, .72, .58), (.80, .72, .58), (.30, .33, .42), (.72, .55, .30))); R = r.uniform(.010, .016); I, J, w = int(x0 / GS * 1024), int(y0 / GS * 1024), 36; q = (slice(max(J - w, 0), J + w), slice(max(I - w, 0), I + w)); X, Y = d.x[q] - x0, d.y[q] - y0
            if not X.size: continue
            m = ss(1.1, .9, rosette(X, Y, R, 5, a0)); lf = np.minimum(leafy(X, Y, (R * .8 * math.cos(a0), R * .8 * math.sin(a0)), (R * 2.1 * math.cos(a0 + .3), R * 2.1 * math.sin(a0 + .3)), R * .35), leafy(X, Y, (-R * .8 * math.cos(a0), -R * .8 * math.sin(a0)), (-R * 2. * math.cos(a0 + .4), -R * 2. * math.sin(a0 + .4)), R * .3))
            for mm, kk in ((ss(1.1, .8, lf) * .8, (.30, .36, .27)), (m * .9, k), (ss(.35, .28, np.hypot(X, Y) / R) * .9, (.42, .22, .16))): d.c[q] = d.c[q] * (1 - mm[..., None]) + C3(*kk) * mm[..., None]
    lum = d.c.mean(-1, keepdims=True); d.c = d.c * .72 + (lum * .9 + .05) * C3(1.04, 1, .9) * .28; d.c *= (1 + (n - .5) * .2)[..., None]; d.creases(.15, .013, .0015, .6, 5); d.creases(.05, .02, .0006, .6, 3)
    atlas(name, (2048, 2048), [(a, 0, 0), (b, 1024, 0), (c, 0, 1024), (d, 1024, 1024)])
def tex_coat(name):      # herringbone tweed, camel cloth, a blanket, coat lining, canvas
    px = GS / 1024; a = Pic(1024, 1024, GS, GS, (.60, .575, .54), .97, 91); n = a.n(.4, 1.8); cw = px * 14; col = np.floor(a.x / cw); h = np.where(col % 2 == 0, (a.x / cw) % 1, 1 - (a.x / cw) % 1) * cw; tw = np.sin((a.y + h) * 2 * pi / (px * 5)); f = a.n(.004, .7); a.c *= (1 + tw * .24 + (f - .5) * .7 + (n - .5) * .22)[..., None]; a.z += tw * .00014 + (f - .5) * .0004 + (a.n(.06, 1.8) - .5) * .003; a.mix(ss(.80, .86, a.n(.003, .4)) * .5, (.62, .40, .24)); a.mul(ss(.55, .8, n) * .3, (.82, .76, .66))
    b = Pic(1024, 1024, GS, GS, (.62, .48, .33), .97, 92); n = b.n(.4, 1.8); f = b.n(.010, 1., 1, 5); b.c *= (1 + (f - .5) * .4 + (n - .5) * .25)[..., None]; b.z += (f - .5) * .0004 + (b.n(.06, 1.8) - .5) * .003; b.mul(ss(.56, .8, n) * .4, (.80, .72, .60)); b.creases(.25, .02, .0012, .4, 2); b.tide(.10 - np.hypot(b.x - .3, b.y - .6), (.70, .60, .48), .5)
    c = Pic(1024, 1024, 2.0, 1.5, (.44, .43, .41), .98, 93); n = c.n(.6, 1.8); f = c.n(.012, 1.); c.c *= (1 + (f - .5) * .45 + (n - .5) * .25)[..., None]; c.z += (f - .5) * .0010; e = np.minimum(c.y, 2.0 - c.y); [c.mix(ss(w + .002, w - .002, np.abs(e - q)) * .8, (.36, .13, .12)) for q, w in ((.23, .030), (.33, .030))]; c.z += ss(.05, .046, c.edge()) * .0010; c.mix(ss(.05, .047, c.edge()) * .65, (.33, .31, .29)); c.tide(.25 - np.hypot(c.x - 1.0, c.y - 1.2), (.72, .62, .48), .8); c.mul(ss(.55, .8, n) * .4, (.8, .74, .64)); c.fox(120, (.55, .45, .34)); mo = np.zeros_like(c.x); r = random.Random(5); [c.dab(mo, r.gauss(.5, .25), r.gauss(.9, .3), r.uniform(.003, .008), 1.) for _ in range(24)]; c.mul(ss(.3, .6, mo) * .8, (.35, .31, .28)); c.z -= ss(.3, .6, mo) * .002
    d = Pic(512, 1024, .43, GS, (.34, .27, .21), .45, 94); n = d.n(.3, 1.8); d.c *= (1 + (n - .5) * .4)[..., None]; d.weave(.10, .00004, .008); d.creases(.08, .016, .0010, .7, 4); s = (d.x / .07) % 1; d.mul(ss(.0, .02, s) * ss(.06, .04, s) * .4, (1.5, 1.4, 1.2)); d.r += (n - .5) * .3
    e = Pic(512, 1024, .43, GS, (.56, .50, .37), .96, 95); n = e.n(.3, 1.8); e.weave(.22, .00020, .008); e.c *= (1 + (n - .5) * .3)[..., None]; e.creases(.12, .02, .0012, .6, 4); e.mul(ss(.5, .75, e.n(.08, 1.6)) * .5, (.55, .48, .38))
    atlas(name, (2048, 2048), [(a, 0, 0), (b, 1024, 0), (c, 0, 1024), (d, 1024, 1024), (e, 1024, 1536)])
def tex_rug(name):      # a knotted carpet two metres by three, drawn knot by knot
    p = Pic(2048, 2048, 3., 2., (.36, .10, .08), .98, 101); kn = .0032; x = (np.floor(p.x / kn) + .5) * kn - 1.; y = (np.floor(p.y / kn) + .5) * kn - 1.5; X, Y = np.abs(x), np.abs(y); RED, NAVY, CREAM, GOLD, GREEN, ROSE = (.37, .095, .075), (.095, .11, .18), (.62, .54, .40), (.55, .36, .15), (.24, .30, .23), (.56, .27, .22); c = np.ones_like(p.c) * C3(*RED)
    def ink(m, k): c[:] = np.where(np.asarray(m)[..., None], C3(*k), c)
    def flower(u, v, r, a, b, m, n=8, a0=0.): d = rosette(u, v, r, n, a0); ink(d < 1.16, NAVY if a != NAVY else CREAM); ink(d < 1., a); ink(d < .62, b); ink(d < .28, m)
    def vine(d, w, k): ink(np.abs(d) < w, k)
    S = .30; u, v = (X + S / 2) % S - S / 2, (Y + S / 2) % S - S / 2; U, W = np.abs(u), np.abs(v)      # the field: rosette, a diamond of vines, four curled leaves
    vine(U + W * .92 - .105 - .010 * np.sin((U - W) * 70), .0042, GOLD); [ink(leafy(U, W, a, b, w) < 1., k) for a, b, w, k in (((.050, .118), (.118, .070), .015, GREEN), ((.045, .100), (.105, .055), .006, CREAM), ((.0, .055), (.0, .100), .009, ROSE), ((.055, .0), (.100, .0), .009, ROSE))]; flower(u, v, .034, CREAM, ROSE, NAVY); flower(U - .15, W - .15, .040, ROSE, CREAM, GOLD, 6); flower(U - .15, W, .018, GOLD, NAVY, CREAM, 5); flower(U, W - .15, .018, GOLD, NAVY, CREAM, 5)
    t = np.arctan2(Y * .62, X); r = np.hypot(X, Y * .62); lob = r / (1 + .055 * np.cos(t * 16)); md = lob < .43; keepc = c.copy(); ink(md, NAVY); f2 = c.copy(); c[:] = f2; g = np.where(md, 1, 0) > 0      # the medallion, laid over the field
    sv = c.copy(); vine(np.abs(np.hypot(X, Y * .62) - .27 - .02 * np.cos(t * 8)), .005, GOLD); [flower(X - .27 * math.cos(a), Y * .62 - .27 * math.sin(a), .032, ROSE, CREAM, RED, 6) for a in (0, pi / 4, pi / 2)]; [ink(leafy(X, Y * .62, (.10 * math.cos(a), .10 * math.sin(a)), (.22 * math.cos(a), .22 * math.sin(a)), .020) < 1, GREEN if i % 2 else GOLD) for i, a in enumerate(np.linspace(0, pi / 2, 5))]; flower(X, Y * .62, .085, CREAM, RED, GOLD, 10); c[~g] = sv[~g]; vine(lob - .43, .007, CREAM); vine(lob - .452, .005, GOLD); ink((leafy(X, Y, (0, .70), (0, .92), .045) < 1), NAVY); ink((leafy(X, Y, (0, .73), (0, .89), .024) < 1), GOLD)
    cx, cy = .69 - X, 1.19 - Y; sp = np.hypot(np.maximum(cx, 0), np.maximum(cy, 0) * .75) / (1 + .05 * np.cos(np.arctan2(cy * .75, cx) * 12)); s1 = sp < .33; sv = c.copy(); ink(s1, NAVY); flower(cx - .12, cy * .75 - .12, .055, ROSE, CREAM, RED); [ink(leafy(cx, cy * .75, (.12 + .06 * math.cos(a), .12 + .06 * math.sin(a)), (.12 + .14 * math.cos(a), .12 + .14 * math.sin(a)), .015) < 1, GOLD if i % 2 else GREEN) for i, a in enumerate(np.linspace(-1.2, 2.8, 7))]; c[~s1] = sv[~s1]; vine(sp - .33, .006, CREAM)
    e = np.minimum(1. - X, 1.5 - Y); al = np.where(1. - X < 1.5 - Y, y, x); L = np.where(1. - X < 1.5 - Y, 3.0, 2.0)      # borders
    def band(a, b, k): ink((e >= a) & (e < b), k)
    band(0, .31, RED); band(.0, .012, NAVY); band(.012, .058, CREAM); band(.058, .064, NAVY); band(.064, .256, NAVY); band(.256, .262, GOLD); band(.262, .304, CREAM); band(.304, .310, NAVY)
    for lo, hi, per in ((.014, .056, .0625), (.264, .302, .0625)): m = (e > lo) & (e < hi); sv = c.copy(); a = (al / per) % 1 - .5; q = e - (lo + hi) / 2; vine(q - .010 * np.sin(al * 2 * pi / per / 2), .0026, GREEN); flower(a * per, q, .0125, RED, GOLD, NAVY, 5); c[~m] = sv[~m]
    m = (e > .066) & (e < .254); sv = c.copy(); per = .25; a = ((al / per) % 1 - .5) * per; q = e - .16; vine(q - .052 * np.sin(al * 2 * pi / per / 2 + pi / 2), .0044, GOLD); b = (np.floor(al / per) % 2) * 2 - 1; [ink(leafy(a, q * b, u_, v_, w) < 1, k) for u_, v_, w, k in (((.045, .010), (.098, .060), .015, GREEN), ((-.045, .010), (-.098, .060), .015, GREEN), ((.050, -.012), (.085, -.070), .010, ROSE), ((-.050, -.012), (-.085, -.070), .010, ROSE))]; flower(a, q, .046, RED, CREAM, GOLD, 10); a2 = ((al / per + .5) % 1 - .5) * per; flower(a2, q, .024, CREAM, RED, NAVY, 6); c[~m] = sv[~m]
    p.c = c; n1, n2, n3 = p.n(.7, 1.8), p.n(.08, 1.7), p.n(.006, .8); ab = fbm(2048, 2048, 1.2, 5, 4, 60, 1); lum = p.c.mean(-1, keepdims=True); fade = np.clip(.16 + (n1 - .5) * .35 + ss(1.2, 2., p.x) * .22, 0, .6)[..., None]; p.c = p.c * (1 - fade) + (lum * .8 + .10) * C3(1.06, .98, .82) * fade; p.c *= (1 + (ab - .5) * .42 + (n3 - .5) * .45)[..., None]
    fr = np.minimum((p.x / kn) % 1, 1 - (p.x / kn) % 1) * np.minimum((p.y / kn) % 1, 1 - (p.y / kn) % 1) * 4; p.c *= (.86 + .20 * fr)[..., None]; p.z += fr * .0007 + (n3 - .5) * .0010 + (n2 - .5) * .0015
    path = np.abs(p.x - .75 - .28 * np.sin(p.y * 1.9 + .6)); w = ss(.34, .02, path) * .30 + n2 * .42 + n1 * .24 + p.n(.02, 1.3) * .14 + ss(.03, 0, p.edge()) * .2; bare = ss(.60, .75, w); p.mix(ss(.48, .70, w) * .30, (.44, .36, .27)); warp = np.sin(p.x * 2 * pi / kn) * .5 + .5; p.mix(bare * .85, (.54, .47, .36)); p.c *= (1 - bare * .25 * warp)[..., None]; p.z -= bare * .0022
    p.tide(.30 - np.hypot(p.x - 1.5, p.y - 2.2), (.60, .50, .40), .8); p.tide(.20 - np.hypot(p.x - .5, p.y - .6), (.55, .46, .36), .8); p.mul(ss(.5, .85, n1) * .4, (.72, .66, .56)); p.o = 1 - .25 * (1 - fr); p.b[:] = 0; atlas(name, (2048, 2048), [(p, 0, 0)])
def tex_fray(name):      # threads: four rows, each a quarter of the picture; v down = the way they hang. tinted by the cloth they come from
    H = W = 1024; A_ = np.zeros((H, W), F32); L = np.ones((H, W), F32) * .8; r = random.Random(6)
    def hair(x0, y0, l, w, slope, wob, row, br):      # one thread, falling from the top of its row
        n = int(l); 
        for i in range(n):
            t = i / max(l, 1); y = int(y0 - i); x = x0 + slope * i + math.sin(t * wob[0] * 6.28 + wob[1]) * wob[2] * t
            if y <= row * 256 + 2 or y >= H: break
            hw = w * (1 - .35 * t)
            for q in range(int(math.floor(x - hw)), int(math.ceil(x + hw)) + 1): c = max(0., min(1., hw - abs(q + .5 - x) + .5)); k = q % W; A_[y, k] = max(A_[y, k], c); L[y, k] = br * (.92 + .10 * math.sin(i * .9 + br * 50))
    for row, (n, l0, l1, w, sl, wb, solid_) in enumerate(((330, 20, 120, .85, .25, 6, 14), (200, 40, 235, .95, .35, 16, 14), (190, 30, 190, 1.0, .32, 12, 34), (0, 0, 0, 0, 0, 0, 14))):
        top = (row + 1) * 256; base = fbm(8, W, 1.1, row + 3)[0]; base2 = fbm(8, W, .5, row + 13)[0]
        for x in range(W): d = int(solid_ * (.3 + 1.5 * max(0, base[x] - .15) + .8 * (base2[x] - .5))) + 6; A_[top - d:top, x] = 1; L[top - d:top, x] = .75 + .2 * base2[x]
        for _ in range(n): hair(r.random() * W, top - 4, r.uniform(l0, l1) * r.uniform(.5, 1), w * r.uniform(.8, 1.25), r.gauss(0, sl), (r.uniform(.3, 1.6), r.random() * 6.28, r.gauss(0, wb)), row, r.uniform(.65, 1.))
        if row == 3:      # rug fringe: knotted warp ends, some gone
            x = 6.
            while x < W - 4:
                if r.random() > .10:
                    lean = r.gauss(0, .10); ln = r.uniform(120, 235) * (1 if r.random() > .15 else .4); ph = r.random() * 6
                    for q in range(5): hair(x + (q - 2) * 1.6, top - 8, ln * r.uniform(.8, 1.), 1.7, lean + (q - 2) * .018, (.8, ph, 5), row, r.uniform(.7, .98))
                    for yy in range(top - 40, top - 26): A_[yy, max(0, int(x) - 5):int(x) + 6] = 1; L[yy, max(0, int(x) - 5):int(x) + 6] = .82
                x += r.uniform(13, 17)
    a = np.stack([L * .95, L * .93, L * .88, A_], -1); picture(name + "_albedo", a, True); n = np.zeros((H, W, 3), F32); n[:] = (.5, .5, 1); picture(name + "_normal", n[:64, :64], False, True); o = np.zeros((64, 64, 3), F32); o[:] = (1, .96, 0); picture(name + "_orm", o, False, True)
TEX.update(velvet=tex_velvet, voile=tex_voile, sheet=tex_sheet, quilt=tex_quilt, tick=tex_tick, small=tex_small, garb=tex_garb, coat=tex_coat, rug=tex_rug, fray=tex_fray)
#@@TEXEND
#@@PIECES
# ==== flat patterns ===============================================================================================================
def cloth(name, w, d, cell, at, uvw, seed=1, rough=.0, cutf=None):      # a rectangle of cloth; at(x, y) -> where that point starts; uvw(x, y) -> picture. x, y from the middle
    nx, ny = max(2, round(w / cell)), max(2, round(d / cell)); P = []; U = []
    for j in range(ny + 1):
        for i in range(nx + 1): x, y = (i / nx - .5) * w, (j / ny - .5) * d; p = V(at(x, y)); p.z += rough * nz(x * 6 + seed, y * 6, seed * 1.7) + rough * .5 * nz(x * 15 + seed, y * 15, seed * 2.7); P.append(p); U.append(uvw(x, y))
    F = [(j * (nx + 1) + i, j * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i) for j in range(ny) for i in range(nx) if cutf is None or not cutf((i + .5) / nx - .5, (j + .5) / ny - .5)]; return mesh(name, P, F, U)
def dye(o, col, T=None, floor=None, reach=.22, deep=.30, extra_=None):      # hollows and colour into the points
    P = pts(o); N = attr(o, "nrm")[:, :3] * 2 - 1; a = hollow(P, N, T or tree([o]), reach, True, floor); a = deep + (1 - deep) * np.clip(a * 1.25, 0, 1); c = a[:, None] * np.asarray(col, F32)[None]
    if extra_ is not None: c = c * extra_(P)
    attr(o, "Color", np.concatenate([c, np.ones((len(P), 1), F32)], 1)); return o
def lay(o, name, n, col, m, floor=0., others=(), cull=False, reach=.22, extra_=None):      # settled cloth -> thinned, dyed, with its material
    T = tree([o] + list(others)); buried(o, T, floor) if cull else None; thin(o, n); dye(o, col, T, floor, reach, extra_=extra_); return mat(o, m)
def rx(a): return Matrix.Rotation(a, 4, 'X')
def ry(a): return Matrix.Rotation(a, 4, 'Y')
def rz(a): return Matrix.Rotation(a, 4, 'Z')
def tr(*p): return Matrix.Translation(V(p))
# ---- garments: a front and a back cut out of flat cloth and sewn round the edge -----------------------------------------------------
def resample(L, c): r = []; [r.append((V(L[i]).lerp(V(L[(i + 1) % len(L)]), k / n), n)) for i in range(len(L)) for n in [max(1, round((V(L[(i + 1) % len(L)]) - V(L[i])).length / c))] for k in range(n)]; return [p for p, _ in r]
def side_mesh(L, op, c, slit=None):      # L: corner points; op: which edges stay open -> points, triangles, which are sewn
    P = []; S = []
    for i in range(len(L)):
        a, b = V(L[i]), V(L[(i + 1) % len(L)]); n = max(1, round((b - a).length / c))
        for k in range(n): P.append(a.lerp(b, k / n)); S.append(not op[i] or k == 0 and not op[i - 1])
    m = len(P); E = [(i, (i + 1) % m) for i in range(m)]; sl = []
    if slit is not None:
        ht = [i for i in range(m) if abs(P[i].x) < 1e-6]; hi = max(ht, key=lambda i: P[i].y); lo = min(ht, key=lambda i: P[i].y); n = max(2, round((P[hi].y - P[lo].y) / c)); sl = [hi]
        for k in range(1, n): P.append(P[hi].lerp(P[lo], k / n)); S.append(False); E.append((sl[-1], len(P) - 1)); sl.append(len(P) - 1)
        E.append((sl[-1], lo)); sl.append(lo)
    q = np.array([(p.x, p.y) for p in P]); x0, y0 = q.min(0); x1, y1 = q.max(0); h = c * .866; j = 0; y = y0 + h * .5; B = q
    while y < y1:
        x = x0 + (.5 if j % 2 else 0) * c
        while x < x1:
            if ((B - (x, y)) ** 2).sum(1).min() > (c * .62) ** 2: P.append(V((x, y)))
            x += c
        y += h; j += 1
    vs, es, fs, ov, oe, of = geometry.delaunay_2d_cdt([V((p.x, p.y)) for p in P], E, [list(range(m))], 1, 1e-6)
    use = sorted({i for f in fs for i in f}); to = {i: k for k, i in enumerate(use)}      # points that fell outside the outline are left out
    return [tuple(vs[i]) for i in use], [tuple(to[i] for i in f) for f in fs], [any(o < len(S) and S[o] for o in ov[i]) for i in use], [to[i] for i in use if any(o in sl for o in ov[i])]
class Garment:
    def __init__(s, name, front, back, op, c=.0165, gap=.010, slit=False, cloth_=0, isle=None, coat=False):
        a = side_mesh(front, op, c, slit or None); b = side_mesh(back, op, c); s.name = name; s.G = {}; P = []; F = []; s.F = {}; key = {}; s.rest = []; s.isle = isle or (lambda x, z: (0, 0, 0)); s.cl = cloth_; s.coat = coat; bd = np.array([p for p, k in zip(a[0], a[2]) if k] or [(0, 0)])
        for sd, (vs, fs, sewn, sl) in ((-1, a), (1, b)):
            idx = []
            for (x, z), k in zip(vs, sewn):
                q = (round(x, 4), round(z, 4)); d = math.sqrt(((bd - (x, z)) ** 2).sum(1).min())
                if k and q in key: idx.append(key[q]); continue
                idx.append(len(P)); P.append((x, sd * gap * min(1., math.sqrt(d / .06)) if not k else 0, z)); s.rest.append((x, z))
                if k: key[q] = idx[-1]
            if sd == -1 and slit:      # open down the front: the points of the slit are doubled
                two = {}
                for i in sl: two[idx[i]] = len(P); x, y, z = P[idx[i]]; P[idx[i]] = (x - .002, y, z); P.append((x + .002, y - .003, z)); s.rest.append((x, z))
                fs2 = [tuple(two.get(idx[i], idx[i]) if sum(vs[k][0] for k in f) > 0 else idx[i] for i in f) for f in fs]
            else: fs2 = [tuple(idx[i] for i in f) for f in fs]
            fs2 = [f if sd == -1 else f[::-1] for f in fs2]; s.F[sd] = np.array(fs2); F += fs2
        U = []
        for f in F: cx = sum(s.rest[i][0] for i in f) / 3; cz = sum(s.rest[i][1] for i in f) / 3; [U.append(s.uv(*s.rest[i], cx, cz)) for i in f]
        s.o = mesh(name, P, F, U); s.rest = np.array(s.rest)
    def uv(s, x, z, cx=None, cz=None, w=GS - .024):      # the pattern laid on its square of cloth, each part along the grain
        dx, dz, a = s.isle(x if cx is None else cx, z if cz is None else cz); u, v = x - dx, z - dz; u, v = u * math.cos(a) - v * math.sin(a), u * math.sin(a) + v * math.cos(a); u, v = (.012 + abs((q + GS / 2 - .012 + w) % (2 * w) - w) for q in (u, v)); return ((s.cl % 2) * .5 + u / GS * .5, (s.cl // 2) * .5 + v / GS * .5)
    def drop(s, M, frames, stuff, pins=None, crumple=.03, seed=0, **k):
        g = k.pop("gather", 1.); P = np.array([M @ V((x * g, y + crumple * (nz(x * 5 + seed, z * 5, 1.) + .5 * nz(x * 11 + seed, z * 11, 5.)) + (1 - g) * .13 * math.sin(x * 40 + 5 * nz(x * 2, z * 2.5, seed)), z * (.5 + .5 * g))) for x, y, z in pts(s.o)]); put(s.o, P)
        if k.get("lift"): d = P[:, 2].min(); P[:, 2] += k["lift"] - d; put(s.o, P)
        k.pop("lift", None); s.o = soften(settle(s.o, frames, stuff, pins, **k)); s.P = pts(s.o); s.N = nors(s.o); return s
    def near(s, x, z, pin): d = ((s.rest - (x, z)) ** 2).sum(1); return [int(i) for i in np.argsort(d)[:pin]]
    def at(s, x, z, sd, off=0.):      # where a point of the flat pattern ended up
        T = s.F[sd]; a, b, c = (s.rest[T[:, i]] for i in range(3)); p = np.array((x, z)); v0, v1, v2 = b - a, c - a, p - a; den = v0[:, 0] * v1[:, 1] - v1[:, 0] * v0[:, 1]; den = np.where(np.abs(den) < 1e-12, 1e-12, den); l1 = (v2[:, 0] * v1[:, 1] - v1[:, 0] * v2[:, 1]) / den; l2 = (v0[:, 0] * v2[:, 1] - v2[:, 0] * v0[:, 1]) / den; l0 = 1 - l1 - l2; k = int(np.argmin(np.maximum(np.maximum(-l0, -l1), -l2))); w = np.array((l0[k], l1[k], l2[k])); i = T[k]; w = np.clip(w, -.6, 1.6); w /= w.sum(); n = (s.N[i] * np.clip(w, 0, 1)[:, None]).sum(0); n /= max(np.linalg.norm(n), 1e-6); return (s.P[i] * w[:, None]).sum(0) + n * off, n
    def patch(s, rows, sd, col, m, part=None, closed=False):      # a grid of (x, z, height over the cloth): bands, collars, pockets, cuffs
        P = []; U = []; N = []; nx = len(rows[0])
        for r in rows:
            for x, z, off in r: p, n = s.at(x, z, sd, off); P.append(p); N.append(n); U.append(s.uv(x, z, *(part or (None, None))))
        F = [(j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i) for j in range(len(rows) - 1) for i in range(nx - 1)]; o = mesh("p", P, F, U); n = nors(o); N = np.array(N); f = np.sign((n * N).sum(1)); f[f == 0] = 1; return extra("patch", P, F, U, col, m, n * f[:, None])
    def band(s, line, wide, sd, col, m, off=.0030, n=3, part=None, taper=None):      # a strip `wide` across, its edges turned down. line: points along it; to its left
        rows = []; L = [V(p) for p in line]
        for i, p in enumerate(L):
            t = (L[min(i + 1, len(L) - 1)] - L[max(i - 1, 0)]).normalized(); q = V((-t.y, t.x)); w = wide * (taper(i / (len(L) - 1)) if taper else 1); f = 0 if i in (0, len(L) - 1) else 1
            rows.append([(p.x + q.x * w * a, p.y + q.y * w * a, off * (b if n else 1) * (f if taper is None else 1)) for a, b in ((0, 0), (.04, 1), (.5, 1.1), (.96, 1), (1, 0))])
        return s.patch(rows, sd, col, m, part)
    def button(s, x, z, sd, r, col, m, off=.0035):
        p, n = s.at(x, z, sd, off); M = tr(*p) @ V(n).to_track_quat('Z', 'Y').to_matrix().to_4x4(); P, F = lathe([(r * .98, -.0012), (r, .0008), (r * .82, .0018), (r * .70, .0009), (.0, .0009)], 9, M); u = ((s.cl % 2) * .5 + .02, (s.cl // 2) * .5 + .02); return extra("button", P, F, [u] * len(P), col, m)
def lin(a, b, n): return [tuple(V(a).lerp(V(b), i / n)) for i in range(n + 1)]
def shirt(name, cl=0, chest=.28, L=.74, sl=.56, ang=52, wide=.115, cuff=.060, neck=.082, slit=True, tail=.05, hem=None, shoulder=.225, drop=.045, arm=.23, c=.0165, coat=False, gap=.010):
    a = math.radians(ang); d = V((math.cos(a), -math.sin(a))); q = V((math.sin(a), math.cos(a))); S = V((shoulder, -drop)); U = V((chest, -drop - arm)); top = S + d * sl; hem = hem or chest; mid = S.lerp(U, .5); bot = top - q * cuff * 2; k = 5
    R = [tuple(V((shoulder * 0 + neck, 0))), tuple(S), tuple(top), tuple(bot), tuple(U), (hem, -L)]; op = {0: 0, 1: 0, 2: 1, 3: 0, 4: 0}
    def loop(nk):      # right half outward and down, then the left half back up, then across the neck
        low = [(hem * .5, -L - tail), (0, -L - tail * .8), (-hem * .5, -L - tail)] if tail else [(0, -L)]; l = R + low + [(-x, z) for x, z in R[::-1]]; o = [0, 0, 1, 0, 0] + [1] * (len(low) + 1) + [0, 0, 1, 0, 0]; n = [(-neck * .72, -nk * .62), (0, -nk), (neck * .72, -nk * .62)]; return l + n, o + [1] * 4
    f, o1 = loop(neck * 1.05); b, o2 = loop(.014); isle = lambda x, z: (0, -L / 2, 0) if abs(x) < chest * .985 and z < -drop * .2 and abs(x) < S.x + (U.x - S.x) * min(1, max(0, (-z - drop) / arm)) + .001 else (math.copysign((S.x + top.x + U.x + bot.x) / 4, x), (S.y + top.y + U.y + bot.y) / 4, math.copysign(pi / 2 - a, x))
    g = Garment(name, f, b, o1, c, gap, slit, cl, isle, coat); g.k = dict(S=S, U=U, d=d, q=q, top=top, bot=bot, neck=neck, L=L, tail=tail, hem=hem, chest=chest); return g
def tailor(g, m, col, buttons=0, collar=.055, cuffs=.055, placket=.028, pocket=True, br=.0058, bcol=(.72, .68, .60, 1), lapel=0., flaps=False, first=.10, step=.092):      # what makes it a garment: band, buttons, collar, cuffs, pocket
    k = g.k; r = []; li = tuple(min(1., x * 1.06) for x in col[:3]) + (1,); nk = k["neck"]; L = k["L"] + k["tail"] * .8; z0 = -nk * 1.05
    if placket: r.append(g.band(lin((.001, z0 - .003), (.001, -L + .004), 26), placket, -1, li, m, .0030)); r.append(g.band(lin((-.001, -L + .004), (-.001, z0 - .003), 26), placket, -1, li, m, .0022))
    for i in range(buttons):
        if i not in (2,): r.append(g.button(placket * .5, z0 - first - i * step, -1, br, bcol, m, .0042))
    if collar:
        n = 9; T = [V((nk * math.cos(t) * 1.0, z0 * math.sin(t))) for t in np.linspace(.06, pi / 2 - .06, n)]
        for sg in (1, -1):      # two wings at the front, points down
            rows = []
            for i, p in enumerate(T):
                t = i / (n - 1); w = collar * (.95 + .55 * t ** 3) + (lapel * math.sin(pi * min(1, t * 1.05)) if lapel else 0); out = V((p.x * .55 + .02 + .35 * t * nk, p.y * .15 - .030 * (1 + 1.2 * t))).normalized(); rows.append([((p.x + out.x * w * a) * sg, p.y + out.y * w * a, h) for a, h in ((-.05, .001), (.0, .010), (.35, .011), (.92, .0065), (1., .003))])
            r.append(g.patch(rows, -1, li, m, (0, -.3)))
        rows = [[(x, -.014 * (1 - (x / nk) ** 2) - collar * a * 1.05 + .004, h) for a, h in ((-.05, .001), (.0, .010), (.4, .011), (.95, .006), (1., .002))] for x in np.linspace(-nk * 1.02, nk * 1.02, 11)]; r.append(g.patch(rows, 1, li, m, (0, -.3)))
    if lapel:      # turned back to the first button
        for sg in (1, -1):
            rows = []
            for i in range(9): t = i / 8; z = z0 - .01 - t * .25; w = .105 * (1 - t) ** .8 * (1 if t > .12 else .72) + .004; rows.append([(sg * (.003 + w * a), z + (.020 * a if t < .12 else 0), h) for a, h in ((0, .002), (.05, .009), (.5, .010), (.93, .008), (1, .002))])
            r.append(g.patch(rows, -1, li, m, (0, -.3)))
    if cuffs:
        for sg in (1, -1):
            for sd in (1, -1): a, b = k["top"], k["bot"]; e = (a - b).normalized(); rows = [[((b.x + (a.x - b.x) * t - k["d"].x * cuffs * w) * sg, b.y + (a.y - b.y) * t - k["d"].y * cuffs * w, h) for t in np.linspace(.01, .99, 7)] for w, h in ((-.01, .0005), (.02, .0030), (.5, .0034), (.96, .0030), (1., .0))]; r.append(g.patch(rows, sd, li, m, ((a.x + b.x) / 2 * sg, (a.y + b.y) / 2)))
    if pocket:
        for x0, z1, w, h in ([(-.155, -.26, .105, .12)] if not flaps else [(-.215, -.66, .150, .060), (.075, -.66, .150, .060)]): rows = [[(x0 + w * a, z1 - h * b, .0030 * ha * hb) for a, ha in ((0, 0), (.025, 1), (.35, 1.2), (.65, 1.2), (.975, 1), (1, 0))] for b, hb in ((0, 0), (.03, 1), (.33, 1.2), (.66, 1.2), (.97, 1), (1, 0))]; r.append(g.patch(rows, -1, li, m, (0, -.3)))
    return r
def trousers(name, cl=2, waist=.205, hip=.255, L=1.02, leg=.115, knee=.13, c=.0165):
    R = [(waist, 0), (hip, -.20), (.045 + 2 * knee, -.55), (.055 + 2 * leg, -L), (.055, -L), (.030, -.55), (0, -.30)]; l = R + [(-x, z) for x, z in R[:-1][::-1]]; o = [0, 0, 0, 1, 0, 0] + [0, 0, 1, 0, 0, 0] + [1]; g = Garment(name, l, l, o[:len(l) - 1] + [1], c, .010, False, cl, lambda x, z: (math.copysign(.17, x) if z < -.30 else math.copysign(.10, x), -.35 if z > -.58 else -.72, 0)); g.k = dict(waist=waist, L=L, leg=leg); return g
def tailor_trousers(g, m, col):
    r = []; li = tuple(min(1., x * 1.05) for x in col[:3]) + (1,); w = g.k["waist"]
    for sd in (1, -1): r.append(g.band(lin((w - .004, -.001), (-w + .004, -.001), 14), .040, sd, li, m, .0030))      # waistband
    for x in (-.13, -.05, .06, .14):
        for sd in (1, -1): r.append(g.band(lin((x, -.046), (x, .003), 3), .010, sd, li, m, .0052))
    r.append(g.band(lin((.0, -.042), (.0, -.20), 6), .035, -1, li, m, .0026)); r.append(g.button(.018, -.021, -1, .0085, (.30, .26, .20, 1), m, .0060))
    for sg in (1, -1): r.append(g.band([(sg * .12, -.045), (sg * .165, -.10), (sg * .215, -.155)][::sg], .010, -1, li, m, .0024)); r.append(g.band(lin((sg * .11 + .055, -.115), (sg * .11 - .055, -.115), 4), .012, 1, li, m, .0024))
    L, lg = g.k["L"], g.k["leg"]
    for sg in (1, -1):
        for sd in (1, -1): r.append(g.band(lin((sg * .055 if sg < 0 else .055 + 2 * lg, -L + .001), ((-.055 - 2 * lg) if sg < 0 else .055, -L + .001), 6)[::-1], .040, sd, li, m, .0028, part=(sg * .17, -.9)))
    return r
def finish(g, extras, n, col, m, others=(), floor=0., cull=True, hem=.0018, reach=.20):      # fold garment and trimmings into thin, dyed pieces
    o = g.o; T = tree([o] + list(others) + [e for e in extras if e]); hm = None; attr(o, "nrm", nors(o) * .5 + .5); attr(o, "Color", np.tile(np.array((*col[:3], 1.), F32), (len(o.data.vertices), 1))); buried(o, T, floor) if cull else None; ex = []
    for e in extras:
        if e: e.data.materials.clear(); mat(e, m); buried(e, T, floor) if cull else None; ex.append(e) if len(e.data.polygons) else gone(e)
    thin(o, n); mat(o, m); dye(o, col[:3], T, floor, reach)
    for e in ex: dye(e, attr(e, "Color")[0, :3], T, floor, reach)
    if hem: r = edges_true(g, o); hm = binding(o, hem, m, lambda t, a: ((g.cl % 2) * .5 + .03 + t % .4, (g.cl // 2) * .5 + .03 + a * .004), sel=r, sides=2)
    return [o] + ex + ([hm] if hm else [])
def edges_true(g, o):      # only edges that were open in the pattern, not those left where buried cloth was taken out
    bm = bmesh.new(); me = g.o.data; P = g.P; cnt = {}
    for sd in (-1, 1):
        for f in g.F[sd]:
            for a, b in ((f[0], f[1]), (f[1], f[2]), (f[2], f[0])): k = (min(a, b), max(a, b)); cnt[k] = cnt.get(k, 0) + 1
    e = {i for k, v in cnt.items() if v == 1 for i in k}; bm.free(); from mathutils.kdtree import KDTree
    if not e: return np.zeros(len(o.data.vertices))
    kd = KDTree(len(e)); [kd.insert(V(P[i]), i) for i in e]; kd.balance(); return np.array([1. if kd.find(v.co)[2] < .010 else 0. for v in o.data.vertices])
WARD = {"blue": (0, (.36, .44, .53)), "cream": (0, (.80, .74, .61)), "rust": (1, (.50, .25, .17)), "green": (1, (.24, .35, .29)), "grey": (2, (.42, .41, .40)), "brown": (2, (.42, .34, .25)), "print": (3, (.86, .86, .86)), "white": (0, (.76, .74, .68)), "navy": (2, (.20, .23, .31))}
def wear(kind, colour, i):      # one garment by name, before it falls
    cl, col = WARD[colour]; col = (*col, 1.); m = "own_cloth_garb"
    if kind == "shirt": g = shirt("g%d" % i, cl); return g, lambda: tailor(g, m, col, 7), col, m, "cotton"
    if kind == "cardigan": g = shirt("g%d" % i, cl, .29, .64, .54, 55, .13, .062, .085, True, 0, .27); return g, lambda: tailor(g, m, col, 5, 0, .07, .034, False, .0095, (.30, .22, .15, 1), step=.105) + [g.band(lin((s * .27 if s < 0 else .27, -.64), (0 if s > 0 else -.0, -.64), 8)[::1 if s < 0 else -1], .06, -1, col, m, .0026) for s in (1, -1)], col, m, "knit"
    if kind == "vest": g = shirt("g%d" % i, cl, .25, .70, .16, 38, .1, .085, .095, False, 0, .25); return g, lambda: tailor(g, m, col, 0, 0, .022, 0, False), col, m, "cotton"
    if kind == "frock": g = shirt("g%d" % i, cl, .235, 1.02, .20, 40, .1, .080, .085, False, 0, .43, .195); return g, lambda: tailor(g, m, col, 0, .062, .030, 0, False) + [g.band(lin((.232, -.44), (-.232, -.44), 12), .032, sd, tuple(c * .92 for c in col[:3]) + (1,), m, .0030) for sd in (1, -1)] + [g.button(0, -.12 - .055 * q, -1, .006, (.8, .76, .66, 1), m) for q in range(5)], col, m, "cotton"
    g = trousers("g%d" % i, cl); return g, lambda: tailor_trousers(g, m, col), col, m, "wool" if cl == 2 else "cotton"
def heap(name, items, seed, tri, spread, extra_things=None):      # clothes let go one after another, each lying on those before
    r = random.Random(seed); fl = floor(); L = []; body = []
    for i, (kind, colour, x, y, turn, tilt, h) in enumerate(items):
        g, sew, col, m, st = wear(kind, colour, i); M = tr(x, y, 0) @ rz(math.radians(turn)) @ rx(math.radians(tilt)) @ tr(0, 0, .40); g.drop(M, (62 if abs(tilt) < 60 else 52) + (34 if i > 2 else 0), st, None, .045, seed + i * 3.3, gather=.80 if i == len(items) - 1 else .62, lift=.012 + max([pts(b).max(0)[2] for b in body] or [0]) * .9 + h, gap=.004, quality=5); solid(g.o, .0035, 45); body.append(g.o); L.append((g, sew, col, m, tri[i]))
    gone(fl); out = [];
    for b in body: b.modifiers.clear()
    ob = [g.o.copy() for g, *_ in L]; T_ = []
    for b in ob: b.data = b.data.copy(); link(b)
    for i, (g, sew, col, m, t) in enumerate(L): out += finish(g, sew(), t, col, m, [b for j, b in enumerate(ob) if j != i])
    gone(ob); return done(name, out + (extra_things() if extra_things else []), .0015)
@piece("clothes_heap_a")
def f(n): return heap(n, [("trousers", "grey", .04, .10, 70, 30, 0), ("shirt", "cream", -.10, -.02, 200, 34, .02), ("cardigan", "rust", .14, -.08, 20, -48, .02), ("shirt", "blue", .0, .02, 335, -72, .02)], 3, (500, 700, 950, 1600), .3)
@piece("clothes_heap_b")
def f(n): return heap(n, [("frock", "print", .02, .08, 30, 30, 0), ("vest", "cream", -.10, -.06, 160, 34, .02), ("cardigan", "green", .04, .0, 330, -70, .02)], 9, (1900, 900, 2000), .22)
@piece("clothes_heap_c")
def f(n):
    def hanger(): L = [(.0, 0, .10), (.018, 0, .115), (.0, 0, .135), (-.02, 0, .115), (-.004, 0, .07), (0, 0, .045), (.20, 0, -.03), (.205, 0, -.04), (-.205, 0, -.04), (-.20, 0, -.03), (0, 0, .045)]; M = tr(.52, -.34, .012) @ rz(.7) @ rx(-pi / 2 + .04); P, F, U = tube([M @ V(p) for p in L], .0016, 6); return [extra("hanger", P, F, U, (.42, .40, .36, 1), "iron_rust")]
    return heap(n, [("trousers", "brown", -.18, .10, 100, 34, 0), ("shirt", "white", .24, .14, 330, 30, 0), ("cardigan", "green", -.14, -.22, 200, -40, .02), ("frock", "print", .16, -.12, 60, -48, .02), ("shirt", "blue", -.02, .0, 150, -72, .02)], 17, (300, 400, 600, 800, 1150), .45, hanger)
# ---- coats on a hook: origin at the hook, wall towards +Y ---------------------------------------------------------------------------
def wall(): return solid(cube((-1.5, .018, -2.6), (1.5, .4, .6)), .004, 12)
def hook():      # a cast double hook on its plate
    P = []; g = [tube([(0, .014, .012), (0, -.010, .010), (0, -.034, -.006), (0, -.040, -.022), (0, -.052, -.024), (0, -.060, -.008)], lambda t: .0052 - .0012 * t, 7), tube([(0, .014, .030), (0, -.02, .044), (0, -.058, .062), (0, -.075, .085)], lambda t: .0055 - .001 * t, 7)]; a, f = lathe([(0, -.006), (.0085, -.003), (.0085, .004), (0, .008)], 8, tr(0, -.075, .088)); g.append((a, f, [(0, 0)] * len(a))); q = cube((-.012, .012, -.035), (.012, .019, .060), .003); g.append(([v.co.copy() for v in q.data.vertices], [tuple(p.vertices) for p in q.data.polygons], [(0, 0)] * len(q.data.vertices))); gone(q); a, f, u = cat(*g); return extra("hook", a, f, u, (1, 1, 1, 1), "iron")
def coat(name, cl, col, L, stuff, seed, n, buttons, lapel, hem, dx=0., sl=.62, lining=(.62, .52, .42)):
    w = wall(); g = shirt(name + "_s", cl, .285, L, sl, 68, .16, .078, .078, True, 0, hem, .225, .05, .27, .0165, True, .022); m = "own_cloth_coat"; pn = [i for i in range(len(g.rest)) if g.rest[i][1] > -.026 and abs(g.rest[i][0] - dx) < .022]; P = pts(g.o); bk = [i for i in pn if P[i][1] >= 0][:8] or pn[:6]; o0 = P[bk].mean(0)
    M = tr(-dx, -.034 - o0[1], -.018 - o0[2]); g.drop(M, 90, stuff, bk, .012, seed, gap=.006, wind=(1.5, .5, 40), quality=6); gone(w); c = (*col, 1.); ex = tailor(g, m, c, buttons, .070, .0, .03, True, .0135, (.16, .12, .09, 1), lapel, True, .30, .115)
    p = [V(g.P[bk].mean(0)) + V((s_ * .035, .004, -.030)) for s_ in (-1, 1)]; a, f, u = tube([p[0], p[0].lerp(V((0, -.036, -.010)), .75), V((0, -.038, -.0155)), p[1].lerp(V((0, -.036, -.010)), .75), p[1]], .0032, 6); lp = extra("loop", a, f, [(.55 + x % .1, .55) for x, _ in u], (.8, .7, .6, 1), m); r = finish(g, ex, n, c, m, (), None, False, .0032, .16); return done(name, r + [lp, hook()])
@piece("coat_a")
def f(n): return coat(n, 0, (.50, .47, .44), 1.10, "melton", 4, 4600, 3, .03, .335)
@piece("coat_b")
def f(n): return coat(n, 1, (.86, .80, .74), .98, "wool", 11, 4200, 3, .012, .36, .03, .57)
@piece("towel_hung")
def f(n):
    w = wall(); W, H = .46, .84; at = lambda x, y: (x, -.040 - .006 * math.sin(x * 2 * pi / .155 + .6) * min(1., (H / 2 - y) * 5), y - H / 2 - .016)      # by the tape in the middle of its short side: the corners sink, the folds run down from the hook
    o = cloth(n, W, H, .013, at, lambda x, y: ((4 + (x / W + .5) * 460) / 2048, (760 + (.5 - y / H) * 870) / 2048), 3); R = [(x, y) for y in np.linspace(-H / 2, H / 2, round(H / .013) + 1) for x in np.linspace(-W / 2, W / 2, round(W / .013) + 1)]; pn = [i for i, (x, y) in enumerate(R) if abs(x) < .018 and y > H / 2 - .020]
    o = settle(o, 130, "towel", pn, True, .005); gone(w); soften(o, 3); lay(o, n, 2700, (1, 1, 1), "own_cloth_small", None, reach=.14); return done(n, [o, binding(o, .0016, "own_cloth_small", lambda t, a: ((20 + t % .3 * 400) / 2048, 772 / 2048), sides=2), hook()])
# ---- rags ------------------------------------------------------------------------------------------------------------------------
def under(a, b, gap):      # wherever the lower cloth would show through the one on top of it, it gives way
    t = tree([b]); P = pts(a)
    for i, p in enumerate(P):
        h = t.ray_cast(V((p[0], p[1], -.05)), V((0, 0, 1)), 1.)
        if h[0] is not None and p[2] < h[0].z + .05: P[i, 2] = max(.0012, min(p[2], h[0].z - gap))
    put(a, P)
def rag(name, k, seed, tilt=30, turn=0, at=(0, 0), h=0., under=()):
    fl = floor(); M = tr(*at, h) @ rz(turn) @ rx(math.radians(tilt)); w = .42; f = lambda x, y: M @ V((x, .02 * math.sin(x * 40 + seed), y + .24)); o = cloth(name, w, w, .0115, f, lambda x, y: ((476 + k * 428 + (x / w + .5) * 420) / 2048, (760 + (y / w + .5) * 420) / 2048), seed, .035); o = settle(o, 55, "rag", None, True, .004); gone(fl); return o
def ragged(o, col, others=(), n=1500): soften(o, 1); lay(o, o.name, n, (1, 1, 1), "own_cloth_small", 0., others, reach=.12); return [o, fray(o, "fine", .0065, col=None if col is None else (*col, 1.), per=.42)]
@piece("rag_a")
def f(n): return done(n, ragged(rag(n, 0, 3, 40), (.66, .60, .48)), .001)
@piece("rag_b")
def f(n):      # wrung out and left
    fl = floor(); w = .42; T = 2.6
    def at(x, y): a = y / w * T * pi; r = .055 * (1 - .3 * abs(y) / w); t = x / w * 2 * pi * .9; return ((r + .02 * math.sin(3 * t)) * math.cos(t + a), y * .94, .085 + (r * .75) * math.sin(t + a))
    o = cloth(n, w, w, .0115, at, lambda x, y: ((904 + (x / w + .5) * 420) / 2048, (760 + (y / w + .5) * 420) / 2048), 5, .012); o = settle(o, 45, "rag", None, True, .004); gone(fl); return done(n, ragged(o, (.42, .13, .10)), .001)
@piece("rag_c")
def f(n): a = rag("ra", 0, 21, 62, .4); solid(a, .008, 40); b = rag("rb", 2, 8, 35, 2.1, (.07, .05), .07); a.modifiers.clear(); under(a, b, .006); T = [b.copy()]; link(T[0]); T[0].data = b.data.copy(); r = ragged(b, (.36, .43, .52), [a], 1500) + ragged(a, (.66, .60, .48), T, 1100); gone(T); return done(n, r, .001)
# ---- bedding: origin at the foot of the mattress (its underside), head towards +Y ------------------------------------------------------
MW, ML, MH = .86, 1.86, .150
def bed_top(x, y):      # the lie of the mattress: hollow down the middle, tufts drawn in, soft shoulders
    e = min(MW / 2 - abs(x), ML / 2 - abs(y)); z = MH + .010 * nz(x * 5, y * 5, 2) + .006 * nz(x * 13, y * 13, 3) - .030 * math.exp(-(x / .24) ** 2 - ((y + .05) / .62) ** 2) - .008 * (1 - ss(0, .05, e)); return z
def mattress(sag=.018):
    nx, ny = 52, 112; R = .055; P = []; F = []; U = []
    def sq(x, y):      # a rectangle with round corners
        ex, ey = max(0, abs(x) - (MW / 2 - R)), max(0, abs(y) - (ML / 2 - R)); d = math.hypot(ex, ey); k = max(ex, ey) / d if d > 1e-9 else 1; return (x if ex <= 0 else math.copysign(MW / 2 - R + ex * k, x), y if ey <= 0 else math.copysign(ML / 2 - R + ey * k, y))
    lowf = lambda x, y: -sag * (1 - (2 * x / MW) ** 2) * (1 - (2 * y / ML) ** 4)
    for j in range(ny + 1):
        for i in range(nx + 1):
            x, y = (i / nx - .5) * MW, (j / ny - .5) * ML; z = bed_top(x, y); u, v = x + MW / 2, y + ML / 2
            for a, b in TUFTS: d = math.hypot(u - a, v - b); z -= .024 * math.exp(-(d / .022) ** 2) + .011 * math.exp(-(d / .070) ** 2)
            X, Y = sq(x, y); P.append((X, Y, z + lowf(x, y))); U.append(((6 + u / .86 * 903) / 2048, (6 + v / 1.86 * 1953) / 2048))
    F = [(j * (nx + 1) + i, j * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i) for j in range(ny) for i in range(nx)]; top = mesh("top", P, F, U); return top, sq, lowf
@piece("mattress")
def f(n):
    top, sq, lowf = mattress(); T0 = tree([top]); thin(top, 3300); m = "own_cloth_tick"; per = []
    for a, b, c in (((-1, -1), (1, -1), 16), ((1, -1), (1, 1), 34), ((1, 1), (-1, 1), 16), ((-1, 1), (-1, -1), 34)): per += [((a[0] + (b[0] - a[0]) * i / c) * MW / 2, (a[1] + (b[1] - a[1]) * i / c) * ML / 2) for i in range(c)]
    k = len(per); P = []; U = []; F = []; s = 0.; per.append(per[0]); S = []
    for i, p in enumerate(per): s += math.dist(p, per[i - 1]) if i else 0; S.append(s)
    lv = [(1., .0), (.86, .004), (.62, .010), (.38, .010), (.14, .004), (0., .0)]
    for i, (x, y) in enumerate(per):
        X, Y = sq(x, y); r = V((X, Y)); nrm = V((X / MW * ML, Y)).normalized() if False else V((X - max(-MW / 2 + .055, min(MW / 2 - .055, X)), Y - max(-ML / 2 + .055, min(ML / 2 - .055, Y)))).normalized(); zt = bed_top(x, y) + lowf(x, y); s = S[i]; q = s % 3.72; q = q if q < 1.86 else 3.72 - q
        for t, b in lv: b += .003 * nz(s * 7, t * 3, 4); P.append((X + nrm.x * b, Y + nrm.y * b, zt * t)); U.append(((1836 + 6 + t * 188) / 2048, (6 + q / 1.86 * 1950) / 2048))
    w = len(lv); F = [(i * w + j, i * w + j + 1, (i + 1) * w + j + 1, (i + 1) * w + j) for i in range(k) for j in range(w - 1)]; side = extra("side", P, F, U, (1, 1, 1, 1), m); parts = [mat(top, m), side]
    for t, lift in ((1., -.002), (0., .006)):      # the rolled edge, top and bottom, stitched every 12 mm
        L = [];
        for x, y in per[:-1]: X, Y = sq(x, y); L.append((X * 1.004, Y * 1.002, (bed_top(x, y) + lowf(x, y)) * t + lift))
        a, f_, u = tube(L, .0105, 7, closed=True); parts.append(extra("roll", a, f_, [((1842 + v * 60) / 2048, (6 + (x_ % 1.8) / 1.86 * 1950) / 2048) for x_, v in u], (.96, .95, .93, 1), m))
    g = [((i / 10 - .5) * MW * .985, (j / 18 - .5) * ML * .99) for j in range(19) for i in range(11)]; parts.append(extra("under", [(*sq(x, y), lowf(x, y)) for x, y in g], [(j * 11 + i, (j + 1) * 11 + i, (j + 1) * 11 + i + 1, j * 11 + i + 1) for j in range(18) for i in range(10)], [((918 + (x / MW + .5) * 890) / 2048, (6 + (y / ML + .5) * 1950) / 2048) for x, y in g], (.9, .88, .84, 1), m)); T = tree(parts); [dye(p, attr(p, "Color")[0, :3] if p.data.attributes.get("Color") else (1, 1, 1), T, -.02, .10, .45) for p in parts]; return done(n, parts)
def bedstead(z=-.485):      # what the bedding must fall clear of: the iron frame round the mattress
    b = model("old_bed_frame", 9000, .006)
    for o in b: o.data.transform(tr(0, 0, z))
    t, sq, lo = mattress(); s = cube((-MW / 2 + .012, -ML / 2 + .012, .0), (MW / 2 - .012, ML / 2 - .012, MH - .012), .04); return b + [solid(t, .004, 45), solid(s, .004, 45), solid(cube((-3, -3, z - .3), (3, 3, z)), .003, 50)]
SH = lambda x0, y0: lambda x, y: ((x0 + x) / 2.4, (y0 + y) / 2.4)
QU = lambda x0, y0: lambda x, y: ((x0 + x) / 2.2, (y0 + y) / 2.2)
def turned(p, c, ang, r, z, base):      # a sheet lying flat, its far part thrown back over itself round a soft roll
    n = V((math.cos(ang), math.sin(ang))); s = (V(p) - V(c)).dot(n); q = V(p) - n * s
    if s <= 0: return (p[0], p[1], base + .0 * s)
    t = s / r
    if t < pi: k = r * math.sin(t); h = r * (1 - math.cos(t))
    else: k = -(s - pi * r); h = 2 * r
    return (q.x + n.x * k, q.y + n.y * k, base + h)
@piece("bed_sheet")
def f(n):      # slept in, then pulled towards one corner
    b = bedstead(); W, H = 1.42, 2.02; k = .88; at = lambda x, y: (x * k + .03 + .03 * math.sin(y * 5), y * .93 - .03, .185 + .016 * math.sin((x * .9 + y * .45) * 38 + 2 * nz(x * 3, y * 3, 1)) + .02 * nz(x * 4, y * 4, 9)); o = cloth(n, W, H, .0145, at, SH(.72, 1.35), 4, .010); P = pts(o); nx = round(W / .0145) + 1; pn = [i for i in range(len(P)) if math.hypot(P[i][0] - .30, P[i][1] + .55) < .035]; to = P.copy(); to[pn] = P[pn] + np.array((.17, -.22, -.028)); o = settle(o, 85, "cotton", pn, True, .004, None, to, 40); gone(b); lay(o, n, 7600, (1, 1, 1), "own_cloth_sheet", None, [], reach=.14); return done(n, [o, binding(o, .0014, "own_cloth_sheet", lambda t, a: ((.03 + t % .9), .004 + a * .003), sides=2)])
def quilt(name, W, H, at, uvw, frames, n, col=(1, 1, 1), cell=.0175, wind=None, rough=.012, others=(), stuff="quilt", floor=None):
    o = cloth(name, W, H, cell, at, uvw, 3, rough); o = settle(o, frames, stuff, None, True, .008, wind); return o
def bound(o, n, others=(), floor=None): lay(o, o.name, n, (1, 1, 1), "own_cloth_quilt", floor, others, reach=.18); return [o, binding(o, .0048, "own_cloth_quilt", lambda t, a: ((.05 + t % 2.0) / 2.2, .0012 + a * .0035), sides=3)]
@piece("bed_tangle")
def f(n):      # quilt flung back off a sheet, one corner trailing
    b = bedstead(); k = .92; s = cloth("ts", 1.30, 1.90, .0165, lambda x, y: (x * k, y * .95 - .02, .180 + .012 * math.sin((x + y * .3) * 34 + 2 * nz(x * 3, y * 3, 1))), SH(1.6, 1.35), 6, .010); s = settle(s, 50, "cotton", None, True, .004); solid(s, .005, 40)
    f_ = lambda x, y: turned((x * .97 + .10, y * .97 - .28), (0, .02), math.radians(68), .058, 0, .245 + .020 * math.sin((x * .8 - y) * 9)); q = quilt("tq", 1.50, 1.90, f_, QU(.85, 1.05), 85, 0); s.modifiers.clear(); gone(b); r = bound(q, 5200, [s]); lay(s, "ts", 2600, (1, 1, 1), "own_cloth_sheet", None, [q], reach=.14); return done(n, r + [s, binding(s, .0014, "own_cloth_sheet", lambda t, a: ((.03 + t % .9), .004 + a * .003), sides=2)])
@piece("bed_tangle_wide")
def f(n):      # over the Gothic bed as it stands: origin on the floor in the middle of that bed
    b = model("GothicBed_01", 16000, .006) + [floor()]; f_ = lambda x, y: turned((x * .97 - .06, y * .97 - .30), (0, -.05), math.radians(108), .062, 0, .56 + .020 * math.sin((x * .8 + y) * 8)); q = quilt("wq", 1.90, 1.95, f_, QU(1.1, 1.1), 95, 0, cell=.0185); gone(b); return done(n, bound(q, 7600))
@piece("quilt")
def f(n):      # drawn up over the mattress by somebody who cared
    b = bedstead(); q = quilt("qq", 1.16, 1.74, lambda x, y: (x * .985, y * .985 - .10, .185 + .006 * math.sin((x + y * .2) * 22)), QU(.85, 1.1), 60, 0, rough=.014); gone(b); return done(n, bound(q, 5600))
def stuffed(name, W, H, isl, seed, full, hem=0., n=2300):      # a slumped feather pillow: filled, sat on, slack at the seams
    c = .012; nx, ny = round(W / c), round(H / c); P = []; F = []; U = []; idx = {}; r = random.Random(seed); dent = (r.uniform(-.05, .05), r.uniform(-.04, .06))
    def z(x, y):
        a, b = min(1, abs(2 * x / W)), min(1, abs(2 * y / H)) if y < 0 or not hem else min(1, max(0, 2 * y / (H - 2 * hem))); q = max(0, 1 - a ** 3.2) * max(0, 1 - b ** 3.2); t = full * q ** .46; t *= 1 - .42 * math.exp(-((x - dent[0]) / .15) ** 2 - ((y - dent[1]) / .13) ** 2); return t * (1 + .16 * nz(x * 6 + seed, y * 6, 1))
    def puck(x, y):      # creases run in from the seam, deepest at the corners
        a, b = W / 2 - abs(x), H / 2 - abs(y); d = min(a, b); al = y if a < b else x; cr = math.exp(-math.hypot(a, b) / .10); return (math.sin(al * 2 * pi / .045 + 5 * nz(al * 14, seed, 2)) * math.exp(-((d - .035) / .035) ** 2) * (.0035 + .006 * cr)) + .0045 * abs(nz(x * 14 + seed, y * 14, 3)) * min(1, d / .04)
    for sd in (0, 1):
        for j in range(ny + 1):
            for i in range(nx + 1):
                x, y = (i / nx - .5) * W, (j / ny - .5) * H; e = i in (0, nx) or j == 0 or (j == ny and not hem)
                if e and sd: idx[(1, i, j)] = idx[(0, i, j)]; continue
                t = z(x, y); rim = min(W / 2 - abs(x), H / 2 - abs(y)); pull = 1 - .055 * (t / max(full, .01)); X = x * (1 - .06 * (1 - (2 * y / H) ** 2) * abs(2 * x / W) ** 5); Y = y * (1 - .05 * (1 - (2 * x / W) ** 2) * abs(2 * y / H) ** 5) if not (hem and y > 0) else y; idx[(sd, i, j)] = len(P)
                ez = .010 + .010 * abs(nz(x * 7, y * 7, seed)) + .012 * (max(abs(2 * x / W), 0) * max(abs(2 * y / H), 0)) ** 6; low = max(.0015, ez * max(0, 1 - rim / .035)); P.append((X, Y, low + t + puck(x, y) * min(1, t / .02 + .2) * (1 - ss(H / 2 - hem - .05, H / 2 - hem, y) if hem else 1) + (.003 if hem and y > H / 2 - hem else 0) if sd == 0 else low))
        for j in range(ny):
            for i in range(nx): f_ = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]; f_ = f_ if sd == 0 else f_[::-1]; F.append(tuple(idx[(sd, a, b)] for a, b in f_)); x0, y0, w, h = isl[sd]; U += [((x0 + a / nx * w) / 2048, (y0 + b / ny * h) / 2048) for a, b in f_]
    o = mesh(name, P, F, U); o.data.shade_smooth(); T = tree([o]); thin(o, n); dye(o, (1, 1, 1), T, 0., .12, .5); mat(o, "own_cloth_small"); P = pts(o); return o
@piece("pillow_a")
def f(n):
    o = stuffed(n, .66, .49, [(2, 4, 510, 660), (516, 4, 510, 660)], 3, .088); me = o.data; r = [o]; W, H = .66, .49      # length runs along X: turn the picture with it
    a = np.empty(len(me.loops) * 2, F32); me.uv_layers[0].data.foreach_get("uv", a); a = a.reshape(-1, 2) * 2048; k = a[:, 0] >= 513; x0 = np.where(k, 516, 2); u, v = (a[:, 0] - x0) / 510, (a[:, 1] - 4) / 660; a = np.stack([x0 + v * 510, 4 + u * 660], 1) / 2048; me.uv_layers[0].data.foreach_set("uv", a.astype(F32).ravel())
    L = [];      # the seam: a corded ridge
    for i in range(60): t = i / 60 * 4; s = int(t); f_ = t - s; x, y = [(-1 + 2 * f_, -1), (1, -1 + 2 * f_), (1 - 2 * f_, 1), (-1, 1 - 2 * f_)][s]; L.append(V((x * W / 2 * (1 - .06 * (1 - y * y) * abs(x) ** 5), y * H / 2 * (1 - .05 * (1 - x * x) * abs(y) ** 5), .02)))
    T = tree([o]); L2 = [T.find_nearest(p)[0] for p in L]; P, F, U = tube(L2, .0030, 5, closed=True); r.append(extra("cord", P, F, [((10 + x % .5 * 900) / 2048, 14 / 2048) for x, _ in U], (.9, .88, .84, 1), "own_cloth_small")); return done(n, r, 0.)
@piece("pillow_b")
def f(n):
    o = stuffed(n, .49, .72, [(1032, 4, 510, 740), (1542, 4, 506, 740)], 8, .080, .085); return done(n, [turn90(o), binding(o, .0016, "own_cloth_small", lambda t, a: ((1060 + t % .4 * 900) / 2048, 730 / 2048), sides=2)], 0.)
def turn90(o):      # length along X, like the pillow it replaces
    n = attr(o, "nrm"); v = n[:, :3] * 2 - 1; v = np.stack([-v[:, 1], v[:, 0], v[:, 2]], 1); attr(o, "nrm", v * .5 + .5); P = pts(o); put(o, np.stack([-P[:, 1], P[:, 0], P[:, 2]], 1)); return o
@piece("blanket_heap")
def f(n):      # a sheet and a wool blanket dragged off a bed and let go
    fl = floor(); L = [solid(cube((-.36, -.02, .0), (-.14, .16, .13), .05), .008), solid(cube((.04, -.16, .0), (.26, .06, .19), .06), .008)]      # what lies bunched up inside, not seen
    def g(M, k, a, l, z):      # already drawn together into long soft folds, low over the floor
        def at(x, y): b = y * 1.1; r = 1 / 1.1; X = x * k; return M @ V(((r + X) * math.cos(b) - r, (r + X) * math.sin(b), z + a * math.sin(x * 2 * pi / l + 1.3 * nz(y * 1.3, 3.3, k * 7))))
        return at
    s = cloth("bs", 1.00, 1.05, .0175, g(tr(-.20, .06, 0) @ rz(.35), .52, .064, .25, .24), SH(.8, 1.0), 5, .004); s = soften(settle(s, 80, "fallen", None, True, .006), 4); solid(s, .010, 40)
    q = cloth("bq", 1.08, 1.25, .0185, g(tr(.17, -.03, 0) @ rz(-.75), .48, .078, .27, .42), lambda x, y: (.004 + (x / 1.08 + .5) * .492, .504 + (y / 1.25 + .5) * .492), 9, .004); q = soften(settle(q, 100, "woollen", None, True, .007, quality=7), 4); s.modifiers.clear(); gone(fl, L); T = [s.copy()]; T[0].data = s.data.copy(); link(T[0]); under(s, q, .004); lay(q, "bq", 4200, (1, 1, 1), "own_cloth_coat", 0., T, reach=.2); lay(s, "bs", 1500, (1, 1, 1), "own_cloth_sheet", 0., [q], reach=.16); gone(T)
    return done(n, [q, binding(q, .0035, "own_cloth_coat", lambda t, a: (.02 + t % 1.4 / 1.5 * .5 * .9, .503 + a * .006), sides=3), s, binding(s, .0014, "own_cloth_sheet", lambda t, a: ((.03 + t % .9), .004 + a * .003), sides=2)], .001)
# ---- dust sheets: origin on the floor, the furniture underneath stands as it does in its own file ---------------------------------------
def sheeted(name, things, W, H, at, z, frames, n, cell, uvw, drag=0.):
    fl = floor(); o = cloth(name, W, H, cell, lambda x, y: (at[0] + x * math.cos(at[2]) - y * math.sin(at[2]), at[1] + x * math.sin(at[2]) + y * math.cos(at[2]), z + .02 * nz(x * 3, y * 3, 2)), uvw, 7, .008); o = settle(o, frames, "linen", None, True, .0055, None, quality=6); gone(fl, things); lay(o, name, n, (1, 1, 1), "own_cloth_sheet", 0., reach=.25); return done(name, [o, binding(o, .0016, "own_cloth_sheet", lambda t, a: ((.03 + t % .9), .004 + a * .003), sides=2)], .001)
@piece("sheeted_chair")
def f(n): return sheeted(n, model("ArmChair_01", 7000, .008), 2.25, 2.40, (.02, .06, .07), 1.13, 125, 8600, .0165, SH(1.2, 1.2))
@piece("sheet_drop")
def f(n): return sheeted(n, [solid(cube((-.27, -.21, .0), (.27, .21, .52), .02), .008), solid(cube((-.20, -.10, .52), (.06, .12, .70), .03), .008)], 1.62, 1.55, (.02, .0, .22), .76, 95, 6000, .0165, SH(1.55, 1.5))
# ---- the carpet ------------------------------------------------------------------------------------------------------------------
@piece("rug")
def f(n):
    nx, ny = 54, 80; P = []; U = []
    for j in range(ny + 1):
        for i in range(nx + 1):
            u, v = i / nx, j / ny; x, y = (u - .5) * 2, (v - .5) * 3; e = min(1 - abs(x), 1.5 - abs(y)); z = .0062; b = .5 + .5 * math.sin(pi * y / 3 + 1.2 * nz(y * .7, 1.)); x += .012 * nz(y * 1.3, 4.) * abs(x); y += .016 * nz(x * 1.5, 7.) * abs(y) / 1.5
            for c, w, h, a, l in ((-.62, .055, .014, .25, .5), (.35, .045, .010, -.35, .4), (1.02, .060, .013, .15, .45)): t = (y - c - a * x) / w; z += h * math.exp(-t * t) * math.exp(-((x - .4 * a * 3) / l) ** 2)
            z += .0035 * max(0, nz(x * 2, y * 2, 5)); q = (x - .80) + (y - 1.27); q = max(0, q)      # the corner somebody's boot turned up
            if q > 0: r = .055; t = q / 1.414 / r; k = (r * math.sin(min(t, 2.6)) - r * t) / 1.414; x += k; y += k; z += r * (1 - math.cos(min(t, 2.6)))
            P.append((x, y, z)); U.append((u, v))
    F = [(j * (nx + 1) + i, j * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i) for j in range(ny) for i in range(nx)]; o = mesh(n, P, F, U); thin(o, 3600); T = tree([o]); dye(o, (1, 1, 1), T, 0., .06, .6); mat(o, "own_cloth_rug"); Q = pts(o); a = np.empty(len(o.data.loops) * 2, F32); o.data.uv_layers[0].data.foreach_get("uv", a); vi = np.empty(len(o.data.loops), np.int32); o.data.loops.foreach_get("vertex_index", vi); V_ = np.zeros(len(Q)); V_[vi] = a.reshape(-1, 2)[:, 1]
    ends = ((V_ < .002) | (V_ > .998)).astype(float); fr = fray(o, "fringe", .085, ends, (1.02, .92, .74, 1), per=1.02); p = pts(fr); k = np.arange(len(p)) % 2 == 1; p[k, 2] = .0022 + .5 * np.maximum(p[k, 2] - .008, 0); put(fr, p); return done(n, [o, binding(o, .0052, "own_cloth_rug", lambda t, a: (.004 + a * .004, t % 3 / 3), sides=3), fr])
#@@PIECESEND
# ---- put together ----------------------------------------------------------------------------------------------------------------
def keep(n, o):
    o.name = n; o.data.name = n; bpy.data.libraries.write(f"{CACHE}/{n}.blend", {o}, fake_user=True); bpy.data.objects.remove(o)
def picture(name, a, png=False, raw=False, q=92):
    h, w = a.shape[:2]; im = bpy.data.images.new(name, w, h, alpha=a.shape[2] == 4); im.colorspace_settings.name = 'Non-Color' if raw else 'sRGB'; o = np.ones((h, w, 4), F32); o[..., :a.shape[2]] = np.clip(a, 0, 1); im.pixels.foreach_set(o.ravel()); im.file_format = 'PNG' if png else 'JPEG'; f = f"{CACHE}/{name}.{'png' if png else 'jpg'}"; im.filepath_raw = f; im.save() if png else im.save(quality=q); bpy.data.images.remove(im)
if __name__ == "__main__":
    for n in TEX:
        if ("tex:" + n) in ONLY or not ONLY and not os.path.exists(f"{CACHE}/{n}_albedo.jpg") and not os.path.exists(f"{CACHE}/{n}_albedo.png"): t = time.time(); TEX[n](n); print("TEX %s %.0fs" % (n, time.time() - t), flush=True)
    for n in PIECES:
        if n in ONLY or not ONLY and not os.path.exists(f"{CACHE}/{n}.blend"): t = time.time(); random.seed(n); keep(n, PIECES[n](n)); print("  %s %.0fs" % (n, time.time() - t), flush=True)
    if OUT == "-": sys.exit(0)
    for c in (bpy.data.objects, bpy.data.meshes, bpy.data.materials, bpy.data.images): [c.remove(o) for o in list(c)]
    for n in PIECES:
        with bpy.data.libraries.load(f"{CACHE}/{n}.blend") as (a, b): b.objects = [n]
        o = b.objects[0]; link(o); o.location = (0, 0, 0)
        for i, m in enumerate(o.data.materials): o.data.materials[i] = bpy.data.materials.get(m.name.split(".")[0]) or m      # one material for all who use it
    for m in list(bpy.data.materials):
        if m.users == 0: bpy.data.materials.remove(m); continue
        if not m.name.startswith("own_cloth_"): continue
        m.use_backface_culling = False; k = m.name[10:]; nt = m.node_tree; nt.nodes.clear(); N = lambda t: nt.nodes.new("ShaderNode" + t); L = nt.links.new; out = N("OutputMaterial"); bs = N("BsdfPrincipled"); L(bs.outputs[0], out.inputs[0]); T = {}
        for q in ("albedo", "normal", "orm"): f = next(f"{CACHE}/{k}_{q}.{e}" for e in ("png", "jpg") if os.path.exists(f"{CACHE}/{k}_{q}.{e}")); T[q] = N("TexImage"); T[q].image = bpy.data.images.load(f); T[q].image.name = k + "_" + q; T[q].image.colorspace_settings.name = 'sRGB' if q == "albedo" else 'Non-Color'
        nm = N("NormalMap"); sp = N("SeparateColor"); L(T["albedo"].outputs[0], bs.inputs["Base Color"]); L(T["normal"].outputs[0], nm.inputs["Color"]); L(nm.outputs[0], bs.inputs["Normal"]); L(T["orm"].outputs[0], sp.inputs[0]); L(sp.outputs[1], bs.inputs["Roughness"]); L(sp.outputs[2], bs.inputs["Metallic"])
        if k == "fray": L(T["albedo"].outputs[1], bs.inputs["Alpha"])
    bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', export_yup=True, export_apply=False, export_tangents=False, export_image_format='AUTO', export_attributes=False, export_vertex_color='ACTIVE', export_all_vertex_colors=False, export_extras=False)
    d = open(OUT, "rb").read(); n = struct.unpack("<I", d[12:16])[0]; j = json.loads(d[20:20 + n])      # what the exporter has no words for: occlusion in the red channel, cut-out threads, both sides
    for m in j["materials"]:
        if not m["name"].startswith("own_cloth_"): continue
        m["occlusionTexture"] = {"index": m["pbrMetallicRoughness"]["metallicRoughnessTexture"]["index"]}; m["doubleSided"] = True; m.pop("alphaMode", None)
        if m["name"].endswith("fray"): m["alphaMode"] = "MASK"; m["alphaCutoff"] = .5
    t = json.dumps(j, separators=(",", ":")).encode(); t += b" " * (-len(t) % 4); b = d[20 + n:]; open(OUT, "wb").write(struct.pack("<III", 0x46546C67, 2, 20 + len(t) + len(b)) + struct.pack("<II", len(t), 0x4E4F534A) + t + b); print("GLB %.1f MB, %d pieces" % (os.path.getsize(OUT) / 1e6, len(PIECES)))
