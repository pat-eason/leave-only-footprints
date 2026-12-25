## last part of tools/bake_light.sh: folds Blender's images into the stage's light file. STAGE=ashby OUT=<dir>
static func run(t) -> void: Dress.off = true; var id := OS.get_environment("STAGE"); LightBake.pack(OS.get_environment("OUT"), id if id else "ashby"); t.check(true, "packed")
