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
var clue: MeshInstance3D
var clue_a := 0.0
var air: DustAir
var sound: Acoustics
var lit := false        # daylight comes from the traced light file (see LightBake), not from live bounce
static func read_json(p: String) -> Dictionary: return StageBuilder.load_def(p) if FileAccess.file_exists(p) else {}
func load_stage(id: String, opts := {}) -> void:
	var d := "res://stages/%s/%s." % [id, id]; def = StageBuilder.load_def(d + "stage.json"); story = read_json(d + "story.json")
	for k in ["notes", "pois"]: if not story.has(k): story[k] = {}
	if opts.get("preview", false): World.begin(id, {})
	builder = StageBuilder.new(); _environment(); var t := Time.get_ticks_msec(); builder.build(def, self); weak = builder.actors.get_children().filter(func(n: Node) -> bool: return n is WeakFloor); var t1 := Time.get_ticks_msec(); props = StageProps.new(); props.build(self, builder, read_json(d + "props.json"), story); print("shell ms ", t1 - t, " props ms ", Time.get_ticks_msec() - t1)
	if def.has("water"): _water(def.water)
	lit = LightBake.apply(self, id); if lit: _lit_env()
	add_child(Dress.new().build(self)); _earth()
	var wl := WindowLight.new(); add_child(wl); wl.build(self); air = DustAir.new(); add_child(air); air.build(self); _live.call_deferred(); sound = Acoustics.new(); add_child(sound); sound.build(self); Sfx.enter(sound); _probes(); clue = named.get("lamp_code"); var pl := Misc.Placed.new(); builder.actors.add_child(pl); pl.build(self)
	if not lit and not opts.get("no_gi", false) and Settings.tier().gi and DisplayServer.get_name() != "headless": _gi(id)
	Settings.changed.connect(_tier); _tier()
## Eyes open wide in a dark hall, but not behind a lit torch: what the beam falls on sets them
func _eyes(dt: float) -> void:
	if not lit: return
	var q: Dictionary = def.get("light", {}); var wide := float(q.get("eye_max", 260.0)); var lamp := minf(float(q.get("eye_lamp", 520.0)), wide)
	for p: Player in players():
		if not is_instance_valid(p) or p.cam == null or not p.cam.attributes is CameraAttributesPractical: continue
		var on: bool = p.torch and p.torch.visible or p.lamp and p.lamp.visible; var a: CameraAttributesPractical = p.cam.attributes; a.auto_exposure_max_sensitivity = lerpf(a.auto_exposure_max_sensitivity, lamp if on else wide, 1.0 - exp(-dt * (2.5 if on else 0.7)))
func cam_attributes() -> CameraAttributes:
	var q: Dictionary = def.get("light", {}); var c := CameraAttributesPractical.new()
	# an eye that adapts a little, never enough to turn a dark room into a lit one
	if lit: c.auto_exposure_enabled = true; c.auto_exposure_scale = float(q.get("eye", 0.16)); c.auto_exposure_speed = 0.9; c.auto_exposure_min_sensitivity = float(q.get("eye_min", 60.0)); c.auto_exposure_max_sensitivity = float(q.get("eye_max", 260.0)); return c
	c.auto_exposure_enabled = true; c.auto_exposure_scale = float(q.get("exposure", 0.27)); c.auto_exposure_speed = 1.6; c.auto_exposure_min_sensitivity = 40.0; c.auto_exposure_max_sensitivity = float(q.get("max_iso", 550.0)); return c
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
	env_in = env.duplicate(); env_in.fog_mode = Environment.FOG_MODE_EXPONENTIAL; env_in.fog_density = float(def.get("light", {}).get("fog", 0.0060)); env_in.fog_light_color = Color(0.60, 0.65, 0.66); env_in.fog_sky_affect = 0.25; env_in.reflected_light_source = Environment.REFLECTION_SOURCE_DISABLED; env_in.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; env_in.ambient_light_sky_contribution = 0.0
	var a: Array = def.get("light", {}).get("indoor", [0.62, 0.68, 0.76, 0.045]); env_in.ambient_light_color = Color(a[0], a[1], a[2]); env_in.ambient_light_energy = float(a[3])
	env_in.volumetric_fog_length = 18.0      # no view indoors is longer, and a coarse grid lets the beams soak through walls
	env_dark = env_in.duplicate(); env_dark.ambient_light_energy = float(a[3]) * 0.2; env_in.fog_light_energy = 0.22; env_dark.fog_enabled = false
## with traced light the fill terms are gone: whatever the windows do not reach stays dark
func _lit_env() -> void:
	for e: Environment in [env_in, env_dark]: e.ambient_light_energy = 0.0; e.fog_enabled = false
	env.ambient_light_energy = 0.0; env.ssao_intensity = 1.6; env.ssao_light_affect = 0.25; for e: Environment in [env_in, env_dark]: e.ssao_intensity = 0.9; e.ssao_radius = 0.28; e.ssao_light_affect = 0.0; e.ambient_light_energy = 0.0035; e.ambient_light_color = Color(0.70, 0.80, 1.0); e.volumetric_fog_gi_inject = 0.0
func _tier() -> void:
	var t := Settings.tier(); if env == null: return
	for e: Environment in [env, env_in, env_dark]:
		if e: e.volumetric_fog_enabled = t.fogvol and not (e == env and def.has("ground_y")); e.ssao_enabled = t.ssao > 0
	if sun: sun.directional_shadow_blend_splits = Settings.v.tier in ["high", "ultra"]
	RenderingServer.environment_set_ssao_quality([0, 1, 2, 3][t.ssao], true, 0.5, 2, 50, 300)
func _environment() -> void:
	var q: Dictionary = def.get("light", {}); env = Environment.new(); var sky := Sky.new(); var pm := PanoramaSkyMaterial.new(); pm.panorama = load("res://assets/hdri/%s.hdr" % q.get("sky", "kloofendal_misty_morning_puresky")); pm.energy_multiplier = float(q.get("sky_energy", 1.0)); sky.sky_material = _closed(pm) if def.has("ground_y") and not LightBake.exporting else pm; sky.radiance_size = Sky.RADIANCE_SIZE_256
	env.background_mode = Environment.BG_SKY; env.sky = sky; env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY; env.ambient_light_energy = 0.0; env.ambient_light_sky_contribution = 1.0; env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	if q.has("ambient"): env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; env.ambient_light_color = Color(q.ambient[0], q.ambient[1], q.ambient[2]); env.ambient_light_energy = float(q.ambient[3])
	env.tonemap_mode = Environment.TONE_MAPPER_AGX; env.tonemap_exposure = 1.25; env.tonemap_agx_white = 7.0; env.tonemap_agx_contrast = 1.2
	env.ssao_enabled = true; env.ssao_radius = 0.9; env.ssao_intensity = 2.4; env.glow_enabled = true; env.glow_intensity = 0.5; env.glow_bloom = 0.03; env.glow_hdr_threshold = 1.2
	env.volumetric_fog_enabled = true; env.volumetric_fog_density = float(q.get("dust", 0.012)) * 0.6; env.volumetric_fog_albedo = Color(0.86, 0.84, 0.78); env.volumetric_fog_anisotropy = 0.55; env.volumetric_fog_length = 36.0; env.volumetric_fog_gi_inject = 0.25; env.volumetric_fog_ambient_inject = 0.0
	env.fog_enabled = true; env.fog_mode = Environment.FOG_MODE_EXPONENTIAL; env.fog_density = float(q.get("fog", 0.0060)); env.fog_light_color = Color(0.60, 0.65, 0.66); env.fog_sky_affect = 0.25; env.fog_light_energy = 0.7
	if def.has("ground_y"): env.fog_mode = Environment.FOG_MODE_DEPTH; env.fog_density = 0.72; env.fog_depth_begin = 25.0; env.fog_depth_end = 125.0; env.fog_depth_curve = 0.9; env.fog_light_color = Color(0.66, 0.68, 0.70); env.fog_light_energy = 0.62; env.fog_sky_affect = 0.0      # wet air: nothing near is veiled, the far trees sink into it
	env.adjustment_enabled = true; env.adjustment_saturation = float(q.get("sat", 0.92)); env.adjustment_contrast = 1.0
	var we := WorldEnvironment.new(); we.environment = env; add_child(we); _indoor(); var sn: Array = q.get("sun", [-24, 38, 5.0])
	if float(sn[2]) > 0.0: sun = DirectionalLight3D.new(); sun.rotation_degrees = Vector3(sn[0], sn[1], 0); sun.light_energy = float(sn[2]); sun.light_color = Color(1.0, 0.93, 0.83); sun.shadow_enabled = true; sun.directional_shadow_max_distance = 48; sun.directional_shadow_pancake_size = 100.0; sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS; sun.shadow_caster_mask = 0xFFFFFFFF & ~StageProps.INDOOR; sun.directional_shadow_blend_splits = true; sun.light_angular_distance = 0.6; sun.shadow_bias = 0.04; sun.shadow_normal_bias = 1.2; sun.light_volumetric_fog_energy = 2.2; add_child(sun)
## the sky as it is seen, with cloud in it; its light stays that of the panorama the stage was traced with
func _closed(pm: PanoramaSkyMaterial) -> ShaderMaterial:
	var m := ShaderMaterial.new(); m.shader = load("res://shaders/sky_closed.gdshader"); m.set_shader_parameter("glow", pm.panorama); m.set_shader_parameter("seen", load("res://assets/hdri/kloofendal_overcast_puresky.hdr")); m.set_shader_parameter("masks", Mats.masks()); m.set_shader_parameter("energy", pm.energy_multiplier); return m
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
## The soil round a cellar. Its walls are only drawn from inside, so without this the sun walks straight through them.
func _earth() -> void:
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES); var n := 0
	for r in builder.rooms.values():
		if r.y > -1.0 or r.y + r.h > 0.4: continue
		var top: float = r.y + r.h + 0.12; var lo: float = r.y - 0.3; var out := StageBuilder.inset(r.poly, -0.10); n += 1
		for i in Geometry2D.triangulate_polygon(out): st.add_vertex(Vector3(out[i].x, top, out[i].y))
		for i in out.size(): var a: Vector2 = out[i]; var b: Vector2 = out[(i + 1) % out.size()]; for q in [[a, lo], [b, lo], [b, top], [a, lo], [b, top], [a, top]]: st.add_vertex(Vector3(q[0].x, q[1], q[0].y))
	if n == 0: return
	var m := StandardMaterial3D.new(); m.cull_mode = BaseMaterial3D.CULL_DISABLED; var mi := MeshInstance3D.new(); mi.name = "Earth"; mi.set_meta("unlit", true); mi.mesh = st.commit(); mi.material_override = m; mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY; mi.layers = EARTH; add_child(mi)
const EARTH := 1 << 16      # only the sun is stopped by it; a flashlight on the cellar stair is not
var mirrors := []      # rooms whose reflections are still to be drawn
const MIRROR := 1 << 18
## A room's reflections are drawn when it is first looked into, and that is two very heavy frames. So a camera that sees nothing else goes round all the rooms behind the loading screen.
func settle(views: Array) -> void:
	if mirrors.is_empty(): return
	for i in 3: await get_tree().process_frame      # the halves of a split screen have no size until then
	var were := {}; for v: Viewport in views: were[v] = were.get(v, v.disable_3d)
	for v: Viewport in were: v.disable_3d = true
	var sv := SubViewport.new(); sv.size = Vector2i(64, 64); sv.world_3d = get_world_3d(); sv.render_target_update_mode = SubViewport.UPDATE_ALWAYS; sv.positional_shadow_atlas_size = 1024; add_child(sv)
	var c := Camera3D.new(); c.cull_mask = MIRROR; c.physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF; c.near = .05; c.far = .5; c.environment = Environment.new(); sv.add_child(c); c.current = true
	for i in mirrors.size():
		c.global_position = mirrors[i].global_position; c.force_update_transform()
		for k in 8: RenderingServer.force_draw(false)      # drawn but not shown: nothing waits for the screen
		if i % 8 == 7: await get_tree().process_frame      # the window still has to answer now and then
	mirrors.clear(); sv.queue_free()
	for v: Viewport in were: v.disable_3d = were[v]
func _probes() -> void:
	if Settings.tier().ssao < 1 or DisplayServer.get_name() == "headless": return
	for r in builder.rooms.values():
		if r.def.get("minor", false): continue
		var bb := Rect2(r.poly[0], Vector2.ZERO); for v in r.poly: bb = bb.expand(v)
		var p := ReflectionProbe.new(); p.update_mode = ReflectionProbe.UPDATE_ONCE; p.interior = true; p.box_projection = true; p.size = Vector3(bb.size.x, r.h, bb.size.y) + Vector3.ONE * 0.1; p.position = Vector3(bb.get_center().x, r.y + r.h * 0.5, bb.get_center().y); p.max_distance = 14.0; p.enable_shadows = true; p.blend_distance = 0.3; p.ambient_mode = ReflectionProbe.AMBIENT_DISABLED; p.layers |= MIRROR; p.mesh_lod_threshold = 4.0; add_child(p); mirrors.append(p)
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
	if room == "" and builder: for q in builder.shards: if absf(q.y - p.y) < .5 and Vector2(q.x - p.x, q.z - p.z).length() < .8: return "glass"
	if room == "": return "wood" if p.y > float(def.get("ground_y", 0.0)) + 0.35 else "leaves" if def.has("ground_y") else "stone"
	var r: Dictionary = builder.rooms[room]; if r.st.has("wall_solid") and r.def.level != "attic" or r.style_surface == "stone": return "stone"
	for q in builder.shards: if absf(q.y - p.y) < .5 and Vector2(q.x - p.x, q.z - p.z).length() < .8: return "glass"
	return "debris" if randf() < clampf(float(r.st.floor.get("rubble", 0.2)) * 1.1, 0, 0.85) else "wood"
## something moved through the air here
func stir(p: Vector3, v: Vector3, r := 0.5, k := 0.5) -> void: if air and air.w: air.stir(p, v, r, k)
func footfall(p: Player, k: float) -> void:
	for f in weak: f.step(p, k)
	if drips and drips.puddle(p.global_position): drips.hit(p.global_position, 1.0); Sfx.at("wade", p.global_position, -19.0, 1.6)
var drips: Drips
var vermin: Vermin
## a frame later, when the walls can be felt
func _live() -> void:
	if LightBake.exporting: return      # the tracer wants the house itself, not what lives in it
	drips = Drips.new().build(self); add_child(drips); await get_tree().physics_frame; Rot.build(self); Webs.dress(self, props.items); vermin = Vermin.new(); add_child(vermin); vermin.build(self)
func nearest_ladder(p: Vector3) -> LadderSpot:
	var b: LadderSpot = null; var bd := 2.5
	for l in ladders: var a := l.foot(); var q := Vector3(a.x, clampf(p.y, a.y, l.head().y), a.z); if p.distance_to(q) < bd and l.kind: bd = p.distance_to(q); b = l
	return b
# ---------------------------------------------------------------- flood water
func _water(d: Dictionary) -> void:
	water_top = float(d.top); water_y = water_top; water_to = water_top; var polys := []; for r in builder.rooms.values(): if r.y < water_top and r.y + r.h > water_top: polys.append(StageBuilder.inset(r.poly, -0.04))
	var fl := Flood.new(); add_child(fl); fl.build(self, d.rect, func(p: Vector2) -> bool: return polys.any(func(q): return Geometry2D.is_point_in_polygon(p, q))); water_node = fl; fl.position.y = water_y; RenderingServer.global_shader_parameter_set("flood_top", water_top); RenderingServer.global_shader_parameter_set("water_y", water_y); if sluice: set_water(1.0 - sluice.amount(), true)
func splash(p: Vector3, k: float) -> void: if water_node is Flood and water_node.visible: water_node.splash(p, k)
func set_water(f: float, instant := false) -> void:
	if water_node == null: return
	var lo := float(def.water.low); water_to = lerpf(lo, water_top, f); if instant: water_y = water_to
	for l in get_tree().get_nodes_in_group("loose"): if water_depth(l.global_position) > 0.02: l._wake(1)
func draining() -> bool: return water_node != null and water_y > water_to + 0.01
func water_depth(p: Vector3) -> float:
	if water_node == null or not water_node.visible: return 0.0
	var r: Array = def.water.rect; return maxf(water_y - p.y, 0.0) if p.x > r[0] and p.x < r[2] and p.z > r[1] and p.z < r[3] else 0.0
## Outdoors the sun is behind cloud; indoors its beams keep the strength the house was lit with. One sun serves every view, so anyone inside decides
func _veil(dt: float) -> void:
	if sun == null or LightBake.exporting or not def.has("ground_y"): return
	var q: Dictionary = def.get("light", {}); var full := float(q.get("sun", [0, 0, 5.0])[2]); var mine := players().filter(func(p) -> bool: return is_instance_valid(p) and p.local); if mine.is_empty(): return
	var to := full * float(q.get("veil", 0.42)) if mine.all(func(p) -> bool: return p.room == "") else full; sun.light_energy = to if veiled < 0.0 else lerpf(sun.light_energy, to, 1.0 - exp(-dt * 1.4)); veiled = 1.0
var veiled := -1.0
func _process(dt: float) -> void:
	_eyes(dt); _veil(dt)
	if water_node: water_y = move_toward(water_y, water_to, dt * 0.11); water_node.position.y = water_y; RenderingServer.global_shader_parameter_set("water_y", water_y); var gone := water_y <= float(def.water.low) + 0.005; water_node.visible = not gone
	if clue: clue_a = move_toward(clue_a, 1.0 if _clue_lit() else 0.0, dt * 1.2); (clue.material_override as StandardMaterial3D).albedo_color.a = clue_a * 0.95; clue.visible = clue_a > 0.01
## chalk on the cellar wall only reads when light rakes down through the hall register
func _clue_lit() -> bool:
	if clue and water_y > clue.global_position.y - 0.30: return false      # under the flood
	var h: Dictionary = {}; for q in def.get("holes", []): if q.get("id", "") == "register": h = q
	if h.is_empty(): return false
	var c := Vector3((h.rect[0] + h.rect[2]) * .5, float(builder.levels[h.level].y), (h.rect[1] + h.rect[3]) * .5); var ls: Array = get_tree().get_nodes_in_group("beam")
	for l: SpotLight3D in ls:
		if not l.is_visible_in_tree() or l.light_energy < 0.5: continue
		var v := c - l.global_position; if v.length() > 2.4 or v.y > -0.25: continue
		if (-l.global_basis.z).angle_to(v) < deg_to_rad(l.spot_angle) * 0.72: return true
	return false
