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
var ex_hand := Quaternion.IDENTITY
var ex_help := 0.0
var ex_turn_v := 0.0      # how fast it is being turned, radians a second
var ex_t := 0.0
var ex_fit := 1.0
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
var fx: ColorRect
var tired := 0.0
var hurt := 0.0
var near := []                # faint marks on other things in reach
var near_t := 0.0
var tips := []                # controls shown when you first arrive: [[action, label], ...]
var tips_t := 0.0
var lift_t := 0.0
func show_tips(l: Array, t := 14.0) -> void: tips = l; tips_t = t
func _status_fx(dt: float) -> void:
	if fx == null:
		fx = ColorRect.new(); fx.set_anchors_and_offsets_preset(PRESET_FULL_RECT); fx.mouse_filter = MOUSE_FILTER_IGNORE; fx.show_behind_parent = true
		var m := ShaderMaterial.new(); m.shader = load("res://shaders/status.gdshader"); fx.material = m; add_child(fx)
	var tk := p.tired_k(); tired = move_toward(tired, tk, dt * (0.55 if tk > tired else 0.28)); hurt = move_toward(hurt, p.hurt_k(), dt * 0.8); fx.visible = tired > 0.004 or hurt > 0.004
	var b := exp(-p.beat_t * 5.0) + 0.6 * exp(-absf(p.beat_t - 0.28) * 14.0)
	fx.material.set_shader_parameter("tired", smoothstep(0.0, 1.0, tired)); fx.material.set_shader_parameter("hurt", hurt); fx.material.set_shader_parameter("beat", clampf(b, 0.0, 1.0))
func captures() -> bool: return ex != null or door != null or wheel != ""
func flash() -> void: flash_t = 1.0
func fade_through(c: Callable) -> void: fade_to = 1.0; await get_tree().create_timer(1.2).timeout; c.call(); await get_tree().create_timer(0.5).timeout; fade_to = 0.0
func review(im: Image, key: String, got: Array, fresh: Array) -> void:
	review_tx = ImageTexture.create_from_image(im) if im else null; review_key = key; pinned = false; review_t = 3.4 if fresh else 2.2; review_cap = ", ".join(got.map(func(q): return q.name))
	if fresh: Game.hint("poi", "That one's worth keeping. The field notes (%s) list what else is here." % p.inp.glyph("notes"), p.pid)
	if ses.anyone_has("map_board") and ses.id != "garage": Game.hint("pin", "While a photo is on the back of the camera, %s pins it to the plan." % p.inp.glyph("alt"), p.pid)
# ------------------------------------------------------------ every physics tick while the player has control
func wheels(inp: PInput, _dt: float) -> void:
	if p.aim > 0.5 and p.hand in ["camera", "map"]:      # the shoulder buttons zoom and turn pages while something is raised
		if inp.just("pause") or inp.just("notes"): ses.open("pause" if inp.just("pause") else "notes", p.pid)
		if review_t > 0.0 and inp.just("alt") and not pinned and ses.id != "garage": pinned = true; ses.pin_photo(p, review_key); _toast("Pinned to the plan.", p.pid)
		return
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
	p.set_focus(null); lift_t = 0.0; ex = e; ex_n = e.node; ex_home = ex_n.global_transform; ex_t = 0.0; ex_out = false; ex_hand = Quaternion.IDENTITY; ex_help = 0.0; ex_zoom = 0.0; ex_turn = 0.0; ex_text = false; var b := Kit.aabb(ex_n); ex_size = maxf(b.size.length() * ex_n.global_basis.get_scale().x, 0.06); p.set_hand("") if p.hand else null; p.mode = Player.M.INSPECT; p.stance = p.stance
	var flat: bool = e.def.has("text") or e.def.has("art"); ex_b = Basis.from_euler(Vector3(deg_to_rad(82.0 if flat else 18.0), 0.0 if flat else 0.5, 0)); Sfx.at("paper" if flat else "pickup", e.global_position, -6.0); if p.cam.attributes: p.cam.attributes.dof_blur_far_enabled = true; p.cam.attributes.dof_blur_far_distance = 0.9; p.cam.attributes.dof_blur_far_transition = 0.7; p.cam.attributes.dof_blur_amount = 0.06
	Game.hint("inspect", "Turn it over in your hands. %s puts it back where it was." % p.inp.glyph("interact"), p.pid)
func _inspecting(inp: PInput, dt: float) -> void:
	var l := inp.look(dt) * 1.7; ex_b = Basis(Vector3.UP, l.x) * Basis(Vector3.RIGHT, l.y) * ex_b; ex_turn += l.length(); ex_turn_v = lerpf(ex_turn_v, l.length() / maxf(dt, 0.001), 0.2)
	var mv := inp.move(); ex_zoom = clampf(ex_zoom - mv.y * dt * 1.3 + (0.12 if inp.just("zoom_in") else -0.12 if inp.just("zoom_out") else 0.0), 0.0, 1.0); if inp.just("alt") and ex.def.has("text"): ex_text = not ex_text
	if ex.def.has("gives") and not ex.st().get("found", false) and ex_turn > 1.6 and ex_t > 1.0: World.act(ex.id, "found", {}, p.pid); World.event("sound", {"n": "key_turn", "p": p.eye_pos(), "db": -10.0}); _toast(ex.def.get("found_say", "Something slides out into your palm."), p.pid)
	if (inp.just("interact") or inp.just("crouch") or inp.just("pause")) and ex_t > 0.4: ex_out = true
func _hold_object(dt: float) -> void:
	if not is_instance_valid(ex): ex = null; p.mode = Player.M.WALK; return
	lift_t += dt
	if lift_t < 0.32:      # the hand gets there first
		var g := ex_home * Kit.aabb(ex_n).get_center(); p.grab(1, BodyMod.grip(g + Vector3.UP * 0.03, (g - p.eye_pos()).normalized(), Vector3.DOWN), 0.15); return
	ex_t += dt * (1.0 if not ex_out else 0.0); var far := clampf(ex_size * 1.25, 0.25, 0.75) * lerpf(1.0, 0.55, ex_zoom); var d := minf(far, 0.40 if p.third else 0.29); ex_fit = far / d;      # never past arm's length; the lens makes up the difference
	var c := p.cam.global_transform
	if p.third: c.origin = p.hold_point(p.rig.global_position) + c.basis.z * d
	var bb := Kit.aabb(ex_n); var to := Transform3D(c.basis * ex_b * Basis.from_scale(ex_home.basis.get_scale()), Vector3.ZERO); to.origin = c.origin - c.basis.z * d - to.basis * bb.get_center() + c.basis.y * -0.015
	var k := 1.0 - exp(-(6.5 if ex_t < 0.8 or ex_out else 14.0) * dt); if ex_out: to = ex_home
	var s := ex_home.basis.get_scale(); var q := ex_n.global_basis.get_rotation_quaternion().slerp(to.basis.get_rotation_quaternion(), k); ex_n.global_transform = Transform3D(Basis(q).scaled_local(s), ex_n.global_position.lerp(to.origin, k))
	if ex_out and ex_n.global_position.distance_to(ex_home.origin) < 0.015:
		ex_n.global_transform = ex_home; if p.cam.attributes: p.cam.attributes.dof_blur_far_enabled = false
		p.mode = Player.M.WALK; p.release(); ex = null; return
	if not ex_out: _in_hand(dt, c, bb)
## The object sits in the right hand and turns because the wrist turns. A wrist only goes so far; past that the fingers roll it round
## while the left hand comes up to help, then takes hold again.
const WRIST := 1.15      # small things; a big one is steered with both hands and barely bends the wrist
func _in_hand(dt: float, c: Transform3D, bb: AABB) -> void:
	var ctr := ex_n.global_transform * bb.get_center(); var flat: bool = ex.def.has("text") or ex.def.has("art"); var n0 := Basis.from_euler(Vector3(deg_to_rad(82.0 if flat else 18.0), 0.0 if flat else 0.5, 0))
	var now := (c.basis.orthonormalized().inverse() * ex_n.global_basis.orthonormalized()) * n0.inverse(); var q := now.get_rotation_quaternion(); if q.w < 0.0: q = -q
	var bulk := clampf((ex_size - 0.16) / 0.16, 0.0, 1.0); var lim := WRIST * lerpf(1.0, 0.36, bulk); var an := q.get_angle(); var part := Quaternion.IDENTITY if an < 0.01 else Quaternion(q.get_axis().normalized(), minf(an, lim)); ex_hand = ex_hand.slerp(part, 1.0 - exp(-(16.0 if an < lim else 7.0) * dt)); var H := c.basis.orthonormalized() * Basis(ex_hand)
	if part != Quaternion.IDENTITY: part = part.normalized()
	var over := clampf((an - lim) * 2.0, 0.0, 1.0); ex_help = move_toward(ex_help, 1.0 if over > 0.0 and ex_turn_v > 0.25 or bulk > 0.5 and not flat or flat and an < 0.45 else 0.0, dt * 3.0)
	# half the object's size along the hand's own axes, so the fingers close on its surface and not inside it
	var L := H.inverse() * ex_n.global_basis; var h := Vector3.ZERO
	for a in 3: for k in 3: h[a] += absf(L[k][a]) * bb.size[k] * 0.5
	if flat:      # pinched at the lower edge: thumb in front, fingers behind
		var hx := minf(h.x, 0.24); var hy := minf(h.y, 0.16)
		for i in 2:
			if i == 0 and ex_help < 0.5: p.grab_t[0] = 0.0; continue
			var sg := 1.0 if i == 1 else -1.0; p.grab(i, BodyMod.grip(ctr + H * Vector3(sg * (hx + 0.006), -hy * 0.62, -0.055), H * Vector3(-sg * 0.42, 0.80, -0.30), H * Vector3(0, 0, 1)), 0.12); p.grip_curl[i] = 0.42
		return
	var r := Vector3(minf(h.x, 0.17), minf(h.y, 0.17), minf(h.z, 0.17)); var small := 1.0 - clampf((r.x + r.y) / 0.20, 0.0, 1.0)
	# palm up under small things, round the side of bigger ones
	var from := Vector3(lerpf(r.x + 0.028, r.x * 0.5 + 0.055, small), -lerpf(r.y * 0.72 + 0.02, r.y + 0.055, small), lerpf(r.z * 0.25, 0.045, small)); var fing := Vector3(-0.50, 0.10, -0.86).lerp(Vector3(-0.72, 0.30, -0.55), small); var palm := Vector3(-0.80, 0.58, 0.05).lerp(Vector3(-0.35, 0.90, -0.05), small)
	p.grab(1, BodyMod.grip(ctr + H * from, H * fing, H * palm), 0.12); p.grip_curl[1] = lerpf(0.42, 1.05, small) - 0.35 * clampf(ex_turn_v, 0.0, 1.0) * over
	if ex_help > 0.4:
		if bulk > 0.5: p.grab(0, BodyMod.grip(ctr + H * (from * Vector3(-1, 1, 1)), H * (fing * Vector3(-1, 1, 1)), H * (palm * Vector3(-1, 1, 1))), 0.12); p.grip_curl[0] = 0.42
		else: p.grab(0, BodyMod.grip(ctr + c.basis * Vector3(-r.x - 0.055, -0.045, 0.03), c.basis * Vector3(0.6, 0.5, -0.5), c.basis * Vector3(0.9, 0.1, -0.1)), 0.12); p.grip_curl[0] = 0.5
	else: p.grab_t[0] = 0.0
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
	modulate.a = 0.0 if Game.blocked(p.pid) else 1.0; _status_fx(dt); _near(dt); tips_t = maxf(tips_t - dt, 0.0)
	if ex: _hold_object(dt)
	for q in sub: q.left -= dt; q.age += dt
	sub = sub.filter(func(q): return q.left > 0.0); fade = move_toward(fade, fade_to, dt * 0.9); flash_t = move_toward(flash_t, 0.0, dt * 5.0); review_t = maxf(review_t - dt, 0.0)
	for i in 4: dig_v[i] = lerpf(dig_v[i], dig_v[i] + wrapf(dig[i] - fposmod(dig_v[i], 10.0), -5.0, 5.0), 1.0 - exp(-16.0 * dt))
	var foc := p.focus if not captures() and p.mode != Player.M.BUSY else null; dot_a = move_toward(dot_a, 0.0 if foc else (0.35 if Settings.v.dot and p.aim < 0.3 and not captures() else 0.0), dt * 5.0); queue_redraw()
func _shadow(t: String, at: Vector2, sz: int, col: Color, al := HORIZONTAL_ALIGNMENT_CENTER, w := -1.0) -> void: draw_string_outline(f, at, t, al, w, sz, 5, Color(0, 0, 0, col.a * 0.55)); draw_string(f, at, t, al, w, sz, col)
func _keys(list: Array, y: float) -> void:     # [[action, label], ...] centred
	var pad := p.inp.pad_last; var w := -30.0
	for q in list: w += Glyph.width(q[0], pad, 30.0) + 10.0 + f.get_string_size(q[1], HORIZONTAL_ALIGNMENT_LEFT, -1, 18).x + 30.0
	var x := (size.x - w) * 0.5
	for q in list: x += Glyph.draw(self, q[0], pad, Vector2(x, y), 30.0) + 10.0; _shadow(q[1], Vector2(x, y + 6.0), 18, CREAM, HORIZONTAL_ALIGNMENT_LEFT); x += f.get_string_size(q[1], HORIZONTAL_ALIGNMENT_LEFT, -1, 18).x + 30.0
func _draw() -> void:
	var c := size * 0.5
	_tips()
	if p.aim > 0.85 and p.hand == "camera" and review_t <= 0.0: _finder(c)
	elif review_t > 0.0: _lcd(c)
	if dot_a > 0.01: draw_circle(c, 2.2 if p.focus == null else 3.2, Color(CREAM, dot_a * 0.85), true, -1, true)
	if not captures() and p.mode == Player.M.WALK and Settings.v.verbs: _marks()
	var fo := p.focus if not captures() and p.mode != Player.M.BUSY else null
	if fo and Settings.v.verbs:
		_prompt(fo, fo.verb(p), fo.alt_verb(p), fo.holds(p), p.hold_t / fo.hold_time(p) if fo.hold_time(p) > 0.0 else 0.0)
	if fo and fo.has_method("alt") and fo.alt_verb(p) != "" and p.inp.just("alt"): fo.alt(p)
	if p.mode == Player.M.BUSY and p.busy: _prompt(p.busy, p.busy.busy_text(p), p.busy.alt_verb(p), true, p.busy.progress(), true)
	if wheel: _wheel(c)
	if door: _padlock(c)
	if ex and not ex_out: _keys([["interact", "Put it back"]] + ([["alt", "Plain text"]] if ex.def.has("text") else []), size.y - 40.0)
	if ex and ex_text: _plain()
	if p.mode == Player.M.DOWN: _shadow("Hold on. Your partner can help you up." if Net.roster.size() > 1 else "...", Vector2(0, c.y), 22, CREAM, HORIZONTAL_ALIGNMENT_CENTER, size.x)
	var yy := size.y - 74.0
	for i in range(sub.size() - 1, -1, -1):
		var q: Dictionary = sub[i]; var al := clampf(minf(q.age * 5.0, q.left * 2.0), 0, 1); var ts := f.get_multiline_string_size(q.t, HORIZONTAL_ALIGNMENT_CENTER, minf(size.x - 60.0, 820.0), 21); yy -= ts.y; var w := minf(size.x - 60.0, 820.0); draw_multiline_string_outline(f, Vector2((size.x - w) * 0.5, yy + 20.0), q.t, HORIZONTAL_ALIGNMENT_CENTER, w, 21, -1, 6, Color(0, 0, 0, 0.6 * al)); draw_multiline_string(f, Vector2((size.x - w) * 0.5, yy + 20.0), q.t, HORIZONTAL_ALIGNMENT_CENTER, w, 21, -1, Color(CREAM, al)); yy -= 10.0
	if flash_t > 0.0: draw_rect(Rect2(Vector2.ZERO, size), Color(0, 0, 0, flash_t))
	if fade > 0.0: draw_rect(Rect2(Vector2.ZERO, size), Color(0.01, 0.01, 0.01, smoothstep(0, 1, fade)))
## where a point in the world lands on this player's part of the screen
func _at(v: Vector3) -> Vector2: return p.cam.unproject_position(v) * (size / p.cam.get_viewport().get_visible_rect().size)
## the button sits beside the thing itself
func _prompt(t: Interactable, v: String, alt: String, hold: bool, k := 0.0, busy := false) -> void:
	var q := t.point(); if p.cam.is_position_behind(q): return
	var at := _at(q); var pad := p.inp.pad_last; var h := 34.0; var x := clampf(at.x + 26.0, 24.0, size.x - 330.0); var y := clampf(at.y, 70.0, size.y - 130.0)
	draw_circle(at, 3.0, Color(CREAM, 0.95), true, -1, true)
	if at.distance_to(Vector2(x, y)) > 34.0: draw_line(at, Vector2(x - 6.0, y), Color(CREAM, 0.35), 1.5, true)
	if v:
		var w := Glyph.draw(self, "interact", pad, Vector2(x, y), h)
		if hold:
			var c := Vector2(x + w * 0.5, y); var R := maxf(w, h) * 0.5 + 6.0; var gold := Color(1.0, 0.82, 0.45); draw_arc(c, R, 0, TAU, 48, Color(CREAM, 0.22), 4.0, true)
			if k > 0.0: draw_arc(c, R, -PI / 2, -PI / 2 + TAU * clampf(k, 0.0, 1.0), 48, gold, 4.0, true)
			elif k < 0.0 and busy: draw_arc(c, R, Time.get_ticks_msec() * 0.004, Time.get_ticks_msec() * 0.004 + 1.4, 20, gold, 4.0, true)
			w += 6.0
		_shadow(v if not hold or busy else "Hold: " + v[0].to_lower() + v.substr(1), Vector2(x + w + 10.0, y + 7.0), 19, CREAM, HORIZONTAL_ALIGNMENT_LEFT); y += h + 10.0
	if alt: var w := Glyph.draw(self, "alt", pad, Vector2(x, y), h * 0.85); _shadow(alt, Vector2(x + w + 10.0, y + 6.0), 17, CREAM, HORIZONTAL_ALIGNMENT_LEFT)
## other things in reach get a faint mark, so nothing usable is mistaken for scenery
func _near(dt: float) -> void:
	near_t -= dt; if near_t > 0.0: return
	near_t = 0.25; near = []; if captures() or p.mode != Player.M.WALK or not Settings.v.verbs: return
	var sp := p.get_world_3d().direct_space_state; var e := p.eye_pos(); var far := 5.0 if ses.id == "garage" else 1.5
	for t: Interactable in Interactable.all:
		if t == p.focus or not t.is_visible_in_tree() or t.point().distance_to(e) > t.reach + far or p.cam.is_position_behind(t.point()): continue
		if t.verb(p) != "" and t.seen_from(sp, e): near.append(t)
func _marks() -> void:
	for q in ses.world.def.get("prep", {}).get("labels", []) if Settings.v.verbs and not captures() else []:      # strips of tape that say what each corner is for
		var at3 := Vector3(q[1], q[2], q[3]); if p.cam.is_position_behind(at3): continue
		var L := at3.distance_to(p.eye_pos()); var a := smoothstep(1.7, 2.6, L) * 0.95; if a < 0.02: continue
		var c2 := _at(at3); var fs := 23; var w := fh.get_string_size(q[0], HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x + 30.0; var tl := deg_to_rad(-2.0 if hash(q[0]) % 2 else 1.5); draw_set_transform(c2, tl)
		draw_colored_polygon(PackedVector2Array([Vector2(-w * .5, -16), Vector2(w * .5 - 3, -17), Vector2(w * .5, -5), Vector2(w * .5 - 4, 15), Vector2(-w * .5 + 3, 16), Vector2(-w * .5 - 2, 3)]), Color(0.80, 0.72, 0.52, a * 0.92)); draw_string(fh, Vector2(-w * .5 + 15.0, 8.0), q[0], HORIZONTAL_ALIGNMENT_LEFT, -1, fs, Color(0.10, 0.09, 0.12, a)); draw_set_transform(Vector2.ZERO)
	for t in near:
		if not is_instance_valid(t) or t == p.focus or p.cam.is_position_behind(t.point()): continue
		var at := _at(t.point()); var a := clampf(1.3 - t.point().distance_to(p.eye_pos()) / (t.reach + 5.0), 0.25, 0.8); draw_arc(at, 5.0, 0, TAU, 20, Color(0, 0, 0, a * 0.5), 3.5, true); draw_arc(at, 5.0, 0, TAU, 20, Color(CREAM, a), 1.6, true)
func _tips() -> void:
	if tips_t <= 0.0 or tips.is_empty() or captures(): return
	var a := clampf(tips_t, 0.0, 1.0); var y := size.y - 40.0 - tips.size() * 36.0; var pad := p.inp.pad_last
	for q in tips:
		var w := Glyph.draw(self, q[0], pad, Vector2(34.0, y), 27.0, a); _shadow(q[1], Vector2(34.0 + maxf(w, 40.0) + 12.0, y + 6.0), 17, Color(CREAM, a), HORIZONTAL_ALIGNMENT_LEFT); y += 36.0
func _finder(c: Vector2) -> void:
	var H := size.y * 0.90; var W := minf(H * 1.5, size.x * 0.97); H = W / 1.5; var r := Rect2(c - Vector2(W, H) * 0.5, Vector2(W, H)); var k := Color(0.012, 0.012, 0.012)
	draw_rect(Rect2(0, 0, size.x, r.position.y), k); draw_rect(Rect2(0, r.end.y, size.x, size.y - r.end.y), k); draw_rect(Rect2(0, r.position.y, r.position.x, H), k); draw_rect(Rect2(r.end.x, r.position.y, size.x - r.end.x, H), k)
	var l := Color(1, 1, 1, 0.16); for i in [1, 2]: draw_line(Vector2(r.position.x + W * i / 3.0, r.position.y), Vector2(r.position.x + W * i / 3.0, r.end.y), l); draw_line(Vector2(r.position.x, r.position.y + H * i / 3.0), Vector2(r.end.x, r.position.y + H * i / 3.0), l)
	for sx in [-1, 1]: for sy in [-1, 1]: var q := c + Vector2(sx * 38, sy * 26); draw_line(q, q - Vector2(sx * 14, 0), Color(1, 1, 1, 0.7), 1.5); draw_line(q, q - Vector2(0, sy * 12), Color(1, 1, 1, 0.7), 1.5)
	var fl := int(24.0 * p.zoom); draw_string(f, r.position + Vector2(18, H - 18), "%d mm" % fl, HORIZONTAL_ALIGNMENT_LEFT, -1, 18, Color(1, 1, 1, 0.8)); draw_string(f, r.position + Vector2(W - 140, H - 18), "%s  ×%d" % ["RAW" if p.has("mirrorless") else "JPG", Game.p.photos.size()], HORIZONTAL_ALIGNMENT_RIGHT, 122, 18, Color(1, 1, 1, 0.8))
	var tl := rad_to_deg(asin(clampf(p.cam.global_basis.x.y, -1, 1))); draw_line(c + Vector2(-60, 0).rotated(deg_to_rad(tl)) + Vector2(0, H * 0.36), c + Vector2(60, 0).rotated(deg_to_rad(tl)) + Vector2(0, H * 0.36), Color(0.6, 1, 0.6, 0.6) if absf(tl) < 0.6 else Color(1, 1, 1, 0.4), 1.5)
	Game.hint("cam", "%s takes the picture. %s and %s zoom." % [p.inp.glyph("use"), p.inp.glyph("zoom_in"), p.inp.glyph("zoom_out")], p.pid)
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
	_keys([["interact", "Try it"], ["crouch", "Leave it"]], c.y + 150.0)
func _plain() -> void:
	var w := minf(size.x - 80.0, 720.0); var t: String = (String(ex.def.get("title", "")) + "\n\n" if ex.def.has("title") else "") + String(ex.def.text); var ts := f.get_multiline_string_size(t, HORIZONTAL_ALIGNMENT_LEFT, w, 20); var o := Vector2((size.x - w) * 0.5, maxf((size.y - ts.y) * 0.5, 30.0)); draw_rect(Rect2(o - Vector2(26, 24), ts + Vector2(52, 48)), Color(0.02, 0.02, 0.02, 0.88)); draw_multiline_string(f, o + Vector2(0, 18), t, HORIZONTAL_ALIGNMENT_LEFT, w, 20, -1, CREAM)
