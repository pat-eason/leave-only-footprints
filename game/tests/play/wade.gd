## the flood: you can walk in, never past the shoulders, and things float
static func run(t) -> void:
	await t.start("ashby"); var w: Node = t.ses.world; var top: float = w.water_y; print("  water at ", top)
	t.p().warp(Vector3(6.4, .05, 1.9), 0); await t.wait(.3); await t.walk([[6.4, -2.7]], 1, 9.0); var p: Player = t.p(); print("  feet %s depth %.2f stance %s" % [p.global_position, p.water, p.stance])
	var deep := 0.0; var under := false
	for a in [[6.1, -3.6], [7.7, -3.6], [8.4, -1.5], [8.6, 1.6], [8.6, 3.4], [8.2, 6.0]]:
		var ok: bool = await t.walk([a], 1, 7.0); deep = maxf(deep, w.water_depth(p.global_position)); under = under or p.eye_pos().y < w.water_y + .02; if not ok: print("  stuck on the way to ", a, " by ", t._blockers(1), " hint ", p._wade(Vector3(0, 0, 1)), " near ", w.get_tree().get_nodes_in_group("loose").filter(func(l) -> bool: return l.global_position.distance_to(p.global_position) < 2.2).map(func(l) -> String: return "%s %s" % [l.id, l.global_position])); break
	print("  walked to %s, deepest %.2f" % [p.global_position, deep]); t.check(w.locate(p.global_position)[1] != "cellar_stair", "and across the cellar (%s)" % w.locate(p.global_position)[1]); t.check(deep > .5, "you can wade in (%.2f m)" % deep); t.check(deep < Player.DEEP.stand + .06, "never past the shoulders (%.2f m)" % deep); t.check(not under, "eyes stay above the water")
	await t.tap("crouch"); await t.wait(.6); t.check(p.eye_pos().y > w.water_y, "crouching in deep water does not put you under (%s)" % p.stance)
	var sd: Node = t.thing("d_strong"); t.check(sd.held_by_water(), "the flood holds the strongroom shut"); t.check(not w._clue_lit(), "and hides the chalk")
	var f := w.get_tree().get_nodes_in_group("afloat"); print("  afloat: %d" % f.size())
	t.check(f.size() > 3, "crates and barrels float"); var hi := 0; for l in f: if absf(l.global_position.y + l.box.position.y + l.box.size.y * .5 - w.water_y) < .5: hi += 1
	t.check(hi >= f.size() * .8, "at the surface (%d of %d)" % [hi, f.size()])
	w.set_water(0.0); var t0 := Time.get_ticks_msec(); while w.draining() and Time.get_ticks_msec() - t0 < 25000: await t.wait(.3)
	t.check(not sd.held_by_water(), "drained, the strongroom is only locked"); await t.wait(1.5); var low := 0; for l in w.get_tree().get_nodes_in_group("loose"): if l.global_position.y < -2.0 and l.global_position.y > -3.05: low += 1
	print("  on the cellar floor again: ", low); print("  drained to %.2f in %.1f s" % [w.water_y, (Time.get_ticks_msec() - t0) / 1000.0]); t.p().warp(Vector3(8, -2.85, 8), 0); await t.wait(.4); t.check(w.water_depth(p.global_position) < Player.DEEP.stand, "the long cellar can be walked once it is part drained")
