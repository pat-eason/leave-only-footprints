class_name Board
extends Control
## Full-screen panels: field notes, album, settings, wardrobe, packing, corkboard, pause. Built in code; works with mouse, keys and pads.
const CREAM := Color(0.93, 0.90, 0.82)
var kind := ""
var pid := 1
var ses: Session
var body: VBoxContainer
var box: PanelContainer
var pl: Player
var status: Label
var closing := false
const INK := Color(0.13, 0.11, 0.10)
const RED := Color(0.66, 0.13, 0.09)
signal closed
## hand-drawn pencil marks instead of boxes
class Pencil extends StyleBox:
	var col := RED
	var style := 0      # 0 underline with a tick, 1 faint underline, 2 a drawn box
	func _init(s := 0, c := RED) -> void: style = s; col = c; content_margin_left = 26; content_margin_right = 14; content_margin_top = 5; content_margin_bottom = 6
	func _line(ci: RID, a: Vector2, b: Vector2, w: float, k: float) -> void:
		var pts := PackedVector2Array(); var n := maxi(3, int(a.distance_to(b) / 26.0)); var nr := (b - a).normalized().orthogonal()
		for i in n + 1: var t := i / float(n); pts.append(a.lerp(b, t) + nr * (sin(t * 9.0 + k) * 1.1 + sin(t * 23.0 + k * 2.0) * 0.6))
		RenderingServer.canvas_item_add_polyline(ci, pts, PackedColorArray([col]), w, true)
	func _draw(ci: RID, r: Rect2) -> void:
		var k := r.position.y * 0.37 + r.size.x * 0.01; var y := r.end.y - 3.0
		if style == 2: _line(ci, r.position + Vector2(1, 2), Vector2(r.end.x - 2, r.position.y + 1), 1.6, k); _line(ci, Vector2(r.end.x - 1, r.position.y), r.end - Vector2(2, 1), 1.6, k + 1.0); _line(ci, r.end - Vector2(0, 2), Vector2(r.position.x + 1, r.end.y - 1), 1.6, k + 2.0); _line(ci, Vector2(r.position.x + 1, r.end.y), r.position + Vector2(2, 0), 1.6, k + 3.0); return
		_line(ci, Vector2(r.position.x + 22.0, y), Vector2(r.end.x - 8.0, y), 2.6 if style == 0 else 1.3, k)
		if style == 0: var c := Vector2(r.position.x + 12.0, r.position.y + r.size.y * 0.5); _line(ci, c + Vector2(-6, -6), c + Vector2(3, 0), 2.8, k); _line(ci, c + Vector2(3, 0), c + Vector2(-6, 6), 2.8, k + 1.0)
func setup(k: String, i: int, s: Session) -> void: kind = k; pid = i; ses = s; pl = s.players.get(i) if s else null
func _ready() -> void:
	set_anchors_and_offsets_preset(PRESET_FULL_RECT); Game.block(pid, true); process_mode = PROCESS_MODE_ALWAYS; theme = make_theme(); if pl: pl.set_focus(null)
	Sfx.ui("paper", -12.0); _build(); Net.roster_changed.connect(_net); Net.failed.connect(_say)
static func make_theme(dark := false) -> Theme:
	var t := Theme.new(); var ink := CREAM if dark else INK; var red := Color(0.95, 0.66, 0.30) if dark else RED; t.default_font = Paper.font("type"); t.default_font_size = 17
	for c in ["Button", "OptionButton"]:
		var e := StyleBoxEmpty.new(); e.content_margin_left = 26; e.content_margin_right = 14; e.content_margin_top = 5; e.content_margin_bottom = 6
		t.set_stylebox("normal", c, e); t.set_stylebox("disabled", c, e); t.set_stylebox("hover", c, Pencil.new(1, Color(ink, 0.6))); t.set_stylebox("pressed", c, Pencil.new(1, red)); t.set_stylebox("focus", c, Pencil.new(0, red)); t.set_font("font", c, Paper.font("hand")); t.set_font_size("font_size", c, 25)
		t.set_color("font_color", c, Color(ink, 0.90)); t.set_color("font_hover_color", c, ink); t.set_color("font_focus_color", c, ink); t.set_color("font_pressed_color", c, red); t.set_color("font_hover_pressed_color", c, red); t.set_color("font_disabled_color", c, Color(ink, 0.38))
	t.set_color("font_color", "Label", ink); t.set_stylebox("panel", "PanelContainer", StyleBoxEmpty.new()); t.set_stylebox("normal", "LineEdit", Pencil.new(2, Color(ink, 0.55))); t.set_stylebox("focus", "LineEdit", Pencil.new(2, red)); t.set_color("font_color", "LineEdit", ink); t.set_color("font_placeholder_color", "LineEdit", Color(ink, 0.45)); t.set_color("caret_color", "LineEdit", red)
	var ln := StyleBoxFlat.new(); ln.bg_color = Color(ink, 0.45); ln.content_margin_top = 1; ln.content_margin_bottom = 1; t.set_stylebox("slider", "HSlider", ln); var fl := StyleBoxFlat.new(); fl.bg_color = red; fl.content_margin_top = 1; fl.content_margin_bottom = 1; t.set_stylebox("grabber_area", "HSlider", fl); t.set_stylebox("grabber_area_highlight", "HSlider", fl)
	for q in [["grabber", ink], ["grabber_highlight", red]]:
		var im := Image.create(20, 20, false, Image.FORMAT_RGBA8); for y in 20: for x in 20: var d := Vector2(x - 9.5, y - 9.5).length(); im.set_pixel(x, y, Color(q[1], clampf(8.5 - d, 0.0, 1.0)))
		t.set_icon(q[0], "HSlider", ImageTexture.create_from_image(im))
	t.set_stylebox("focus", "HSlider", Pencil.new(1, red)); var tr := StyleBoxFlat.new(); tr.bg_color = Color(ink, 0.08); tr.content_margin_left = 3; tr.content_margin_right = 3; t.set_stylebox("scroll", "VScrollBar", tr); var gb := StyleBoxFlat.new(); gb.bg_color = Color(ink, 0.35); gb.set_corner_radius_all(3)
	for q in ["grabber", "grabber_highlight", "grabber_pressed"]: t.set_stylebox(q, "VScrollBar", gb)
	return t
## a piece of paper (or cork) that fills its parent, with a soft shadow under it
static func sheet_bg(k: int, seed_: float, rule := 0.0) -> Control:
	var c := Control.new(); c.mouse_filter = MOUSE_FILTER_IGNORE; var sh := Panel.new(); var sb := StyleBoxFlat.new(); sb.bg_color = Color(0, 0, 0, 0); sb.shadow_color = Color(0, 0, 0, 0.55); sb.shadow_size = 26; sb.shadow_offset = Vector2(5, 9); sb.draw_center = false; sh.add_theme_stylebox_override("panel", sb); sh.set_anchors_and_offsets_preset(PRESET_FULL_RECT, PRESET_MODE_MINSIZE, 6); sh.mouse_filter = MOUSE_FILTER_IGNORE; c.add_child(sh)
	var r := ColorRect.new(); r.set_anchors_and_offsets_preset(PRESET_FULL_RECT); r.mouse_filter = MOUSE_FILTER_IGNORE; var m := ShaderMaterial.new(); m.shader = load("res://shaders/paper_ui.gdshader"); m.set_shader_parameter("kind", k); m.set_shader_parameter("seed", seed_); m.set_shader_parameter("lines", rule); r.material = m; r.resized.connect(func(): m.set_shader_parameter("px", r.size)); c.add_child(r); return c
## a card pinned to whatever is behind it, a little crooked
func card(into: Node, tilt: float, share := 1.0) -> VBoxContainer:
	var w := Control.new(); w.size_flags_horizontal = SIZE_EXPAND_FILL; w.size_flags_vertical = SIZE_EXPAND_FILL; w.size_flags_stretch_ratio = share; into.add_child(w); var q := PanelContainer.new(); q.set_anchors_and_offsets_preset(PRESET_FULL_RECT, PRESET_MODE_MINSIZE, 6); w.add_child(q); q.add_child(sheet_bg(0, tilt * 7.0)); q.resized.connect(func(): q.pivot_offset = q.size * 0.5; q.rotation_degrees = tilt)
	var mg := MarginContainer.new(); for m in [["left", 26], ["right", 24], ["top", 26], ["bottom", 20]]: mg.add_theme_constant_override("margin_" + m[0], m[1])
	q.add_child(mg); var v := scroll(mg); var pin := Pin.new(); pin.mouse_filter = MOUSE_FILTER_IGNORE; q.add_child(pin); return v
class Pin extends Control:
	func _draw() -> void: var c := Vector2(size.x * 0.5, 11); draw_circle(c + Vector2(3, 5), 8.0, Color(0, 0, 0, 0.35), true, -1, true); draw_circle(c, 8.0, Color(0.55, 0.07, 0.05), true, -1, true); draw_circle(c - Vector2(2, 2.5), 3.0, Color(0.95, 0.55, 0.48, 0.8), true, -1, true)
func _build() -> void:
	for c in get_children(): c.queue_free()
	var wide := kind in ["notes", "album", "corkboard"]; var side := kind in ["wardrobe", "pack"]; var cork := kind == "corkboard"
	if not side: var d := ColorRect.new(); d.color = Color(0.01, 0.01, 0.012, 0.62); d.set_anchors_and_offsets_preset(PRESET_FULL_RECT); add_child(d)
	box = PanelContainer.new(); add_child(box); var w := 1180.0 if wide else 600.0; var short := kind in ["pause", "home"]; box.anchor_left = 0.5 if not side else 0.0; box.anchor_right = box.anchor_left; box.anchor_top = 0.045 if not short else 0.16; box.anchor_bottom = 0.915 if not short else 0.80; box.offset_left = -w * 0.5 if not side else 46.0; box.offset_right = box.offset_left + w
	box.add_child(sheet_bg(2 if cork else 1 if wide else 0, float(hash(kind) % 50), 31.0 if kind == "notes" else 0.0)); var mg := MarginContainer.new(); for m in [["left", 50 if cork else 78 if wide else 42], ["right", 50 if cork else 40], ["top", 44 if cork else 28], ["bottom", 44 if cork else 28]]: mg.add_theme_constant_override("margin_" + m[0], m[1])
	box.add_child(mg); body = VBoxContainer.new(); body.add_theme_constant_override("separation", 5); mg.add_child(body); if not wide: box.pivot_offset = Vector2(w * 0.5, 300); box.rotation_degrees = -0.5 if side else 0.6
	if side: var sd := TextureRect.new(); var g2 := GradientTexture2D.new(); var gg := Gradient.new(); gg.set_color(0, Color(0, 0, 0, 0.75)); gg.set_color(1, Color(0, 0, 0, 0)); g2.gradient = gg; g2.fill_to = Vector2(1, 0); sd.texture = g2; sd.expand_mode = TextureRect.EXPAND_IGNORE_SIZE; sd.set_anchors_and_offsets_preset(PRESET_LEFT_WIDE); sd.offset_right = 900; sd.mouse_filter = MOUSE_FILTER_IGNORE; add_child(sd); move_child(sd, 0)
	call("_p_" + kind); var gb := GlyphBar.make([["ui_accept", "Select"], ["ui_cancel", "Back"]]); add_child(gb); gb.anchor_top = 1.0; gb.anchor_bottom = 1.0; gb.anchor_left = box.anchor_left; gb.anchor_right = box.anchor_left; gb.offset_left = box.offset_left + 12.0; gb.offset_right = box.offset_right; gb.offset_top = -56.0; gb.offset_bottom = -20.0; await get_tree().process_frame
	if is_inside_tree(): var b := _first(body); if b: b.grab_focus()
func _first(n: Node) -> Control:
	for c in n.get_children():
		if c is BaseButton and not c.disabled: return c
		var r := _first(c); if r: return r
	return null
func close() -> void:
	if closing: return
	closing = true; Game.block(pid, false); if pl: pl.mirror = 0.0
	closed.emit(); queue_free()
func go(k: String) -> void:
	kind = k; if pl: pl.mirror = 0.0
	_build()
func _input(e: InputEvent) -> void:
	if kind == "wardrobe": for q in [["pack", -1], ["emote", 1]]: if _pressed(e, q[0]): get_viewport().set_input_as_handled(); Sfx.ui("dial_click", -14.0); _tab(tab + q[1]); return
	if e.is_action_pressed("ui_cancel") or (e is InputEventKey and e.pressed and not e.echo and e.physical_keycode == KEY_TAB) or (e is InputEventJoypadButton and e.pressed and e.button_index in [JOY_BUTTON_START, JOY_BUTTON_BACK]):
		get_viewport().set_input_as_handled(); if kind == "settings" and ses == null: close()
		elif kind in ["album", "settings"]: go("pause" if kind == "settings" else "notes")
		else: close()
# ---- little builders
func title(t: String, sub := "") -> void:
	var l := Label.new(); l.text = t; l.add_theme_font_override("font", Paper.font("hand")); l.add_theme_font_size_override("font_size", 44); body.add_child(l)
	if sub: note(sub)
func note(t: String, dim := 0.78, into: Node = null) -> Label: var l := Label.new(); l.text = t; l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART; l.modulate.a = dim; l.size_flags_horizontal = SIZE_EXPAND_FILL; l.add_theme_font_size_override("font_size", 16); (into if into else body).add_child(l); return l
func btn(t: String, f: Callable, into: Node = null, off := false) -> Button: var b := Button.new(); b.text = t; b.disabled = off; b.alignment = HORIZONTAL_ALIGNMENT_LEFT; b.pressed.connect(func(): Sfx.ui("dial_click", -14.0); f.call()); (into if into else body).add_child(b); return b
func row(into: Node = null) -> HBoxContainer: var h := HBoxContainer.new(); h.add_theme_constant_override("separation", 8); (into if into else body).add_child(h); return h
func scroll(into: Node = null) -> VBoxContainer: var s := ScrollContainer.new(); s.size_flags_vertical = SIZE_EXPAND_FILL; s.size_flags_horizontal = SIZE_EXPAND_FILL; s.follow_focus = true; s.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED; (into if into else body).add_child(s); var v := VBoxContainer.new(); v.size_flags_horizontal = SIZE_EXPAND_FILL; v.add_theme_constant_override("separation", 7); s.add_child(v); return v
func pick(label: String, names: Array, cur: int, f: Callable, into: Node = null) -> void:
	var h := row(into); var l := Label.new(); l.text = label; l.custom_minimum_size.x = 170; h.add_child(l); var st := [cur]; var b := Button.new(); b.size_flags_horizontal = SIZE_EXPAND_FILL; b.text = "‹   %s   ›" % names[cur]; h.add_child(b)
	var step := func(d: int) -> void: st[0] = wrapi(st[0] + d, 0, names.size()); b.text = "‹   %s   ›" % names[st[0]]; Sfx.ui("dial_click", -14.0); f.call(st[0])
	b.pressed.connect(func(): step.call(-1 if b.get_local_mouse_position().x < b.size.x * 0.35 and b.is_hovered() else 1)); b.gui_input.connect(_nudge.bind(b, step))
func _nudge(e: InputEvent, b: Button, step: Callable) -> void:
	if e.is_action_pressed("ui_left"): step.call(-1); b.accept_event()
	elif e.is_action_pressed("ui_right"): step.call(1); b.accept_event()
func slide(label: String, a: float, b: float, v: float, f: Callable, into: Node = null) -> void: var h := row(into); var l := Label.new(); l.text = label; l.custom_minimum_size.x = 170; h.add_child(l); var s := HSlider.new(); s.min_value = a; s.max_value = b; s.step = (b - a) / 20.0; s.value = v; s.size_flags_horizontal = SIZE_EXPAND_FILL; s.size_flags_vertical = SIZE_SHRINK_CENTER; s.custom_minimum_size.y = 28; h.add_child(s); s.value_changed.connect(f)
func _say(t: String) -> void: if status and is_instance_valid(status): status.text = t
func _net() -> void: if kind == "corkboard": _build()
# ---- pages
func _p_pause() -> void:
	title("Paused" if not Net.online else "Taking a breather", "The place waits. Nothing in here is after you."); btn("Keep exploring", close); btn("Field notes", go.bind("notes")); btn("Settings", go.bind("settings"))
	if pl: pick("Camera", ["First person", "Over the shoulder"], int(pl.third), func(i: int) -> void: pl.set_third(i == 1))
	if ses.id != "garage": note("Done for the day? Walk back to the van and drive home from there.", 0.6)
	btn("Quit to title", func(): ses.store(); close(); Net.leave(); Game.menu())
func _p_home() -> void:
	var c := ses.core_rooms(); var n := c.filter(func(r): return World.state._map.rooms.has(r)).size(); var story = StageWorld.read_json("res://stages/%s/%s.story.json" % [ses.id, ses.id]); var ph: int = story.pois.keys().filter(func(k): return World.state._pois.has(k)).size()
	title("Call it a day?", "The plan has %d of %d rooms. %d of %d photographs from the list." % [n, c.size(), ph, story.pois.size()]); note("Everything you opened, moved and drew will be the way you left it." if n < c.size() else "That's the whole place on paper. Nothing left here but footprints.", 0.8)
	btn("Stay a while longer", close); btn("Drive home", func(): close(); ses.go_home())
func _p_notes() -> void:
	var where: String = ses.id if ses.id != "garage" else "ashby"; var story = StageWorld.read_json("res://stages/%s/%s.story.json" % [where, where]); var st: Dictionary = World.state if ses.id != "garage" else Game.save_of(where); var got: Dictionary = st.get("_pois", {}); var def := StageBuilder.load_def("res://stages/%s/%s.stage.json" % [where, where])
	title("Field notes: " + def.name, "%s   ·   %s" % [def.place, def.year]); var core: Array = def.rooms.filter(func(r): return r.get("core", false)); var mapped: Dictionary = st.get("_map", {}).get("rooms", {}); var n := core.filter(func(r): return mapped.has(r.id)).size()
	note("Plan: %d of %d rooms drawn.   Photographs: %d of %d on the list." % [n, core.size(), got.size(), story.pois.size()], 0.95); var h := row(); btn("Album", go.bind("album"), h); btn("Back", close, h)
	var v := scroll(); var fh := Paper.font("hand")
	for k in story.pois:
		var q: Dictionary = story.pois[k]; var r := row(v); var c := Label.new(); c.text = "✓" if got.has(k) else "○"; c.custom_minimum_size.x = 30; r.add_child(c); var l := Label.new(); l.text = q.name if got.has(k) else q.get("hint", "?"); l.add_theme_font_override("font", fh); l.add_theme_font_size_override("font_size", 23); l.size_flags_horizontal = SIZE_EXPAND_FILL; l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART; l.modulate.a = 1.0 if got.has(k) else 0.55; r.add_child(l)
	var read: Dictionary = st.get("_notes", {}); if read.size(): var hd := Label.new(); hd.text = "Read"; v.add_child(hd)
	for k in read: if story.notes.has(k): var e: Dictionary = story.notes[k]; btn(e.get("name", k), _read.bind(e), v)
func _read(e: Dictionary) -> void:
	for c in body.get_children(): c.queue_free()
	title(e.get("name", "")); var v := scroll(); var l := note(e.get("text", ""), 0.95, v); l.add_theme_font_size_override("font_size", 20); btn("Back", go.bind("notes")).grab_focus()
func _p_album() -> void:
	title("Album"); btn("Back", go.bind("notes")); var v := scroll(); var g := GridContainer.new(); g.columns = 4; g.add_theme_constant_override("h_separation", 10); g.add_theme_constant_override("v_separation", 10); v.add_child(g); var l: Array = Game.p.photos.duplicate(); l.reverse(); if l.is_empty(): note("No photographs yet.", 0.6, v)
	for q in l.slice(0, 80):
		var path := "user://photos/%s.jpg" % q.f; if not FileAccess.file_exists(path): continue
		var b := Button.new(); b.custom_minimum_size = Vector2(248, 190); var im := Image.load_from_file(path); im.resize(480, 320); b.icon = ImageTexture.create_from_image(im); b.expand_icon = true; b.vertical_icon_alignment = VERTICAL_ALIGNMENT_TOP; b.icon_alignment = HORIZONTAL_ALIGNMENT_CENTER; b.text = ", ".join(q.poi).left(28) if q.poi else String(q.r).capitalize(); b.add_theme_font_size_override("font_size", 17); for st_ in ["normal", "hover", "pressed"]: var pr := StyleBoxFlat.new(); pr.bg_color = Color(0.87, 0.85, 0.79); pr.set_content_margin_all(9); pr.shadow_color = Color(0, 0, 0, 0.35); pr.shadow_size = 5; pr.shadow_offset = Vector2(2, 3); b.add_theme_stylebox_override(st_, pr)
		b.pressed.connect(_big.bind(path)); g.add_child(b)
func _big(path: String) -> void:
	var r := TextureRect.new(); r.texture = ImageTexture.create_from_image(Image.load_from_file(path)); r.set_anchors_and_offsets_preset(PRESET_FULL_RECT); r.expand_mode = TextureRect.EXPAND_IGNORE_SIZE; r.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED; var b := Button.new(); b.set_anchors_and_offsets_preset(PRESET_FULL_RECT); b.add_theme_stylebox_override("normal", StyleBoxFlat.new()); (b.get_theme_stylebox("normal") as StyleBoxFlat).bg_color = Color(0, 0, 0, 0.92); add_child(b); r.mouse_filter = MOUSE_FILTER_IGNORE; b.add_child(r); b.pressed.connect(b.queue_free); b.grab_focus()
func _p_settings() -> void: settings_into(self); btn("Back", go.bind("pause") if ses else close)
static func settings_into(b: Board) -> void:
	b.title("Settings"); var v := b.scroll(); var tn := ["low", "medium", "high", "ultra"]; b.pick("Quality", ["Low", "Medium", "High", "Ultra"], tn.find(Settings.v.tier), func(i): Settings.set_opt("tier", tn[i]), v); b.note("Light bounce, scatter and trees change the next time a place loads.", 0.5, v)
	for q in [["Fullscreen", "fullscreen"], ["V-sync", "vsync"], ["Centre dot", "dot"], ["Action prompts", "verbs"], ["Invert look", "invert"]]: b.pick(q[0], ["Off", "On"], int(Settings.v[q[1]]), func(i): Settings.set_opt(q[1], i == 1), v)
	b.pick("Split screen", ["Side by side", "Stacked"], 0 if Settings.v.split == "side" else 1, func(i): Settings.set_opt("split", ["side", "stack"][i]), v)
	for q in [["Field of view", "hfov", 70.0, 110.0], ["Mouse speed", "sens", 0.2, 3.0], ["Stick speed", "pad_sens", 0.3, 2.5], ["Head motion", "bob", 0.0, 1.0], ["Volume", "master", 0.0, 1.0], ["Ambience", "ambience", 0.0, 1.0], ["Effects", "effects", 0.0, 1.0], ["Music", "music", 0.0, 1.0]]: b.slide(q[0], q[2], q[3], Settings.v[q[1]], func(x): Settings.set_opt(q[1], x), v)
	var h := b.note("", 0.6, v); var s := "Controls\n"; for a in [["Move", "WASD", "Left stick"], ["Run", "Hold Shift", "Click L3 to start and stop"]]: s += "%s: %s  ·  %s\n" % a
	for a in ["interact", "alt", "jump", "crouch", "crawl", "use", "raise", "pack", "emote", "headlamp", "flashlight", "camera", "map", "view", "notes", "pause"]: s += "%s: %s  ·  %s\n" % [{"alt": "Second action", "jump": "Climb / jump", "use": "Shoot / draw", "raise": "Raise camera or plan", "pack": "Pack wheel (hold)", "emote": "Emote wheel (hold)", "view": "First / third person", "notes": "Field notes"}.get(a, a.capitalize()), Settings.label(a, false), Settings.label(a, true)]
	h.text = s
# the locker: tabs along the top (shoulder buttons step through them), a camera of its own that comes close for the face, and a light to judge yourself by
const TABS := ["Face", "Hair", "Body", "Clothes", "Gear"]
var tab := 0
var lk := {}              # the look being changed
var late := 0.0           # a slider was moved: seconds until it is saved and sent
var lcam: Camera3D
var near_ := 1.0          # 1 at the face, 0 the whole person
var light := 0
func _p_wardrobe() -> void:
	if pl.mirror < 0.5: pl.face_mirror(); _clear_view()
	if pl.hand: pl.set_hand("")
	_keep(); lk = Looks.fix(Game.info(pid).look); var l: Dictionary = Game.info(pid)["load"]; title("Locker"); var h := row(); h.add_theme_constant_override("separation", 0)
	for i in TABS.size(): var b := btn(TABS[i], _tab.bind(i), h); b.add_theme_font_size_override("font_size", 19); b.modulate.a = 1.0 if i == tab else 0.55; if i == tab: b.add_theme_color_override("font_color", RED)
	var gl := GlyphBar.make([["pack", "Page back"], ["emote", "Next page"]]); add_child(gl); gl.anchor_top = 1.0; gl.anchor_bottom = 1.0; gl.offset_left = box.offset_left + 262.0; gl.offset_right = box.offset_right + 60.0; gl.offset_top = -56.0; gl.offset_bottom = -20.0; var v := scroll(); var n := func(t: Array) -> Array: return Looks.names(t)
	match tab:
		0:
			pick("Face", range(1, 9), lk.face, _wear.bind("face"), v); slide("Skin tone", -1, 1, lk.tone, _mould.bind("tone"), v); pick("Eyes", n.call(Looks.IRIS), lk.iris, _wear.bind("iris"), v)
			for q in Looks.SLIDES: slide(q[1], -1, 1, float(lk.sl.get(q[0], 0.0)), func(x): lk.sl[q[0]] = x; _moved(), v)
			btn("Even out the face", func(): lk.sl = {}; _wear(lk.face, "face"); _build(), v)
		1:
			pick("Hair", n.call(Looks.HAIR), Looks.ids(Looks.HAIR).find(lk.hs), func(x): _wear(Looks.HAIR[x][0], "hs"), v); pick("Colour", n.call(Looks.HAIR_COL), lk.hc, _wear.bind("hc"), v); slide("Grey", 0, 1, lk.grey, _mould.bind("grey"), v)
			slide("Beard", 0, 1, lk.beard, _mould.bind("beard"), v); pick("Eyebrows", Looks.BROWS, lk.brow, _wear.bind("brow"), v); slide("Brow fullness", -1, 1, lk.browfill, _mould.bind("browfill"), v)
		2:
			pick("Body", ["Masculine", "Feminine"], 0 if lk.sex == "male" else 1, func(x): _wear(["male", "female"][x], "sex"), v); slide("Height", -1, 1, lk.height, _mould.bind("height"), v); slide("Build", -1, 1, lk.build, _mould.bind("build"), v); slide("Muscle", 0, 1, lk.muscle, _mould.bind("muscle"), v)
		3:
			pick("Top", n.call(Looks.TOPS), Looks.ids(Looks.TOPS).find(lk.top), func(x): Sfx.ui("cloth"); _wear(Looks.TOPS[x][0], "top"), v); pick("Top colour", n.call(Looks.CLOTH), lk.topc, _wear.bind("topc"), v)
			pick("Trousers", n.call(Looks.LEGS), Looks.ids(Looks.LEGS).find(lk.legs), func(x): Sfx.ui("cloth"); _wear(Looks.LEGS[x][0], "legs"), v); pick("Trouser colour", n.call(Looks.DENIM), lk.legc, _wear.bind("legc"), v)
			pick("Footwear", n.call(Looks.shoes(l)), lk.shoe, _wear.bind("shoe"), v); pick("Leather", n.call(Looks.LEATHER), lk.shoec, _wear.bind("shoec"), v); slide("Wear and dirt", 0, 1, lk.dirt, _mould.bind("dirt"), v)
		4:
			var hats := ["", "cap", "beanie", "hard_hat"]; pick("Head", ["Nothing", "Flat cap"] + hats.slice(2).map(_gear), hats.find("cap" if l.get("hat", "") == "" and lk.cap else l.get("hat", "")), func(x): lk.cap = int(x == 1); _keep(true); _gear_on("hat", hats[x] if x > 1 else ""), v); pick("Hat colour", n.call(Looks.CLOTH), lk.capc, _wear.bind("capc"), v)
			for s in [["Lamp", "lamp", ["", "headlamp"]], ["Mask", "face", ["", "respirator"]], ["Feet", "feet", ["trainers", "boots"]], ["Hands", "hands", ["", "gloves"]]]: pick(s[0], s[2].map(_gear), maxi(s[2].find(l.get(s[1], "")), 0), func(x): _gear_on(s[1], s[2][x]), v)
	slide("Turn", -3.0, 3.0, pl.mirror_yaw, func(x): pl.mirror_yaw = x); pick("Light", ["As it is", "Soft daylight", "Torch in the dark"], light, func(x): light = x; _lamp())
	h = row(); btn("Surprise me", func(): lk = Looks.surprise(); _keep(true); _build(), h); btn("Done", close, h); status = note("", 0.95); _weigh()
	if lcam == null: lcam = Camera3D.new(); lcam.near = 0.03; ses.cam_parent(pid).add_child(lcam); tree_exiting.connect(_leave); near_ = 1.0 if tab < 2 else 0.0; _aim(1.0)
	_lamp(); lcam.current = true; for i in 3: await get_tree().process_frame
	if is_inside_tree() and is_instance_valid(v): var b := _first(v); if b: b.grab_focus()
## the game's own buttons, which are not in the engine's action list
func _pressed(e: InputEvent, a: String) -> bool: return e.is_pressed() and not e.is_echo() and (e is InputEventJoypadButton and e.button_index in Settings.ACT[a][2] or e is InputEventKey and e.physical_keycode in Settings.ACT[a][0])
## stand where nothing hides the feet: the direction in which head, hips, hands and feet can all be seen from furthest off, the player's own choice first
func _clear_view() -> void:
	var sp := pl.get_world_3d().direct_space_state; var best := -1.0; var to := pl.mirror_dir
	for i in 16:
		var a := pl.mirror_dir + i * TAU / 16.0; var b := Basis(Vector3.UP, a); var eye := pl.global_position + Vector3.UP * 0.95 + b.z * 2.6 - b.x * 0.5; var s := 0.15 if i == 0 else 0.0
		for q in [Vector3(0, 1.6, 0), Vector3(-0.4, 0.9, 0), Vector3(0.4, 0.9, 0), Vector3(-0.3, 0.15, 0), Vector3(0.3, 0.15, 0)]:
			var o = pl.global_position + b * q; var r := PhysicsRayQueryParameters3D.create(o, eye, 0xFFFFFFFF); r.exclude = [pl.get_rid()]; var h := sp.intersect_ray(r); s += 1.0 if h.is_empty() else o.distance_to(h.position) / o.distance_to(eye) * 0.6
		if s > best: best = s; to = a
	pl.mirror_dir = to
func _gear(g: String) -> String: return "%s, %.1f kg" % [Game.GEAR[g].name, Game.GEAR[g].kg] if g else "Nothing"
func _gear_on(key: String, x: String) -> void: var d: Dictionary = Game.info(pid)["load"].duplicate(true); d[key] = x; Game.edit(pid, "load", d); _weigh()
func _tab(i: int) -> void: tab = posmod(i, TABS.size()); _build()
## a choice that needs dressing again, and one that only bends or tints what is worn
func _wear(x, key: String) -> void: lk[key] = x; _keep(true); _weigh()
func _mould(x: float, key: String) -> void: lk[key] = x; _moved()
func _moved() -> void: pl.rig.touch(lk); late = 0.35
func _keep(dress := false) -> void:
	if lk.is_empty() or late <= 0.0 and not dress: return
	late = 0.0; var d := Looks.fix(lk)
	if not dress: pl.info.look = d.duplicate(true); pl.rig.wear(pl.info["load"])      # already looks like this, no need to dress again
	Game.edit(pid, "look", d)
func _lamp() -> void:
	for c in lcam.get_children(): c.queue_free()
	var a: CameraAttributes = pl.cam.attributes; lcam.environment = pl.cam.environment
	if light == 2 and a: a = a.duplicate(); a.exposure_multiplier *= 0.10; if a is CameraAttributesPractical: a.auto_exposure_enabled = false
	lcam.attributes = a; if light == 0: return
	var s := SpotLight3D.new(); s.spot_range = 7.0; s.shadow_enabled = true; s.spot_angle = 42.0 if light == 1 else 20.0; s.light_size = 0.05 if light == 1 else 0.02; s.light_specular = 0.15 if light == 1 else 0.6; s.light_energy = 1.3 if light == 1 else 30.0; s.light_color = Color(0.95, 0.97, 1.0) if light == 1 else Color(1, 0.95, 0.86); lcam.add_child(s); s.position = Vector3(-0.7, 0.55, 0.1) if light == 1 else Vector3(0.25, -0.12, 0.0); s.rotation = Vector3(-0.35, -0.45, 0) if light == 1 else Vector3(0.02, 0.05, 0)
## the panel covers the left of the picture, so the person is kept in the middle of what is left
func _aim(k: float) -> void:
	near_ = lerpf(near_, 1.0 if tab < 2 else 0.0, k); var b := Basis(Vector3.UP, pl.mirror_dir); var r := pl.rig; if r.sk == null: return
	var e := (r.bone_pos("LeftEye") + r.bone_pos("RightEye")) * 0.5; var g := pl.global_position; var t := g.lerp(Vector3(g.x, e.y - 0.045, g.z), near_) + Vector3.UP * lerpf(0.92, 0.0, near_); var s := smoothstep(0.0, 1.0, near_); var d := lerpf(2.55, 0.95, s)
	lcam.fov = lerpf(46.0, 30.0, s); var half := d * tan(deg_to_rad(lcam.fov * 0.5)) * get_viewport_rect().size.aspect(); lcam.global_transform = Transform3D(b, t + b.z * d - b.x * half * 0.30)
func _process(dt: float) -> void:
	if kind != "wardrobe" or lcam == null: return
	if late > 0.0: late -= dt; if late <= 0.0: late = 0.001; _keep()
	_aim(1.0 - exp(-7.0 * dt))
func _leave() -> void:
	if is_instance_valid(lcam): lcam.queue_free(); lcam = null
	if is_instance_valid(pl) and pl.cam: pl.cam.current = true
	if late > 0.0 and not lk.is_empty(): Game.edit.call_deferred(pid, "look", Looks.fix(lk)); late = 0.0
func _weigh() -> void:
	var i := Game.info(pid); var kg := Game.weight(i["load"], i.look); var b := Game.pack_bulk(i["load"]); _say("%.1f kg carried, pack %d%% full. %s" % [kg, int(b / Game.PACK_ROOM * 100.0), feel(kg)])
static func feel(kg: float) -> String: return "Light on your feet." if kg < 6.0 else "Comfortable." if kg < 9.0 else "You'll feel the stairs." if kg < 13.0 else "Tiring, and rotten floors will notice." if kg < 17.0 else "Too much for an old house. Expect to go through something."
func _p_pack() -> void:
	title("The trunk" if ses.id != "garage" else "Your pack", "Everything you add, you carry. Everything you carry, the floor carries."); var v := scroll()
	for g in Game.GEAR: if Game.GEAR[g].slot == "pack": _gear_row(g, v)
	status = note("", 0.95); _weigh(); btn("Done", close)
func _gear_row(g: String, v: Node) -> void:
	var d: Dictionary = Game.GEAR[g]; var h := row(v); var n := Label.new(); n.custom_minimum_size.x = 26; h.add_child(n); var t := VBoxContainer.new(); t.size_flags_horizontal = SIZE_EXPAND_FILL; t.add_theme_constant_override("separation", 0); h.add_child(t); var a := Label.new(); a.text = "%s   %.2f kg" % [d.name, d.kg]; t.add_child(a); note(d.tip, 0.72, t).add_theme_font_size_override("font_size", 14)
	var upd := func() -> void: n.text = str(int(Game.info(pid)["load"].pack.get(g, 0)))
	btn("−", func(): pack(pid, g, -1, ses); upd.call(); _weigh(), h); btn("+", func(): var e := pack(pid, g, 1, ses); upd.call(); _weigh(); if e: _say(e), h); upd.call()
## changes one item in a player's pack; returns a complaint or ""
static func pack(pid_: int, g: String, d: int, s: Session) -> String:
	var l: Dictionary = Game.info(pid_)["load"].duplicate(true); var n := int(l.pack.get(g, 0)) + d; var many: bool = g in ["water", "snack", "batteries", "wedge"]
	if n < 0 or (n > 1 and not many) or n > 3: return "One is plenty." if d > 0 else ""
	if d > 0 and Game.pack_bulk(l) + float(Game.GEAR[g].bulk) > Game.PACK_ROOM: return "The pack won't close. Something has to stay."
	if n == 0: l.pack.erase(g)
	else: l.pack[g] = n
	Game.edit(pid_, "load", l); Sfx.ui("zip" if d > 0 else "cloth", -10.0); if s.players.has(pid_) and s.id != "garage": s.players[pid_].info["load"] = l.duplicate(true); s.players[pid_]._loaded()
	return ""
func _p_drive() -> void:
	title("Where to?", "The van's packed. Whoever's coming should be in it."); var v := scroll(); _stages(v); btn("Not yet", close)
func _stages(a: Node) -> void:
	var guest := Net.online and Net.my_pid() != 1
	for i in Game.STAGES.size():
		var s: Dictionary = Game.STAGES[i]; var un: bool = Game.unlocked(i); var sv: Dictionary = Game.save_of(s.id); var h := row(a); h.add_theme_constant_override("separation", 18)
		var ph := PanelContainer.new(); var wb := StyleBoxFlat.new(); wb.bg_color = Color(0.86, 0.84, 0.78); wb.set_content_margin_all(8); wb.content_margin_bottom = 26; wb.shadow_color = Color(0, 0, 0, 0.35); wb.shadow_size = 5; wb.shadow_offset = Vector2(2, 3); ph.add_theme_stylebox_override("panel", wb); ph.size_flags_vertical = SIZE_SHRINK_BEGIN; h.add_child(ph)
		var tr := TextureRect.new(); tr.custom_minimum_size = Vector2(168, 126); tr.expand_mode = TextureRect.EXPAND_IGNORE_SIZE; tr.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED; tr.texture = load("res://assets/generated/pin_1.png") if s.playable else null; ph.add_child(tr)
		if not s.playable: var qm := Label.new(); qm.text = "?"; qm.add_theme_font_override("font", Paper.font("hand")); qm.add_theme_font_size_override("font_size", 72); qm.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER; qm.modulate.a = 0.5; ph.add_child(qm)
		var v := VBoxContainer.new(); v.size_flags_horizontal = SIZE_EXPAND_FILL; h.add_child(v); var l := Label.new(); l.text = s.name; l.add_theme_font_override("font", Paper.font("hand")); l.add_theme_font_size_override("font_size", 31); v.add_child(l); note(s.place, 0.85, v); note(s.blurb, 0.70, v)
		var t := "Drive out" if s.playable and un else "Not scouted yet" if un else "Finish the plan of the place before this one"; if s.playable and sv.get("_map", {}).get("rooms", {}).size() > 0: t = "Go back (%d rooms drawn)" % sv._map.rooms.size()
		if s.playable and un: btn(t if not guest else "Your partner drives", func(): close(); Game.depart(s.id), a, guest)
		else: note(t, 0.6, v)
		if s.playable and not sv.is_empty() and not guest: btn("Start this place over", func(): _confirm(s.id), a)
		var sp := Control.new(); sp.custom_minimum_size.y = 10; a.add_child(sp)
func _p_corkboard() -> void:
	var h := row(); h.size_flags_vertical = SIZE_EXPAND_FILL; h.add_theme_constant_override("separation", 26); var a := card(h, -0.9, 1.25); var hd := Label.new(); hd.text = "Where next"; hd.add_theme_font_override("font", Paper.font("hand")); hd.add_theme_font_size_override("font_size", 40); a.add_child(hd); _stages(a)
	var b := card(h, 1.1); var tl := Label.new(); tl.text = "Who's coming"; tl.add_theme_font_override("font", Paper.font("hand")); tl.add_theme_font_size_override("font_size", 40); b.add_child(tl); var names := []; for q in Net.roster: names.append(String(Net.roster[q].get("name", "?")))
	note("Here now: " + ", ".join(names), 0.9, b)
	if Net.online:
		if Net.my_pid() == 1: note("Your address on this network: %s\nOver the internet: %s" % [", ".join(_ips()), {"": "not opened", "?": "the router said no; forward UDP %d by hand" % Net.PORT}.get(Net.public_ip, "%s:%d" % [Net.public_ip, Net.PORT])], 0.8, b); btn("Ask the router to open a port", Net.map_port, b)
		btn("Go back to exploring alone", func(): Net.solo(), b)
	else:
		btn("Someone's on the couch with me" if Net.roster.size() < 2 else "Just me after all", func(): close(); (Net.couch() if Net.roster.size() < 2 else Net.solo()); Game.prep(), b); btn("Host for a friend online", func(): Net.host(), b); var e := LineEdit.new(); e.placeholder_text = "Friend's address, e.g. 192.168.1.20"; b.add_child(e); btn("Join them", func(): Net.browse(false); _say("Knocking..."); Net.join(e.text.strip_edges()) if e.text.strip_edges() else _say("Type an address first."), b)
		Net.browse(true); if not Net.lan_found.is_connected(_lan): Net.lan_found.connect(_lan)
		lan_box = VBoxContainer.new(); b.add_child(lan_box)
	status = note("", 0.95, b); btn("Step back", func(): Net.browse(false); close(), b)
var lan_box: VBoxContainer
func _lan(l: Array) -> void:
	if not is_instance_valid(lan_box): return
	for c in lan_box.get_children(): c.queue_free()
	for q in l: btn("Join %s (%s)%s" % [q.name, q.ip, ", full" if q.full else ""], func(): Net.browse(false); Net.join(q.ip), lan_box, q.full)
static func _ips() -> Array: return Array(IP.get_local_addresses()).filter(func(i): return i.count(".") == 3 and not i.begins_with("127.") and not i.begins_with("169."))
func _confirm(i: String) -> void:
	for c in body.get_children(): c.queue_free()
	title("Start over?", "The plan, pins and everything you've opened here will be cleared. Photographs in your album stay."); btn("Keep it", go.bind("corkboard")).grab_focus(); btn("Clear it", func(): Game.p.stages.erase(i); Game.save_profile(); go("corkboard"))
