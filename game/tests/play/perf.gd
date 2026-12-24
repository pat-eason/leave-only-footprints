## frame cost standing in the heaviest spots, real lighting. TIER=low|medium|high|ultra RES=1920x1080 GI=1
static func run(t) -> void:
	if OS.get_environment("TIER"): Settings.v.tier = OS.get_environment("TIER")
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED); var two := OS.get_environment("SPLIT") != ""; var t0 := Time.get_ticks_msec(); await t.start("ashby", two); var res := OS.get_environment("RES").split("x")
	if res.size() == 2: var sz := Vector2i(int(res[0]), int(res[1])); DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_WINDOWED); await t.wait(.3); DisplayServer.window_set_flag(DisplayServer.WINDOW_FLAG_BORDERLESS, true); DisplayServer.window_set_size(sz); await t.wait(.5); t.check(DisplayServer.window_get_size() == sz, "window really is %s (got %s, drawing %s)" % [sz, DisplayServer.window_get_size(), t.get_viewport().get_visible_rect().size])
	print("  load ms ", Time.get_ticks_msec() - t0, " tier ", Settings.v.tier, " size ", DisplayServer.window_get_size()); if two: t.p(2).warp(Vector3(8.6, .05, 1.0), 0.6)
	for s in [["foyer", 8, .05, 11.8, 0.0, 0.0], ["kitchen", 11.5, .05, -1.6, 2.6, -.1], ["porch", 8.6, -.9, 20.5, 0.0, .05], ["cellar", 8.5, -2.85, 11.5, 0.0, 0.0], ["trunk", 10.5, 6.95, 9.0, 1.0, -.1]]:
		t.p().warp(Vector3(s[1], s[2], s[3]), s[4]); t.p().pitch = s[5]; if not t.p().torch_on and s[0] == "cellar": await t.tap("flashlight")
		await t.wait(.8); var ds := []; var last := Time.get_ticks_usec()
		for k in 90: await t.get_tree().process_frame; var n := Time.get_ticks_usec(); ds.append((n - last) / 1000.0); last = n
		ds.sort(); print("  %-8s median %.1f ms  p95 %.1f ms  draws %d  tris %.1fM" % [s[0], ds[45], ds[85], RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME), RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME) / 1e6]); await t.shot("%s_%s" % [Settings.v.tier, s[0]])
	t.check(true, "measured"); print("  vram MB ", int(RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_VIDEO_MEM_USED) / 1048576.0))
