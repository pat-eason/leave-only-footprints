## the wall finishes, each by daylight in its own room.   SET=0|1
static func run(t) -> void:
	await t.start("ashby"); var p: Player = t.p(); p.third = false; p.hud.visible = false; var w: Node = t.ses.world; var ids: Array = [["foyer", "front_parlor", "back_parlor", "library", "dining"], ["master", "ruth_room", "thomas_room", "maid", "nursery"]][int(OS.get_environment("SET"))]
	for id: String in ids:
		var r: Dictionary = w.builder.rooms[id]; var lo: Vector2 = r.poly[0]; var hi: Vector2 = r.poly[0]; for v in r.poly: lo = lo.min(v); hi = hi.max(v)
		var c := (lo + hi) * .5; p.warp(Vector3(c.x, r.y + .05, c.y), .8); p.pitch = .02; await t.wait(2.4); await t.shot("pp_%s_a" % id); p.yaw += 2.2; await t.wait(1.2); await t.shot("pp_%s_b" % id)
	t.check(true, "x")
