## every distinct object of a stage on a grey sweep beside one tall soft window, whole and close.   STAGE=ashby  PART=i OF=n  ONLY=a,b
static func run(t) -> void:
	var id := OS.get_environment("STAGE") if OS.get_environment("STAGE") else "ashby"; await t.start(id); var w: Node = t.ses.world if t.ses.world else t.ses.get_node("Garage"); var p: Player = t.p(); p.hud.visible = false; await t.wait(2.5)
	var seen := {}; var only := OS.get_environment("ONLY").split(",", false)
	for n: Node in w.find_children("*", "", true, false):
		if not n is Node3D: continue
		var k := ""
		if n.has_meta("def"): k = String(n.get_meta("def").get("m", n.get_meta("def").get("t", "")))
		elif n is Door: k = "door"
		if k == "" or seen.has(k) or k in ["poi", "look", "light", "box"] or n.find_children("*", "MeshInstance3D", true, false).is_empty() and not n is MeshInstance3D: continue
		if only.size() and not k in only: continue
		seen[k] = n
	var ks: Array = seen.keys(); ks.sort(); var part := int(OS.get_environment("PART")); var of := maxi(1, int(OS.get_environment("OF"))); print("  objects ", ks.size())
	var O := Vector3(0, 300, 0); var r := Node3D.new(); t.root.add_child(r); r.global_position = O
	var e: Environment = p.cam.environment.duplicate() if p.cam.environment else w.env.duplicate(); e.background_mode = Environment.BG_COLOR; e.background_color = Color(.02, .02, .022); e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; e.ambient_light_color = Color(.55, .60, .68); e.ambient_light_energy = .10; e.volumetric_fog_enabled = false; e.fog_enabled = false; e.sdfgi_enabled = false; e.reflected_light_source = Environment.REFLECTION_SOURCE_DISABLED
	var c := Camera3D.new(); c.fov = 32; c.environment = e; c.attributes = CameraAttributesPractical.new(); c.near = .01; r.add_child(c); c.current = true; if w.get("sun"): w.sun.visible = false
	var fl := MeshInstance3D.new(); var pm := PlaneMesh.new(); pm.size = Vector2(40, 40); fl.mesh = pm; var fm := StandardMaterial3D.new(); fm.albedo_color = Color(.30, .285, .265); fm.roughness = .95; fl.material_override = fm; r.add_child(fl)
	var key := SpotLight3D.new(); key.light_color = Color(.96, .98, 1.0); key.shadow_enabled = true; key.spot_angle = 50; key.spot_attenuation = .0; key.light_size = .6; key.light_specular = 0.0; key.shadow_blur = 2.0; r.add_child(key); var fill := SpotLight3D.new(); fill.light_color = Color(.80, .87, 1.0); fill.spot_angle = 60; fill.spot_attenuation = 0.0; fill.light_specular = 0.0; r.add_child(fill); var rim := SpotLight3D.new(); rim.light_color = Color(1.0, .94, .86); rim.spot_angle = 60; rim.spot_attenuation = 0.0; r.add_child(rim)
	for i in range(part, ks.size(), of):
		if FileAccess.file_exists("%s/b_%s.jpg" % [t.out, ks[i].validate_filename()]) and OS.get_environment("REDO") == "": continue
		var src: Node3D = seen[ks[i]]; var n: Node3D = src.duplicate(0); var sc := src.global_basis.get_scale(); r.add_child(n); n.transform = Transform3D(Basis.from_scale(sc), Vector3.ZERO); n.visible = true
		var bb := AABB(); var got := false
		for m: MeshInstance3D in ([n] if n is MeshInstance3D else []) + n.find_children("*", "MeshInstance3D", true, false):
			if m.mesh == null: continue
			m.visibility_range_end = 0.0; m.layers = 1; m.gi_mode = GeometryInstance3D.GI_MODE_DISABLED; m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON; var a := r.global_transform.affine_inverse() * m.global_transform * m.get_aabb(); bb = bb.merge(a) if got else a; got = true
		if not got: n.queue_free(); continue
		n.position -= Vector3(bb.get_center().x, bb.position.y, bb.get_center().z); var h := bb.size.y; var L := maxf(bb.size.length(), .05); var mid := Vector3(0, h * .5, 0); key.position = mid + Vector3(-1.0, .70, .42).normalized() * L * 2.4; key.look_at(O + mid); key.spot_range = L * 8.0; key.light_energy = 3.0; fill.position = mid + Vector3(1.0, .5, 1.0).normalized() * L * 3.0; fill.look_at(O + mid); fill.spot_range = L * 9.0; fill.light_energy = .55; rim.position = mid + Vector3(.6, .8, -1.0).normalized() * L * 3.0; rim.look_at(O + mid); rim.spot_range = L * 9.0; rim.light_energy = .8
		for m: MeshInstance3D in ([n] if n is MeshInstance3D else []) + n.find_children("*", "MeshInstance3D", true, false): var wc := O + mid + Vector3(-1.0, .55, -.25).normalized() * L * 2.0; var wn := (O + mid - wc) * Vector3(1, 0, 1); wn = wn.normalized(); m.set_instance_shader_parameter("pane", Vector4(wc.x, wc.y, wc.z, L * .45)); m.set_instance_shader_parameter("pane_n", Vector4(wn.x, wn.z, L * .85, 2.5))
		var out: Image = null
		for v in 2:
			var dir := (Vector3(.42, .42, 1.0) if v == 0 else Vector3(.65, .62, 1.0)).normalized(); c.position = mid + dir * L * (1.95 if v == 0 else .85); c.look_at(O + mid + Vector3(0, h * .12 * v, 0)); for q in 4: await t.get_tree().process_frame
			await RenderingServer.frame_post_draw; var im: Image = t.root.get_texture().get_image(); im.resize(960, 540, Image.INTERPOLATE_BILINEAR); im.convert(Image.FORMAT_RGB8)
			if out == null: out = Image.create(1920, 540, false, Image.FORMAT_RGB8)
			out.blit_rect(im, Rect2i(0, 0, 960, 540), Vector2i(960 * v, 0))
		out.save_jpg("%s/b_%s.jpg" % [t.out, ks[i].validate_filename()], .92); n.queue_free()
	t.check(true, "x")
