## pictures of what hands, doors, dust and water look like
static func run(t) -> void:
	await t.start("ashby"); var p: Player = t.p(); var w: Node = t.ses.world; p.hud.get_children().map(func(c) -> int: return 0); await t.wait(.6)
	# a door, from behind the shoulder
	p.third = true; var d: Node = t.thing("d_kd"); var k: Vector3 = d.point(); if absf(d.target) > .1: d.a = 0.0; d.target = 0.0; d.pivot.rotation.y = 0.0; await t.wait(.3)
	var n: Vector3 = d.global_basis.z; p.warp(d.global_position + n * .85 + d.global_basis.x * .25, atan2(n.x, n.z)); await t.wait(.6); await t.look_at(d.point()); await t.wait(.3); print("  focus ", p.focus.verb(p) if p.focus else "-")
	t.inp()["interact"] = true; await t.wait(.08); t.inp()["interact"] = false; await t.wait(.27); await t.shot("door_a"); await t.wait(.35); await t.shot("door_b")
	# something in the hand
	p.warp(Vector3(3.6, .05, 10.2), 2.6); await t.wait(.3); var ex: Array = w.find_children("*", "Node3D", true, false).filter(func(q) -> bool: return q is Examine or q is Pickup); print("  things to lift ", ex.map(func(q) -> String: return str(q.id)))
	for q in ex.slice(0, 40):
		if str(q.id) in ["jewel", "k_library"]:
			var at: Vector3 = q.point(); var c: Vector3 = w.sound.rooms[w.locate(at)[1]].at; var dir := (c - at); dir.y = 0; dir = dir.normalized(); p.warp(Vector3(at.x, 0, at.z) + dir * .75 + Vector3.UP * (w.sound.rooms[w.locate(at)[1]].y + .05), 0); await t.wait(.3); await t.look_at(at); await t.wait(.4); print("  ", q.id, " offers ", p.focus.verb(p) if p.focus else "-"); await t.tap("interact"); await t.wait(1.3); await t.shot("held_%s_third" % q.id); t.inp()["look"] = Vector2(.8, .3); await t.wait(.7); t.inp()["look"] = Vector2.ZERO; await t.shot("held_%s_turned" % q.id); p.third = false; await t.wait(.7); await t.shot("held_%s_first" % q.id); p.third = true; await t.tap("interact"); await t.wait(1.6)
	t.check(true, "shot")
