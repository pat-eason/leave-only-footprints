class_name Loose
extends RigidBody3D
## Furniture and boxes you can shove. Asleep and free of cost until someone leans on it; whoever does moves it for everybody, and where it ends up is saved.
## model -> [kilograms, how well it floats 0..1]
const KIND := {"painted_wooden_chair_01": [5, .7], "dining_chair_02": [7, .6], "WoodenChair_01": [15, .6], "GreenChair_01": [14, .4], "Rockingchair_01": [9, .6], "sheeted_chair": [15, 0], "ArmChair_01": [24, 0], "painted_wooden_stool": [4, .7], "wooden_stool_01": [4, .7], "Ottoman_01": [8, .5], "side_table_01": [8, .6], "side_table_tall_01": [7, .6], "small_wooden_table_01": [9, .6],
	"wooden_crate_01": [9, .8], "wooden_crate_02": [11, .8], "wooden_bucket_01": [3, .8], "enamel_basin": [2, .0], "vintage_suitcase": [6, .5], "cardboard_box_01": [3, .5], "box_shut": [4, .5], "box_open": [3, .4], "boxes_stack": [9, 0], "wicker_basket_01": [2, .8], "wicker_basket_02": [2, .8], "trashbag": [5, .4], "wheelchair_01": [16, 0], "metal_toolbox": [9, 0], "metal_jerrycan": [4, .6], "watering_can_metal_01": [2, .3],
	"wine_barrel_01": [32, .5], "ceramic_pot": [6, 0], "planter_pot_clay": [5, 0], "small_wooden_plank": [2, 1], "painted_wooden_nightstand": [16, .3], "ClassicNightstand_01": [18, .3], "spinning_wheel_01": [10, .5], "SchoolDesk_01": [15, .4], "vintage_wooden_drawer_01": [5, .6]}
var id := ""
var world: Node
var box := AABB()
var floats := 0.0
var home := Transform3D()
var owner_pid := 0      # who is moving it
var to := Transform3D()
var send_t := 0.0
var still := 0.0
var low := false         # shin height: people step over it, and a foot that catches it sends it skidding
const LOW := 1 << 5
static var lows: Array[Loose] = []
func _exit_tree() -> void: lows.erase(self)
var scrape_t := 0.0
static func takes(i: Dictionary) -> bool: return KIND.has(i.get("m", "")) and not i.get("fixed", false) and float(i.get("y", 0.0)) < 0.06 and not i.has("solid") and not i.has("rx") and not i.has("rz")
func build(w: Node, n: Node3D, i: Dictionary) -> Loose:
	world = w; var k: Array = KIND[i.m]; mass = float(k[0]) * pow(float(i.get("s", 1.0)) if not i.get("s", 1.0) is Array else 1.0, 2.0); floats = k[1]; id = "mv_%s_%d_%d_%d" % [i.m, roundi(float(i.at[0]) * 50.0), roundi(float(i.at[1]) * 50.0), roundi(n.position.y * 10.0)]
	var x := n.transform; var p := n.get_parent(); p.remove_child(n); transform = Transform3D(x.basis.orthonormalized(), x.origin); n.transform = Transform3D(Basis.from_scale(x.basis.get_scale()), Vector3.ZERO); add_child(n); p.add_child(self); set_meta("loose", true); add_to_group("loose")
	box = n.transform * Kit.aabb(n); box = AABB(box.position, box.size); var cs := CollisionShape3D.new(); cs.shape = _hull(n); add_child(cs)
	low = box.end.y < 0.32 and mass < 7.0; collision_layer = LOW if low else 1; if low: lows.append(self)
	collision_mask = 1 | LOW; freeze = true; freeze_mode = RigidBody3D.FREEZE_MODE_STATIC; can_sleep = true; linear_damp = 0.6; angular_damp = 2.5; center_of_mass_mode = RigidBody3D.CENTER_OF_MASS_MODE_CUSTOM; center_of_mass = Vector3(box.get_center().x, box.position.y + box.size.y * 0.25, box.get_center().z)
	for m: MeshInstance3D in ([n] if n is MeshInstance3D else []) + n.find_children("*", "MeshInstance3D", true, false): m.layers = StageProps.INDOOR
	Feet.under(n, i.m, Kit.aabb(n), 0.95); var pm := PhysicsMaterial.new(); pm.friction = 0.62; pm.bounce = 0.02; physics_material_override = pm; home = transform; to = transform; World.register(id, self); return self
static var _hulls := {}
## the real outline of the thing, so a chair back and a table leg are where they look
func _hull(n: Node3D) -> Shape3D:
	var key := "%s%s" % [n.name, n.scale]; if _hulls.has(key): return _hulls[key]
	var pts := PackedVector3Array(); for m: MeshInstance3D in ([n] if n is MeshInstance3D else []) + n.find_children("*", "MeshInstance3D", true, false):
		var x := Transform3D.IDENTITY; var q: Node = m
		while q != self and q is Node3D: x = q.transform * x; q = q.get_parent()
		var c := m.mesh.create_convex_shape(true, true); if c: pts.append_array(x * c.points)
	var s := ConvexPolygonShape3D.new(); s.points = pts
	_hulls[key] = s; return s
## called every physics step someone walks into it
func push(p: Player, dir: Vector3, at: Vector3, dt: float) -> void:
	dir.y = 0.0; if dir.length() < 0.3: return
	dir = dir.normalized(); _wake(p.pid); var strong := clampf(26.0 / (mass + 8.0), 0.25, 1.3) * (0.55 if p.stance == "crawl" else 1.0); var have := linear_velocity.dot(dir); if have >= strong: return
	var o := at - global_position; o.y = center_of_mass.y; apply_impulse(dir * mass * ((strong - have) * minf(dt * 14.0, 1.0) + 6.1 * dt * clampf(48.0 / mass, 0.6, 1.0)), o * Vector3(0.75, 1, 0.75)); p.exertion(dt * mass * 0.16)
	scrape_t -= dt; if scrape_t < 0.0 and linear_velocity.length() > 0.12: scrape_t = randf_range(0.42, 0.6); World.event("sound", {"n": "scrape", "p": global_position, "db": lerpf(-15.0, -5.0, clampf(mass / 20.0, 0, 1)), "pitch": randf_range(0.85, 1.1) * lerpf(1.25, 0.85, clampf(mass / 24.0, 0, 1))})
	if world.has_method("stir"): world.stir(global_position + Vector3.UP * 0.05, dir * 0.5, 0.35, dt * 3.0)
## crates and barrels ride on the flood, and go down with it
func float_up() -> void:
	if floats < 0.5 or Net.online and not multiplayer.is_server(): return
	var d: float = world.water_depth(global_position); if d < 0.25: return
	if d > box.size.y: position.y += d - box.size.y * 0.75
	_wake(1)
func _wake(pid: int) -> void:
	owner_pid = pid; still = 0.0; if freeze: freeze = false
	sleeping = false
## where a palm goes to shove it, from a shoulder at `sh`
func edge(sh: Vector3) -> Vector3:
	var l := global_transform.affine_inverse() * sh; var e := box.end; var q := Vector3(clampf(l.x, box.position.x, e.x), minf(e.y, 1.05), clampf(l.z, box.position.z, e.z)); return global_transform * q
func _physics_process(dt: float) -> void:
	if freeze:
		if not to.is_equal_approx(transform): transform = transform.interpolate_with(to, 1.0 - exp(-12.0 * dt))
		return
	var d: float = world.water_depth(global_position + global_basis * Vector3(0, box.position.y, 0)) if world else 0.0
	if d > 0.02 and floats > 0.0: var sub := clampf(d / maxf(box.size.y * (1.0 - floats * 0.55), 0.05), 0.0, 1.0); apply_central_force(Vector3.UP * mass * 9.8 * sub * (1.0 + floats * 0.35)); linear_velocity *= 1.0 - minf(dt * 2.2, 1.0); angular_velocity *= 1.0 - minf(dt * 2.0, 1.0); still = 0.0 if world.draining() else still
	var wet := d > 0.02
	if wet and not is_in_group("afloat"): add_to_group("afloat"); world.splash(global_position, clampf(-linear_velocity.y * 0.5, 0.1, 1.0))
	elif not wet and is_in_group("afloat"): remove_from_group("afloat")
	send_t -= dt; var moving := linear_velocity.length() > 0.03 or angular_velocity.length() > 0.05
	if Net.online and moving and send_t <= 0.0: send_t = 0.1; _tell()
	still = 0.0 if moving else still + dt
	if still > 0.6: to = transform; freeze = true; _tell()
## plain numbers, because saves are JSON
func _tell() -> void: World.act(id, "move", {"p": [position.x, position.y, position.z], "r": [quaternion.x, quaternion.y, quaternion.z, quaternion.w]}, owner_pid if owner_pid else 1)
func handle(a: String, q: Dictionary, pid: int) -> Dictionary: return {"p": q.p, "r": q.r, "by": pid} if a == "move" and _good(q.get("p"), 3) and _good(q.get("r"), 4) else {}
static func _good(v, n: int) -> bool: return v is Array and v.size() == n and v.all(func(k) -> bool: return (k is float or k is int) and is_finite(k))
func apply_state(s: Dictionary, _patch: Dictionary, instant: bool) -> void:
	if not _good(s.get("p"), 3) or not _good(s.get("r"), 4): return
	var x := Transform3D(Basis(Quaternion(s.r[0], s.r[1], s.r[2], s.r[3]).normalized()), Vector3(s.p[0], s.p[1], s.p[2])); if instant: transform = x; to = x; freeze = true; return
	var mine: bool = Net.owner_of(int(s.by)) == multiplayer.get_unique_id() if Net.online else true
	if not mine: to = x; freeze = true
