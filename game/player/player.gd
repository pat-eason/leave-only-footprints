class_name Player
extends CharacterBody3D
## One explorer. Local players read a PInput; remote ones follow synced state through the same rig.
enum M {WALK, LADDER, CLAMBER, BUSY, SEAT, RIDE, DOWN, INSPECT}
const H := {"stand": 1.74, "crouch": 1.12, "crawl": 0.56}
const EYE := {"stand": 1.62, "crouch": 1.02, "crawl": 0.40}
var pid := 1
var session: Node
var local := false
var inp: PInput
var rig: Rig
var cam: Camera3D
var hud: Control
var shape: CollisionShape3D
var cap: CapsuleShape3D
var mode := M.WALK
var stance := "stand"
var yaw := 0.0
var pitch := 0.0
var body_yaw := 0.0
var eye := 1.62
var third := false
var aim := 0.0                  # 0..1 camera raised
var hand := ""                  # "", flashlight, camera, map
var lamp_on := false
var torch_on := false
var battery := {"lamp": 1.0, "torch": 1.0}
var stamina := 100.0
var fatigue := 0.0
var health := 100.0
var info := {"look": {}, "load": {}}
var carry := ""                 # id of a two-handed thing (the wooden ladder)
var focus: Interactable
var busy: Interactable
var hold_t := 0.0
var ladder: Node3D
var ladder_t := 0.0
var seat: Interactable
var fall_from := -INF
var air := 0.0
var speed_now := 0.0
var step_d := 0.0
var lean := Vector2.ZERO
var bob := 0.0
var shake := 0.0
var water := 0.0                # depth at the feet
var room := ""
var level := ""
var lamp: SpotLight3D
var torch: SpotLight3D
var bounce: OmniLight3D       # what the beam throws back off whatever it hits
var gloom := 0.0              # 0 = can see where you are putting your feet, 1 = cannot
var trip_t := 0.0
var fill: OmniLight3D
var grabs := [null, null]       # world Transform3D per hand while touching something
var grab_t := [0.0, 0.0]
var net_t := 0.0
var net_to := {}
var clamber := {}
var wipe := 0.0
var down_t := 0.0
var exert := 0.0                # recent effort, drives breathing
var cough_t := 25.0
var breath: AudioStreamPlayer3D
var heart: AudioStreamPlayer3D
var vel_flat := Vector3.ZERO
var dyn_yaw := 0.0
var zoom := 1.0
var spawn_x := Transform3D()
var map_up := 0.0               # the board comes up a little while you draw
var running := false            # sprint is a toggle on a pad, a hold on a keyboard
var was_panel := false
var boom := 1.3                 # current third-person camera distance
var over := 0.0                 # 0..1, how far the camera has moved in to look at something in the hands
var braced := [0.0, 0.0]        # seconds each palm has been on a wall
var beat_t := 0.0
var mirror := 0.0               # wardrobe camera, 0..1
var mirror_yaw := 0.0
var mirror_dir := 0.0
## stand so the wardrobe camera has the clearest view back at you
func face_mirror() -> void:
	mirror = 1.0; mirror_yaw = 0.0; var sp := get_world_3d().direct_space_state; var best := -1.0; var o := global_position + Vector3.UP * 1.15
	for k in 16:
		var c := body_yaw + PI + k * TAU / 16.0; var bz := Basis(Vector3.UP, c); var h := sp.intersect_ray(PhysicsRayQueryParameters3D.create(o, o + bz.z * 2.6 - bz.x * 0.5, 1)); var L := 2.6 if not h else o.distance_to(h.position)
		if L > best + 0.05: best = L; mirror_dir = c
func setup(p: int, s: Node, is_local: bool) -> void:
	pid = p; session = s; local = is_local; name = "P%d" % p; collision_layer = 2; collision_mask = 1 | 16; floor_max_angle = deg_to_rad(52); floor_snap_length = 0.28; safe_margin = 0.01
	cap = CapsuleShape3D.new(); cap.radius = 0.23; cap.height = H.stand; shape = CollisionShape3D.new(); shape.shape = cap; shape.position.y = cap.height * 0.5; add_child(shape)
	rig = Rig.new(); rig.top_level = true; rig.physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF; add_child(rig); third = Settings.v.third
	lamp = _spot(14.0, 46.0, 3.2, Color(0.90, 0.95, 1.0)); torch = _spot(26.0, 40.0, 14.0, Color(1.0, 0.94, 0.84)); breath = Sfx.loop3d("breath_tired", self, -60.0); breath.position.y = 1.5; heart = Sfx.loop3d("heartbeat", self, -60.0)
	if local: _camera()
func _spot(r: float, a: float, e: float, c: Color) -> SpotLight3D:
	var l := SpotLight3D.new(); l.spot_range = r; l.spot_angle = a; l.spot_angle_attenuation = 0.7; l.light_energy = e; l.light_color = c; l.shadow_enabled = true; l.light_cull_mask = 0xFFFFFFFF & ~Rig.body_layer(pid); l.shadow_caster_mask = l.light_cull_mask & ~(1 << (10 + pid)); l.visible = false; l.top_level = true; l.light_projector = load("res://assets/generated/beam.png") if ResourceLoader.exists("res://assets/generated/beam.png") else null
	l.light_volumetric_fog_energy = 1.4; l.light_indirect_energy = 1.6; l.shadow_bias = 0.03; l.shadow_normal_bias = 1.0; l.light_size = 0.02; l.physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF; l.distance_fade_enabled = false; l.add_to_group("beam"); add_child(l); return l
func _camera() -> void:
	cam = Camera3D.new(); cam.top_level = true; cam.near = 0.04; cam.far = 260.0; cam.fov = Settings.vfov(); cam.physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF; cam.keep_aspect = Camera3D.KEEP_HEIGHT; cam.attributes = session.world.cam_attributes(); session.cam_parent(pid).add_child(cam); cam.current = true
	fill = OmniLight3D.new(); fill.omni_range = 1.1; fill.light_energy = 0.0; fill.light_color = Color(1, 0.96, 0.9); fill.position = Vector3(0.25, 0.25, 0.1); cam.add_child(fill)
func dress(i: Dictionary) -> void: info = i; rig.build(i.look, i["load"], pid); if hand: rig.hold(hand_model())
func hand_model() -> String: return {"camera": "mirrorless" if has("mirrorless") else "phone", "map": "map_board"}.get(hand, hand)
func has(g: String) -> bool:
	var l: Dictionary = info["load"]; return int(l.get("pack", {}).get(g, 0)) > 0 or g in [l.get("lamp", ""), l.get("hat", ""), l.get("face", ""), l.get("feet", ""), l.get("hands", "")]
func take(g: String) -> void: info["load"].pack[g] = int(info["load"].pack.get(g, 0)) + 1; _loaded()
func drop(g: String) -> void:
	var pk: Dictionary = info["load"].pack; pk[g] = int(pk.get(g, 0)) - 1; if pk[g] <= 0: pk.erase(g)
	_loaded()
func _loaded() -> void: rig.wear(info["load"]); if Net.online and local: Net.roster[pid] = info; Net._info.rpc(pid, info)
func gear_kg() -> float: return Game.weight(info["load"], info.look) + (World.things[carry].kg if carry and World.things.has(carry) else 0.0)
func load_kg() -> float: return Game.BODY_KG + gear_kg()
func burden() -> float: return 1.0 + maxf(gear_kg() - 5.0, 0.0) / 14.0
func eye_pos() -> Vector3: return global_position + Vector3.UP * eye
func look_dir() -> Vector3: return Vector3(-sin(yaw) * cos(pitch), sin(pitch), -cos(yaw) * cos(pitch))
func view_x() -> Transform3D: return cam.global_transform if cam and not third else Transform3D(Basis.from_euler(Vector3(pitch, yaw, 0)), rig.global_position + Vector3.UP * eye)
func warp(x: Vector3, y := 0.0) -> void: global_position = x; yaw = y; body_yaw = y; velocity = Vector3.ZERO; reset_physics_interpolation(); fall_from = -INF; mode = M.WALK
func _unhandled_input(e: InputEvent) -> void: if local and inp: inp.event(e)
# ------------------------------------------------------------------ simulation
func _physics_process(dt: float) -> void:
	if session == null: return
	if not local: _remote(dt); return
	inp.poll(dt); var panel := Game.blocked(pid)
	if was_panel and not panel: inp.swallow()      # the press that closed a menu must not also jump or crouch
	was_panel = panel
	var frozen = panel or (hud and hud.captures())
	_status(dt); _where()
	if not frozen: _look(dt); _hands(dt)
	elif not panel and hud: hud.drive(inp, dt)
	if panel and mode != M.DOWN and mode != M.RIDE: _walk(dt, Vector2.ZERO, false); return _post(dt)
	var mv := inp.move() if not frozen else Vector2.ZERO
	match mode:
		M.WALK: _walk(dt, mv, not frozen)
		M.LADDER: _on_ladder(dt, mv)
		M.CLAMBER: _clambering(dt)
		M.BUSY: _busy(dt)
		M.SEAT: if mv.length() > 0.5 or inp.just("jump") or (inp.just("interact") and hold_t <= 0.0): stand_up()
		M.RIDE: if ladder: global_position = ladder.global_position
		M.DOWN: _down(dt)
		M.INSPECT: _walk(dt, Vector2.ZERO, false)
	hold_t = maxf(hold_t - dt, 0.0) if mode == M.SEAT else hold_t
	if mode in [M.WALK, M.SEAT, M.RIDE] and not frozen: _interact(dt)
	_post(dt)
func _post(dt: float) -> void:
	net_t -= dt
	if Net.online and session.peer_ready and net_t <= 0.0: net_t = 0.045; _sync.rpc(_pack())
	if global_position.y < -14.0: warp(spawn_x.origin, spawn_x.basis.get_euler().y)
func _look(dt: float) -> void:
	var l := inp.look(dt) * lerpf(1.0, 0.45 / zoom, aim)
	if hand == "map" and aim > 0.6: session.pencil_move(self, l * 1.6); return
	yaw = wrapf(yaw - l.x, -PI, PI); pitch = clampf(pitch - l.y, -1.45, 1.42); lean = lean.lerp(l / maxf(dt, 0.001) * 0.012, 1.0 - exp(-9.0 * dt))
	if mode == M.LADDER and ladder: var f: float = ladder.global_rotation.y; yaw = f + clampf(wrapf(yaw - f, -PI, PI), -1.5, 1.5)
	if inp.just("view"): set_third(not third)
func set_third(on: bool) -> void:
	third = on; Settings.v.third = on; boom = 0.5
	if not Game.test_mode: Settings.save()
func _can_fit(h: float, at := global_position) -> bool:
	var q := PhysicsShapeQueryParameters3D.new(); var c := CapsuleShape3D.new(); c.radius = 0.20; c.height = maxf(h - 0.06, 0.41); q.shape = c; q.transform = Transform3D(Basis(), at + Vector3.UP * (h * 0.5 + 0.05)); q.collision_mask = 1; q.exclude = [get_rid()]; return get_world_3d().direct_space_state.intersect_shape(q, 1).is_empty()
func set_stance(s: String) -> void:
	if s == stance or (H[s] > H[stance] and not _can_fit(H[s])): return
	stance = s; cap.height = H[s]; shape.position.y = cap.height * 0.5; Sfx.at("cloth", global_position + Vector3.UP * 0.6, -14.0)
func _walk(dt: float, mv: Vector2, ctl: bool) -> void:
	if ctl:
		if inp.just("crouch"): set_stance("stand" if stance == "crouch" else "crouch") if stance != "crawl" else set_stance("crouch")
		if inp.just("crawl") or (inp.pad_last and inp.down("crouch") and inp.held.crouch > 0.45 and inp.held.crouch - dt <= 0.45): set_stance("crawl" if stance != "crawl" else "crouch")
		if inp.just("jump"):
			if stance != "stand": set_stance("crouch" if stance == "crawl" else "stand")
			elif not _try_clamber() and is_on_floor() and stamina > 10.0 and carry == "" and health > 35.0: velocity.y = 3.1; exertion(6.0); Sfx.at("cloth", global_position, -8.0)
	var hurt := clampf((65.0 - health) / 65.0, 0.0, 1.0); var top := 1.42
	if not inp.pad_last: running = inp.down("sprint")
	elif ctl and inp.just("sprint") and aim < 0.5: running = not running
	if mv.y > -0.3 or stamina < 4.0 or stance != "stand" or not ctl: running = false
	var run: bool = running and carry == "" and hurt < 0.5 and water < 0.3 and aim < 0.3
	if stance == "crouch": top = 0.82
	elif stance == "crawl": top = 0.5
	elif run: top = 2.9
	top *= lerpf(1.0, 0.62, hurt) * lerpf(1.0, 0.82, clampf(fatigue / 100.0, 0, 1)) / lerpf(1.0, burden(), 0.35) * lerpf(1.0, 0.45, clampf(water, 0, 1)) * lerpf(1.0, 0.6, aim) * lerpf(1.0, 0.78, gloom) * (0.7 if carry else 1.0)
	var d := Basis(Vector3.UP, yaw) * Vector3(mv.x, 0, mv.y); var want := d * top; var k := (6.0 if want.length() > vel_flat.length() else 9.0) if is_on_floor() else 1.6; vel_flat = Vector3(velocity.x, 0, velocity.z).lerp(want, 1.0 - exp(-k * dt)); velocity.x = vel_flat.x; velocity.z = vel_flat.z
	if not is_on_floor(): velocity.y -= 9.8 * dt; air += dt; fall_from = maxf(fall_from, global_position.y)
	else: velocity.y = minf(velocity.y, 0.0)
	var was_air := air; move_and_slide()
	if is_on_floor():
		if was_air > 0.12: _land(fall_from - global_position.y)
		air = 0.0; fall_from = -INF
	elif global_position.y > fall_from: fall_from = global_position.y
	speed_now = Vector2(get_real_velocity().x, get_real_velocity().z).length(); var mvg := speed_now > 0.25 and is_on_floor()
	if mvg:
		step_d += speed_now * dt; var stride := 0.68 if not run else 1.05
		if stance == "crouch": stride = 0.62
		if stance == "crawl": stride = 0.55
		if step_d > stride: step_d = 0.0; _footstep(run)
		if run: exertion(9.0 * dt * burden())
		else: fatigue = minf(fatigue + 0.010 * dt * burden(), 90.0)
	if stance != "stand" and not mvg: pass
func exertion(a: float) -> void: stamina = maxf(stamina - a, 0.0); fatigue = minf(fatigue + a * 0.035 * burden(), 90.0); exert = minf(exert + a * 0.02, 1.0)
func _status(dt: float) -> void:
	var cap_s := 100.0 - fatigue * 0.6; var moving := mode == M.WALK and speed_now > 0.3; exert = move_toward(exert, 0.0, dt * 0.06)
	if not (moving and running) and mode != M.LADDER and mode != M.BUSY: stamina = move_toward(stamina, cap_s, dt * (16.0 if not moving else 8.0) / burden())
	stamina = minf(stamina, cap_s)
	if mode == M.SEAT: fatigue = maxf(fatigue - dt * 1.6, 0.0); health = minf(health + dt * 0.35, 80.0) if health < 80.0 else health
	elif health > 0.0 and health < 55.0: health += dt * 0.05
	if local: _pulse(dt)
	var b := clampf((55.0 - stamina) / 55.0, 0.0, 1.0) * 0.8 + clampf(exert - 0.4, 0.0, 0.6) * 0.5; breath.volume_db = lerpf(breath.volume_db, linear_to_db(maxf(b, 0.001)) - 4.0, dt * 2.0)
	if b > 0.04 and not breath.playing: breath.play()
	elif b < 0.01 and breath.playing: breath.stop()
	if lamp_on: battery.lamp = maxf(battery.lamp - dt / 2700.0, 0.0)
	if torch_on: battery.torch = maxf(battery.torch - dt / 2100.0, 0.0)
	# bad air: soaked, mouldy rooms
	var r: Dictionary = session.world.room_def(room) if session.world else {}
	if r and float(r.get("air", 0.0)) > 0.5 and not has("respirator"):
		fatigue = minf(fatigue + dt * 0.10 * float(r.air), 80.0); cough_t -= dt * float(r.air)
		if cough_t < 0.0: cough_t = randf_range(22, 45); World.event("sound", {"n": "cough", "p": eye_pos(), "db": -5.0}); shake = 0.6
	if local: _gloom(dt)
	if water > 0.15: fatigue = minf(fatigue + dt * 0.12, 80.0)
## one heartbeat at a time, faster the worse it gets, so the red edge can pulse with it
func hurt_k() -> float: return clampf((55.0 - health) / 45.0, 0.0, 1.0)
func tired_k() -> float: return clampf((38.0 - stamina) / 34.0, 0.0, 1.0)
func _pulse(dt: float) -> void:
	var h := hurt_k(); if h <= 0.0 or mode == M.DOWN: beat_t = 0.0; return
	beat_t += dt * lerpf(1.05, 1.9, h)
	if beat_t >= 1.0: beat_t = fmod(beat_t, 1.0); Sfx.ui("heartbeat", lerpf(-16.0, -2.0, h)); inp.rumble(0.25 * h, 0.0, 0.09)
func _where() -> void:
	if session.world: var q: Array = session.world.locate(global_position); level = q[0]; room = q[1]; water = session.world.water_depth(global_position)
func surface() -> String:
	if water > 0.06: return "water"
	return session.world.surface_at(global_position, room, level) if session.world else "wood"
func _footstep(run: bool) -> void:
	var s := surface(); var db := (-3.0 if run else -10.0) + (-9.0 if stance == "crouch" else 0.0) + (-3.0 if not has("boots") else 0.0); if stance == "crawl": s = "crawl"
	World.event("sound", {"n": "crawl_wood" if s == "crawl" else "steps_" + s, "p": global_position + Vector3.UP * 0.05, "db": db, "pitch": randf_range(0.94, 1.05)})
	if s == "wood" and randf() < 0.13 * burden(): World.event("sound", {"n": "creak", "p": global_position, "db": -16.0 + 4.0 * burden()})
	if local: _stumble(run)
	if session.world: session.world.footfall(self, 1.6 if run else 0.6 if stance == "crouch" else 0.45 if stance == "crawl" else 1.0)
func _land(h: float) -> void:
	if h < 0.25: return
	World.event("sound", {"n": "body_land" if h > 1.6 else "steps_" + surface(), "p": global_position, "db": -4.0 if h > 1.6 else -5.0}); shake = clampf(h * 0.35, 0.1, 1.2)
	if session.world: session.world.footfall(self, 1.0 + h * 1.6)
	if h > 1.7: hurt_by((h - 1.5) * 24.0 * (0.72 if has("boots") else 1.0) * (0.75 if has("hard_hat") else 1.0) * (0.88 if info.look.get("outfit") == "jacket" else 1.0) * lerpf(0.9, 1.35, clampf(gear_kg() / 22.0, 0, 1)))
func hurt_by(a: float) -> void:
	health = maxf(health - a, 0.0); inp.rumble(0.6, 1.0, 0.4); shake = maxf(shake, 0.8)
	if health <= 0.0: mode = M.DOWN; down_t = 0.0; set_hand(""); Game.say("Everything goes quiet for a second.", pid)
	elif a > 14.0: Game.say(["That's an ankle.", "Ow. Ow. Okay.", "That's going to bruise."].pick_random(), pid)
func _down(dt: float) -> void:
	velocity = Vector3(0, velocity.y - 9.8 * dt, 0); move_and_slide(); down_t += dt; speed_now = 0.0
	if down_t > (20.0 if Net.roster.size() > 1 else 5.0): down_t = 0.0; health = 40.0; fatigue = maxf(fatigue, 45.0); hud.fade_through(func(): warp(spawn_x.origin, spawn_x.basis.get_euler().y); Game.say("You limped back to the car and sat for an hour.", pid))
func revive(kit := false) -> void:
	if mode == M.DOWN: mode = M.WALK
	health = maxf(health, 85.0 if kit else 45.0)
# ------------------------------------------------------------------ climbing
func _try_clamber(extra := 0.0) -> bool:
	var sp := get_world_3d().direct_space_state; var f := Vector3(-sin(yaw), 0, -cos(yaw)); var o := global_position; var hit := {}
	for hh in [0.55, 0.9, 1.25, 1.7]:
		var q := PhysicsRayQueryParameters3D.create(o + Vector3.UP * hh, o + Vector3.UP * hh + f * 0.75, 1); hit = sp.intersect_ray(q); if hit: break
	if hit.is_empty(): return false
	var top := 2.05 + extra; var into: Vector3 = Vector3(hit.position.x, 0, hit.position.z) + f * 0.22; var q2 := PhysicsRayQueryParameters3D.create(Vector3(into.x, o.y + top, into.z), Vector3(into.x, o.y + 0.35, into.z), 1); var dn := sp.intersect_ray(q2)
	if dn.is_empty() or dn.normal.y < 0.7: return false
	var lh: float = dn.position.y - o.y; if lh < 0.42 or stamina < 8.0: return false
	if lh > 1.5 and (health < 50.0 or gear_kg() > 18.0): Game.say("Not with this much on your back." if gear_kg() > 18.0 else "Not on this ankle.", pid); return true
	var end: Vector3 = Vector3(into.x, dn.position.y, into.z) + f * 0.18; var st := "stand" if _can_fit(H.stand, end) else "crouch" if _can_fit(H.crouch, end) else "crawl" if _can_fit(H.crawl, end) else ""
	if st == "": return false
	start_clamber(end, Vector3(hit.position.x, dn.position.y, hit.position.z), f, st); return true
func start_clamber(end: Vector3, edge: Vector3, f: Vector3, st: String) -> void:
	var h := end.y - global_position.y; clamber = {"a": global_position, "b": end, "edge": edge, "f": f, "t": 0.0, "d": lerpf(0.65, 1.35, clampf(h / 2.0, 0, 1)) * (1.0 if has("gloves") else 1.12) * lerpf(1.0, 1.25, fatigue / 100.0), "st": st}; mode = M.CLAMBER; velocity = Vector3.ZERO; exertion(h * 13.0 * burden()); World.event("sound", {"n": "cloth", "p": eye_pos(), "db": -6.0})
	var s := f.cross(Vector3.UP); for i in 2: grab(i, BodyMod.grip(edge + s * (0.22 if i == 1 else -0.22) - f * 0.03 + Vector3.UP * 0.03, f + Vector3.UP * 0.25, Vector3.DOWN), clamber.d * 0.72)
func _clambering(dt: float) -> void:
	var c := clamber; c.t += dt / c.d; var t: float = clampf(c.t, 0, 1); var up := smoothstep(0.0, 0.72, t); var fw := smoothstep(0.45, 1.0, t); var p: Vector3 = c.a.lerp(c.b, fw); p.y = lerpf(c.a.y, c.b.y, up); global_position = p; speed_now = 0.0
	if t > 0.5 and stance != c.st: stance = c.st; cap.height = H[c.st]; shape.position.y = cap.height * 0.5
	if t >= 1.0: mode = M.WALK; velocity = Vector3.ZERO; fall_from = -INF
func mount(l: Node3D) -> void:     # l: LadderSpot/fixed ladder with bottom(), top(), exit points
	ladder = l; mode = M.LADDER; stance = "stand"; cap.height = H.stand; shape.position.y = cap.height * 0.5; velocity = Vector3.ZERO; ladder_t = clampf((global_position.y - l.foot().y) / maxf(l.head().y - l.foot().y, 0.1), 0.02, 0.86); yaw = l.global_rotation.y; body_yaw = yaw; set_hand("") if hand != "flashlight" else null
func _on_ladder(dt: float, mv: Vector2) -> void:
	if ladder == null or not is_instance_valid(ladder): mode = M.WALK; return
	var a: Vector3 = ladder.foot(); var b: Vector3 = ladder.head(); var L := a.distance_to(b); var v := -mv.y; if pitch < -0.7 and absf(mv.y) > 0.1: v = -mv.y
	var sp := 0.85 / lerpf(1.0, burden(), 0.4) * (1.0 if stamina > 5.0 else 0.4) * lerpf(1.0, 0.6, clampf((60.0 - health) / 60.0, 0, 1)); var was := ladder_t; ladder_t += v * sp * dt / L; speed_now = v * sp
	if absf(v) > 0.05:
		exertion(3.2 * dt * burden() * (0.75 if has("gloves") else 1.0)); step_d += absf(v) * sp * dt
		if step_d > 0.3: step_d = 0.0; World.event("sound", {"n": "ladder_step", "p": global_position, "db": -9.0})
	var out: Vector3 = ladder.global_basis.z; global_position = a.lerp(b, clampf(ladder_t, 0, 1)) + out * 0.34 - Vector3.UP * 0.02
	if ladder_t >= 0.90 and v > 0.0: var e: Transform3D = ladder.exit_top(); mode = M.WALK; start_clamber(e.origin, b, -e.basis.z, "stand" if _can_fit(H.stand, e.origin) else "crouch" if _can_fit(H.crouch, e.origin) else "crawl"); ladder = null
	elif ladder_t <= 0.0 and v < 0.0: mode = M.WALK; global_position = ladder.exit_bottom(); ladder = null
	elif inp.just("jump") or inp.just("crouch"): mode = M.WALK; ladder = null; fall_from = global_position.y
func start_busy(t: Interactable) -> void: busy = t; mode = M.BUSY; velocity = Vector3.ZERO; speed_now = 0.0
func _busy(dt: float) -> void:
	if busy == null or not is_instance_valid(busy) or not inp.down("interact") or not busy.working(self, dt): end_busy()
func end_busy() -> void:
	if busy and is_instance_valid(busy): busy.done(self)
	busy = null; if mode == M.BUSY: mode = M.WALK
	release()
func sit(s: Interactable, x: Transform3D) -> void: seat = s; mode = M.SEAT; hold_t = 0.4; global_position = x.origin; yaw = x.basis.get_euler().y; body_yaw = yaw; velocity = Vector3.ZERO; speed_now = 0.0; reset_physics_interpolation()
func stand_up() -> void:
	var f := Basis(Vector3.UP, body_yaw) * Vector3.FORWARD; mode = M.WALK; global_position += f * 0.45 + Vector3.UP * 0.1; seat = null; reset_physics_interpolation()
# ------------------------------------------------------------------ hands and tools
func set_hand(h: String) -> void:
	if h == hand: h = ""
	if h == "map" and not has("map_board"): Game.say("Nobody packed a map board." if not session.anyone_has("map_board") else "Your partner has the map.", pid); return
	if h == "flashlight" and not has("flashlight"): Game.say("No flashlight in the pack.", pid); return
	if carry and h: Game.say("Hands full.", pid); return
	hand = h; torch_on = h == "flashlight"; aim = 0.0; zoom = 1.0; rig.hold(hand_model() if hand else ""); Sfx.at("torch_click" if h == "flashlight" else "cloth", eye_pos(), -10.0)
	if h == "map" and session: session.map_to(self)
func _hands(dt: float) -> void:
	if mode == M.DOWN: return
	if inp.just("headlamp"):
		if has("headlamp"): lamp_on = not lamp_on; World.event("sound", {"n": "torch_click", "p": eye_pos(), "db": -8.0})
		else: Game.say("No headlamp on.", pid)
	if mode in [M.WALK, M.SEAT, M.RIDE]:
		for h in ["flashlight", "camera", "map"]: if inp.just(h): set_hand(h)
	aim = move_toward(aim, 1.0 if inp.down("raise") and carry == "" and mode in [M.WALK, M.SEAT, M.RIDE] else 0.0, dt * 4.0)
	if hand == "camera":
		var mz := 3.6 if has("mirrorless") else 1.5
		if aim > 0.5:
			if inp.down("zoom_in") or inp.down("emote"): zoom = minf(zoom + dt * (9.0 if inp.down("zoom_in") else 1.4), mz)
			if inp.down("zoom_out") or inp.down("pack"): zoom = maxf(zoom - dt * (9.0 if inp.down("zoom_out") else 1.4), 1.0)
			if inp.just("use"): session.shoot(self)
		else: zoom = 1.0
	elif hand == "map" and session: session.map_hold(self, dt)
	if hud: hud.wheels(inp, dt)
func grab(i: int, x: Transform3D, t := 0.35) -> void: grabs[i] = x; grab_t[i] = t
func release() -> void: grab_t = [0.0, 0.0]
func _interact(dt: float) -> void:
	set_focus(Interactable.pick(self) if aim < 0.4 or hand not in ["camera", "map"] else null)
	if focus and inp.just("interact") and (not hud or not hud.captures()):
		var g := focus.grip_point(self); grab(1, BodyMod.grip(g, (g - eye_pos()).normalized() + Vector3.UP * 0.2, look_dir()), 0.45)
		if focus.hold_time(self) > 0.0: hold_t = 0.0
		else: focus.use(self)
	if focus and focus.hold_time(self) > 0.0 and inp.down("interact"):
		hold_t += dt; if hold_t >= focus.hold_time(self): hold_t = -99.0; focus.use(self)
	elif not inp.down("interact") and mode != M.SEAT: hold_t = 0.0
	if carry and inp.just("alt"): World.act(carry, "drop", {"p": global_position + look_flat() * 0.7, "y": yaw}, pid)
func set_focus(t: Interactable) -> void:
	if t == focus: return
	if is_instance_valid(focus): focus.light_up(false)
	focus = t
	if focus: focus.light_up(true)
func look_flat() -> Vector3: return Vector3(-sin(yaw), 0, -cos(yaw))
# ------------------------------------------------------------------ presentation (every frame)
func _process(dt: float) -> void:
	if session == null or rig.sk == null: return
	var gp := get_global_transform_interpolated().origin; eye = lerpf(eye, EYE[stance] * (1.0 if mode != M.SEAT else 0.74) * (0.25 if mode == M.DOWN else 1.0), 1.0 - exp(-8.0 * dt)); _pose(dt, gp)
	if cam: _view(dt, gp)
	_lights(dt); _tools(dt)
func _pose(dt: float, gp: Vector3) -> void:
	var mv := speed_now > 0.25; var tgt := yaw; if mode == M.LADDER and ladder and is_instance_valid(ladder): tgt = ladder.global_rotation.y
	elif mode == M.CLAMBER: tgt = atan2(-clamber.f.x, -clamber.f.z) if clamber else yaw
	elif mode == M.SEAT: tgt = body_yaw
	if mode == M.WALK and mv and stance != "crawl":
		var lv := Basis(Vector3.UP, -yaw) * Vector3(velocity.x, 0, velocity.z)
		if lv.length() > 0.2: var an := atan2(-lv.x, -lv.z); an = wrapf(an + PI, -PI, PI) if absf(an) > PI * 0.62 else an; tgt += clampf(an, -1.05, 1.05) * (1.0 if third or not local else 0.35)
	var off := wrapf(tgt - body_yaw, -PI, PI); var lim := 0.05 if mv or not (third or not local) else 0.32 if local else 0.9; if absf(off) > lim or mv: body_yaw = lerp_angle(body_yaw, tgt, 1.0 - exp(-(7.5 if mv else 5.0) * dt))
	var back := Vector3(sin(body_yaw), 0, cos(body_yaw)); var push := 0.0
	if local and not third and mirror < 0.5: push = 0.13 + 0.20 * clampf(-pitch * 1.3, 0, 1); if stance == "crouch": push += 0.10; if stance == "crawl": push = 0.42
	rig.global_transform = Transform3D(Basis(Vector3.UP, body_yaw), gp + back * push)
	var fatig := clampf(fatigue / 100.0, 0, 1); var v = Vector2(velocity.x, velocity.z).dot(Vector2(-sin(body_yaw), -cos(body_yaw))) if local else speed_now * net_to.get("dir", 1.0); var sg := -1.0 if v < -0.2 else 1.0
	match mode:
		M.LADDER: rig.clip("Climb", speed_now * 1.5)
		M.CLAMBER: rig.clip("Clamber", 1.0 / maxf(clamber.get("d", 1.0), 0.1))
		M.SEAT: rig.clip("Sitting_Idle")
		M.DOWN: rig.clip("Death01", 1.4)
		M.RIDE: rig.clip("Crouch_Idle", 0.6)
		_:
			if air > 0.22: rig.clip("Jump")
			elif stance == "crawl": rig.clip("Crawl" if mv else "Crawl_Idle", speed_now / Rig.PACE.crawl * sg if mv else 0.7)
			elif stance == "crouch": rig.clip("Crouch_Fwd" if mv else "Crouch_Idle", speed_now / Rig.PACE.crouch * sg if mv else 0.8)
			elif speed_now > 1.9: rig.clip("Jog_Fwd", speed_now / Rig.PACE.jog)
			elif mv: rig.clip("Walk", speed_now / Rig.PACE.walk * sg)
			else: rig.clip("Idle", lerpf(0.8, 1.35, exert))
	var m := rig.mod; m.pitch = pitch if mode not in [M.DOWN] else 0.0; m.aim_share = 0.55 if stance != "crawl" else 0.12; m.head_yaw = clampf(wrapf(yaw - body_yaw, -PI, PI), -1.2, 1.2); m.slump = fatig; m.limp = clampf((60.0 - health) / 50.0, 0, 1) if mv else 0.0
	var plant := mode in [M.WALK, M.BUSY, M.INSPECT] and stance != "crawl" and air < 0.1; m.feet_on = move_toward(m.feet_on, 1.0 if plant else 0.0, dt * 5.0); m.ground = gp.y
	if plant and (not Engine.get_process_frames() % 2):
		var sp := get_world_3d().direct_space_state; for i in 2: var fp := rig.bone_pos(["LeftFoot", "RightFoot"][i]); var h := sp.intersect_ray(PhysicsRayQueryParameters3D.create(Vector3(fp.x, gp.y + 0.45, fp.z), Vector3(fp.x, gp.y - 0.42, fp.z), 1 | 8)); m.foot[i].ok = not h.is_empty(); if h: m.foot[i].y = h.position.y; m.foot[i].n = h.normal
	for i in 2:
		if grab_t[i] > 0.0: grab_t[i] -= dt; m.reach(i, grabs[i], 1.0, 7.0); m.curl[i] = 0.35
func _view(dt: float, gp: Vector3) -> void:
	var b: float = Settings.v.bob; var mv := clampf(speed_now / 2.0, 0.0, 1.6) if is_on_floor() and mode == M.WALK else 0.0; bob += dt * (5.2 + speed_now * 1.5); var limp := clampf((60.0 - health) / 50.0, 0, 1)
	var tired := clampf(1.0 - stamina / 60.0, 0, 1) + limp * 0.4; shake = move_toward(shake, 0.0, dt * 1.6); var br := sin(Time.get_ticks_msec() * 0.0021 * (1.0 + tired)) * (0.004 + 0.010 * tired)
	var off := Vector3(cos(bob * 0.5) * 0.012 * mv, sin(bob) * 0.016 * mv - absf(sin(bob * 0.5)) * 0.03 * limp * mv + br, 0) * b; var roll := (sin(bob * 0.5) * 0.003 * mv - lean.x * 0.0016 + (0.012 * limp * mv * sin(bob * 0.5))) * b
	var sh := Vector3(sin(shake * 41.0), cos(shake * 37.0), 0) * shake * 0.02; var bs := Basis.from_euler(Vector3(pitch + sh.x + br * 0.3, yaw + sh.y, roll + (0.5 * smoothstep(0, 1, down_t) if mode == M.DOWN else 0.0)))
	var e := gp + Vector3.UP * eye + bs * off; var f := Vector3(-sin(yaw), 0, -cos(yaw)); if stance == "crawl": e += f * 0.10
	cam.cull_mask = 0xFFFFF & ~(rig.own_layer if not third else 0)
	var fv := Settings.vfov(); if third: fv *= 0.92
	if third: e = _shoulder(dt, gp, bs)
	else: boom = 0.4
	var ax := smoothstep(0.0, 1.0, aim)
	if hand != "camera": fv *= lerpf(1.0, 0.72 if third else 0.66, ax)
	# move in on whatever is in the hands: the plan, or something picked up
	var insp: bool = hud != null and hud.ex != null and not hud.ex_out; var close: bool = insp or (hand == "map" and (aim > 0.05 or map_up > 0.05))
	over = move_toward(over, (1.0 if insp else maxf(aim, map_up)) if close else 0.0, dt * 2.6)
	var cx := Transform3D(bs, e)
	if over > 0.001:
		var k := smoothstep(0.0, 1.0, over)
		if third: cx = cx.interpolate_with(_over_shoulder(gp, insp), k)
		if insp: fv = lerpf(fv, lerpf(44.0, 24.0, hud.ex_zoom) if third else rad_to_deg(2.0 * atan(tan(deg_to_rad(lerpf(46.0, 30.0, hud.ex_zoom)) * 0.5) * hud.ex_fit)), k)
		elif third: fv = lerpf(fv, 40.0, k)
	bs = cx.basis; e = cx.origin
	rig.visible = not third or mirror > 0.5 or over > 0.3 or e.distance_to(gp + Vector3.UP * eye) > 0.34
	if mirror > 0.5: var mb := Basis(Vector3.UP, mirror_dir); yaw = mirror_dir - PI + mirror_yaw; body_yaw = yaw; e = gp + Vector3.UP * 1.15 + mb.z * 2.3 - mb.x * 0.5; pitch = -0.02; bs = mb; cam.cull_mask = 0xFFFFF
	cam.global_transform = Transform3D(bs, e); var z := lerpf(1.0, zoom * 1.25, aim) if hand == "camera" else 1.0; cam.fov = rad_to_deg(2.0 * atan(tan(deg_to_rad(fv) * 0.5) / z)) + (2.0 if running and speed_now > 2.2 else 0.0) * b
	cam.environment = session.world.env_for(room)
	if hud: fill.light_energy = lerpf(fill.light_energy, 0.22 if hud.captures() or (hand == "map") else 0.0, dt * 6.0)
## close over the right shoulder. The camera travels head -> shoulder -> back, swept each step, so it never starts inside a wall.
func _shoulder(dt: float, gp: Vector3, bs: Basis) -> Vector3:
	var a := smoothstep(0.0, 1.0, aim); var low: float = {"stand": 0.0, "crouch": 0.10, "crawl": 0.34}[stance]; var head := gp + Vector3.UP * (eye + low); var rt := Vector3(cos(yaw), 0, -sin(yaw))
	var side := rt * lerpf(0.44, 0.33, a) + Vector3.UP * lerpf(0.03, 0.0, a); var sh := head + side * _sweep(head, side)
	var want := lerpf(1.22, 0.62, a); var back := bs.z * want; var free := _sweep(sh, back) * want
	boom = free if free < boom else move_toward(boom, free, dt * 2.4); return sh + bs.z * boom
func _sweep(from: Vector3, by: Vector3) -> float:      # squeezed against something already? use a thinner feeler, because a sweep ignores what it starts inside
	var sp := get_world_3d().direct_space_state; var q := PhysicsShapeQueryParameters3D.new(); var b := SphereShape3D.new(); q.shape = b; q.transform.origin = from; q.collision_mask = 1; q.exclude = [get_rid()]
	for r in [0.17, 0.12, 0.08]:
		b.radius = r; if sp.intersect_shape(q, 1).is_empty(): q.motion = by; return sp.cast_motion(q)[0]
	return 0.0
## looking past the right shoulder and down at what the hands are holding
func _over_shoulder(gp: Vector3, insp: bool) -> Transform3D:
	var f := look_flat(); var rt := Vector3(cos(yaw), 0, -sin(yaw)); var head := gp + Vector3.UP * eye; var at := hold_point(gp) if insp or rig.held == null else rig.held.global_position
	var by := rt * 0.46 + Vector3.UP * 0.18 - f * 0.02; var from := head + by * _sweep(head, by); return Transform3D(Basis.looking_at((at - from).normalized()), from)
func hold_point(gp: Vector3) -> Vector3: return gp + Vector3.UP * (eye - 0.27) + look_flat() * 0.35 + Vector3(cos(yaw), 0, -sin(yaw)) * 0.19
## palms go up when you walk into a wall or squeeze along one, so the body is held off it instead of grinding into it
func _brace(dt: float) -> void:
	var m := rig.mod; var use := [hand in ["", "flashlight"], hand == ""]; var ok := mode == M.WALK and stance != "crawl" and carry == "" and is_on_floor() and aim < 0.2; var sp := get_world_3d().direct_space_state
	var f := -rig.global_basis.z; var rt := rig.global_basis.x; var push := inp != null and local and inp.move().length() > 0.2
	for i in 2:
		braced[i] = maxf(braced[i] - dt, 0.0); if not ok or not use[i] or grab_t[i] > 0.0: continue
		var sg := 1.0 if i == 1 else -1.0; var sh := rig.global_position + Vector3.UP * (eye - 0.26) + rt * sg * 0.19; var x = null
		var h := sp.intersect_ray(PhysicsRayQueryParameters3D.create(sh, sh + f * 0.62, 1)); if h and absf(h.normal.y) < 0.35 and h.normal.dot(f) < -0.55 and (push or h.position.distance_to(sh) < 0.42): x = BodyMod.grip(h.position + h.normal * 0.025 + Vector3.UP * 0.04, Vector3.UP + rt * sg * 0.12, -h.normal)
		if x == null and speed_now > 0.2 and not running:
			var d := (rt * sg + f * 0.55).normalized(); h = sp.intersect_ray(PhysicsRayQueryParameters3D.create(sh, sh + d * 0.52, 1)); if h and absf(h.normal.y) < 0.35 and h.normal.dot(rt * sg) < -0.6: x = BodyMod.grip(h.position + h.normal * 0.025 - Vector3.UP * 0.10, (f + Vector3.UP * 0.8).normalized(), -h.normal)
		if x != null: m.reach(i, x, 1.0, 4.5); m.curl[i] = 0.12; braced[i] = 0.18
func _lights(dt: float) -> void:
	var vx := view_x(); lamp.visible = lamp_on and battery.lamp > 0.0; torch.visible = torch_on and battery.torch > 0.0 and hand == "flashlight"; var flick := func(b: float) -> float: return clampf(b / 0.12, 0.25, 1.0) * (1.0 if b > 0.03 or randf() > 0.1 else 0.3)
	if lamp.visible: lamp.global_transform = Transform3D(lamp.global_basis.slerp((vx.basis * Basis(Vector3.RIGHT, -0.10)).orthonormalized(), 1.0 - exp(-22.0 * dt)).orthonormalized(), vx.origin + vx.basis.y * 0.10 - vx.basis.z * 0.10); lamp.light_energy = 3.2 * flick.call(battery.lamp)
	if torch.visible and rig.held: torch.global_transform = Transform3D(rig.held.global_basis.orthonormalized(), rig.held.global_position - rig.held.global_basis.z.normalized() * 0.10); torch.light_energy = 14.0 * flick.call(battery.torch)
	var src: SpotLight3D = torch if torch.visible else lamp if lamp.visible else null
	if bounce == null: bounce = OmniLight3D.new(); bounce.top_level = true; bounce.omni_range = 5.5; bounce.omni_attenuation = 0.9; bounce.light_specular = 0.0; bounce.light_bake_mode = Light3D.BAKE_DISABLED; bounce.light_volumetric_fog_energy = 0.0; bounce.light_color = Color(1.0, 0.90, 0.76); add_child(bounce)
	var to := 0.0
	if src and is_inside_tree():
		var o := src.global_position; var f := -src.global_basis.z; var hit := get_world_3d().direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(o, o + f * 9.0, 1, [get_rid()]))
		if hit: var d := o.distance_to(hit.position); var at: Vector3 = hit.position + hit.normal * minf(0.7, d * 0.4); bounce.global_position = at if bounce.light_energy < 0.01 else bounce.global_position.lerp(at, 1.0 - exp(-14.0 * dt)); to = src.light_energy * (0.040 if src == torch else 0.055) * clampf(2.4 / (d + 0.6), 0.2, 1.0)
	bounce.light_energy = lerpf(bounce.light_energy, to, 1.0 - exp(-12.0 * dt)); bounce.visible = bounce.light_energy > 0.005
## Seeing where you are going. Your own light, a partner's, or a window will do; without one you feel your way, and floors like these punish that.
func lit(at := global_position, r := room) -> float:
	var k: float = session.world.daylight(r) if session.world else 1.0
	for q: Player in session.players.values(): if (q.torch_on and q.hand == "flashlight" and q.battery.torch > 0.0 or q.lamp_on and q.battery.lamp > 0.0) and q.global_position.distance_to(at) < 8.0 and absf(q.global_position.y - at.y) < 2.4: k = 1.0
	return k
func _gloom(dt: float) -> void:
	gloom = move_toward(gloom, 1.0 - smoothstep(0.10, 0.30, lit()), dt * 1.5); trip_t -= dt
	if gloom > 0.8 and mode == M.WALK and trip_t < -6.0 and hud: Game.hint("flashlight", "It's black in here. Hold %s for your pack and get a light out, or you'll walk into something." % inp.glyph("pack"), pid)
func _stumble(run: bool) -> void:
	if gloom < 0.6 or trip_t > 0.0 or stance != "stand" or room == "" or randf() > (0.16 if run else 0.045): return
	trip_t = 9.0; velocity *= 0.2; running = false; shake = 1.0; exertion(6.0); World.event("sound", {"n": "body_land", "p": global_position, "db": -9.0}); hurt_by(randf_range(7.0, 12.0) if run else randf_range(2.0, 5.0)); Game.say(["Something on the floor. I can't see a thing.", "Shin. That was my shin.", "I need a light."].pick_random(), pid)
func _tools(dt: float) -> void:
	var m := rig.mod; var vx := view_x(); _brace(dt); var free := func(i: int) -> void: if grab_t[i] <= 0.0 and braced[i] <= 0.0: m.relax(i); m.curl[i] = 0.0
	if hand == "" or rig.held == null:
		if carry and World.things.has(carry): var t: Node3D = World.things[carry]; var c := rig.global_transform * Vector3(0, 1.05, -0.38); t.global_transform = Transform3D(Basis(Vector3.UP, body_yaw) * Basis(Vector3(0, 0, 1), PI / 2 + 0.06), c + rig.global_basis.x * 1.6); m.reach(0, BodyMod.grip(c - rig.global_basis.x * 0.28, -rig.global_basis.z, Vector3.UP)); m.reach(1, BodyMod.grip(c + rig.global_basis.x * 0.28, -rig.global_basis.z, Vector3.UP)); m.curl = [0.8, 0.8]
		else: free.call(0); free.call(1)
		return
	var h := rig.held; var b := vx.basis; var sway := Vector3(-lean.x * 0.006, lean.y * 0.005, 0); var low := Vector3(0, 0, 0); if third or not local: low = Vector3(0, -0.04, 0.0)
	var set_x := func(p: Vector3, bs: Basis, k := 18.0) -> void: h.global_transform = Transform3D(h.global_basis.orthonormalized().slerp((b * bs).orthonormalized(), 1.0 - exp(-k * dt)), vx * (p + sway + low))
	match hand:
		"flashlight":
			set_x.call(Vector3(0.24, -0.25, -0.44), Basis.from_euler(Vector3(0.05, 0.06, 0))); m.reach(1, BodyMod.grip(h.global_position + h.global_basis * Vector3(0.018, -0.015, 0.085), h.global_basis * Vector3(-0.35, 0.25, -1.0), h.global_basis * Vector3(-0.75, 0.75, 0))); m.curl[1] = 1.5; free.call(0)
		"camera":
			var a := smoothstep(0, 1, aim); set_x.call(Vector3(0.10, -0.27, -0.36).lerp(Vector3(0.0, -0.012, -0.17), a), Basis.from_euler(Vector3(lerpf(-0.25, 0, a), 0, 0))); var ph := not has("mirrorless")
			m.reach(1, BodyMod.grip(h.global_position + h.global_basis * Vector3(0.095, -0.02, 0.06), h.global_basis * Vector3(-0.35, 0.15, -1.0), h.global_basis * Vector3(-1, 0, 0.2))); m.reach(0, BodyMod.grip(h.global_position + h.global_basis * Vector3(-0.075, -0.075, 0.03), h.global_basis * Vector3(0.7, 0.1, -0.8), h.global_basis * Vector3(0.1, 1, 0))); m.curl = [0.9, 1.0]; h.visible = aim < 0.93 or third or not local
			if not h.visible: grab_t = [0.0, 0.0]; m.relax(0, 20.0); m.relax(1, 20.0)
		"map":
			map_up = move_toward(map_up, 0.62 if session and session.sketch.has(pid) else 0.0, dt * 2.2); var a := smoothstep(0, 1, maxf(aim, map_up))
			if third or not local:      # held in front of the chest, facing the reader, where the camera can see over the shoulder
				h.global_transform = Transform3D(h.global_basis.orthonormalized().slerp(Basis(Vector3.UP, yaw) * Basis.from_euler(Vector3(lerpf(0.55, 0.85, a), 0, 0)), 1.0 - exp(-12.0 * dt)), rig.global_position + Vector3.UP * (eye - lerpf(0.42, 0.28, a)) + look_flat() * lerpf(0.36, 0.42, a) + Vector3(cos(yaw), 0, -sin(yaw)) * 0.14 * a)
			else: set_x.call(Vector3(-0.02, -0.25, -0.42).lerp(Vector3(0.0, -0.012, -0.27), a), Basis.from_euler(Vector3(lerpf(0.75, 1.46, a), 0, 0)))
			m.reach(0, BodyMod.grip(h.global_position + h.global_basis * Vector3(-0.165, -0.05, 0.13), h.global_basis * Vector3(0.45, 0.12, -0.85), h.global_basis * Vector3(0.2, 1, 0))); m.curl[0] = 0.8
			if session and session.sketching(self): var pt: Vector3 = session.pencil_point(self); _pencil(h, pt); m.reach(1, BodyMod.grip(h.global_transform * (pt + Vector3(0.085, 0.075, 0.12)), h.global_basis * Vector3(-0.5, -0.45, -0.8), h.global_basis * Vector3(-0.5, -0.85, 0.1))); m.curl[1] = 1.3
			else: _pencil(h, null); free.call(1)
func _pencil(h: Node3D, at: Variant) -> void:
	var n: MeshInstance3D = h.get_node_or_null("pen")
	if at == null:
		if n: n.visible = false
		return
	if n == null:
		n = MeshInstance3D.new(); n.name = "pen"; var c := CylinderMesh.new(); c.top_radius = 0.0036; c.bottom_radius = 0.0008; c.height = 0.15; c.radial_segments = 6; n.mesh = c; var mt := StandardMaterial3D.new(); mt.albedo_color = Color(0.62, 0.42, 0.06); mt.roughness = 0.5; n.material_override = mt; h.add_child(n)
	var up := Vector3(0.45, 0.62, 0.62).normalized(); var x := up.cross(Vector3.FORWARD).normalized(); n.visible = true; n.transform = Transform3D(Basis(x, up, x.cross(up)), at + up * 0.076)
# ------------------------------------------------------------------ network
func _pack() -> Array: return [global_position, yaw, pitch, mode, stance, speed_now, hand, lamp_on, torch_on, aim, health, fatigue, air, carry, Vector2(velocity.x, velocity.z).dot(Vector2(-sin(yaw), -cos(yaw))) >= -0.2, grab_t[1] > 0.0, grabs[1].origin if grabs[1] else Vector3.ZERO, body_yaw]
@rpc("authority", "call_remote", "unreliable_ordered")
func _sync(a: Array) -> void: net_to = {"p": a[0], "yaw": a[1], "pitch": a[2], "a": a, "dir": 1.0 if a[14] else -1.0}
func _remote(dt: float) -> void:
	if net_to.is_empty() or not net_to.has("a"): return
	var a: Array = net_to.a; var k := 1.0 - exp(-14.0 * dt)
	if global_position.distance_to(net_to.p) > 2.5: global_position = net_to.p; reset_physics_interpolation()
	else: global_position = global_position.lerp(net_to.p, k)
	yaw = lerp_angle(yaw, net_to.yaw, k); pitch = lerpf(pitch, net_to.pitch, k); mode = a[3]; speed_now = lerpf(speed_now, a[5], k); lamp_on = a[7]; torch_on = a[8]; aim = a[9]; health = a[10]; fatigue = a[11]; air = a[12]; carry = a[13]; if mode == M.SEAT: body_yaw = a[17]
	if stance != a[4]: stance = a[4]; cap.height = H[stance]; shape.position.y = cap.height * 0.5
	if hand != a[6]: hand = a[6]; rig.hold(hand_model() if hand else "")
	if a[15]: grab(1, BodyMod.grip(a[16], (a[16] - eye_pos()).normalized() + Vector3.UP * 0.2, look_dir()), 0.2)
	if mode == M.LADDER and (ladder == null or not is_instance_valid(ladder)): ladder = session.world.nearest_ladder(global_position)
	elif mode != M.LADDER: ladder = null
	_where()
func emote(n: String) -> void:
	if Net.online: _emote.rpc(n)
	else: _emote(n)
@rpc("authority", "call_local", "reliable")
func _emote(n: String) -> void: if n in Rig.EMOTES: rig.emote(n); Sfx.at("cloth", eye_pos(), -14.0)
