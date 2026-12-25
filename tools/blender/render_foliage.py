"""Composes ambientCG scans (CC0) into the two grass cards. Leaves come from build_leaves.py. -> game/assets/foliage/*.png
blender -b --factory-startup -P tools/blender/render_foliage.py -- <folder with LeafSet017, LeafSet024, ... unzipped>"""
import bpy, math, random, sys, pathlib, colorsys
from mathutils import Vector as V, Matrix as M, Euler
SRC = pathlib.Path(sys.argv[-1]); OUT = pathlib.Path(__file__).resolve().parents[2] / "game/assets/foliage"; OUT.mkdir(exist_ok=True); pi = math.pi
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; sc.render.engine = "CYCLES"; sc.cycles.samples = 24; sc.cycles.use_denoising = False; sc.cycles.transparent_max_bounces = 48; sc.render.film_transparent = True; sc.view_settings.view_transform = "Standard"; sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGBA"
cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); cam.data.type = "ORTHO"; cam.data.ortho_scale = 1; cam.location = (0, 0, 5); sc.collection.objects.link(cam); sc.camera = cam
def mat(s, vcol=True):
    m = bpy.data.materials.new(s); m.use_nodes = True; n = m.node_tree.nodes; l = m.node_tree.links; n.clear(); im = lambda k, cs: (lambda t: (setattr(t, "image", bpy.data.images.load(str(SRC / s / f"{s}_1K-PNG_{k}.png"))), setattr(t.image.colorspace_settings, "name", cs), t)[-1])(n.new("ShaderNodeTexImage"))
    c = im("Color", "sRGB"); a = im("Opacity", "Non-Color"); at = n.new("ShaderNodeAttribute"); at.attribute_name = "tint"; mx = n.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"; mx.inputs[0].default_value = 1; l.new(c.outputs[0], mx.inputs[6]); l.new(at.outputs[0], mx.inputs[7])
    e = n.new("ShaderNodeEmission"); l.new(mx.outputs[2], e.inputs[0]); t = n.new("ShaderNodeBsdfTransparent"); sh = n.new("ShaderNodeMixShader"); l.new(a.outputs[0], sh.inputs[0]); l.new(t.outputs[0], sh.inputs[1]); l.new(e.outputs[0], sh.inputs[2]); o = n.new("ShaderNodeOutputMaterial"); l.new(sh.outputs[0], o.inputs[0]); return m
def flat(col):
    m = bpy.data.materials.new("f"); m.use_nodes = True; n = m.node_tree.nodes; n.clear(); e = n.new("ShaderNodeEmission"); e.inputs[0].default_value = (*col, 1); o = n.new("ShaderNodeOutputMaterial"); m.node_tree.links.new(e.outputs[0], o.inputs[0]); return m
class Card:
    def __init__(s, seed): s.r = random.Random(seed); s.q = {}; s.k = 0
    def quad(s, m, x, w, h, uv, tint, bend=0.):       # base centre at origin, growing +y
        s.k += 1; z = s.k * .0004; b = s.q.setdefault(m, []); n = 5
        for i in range(n):
            a, c = i / n, (i + 1) / n; f = lambda t: V((bend * t * t * h, t * h, 0)); b.append(([x @ (f(a) + V((-w / 2, 0, z))), x @ (f(a) + V((w / 2, 0, z))), x @ (f(c) + V((w / 2, 0, z))), x @ (f(c) + V((-w / 2, 0, z)))], [(uv[0], uv[1] + (uv[3] - uv[1]) * a), (uv[2], uv[1] + (uv[3] - uv[1]) * a), (uv[2], uv[1] + (uv[3] - uv[1]) * c), (uv[0], uv[1] + (uv[3] - uv[1]) * c)], tint))
    def render(s, name, res=1024):
        obs = []
        for m, b in s.q.items():
            me = bpy.data.meshes.new("q"); me.from_pydata([tuple(p) for q in b for p in q[0]], [], [tuple(range(i * 4, i * 4 + 4)) for i in range(len(b))]); u = me.uv_layers.new(name="U"); c = me.color_attributes.new("tint", "FLOAT_COLOR", "CORNER")
            for i, q in enumerate(b):
                for j in range(4): u.data[i * 4 + j].uv = q[1][j]; c.data[i * 4 + j].color = (*q[2], 1)
            me.materials.append(m); o = bpy.data.objects.new("q", me); sc.collection.objects.link(o); obs.append(o)
        sc.render.resolution_x = sc.render.resolution_y = res; sc.render.filepath = str(OUT / (name + ".png")); bpy.ops.render.render(write_still=True); print("wrote", name, flush=True)
        for o in obs: bpy.data.objects.remove(o)
def cell(r, nx, ny): i, j = r.randrange(nx), r.randrange(ny); p = .004; return (i / nx + p, j / ny + p, (i + 1) / nx - p, (j + 1) / ny - p)
def x(px, py, a, tip=0., roll=0.): return M.Translation((px, py, 0)) @ Euler((0, 0, a)).to_matrix().to_4x4() @ M.Diagonal((math.cos(roll), math.cos(tip), 1, 1))
TW = flat((.045, .032, .022)); STEM = flat((.10, .11, .045))
GR = mat("Foliage001"); SD = mat("Foliage002")
# grass: a clump, some of it dead, some gone to seed
for name, seed, n, seeds, dead in (("grass_a", 11, 95, 7, .45), ("grass_b", 12, 60, 13, .70)):
    c = Card(seed); r = c.r
    for i in range(n + seeds):
        px = r.gauss(0, .13); a = -px * 1.6 + r.gauss(0, .13)
        if i % (n // seeds + 1) == 3: j = r.randrange(4); u0 = (.10, .37, .60, .84)[j]; h = r.uniform(.62, .95); c.quad(SD, x(px, -.49, a), .16, h, (u0 - .02, .03, u0 + .16, .97), (.95, .85, .62), r.gauss(0, .12)); continue
        j = r.randrange(8); u0 = (.03, .14, .19, .33, .42, .535, .62, .725)[j]; h = r.uniform(.25, .88) * (1 - abs(px) * .8); k = r.uniform(.45, .95) * (.55 + .45 * i / n); t = (2.3, 1.05, 1.1) if r.random() < dead else r.choice([(.75, .72, .5), (1.05, .8, .55)]); c.quad(GR, x(px, -.49, a), .085, h, (u0, .10, u0 + .09, .93), tuple(k * w for w in t), r.gauss(0, .35))
    c.render(name)
