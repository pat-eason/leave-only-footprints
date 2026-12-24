class_name Door
extends Interactable
## Swinging door. lock: "", key_*, code_*, bolt_* (opens from one side only) or "sealed".
const WIDE := 1.1     # anything less is ajar, and gets pushed open first
var pivot: AnimatableBody3D
var w := 0.9
var a := 0.0
var target := 0.0
var lock := ""
var kit: MeshInstance3D
var pad: Node3D
var tw: Tween
func build(wd: Node, o: Dictionary) -> Door:
	var x: Transform3D = o._x; w = float(o.w) - 0.05; var h := float(o.h) - 0.03; lock = o.get("lock", ""); transform = x
	pivot = AnimatableBody3D.new(); pivot.sync_to_physics = false; pivot.collision_layer = 1; pivot.position = Vector3(-w * 0.5, 0.012, 0.0); add_child(pivot); kit = MeshInstance3D.new(); kit.mesh = Kit.mesh(o.get("door", "door_white")); var b := kit.mesh.get_aabb(); kit.scale = Vector3(w / 0.9, h / (b.size.y + minf(b.position.y, 0.0)), 1); kit.gi_mode = GeometryInstance3D.GI_MODE_DISABLED; pivot.add_child(kit)
	var cs := CollisionShape3D.new(); var bx := BoxShape3D.new(); bx.size = Vector3(w, h, 0.045); cs.shape = bx; cs.position = Vector3(w * 0.5, h * 0.5, 0); pivot.add_child(cs)
	if lock.begins_with("code_"): pad = Kit.inst("padlock"); pivot.add_child(pad); pad.position = Vector3(w - 0.05, 1.02, 0.06); pad.scale = Vector3.ONE * 1.25
	spread = 0.24; setup(wd, o.id, o); a = float(o.get("ajar", 0.0)); var s := st()
	if not s.is_empty(): apply_state(s, s, true)
	else: target = a; pivot.rotation.y = -a
	return self
func point() -> Vector3: return pivot.global_transform * Vector3(w - 0.08, 0.96, 0.0) if pivot else global_position
func lit_nodes() -> Array: return [kit] + (pad.find_children("*", "MeshInstance3D", true, false) if pad and pad.visible else [])
func open_side(p: Node3D) -> float: return signf(to_local(p.global_position).z)     # +1 = on the +z side
func locked() -> bool: return lock != "" and not st().get("unlocked", false)
func _bolt_side(p: Node3D) -> bool: return open_side(p) == float(def.get("bolt_side", 1))
func verb(p: Player) -> String:
	if p.carry: return ""
	if not locked(): return "Close" if absf(target) > WIDE else "Open"
	if lock == "sealed": return "Try the door"
	if lock.begins_with("key_"): return "Unlock" if World.has_key(lock) else "Try the door"
	if lock.begins_with("bolt_"): return "Slide the bolt" if _bolt_side(p) else "Try the door"
	return "Turn the dials"
func use(p: Player) -> void:
	if locked():
		if lock.begins_with("code_"): p.hud.dial(self); return
		if lock.begins_with("key_") and World.has_key(lock) or lock.begins_with("bolt_") and _bolt_side(p): World.act(id, "unlock", {}, p.pid); return
		World.event("sound", {"n": "door_locked", "p": point(), "db": -5.0})
		Game.say("Painted shut, and nailed across the outside. Someone wanted this to stay closed." if lock == "sealed" else "Bolted from the other side." if lock.begins_with("bolt_") else "Locked. An old rim lock; there will be a key." , p.pid); return
	World.act(id, "swing", {"side": open_side(p)}, p.pid)
func try_code(c: String, p: Player) -> bool:
	if c != str(def.get("code", "")): return false
	World.act(id, "unlock", {"code": c}, p.pid); return true
func handle(act: String, args: Dictionary, _pid: int) -> Dictionary:
	match act:
		"unlock":
			if lock.begins_with("code_") and args.get("code", "") != str(def.get("code", "")): return {}
			if lock.begins_with("key_") and not World.has_key(lock): return {}
			return {"unlocked": true}
		"swing": return {"open": 0.0} if absf(target) > WIDE else {"open": -1.62 * float(args.get("side", 1.0))} if not locked() else {}
	return {}
func apply_state(s: Dictionary, patch: Dictionary, instant: bool) -> void:
	if patch.has("unlocked"):
		if pad: pad.visible = false
		if not instant: sound({"k": "key_turn", "b": "bolt_slide", "c": "padlock_open"}.get(lock.left(1), "key_turn"), -2.0)
	if patch.has("open"):
		target = float(s.open); if tw: tw.kill()
		if instant or not is_inside_tree(): a = target; pivot.rotation.y = -a; return
		var opening := absf(target) > absf(a); sound("door_open" if opening else "door_close", -5.0, randf_range(0.85, 1.1)); tw = create_tween().set_process_mode(Tween.TWEEN_PROCESS_PHYSICS); tw.tween_method(func(v: float): a = v; pivot.rotation.y = -v, a, target, absf(target - a) * (0.75 if opening else 0.5) + 0.15).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN_OUT)
