## pictures of yourself, the flashlight and the flood
static func run(t) -> void:
	await t.start("ashby"); var p: Player = t.p(); var w: Node = t.ses.world; p.hud.get_children().map(func(c) -> int: return 0); await t.wait(.6)
	# looking down at yourself
	p.third = false; p.warp(Vector3(4.2, .05, 10.6), 1.6); p.pitch = -1.35; await t.wait(.6); await t.shot("down"); p.pitch = 0.0
	# torch in the dark
	p.third = true; p.warp(Vector3(11.5, .05, -1.6), 2.6); await t.tap("flashlight"); await t.wait(1.2); await t.shot("torch_kitchen"); p.warp(Vector3(8.0, .05, 8.2), 0); await t.wait(1.0); await t.shot("torch_stair")
	# in the flood
	p.warp(Vector3(9.2, -2.85, 1.0), .3); await t.wait(1.4); await t.shot("flood_third"); p.warp(Vector3(8.0, -2.85, 11.5), 0); t.inp()["move"] = Vector2(0, -1); await t.wait(1.8); await t.shot("flood_wade"); t.inp()["move"] = Vector2.ZERO; p.third = false; p.pitch = -.35; await t.wait(.8); await t.shot("flood_first"); t.check(true, "shot")
