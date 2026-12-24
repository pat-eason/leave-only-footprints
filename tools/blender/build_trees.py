"""Bare late-autumn trees and thickets -> game/assets/kit/trees.glb.  blender -b -P tools/blender/build_trees.py"""
import bpy, math, random, pathlib, numpy as np
from mathutils import Vector, Quaternion
R = pathlib.Path(__file__).resolve().parents[2]; bpy.ops.wm.read_factory_settings(use_empty=True)
mat = bpy.data.materials.new("bark"); mat.use_nodes = True
def build(name, seed, h, r0, depth, spread, trunkless=False, minr=.004):
    rnd = random.Random(seed); V = []; F = []; UV = []
    def ring(p, d, r, n, v):
        a = d.orthogonal().normalized(); b = d.cross(a); i0 = len(V)
        for k in range(n + 1):
            t = 2 * math.pi * k / n; V.append(p + (a * math.cos(t) + b * math.sin(t)) * r); UV.append((k / n * max(1, round(r * 8)), v))
        return i0
    def limb(p, d, L, r, lv):
        n = [9, 6, 5, 4, 3, 3][min(lv, 5)]; seg = max(2, int(L / [.55, .5, .4, .35, .3, .3][min(lv, 5)])); v = 0.; prev = ring(p, d, r * (1.35 if lv == 0 else 1), n, 0); kids = []
        for s in range(1, seg + 1):
            t = s / seg; w = .13 if lv == 0 else .22; d = (d + Vector((rnd.gauss(0, w), rnd.gauss(0, w), rnd.gauss(0, w * .6) + (.05 if lv < 3 else -.02)))).normalized(); p = p + d * (L / seg); rr = max(minr, r * (1 - t * (.55 if lv == 0 else .8))); v += L / seg / 1.2
            cur = ring(p, d, rr, n, v)
            for k in range(n): F.append((prev + k, prev + k + 1, cur + k + 1, cur + k))
            prev = cur
            if t > (.32 if lv == 0 else .15): kids.append((p.copy(), d.copy(), rr, t))
        if lv >= depth: return
        cnt = [9, 6, 5, 4, 3][min(lv, 4)]
        for j in range(cnt):
            q, dd, rr, t = kids[min(len(kids) - 1, int((j + rnd.random()) / cnt * len(kids)))]; ax = dd.orthogonal().normalized(); ax.rotate(Quaternion(dd, rnd.random() * 6.283 + j * 2.4)); nd = dd.copy(); nd.rotate(Quaternion(ax, spread * rnd.uniform(.7, 1.3)))
            limb(q, nd, L * rnd.uniform(.38, .62) * (1.15 - t * .45), rr * rnd.uniform(.45, .7), lv + 1)
    if trunkless:
        for i in range(9): a = i * 2.4; limb(Vector((math.cos(a) * .25, math.sin(a) * .25, -.1)), Vector((math.cos(a) * .5, math.sin(a) * .5, 1)).normalized(), h * rnd.uniform(.6, 1), r0, 2)
    else: limb(Vector((0, 0, -.25)), Vector((rnd.gauss(0, .04), rnd.gauss(0, .04), 1)).normalized(), h * .72, r0, 0)
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in V], [], F); uv = me.uv_layers.new(name="UVMap")
    li = np.zeros(len(me.loops), int); me.loops.foreach_get("vertex_index", li); uv.data.foreach_set("uv", np.array(UV)[li].ravel()); me.materials.append(mat); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); me.update()
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o); print(name, len(F) * 2, "tris")
build("tree_0", 3, 12.5, .24, 4, .75); build("tree_1", 8, 10.5, .19, 4, .85); build("tree_2", 21, 14.5, .30, 4, .65); build("tree_3", 34, 7.5, .11, 3, .8); build("tree_dead", 55, 8.5, .27, 2, .9)
build("thicket_0", 5, 1.9, .012, 4, .6, True, .0025); build("thicket_1", 6, 1.3, .010, 4, .8, True, .0025)
bpy.ops.export_scene.gltf(filepath=str(R / "game/assets/kit/trees.glb"), export_format="GLB", export_materials="EXPORT", export_yup=True)
