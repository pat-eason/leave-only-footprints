## dust in a window beam, seen against the light: still, with somebody running through it, then settling. Then the same by flashlight in the dark.
static func run(t) -> void:
	await t.start("ashby"); var p: Player = t.p(); p.third = true; p.hud.visible = false; var w: Node = t.ses.world
	p.warp(Vector3(.7, 3.65, 10.6), -PI / 2.0); await t.wait(1.0); var c := Camera3D.new(); c.fov = 55; c.attributes = p.cam.attributes; c.environment = p.cam.environment; w.add_child(c); c.look_at_from_position(Vector3(3.6, 5.0, 8.9), Vector3(2.4, 4.5, 12.6)); c.current = true
	await t.wait(3.0); await t.shot("dust0"); t.inp()["move"] = Vector2(0, -1); t.inp()["sprint"] = true; await t.wait(1.0); await t.shot("dust1"); t.inp()["move"] = Vector2.ZERO; t.inp()["sprint"] = false; await t.wait(1.2); await t.shot("dust2"); await t.wait(4.0); await t.shot("dust3"); await t.wait(8.0); await t.shot("dust4")
	c.queue_free(); p.cam.current = true; p.warp(Vector3(9.0, .05, 4.0), 0.0); p.third = false; await t.wait(.8); await t.tap("flashlight"); await t.wait(1.5); await t.shot("lamp0"); t.inp()["move"] = Vector2(0, -1); t.inp()["sprint"] = true; await t.wait(.8); t.inp()["move"] = Vector2.ZERO; p.yaw += PI; await t.wait(.7); await t.shot("lamp1")
	t.check(true, "x")
