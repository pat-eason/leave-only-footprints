## surfaces at a low angle, near: floor and wall of each listed room, with a torch beside the eye if LAMP=1.   ROOMS=a,b
static func run(t) -> void:
	await t.start("ashby"); var p: Player = t.p(); p.hud.visible = false; var w: Node = t.ses.world; await t.wait(2.0); var c := Camera3D.new(); c.fov = 55; c.attributes = p.cam.attributes; c.environment = p.cam.environment; c.cull_mask = p.cam.cull_mask & ~(63 << 10); w.add_child(c); c.current = true; var sp: PhysicsDirectSpaceState3D = p.get_world_3d().direct_space_state
	var l := SpotLight3D.new(); l.light_energy = 3.0; l.spot_range = 9; l.spot_angle = 35; l.shadow_enabled = true; c.add_child(l); l.position = Vector3(.45, -.1, 0); l.visible = OS.get_environment("LAMP") == "1"
	for r in OS.get_environment("ROOMS").split(","):
		var q: Dictionary = w.builder.rooms[r]; var b := Rect2(q["in"][0], Vector2.ZERO); for v in q["in"]: b = b.expand(v)
		var m := Vector3(b.get_center().x, q.y + 1.0, b.get_center().y); p.warp(m, 0); await t.wait(1.0)
		for i in 2:
			var best := Vector3.ZERO; var bn := Vector3.ZERO; var bd := 99.0
			if i == 1:
				for a in 24: var d := Vector3(sin(a * TAU / 24), 0.0, cos(a * TAU / 24)); var h := sp.intersect_ray(PhysicsRayQueryParameters3D.create(m, m + d * 9, 1)); if h and absf(h.normal.y) < .1 and h.position.distance_to(m) < bd: bd = h.position.distance_to(m); best = h.position; bn = h.normal
			var side := bn.cross(Vector3.UP); var from := m + Vector3(0, .1, 0) if i == 0 else best + bn * .7 + side * .7 + Vector3.UP * .45; var to := m + Vector3(1.0, -1.0, .4) if i == 0 else best - side * .2 + Vector3.UP * .3
			c.look_at_from_position(from, to); await t.wait(1.6); await t.shot("g_%s_%d" % [r, i])
	t.check(true, "x")
