## the door hand from the side, and dust before and after someone walks through a sunbeam
static func run(t) -> void:
	await t.start("ashby"); var p: Player = t.p(); p.third = true; p.hud.visible = false; await t.wait(.4)
	var c := Camera3D.new(); c.fov = 42; c.attributes = p.cam.attributes; t.ses.world.add_child(c)
	for side in [1.0, -1.0]:
		var d: Node = t.thing("d_kd"); d.a = 0.0; d.target = 0.0; d.pivot.rotation.y = 0.0; World.act("d_kd", "swing", {"side": 1.0}, 1); await t.wait(1.4)
		if absf(d.target) > .1: World.act("d_kd", "swing", {"side": 1.0}, 1); await t.wait(1.4)
		var n: Vector3 = d.global_basis.z * side; var k: Vector3 = d.point(); p.warp(Vector3(k.x, p.global_position.y, k.z) + n * .75, atan2(n.x, n.z)); p.warp(Vector3(k.x, d.global_position.y, k.z) + n * .75, atan2(n.x, n.z)); await t.wait(.4); await t.look_at(k); await t.wait(.4)
		c.global_position = k + n * 1.0 + d.global_basis.x * 1.15 + Vector3.UP * .45; c.look_at(k + n * .3 + Vector3.UP * .1); var L := OmniLight3D.new(); L.light_energy = .25; L.omni_range = 4; c.add_child(L); c.environment = p.cam.environment; c.current = true; print("  door ", side, " a=", d.a, " focus ", p.focus.verb(p) if p.focus else "-", " dist ", p.global_position.distance_to(k))
		t.inp()["interact"] = true; await t.wait(.08); t.inp()["interact"] = false; Engine.time_scale = 0.12
		for i in 8: await t.wait(.17); print("   step ", i, " a=%.2f hand=%s" % [d.a, not p.door_j.is_empty()]); await t.shot("hand_%s%d" % ["a" if side > 0 else "b", i])
		Engine.time_scale = 1.0
		await t.wait(1.0); p.cam.current = true; L.queue_free()
	t.check(true, "x")
