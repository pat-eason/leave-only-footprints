extends SceneTree
func _initialize() -> void:
	var bad := 0
	for d in ["core", "toolkit", "player", "ui", "tests", "actors"]:
		if not DirAccess.dir_exists_absolute("res://" + d): continue
		for f in DirAccess.get_files_at("res://" + d):
			if f.ends_with(".gd"):
				var s = load("res://%s/%s" % [d, f]); if s == null or not s.can_instantiate(): bad += 1; print("BAD ", d, "/", f)
	print("compile check done, bad=", bad); quit(bad)
