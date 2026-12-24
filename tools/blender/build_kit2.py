"""Second kit: van, garage furniture, phone. Reuses the part helpers of build_kit.py. -> game/assets/kit/kit2.glb"""
import sys, pathlib
SRC = (pathlib.Path(__file__).parent / "build_kit.py").read_text().split("def door(name,m")[0]; exec(SRC)
V = Vector
# ---- 1990s panel van, nose toward -Y (forward +Z in Godot), wheels on z=0, 4.9 x 1.95 x 2.05
p = P("van"); L0, L1 = -2.45, 2.45
def prof(y):   # roof height and belt along the length
    if y < -1.75: t = (y + 2.45) / .7; return .98 + .12 * t
    if y < -1.05: t = (y + 1.75) / .7; return 1.10 + .88 * math.sin(t * pi / 2)
    return 2.0
ys = [-2.45, -2.43, -2.38, -2.25, -2.1, -1.92, -1.75, -1.6, -1.45, -1.3, -1.15, -1.05, -.6, 0, .8, 1.6, 2.1, 2.3, 2.38, 2.42]
def hw(y): return .93 - (.14 if y < -2.44 else .09 if y < -2.42 else .05 if y < -2.3 else .02 if y < -2.2 else 0) - (.05 if y > 2.4 else .02 if y > 2.35 else 0)
bm = bmesh.new(); R = []
for y in ys:
    h = prof(y); w = hw(y); r = []
    tall = min(max((h - 1.15) / .8, 0), 1); belt = min(1.12, h - .05); top = lambda a, b_: a + (b_ - a) * tall
    pts = [(-w * .90, .30), (-w * .975, .38), (-w, .52), (-w * 1.004, .72), (-w * .992, .80), (-w * .990, min(.86, h - .10)), (-w * .985, max(belt - .04, .87)), (-w * .970, belt)]
    pts += [(-w * top(.95, .930), belt + (h - belt) * .35), (-w * top(.92, .885), belt + (h - belt) * .66), (-w * top(.88, .845), belt + (h - belt) * .84), (-w * top(.80, .775), belt + (h - belt) * .94), (-w * top(.62, .60), h - .012 * tall), (-w * .30, h + .012 * tall)]
    pts += [(-x, z) for x, z in reversed(pts)]
    R.append([bm.verts.new((x, y, z)) for x, z in pts])
for A, B in zip(R, R[1:]):
    for k in range(len(A) - 1): bm.faces.new((A[k], A[k + 1], B[k + 1], B[k]))
bm.faces.new(R[0]); bm.faces.new(R[-1]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); o = p._add(bm, "van_paint", 0, True); p._sharp(o, 28)
p.box((0, 0, .36), (1.74, 4.7, .16), "plastic_black", .02)
gl = "van_glass"
def panel(pts, m, off):   # flat quad slightly proud of the body
    bm = bmesh.new(); vs = [bm.verts.new(V(q)) for q in pts]; f = bm.faces.new(vs); f.normal_update(); 
    for v in vs: v.co += V(off)
    o = p._add(bm, m, 0, True); return o
panel([(-.72, -1.72, 1.13), (.72, -1.72, 1.13), (.64, -1.14, 1.90), (-.64, -1.14, 1.90)], gl, (0, -.045, .045))
for s in (-1, 1):
    panel([(s * .915, -1.42, 1.16), (s * .925, -.62, 1.16), (s * .82, -.62, 1.84), (s * .82, -1.12, 1.84)][::s], gl, (s * .012, 0, .004))
    p.box((s * .937, -.55, 1.05), (.012, .015, 1.25), "plastic_black", 0); p.box((s * .935, .9, 1.05), (.012, .012, 1.25), "plastic_black", 0); p.box((s * .945, -.72, 1.02), (.02, .13, .03), "plastic_black", .006)
    p.box((s * 1.04, -1.42, 1.28), (.16, .08, .22), "plastic_black", .03); p.box((s * .94, .7, .62), (.02, 2.9, .07), "plastic_black", .01)
    p.box((s * .68, -2.44, .80), (.34, .05, .17), "van_lamp", .02); p.box((s * .88, -2.38, .80), (.07, .10, .15), "van_amber", .02); p.box((s * .80, 2.43, 1.0), (.10, .03, .42), "van_tail", .012)
    for y in (-1.55, 1.45):
        p.lathe([(.20, -.10), (.31, -.105), (.335, -.07), (.335, .07), (.31, .105), (.20, .10)], "rubber", (s * .875, y, .335), 32, 'X'); p.lathe([(0, .02 * s), (.06, .035 * s), (.10, .02 * s), (.19, .05 * s), (.205, .09 * s)], "steel", (s * .885, y, .335), 24, 'X')
        p.lathe([(.345, -.06), (.40, -.05), (.41, .03), (.36, .05)], "plastic_black", (s * .90, y, .345), 28, 'X', ang=pi)
p.box((0, -2.47, .50), (1.80, .12, .20), "plastic_black", .04); p.box((0, 2.47, .48), (1.80, .12, .18), "plastic_black", .03); p.box((0, -2.445, .80), (.98, .04, .17), "plastic_black", .01)
for i in range(4): p.box((0, -2.47, .74 + i * .04), (.96, .012, .012), "steel", .002)
p.box((0, 2.435, 1.15), (.012, .02, 1.5), "plastic_black", 0); p.box((.10, 2.45, 1.0), (.05, .03, .14), "plastic_black", .008)
for s in (-1, 1): panel([(s * .10, 2.44, 1.30), (s * .70, 2.44, 1.30), (s * .66, 2.44, 1.78), (s * .10, 2.44, 1.78)][::-s], gl, (0, .012, 0))
for s in (-1, 1):      # roof rack, wipers, door skins, mud flaps
    p.cyl((s * .66, -.55, 2.10), (s * .66, 2.25, 2.10), .016, "iron", 10); p.box((s * .945, .18, 1.02), (.012, .012, 1.30), "plastic_black", 0); p.box((s * .950, .30, 1.02), (.02, .13, .03), "plastic_black", .006); p.box((s * .80, 1.90, .22), (.24, .012, .24), "rubber", 0)
    p.tube([(s * .10, -1.74, 1.13), (s * .40, -1.60, 1.33)], .007, "plastic_black", 6); p.box((s * .93, .85, 1.42), (.010, .70, .012), "plastic_black", 0)
for y in (-.45, .4, 1.3, 2.15):
    p.cyl((-.66, y, 2.10), (.66, y, 2.10), .014, "iron", 10); [p.cyl((s * .62, y, 1.97), (s * .62, y, 2.10), .012, "iron", 8) for s in (-1, 1)]
for k in range(12): p.cyl((-.42, -.35 + k * .23, 2.135), (-.10, -.35 + k * .23, 2.135), .011, "steel", 8)      # a ladder strapped to it
for x in (-.43, -.09): p.box((x, .90, 2.135), (.028, 2.7, .06), "steel", .004)
p.lathe([(.17, -.055), (.30, -.06), (.32, 0), (.30, .06), (.17, .055)], "rubber", (.32, 1.5, 2.17), 26)
p.box((0, 2.45, .70), (.32, .012, .16), "plastic_white", .003); p.done()
# ---- garage
p = P("workbench"); p.box((0, 0, .88), (2.2, .68, .07), "wood_worn", .006); p.box((0, .33, 1.02), (2.2, .03, .22), "wood_worn", .004)
for x in (-1.02, 1.02):
    for y in (-.28, .28): p.box((x, y, .42), (.09, .09, .85), "wood_beam", .005)
p.box((0, 0, .22), (2.05, .58, .035), "wood_worn", .004); p.box((0, -.30, .78), (2.0, .03, .12), "wood_beam", .004); p.done()
p = P("steel_shelf")
for x in (-.88, .88):
    for y in (-.21, .21): p.box((x, y, .95), (.04, .04, 1.9), "iron_paint", .002)
for z in (.12, .62, 1.12, 1.62): p.box((0, 0, z), (1.80, .46, .03), "iron_paint", .004); p.box((0, -.225, z), (1.8, .012, .055), "iron_paint", .002)
p.done()
p = P("pegboard"); p.box((0, 0, 0), (2.2, .02, 1.05), "wood_worn", .002)
for i in range(21):
    for j in range(9): p.lathe([(0, -.0105), (.005, -.0106)], "dark", (-1.0 + i * .1, 0, -.42 + j * .105), 6, 'Y')
p.done()
p = P("corkboard"); p.box((0, 0, 0), (1.5, .02, 1.0), "cork", .002)
for a, b in (((0, 0, .515), (1.56, .035, .04)), ((0, 0, -.515), (1.56, .035, .04)), ((-.765, 0, 0), (.04, .035, 1.06)), ((.765, 0, 0), (.04, .035, 1.06))): p.box(a, b, "wood_dark", .004)
p.done()
p = P("locker")
for i in range(3):
    x = -.38 + i * .38; p.box((x, 0, .95), (.375, .46, 1.9), "iron_green", .006); p.box((x, -.236, .96), (.345, .014, 1.82), "iron_green", .004); p.box((x + .12, -.25, 1.0), (.02, .02, .12), "steel", .003)
    for k in range(5): p.box((x, -.246, 1.6 + k * .035), (.2, .006, .012), "dark", 0)
p.done()
p = P("work_lamp"); p.box((0, 0, 0), (1.25, .13, .05), "iron_paint", .01); 
for y in (-.03, .03): p.cyl((-.58, y, -.035), (.58, y, -.035), .013, "tube_glow", 10)
for x in (-.45, .45): p.cyl((x, 0, .02), (x, 0, .62), .004, "steel", 6)
p.done()
p = P("garage_door")
for i in range(5):
    p.box((0, 0, .25 + i * .5), (3.0, .04, .49), "wood_white", .006)
    for k in range(4): p.box((-1.12 + k * .745, -.022, .25 + i * .5), (.62, .012, .34), "wood_white", .008)
p.box((0, -.04, .3), (.14, .03, .03), "iron", .004); p.done()
p = P("phone"); p.box((0, 0, 0), (.072, .0085, .15), "plastic_black", .004); p.box((0, .0046, 0), (.067, .0006, .143), "screen", 0); p.lathe([(0, -.0062), (.008, -.006)], "lens_glass", (-.02, 0, .055), 14, 'Y'); p.done()
p = P("scale"); p.box((0, 0, .025), (.32, .30, .045), "plastic_white", .012); p.box((0, .085, .05), (.13, .05, .004), "screen", .001); p.done()
for m in bpy.data.materials: m.use_backface_culling = True
bpy.ops.object.select_all(action='SELECT'); bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', export_apply=True, export_yup=True, export_animations=False)
print("KIT2", len(bpy.data.objects), sum(len(o.data.polygons) for o in bpy.data.objects))
