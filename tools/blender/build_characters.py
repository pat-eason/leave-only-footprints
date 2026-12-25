"""Builds one explorer (rig, clips and every wearable part) from MakeHuman data (CC0) and the Quaternius animation library (CC0).
blender --factory-startup -b --python tools/blender/build_characters.py -- <male|female> <ual.gltf> <mh_data_dir> <out_dir> [parts]
Writes explorer_<sex>.glb (skeleton and clips), parts/<sex>_<part>.glb (each a skinned mesh with its own blend shapes) and <sex>.json (what the game must know about them).
With "parts" the slow animation step is skipped and the skeleton of the last full build is used.
Blend shapes: f0..f7 faces, s_* sliders (work from -1 to 1), b_* builds, e_* expressions. Everything on the head carries the same ones, so hair, brows and hats follow the face."""
import bpy, sys, os, math, importlib, json, struct
import numpy as np
from mathutils import Vector, Quaternion, Matrix
from mathutils.bvhtree import BVHTree
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import mh
arg = sys.argv[sys.argv.index("--") + 1:]; kind, UAL, DATA, OUT = arg[:4]; QUICK = "parts" in arg[4:]; male = kind == "male"
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.preferences.addon_enable(module="bl_ext.blender_org.mpfb")
TS = importlib.import_module("bl_ext.blender_org.mpfb.services.targetservice").TargetService
B = mh.Base(); D = lambda *p: os.path.join(DATA, *p); os.makedirs(OUT + "/parts", exist_ok=True); BODY = 13380
TRI, TUV = mh.tris(B.F, B.body); BF = [B.F[i] for i in B.body]
# ---------- the body, its faces and its builds ----------
RACE = {"african": .2, "asian": .2, "caucasian": .6}
def both(n, w): return {n.replace("#", "l"): w, n.replace("#", "r"): w}
def macro(race=RACE, age=.5, muscle=.6, weight=.48):
    m = TS.get_default_macro_info_dict(); m.update(gender=1. if male else 0., age=age, muscle=muscle, weight=weight, proportions=.6, height=.55, cupsize=.4); m["race"] = dict(race)
    return B.V0 + B.mix(TS.calculate_target_stack_from_macro_info_dict(m))
# arms brought to measured adult proportions (de Leva 1996), hips in a little, eyes opened to a waking height
FIX = {"arms/measure-upperarm-length-incr": .40 if male else .26, "arms/measure-lowerarm-length-incr": .07 if male else .50, "hip/hip-scale-horiz-decr": .55 if male else 0.,
       **both("eyes/#-eye-height2-incr", .5 if male else .12), **both("eyes/#-eye-height3-incr", .2 if male else .05)}
V = macro() + B.mix(FIX); FLOOR = V[:BODY, 1].min(); V = V - [0, FLOOR, 0]
W = np.clip(B.W, 0, None); W = W / np.maximum(W.sum(1, keepdims=True), 1e-6); BI = {b: i for i, b in enumerate(B.bones)}
J = {b: B.joint(V, B.rig["mixamorig:" + b]["head"]) for b in B.bones}; TAIL = {b: B.joint(V, B.rig["mixamorig:" + b]["tail"]) for b in B.bones}
def slope(V):
    """MakeHuman's shoulders are drawn for arms held out; let down, the caps ride up level with the neck like pads. Here the arms are let down with the real weights, the tops lowered to a
    line from the neck over the acromion to the deltoid (heights and breadths: ANSUR 2012, acromion at .82 of stature), and the change taken back to the rest pose, so skin and clothes follow alike."""
    P = V.copy(); arm = [i for i, b in enumerate(B.bones) if b.startswith(("LeftArm", "LeftForeArm", "LeftHand", "RightArm", "RightForeArm", "RightHand"))]; wa = W[:, arm].sum(1); up_ = W[:, BI["Head"]] + W[:, BI["Neck"]]; H = V[:BODY, 1].max()
    from mathutils.kdtree import KDTree
    kd = KDTree(BODY); [kd.insert(Vector(p), i) for i, p in enumerate(V[:BODY])]; kd.balance(); near = np.arange(B.n); near[BODY:] = [kd.find(Vector(p))[1] for p in V[BODY:]]; wa = wa[near]; up_ = up_[near]
    acr, delt = (.2365 * H / 2, .290 * H / 2) if male else (.2240 * H / 2, .276 * H / 2)
    for s, g in (("Left", 1), ("Right", -1)):
        j = J[s + "Arm"]; d = J[s + "ForeArm"] - j; d /= np.linalg.norm(d); R = np.array(Vector(d).rotation_difference(Vector((.11 * g, -.99, .03)).normalized()).to_matrix()); m = np.where((V[:, 0] * g > .045) & (np.abs(V[:, 1] - j[1]) < .32) & (V[:, 1] < j[1] + .17))[0]; nk = np.clip(1.5 - up_[m] * 2, 0, 1)
        M = wa[m][:, None, None] * R + (1 - wa[m])[:, None, None] * np.eye(3); Q = V[m] + wa[m][:, None] * ((V[m] - j) @ R.T + j - V[m]); x = Q[:, 0] * g; y0 = j[1] - .06; ya = .82 * H; yn = j[1] + .066 * H * .92
        cap = lambda x: np.where(x < acr, np.interp(x, [.066, (.066 + acr) / 2, acr], [yn, (yn + ya) / 2 - .006, ya]), y0 + (ya - y0) * np.sqrt(np.clip(1 - ((x - acr) / (delt - acr)) ** 2, .02, 1)))
        bx = np.arange(.05, .30, .01); sk = (m < BODY) & (nk > .99); top = np.array([Q[sk & (np.abs(x - b) < .009), 1].max(initial=y0 + .001) for b in bx]); top = np.convolve(np.pad(top, 1, "edge"), [.25, .5, .25], "valid")
        k = np.clip((cap(x) - y0) / np.maximum(np.interp(x, bx, top) - y0, .01), .45, 1.); k = 1 - (1 - k) * np.clip((x - .055) / .035, 0, 1) * nk; up = Q[:, 1] > y0; dy = np.where(up, (Q[:, 1] - y0) * (k - 1), 0.); print("shoulder", s, "H %.3f" % H, "lowered by up to %.3f" % -dy.min(), "top", [round(float(t - j[1]), 3) for t in top[::3]], "cap", (cap(bx[::3]) - j[1]).round(3))
        P[m] += np.linalg.solve(M, np.c_[0 * dy, dy, 0 * dy][:, :, None])[:, :, 0]
    return P
V = slope(V)
hn = W[:, BI["Head"]] + W[:, BI["Neck"]]; ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
FADE = ss(J["Neck"][1] - .075, J["Neck"][1] + .03, V[:, 1]) * np.clip(hn * 2, 0, 1); RING = (FADE[:BODY] > .15) & (FADE[:BODY] < .6)
def on_head(d, settle=True):
    """keeps a change to the head, faded out down the neck, without lifting or sliding the head off the neck"""
    return (d - (d[:BODY][RING].mean(0) if settle else 0)) * FADE[:, None]
def signed(k, inc, dec): return (B.mix({n: 1. for n in inc}) - B.mix({n: 1. for n in dec})) * .5 * k
def lr(*n): return [x.replace("#", s) for x in n for s in "lr"]
FACES = {  # race mix (African, Asian, European), age (.5 is 25, 1 is 90), then detail targets
 "male": [((0, 0, 1), .54, {"head/head-square": .40, "chin/chin-width-incr": .30, "nose/nose-hump-incr": .30, "nose/nose-scale-vert-incr": .15}),
          ((.92, 0, .08), .54, {"head/head-oval": .35, "mouth/mouth-lowerlip-volume-incr": .20, "nose/nose-width3-incr": .15, "chin/chin-prominent-incr": .15}),
          ((.0, .92, .08), .53, {"head/head-diamond": .20, **both("eyes/#-eye-epicanthus-in", .30), **both("cheek/#-cheek-bones-incr", .20), "nose/nose-hump-decr": .10}),
          ((.5, .04, .46), .57, {"head/head-rectangular": .35, "nose/nose-width2-incr": .20, "mouth/mouth-scale-horiz-incr": .20, "forehead/forehead-scale-vert-incr": .20}),
          ((.12, .40, .48), .62, {"head/head-invertedtriangular": .45, "head/head-scale-vert-incr": .15, "nose/nose-hump-incr": .55, "nose/nose-scale-depth-incr": .20, "eyebrows/eyebrows-trans-down": .25, **both("cheek/#-cheek-volume-decr", .30)}),
          ((0, .05, .95), .80, {"head/head-fat-incr": .15, "nose/nose-volume-incr": .30, "nose/nose-point-down": .25, **both("eyes/#-eye-bag-incr", .35), "mouth/mouth-laugh-lines-in": .30, **both("ears/#-ear-scale-incr", .25), **both("ears/#-ear-lobe-incr", .3)}),
          ((.9, 0, .1), .72, {"head/head-round": .30, "head/head-fat-incr": .15, "nose/nose-width1-incr": .25, "mouth/mouth-laugh-lines-in": .20, **both("eyes/#-eye-bag-incr", .25)}),
          ((.05, .88, .07), .74, {"head/head-square": .30, **both("eyes/#-eye-eyefold-down", .30), **both("cheek/#-cheek-volume-incr", .25), "mouth/mouth-upperlip-volume-decr": .20, **both("eyes/#-eye-bag-incr", .25)})],
 "female": [((0, 0, 1), .54, {"head/head-oval": .30, "nose/nose-point-up": .20, "nose/nose-scale-horiz-decr": .10, "chin/chin-prominent-decr": .10}),
          ((.92, 0, .08), .53, {"head/head-round": .20, **both("cheek/#-cheek-bones-incr", .25), "mouth/mouth-upperlip-volume-incr": .15, "forehead/forehead-scale-vert-incr": .15}),
          ((0, .92, .08), .54, {"head/head-round": .25, **both("eyes/#-eye-epicanthus-in", .30), "chin/chin-width-decr": .20, "nose/nose-width3-decr": .10}),
          ((.46, .1, .44), .56, {"head/head-diamond": .20, "mouth/mouth-scale-horiz-incr": .25, "nose/nose-width3-incr": .15, **both("cheek/#-cheek-volume-decr", .20)}),
          ((.15, .35, .5), .61, {"head/head-rectangular": .40, "nose/nose-hump-incr": .45, "nose/nose-scale-vert-incr": .20, "chin/chin-prominent-incr": .20, "eyebrows/eyebrows-trans-down": .15}),
          ((0, .04, .96), .82, {"head/head-triangular": .15, "nose/nose-hump-incr": .25, **both("eyes/#-eye-bag-incr", .35), "mouth/mouth-laugh-lines-in": .30, **both("ears/#-ear-lobe-incr", .3), "mouth/mouth-lowerlip-volume-decr": .15}),
          ((.9, .02, .08), .71, {"head/head-square": .20, "head/head-fat-incr": .20, "nose/nose-width2-incr": .20, **both("eyes/#-eye-bag-incr", .20)}),
          ((.03, .9, .07), .75, {"head/head-oval": .20, **both("eyes/#-eye-eyefold-down", .30), **both("cheek/#-cheek-volume-incr", .20), "mouth/mouth-laugh-lines-in": .20, "nose/nose-width1-incr": .15})]}[kind]
ASYM = ["brown-1", "brown-2", "cheek-1", "cheek-2", "ear-1", "ear-3", "eye-1", "eye-4", "eye-7", "jaw-1", "jaw-2", "jaw-3", "mouth-1", "mouth-2", "nose-1", "nose-2", "nose-4", "temple-1", "top-1"]
SLIDE = {"width": (.40, ["head/head-scale-horiz-incr"], ["head/head-scale-horiz-decr"]), "length": (.30, ["head/head-scale-vert-incr"], ["head/head-scale-vert-decr"]),
 "jaw": (.50, ["chin/chin-width-incr", "chin/chin-bones-incr"], ["chin/chin-width-decr", "chin/chin-bones-decr"]), "chin": (.50, ["chin/chin-prominent-incr", "chin/chin-height-incr"], ["chin/chin-prominent-decr", "chin/chin-height-decr"]),
 "nose": (.50, ["nose/nose-volume-incr", "nose/nose-scale-vert-incr"], ["nose/nose-volume-decr", "nose/nose-scale-vert-decr"]), "nosewide": (.50, ["nose/nose-width1-incr", "nose/nose-width2-incr", "nose/nose-width3-incr"], ["nose/nose-width1-decr", "nose/nose-width2-decr", "nose/nose-width3-decr"]),
 "bridge": (.55, ["nose/nose-hump-incr"], ["nose/nose-hump-decr"]), "eyes": (.50, lr("eyes/#-eye-scale-incr"), lr("eyes/#-eye-scale-decr")), "tilt": (.65, lr("eyes/#-eye-corner2-up"), lr("eyes/#-eye-corner2-down")),
 "lids": (.70, lr("eyes/#-eye-eyefold-down"), lr("eyes/#-eye-eyefold-up")), "lips": (.50, ["mouth/mouth-upperlip-volume-incr", "mouth/mouth-lowerlip-volume-incr"], ["mouth/mouth-upperlip-volume-decr", "mouth/mouth-lowerlip-volume-decr"]),
 "mouth": (.40, ["mouth/mouth-scale-horiz-incr"], ["mouth/mouth-scale-horiz-decr"]), "cheekbone": (.50, lr("cheek/#-cheek-bones-incr"), lr("cheek/#-cheek-bones-decr")), "cheeks": (.50, lr("cheek/#-cheek-volume-incr"), lr("cheek/#-cheek-volume-decr")),
 "brow": (.45, ["eyebrows/eyebrows-trans-down", "eyebrows/eyebrows-trans-forward"], ["eyebrows/eyebrows-trans-up", "eyebrows/eyebrows-trans-backward"]), "ears": (.40, lr("ears/#-ear-scale-incr", "ears/#-ear-wing-incr"), lr("ears/#-ear-scale-decr", "ears/#-ear-wing-decr")),
 "age": (.80, ["head/head-age-incr", "mouth/mouth-laugh-lines-in"] + lr("eyes/#-eye-bag-incr"), ["head/head-age-decr", "mouth/mouth-laugh-lines-out"] + lr("eyes/#-eye-bag-decr"))}
SH = {}; base0 = macro()
U = lambda n: sum(B.target(f"expression/units/{r}/{n}") * w for r, w in RACE.items())
def few(d, mm): return d * mm / max(np.linalg.norm(d, axis=1).max() * 1000, 1e-6)      # so many millimetres at the most
def rest(i):
    """a face at rest is never even: one brow a little up and the other a little drawn, one corner of the mouth tucked in, one lid lower, the fold beside the nose just there"""
    r = np.random.RandomState(70 + i + (0 if male else 50)); a, b = ("left", "right") if r.rand() < .5 else ("right", "left"); c = 1 if r.rand() < .5 else -1; half = ss(-.004, .012, V[:, 0] * c)[:, None]
    return few(U(f"eyebrows-{a}-up"), r.uniform(1.3, 2.0)) + few(U(f"eyebrows-{b}-down"), r.uniform(.4, .9)) + few(U("mouth-corner-puller") * half, r.uniform(1.0, 1.7)) + few(U(f"eye-{b}-closure"), r.uniform(.3, .7)) + few(B.target("mouth/mouth-laugh-lines-in"), .9)
for i, (r, age, ex) in enumerate(FACES):
    rng = np.random.RandomState(40 + i + (0 if male else 100)); asy = {f"asym/asym-{a}-{rng.choice(['l', 'r'])}": rng.uniform(.08, .20) for a in rng.choice(ASYM, 6, replace=False)}      # nobody is symmetrical
    SH[f"f{i}"] = on_head(macro(dict(zip(("african", "asian", "caucasian"), r)), age) - base0) + on_head(B.mix({**ex, **asy}), False) + on_head(rest(i), False)
for k, (w, a, b) in SLIDE.items(): SH["s_" + k] = on_head(signed(w, a, b), False)
def build(**k):
    """a build changes flesh, not bones: whatever the joints moved is taken out again, so one skeleton serves them all"""
    d = macro(**k) - base0; mv = np.array([B.joint(d, B.rig["mixamorig:" + b]["head"]) for b in B.bones]); return d - W @ mv
SH["b_heavy"] = build(weight=.86, muscle=.56); SH["b_slim"] = build(weight=.20, muscle=.55); SH["b_muscle"] = build(muscle=.92) * .9
SH["e_blinkL"] = U("eye-left-closure"); SH["e_blinkR"] = U("eye-right-closure"); SH["e_brow"] = (U("eyebrows-left-up") + U("eyebrows-right-up")) * .7; SH["e_frown"] = (U("eyebrows-left-down") + U("eyebrows-right-down")) * .7
SH["e_open"] = U("mouth-open") * .6; SH["e_smile"] = U("mouth-corner-puller") * .7
SHV = {k: V + d for k, d in SH.items()}
# ---------- skeleton ----------
PAR = {b: (e["parent"] or "").replace("mixamorig:", "") for b, e in zip(B.bones, B.rig.values())}; EYE = {s: V[B.idx(f"joint-{s[0].lower()}-eye")].mean(0) + [0, .0002, .0002] for s in ("Left", "Right")}
OLDHEAD = J["Head"].copy(); J["Head"] = np.array([0, EYE["Left"][1] - .024, J["Neck"][2] + .004]); TAIL["Neck"] = J["Head"].copy()      # the skull turns on the top vertebra, level with the ear holes, not at the jaw
Z = lambda p: Vector((p[0], -p[2], p[1]))
ad = bpy.data.armatures.new("Rig"); rig = bpy.data.objects.new("Rig", ad); bpy.context.collection.objects.link(rig); bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode='EDIT')
for b, e in zip(B.bones, B.rig.values()):
    n = ad.edit_bones.new(b); n.head = Z(J[b]); n.tail = Z(TAIL[b]); n.roll = e["roll"]
for b in PAR: ad.edit_bones[b].parent = ad.edit_bones[PAR[b]] if PAR[b] else None
def sub(name, par, a, b):      # a helper bone lying along its parent
    n = ad.edit_bones.new(name); p = ad.edit_bones[par]; n.head = p.head.lerp(p.tail, a); n.tail = p.head.lerp(p.tail, b); n.roll = p.roll; n.parent = p; B.bones.append(name)
for s in ("Left", "Right"):
    sub(s + "ForeArmTwist1", s + "ForeArm", .34, .67); sub(s + "ForeArmTwist2", s + "ForeArm", .67, 1); sub(s + "ArmTwist", s + "Arm", 0, .33)
    n = ad.edit_bones.new(s + "Eye"); n.head = Z(EYE[s]); n.tail = Z(EYE[s] + [0, 0, .02]); n.parent = ad.edit_bones["Head"]; B.bones.append(s + "Eye")
bpy.ops.object.mode_set(mode='OBJECT'); BI = {b: i for i, b in enumerate(B.bones)}; W = np.c_[W, np.zeros((B.n, len(B.bones) - W.shape[1]))]
def split(P, w):
    """hands the forearm's and upper arm's skin over to the twist bones: the wrist end turns with the hand, the shoulder end stays behind"""
    w = w.copy()
    for s in ("Left", "Right"):
        a, b = J[s + "ForeArm"], J[s + "Hand"]; t = np.clip((P - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1); f = w[:, BI[s + "ForeArm"]].copy(); hd = w[:, BI[s + "Hand"]] > .01
        k = np.clip(t / .5, 0, 1); q = np.clip(t / .5 - 1, 0, 1); w[:, BI[s + "ForeArm"]] = f * (1 - k); w[:, BI[s + "ForeArmTwist1"]] = f * k * (1 - q); w[:, BI[s + "ForeArmTwist2"]] = f * k * q
        a, b = J[s + "Arm"], J[s + "ForeArm"]; t = np.clip((P - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1); f = w[:, BI[s + "Arm"]].copy(); k = 1 - ss(0, .65, t); w[:, BI[s + "ArmTwist"]] = f * k; w[:, BI[s + "Arm"]] = f * (1 - k)
    return w
WS = split(V, W)
# ---------- clips: retargeted from the library, then the ones written by hand ----------
SKEL = f"{OUT}/explorer_{kind}.glb"
if not QUICK:
    # one hidden triangle, so the file carries a skin and the game gets a skeleton
    me = bpy.data.meshes.new("Peg"); me.from_pydata([(0, 0, 1), (.001, 0, 1), (0, .001, 1)], [], [(0, 1, 2)]); peg = bpy.data.objects.new("Peg", me); bpy.context.collection.objects.link(peg); peg.parent = rig; peg.modifiers.new("Armature", "ARMATURE").object = rig
    for b in B.bones: peg.vertex_groups.new(name=b).add([0, 1, 2], 1.0 if b == "Hips" else 0.0, 'REPLACE')
    before=set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=UAL)
    src=[o for o in set(bpy.data.objects)-before if o.type=='ARMATURE'][0]
    F={"Index":"f_index","Middle":"f_middle","Ring":"f_ring","Pinky":"f_pinky","Thumb":"thumb"}
    MAP={"Hips":"DEF-hips","Spine":"DEF-spine.001","Spine1":"DEF-spine.002","Spine2":"DEF-spine.003","Neck":"DEF-neck","Head":"DEF-head"}
    for S,s in(("Left","L"),("Right","R")):
        MAP.update({S+"Shoulder":f"DEF-shoulder.{s}",S+"Arm":f"DEF-upper_arm.{s}",S+"ForeArm":f"DEF-forearm.{s}",S+"Hand":f"DEF-hand.{s}",S+"UpLeg":f"DEF-thigh.{s}",S+"Leg":f"DEF-shin.{s}",S+"Foot":f"DEF-foot.{s}",S+"ToeBase":f"DEF-toe.{s}"})
        for f,g in F.items():
            for i in(1,2,3): MAP[f"{S}Hand{f}{i}"]=f"DEF-{g}.0{i}.{s}"
    CHILD={"Hips":"Spine","Spine":"Spine1","Spine1":"Spine2","Spine2":"Neck","Neck":"Head"}
    for S in("Left","Right"):
        CHILD.update({S+"Shoulder":S+"Arm",S+"Arm":S+"ForeArm",S+"ForeArm":S+"Hand",S+"Hand":S+"HandMiddle1",S+"UpLeg":S+"Leg",S+"Leg":S+"Foot",S+"Foot":S+"ToeBase"})
        for f in F:
            for i in(1,2): CHILD[f"{S}Hand{f}{i}"]=f"{S}Hand{f}{i+1}"
    order=[b.name for b in rig.data.bones if b.name in MAP]
    acts={a.name.split("|")[-1]:a for a in bpy.data.actions}
    for k,a in acts.items(): a.name="src_"+k
    sc=bpy.context.scene; sc.render.fps=30
    def use(act):
        src.animation_data_create(); src.animation_data.action=act
        if hasattr(src.animation_data,"action_slot") and act.slots: src.animation_data.action_slot=act.slots[0]
    for t in list(src.animation_data.nla_tracks) if src.animation_data else []: src.animation_data.nla_tracks.remove(t)
    use(acts["A_TPose"]); sc.frame_set(1); bpy.context.view_layer.update()
    SW=src.matrix_world.copy()
    def spose(n): return SW@src.pose.bones[MAP[n]].matrix
    sref={n:spose(n).to_quaternion() for n in order}; spos={n:spose(n).translation.copy() for n in order}
    trest={n:rig.data.bones[n].matrix_local.to_quaternion() for n in order}; tpos={n:rig.data.bones[n].head_local.copy() for n in order}
    tref={};delta={}
    for n in order:
        if n in CHILD:
            a=(tpos[CHILD[n]]-tpos[n]).normalized(); b=(spos[CHILD[n]]-spos[n]).normalized(); q=a.rotation_difference(b)
            if n in("Hips","Spine","Spine1","Spine2","Neck","LeftShoulder","RightShoulder","LeftFoot","RightFoot"): q=Quaternion()
        else: q=delta.get(rig.data.bones[n].parent.name,Quaternion())
        if n in("Head","LeftToeBase","RightToeBase"): q=Quaternion()
        delta[n]=q; tref[n]=q@trest[n]
    legS=(spos["LeftUpLeg"]-spos["LeftFoot"]).length; legT=(tpos["LeftUpLeg"]-tpos["LeftFoot"]).length; ratio=legT/legS
    print("ratio",ratio)
    par={n:(rig.data.bones[n].parent.name if rig.data.bones[n].parent else None) for n in order}
    rl={n:((rig.data.bones[par[n]].matrix_local.inverted() if par[n] else Matrix())@rig.data.bones[n].matrix_local) for n in order}
    rig.animation_data_create()
    for pb in rig.pose.bones: pb.rotation_mode='QUATERNION'
    prevq={}
    def key(world,hip,frame):
        W={}
        for n in order:
            P=W[par[n]] if par[n] else Matrix()
            restw=P@rl[n]; q=world.get(n)
            q=q if q is not None else restw.to_quaternion()
            loc=hip if n=="Hips" else restw.translation
            W[n]=Matrix.LocRotScale(loc,q,None); b=restw.inverted()@W[n]; pb=rig.pose.bones[n]
            bq=b.to_quaternion()
            if n in prevq and prevq[n].dot(bq)<0: bq.negate()
            prevq[n]=bq.copy(); pb.rotation_quaternion=bq; pb.keyframe_insert("rotation_quaternion",frame=frame)
            if n=="Hips": pb.location=b.translation; pb.keyframe_insert("location",frame=frame)
        return W
    def new_action(name):
        prevq.clear(); a=bpy.data.actions.new(name); a.use_fake_user=True; rig.animation_data.action=a; return a
    made=[]
    CL="Idle_Loop Walk_Loop Jog_Fwd_Loop Sprint_Loop Crouch_Idle_Loop Crouch_Fwd_Loop Jump_Start Jump_Loop Jump_Land Interact PickUp_Table Push_Loop Sitting_Idle_Loop Idle_Torch_Loop Fixing_Kneeling Idle_Talking_Loop Hit_Chest Death01 Dance_Loop".split()
    for c in CL:
        if c not in acts: print("MISSING",c); continue
        a=acts[c]; use(a); f0,f1=int(a.frame_range[0]),int(round(a.frame_range[1])); step=max(1,round((f1-f0)/ (f1-f0)))
        data=[]
        for f in range(f0,f1+1,2 if f1-f0>24 else 1):
            sc.frame_set(f); w={n:spose(n).to_quaternion()@sref[n].inverted()@tref[n] for n in order}
            data.append((f-f0,w,tpos["Hips"]+(spose("Hips").translation-spos["Hips"])*ratio))
        na=new_action(c.replace("_Loop","")); made.append(na)
        for f,w,h in data: key(w,h,f)
    # ---------- authored clips (crawl, ladder climb, clamber) ----------
    L1=(tpos["LeftArm"]-tpos["LeftForeArm"]).length; L2=(tpos["LeftForeArm"]-tpos["LeftHand"]).length
    K1=(tpos["LeftUpLeg"]-tpos["LeftLeg"]).length; K2=(tpos["LeftLeg"]-tpos["LeftFoot"]).length
    def ik(root,tgt,pole,a,b):
        d=tgt-root; l=min(max(d.length,abs(a-b)+1e-3),a+b-1e-3); u=d.normalized(); p=(pole-u*pole.dot(u)).normalized()
        x=(a*a-b*b+l*l)/(2*l); h=math.sqrt(max(a*a-x*x,0)); m=root+u*x+p*h; return m,root+u*l
    def aim(n,dirv,extra=None):
        """world rot turning bone n's rest direction (to its child) to dirv, on top of body rotation"""
        r=(tpos[CHILD[n]]-tpos[n]).normalized(); body=extra or Quaternion(); return (body@r).rotation_difference(dirv)@body@trest[n]
    def body_pose(hip,pitch,hands,feet,elbow,knee,footdir,handdir,head_up,roll=0.0,yaw=0.0):
        B=Quaternion((0,0,1),yaw)@Quaternion((1,0,0),pitch)@Quaternion((0,1,0),roll); w={}
        for n in("Hips","Spine","Spine1","Spine2","LeftShoulder","RightShoulder"): w[n]=B@trest[n]
        H=Quaternion((1,0,0),head_up)@B; w["Neck"]=B.slerp(H,.5)@trest["Neck"]; w["Head"]=H@trest["Head"]
        pt=lambda n:hip+B@(tpos[n]-tpos["Hips"])
        for S,h,f in(("Left",hands[0],feet[0]),("Right",hands[1],feet[1])):
            sg=1 if S=="Left" else -1
            m,e=ik(pt(S+"Arm"),h,Vector((elbow[0]*sg,elbow[1],elbow[2])),L1,L2)
            w[S+"Arm"]=aim(S+"Arm",(m-pt(S+"Arm")).normalized(),B); w[S+"ForeArm"]=aim(S+"ForeArm",(e-m).normalized(),B); w[S+"Hand"]=aim(S+"Hand",Vector(handdir).normalized(),B)
            m,e=ik(pt(S+"UpLeg"),f,Vector((knee[0]*sg,knee[1],knee[2])),K1,K2)
            w[S+"UpLeg"]=aim(S+"UpLeg",(m-pt(S+"UpLeg")).normalized(),B); w[S+"Leg"]=aim(S+"Leg",(e-m).normalized(),B); w[S+"Foot"]=aim(S+"Foot",Vector(footdir).normalized(),B)
            if handdir[2]>0.3:
                for fi in F:
                    if fi=="Thumb": continue
                    for i in(1,2): w[f"{S}Hand{fi}{i}"]=aim(f"{S}Hand{fi}{i}",Vector((0,-.3,-.9 if i==2 else .2)).normalized(),B)
        return w
    hz=tpos["Hips"].z; sw=abs(tpos["LeftArm"].x)
    def clip(name,n,fn):
        na=new_action(name); made.append(na)
        for f in range(0,n+1,2): w,h=fn(f/n); key(w,h,f)
    pi_=math.pi; S_=lambda t:math.sin(2*math.pi*t)
    def crawl(amp):
        def fn(t):
            s=S_(t); c=math.cos(2*math.pi*t); hip=Vector((.015*s*amp,.12,K1*1.0+.03)); sh=.19*amp
            lift=lambda x:max(0,x)*.09*amp
            hands=[Vector((sw+.03,-.42-sh*s,.05+lift(c))),Vector((-sw-.03,-.42+sh*s,.05+lift(-c)))]
            kneeY=lambda x:hip.y+.02+x
            feet=[Vector((.13,hip.y+K2*.98+.0+sh*s,.09+lift(-c)*.6)),Vector((-.13,hip.y+K2*.98-sh*s,.09+lift(c)*.6))]
            return body_pose(hip,math.radians(72),hands,feet,(.35,.6,.1),(0.05,-1,-.35),(0,.8,-.5),(0,-1,-.05),math.radians(-58),roll=.05*s*amp),hip
        return fn
    clip("Crawl",40,crawl(1.0)); clip("Crawl_Idle",60,lambda t:crawl(0.0)(t))
    def climb(t):
        s=S_(t); hip=Vector((.02*s,.18,hz-.06)); r=.15
        ph=lambda t:(-1+4*(t%1) if (t%1)<.5 else 3-4*(t%1)) # triangle wave
        a=ph(t); hands=[Vector((.2,-.24,hz+.72+r*a)),Vector((-.2,-.24,hz+.72-r*a))]; feet=[Vector((.12,-.14,.27-r*a)),Vector((-.12,-.14,.27+r*a))]
        return body_pose(hip,math.radians(6),hands,feet,(.6,.2,-.8),(.35,-1,.2),(0,-1,-.25),(0,-.35,.9),math.radians(-12)),hip
    clip("Climb",32,climb)
    def clamber(t):
        e=t*t*(3-2*t); hip=Vector((0,.2-.35*e,hz-.12+.05*math.sin(math.pi*t))); hz2=hz+.55-.6*e
        hands=[Vector((.24,-.34,max(hz2,.95))),Vector((-.24,-.34,max(hz2,.95)))]
        k=math.sin(math.pi*t); feet=[Vector((.12,-.05-.2*k,.1+.5*k)),Vector((-.12,.12,.08+.15*k))]
        return body_pose(hip,math.radians(8+38*math.sin(math.pi*min(1,t*1.1))),hands,feet,(.7,.4,-.2),(.25,-1,.2),(0,-1,-.4),(0,-1,.1),math.radians(-15)),hip
    clip("Clamber",30,clamber)

    # ---------- emotes (upper body only; the game masks legs) ----------
    sh=Vector((sw,0,tpos["LeftArm"].z)); restL=Vector((sw+.10,-.05,hz-.02)); restR=Vector((-sw-.10,-.05,hz-.02))
    CURL={"open":(0,0,0),"fist":(1.35,1.5,1.0),"relax":(.35,.4,.3)}
    def emote(name,n,fn):
        def f(t):
            env=min(1,t/.14,(1-t)/.14); env=env*env*(3-2*env); q=fn(t); hip=tpos["Hips"].copy(); hip.z-=.01
            hr=restR.lerp(q["r"],env); hl=restL.lerp(q.get("l",restL),env)
            w=body_pose(hip,math.radians(q.get("lean",0)*env),[hl,hr],[Vector((.11,.0,tpos["LeftFoot"].z)),Vector((-.11,.0,tpos["RightFoot"].z))],q.get("elbow",(.7,.5,-.6)),(.1,-1,0),(0,-.8,-.5),(0,-.2,-1),math.radians(q.get("head",0)*env),yaw=q.get("yaw",0)*env)
            for S in("Left","Right"):
                d=q.get("hd"+S[0].lower())
                if d is None: continue
                dv=Vector((0,-.2,-1)).lerp(Vector(d),env).normalized(); w[S+"Hand"]=aim(S+"Hand",dv,Quaternion(dv,(1 if S=="Left" else -1)*q.get("tw"+S[0].lower(),0)*env))
                base=w[S+"Hand"]@trest[S+"Hand"].inverted(); c=q.get("curl"+S[0].lower(),{})
                side=(base@Vector((0,1,0))).normalized()
                for fi in F:
                    a=CURL[c.get(fi,c.get("*","relax"))]; acc=0
                    for i in(1,2,3):
                        acc+=a[i-1]*env*(.45 if fi=="Thumb" else 1)*(1 if S=="Left" else -1); w[f"{S}Hand{fi}{i}"]=Quaternion(side,acc)@base@trest[f"{S}Hand{fi}{i}"]
            return w,hip
        clip("Emote_"+name,n,f)
    H0=OLDHEAD[1]      # the hand heights below were set against the old, lower head joint
    emote("Wave",60,lambda t:dict(r=Vector((-.40+.07*math.sin(t*2*pi_*4),-.18,H0+.16)),hdr=(.25*math.sin(t*2*pi_*4),-.1,1),twr=0,curlr={"*":"open"},head=-4))
    emote("Point",50,lambda t:dict(r=Vector((-.16,-.62,sh.z-.02)),hdr=(0,-1,.02),curlr={"*":"fist","Index":"open"},lean=4))
    emote("Beckon",54,lambda t:dict(r=Vector((-.26,-.34-.10*math.cos(t*2*pi_*3),sh.z+.02+.08*math.sin(t*2*pi_*3))),hdr=(0,-.55*math.cos(t*2*pi_*3),1),twr=pi_,curlr={"*":"relax"},lean=5))
    emote("Stop",48,lambda t:dict(r=Vector((-.24,-.50,sh.z+.10)),hdr=(0,-.12,1),curlr={"*":"open"},lean=-4))
    emote("ThumbsUp",48,lambda t:dict(r=Vector((-.24,-.44,sh.z-.08+.02*math.sin(t*2*pi_*2))),hdr=(.1,-1,.1),twr=-pi_/2,curlr={"*":"fist","Thumb":"open"},head=6*math.sin(t*2*pi_*2)))
    emote("Shush",54,lambda t:dict(r=Vector((-.045,-.22,H0-.05)),hdr=(.12,-.1,1),curlr={"*":"fist","Index":"open"},lean=9,elbow=(.7,-.3,-.7)))
    emote("Shrug",44,lambda t:dict(r=Vector((-.42,-.26,sh.z-.22)),l=Vector((.42,-.26,sh.z-.22)),hdr=(-.6,-.6,.1),hdl=(.6,-.6,.1),twr=pi_/2,twl=pi_/2,curlr={"*":"open"},curll={"*":"open"},head=5))
    emote("Clap",48,lambda t:dict(r=Vector((-.03-.10*abs(math.sin(t*2*pi_*3)),-.36,sh.z-.10)),l=Vector((.03+.10*abs(math.sin(t*2*pi_*3)),-.36,sh.z-.10)),hdr=(.2,-.6,.7),hdl=(-.2,-.6,.7),twr=0,twl=0,curlr={"*":"open"},curll={"*":"open"},head=4))
    for o in set(bpy.data.objects)-before: bpy.data.objects.remove(o,do_unlink=True)
    for a in list(bpy.data.actions):
        if a not in made: bpy.data.actions.remove(a)
    for a in made:
        t=rig.animation_data.nla_tracks.new(); t.name=a.name; t.strips.new(a.name,0,a)
    rig.animation_data.action=None
    os.makedirs(OUT, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=SKEL, export_format='GLB', export_animations=True, export_animation_mode='NLA_TRACKS', export_force_sampling=True, export_morph=False, export_image_format='NONE', export_yup=True, export_def_bones=False)
    print("WROTE", SKEL, os.path.getsize(SKEL) / 1e6, "MB")
# ---------- parts: every mesh is written as its own small glb on that same skeleton ----------
_g = open(SKEL, "rb").read(); _n = struct.unpack("<I", _g[12:16])[0]; _j = json.loads(_g[20:20 + _n]); _bin = _g[28 + _n:]; _sk = _j["skins"][0]
def _acc(a): a = _j["accessors"][a]; v = _j["bufferViews"][a["bufferView"]]; o = v.get("byteOffset", 0) + a.get("byteOffset", 0); return _bin[o:o + a["count"] * 64]
IBM = _acc(_sk["inverseBindMatrices"]); JN = [_j["nodes"][i]["name"] for i in _sk["joints"]]; JCOL = [BI[n] for n in JN]
_bones = set(_sk["joints"])
META = {"uvm": {}, "photo": {}}
PHOTO = {"legs_jeans": "jacket", "legs_work": "work", "legs_wool": "wool", "top_jacket": "jacket", "top_sweater": "sweater", "top_shirt": "work", "top_stripe": "stripe", "top_tee": "tee", "top_polo": "polo", "top_overalls": "overalls", "feet_boots": "shoes", "feet_shoes": "shoes", "feet_trainers": "trainers", "feet_ankle": "ankle", "gloves": "gloves", "hat_cap": "cap"}
_im = {}
def average(s, photo):
    """the photograph's own colour over just this piece of cloth, linear, so the game can divide it out"""
    if photo not in _im: im = bpy.data.images.load(f"{OUT}/tex/{photo}_c.jpg"); w, h = im.size; a = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(a); _im[photo] = a.reshape(h, w, 4)[..., :3] ** 2.2
    a = _im[photo]; h, w = a.shape[:2]; t = s["uv"][s["tuv"]]; r = np.random.RandomState(1); q = []
    for _ in range(12): b = r.dirichlet((1, 1, 1), len(t)); p = (t * b[:, :, None]).sum(1); q.append(a[np.clip((p[:, 1] * h).astype(int), 0, h - 1), np.clip((p[:, 0] * w).astype(int), 0, w - 1)])
    e = t[:, 1] - t[:, 0]; f = t[:, 2] - t[:, 0]; A = np.abs(e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0]); return [round(float(x), 4) for x in (np.mean(q, 0) * A[:, None]).sum(0) / A.sum()]
def uvm(s):
    """metres covered by one unit of the picture, so weave and pores can be laid on at their true size"""
    a = s["P"][s["tri"]]; b = s["uv"][s["tuv"]]; A = np.linalg.norm(np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]), axis=1); e, f = b[:, 1] - b[:, 0], b[:, 2] - b[:, 0]; U_ = np.abs(e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0]); return round(float(math.sqrt(A.sum() / max(U_.sum(), 1e-9))), 4)
def write(name, surfs):
    """surfs: list of dict(name, P, tri, uv, tuv, w, col=(n,4), y=rest height source, shapes={k: P}, nshapes=bool, N=normals fn)"""
    nodes = [{k: v for k, v in n.items() if k not in ("mesh", "skin")} for n in _j["nodes"]]; buf = bytearray(); views = []; accs = []; prims = []; keys = None
    def put(a, typ, target=None, ct=5126, norm=False, mm=False):
        while len(buf) % 4: buf.append(0)
        views.append({"buffer": 0, "byteOffset": len(buf), "byteLength": a.nbytes, **({"target": target} if target else {})}); buf.extend(a.tobytes()); d = {"bufferView": len(views) - 1, "componentType": ct, "count": len(a), "type": typ, **({"normalized": True} if norm else {})}
        if mm: d["min"] = a.min(0).tolist(); d["max"] = a.max(0).tolist()
        accs.append(d); return len(accs) - 1
    allk = [k for k in SH if any(k in s["shapes"] for s in surfs)]
    for s in surfs:
        tri, tuv = s["tri"], s["tuv"]; key = tri.astype(np.int64) * 1000003 + tuv; u, inv = np.unique(key.ravel(), return_inverse=True); vi = (u // 1000003).astype(int); ti = (u % 1000003).astype(int); I = inv.reshape(-1, 3); P = s["P"]; N = s["N"](P)
        w = s["w"][vi][:, JCOL]; top = np.argsort(-w, axis=1)[:, :4]; tw = np.take_along_axis(w, top, 1); tw = tw / np.maximum(tw.sum(1, keepdims=True), 1e-6)
        uv = s["uv"][ti].copy(); uv[:, 1] = 1 - uv[:, 1]; col = np.clip(s["col"][vi] * 255 + .5, 0, 255).astype(np.uint8); uv2 = np.c_[s.get("h", P[:, 1])[vi], s.get("x2", np.zeros(len(P)))[vi]]
        at = {"POSITION": put(P[vi].astype(np.float32), "VEC3", 34962, mm=True), "NORMAL": put(N[vi].astype(np.float32), "VEC3", 34962), "TEXCOORD_0": put(uv.astype(np.float32), "VEC2", 34962), "TEXCOORD_1": put(uv2.astype(np.float32), "VEC2", 34962), "COLOR_0": put(col, "VEC4", 34962, 5121, True),
              "JOINTS_0": put(top.astype(np.uint8), "VEC4", 34962, 5121), "WEIGHTS_0": put(tw.astype(np.float32), "VEC4", 34962)}
        tg = []
        for k in allk:
            Q = s["shapes"].get(k, P); t = {"POSITION": put((Q - P)[vi].astype(np.float32), "VEC3", mm=True)}
            if s.get("nshapes", True): t["NORMAL"] = put((s["N"](Q) - N)[vi].astype(np.float32), "VEC3")
            tg.append(t)
        prims.append({"attributes": at, "indices": put(I.astype(np.uint32).ravel(), "SCALAR", 34963, 5125), "material": len(prims), **({"targets": tg} if tg else {})})
    META["uvm"][name] = {s["name"]: uvm(s) for s in surfs}
    if name in PHOTO: META["photo"][name] = {s["name"]: [PHOTO[name], average(s, PHOTO[name])] for s in surfs}
    mesh = {"name": name, "primitives": prims, **({"extras": {"targetNames": allk}, "weights": [0.] * len(allk)} if allk else {})}
    ib = put(np.frombuffer(IBM, np.float32).reshape(-1, 16), "MAT4"); nodes.append({"name": name, "mesh": 0, "skin": 0}); root = [i for i, n in enumerate(_j["nodes"]) if i in _j["scenes"][0]["nodes"]][0]; nodes[root] = dict(nodes[root]); nodes[root]["children"] = [c for c in nodes[root].get("children", []) if "mesh" not in _j["nodes"][c]] + [len(nodes) - 1]
    nodes = [n if not (n.get("name") == "Peg") else {"name": "Peg"} for n in nodes]
    js = {"asset": {"version": "2.0", "generator": "build_characters.py"}, "scene": 0, "scenes": [{"nodes": [root]}], "nodes": nodes, "meshes": [mesh], "materials": [{"name": s["name"]} for s in surfs], "skins": [{**{k: v for k, v in _sk.items() if k != "inverseBindMatrices"}, "inverseBindMatrices": ib}], "accessors": accs, "bufferViews": views, "buffers": [{"byteLength": len(buf)}]}
    j = json.dumps(js, separators=(",", ":")).encode(); j += b" " * (-len(j) % 4); buf += b"\0" * (-len(buf) % 4); p = f"{OUT}/parts/{kind}_{name}.glb"
    open(p, "wb").write(struct.pack("<4sII", b"glTF", 2, 28 + len(j) + len(buf)) + struct.pack("<I4s", len(j), b"JSON") + j + struct.pack("<I4s", len(buf), b"BIN\0") + bytes(buf))
    print("PART", name, "tris", sum(len(s["tri"]) for s in surfs), "shapes", len(allk), round(os.path.getsize(p) / 1e6, 2), "MB")
def moved(P, make, keys, eps):
    """the shapes that move this part at all"""
    r = {}
    for k in keys:
        Q = make(SHV[k]); d = np.linalg.norm(Q - P, axis=1).max()
        if d > eps: r[k] = Q
    return r
ALL = list(SH); BUILDS = [k for k in SH if k[0] == "b"]
def bvh(P, tri): return BVHTree.FromPolygons([Vector(p) for p in P], [tuple(int(x) for x in t) for t in tri], epsilon=0.0)
_r = np.random.RandomState(3); _d = _r.normal(size=(40, 3)); DIRS = _d / np.linalg.norm(_d, axis=1, keepdims=True)
def shade(P, N, trees, far=.10, near=.0012):
    """how open each point is to the light, 0..1, from rays against everything worn"""
    o = np.ones(len(P))
    for i in range(len(P)):
        n = N[i]; h = t = 0.
        for d in DIRS:
            c = d @ n
            if c < 0: d = d - 2 * c * n; c = -c
            c += .05; t += c; best = far; a = Vector(P[i] + n * near)
            for b in trees:
                q = b.ray_cast(a, Vector(d), best)
                if q[0] is not None: best = min(best, q[3])
            h += c * (1 - best / far) if best < far else 0.
        o[i] = 1 - h / t
    return np.clip(o, 0, 1)
def edge_of(n, tri):
    """vertices on an open border"""
    e = np.sort(np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]]), 1); u, c = np.unique(e, axis=0, return_counts=True); m = np.zeros(n, bool); m[u[c == 1].ravel()] = True; return m
def worn(P):
    """where cloth rubs through and dirt collects: knees, seat, elbows, cuffs"""
    r = np.zeros(len(P))
    for s in ("Left", "Right"):
        k = J[s + "Leg"]; d = P - k - [0, 0, .05]; r = np.maximum(r, np.exp(-((d[:, 0] / .07) ** 2 + (d[:, 1] / .10) ** 2 + (np.minimum(d[:, 2], 0) / .05) ** 2)))
        e = J[s + "ForeArm"]; d = P - e; r = np.maximum(r, .8 * np.exp(-((d ** 2).sum(1) / .065 ** 2)) * (d[:, 2] < .01)); h = J[s + "Hand"]; r = np.maximum(r, .7 * np.exp(-(((P - h) ** 2).sum(1) / .07 ** 2)))
    return np.maximum(r, .8 * ss(.16, .02, P[:, 1]))
def cloth(folder): return mh.Cloth(D(*folder.split("/")))
def headgear_w(n): w = np.zeros((n, len(B.bones))); w[:, BI["Spine2"]] = 1; return w
def used(tri): m = np.zeros(int(tri.max()) + 1, bool); m[tri.ravel()] = True; return m
# ---------- finer cloth: MakeHuman's garments have 25 mm edges, which show as corners round a collar ----------
class Fine:
    """a garment with its long and its open edges split, twice, along the curve they stand for, and held clear of the skin. Same interface as mh.Cloth."""
    def __init__(s, c, keep=None, long=.020, rim=.007, gap=.0045, soft=0):
        s.c = c; s.gap = gap; s.soft = soft; P = c.fit(V); F = [q for i, q in enumerate(c.F) if keep is None or keep(i, q)]; tri, tuv = mh.tris(F); s.F0 = F; s.steps = []; s.T = c.T.copy(); s.n0 = len(c.V0); w = np.clip(c.weights(W), 0, None); s.w = w
        for lv in (0, 1):
            e = np.sort(np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]]), 1); u, inv, cnt = np.unique(e, axis=0, return_inverse=True, return_counts=True); inv = inv.ravel(); L = np.linalg.norm(P[u[:, 0]] - P[u[:, 1]], axis=1); open_ = cnt == 1; rimv = np.zeros(len(P), bool); rimv[u[open_].ravel()] = True
            far = np.where(((P[u[:, 0]] + P[u[:, 1]]) / 2)[:, 1] > J["LeftArm"][1] - .02, long, long * 1.9); cut = (L > far) & (lv == 0) | (L > rim) & open_ | (L > 2 * rim) & (rimv[u[:, 0]] | rimv[u[:, 1]]) & (lv == 0)
            nb1 = {}
            for a, b in u[open_]: nb1.setdefault(a, []).append(b); nb1.setdefault(b, []).append(a)
            ce = np.where(cut)[0]; new = {int(k): len(P) + i for i, k in enumerate(ce)}; four = []
            for k in ce:
                a, b = u[k]; q = None
                if open_[k] and len(nb1[a]) == 2 and len(nb1[b]) == 2:
                    p0 = [x for x in nb1[a] if x != b][0]; p1 = [x for x in nb1[b] if x != a][0]; t = P[b] - P[a]; f = lambda x: x / max(np.linalg.norm(x), 1e-9)
                    if f(P[a] - P[p0]) @ f(t) > .5 and f(P[p1] - P[b]) @ f(t) > .5: q = (p0, p1)
                four.append(q)
            st = (u[ce], open_[ce], four, tri.copy()); s.steps.append(st); P = s._step(P, st); s.w = np.vstack([s.w, (s.w[u[ce][:, 0]] + s.w[u[ce][:, 1]]) / 2])
            m = len(tri); uvn = {}; T = [s.T]; nt = len(s.T); o, ot = [], []
            def tm(a, b):
                nonlocal nt
                k = (min(a, b), max(a, b))
                if k not in uvn: uvn[k] = nt; T.append(((s.T[a] + s.T[b]) / 2)[None]); nt += 1
                return uvn[k]
            for i in range(m):
                v = tri[i]; t = tuv[i]; M = [new.get(int(inv[i + k * m])) for k in range(3)]; N_ = [tm(t[k], t[(k + 1) % 3]) if M[k] is not None else None for k in range(3)]; c_ = sum(x is not None for x in M)
                if c_ == 0: o.append(v); ot.append(t)
                elif c_ == 3: o += [(v[0], M[0], M[2]), (M[0], v[1], M[1]), (M[2], M[1], v[2]), (M[0], M[1], M[2])]; ot += [(t[0], N_[0], N_[2]), (N_[0], t[1], N_[1]), (N_[2], N_[1], t[2]), (N_[0], N_[1], N_[2])]
                elif c_ == 1: k = [x is not None for x in M].index(True); a, b, c2 = k, (k + 1) % 3, (k + 2) % 3; o += [(v[a], M[k], v[c2]), (M[k], v[b], v[c2])]; ot += [(t[a], N_[k], t[c2]), (N_[k], t[b], t[c2])]
                else: k = [x is None for x in M].index(True); a, b, c2 = k, (k + 1) % 3, (k + 2) % 3; o += [(v[a], v[b], M[b]), (v[a], M[b], M[c2]), (M[b], v[c2], M[c2])]; ot += [(t[a], t[b], N_[b]), (t[a], N_[b], N_[c2]), (N_[b], t[c2], N_[c2])]
            tri = np.array(o); tuv = np.array(ot); s.T = np.vstack(T)
        s.tri, s.tuv = tri, tuv; e = np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]]); s.e = np.unique(np.sort(e, 1), axis=0); s.rim = edge_of(len(P), tri)
        i, j = s.e.T; cn = np.bincount(np.r_[i, j], minlength=len(P))[:, None]; m = cn[:, 0] > 0      # neighbouring threads move together
        for _ in range(6 if soft else 3): a = np.zeros_like(s.w); np.add.at(a, i, s.w[j]); np.add.at(a, j, s.w[i]); s.w[m] = s.w[m] * .4 + a[m] / cn[m] * .6
    def _step(s, P, st):
        ab, op, four, tri = st; N = mh.normals(P, tri); a, b = ab[:, 0], ab[:, 1]; A, B_ = P[a], P[b]; Na, Nb = N[a], N[b]; m = (A + B_) / 2; ok = ((Na * Nb).sum(1) > .35)[:, None]
        m = m - np.where(ok, ((B_ - A) * Na).sum(1, keepdims=True) * Na + ((A - B_) * Nb).sum(1, keepdims=True) * Nb, 0) / 8
        for i, q in enumerate(four):
            if q: m[i] = 9 / 16 * (A[i] + B_[i]) - 1 / 16 * (P[q[0]] + P[q[1]])
        return np.vstack([P, m])
    def fit(s, X):
        P = s.c.fit(X)
        for st in s.steps: P = s._step(P, st)
        for _ in range(s.soft):      # plain jersey has no business with the creases of the mesh it was drawn as
            a = np.zeros_like(P); n = np.zeros(len(P)); i, j = s.e.T; np.add.at(a, i, P[j]); np.add.at(a, j, P[i]); np.add.at(n, i, 1); np.add.at(n, j, 1); m = (n > 0) & ~s.rim; P[m] = P[m] * .45 + a[m] / n[m][:, None] * .55
        if s.gap:      # out of the skin, pushed along the body's own smooth normals, and the push spread so that it leaves no crease
            t = bvh(X[:BODY], TRI); nb = mh.normals(X[:BODY], TRI); idx = np.unique(s.tri); i, j = s.e.T; cn = np.bincount(np.r_[i, j], minlength=len(P))[:, None].clip(1)
            for turn in range(3):
                D_ = np.zeros_like(P)
                for q in idx:
                    h = t.find_nearest(Vector(P[q]), .05)
                    if h[0] is None: continue
                    n = nb[TRI[h[2]]].mean(0); n /= np.linalg.norm(n); d = (P[q] - np.array(h[0])) @ n
                    if d < s.gap: D_[q] = n * (s.gap - d)
                if turn < 2:
                    for _ in range(4): a = np.zeros_like(P); np.add.at(a, i, D_[j]); np.add.at(a, j, D_[i]); a /= cn; k = np.linalg.norm(a, axis=1) > np.linalg.norm(D_, axis=1); D_[k] = a[k]
                P = P + D_
        return P
    def weights(s, W_): return s.w / np.maximum(s.w.sum(1, keepdims=True), 1e-6)
def loops(tri):
    """open borders as closed rings of vertices"""
    d = np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]]); s_ = {(a, b) for a, b in map(tuple, d)}; nx = {a: b for a, b in s_ if (b, a) not in s_}; out = []
    while nx:
        a = next(iter(nx)); r = [a]; b = nx.pop(a)
        while b != a and b in nx: r.append(b); b = nx.pop(b)
        if b == a and len(r) > 5: out.append(r)
    return out
def neckband(P, tri, ring, wide=.019, thick=.0021):
    """a ribbed band sewn round a neck hole: over the edge and a little way in. Rows of len(ring) points"""
    R_ = P[ring].copy(); n = len(ring); sm = lambda a, k: a if k == 0 else sm(a * .5 + (np.roll(a, 1, 0) + np.roll(a, -1, 0)) * .25, k - 1); un = lambda a: a / np.maximum(np.linalg.norm(a, axis=1, keepdims=True), 1e-9)
    R_ = sm(R_, 6); t = un(sm(np.roll(R_, -1, 0) - np.roll(R_, 1, 0), 4)); c = R_.mean(0); out_ = un(R_ - c); ax = un(np.cross(t, out_).mean(0)[None])[0]; ax = ax * (-1 if ax[1] > 0 else 1)      # ax: down the neck, out of the hole
    # the cloth's own direction away from the edge: found a little outside it, where it is not rolled
    tr = bvh(P, tri); d = un(out_ * .75 + ax * .65)
    for _ in range(2):
        q = R_ + d * .022
        for i in range(n):
            h = tr.find_nearest(Vector(q[i])); q[i] = np.array(h[0]) if h[0] is not None else q[i]
        d = q - R_; d = un(sm(un(d - (d * t).sum(1, keepdims=True) * t), 8))
    N = np.cross(d, t); N *= np.sign((N * (out_ * .5 - ax * .8)).sum()); N = un(sm(N, 3)); lift = np.zeros(n); rows = []
    for s_ in (.004, wide * .55, wide - .002, wide):      # lie on the cloth
        q = R_ + d * s_; r = np.zeros(n)
        for i in range(n):
            h = tr.ray_cast(Vector(q[i] + N[i] * .02), Vector(-N[i]), .04); r[i] = .02 - h[3] if h[0] is not None else 0
        rows.append(sm(np.maximum(r, sm(r[:, None], 3)[:, 0])[:, None], 2)[:, 0])
    out = [R_ + d * s_ + N * (o + (k if k is not None else rows[0]))[:, None] for s_, o, k in ((-.003, -.0055, None), (-.0054, -.0016, None), (-.0052, thick * .7, None), (-.0032, thick * 1.35, None), (.004, thick * 1.4, rows[0]), (wide * .55, thick * 1.3, rows[1]), (wide - .002, thick * 1.15, rows[2]), (wide, -.0004, rows[3]))]
    return np.vstack(out)
# ---------- what is worn below the neck ----------
bodyN = lambda P: np.vstack([mh.normals(P[:BODY], TRI), np.zeros((len(P) - BODY, 3))]); NB = bodyN(V); TREE = bvh(V[:BODY], TRI)
def grab(c, keep=None):
    if isinstance(c, Fine): return c.tri, c.tuv
    F_ = [q for i, q in enumerate(c.F) if keep is None or keep(i, q)]; return mh.tris(F_)
def rank(c): L = mh.islands(len(c.V0), [q[0] for q in c.F]); u, n = np.unique(L, return_counts=True); r = {k: i for i, k in enumerate(u[np.argsort(-n)])}; return np.array([r[l] for l in L])
HEM = META["hem"] = {}      # lowest and highest point of each garment, for tucking one under the other
def garment(name, c, pieces, others=(), mk=None, arms=True):
    """pieces: [(surface name, face filter)]"""
    mk = mk or c.fit; P = mk(V); w = c.weights(W); w = split(P, w) if arms else w; full = np.concatenate([grab(c, k)[0] for _, k in pieces]); own = bvh(P, full); shp = moved(P, mk, BUILDS, .0008); wear = worn(P); out = []
    for sn, k in pieces:
        tri, tuv = grab(c, k); N = mh.normals(P, tri); u = used(tri); o = np.ones(len(P)); i = np.where(np.pad(u, (0, len(P) - len(u))))[0]; o[i] = shade(P[i], N[i], [own, TREE, *others]); e = edge_of(len(P), tri).astype(float)
        out.append(dict(name=sn, P=P, tri=tri, uv=c.T, tuv=tuv, w=w, col=np.c_[o, wear, e, np.ones(len(P))], shapes=shp, N=lambda Q, t=tri: mh.normals(Q, t)))
    y = P[used(full).nonzero()[0]][:, 1]; HEM[name] = [round(float(y.min()), 4), round(float(y.max()), 4)]; write(name, out); return own, P, full
C5 = cloth("clothes/male_casualsuit05"); R5 = rank(C5); C1 = cloth("clothes/male_casualsuit01"); isl = lambda R, *k: (lambda i, q: R[q[0][0]] in k); legs1 = lambda i, q: .35 < np.mean([C1.T[t][0] for t in q[1]]) < .712
def pull(c, P, tri, dy, lo):      # a tucked shirt goes on down inside the waistband
    e = edge_of(len(P), tri) & (P[:, 1] < lo); Q = P.copy(); Q[e, 1] -= dy; return Q
JEANS, _, _ = garment("legs_jeans", C5, [("denim", isl(R5, 1))], arms=False)
garment("legs_work", C1, [("denim", legs1)], arms=False); CW = cloth("clothes/toigo_wool_pants"); garment("legs_wool", CW, [("wool", None)], arms=False)
S1T = grab(C1, lambda i, q: not legs1(i, q))[0]; WAIST = J["Hips"][1] + .10; C3 = cloth("clothes/male_casualsuit03")
def fine(c, keep=None, **k): return Fine(c, keep, **k)
C6 = cloth("clothes/male_casualsuit06"); CO = cloth("clothes/male_worksuit01"); RO = rank(CO); CP = cloth("clothes/namuhekam_male_polo_shirt"); CK = cloth("clothes/toigo_fisherman_sweater"); R3, R6 = rank(C3), rank(C6)
def tucked(f): return lambda P: pull(f, f.fit(P), f.tri, .035, WAIST)
FJ, FI, FS = fine(C5, isl(R5, 0, 3)), fine(C5, isl(R5, 2), gap=.0025), fine(C1, lambda i, q: not legs1(i, q)); FT, FO = fine(C6, isl(R6, 0), soft=5), fine(CO, isl(RO, 1), gap=.003, soft=4)
TOPS = {"jacket": [(FJ, "jacket", None), (FI, "inner", None)], "sweater": [(fine(CK), "knit", None)], "shirt": [(FS, "denim", tucked(FS))], "stripe": [(fine(C3, isl(R3, 0)), "cotton", None)], "tee": [(FT, "jersey", None)],
        "polo": [(fine(CP), "pique", None)], "overalls": [(fine(CO, isl(RO, 0), gap=.0065), "denim", None), (FO, "jersey", None), (fine(CO, lambda i, q: RO[q[0][0]] > 1, gap=0), "metal", None)]}
def neck_of(tri, P): r = [q for q in loops(tri) if abs(P[q][:, 0].mean()) < .02]; return max(r, key=lambda q: P[q][:, 1].mean())
def top(name, layers, others):
    """a top of one or more layers; round necks get their ribbed band"""
    out = []; Ps = [((mk or c.fit)(V), c.tri) for c, _, mk in layers]; o_ = np.cumsum([0] + [len(p) for p, _ in Ps]); full = np.concatenate([t + o for (_, t), o in zip(Ps, o_)]); ALLP = np.vstack([p for p, _ in Ps]); own = bvh(ALLP, full)
    for (c, sn, mk), (P, tri) in zip(layers, Ps):
        mk = mk or c.fit; N = mh.normals(P, tri); w = split(P, c.weights(W)); o = np.ones(len(P)); i = np.where(np.pad(used(tri), (0, len(P) - used(tri).size)))[0]; o[i] = np.maximum(shade(P[i], N[i], [own, TREE, *others]), .30); shp = moved(P, mk, BUILDS, .0008)
        out.append(dict(name=sn, P=P, tri=tri, uv=c.T, tuv=c.tuv, w=w, col=np.c_[o, worn(P), edge_of(len(P), tri).astype(float), np.ones(len(P))], shapes=shp, N=lambda Q, t=tri: mh.normals(Q, t)))
        if sn != "jersey": continue
        ring = neck_of(tri, P); n = len(ring); mb = lambda Q, r=ring, t=tri: neckband(Q, t, r); BP_ = mb(V if False else P); rows = len(BP_) // n; bt = []; bu = []; uv = []; arc = np.r_[0, np.cumsum(np.linalg.norm(np.roll(P[ring], -1, 0) - P[ring], axis=1))]; v = np.r_[0, np.cumsum(np.linalg.norm(np.diff(BP_.reshape(rows, n, 3), axis=0), axis=2).mean(1))]
        for r in range(rows):
            for j in range(n + 1): uv.append([arc[j], v[r]])
            for j in range(n if r < rows - 1 else 0): a, b, k = r * n + j, r * n + (j + 1) % n, r * (n + 1) + j; bt += [(a, b, b + n), (a, b + n, a + n)]; bu += [(k, k + 1, k + n + 2), (k, k + n + 2, k + n + 1)]
        bt = np.array(bt); bu = np.array(bu); BN_ = mh.normals(BP_, bt)
        if (BN_[4 * n:5 * n] * mh.normals(P, tri)[ring]).sum() < 0: bt, bu = bt[:, ::-1], bu[:, ::-1]; BN_ = -BN_
        out.append(dict(name="rib", P=BP_, tri=bt, uv=np.array(uv), tuv=bu, w=np.tile(w[ring], (rows, 1)), col=np.c_[np.maximum(shade(BP_, BN_, [own, TREE], .04), .35), np.zeros(len(BP_)), np.zeros(len(BP_)), np.ones(len(BP_))], shapes={k: mb(Q) for k, Q in shp.items()}, N=lambda Q, t=bt: mh.normals(Q, t)))
    y = ALLP[np.unique(full)][:, 1]; HEM[name] = [round(float(y.min()), 4), round(float(y.max()), 4)]; write(name, out); return own, out
# ---------- skin: head, what each top leaves bare, hands ----------
SH_BODY = {k: SHV[k] for k in BUILDS}; W_LOW = W[:, [BI[b] for b in B.bones if any(x in b for x in ("Hips", "Leg", "Foot", "Toe"))]].sum(1); W_HAND = W[:, [BI[b] for b in B.bones if "Hand" in b]].sum(1)
nb = [set() for _ in range(BODY)]
for q, _ in BF:
    for v in q: nb[v].update(q)
def under(tree, far, deep=.004):
    m = np.zeros(BODY, bool)
    for i in range(BODY):
        h = tree.ray_cast(Vector(V[i] - NB[i] * deep), Vector(NB[i]), far); m[i] = h[0] is not None
    return m
def close_under(srf):
    """skin with cloth right on it, away from that cloth's own edges"""
    P = np.vstack([q["P"] for q in srf]); o = np.cumsum([0] + [len(q["P"]) for q in srf]); t = np.concatenate([q["tri"] + k for q, k in zip(srf, o)]); tr = bvh(P, t); m = np.zeros(BODY, bool); from mathutils.kdtree import KDTree
    e = np.where(edge_of(len(P), t))[0]; kd = KDTree(len(e)); [kd.insert(Vector(P[i]), int(i)) for i in e]; kd.balance()
    for i in range(BODY): m[i] = tr.find_nearest(Vector(V[i]), .014)[0] is not None and kd.find(Vector(V[i]))[2] > .024
    return m
def shrink(m, n):
    for _ in range(n): m = np.array([m[i] and all(m[j] for j in nb[i]) for i in range(BODY)])
    return m
MIDZ = EYE["Left"][2] - .03
def resample2(P, n): d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; t = np.linspace(0, d[-1], n); return np.stack([np.interp(t, d, P[:, k]) for k in (0, 1)], 1)
isH = (FADE[TRI] > .001).any(1); O_SKIN = np.ones(B.n); O_SKIN[:BODY] = shade(V[:BODY], NB[:BODY], [TREE], .045)
for sd in (1, -1):      # the shallow fold from the wing of the nose past the corner of the mouth holds a little shade of its own
    q = V[:BODY][FADE[:BODY] > .9]; n = q[np.argmax(q[:, 2])]; m = V[B.idx("joint-mouth")].mean(0); f = np.array([[sd * .0175, n[1] - .004, 0], [sd * .0245, (n[1] + m[1]) / 2 - .001, 0], [sd * .0300, m[1] - .003, 0], [sd * .0315, m[1] - .012, 0]]); f = resample2(f[:, :2], 40); d = np.linalg.norm(V[:BODY, None, :2] - f[None], axis=2); j = d.argmin(1); k = np.exp(-(d.min(1) / .0032) ** 2) * np.interp(j, (0, 8, 30, 39), (.10, .26, .16, 0)) * (V[:BODY, 2] > MIDZ) * (FADE[:BODY] > .9); O_SKIN[:BODY] *= 1 - k
SK = lambda P, tuck: P if tuck is None else P - bodyN(V) * tuck[:, None]
GL = cloth("clothes/toigo_gloves_short"); GT, _ = grab(GL); hid = under(bvh(GL.fit(V), GT), .012) & (W_HAND[:BODY] > .5); isHand = shrink(hid, 1)[TRI].all(1)
def skin(name, mask, keys, tuck=None):
    mk = lambda P: P - (NB * tuck[:, None] if tuck is not None else 0); col = np.c_[O_SKIN, np.ones(B.n), FADE, np.ones(B.n)]
    write(name, [dict(name="skin", P=mk(V), tri=TRI[mask], uv=B.T, tuv=TUV[mask], w=WS, col=col, shapes={k: mk(SHV[k]) for k in keys if np.linalg.norm(SH[k][:BODY][np.unique(TRI[mask])], axis=1).max() > .0004}, N=bodyN)])
HID = {}
for t, layers in TOPS.items():
    own, srf = top("top_" + t, layers, [JEANS] if t != "overalls" else []); cv = under(own, .07) | under(own, .02, .016) | close_under(srf); gone = shrink(cv, 2) | (W_LOW[:BODY] > .35); tk = np.zeros(B.n); tk[:BODY] = np.where(cv, .003, 0); HID[t] = (own, srf)
    rim = 2
    while not (~isH & ~isHand & ~gone[TRI].all(1)).any(): rim += 1; gone = shrink(cv, rim) | (W_LOW[:BODY] > .35)      # a garment that hides all of it still gets a rim of skin inside the collar
    skin("body_" + t, ~isH & ~isHand & ~gone[TRI].all(1), BUILDS, tk)
skin("hands", isHand & ~isH, BUILDS)
gs = [(i, w) for i, w in enumerate(B.bones) if "Hand" in w or "ForeArm" in w]; gw = np.zeros_like(W); ix = [i for i, _ in gs]; gw[:, ix] = W[:, ix]; gw /= np.maximum(gw.sum(1, keepdims=True), 1e-6); _w = W; W = gw      # the glove was drawn with stray shoulder weights
garment("gloves", GL, [("leather", None)]); W = _w
skin("head", isH, ALL)
# ---------- the day pack: canvas body, lid, pocket, leather tabs, a blanket roll strapped onto the lid. Local frame: 0 = top of the back panel, -z = away from the back ----------
KP = 1. if male else .92; PW, PH = .30, .43; PR, PL = .056, .35
un = lambda a: a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-9)
class Bag:
    """collects pieces by the stuff they are made of"""
    def __init__(s): s.q = {}
    def add(s, sn, P, tri, uv, tuv, edge=None, rub=None):
        q = s.q.setdefault(sn, dict(P=[], tri=[], uv=[], tuv=[], e=[], r=[], n=0, m=0)); P = np.asarray(P, float); q["P"].append(P); q["tri"].append(np.asarray(tri) + q["n"]); q["uv"].append(np.asarray(uv, float)); q["tuv"].append(np.asarray(tuv) + q["m"]); q["e"].append(np.zeros(len(P)) if edge is None else edge); q["r"].append(np.zeros(len(P)) if rub is None else rub); q["n"] += len(P); q["m"] += len(uv)
    def done(s): return {k: {a: np.concatenate(q[a]) for a in ("P", "tri", "uv", "tuv", "e", "r")} for k, q in s.q.items()}
def grid(G, ring=False, flip=False):
    """a sheet of rows x columns; ring closes the columns. UVs in metres"""
    r, c = G.shape[:2]; H_ = np.concatenate([G, G[:, :1]], 1) if ring else G; du = np.r_[0, np.cumsum(np.linalg.norm(np.diff(H_, axis=1), axis=2).max(0))]; dv = np.r_[0, np.cumsum(np.linalg.norm(np.diff(G, axis=0), axis=2).max(1))]; k = H_.shape[1]; uv = np.array([[du[j], dv[i]] for i in range(r) for j in range(k)]); T, U_ = [], []
    for i in range(r - 1):
        for j in range(k - 1): a, b, d, e = i * c + j, i * c + (j + 1) % c, (i + 1) * c + (j + 1) % c, (i + 1) * c + j; x = i * k + j; T += [(a, b, d), (a, d, e)]; U_ += [(x, x + 1, x + k + 1), (x, x + k + 1, x + k)]
    T, U_ = np.array(T), np.array(U_); return (G.reshape(-1, 3), T[:, ::-1], uv, U_[:, ::-1]) if flip else (G.reshape(-1, 3), T, uv, U_)
def ribbon(P, B_, N_, w, t, rows=5, puff=0., lip=.0):
    """a flat strap along P with real thickness: width way B_, up N_; puff = padding, thinner at the stitched edge"""
    n = len(P); w = np.broadcast_to(w, n); t = np.broadcast_to(t, n); u = np.linspace(-1, 1, rows); prof = np.where(np.abs(u) > .99, 1 - puff * .72, np.where(np.abs(u) > .76, 1 - puff * .62, 1.)) if puff else np.ones(rows); up = [(x, p) for x, p in zip(u, prof)]; dn = [(x, 0.) for x in u[::-1]]; sec = up + dn
    G = np.stack([P + B_ * (x * w / 2)[:, None] + N_ * (y * t)[:, None] for x, y in sec], 1); e = np.tile([float(abs(x) > .8) for x, _ in sec], n); return G, e
def fold(t, lim, r):      # along flat, round the corner, then down
    a = lim - r; q = np.clip((t - a) / (r * math.pi / 2), 0, 1) * math.pi / 2; d = np.maximum(t - a - r * math.pi / 2, 0); return np.minimum(t, a) + r * np.sin(q), r * (1 - np.cos(q)) + d
def hull2(pts):
    """upper-outer hull of (z, y) points from the back edge (z max) over the top and down the front"""
    p = sorted(set((round(float(a), 5), round(float(b), 5)) for a, b in pts)); cr = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]); lo, up = [], []
    for q in p:
        while len(lo) > 1 and cr(lo[-2], lo[-1], q) <= 0: lo.pop()
        lo.append(q)
    for q in reversed(p):
        while len(up) > 1 and cr(up[-2], up[-1], q) <= 0: up.pop()
        up.append(q)
    return np.array(up), np.array(lo)
def resample(P, n): d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; t = np.linspace(0, d[-1], n); return np.stack([np.interp(t, d, P[:, k]) for k in range(P.shape[1])], 1)
def frame_ring(c, T_, B_, N_, L_, W_, r=.0016, bar=True):
    """a wire buckle: rounded rectangle lying in the plane of the strap"""
    a = np.arange(28) * 2 * math.pi / 28; f = lambda x: np.sign(x) * np.abs(x) ** .45; C_ = np.stack([f(np.cos(a)) * W_ / 2, f(np.sin(a)) * L_ / 2], 1); path = c + C_[:, :1] * B_ + C_[:, 1:] * T_; out = [wire(path, r, True)]
    if bar: out.append(wire(np.array([c - B_ * W_ / 2, c + B_ * W_ / 2]), r * .9)); out.append(wire(np.array([c + N_ * r, c + T_ * L_ * .25 + N_ * r * 1.8, c + T_ * L_ * .54 + N_ * r * 1.5]), r * .75))
    return out
def wire(path, r, closed=False, n=6):
    path = np.asarray(path, float); t = un(np.roll(path, -1, 0) - np.roll(path, 1, 0)) if closed else un(np.gradient(path, axis=0)); up = np.array([0., 1, 0]) if abs(t[0][1]) < .8 else np.array([1., 0, 0]); x = un(np.cross(t, up)); y = np.cross(t, x); a = np.arange(n) * 2 * math.pi / n
    G = path[:, None] + r * (np.cos(a)[None, :, None] * x[:, None] + np.sin(a)[None, :, None] * y[:, None]); return np.concatenate([G, G[:1]]) if closed else G
DN = []; DI = [None]
def count(n):      # the slack pack must have stitch for stitch the same mesh
    if DI[0] is None: DN.append(n); return n
    DI[0] += 1; return DN[DI[0] - 1]
def dashes(path, N_, off=.0007, pitch=.0052, ln=.0034, w=.0009):
    """stitches: a slim raised lozenge every few millimetres. path (n,3), N_ the way up at each point"""
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]; s_ = np.linspace(pitch, d[-1] - pitch, count(int(d[-1] / pitch) - 1)); at_ = lambda A, q: np.stack([np.interp(q, d, A[:, k]) for k in range(3)], 1); a, b = at_(path, s_ - ln / 2), at_(path, s_ + ln / 2); n = un(at_(N_, s_)); x = un(np.cross(b - a, n)) * w / 2; m = (a + b) / 2
    P = np.stack([a, m - x + n * off, b, m + x + n * off], 1).reshape(-1, 3); k = np.arange(len(s_))[:, None] * 4; T = np.concatenate([k + [0, 1, 2], k + [0, 2, 3]]); return P + np.repeat(n, 4, 0) * .0003, T, P[:, :2], T
_rs = np.random.RandomState(8); CREASE = [(_rs.uniform(-1, 1), _rs.uniform(-.95, -.12), _rs.uniform(-.7, .7) + (0 if i % 3 else 1.2), _rs.uniform(.05, .13), _rs.uniform(.5, 1.)) for i in range(26)]
def pack(full):
    """full 1 = stuffed, 0 = half empty: the front sinks in, the top sags and the roll comes down with it"""
    g = Bag(); D_ = .092 + .075 * full; top_ = -.022 * (1 - full); NS_, NV = 64, 40; a = np.arange(NS_) * 2 * math.pi / NS_; ex = lambda x, p: np.sign(x) * np.abs(x) ** p; r = .036
    v = np.r_[0, 0, np.linspace(0, 1, NV - 4), 1, 1]; ins = np.r_[.98, .5, np.zeros(NV - 4), .5, .98]; G = np.zeros((NV, NS_, 3))
    for i in range(NV):
        y = -PH + v[i] * (PH + top_); lo, hi = np.clip((y + PH) / r, 0, 1), np.clip((top_ - y) / r, 0, 1); c_ = r * (2 - math.sqrt(1 - (1 - lo) ** 2) - math.sqrt(1 - (1 - hi) ** 2)); bul = math.sin(math.pi * np.clip((y + PH) / PH, 0, 1)) ** .6
        w_ = (PW / 2 * (.93 + .07 * bul) - c_) * (1 - ins[i]); d_ = (D_ * (.90 + (.10 if full > .5 else .02) * bul + .12 * (1 - full) * ss(-.20, -.40, y)) - c_ * 1.2) * (1 - ins[i]); zc = -D_ * .5
        G[i] = np.stack([w_ * ex(np.cos(a), .36), np.full(NS_, y), zc + d_ / 2 * ex(np.sin(a), .42) - (D_ - d_) * 0], 1)
        if ins[i] == 0: G[i, :, 2] += -(G[i, :, 2].max() + .002) * np.clip(np.sin(a), 0, 1)      # the panel against the back is flat
    f = np.zeros(G.shape[:2])
    for x, y, an, l, h in CREASE:
        for sgn in (1,): q = np.stack([(G[..., 0] - x * PW / 2), G[..., 1] - y * PH], -1); u_ = q @ [math.cos(an), math.sin(an)]; w_ = q @ [-math.sin(an), math.cos(an)]; f += h * np.exp(-(u_ / l) ** 2) * (np.exp(-(w_ / .011) ** 2) - .6 * np.exp(-((w_ - .016) / .014) ** 2))
    Pn = mh.normals(G.reshape(-1, 3), grid(G, True)[1]).reshape(G.shape); Pn *= np.sign((Pn[NV // 2] * (G[NV // 2] - G[NV // 2].mean(0))).sum()); fr = np.clip(-np.sin(a) + .55, 0, 1)[None, :]; low = .55 + .45 * np.clip(-G[..., 1] / PH, 0, 1); G += Pn * (f * fr * low * (.0042 + .0050 * (1 - full)))[..., None]; bot = G[..., 1]
    fl = flipped(G, True); P, T, uv, tu = grid(G, True, fl); body = bvh(P, T); rb = np.clip(1 - np.abs(np.abs(P[:, 0]) - PW / 2 + .012) / .03, 0, 1) * (P[:, 2] < -.03); g.add("canvas", P, T, uv, tu, rub=rb * .8)
    L = list(range(8)); H_ = G[L] + Pn[L] * np.r_[np.full(len(L) - 1, .0016), .0002][:, None, None]; H_[:2] = G[L][:2] + [0, -.0016, 0]; g.add("hide", *grid(H_, True, fl), rub=np.full(len(L) * NS_, .55))
    k = np.arange(NS_); path = G[L[-1] - 0] + Pn[L[-1]] * .0004; path = path - [0, .006, 0]; g.add("thread", *dashes(np.vstack([path, path[:1]]), np.vstack([Pn[L[-1]], Pn[L[-1]][:1]]), off=.0024))
    for sx in (1, -1):      # piping up both front seams and over
        pts = []
        for y in np.linspace(-PH + .062, top_ - .012, 40):
            o = Vector((sx * PW * .62, y, -D_ * 1.25)); dr = Vector((-sx * .70, 0, .715)); h = body.ray_cast(o, dr); pts.append(np.array(h[0]))
        g.add("canvas", *grid(wire(np.array(pts), .0030), True, flipped(wire(np.array(pts), .0030), True)), rub=np.full(40 * 6, 1.))
    def hug(P, gap, src=body, c=None):
        """pull every point straight in until it lies on what is under it"""
        Q = P.reshape(-1, 3).copy(); N_ = np.zeros_like(Q)
        for i, p in enumerate(Q):
            ax = c if c is not None else np.array([np.clip(p[0], -.10, .10), min(p[1], -.075), -D_ * .5]); d = un(ax - p); h = src.ray_cast(Vector(p - d * .06), Vector(d)); N_[i] = -d
            if h[0] is not None: Q[i] = np.array(h[0]) - d * gap; N_[i] = np.array(h[1]) if np.array(h[1]) @ -d > 0 else -np.array(h[1])
        return Q.reshape(P.shape), N_.reshape(P.shape)
    # lid: a flap from the back seam over the top and down the front, its sides turned down a little
    nu, nb_ = 29, 34; hang_ = .150; U_ = np.linspace(-1, 1, nu); bb = np.linspace(0, D_ + hang_, nb_); S_ = np.zeros((nb_, nu, 3))
    for i, b in enumerate(bb):
        z, dz = fold(np.array([b]), D_, .035); k = ss(D_ - .030, D_ + .010, b); half = (PW / 2 + .040) * (1 - k) + (PW / 2 - .003) * k; rc = max(0, b - (D_ + hang_ - .035)); half -= .035 - math.sqrt(max(.035 ** 2 - rc ** 2, 0)) if rc > 0 else 0
        x, dx = fold(np.abs(U_) * half, PW / 2 + .001, .030); S_[i] = np.stack([np.sign(U_) * x, top_ - dx - dz[0] + 0 * x, -z[0] + 0 * x], 1)
    LQ, LN = hug(S_, .0042); 
    for _ in range(2): LQ[1:-1, 1:-1] = LQ[1:-1, 1:-1] * .5 + (LQ[2:, 1:-1] + LQ[:-2, 1:-1] + LQ[1:-1, 2:] + LQ[1:-1, :-2]) * .125
    LQ[-3:, :, 2] -= np.array([.001, .003, .005])[:, None] * (1 + .5 * np.sin(U_ * 5 + 1)); fl2 = flipped(LQ); lp = grid(LQ, False, fl2); LN = mh.normals(lp[0], lp[1]).reshape(LQ.shape); In = LQ - LN * .0032; ed = np.zeros((nb_, nu)); ed[-1] = 1; ed[:, 0] = ed[:, -1] = 1
    g.add("canvas", *lp, edge=ed.ravel(), rub=(np.clip(ed + .7 * ss(.6, 1, np.abs(U_))[None], 0, 1)).ravel()); g.add("canvas", *grid(In, False, not fl2)); per = [(i, 0) for i in range(nb_)] + [(nb_ - 1, j) for j in range(1, nu)] + [(i, nu - 1) for i in range(nb_ - 2, -1, -1)]; pe = np.array([(LQ[q] + In[q]) / 2 for q in per])
    ww = wire(pe, .0030); g.add("canvas", *grid(ww, True, flipped(ww, True)), rub=np.full(len(pe) * 6, .9)); inn = [(i, 1) for i in range(1, nb_ - 1)] + [(nb_ - 2, j) for j in range(2, nu - 1)] + [(i, nu - 2) for i in range(nb_ - 3, 0, -1)]; g.add("thread", *dashes(np.array([LQ[q] for q in inn]), np.array([LN[q] for q in inn])))
    lid = bvh(np.vstack([P, lp[0]]), np.vstack([T, lp[1] + len(P)]))
    # front pocket with its own small flap
    nu, nv_ = 25, 21; U_ = np.linspace(-1, 1, nu); V_ = np.linspace(0, 1, nv_); y0, y1 = -.405, -.232; X = np.zeros((nv_, nu, 3)); h_ = (.030 + .008 * full); se = lambda x: (1 - np.abs(x) ** 5) ** .5
    zf = lambda x, y, src=body: (lambda h: h[0][2] if h[0] is not None else -D_)(src.ray_cast(Vector((x, y, -.5)), Vector((0, 0, 1))))
    for i, v_ in enumerate(V_):
        for j, u_ in enumerate(U_): x = u_ * .098; y = y0 + (y1 - y0) * v_; b = h_ * se(u_) * (1 - abs(2 * v_ - 1) ** 5) ** .5 * (1 + .16 * math.sin(v_ * 9 + u_ * 4) * (1 - v_) - .22 * v_); X[i, j] = (x, y, zf(x, y) - b + .001)
    fl3 = flipped(X, ref=np.array([0, 0, 1.])); g.add("canvas", *grid(X, False, fl3), rub=.7 * np.clip(np.abs(U_)[None] * np.ones((nv_, 1)) ** 2 - .6, 0, 1).ravel()); pk = grid(X, False, fl3); lid = bvh(np.vstack([P, lp[0], pk[0]]), np.vstack([T, lp[1] + len(P), pk[1] + len(P) + len(lp[0])]))
    rim_ = np.array([X[i, 0] for i in range(nv_ - 1, -1, -1)] + [X[0, j] for j in range(1, nu)] + [X[i, -1] for i in range(1, nv_)]) - [0, 0, .0012]; ww = wire(rim_, .0024); g.add("canvas", *grid(ww, True, flipped(ww, True)), rub=np.full(len(rim_) * 6, 1.))
    PF = np.zeros((9, nu, 3)); 
    for i in range(9):
        for j, u_ in enumerate(U_): x = u_ * .102; y = y1 + .014 - .062 * i / 8 * (1 - .10 * abs(u_) ** 6); PF[i, j] = (x, y, min(zf(x * .97, y, lid), zf(x * .97, y - .012, lid) + .006) - .0030)
    fl4 = flipped(PF, ref=np.array([0, 0, 1.])); pfg = grid(PF, False, fl4); e4 = np.zeros((9, nu)); e4[-1] = e4[:, 0] = e4[:, -1] = 1; g.add("canvas", *pfg, edge=e4.ravel(), rub=e4.ravel()); pr = np.array([PF[i, 0] for i in range(9)] + [PF[-1, j] for j in range(1, nu)] + [PF[i, -1] for i in range(7, -1, -1)]); ww = wire(pr, .0022); g.add("canvas", *grid(ww, True, flipped(ww, True)), rub=np.full(len(pr) * 6, 1.))
    pn = np.tile([0, 0, -1.], (nu, 1)); g.add("thread", *dashes(PF[-2], pn, off=.0012)); lid = bvh(np.vstack([P, lp[0], pk[0], pfg[0]]), np.vstack([T, lp[1] + len(P), pk[1] + len(P) + len(lp[0]), pfg[1] + len(P) + len(lp[0]) + len(pk[0])]))
    # leather tabs: sewn to the lid, through a brass buckle, down to the body
    bx = np.array([1., 0, 0])
    for sx in (1, -1):
        x = sx * .072; ys = np.linspace(-.094, -.262, 30) + top_; pts = [(y, min(zf(x - .012, y, lid), zf(x + .012, y, lid), zf(x, y, lid)) - .0012) for y in ys]; _, lo = hull2(pts); lo = lo[::-1][:, ::-1]; q = resample(lo, 34); C_ = np.stack([np.full(34, x), q[:, 1], q[:, 0]], 1); t_ = un(np.gradient(C_, axis=0)); n_ = un(np.cross(t_, bx)); n_ *= np.sign(-n_[:, 2:].mean()); wd = np.full(34, .027); wd[-4:] = (.026, .023, .016, .005); wd[0] = .024
        G2, e = ribbon(C_, np.tile(bx, (34, 1)), n_, wd, .0030, 5, .35); g.add("hide", *grid(G2, True, flipped(G2, True)), rub=.35 + .5 * e)
        for o_ in (-1, 1): g.add("thread", *dashes(C_[1:-5] + bx * o_ * .0102 + n_[1:-5] * .0030, n_[1:-5]))
        m = 17; [g.add("brass", *grid(w3, True, flipped(w3, True)), rub=np.full(w3.shape[0] * w3.shape[1], .5)) for w3 in frame_ring(C_[m] + n_[m] * .0042, t_[m], bx, n_[m], .026, .037)]
        for m2 in (22,): K, e = ribbon(np.array([C_[m2] - t_[m2] * .004, C_[m2] + t_[m2] * .004]) + n_[m2] * .0028, np.tile(bx, (2, 1)), np.tile(n_[m2], (2, 1)), .031, .0026, 5, .3); g.add("hide", *grid(K, True, flipped(K, True)), rub=np.full(K.shape[0] * K.shape[1], .6))
        for y_ in (25, 27, 29): d_ = [C_[y_] + n_[y_] * .0032 + .0013 * (math.cos(q_) * bx + math.sin(q_) * t_[y_]) for q_ in np.arange(8) * math.pi / 4]; g.add("dark", np.array(d_ + [C_[y_] + n_[y_] * .0032]), [(i, (i + 1) % 8, 8) if sx else 0 for i in range(8)], np.zeros((9, 2)), [(i, (i + 1) % 8, 8) for i in range(8)])
    # the roll: a blanket wound up, its ends showing the turns, held by two webbing straps
    cz = -D_ * .50; ly = max([(lambda h: h[0][1] if h[0] is not None else -1)(lid.ray_cast(Vector((x, .4, cz)), Vector((0, -1, 0)))) for x in (-.09, 0, .09)]); cy = ly + PR * .70; na = 32; aa = np.arange(na) * 2 * math.pi / na; xs = np.linspace(-PL / 2, PL / 2, 25); RG = np.zeros((25, na, 3)); turn = .0042; r_ = PR * (1 - .02 * np.sin(3 * aa + 1)) - turn * (((aa - 2.2) / (2 * math.pi)) % 1)
    for i, x in enumerate(xs):
        pin = .0050 * sum(math.exp(-((x - q) / .020) ** 2) for q in (-.092, .092)); en = .006 * ss(PL / 2 - .012, PL / 2, abs(x)); rr = r_ * (1 + .012 * math.sin(x * 40 + 1)) - pin - en; y = rr * np.sin(aa); y = np.where(y < -PR * .66, -PR * .66 + (y + PR * .66) * .22, y); RG[i] = np.stack([np.full(na, x), cy + y - .006 * (abs(x) / (PL / 2)) ** 2, cz + rr * np.cos(aa)], 1)
    g.add("blanket", *grid(RG, True, flipped(RG, True)), rub=np.tile(np.exp(-((aa - 2.2) / .12) ** 2), 25))
    for e_, sx in ((0, -1), (24, 1)):
        nr = 16; E = np.zeros((nr, na, 3)); c0 = RG[e_].mean(0)
        for i in range(nr): k = 1 - i / (nr - 1) * .985; ph = (k * PR / .0100 - aa / (2 * math.pi)) % 1; E[i] = c0 + (RG[e_] - c0) * k; E[i, :, 0] += sx * (.0052 * np.sin(math.pi * ph) ** .6 - .0040 + .004 * (1 - k) * 0) * (0 if i == 0 else 1)
        g.add("blanket", *grid(E, True, flipped(E, ref=np.array([-sx, 0, 0.]))))
    rl = grid(RG, True)
    for x in (-.092, .092):
        ci = [(cz + (PR - .004) * math.cos(t), cy - .001 + (PR - .004) * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 60)]; pr = [(min(zf(x, y, lid), 0) - .0005, y) for y in np.linspace(top_ - .004, top_ - .075, 12)]; tp = [(z, (lambda h: h[0][1] if h[0] is not None else top_)(lid.ray_cast(Vector((x, .001 + top_ + .1, z)), Vector((0, -1, 0)))) + .0005) for z in np.linspace(-.012, -D_ + .01, 10)]
        up, _ = hull2(ci + pr + tp + [(.0, -.4)]); _, lo = hull2(ci + pr + tp + [(.0, -.4)]); hp = [tuple(q) for q in up if q[1] > top_ - .08]; hp += [tuple(q) for q in lo if q[1] > top_ - .08 and tuple(q) not in hp]; hp = np.array(hp); an = np.arctan2(hp[:, 1] - (top_ - .03), hp[:, 0] - cz); hp = hp[np.argsort(an)]; an = np.sort(an); st_ = np.argmax(np.diff(np.r_[an, an[0] + 2 * math.pi])) + 1; hp = np.roll(hp, -st_, 0); q = resample(hp, 60); C_ = np.stack([np.full(60, x), q[:, 1], q[:, 0]], 1); t_ = un(np.gradient(C_, axis=0))
        for _ in range(2): t_[1:-1] = un(t_[1:-1] * .5 + (t_[2:] + t_[:-2]) * .25)
        n_ = un(np.cross(t_, bx)); n_ *= np.sign((n_ * (C_ - [x, cy - .02, cz])).sum()); G2, e = ribbon(C_ + n_ * .0006, np.tile(bx, (60, 1)), n_, .025, .0017, 4); g.add("webbing", *grid(G2, True, flipped(G2, True)), rub=.4 * e); m = 52; [g.add("brass", *grid(w3, True, flipped(w3, True))) for w3 in frame_ring(C_[m] + n_[m] * .0028, t_[m], bx, n_[m], .020, .034, .0015)]
        tl = np.array([C_[m] + t_[m] * s_ + n_[m] * (.0032 + .006 * math.sin(s_ * 30)) for s_ in np.linspace(.004, .055, 10)]); G2, e = ribbon(tl, np.tile(bx, (10, 1)), np.tile(n_[m], (10, 1)), .024, .0016, 4); g.add("webbing", *grid(G2, True, flipped(G2, True)), rub=.5 * e)
    t = np.linspace(0, math.pi, 22); C_ = np.stack([.034 * np.cos(t), -.018 + .062 * np.sin(t) ** .8, .001 + .010 * np.sin(t)], 1); t_ = un(np.gradient(C_, axis=0)); n_ = un(np.cross(t_, [0, 0, 1.])); G2, e = ribbon(C_, np.tile([0, 0, 1.], (22, 1)), n_, .022, .0030, 4); g.add("webbing", *grid(G2, True, flipped(G2, True)), rub=.7 * e)
    for sx in (1, -1):      # the canvas ears the lower webbing is sewn to
        E = np.array([[[sx * (PW / 2 - .02), -PH + .115, -.030], [sx * (PW / 2 - .02), -PH + .035, -.030]], [[sx * (PW / 2 + .022), -PH + .090, -.004], [sx * (PW / 2 + .022), -PH + .060, -.004]]]); g.add("canvas", *grid(E)); g.add("canvas", *grid(E, False, True))
    return g.done()
def flipped(G, ring=False, ref=None):
    """does this sheet need turning over to face outward?"""
    P, T, _, _ = grid(G, ring); n = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]); c = P[T].mean(1)
    if ref is not None: return bool((n @ ref).sum() > 0)
    if ring: m = np.repeat(G.mean(1), 2 * G.shape[1], 0)[:len(c)]; return bool(((c - m) * n).sum() < 0)
    return bool(((c - np.array([0, -.10, -.08])) * n).sum() < 0)
PK1 = pack(1.); DI[0] = 0; PK0 = pack(0.);DI[0] = None; DN.clear(); allP = np.vstack([q["P"] for q in PK1.values()]); o_ = 0; allT = []
for q in PK1.values(): allT.append(q["tri"] + o_); o_ += len(q["P"])
PTREE = bvh(allP, np.concatenate(allT)); srf = []
for sn, q in PK1.items():
    N_ = mh.normals(q["P"], q["tri"]); o = shade(q["P"], N_, [PTREE], .06); srf.append(dict(name=sn, P=q["P"] * KP, tri=q["tri"], uv=q["uv"], tuv=q["tuv"], w=headgear_w(len(q["P"])), h=q["P"][:, 1] + 1.45, col=np.c_[np.maximum(o, .12), q["r"], q["e"], np.ones(len(o))], shapes={"slack": PK0[sn]["P"] * KP}, N=lambda Q, t=q["tri"]: mh.normals(Q, t)))
SH["slack"] = None; write("pack", srf); del SH["slack"]

# ---- what is tied to the outside: webbing round the folded ladder's rails and round the coil of rope, sewn to the pack's sides
def ties(what, full):
    """rig.gd hangs the ladder with the same lean: against the roll's straps at the top, the pocket at the bottom"""
    g = Bag(); up = np.array([0, 1., 0]); k = KP
    def band(path, y_, n=72, loop=False):
        C_ = resample(np.array(path, float), n); C_[1:-1] = (C_[:-2] + 2 * C_[1:-1] + C_[2:]) / 4; t_ = un(np.gradient(C_, axis=0)); w_ = up if not loop else np.array([0, 0, 1.]); n_ = un(np.cross(t_, w_)); mid = np.array(y_); n_ *= np.sign((n_ * (C_ - mid)).sum()); G2, e = ribbon(C_, np.tile(w_, (n, 1)), n_, .025, .0017, 4); g.add("webbing", *grid(G2, True, flipped(G2, True)), rub=.4 * e); return C_, t_, n_
    if what == "ladder":
        for y in (-.055, -.205):
            top, bot = ((.188, .217) if full else (.113, .138)); zl = -(top + (bot - top) * (.06 - y) / .345) * k; s = .146 * k; z0 = -.080 * k if full else -.055 * k
            half = [(s, y, z0), (.1985, y, zl + .010), (.1985, y, zl - .010), (.192, y, zl - .0160)]; C_, t_, n_ = band(half + [(-a, b, c) for a, b, c in half[::-1]], (0, y, z0), 90)
            m = 36; [g.add("brass", *grid(w3, True, flipped(w3, True))) for w3 in frame_ring(C_[m] + n_[m] * .0028, t_[m], up, n_[m], .020, .034, .0015)]
            tl = np.array([C_[m] + t_[m] * s_ + n_[m] * (.0032 + .004 * math.sin(s_ * 34)) for s_ in np.linspace(.002, .050, 10)]); G2, e = ribbon(tl, np.tile(up, (10, 1)), np.tile(n_[m], (10, 1)), .024, .0016, 4); g.add("webbing", *grid(G2, True, flipped(G2, True)), rub=.6 * e)
    else:
        s = .144 * k; z = -.060
        for a, b in ((-.018, -.112), (-.382, -.288)): band([(s, a, z), (.222 + .150 * (k - 1), a, z), (.236 + .150 * (k - 1), (a + b) / 2, z), (.222 + .150 * (k - 1), b, z), (s, b, z)], (.19, (a + b) / 2, z), 48, True)
    return g.done()
for what in ("ladder", "rope"):
    a_, b_ = ties(what, 1), ties(what, 0); srf = []
    for sn, q in a_.items(): srf.append(dict(name=sn, P=q["P"], tri=q["tri"], uv=q["uv"], tuv=q["tuv"], w=headgear_w(len(q["P"])), h=q["P"][:, 1] + 1.45, col=np.c_[np.ones(len(q["P"])), q["r"], q["e"], np.ones(len(q["P"]))], shapes={"slack": b_[sn]["P"]}, N=lambda Q, t=q["tri"]: mh.normals(Q, t)))
    SH["slack"] = None; write("ties_" + what, srf); del SH["slack"]
# ---------- how the pack sits on each top, and its shoulder straps laid on that very cloth ----------
ARM = [i for i, b in enumerate(B.bones) if any(x in b for x in ("Arm", "Hand"))]; HEADW = [BI["Head"]]; _aw = W[:, ARM].sum(1); _hw = W[:, HEADW].sum(1)
TT = TRI[(_aw[TRI].max(1) < .60) & (_hw[TRI].max(1) < .4) & (V[TRI][:, :, 1].mean(1) > J["Hips"][1] - .05)]; TBV = bvh(V[:BODY], TT); TN = mh.normals(V[:BODY], TT)
for _ in range(6):      # the body's normals, evened out, so a strap does not follow every muscle
    a_ = np.zeros_like(TN); [np.add.at(a_, TT[:, k], TN[TT[:, m]]) for k in range(3) for m in range(3)]; TN = un(a_)
SY = J["LeftArm"][1]; META["pack"] = {}
def seat(srf, name):
    """the back panel lies against shoulder blades and waist: the supporting line of the cloth's back"""
    P = np.vstack([q["P"] for q in srf]); o = np.cumsum([0] + [len(q["P"]) for q in srf]); T = np.concatenate([q["tri"] + k for q, k in zip(srf, o)]); w = np.vstack([q["w"] for q in srf]); body_ = w[:, ARM].sum(1) < .5; T = T[body_[T].all(1)]; top_y = SY + (.030 if male else .022); ys = np.linspace(top_y - .02, top_y - PH * KP + .03, 14)
    def line(P):
        t = bvh(P, T); zb = np.array([min((lambda h: h[0][2] if h[0] is not None else 9)(t.ray_cast(Vector((x, y, -.6)), Vector((0, 0, 1)))) for x in np.linspace(-.075, .075, 7) * KP) for y in ys]); m = zb < 8; best = None
        for a in np.radians(np.arange(-4, 13, .5)): off = (zb[m] - (ys[m] - top_y) * math.tan(-a)).min(); gap = (zb[m] - (ys[m] - top_y) * math.tan(-a) - off).mean(); best = min(best, (gap, a, off)) if best else (gap, a, off)
        return best
    g, a, z = line(P); r = {"at": [round(float(top_y), 4), round(float(z) + .004, 4)], "tilt": round(-float(a), 4)}
    for k in BUILDS: g2, a2, z2 = line(np.vstack([q["shapes"].get(k, q["P"]) for q in srf])); r[k] = round(float(z2 - z), 4)
    print("SEAT", name, r, "mean gap %.3f" % g); META["pack"][name] = r; return P, T, w, r
def straps(name, srf):
    P, T, w, st = seat(srf, name); own = bvh(P, T); g = {}; tl = st["tilt"]; R_ = np.array([[1, 0, 0], [0, math.cos(tl), -math.sin(tl)], [0, math.sin(tl), math.cos(tl)]]); O = np.array([0, *st["at"]]); toM = lambda p: O + R_ @ (np.asarray(p, float) * KP)
    def env(p):
        h = TBV.find_nearest(Vector(p)); b = np.array(h[0]); tr = TT[h[2]]; bc = np.linalg.lstsq(np.vstack([V[tr].T, np.ones(3)]), np.r_[b, 1], rcond=None)[0].clip(0, 1); n = un(bc @ TN[tr]); q = own.ray_cast(Vector(b + n * .09), Vector(-n), .11); return b, n, (.09 - q[3] if q[0] is not None else .004)
    k = KP; bag = Bag()
    for sg in (1, -1):
        way = np.array([toM([sg * .058, -.060, .002]), [sg * .074 * k, SY + .045, st["at"][1] + .030], [sg * .100 * k, SY + .085, J["LeftArm"][2] * .5], [sg * .108 * k, SY + .02, .11], [sg * .118 * k, SY - .10, .14], [sg * .140 * k, SY - .21, .10], [sg * .160 * k, SY - .29, .02], toM([sg * (PW / 2 + .012), -PH + .075, -.006])]); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(way, axis=0), axis=1))]; tx = lambda s_: np.interp(s_ * d[-1], d, way[:, 0]); n = 84; C = resample(way, n); keep = 1 - ss(.60, .72, np.linspace(0, 1, n))
        for it in range(170):
            C[1:-1] = C[1:-1] * .4 + (C[2:] + C[:-2]) * .3; C[:, 0] += .25 * keep * (tx(np.linspace(0, 1, n)) - C[:, 0])
            for i in range(2, n - 1):
                b, nn, h = env(C[i]); dd = (C[i] - b) @ nn
                if dd < h + .0012: C[i] += nn * (h + .0012 - dd)
            if it % 12 == 11 and it < 150: C = resample(C, n)
        s_ = np.linspace(0, 1, n); L = np.linalg.norm(np.diff(C, axis=0), axis=1).sum(); Nn = np.array([env(c)[1] for c in C]); t_ = un(np.gradient(C, axis=0))
        for _ in range(5): Nn[1:-1] = un(Nn[1:-1] + .5 * (Nn[2:] + Nn[:-2]))
        Nn = un(Nn - (Nn * t_).sum(1, keepdims=True) * t_); Bn = un(np.cross(t_, Nn)) * sg; e_ = .60; wd = (.065 * (1 - ss(e_ - .10, e_, s_)) + .025 * ss(e_ - .10, e_, s_)) * (.72 + .28 * ss(0, .10, s_)) * (1 if male else .92); th = .0118 * (1 - ss(e_ - .05, e_, s_)) + .0018 * ss(e_ - .05, e_, s_); nc = 9; u = np.linspace(-1, 1, nc); off = np.zeros((n, nc))
        for i in range(n):
            for j in range(nc):
                q = C[i] + Bn[i] * u[j] * wd[i] / 2; b, nn, h = env(q); s2 = b + nn * h; off[i, j] = np.clip((s2 - q) @ Nn[i], -.010, .014)
        for _ in range(3): m = np.maximum(off, np.maximum(np.roll(off, 1, 0), np.roll(off, -1, 0))); m[0], m[-1] = off[0], off[-1]; off = m * .5 + (np.pad(m, ((1, 1), (0, 0)), "edge")[2:] + np.pad(m, ((1, 1), (0, 0)), "edge")[:-2]) * .25; off[:, 1:-1] = off[:, 1:-1] * .5 + (off[:, 2:] + off[:, :-2]) * .25
        m = int(e_ * n); base = C[:, None] + Bn[:, None] * (u[None, :, None] * wd[:, None, None] / 2) + Nn[:, None] * (off[:, :, None] + .0008); pr = np.where(np.abs(u) > .99, .30, np.where(np.abs(u) > .74, .36, 1 - .10 * (u / .7) ** 2)); topf = base + Nn[:, None] * (pr[None, :, None] * th[:, None, None]); web = base + Nn[:, None] * .0018
        for a, z_, tp, sn in ((0, m + 1, topf, "canvas"), (m - 3, n, web + Nn[:, None] * .0006, "webbing")):
            G = np.concatenate([tp[a:z_], base[a:z_, ::-1]], 1); ed = np.tile(np.r_[np.abs(u) > .7, np.abs(u) > .7].astype(float), z_ - a); bag.add(sn, *grid(G, True, flipped(G, True)), edge=ed * (sn == "canvas"), rub=ed * .7)
        for side in (0, -1):      # a tape sewn round the padded edge
            k1 = 1 if side == 0 else -2; sd_ = Bn * (-1 if side == 0 else 1); G = np.stack([base[:m, side] + sd_[:m] * .0006, topf[:m, side] + sd_[:m] * .0008 + Nn[:m] * .0004, topf[:m, side] * .35 + topf[:m, k1] * .65 + Nn[:m] * .0011, topf[:m, k1] * .55 + topf[:m, 2 if side == 0 else -3] * .45 - Nn[:m] * .0004], 1); fl_ = bool((np.cross(G[1:, 2] - G[:-1, 2], G[1:, 1] - G[:-1, 2]) * Nn[1:m]).sum() < 0); gg = grid(G, False, fl_); q = np.cross(gg[0][gg[1][:, 1]] - gg[0][gg[1][:, 0]], gg[0][gg[1][:, 2]] - gg[0][gg[1][:, 0]]); fl_ = fl_ if (q * np.repeat(Nn[:m - 1], 6, 0)[:len(q)]).sum() > 0 else not fl_; bag.add("tape", *grid(G, False, fl_), rub=np.tile([.6, .9, .5, .2], m))
        if sg:
            for j in (1, nc - 2): bag.add("thread", *dashes(topf[2:m - 3, j] * .72 + topf[2:m - 3, j + (1 if j == 1 else -1)] * .28 - Nn[2:m - 3] * .0022, Nn[2:m - 3], off=.0010, w=.0010))
        c0 = C[m - 1] + Nn[m - 1] * (off[m - 1].mean() + .0045); [bag.add("brass", *grid(w3, True, flipped(w3, True))) for w3 in frame_ring(c0, t_[m - 1], Bn[m - 1], Nn[m - 1], .024, .036, .0018)]; K = np.stack([c0 + t_[m - 1] * a + Nn[m - 1] * .0012 + Bn[m - 1] * b for a in (-.004, .004) for b in (-.017, .017)]).reshape(2, 2, 3)
        tail = [c0 + t_[m - 1] * .006 + Nn[m - 1] * .003]      # the loose end hangs down from the buckle
        for i in range(14):
            p = tail[-1] + un(np.array([0, -1., 0]) * min(1, i / 5) + t_[m - 1] * max(0, 1 - i / 5)) * .0085; b, nn, h = env(p); dd = (p - b) @ nn; p = p + nn * max(0, h + .0050 - dd); tail.append(p)
        tail = np.array(tail); tt = un(np.gradient(tail, axis=0)); nt_ = np.array([env(p)[1] for p in tail]); nt_ = un(nt_ - (nt_ * tt).sum(1, keepdims=True) * tt); G2, e = ribbon(tail, un(np.cross(tt, nt_)) * sg, nt_, .024, .0016, 4); bag.add("webbing", *grid(G2, True, flipped(G2, True)), rub=.6 * e)
    Q = bag.done(); out = []; tid = np.arange(len(T)); allP_ = np.vstack([q["P"] for q in Q.values()]); o = np.cumsum([0] + [len(q["P"]) for q in Q.values()]); self_ = bvh(allP_, np.concatenate([q["tri"] + k_ for q, k_ in zip(Q.values(), o)])); shp = {k_: np.vstack([q["shapes"].get(k_, q["P"]) for q in srf]) for k_ in BUILDS}
    for sn, q in Q.items():      # every point rides on the cloth under it
        wq = np.zeros((len(q["P"]), w.shape[1])); dq = {k_: np.zeros_like(q["P"]) for k_ in BUILDS}
        for i, p in enumerate(q["P"]):
            h = own.find_nearest(Vector(p)); tr = T[h[2]]; bc = np.linalg.lstsq(np.vstack([P[tr].T, np.ones(3)]), np.r_[np.array(h[0]), 1], rcond=None)[0].clip(0, 1); bc /= bc.sum(); wq[i] = bc @ w[tr]
            for k_ in BUILDS: dq[k_][i] = bc @ (shp[k_][tr] - P[tr])
        N_ = mh.normals(q["P"], q["tri"]); oc = shade(q["P"], N_, [self_], .05); out.append(dict(name=sn, P=q["P"], tri=q["tri"], uv=q["uv"], tuv=q["tuv"], w=wq, h=np.full(len(wq), 1.3), col=np.c_[np.maximum(oc, .2), q["r"], q["e"], np.ones(len(oc))], shapes={k_: q["P"] + dq[k_] for k_ in BUILDS}, N=lambda X, t=q["tri"]: mh.normals(X, t)))
    write("straps_" + name, out)
for t in TOPS: straps(t, HID[t][1])
# ---------- eyes: a globe with a raised cornea, and the shade and wet edge the lids lay on it ----------
R0 = .0155; IRIS = .0059
def eyes(P):
    out = []
    for s in ("Left", "Right"):
        g = f"joint-{s[0].lower()}-eye"; c = P[B.idx(g)].mean(0) + [0, .0002, .0002]; h = B.idx(f"helper-{s[0].lower()}-eye"); k = np.ptp(P[h][:, 0]) / np.ptp(V[h][:, 0]); out.append((c, k))
    return out
NR, NS = 22, 40; th = np.r_[np.linspace(0, .42, 13), np.linspace(.42, 1.75, NR - 12)[1:]]
def globe(P):
    v = []
    for c, k in eyes(P):
        for i, t in enumerate(th):
            r = R0 * math.sin(t); bulge = .0011 * (1 - min(1, r / (IRIS * 1.08)) ** 2) ** 1.5 if t < 1 else 0
            for j in range(NS): a = 2 * math.pi * j / NS; d = np.array([math.sin(t) * math.cos(a), math.sin(t) * math.sin(a), math.cos(t)]); v.append(c + d * (R0 + bulge) * k)
    return np.array(v)
tri = []; uvs = []; ew = np.zeros((2 * NR * NS, len(B.bones)))
for e in range(2):
    o = e * NR * NS; ew[o:o + NR * NS, BI[("Left", "Right")[e] + "Eye"]] = 1
    for i in range(NR):
        for j in range(NS):
            a = 2 * math.pi * j / NS; q = R0 * math.sin(th[i]) if th[i] < 1.5 else R0 * th[i] / 1.5; uvs.append([.5 + .5 * math.cos(a) * q / .016, .5 + .5 * math.sin(a) * q / .016])      # 1 uv = 32 mm across the front of the eye
            if i < NR - 1: n = o + i * NS + j; m = o + i * NS + (j + 1) % NS; tri += [(n, n + NS, m + NS), (n, m + NS, m)]
tri = np.array(tri); GP = globe(V); lone = lambda n: np.c_[np.ones((n, 3)), np.ones(n)]
write("eyes", [dict(name="eye", P=GP, tri=tri, uv=np.array(uvs), tuv=tri, w=ew, col=lone(len(GP)), shapes=moved(GP, globe, [k for k in ALL if k[0] != "e"], .0002), N=lambda Q, t=tri: mh.normals(Q, t))])
# lid margin, left eye (hm08 vertex numbers), and its mirror
LID = [13352, 13353, 13358, 13357, 13356, 13355, 13354, 13377, 13376, 13375, 13379, 13366, 13374, 13373, 13372, 13370, 13368, 13367, 13378, 13362, 13361, 13360, 13365, 13363, 13364, 13369, 13371, 13359]
_m = B.V0[:BODY]; MIR = [int(np.argmin(((_m - _m[i] * [-1, 1, 1]) ** 2).sum(1))) for i in LID]; NL = len(LID); ROWS = 6
def wet(P):
    v = []
    for (c, k), ids in zip(eyes(P), (LID, MIR)):
        L = P[ids] - c; d = L / np.linalg.norm(L, axis=1, keepdims=True); mid = d.mean(0); mid /= np.linalg.norm(mid)
        up = np.clip((L[:, 1] - L[:, 1].mean()) / (np.ptp(L[:, 1]) * .5 + 1e-5), -1, 1)
        for r in range(ROWS):      # row 0 is tucked under the lid, the rest spread over the eye
            for j in range(NL):
                reach = (.0042 if up[j] > 0 else .0016) * (.5 + .5 * abs(up[j])); s = (-.0010, 0., .00035, .0008, reach * .55, reach)[r]; a = np.linalg.norm(d[j] - mid) * R0; q = d[j] + (mid - d[j]) * np.clip(s / max(a, 1e-5), -1, .85); q /= np.linalg.norm(q)
                rr = math.hypot(q[0], q[1]) * R0; b = .0011 * (1 - min(1, rr / (IRIS * 1.08)) ** 2) ** 1.5; v.append(c + q * (R0 + b + (.00040, .00045, .00030, .00012, .00010, .00008)[r]) * k)
    return np.array(v)
WP = wet(V); tri = []; col = np.zeros((len(WP), 4)); ww = np.zeros((len(WP), len(B.bones))); ww[:, BI["Head"]] = 1; uvw = np.zeros((len(WP), 2))
for e in range(2):
    ids = (LID, MIR)[e]; L = V[ids] - eyes(V)[e][0]; up = np.clip((L[:, 1] - L[:, 1].mean()) / (np.ptp(L[:, 1]) * .5), -1, 1); inner = ss(-.0072, -.0108, L[:, 0] * (1 if e == 0 else -1))
    for r in range(ROWS):
        for j in range(NL):
            n = e * ROWS * NL + r * NL + j; m = e * ROWS * NL + r * NL + (j + 1) % NL; u = .5 + .5 * up[j]; col[n] = [(.78, .60, .44, .29, .12, 0)[r] * (.45 + .55 * u), (.6, 1, 1, .15, 0, 0)[r] * (1 - .75 * u), inner[j] * (1, 1, .95, .8, .35, 0)[r], 1]; uvw[n] = [j / NL, r / ROWS]
            if r < ROWS - 1: t = [(n, m, m + NL), (n, m + NL, n + NL)]; tri += t if e == 0 else [x[::-1] for x in t]
tri = np.array(tri)
if (mh.normals(WP, tri)[NL * 3] @ [0, 0, 1]) < 0: tri = tri[:, ::-1]
write("wet", [dict(name="wet", P=WP, tri=tri, uv=uvw, tuv=tri, w=ww, col=col, shapes=moved(WP, wet, ALL, .0002), N=lambda Q, t=tri: mh.normals(Q, t))])
# ---------- lashes, brows, teeth ----------
def strip(name, c, sn, keys=ALL, eps=.0003, col=None, nshapes=False):
    P = c.fit(V); tri, tuv = grab(c); w = c.weights(W); write(name, [dict(name=sn, P=P, tri=tri, uv=c.T, tuv=tuv, w=w, col=lone(len(P)) if col is None else col, shapes=moved(P, c.fit, keys, eps), nshapes=nshapes, N=lambda Q, t=tri: mh.normals(Q, t))])
strip("lashes", cloth("eyelashes/eyelashes01"), "lash"); strip("lashes_long", cloth("eyelashes/eyelashes02"), "lash")
BROWS = ["eyebrow001", "eyebrow009", "eyebrow012", "eyebrow004", "eyebrow010", "eyebrow003"]
for i, b in enumerate(BROWS): strip(f"brow{i}", cloth("eyebrows/" + b), "brow")
CT = cloth("teeth/teeth_base"); strip("teeth", CT, "teeth", nshapes=True); strip("tongue", cloth("tongue/tongue01"), "tongue", nshapes=True)
# ---------- hair ----------
def scalp(P): return bvh(P[:BODY], TRI)
_b = V[:BODY][(np.abs(V[:BODY, 1] - EYE["Left"][1] - .045) < .012) & (FADE[:BODY] > .9)][:, 2]; MID = np.array([0, EYE["Left"][1] + .035, (_b.min() + _b.max()) / 2])
def brim(P): return (P[:, 1] - (EYE["Left"][1] + .030)) + (.115 - (P[:, 2] - MID[2])) * .17      # height above the line a hat's edge takes: brow in front, nape behind
def pressed(P):
    """under a hat: down to the skull above its edge, easing out again below it"""
    b = brim(P); d = np.minimum([TREE.find_nearest(Vector(p))[3] for p in P], .035); m = np.minimum(d, .0015 + .34 * d); c = np.array([MID[0], 0, MID[2] - .01]); a = (P - c) * [1, 0, 1]; a[:, 1] = np.maximum(P[:, 1] - MID[1], 0); a /= np.maximum(np.linalg.norm(a, axis=1, keepdims=True), 1e-6); Q = P - a * ((d - m) * ss(-.085, .005, b))[:, None]      # straight in toward the middle of the head: the way it goes must not jump about at the ears
    return Q
def clear(P):
    """0.5 on the line a fringe is cut to, so nobody has to look through their own hair; runs down past the cheeks to frame the face"""
    e = EYE["Left"]; line = e[1] + .026 - .030 * ss(.030, .058, np.abs(P[:, 0])) - .30 * ss(.054, .066, np.abs(P[:, 0])); return np.where(P[:, 2] > e[2] - .052, np.clip(.5 + (P[:, 1] - line) / .06, 0, 1), 1)
KEYH = [k for k in ALL if k[0] != "e"]
for h in ("short01", "short02", "short03", "short04", "afro01", "long01", "ponytail01", "braid01"):
    c = cloth("hair/" + h); P = c.fit(V); tri, tuv = grab(c); w = c.weights(W); d = np.array([TREE.find_nearest(Vector(p))[3] for p in P]); N = mh.normals(P, tri); own = bvh(P, tri); far = .16 if len(P) < 3000 else .10
    o = shade(P, np.where(((P - MID) * N).sum(1, keepdims=True) < 0, -N, N), [own, TREE], .03); b = brim(P); col = np.c_[o, np.clip(d / .03, 0, 1), np.clip(.5 + b / .2, 0, 1), clear(P)]
    # how far this hair lifts a strap or a hat off the skull, at the strap's own height
    band = (np.abs(b - .03) < .02) & (d < .04); META["hair_" + h] = round(float(np.percentile(d[band], 70)) if band.any() else 0, 4)
    sh = moved(P, c.fit, KEYH, .0012); SH["press"] = None; sh["press"] = pressed(P)
    write("hair_" + h, [dict(name="hair", P=P, tri=tri, uv=c.T, tuv=tuv, w=w, col=col, shapes=sh, nshapes=False, N=lambda Q, t=tri: mh.normals(Q, t))]); del SH["press"]
# ---------- hair combed here: locks grown from the scalp, fallen over the head from a parting, each with its own length ----------
import mathutils.kdtree
UN = lambda a: a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-9)
_hv = np.where(FADE[:BODY] > .5)[0]; _hk = mathutils.kdtree.KDTree(len(_hv)); [_hk.insert(Vector(V[i]), n) for n, i in enumerate(_hv)]; _hk.balance(); SMO = mh.normals(V[:BODY], TRI)
for _ in range(8):
    a_ = np.zeros_like(SMO); [np.add.at(a_, TRI[:, k], SMO[TRI[:, m]]) for k in range(3) for m in range(3)]; SMO = UN(a_)
def hairline(p):
    """is this point of the head inside a natural hairline: high over the brow, down before the ear, over it, and low at the nape"""
    a = abs(math.degrees(math.atan2(p[0], p[2] - MID[2]))); return p[1] > EYE["Left"][1] + np.interp(a, (0, 22, 42, 58, 74, 84, 96, 112, 135, 180), (.062, .064, .058, .036, .004, .008, .030, .012, -.030, -.050))
def follow(P):
    """how the skin round each point moves with every head shape, evened out so that a lock moves as one"""
    ix = np.zeros((len(P), 14), int); wt = np.zeros((len(P), 14))
    for i, p in enumerate(P):
        for j, (_, n, d) in enumerate(_hk.find_n(Vector(p), 14)): ix[i, j] = _hv[n]; wt[i, j] = 1 / (d + .008) ** 2
    wt /= wt.sum(1, keepdims=True); return {k: P + (SH[k][ix] * wt[..., None]).sum(1) for k in KEYH}
def roots(gap, seed):
    """evenly scattered points of the scalp, inside a real hairline"""
    r = np.random.RandomState(seed); T = TRI[(FADE[TRI].min(1) > .9)]; T = T[V[T][:, :, 1].mean(1) > EYE["Left"][1] - .075]; A = np.linalg.norm(np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]), axis=1); t = r.choice(len(T), 9000, p=A / A.sum()); b = r.dirichlet((1, 1, 1), 9000); P = (V[T[t]] * b[..., None]).sum(1); out = []
    for p in P:
        if not hairline(p): continue
        if all(((p - q) ** 2).sum() > gap * gap for q in out): out.append(p)
    return np.array(out)
def comb(p0, length, lift, part, back, curl, r, n=11, sway=0., face=True):
    """one lock's middle line: first along the skull, away from the parting, then hanging"""
    top = V[:BODY][FADE[:BODY] > .9][:, 1].max(); f = np.array([part, top - .02, MID[2] + .085]); c = np.array([part * .4, top, MID[2] - .035]); t = np.clip((p0 - f) @ (c - f) / ((c - f) @ (c - f)), 0, 1); away = p0 - (f + (c - f) * t); away[1] *= .3; away = UN(away) if abs(away[0]) > .014 or t >= 1 else UN(np.array([1. if away[0] > 0 else -1., 0, -.12])); st = length / 44; p = p0.copy(); d = UN(away + [0, .04, -back * max(0, (p0[2] - MID[2]) / .08)]); h = TREE.find_nearest(Vector(p)); nn = UN(SMO[TRI[h[2]]].mean(0)); d = UN(d - nn * (d @ nn) + np.array([0, -1., 0]) * max(0, .30 - nn[1]) * 1.2); d = UN(d - nn * (d @ nn) + nn * .10); L = [p.copy()]
    for i in range(44):
        s = (i + 1) / 44; h = TREE.find_nearest(Vector(p)); q = np.array(h[0]); nn = SMO[TRI[h[2]]].mean(0); nn /= np.linalg.norm(nn); o = lift * min(1, (s * length + .003) / .045); g = np.array([0, -1., 0]); g = g - nn * (g @ nn) if h[3] < .03 and nn[1] > -.25 else g; tgt = UN(g + away * np.array([.55, 0, .55]) * max(0, 1 - s * 2.2) + np.array([0, 0, -back * .8]) * (p[2] > MID[2] + .02) * (p[1] > EYE["Left"][1] - .02))
        if face and p[2] > MID[2] + .028 and abs(p[0]) < .069 and p[1] < top - .012: tgt = UN(g * .55 + UN(np.array([np.sign(away[0]), 0, -.55])) * 1.1)      # swept aside, off the face
        d = UN(d * .80 + tgt * .20 + r.normal(0, .010, 3) + np.array([sway, 0, 0]) * .02)
        if s > .72: d = UN(d + curl * (s - .72) * UN(np.array([MID[0] - p[0], 0, MID[2] - .01 - p[2]])))
        p = p + d * st; h = TREE.find_nearest(Vector(p)); q = np.array(h[0]); nn = SMO[TRI[h[2]]].mean(0); nn /= np.linalg.norm(nn); k = (p - q) @ nn
        if k < o: p = p + nn * (o - k)
        elif nn[1] > -.05 and k < .05 and s < .75: p = p - nn * (k - o) * .36; d = UN(d - nn * max(0, d @ nn))
        L.append(p.copy())
    L = np.array(L)
    for _ in range(3): L[1:-1] = L[1:-1] * .5 + (L[2:] + L[:-2]) * .25
    return resample(L, n)
class Cards:
    def __init__(s): s.P, s.T, s.U, s.N, s.n = [], [], [], [], 0
    def lay(s, C, w, col, r, tilt=.25, taper=.7, flat=False):
        n = len(C); t = UN(np.gradient(C, axis=0)); o = np.zeros_like(C)
        for i, c in enumerate(C): h = TREE.find_nearest(Vector(c)); a = UN(c - np.array([MID[0], min(c[1], MID[1] + .02), MID[2] - .01])); sn = SMO[TRI[h[2]]].mean(0); o[i] = UN(sn * (1 if h[3] < .03 else .3) + a)
        o = UN(o - (o * t).sum(1, keepdims=True) * t); b = UN(np.cross(t, o)); a = r.uniform(-tilt, tilt); b, o = b * math.cos(a) + o * math.sin(a), o * math.cos(a) - b * math.sin(a); v = np.linspace(0, 1, n); ww = w * (.42 + .58 * ss(0, .22, v)) * (1 - (1 - taper) * ss(.65, 1, v)); x = np.stack([C - b * ww[:, None] / 2, C + o * ww[:, None] * .07, C + b * ww[:, None] / 2], 1) if w > .013 and not flat else np.stack([C - b * ww[:, None] / 2, C + b * ww[:, None] / 2], 1); m = x.shape[1]; u0, u1 = (col + .02) / 8, (col + .98) / 8; u0, u1 = (u1, u0) if r.rand() < .5 else (u0, u1)
        s.P.append(x.reshape(-1, 3)); s.U.append(np.array([[u0 + (u1 - u0) * j / (m - 1), 1 - v[i]] for i in range(n) for j in range(m)])); s.N.append((o[:, None] + b[:, None] * (np.linspace(-.45, .45, m)[None, :, None])).reshape(-1, 3))
        for i in range(n - 1):
            for j in range(m - 1): q = s.n + i * m + j; s.T += [(q, q + 1, q + m + 1), (q, q + m + 1, q + m)]
        s.n += n * m
    def write(s, name, floor=.42, w=None, band=False):
        P = np.vstack(s.P); T = np.array(s.T); N = UN(np.vstack(s.N)); U_ = np.vstack(s.U); d = np.array([TREE.find_nearest(Vector(p))[3] for p in P]); own = bvh(P, T); o = np.maximum(shade(P, N, [own, TREE], .022), 0); b = brim(P); o = floor + (1 - floor) * o ** .7 
        if band: q = (np.abs(b - .03) < .02) & (d < .04); META[name] = round(float(np.percentile(d[q], 70)), 4)
        sh = follow(P); sh = {k: Q for k, Q in sh.items() if np.linalg.norm(Q - P, axis=1).max() > .0012}; SH["press"] = None; sh["press"] = pressed(P); write(name, [dict(name="hair", P=P, tri=T, uv=U_, tuv=T, w=headgear_h(len(P)) if w is None else w, col=np.c_[o, np.clip(d / .03, 0, 1), np.clip(.5 + b / .2, 0, 1), clear(P)], shapes=sh, nshapes=False, N=lambda Q, n=N: n)]); del SH["press"]
def headgear_h(n): w = np.zeros((n, len(B.bones))); w[:, BI["Head"]] = 1; return w
def bob(name, chin, part, back, curl, fringe, seed):
    """chin: how far below the eyes the ends hang. Three depths of locks, the under ones longest"""
    r = np.random.RandomState(seed); e = EYE["Left"]; low = e[1] - chin; C = Cards(); F = Cards()
    for gap, lift, wide, cols, short, fine_ in ((.0168, .0028, .030, (0, 1, 2, 3), 0., 0), (.0175, .0065, .028, (0, 1, 2, 3), .004, 0), (.0195, .0100, .023, (0, 1, 2, 3, 4), .009, 0), (.0290, .0105, .013, (4, 5), .012, 1), (.0290, .0125, .012, (6, 7), .010, 2)):
        R_ = roots(gap, r.randint(999))
        if fine_ == 0:      # a row of roots down either side of the parting
            top = V[:BODY][FADE[:BODY] > .9][:, 1].max(); row = []
            for t in np.linspace(-.06, 1.35, 17):
                for sg in (-1, 1): h = TREE.ray_cast(Vector((part * (1 - .6 * t) + sg * (.0008 + .0022 * r.rand()), top + .1, MID[2] + .085 - .120 * t)), Vector((0, -1, 0))); row.append(np.array(h[0]))
            row = [q for q in row if hairline(q)]; R_ = np.array(row + [p for p in R_ if min(((p - q) ** 2).sum() for q in row) > (gap * .6) ** 2])
        for p in R_:
            if fine_ and min(((p - q) ** 2).sum() for q in row) < .016 ** 2: continue      # nothing stands up beside the parting
            if fine_ == 0 and lift > .005 and p[1] < e[1] + .055: continue
            down = max(p[1] - low, .03); out = math.hypot(p[0], p[2] - MID[2]); ln = down + max(0, .075 - out) * .95 - short - abs(r.normal(0, .009 if lift > .005 else .005)) + (r.uniform(-.02, .006) if fine_ else 0); fr = fringe and p[2] > MID[2] + .048 and abs(p[0]) < .05; ln = max(ln, .045) if not fr else max(.030, p[1] - e[1] - .020 + .6 * max(0, .098 - (p[2] - MID[2])) + r.uniform(-.004, .004))
            L = comb(p, ln, (lift + .0025) * (.22 + .90 * float(ss(e[1] + .005, e[1] + .105, p[1]))) * (1 + .10 * r.normal()), part, back if not fr else -.1, curl * r.uniform(.6, 1.3), r, 10 if not fine_ else 8, r.normal() * (1 + fine_), not fr); (F if fine_ else C).lay(L, wide * r.uniform(.85, 1.15), cols[r.randint(len(cols))], r, .05 if fine_ == 0 and min(((p - q) ** 2).sum() for q in row) < 1e-6 else .16 + .14 * (fine_ > 0), .8, lift < .008)
    C.write("hair_" + name, band=True); F.write("fine_" + name, .55)
bob("bob02", .112, .020, .75, 1.1, False, 5); bob("bob01", .148, -.022, .45, .7, True, 9)
def wisps(h, count, seed):
    """loose strands lifted off the outline of a ready-made cut, along the way its own strands run"""
    r = np.random.RandomState(seed); c = cloth("hair/" + h); P = c.fit(V); tri, tuv = grab(c); a, b, q = (P[tri[:, k]] for k in range(3)); ua, ub, uq = (c.T[tuv[:, k]] for k in range(3)); d1, d2, w1, w2 = b - a, q - a, ub - ua, uq - ua; det = w1[:, 0] * w2[:, 1] - w2[:, 0] * w1[:, 1]; run = UN((d2 * w1[:, :1] - d1 * w2[:, :1]) * np.sign(det)[:, None]); run = -run; N = UN(np.cross(d1, d2)); area = np.linalg.norm(np.cross(d1, d2), axis=1); m = (a + b + q) / 3; N *= np.sign(((m - MID) * N).sum(1, keepdims=True)); own = bvh(P, tri); ok = (clear(m) > .9) & (area > 0); C = Cards(); n = 0
    for t in r.choice(len(tri), 3000, p=area * ok / (area * ok).sum()):
        if own.ray_cast(Vector(m[t] + N[t] * .002), Vector(N[t]), .05)[0] is not None: continue
        p = m[t] - N[t] * .001; d = run[t]; d = d if d[1] < .3 or h == "short04" else -d; ln = r.uniform(.030, .060) * (1 if h[:5] != "short" else .6); L = [p]
        for i in range(8): s = i / 8; d = UN(d + N[t] * (.16 * (1 - s) - .05) + np.array([0, -.10 * s, 0]) + r.normal(0, .05, 3)); L.append(L[-1] + d * ln / 8)
        C.lay(resample(np.array(L), 6), r.uniform(.007, .012), r.choice((6, 7)), r, 1.2, 1.); n += 1
        if n >= count: break
    kw = c.weights(W); ck = mathutils.kdtree.KDTree(len(P)); [ck.insert(Vector(p), i) for i, p in enumerate(P)]; ck.balance(); C.write("fine_" + h, .55, np.array([kw[ck.find(Vector(p))[1]] for p in np.vstack(C.P)]))
for i, (h, k) in enumerate((("short02", 70), ("short03", 60), ("short04", 70), ("long01", 80), ("ponytail01", 70), ("braid01", 70))): wisps(h, k, 20 + i)
# ---------- feet ----------
C_S1 = cloth("clothes/shoes01"); RS = rank(C_S1); C_S2 = cloth("clothes/shoes02"); R2 = rank(C_S2); SHAFT = RS > 1
def boot(P):
    """a work boot on the bones of the laced shoe: broader last, welt that stands out, and the sock turned into a padded leather shaft"""
    Q = C_S1.fit(P); T_ = mh.tris(C_S1.F)[0]; N = mh.normals(Q, T_)
    for s in (1, -1):
        m = (Q[:, 0] * s > 0) & ~SHAFT; c = (Q[m].min(0) + Q[m].max(0)) / 2; k = Q[m] - c; Q[m, 0] = c[0] + k[:, 0] * 1.07; Q[m, 2] = c[2] + .004 + k[:, 2] * 1.065; Q[m, 1] = np.where(Q[m, 1] > .03, Q[m, 1] + .006 * ss(.03, .06, Q[m, 1]), Q[m, 1])
        lo = m & (Q[:, 1] < .020); r = Q[lo] - [c[0], 0, c[2]]; r[:, 1] = 0; Q[lo] += r / np.maximum(np.linalg.norm(r, axis=1, keepdims=True), 1e-5) * .0025
    y = Q[:, 1]; off = .0055 + .0035 * ss(.185, .205, y) + .002 * ss(.09, .05, y); Q[SHAFT] += (N * off[:, None])[SHAFT]; return Q
garment("feet_boots", C_S1, [("leather", lambda i, q: not SHAFT[q[0][0]]), ("shaft", lambda i, q: SHAFT[q[0][0]])], mk=boot, arms=False)
garment("feet_shoes", C_S1, [("leather", lambda i, q: not SHAFT[q[0][0]]), ("sock", lambda i, q: SHAFT[q[0][0]])], arms=False)
def stood(c):
    """soles that were drawn hanging below the floor are pressed up to it"""
    y0 = c.fit(V)[:, 1].min(); return lambda P: (lambda Q: np.c_[Q[:, 0], Q[:, 1] - y0 * (1 - ss(0, .11, Q[:, 1])), Q[:, 2]])(c.fit(P))
garment("feet_trainers", C_S2, [("trainer", isl(R2, 0, 1)), ("sock", isl(R2, 2, 3))], mk=stood(C_S2), arms=False); C_A = cloth("clothes/toigo_ankle_boots_male"); garment("feet_ankle", C_A, [("ankle", None)], mk=stood(C_A), arms=False)
# ---------- hats: knitted, strapped or fitted round each skull ----------
NA = 56; AZ = np.arange(NA) * 2 * math.pi / NA; EL = np.linspace(-.75, math.pi / 2 - .02, 70)
def skull(P):
    """for every direction round the head: where the scalp is, and how high above the hat line"""
    e = P[B.idx("joint-l-eye")].mean(0); y0 = e[1] - .0002; c = MID + [0, e[1] - EYE["Left"][1], e[2] - EYE["Left"][2]]; t = scalp(P); pt = np.zeros((NA, len(EL), 3)); dr = np.zeros_like(pt)
    for i, a in enumerate(AZ):
        for j, l in enumerate(EL):
            d = np.array([math.sin(a) * math.cos(l), math.sin(l), math.cos(a) * math.cos(l)]); h = t.ray_cast(Vector(c), Vector(d)); dr[i, j] = d; pt[i, j] = np.array(h[0]) if h[0] is not None else c + d * .1
    r = np.linalg.norm(pt - c, axis=2); r = (np.roll(r, 1, 0) + np.roll(r, -1, 0) + 2 * r) / 4; r = np.maximum(r, (np.roll(r, 2, 0) + np.roll(r, -2, 0)) / 2); pt = c + dr * r[:, :, None]
    b = (pt[:, :, 1] - (y0 + .030)) + (.115 - (pt[:, :, 2] - c[2])) * .17; return pt, dr, b
def at(sk, i, b, off):
    pt, dr, bb = sk; o = np.argsort(bb[i]); f = lambda a: np.array([np.interp(b, bb[i][o], a[i][o][:, k]) for k in range(3)]); d = f(dr); return f(pt) + d / np.linalg.norm(d) * off
CUFF = [(.014, .0030), (.004, .0040), (-.002, .0070), (-.001, .0105), (.006, .0122), (.022, .0128), (.040, .0124), (.054, .0112), (.060, .0092), (.058, .0068), (.064, .0074)]
def beanie(P):
    sk = skull(P); v = []; ear = [.012 * math.exp(-((abs(math.sin(a)) - 1) / .12) ** 2) for a in AZ]
    for b, o in CUFF: v += [at(sk, i, b + ear[i] * max(0, 1 - max(b, 0) / .06), o + .0006 * math.sin(3 * AZ[i] + 1)) for i in range(NA)]
    for k in range(1, 11):
        u = k / 10
        for i in range(NA):
            bb = sk[2][i]; j0 = np.interp(.064 + ear[i] * 0, np.maximum.accumulate(bb), np.arange(len(EL))); j = j0 + (len(EL) - 1 - j0) * u; f = lambda a: (a[i][int(j)] * (1 - j % 1) + a[i][min(int(j) + 1, len(EL) - 1)] * (j % 1)); d = f(sk[1]); fold = .0016 * math.sin(4 * AZ[i] + 3 * u) * math.sin(math.pi * u) + .0012 * math.sin(7 * AZ[i] - 5 * u) * math.sin(math.pi * u)
            v.append(f(sk[0]) + d / np.linalg.norm(d) * (.0074 + .0135 * ss(0, .9, u) + fold) + np.array([0, 0, -.010]) * u * u)
    return np.array(v)
def ring_mesh(P, rows, closed=False):
    """triangles and metre UVs for rows of NA points, the seam at the back"""
    tri, tuv, uv = [], [], []; Q = P.reshape(rows, NA, 3); arc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=2).mean(1))]; C = .60
    for r in range(rows):
        for i in range(NA + 1): uv.append([i / NA * C, arc[r]])
    for r in range(rows if closed else rows - 1):
        for i in range(NA):
            j = (i + NA // 2) % NA; a, b, c, d = r * NA + j, r * NA + (j + 1) % NA, ((r + 1) % rows) * NA + (j + 1) % NA, ((r + 1) % rows) * NA + j; ua = r * (NA + 1) + i; ub = (r + 1) % rows * (NA + 1) + i
            tri += [(a, b, c), (a, c, d)]; tuv += [(ua, ua + 1, ub + 1), (ua, ub + 1, ub)]
    return np.array(tri), np.array(tuv), np.array(uv)
def outward(P, tri):
    c = P.mean(0); n = np.cross(P[tri[:, 1]] - P[tri[:, 0]], P[tri[:, 2]] - P[tri[:, 0]]); return ((P[tri].mean(1) - c) * n).sum(1).sum() > 0
def headgear(n): w = np.zeros((n, len(B.bones))); w[:, BI["Head"]] = 1; return w
KH = [k for k in KEYH if k in ("s_width", "s_length", "s_brow", "s_ears", "b_heavy", "b_slim") or k[0] == "f"]
BP = beanie(V); rows = len(CUFF) + 10; tri, tuv, uv = ring_mesh(BP, rows)
if not outward(BP, tri): tri, tuv = tri[:, ::-1], tuv[:, ::-1]
BN = mh.normals(BP, tri); bo = shade(BP, BN, [bvh(BP, tri), TREE], .03)
write("hat_beanie", [dict(name="knit", P=BP, tri=tri, uv=uv, tuv=tuv, w=headgear(len(BP)), col=np.c_[bo, np.zeros(len(BP)), np.zeros(len(BP)), np.ones(len(BP))], shapes=moved(BP, beanie, KH, .0006), N=lambda Q, t=tri: mh.normals(Q, t))])
strip("hat_cap", cloth("clothes/jujube_newsboy_cap"), "wool", KH, .0006, nshapes=True)
# headlamp: elastic round the skull and a small housing on the brow; "puff" pushes the elastic out over hair or a hat
HB = .034; SEC = [(-.0125, .0008), (-.0128, .0016), (-.0125, .0024), (0, .0027), (.0125, .0024), (.0128, .0016), (.0125, .0008)]
def strap(P, puff=0.): sk = skull(P); return np.array([at(sk, i, HB + b, o + puff) for b, o in SEC for i in range(NA)])
def lump(e, n=20, m=14):      # a box with soft corners
    v, t = [], []; f = lambda x: math.copysign(abs(x) ** e, x)
    for i in range(m + 1):
        for j in range(n): p = math.pi * i / m - math.pi / 2; q = 2 * math.pi * j / n; v.append([f(math.cos(p)) * f(math.cos(q)), f(math.sin(p)), f(math.cos(p)) * f(math.sin(q))])
    for i in range(m):
        for j in range(n): a, b, c, d = i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j; t += [(a, c, b), (a, d, c)]
    return np.array(v), np.array(t)
def lathe(pr, n=28): v = [[r * math.cos(2 * math.pi * j / n), r * math.sin(2 * math.pi * j / n), z] for r, z in pr for j in range(n)]; t = []; [t.extend([(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n), (i * n + j, (i + 1) * n + (j + 1) % n, (i + 1) * n + j)]) for i in range(len(pr) - 1) for j in range(n)]; return np.array(v), np.array(t)
SP = strap(V); st, su, suv = ring_mesh(SP, len(SEC), True)
if not outward(SP, st): st, su = st[:, ::-1], su[:, ::-1]
bx, bt = lump(.32); body_ = bx * [.030, .019, .0125] + [0, 0, .0145]; pl, pt_ = lump(.25); plate = pl * [.024, .015, .0028] + [0, 0, .0012]; rim, rt = lathe([(.0165, .024), (.0168, .0300), (.0158, .0312), (.0142, .0306), (.0138, .0280)]); lens, lt = lathe([(.0139, .0282), (.0125, .0290), (.0002, .0292)]); knob, kt = lump(.5); knob = knob * [.004, .0035, .006] + [.0180, .0185, .014]
hv = np.vstack([body_, plate, rim, knob]); o1, o2, o3 = len(body_), len(body_) + len(plate), len(body_) + len(plate) + len(rim); ht = np.vstack([bt, pt_ + o1, rt[:, ::-1] + o2, kt + o3])
def fix(v, t): n = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]); c = v.mean(0); return t if ((v[t].mean(1) - c) * n).sum() > 0 else t[:, ::-1]
ht = np.vstack([fix(body_, bt), fix(plate, pt_) + o1, rt + o2, fix(knob, kt) + o3]); lt = lt if np.cross(lens[lt[-2][1]] - lens[lt[-2][0]], lens[lt[-2][2]] - lens[lt[-2][0]])[2] > 0 else lt[:, ::-1]
if np.cross(rim[rt[0][1]] - rim[rt[0][0]], rim[rt[0][2]] - rim[rt[0][0]]) @ rim[rt[0][0]] < 0: ht[len(bt) + len(pt_):len(bt) + len(pt_) + len(rt)] = rt[:, ::-1] + o2
def front(P, puff=0.):
    s = strap(P, puff).reshape(len(SEC), NA, 3); a, b, m = s[2, 0], s[4, 0], s[3, 0]; y = (b - a) / np.linalg.norm(b - a); z = np.cross([1, 0, 0], y); return m, np.array([[1, 0, 0], y, z])
def place(v): return lambda P, puff=0.: (lambda f: f[0] + v @ f[1])(front(P, puff))
def gear_surf(sn, mk, tri, uv, tuv):
    P = mk(V); N = mh.normals(P, tri); o = shade(P, N, [bvh(P, tri)], .02); return dict(name=sn, P=P, tri=tri, uv=uv, tuv=tuv, w=headgear(len(P)), col=np.c_[o, np.zeros(len(P)), np.zeros(len(P)), np.ones(len(P))], shapes={**moved(P, mk, KH, .0003), "puff": mk(V, .010)}, N=lambda Q, t=tri: mh.normals(Q, t))
SH["puff"] = None; flat = lambda v: v[:, [0, 1]] * 1.0
write("lamp", [gear_surf("strap", strap, st, suv, su), gear_surf("plastic", place(hv), ht, flat(hv), ht), gear_surf("lens", place(lens), lt, lens[:, :2] / .0278 + .5, lt)]); del SH["puff"]
# ---------- facts for the game ----------
def r4(a): return [round(float(x), 4) for x in np.ravel(a)]
hb = V[:BODY][FADE[:BODY] > .9]; META.update(eyes=[r4(EYE["Left"]), r4(EYE["Right"])], shapes=ALL, crown=round(float(hb[:, 1].max()), 4), neck=r4(J["Neck"]), head=r4(J["Head"]), old_head=r4(OLDHEAD), height=round(float(V[:BODY, 1].max()), 4), mid=r4(MID))
META["eye_shift"] = {k: r4([SH[k][B.idx("joint-l-eye")].mean(0), SH[k][B.idx("joint-r-eye")].mean(0)]) for k in ALL if k[0] != "e"}; META["crown_shift"] = {k: round(float((SHV[k][:BODY][FADE[:BODY] > .9][:, 1].max()) - META["crown"]), 4) for k in ALL if k[0] != "e"}
w0 = lambda P: float(np.ptp(P[:BODY][(FADE[:BODY] > .9) & (np.abs(V[:BODY][:, 1] - EYE["Left"][1] - .05) < .015)][:, 0])); META["wide"] = {k: round(w0(SHV[k]) / w0(V) - 1, 4) for k in ALL if k[0] != "e"}
nose = lambda P: P[:BODY][FADE[:BODY] > .9][:, 2].max(); META["nose"] = {k: round(float(nose(SHV[k]) - nose(V)), 4) for k in ALL if k[0] != "e"}
# how far each face must close to shut its eyes: lids meet, but do not cross
def shut(d, e, up, lo): f = lambda t: float(np.mean([(V + d + SH[e] * t)[a][1] - (V + d + SH[e] * t)[b][1] for a, b in zip(up, lo)])); g0, g1 = f(0), f(1); return round(min(1.35, max(.6, (g0 - .0004) / max(g0 - g1, 1e-5))), 3)
UPL, LOL = [13353, 13352, 13359, 13371], [13372, 13370, 13368, 13367]; MU = [MIR[LID.index(i)] for i in UPL]; ML = [MIR[LID.index(i)] for i in LOL]
META["blink"] = [[shut(SH[f"f{i}"], "e_blinkL", UPL, LOL), shut(SH[f"f{i}"], "e_blinkR", MU, ML)] for i in range(8)]
d_ = lambda a, b: round(float(np.linalg.norm(J[a] - J[b])), 4); META["bones"] = {"upper_arm": d_("LeftArm", "LeftForeArm"), "forearm": d_("LeftForeArm", "LeftHand"), "hips": d_("LeftUpLeg", "RightUpLeg")}
json.dump(META, open(f"{OUT}/{kind}.json", "w"), separators=(",", ":")); print("META", json.dumps(META)[:900])
