extends SceneTree
func _initialize() -> void:
	var out := []
	for d in DirAccess.get_directories_at("res://assets/models"):
		var n: Node3D = Kit.inst(d); var b: AABB = Kit.aabb(n); var t := 0
		for m in n.find_children("*", "MeshInstance3D", true, false):
			for i in m.mesh.get_surface_count(): t += m.mesh.surface_get_array_index_len(i) / 3
		out.append("%s %.2fx%.2fx%.2f y%.2f c(%.2f,%.2f) %dk" % [d, b.size.x, b.size.y, b.size.z, b.position.y, b.get_center().x, b.get_center().z, t / 1000]); n.free()
	print("\n".join(out)); print("KIT")
	Kit.mesh("paper"); var o := []
	for k in Kit._m: var b: AABB = Kit._m[k].get_aabb(); o.append("%s %.2fx%.2fx%.2f@(%.2f,%.2f,%.2f)" % [k, b.size.x, b.size.y, b.size.z, b.position.x, b.position.y, b.position.z])
	print(" | ".join(o)); quit()
