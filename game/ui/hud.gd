class_name Hud
extends Control
## Almost nothing on screen: a dot, a verb, subtitles, and the things you raise to your eye or hold in your hands.
const CREAM := Color(0.93, 0.90, 0.82)
var p: Player
var ses: Session
var dot_a := 0.0
var verb := ""
var sub := []                 # queued lines {t, left}
var fade := 0.0
var fade_to := 0.0
var flash_t := 0.0
var busy_shot := false
var review_t := 0.0
var review_tx: Texture2D
var review_cap := ""
var review_key := ""
var pinned := false
var wheel := ""               # "", pack, emote
var wheel_v := Vector2.ZERO
var wheel_items := []
var ex: Examine
var ex_n: Node3D
var ex_b := Basis()
var ex_t := 0.0
var ex_zoom := 0.0
var ex_turn := 0.0
var ex_out := false
var ex_home := Transform3D()
var ex_size := 0.2
var ex_text := false
var door: Door
var dig := [0, 0, 0, 0]
var dig_v := [0.0, 0.0, 0.0, 0.0]
var dig_i := 0
var nav_t := 0.0
var notes_dirty := false
var f: Font
var fh: Font
func setup(pl: Player, s: Session) -> void:
	p = pl; ses = s; mouse_filter = MOUSE_FILTER_IGNORE; f = ThemeDB.fallback_font; fh = Paper.font("hand"); clip_contents = true; Game.toast.connect(_toast)
func _toast(t: String, pid: int) -> void:
	if pid != p.pid or t == "": return
	if sub.any(func(q): return q.t == t): return
	if sub.size() > 2: sub.pop_front()
	sub.append({"t": t, "left": 2.2 + t.length() * 0.055, "age": 0.0})
func captures() -> bool: return ex != null or door != null or wheel != ""
func flash() -> void: flash_t = 1.0
func fade_through(c: Callable) -> void: fade_to = 1.0; await get_tree().create_timer(1.2).timeout; c.call(); await get_tree().create_timer(0.5).timeout; fade_to = 0.0
func review(im: Image, key: String, got: Array, fresh: Array) -> void:
	review_tx = ImageTexture.create_from_image(im) if im else null; review_key = key; pinned = false; review_t = 3.4 if fresh else 2.2; review_cap = ", ".join(got.map(func(q): return q.name))
	if fresh: Game.hint("poi", "That one's worth keeping. The field notes (%s) list what else is here." % p.inp.glyph("notes"), p.pid)
	if ses.anyone_has("map_board") and ses.id != "garage": Game.hint("pin", "While a photo is on the back of the camera, %s pins it to the plan." % p.inp.glyph("alt"), p.pid)
# ------------------------------------------------------------ every physics tick while the player has control
func wheels(inp: PInput, _dt: float) -> void:
	if review_t > 0.0 and inp.just("alt") and not pinned and ses.id != "garage": pinned = true; ses.pin_photo(p, review_key); _toast("Pinned to the plan.", p.pid)
	if p.busy == null:
		if inp.just("emote"): _open("emote", Rig.EMOTES.map(func(e): return {"id": e, "name": {"ThumbsUp": "Thumbs up", "Stop": "Hold up", "Beckon": "Come here", "Shush": "Quiet"}.get(e, e)}))
		elif inp.just("pack"): _open("pack", _pack_items())
	if inp.just("pause") or inp.just("notes"): ses.open("pause" if inp.just("pause") else "notes", p.pid)
func _pack_items() -> Array:
	var o := []; var l: Dictionary = p.info["load"].pack; o.append({"id": "camera", "name": "Camera" if p.has("mirrorless") else "Phone camera", "model": "mirrorless" if p.has("mirrorless") else "phone"})
	for g in l: if g not in ["mirrorless", "compass"]: var d: Dictionary = Game.GEAR[g]; o.append({"id": g, "name": d.name + ("  ×%d" % l[g] if l[g] > 1 else ""), "model": d.model})
	return o
func _open(k: String, items: Array) -> void: wheel = k; wheel_items = items; wheel_v = Vector2.ZERO; Sfx.ui("zip" if k == "pack" else "cloth", -18.0)
func _sel() -> int:
	if wheel_v.length() < 0.35 or wheel_items.is_empty(): return -1
	return int(round(wrapf(wheel_v.angle() + PI * 0.5, 0, TAU) / TAU * wheel_items.size())) % wheel_items.size()
func drive(inp: PInput, dt: float) -> void:
	if wheel:
		wheel_v = (wheel_v + inp.aim(dt)).limit_length(1.0); if inp.down(wheel): return
		var i := _sel(); var k := wheel; wheel = ""; if i < 0: return
		if k == "emote": p.set_hand("") if p.hand else null; p.emote(wheel_items[i].id)
		else: _use_item(wheel_items[i].id)
	elif door: _dial(inp, dt)
	elif ex: _inspecting(inp, dt)
func _use_item(g: String) -> void:
	match g:
		"flashlight": p.set_hand("flashlight") if p.hand != g else null
		"camera": p.set_hand("camera") if p.hand != g else null
		"map_board": p.set_hand("map") if p.hand != "map" else null
		"batteries":
			if p.battery.lamp > 0.9 and p.battery.torch > 0.9: _toast("Everything's still charged.", p.pid); return
			p.battery = {"lamp": 1.0, "torch": 1.0}; p.drop(g); World.event("sound", {"n": "torch_click", "p": p.eye_pos()}); _toast("Fresh batteries in everything.", p.pid)
		"water": p.fatigue = maxf(p.fatigue - 38.0, 0.0); p.stamina = minf(p.stamina + 40.0, 100.0); p.drop(g); _toast("Half a litre, gone. Better.", p.pid)
		"snack": p.fatigue = maxf(p.fatigue - 16.0, 0.0); p.drop(g); World.event("sound", {"n": "paper", "p": p.eye_pos(), "db": -8.0}); _toast("Wrapper goes back in the pack.", p.pid)
		"first_aid":
			if p.health > 90.0: _toast("Nothing needs it.", p.pid); return
			p.health = 100.0; p.drop(g); World.event("sound", {"n": "zip", "p": p.eye_pos()}); _toast("Wrapped and taped.", p.pid)
		"panel_light":
			if not p.is_on_floor() or p.mode != Player.M.WALK: return
			var at := p.global_position + p.look_flat() * 0.55; World.act("placed", "put", {"p": at, "y": p.yaw, "t": clampf(p.pitch, -1.2, 0.6)}, p.pid); p.drop(g); Game.hint("panel", "It points the way you were looking.", p.pid)
		"rope": _toast("Find somewhere to tie it off: the top of a drop, beside something solid.", p.pid)
		"scope_ladder": _toast("Look at the opening you want to reach, and set it up from there.", p.pid)
		"wedge": _toast("Lift something that won't stay up, then press %s to kick the wedge under." % p.inp.glyph("alt"), p.pid)
# ------------------------------------------------------------ handling objects
func inspect(e: Examine) -> void:
	ex = e; ex_n = e.node; ex_home = ex_n.global_transform; ex_t = 0.0; ex_out = false; ex_zoom = 0.0; ex_turn = 0.0; ex_text = false; var b := Kit.aabb(ex_n); ex_size = maxf(b.size.length() * ex_n.global_basis.get_scale().x, 0.06); p.set_hand("") if p.hand else null; p.mode = Player.M.INSPECT; p.stance = p.stance
	var flat: bool = e.def.has("text") or e.def.has("art"); ex_b = Basis.from_euler(Vector3(deg_to_rad(82.0 if flat else 18.0), 0.0 if flat else 0.5, 0)); Sfx.at("paper" if flat else "pickup", e.global_position, -6.0); if p.cam.attributes: p.cam.attributes.dof_blur_far_enabled = true; p.cam.attributes.dof_blur_far_distance = 0.9; p.cam.attributes.dof_blur_far_transition = 0.7; p.cam.attributes.dof_blur_amount = 0.06
	Game.hint("inspect", "Turn it over in your hands. %s puts it back where it was." % p.inp.glyph("interact"), p.pid)
func _inspecting(inp: PInput, dt: float) -> void:
	var l := inp.look(dt) * 1.7; ex_b = Basis(Vector3.UP, l.x) * Basis(Vector3.RIGHT, l.y) * ex_b; ex_turn += l.length()
	var mv := inp.move(); ex_zoom = clampf(ex_zoom - mv.y * dt * 1.3 + (0.12 if inp.just("zoom_in") else -0.12 if inp.just("zoom_out") else 0.0), 0.0, 1.0); if inp.just("alt") and ex.def.has("text"): ex_text = not ex_text
	if ex.def.has("gives") and not ex.st().get("found", false) and ex_turn > 1.6 and ex_t > 1.0: World.act(ex.id, "found", {}, p.pid); World.event("sound", {"n": "key_turn", "p": p.eye_pos(), "db": -10.0}); _toast(ex.def.get("found_say", "Something slides out into your palm."), p.pid)
	if (inp.just("interact") or inp.just("crouch") or inp.just("pause")) and ex_t > 0.4: ex_out = true
func _hold_object(dt: float) -> void:
	if not is_instance_valid(ex): ex = null; p.mode = Player.M.WALK; return
	ex_t += dt * (1.0 if not ex_out else 0.0); var d := clampf(ex_size * 1.25, 0.25, 0.75) * lerpf(1.0, 0.55, ex_zoom); var c := p.cam.global_transform; var bb := Kit.aabb(ex_n); var to := Transform3D(c.basis * ex_b * Basis.from_scale(ex_home.basis.get_scale()), Vector3.ZERO); to.origin = c.origin - c.basis.z * d - to.basis * bb.get_center() + c.basis.y * -0.015
	var k := 1.0 - exp(-11.0 * dt); if ex_out: to = ex_home
	var s := ex_home.basis.get_scale(); var q := ex_n.global_basis.get_rotation_quaternion().slerp(to.basis.get_rotation_quaternion(), k); ex_n.global_transform = Transform3D(Basis(q).scaled_local(s), ex_n.global_position.lerp(to.origin, k))
	if ex_out and ex_n.global_position.distance_to(ex_home.origin) < 0.015:
		ex_n.global_transform = ex_home; if p.cam.attributes: p.cam.attributes.dof_blur_far_enabled = false
		p.mode = Player.M.WALK; p.release(); ex = null; return
	if not ex_out: # both hands on the edges of whatever it is
		var ctr := ex_n.global_transform * bb.get_center(); var w := clampf(ex_size * 0.36, 0.05, 0.20); var flat: bool = ex.def.has("text") or ex.def.has("art")
		for i in 2: var sg := 1.0 if i == 1 else -1.0; p.grab(i, BodyMod.grip(ctr + c.basis.x * sg * (w + 0.075) - c.basis.y * (0.05 + w * 0.4) - c.basis.z * 0.035, -c.basis.z * 0.35 + c.basis.y * 0.6 - c.basis.x * sg * 0.75, (-c.basis.x * sg * 0.35 + c.basis.z) if flat else (-c.basis.x * sg - c.basis.z * 0.2)), 0.12)
# ------------------------------------------------------------ padlock
func dial(d: Door) -> void: door = d; dig_i = 0; p.mode = Player.M.INSPECT
func _dial(inp: PInput, dt: float) -> void:
	var m := inp.move(); nav_t -= dt; if m.length() < 0.4: nav_t = 0.0
	if nav_t <= 0.0 and m.length() > 0.5:
		nav_t = 0.2; if absf(m.x) > absf(m.y): dig_i = clampi(dig_i + int(signf(m.x)), 0, 3)
		else: _spin(-int(signf(m.y)))
	if inp.just("zoom_in"): _spin(1)
	if inp.just("zoom_out"): _spin(-1)
	if inp.just("interact"):
		if door.try_code("%d%d%d%d" % dig, p): door = null; p.mode = Player.M.WALK
		else: World.event("sound", {"n": "door_locked", "p": door.point(), "db": -14.0, "pitch": 1.7}); _toast("The shackle doesn't move.", p.pid)
	elif inp.just("crouch") or inp.just("pause"): door = null; p.mode = Player.M.WALK
func _spin(d: int) -> void: dig[dig_i] = wrapi(dig[dig_i] + d, 0, 10); World.event("sound", {"n": "dial_click", "p": p.eye_pos(), "db": -8.0})
# ------------------------------------------------------------ drawing
func _process(dt: float) -> void:
	if ex: _hold_object(dt)
	for q in sub: q.left -= dt; q.age += dt
	sub = sub.filter(func(q): return q.left > 0.0); fade = move_toward(fade, fade_to, dt * 0.9); flash_t = move_toward(flash_t, 0.0, dt * 5.0); review_t = maxf(review_t - dt, 0.0)
	for i in 4: dig_v[i] = lerpf(dig_v[i], dig_v[i] + wrapf(dig[i] - fposmod(dig_v[i], 10.0), -5.0, 5.0), 1.0 - exp(-16.0 * dt))
	var foc := p.focus if p.aim < 0.4 and not captures() and p.mode != Player.M.BUSY else null; dot_a = move_toward(dot_a, 1.0 if foc else (0.35 if Settings.v.dot and p.aim < 0.3 and not captures() else 0.0), dt * 5.0); queue_redraw()
func _shadow(t: String, at: Vector2, sz: int, col: Color, al := HORIZONTAL_ALIGNMENT_CENTER, w := -1.0) -> void: draw_string_outline(f, at, t, al, w, sz, 5, Color(0, 0, 0, col.a * 0.55)); draw_string(f, at, t, al, w, sz, col)
func _keycap(k: String, at: Vector2, a := 1.0) -> float:
	var w := f.get_string_size(k, HORIZONTAL_ALIGNMENT_LEFT, -1, 15).x + 14.0; draw_style_box(_cap(a), Rect2(at + Vector2(0, -17), Vector2(w, 23))); draw_string(f, at + Vector2(7, 0), k, HORIZONTAL_ALIGNMENT_LEFT, -1, 15, Color(CREAM, a)); return w
var _sb: StyleBoxFlat
func _cap(a: float) -> StyleBoxFlat: _sb = StyleBoxFlat.new(); _sb.bg_color = Color(0.05, 0.05, 0.045, 0.6 * a); _sb.border_color = Color(CREAM, 0.55 * a); _sb.set_border_width_all(1); _sb.set_corner_radius_all(4); return _sb
func _keys(list: Array, y: float) -> void:     # [[glyph, label], ...] centred
	var w := 0.0; for q in list: w += f.get_string_size(q[0], HORIZONTAL_ALIGNMENT_LEFT, -1, 15).x + 24.0 + f.get_string_size(q[1], HORIZONTAL_ALIGNMENT_LEFT, -1, 16).x + 26.0
	var x := (size.x - w + 26.0) * 0.5; for q in list: x += _keycap(q[0], Vector2(x, y)) + 10.0; _shadow(q[1], Vector2(x, y), 16, CREAM, HORIZONTAL_ALIGNMENT_LEFT); x += f.get_string_size(q[1], HORIZONTAL_ALIGNMENT_LEFT, -1, 16).x + 26.0
func _draw() -> void:
	var c := size * 0.5; var g := func(a: String) -> String: return p.inp.glyph(a)
	# hurt or exhausted: the edges close in a little
	var hurt := clampf((40.0 - p.health) / 40.0, 0, 1); if hurt > 0.01: _edges(Color(0.05, 0.0, 0.0, 0.55 * hurt))
	if p.aim > 0.85 and p.hand == "camera" and review_t <= 0.0: _finder(c)
	elif review_t > 0.0: _lcd(c)
	if dot_a > 0.01: draw_circle(c, 2.2 if p.focus == null else 3.2, Color(CREAM, dot_a * 0.85), true, -1, true)
	var fo := p.focus if p.aim < 0.4 and not captures() and p.mode != Player.M.BUSY else null
	if fo and Settings.v.verbs:
		var v := fo.verb(p); var a := fo.alt_verb(p); var y := c.y + 44.0; if v: _keys([[g.call("interact"), v]], y); y += 32.0
		if a: _keys([[g.call("alt"), a]], y)
		if p.hold_t > 0.0 and fo.hold_time(p) > 0.0: draw_arc(c, 13.0, -PI / 2, -PI / 2 + TAU * p.hold_t / fo.hold_time(p), 32, CREAM, 2.5, true)
	if fo and fo.has_method("alt") and fo.alt_verb(p) != "" and p.inp.just("alt"): fo.alt(p)
	if p.mode == Player.M.BUSY and p.busy: var av: String = p.busy.alt_verb(p); _keys([[g.call("alt"), av]] if av else [], size.y - 120.0)
	if wheel: _wheel(c)
	if door: _padlock(c)
	if ex and not ex_out: _keys([[g.call("interact"), "Put back"]] + ([[g.call("alt"), "Plain text"]] if ex.def.has("text") else []), size.y - 40.0)
	if ex and ex_text: _plain()
	if p.mode == Player.M.DOWN: _shadow("Hold on. Your partner can help you up." if Net.roster.size() > 1 else "...", Vector2(0, c.y), 22, CREAM, HORIZONTAL_ALIGNMENT_CENTER, size.x)
	var yy := size.y - 74.0
	for i in range(sub.size() - 1, -1, -1):
		var q: Dictionary = sub[i]; var al := clampf(minf(q.age * 5.0, q.left * 2.0), 0, 1); var ts := f.get_multiline_string_size(q.t, HORIZONTAL_ALIGNMENT_CENTER, minf(size.x - 60.0, 820.0), 21); yy -= ts.y; var w := minf(size.x - 60.0, 820.0); draw_multiline_string_outline(f, Vector2((size.x - w) * 0.5, yy + 20.0), q.t, HORIZONTAL_ALIGNMENT_CENTER, w, 21, -1, 6, Color(0, 0, 0, 0.6 * al)); draw_multiline_string(f, Vector2((size.x - w) * 0.5, yy + 20.0), q.t, HORIZONTAL_ALIGNMENT_CENTER, w, 21, -1, Color(CREAM, al)); yy -= 10.0
	if flash_t > 0.0: draw_rect(Rect2(Vector2.ZERO, size), Color(0, 0, 0, flash_t))
	if fade > 0.0: draw_rect(Rect2(Vector2.ZERO, size), Color(0.01, 0.01, 0.01, smoothstep(0, 1, fade)))
func _edges(col: Color) -> void:
	var w := size.x * 0.22; var h := size.y * 0.26; var z := Color(col, 0.0)
	draw_polygon(PackedVector2Array([Vector2.ZERO, Vector2(w, 0), Vector2(w, size.y), Vector2(0, size.y)]), PackedColorArray([col, z, z, col])); draw_polygon(PackedVector2Array([Vector2(size.x - w, 0), Vector2(size.x, 0), size, Vector2(size.x - w, size.y)]), PackedColorArray([z, col, col, z]))
	draw_polygon(PackedVector2Array([Vector2.ZERO, Vector2(size.x, 0), Vector2(size.x, h), Vector2(0, h)]), PackedColorArray([col, col, z, z])); draw_polygon(PackedVector2Array([Vector2(0, size.y - h), Vector2(size.x, size.y - h), size, Vector2(0, size.y)]), PackedColorArray([z, z, col, col]))
func _finder(c: Vector2) -> void:
	var H := size.y * 0.90; var W := minf(H * 1.5, size.x * 0.97); H = W / 1.5; var r := Rect2(c - Vector2(W, H) * 0.5, Vector2(W, H)); var k := Color(0.012, 0.012, 0.012)
	draw_rect(Rect2(0, 0, size.x, r.position.y), k); draw_rect(Rect2(0, r.end.y, size.x, size.y - r.end.y), k); draw_rect(Rect2(0, r.position.y, r.position.x, H), k); draw_rect(Rect2(r.end.x, r.position.y, size.x - r.end.x, H), k)
	var l := Color(1, 1, 1, 0.16); for i in [1, 2]: draw_line(Vector2(r.position.x + W * i / 3.0, r.position.y), Vector2(r.position.x + W * i / 3.0, r.end.y), l); draw_line(Vector2(r.position.x, r.position.y + H * i / 3.0), Vector2(r.end.x, r.position.y + H * i / 3.0), l)
	for sx in [-1, 1]: for sy in [-1, 1]: var q := c + Vector2(sx * 38, sy * 26); draw_line(q, q - Vector2(sx * 14, 0), Color(1, 1, 1, 0.7), 1.5); draw_line(q, q - Vector2(0, sy * 12), Color(1, 1, 1, 0.7), 1.5)
	var fl := int(24.0 * p.zoom); draw_string(f, r.position + Vector2(18, H - 18), "%d mm" % fl, HORIZONTAL_ALIGNMENT_LEFT, -1, 18, Color(1, 1, 1, 0.8)); draw_string(f, r.position + Vector2(W - 140, H - 18), "%s  ×%d" % ["RAW" if p.has("mirrorless") else "JPG", Game.p.photos.size()], HORIZONTAL_ALIGNMENT_RIGHT, 122, 18, Color(1, 1, 1, 0.8))
	var tl := rad_to_deg(asin(clampf(p.cam.global_basis.x.y, -1, 1))); draw_line(c + Vector2(-60, 0).rotated(deg_to_rad(tl)) + Vector2(0, H * 0.36), c + Vector2(60, 0).rotated(deg_to_rad(tl)) + Vector2(0, H * 0.36), Color(0.6, 1, 0.6, 0.6) if absf(tl) < 0.6 else Color(1, 1, 1, 0.4), 1.5)
	Game.hint("cam", "%s takes the picture. %s and %s zoom." % [p.inp.glyph("use"), p.inp.glyph("zoom_in") if not p.inp.pad_last else "L3", p.inp.glyph("zoom_out") if not p.inp.pad_last else "B"], p.pid)
func _lcd(c: Vector2) -> void:
	var w := minf(size.x * 0.42, 620.0); var h := w / 1.5; var o := Vector2(c.x - w * 0.5, size.y * 0.5 - h * 0.62); var a := clampf(review_t * 3.0, 0, 1); draw_rect(Rect2(o - Vector2(16, 16), Vector2(w + 32, h + 62)), Color(0.02, 0.02, 0.02, 0.92 * a)); if review_tx: draw_texture_rect(review_tx, Rect2(o, Vector2(w, h)), false, Color(1, 1, 1, a))
	var t := review_cap if review_cap else "Nothing in particular."; draw_string(f, o + Vector2(4, h + 28), t, HORIZONTAL_ALIGNMENT_LEFT, w - 150, 18, Color(CREAM, a)); if ses.id != "garage" and not pinned: draw_string(f, o + Vector2(w - 144, h + 28), "%s  pin to plan" % p.inp.glyph("alt"), HORIZONTAL_ALIGNMENT_RIGHT, 140, 16, Color(CREAM, 0.7 * a))
func _wheel(c: Vector2) -> void:
	draw_rect(Rect2(Vector2.ZERO, size), Color(0, 0, 0, 0.28)); var R := minf(size.y * 0.30, 235.0); var n := wheel_items.size(); var s := _sel(); draw_circle(c, R * 1.30, Color(0.03, 0.03, 0.028, 0.62), true, -1, true); draw_arc(c, R * 1.30, 0, TAU, 96, Color(CREAM, 0.22), 1.5, true)
	for i in n:
		var a := i / float(n) * TAU - PI / 2; var at := c + Vector2.from_angle(a) * R * 0.92; var on := i == s; if on: draw_arc(c, R * 1.27, a - PI / n * 0.92, a + PI / n * 0.92, 40, CREAM, 5.0, true)
		var it: Dictionary = wheel_items[i]; draw_multiline_string(f, at + Vector2(-62, 6 - (10 if f.get_string_size(it.name, HORIZONTAL_ALIGNMENT_LEFT, -1, 17).x > 124 else 0)), it.name, HORIZONTAL_ALIGNMENT_CENTER, 124, 19 if on else 17, -1, CREAM if on else Color(CREAM, 0.6))
	var kg := p.gear_kg(); if wheel == "pack": draw_string(f, c + Vector2(-90, 0), "%.1f kg" % kg, HORIZONTAL_ALIGNMENT_CENTER, 180, 28, CREAM); draw_string(f, c + Vector2(-90, 24), "on your back", HORIZONTAL_ALIGNMENT_CENTER, 180, 14, Color(CREAM, 0.6))
	draw_circle(c + wheel_v * R * 0.45, 4.0, Color(CREAM, 0.8), true, -1, true)
func _padlock(c: Vector2) -> void:
	draw_rect(Rect2(Vector2.ZERO, size), Color(0, 0, 0, 0.45)); var W := 380.0; var H := 170.0; var br := Color(0.52, 0.40, 0.19); draw_arc(c + Vector2(0, -H * 0.5), 92.0, PI, TAU, 40, Color(0.60, 0.60, 0.58), 24.0, true); draw_rect(Rect2(c.x - 104, c.y - H * 0.5 - 4, 24, 20), Color(0.60, 0.60, 0.58)); draw_rect(Rect2(c.x + 80, c.y - H * 0.5 - 4, 24, 20), Color(0.60, 0.60, 0.58))
	var sb := StyleBoxFlat.new(); sb.bg_color = br; sb.set_corner_radius_all(16); sb.border_color = Color(0.32, 0.24, 0.10); sb.set_border_width_all(4); sb.shadow_color = Color(0, 0, 0, 0.6); sb.shadow_size = 18; draw_style_box(sb, Rect2(c - Vector2(W, H) * 0.5, Vector2(W, H)))
	for i in 4:
		var x := c.x - 135.0 + i * 90.0; var r := Rect2(x - 33, c.y - 58, 66, 116); draw_rect(r, Color(0.12, 0.10, 0.07)); var b: float = dig_v[i]
		for k in range(-2, 3): var v := floorf(b) + k; var d := v - b; if absf(d) > 1.35: continue; var y := c.y - sin(d * 0.95) * 54.0; var sh := cos(d * 0.95); draw_set_transform(Vector2(x, y), 0, Vector2(1, maxf(sh, 0.05))); draw_string(f, Vector2(-33, 17), str(int(fposmod(v, 10.0))), HORIZONTAL_ALIGNMENT_CENTER, 66, 48, Color(0.95, 0.88, 0.68, sh * sh)); draw_set_transform(Vector2.ZERO)
		if i == dig_i: draw_rect(r.grow(3), CREAM, false, 2.5)
	_keys([[p.inp.glyph("interact"), "Try it"], [p.inp.glyph("crouch"), "Leave it"]], c.y + 150.0)
func _plain() -> void:
	var w := minf(size.x - 80.0, 720.0); var t: String = (String(ex.def.get("title", "")) + "\n\n" if ex.def.has("title") else "") + String(ex.def.text); var ts := f.get_multiline_string_size(t, HORIZONTAL_ALIGNMENT_LEFT, w, 20); var o := Vector2((size.x - w) * 0.5, maxf((size.y - ts.y) * 0.5, 30.0)); draw_rect(Rect2(o - Vector2(26, 24), ts + Vector2(52, 48)), Color(0.02, 0.02, 0.02, 0.88)); draw_multiline_string(f, o + Vector2(0, 18), t, HORIZONTAL_ALIGNMENT_LEFT, w, 20, -1, CREAM)
