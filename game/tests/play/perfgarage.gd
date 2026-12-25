## frame time in the setup room from its worst corners. TIER= RES=1920x1080
static func run(t) -> void:
	if OS.get_environment("TIER"): Settings.v.tier = OS.get_environment("TIER")
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED); await t.start("garage"); var res := OS.get_environment("RES").split("x")
	if res.size() == 2: var sz := Vector2i(int(res[0]), int(res[1])); DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_WINDOWED); await t.wait(.3); DisplayServer.window_set_flag(DisplayServer.WINDOW_FLAG_BORDERLESS, true); DisplayServer.window_set_size(sz); await t.wait(.5); t.check(DisplayServer.window_get_size() == sz, "window really is %s" % sz)
	for y in [0.0, 1.6, 3.14, -1.6]:
		t.p().yaw = y; await t.wait(.7); var ds := []; var last := Time.get_ticks_usec()
		for k in 80: await t.get_tree().process_frame; var n := Time.get_ticks_usec(); ds.append((n - last) / 1000.0); last = n
		ds.sort(); print("  %s yaw %.1f median %.1f ms p95 %.1f draws %d tris %.1fM" % [Settings.v.tier, y, ds[40], ds[76], RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME), RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME) / 1e6]); await t.shot("g_%s_%d" % [Settings.v.tier, int(y * 10)])
	t.check(true, "measured")
