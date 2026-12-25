"""Second half of tools/bake_light.sh. Path-traces the exported stage with Cycles.
blender -b --factory-startup -P bake_light.py -- <dir> [samples] [pages, e.g. 0,2 | probes]
For every texel: light arriving from four directions (straight on, and three tilted ones) -> one flat term and one directional term,
which is what the engine needs to light a normal map. The sun itself is drawn live in the game, so only its bounce is traced here."""
import bpy, sys, json, time, os
import numpy as np
D, *rest = sys.argv[sys.argv.index("--") + 1:]
SPP = int(rest[0]) if rest else 96; WHICH = rest[1] if len(rest) > 1 else "all"
J = json.load(open(D + "/scene.json")); PAGE = J["page"]
def rd(n, t, c): return np.fromfile(f"{D}/{n}.bin", t).reshape(-1, c) if c > 1 else np.fromfile(f"{D}/{n}.bin", t)
v = rd("v", "f4", 3); n = rd("n", "f4", 3); uv = rd("u", "f4", 2); pg = rd("p", "u1", 1); kd = rd("k", "u1", 1); al = rd("a", "f4", 3); probe = rd("probe", "f4", 3)
def B(a): a = np.asarray(a, "f4").reshape(-1, 3); return np.stack([a[:, 0], -a[:, 2], a[:, 1]], 1)      # y-up -> z-up
sc = bpy.context.scene
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
sc.render.engine = "CYCLES"; cy = sc.cycles; pr = bpy.context.preferences.addons["cycles"].preferences; pr.compute_device_type = "METAL"; pr.get_devices()
for d in pr.devices: d.use = d.type == "METAL"
cy.device = "GPU"; cy.samples = SPP; cy.use_adaptive_sampling = False; cy.max_bounces = 10; cy.diffuse_bounces = 7; cy.transparent_max_bounces = 12; cy.transmission_bounces = 6; cy.caustics_reflective = cy.caustics_refractive = False
cy.sample_clamp_indirect = 2.0; cy.use_light_tree = True
def tree(name):
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); return m, t, t.nodes.new("ShaderNodeOutputMaterial")
TILT = []
def lit():      # diffuse, coloured per triangle. On the texel being measured the normal is swung to the chosen direction
    m, t, out = tree("lit"); N = t.nodes; L = t.links; d = N.new("ShaderNodeBsdfDiffuse"); at = N.new("ShaderNodeAttribute"); at.attribute_name = "alb"; L.new(at.outputs["Color"], d.inputs["Color"]); L.new(d.outputs[0], out.inputs[0])
    g = N.new("ShaderNodeNewGeometry"); nn = g.outputs["Normal"]
    def vm(op, a, b=None):
        q = N.new("ShaderNodeVectorMath"); q.operation = op
        for i, x in enumerate([a, b]):
            if x is None: continue
            if hasattr(x, "node"): L.new(x, q.inputs[i])
            else: q.inputs[i].default_value = x
        return q.outputs[0]
    def scale(a, s): q = N.new("ShaderNodeVectorMath"); q.operation = "SCALE"; L.new(a, q.inputs[0]); q.inputs["Scale"].default_value = s; return q
    T = vm("NORMALIZE", vm("CROSS_PRODUCT", nn, (0.2672612, 0.5345225, 0.8017837))); Bt = vm("CROSS_PRODUCT", nn, T)
    a, b, c = scale(nn, 1.0), scale(T, 0.0), scale(Bt, 0.0); TILT.append((a, b, c))
    s = vm("NORMALIZE", vm("ADD", vm("ADD", a.outputs[0], b.outputs[0]), c.outputs[0]))
    lp = N.new("ShaderNodeLightPath"); mx = N.new("ShaderNodeMix"); mx.data_type = "VECTOR"; lt = N.new("ShaderNodeMath"); lt.operation = "LESS_THAN"; L.new(lp.outputs["Ray Depth"], lt.inputs[0]); lt.inputs[1].default_value = 0.5
    L.new(lt.outputs[0], mx.inputs["Factor"]); V = [i for i in mx.inputs if i.type == "VECTOR"]; L.new(nn, V[-2]); L.new(s, V[-1]); L.new([o for o in mx.outputs if o.type == "VECTOR"][0], d.inputs["Normal"]); return m
def soft(name, clear, through, col):      # glass and cloth: some light straight through, some scattered through, the rest stopped
    m, t, out = tree(name); N = t.nodes; L = t.links; a = N.new("ShaderNodeBsdfTransparent"); a.inputs[0].default_value = (*[clear * c for c in col], 1); b = N.new("ShaderNodeBsdfTranslucent"); b.inputs[0].default_value = (*[through * c for c in col], 1); s = N.new("ShaderNodeAddShader"); L.new(a.outputs[0], s.inputs[0]); L.new(b.outputs[0], s.inputs[1]); L.new(s.outputs[0], out.inputs[0]); return m
MATS = [lit(), soft("glass", .66, .22, (1, .97, .90)), soft("sheer", .22, .38, (1, .93, .80)), soft("heavy", .0, .05, (1, .7, .6)), soft("leaf", .42, .12, (.75, .95, .5))]
def mesh(name, V, Nr, UV, kind, alb):
    k = len(V) // 3; me = bpy.data.meshes.new(name); me.vertices.add(len(V)); me.vertices.foreach_set("co", B(V).ravel()); me.loops.add(len(V)); me.loops.foreach_set("vertex_index", np.arange(len(V), dtype="i4")); me.polygons.add(k); me.polygons.foreach_set("loop_start", np.arange(0, len(V), 3, dtype="i4"))
    for m in MATS: me.materials.append(m)
    me.polygons.foreach_set("material_index", kind.astype("i4")); me.polygons.foreach_set("use_smooth", np.ones(k, "?"))
    l = me.uv_layers.new(name="lm"); l.data.foreach_set("uv", np.stack([UV[:, 0], 1 - UV[:, 1]], 1).astype("f4").ravel()); a = me.attributes.new("alb", "FLOAT_COLOR", "FACE"); a.data.foreach_set("color", np.concatenate([np.clip(alb, 0, .82), np.ones((k, 1), "f4")], 1).astype("f4").ravel())
    me.update(calc_edges=True); me.normals_split_custom_set(B(Nr)); o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); return o
t0 = time.time(); ob = {}
for p in sorted(set(pg.tolist())):
    f = np.nonzero(pg == p)[0]; i = (f[:, None] * 3 + np.arange(3)).ravel(); ob[p] = mesh(f"page{p}", v[i], n[i], uv[i], kd[f], al[f])
# a probe is a two-centimetre cube: each face records the light arriving from its side
PS = 6; COL = PAGE // (PS * 6) if True else 0; pv, pn, pu = [], [], []; DIRS = np.array([[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]], "f4")
for i, c in enumerate(probe):
    for k, d in enumerate(DIRS):
        a = np.roll(np.abs(d), 1); b = np.cross(d, a); x = ((i % COL) * 6 + k) * PS; y = (i // COL) * PS; q = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
        for j in (0, 1, 2, 0, 2, 3): u, w = q[j]; pv.append(c + (d + a * u + b * w) * .01); pn.append(d); pu.append(((x + PS * (.5 + .5 * u)) / PAGE, (y + PS * (.5 + .5 * w)) / PAGE))
pv, pn, pu = (np.array(x, "f4") for x in (pv, pn, pu)); ob["probes"] = mesh("probes", pv, pn, pu, np.zeros(len(pv) // 3), np.full((len(pv) // 3, 3), .3, "f4"))
# sky: the real one, averaged round the compass and with the sun's glare taken out, so only its overcast glow is left
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; bg = w.node_tree.nodes["Background"]
if J["outdoor"]:
    im = bpy.data.images.load(J["sky"]); W, H = im.size; px = np.empty(W * H * 4, "f4"); im.pixels.foreach_get(px); px = px.reshape(H, W, 4)[:, :, :3]; row = np.median(px, 1) * .5 + np.clip(px, 0, np.median(px) * 6).mean(1) * .5; row[:H // 2] = row[H // 2] * .35
    row = row * np.array([.93, 1.0, 1.09], "f4")      # open sky is a cool light: beside it the sun patches read as warm
    s = bpy.data.images.new("sky", 8, H, float_buffer=True); s.pixels.foreach_set(np.concatenate([np.repeat(row[:, None], 8, 1), np.ones((H, 8, 1), "f4")], 2).astype("f4").ravel()); e = w.node_tree.nodes.new("ShaderNodeTexEnvironment"); e.image = s; w.node_tree.links.new(e.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = J["sky_e"]; w.cycles.sampling_method = "MANUAL"; w.cycles.sample_map_resolution = 256
    print("sky zenith", row[-1], "horizon", row[H // 2 + 4])
else: bg.inputs[0].default_value = (0, 0, 0, 1)
from mathutils import Vector, Matrix
for q in J["windows"]:      # portals tell the tracer where daylight can get in
    l = bpy.data.lights.new("p", "AREA"); l.shape = "RECTANGLE"; l.size = q["w"]; l.size_y = q["h"]; l.cycles.is_portal = True; o = bpy.data.objects.new("p", l); sc.collection.objects.link(o); N = Vector(B(q["n"])[0].tolist()); U = Vector(B(q["u"])[0].tolist()); Z = -N; Y = Z.cross(U); p = Vector(B(q["p"])[0].tolist()) - N * (q["ext"] + .03); o.matrix_world = Matrix((U, Y, Z)).transposed().to_4x4(); o.location = p
sun = None
if J["sun"]:
    l = bpy.data.lights.new("sun", "SUN"); l.energy = J["sun"]["e"] * np.pi; l.color = J["sun"]["c"]; l.angle = .02; sun = bpy.data.objects.new("sun", l); sc.collection.objects.link(sun); sun.rotation_mode = "QUATERNION"; sun.rotation_quaternion = Vector(B(J["sun"]["d"])[0].tolist()).to_track_quat("-Z", "Y")
for q in J["lamps"]:
    l = bpy.data.lights.new("lamp", "POINT"); l.energy = q["e"] * 4 * np.pi ** 2 * 1.6; l.color = q["c"]; l.shadow_soft_size = max(.03, q.get("size", .05) * .4); l.use_shadow = q.get("s", True); o = bpy.data.objects.new("lamp", l); sc.collection.objects.link(o); o.location = B(q["p"])[0].tolist()
hot = [sun] if sun else []      # its direct light is live in the game; lamps are traced whole
print("scene built", round(time.time() - t0, 1), "s")
def bake(o, res, kind, flt, spp):
    im = bpy.data.images.new("b", res, res, float_buffer=True, alpha=True); im.colorspace_settings.name = "Non-Color"; im.generated_color = (0, 0, 0, 0)
    for m in MATS: t = m.node_tree; q = t.nodes.new("ShaderNodeTexImage"); q.image = im; q.name = "target"; t.nodes.active = q
    for x in sc.objects: x.select_set(False)
    o.select_set(True); bpy.context.view_layer.objects.active = o; cy.samples = spp; t1 = time.time()
    bpy.ops.object.bake(type=kind, pass_filter=flt, margin=0, use_clear=True, **({"normal_space": "OBJECT"} if kind == "NORMAL" else {}))
    a = np.empty(res * res * 4, "f4"); im.pixels.foreach_get(a)
    for m in MATS: m.node_tree.nodes.remove(m.node_tree.nodes["target"])
    bpy.data.images.remove(im); print("  bake", o.name, kind, spp, round(time.time() - t1, 1), "s", flush=True); return a.reshape(res, res, 4)
S3 = 3 ** .5; DIR = [(1, 0, 0)] + [(1 / S3, (2 / 3) ** .5 * np.cos(a), (2 / 3) ** .5 * np.sin(a)) for a in (0, 2 * np.pi / 3, 4 * np.pi / 3)]
def tilt(d):
    for t in TILT:
        for q, s in zip(t, d): q.inputs["Scale"].default_value = s
def show(on):
    for o in hot: o.hide_render = not on
todo = [k for k in ob if k != 255] if WHICH == "all" else [k if k == "probes" else int(k) for k in WHICH.split(",")]
for k in todo:
    o = ob[k]; ob["probes"].hide_render = k != "probes"; spp = SPP if k != "probes" else SPP * 4; tilt(DIR[0]); out = {}
    nm = bake(o, PAGE, "NORMAL", set(), 1); out["cover"] = nm[:, :, 3] > .5; q = nm[:, :, :3] * 2 - 1; out["normal"] = np.stack([q[:, :, 0], q[:, :, 2], -q[:, :, 1]], 2).astype("f2")
    show(False); E = []
    for i, d in enumerate(DIR if k != "probes" else DIR[:1]): tilt(d); E.append(bake(o, PAGE, "DIFFUSE", {"DIRECT", "INDIRECT"}, spp)[:, :, :3])
    show(True)
    if hot:
        world = bg.inputs[1].default_value; bg.inputs[1].default_value = 0.0
        for i, d in enumerate(DIR if k != "probes" else DIR[:1]): tilt(d); E[i] = E[i] + bake(o, PAGE, "DIFFUSE", {"INDIRECT"}, max(16, spp // 2))[:, :, :3]
        bg.inputs[1].default_value = world
    out["E"] = np.stack(E).astype("f4"); np.savez(f"{D}/raw_{k}.npz", **out); print("page", k, "mean", out["E"][0][out["cover"]].mean(0), "total", round(time.time() - t0, 1), "s", flush=True)
