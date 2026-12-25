class_name Dress
extends Node
## Last touch on a finished stage: every object gets its real surface, its dust and the window it reflects (shaders/prop.gdshaderinc).
## Runs after the traced light is on, so none of this changes the bake.
const KIND := {"vcol": 1, "cover": 1, "china": 3, "cardboard": 1, "leather": 1, "cloth_ticking": 1, "pages": 2, "paper_edge": 2, "enamel": 3, "ivory": 3, "van_paint": 0, "brass": 4, "steel": 4, "vmetal": 4, "tin_blue": 4}
const GRAIN := {"vcol": ["fabric_leather_01", 5.0, .55], "cover": ["fabric_leather_01", 7.0, .30], "leather": ["fabric_leather_01", 4.0, .3], "cloth_ticking": ["rough_linen", 4.0, .8], "pages": ["white_plaster_rough_01", 6.0, .25], "cardboard": ["white_plaster_rough_01", 3.0, .35], "enamel": ["white_plaster_rough_01", 1.2, .10], "ivory": ["white_plaster_rough_01", 2.0, .08], "brass": ["rusty_metal_02", 3.0, .22], "steel": ["rusty_metal_02", 3.0, .16], "vmetal": ["rusty_metal_02", 4.0, .4]}
const SUNNED := {"all_purpose_cleaner": .68, "bleach_bottle": .52, "long_life_food": .30, "cleaner_tin_01": .30}      # dyes that decades of window light have taken
const CLOTH := ["sofa_03", "bed_sheet", "pillow", "mattress"]
const GLASS := {"glass_amber": [Color(.070, .022, .002), 1.1], "glass_clear": [Color(.10, .115, .105), .16], "glass_bottle": [Color(.020, .055, .020), .95], "glass_aqua": [Color(.045, .125, .115), .24], "pane": [Color(.40, .43, .40), .03], "wine": [Color(.40, .33, .12), .45]}
const SKIP := ["van_glass", "van_lamp", "lens", "lens_glass", "screen", "mirror_flat", "night_glass", "coffee", "vleaf"]
static var off := false      # tests only
static var _p := {}
const SHADE := {"barrel_stove": 3.2, "WoodenChair_01": .58}      # scans whose own colour is too black or too pale beside everything else
var w: StageWorld
var todo := []
static func _pane(m: Material) -> bool: var n := String(m.resource_name) if m else ""; return m is BaseMaterial3D and not n.begins_with("own_") and not n in SKIP and (n.ends_with("_glass") or n.ends_with("_lense") or n.ends_with("_lens") or n.contains("_glass_") and not n.begins_with("magnifying") or n.contains("wine_bottles") and n.contains("glass"))      # scans whose glass came as an opaque picture
static func surface(m: BaseMaterial3D, model: String) -> ShaderMaterial:
	if _pane(m) or String(m.resource_name) in GLASS:
		var gn := String(m.resource_name) if String(m.resource_name) in GLASS else "glass_bottle" if String(m.resource_name).ends_with("_green") else "wine" if String(m.resource_name).ends_with("_yellow") else "pane"; var gk := "g|" + gn
		if not _p.has(gk): var g := ShaderMaterial.new(); g.shader = load("res://shaders/glass.gdshader"); g.resource_name = m.resource_name; g.set_shader_parameter("masks", Mats.masks()); g.set_shader_parameter("body", GLASS[gn][0]); g.set_shader_parameter("dens", GLASS[gn][1]); _p[gk] = g
		return _p[gk]
	var key := "%d|%s" % [m.get_instance_id(), "c" if CLOTH.any(func(k): return model.contains(k)) else ""]; if _p.has(key): return _p[key]
	var n := String(m.resource_name); var s := ShaderMaterial.new(); s.shader = load("res://shaders/prop_two.gdshader" if m.cull_mode == BaseMaterial3D.CULL_DISABLED else "res://shaders/prop.gdshader"); s.resource_name = n
	s.set_shader_parameter("masks", Mats.masks()); s.set_shader_parameter("col", m.albedo_color); s.set_shader_parameter("uv_s", Vector2(m.uv1_scale.x, m.uv1_scale.y)); s.set_shader_parameter("rough", m.roughness); s.set_shader_parameter("metal", m.metallic); s.set_shader_parameter("vc", 1.0 if m.vertex_color_use_as_albedo else 0.0); s.set_shader_parameter("kind", KIND.get(n, 0)); var own := n.begins_with("own_"); if n == "ivory" or n == "china" or model in ["teacup", "plate", "toilet", "pedestal_sink"]: s.set_shader_parameter("iron", 0.0)
	if n.begins_with("cloth_") or n.contains("cloth") or n in ["knit", "canvas_bag", "rug", "cordura", "own_paper", "own_news"] or key.ends_with("c"): s.set_shader_parameter("hold", 0.5)
	if SUNNED.has(model): s.set_shader_parameter("sunned", SUNNED[model])
	if SHADE.has(model): var k: float = SHADE[model]; s.set_shader_parameter("col", Color(m.albedo_color.r * k, m.albedo_color.g * k, m.albedo_color.b * k, m.albedo_color.a))
	if m.albedo_texture: s.set_shader_parameter("alb_t", m.albedo_texture)
	if m.normal_enabled and m.normal_texture: s.set_shader_parameter("nor_t", m.normal_texture)
	if m.roughness_texture: s.set_shader_parameter("orm_t", m.roughness_texture); s.set_shader_parameter("metal_tex", 1.0 if m.metallic_texture else 0.0); s.set_shader_parameter("ao_tex", 1.0 if m.ao_enabled or m.roughness_texture.resource_path.ends_with("arm.jpg") or m.roughness_texture.resource_path.contains("_arm_") else 0.0)
	if Mats.DEF.has(n) and String(Mats.DEF[n][0]) in ["red_brick", "church_bricks_02", "old_stone_wall", "stone_block_wall", "weathered_planks", "wooden_rough_planks", "plywood"]: Mats._deep(s, Mats.DEF[n][0])
	if m.transparency == BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR: s.set_shader_parameter("scissor", m.alpha_scissor_threshold)
	var g: Array = GRAIN.get(n, ["white_plaster_rough_01", 4.0, .05] if own else ["rough_linen", 5.0, .45] if key.ends_with("c") else ["rough_wood", 2.2, .06] if m.metallic < 0.5 else ["white_plaster_rough_01", 3.0, .15])
	s.set_shader_parameter("det_n", Mats.tex(g[0], "nor")); s.set_shader_parameter("det_s", g[1]); s.set_shader_parameter("det", g[2]); _p[key] = s; return s
static func fits(a: Material) -> bool: return _pane(a) or a is BaseMaterial3D and String(a.resource_name).ends_with("_fringe") or a is BaseMaterial3D and String(a.resource_name) in GLASS or a is BaseMaterial3D and a.transparency in [BaseMaterial3D.TRANSPARENCY_DISABLED, BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR] and not a.emission_enabled and not a.no_depth_test and a.shading_mode == BaseMaterial3D.SHADING_MODE_PER_PIXEL and not String(a.resource_name) in SKIP and not a.albedo_texture is ViewportTexture
## the power has been off for decades: a bulb that came lit with its model is only frosted glass here
static func dead(a: Material) -> Material:
	if not (a is BaseMaterial3D and a.emission_enabled): return a
	var key := "dead:%d" % a.get_instance_id(); if _p.has(key): return _p[key]
	var s: BaseMaterial3D = a.duplicate(); s.emission_enabled = false; _p[key] = s; return s
func build(world: StageWorld) -> Dress:
	w = world; _p.clear(); if off or DisplayServer.get_name() == "headless": return self
	var lived: bool = w.def.has("prep") or w.def.get("id", "") == "garage"; var rng := RandomNumberGenerator.new(); rng.seed = 11
	for m: MeshInstance3D in w.find_children("*", "MeshInstance3D", true, false):
		if String(m.name).ends_with("_flame"): m.visible = false; continue      # nobody has been here to light it
		if m.mesh == null or m is Flood or m.has_meta("unlit"): continue
		if m.get_parent() and m.get_parent().get_parent() is Door: _open_air(m, m.get_parent().get_parent())
		var c := m.global_transform * m.get_aabb().get_center(); var at: Array = w.locate(c); if at.size() < 2 or String(at[1]) == "": continue
		var q: Node = m; var d := {}
		while q and q != w:
			if q.has_meta("def"): d = q.get_meta("def"); break
			q = q.get_parent()
		var hit := false; var model := String(d.get("m", d.get("t", "")))
		if m.material_override:
			if fits(m.material_override): m.material_override = surface(m.material_override, model); hit = true
		else:
			for k in m.mesh.get_surface_count(): var a := m.get_active_material(k) if lived or not d.has("m") else dead(m.get_active_material(k)); if fits(a): m.set_surface_override_material(k, surface(a, model)); hit = true
		if not hit: continue
		m.material_overlay = null; var b := m.global_basis.orthonormalized(); var up := (b.inverse() * Vector3.UP).normalized(); var fl: float = w.builder.rooms[at[1]].y; var y := 0.12 if lived else 1.0
		if d.has("dust") and float(d.dust) > 0.0: y *= float(d.dust) / 0.6
		if d.has("station") or m.get_parent() is Pickup: y *= 0.25
		if m.mesh.get_surface_count() > 0 and m.mesh.surface_get_material(0) and String(m.mesh.surface_get_material(0).resource_name) == "own_coal": y *= 0.25      # it sheds dust as it settles and is black under what is left
		m.set_instance_shader_parameter("rest", Vector4(up.x, up.y, up.z, m.global_position.y - fl)); m.set_instance_shader_parameter("years", Vector2(y * rng.randf_range(0.8, 1.15), rng.randf())); todo.append([m, c, at[1]])
	return self
## A door to the outside hangs in the wall, where the nearest known light is that of the room behind it. Its weather side is told how much sky it sees.
func _open_air(m: MeshInstance3D, d: Node3D) -> void:
	for s in [1.0, -1.0]:
		var p: Vector3 = d.global_transform * Vector3(0, 1.0, s * .7); var at: Array = w.locate(p); if at.size() > 1 and String(at[1]) != "": continue
		var roof = w.def.get("porches", []).any(func(q: Dictionary) -> bool: return float(q.get("roof", 0)) > 0.0 and Rect2(q.rect[0], q.rect[1], q.rect[2] - q.rect[0], q.rect[3] - q.rect[1]).grow(.2).has_point(Vector2(p.x, p.z)))
		m.set_instance_shader_parameter("open_air", Vector2(s, .40 if roof else .75)); return
## which window does it see best? One ray each from the likeliest few, a slice of the list per frame
func _physics_process(_dt: float) -> void:
	if todo.is_empty(): set_physics_process(false); return
	var sp := w.get_world_3d().direct_space_state; var n := 120
	while n > 0 and not todo.is_empty():
		n -= 1; var j: Array = todo.pop_back(); if not is_instance_valid(j[0]): continue
		var c: Vector3 = j[1]; var r := []
		for q in w.builder.windows:
			var p: Vector3 = q.x.origin + Vector3.UP * float(q.h) * 0.5; var v := c - p; var L := v.length(); if L > 11.0 or absf(v.y) > 2.6: continue
			var f := v.dot(q.x.basis.z.normalized()) / maxf(L, 0.01); if f < 0.03: continue
			r.append([f * float(q.w) * float(q.h) * float(q.open) / maxf(L * L, 0.6), p, q])
		r.sort_custom(func(a, b) -> bool: return a[0] > b[0]); var rad: float = (j[0] as MeshInstance3D).get_aabb().size.length() * 0.5 * j[0].global_basis.get_scale().x + 0.25
		for e in r.slice(0, 3):
			var o: Vector3 = e[1] + e[2].x.basis.z.normalized() * 0.25; var h := sp.intersect_ray(PhysicsRayQueryParameters3D.create(o, c, 1)); if h and h.position.distance_to(c) > rad: continue
			var z: Vector3 = e[2].x.basis.z.normalized(); var cur := String(e[2].o.get("curtain", "")); j[0].set_instance_shader_parameter("pane", Vector4(e[1].x, e[1].y, e[1].z, float(e[2].w) * 0.45)); j[0].set_instance_shader_parameter("pane_n", Vector4(z.x, z.z, float(e[2].h) * 0.45, float(e[2].open) * float({"": 1.0, "one": 0.7, "sheer": 0.6, "heavy": 0.45}.get(cur, 1.0)))); break
