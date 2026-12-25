class_name Mats
## Material library. Every surface in the game is requested by name so quality tiers and art swaps happen in one place.
const TEX := "res://assets/textures/"
static var _c := {}
static var _t := {}
# name: [texture set, metres per tile, tint, roughness mult, metallic, extra]
const DEF := {
	"wood_dark": ["american_walnut_veneer", 1.3, Color(0.66, 0.50, 0.38), 0.80, 0.0], "wood_white": ["wood_peeling_paint_weathered", 1.6, Color(0.95, 0.93, 0.86), 0.9, 0.0],
	"wood_worn": ["wood_table_worn", 1.3, Color(1.32, 1.22, 1.10), 0.9, 0.0], "wood_old": ["weathered_planks", 1.8, Color(0.62, 0.53, 0.45), 1.0, 0.0], "barn_boards": ["weathered_planks", 2.0, Color(0.74, 0.58, 0.42), 1.0, 0.0],
	"wood_lath": ["rough_wood", 1.0, Color(0.72, 0.58, 0.44), 1.0, 0.0], "wood_beam": ["rough_wood", 1.6, Color(0.50, 0.39, 0.29), 1.0, 0.0],
	"stair_tread": ["wood_floor_worn", 1.8, Color(0.62, 0.50, 0.40), 0.85, 0.0],
	"trim_white": ["wood_peeling_paint_weathered", 1.5, Color(0.92, 0.90, 0.82), 0.85, 0.0], "trim_dark": ["american_walnut_veneer", 1.1, Color(0.68, 0.52, 0.40), 0.85, 0.0],
	"trim_green": ["weathered_peeling_timber", 1.6, Color(0.62, 0.74, 0.64), 0.9, 0.0],
	"siding": ["weathered_plank_siding", 2.2, Color(0.80, 0.80, 0.74), 1.0, 0.0], "shingle": ["grey_roof_01", 2.4, Color(0.62, 0.60, 0.60), 1.0, 0.0], "slate": ["roof_slates_02", 2.2, Color(0.55, 0.56, 0.60), 0.95, 0.0],
	"brick": ["red_brick", 2.0, Color(0.72, 0.64, 0.60), 1.0, 0.0], "brick_soot": ["red_brick", 1.4, Color(0.13, 0.11, 0.10), 1.0, 0.0],
	"stone": ["old_stone_wall", 2.4, Color(0.62, 0.61, 0.58), 1.0, 0.0], "stone_marble": ["worn_plaster_wall", 2.6, Color(0.70, 0.66, 0.60), 0.55, 0.0], "tile_hearth": ["floor_pattern_01", 0.9, Color(0.62, 0.56, 0.50), 0.7, 0.0],
	"stone_grave": ["old_stone_wall", 3.5, Color(0.72, 0.72, 0.68), 1.0, 0.0],
	"iron": ["rusty_metal_02", 1.2, Color(0.20, 0.18, 0.17), 0.75, 0.75], "iron_rust": ["rusty_metal_02", 1.6, Color(0.72, 0.56, 0.45), 1.0, 0.35], "iron_paint": ["green_metal_rust", 1.6, Color(0.92, 0.90, 0.84), 0.85, 0.1, "grey"],
	"iron_red": ["rusty_metal_02", 0.9, Color(0.85, 0.28, 0.18), 0.8, 0.3], "iron_green": ["green_metal_rust", 1.6, Color(0.42, 0.50, 0.44), 0.8, 0.35],
	"brass": ["", 1, Color(0.46, 0.385, 0.265), 0.55, 0.80], "steel": ["", 1, Color(0.55, 0.56, 0.58), 0.34, 1.0], "tin_red": ["rusty_metal_02", 0.5, Color(0.95, 0.30, 0.22), 0.6, 0.3], "tin_blue": ["", 1, Color(0.10, 0.20, 0.32), 0.4, 0.4],
	"china": ["", 1, Color(0.80, 0.77, 0.69), 0.14, 0.0], "iron_black": ["rusty_metal_02", 1.2, Color(0.115, 0.112, 0.108), 0.62, 0.0], "enamel": ["", 1, Color(0.76, 0.74, 0.67), 0.24, 0.0, "stained"], "ivory": ["", 1, Color(0.72, 0.65, 0.50), 0.4, 0.0], "ebony": ["", 1, Color(0.02, 0.02, 0.02), 0.35, 0.0], "dark": ["", 1, Color(0.015, 0.013, 0.012), 0.9, 0.0],
	"cloth_drape": ["quatrefoil_jacquard_fabric", 0.9, Color(0.30, 0.17, 0.15), 1.0, 0.0, "two"], "cloth_quilt": ["fabric_pattern_07", 0.8, Color(0.74, 0.66, 0.56), 1.0, 0.0, "two"], "cloth_sheet": ["rough_linen", 0.6, Color(0.87, 0.74, 0.55), 1.0, 0.0, "two"],
	"cloth_ticking": ["", 1, Color(0.50, 0.45, 0.37), 1.0, 0.0, "stained"], "cloth_red": ["", 1, Color(0.45, 0.05, 0.04), 0.9, 0.0], "rug": ["dirty_carpet", 1.6, Color(0.62, 0.36, 0.30), 1.0, 0.0, "two"],
	"cordura": ["fabric_pattern_05", 0.25, Color(0.24, 0.245, 0.25), 0.9, 0.0], "knit": ["fabric_pattern_05", 0.10, Color(0.30, 0.295, 0.30), 1.0, 0.0], "leather": ["fabric_leather_01", 0.3, Color(0.42, 0.24, 0.15), 0.8, 0.0], "rope": ["fabric_pattern_05", 0.06, Color(0.46, 0.37, 0.25), 0.9, 0.0],
	"plastic_black": ["", 1, Color(0.022, 0.022, 0.025), 0.45, 0.0], "plastic_white": ["", 1, Color(0.72, 0.72, 0.68), 0.4, 0.0], "rubber": ["", 1, Color(0.035, 0.036, 0.04), 0.8, 0.0], "filter_pink": ["", 1, Color(0.66, 0.16, 0.30), 0.7, 0.0], "pencil_yellow": ["", 1, Color(0.75, 0.47, 0.06), 0.5, 0.0],
	"paper": ["", 1, Color(0.70, 0.62, 0.46), 0.95, 0.0, "two"], "paper_edge": ["", 1, Color(0.55, 0.47, 0.33), 1.0, 0.0], "newsprint": ["", 1, Color(0.52, 0.47, 0.37), 1.0, 0.0], "map_paper": ["", 1, Color(0.80, 0.76, 0.66), 0.95, 0.0, "two"],
	"plaster_chip": ["damaged_plaster", 0.7, Color(0.95, 0.92, 0.85), 1.0, 0.0], "paint_flake": ["", 1, Color(0.55, 0.60, 0.52), 0.8, 0.0, "two"], "leaf": ["dry_decay_leaves", 0.3, Color(0.86, 0.72, 0.56), 0.9, 0.0, "two"], "coal": ["", 1, Color(0.02, 0.02, 0.022), 0.35, 0.0],
	"shelf_paint": ["", 1, Color(0.24, 0.27, 0.28), 0.48, 0.35], "bark": ["jolcham_oak_bark_01", 1.0, Color(0.58, 0.55, 0.50), 1.0, 0.0], "cork": ["dirt_floor", 0.5, Color(0.80, 0.55, 0.36), 1.0, 0.0],
	"van_paint": ["", 1, Color(0.20, 0.27, 0.27), 0.46, 0.0, "stained"], "van_glass": ["", 1, Color(0.015, 0.018, 0.02), 0.06, 0.2], "van_lamp": ["", 1, Color(0.7, 0.7, 0.68), 0.08, 0.3], "van_amber": ["", 1, Color(0.7, 0.25, 0.03), 0.15, 0.0], "van_tail": ["", 1, Color(0.35, 0.02, 0.02), 0.15, 0.0],
	"tube_glow": ["", 1, Color(1, 1, 1), 0.5, 0.0, "glow"], "ground": ["forest_leaves_03", 2.6, Color(0.80, 0.74, 0.66), 1.0, 0.0], "gravel": ["gravel_floor_02", 2.2, Color(0.66, 0.62, 0.56), 1.0, 0.0], "concrete": ["damaged_concrete_floor", 2.4, Color(0.66, 0.65, 0.62), 0.95, 0.0], "block": ["stone_block_wall", 2.4, Color(0.74, 0.73, 0.70), 1.0, 0.0],
	# clutter (assets/kit/kit3, kit4): "vc" = tinted per vertex
	"vcol": ["", 1, Color(1, 1, 1), 0.72, 0.0, "vc"], "cover": ["", 1, Color(0.85, 0.82, 0.74), 0.55, 0.0, "vc"], "vmetal": ["", 1, Color(1, 1, 1), 0.45, 0.7, "vc"], "vleaf": ["", 1, Color(1, 1, 1), 0.85, 0.0, "vc2"], "pages": ["", 1, Color(1, 1, 1), 1.0, 0.0, "vc"],
	"card": ["rough_plaster_broken", 1.6, Color(1.35, 1.35, 1.35), 1.0, 0.0, "vc"], "vplaster": ["white_plaster_rough_01", 0.9, Color(1.35, 1.35, 1.35), 1.0, 0.0, "vc"], "vwood": ["rough_wood", 0.7, Color(1.9, 1.8, 1.7), 1.0, 0.0, "vc"], "rubble": ["concrete_debris", 0.9, Color(1.7, 1.66, 1.6), 1.0, 0.0, "vc"],
	"cloth_a": ["cotton_jersey", 0.35, Color(0.30, 0.34, 0.40), 1.0, 0.0, "two"], "cloth_b": ["knitted_fleece", 0.35, Color(0.46, 0.24, 0.20), 1.0, 0.0, "two"], "cloth_c": ["rough_linen", 0.4, Color(0.40, 0.34, 0.25), 1.0, 0.0, "two"], "cloth_d": ["cotton_jersey", 0.35, Color(0.52, 0.49, 0.40), 1.0, 0.0, "two"], "cloth_e": ["knitted_fleece", 0.3, Color(0.22, 0.30, 0.25), 1.0, 0.0, "two"], "cloth_linen": ["rough_linen", 0.5, Color(0.94, 0.80, 0.59), 1.0, 0.0, "two"],
	# the garage (kit5)
	"stud": ["rough_wood", 1.1, Color(1.05, 0.88, 0.68), 1.0, 0.0], "door_wood": ["wooden_garage_door", 1.6, Color(0.62, 0.58, 0.52), 0.95, 0.0], "night_glass": ["", 1, Color(0.012, 0.018, 0.035), 0.06, 0.2], "bulb_warm": ["", 1, Color(1.0, 0.62, 0.28), 0.4, 0.0, "warm"],
	"st_red": ["", 1, Color(0.42, 0.045, 0.035), 0.42, 0.0, "stained"], "st_yel": ["", 1, Color(0.62, 0.40, 0.05), 0.45, 0.0, "stained"], "st_blue": ["", 1, Color(0.05, 0.12, 0.25), 0.5, 0.0, "stained"], "st_green": ["", 1, Color(0.03, 0.16, 0.09), 0.45, 0.0, "stained"], "st_orange": ["", 1, Color(0.68, 0.19, 0.03), 0.6, 0.0],
	"canvas_bag": ["cotton_jersey", 0.18, Color(0.24, 0.25, 0.19), 1.0, 0.0, "two"], "cardboard": ["", 1, Color(0.42, 0.29, 0.17), 0.95, 0.0, "stained"], "coffee": ["", 1, Color(0.03, 0.013, 0.006), 0.1, 0.0], "screen_glow": ["", 1, Color(0.35, 0.50, 0.62), 0.3, 0.0, "dim"], "mirror_flat": ["", 1, Color(0.62, 0.64, 0.63), 0.03, 1.0],
	"screen": ["", 1, Color(0.01, 0.01, 0.012), 0.12, 0.0], "lens": ["", 1, Color(0.6, 0.6, 0.6), 0.1, 0.0], "lens_glass": ["", 1, Color(0.02, 0.02, 0.035), 0.03, 0.3],
}
## height maps: the part of the range they use, and how deep the real thing is (metres)
const DEEP := {"church_bricks_02": [0.72, 0.93, 0.016], "damaged_concrete_floor": [0.62, 0.73, 0.012], "damaged_plaster": [0.65, 0.87, 0.0035], "diagonal_parquet": [0.62, 0.67, 0.004], "dirt_floor": [0.37, 0.59, 0.028], "dirty_tiles": [0.56, 0.61, 0.003], "floor_pattern_01": [0.45, 0.90, 0.0025], "garage_floor": [0.00, 0.67, 0.003], "herringbone_parquet": [0.46, 0.76, 0.004], "old_linoleum_flooring_01": [0.19, 0.30, 0.002], "old_stone_wall": [0.51, 0.69, 0.042], "old_wood_floor": [0.66, 0.77, 0.008], "old_wooden_floor_01": [0.42, 0.74, 0.01], "plywood": [0.36, 0.56, 0.001], "red_brick": [0.21, 0.43, 0.014], "rough_wood": [0.29, 0.93, 0.003], "stone_block_wall": [0.71, 0.88, 0.024], "weathered_planks": [0.52, 0.92, 0.01], "wood_floor_worn": [0.44, 0.53, 0.006], "wood_planks_dirt": [0.61, 0.78, 0.011], "wooden_rough_planks": [0.28, 0.94, 0.012]}
## average colour of the scans that cover walls, ceilings and floors (linear), and how light and how colourful the real thing is.
## The scans were photographed dark and red; light traced off them would be wrong however good the tracing.
const MEAN := {"white_plaster_rough_01": [0.204, 0.166, 0.097], "ceiling_interior": [0.199, 0.16, 0.131], "peeling_painted_wall": [0.305, 0.152, 0.111], "worn_cracked_plaster": [0.212, 0.166, 0.096], "worn_mossy_plasterwall": [0.236, 0.217, 0.177], "worn_plaster_wall": [0.181, 0.157, 0.111], "yellow_plaster": [0.259, 0.188, 0.074], "damaged_plaster": [0.298, 0.231, 0.173], "herringbone_parquet": [0.292, 0.164, 0.076], "diagonal_parquet": [0.375, 0.136, 0.037], "wood_floor_worn": [0.252, 0.1, 0.029], "old_wooden_floor_01": [0.329, 0.14, 0.039], "old_linoleum_flooring_01": [0.438, 0.234, 0.083], "floor_pattern_01": [0.179, 0.163, 0.117], "wood_planks_dirt": [0.177, 0.107, 0.061], "dirt_floor": [0.471, 0.263, 0.127], "damaged_concrete_floor": [0.066, 0.046, 0.028]}
const AIM := {"herringbone_parquet": [0.135, 0.5], "diagonal_parquet": [0.14, 0.5], "wood_floor_worn": [0.125, 0.5], "old_wooden_floor_01": [0.14, 0.5], "old_linoleum_flooring_01": [0.23, 0.6], "floor_pattern_01": [0.24, 0.8], "wood_planks_dirt": [0.12, 0.7], "dirt_floor": [0.1, 0.7], "damaged_concrete_floor": [0.17, 0.7]}
static func lum(c: Color) -> float: return c.r * .2126 + c.g * .7152 + c.b * .0722
static func _gain(s: String, tint: Color, want: float, lo: float, hi: float) -> float:
	if not MEAN.has(s): return 1.0
	var t := tint.srgb_to_linear(); return clampf(want / maxf(lum(Color(MEAN[s][0] * t.r, MEAN[s][1] * t.g, MEAN[s][2] * t.b)), .001), lo, hi)
static func _deep(m: ShaderMaterial, s: String, p := "hgt_t") -> void:
	if DEEP.has(s): m.set_shader_parameter(p, tex(s, "disp")); m.set_shader_parameter("lohi", Vector2(DEEP[s][0], DEEP[s][1])); if p != "under_h": m.set_shader_parameter("deep", DEEP[s][2])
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
static var bent := true
## whether old glass bends what lies behind it: that takes a copy of the finished picture
static func bend_glass(on: bool) -> void:
	bent = on; if _c.has("glass_dirty"): _c["glass_dirty"].shader = load("res://shaders/pane_glass%s.gdshader" % ("_bent" if on else ""))
static func masks() -> Texture2D: return load("res://assets/generated/masks.png")
static func get_mat(n: String) -> Material:
	if _c.has(n): return _c[n]
	var m: Material
	if n == "glass_dirty": m = _sh("pane_glass" + ("_bent" if bent else ""), {"masks": masks()})
	elif n == "glass_edge": m = _sh("glass_edge", {})
	elif n in ["trim_white", "wood_white"]: m = _sh("paint", {"masks": masks(), "wood_d": tex("rough_wood", "diff"), "wood_n": tex("rough_wood", "nor"), "crack_n": tex("peeling_painted_wall", "nor"), "chip": 0.36 if n == "trim_white" else 0.42})
	elif n == "trim_dark": m = _sh("varnish", {"masks": masks(), "wood_d": tex("american_walnut_veneer", "diff"), "wood_n": tex("american_walnut_veneer", "nor"), "streak_d": tex("dark_wood", "diff"), "crack_n": tex("peeling_painted_wall", "nor")})
	elif n == "mirror_old": m = _sh("tarnish", {"masks": masks(), "diff": load("res://assets/models/ornate_mirror_01/textures/ornate_mirror_01_diff_2k.jpg"), "arm": load("res://assets/models/ornate_mirror_01/textures/ornate_mirror_01_arm_2k.jpg"), "nor": load("res://assets/models/ornate_mirror_01/textures/ornate_mirror_01_nor_gl_2k.jpg")})
	elif n == "clapboard": m = _sh("clapboard", {"masks": masks(), "wood_d": tex("rough_wood", "diff"), "wood_n": tex("rough_wood", "nor"), "paint": Color(0.60, 0.61, 0.56), "chip": 0.60})
	elif n == "paint_ext": m = _sh("paint", {"masks": masks(), "wood_d": tex("rough_wood", "diff"), "wood_n": tex("rough_wood", "nor"), "crack_n": tex("peeling_painted_wall", "nor"), "chip": 0.60, "dusty": 0.0, "weather": 1.0, "paint": Color(0.24, 0.29, 0.25)})
	elif n == "rug": m = _sh("rug", {"masks": masks(), "weave": tex("dirty_carpet", "diff"), "weave_n": tex("dirty_carpet", "nor")})
	elif n == "leaf":      # blown in and dried for years: the yard's leaves with the colour gone out of them
		var s := StandardMaterial3D.new(); s.albedo_texture = load("res://assets/foliage/far_c.png"); s.albedo_color = Color(0.60, 0.60, 0.58); s.roughness = 0.9; s.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR; s.alpha_scissor_threshold = 0.4; s.cull_mode = BaseMaterial3D.CULL_DISABLED; m = s
	elif n == "leaf_near" or n == "leaf_far": var f := "leaves" if n == "leaf_near" else "far"; m = _sh("foliage", {"masks": masks(), "tex": load("res://assets/foliage/%s_c.png" % f), "nrm": load("res://assets/foliage/%s_n.png" % f)})
	elif n == "paint_cream" or n == "deck_out": m = _sh("paint", {"masks": masks(), "wood_d": tex("rough_wood", "diff"), "wood_n": tex("rough_wood", "nor"), "crack_n": tex("peeling_painted_wall", "nor"), "chip": 0.72 if n == "paint_cream" else 0.80, "dusty": 0.0, "weather": 1.0, "turn": 0.0 if n == "paint_cream" else 1.0, "paint": Color(0.42, 0.395, 0.315) if n == "paint_cream" else Color(0.235, 0.250, 0.245)})
	elif n == "slates": m = _sh("slates", {"masks": masks()})
	elif n == "stain_out": m = _sh("stain", {"masks": masks()})
	elif n == "brick_out": m = _sh("relic", {"masks": masks(), "tex_d": tex("worn_plaster_wall", "diff"), "tex_n": tex("worn_plaster_wall", "nor"), "keep": 0.0})
	elif n == "slat_out": m = _sh("relic", {"masks": masks(), "tex_d": tex("worn_plaster_wall", "diff"), "tex_n": tex("rough_wood", "nor"), "keep": 0.0, "rough": 0.88})
	elif n == "granite_out": m = _sh("relic", {"masks": masks(), "tex_d": tex("white_plaster_rough_01", "diff"), "tex_n": tex("damaged_concrete_floor", "nor"), "keep": 0.0, "rough": 0.92, "shade": Color(0.76, 0.735, 0.70)})
	elif n == "lead_out": m = _sh("relic", {"masks": masks(), "tex_d": tex("rusty_metal_02", "diff"), "tex_n": tex("rusty_metal_02", "nor"), "keep": 0.0, "rough": 0.62, "shade": Color(0.80, 0.84, 0.90)})
	elif n == "iron_out": m = _sh("relic", {"masks": masks(), "tex_d": tex("rusty_metal_02", "diff"), "tex_n": tex("rusty_metal_02", "nor"), "keep": 0.40, "rough": 0.85, "shade": Color(0.60, 0.50, 0.45)})
	elif n == "bark_out": m = _sh("bark", {"masks": masks(), "bark_d": tex("jolcham_oak_bark_01", "diff"), "bark_n": tex("jolcham_oak_bark_01", "nor")})
	elif n == "blade": m = _sh("blade", {"masks": masks()})
	elif n in ["grass_a", "grass_b"]: m = _sh("foliage", {"masks": masks(), "tex": load("res://assets/foliage/%s.png" % n), "sway": 0.045, "ground": 1.0, "tint": Color(0.98, 0.90, 0.72), "sat": 0.62})
	elif n == "ground": m = _sh("ground", {"masks": masks(), "grass_d": tex("withered_grass", "diff"), "grass_n": tex("withered_grass", "nor"), "litter_d": tex("leaves_forest_ground", "diff"), "litter_n": tex("leaves_forest_ground", "nor"), "path_d": tex("gravel_floor_02", "diff"), "path_n": tex("gravel_floor_02", "nor"), "mud_d": tex("mud_forest", "diff"), "mud_n": tex("mud_forest", "nor")})
	elif n == "print": m = _sh("print", {"masks": masks()})
	elif n == "cobweb" or n == "web": m = _sh("web", {"masks": masks()})
	elif n == "glass_amber" or n == "glass_clear":
		m = StandardMaterial3D.new(); m.albedo_color = Color(0.20, 0.075, 0.015, 0.80) if n == "glass_amber" else Color(0.42, 0.46, 0.43, 0.30); m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA; m.roughness = 0.16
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
		if x == "vc" or x == "vc2": s.vertex_color_use_as_albedo = true
		if x == "vc2": s.cull_mode = BaseMaterial3D.CULL_DISABLED
		if x == "two": s.cull_mode = BaseMaterial3D.CULL_DISABLED; s.backlight_enabled = true; s.backlight = s.albedo_color * (0.07 if n == "cloth_drape" else 0.35)      # lined velvet lets almost nothing through
		if x == "glow": s.emission_enabled = true; s.emission = Color(1.0, 0.96, 0.88); s.emission_energy_multiplier = 6.0
		if x == "warm": s.emission_enabled = true; s.emission = Color(1.0, 0.50, 0.18); s.emission_energy_multiplier = 5.0
		if x == "dim": s.emission_enabled = true; s.emission = d[2]; s.emission_energy_multiplier = 0.9
		if x == "stained" or x == "grey":
			s.detail_enabled = true; s.detail_mask = masks(); s.detail_blend_mode = BaseMaterial3D.BLEND_MODE_MUL; s.detail_albedo = tex("rusty_metal_02", "diff") if x == "stained" else tex("worn_plaster_wall", "diff")
		if x == "grey": s.albedo_texture = tex("weathered_peeling_timber", "diff"); s.normal_texture = tex("weathered_peeling_timber", "nor")
		m = s
	m.resource_name = n; _c[n] = m; return m
## curtain cloth: the picture comes with the mesh, the dye from the room. null: not cloth (its rings), leave it as it is
static func drape(b: Material, dye: Color, net: bool, cotton: bool) -> Material:
	var n := String(b.resource_name) if b else ""; if not n.begins_with("own_cloth"): return null
	var key := "drape|%s|%s|%s|%s" % [n, dye.to_html(), net, cotton]; if _c.has(key): return _c[key]
	var s: BaseMaterial3D = b; var ends := n.ends_with("fray"); var t := dye.lerp(Color(1.0, 0.86, 0.60), 0.15 if net or cotton else 0.35) * (0.62 if net else 0.42 if cotton else 0.05); if cotton: t = t.lerp(Color(1, 1, 1) * t.get_luminance(), 0.45)
	var up := 1.0 if net else 1.25 if cotton else 1.6
	var m := _sh("drape_net" if net and not ends else "drape", {"masks": masks(), "alb_t": s.albedo_texture, "nor_t": s.normal_texture, "orm_t": s.roughness_texture, "dye": dye * up, "thru": Color(t.r, t.g, t.b), "pile": 0.0 if net or cotton else 1.0}); if ends: m.set_shader_parameter("threads", true)
	m.resource_name = n; _c[key] = m; return m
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
		"decay": o.get("decay", 0.5), "lath_amt": o.get("lath", 0.4), "damp": o.get("damp", 0.4), "fade": o.get("fade", 0.4), "is_ceiling": 1.0 if o.get("ceiling", false) else 0.0, "top_rough": o.get("rough", 0.95), "seed": o.get("seed", Vector2.ZERO)})
	_put(m, "top", o.get("tex", "worn_plaster_wall")); _put(m, "under", o.get("under", "damaged_plaster")); _deep(m, o.get("under", "damaged_plaster"), "under_h"); _print(m, o)
	var tt: Color = o.get("tint", Color.WHITE); m.set_shader_parameter("top_gain", _gain(o.get("tex", "worn_plaster_wall"), tt, 0.44, 1.0, 8.0) if o.get("ceiling", false) else _gain(o.get("tex", ""), tt, 0.27, 1.0, 3.0)); m.set_shader_parameter("under_gain", _gain(o.get("under", "damaged_plaster"), o.get("under_tint", Color(0.92, 0.88, 0.80)), 0.42, 1.0, 4.0)); _c[key] = m; return m
static func _print(m: ShaderMaterial, o: Dictionary) -> void:
	if o.has("print"): m.set_shader_parameter("print_t", load("res://assets/generated/paper_%s.png" % o.print)); for k: String in ["ink_a", "ink_b"]: m.set_shader_parameter(k, Color(o[k][0], o[k][1], o[k][2]))
	if o.has("print"): m.set_shader_parameter("print_amt", o.get("print_amt", 0.8))
static func peel(key: String, o: Dictionary) -> ShaderMaterial:
	if not _c.has(key): var s: String = o.get("tex", "worn_plaster_wall"); _c[key] = _sh("peel", {"masks": masks(), "tint": o.get("tint", Color.WHITE), "top_scale": 1.0 / float(o.get("size", 2.0)), "fade": o.get("fade", 0.4), "top_d": tex(s, "diff"), "top_n": tex(s, "nor"), "under_d": tex("white_plaster_rough_01", "diff")}); _print(_c[key], o)
	return _c[key]
static func floor_mat(key: String, o: Dictionary) -> ShaderMaterial:
	if _c.has(key): return _c[key]
	var m := _sh("floor_decay", {"masks": masks(), "tint": o.get("tint", Color.WHITE), "base_scale": 1.0 / float(o.get("size", 2.0)), "rot": 1.0 if o.get("rot", false) else 0.0, "dust": o.get("dust", 0.5), "rubble": o.get("rubble", 0.4), "wet": o.get("wet", 0.0), "seed": o.get("seed", Vector2.ZERO)})
	_put(m, "base", o.get("tex", "wood_floor_worn")); _deep(m, o.get("tex", "wood_floor_worn"), "base_h"); _put(m, "rub", o.get("rub", "concrete_debris")); var ts: String = o.get("tex", "wood_floor_worn"); if AIM.has(ts): m.set_shader_parameter("base_sat", AIM[ts][1]); m.set_shader_parameter("base_gain", _gain(ts, o.get("tint", Color.WHITE), AIM[ts][0], 0.8, 6.0))
	_c[key] = m; return m
## the debris version of a plain material
static func litter(m: Material) -> ShaderMaterial:
	var k := "litter:%d" % m.get_instance_id()
	if not _c.has(k):
		var q := _sh("litter", {"masks": masks()}); _c[k] = q
		if m is BaseMaterial3D:
			q.set_shader_parameter("tint", m.albedo_color); q.set_shader_parameter("rough", m.roughness); q.set_shader_parameter("scale", m.uv1_scale.x); q.set_shader_parameter("cut", m.alpha_scissor_threshold if m.transparency == BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR else 0.0); q.set_shader_parameter("vc", 1.0 if m.vertex_color_use_as_albedo else 0.0)
			for t in [["tex_d", m.albedo_texture], ["tex_n", m.normal_texture], ["tex_r", m.roughness_texture]]: if t[1]: q.set_shader_parameter(t[0], t[1])
	return _c[k]
static func clear_cache() -> void: _c.clear()
