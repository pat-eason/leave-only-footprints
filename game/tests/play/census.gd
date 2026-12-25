## what the stage is made of: surface area, triangles, instances by kind
static func run(t) -> void:
	await t.start("ashby"); var w: Node = t.ses.world; var by := {}
	for n in w.find_children("*", "GeometryInstance3D", true, false):
		var me: Mesh = n.mesh if n is MeshInstance3D else n.multimesh.mesh if n is MultiMeshInstance3D and n.multimesh else null; if me == null: continue
		var p := str(w.get_path_to(n)); var k := "mm:" + p.get_slice("/", 1).get_slice("_", 0) + "/" if n is MultiMeshInstance3D else p.get_slice("/", 0) + "/" + p.get_slice("/", 1).get_slice("_", 0).rstrip("0123456789@") + ("/" + n.name if n.name in ["shell", "trim", "frame", "glass"] else "")
		if n is MeshInstance3D and p.contains("/Props/"): k = "prop big" if n.get_aabb().size.length() * n.global_basis.get_scale().x > 1.2 else "prop mid" if n.get_aabb().size.length() * n.global_basis.get_scale().x > .35 else "prop small"
		var c: int = n.multimesh.instance_count if n is MultiMeshInstance3D else 1; var f := me.get_faces(); var ar := 0.0; var s: float = n.global_basis.get_scale().x if n is MeshInstance3D else 1.0
		for i in range(0, f.size(), 3): ar += (f[i + 1] - f[i]).cross(f[i + 2] - f[i]).length() * .5 * s * s
		var q: Array = by.get(k, [0, 0, 0.0]); q[0] += c; q[1] += f.size() / 3 * c; q[2] += ar * c; by[k] = q
	var l := by.keys(); l.sort_custom(func(a, b): return by[a][2] > by[b][2]); for k in l: print("  %-34s n %6d  tris %8d  area %8.0f m2" % [k, by[k][0], by[k][1], by[k][2]])
	t.check(true, "counted")
