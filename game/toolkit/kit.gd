class_name Kit
## Access to the procedural kit (assets/kit/kit.glb) and scanned models (assets/models/*).
static var _m := {}
static var _b := {}
static func mesh(n: String) -> Mesh:
	if _m.is_empty():
		for f in ["kit", "kit2", "kit3", "kit4", "kit5", "books", "china", "wares", "cloth2", "furn", "garage2", "debris", "yard", "out", "vermin"]:       # a later file replaces pieces of the same name
			if not ResourceLoader.exists("res://assets/kit/%s.glb" % f): continue
			var r: Node = load("res://assets/kit/%s.glb" % f).instantiate()
			for c in r.find_children("*", "MeshInstance3D", true, false):
				var me: Mesh = c.mesh
				for i in me.get_surface_count():
					var sm := me.surface_get_material(i)
					if sm and String(sm.resource_name).begins_with("own_"): (sm as BaseMaterial3D).texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC      # painted for this piece, keep it
					elif sm: me.surface_set_material(i, Mats.get_mat(String(sm.resource_name)))
				_m[String(c.name)] = me
			r.free()
		_cards()
	if not _m.has(n): push_error("kit piece missing: " + n)
	return _m.get(n)
## crossed cards rooted at the origin
static func _cards() -> void:
	for n in ["grass_a", "grass_b"]:
		var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES); st.set_material(Mats.get_mat(n)); var w: float = {"grass_a": .62, "grass_b": .66}[n]; var h: float = {"grass_a": .60, "grass_b": .66}[n]
		for k in 3:
			var B := Basis(Vector3.UP, k * PI / 3.0 + .2); var o := B.z * .05
			_quad(st, [o + B.x * -w, o + B.x * w, o + B.x * w + Vector3.UP * h * 2.0 + B.z * .12, o - B.x * w + Vector3.UP * h * 2.0 + B.z * .12], B.z)
		_m[n] = st.commit()
	_m.merge(Webs.all(), true)
	for i in 4: _m["leaf_%d" % i] = Outside.leaf(i)
	_m["leaf_drift"] = Outside.leaf_drift()
	for n in ["blade_a", "blade_b", "thatch"]: _m[n] = Outside.tuft(n)
static func _quad(st: SurfaceTool, p: Array, n: Vector3) -> void:
	var u := [Vector2(0, 1), Vector2(1, 1), Vector2(1, 0), Vector2(0, 0)]
	for i in [0, 2, 1, 0, 3, 2]: st.set_normal(n); st.set_uv(u[i]); st.add_vertex(p[i])
## the same piece seen in a mirror, with its faces and normals put right (a negative scale would light a cloth from its wrong side)
static func mirror(n: String) -> Mesh:
	var k := n + "~"; if _m.has(k): return _m[k]
	var me := mesh(n); var o := ArrayMesh.new()
	for i in me.get_surface_count():
		var a := me.surface_get_arrays(i); var v: PackedVector3Array = a[Mesh.ARRAY_VERTEX]; var nr: PackedVector3Array = a[Mesh.ARRAY_NORMAL]
		for j in v.size(): v[j].x = -v[j].x; nr[j].x = -nr[j].x
		a[Mesh.ARRAY_VERTEX] = v; a[Mesh.ARRAY_NORMAL] = nr
		if a[Mesh.ARRAY_TANGENT] != null: var tg: PackedFloat32Array = a[Mesh.ARRAY_TANGENT]; tg = _flip_tan(tg); a[Mesh.ARRAY_TANGENT] = tg
		if a[Mesh.ARRAY_INDEX] != null: var ix: PackedInt32Array = a[Mesh.ARRAY_INDEX]; ix = _flip_tri(ix); a[Mesh.ARRAY_INDEX] = ix
		o.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a); o.surface_set_material(i, me.surface_get_material(i))
	_m[k] = o; return o
static func _flip_tan(t: PackedFloat32Array) -> PackedFloat32Array:
	for j in range(0, t.size(), 4): t[j] = -t[j]; t[j + 3] = -t[j + 3]
	return t
static func _flip_tri(ix: PackedInt32Array) -> PackedInt32Array:
	for j in range(0, ix.size() - 2, 3): var q := ix[j]; ix[j] = ix[j + 1]; ix[j + 1] = q
	return ix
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
