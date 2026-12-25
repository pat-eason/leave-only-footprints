## first half of tools/bake_light.sh: writes the stage out for Blender. STAGE=ashby OUT=<dir>
static func run(t) -> void:
	Settings.v.tier = "ultra"; var id := OS.get_environment("STAGE"); LightBake.exporting = true; await t.start(id if id else "ashby"); var t0 := Time.get_ticks_msec(); LightBake.export(t.ses.world, OS.get_environment("OUT")); print("  export ms ", Time.get_ticks_msec() - t0); t.check(true, "written")
