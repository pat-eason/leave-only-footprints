class_name WoodLadder
extends Interactable
## The house's own ladder: heavy, two-handed, always available as the slow way round.
var node: Node3D
func build(wd: Node, d: Dictionary) -> WoodLadder:
	node = Kit.inst("ladder_wood"); add_child(node); spread = 0.4; kg = 11.0; _rest(Vector3(d.p[0], d.p[1], d.p[2]), deg_to_rad(float(d.get("yaw", 0))), true); setup(wd, d.id, d); return self
func _rest(p: Vector3, y: float, lean: bool) -> void:
	global_position = p; global_basis = Basis(Vector3.UP, y) * Basis(Vector3.RIGHT, -0.16 if lean else PI / 2)
	if not lean: global_position.y += 0.05
func point() -> Vector3: return node.global_transform * Vector3(0, 1.25, 0)
func verb(p: Player) -> String: return "Carry the ladder (11 kg)" if st().get("held", 0) == 0 and not st().get("spot", "") and p.carry == "" and p.stance == "stand" else ""
func use(p: Player) -> void: World.act(id, "lift", {}, p.pid)
func handle(a: String, args: Dictionary, pid: int) -> Dictionary:
	match a:
		"lift": return {"held": pid, "spot": ""}
		"drop": return {"held": 0, "p": args.p, "y": args.y} if st().get("held", 0) == pid else {}
		"spot": return {"held": 0, "spot": args.id}
	return {}
func apply_state(s: Dictionary, _patch: Dictionary, instant: bool) -> void:
	node.visible = s.get("spot", "") == ""; var h := int(s.get("held", 0))
	for q in (world.players() if world else []): if q.local: q.carry = id if q.pid == h else ("" if q.carry == id else q.carry); if q.pid == h: q.set_hand("") if q.hand else null
	if h == 0 and s.has("p") and node.visible: var p = s.p; _rest(p if p is Vector3 else str_to_var("Vector3" + str(p)), float(s.y) + PI / 2, false)
	if not instant: sound("ladder_place" if h == 0 else "cloth", -8.0, 0.8)
