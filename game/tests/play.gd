extends Node
## Drives real players through a stage. godot --path game res://tests/play.tscn -- <script> <outdir>
## Scripts live in tests/play/*.gd as `static func run(t)`; t has helpers below.
var out := ""
var state: Dictionary:
	get: return World.state
var ses: Session
var fails := 0
var checks := 0
func _ready() -> void: _run()
func _run() -> void:
	await get_tree().process_frame; var a := OS.get_cmdline_user_args(); get_tree().current_scene = null; reparent(root) if false else null; out = a[1] if a.size() > 1 else "/tmp"; Game.test_mode = true; Game.load_profile(); DisplayServer.window_set_size(Vector2i(1280, 720)); var s: GDScript = load("res://tests/play/%s.gd" % a[0])
	if s == null or not s.can_instantiate(): print("  FAIL test script does not compile: ", a[0]); get_tree().quit(1); return
	await s.run(self); print("PLAY ", a[0], " done, checks=", checks, " fails=", fails); get_tree().quit(1 if fails else 0)
var root: Window:
	get: return get_tree().root
func start(id: String, two := false, saved := {}) -> void:
	if two: Net.couch()
	else: Net.solo()
	ses = load("res://core/session.tscn").instantiate(); ses.bots = {1: _bot(), 2: _bot()}; ses.setup(id, saved); root.add_child(ses); Game.scene = ses; Game.in_stage = true; if not ses.shown: await ses.ready_to_show
	await wait(0.3)
func _bot() -> PInput: var i := PInput.new(); i.device = 77; return i
func p(i := 1) -> Player: return ses.players[i]
func inp(i := 1) -> Dictionary: return ses.bots[i].fake
func wait(t: float) -> void: await get_tree().create_timer(t).timeout
func check(ok: bool, what: String) -> bool:
	checks += 1
	if ok: print("  ok   ", what)
	else: fails += 1; print("  FAIL ", what)
	return ok
func tap(k: String, i := 1) -> void:
	inp(i)[k] = true; for n in 4: await get_tree().physics_frame
	inp(i)[k] = false; for n in 4: await get_tree().physics_frame
func hold(k: String, t: float, i := 1) -> void: inp(i)[k] = true; await wait(t); inp(i)[k] = false; await get_tree().physics_frame; await get_tree().physics_frame
func look_at(v: Vector3, i := 1) -> void:      # puts the point in the middle of the picture, as a player would: over the shoulder the camera, not the eyes, does the aiming
	for k in (4 if p(i).third else 1):
		var d := v - (p(i).cam.global_position if k > 0 else p(i).eye_pos()); if d.length() < 0.25: break
		p(i).yaw = atan2(-d.x, -d.z); p(i).pitch = atan2(d.y, Vector2(d.x, d.z).length()); for n in 3: await get_tree().physics_frame
func put(x: float, y: float, z: float, i := 1) -> void: p(i).warp(Vector3(x, y, z), p(i).yaw); for n in 3: await get_tree().physics_frame
## walk in straight lines through waypoints, like a player holding forward
func walk(pts: Array, i := 1, lim := 11.0) -> bool:
	for q in pts:
		var t := 0.0; var tgt := Vector2(q[0], q[1])
		while Vector2(p(i).global_position.x, p(i).global_position.z).distance_to(tgt) > 0.22:
			var d := tgt - Vector2(p(i).global_position.x, p(i).global_position.z); p(i).yaw = atan2(-d.x, -d.y); p(i).pitch = -0.1; inp(i)["move"] = Vector2(0, -1); await get_tree().physics_frame; t += 1.0 / 60.0
			if t > lim: inp(i)["move"] = Vector2.ZERO; print("  blocked by ", _blockers(i)); print("  stuck at ", p(i).global_position, " heading ", q, " room ", p(i).room, " mode ", p(i).mode); return false
	inp(i)["move"] = Vector2.ZERO; await get_tree().physics_frame; return true
## look at a thing and press interact; reports what the prompt said
func use(at: Vector3, i := 1, t := 0.0) -> String:
	await look_at(at, i); await wait(0.05); var v := p(i).focus.verb(p(i)) if p(i).focus else "(nothing)"
	if t > 0.0: await hold("interact", t, i)
	else: await tap("interact", i)
	return v
## one real controller button press, through the same path as hardware
func pad(b: int) -> void:
	for on in [true, false]: var e := InputEventJoypadButton.new(); e.button_index = b as JoyButton; e.pressed = on; e.pressure = 1.0 if on else 0.0; Input.parse_input_event(e); await get_tree().process_frame
func thing(id: String) -> Node3D: return World.things[id]
func shot(n: String) -> void:
	if DisplayServer.get_name() == "headless": return
	for k in 3: await get_tree().process_frame
	await RenderingServer.frame_post_draw; root.get_texture().get_image().save_jpg(out + "/" + n + ".jpg", 0.92)

func _blockers(i: int) -> Array:
	var o := []
	for c in p(i).get_slide_collision_count():
		var k := p(i).get_slide_collision(c); if absf(k.get_normal().y) > 0.7: continue
		var n: Node = k.get_collider(); o.append("%s @%s" % [str(n.get_path()).get_slice("Session", 1).right(70), k.get_position().snapped(Vector3.ONE * .01)])
	return o

## push a door open the way a player does; true when it ends up wide open
func open(id: String, i := 1) -> bool:
	var d: Node = thing(id)
	for k in 3:
		if absf(d.target) > 1.1: break
		await use(d.point(), i); await wait(0.25)
	await wait(1.4); return check(absf(d.target) > 1.1, "opened " + id)

## online helpers: wait for a condition; adopt a session the game loaded by itself
func until(f: Callable, lim := 25.0) -> bool:
	var t := 0.0
	while not f.call():
		await get_tree().create_timer(0.1).timeout; t += 0.1
		if t > lim: return false
	return true
func adopt(id: String) -> bool:
	if not await until(func() -> bool: return Game.scene is Session and Game.scene.id == id and Game.scene.shown and Game.scene.players.has(Net.my_pid()), 45.0): return false
	ses = Game.scene; var me: int = Net.my_pid(); ses.bots[me] = _bot(); p(me).inp = ses.bots[me]; await wait(0.3); return true
