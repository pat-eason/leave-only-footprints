class_name Session
extends Node
## One loaded place (prep room or stage) with its explorers, views, HUDs, map sheet, photos and saving.
signal ready_to_show
var shown := false
var id := ""
var saved := {}
var world: StageWorld
var players := {}
var huds := {}
var views := {}            # pid -> Viewport the player's camera lives in
var ui: CanvasLayer
var sheet: MapSheet
var peer_ready := false
var save_t := 25.0
var settle_t := 14.0
var sketch := {}           # pid -> {room, t}
var pencil := {}           # pid -> Vector2 in sheet space 0..1
var stroke := {}           # pid -> points being drawn
var garage: Garage
var done_said := false
var bots := {}             # tests: pid -> PInput
func setup(i: String, s: Dictionary) -> void: id = i; saved = s
func _ready() -> void:
	add_to_group("session"); World.begin(id, saved); ui = CanvasLayer.new(); ui.layer = 5; add_child(ui); world = StageWorld.new(); world.name = "World"; world.session = self; add_child(world); world.load_stage(id, {"no_gi": Game.test_mode and OS.get_environment("GI") == ""})
	sheet = MapSheet.new(); sheet.setup(self); add_child(sheet); get_tree().call_group("loose", "float_up")
	if id == "garage": garage = Garage.new(); garage.build(self)
	Sfx.music("garage" if id == "garage" else ""); _views(); _roster(); Net.roster_changed.connect(_roster); Net.partner_left.connect(_left); World.patched.connect(_patched); World.happened.connect(_event); Settings.changed.connect(_share); Input.joy_connection_changed.connect(func(_a, _b): _devices()); _share()
	if Net.online and not multiplayer.is_server(): World.ask_snapshot.rpc_id(1)
	if Net.online: _im_in.rpc()
	done_said = _complete(); for q in [1, 2]: Game.block(q, true)
	await world.settle(views.values())
	for q in [1, 2]: Game.block(q, false)
	shown = true; await get_tree().process_frame; ready_to_show.emit()
	if id != "garage": for q in huds.values(): q.show_tips([["view", "First person / over the shoulder"], ["raise", "Look closer"], ["pack", "Hold for your pack"], ["flashlight", "Flashlight"], ["map", "Map"], ["notes", "Field notes"]])
	if id != "garage" and World.state._map.rooms.is_empty(): Game.say(world.def.get("arrive", world.def.get("name", "")), 1); if players.has(2) and players[2].local: Game.say(world.def.get("arrive", ""), 2)
@rpc("any_peer", "call_remote", "reliable")
func _im_in() -> void:
	if not peer_ready: peer_ready = true; _im_in.rpc()
	for p in players.values(): if p.local: Net._info.rpc(p.pid, p.info)
func split() -> bool: return not Net.online and Net.roster.size() > 1
func _views() -> void:
	if not split(): views = {1: get_viewport(), 2: get_viewport()}; return
	get_viewport().disable_3d = true; var side: bool = Settings.v.split == "side"; var bg := CanvasLayer.new(); bg.layer = 1; add_child(bg); var box: BoxContainer = HBoxContainer.new() if side else VBoxContainer.new(); box.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT); box.add_theme_constant_override("separation", 4); bg.add_child(box)
	for i in [1, 2]: var c := SubViewportContainer.new(); c.stretch = true; c.size_flags_horizontal = 3; c.size_flags_vertical = 3; c.mouse_filter = Control.MOUSE_FILTER_IGNORE; box.add_child(c); var v := SubViewport.new(); v.world_3d = world.get_world_3d(); v.audio_listener_enable_3d = true; v.handle_input_locally = false; v.render_target_update_mode = SubViewport.UPDATE_ALWAYS; c.add_child(v); views[i] = v
func _exit_tree() -> void: get_viewport().disable_3d = false; store()
func _share() -> void:
	var seen := []
	for i in views: if views[i] not in seen: seen.append(views[i]); Settings.apply_viewport(views[i], 0.85 if split() else 1.0)
	for p in players.values(): if p.cam: p.cam.fov = Settings.vfov()
func cam_parent(pid: int) -> Node: return views[pid] if split() else self
func _devices() -> void:
	var pads := Input.get_connected_joypads(); for p in players.values(): if p.local and not bots.has(p.pid): p.inp.device = PInput.ALL if not split() else ((PInput.KBM if pads.size() < 2 else pads[0]) if p.pid == 1 else (pads[-1] if pads else 99))
func _roster() -> void:
	for pid in players.keys(): if not Net.roster.has(pid): players[pid].queue_free(); players.erase(pid); if huds.has(pid): huds[pid].queue_free(); huds.erase(pid)
	for pid in Net.roster:
		var inf: Dictionary = Net.roster[pid].duplicate(true); if inf.get("look", {}).is_empty(): continue
		if players.has(pid):
			var q: Player = players[pid]
			if q.info.look != inf.look or q.info["load"] != inf["load"]: q.dress(inf)
		else: _spawn(pid, inf)
	if garage: garage.refresh()
func _spawn(pid: int, inf: Dictionary) -> void:
	var p := Player.new(); p.setup(pid, self, Net.is_local(pid)); p.set_multiplayer_authority(Net.owner_of(pid) if Net.online else 1); players[pid] = p; add_child(p); var s: Array = world.def.spawn[(pid - 1) % world.def.spawn.size()]; var y: float = s[2] if s.size() > 2 else world.def.get("ground_y", 0.0); p.spawn_x = Transform3D(Basis(Vector3.UP, deg_to_rad(float(world.def.get("spawn_yaw", 0)))), Vector3(s[0], y + 0.05, s[1])); p.dress(inf); p.warp(p.spawn_x.origin, deg_to_rad(float(world.def.get("spawn_yaw", 0))))
	var b := Misc.Buddy.new(); p.add_child(b); b.build(world, p)
	if p.local: p.inp = bots.get(pid, PInput.new()); var h = Hud.new(); h.setup(p, self); huds[pid] = h; p.hud = h; ui.add_child(h); _devices(); _layout()
func _layout() -> void:
	for pid in huds:
		var h: Hud = huds[pid]; if not split(): h.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT); continue
		var a := 0.5 if pid == 2 else 0.0; var side: bool = Settings.v.split == "side"; h.anchor_left = a if side else 0.0; h.anchor_right = a + 0.5 if side else 1.0; h.anchor_top = 0.0 if side else a; h.anchor_bottom = 1.0 if side else a + 0.5; h.offset_left = 0; h.offset_right = 0; h.offset_top = 0; h.offset_bottom = 0
func _left() -> void: peer_ready = false; Game.say("Your partner's gone home.", Net.my_pid())
func anyone_has(g: String) -> bool: return players.values().any(func(p): return p.has(g))
func _event(ev: String, a: Dictionary) -> void:
	if ev == "revive" and players.has(a.pid) and players[a.pid].local: players[a.pid].revive(a.get("kit", false))
func _process(dt: float) -> void:
	var p: Player = null; for q in players.values(): if q.local and p == null: p = q
	if p == null: return
	var out := p.room == ""; var lv := p.level; var w := {"amb_outside": 1.0}      # its bus is set to what the openings let in
	for k in (["amb_garage"] if id == "garage" else ["amb_house", "amb_cellar", "amb_attic"]): w[k] = sqrt(world.sound.leak(k).y) * 0.95
	Sfx.beds(w)
	settle_t -= dt; if settle_t < 0.0 and id != "garage": settle_t = randf_range(18, 50); var o := p.global_position + Vector3(randf_range(-7, 7), randf_range(1, 5), randf_range(-7, 7)); if not out: Sfx.at("pigeons" if lv == "attic" and randf() < 0.5 else "house_settle", o, -7.0)
	save_t -= dt; if save_t < 0.0: save_t = 25.0; store()
	for q in players.values():
		if q.rig.held and q.rig.held_id == "map_board" and not q.rig.held.has_node("sheet"): sheet.attach(q.rig.held)
		var b: Player = q; if b.local and b.has("compass") and b.rig.held and b.rig.held_id == "map_board": sheet.needle(b)
func store() -> void: if id != "garage" and World.stage_id == id: Game.store_stage(id, World.state, _complete())
# ---------------------------------------------------------------- the plan
func core_rooms() -> Array: return world.def.rooms.filter(func(r): return r.get("core", false)).map(func(r): return r.id)
func _complete() -> bool: var c := core_rooms(); return not c.is_empty() and c.all(func(r): return World.state._map.rooms.has(r))
func map_to(p: Player) -> void:
	if p.level: sheet.page(p.level)
	pencil[p.pid] = Vector2(0.5, 0.5); Game.hint("map", "Hold %s to sketch the room you're standing in. Hold %s to look closer and write on it." % [p.inp.glyph("use"), p.inp.glyph("raise")], p.pid)
func sketching(p: Player) -> bool: return p.hand == "map" and (sketch.has(p.pid) or p.aim > 0.6 and Time.get_ticks_msec() - int(drew.get(p.pid, -9999)) < 1100) or (not p.local and p.hand == "map" and p.aim > 0.6)
func pencil_point(p: Player) -> Vector3:
	var uv: Vector2 = pencil.get(p.pid, Vector2(0.5, 0.5)); if sketch.has(p.pid): var c := sheet.room_uv(sketch[p.pid].room); var t := Time.get_ticks_msec() * 0.009; uv = c + Vector2(cos(t), sin(t * 1.3)) * 0.05
	return sheet.local_point(uv)
var drew := {}      # pid -> last time they moved the pencil; the hand stays out of the way otherwise
func pencil_move(p: Player, d: Vector2) -> void:
	if d.length() > 0.0004: drew[p.pid] = Time.get_ticks_msec()
	pencil[p.pid] = (pencil.get(p.pid, Vector2(0.5, 0.5)) + d * Vector2(0.42, 0.32)).clamp(Vector2(0.03, 0.03), Vector2(0.97, 0.97)); sheet.cursor = pencil[p.pid]; sheet.dirty()
func map_hold(p: Player, dt: float) -> void:
	if p.level and p.level != sheet.level and p.aim < 0.3: sheet.page(p.level)
	if p.aim > 0.6:
		sheet.cursor_on = true; if p.inp.just("zoom_in") or p.inp.just("emote"): sheet.turn(1)
		if p.inp.just("zoom_out") or p.inp.just("pack"): sheet.turn(-1)
		if p.inp.down("use"):
			drew[p.pid] = Time.get_ticks_msec()
			var a: Array = stroke.get(p.pid, []); var u: Vector2 = pencil.get(p.pid, Vector2(0.5, 0.5)); if a.is_empty() or Vector2(a[-1][0], a[-1][1]).distance_to(u) > 0.004: a.append([snappedf(u.x, 0.001), snappedf(u.y, 0.001)]); stroke[p.pid] = a; sheet.live = a; sheet.dirty()
		elif stroke.has(p.pid): if stroke[p.pid].size() > 1: World.act("_map", "set", {"strokes": {"%d_%d" % [p.pid, Time.get_ticks_msec()]: {"l": sheet.level, "p": stroke[p.pid]}}}, p.pid)
		if not p.inp.down("use"): stroke.erase(p.pid); sheet.live = []
		if p.inp.just("alt"): sheet.erase_last(p.pid)
		return
	sheet.cursor_on = false; var r := p.room; var known: bool = r == "" or World.state._map.rooms.has(r) or world.room_def(r).get("minor", false)
	var blind: bool = not known and p.lit() < 0.22
	if p.inp.just("use") and blind: Game.say("Too dark to draw. I need a light.", p.pid)
	if p.inp.down("use") and not known and not blind and p.speed_now < 0.6:
		if not sketch.has(p.pid) or sketch[p.pid].room != r: sketch[p.pid] = {"room": r, "t": 0.0}; World.event("sound", {"n": "pencil", "p": p.eye_pos(), "db": -4.0})
		sketch[p.pid].t += dt; sheet.ghost = {"room": r, "t": sketch[p.pid].t / 2.6}; sheet.dirty()
		if sketch[p.pid].t > 2.6: sketch.erase(p.pid); sheet.ghost = {}; World.act("_map", "set", {"rooms": {r: true}}, p.pid)
	else:
		if p.inp.just("use") and known: Game.say("Outside the walls. Nothing to draw yet." if r == "" else "Already on the plan.", p.pid)
		if sketch.has(p.pid): sketch.erase(p.pid); sheet.ghost = {}; sheet.dirty()
func _patched(tid: String, patch: Dictionary) -> void:
	if tid == "_map":
		sheet.dirty()
		if _complete() and not done_said:
			done_said = true; store(); for q in players.values(): if q.local: Game.say("That's every room. The plan is finished, and there's another place on the corkboard. Time to walk back to the van.", q.pid)
	if tid == "_pois" or tid == "_notes": for h in huds.values(): h.notes_dirty = true
# ---------------------------------------------------------------- photographs
func shoot(p: Player) -> void:
	var h: Hud = p.hud; if h.review_t > 0.0 or h.busy_shot: h.review_t = 0.0; return
	h.busy_shot = true; World.event("sound", {"n": "shutter" if p.has("mirrorless") else "shutter_film", "p": p.eye_pos(), "db": -2.0}); var got := frame_pois(p); var key := "%s_%d_%d" % [id, p.pid, int(Time.get_unix_time_from_system() * 10.0)]; var im: Image = null
	if DisplayServer.get_name() != "headless":
		ui.visible = false; await RenderingServer.frame_post_draw; im = (views[p.pid] as Viewport).get_texture().get_image(); ui.visible = true
	h.flash()
	if im:
		im.convert(Image.FORMAT_RGB8); var iw := im.get_width(); var ih := im.get_height(); var cw := mini(iw, int(ih * 1.5)); var ch := mini(ih, int(cw / 1.5)); im = im.get_region(Rect2i((iw - cw) / 2, (ih - ch) / 2, cw, ch)); im.resize(1200, 800, Image.INTERPOLATE_LANCZOS); DirAccess.make_dir_recursive_absolute("user://photos"); im.save_jpg("user://photos/%s.jpg" % key, 0.9)
		if Net.online: var th: Image = im.duplicate(); th.resize(480, 320, Image.INTERPOLATE_LANCZOS); _thumb.rpc(key, th.save_jpg_to_buffer(0.75))
	var fresh := got.filter(func(q): return not World.state._pois.has(q.id)); for q in fresh: World.act("_pois", "set", {q.id: key}, p.pid)
	Game.p.photos.append({"f": key, "s": id, "r": p.room, "l": p.level, "x": snappedf(p.global_position.x, 0.01), "z": snappedf(p.global_position.z, 0.01), "a": snappedf(p.yaw, 0.01), "poi": got.map(func(q): return q.name)}); Game.save_profile(); h.review(im, key, got, fresh); h.busy_shot = false
@rpc("any_peer", "call_remote", "reliable")
func _thumb(key: String, b: PackedByteArray) -> void:
	if b.size() > 400000 or not key.is_valid_filename(): return
	var im := Image.new(); if im.load_jpg_from_buffer(b) == OK: DirAccess.make_dir_recursive_absolute("user://photos"); im.save_jpg("user://photos/%s.jpg" % key, 0.9)
## what a photo is of: in frame, close enough for the focal length, and actually visible
func frame_pois(p: Player) -> Array:
	var dim := false; var out := []; var o = p.eye_pos(); var fwd = p.look_dir(); var up := Vector3.UP; var rt = fwd.cross(up).normalized(); up = rt.cross(fwd); var th = tan(deg_to_rad(Settings.vfov()) * 0.5) / (p.zoom * 1.25); var sp = world.get_world_3d().direct_space_state
	for q in world.props.pois:
		var v: Vector3 = q.p - o; var d := v.dot(fwd); if d < 0.15 or v.length() > q.r * (0.6 + 0.4 * p.zoom): continue
		if absf(v.dot(rt)) / d > th * 1.35 or absf(v.dot(up)) / d > th * 0.92: continue
		var h = sp.intersect_ray(PhysicsRayQueryParameters3D.create(o, q.p, 1)); if h and h.position.distance_to(q.p) > 0.7: continue
		if p.lit(q.p, world.locate(q.p)[1]) < 0.12: dim = true; continue
		out.append(q)
	if dim and out.is_empty(): Game.say("Too dark. That's a photo of nothing.", p.pid)
	return out
func pin_photo(p: Player, key: String) -> void: World.act("_map", "set", {"pins": {key: {"l": p.level if p.level else "first", "x": snappedf(p.global_position.x, 0.01), "z": snappedf(p.global_position.z, 0.01), "a": snappedf(p.yaw, 0.01)}}}, p.pid); World.event("sound", {"n": "paper", "p": p.eye_pos(), "db": -6.0})
# ---------------------------------------------------------------- panels
func station(kind: String, p: Player) -> void:
	if kind == "radio": Sfx.radio = not Sfx.radio; Sfx.ui("dial_click", -8.0); return
	if kind == "home":
		var far := players.values().filter(func(q): return q.pid != p.pid and q.global_position.distance_to(p.global_position) > 7.0)
		if not far.is_empty(): Game.say("Not without %s. They're still in there." % far[0].info.get("name", "your partner"), p.pid); return
	open(kind, p.pid)
## everyone's at the van: whoever turned the key asks, the host drives
func go_home() -> void:
	if Net.online and not multiplayer.is_server(): _home.rpc_id(1)
	else: _home()
@rpc("any_peer", "call_remote", "reliable")
func _home() -> void: Sfx.ui("van_start", -4.0); store(); Game.prep()
func open(kind: String, pid: int) -> void:
	if ui.has_node("Board"): return
	var b = Board.new(); b.name = "Board"; b.setup(kind, pid, self); ui.add_child(b)
