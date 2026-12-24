## the house from the yard, all round
static func run(t) -> void:
	await t.start("ashby"); var c := Camera3D.new(); t.ses.world.add_child(c); c.fov = 52; c.far = 300; t.p().hud.visible = false; c.environment = t.p().cam.environment; c.attributes = t.p().cam.attributes; t.p().rig.visible = false
	var V := {"front": [Vector3(3, .8, 27), Vector3(6, 5, 8)], "tower": [Vector3(-13, .8, 22), Vector3(1, 5, 9)], "west": [Vector3(-16, 1, 3), Vector3(3, 4.5, 6)], "back": [Vector3(16, 1, -16), Vector3(8, 4, 2)], "porch": [Vector3(5.5, .9, 17.6), Vector3(8.6, 1.4, 12)], "gate": [Vector3(8.4, .75, 20.5), Vector3(7.6, 3.2, 10)]}
	var a := OS.get_cmdline_user_args(); var pick := a.slice(2)
	for k in V: if pick.is_empty() or k in pick: c.global_position = V[k][0]; c.look_at(V[k][1]); c.current = true; await t.wait(1.1); await t.shot("o_" + k)
	t.check(true, "drawn")
