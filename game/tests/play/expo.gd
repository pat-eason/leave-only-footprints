## the same views under several settings: SETS="scale:max:lift,..." VIEWS=parlor,stair
static func run(t) -> void:
	await t.start("ashby"); t.p().third = true; await t.wait(1.0); t.p().hud.visible = OS.get_environment("HUD") != ""; var only := OS.get_environment("VIEWS")
	for q in [["parlor", 5.2, .05, 10.5, 1.2, -.05], ["stair", 8.0, .05, 8.2, 0.0, .05], ["master", 5.3, 3.65, 8.6, 2.3, -.1], ["cellar", 8.0, -2.85, 11.0, 0.0, 0.0], ["kitchen", 11.5, .05, -1.6, 2.6, -.1], ["porch", 8.6, -.9, 20.5, 0.0, .05]]:
		if only and not q[0] in only.split(","): continue
		t.p().warp(Vector3(q[1], q[2], q[3]), q[4]); t.p().pitch = q[5]
		for s in OS.get_environment("SETS").split(","):
			var a: PackedFloat64Array = s.split_floats(":"); var c: CameraAttributesPractical = t.p().cam.attributes; c.auto_exposure_scale = a[0]; c.auto_exposure_max_sensitivity = a[1]; c.auto_exposure_speed = 8.0
			if a.size() > 3: t.p().rim_k = a[3]
			if a.size() > 2: RenderingServer.lightmap_set_baked_exposure_normalization(t.ses.world.get_meta("lm"), 1.0 / a[2])
			await t.wait(1.3); await t.shot("e_%s_%s" % [q[0], s.replace(":", "_")])
	t.check(true, "done")
