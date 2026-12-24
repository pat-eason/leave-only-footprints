class_name LiftPanel
extends Interactable
## Counterweighted panel that only stays up while somebody holds it, unless it is wedged or pinned from inside.
var body: AnimatableBody3D
var h := 1.0
var up := 0.0
var holders := {}
func build(wd: Node, o: Dictionary) -> LiftPanel:
	transform = o._x; h = float(o.h); body = AnimatableBody3D.new(); body.sync_to_physics = false; body.collision_layer = 1; add_child(body); var g := Geo.new(); var n := maxi(3, int(float(o.w) / 0.17)); var pw := (float(o.w) - 0.03) / n; var m := Mats.get_mat("wood_old")
	for i in n: g.box(m, Transform3D(Basis(), Vector3((i + 0.5) * pw - float(o.w) * 0.5 + 0.015, h * 0.5, 0.0)), Vector3(pw - 0.006, h - 0.02, 0.03))
	for y in [0.16, h - 0.16]: g.box(Mats.get_mat("wood_beam"), Transform3D(Basis(), Vector3(0, y, 0.03)), Vector3(float(o.w) - 0.08, 0.10, 0.03))
	g.box(Mats.get_mat("iron"), Transform3D(Basis(), Vector3(0, 0.28, 0.06)), Vector3(0.16, 0.03, 0.03)); g.commit(body, "panel", false); var cs := CollisionShape3D.new(); var b := BoxShape3D.new(); b.size = Vector3(o.w, h, 0.06); cs.shape = b; cs.position.y = h * 0.5; body.add_child(cs); spread = 0.4; setup(wd, o.id, o); return self
func point() -> Vector3: return global_transform * Vector3(0, 0.45 + up * 0.55, 0.05)
func outside(p: Node3D) -> bool: return to_local(p.global_position).z * float(def.get("out", 1)) > 0.0
func fixed() -> bool: return st().get("pinned", false) or st().get("wedged", false)
func verb(p: Player) -> String:
	if st().get("pinned", false) or p.carry: return ""
	if st().get("wedged", false): return "Take the wedge back" if not outside(p) or p.stance == "stand" else ""
	if not outside(p): return "Set the pin" 
	return "Lift the panel"
func holds(p: Player) -> bool: return not fixed() and outside(p)
func busy_text(_p: Player) -> String: return "Hold it up"
func alt_verb(p: Player) -> String: return "Kick the wedge under" if p.busy == self and p.has("wedge") else ""
func use(p: Player) -> void:
	if st().get("wedged", false): World.act(id, "unwedge", {}, p.pid); p.take("wedge"); return
	if not outside(p): World.act(id, "pin", {}, p.pid); Game.say("A steel pin on a chain, right where you'd reach for it. The panel was meant to open from in here.", p.pid); return
	p.start_busy(self); World.act(id, "hold", {"on": true}, p.pid)
func working(p: Player, dt: float) -> bool:
	var g := global_transform * Vector3(0, 0.30 + up * h * 0.9, 0.09 * float(def.get("out", 1))); var f := -global_basis.z * float(def.get("out", 1))
	for i in 2: p.grab(i, BodyMod.grip(g + global_basis.x * (0.16 if i == 0 else -0.16), f + Vector3.UP * 0.4, Vector3.UP + f * 0.3), 0.2)
	p.exertion(dt * 1.1 * p.burden())
	if p.inp.just("alt") and p.has("wedge"): World.act(id, "wedge", {}, p.pid); p.drop("wedge"); return false
	return p.stamina > 1.0
func done(p: Player) -> void: World.act(id, "hold", {"on": false}, p.pid)
func handle(a: String, args: Dictionary, pid: int) -> Dictionary:
	match a:
		"hold": return {"by": {str(pid): true if args.on else null}}
		"pin": return {"pinned": true}
		"wedge": return {"wedged": true}
		"unwedge": return {"wedged": false}
	return {}
func apply_state(_s: Dictionary, patch: Dictionary, instant: bool) -> void:
	if not instant and (patch.has("by") or patch.has("pinned")): sound("panel_slide" if patch.has("by") else "bolt_slide", -6.0)
	if instant and fixed(): up = 1.0
func _physics_process(dt: float) -> void:
	var on: bool = fixed() or not st().get("by", {}).is_empty(); up = move_toward(up, 1.0 if on else 0.0, dt * (0.9 if on else 1.6)); body.position.y = smoothstep(0, 1, up) * (h - 0.05)
