## going home happens at the van and nowhere else; in co-op nobody is left behind
static func run(t) -> void:
	await t.start("ashby", true); t.ses.open("pause", 1); await t.wait(.3); var b = t.ses.ui.get_node("Board"); var words := []
	for q in b.find_children("*", "Button", true, false): words.append(q.text)
	t.check(not words.any(func(w): return "home" in w.to_lower()), "pause menu can't send you home: %s" % [words]); b.close(); await t.wait(.2)
	var st: Node = null
	for n in t.ses.world.find_children("*", "Node3D", true, false): if n is Misc.Station and n.def.get("station", "") == "home": st = n
	t.check(st != null, "the van has a driver's door"); var p = t.ses.players[1]; var q2 = t.ses.players[2]; var at: Vector3 = st.global_position
	t.check(st.hold_time(p) > 0.5, "driving off is a held press"); p.global_position = at + Vector3(0.6, .1, 1.2); q2.global_position = Vector3(8.2, .05, 11.0); await t.wait(.3); st.use(p); await t.wait(.2); t.check(not t.ses.ui.has_node("Board"), "won't leave while the partner is indoors")
	q2.global_position = at + Vector3(-1.4, .1, 2.0); await t.wait(.3); st.use(p); await t.wait(.3); t.check(t.ses.ui.has_node("Board") and t.ses.ui.get_node("Board").kind == "home", "both at the van: ready to go")
	t.ses.ui.get_node("Board").close(); await t.wait(.2); t.ses.go_home(); await t.wait(4.0); t.check(Game.scene is Session and Game.scene.id == "garage", "back in the garage")
