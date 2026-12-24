## straight-down cutaway of every level, for checking the layout by eye
static func run(t) -> void:
	await t.start("ashby"); var w: Node = t.ses.world; var c := Camera3D.new(); w.add_child(c); c.projection = Camera3D.PROJECTION_ORTHOGONAL; c.size = 21.5; c.near = 0.01; c.far = 2.6; c.rotation_degrees = Vector3(-90, 0, 0); c.cull_mask = 0xFFFFF
	var e := Environment.new(); e.background_mode = Environment.BG_COLOR; e.background_color = Color(.05, .05, .06); e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; e.ambient_light_color = Color.WHITE; e.ambient_light_energy = 1.0; c.environment = e
	t.p().hud.visible = false
	for l in w.builder.levels: c.global_position = Vector3(6, float(w.builder.levels[l].y) + 1.95, 4.2); c.current = true; await t.wait(.7); await t.shot("plan_" + l)
	t.check(true, "drawn")
