"""Simulated cloth: dust sheets over furniture, heaps of clothes, slept-in bedding, coats on hooks. -> game/assets/kit/kit3.glb
blender -b --factory-startup -P tools/blender/build_cloth.py"""
import bpy, math, random, pathlib, time
from mathutils import Vector, noise
R = pathlib.Path(__file__).resolve().parents[2]; bpy.ops.wm.read_factory_settings(use_empty=True); random.seed(11); SC = bpy.context.scene; SC.frame_end = 400
KEEP = []
def mat(n): return bpy.data.materials.get(n) or bpy.data.materials.new(n)
def link(o): bpy.context.collection.objects.link(o); return o
def grid(name, w, d, nx, ny, m, z=1.5, at=(0, 0), rot=0., squash=1., bump=0., seed=0):
    V = []; F = []; c, s = math.cos(rot), math.sin(rot)
    for j in range(ny + 1):
        for i in range(nx + 1):
            x = (i / nx - .5) * w; y = (j / ny - .5) * d; n = noise.noise(Vector((x * 2.2 + seed, y * 2.2, seed * .7))); x2, y2 = x * squash, y * squash
            V.append((at[0] + x2 * c - y2 * s, at[1] + x2 * s + y2 * c, z + n * bump))
    for j in range(ny):
        for i in range(nx): a = j * (nx + 1) + i; F.append((a, a + 1, a + nx + 2, a + nx + 1))
    me = bpy.data.meshes.new(name); me.from_pydata(V, [], F); uv = me.uv_layers.new(name="UVMap")
    for l in me.loops: k = l.vertex_index; uv.data[l.index].uv = ((k % (nx + 1)) / nx * w, (k // (nx + 1)) / ny * d)
    me.materials.append(mat(m)); return link(bpy.data.objects.new(name, me))
def solid(o, th=.012, fric=25.):
    c = o.modifiers.new("col", "COLLISION"); o.collision.thickness_outer = th; o.collision.cloth_friction = fric; return o
def cube(c, d):
    bpy.ops.mesh.primitive_cube_add(size=1, location=c); o = bpy.context.object; o.scale = d; bpy.ops.object.transform_apply(location=False, rotation=False); return o
def ball(c, r, sq=1.):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, segments=16, ring_count=10, location=c); o = bpy.context.object; o.scale = (1, 1, sq); return o
def model(n):
    b = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=str(R / f"game/assets/models/{n}/{n}.gltf")); new = [o for o in bpy.data.objects if o not in b]; ms = [o for o in new if o.type == "MESH"]
    for o in ms: solid(o, .02)
    return new
def sim(o, frames, stiff=6., quality=5, mass=.25, pins=None, pressure=None, selfc=False, damp=5.):
    m = o.modifiers.new("cloth", "CLOTH"); s = m.settings; s.quality = quality; s.mass = mass; s.tension_stiffness = 15; s.compression_stiffness = 15; s.shear_stiffness = 5; s.bending_stiffness = stiff * .1; s.air_damping = damp * .3; s.tension_damping = 8; m.collision_settings.distance_min = .008; m.collision_settings.collision_quality = 3
    if pins: g = o.vertex_groups.new(name="pin"); g.add(pins, 1., "REPLACE"); s.vertex_group_mass = "pin"
    if pressure: s.use_pressure = True; s.uniform_pressure_force = pressure
    if selfc: m.collision_settings.use_self_collision = True; m.collision_settings.self_distance_min = .006
    m.point_cache.frame_start = 1; m.point_cache.frame_end = frames
    for f in range(1, frames + 1): SC.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); o.modifiers.clear(); o.data = me; SC.frame_set(1)
    for p in me.polygons: p.use_smooth = True
    return o
def smooth(o, lv=1):
    m = o.modifiers.new("s", "SUBSURF"); m.levels = lv; m.render_levels = lv; dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); o.modifiers.clear(); o.data = me
    for p in me.polygons: p.use_smooth = True
def join(name, objs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1: bpy.ops.object.join()
    o = bpy.context.object; o.name = name; o.data.name = name; bpy.ops.object.transform_apply(location=True, rotation=True, scale=True); KEEP.append(o); print("%-18s %6d tris" % (name, sum(len(p.vertices) - 2 for p in o.data.polygons)), flush=True); return o
def clear(l):
    for o in list(l):
        if o.name in bpy.data.objects: bpy.data.objects.remove(o, do_unlink=True)
def floor(): return solid(cube((0, 0, -.1), (8, 8, .2)), .008, 40)
T = time.time(); fl = floor()
# ---- dust sheets
for name, src, w, d, z in (("sheeted_sofa", "sofa_03", 4.0, 2.7, 1.25), ("sheeted_chair", "ArmChair_01", 2.35, 2.35, 1.2), ("sheeted_table", "painted_wooden_table", 3.7, 2.6, 1.05)):
    b = model(src); n = 74; o = grid(name, w, d, n, int(n * d / w), "cloth_sheet", z, (0, .05), random.uniform(-.08, .08), 1., .03, 3); sim(o, 95, 4., 6); clear(b); join(name, [o])
# ---- slept-in and stripped beds: origin on the floor under a mattress whose top is at .19 (the kit mattress)
for name, bw, bl, m, sq, rot, off in (("bed_tangle", .92, 1.88, "cloth_quilt", .70, .5, (.05, -.15)), ("bed_sheet", .92, 1.88, "cloth_linen", .84, .12, (0, .05)), ("bed_tangle_wide", 1.5, 1.95, "cloth_quilt", .76, .3, (.1, -.2))):
    b = solid(cube((0, 0, .095), (bw, bl, .19)), .01, 40); lumps = [solid(ball((random.uniform(-.25, .25), random.uniform(-.5, .5), .2), random.uniform(.10, .17), .7)) for _ in range(3)]
    o = grid(name, 1.7 if bw < 1 else 2.3, 2.1, 56, 62, m, .62, off, rot, sq, .22, len(name)); sim(o, 70, 3., 5); clear([b] + lumps); join(name, [o])
# ---- clothes and rags
COL = ["cloth_a", "cloth_b", "cloth_c", "cloth_d", "cloth_e", "cloth_linen"]
def heap(name, n, spread, cols, size=(.62, .95)):
    parts = []; core = [solid(ball((random.uniform(-spread, spread) * .5, random.uniform(-spread, spread) * .5, .02), random.uniform(.10, .16), .7)) for _ in range(2 + n // 3)]
    for i in range(n):
        a = random.random() * 6.28; r = spread * math.sqrt(random.random()); o = grid("c%d" % i, random.uniform(*size), random.uniform(*size), 22, 22, cols[i % len(cols)], .42 + i * .035, (math.cos(a) * r, math.sin(a) * r), random.random() * 6.28, random.uniform(.55, .8), .26, i * 3.1 + len(name)); sim(o, 44, 2.5, 4); solid(o, .006, 40); parts.append(o)
    for o in parts: o.modifiers.clear(); smooth(o)
    clear(core); join(name, parts)
heap("clothes_heap_a", 7, .30, ["cloth_a", "cloth_linen", "cloth_b", "cloth_c"]); heap("clothes_heap_b", 5, .22, ["cloth_d", "cloth_e", "cloth_linen"]); heap("clothes_heap_c", 9, .48, ["cloth_c", "cloth_a", "cloth_e", "cloth_linen", "cloth_d"]); heap("rag_a", 1, .0, ["cloth_linen"]); heap("rag_b", 1, .0, ["cloth_b"]); heap("rag_c", 2, .1, ["cloth_e", "cloth_a"])
heap("blanket_heap", 3, .2, ["cloth_quilt", "cloth_linen", "cloth_d"], (1.3, 1.7))
# ---- things hung on a hook: origin at the hook, +Y (Godot -Z) is the wall
clear([fl]); wall = solid(cube((0, .1, -.8), (3, .16, 3)), .01, 10)
for name, w, h, m in (("coat_a", .95, 1.15, "cloth_c"), ("coat_b", .8, 1.05, "cloth_a"), ("towel_hung", .45, .8, "cloth_linen")):
    nx, ny = 34, 42; o = grid(name, w, h, nx, ny, m, 0, (0, 0), 0, 1., .0, 1)
    for v in o.data.vertices: x, y = v.co.x, v.co.y; t = (h * .5 - y) / h; v.co = Vector((x * (.24 + .3 * t), -.035 - .05 * math.cos(x / w * 14) * (.5 + t), y - h * .5))
    top = [ny * (nx + 1) + i for i in range(nx + 1) if abs(i - nx / 2) < 10]; sim(o, 55, 4., 5, pins=top); join(name, [o])
clear([wall])
for o in list(bpy.data.objects):
    if o not in KEEP: bpy.data.objects.remove(o, do_unlink=True)
bpy.ops.export_scene.gltf(filepath=str(R / "game/assets/kit/kit3.glb"), export_format="GLB", export_materials="EXPORT", export_yup=True, export_animations=False); print("done %.0fs" % (time.time() - T))
