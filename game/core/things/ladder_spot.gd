class_name LadderSpot
extends Interactable
## A place a ladder can stand or a rope can hang. Partners can boost each other here instead.
## def: {id, at:[x,z], y0, y1, yaw (deg, direction you face while climbing), exit:[x,z], rope: bool, boost: bool, fixed: "attic"|"" , name}
var node: Node3D
var kind := ""
func build(wd: Node, d: Dictionary) -> LadderSpot:
	position = Vector3(d.at[0], d.y0, d.at[1]); rotation.y = deg_to_rad(float(d.get("yaw", 0))); spread = 0.42; reach = 2.4; setup(wd, d.id, d); if d.get("fixed", "") == "stand": kind = "stand"; _show(true)
	return self
func foot() -> Vector3: return global_position
func head() -> Vector3: return Vector3(global_position.x, float(def.y1), global_position.z) - global_basis.z * float(def.get("tilt", 0.18))
func exit_top() -> Transform3D: var e := Vector3(def.exit[0], def.y1, def.exit[1]); var d := e - Vector3(global_position.x, def.y1, global_position.z); d = d.normalized() if d.length() > 0.05 else -global_basis.z; return Transform3D(Basis.looking_at(d), e)
func exit_bottom() -> Vector3: return foot() + global_basis.z * 0.45
func _above(p: Node3D) -> bool: return p.global_position.y > float(def.y1) - 0.8
func point() -> Vector3:
	var ey := viewer.eye_pos().y if is_instance_valid(viewer) else global_position.y + 1.5; return foot().lerp(head(), clampf((ey - 0.15 - foot().y) / maxf(head().y - foot().y, 0.1), 0.06, 1.0))
func verb(p: Player) -> String:
	if p.mode == Player.M.LADDER: return ""
	if kind: return "Climb down" if _above(p) else "Climb"
	if p.carry == "ladder_wood" and not _above(p): return "Set the ladder"
	if _above(p):
		if def.get("fixed", "") == "attic": return "Let the ladder down"
		return "Tie off the rope" if def.get("rope", false) and p.has("rope") else ""
	if p.has("scope_ladder"): return "Set up the ladder"
	if def.get("boost", false):
		var by := int(st().get("by", 0)); if by and by != p.pid: return "Step up"
		if Net.roster.size() > 1 and not by: return "Give a boost"
	return "Look up" if def.has("look") else ""
func holds(p: Player) -> bool: return verb(p) == "Give a boost"
func busy_text(_p: Player) -> String: return "Hold steady"
func alt_verb(p: Player) -> String: return "Take it down" if kind in ["scope_ladder", "ladder_wood", "rope"] and p.carry == "" and p.mode == Player.M.WALK else ""
func alt(p: Player) -> void:
	if kind == "ladder_wood": World.act("ladder_wood", "lift", {}, p.pid)
	else: p.take(kind)
	World.act(id, "clear", {}, p.pid)
func use(p: Player) -> void:
	match verb(p):
		"Climb", "Climb down":
			if _above(p): p.global_position = foot().lerp(head(), 0.84) + global_basis.z * 0.34
			p.mount(self)
		"Set the ladder": World.act("ladder_wood", "spot", {"id": id}, p.pid); World.act(id, "place", {"k": "ladder_wood"}, p.pid)
		"Set up the ladder": p.drop("scope_ladder"); World.act(id, "place", {"k": "scope_ladder"}, p.pid)
		"Tie off the rope": p.drop("rope"); World.act(id, "place", {"k": "rope"}, p.pid)
		"Let the ladder down": World.act(id, "place", {"k": "attic"}, p.pid)
		"Give a boost": p.start_busy(self); World.act(id, "boost", {"on": true}, p.pid); Game.say("Hold it. Your partner can step up.", p.pid)
		"Step up": var e := exit_top(); p.start_clamber(e.origin, head(), -e.basis.z, "stand" if p._can_fit(Player.H.stand, e.origin) else "crouch"); p.clamber.d = 1.9
		"Look up": Game.say(def.look, p.pid)
func working(p: Player, dt: float) -> bool:
	var f := -p.global_basis.z; f = p.look_flat(); var c := p.global_position + f * 0.42 + Vector3.UP * 0.78; var s := f.cross(Vector3.UP); for i in 2: p.grab(i, BodyMod.grip(c + s * (0.06 if i == 1 else -0.06), s * (-1.0 if i == 1 else 1.0) + f * 0.6, Vector3.UP), 0.2)
	p.exertion(dt * 0.8); return p.stamina > 1.0
func done(p: Player) -> void: World.act(id, "boost", {"on": false}, p.pid)
func handle(a: String, args: Dictionary, pid: int) -> Dictionary:
	match a:
		"place": return {"kind": args.k} if kind == "" else {}
		"clear": return {"kind": ""}
		"boost": return {"by": pid if args.on else 0}
	return {}
func apply_state(s: Dictionary, patch: Dictionary, instant: bool) -> void:
	if patch.has("kind"): kind = s.kind; _show(instant)
func _show(instant: bool) -> void:
	if node: node.queue_free(); node = null
	if kind == "": return
	var L := foot().distance_to(head()); node = Node3D.new(); add_child(node)
	if kind == "rope":
		var g := Geo.new(); var n := int(L / 0.12); for i in n: g.box(Mats.get_mat("rope"), Transform3D(Basis(Vector3.UP, i * 0.7), Vector3(sin(i * 0.31) * 0.012, (i + 0.5) * L / n, cos(i * 0.27) * 0.012)), Vector3(0.024, L / n + 0.01, 0.024))
		for i in int(L / 0.45): g.box(Mats.get_mat("rope"), Transform3D(Basis(), Vector3(0, 0.4 + i * 0.45, 0)), Vector3(0.055, 0.05, 0.055))
		g.commit(node, "rope", false)
	else: var m := Kit.inst("scope_ladder_open" if kind == "scope_ladder" else "ladder_wood"); node.add_child(m); m.scale.y = (L + (0.35 if kind != "stand" else 0.0)) / 3.2
	var d := global_transform.affine_inverse() * head(); node.rotation.x = atan2(d.z, d.y)
	if not instant: sound("ladder_place", -3.0, 0.85 if kind == "ladder_wood" else 1.0); node.scale = Vector3(1, 0.1, 1); node.create_tween().tween_property(node, "scale:y", 1.0, 0.5).set_trans(Tween.TRANS_QUAD)
