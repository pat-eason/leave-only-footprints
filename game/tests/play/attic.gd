## wedge the panel, crawl to the hidden room, code lock, lamp, letter
static func run(t) -> void:
	await t.start("ashby"); t.p().take("wedge"); await t.put(14.2, 6.95, 5.1); var q: Node = t.thing("p_crawl"); await t.look_at(q.point()); await t.wait(.1); t.check(t.p().focus == q, "panel in reach: " + (q.verb(t.p()) if t.p().focus else "-")); t.inp()["interact"] = true; await t.wait(1.6); t.check(q.up > .9, "held up %.2f" % q.up); await t.tap("alt"); await t.wait(.3); t.inp()["interact"] = false; await t.wait(1.0); t.check(q.up > .9 and q.fixed(), "wedged")
	await t.tap("crawl"); t.check(t.p().stance == "crawl", "crawling"); t.check(await t.walk([[14.2, 3.7], [12, 3.75], [8, 3.75], [4.0, 3.75], [4.0, 5.0]], 1, 16.0), "through the crawlspace"); t.check(t.p().room == "hidden", "room=" + t.p().room); await t.tap("jump"); await t.tap("jump"); t.check(t.p().stance == "stand", "standing in the hidden room")
	await t.put(.9, 6.95, 10.5); var d: Node = t.thing("d_lamp"); var v: String = await t.use(d.point()); t.check(t.p().hud.door == d, "dials: " + v)
	for i in 4: 
		for k in [0, 9, 1, 4][i]: await t.tap("zoom_in")
		t.inp()["move"] = Vector2(1, 0); await t.wait(.08); t.inp()["move"] = Vector2.ZERO; await t.wait(.08)
	print("  dialled ", t.p().hud.dig); await t.tap("interact"); await t.wait(.3); t.check(not d.locked(), "0914 opens it"); await t.use(d.point()); await t.wait(1.6); t.check(await t.walk([[-1.0, 10.5]]), "lamp room, " + t.p().room)
	var l: Node = t.thing("tower_lamp"); await t.look_at(l.point()); await t.hold("interact", 1.6); t.check(World.get_state("tower_lamp").get("lit", false), "lamp lit"); await t.wait(.5); t.check(String(t.thing("n_letter").def.text).begins_with("Dear"), "letter opens")
	var c := 0; for r in t.ses.core_rooms(): World.act("_map", "set", {"rooms": {r: true}}); c += 1
	await t.wait(.2); t.check(t.ses._complete(), "%d rooms complete the plan" % c); t.ses.store(); t.check(Game.unlocked(1), "mill unlocked")
