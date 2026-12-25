class_name Geo
## The caller's uv2.y (how far up the wall) is kept in COLOR.g: the real UV2 belongs to the baked light.
## Accumulates triangles per material, then commits one MeshInstance3D (plus optional trimesh collider).
var s := {}      # material key -> {mat, v, n, uv, uv2, c}
var col := PackedVector3Array()
func _b(m: Material) -> Dictionary:
	var k := m.get_instance_id()
	if not s.has(k): s[k] = {"mat": m, "v": PackedVector3Array(), "n": PackedVector3Array(), "uv": PackedVector2Array(), "uv2": PackedVector2Array(), "c": PackedColorArray()}
	return s[k]
func tri(m: Material, p: Array, n: Vector3, uv: Array, uv2 := [], c := [], solid := true) -> void:
	var b := _b(m); var o := [0, 1, 2]
	if (p[1] - p[0]).cross(p[2] - p[0]).dot(n) > 0.0: o = [0, 2, 1]
	for i in o:
		b.v.append(p[i]); b.n.append(n); b.uv.append(uv[i]); b.uv2.append(uv2[i] if uv2 else Vector2(0, 0.5)); b.c.append(Color(c[i].r if c else 0.0, uv2[i].y if uv2 else 0.5, c[i].g if c else 0.0))
		if solid: col.append(p[i])
func quad(m: Material, p: Array, n: Vector3, uv: Array, uv2 := [], c := [], solid := true) -> void:
	if (p[1] - p[0]).cross(p[2] - p[0]).length() + (p[2] - p[0]).cross(p[3] - p[0]).length() < 1e-7: return
	for t in [[0, 1, 2], [0, 2, 3]]:
		tri(m, [p[t[0]], p[t[1]], p[t[2]]], n, [uv[t[0]], uv[t[1]], uv[t[2]]], [uv2[t[0]], uv2[t[1]], uv2[t[2]]] if uv2 else [], [c[t[0]], c[t[1]], c[t[2]]] if c else [], solid)
## Oriented box; x = transform, size in local axes. UVs run along the longest axis so wood grain follows the board.
## Which way a texture runs: most lie along u, the rough timber photographs stand along v, and brick keeps its courses level whatever shape it is in.
static var _way := {}
static func _runs(m: Material) -> int:
	if _way.is_empty():
		for n in ["wood_beam", "wood_lath", "wood_old", "barn_boards", "trim_dark"]: _way[Mats.get_mat(n)] = 1
		for n in ["brick", "brick_soot"]: _way[Mats.get_mat(n)] = 2
	return _way.get(m, 0)
func box(m: Material, x: Transform3D, size: Vector3, solid := false) -> void:
	var h := size * 0.5; var la := size.max_axis_index(); var off := Vector2(x.origin.x + x.origin.y * 0.37, x.origin.z * 0.61 + x.origin.y)
	var way := _runs(m); var tall := 1 if absf(x.basis.y.normalized().y) > .7 else la
	for a in 3:
		var u := (a + 1) % 3; var w := (a + 2) % 3
		if w == la and way == 0 or u == la and way == 1 or u == tall and way == 2: var t := u; u = w; w = t
		for sg in [-1.0, 1.0]:
			var n := Vector3.ZERO; n[a] = sg; var pts := []; var uvs := []
			for q in [[-1, -1], [1, -1], [1, 1], [-1, 1]]:
				var p := Vector3.ZERO; p[a] = sg * h[a]; p[u] = q[0] * h[u]; p[w] = q[1] * h[w]; pts.append(x * p); uvs.append(Vector2(p[u], p[w]) + off)
			quad(m, pts, (x.basis * n).normalized(), uvs, [], [], solid)
func commit(parent: Node3D, name: String, collide := true, layer := 1) -> MeshInstance3D:
	if s.is_empty(): return null
	var am := ArrayMesh.new()
	for k in s:
		var b: Dictionary = s[k]; var st := SurfaceTool.new(); var a := []; a.resize(Mesh.ARRAY_MAX)
		a[Mesh.ARRAY_VERTEX] = b.v; a[Mesh.ARRAY_NORMAL] = b.n; a[Mesh.ARRAY_TEX_UV] = b.uv; a[Mesh.ARRAY_COLOR] = b.c
		st.create_from_arrays(a); st.index(); st.generate_tangents(); st.set_material(b.mat); st.commit(am)
	var mi := MeshInstance3D.new(); mi.mesh = am; mi.name = name; mi.gi_mode = GeometryInstance3D.GI_MODE_STATIC; parent.add_child(mi)
	if collide and col.size() > 0:
		var body := StaticBody3D.new(); body.collision_layer = layer; body.collision_mask = 0; var cs := CollisionShape3D.new(); var sh := ConcavePolygonShape3D.new(); sh.backface_collision = true; sh.set_faces(col); cs.shape = sh; body.add_child(cs); mi.add_child(body)
	return mi
