class_name Interactable
extends Node3D
## Anything a player can touch. Subclasses answer verb()/use(); shared changes go through World.act -> handle -> apply_state.
static var all: Array[Interactable] = []
static var viewer: Player      # whoever is asking right now
var id := ""
var def := {}
var spread := 0.16      # how far off-centre you can look and still pick it
var reach := 1.9
var world: Node         # StageWorld
var kg := 0.0
func _enter_tree() -> void: all.append(self)
func _exit_tree() -> void: all.erase(self)
func setup(w: Node, i: String, d := {}) -> Interactable:
	world = w; id = i; def = d
	if id: World.register(id, self)
	return self
func point() -> Vector3: return global_position
func grip_point(_p: Player) -> Vector3: return point()
func verb(_p: Player) -> String: return ""
func alt_verb(_p: Player) -> String: return ""
func hold_time(_p: Player) -> float: return 0.0
func use(_p: Player) -> void: pass
func alt(_p: Player) -> void: pass
## true when the player has to keep the button down
func holds(p: Player) -> bool: return hold_time(p) > 0.0
## what to say while it is being held, and how far along it is (-1 = no end)
func busy_text(_p: Player) -> String: return "Keep holding"
func progress() -> float: return -1.0
## what lights up when you look at it
func lit_nodes() -> Array:
	var o: Array = find_children("*", "MeshInstance3D", true, false)
	if o.is_empty() and get_parent() is Node3D and get_parent() is not StageWorld and get_parent().name != "Actors": o = get_parent().find_children("*", "MeshInstance3D", true, false); if get_parent() is MeshInstance3D: o.append(get_parent())
	if o.size() > 14:      # a point in a room rather than a thing: light up only what is right there
		var at := point(); var best: MeshInstance3D = null; var bd := 0.5
		for m: MeshInstance3D in o:
			if m.mesh == null or not m.is_visible_in_tree() or m.get_aabb().size.length() * m.global_basis.get_scale().x > 3.5: continue
			var l := m.global_transform.affine_inverse() * at; var b := m.get_aabb(); var d := (m.global_transform * l.clamp(b.position, b.end)).distance_to(at) + b.size.length() * 0.05; if d < bd: bd = d; best = m
		o = [best] if best else []
	return o
static var _rim: ShaderMaterial
var _lit := []
func light_up(on: bool) -> void:
	for m in _lit: if is_instance_valid(m): m.material_overlay = m.get_meta("over") if m.has_meta("over") else null      # its dust goes back on
	_lit = []; if not on: return
	if _rim == null: _rim = ShaderMaterial.new(); _rim.shader = load("res://shaders/outline_mask.gdshader"); _rim.render_priority = 10; var o := ShaderMaterial.new(); o.shader = load("res://shaders/outline.gdshader"); o.render_priority = 11; _rim.next_pass = o
	for m: MeshInstance3D in lit_nodes():
		if m.mesh == null or not m.is_visible_in_tree(): continue
		m.set_instance_shader_parameter("middle", m.get_aabb().get_center()); m.set_meta("over", m.material_overlay); m.material_overlay = _rim; _lit.append(m)
func working(_p: Player, _dt: float) -> bool: return false
func done(_p: Player) -> void: pass
func handle(_a: String, _args: Dictionary, _pid: int) -> Dictionary: return {}
func apply_state(_s: Dictionary, _patch: Dictionary, _instant: bool) -> void: pass
func st() -> Dictionary: return World.get_state(id)
func sound(n: String, db := -4.0, pitch := 1.0) -> void: Sfx.at(n, point(), db, pitch)
## The thing the camera is pointed nearest to, within arm's reach of the body. Deliberately generous: about 11 degrees
## off centre in first person, 17 in third, more for big things, and it sticks to what you already have.
static func pick(p: Player) -> Interactable:
	viewer = p; var sp = p.get_world_3d().direct_space_state; var body = p.eye_pos(); var o = body; var d = p.look_dir()
	if p.third and p.cam: o = p.cam.global_position; d = -p.cam.global_basis.z
	var best: Interactable = null; var bs := INF; var slack := deg_to_rad(17.0 if p.third else 11.0)
	for t in all:
		if not t.is_visible_in_tree(): continue
		var pt := t.point(); var L := pt.distance_to(body); if L > t.reach + (0.35 if p.third else 0.0): continue
		var v = pt - o; var lv := maxf(v.length(), 0.05); var off = v.angle_to(d); var allow := slack + atan(t.spread / lv); if off > allow: continue
		var s = off / allow + L * 0.22 - (0.08 if t == p.focus else 0.0); if s >= bs or (t.verb(p) == "" and t.alt_verb(p) == ""): continue
		if not t.seen_from(sp, body): continue
		best = t; bs = s
	return best
func seen_from(sp: PhysicsDirectSpaceState3D, o: Vector3) -> bool:
	var v := point() - o; var L := v.length(); if L < 0.05: return true
	var h := sp.intersect_ray(PhysicsRayQueryParameters3D.create(o, o + v * (1.0 - 0.06 / L), 1)); return h.is_empty() or h.position.distance_to(point()) < 0.24 or is_ancestor_of(h.collider)
