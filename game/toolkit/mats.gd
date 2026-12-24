class_name Mats
## Material library. Every surface in the game is requested by name so quality tiers and art swaps happen in one place.
const TEX := "res://assets/textures/"
static var _c := {}
static var _t := {}
# name: [texture set, metres per tile, tint, roughness mult, metallic, extra]
const DEF := {
	"wood_dark": ["dark_wood", 1.4, Color(0.62, 0.50, 0.42), 0.62, 0.0], "wood_white": ["wood_peeling_paint_weathered", 1.6, Color(0.95, 0.93, 0.86), 0.9, 0.0],
	"wood_worn": ["wood_table_worn", 1.3, Color(0.85, 0.74, 0.62), 0.9, 0.0], "wood_old": ["weathered_planks", 1.8, Color(0.62, 0.53, 0.45), 1.0, 0.0],
	"wood_lath": ["rough_wood", 1.0, Color(0.72, 0.58, 0.44), 1.0, 0.0], "wood_beam": ["rough_wood", 1.6, Color(0.50, 0.39, 0.29), 1.0, 0.0],
	"stair_tread": ["wood_floor_worn", 1.8, Color(0.62, 0.50, 0.40), 0.85, 0.0],
	"trim_white": ["wood_peeling_paint_weathered", 1.5, Color(0.92, 0.90, 0.82), 0.85, 0.0], "trim_dark": ["dark_wood", 1.2, Color(0.60, 0.47, 0.39), 0.6, 0.0],
	"trim_green": ["weathered_peeling_timber", 1.6, Color(0.62, 0.74, 0.64), 0.9, 0.0],
	"siding": ["weathered_plank_siding", 2.2, Color(0.80, 0.80, 0.74), 1.0, 0.0], "shingle": ["grey_roof_01", 2.4, Color(0.62, 0.60, 0.60), 1.0, 0.0], "slate": ["roof_slates_02", 2.2, Color(0.55, 0.56, 0.60), 0.95, 0.0],
	"brick": ["red_brick", 2.0, Color(0.72, 0.64, 0.60), 1.0, 0.0], "brick_soot": ["red_brick", 1.4, Color(0.13, 0.11, 0.10), 1.0, 0.0],
	"stone": ["old_stone_wall", 2.4, Color(0.62, 0.61, 0.58), 1.0, 0.0], "stone_marble": ["worn_plaster_wall", 2.6, Color(0.70, 0.66, 0.60), 0.55, 0.0], "tile_hearth": ["floor_pattern_01", 0.9, Color(0.62, 0.56, 0.50), 0.7, 0.0],
	"stone_grave": ["old_stone_wall", 3.5, Color(0.72, 0.72, 0.68), 1.0, 0.0],
	"iron": ["rusty_metal_02", 1.2, Color(0.20, 0.18, 0.17), 0.75, 0.75], "iron_rust": ["rusty_metal_02", 1.6, Color(0.72, 0.56, 0.45), 1.0, 0.35], "iron_paint": ["green_metal_rust", 1.6, Color(0.92, 0.90, 0.84), 0.85, 0.1, "grey"],
	"iron_red": ["rusty_metal_02", 0.9, Color(0.85, 0.28, 0.18), 0.8, 0.3], "iron_green": ["green_metal_rust", 1.6, Color(0.42, 0.50, 0.44), 0.8, 0.35],
	"brass": ["", 1, Color(0.42, 0.30, 0.13), 0.42, 0.95], "steel": ["", 1, Color(0.55, 0.56, 0.58), 0.34, 1.0], "tin_red": ["rusty_metal_02", 0.5, Color(0.95, 0.30, 0.22), 0.6, 0.3], "tin_blue": ["", 1, Color(0.10, 0.20, 0.32), 0.4, 0.4],
	"enamel": ["", 1, Color(0.76, 0.74, 0.67), 0.24, 0.0, "stained"], "ivory": ["", 1, Color(0.72, 0.65, 0.50), 0.4, 0.0], "ebony": ["", 1, Color(0.02, 0.02, 0.02), 0.35, 0.0], "dark": ["", 1, Color(0.015, 0.013, 0.012), 0.9, 0.0],
	"cloth_drape": ["quatrefoil_jacquard_fabric", 0.9, Color(0.50, 0.17, 0.15), 1.0, 0.0, "two"], "cloth_quilt": ["fabric_pattern_07", 0.8, Color(0.74, 0.66, 0.56), 1.0, 0.0, "two"], "cloth_sheet": ["", 1, Color(0.52, 0.49, 0.43), 1.0, 0.0, "two"],
	"cloth_ticking": ["", 1, Color(0.50, 0.45, 0.37), 1.0, 0.0, "stained"], "cloth_red": ["", 1, Color(0.45, 0.05, 0.04), 0.9, 0.0], "rug": ["dirty_carpet", 1.6, Color(0.62, 0.36, 0.30), 1.0, 0.0, "two"],
	"cordura": ["fabric_pattern_05", 0.25, Color(0.13, 0.135, 0.145), 0.9, 0.0], "knit": ["", 1, Color(0.045, 0.047, 0.055), 1.0, 0.0], "leather": ["fabric_leather_01", 0.3, Color(0.42, 0.24, 0.15), 0.8, 0.0], "rope": ["fabric_pattern_05", 0.06, Color(0.42, 0.52, 0.30), 0.9, 0.0],
	"plastic_black": ["", 1, Color(0.022, 0.022, 0.025), 0.45, 0.0], "plastic_white": ["", 1, Color(0.72, 0.72, 0.68), 0.4, 0.0], "rubber": ["", 1, Color(0.035, 0.036, 0.04), 0.8, 0.0], "filter_pink": ["", 1, Color(0.66, 0.16, 0.30), 0.7, 0.0], "pencil_yellow": ["", 1, Color(0.75, 0.47, 0.06), 0.5, 0.0],
	"paper": ["", 1, Color(0.70, 0.62, 0.46), 0.95, 0.0, "two"], "paper_edge": ["", 1, Color(0.55, 0.47, 0.33), 1.0, 0.0], "newsprint": ["", 1, Color(0.52, 0.47, 0.37), 1.0, 0.0], "map_paper": ["", 1, Color(0.80, 0.76, 0.66), 0.95, 0.0, "two"],
	"plaster_chip": ["damaged_plaster", 0.7, Color(0.95, 0.92, 0.85), 1.0, 0.0], "paint_flake": ["", 1, Color(0.55, 0.60, 0.52), 0.8, 0.0, "two"], "leaf": ["dry_decay_leaves", 0.3, Color(0.62, 0.42, 0.24), 0.9, 0.0, "two"], "coal": ["", 1, Color(0.02, 0.02, 0.022), 0.35, 0.0],
	"shelf_paint": ["", 1, Color(0.24, 0.27, 0.28), 0.48, 0.35], "bark": ["moss_wood", 1.0, Color(0.62, 0.58, 0.55), 1.0, 0.0], "cork": ["dirt_floor", 0.5, Color(0.80, 0.55, 0.36), 1.0, 0.0],
	"van_paint": ["", 1, Color(0.23, 0.29, 0.29), 0.38, 0.3], "van_glass": ["", 1, Color(0.015, 0.018, 0.02), 0.06, 0.2], "van_lamp": ["", 1, Color(0.7, 0.7, 0.68), 0.08, 0.3], "van_amber": ["", 1, Color(0.7, 0.25, 0.03), 0.15, 0.0], "van_tail": ["", 1, Color(0.35, 0.02, 0.02), 0.15, 0.0],
	"tube_glow": ["", 1, Color(1, 1, 1), 0.5, 0.0, "glow"], "ground": ["forest_leaves_03", 2.6, Color(0.80, 0.74, 0.66), 1.0, 0.0], "gravel": ["gravel_floor_02", 2.2, Color(0.66, 0.62, 0.56), 1.0, 0.0], "concrete": ["damaged_concrete_floor", 2.4, Color(0.66, 0.65, 0.62), 0.95, 0.0], "block": ["stone_block_wall", 2.4, Color(0.74, 0.73, 0.70), 1.0, 0.0],
	"screen": ["", 1, Color(0.01, 0.01, 0.012), 0.12, 0.0], "lens": ["", 1, Color(0.6, 0.6, 0.6), 0.1, 0.0], "lens_glass": ["", 1, Color(0.02, 0.02, 0.035), 0.03, 0.3],
}
static func tex(set_name: String, ch: String) -> Texture2D:
	var k := set_name + "/" + ch
	if not _t.has(k):
		var p := TEX + set_name + "/" + ch + ".jpg"
		if not ResourceLoader.exists(p):
			var amb := {"diff": "Color", "nor": "NormalGL", "arm": "Roughness"}
			p = TEX + "%s/%s_2K-JPG_%s.jpg" % [set_name, set_name, amb.get(ch, "Color")]
		_t[k] = load(p) if ResourceLoader.exists(p) else null
		if _t[k] == null: push_warning("missing texture " + k)
	return _t[k]
static func masks() -> Texture2D: return load("res://assets/generated/masks.png")
static func get_mat(n: String) -> Material:
	if _c.has(n): return _c[n]
	var m: Material
	if n == "glass_dirty": m = _sh("glass_dirty", {"masks": masks()})
	elif n in ["trim_white", "wood_white"]: m = _sh("paint", {"masks": masks(), "wood_d": tex("rough_wood", "diff"), "wood_n": tex("rough_wood", "nor"), "crack_n": tex("peeling_painted_wall", "nor"), "chip": 0.36 if n == "trim_white" else 0.42})
	elif n == "mirror_old": m = _sh("tarnish", {"masks": masks(), "diff": load("res://assets/models/ornate_mirror_01/textures/ornate_mirror_01_diff_2k.jpg"), "arm": load("res://assets/models/ornate_mirror_01/textures/ornate_mirror_01_arm_2k.jpg"), "nor": load("res://assets/models/ornate_mirror_01/textures/ornate_mirror_01_nor_gl_2k.jpg")})
	elif n == "clapboard": m = _sh("clapboard", {"masks": masks(), "wood_d": tex("rough_wood", "diff"), "wood_n": tex("rough_wood", "nor")})
	elif n == "paint_ext": m = _sh("paint", {"masks": masks(), "wood_d": tex("rough_wood", "diff"), "wood_n": tex("rough_wood", "nor"), "crack_n": tex("peeling_painted_wall", "nor"), "chip": 0.56, "paint": Color(0.56, 0.55, 0.46)})
	elif n == "rug": m = _sh("rug", {"masks": masks(), "weave": tex("dirty_carpet", "diff"), "weave_n": tex("dirty_carpet", "nor")})
	elif n == "water": m = _sh("water", {"masks": masks()})
	elif n == "glass_bottle":
		m = StandardMaterial3D.new(); m.albedo_color = Color(0.10, 0.17, 0.09, 0.72); m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA; m.roughness = 0.15
	elif n == "cloth_sheer":
		m = StandardMaterial3D.new(); m.albedo_color = Color(0.62, 0.58, 0.48, 0.55); m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA; m.cull_mode = BaseMaterial3D.CULL_DISABLED; m.roughness = 1.0; m.backlight_enabled = true; m.backlight = Color(0.7, 0.66, 0.55)
	else:
		var d: Array = DEF.get(n, ["", 1, Color(1, 0, 1), 1.0, 0.0])
		var s := StandardMaterial3D.new(); s.albedo_color = d[2]; s.roughness = d[3]; s.metallic = d[4]; s.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
		if d[0] != "":
			s.albedo_texture = tex(d[0], "diff"); s.normal_enabled = true; s.normal_texture = tex(d[0], "nor"); s.roughness_texture = tex(d[0], "arm"); s.roughness_texture_channel = BaseMaterial3D.TEXTURE_CHANNEL_GREEN
			s.uv1_scale = Vector3.ONE / float(d[1])
		var x: String = d[5] if d.size() > 5 else ""
		if x == "two": s.cull_mode = BaseMaterial3D.CULL_DISABLED; s.backlight_enabled = true; s.backlight = s.albedo_color * 0.35
		if x == "glow": s.emission_enabled = true; s.emission = Color(1.0, 0.96, 0.88); s.emission_energy_multiplier = 6.0
		if x == "stained" or x == "grey":
			s.detail_enabled = true; s.detail_mask = masks(); s.detail_blend_mode = BaseMaterial3D.BLEND_MODE_MUL; s.detail_albedo = tex("rusty_metal_02", "diff") if x == "stained" else tex("worn_plaster_wall", "diff")
		if x == "grey": s.albedo_texture = tex("weathered_peeling_timber", "diff"); s.normal_texture = tex("weathered_peeling_timber", "nor")
		m = s
	m.resource_name = n; _c[n] = m; return m
static func _sh(f: String, p := {}) -> ShaderMaterial:
	var m := ShaderMaterial.new(); m.shader = load("res://shaders/%s.gdshader" % f)
	for k in p: m.set_shader_parameter(k, p[k])
	return m
static func _put(m: ShaderMaterial, pre: String, s: String) -> void:
	m.set_shader_parameter(pre + "_d", tex(s, "diff")); m.set_shader_parameter(pre + "_n", tex(s, "nor"))
	if pre != "under" and pre != "rub": m.set_shader_parameter(pre + "_r", tex(s, "arm"))
static func wall(key: String, o: Dictionary) -> ShaderMaterial:
	if _c.has(key): return _c[key]
	var m := _sh("wall_decay", {"masks": masks(), "tint": o.get("tint", Color.WHITE), "under_tint": o.get("under_tint", Color(0.92, 0.88, 0.80)), "top_scale": 1.0 / float(o.get("size", 2.0)), "under_scale": 0.45,
		"decay": o.get("decay", 0.5), "lath_amt": o.get("lath", 0.4), "damp": o.get("damp", 0.4), "is_ceiling": 1.0 if o.get("ceiling", false) else 0.0, "top_rough": o.get("rough", 0.95), "seed": o.get("seed", Vector2.ZERO)})
	_put(m, "top", o.get("tex", "worn_plaster_wall")); _put(m, "under", o.get("under", "damaged_plaster")); _c[key] = m; return m
static func floor_mat(key: String, o: Dictionary) -> ShaderMaterial:
	if _c.has(key): return _c[key]
	var m := _sh("floor_decay", {"masks": masks(), "tint": o.get("tint", Color.WHITE), "base_scale": 1.0 / float(o.get("size", 2.0)), "rot": 1.0 if o.get("rot", false) else 0.0, "dust": o.get("dust", 0.5), "rubble": o.get("rubble", 0.4), "wet": o.get("wet", 0.0), "seed": o.get("seed", Vector2.ZERO)})
	_put(m, "base", o.get("tex", "wood_floor_worn")); _put(m, "rub", o.get("rub", "concrete_debris")); _c[key] = m; return m
static func dust(a := 0.6) -> ShaderMaterial:
	var k := "dust%.1f" % a
	if not _c.has(k): _c[k] = _sh("dust_overlay", {"masks": masks(), "amount": a})
	return _c[k]
static func clear_cache() -> void: _c.clear()
