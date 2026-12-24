## draws rooms, notes and a pin, then saves every sheet as an image
static func run(t) -> void:
	await t.start("ashby"); await t.put(8, .05, 11.5); t.p().yaw = 0.0; await t.tap("map"); await t.wait(.5); await t.hold("use", 3.0); t.check(World.state._map.rooms.has("foyer"), "foyer sketched by hand"); for r in ["stair_hall", "front_parlor", "tower_nook", "library", "dining", "kitchen", "back_parlor"]: World.act("_map", "set", {"rooms": {r: true}})
	World.act("_map", "set", {"pins": {"x1": {"l": "first", "x": 8.0, "z": 10.0, "a": 0.0}}}); await t.wait(.6); await t.shot("map_hand"); t.inp()["raise"] = true; await t.wait(.9); await t.shot("map_close"); var vp: Viewport = null
	for n in t.ses.sheet.find_children("*", "SubViewport", true, false): vp = n
	if t.ses.sheet is SubViewport: vp = t.ses.sheet
	t.check(vp != null, "sheet viewport"); if vp: vp.get_texture().get_image().save_png(t.out + "/sheet.png")
