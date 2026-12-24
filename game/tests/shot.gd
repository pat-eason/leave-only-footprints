extends SceneTree
## godot --path game -s tests/shot.gd -- out_dir name:x,y,z:tx,ty,tz[:flash] ...
func _initialize() -> void: _run()
func _run() -> void:
	await process_frame
	var a := OS.get_cmdline_user_args(); var out := a[0]; DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED); DisplayServer.window_set_size(Vector2i(1280, 720)); root.size = Vector2i(1280, 720)
	var t0 := Time.get_ticks_msec(); var w: Node3D = load("res://core/stage_world.gd").new(); root.add_child(w); w.load_stage(OS.get_environment("STAGE") if OS.get_environment("STAGE") else "ashby", {"preview": true}); print("build ms ", Time.get_ticks_msec() - t0)
	var cam := Camera3D.new(); cam.fov = 78; cam.near = 0.05; root.add_child(cam); cam.current = true; cam.attributes = w.cam_attributes()
	var fl := SpotLight3D.new(); fl.spot_range = 18; fl.spot_angle = 32; fl.light_energy = 6; fl.shadow_enabled = true; fl.light_color = Color(1, .95, .86); cam.add_child(fl); fl.position = Vector3(.2, -.15, 0)
	for i in 20: await process_frame
	for s in a.slice(1):
		var p := s.split(":"); var e := p[1].split_floats(","); var t := p[2].split_floats(","); cam.position = Vector3(e[0], e[1], e[2]); cam.look_at(Vector3(t[0], t[1], t[2])); fl.visible = p.size() > 3 and p[3] == "flash"
		for i in 75: await process_frame
		var t1 := Time.get_ticks_usec(); for i in 20: await process_frame
		print(p[0], " ", (Time.get_ticks_usec() - t1) / 20000.0, " ms  draws ", RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME), " tris ", RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME))
		root.get_texture().get_image().save_jpg(out + "/" + p[0] + ".jpg", 0.9)
	quit()
