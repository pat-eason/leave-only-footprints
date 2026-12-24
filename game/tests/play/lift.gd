## a lifted page: do the hands reach it, and do they stay behind it? both views
static func run(t) -> void:
	await t.start("ashby"); var p: Player = t.p(); var ex: Examine = null
	for i in Interactable.all: if i is Examine and i.def.has("text") and i.is_visible_in_tree() and i.global_position.y > 0.3 and i.global_position.y < 1.6 and i.global_position.z > 2.6: ex = i; break
	var at := ex.point()
	for third in [true, false]:
		p.third = third; var fw := Vector3(at.x, .05, at.z)
		for a in 16:
			var c := fw + Vector3(sin(a * TAU / 16), 0, cos(a * TAU / 16)) * .95; await t.put(c.x, .05, c.z); await t.look_at(at); await t.wait(.1); if p.global_position.distance_to(c) < .3 and p.focus == ex: break
		await t.tap("interact"); await t.wait(1.8); t.check(p.hud.ex == ex, "lifted, %s" % ("over the shoulder" if third else "first person")); await t.wait(.1)
		for i in 2: t.check(p.rig.mod.short[i] < .03, "%s hand reaches the page (%.3f m short)" % [["left", "right"][i], p.rig.mod.short[i]])
		await t.shot("lift_%s" % ("third" if third else "first")); await t.tap("interact"); await t.wait(1.2)
