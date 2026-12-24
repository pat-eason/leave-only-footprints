## who spends the triangles: visible vs shadow, and the heaviest meshes in the stage
static func run(t) -> void:
	await t.start("ashby"); var vp: RID = t.get_viewport().get_viewport_rid()
	for s in [["foyer", 8, .05, 11.8, 0.0], ["cellar", 8.5, -2.85, 11.5, 0.0], ["porch", 8.6, -.9, 20.5, 0.0]]:
		t.p().warp(Vector3(s[1], s[2], s[3]), s[4]); await t.wait(.6); var o := "  %-7s" % s[0]
		for ty in 2: o += "  %s: %.1fM tris %d draws" % [["visible", "shadow"][ty], RenderingServer.viewport_get_render_info(vp, ty, 1) / 1e6, RenderingServer.viewport_get_render_info(vp, ty, 2)]
		print(o)
	var by := {}
	for n in t.ses.world.find_children("*", "GeometryInstance3D", true, false):
		var me: Mesh = n.mesh if n is MeshInstance3D else n.multimesh.mesh if n is MultiMeshInstance3D and n.multimesh else null; if me == null: continue
		var c := 0
		for i in me.get_surface_count(): var a: Array = me.surface_get_arrays(i); c += (a[Mesh.ARRAY_INDEX].size() if a[Mesh.ARRAY_INDEX] else a[Mesh.ARRAY_VERTEX].size()) / 3
		var k: int = n.multimesh.instance_count if n is MultiMeshInstance3D else 1; var nm: String = str(n.get_path()).get_slice("Stage/", 1).left(46); if n is MultiMeshInstance3D: nm = "MM " + (me.resource_name if me.resource_name else nm) + " x%d" % k
		var q: Array = by.get(nm, [0, 0, n.cast_shadow]); q[0] += c * k; q[1] = c; by[nm] = q
	var l := by.keys(); l.sort_custom(func(a, b): return by[a][0] > by[b][0]); for i in 26: print("  %7.0fk  each %6d  shadow %d  %s" % [by[l[i]][0] / 1000.0, by[l[i]][1], by[l[i]][2], l[i]])
	t.check(true, "listed")
