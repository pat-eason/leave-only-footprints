class_name StageWorld
extends Node3D
## Runtime container for one stage: environment, sun, GI, building, props, water and the queries gameplay needs.
signal lamp_lit
var builder: StageBuilder
var props: StageProps
var def := {}
var gdef := {}
var story := {}
var sun: DirectionalLight3D
var env: Environment
var session: Node
var named := {}          # props other systems look up
var ladders: Array[LadderSpot] = []
var weak: Array = []
var sluice: Sluice
var water_node: MeshInstance3D
var water_y := -99.0
var water_to := -99.0
var water_top := 0.0
var water_block: StaticBody3D
var clue: MeshInstance3D
var clue_a := 0.0
static func read_json(p: String) -> Dictionary: return StageBuilder.load_def(p) if FileAccess.file_exists(p) else {}
func load_stage(id: String, opts := {}) -> void:
	var d := "res://stages/%s/%s." % [id, id]; def = StageBuilder.load_def(d + "stage.json"); story = read_json(d + "story.json")
	for k in ["notes", "pois"]: if not story.has(k): story[k] = {}
	if opts.get("preview", false): World.begin(id, {})
	builder = StageBuilder.new(); _environment(); var t := Time.get_ticks_msec(); builder.build(def, self); weak = builder.actors.get_children().filter(func(n: Node) -> bool: return n is WeakFloor); var t1 := Time.get_ticks_msec(); props = StageProps.new(); props.build(self, builder, read_json(d + "props.json"), story); print("shell ms ", t1 - t, " props ms ", Time.get_ticks_msec() - t1)
	if def.has("water"): _water(def.water)
	var wl := WindowLight.new(); add_child(wl); wl.build(self); _probes(); clue = named.get("lamp_code"); var pl := Misc.Placed.new(); builder.actors.add_child(pl); pl.build(self)
	if not opts.get("no_gi", false) and Settings.tier().gi and DisplayServer.get_name() != "headless": _gi(id)
	Settings.changed.connect(_tier); _tier()
func cam_attributes() -> CameraAttributes:
	var q: Dictionary = def.get("light", {}); var c := CameraAttributesPractical.new(); c.auto_exposure_enabled = true; c.auto_exposure_scale = float(q.get("exposure", 0.27)); c.auto_exposure_speed = 1.6; c.auto_exposure_min_sensitivity = 40.0; c.auto_exposure_max_sensitivity = float(q.get("max_iso", 550.0)); return c
## what a camera sees by when its owner is under a roof: no open-sky sheen or fill, just what comes through the windows
var env_in: Environment       # rooms with windows
var env_dark: Environment     # rooms without
var _lit := {}
func env_for(room: String) -> Environment:
	if room == "" or not def.has("ground_y"): return null
	if not _lit.has(room):
		var poly: PackedVector2Array = builder.rooms[room].poly; var lv: String = builder.rooms[room].def.level; _lit[room] = false
		for o in builder.openings:
			if o.level != lv or o.get("type", "") != "window": continue
			var c := Vector2(o.at[0], o.at[1])
			for i in poly.size():
				if Geometry2D.get_closest_point_to_segment(c, poly[i], poly[(i + 1) % poly.size()]).distance_to(c) < 0.35: _lit[room] = true
		_lit[room] = builder.rooms[room].def.get("daylit", _lit[room]) and lv != "cellar"
	return env_in if _lit[room] else env_dark
func _indoor() -> void:
	env_in = env.duplicate(); env_in.reflected_light_source = Environment.REFLECTION_SOURCE_DISABLED; env_in.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; env_in.ambient_light_sky_contribution = 0.0
	var a: Array = def.get("light", {}).get("indoor", [0.62, 0.68, 0.76, 0.045]); env_in.ambient_light_color = Color(a[0], a[1], a[2]); env_in.ambient_light_energy = float(a[3])
	env_dark = env_in.duplicate(); env_dark.ambient_light_energy = float(a[3]) * 0.2; env_in.fog_light_energy = 0.22; env_dark.fog_enabled = false
func _tier() -> void:
	var t := Settings.tier(); if env == null: return
	for e: Environment in [env, env_in, env_dark]:
		if e: e.volumetric_fog_enabled = t.fogvol; e.ssao_enabled = t.ssao > 0
	RenderingServer.environment_set_ssao_quality([0, 1, 2, 3][t.ssao], true, 0.5, 2, 50, 300)
func _environment() -> void:
	var q: Dictionary = def.get("light", {}); env = Environment.new(); var sky := Sky.new(); var pm := PanoramaSkyMaterial.new(); pm.panorama = load("res://assets/hdri/%s.hdr" % q.get("sky", "kloofendal_misty_morning_puresky")); pm.energy_multiplier = float(q.get("sky_energy", 1.0)); sky.sky_material = pm; sky.radiance_size = Sky.RADIANCE_SIZE_256
	env.background_mode = Environment.BG_SKY; env.sky = sky; env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY; env.ambient_light_energy = 0.0; env.ambient_light_sky_contribution = 1.0; env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	if q.has("ambient"): env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; env.ambient_light_color = Color(q.ambient[0], q.ambient[1], q.ambient[2]); env.ambient_light_energy = float(q.ambient[3])
	env.tonemap_mode = Environment.TONE_MAPPER_AGX; env.tonemap_exposure = 1.0
	env.ssao_enabled = true; env.ssao_radius = 0.9; env.ssao_intensity = 2.4; env.glow_enabled = true; env.glow_intensity = 0.5; env.glow_bloom = 0.03; env.glow_hdr_threshold = 1.2
	env.volumetric_fog_enabled = true; env.volumetric_fog_density = float(q.get("dust", 0.012)) * 0.6; env.volumetric_fog_albedo = Color(0.86, 0.84, 0.78); env.volumetric_fog_anisotropy = 0.55; env.volumetric_fog_length = 36.0; env.volumetric_fog_gi_inject = 0.25; env.volumetric_fog_ambient_inject = 0.0
	env.fog_enabled = true; env.fog_mode = Environment.FOG_MODE_EXPONENTIAL; env.fog_density = float(q.get("fog", 0.0060)); env.fog_light_color = Color(0.60, 0.65, 0.66); env.fog_sky_affect = 0.25; env.fog_light_energy = 0.7
	env.adjustment_enabled = true; env.adjustment_saturation = 0.80; env.adjustment_contrast = 1.10
	var we := WorldEnvironment.new(); we.environment = env; add_child(we); _indoor(); var sn: Array = q.get("sun", [-24, 38, 5.0])
	if float(sn[2]) > 0.0: sun = DirectionalLight3D.new(); sun.rotation_degrees = Vector3(sn[0], sn[1], 0); sun.light_energy = float(sn[2]); sun.light_color = Color(1.0, 0.93, 0.83); sun.shadow_enabled = true; sun.directional_shadow_max_distance = 48; sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS; sun.shadow_caster_mask = 0xFFFFFFFF & ~StageProps.INDOOR; sun.directional_shadow_blend_splits = true; sun.light_angular_distance = 0.6; sun.shadow_bias = 0.04; sun.shadow_normal_bias = 1.2; sun.light_volumetric_fog_energy = 2.2; add_child(sun)
## Bounce light. Baked data is cached next to the stage (tools/bake_gi.sh) and rebaked live if the stage files have changed since.
func _gi(id: String) -> void:
	var q: Dictionary = def.get("gi", {"size": [26, 20, 24], "at": [6.0, 5.2, 4.6]}); var v := VoxelGI.new(); v.subdiv = VoxelGI.SUBDIV_256; v.size = Vector3(q.size[0], q.size[1], q.size[2]); v.position = Vector3(q.at[0], q.at[1], q.at[2]); v.camera_attributes = CameraAttributesPractical.new()
	var path := "res://stages/%s/%s.voxel.res" % [id, id]; var key := gi_key(id); var fresh := true
	if ResourceLoader.exists(path): var d: VoxelGIData = load(path); if d.get_meta("key", "") == key or not OS.has_feature("editor"): v.data = d; fresh = false
	add_child(v)
	if fresh:
		var t := Time.get_ticks_msec(); v.bake(); print("voxel bake ms ", Time.get_ticks_msec() - t); v.data.set_meta("key", key)
		if OS.has_feature("editor"): ResourceSaver.save(v.data, path, ResourceSaver.FLAG_COMPRESS)
	# small things stay out of the bake, but once it exists they should be lit by it rather than by the open sky
	for n: GeometryInstance3D in find_children("*", "GeometryInstance3D", true, false): n.gi_mode = GeometryInstance3D.GI_MODE_STATIC
	v.data.interior = q.get("interior", false); v.data.energy = float(q.get("energy", 0.36)); v.data.propagation = 0.7; v.data.dynamic_range = 4.0; v.data.bias = 1.2; v.data.normal_bias = 1.0; v.data.use_two_bounces = true
## one still reflection per room, so mirrors, puddles and brass show the room and not the sky
func _probes() -> void:
	if Settings.tier().ssao < 1 or DisplayServer.get_name() == "headless": return
	for r in builder.rooms.values():
		if r.def.get("minor", false): continue
		var bb := Rect2(r.poly[0], Vector2.ZERO); for v in r.poly: bb = bb.expand(v)
		var p := ReflectionProbe.new(); p.update_mode = ReflectionProbe.UPDATE_ONCE; p.interior = true; p.box_projection = true; p.size = Vector3(bb.size.x, r.h, bb.size.y) + Vector3.ONE * 0.1; p.position = Vector3(bb.get_center().x, r.y + r.h * 0.5, bb.get_center().y); p.max_distance = 14.0; p.enable_shadows = false; p.blend_distance = 0.3; p.ambient_mode = ReflectionProbe.AMBIENT_DISABLED; add_child(p)
static func gi_key(id: String) -> String: var d := "res://stages/%s/%s." % [id, id]; return FileAccess.get_md5(d + "stage.json") + FileAccess.get_md5(d + "props.json") + FileAccess.get_md5("res://toolkit/mats.gd")
# ---------------------------------------------------------------- queries
## 0..1: how well you can see in a room by its windows alone. Light comes a little way through open arches.
var _day := {}
func daylight(room: String) -> float:
	if room == "" or not def.has("ground_y"): return 1.0
	if _day.is_empty():
		for id in builder.rooms:
			var a := 0.0; var poly: PackedVector2Array = builder.rooms[id].poly; for i in poly.size(): a += poly[i].cross(poly[(i + 1) % poly.size()]) * 0.5
			var g := 0.0; for i in builder.windows: if id in i.o.get("_sides", []): g += float(i.w) * float(i.h) * float(i.open) * float({"": 1.0, "one": 0.7, "sheer": 0.6, "heavy": 0.45}.get(i.o.get("curtain", ""), 1.0))
			_day[id] = clampf(g / maxf(absf(a), 1.0) / 0.07, 0.0, 1.0)
		var own := _day.duplicate()
		for o in builder.openings: if o.get("type", "") == "arch" and o.get("_sides", []).size() == 2: for k in 2: _day[o._sides[k]] = maxf(_day[o._sides[k]], float(own[o._sides[1 - k]]) * 0.45)
	return _day.get(room, 0.0)
func players() -> Array: return session.players.values() if session else []
func room_def(id: String) -> Dictionary: return builder.rooms[id].def if builder and builder.rooms.has(id) else {}
## [level, room] for a position; "" when outside
func locate(p: Vector3) -> Array:
	var best := ""; var by := -INF
	for l in builder.levels: var y: float = builder.levels[l].y; if p.y > y - 0.75 and y > by: by = y; best = l
	if best == "": return ["", ""]
	var rid: String = builder.room_at(best, Vector2(p.x, p.z)); var gy := float(def.get("ground_y", 0.0))
	if rid == "" and by < gy - 0.75 and p.y > gy - 0.4:      # out in the yard: that is the ground floor's page, not the cellar's
		var up := INF
		for l in builder.levels: var y: float = builder.levels[l].y; if y >= gy - 0.75 and y < up: up = y; best = l
		rid = builder.room_at(best, Vector2(p.x, p.z))
	return [best, rid]
func surface_at(p: Vector3, room: String, _level: String) -> String:
	if room == "": return "wood" if p.y > float(def.get("ground_y", 0.0)) + 0.35 else "leaves" if def.has("ground_y") else "stone"
	var r: Dictionary = builder.rooms[room]; if r.st.has("wall_solid") and r.def.level != "attic" or r.style_surface == "stone": return "stone"
	return "debris" if randf() < clampf(float(r.st.floor.get("rubble", 0.2)) * 1.1, 0, 0.85) else "wood"
func footfall(p: Player, k: float) -> void: for f in weak: f.step(p, k)
func nearest_ladder(p: Vector3) -> LadderSpot:
	var b: LadderSpot = null; var bd := 2.5
	for l in ladders: var a := l.foot(); var q := Vector3(a.x, clampf(p.y, a.y, l.head().y), a.z); if p.distance_to(q) < bd and l.kind: bd = p.distance_to(q); b = l
	return b
# ---------------------------------------------------------------- flood water
func _water(d: Dictionary) -> void:
	water_top = float(d.top); water_y = water_top; water_to = water_top; water_node = MeshInstance3D.new(); var g := Geo.new(); var r: Array = d.rect; var y := 0.0
	g.quad(Mats.get_mat("water"), [Vector3(r[0], y, r[1]), Vector3(r[2], y, r[1]), Vector3(r[2], y, r[3]), Vector3(r[0], y, r[3])], Vector3.UP, [Vector2(r[0], r[1]), Vector2(r[2], r[1]), Vector2(r[2], r[3]), Vector2(r[0], r[3])]); water_node = g.commit(self, "Water", false); water_node.position.y = water_y; water_node.gi_mode = GeometryInstance3D.GI_MODE_DISABLED; water_node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var q: Array = d.block; water_block = builder._box_body(self, Transform3D(Basis(), Vector3(q[0], q[1], q[2])), Vector3(q[3], q[4], q[5]), 16); if sluice: set_water(1.0 - sluice.amount(), true)
func set_water(f: float, instant := false) -> void:
	if water_node == null: return
	var lo := float(def.water.low); water_to = lerpf(lo, water_top, f); if instant: water_y = water_to
func draining() -> bool: return water_node != null and water_y > water_to + 0.01
func water_depth(p: Vector3) -> float:
	if water_node == null or not water_node.visible: return 0.0
	var r: Array = def.water.rect; return maxf(water_y - p.y, 0.0) if p.x > r[0] and p.x < r[2] and p.z > r[1] and p.z < r[3] else 0.0
func _process(dt: float) -> void:
	if water_node: water_y = move_toward(water_y, water_to, dt * 0.11); water_node.position.y = water_y; var gone := water_y <= float(def.water.low) + 0.005; water_node.visible = not gone; var open := water_y < float(def.water.wade); water_block.collision_layer = 0 if open else 16
	if clue: clue_a = move_toward(clue_a, 1.0 if _clue_lit() else 0.0, dt * 1.2); (clue.material_override as StandardMaterial3D).albedo_color.a = clue_a * 0.95; clue.visible = clue_a > 0.01
## chalk on the cellar wall only reads when light rakes down through the hall register
func _clue_lit() -> bool:
	var h: Dictionary = {}; for q in def.get("holes", []): if q.get("id", "") == "register": h = q
	if h.is_empty(): return false
	var c := Vector3((h.rect[0] + h.rect[2]) * .5, float(builder.levels[h.level].y), (h.rect[1] + h.rect[3]) * .5); var ls: Array = get_tree().get_nodes_in_group("beam")
	for l: SpotLight3D in ls:
		if not l.is_visible_in_tree() or l.light_energy < 0.5: continue
		var v := c - l.global_position; if v.length() > 2.4 or v.y > -0.25: continue
		if (-l.global_basis.z).angle_to(v) < deg_to_rad(l.spot_angle) * 0.72: return true
	return false
