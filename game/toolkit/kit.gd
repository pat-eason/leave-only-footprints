class_name Kit
## Access to the procedural kit (assets/kit/kit.glb) and scanned models (assets/models/*).
static var _m := {}
static var _b := {}
static func mesh(n: String) -> Mesh:
	if _m.is_empty():
		for f in ["kit", "kit2", "kit3", "kit4", "kit5", "trees"]:
			var r: Node = load("res://assets/kit/%s.glb" % f).instantiate()
			for c in r.find_children("*", "MeshInstance3D", true, false):
				var me: Mesh = c.mesh
				for i in me.get_surface_count():
					var sm := me.surface_get_material(i)
					if sm: me.surface_set_material(i, Mats.get_mat(String(sm.resource_name)))
				_m[String(c.name)] = me
			r.free()
		_cards()
	if not _m.has(n): push_error("kit piece missing: " + n)
	return _m.get(n)
## crossed cards rooted at the origin (grass, weeds) or one card lying on a wall (ivy: +Z out, centred)
static func _cards() -> void:
	for n in ["grass_a", "grass_b", "weed"]:
		var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES); st.set_material(Mats.get_mat(n)); var w: float = {"grass_a": .62, "grass_b": .66, "weed": .5}[n]; var h: float = {"grass_a": .60, "grass_b": .66, "weed": .62}[n]
		for k in 3:
			var B := Basis(Vector3.UP, k * PI / 3.0 + .2); var o := B.z * .05
			_quad(st, [o + B.x * -w, o + B.x * w, o + B.x * w + Vector3.UP * h * 2.0 + B.z * .12, o - B.x * w + Vector3.UP * h * 2.0 + B.z * .12], B.z)
		_m[n] = st.commit()
	var iv := SurfaceTool.new(); iv.begin(Mesh.PRIMITIVE_TRIANGLES); iv.set_material(Mats.get_mat("ivy"))
	for i in 3: for j in 3:       # a shallow dome, so it stands off the boards in the middle
		var P := func(a: int, c: int) -> Vector3: var u := a / 3.0 - .5; var v := c / 3.0 - .5; return Vector3(u, v, .13 * (1.0 - 3.2 * (u * u + v * v)))
		iv.set_normal(Vector3(0, 0, 1))
		for q in [[0, 0], [1, 1], [1, 0], [0, 0], [0, 1], [1, 1]]: var v3: Vector3 = P.call(i + q[0], j + q[1]); iv.set_normal(Vector3(v3.x * 1.2, v3.y * 1.2 + .3, 1).normalized()); iv.set_uv(Vector2((i + q[0]) / 3.0, 1.0 - (j + q[1]) / 3.0)); iv.add_vertex(v3)
	_m["ivy"] = iv.commit()
static func _quad(st: SurfaceTool, p: Array, n: Vector3) -> void:
	var u := [Vector2(0, 1), Vector2(1, 1), Vector2(1, 0), Vector2(0, 0)]
	for i in [0, 2, 1, 0, 3, 2]: st.set_normal(n); st.set_uv(u[i]); st.add_vertex(p[i])
static func has(n: String) -> bool:
	if _m.is_empty(): mesh("paper")
	return _m.has(n)
## Instance of a kit piece or a scanned model, origin at floor centre.
static func inst(n: String) -> Node3D:
	if has(n):
		var i := MeshInstance3D.new(); i.mesh = mesh(n); i.name = n; return i
	var p := "res://assets/models/%s/%s.gltf" % [n, n]
	if not ResourceLoader.exists(p): push_error("no model " + n); return Node3D.new()
	var s: Node3D = load(p).instantiate(); s.name = n; return s
static func aabb(n: Node3D) -> AABB:
	var r := AABB(); var first := true
	var list: Array = n.find_children("*", "MeshInstance3D", true, false)
	if n is MeshInstance3D: list.append(n)
	for c: MeshInstance3D in list:
		if not c.visible: continue
		var x := Transform3D.IDENTITY; var q: Node = c
		while q != n and q is Node3D: x = q.transform * x; q = q.get_parent()
		var b := x * c.get_aabb()
		r = b if first else r.merge(b); first = false
	return r
