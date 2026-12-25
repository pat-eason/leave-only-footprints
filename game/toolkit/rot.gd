class_name Rot
## Dry rot where wood and plaster have been wet for years. "rot": [{"level", "at": [x, height, z], "n": [x, y, z], "r": m}]: several fused brackets on a wall, a skirting or a floor.
static func build(w: StageWorld) -> void:
	for q in w.def.get("rot", []):
		var y := 0.0; for l in w.def.levels: if l.id == q.level: y = float(l.y)
		var r := RandomNumberGenerator.new(); r.seed = hash(str(q.at)); var n := Vector3(q.n[0], q.n[1], q.n[2]).normalized(); var o := face(w, Vector3(q.at[0], y + float(q.at[1]), q.at[2]), n); var side := (Vector3.UP if absf(n.y) < .9 else Vector3.BACK).cross(n).normalized(); var up := n.cross(side); var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
		for k in 1 + r.randi() % 3:
			var R := float(q.r) * (1.0 if k == 0 else r.randf_range(.35, .65)); var c := Vector2.ZERO if k == 0 else Vector2.from_angle(r.randf() * TAU) * float(q.r) * r.randf_range(.75, 1.05); _body(st, r, o, side, up, n, c, R, k)
		st.generate_normals(); st.generate_tangents(); var m := ShaderMaterial.new(); m.shader = load("res://shaders/dry_rot.gdshader"); m.set_shader_parameter("masks", Mats.masks()); st.set_material(m); var mi := MeshInstance3D.new(); mi.mesh = st.commit(); mi.name = "dry_rot"; mi.layers = StageProps.INDOOR; mi.gi_mode = GeometryInstance3D.GI_MODE_DYNAMIC; mi.visibility_range_end = 14.0; w.add_child(mi)
static func _body(st: SurfaceTool, r: RandomNumberGenerator, o: Vector3, side: Vector3, up: Vector3, n: Vector3, c: Vector2, R: float, k: int) -> void:
	var A := 72; var B := 16; var ph := []; for i in 5: ph.append(r.randf() * TAU)
	var id := r.randf(); var g := func(a: int, b: int) -> Array:
		var th := TAU * a / A; var t := b / float(B); var lobe: float = 1.0 + .16 * sin(th * 2.0 + ph[0]) + .11 * sin(th * 5.0 + ph[1]) + .06 * sin(th * 9.0 + ph[2]) + .035 * sin(th * 17.0 + ph[3]); var p := Vector2.from_angle(th) * R * t * lobe
		var h := .002 + R * .10 * (1.0 - pow(t, 5.0)) * (.75 + .25 * sin(p.x * 60.0 + ph[4]) * sin(p.y * 47.0 + ph[1])) + R * .05 * smoothstep(.72, .90, t) * smoothstep(1.0, .93, t) * (1.0 + .5 * sin(th * 23.0)); h *= smoothstep(1.0, .985, t) + .02
		var q := c + p; return [o + side * q.x + up * q.y + n * (h + k * .001), Color(t, id, 0), q]
	for b in B: for a in A:
		var v := [g.call(a, b), g.call(a, b + 1), g.call((a + 1) % A, b + 1), g.call((a + 1) % A, b)]
		for i in [0, 1, 2, 0, 2, 3]: st.set_smooth_group(0); st.set_color(v[i][1]); st.set_uv(v[i][2]); st.add_vertex(v[i][0])
## the surface itself: the plan gives the wall line, but plaster, panelling and stone stand proud of it
static func face(w: StageWorld, p: Vector3, n: Vector3) -> Vector3:
	var h := w.get_world_3d().direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(p + n * .6, p - n * .1, 1)); return h.position if h else p + n * .08
