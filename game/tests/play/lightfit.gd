## after a change to how textures lie on walls and beams: puts the new coordinates into the stage's light file. STAGE=ashby (needs a window: without one the light pictures are lost)
static func run(t) -> void:
	Dress.off = true; Settings.v.tier = "ultra"; LightBake.exporting = true; var id := OS.get_environment("STAGE"); id = id if id else "ashby"; await t.start(id)
	var r := LightBake.refit(t.ses.world, id); print("  corners %d, odd %d" % r); t.check(r[0] > 0 and r[1] == 0, "every corner matched")
