## prep room: shelves, bench, scale, every board
static func run(t) -> void:
	await t.start("garage"); t.check(t.p().room == "garage", "in the garage"); await t.wait(.6); await t.shot("a_spawn"); await t.put(2.4, .05, 2.2); await t.look_at(Vector3(1.8, 1.0, .3)); await t.wait(.3); await t.shot("b_shelf")
	var gar: Node = t.ses.get_node("Garage"); t.check(gar.shelf.size() > 10, "%d things on the shelf" % gar.shelf.size()); var kg0: float = t.p().gear_kg(); var s: Node = gar.shelf["rope"]; await t.put(s.global_position.x, .05, 1.6); var had: bool = t.p().info["load"].pack.has("rope"); var v: String = await t.use(s.point()); await t.wait(.3); print("  ", v, " | ", kg0, " -> ", t.p().gear_kg()); t.check(had or t.p().info["load"].pack.has("rope"), "rope packed")
	await t.put(4.4, .05, 1.7); await t.look_at(Vector3(4.2, .95, .3)); await t.wait(.3); await t.shot("c_bench")
	for vw in [["e_lounge", Vector3(4.6, .05, 4.2), Vector3(1.4, .7, 6.2)], ["f_van", Vector3(3.2, .05, 5.0), Vector3(8.0, 1.1, 3.2)], ["g_cork", Vector3(6.2, .05, 1.75), Vector3(7.0, 1.6, .1)]]: await t.put(vw[1].x, vw[1].y, vw[1].z); await t.look_at(vw[2]); await t.wait(.5); await t.shot(vw[0])
	await t.put(1.0, .05, 3.0); await t.use(Vector3(.6, 1.2, 3.0)); await t.wait(.6); var im: Image = t.get_viewport().get_texture().get_image(); im.resize(32, 18); var lum := 0.0
	for x in range(14, 32): for y in 18: lum += im.get_pixel(x, y).get_luminance() / 324.0
	t.check(lum > .06, "locker mirror shows you, brightness %.2f" % lum); await t.shot("d_locker"); for n in t.get_tree().root.find_children("*", "", true, false): if n is Board: n.close()
	await t.wait(.3)
	for k in ["pack", "wardrobe", "corkboard", "drive", "pause", "notes", "album", "settings"]:
		t.ses.open(k, 1); await t.wait(.5); await t.shot("m_" + k); var b: Node = null
		for n in t.get_tree().root.find_children("*", "", true, false): if n is Board: b = n
		t.check(b != null, "board " + k); if b: b.close()
		await t.wait(.2)
