static func lum(t) -> float:
	for k in 25: await t.get_tree().process_frame
	await RenderingServer.frame_post_draw; var im: Image = t.get_viewport().get_texture().get_image(); var s := 0.0
	for x in range(880, 940, 6): for y in range(610, 660, 5): s += im.get_pixel(x, y).get_luminance() / 100.0
	return s
static func run(t) -> void:
	await t.start("ashby"); await t.put(8.6, -2.85, 11.0); t.p().yaw = 0.0; await t.tap("flashlight"); await t.wait(1.8); var w: Node = t.ses.world; var p: Player = t.p(); var env: Environment = p.cam.get_world_3d().environment; print("  base %.3f" % await lum(t))
	env.reflected_light_source = Environment.REFLECTION_SOURCE_DISABLED; print("  no sky reflection %.3f" % await lum(t)); await t.shot("noreflect"); env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	print("  back %.3f" % await lum(t)); env.fog_enabled = false; print("  no depth fog %.3f" % await lum(t)); env.fog_enabled = true; p.fill.visible = false; print("  no fill %.3f (e %.2f)" % [await lum(t), p.fill.light_energy]); p.fill.visible = true
	for q in w.find_children("*", "ReflectionProbe", true, false):
		var bb := AABB(q.position - q.size * .5, q.size); if bb.has_point(p.eye_pos()): print("  probe here ", q.size, " at ", q.position, " intensity ", q.intensity)
	t.check(true, "measured")
