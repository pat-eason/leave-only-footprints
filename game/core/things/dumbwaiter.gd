class_name Dumbwaiter
extends Interactable
## One car, one rope, three hatches. Rides one person; the rope is hauled from the kitchen or, if you are light, from inside.
var car: Node3D
var wheel: Node3D
const FALL := 0.1535   # wheel radius: how far each side of the rope hangs from the middle
var ys := []          # car floor height per stop
var pos := 1.0        # smoothed position in stops
var snd: AudioStreamPlayer3D
var hatches: Array[Interactable] = []
var acc := 0.0
class Hatch extends Interactable:
	var dw: Dumbwaiter
	var stop := 0
	func here() -> bool: return absf(float(dw.st().get("at", 1.0)) - stop) < 0.04
	func point() -> Vector3: return global_position
	func verb(p: Player) -> String:
		if p.mode == Player.M.RIDE: return "Climb out" if here() and int(dw.st().get("rider", 0)) == p.pid else ""
		if p.carry or int(dw.st().get("rider", 0)): return ""
		return ("Climb into the dumbwaiter" if here() else "Call the car") if p.stance != "crawl" else ""
	func use(p: Player) -> void:
		if p.mode == Player.M.RIDE: dw.leave(p, self); return
		if here(): World.act(dw.id, "ride", {"on": true}, p.pid); p.set_hand("") if p.hand else null; p.mode = Player.M.RIDE; p.ladder = dw.car; p.set_stance("crawl"); p.yaw = global_rotation.y + PI; Game.say("Tight. " + ("Hold %s to pull yourself up on the rope." % p.inp.glyph("jump") if p.gear_kg() <= dw.LIGHT else "Too heavy to haul yourself. Someone has to work the rope."), p.pid)
		else: World.act(dw.id, "call", {"to": stop}, p.pid)
const LIGHT := 6.5
func build(wd: Node, d: Dictionary) -> Dumbwaiter:
	ys = d.ys; position = Vector3(d.rope[0], d.rope[1], d.rope[2]); rotation.y = deg_to_rad(float(d.get("yaw", 0))); spread = 0.26; car = Kit.inst("dumbwaiter_car"); wd.builder.actors.add_child(car); car.global_position = Vector3(d.at[0], ys[1], d.at[1]); car.rotation.y = deg_to_rad(float(d.get("car_yaw", 0)))
	for n in ["dw_rope", "dw_hanger", "dw_sheave"]: var k := Kit.inst(n); add_child(k); k.position = {"dw_rope": Vector3.ZERO, "dw_hanger": Vector3(0, 1.25, 0), "dw_sheave": Vector3(0, 1.25, 0.05)}[n]; wheel = k      # an endless rope over a grooved wheel; the last one turns
	setup(wd, d.id, d); snd = Sfx.loop3d("pulley_loop", car, -4.0)
	for i in d.hatches.size(): var h := Hatch.new(); h.dw = self; h.stop = i; h.world = wd; h.spread = 0.42; wd.builder.actors.add_child(h); var x: Transform3D = d.hatches[i]; h.global_transform = Transform3D(x.basis, x * Vector3(0, 0.45, 0)); hatches.append(h)
	return self
func rider() -> int: return int(st().get("rider", 0))
func verb(p: Player) -> String: return "Haul the rope " + ("down" if float(st().get("dir", 1.0)) < 0.0 else "up") if p.mode == Player.M.WALK and p.carry == "" else ""
func holds(_p: Player) -> bool: return true
func busy_text(_p: Player) -> String: return "Keep hauling"
func progress() -> float: return clampf(pos / 2.0, 0.0, 1.0)
func lit_nodes() -> Array: return find_children("*", "MeshInstance3D", true, false)
func use(p: Player) -> void: p.start_busy(self)
func working(p: Player, dt: float) -> bool:
	var ph := Time.get_ticks_msec() * 0.004; for i in 2: p.grab(i, BodyMod.grip(global_transform * Vector3(FALL, 0.25 + 0.22 * sin(ph + i * PI), 0.085), -global_basis.z + Vector3.UP * 0.7, global_basis.x * (-1.0 if i == 1 else 1.0)), 0.2)
	p.exertion(dt * (3.0 if rider() else 1.0) * p.burden() * (0.7 if p.has("gloves") else 1.0)); acc += dt; if acc > 0.2: World.act(id, "haul", {"d": acc}, p.pid); acc = 0.0
	return p.stamina > 1.0
func done(p: Player) -> void: World.act(id, "rest", {}, p.pid)
func leave(p: Player, h: Hatch) -> void: World.act(id, "ride", {"on": false}, p.pid); var o := h.global_transform * Vector3(0, -0.95, 0.62); p.mode = Player.M.WALK; p.ladder = null; p.start_clamber(Vector3(o.x, roundf_floor(o.y), o.z), h.global_position, h.global_basis.z, "crouch")
func roundf_floor(y: float) -> float:
	for l in world.def.levels: if absf(float(l.y) - y) < 0.7: return float(l.y)
	return y
func handle(a: String, args: Dictionary, pid: int) -> Dictionary:
	var at := float(st().get("at", 1.0)); var dir := float(st().get("dir", 1.0))
	match a:
		"ride": return {"rider": pid if args.on else 0} if args.on == false or rider() == 0 else {}
		"haul": var n := clampf(at + dir * clampf(float(args.d), 0, 0.5) * 0.24, 0.0, 2.0); return {"at": n, "mv": true}
		"self": var n := clampf(at + float(args.dir) * clampf(float(args.d), 0, 0.5) * 0.13, 0.0, 2.0); return {"at": n, "mv": true}
		"call": return {"at": float(args.to), "mv": true} if rider() == 0 else {}
		"rest": 
			var o := {"mv": false}; for s in 3: if absf(at - s) < 0.12: o["at"] = float(s)
			if at >= 1.98: o["dir"] = -1.0
			elif at <= 0.02: o["dir"] = 1.0
			elif absf(at - 1.0) < 0.12: o["dir"] = 1.0 if rider() else -dir
			return o
	return {}
func _physics_process(dt: float) -> void:
	var at := float(st().get("at", 1.0)); var was := pos; pos = move_toward(pos, at, dt * (0.32 if rider() else 0.7)); var i := int(clampf(floorf(pos), 0, 1)); var y0 := car.global_position.y; car.global_position.y = lerpf(ys[i], ys[i + 1], pos - i); wheel.rotation.z -= (car.global_position.y - y0) / FALL; var mv := absf(pos - was) > 0.0005
	if mv and not snd.playing: snd.play()
	elif not mv and snd.playing: snd.stop()
	for p in world.players():
		if p.local and p.mode == Player.M.RIDE:
			if p.inp.down("jump") or p.inp.down("crouch"):
				if p.gear_kg() > LIGHT:
					if p.inp.just("jump"): Game.say("%.1f kg of gear. You can't lift yourself and that." % p.gear_kg(), p.pid)
				elif p.stamina > 2.0: p.exertion(dt * 7.0); acc += dt; if acc > 0.2: World.act(id, "self", {"d": acc, "dir": 1.0 if p.inp.down("jump") else -1.0}, p.pid); acc = 0.0
			elif p.inp.up("jump") or p.inp.up("crouch"): World.act(id, "rest", {}, p.pid)
