## rotten bays: light and crouched is fine, heavy or running is not; falling hurts, fall damage and hard hat
static func run(t) -> void:
	await t.start("ashby"); var w: Node = t.ses.world.weak[0]; print("  ", w.id, " cap ", w.cap, " load ", t.p().load_kg()); await t.put(4.0, 3.65, 4.0); await t.tap("crouch"); t.check(await t.walk([[.9, 4.0], [4.0, 4.0]]), "crossed crouched at %.0f kg" % t.p().load_kg()); t.check(not w.broken, "held")
	for g in ["scope_ladder", "rope", "panel_light", "water"]: t.p().take(g)
	print("  now ", t.p().load_kg(), " kg"); await t.tap("crouch"); await t.walk([[2.2, 4.0]]); await t.wait(1.0); t.check(not w.broken, "stands still on it, just under the limit"); t.inp()["sprint"] = true
	for k in 4:
		if w.broken: break
		await t.walk([[1.5, 4.0], [2.9, 4.0]], 1, 1.5)
	t.inp()["sprint"] = false; t.check(w.broken, "gave way when they ran on it"); await t.wait(2.5); t.check(t.p().level == "first", "fell to %s health %d" % [t.p().room, t.p().health]); t.check(t.p().health < 95 and t.p().health > 5, "hurt, not dead")
	t.p().hurt_by(200); await t.wait(6.5); t.check(t.p().mode == Player.M.WALK and t.p().global_position.z > 15, "woke at the car %s" % t.p().global_position)
