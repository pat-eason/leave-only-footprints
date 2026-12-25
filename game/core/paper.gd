class_name Paper
## Turns text or a picture into a printed/handwritten sheet. Textures are rendered once on demand and cached.
const HAND := ["Bradley Hand", "Segoe Script", "Ink Free", "Snell Roundhand", "URW Chancery L"]
const COPPER := ["Snell Roundhand", "Segoe Script", "Apple Chancery", "Bradley Hand", "URW Chancery L"]
const TYPE := ["American Typewriter", "Courier New", "Liberation Mono"]
const PRINT := ["Times New Roman", "Georgia", "Liberation Serif"]
const KID := ["Chalkboard", "Comic Sans MS", "Bradley Hand"]
static var _fonts := {}
static var _tex := {}
static func font(style: String) -> Font:
	if not _fonts.has(style): var f := SystemFont.new(); f.font_names = PackedStringArray({"hand": HAND, "copper": COPPER, "type": TYPE, "print": PRINT, "kid": KID}.get(style, HAND)); f.antialiasing = TextServer.FONT_ANTIALIASING_GRAY; f.generate_mipmaps = true; _fonts[style] = f
	return _fonts[style]
const INK := {"hand": Color(0.10, 0.10, 0.20), "copper": Color(0.17, 0.10, 0.06), "type": Color(0.10, 0.09, 0.08), "print": Color(0.09, 0.08, 0.07), "kid": Color(0.30, 0.13, 0.10)}
## d: {text, style, title?, size?, paper:[r,g,b]?, pw, ph}
static func texture(d: Dictionary, apply: Callable) -> void:
	var key := str(hash(d.get("text", "") + d.get("style", "") + d.get("title", "") + str(d.get("clear", false))))
	if _tex.has(key): apply.call(_tex[key]); return
	if DisplayServer.get_name() == "headless": return
	var pw := float(d.get("pw", 0.16)); var ph := float(d.get("ph", 0.22)); var W := 720; var H := int(W * ph / pw); var vp := SubViewport.new(); vp.size = Vector2i(W, H); vp.disable_3d = true; vp.transparent_bg = d.get("clear", false); vp.render_target_update_mode = SubViewport.UPDATE_ONCE; Engine.get_main_loop().root.add_child(vp)
	var pc: Array = d.get("paper", [0.80, 0.73, 0.58])
	if not d.get("clear", false):
		var bg := ColorRect.new(); bg.color = Color(pc[0], pc[1], pc[2]); bg.size = Vector2(W, H); vp.add_child(bg); var st := TextureRect.new(); st.texture = Mats.tex("yellow_plaster", "diff"); st.size = Vector2(W, H) * 1.6; st.position = Vector2(-hash(key) % 200, -hash(key) % 260); st.expand_mode = TextureRect.EXPAND_IGNORE_SIZE; st.modulate = Color(0.75, 0.68, 0.52, 0.30); vp.add_child(st)
	var style: String = d.get("style", "hand"); var ink: Color = INK.get(style, Color.BLACK); if d.has("ink"): ink = Color(d.ink[0], d.ink[1], d.ink[2])
	var m := int(d.get("margin", 52)); var y := float(m)
	if d.has("title"):
		var t := Label.new(); t.text = d.title; t.add_theme_font_override("font", font(d.get("title_style", style))); t.add_theme_font_size_override("font_size", int(d.get("title_size", 46))); t.add_theme_color_override("font_color", ink); t.position = Vector2(m, y); t.size.x = W - m * 2; t.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER; t.autowrap_mode = TextServer.AUTOWRAP_WORD; vp.add_child(t); y += t.get_combined_minimum_size().y + 14
	var l := Label.new(); l.text = d.get("text", ""); l.add_theme_font_override("font", font(style)); l.add_theme_font_size_override("font_size", int(d.get("size", 34))); l.add_theme_color_override("font_color", ink); l.add_theme_constant_override("line_spacing", 4); l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART; l.position = Vector2(m, y); l.size = Vector2(W - m * 2, H - y - m * 0.5); if d.get("center", false): l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	vp.add_child(l); var fs := int(d.get("size", 34))
	while l.get_line_count() * (l.get_line_height() + 4) > l.size.y and fs > 14: fs -= 2; l.add_theme_font_size_override("font_size", fs)
	await RenderingServer.frame_post_draw; await RenderingServer.frame_post_draw; if not is_instance_valid(vp): return
	var im := vp.get_texture().get_image(); vp.queue_free(); if im == null: return
	im.generate_mipmaps(); var tx := ImageTexture.create_from_image(im); _tex[key] = tx; apply.call(tx)
static func sheet_mesh(pw: float, ph: float, curl := 0.006) -> ArrayMesh:
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES); var n := 8
	for j in n + 1: for i in n + 1: var u := i / float(n); var v := j / float(n); st.set_uv(Vector2(u, v)); var k := absf(u - 0.5) * 2.0; var q := absf(v - 0.5) * 2.0; st.add_vertex(Vector3((u - 0.5) * pw, curl * (k * k * k + q * q * 0.7 * (0.4 + u)), (v - 0.5) * ph))
	for j in n: for i in n: var a := j * (n + 1) + i; for q in [a, a + 1, a + n + 2, a, a + n + 2, a + n + 1]: st.add_index(q)
	st.generate_normals(); st.generate_tangents(); return st.commit()
static func mat(tex: Texture2D = null) -> StandardMaterial3D: var m := StandardMaterial3D.new(); m.albedo_texture = tex; m.roughness = 0.95; m.cull_mode = BaseMaterial3D.CULL_DISABLED; m.albedo_color = Color(0.86, 0.84, 0.80); m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC; return m
## put printed content on a model used as a note: paper is replaced, everything else gets a sheet laid on its top face
static func skin(n: Node3D, d: Dictionary) -> void:
	var b := Kit.aabb(n); var model: String = d.get("model", "paper"); var pw := float(d.get("pw", 0.0)); var ph := float(d.get("ph", 0.0)); if pw <= 0.0: pw = b.size.x * (1.0 if model in ["paper", "photo"] else 0.88) / n.scale.x; ph = b.size.z * (1.0 if model in ["paper", "photo"] else 0.88) / n.scale.z
	d["pw"] = pw; d["ph"] = ph; var q := MeshInstance3D.new(); q.mesh = sheet_mesh(pw, ph, 0.006 if model == "paper" else 0.0006); var m := mat(); m.albedo_color = Color(0.72, 0.65, 0.50); q.material_override = m; q.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
	if model == "paper" and n is MeshInstance3D: n.mesh = null
	q.position = Vector3(b.get_center().x / n.scale.x, (b.end.y / n.scale.y + 0.0012) if model != "paper" else 0.001, b.get_center().z / n.scale.z); n.add_child(q)
	var set_t := func(t: Texture2D) -> void: if is_instance_valid(q): m.albedo_texture = t; m.albedo_color = Color(0.88, 0.86, 0.82); var on := q.material_override as ShaderMaterial; if on: on.set_shader_parameter("alb_t", t); on.set_shader_parameter("col", m.albedo_color)      # the page is written a moment after the room is dressed
	if d.has("art"): set_t.call(load("res://assets/generated/%s.png" % d.art)); m.albedo_color = Color(0.80, 0.74, 0.62)
	else: texture(d, set_t)
