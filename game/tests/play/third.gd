## the over-the-shoulder camera: distance, walls, zoom, outline, prompts, lifting, status effects, and the sprint toggle
static func _what(p: Player, sp: PhysicsDirectSpaceState3D) -> Array: var q := PhysicsShapeQueryParameters3D.new(); var b := SphereShape3D.new(); b.radius = .06; q.shape = b; q.transform.origin = p.cam.global_position; q.collision_mask = 1; return sp.intersect_shape(q, 3).map(func(h): return str(h.collider.get_path()).right(60))
static func run(t) -> void:
	await t.start("ashby"); var p: Player = t.p(); p.third = true; p.inp.pad_last = true; Settings.pad_active = true; var sp := p.get_world_3d().direct_space_state
	var inside := func() -> bool: var q := PhysicsShapeQueryParameters3D.new(); var b := SphereShape3D.new(); b.radius = .06; q.shape = b; q.transform.origin = p.cam.global_position; q.collision_mask = 1; return not sp.intersect_shape(q, 1).is_empty()
	await t.put(8.0, .05, 10.0); p.yaw = 0.0; p.pitch = -.1; await t.wait(1.6); await t.shot("t_hall")
	var d := p.cam.global_position.distance_to(p.eye_pos()); t.check(d > .9 and d < 1.6, "camera is close: %.2f m from the head" % d)
	t.inp()["raise"] = true; await t.wait(.9); await t.shot("t_aim"); var d2 := p.cam.global_position.distance_to(p.eye_pos()); t.check(d2 < d - .25, "left trigger moves in: %.2f m" % d2); t.inp()["raise"] = false; await t.wait(.6)
	# spin with the back against walls and in corners: the camera must never end up inside anything, or see through it
	var bad := 0; var n := 0
	for q in [[6.35, 12.6], [9.15, 12.65], [8.0, 12.6], [.4, 2.9], [5.6, 7.6], [15.6, 7.6], [7.3, -4.2], [10.3, -4.1], [12.6, -2.9]]:
		await t.put(q[0], .05, q[1])
		for k in 12: p.yaw = k * TAU / 12.0; p.pitch = [-.5, 0.0, .5][k % 3]; await t.wait(.06); n += 1; var h := sp.intersect_ray(PhysicsRayQueryParameters3D.create(p.eye_pos(), p.cam.global_position, 1)); if inside.call() or not h.is_empty():
				bad += 1; if bad < 6: print("  cam ", p.cam.global_position.snapped(Vector3.ONE * .01), " me ", p.global_position.snapped(Vector3.ONE * .01), " eye ", p.eye, " inside ", inside.call(), " ray ", h.get("collider"), " at ", h.get("position"), " in ", _what(p, sp))
	t.check(bad == 0, "camera stays inside the room: %d bad of %d" % [bad, n]); await t.put(6.4, .05, 12.55); p.yaw = PI * .75; p.pitch = -.05; await t.wait(.6); await t.shot("t_corner")
	# a small thing, aimed at loosely
	var ex: Examine = null
	for i in Interactable.all: if i is Examine and i.is_visible_in_tree() and i.global_position.y > 0.3 and i.global_position.y < 1.6 and i.global_position.z > 2.6: ex = i; break
	var at := ex.point(); print("  examining ", ex.id, " at ", at); var fw := Vector3(at.x, .05, at.z)
	for a in 16:
		var c := fw + Vector3(sin(a * TAU / 16), 0, cos(a * TAU / 16)) * .95; await t.put(c.x, .05, c.z); await t.look_at(at); await t.wait(.1); if p.global_position.distance_to(c) < .3 and p.focus == ex: break
	t.check(p.focus == ex, "found it from the camera"); p.yaw += .12; await t.wait(.25); t.check(p.focus == ex, "still has it seven degrees off"); await t.shot("t_outline")
	await t.tap("interact"); await t.wait(1.5); await t.shot("t_lift"); t.check(p.hud.ex == ex, "lifted"); t.inp()["look"] = Vector2(.6, .2); await t.wait(.5); t.inp()["look"] = Vector2.ZERO; p.hud.ex_zoom = 1.0; await t.wait(.7); await t.shot("t_lift_zoom"); await t.tap("interact"); await t.wait(1.2); t.check(p.hud.ex == null, "put back")
	await t.put(8.0, .05, 10.0); p.yaw = 0.0; p.pitch = -.1; p.set_hand("map"); await t.wait(1.2); await t.shot("t_map"); t.inp()["raise"] = true; await t.wait(1.2); await t.shot("t_map_zoom"); t.inp()["raise"] = false; p.set_hand("flashlight"); await t.wait(1.0); t.inp()["raise"] = true; await t.wait(.8); await t.shot("t_torch_zoom"); t.inp()["raise"] = false; p.set_hand(""); await t.wait(.6)
	# sprint: click once, keep running, stops when the stick eases
	await t.put(8.0, .05, 12.2); p.yaw = 0.0; t.inp()["move"] = Vector2(0, -1); p.inp.pad_last = true; await t.wait(.3); var w := p.speed_now; await t.tap("sprint"); await t.wait(.7); t.check(p.running and p.speed_now > w + .6, "one click runs: %.2f to %.2f m/s" % [w, p.speed_now]); await t.shot("t_run"); t.inp()["move"] = Vector2.ZERO; await t.wait(.3); t.check(not p.running, "letting go of the stick stops it")
	# palms on the wall
	await t.put(6.9, .05, 12.2); p.yaw = PI / 2; t.inp()["move"] = Vector2(0, -1); await t.wait(1.0); print("  wall: ", p.global_position, " body ", p.body_yaw, " speed ", p.speed_now, " braced ", p.braced, " grab ", p.grab_t); t.check(p.braced[0] > 0.0 or p.braced[1] > 0.0, "hands go to the wall"); await t.shot("t_brace"); t.inp()["move"] = Vector2.ZERO
	await t.put(8.0, .05, 10.0); p.yaw = 0.0; p.stamina = 6.0; p.fatigue = 60.0; for k in 24: p.stamina = 5.0; await t.wait(.1)
	await t.shot("t_tired"); p.stamina = 100.0; p.fatigue = 0.0; p.health = 18.0; await t.wait(1.6); await t.shot("t_hurt"); p.health = 100.0; await t.wait(.2)
