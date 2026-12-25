## what lives in the house: finds one of each, puts it in the light and takes its picture; then checks that a mouse bolts, a bat drops and doorway threads snap. Needs a window for pictures.
const FROM := {"mouse": .34, "rat": .75, "fly": .07, "spider_house": .13, "spider_cellar": .22, "silverfish": .07, "woodlouse": .06, "beetle": .11, "bat_hang": .55}
static func run(t) -> void:
	Settings.v.tier = OS.get_environment("TIER") if OS.has_environment("TIER") else "high"; Settings.v.fullscreen = false; Settings.apply(); await t.start("ashby"); DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_WINDOWED); DisplayServer.window_set_size(Vector2i(1920, 1080)); t.root.scaling_3d_scale = .75; var p: Player = t.p(); p.third = false; p.hud.visible = false; var w: Node = t.ses.world; var v: Vermin = w.vermin; var c := Camera3D.new(); w.add_child(c); c.near = .012; c.far = 60.0; c.fov = 40
	c.cull_mask = 0xFFFFF & ~Rig.body_layer(p.pid) & ~p.rig.own_layer; await t.wait(1.0); await t.tap("flashlight"); var seen := {}
	for o in v.a: seen[o.kind] = int(seen.get(o.kind, 0)) + 1
	print("  lives here: ", seen); var want := OS.get_environment("ONLY").split(",", false)
	for k in FROM:
		if want and not k in want: continue
		var o: Dictionary; for q in v.a: if q.kind == k: o = q; break
		if not t.check(not o.is_empty(), "there is a " + k): continue
		var up: Vector3 = Vector3.UP; if k == "fly": up = o.x.basis.z.normalized(); o.pos = o.x * Vector3(o.p.x, o.p.y, .012)
		elif k == "spider_house": up = o.up
		elif k in ["mouse", "rat"]: o.u = .45; o.pos = o.A.lerp(o.B, .45); o.way = 1.0
		var mid: Vector3 = o.pos; for r in w.builder.rooms.values(): if absf(r.y - o.pos.y) < 2.9 and r.y <= o.pos.y + .1 and Geometry2D.is_point_in_polygon(Vector2(o.pos.x, o.pos.z), r.poly): mid = Vector3.ZERO; for q in r.poly: mid += Vector3(q.x, r.y, q.y) / r.poly.size()
		var side := Vector3(mid.x - o.pos.x, 0, mid.z - o.pos.z).normalized(); if side == Vector3.ZERO: side = Vector3.RIGHT
		var d: float = FROM[k]; var foot := Vector3(o.pos.x, mid.y + .05, o.pos.z) + side * 1.3; p.warp(foot, p.yaw); await t.wait(1.2)
		if k in ["mouse", "rat"]: o.state = "sniff"; o.t = 9.0; o.n.visible = true; o.v = .0; o.u = .45; o.way = 1.0
		elif k == "fly": o.state = "sit"; o.t = 9.0
		elif k != "bat_hang": o.state = "sit"; o.t = 9.0; o["v"] = 0.0
		await t.wait(.05); v.set_process(false); o.n.visible = true; await t.look_at(o.pos)
		var from: Vector3 = o.pos + (side * .75 + up * .65 + side.cross(Vector3.UP) * .45).normalized() * d
		if k in ["spider_cellar", "bat_hang"]: from = o.pos + (side * .8 + Vector3.DOWN * .7).normalized() * d
		var aim: Vector3 = o.pos + (Vector3.DOWN * .045 if k == "bat_hang" else up * d * .05); c.look_at_from_position(from, aim, Vector3.UP if absf((aim - from).normalized().y) < .98 else side); c.attributes = p.cam.attributes; c.environment = p.cam.environment; c.current = true; await t.wait(1.0); await t.shot("v_" + k)
		c.fov = 55; c.global_position = o.pos + (from - o.pos).normalized() * maxf(d * 4.0, .5); await t.wait(.3); await t.shot("w_" + k); c.fov = 40; v.set_process(true)
	if want and not "move" in want: return
	# a mouse in the open, a torch and somebody running: it goes, and is gone
	var m: Dictionary; for q in v.a: if q.kind == "mouse": m = q; break
	m.state = "sniff"; m.t = 9.0; m.u = .5; m.v = 0.0; m.n.visible = true; m.way = 1.0; m.pos = m.A.lerp(m.B, .5); var n3 := Vector3((m.B - m.A).z, 0, -(m.B - m.A).x).normalized(); if n3.dot(p.global_position - m.pos) < 0: n3 = -n3
	p.warp(m.pos + n3 * 1.2 + Vector3.UP * .05, p.yaw); c.look_at_from_position(m.pos + n3 * 1.0 + Vector3.UP * .55, m.pos); await t.wait(.02)
	for i in 5: v.set_process(false); await t.shot("run%d" % i); v.set_process(true); await t.wait(.06)
	await t.wait(3.0); t.check(m.state == "hid" and not m.n.visible, "the mouse has gone to ground"); var b: Dictionary; for q in v.a: if q.kind == "bat_hang" and q.has("fly"): b = q
	b.state = "out"; b.t = 0.0; b["at"] = b.pos + Vector3.DOWN * .1; b["v"] = Vector3.DOWN; b["turns"] = 11.0; p.warp(Vector3(8.2, 6.95, 7.6), p.yaw); await t.wait(1.2)
	for i in 4: v.set_process(false); c.look_at_from_position(b.fly.global_position + (Vector3(8.2, 8.3, 7.8) - b.fly.global_position).normalized() * .9, b.fly.global_position); await t.look_at(b.fly.global_position); await t.shot("bat%d" % i); v.set_process(true); await t.wait(.25)
	await t.wait(14.0); t.check(b.state == "hang", "the bat has settled again")
	var mo: Dictionary; for q in v.a: if q.kind == "moth": mo = q; break
	mo.state = "away"; mo.t = 0.0; p.warp(Vector3(12, .05, 5), p.yaw); await t.wait(3.0); t.check(mo.state == "in", "a moth has found the lamp"); c.look_at_from_position(p.cam.global_position, mo.pos); await t.shot("moth"); c.look_at_from_position(mo.pos + (p.cam.global_position - mo.pos).normalized() * .14, mo.pos); await t.shot("moth_near")
