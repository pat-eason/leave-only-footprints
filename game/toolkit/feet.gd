class_name Feet
## The shadow an object leaves on what it stands on, from the shape of its own underside: four legs, four soft patches.
## Shapes are worked out once by tools/make_feet.sh into feet.png (one cell each) and feet.json. Everything in a room is one draw.
const N := 20
const PX := 64
const IMG := "res://assets/generated/feet.png"
const TAB := "res://assets/generated/feet.json"
static var _tab := {}
static var _mat: ShaderMaterial
static var _quad: ArrayMesh
var bins := {}
static func table() -> Dictionary:
	if _tab.is_empty() and FileAccess.file_exists(TAB): _tab = JSON.parse_string(FileAccess.get_file_as_string(TAB))
	return _tab
static func mat() -> ShaderMaterial:
	if _mat == null: _mat = ShaderMaterial.new(); _mat.shader = load("res://shaders/feet.gdshader"); _mat.set_shader_parameter("cells", load(IMG)); _mat.render_priority = -8
	return _mat
static func quad() -> Mesh:
	if _quad == null: var p := PlaneMesh.new(); p.size = Vector2.ONE; _quad = ArrayMesh.new(); _quad.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, p.get_mesh_arrays())
	return _quad
## [transform of the unit quad in the object's space, cell x, y]
static func cell(n: String, box: AABB) -> Array:
	var e = table().get(n)
	if e == null: var g := clampf(maxf(box.size.x, box.size.z) * 0.35, 0.03, 0.26); return [Transform3D(Basis.from_scale(Vector3(box.size.x + g * 2, 1, box.size.z + g * 2)), Vector3(box.get_center().x, box.position.y, box.get_center().z)), 0, 0]
	return [Transform3D(Basis.from_scale(Vector3(e[3], 1, e[4])), Vector3(e[1], e[5], e[2])), int(e[0]) % N, int(e[0]) / N]
func add(room: String, x: Transform3D, n: String, box: AABB, k: float) -> void:
	if x.basis.y.normalized().y < 0.96: return
	var c := cell(n, box); if not bins.has(room): bins[room] = []
	var q: Transform3D = x * c[0]; q.origin.y += 0.002; k *= clampf(remap(box.size.y * x.basis.y.length(), 0.01, 0.15, 0.14, 1.0), 0.14, 1.0)      # a sheet of paper hides almost nothing
	bins[room].append([q, Color(c[1], c[2], k, 0)])
func build(parent: Node3D) -> void:
	for r in bins: var m := _many(bins[r]); m.name = "Feet_" + r; parent.add_child(m)
	bins.clear()
static func _many(l: Array) -> MultiMeshInstance3D:
	var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.use_custom_data = true; mm.mesh = quad(); mm.instance_count = l.size()
	for i in l.size(): mm.set_instance_transform(i, l[i][0]); mm.set_instance_custom_data(i, l[i][1])
	var m := MultiMeshInstance3D.new(); m.multimesh = mm; m.material_override = mat(); m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; m.gi_mode = GeometryInstance3D.GI_MODE_DISABLED; m.set_meta("unlit", true); return m
## for something that moves: carried by the object itself, gone the moment there is nothing under it
static func under(o: Node3D, n: String, box: AABB, k: float) -> void:
	if DisplayServer.get_name() == "headless": return
	var c := cell(n, box); var q: Transform3D = c[0]; q.origin.y += 0.002 / maxf(o.scale.y, 0.01); var m := _many([[q, Color(c[1], c[2], k, 0)]]); m.name = "Foot"; o.add_child(m)
