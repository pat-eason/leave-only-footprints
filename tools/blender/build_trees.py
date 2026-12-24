"""Trees (bare and in leaf) and thickets -> game/assets/kit/trees.glb.  blender -b -P tools/blender/build_trees.py"""
import bpy, math, random, pathlib, numpy as np
from mathutils import Vector, Quaternion
R = pathlib.Path(__file__).resolve().parents[2]; bpy.ops.wm.read_factory_settings(use_empty=True)
mat = bpy.data.materials.new("bark"); mat.use_nodes = True
LM = {k: bpy.data.materials.new(k) for k in ("leaf_beech", "leaf_maple")}
def build(name, seed, h, r0, depth, spread, trunkless=False, minr=.004, leaf=None, card=1.25):
    rnd = random.Random(seed); V = []; F = []; UV = []; tips = []
    def ring(p, d, r, n, v):
        a = d.orthogonal().normalized(); b = d.cross(a); i0 = len(V)
        for k in range(n + 1):
            t = 2 * math.pi * k / n; V.append(p + (a * math.cos(t) + b * math.sin(t)) * r); UV.append((k / n * max(1, round(r * 8)), v))
        return i0
    def limb(p, d, L, r, lv):
        n = ([8, 5, 3, 3] if leaf else [9, 6, 5, 4, 3, 3])[min(lv, 3 if leaf else 5)]; seg = max(2, int(L / [.55, .5, .4, .35, .3, .3][min(lv, 5)])); v = 0.; prev = ring(p, d, r * (1.35 if lv == 0 else 1), n, 0); kids = []
        for s in range(1, seg + 1):
            t = s / seg; w = .13 if lv == 0 else .22; d = (d + Vector((rnd.gauss(0, w), rnd.gauss(0, w), rnd.gauss(0, w * .6) + (.05 if lv < 3 else -.02)))).normalized(); p = p + d * (L / seg); rr = max(minr, r * (1 - t * (.55 if lv == 0 else .8))); v += L / seg / 1.2
            cur = ring(p, d, rr, n, v)
            for k in range(n): F.append((prev + k, prev + k + 1, cur + k + 1, cur + k))
            prev = cur
            if leaf and lv >= depth - 1 and (s == seg or rnd.random() < .9): tips.append((p.copy(), d.copy(), .7 + .5 * rnd.random()))
            if t > (.32 if lv == 0 else .15): kids.append((p.copy(), d.copy(), rr, t))
        if lv >= depth: return
        cnt = [9, 6, 5, 4, 3][min(lv, 4)]
        for j in range(cnt):
            q, dd, rr, t = kids[min(len(kids) - 1, int((j + rnd.random()) / cnt * len(kids)))]; ax = dd.orthogonal().normalized(); ax.rotate(Quaternion(dd, rnd.random() * 6.283 + j * 2.4)); nd = dd.copy(); nd.rotate(Quaternion(ax, spread * rnd.uniform(.7, 1.3)))
            limb(q, nd, L * rnd.uniform(.38, .62) * (1.15 - t * .45), rr * rnd.uniform(.45, .7), lv + 1)
    if trunkless:
        for i in range(9): a = i * 2.4; limb(Vector((math.cos(a) * .25, math.sin(a) * .25, -.1)), Vector((math.cos(a) * .5, math.sin(a) * .5, 1)).normalized(), h * rnd.uniform(.6, 1), r0, 2)
    else: limb(Vector((0, 0, -.25)), Vector((rnd.gauss(0, .04), rnd.gauss(0, .04), 1)).normalized(), h * .72, r0, 0)
    nb = len(F); N = {}
    if tips:       # sprays of leaves on the outer twigs, lit as one soft volume
        c = sum((t[0] for t in tips), Vector()) / len(tips)
        for p, d, s in tips:
            d = (d + Vector((0, 0, -.25)) + Vector((rnd.gauss(0, .3), rnd.gauss(0, .3), rnd.gauss(0, .2)))).normalized(); a = d.orthogonal().normalized(); a.rotate(Quaternion(d, rnd.random() * 6.283)); w = card * s; b = p - d * w * .18; i0 = len(V)
            for u, v in ((-.5, 0), (.5, 0), (.5, 1), (-.5, 1)): V.append(b + a * (u * w) + d * (v * w)); UV.append((u + .5, v)); q = V[-1] - c; N[len(V) - 1] = (q.normalized() + Vector((0, 0, .35))).normalized()
            F.append((i0, i0 + 1, i0 + 2, i0 + 3))
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in V], [], F); uv = me.uv_layers.new(name="UVMap")
    li = np.zeros(len(me.loops), int); me.loops.foreach_get("vertex_index", li); uv.data.foreach_set("uv", np.array(UV)[li].ravel()); me.materials.append(mat); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); me.update()
    if tips: me.materials.append(LM[leaf]); me.polygons.foreach_set("material_index", [0] * nb + [1] * (len(F) - nb)); vn = [tuple(v.normal) for v in me.vertices]; me.normals_split_custom_set_from_vertices([tuple(N[i]) if i in N else vn[i] for i in range(len(vn))])
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o); print(name, len(F) * 2, "tris")
build("tree_0", 3, 12.5, .24, 4, .75); build("tree_1", 8, 10.5, .19, 4, .85); build("tree_2", 21, 14.5, .30, 4, .65); build("tree_3", 34, 7.5, .11, 3, .8); build("tree_dead", 55, 8.5, .27, 2, .9)
build("beech_0", 3, 12.5, .24, 3, .75, leaf="leaf_beech", card=1.0); build("beech_1", 8, 10.0, .19, 3, .85, leaf="leaf_beech", card=.95); build("beech_2", 21, 15., .32, 3, .65, leaf="leaf_beech", card=1.2); build("maple_0", 34, 9.0, .15, 3, .8, leaf="leaf_maple", card=.9); build("maple_1", 40, 13., .26, 3, .75, leaf="leaf_maple", card=1.15)
build("sapling_0", 61, 3.4, .03, 2, .8, leaf="leaf_beech", card=.75); build("sapling_1", 62, 2.4, .022, 2, .9, leaf="leaf_maple", card=.6); build("bush_0", 64, 2.0, .014, 3, .7, True, .003, leaf="leaf_beech", card=.6)
build("thicket_0", 5, 1.9, .012, 4, .6, True, .0025); build("thicket_1", 6, 1.3, .010, 4, .8, True, .0025)
bpy.ops.export_scene.gltf(filepath=str(R / "game/assets/kit/trees.glb"), export_format="GLB", export_materials="EXPORT", export_yup=True)
