"""Ashby family portraits from MPFB (CC0). blender -b --factory-startup --python make_portraits.py -- data out who"""
import bpy,sys,os,importlib,math
from mathutils import Vector
DATA,OUT,who=sys.argv[sys.argv.index("--")+1:]
C={"edmund":("male",.78,"clothes/male_elegantsuit01","short04",.62,"middleage"),"cora":("female",.62,"clothes/female_elegantsuit01","ponytail01",.45,"middleage"),"thomas":("male",.42,"clothes/male_elegantsuit01","short02",.4,"young"),"ruth_young":("female",.36,"clothes/female_elegantsuit01","braid01",.4,"young"),"ruth_old":("female",.97,"clothes/toigo_fisherman_sweater","ponytail01",.42,"old")}[who]
bpy.ops.preferences.addon_enable(module="bl_ext.blender_org.mpfb"); pre="bl_ext.blender_org.mpfb.services."
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete()
HS=importlib.import_module(pre+"humanservice").HumanService; TS=importlib.import_module(pre+"targetservice").TargetService
g,age,suit,hair,wt,sk=C; m=TS.get_default_macro_info_dict(); m.update(gender=1. if g=="male" else 0.,age=age,weight=wt,muscle=.45,proportions=.45); m["race"]={"asian":.0,"caucasian":1.,"african":.0}
b=HS.create_human(macro_detail_dict=m,feet_on_ground=True); D=lambda p:os.path.join(DATA,*p.split("/"))
f=lambda p,e:[os.path.join(D(p),x) for x in os.listdir(D(p)) if x.endswith(e)][0]
rig=HS.add_builtin_rig(b,"mixamo"); HS.set_character_skin(f(f"skins/{sk}_caucasian_{g}",".mhmat"),b,skin_type="MAKESKIN")
for p,t in((suit,"Clothes"),("hair/"+hair,"Hair"),("eyes/low-poly","Eyes"),("eyebrows/eyebrow001","Eyebrows"),("eyelashes/eyelashes01","Eyelashes")): HS.add_mhclo_asset(f(p,".mhclo"),b,asset_type=t,subdiv_levels=1)
for s,a in(("Left",-1),("Right",1)):
    pb=rig.pose.bones["mixamorig:"+s+"Arm"]; pb.rotation_mode='XYZ'; pb.rotation_euler=(.35,0,a*-.45)
bpy.context.view_layer.update(); hd=rig.matrix_world@rig.pose.bones["mixamorig:Head"].head
s=bpy.context.scene; cam=bpy.data.objects.new("c",bpy.data.cameras.new("c")); bpy.context.collection.objects.link(cam); s.camera=cam; cam.data.lens=85
yaw={"edmund":.25,"cora":-.3,"thomas":-.2,"ruth_young":.3,"ruth_old":-.12}[who]; t=hd+Vector((0,0,-.02)); cam.location=t+Vector((math.sin(yaw)*2.1,-math.cos(yaw)*2.1,.06)); cam.rotation_euler=(t-cam.location).to_track_quat('-Z','Y').to_euler()
def L(loc,e,sz):
    l=bpy.data.objects.new("l",bpy.data.lights.new("l","AREA")); l.data.energy=e; l.data.size=sz; l.location=hd+Vector(loc); l.rotation_euler=(hd-l.location).to_track_quat('-Z','Y').to_euler(); bpy.context.collection.objects.link(l)
L((-1.1,-1.3,.8),55,.8); L((1.6,-1.2,.1),7,1.5); L((.9,1.2,.9),18,.5)
bm=bpy.ops.mesh.primitive_plane_add(size=6,location=(0,1.1,1.5),rotation=(math.pi/2,0,0)); bg=bpy.context.object; mt=bpy.data.materials.new("bg"); mt.use_nodes=True; mt.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value=(.16,.13,.1,1); bg.data.materials.append(mt)
w=bpy.data.worlds.new("w"); s.world=w; w.use_nodes=True; w.node_tree.nodes["Background"].inputs[0].default_value=(.02,.02,.02,1)
s.render.engine='CYCLES'; s.cycles.samples=48; s.cycles.use_denoising=True; s.render.resolution_x=512; s.render.resolution_y=640; s.render.filepath=f"{OUT}/raw_{who}.png"; bpy.ops.render.render(write_still=True)
