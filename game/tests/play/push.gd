## furniture: nothing jumps when it is woken, a chair in the way can be shoved aside, and it stays where it was left
static func run(t) -> void:
	await t.start("ashby"); var w: Node = t.ses.world; var all: Array = w.find_children("*", "RigidBody3D", true, false).filter(func(n) -> bool: return n is Loose); print("  %d things can be pushed" % all.size()); t.check(all.size() > 60, "plenty can be pushed")
	var was := {}; for l: Loose in all: was[l] = l.global_transform
	for l: Loose in all: l._wake(1)
	await t.wait(2.5); var bad := []
	for l: Loose in all:
		var m: float = (was[l].origin as Vector3).distance_to(l.global_position); var tip := l.global_basis.y.angle_to(was[l].basis.y); var d: float = w.water_depth(l.global_position)
		if (m > .12 or tip > .25) and d < .02: bad.append("%s %.2fm %.0fdeg" % [l.id, m, rad_to_deg(tip)])
	print("  moved by themselves: ", bad); t.check(bad.size() == 0, "nothing jumps when woken (%d)" % bad.size())
	for l: Loose in all: l.global_transform = was[l]; l.to = l.transform; l.linear_velocity = Vector3.ZERO; l.angular_velocity = Vector3.ZERO; l.freeze = true
	await t.wait(.2)
	for k in ["painted_wooden_chair_01", "WoodenChair_01", "wooden_crate_01", "ArmChair_01"]:
		var ok := false; var best := 0.0; var n := 0
		for l: Loose in all:
			if not l.id.begins_with("mv_" + k) or w.water_depth(l.global_position) > .02 or ok or n > 3: continue
			n += 1; var at := l.global_position; var room: String = w.locate(at + Vector3.UP * .5)[1]; var c: Vector3 = w.sound.rooms[room].at if w.sound.rooms.has(room) else at + Vector3.BACK
			for a in 8:      # come at it from any side there is room to stand
				var dir := Vector3.BACK.rotated(Vector3.UP, a * TAU / 8.0); var from := at - dir * (.75 + maxf(l.box.size.x, l.box.size.z) * .5); if w.locate(from + Vector3.UP * .5)[1] != room: continue
				var q := PhysicsShapeQueryParameters3D.new(); q.shape = CapsuleShape3D.new(); q.shape.radius = .27; q.shape.height = 1.5; q.transform.origin = from + Vector3.UP * .85; q.collision_mask = 1; if not t.p().get_world_3d().direct_space_state.intersect_shape(q, 1).is_empty(): continue
				t.p().warp(from + Vector3.UP * .03, 0); t.p().yaw = atan2(-dir.x, -dir.z); await t.wait(.15); var s: Vector3 = l.global_position; t.inp()["move"] = Vector2(0, -1); await t.wait(1.3); t.inp()["move"] = Vector2.ZERO; var m := s.distance_to(l.global_position); best = maxf(best, m); if m > .25: ok = true; break
		t.check(ok, "%s slides when walked into (%.2f m)" % [k, best])
	var bl: Loose = all.filter(func(l: Loose) -> bool: return l.id.begins_with("mv_wine_barrel_01"))[0]; bl.global_position = Vector3(9.0, .02, 5.4); bl.to = bl.transform; t.p().warp(Vector3(9.0, .05, 4.2), PI)      # a full-size barrel, out on the hall floor where nothing else is in its way
	await t.wait(.3); var b0 := bl.global_position; t.inp()["move"] = Vector2(0, -1); await t.wait(2.0); t.inp()["move"] = Vector2.ZERO; var bm := b0.distance_to(bl.global_position); t.check(bm > .25, "barrel (%.0f kg) shifts, slowly (%.2f m in 2 s)" % [bl.mass, bm])
	await t.wait(1.5); var woken := all.filter(func(l: Loose) -> bool: return not l.freeze); t.check(woken.is_empty(), "everything settles again (%d still awake)" % woken.size()); var sv := 0; for l: Loose in all: if l.freeze and l.global_transform.origin.distance_to(was[l].origin) > .05 and World.state.get(l.id, {}).has("p"): sv += 1
	t.check(sv > 0, "%d new places are kept in the save" % sv)
