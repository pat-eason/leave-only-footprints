## portraits of single objects from a clear side, lit as they stand.   LIST=model,model
static func run(t) -> void:
	Dress.off = OS.get_environment("NODRESS") == "1"
	await t.start("ashby"); var p: Player = t.p(); p.hud.visible = false; var w: Node = t.ses.world; await t.wait(2.0); var c := Camera3D.new(); c.fov = 38; c.attributes = p.cam.attributes; c.environment = p.cam.environment; w.add_child(c); c.current = true; c.cull_mask = p.cam.cull_mask & ~(63 << 10); var sp: PhysicsDirectSpaceState3D = p.get_world_3d().direct_space_state
	for name in OS.get_environment("LIST").split(","):
		var best: Node3D = null; var bc := Vector3.ZERO; var bd := Vector3.ZERO; var bs := -1.0
		for n: Node in w.find_children("*", "", true, false):
			if not n is Node3D or not n.has_meta("def") or String(n.get_meta("def").get("m", n.get_meta("def").get("t", ""))) != name: continue
			var bb: AABB = n.global_transform * Kit.aabb(n); var o := bb.get_center(); var L := maxf(bb.size.length() * 1.25, .42)
			for a in 12:
				var d := Vector3(sin(a * TAU / 12), .55, cos(a * TAU / 12)).normalized(); var from := o + d * L; var h := sp.intersect_ray(PhysicsRayQueryParameters3D.create(from, o, 1)); if h and h.position.distance_to(o) > bb.size.length() * .55: continue
				if String(w.locate(from)[1]) != String(w.locate(o)[1]): continue
				var s: float = w.daylight(String(w.locate(o)[1])) + (.3 if h.is_empty() else .15) + randf() * .01; if s > bs: bs = s; best = n; bc = o; bd = from
		if best == null: print("  no ", name); continue
		var bk := bd + (bd - bc).normalized() * 1.6; p.warp(Vector3(bk.x, w.builder.rooms[w.locate(bd)[1]].y + .05, bk.z), 0); c.look_at_from_position(bd, bc); await t.wait(2.0); await t.shot("o_" + name)
	t.check(true, "x")
