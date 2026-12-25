## last step of tools/bake_light.sh: rebuilds the probe lookup and takes thin clutter off the map (the traced values stay). STAGE=ashby
static func run(t) -> void:
	if DisplayServer.get_name() == "headless": t.check(false, "needs a window: a headless save loses the pictures"); return
	Dress.off = true; Settings.v.tier = "ultra"; LightBake.exporting = true; var id := OS.get_environment("STAGE"); id = id if id else "ashby"; await t.start(id); var r: LightData = load(LightBake.file(id)); if LightBake.sign_of(LightBake.gather(t.ses.world)) != r.sign: t.check(false, "the stage changed while its light was being traced: run bake_light again"); return
	var q := LightBake.probes(t.ses.world)
	t.check(q.at == r.points, "same probes"); r.bsp = q.bsp; r.tets = q.tets; var cut := LightBake.prune(r, LightBake.gather(t.ses.world)); print("  lit from the probes instead: ", cut.size(), " ", cut.slice(0, 40)); t.check(ResourceSaver.save(r, LightBake.file(id), ResourceSaver.FLAG_COMPRESS) == OK, "saved")
