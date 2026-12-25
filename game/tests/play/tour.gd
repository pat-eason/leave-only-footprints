## every room, over the shoulder, from the corner with the longest view.   HALF=i OF=n: every nth room, starting at i   LAMP=1 with the flashlight on
static func run(t) -> void:
	await t.start("ashby"); var p: Player = t.p(); p.third = true; p.hud.visible = false; await t.wait(1.2); var rs: Array = t.ses.world.builder.rooms.values().filter(func(r) -> bool: return not r.def.get("minor", false)); var half := int(OS.get_environment("HALF")); var sp: PhysicsDirectSpaceState3D = p.get_world_3d().direct_space_state
	print("  rooms ", rs.size()); if OS.get_environment("LAMP") == "1": await t.tap("flashlight")
	var n := maxi(1, int(OS.get_environment("OF")))
	for k in range(half, rs.size(), n):
		var r: Dictionary = rs[k]; var c := Vector2.ZERO; for v in r.poly: c += v / r.poly.size()
		var best := Vector3.ZERO; var bs := -1.0; var by := 0.0
		for i in 60:
			var v: Vector2 = r.poly[i % r.poly.size()].lerp(c, randf_range(.18, .6)); var q := PhysicsShapeQueryParameters3D.new(); var cp := CapsuleShape3D.new(); cp.radius = .3; cp.height = 1.6; q.shape = cp; q.collision_mask = 1; q.transform.origin = Vector3(v.x, r.y + .95, v.y); if not sp.intersect_shape(q, 1).is_empty(): continue
			for a in 12:
				var d := Vector3.FORWARD.rotated(Vector3.UP, a * TAU / 12.0); var o := Vector3(v.x, r.y + 1.5, v.y); var h := sp.intersect_ray(PhysicsRayQueryParameters3D.create(o, o + d * 9.0, 1)); var bk := sp.intersect_ray(PhysicsRayQueryParameters3D.create(o, o - d * 1.1, 1)); var s: float = (o.distance_to(h.position) if h else 6.0) - (0.0 if bk.is_empty() else 1.5); if s > bs: bs = s; best = Vector3(v.x, r.y + .05, v.y); by = a * TAU / 12.0
		if bs < 0.0: print("  no spot in ", r.def.get("id", "?")); continue
		p.warp(best, by); p.pitch = -.10; await t.wait(2.1); await t.shot("r_%02d_%s" % [k, r.def.get("id", "x")])
	t.check(true, "x")
