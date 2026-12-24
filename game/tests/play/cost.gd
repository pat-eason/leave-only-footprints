## what each feature costs: median frame time at a few spots with one thing switched off at a time. TIER=medium GI=1
static func run(t) -> void:
	if OS.get_environment("TIER"): Settings.v.tier = OS.get_environment("TIER")
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED); await t.start("ashby"); var w: Node = t.ses.world; var cam: Camera3D = t.p().cam
	var areas: Array = w.find_children("*", "Light3D", true, false).filter(func(l): return l.get_parent() is WindowLight); var omnis: Array = w.find_children("*", "OmniLight3D", true, false).filter(func(l): return l.visible); var grounds: Array = w.find_children("*", "MultiMeshInstance3D", true, false).filter(func(m): return m.multimesh.mesh in ["grass_a", "grass_b", "weed", "ivy", "beech_0", "beech_1", "beech_2", "maple_0", "maple_1", "bush_0", "sapling_0", "sapling_1"].map(func(k): return Kit.mesh(k))); var scat: Array = w.find_children("Scatter_*", "Node3D", true, false); var small: Array = w.find_children("*", "MultiMeshInstance3D", true, false)
	print("  areas %d omnis %d grounds %d scatter %d multimesh %d" % [areas.size(), omnis.size(), grounds.size(), scat.size(), small.size()])
	for s in [["foyer", 8, .05, 11.8, 0.0], ["cellar", 8.5, -2.85, 11.5, 0.0], ["porch", 8.6, -.9, 20.5, 0.0]]:
		t.p().warp(Vector3(s[1], s[2], s[3]), s[4]); await t.wait(.8); var o := "  %-7s all %.1f" % [s[0], await _ms(t)]; var e: Environment = cam.environment if cam.environment else w.env; areas = w.find_children("*", "Light3D", true, false).filter(func(l): return l.get_parent() is WindowLight)
		for l in areas: l.shadow_enabled = false
		o += " | area shadows off %.1f" % await _ms(t); var vis := areas.map(func(l): return l.visible); w.find_children("*", "", true, false).filter(func(n): return n is WindowLight).map(func(n): n.set_process(false))
		for l in areas: l.visible = false
		o += " | areas off %.1f" % await _ms(t)
		for i in areas.size(): areas[i].visible = vis[i]; areas[i].shadow_enabled = true
		e.volumetric_fog_enabled = false; o += " | fog off %.1f" % await _ms(t); e.volumetric_fog_enabled = true
		e.ssao_enabled = false; o += " | ssao off %.1f" % await _ms(t); e.ssao_enabled = true
		for n in grounds: n.visible = false
		o += " | yard off %.1f" % await _ms(t)
		for n in grounds: n.visible = true
		if w.sun: w.sun.shadow_enabled = false; o += " | sun shadow off %.1f" % await _ms(t); w.sun.shadow_enabled = true
		var gi: Array = w.find_children("*", "VoxelGI", true, false); for n in gi: n.visible = false
		o += " | gi off %.1f" % await _ms(t)
		for n in gi: n.visible = true
		print(o); w.find_children("*", "", true, false).filter(func(n): return n is WindowLight).map(func(n): n.set_process(true))
	t.check(true, "measured")
static func _ms(t) -> float:
	for k in 8: await t.get_tree().process_frame
	var ds := []; var last := Time.get_ticks_usec(); for k in 45: await t.get_tree().process_frame; var n := Time.get_ticks_usec(); ds.append((n - last) / 1000.0); last = n
	ds.sort(); return ds[22]
