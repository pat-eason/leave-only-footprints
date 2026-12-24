"""Builds the two explorer bodies (MPFB, CC0 output) with outfits + retargeted animation (Quaternius UAL, CC0).
blender -b --python tools/blender/build_characters.py -- <male|female> <ual.gltf> <mh_data_dir> <out.glb>
"""
import bpy, sys, os, math, importlib
from mathutils import Vector, Quaternion, Matrix
kind, UAL, DATA, OUT = sys.argv[sys.argv.index("--")+1:]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.preferences.addon_enable(module="bl_ext.blender_org.mpfb")
pre="bl_ext.blender_org.mpfb.services."
HS=importlib.import_module(pre+"humanservice").HumanService
TS=importlib.import_module(pre+"targetservice").TargetService
macro=TS.get_default_macro_info_dict()
macro.update(gender=1.0 if kind=="male" else 0.0, age=0.5, muscle=0.6, weight=0.48, proportions=0.6, height=0.55, cupsize=0.4)
macro["race"]={"asian":0.2,"caucasian":0.6,"african":0.2}
D=lambda *p: os.path.join(DATA,*p)
def mh(folder):
    base=D(*folder.split("/")); return [os.path.join(base,f) for f in os.listdir(base) if f.endswith(".mhclo")][0]
base=HS.create_human(macro_detail_dict=macro,feet_on_ground=True)
rig=HS.add_builtin_rig(base,"mixamo"); rig.name="Rig"
skin=D("skins",f"young_caucasian_{kind}",f"young_caucasian_{kind}.mhmat")
if not os.path.exists(skin):
    d=D("skins",f"young_caucasian_{kind}"); skin=os.path.join(d,[f for f in os.listdir(d) if f.endswith("mhmat")][0])
HS.set_character_skin(skin,base,skin_type="MAKESKIN")
parts={}
def add(name,folder,atype="Clothes",hide=False):
    o=HS.add_mhclo_asset(mh(folder),base,asset_type=atype,subdiv_levels=0); parts[name]=o; return o
def del_groups(): return {m.name:m for m in base.modifiers if m.type=='MASK'}
def realize(src,name,mods):
    """copy of src with only given mask modifiers applied (shape keys baked)"""
    for m in src.modifiers:
        if m.type=='MASK': m.show_viewport=m.name in mods
        elif m.type in('ARMATURE','SUBSURF'): m.show_viewport=False
    bpy.context.view_layer.update()
    me=bpy.data.meshes.new_from_object(src.evaluated_get(bpy.context.evaluated_depsgraph_get()),preserve_all_data_layers=True,depsgraph=bpy.context.evaluated_depsgraph_get())
    o=bpy.data.objects.new(name,me); bpy.context.collection.objects.link(o); o.matrix_world=src.matrix_world
    if not o.vertex_groups:
        for g in src.vertex_groups: o.vertex_groups.new(name=g.name)
    a=o.modifiers.new("Armature","ARMATURE"); a.object=rig; o.parent=rig
    return o
base_masks=set(del_groups()); final=[]
OUT_DEF={"jacket":["clothes/male_casualsuit05"],"sweater":["clothes/toigo_fisherman_sweater","clothes/cortu_cargo_pants"],"workshirt":["clothes/male_casualsuit01"]}
# shoes first (common to every outfit)
sh=add("boots","clothes/shoes03"); shoe_masks=set(del_groups())-base_masks
for on,fl in OUT_DEF.items():
    before=set(del_groups())
    objs=[add(on+str(i),f) for i,f in enumerate(fl)]
    new=set(del_groups())-before
    final.append(realize(base,"Body_"+on,base_masks|shoe_masks|new))
    for i,o in enumerate(objs): final.append(realize(o,f"Outfit_{on}_{i}",[]))
final.append(realize(sh,"Boots",[]))
final.append(realize(add("gl","clothes/toigo_gloves_short"),"Gloves",[]))
for g in list(final[-1].vertex_groups):   # source asset has stray shoulder weights on the right glove
    if not any(k in g.name for k in("Hand","ForeArm")): final[-1].vertex_groups.remove(g)
bpy.context.view_layer.objects.active=final[-1]
bpy.ops.object.select_all(action='DESELECT'); final[-1].select_set(True); bpy.ops.object.vertex_group_normalize_all(lock_active=False)
hairs=["short02","short04","afro01"] if kind=="male" else ["ponytail01","bob01","braid01"]
for i,h in enumerate(hairs): final.append(realize(add("h"+h,"hair/"+h,"Hair"),f"Hair_{i}",[]))
eyes=[f for f in os.listdir(D("eyes")) if os.path.isdir(D("eyes",f))]
final.append(realize(add("eyes","eyes/"+("low-poly" if "low-poly" in eyes else eyes[0]),"Eyes"),"Eyes",[]))
eb=sorted(f for f in os.listdir(D("eyebrows")) if os.path.isdir(D("eyebrows",f)))
final.append(realize(add("brows","eyebrows/"+eb[0],"Eyebrows"),"Brows",[]))
el=sorted(f for f in os.listdir(D("eyelashes")) if os.path.isdir(D("eyelashes",f)))
final.append(realize(add("lashes","eyelashes/"+el[0],"Eyelashes"),"Lashes",[]))
keep=set(final)|{rig}
for o in list(bpy.data.objects):
    if o not in keep: bpy.data.objects.remove(o,do_unlink=True)
# split each Body_* into head / rest so first person can hide the head
for o in [o for o in final if o.name.startswith("Body_")]:
    gi={g.index for g in o.vertex_groups if g.name in("mixamorig:Head","mixamorig:Neck")}
    w=[sum(g.weight for g in v.groups if g.group in gi) for v in o.data.vertices]
    bpy.ops.object.select_all(action='DESELECT'); bpy.context.view_layer.objects.active=o; o.select_set(True)
    for p in o.data.polygons: p.select=sum(w[i] for i in p.vertices)/len(p.vertices)>0.6
    for v in o.data.vertices: v.select=False
    for e in o.data.edges: e.select=False
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_mode(type='FACE'); bpy.ops.mesh.separate(type='SELECTED'); bpy.ops.object.mode_set(mode='OBJECT')
    for n in bpy.context.selected_objects:
        if n!=o: n.name=o.name.replace("Body_","Head_"); final.append(n)
# rig may carry object scale: apply
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.transform_apply(location=False,rotation=True,scale=True)
for b in rig.data.bones: b.name=b.name.replace("mixamorig:","")
for o in final:
    for g in o.vertex_groups: g.name=g.name.replace("mixamorig:","")
    print("PART",o.name,len(o.data.polygons),o.data.materials[:] )
# ---------- retarget ----------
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
H0=tpos["Head"].z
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
# cap texture size
for im in bpy.data.images:
    if im.size[0]>2048: im.scale(2048,2048)
os.makedirs(os.path.dirname(OUT),exist_ok=True)
bpy.ops.export_scene.gltf(filepath=OUT,export_format='GLB',export_animations=True,export_animation_mode='NLA_TRACKS',export_force_sampling=True,export_morph=False,export_image_format='WEBP',export_yup=True,export_def_bones=False)
print("WROTE",OUT,os.path.getsize(OUT)/1e6,"MB")
