extends SceneTree
func _initialize() -> void:
	var s: Node = load("res://assets/characters/explorer_male.glb").instantiate(); var sk: Skeleton3D = s.find_children("*", "Skeleton3D", true, false)[0]
	print(sk.get_path_to(s), " ", s.get_path_to(sk), " n=", sk.get_bone_count(), " skx ", sk.transform)
	for b in ["Hips", "Head", "LeftArm", "LeftForeArm", "LeftHand", "RightHand", "RightHandIndex1", "RightHandPinky1", "RightHandThumb1", "LeftUpLeg", "LeftLeg", "LeftFoot", "LeftToeBase", "Spine2"]:
		var i := sk.find_bone(b); if i >= 0: print(b, " ", sk.get_bone_global_rest(i).origin.snapped(Vector3.ONE * .001), " x", sk.get_bone_global_rest(i).basis.x.snapped(Vector3.ONE * .01), " y", sk.get_bone_global_rest(i).basis.y.snapped(Vector3.ONE * .01), " z", sk.get_bone_global_rest(i).basis.z.snapped(Vector3.ONE * .01))
	var ap: AnimationPlayer = s.find_children("*", "AnimationPlayer", true, false)[0]
	for a in ap.get_animation_list(): var an := ap.get_animation(a); print(a, " %.2f loop%d tr%d %s" % [an.length, an.loop_mode, an.get_track_count(), an.track_get_path(0)])
	for m in s.find_children("*", "MeshInstance3D", true, false): print(m.name, " ", m.mesh.get_surface_count(), " ", m.mesh.surface_get_material(0).resource_name, " ", m.mesh.surface_get_array_len(0))
	quit()
