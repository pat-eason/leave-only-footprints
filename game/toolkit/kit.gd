class_name Kit
## Access to the procedural kit (assets/kit/kit.glb) and scanned models (assets/models/*).
static var _m := {}
static var _b := {}
static func mesh(n: String) -> Mesh:
	if _m.is_empty():
		for f in ["kit", "kit2", "trees"]:
			var r: Node = load("res://assets/kit/%s.glb" % f).instantiate()
			for c in r.find_children("*", "MeshInstance3D", true, false):
				var me: Mesh = c.mesh
				for i in me.get_surface_count():
					var sm := me.surface_get_material(i)
					if sm: me.surface_set_material(i, Mats.get_mat(String(sm.resource_name)))
				_m[String(c.name)] = me
			r.free()
	if not _m.has(n): push_error("kit piece missing: " + n)
	return _m.get(n)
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
