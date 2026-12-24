class_name Sluice
extends Interactable
## Hand crank that drains the cellar. Needs its handle.
var handle_node: Node3D
var turn := 0.0
var snd: AudioStreamPlayer3D
var drain: AudioStreamPlayer3D
var last := 0.0
func build(wd: Node, d: Dictionary) -> Sluice:
	add_child(Kit.inst("crank_box")); handle_node = Kit.inst("crank_handle"); add_child(handle_node); handle_node.position = Vector3(0, 0, 0.13); handle_node.visible = false; spread = 0.3; setup(wd, d.id, d); snd = Sfx.loop3d("crank_loop", self, -6.0); drain = Sfx.loop3d("drain_loop", self, -4.0); drain.position = Vector3(1.5, -2.6, 2.0); return self
func amount() -> float: return float(st().get("n", 0.0))
func verb(_p: Player) -> String:
	if amount() >= 1.0: return ""
	if not st().get("fitted", false): return "Fit the crank handle" if World.has_key("crank_handle") else "Look at the crank box"
	return "Turn the crank"
func holds(_p: Player) -> bool: return bool(st().get("fitted", false)) and amount() < 1.0
func busy_text(_p: Player) -> String: return "Keep turning, the cellar is draining"
func progress() -> float: return amount()
func use(p: Player) -> void:
	if not st().get("fitted", false):
		if World.has_key("crank_handle"): World.act(id, "fit", {}, p.pid)
		else: Game.say("CELLAR SLUICE, cast into the lid. A square drive shaft and no handle.", p.pid)
		return
	p.start_busy(self)
func working(p: Player, dt: float) -> bool:
	turn += dt * 3.4; p.exertion(dt * 3.4 * p.burden() * (0.7 if p.has("gloves") else 1.0)); var h := handle_node.global_transform * Vector3(0, 0.24, 0.12); p.grab(1, BodyMod.grip(h, -global_basis.z + Vector3.UP * 0.1, Vector3.DOWN), 0.2); p.inp.rumble(0.1, 0.0, 0.1)
	last += dt; if last > 0.25: World.act(id, "turn", {"d": last}, p.pid); last = 0.0
	return p.stamina > 1.0 and amount() < 1.0
func handle(a: String, args: Dictionary, _pid: int) -> Dictionary:
	if a == "fit" and World.has_key("crank_handle"): return {"fitted": true}
	if a == "turn" and st().get("fitted", false): return {"n": minf(amount() + clampf(float(args.d), 0, 0.5) / 9.0, 1.0)}
	return {}
var spin := 0.0
func apply_state(s: Dictionary, patch: Dictionary, instant: bool) -> void:
	handle_node.visible = s.get("fitted", false); if patch.has("fitted") and not instant: sound("bolt_slide")
	if patch.has("n"): spin = 0.4; if world: world.set_water(1.0 - float(s.n), instant)
func _process(dt: float) -> void:
	spin = maxf(spin - dt, 0.0); if spin > 0.0: handle_node.rotation.z -= dt * 3.4
	if spin > 0.0 and not snd.playing: snd.play()
	elif spin <= 0.0 and snd.playing: snd.stop()
	var dr: bool = world != null and world.draining(); if dr and not drain.playing: drain.play()
	elif not dr and drain.playing: drain.stop()
