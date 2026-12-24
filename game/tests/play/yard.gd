## outdoors belongs to the ground floor's map page, and every emote on the wheel really plays
static func run(t) -> void:
	await t.start("ashby"); var p: Player = t.p(); var w: Node = t.ses.world
	for q in [Vector3(2.87, -.9, 22.96), Vector3(8, -.9, 18), Vector3(-9, -.9, 5), Vector3(8, -.9, -9)]: t.check(w.locate(q) == ["first", ""], "yard %s is %s" % [q, w.locate(q)])
	t.check(w.locate(Vector3(8.6, 0.0, 11.8)) == ["first", "foyer"], "foyer is still the foyer"); t.check(w.locate(Vector3(7.6, -2.9, 7.4))[0] == "cellar", "cellar is still the cellar: %s" % [w.locate(Vector3(7.6, -2.9, 7.4))])
	for id in w.builder.rooms:
		var r: Dictionary = w.builder.rooms[id]; var c := Vector2.ZERO; for v in r.poly: c += v / r.poly.size()
		if w.builder.room_at(r.def.level, c) == id and w.locate(Vector3(c.x, r.y, c.y)) != [r.def.level, id]: t.check(false, "%s reads as %s" % [id, w.locate(Vector3(c.x, r.y, c.y))])
	for e in Rig.EMOTES:
		p.rig.emote(e); await t.wait(.25); var a: String = (p.rig.bt.get_node("e") as AnimationNodeAnimation).animation; t.check(p.rig.ap.has_animation(a) and p.rig.emoting(), "%s plays %s" % [e, a]); p.rig.stop_emote(); await t.wait(.35)
