class_name Misc
## Small one-purpose things.
class Seat extends Interactable:
	func build(wd: Node, d: Dictionary) -> Seat: spread = 0.3; reach = 1.7; setup(wd, "", d); return self
	func point() -> Vector3: return global_transform * Vector3(0, float(def.get("h", 0.46)) + 0.05, 0.05)
	func verb(p: Player) -> String: return "Sit" if p.mode == Player.M.WALK and p.stance == "stand" and p.carry == "" and not world.players().any(func(q): return q.seat == self) else ""
	func use(p: Player) -> void: p.sit(self, Transform3D(Basis(Vector3.UP, global_rotation.y + PI), global_transform * Vector3(0, float(def.get("h", 0.46)) - 0.47, 0.10)))
class Look extends Interactable:
	func build(wd: Node, d: Dictionary) -> Look: spread = 0.28; setup(wd, "", d); return self
	func verb(_p: Player) -> String: return def.verb
	func use(p: Player) -> void: Game.say(def.say, p.pid)
class Piano extends Interactable:
	func build(wd: Node, d: Dictionary) -> Piano: spread = 0.35; setup(wd, "", d); return self
	func point() -> Vector3: return global_transform * Vector3(0, 0.74, 0.30)
	func verb(_p: Player) -> String: return "Press a key"
	func use(_p: Player) -> void: World.event("sound", {"n": "piano", "p": point(), "db": 0.0, "pitch": [0.67, 0.75, 0.84, 1.0, 1.12].pick_random()})
class Lamp extends Interactable:
	## The tower lamp. Lighting it is the last thing you do in the house.
	var glow: OmniLight3D
	var flame: MeshInstance3D
	func build(wd: Node, d: Dictionary) -> Lamp:
		var m := Kit.inst("vintage_oil_lamp"); add_child(m); glow = OmniLight3D.new(); glow.light_color = Color(1.0, 0.62, 0.28); glow.omni_range = 7.5; glow.light_energy = 0.0; glow.shadow_enabled = true; glow.position.y = 0.52; add_child(glow); flame = MeshInstance3D.new(); var s := SphereMesh.new(); s.radius = 0.012; s.height = 0.06; flame.mesh = s; var fm := StandardMaterial3D.new(); fm.emission_enabled = true; fm.emission = Color(1, 0.6, 0.2); fm.emission_energy_multiplier = 9.0; fm.albedo_color = Color.BLACK; flame.material_override = fm; flame.position.y = 0.46; flame.visible = false; add_child(flame); spread = 0.25; setup(wd, d.id, d); return self
	func point() -> Vector3: return global_position + Vector3.UP * 0.35
	func verb(_p: Player) -> String: return "Light the lamp" if not st().get("lit", false) else ""
	func hold_time(_p: Player) -> float: return 1.2
	func use(p: Player) -> void: World.act(id, "light", {}, p.pid)
	func handle(a: String, _b: Dictionary, _c: int) -> Dictionary: return {"lit": true} if a == "light" else {}
	func apply_state(s: Dictionary, _p: Dictionary, instant: bool) -> void:
		if not s.get("lit", false): return
		flame.visible = true
		if instant: glow.light_energy = 1.5
		else: sound("match_lamp", 0.0); create_tween().tween_property(glow, "light_energy", 1.5, 3.0).set_delay(1.4); if world: world.lamp_lit.emit()
	func _process(_dt: float) -> void: if flame.visible: glow.position.x = sin(Time.get_ticks_msec() * 0.011) * 0.004; flame.scale.y = 1.0 + 0.10 * sin(Time.get_ticks_msec() * 0.017)
class Station extends Interactable:
	## Opens a full-screen panel (wardrobe, packing shelf, corkboard, trunk, phone).
	func build(wd: Node, d: Dictionary) -> Station: spread = float(d.get("spread", 0.5)); reach = 2.6; setup(wd, "", d); return self
	func point() -> Vector3: return global_position + Vector3.UP * float(def.get("h", 1.2))
	func verb(_p: Player) -> String: return def.verb
	func hold_time(_p: Player) -> float: return float(def.get("hold", 0.0))
	## a station is an invisible spot; what lights up is the furniture it belongs to
	func lit_nodes() -> Array:
		var best: Node3D = null; var bd := 4.0
		for n in world.props.b.props_root.get_children(): if n.get_meta("def", {}).get("m", "") == def.get("of", "-"): var d: float = n.global_position.distance_to(global_position); if d < bd: bd = d; best = n
		if best == null: return []
		var o := best.find_children("*", "MeshInstance3D", true, false); if best is MeshInstance3D: o.append(best)
		return o
	func use(p: Player) -> void: world.session.station(def.station, p)
class Safe extends Interactable:
	var door: Node3D
	func build(wd: Node, d: Dictionary) -> Safe: add_child(Kit.inst("strongbox")); door = Kit.inst("strongbox_door"); add_child(door); door.position = Vector3(-0.26, 0.06, 0.27); spread = 0.35; setup(wd, d.id, d); return self
	func point() -> Vector3: return global_transform * Vector3(0.16, 0.45, 0.32)
	func verb(_p: Player) -> String: return "Open the strongbox" if not st().get("open", false) else ""
	func use(p: Player) -> void: World.act(id, "open", {}, p.pid)
	func handle(a: String, _b: Dictionary, _c: int) -> Dictionary: return {"open": true} if a == "open" else {}
	func apply_state(s: Dictionary, _p: Dictionary, instant: bool) -> void:
		if not s.get("open", false): return
		if instant: door.rotation.y = -1.9
		else: sound("bolt_slide"); sound("door_open", -8.0, 0.7); create_tween().tween_property(door, "rotation:y", -1.9, 1.4).set_trans(Tween.TRANS_QUAD)
class Placed extends Interactable:
	## All loose gear left standing around (LED panel). One world entry holds every item.
	var nodes := {}
	class One extends Interactable:
		var owner_: Placed
		var key := ""
		func point() -> Vector3: return global_position + Vector3.UP * 0.9
		func verb(_p: Player) -> String: return "Pack up the light"
		func use(p: Player) -> void: p.take("panel_light"); World.act("placed", "take", {"k": key}, p.pid)
	func build(wd: Node) -> Placed: setup(wd, "placed"); return self
	func handle(a: String, g: Dictionary, pid: int) -> Dictionary:
		if a == "put": return {"i": {"%d_%d" % [pid, Time.get_ticks_msec()]: {"p": var_to_str(g.p), "y": g.y, "t": g.t}}}
		if a == "take": return {"i": {g.k: null}}
		return {}
	func apply_state(s: Dictionary, _p: Dictionary, instant: bool) -> void:
		var it: Dictionary = s.get("i", {})
		for k in nodes.keys(): if not it.has(k): nodes[k].queue_free(); nodes.erase(k)
		for k in it:
			if nodes.has(k): continue
			var o := One.new(); o.key = k; o.world = world; o.spread = 0.4; add_child(o); o.global_position = str_to_var(it[k].p); o.rotation.y = float(it[k].y); o.add_child(Kit.inst("panel_light")); nodes[k] = o
			var l := SpotLight3D.new(); l.name = "beam"; l.position = Vector3(0, 1.30, -0.05); l.rotation.x = float(it[k].t); l.spot_angle = 62.0; l.spot_range = 11.0; l.light_energy = 4.5; l.light_color = Color(0.95, 0.97, 1.0); l.shadow_enabled = true; l.add_to_group("beam"); o.add_child(l); if not instant: o.sound("torch_click")
class Buddy extends Interactable:
	## Rides on each explorer so a partner can help them.
	var who: Player
	func build(wd: Node, p: Player) -> Buddy: who = p; spread = 0.45; reach = 2.0; world = wd; return self
	func point() -> Vector3: return who.global_position + Vector3.UP * (0.35 if who.mode == Player.M.DOWN else 1.15)
	func verb(p: Player) -> String:
		if p == who: return ""
		if who.mode == Player.M.DOWN: return "Help them up"
		return "Patch them up" if who.health < 60.0 and p.has("first_aid") else ""
	func hold_time(_p: Player) -> float: return 2.5
	func use(p: Player) -> void:
		var kit := p.has("first_aid"); if kit: p.drop("first_aid")
		World.event("revive", {"pid": who.pid, "kit": kit})
