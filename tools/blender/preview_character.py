"""Contact sheet of a character glb: blender -b --python preview_character.py -- glb outdir outfit clip:t ..."""
import bpy,sys,math
from mathutils import Vector
glb,out,outfit,*clips=sys.argv[sys.argv.index("--")+1:]
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=glb)
sc=bpy.context.scene; rig=[o for o in bpy.data.objects if o.type=='ARMATURE'][0]
for o in bpy.data.objects:
    if o.type!='MESH': continue
    n=o.name; o.hide_render=(n.startswith(("Body_","Head_","Outfit_")) and outfit not in n) or (n.startswith("Hair_") and n!="Hair_0") or n.startswith("Icosphere")
cam=bpy.data.objects.new("c",bpy.data.cameras.new("c")); bpy.context.collection.objects.link(cam); sc.camera=cam; cam.data.lens=50
cam.location=(2.6,-3.6,1.5); cam.rotation_euler=(Vector((0,-.1,.9))-cam.location).to_track_quat('-Z','Y').to_euler()
w=bpy.data.worlds.new("w"); sc.world=w; w.use_nodes=True; w.node_tree.nodes["Background"].inputs[0].default_value=(.5,.55,.6,1)
l=bpy.data.objects.new("l",bpy.data.lights.new("l","SUN")); l.data.energy=3; l.rotation_euler=(.8,.3,.6); bpy.context.collection.objects.link(l)
sc.render.engine=[e for e in("BLENDER_EEVEE","BLENDER_EEVEE_NEXT") if e in [i.identifier for i in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items] or True][0]
sc.render.resolution_x=360; sc.render.resolution_y=420
for t in rig.animation_data.nla_tracks: t.mute=True
acts={a.name.split("_Rig")[0]:a for a in bpy.data.actions}
for i,c in enumerate(clips):
    n,t=c.split(":"); a=acts.get(n) or bpy.data.actions[n]; rig.animation_data.action=a
    if a.slots: rig.animation_data.action_slot=a.slots[0]
    f=a.frame_range[0]+(a.frame_range[1]-a.frame_range[0])*float(t); sc.frame_set(int(f)); sc.render.filepath=f"{out}/p{i:02d}.png"; bpy.ops.render.render(write_still=True)
