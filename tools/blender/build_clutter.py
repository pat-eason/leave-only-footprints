"""What people leave behind and what the ceiling adds to it: books, paper, boxes, crockery, bottles, fallen plaster, hanging paper, cobwebs.
One mesh per piece, coloured per vertex so each is a single draw. -> game/assets/kit/kit4.glb
blender -b --factory-startup -P tools/blender/build_clutter.py"""
import bpy, math, random, pathlib, time
from mathutils import Vector as V, Matrix as M, Euler, noise
R = pathlib.Path(__file__).resolve().parents[2]; bpy.ops.wm.read_factory_settings(use_empty=True); T0 = time.time(); pi = math.pi
def mat(n): return bpy.data.materials.get(n) or bpy.data.materials.new(n)
def X(x=0, y=0, z=0, rx=0, ry=0, rz=0): return M.Translation((x, y, z)) @ Euler((rx, ry, rz)).to_matrix().to_4x4()
class C:
    """collects coloured parts, Z up, metres; origin on the floor (or at the wall/ceiling fixing point)"""
    def __init__(s, name, seed=1): s.n = name; s.v = []; s.f = []; s.c = []; s.uv = []; s.m = []; s.mats = []; s.sm = []; s.r = random.Random(seed)
    def _m(s, m):
        if m not in s.mats: s.mats.append(m)
        return s.mats.index(m)
    def add(s, vs, fs, col, uvs, m="vcol", smooth=False):
        o = len(s.v); s.v += [tuple(q) for q in vs]; k = s._m(m)
        for f, u in zip(fs, uvs): s.f.append([o + i for i in f]); s.uv.append(u); s.c.append(col); s.m.append(k); s.sm.append(smooth)
    def box(s, x, d, col, m="vcol", taper=1.):
        a, b, c = d[0] / 2, d[1] / 2, d[2] / 2; vs = [x @ V((i * a * (taper if k > 0 else 1), j * b * (taper if k > 0 else 1), k * c)) for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)]
        fs = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]; dm = [(1, 2), (1, 2), (0, 2), (0, 2), (0, 1), (0, 1)]; e = s.r.random() * 3
        loc = [(i * a, j * b, k * c) for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)]; s.add(vs, fs, col, [[(loc[q][p] + e, loc[q][w] + e) for q in f] for f, (p, w) in zip(fs, dm)], m)
    def lathe(s, x, prof, col, n=14, m="vcol"):
        vs = [x @ V((r * math.cos(2 * pi * i / n), r * math.sin(2 * pi * i / n), z)) for i in range(n) for r, z in prof]; k = len(prof); fs = [(i * k + j, ((i + 1) % n) * k + j, ((i + 1) % n) * k + j + 1, i * k + j + 1) for i in range(n) for j in range(k - 1)]
        s.add(vs, fs, col, [[(i / n, j / k), ((i + 1) / n, j / k), ((i + 1) / n, (j + 1) / k), (i / n, (j + 1) / k)] for i in range(n) for j in range(k - 1)], m, True)
    def sheet(s, x, w, h, col, m="print", curl=0., n=4, uv0=None, two=False):
        """a sheet of paper: curl lifts two opposite corners"""
        vs = []; e = uv0 or (s.r.randint(0, 40), s.r.randint(0, 40))
        for j in range(n + 1):
            for i in range(n + 1): u, v = i / n - .5, j / n - .5; vs.append(x @ V((u * w, v * h, .0012 + curl * max(0, (u + v) - .35) ** 2 * .5 + curl * .4 * max(0, (-u - v * .7) - .3) ** 2 + .003 * noise.noise(V((u * 3 + e[0], v * 3, e[1]))))))
        s.add(vs, [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(n) for i in range(n)], col, [[(e[0] + a / n, e[1] + b / n) for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))] for j in range(n) for i in range(n)], m, True)
    def done(s):
        me = bpy.data.meshes.new(s.n); me.from_pydata(s.v, [], s.f); uv = me.uv_layers.new(name="UVMap"); ca = me.color_attributes.new("Color", "FLOAT_COLOR", "CORNER")
        for m in s.mats: me.materials.append(mat(m))
        for p, u, c, k, sm in zip(me.polygons, s.uv, s.c, s.m, s.sm):
            p.material_index = k; p.use_smooth = sm
            for li, q in zip(p.loop_indices, u): uv.data[li].uv = q; ca.data[li].color = (*c, 1)
        me.validate(); me.update(); me.color_attributes.active_color = ca; o = bpy.data.objects.new(s.n, me); bpy.context.collection.objects.link(o); print("%-18s %6d tris" % (s.n, sum(len(f) - 2 for f in s.f)), flush=True)
COV = [(.10, .035, .03), (.045, .07, .055), (.05, .055, .09), (.14, .10, .055), (.08, .06, .045), (.17, .14, .10), (.035, .035, .04), (.12, .055, .025), (.20, .18, .15)]
PG = (.42, .36, .25); PAP = [(.62, .56, .44), (.56, .49, .36), (.66, .62, .52), (.50, .43, .31)]
def book(c, x, w=.15, h=.215, t=.032, col=None):
    """lying flat, spine toward -x"""
    r = c.r; col = col or r.choice(COV); cv = .003
    c.box(x @ X(0, 0, cv / 2), (w, h, cv), col); c.box(x @ X(0, 0, t - cv / 2), (w, h, cv), col); c.box(x @ X(-w / 2 + .002, 0, t / 2), (.005, h, t), tuple(q * .8 for q in col)); c.box(x @ X(.002, 0, t / 2), (w - .012, h - .010, t - cv * 2), PG, "pages")
    if r.random() < .6:
        for k in (-.33, .30): c.box(x @ X(-w / 2 - .0006, h * k, t / 2), (.0012, .004, t * .8), (.26, .19, .07))
def dims(r): h = r.uniform(.17, .26); return h * r.uniform(.64, .74), h, r.uniform(.014, .05)
def stack(c, n, x=None, j=.018, tw=.25):
    z = 0; x = x or X()
    for i in range(n): w, h, t = dims(c.r); book(c, x @ X(c.r.gauss(0, j), c.r.gauss(0, j), z, 0, 0, c.r.gauss(0, tw) + (pi if c.r.random() < .4 else 0)), w, h, t); z += t + .001
    return z
for k, n in enumerate((4, 7, 11)): c = C("books_stack_" + "abc"[k], 10 + k); stack(c, n); c.done()
for k in range(2):       # slid off a shelf
    c = C("books_spill_" + "ab"[k], 20 + k)
    for i in range(16 + 8 * k):
        w, h, t = dims(c.r); a = c.r.random() * 2 * pi; q = abs(c.r.gauss(0, .32 + .1 * k)); z = max(0, .11 - q * .3) * c.r.random(); book(c, X(math.cos(a) * q, math.sin(a) * q * .7, z + .004, c.r.gauss(0, .22) if z > .02 else 0, c.r.gauss(0, .22) if z > .02 else 0, c.r.random() * 6.28), w, h, t)
    for i in range(6): c.sheet(X(c.r.gauss(0, .4), c.r.gauss(0, .3), .003 + i * .001, 0, 0, c.r.random() * 6), .14, .2, c.r.choice(PAP), curl=.12)
    c.done()
for k in range(3):       # a shelf's worth, some leaning, gaps where they were taken: 0.8 m wide, backs to +y
    c = C("books_row_" + "abc"[k], 30 + k); x = -.39
    while x < .36:
        if c.r.random() < .13: x += c.r.uniform(.03, .16); continue
        w, h, t = dims(c.r); lean = c.r.choice([0, 0, 0, 0, .10, .22, -.12]); 
        book(c, X(x + t / 2 + (h * .5 * math.sin(abs(lean)) if lean else 0), -.01 + c.r.uniform(-.012, .02), h / 2 * math.cos(lean) + abs(math.sin(lean)) * t * .5, 0, lean, 0) @ Euler((pi / 2, 0, 0)).to_matrix().to_4x4() @ Euler((0, pi / 2, 0)).to_matrix().to_4x4() @ X(0, 0, -t / 2), w, h, t); x += t + .0015 + (h * abs(math.sin(lean)) * .8 if lean else 0)
    c.done()
c = C("book_open", 40)
for s in (-1, 1):
    for i in range(5): n = 6; vs = [V((s * (.004 + u / n * .145), v * .105, .006 + .024 * math.sin(min(1, u / n * 1.35) * pi) ** .7 * (1 - .12 * i) + .001)) for v in (-1, 1) for u in range(n + 1)]; c.add(vs, [(u, u + 1, n + 2 + u, n + 1 + u)[::s] for u in range(n)], PAP[2], [[(3 + a / n, 5 + b) for a, b in ((u, 0), (u + 1, 0), (u + 1, 1), (u, 1))][::s] for u in range(n)], "print", True)
    c.box(X(s * .077, 0, .002), (.152, .222, .003), COV[0])
c.done()
# ---- paper
for k, (n, sp) in enumerate(((16, .38), (34, .62), (60, .95))):
    c = C("papers_" + "abc"[k], 50 + k)
    for i in range(n): big = c.r.random() < .22; c.sheet(X(c.r.gauss(0, sp * .55), c.r.gauss(0, sp * .5), .0006 * i, 0, 0, c.r.random() * 6.28), .30 if big else c.r.uniform(.12, .21), .40 if big else c.r.uniform(.17, .28), c.r.choice(PAP), curl=c.r.choice([.05, .12, .3, .5]))
    c.done()
for k in range(2):
    c = C("newspapers_" + "ab"[k], 60 + k); z = 0
    for i in range(14 + 16 * k): t = c.r.uniform(.006, .014); rz = c.r.gauss(0, .10); c.box(X(c.r.gauss(0, .012), c.r.gauss(0, .012), z + t / 2, 0, 0, rz), (.30, .38, t), (.40, .345, .245), "pages"); z += t
    c.sheet(X(0, 0, z + .001, 0, 0, .1), .30, .38, PAP[1], curl=.1); c.box(X(0, 0, z / 2), (.306, .004, z + .006), (.25, .19, .10)) if k else None; c.done()
c = C("magazines", 65); GL = [(.42, .10, .07), (.10, .20, .30), (.42, .36, .16), (.30, .32, .30), (.13, .26, .18), (.45, .40, .36)]
for i in range(14): c.box(X(c.r.gauss(0, .07), c.r.gauss(0, .06), .003 + i * .005, 0, 0, c.r.gauss(0, .5)), (.205, .275, .0046), c.r.choice(GL), "cover")
c.done()
c = C("mail_pile", 66)
for i in range(26): c.box(X(c.r.gauss(0, .13), c.r.gauss(0, .11), .001 + i * .0011, c.r.gauss(0, .02), c.r.gauss(0, .02), c.r.random() * 6.28), (c.r.choice([.165, .24, .22]), c.r.choice([.09, .105]), .0016), c.r.choice(PAP + [(.6, .6, .58)]), "cover" if c.r.random() < .35 else "vcol")
c.done()
# ---- cardboard
CB = (.30, .205, .115)
def carton(c, x, w, d, h, open_=0., col=CB):
    t = .004; k = lambda q: tuple(a * q for a in col)
    if open_:
        for s in (-1, 1): c.box(x @ X(s * w / 2, 0, h / 2), (t, d, h), k(.95), "card"); c.box(x @ X(0, s * d / 2, h / 2), (w, t, h), k(1.0), "card"); a = open_ * c.r.uniform(.7, 1.25); c.box(x @ X(s * w / 2, 0, h, 0, s * a, 0) @ X(0, 0, w * .23), (t, d, w * .46), k(1.05), "card"); a = open_ * c.r.uniform(.6, 1.3); c.box(x @ X(0, s * d / 2, h, -s * a, 0, 0) @ X(0, 0, w * .2), (w, t, w * .4), k(1.05), "card")
        c.box(x @ X(0, 0, .01), (w, d, t), k(.8), "card")
    else: c.box(x @ X(0, 0, h / 2), (w, d, h), k(c.r.uniform(.85, 1.05)), "card"); c.box(x @ X(0, 0, h + .0004), (.055, d, .001), (.34, .26, .14)); c.box(x @ X(0, -d / 2 - .0004, h * .86), (.055, .001, h * .28), (.34, .26, .14))
c = C("box_shut", 70); carton(c, X(), .46, .36, .32); c.done()
c = C("box_open", 71); carton(c, X(), .50, .38, .33, 1.9); stack(c, 5, X(-.11, .02, .02)); stack(c, 4, X(.12, -.03, .02)); c.sheet(X(.05, 0, .2, .2, .1, .4), .3, .4, PAP[1], curl=.5); c.done()
c = C("boxes_stack", 72); carton(c, X(0, 0, 0, 0, 0, .05), .52, .40, .36); carton(c, X(.03, .02, .361, .015, 0, -.12), .44, .36, .30); carton(c, X(-.04, 0, .662, 0, .02, .2), .36, .30, .24, 1.6); c.done()
c = C("boxes_heap", 73); carton(c, X(0, .1, 0, 0, 0, .3), .52, .40, .36); carton(c, X(.52, -.05, 0, 0, 0, -.4), .46, .36, .30, 2.0); carton(c, X(.12, .12, .37, .02, .10, .8), .40, .32, .26); carton(c, X(-.46, -.22, .15, pi / 2 - .02, 0, .5), .42, .30, .30, 1.4); c.done()
c = C("card_flat", 74); [c.box(X(c.r.gauss(0, .1), c.r.gauss(0, .1), .003 + i * .006, 0, 0, c.r.gauss(0, .4)), (.8, .5, .005), tuple(q * c.r.uniform(.8, 1.1) for q in CB), "card") for i in range(4)]; c.done()
# ---- glass, tins, crockery
WH = (.60, .57, .49); LB = (.52, .46, .33)
def bottle(c, x, r=.034, h=.21, m="glass_amber", label=True):
    c.lathe(x, [(0, .003), (r * .93, 0), (r, .008), (r, h * .56), (r * .82, h * .68), (r * .36, h * .78), (r * .34, h * .95), (r * .44, h * .955), (r * .44, h), (r * .2, h)], (1, 1, 1), 14, m)
    if label: c.lathe(x, [(r + .0006, h * .16), (r + .0006, h * .48)], LB, 14)
def pill(c, x, h=.075): c.lathe(x, [(0, .001), (.0165, 0), (.0165, h * .78)], (1, 1, 1), 12, "glass_amber"); c.lathe(x, [(.018, h * .76), (.018, h), (0, h)], WH, 12); c.lathe(x, [(.0170, h * .15), (.0170, h * .62)], WH, 12)
def jar(c, x, r=.042, h=.15, col=(.16, .09, .035)): c.lathe(x, [(0, .004), (r * .9, .002), (r * .92, h * .55)], col, 14); c.lathe(x, [(0, .001), (r, 0), (r, h * .8), (r * .82, h * .9)], (1, 1, 1), 14, "glass_clear"); c.lathe(x, [(r * .86, h * .86), (r * .86, h), (0, h)], (.27, .26, .24), 14, "vmetal")
def tin(c, x, r=.036, h=.108, col=None): col = col or c.r.choice([(.34, .06, .04), (.10, .20, .13), (.36, .27, .10), (.12, .14, .22), (.36, .33, .27)]); c.lathe(x, [(r, .004), (r, h - .004)], col, 16); c.lathe(x, [(0, .002), (r + .001, 0), (r + .001, .005)], (.24, .22, .20), 16, "vmetal"); c.lathe(x, [(r + .001, h - .005), (r + .001, h), (r * .92, h), (r * .9, h - .003), (0, h - .003)], (.28, .26, .23), 16, "vmetal")
def plate(c, x, r=.125, col=WH): c.lathe(x, [(0, .003), (r * .58, .003), (r * .7, .010), (r, .017), (r, .0145), (r * .7, .006), (r * .56, 0), (0, 0)], col, 22)
def cup(c, x, col=WH): c.lathe(x, [(0, .004), (.022, .004), (.034, .03), (.04, .062), (.038, .062), (.031, .03), (.018, .008), (0, .008)], col, 16); c.lathe(x @ X(.047, 0, .034, pi / 2), [(.012, -.003), (.016, 0), (.012, .003), (.010, 0), (.012, -.003)], col, 10)
def bowl(c, x, r=.075, col=WH): c.lathe(x, [(0, .003), (r * .45, 0), (r * .5, .006), (r * .88, r * .42), (r, r * .62), (r * .97, r * .62), (r * .8, r * .38), (0, .012)], col, 18)
def spread(c, n, w, d, gap, fn):
    P = []; tries = 0
    while len(P) < n and tries < 900:
        tries += 1; p = (c.r.uniform(-w / 2, w / 2), c.r.uniform(-d / 2, d / 2))
        if all(math.dist(p, q) > gap for q in P): P.append(p); fn(c, X(p[0], p[1], 0, 0, 0, c.r.random() * 6.28))
    return P
c = C("bottles_group", 80); spread(c, 9, .55, .22, .078, lambda c, x: bottle(c, x, c.r.uniform(.028, .037), c.r.uniform(.17, .27), c.r.choice(["glass_amber", "glass_clear", "glass_bottle"]), c.r.random() < .6)); bottle(c, X(.36, -.06, .034, 0, pi / 2, .8)); c.done()
c = C("medicine", 81); spread(c, 9, .28, .13, .04, lambda c, x: pill(c, x, c.r.uniform(.05, .085))); bottle(c, X(.19, 0, 0), .026, .14); bottle(c, X(-.2, .02, 0), .022, .11, "glass_clear"); pill(c, X(.09, -.10, .0165, 0, pi / 2, 1.)); cup(c, X(-.13, -.12, 0)); c.done()
c = C("jars_row", 82); [jar(c, X(-.36 + i * .1 + c.r.gauss(0, .006), c.r.gauss(0, .012), 0), c.r.uniform(.036, .044), c.r.uniform(.12, .18), c.r.choice([(.16, .09, .035), (.10, .02, .02), (.12, .11, .04), (.05, .035, .025), (.22, .18, .12)])) for i in range(8) if c.r.random() < .88]; c.done()
c = C("tins_row", 83); [tin(c, X(-.38 + i * .082, c.r.gauss(0, .012), 0, 0, 0, c.r.random() * 6)) for i in range(10) if c.r.random() < .8]; [tin(c, X(-.3 + i * .16, .01, .1085, 0, 0, 1)) for i in range(3)]; c.done()
c = C("tins_spill", 84); [tin(c, X(c.r.gauss(0, .3), c.r.gauss(0, .2), .036, pi / 2, 0, c.r.random() * 6)) for i in range(7)]; [tin(c, X(c.r.gauss(0, .3), c.r.gauss(0, .2), 0)) for i in range(4)]; c.done()
c = C("plates_stack", 85); [plate(c, X(c.r.gauss(0, .003), c.r.gauss(0, .003), i * .0075)) for i in range(9)]; [plate(c, X(.24 + c.r.gauss(0, .003), .01, i * .007), .09) for i in range(6)]; [bowl(c, X(-.22, .01, i * .018)) for i in range(4)]; c.done()
c = C("dishes_dirty", 86); [plate(c, X(c.r.gauss(0, .02), c.r.gauss(0, .02), i * .013, c.r.gauss(0, .07), c.r.gauss(0, .07)), c.r.choice([.125, .1]), (.44, .40, .31)) for i in range(6)]; bowl(c, X(.03, .0, .085, .1), .07, (.42, .38, .29)); [cup(c, X(.2 + i * .09, c.r.gauss(0, .03), 0, 0, 0, c.r.random() * 6), (.46, .43, .35)) for i in range(3)]; c.done()
c = C("cups_row", 87); [(plate(c, X(-.3 + i * .15, 0, 0), .07), cup(c, X(-.3 + i * .15, 0, .004, 0, 0, c.r.random() * 6))) for i in range(5)]; c.done()
c = C("crockery_smashed", 88)
for i in range(46): a = c.r.random() * 6.28; q = abs(c.r.gauss(0, .24)); s = c.r.uniform(.014, .055); x = X(math.cos(a) * q, math.sin(a) * q, .006, c.r.gauss(0, .3), c.r.gauss(0, .3), c.r.random() * 6); c.add([x @ V(p) for p in ((0, s, 0), (-s * .8, -s * .5, .002), (s * .9, -s * .4, 0), (0, s, -.003), (-s * .8, -s * .5, -.002), (s * .9, -s * .4, -.003))], [(0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)], WH, [[(0, 0)] * n for n in (3, 3, 4, 4, 4)])
c.done()
# ---- what came off the ceiling
PL = [(.52, .49, .43), (.60, .57, .51), (.44, .40, .34), (.56, .52, .44)]; LA = [(.20, .14, .085), (.26, .185, .115), (.15, .105, .065)]
def slab(c, x, s, t):
    n = c.r.randint(5, 8); ps = [(math.cos(2 * pi * i / n) * s * c.r.uniform(.55, 1.1), math.sin(2 * pi * i / n) * s * c.r.uniform(.5, 1.)) for i in range(n)]; top = [x @ V((a, b, t)) for a, b in ps]; bot = [x @ V((a * .94, b * .94, 0)) for a, b in ps]; col = c.r.choice(PL)
    c.add(top + bot, [tuple(range(n))], col, [[p for p in ps]], "vplaster"); c.add(top + bot, [tuple(range(2 * n - 1, n - 1, -1))] + [(i, n + i, n + (i + 1) % n, (i + 1) % n) for i in range(n)], tuple(q * .72 for q in col), [[p for p in ps[::-1]]] + [[(0, 0), (0, t), (s * .5, t), (s * .5, 0)]] * n, "vplaster")
def stick(c, x, L): c.box(x, (L, .036, .007), c.r.choice(LA), "vwood")
def mound(c, rx, ry, h, nn=26):
    vs = []; uv = []
    for j in range(nn + 1):
        for i in range(nn + 1):
            u, v = i / nn * 2 - 1, j / nn * 2 - 1; q = math.hypot(u, v); e = 1.0 + .3 * noise.noise(V((math.atan2(v, u) * 1.1 + h * 9, h * 5, 0))); k = max(0, 1 - q / e); z = h * k ** 1.25 * (1 + .5 * noise.noise(V((u * 4, v * 4, h * 11)))) + .035 * k ** .4 * noise.noise(V((u * 14, v * 14, 2))) - (.012 if k <= 0 else 0); vs.append(V((u * rx, v * ry, z)))
    fs = []; us = []
    for j in range(nn):
        for i in range(nn):
            f = (j * (nn + 1) + i, j * (nn + 1) + i + 1, (j + 1) * (nn + 1) + i + 1, (j + 1) * (nn + 1) + i)
            if max(vs[q].z for q in f) > -.008: fs.append(f); us.append([(vs[q].x, vs[q].y) for q in f])
    c.add(vs, fs, (.42, .39, .335), us, "rubble", True)
    def zat(x, y): i = min(nn, max(0, round((x / rx + 1) / 2 * nn))); j = min(nn, max(0, round((y / ry + 1) / 2 * nn))); return max(0, vs[j * (nn + 1) + i].z)
    return zat
for k, (rx, ry, h, n, ns) in enumerate(((.55, .42, .13, 34, 7), (.95, .65, .24, 70, 16), (.42, .9, .16, 44, 9))):
    c = C("plaster_heap_" + "abc"[k], 90 + k); z = mound(c, rx, ry, h)
    for i in range(n): a = c.r.random() * 6.28; q = math.sqrt(c.r.random()) * 1.12; x, y = math.cos(a) * q * rx, math.sin(a) * q * ry; s = c.r.uniform(.02, .075) * (1.5 if c.r.random() < .2 else 1); slab(c, X(x, y, z(x, y) - .002, c.r.gauss(0, .3), c.r.gauss(0, .3), c.r.random() * 6), s, c.r.uniform(.007, .014))
    for i in range(ns): x, y = c.r.gauss(0, rx * .4), c.r.gauss(0, ry * .4); stick(c, X(x, y, z(x, y) + .03, c.r.gauss(0, .3), c.r.gauss(0, .16), c.r.random() * 6), c.r.uniform(.25, .85))
    c.done()
for k in range(2):       # a corner of ceiling that let go but has not finished falling: origin at the ceiling
    c = C("ceiling_hang_" + "ab"[k], 100 + k)
    for i in range(9 + 5 * k): a = c.r.uniform(.25, 1.1); L = c.r.uniform(.3, .85); stick(c, X(c.r.uniform(-.05, .05), -.4 + i * .048 * (1.8 if not k else 1.2), 0, 0, a, c.r.gauss(0, .06)) @ X(L / 2, 0, 0), L)
    for i in range(6 + 5 * k): a = c.r.uniform(.3, 1.0); slab(c, X(c.r.uniform(0, .1), c.r.uniform(-.38, .38), 0, 0, a, 0) @ X(c.r.uniform(.05, .4), 0, -.012), c.r.uniform(.04, .11), .012)
    c.done()
for k, (w, L, free, over) in enumerate(((.42, 1.3, .52, .10), (.55, .9, .60, .08), (.26, 1.5, .45, .07), (.53, 1.9, .42, .13))):       # wallpaper letting go at the top and folding down over itself: origin on the wall at the top of the bare patch; wall is +y
    c = C("paper_peel_" + "abcd"[k], 110 + k); n = 30; m = 8; ds = L / n; f = 1 - free; ang = pi / 2; ln = [V((0, -.002, -L))]
    for i in range(n):       # up the wall, out in a loose bend, then hanging
        t = (i + 1) / n
        if t > f: ang = max(-pi / 2 - .10 + .12 * math.sin(t * 9 + k), ang - ds / over * (1 + .4 * math.sin(k + i)))
        ln.append(ln[-1] + V((0, -math.cos(ang), math.sin(ang))) * ds)
    rag = lambda i, j: .035 * noise.noise(V((j * .45, i * .0 + (0 if i < m / 2 else 9), k * 3))) + .02 * noise.noise(V((j * 1.3, i, k)))
    vs = []
    for j, q in enumerate(ln):
        fr = max(0, j / n - f) / free
        for i in range(m + 1): u = i / m - .5; tear = .06 * noise.noise(V((i * .9, k * 2, 1))) * (j == n); vs.append(V((u * w * (1 - .16 * fr) + (rag(i, j) if i in (0, m) else 0), q.y - fr * .05 * (.5 + noise.noise(V((u * 3, j * .15, k)))) - (.02 * (2 * u) ** 2 * fr), q.z + tear + fr * .03 * u)))
    c.add(vs, [(j * (m + 1) + i, j * (m + 1) + i + 1, (j + 1) * (m + 1) + i + 1, (j + 1) * (m + 1) + i) for j in range(n) for i in range(m)], (1, 1, 1), [[(a / m * w, b * ds) for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))] for j in range(n) for i in range(m)], "peel", True)
    z0 = -L * free; mm = 10; nn = 14; vs = []       # the bare plaster it left behind
    for j in range(nn + 1):
        for i in range(mm + 1): t = j / nn; e = (.05 * noise.noise(V((j * .5, 3 if i == 0 else 8, k))) if i in (0, mm) else 0); vs.append(V(((i / mm - .5) * w * 1.02 + e, -.001, z0 * (1 - t) - .01 + (.10 * noise.noise(V((i * .6, 5, k))) if j == nn else 0))))
    c.add(vs, [(j * (mm + 1) + i, j * (mm + 1) + i + 1, (j + 1) * (mm + 1) + i + 1, (j + 1) * (mm + 1) + i) for j in range(nn) for i in range(mm)], (0, 0, 0), [[(vs[q].x, vs[q].z) for q in (j * (mm + 1) + i, j * (mm + 1) + i + 1, (j + 1) * (mm + 1) + i + 1, (j + 1) * (mm + 1) + i)] for j in range(nn) for i in range(mm)], "peel", True); c.done()
# ---- webs and wires
c = C("cobweb_corner", 120); n = 10; vs = []; uv = []
for j in range(n + 1):
    for i in range(n + 1): u, v = i / n, j / n; sag = .22 * math.sin(pi * u) * math.sin(pi * v) + .05; vs.append(V((u * .7 * (1 - .15 * v), -v * .7 * (1 - .15 * u), -sag * (.4 + u * v)))); uv.append((u, v))
c.add(vs, [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(n) for i in range(n)], (1, 1, 1), [[uv[q] for q in (j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i)] for j in range(n) for i in range(n)], "cobweb", True); c.done()
c = C("cobweb_strands", 121)
for q in range(9):
    a = V((c.r.uniform(-.5, .5), 0, 0)); L = c.r.uniform(.1, .5); w = c.r.uniform(.006, .02); vs = []; k = 6
    for i in range(k + 1): t = i / k; p = a + V((c.r.gauss(0, .006), c.r.gauss(0, .01), -L * t)); vs += [p + V((-w * (1 - t * .7), 0, 0)), p + V((w * (1 - t * .7), 0, 0))]
    c.add(vs, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(k)], (1, 1, 1), [[(0, i / k), (.08, i / k), (.08, (i + 1) / k), (0, (i + 1) / k)] for i in range(k)], "cobweb", True)
c.done()
def wire(c, pts, r=.0035, col=(.05, .045, .04)):
    n = 5; vs = []
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized(); u = d.orthogonal().normalized(); w = d.cross(u); vs += [p + (u * math.cos(2 * pi * k / n) + w * math.sin(2 * pi * k / n)) * r for k in range(n)]
    c.add(vs, [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k) for i in range(len(pts) - 1) for k in range(n)], col, [[(0, 0)] * 4] * ((len(pts) - 1) * n), "vcol", True)
c = C("wires_hang", 122)
for q in range(3): L = c.r.uniform(.35, 1.0); b = c.r.uniform(-.2, .2); wire(c, [V((b * (i / 12) ** 2 + .02 * math.sin(i * .8 + q), .1 * math.sin(i * .35 + q) * (i / 12), -L * i / 12)) for i in range(13)])
c.done()
c = C("bulb_cord", 123); wire(c, [V((.004 * math.sin(i), .004 * math.cos(i * 1.3), -.62 * i / 10)) for i in range(11)], .003, (.10, .08, .06)); c.lathe(X(0, 0, -.68), [(0, .065), (.017, .06), (.019, .01), (.016, 0)], (.10, .075, .03), 12, "vmetal"); c.lathe(X(0, 0, -.765), [(0, 0), (.018, .006), (.029, .028), (.027, .048), (.014, .075), (.013, .088)], (1, 1, 1), 14, "glass_clear"); c.lathe(X(0, 0, 0), [(.05, 0), (.045, -.02), (.012, -.03), (0, -.03)], (.30, .28, .24), 16); c.done()
# ---- frames stacked against a wall, a wire hanger, shoes
c = C("frames_lean", 130)
for i, (w, h) in enumerate(((.62, .78), (.46, .58), (.52, .40))):
    x = X(-.1 + i * .16, -.06 - i * .05, h / 2, -.16 - i * .02, 0, 0); col = [(.14, .10, .05), (.05, .035, .025), (.20, .16, .08)][i]
    for s in (-1, 1): c.box(x @ X(s * w / 2, 0, 0), (.05, .025, h + .05), col); c.box(x @ X(0, 0, s * h / 2), (w, .025, .05), col)
    c.box(x @ X(0, .004, 0), (w, .008, h), [(.05, .06, .05), (.10, .085, .06), (.07, .06, .07)][i], "vcol")
c.done()
for k in range(2):
    c = C("shoes_" + "ab"[k], 131 + k); col = [(.055, .035, .022), (.02, .018, .018)][k]
    for s in (-1, 1):
        x = X(s * .062, c.r.gauss(0, .03), 0, 0, (pi / 2 if s > 0 and k else 0), s * .12 + c.r.gauss(0, .2)); x = X(0, 0, .042) @ x if s > 0 and k else x; n = 12; m = 9; vs = []
        for j in range(n + 1):
            t = j / n; w = .046 * (math.sin(min(1, t * 2.2 + .15) * pi / 2) * (1 - .35 * math.exp(-((t - .38) / .16) ** 2)) * math.sqrt(max(.02, 1 - max(0, t - .72) ** 2 * 11))); h = .092 * (1 - t) ** .6 + .045 - .02 * t
            for i in range(m): a = pi * i / (m - 1); hh = h * math.sin(a) ** .55; inside = .025 if t < .42 and .3 < i / (m - 1) < .7 else 0; vs.append(x @ V((math.cos(a) * w * (1 - .25 * math.sin(a)), t * .27 - .12, .012 + hh - inside * 2.2)))
        c.add(vs, [(j * m + i, j * m + i + 1, (j + 1) * m + i + 1, (j + 1) * m + i) for j in range(n) for i in range(m - 1)], col, [[(0, 0), (.02, 0), (.02, .02), (0, .02)]] * (n * (m - 1)), "vcol", True); c.box(x @ X(0, .05, .006), (.082, .15, .012), (.02, .015, .012)); c.box(x @ X(0, -.09, .010), (.06, .065, .02), (.02, .015, .012))
    c.done()
c = C("hanger", 133); pts = [V((0, 0, 0)), V((.012, 0, .012)), V((0, 0, .026)), V((-.014, 0, .012)), V((-.006, 0, -.02)), V((0, 0, -.04)), V((.2, 0, -.13)), V((-.2, 0, -.13)), V((0, 0, -.04))]; wire(c, pts, .0016, (.16, .13, .10)); c.done()
# ---- pillows
for k, (w, d, h, m) in enumerate(((.66, .44, .15, "cloth_ticking"), (.60, .42, .11, "cloth_linen"))):
    c = C("pillow_" + "ab"[k], 135 + k); n = 18
    for s in (-1, 1):
        vs = []
        for j in range(n + 1):
            for i in range(n + 1): u, v = i / n * 2 - 1, j / n * 2 - 1; e = max(0, (1 - u ** 4) * (1 - v ** 4)) ** .55; pin = 1 - .07 * (1 - abs(v) ** 2) * abs(u) ** 6; q = noise.noise(V((u * 2.4, v * 2.4, k * 5))); vs.append(V((u * w / 2 * pin, v * d / 2 * (1 - .07 * (1 - u * u) * abs(v) ** 6), h * .45 + s * e * h * .5 * (1 + (.35 if s > 0 else 0) * q) - (.03 * e * math.exp(-(u * u + v * v) * 3) if s > 0 else 0))))
        c.add(vs, [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i)[::s] for j in range(n) for i in range(n)], (1, 1, 1), [[(a / n * w, b / n * d) for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))][::s] for j in range(n) for i in range(n)], m, True)
    c.done()
# ---- leaves and dirt blown in under a broken window or door
c = C("leaf_drift", 140)
for i in range(130):
    a = c.r.random() * 6.28; q = abs(c.r.gauss(0, .34)); s = c.r.uniform(.022, .045); x = X(math.cos(a) * q * 1.3, math.sin(a) * q * .7, .004 + max(0, .05 - q * .1) * c.r.random(), c.r.gauss(0, .5), c.r.gauss(0, .5), c.r.random() * 6); ps = [(0, -s, 0), (s * .6, -s * .2, s * .15), (s * .35, s * .55, s * .1), (0, s, .0), (-s * .35, s * .55, s * .1), (-s * .6, -s * .2, s * .15)]
    c.add([x @ V(p) for p in ps], [(0, 1, 2, 3), (0, 3, 4, 5)], c.r.choice([(.17, .10, .045), (.24, .13, .04), (.11, .07, .04), (.28, .19, .07), (.20, .075, .03)]), [[(.5, 0), (1, .4), (.8, .8), (.5, 1)], [(.5, 0), (.5, 1), (.2, .8), (0, .4)]], "vleaf")
c.done()
bpy.ops.export_scene.gltf(filepath=str(R / "game/assets/kit/kit4.glb"), export_format="GLB", export_materials="EXPORT", export_yup=True, export_animations=False, export_vertex_color="ACTIVE", export_all_vertex_colors=False); print("done %.0fs" % (time.time() - T0))
