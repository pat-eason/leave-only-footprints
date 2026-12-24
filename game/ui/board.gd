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
func setup(k: String, i: int, s: Session) -> void: kind = k; pid = i; ses = s; pl = s.players.get(i)
func _ready() -> void:
	set_anchors_and_offsets_preset(PRESET_FULL_RECT); Game.block(pid, true); process_mode = PROCESS_MODE_ALWAYS; theme = make_theme(); _build(); Net.roster_changed.connect(_net); Net.failed.connect(_say)
static func make_theme() -> Theme:
	var t := Theme.new(); t.default_font_size = 18; var mk := func(bg: Color, bd: Color, w := 1) -> StyleBoxFlat: var s := StyleBoxFlat.new(); s.bg_color = bg; s.border_color = bd; s.set_border_width_all(w); s.set_corner_radius_all(3); s.content_margin_left = 16; s.content_margin_right = 16; s.content_margin_top = 8; s.content_margin_bottom = 8; return s
	for c in ["Button", "OptionButton"]:
		t.set_stylebox("normal", c, mk.call(Color(0.10, 0.095, 0.085, 0.85), Color(CREAM, 0.16))); t.set_stylebox("hover", c, mk.call(Color(0.19, 0.175, 0.15, 0.95), Color(CREAM, 0.5))); t.set_stylebox("pressed", c, mk.call(Color(0.28, 0.24, 0.17), CREAM)); t.set_stylebox("focus", c, mk.call(Color(0, 0, 0, 0), Color(0.95, 0.78, 0.42), 2)); t.set_stylebox("disabled", c, mk.call(Color(0.07, 0.07, 0.065, 0.7), Color(CREAM, 0.07)))
		t.set_color("font_color", c, Color(CREAM, 0.88)); t.set_color("font_hover_color", c, CREAM); t.set_color("font_focus_color", c, CREAM); t.set_color("font_disabled_color", c, Color(CREAM, 0.3))
	t.set_color("font_color", "Label", CREAM); t.set_stylebox("panel", "PanelContainer", mk.call(Color(0.035, 0.034, 0.030, 0.93), Color(CREAM, 0.10))); t.set_stylebox("normal", "LineEdit", mk.call(Color(0.07, 0.07, 0.065), Color(CREAM, 0.3))); t.set_stylebox("focus", "LineEdit", mk.call(Color(0, 0, 0, 0), Color(0.95, 0.78, 0.42), 2)); t.set_color("font_color", "LineEdit", CREAM); return t
func _build() -> void:
	for c in get_children(): c.queue_free()
	var wide := kind in ["notes", "album", "corkboard"]; var side := kind in ["wardrobe", "pack"]
	if not side: var d := ColorRect.new(); d.color = Color(0, 0, 0, 0.45); d.set_anchors_and_offsets_preset(PRESET_FULL_RECT); add_child(d)
	box = PanelContainer.new(); add_child(box); var w := 1120.0 if wide else 560.0; box.anchor_left = 0.5 if not side else 0.0; box.anchor_right = box.anchor_left; box.anchor_top = 0.06; box.anchor_bottom = 0.94; box.offset_left = -w * 0.5 if not side else 50.0; box.offset_right = box.offset_left + w
	var mg := MarginContainer.new(); for m in ["left", "right", "top", "bottom"]: mg.add_theme_constant_override("margin_" + m, 18)
	box.add_child(mg); body = VBoxContainer.new(); body.add_theme_constant_override("separation", 9); mg.add_child(body); call("_p_" + kind); await get_tree().process_frame
	if is_inside_tree(): var b := _first(body); if b: b.grab_focus()
func _first(n: Node) -> Control:
	for c in n.get_children():
		if c is BaseButton and not c.disabled: return c
		var r := _first(c); if r: return r
	return null
func close() -> void:
	if closing: return
	closing = true; Game.block(pid, false); if pl: pl.mirror = 0.0
	queue_free()
func go(k: String) -> void:
	kind = k; if pl: pl.mirror = 0.0
	_build()
func _input(e: InputEvent) -> void:
	if e.is_action_pressed("ui_cancel") or (e is InputEventKey and e.pressed and not e.echo and e.physical_keycode == KEY_TAB) or (e is InputEventJoypadButton and e.pressed and e.button_index in [JOY_BUTTON_START, JOY_BUTTON_BACK]):
		get_viewport().set_input_as_handled(); if kind in ["album", "settings"]: go("pause" if kind == "settings" else "notes")
		else: close()
# ---- little builders
func title(t: String, sub := "") -> void:
	var l := Label.new(); l.text = t; l.add_theme_font_override("font", Paper.font("hand")); l.add_theme_font_size_override("font_size", 38); body.add_child(l)
	if sub: note(sub)
func note(t: String, dim := 0.6, into: Node = null) -> Label: var l := Label.new(); l.text = t; l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART; l.modulate.a = dim; l.size_flags_horizontal = SIZE_EXPAND_FILL; l.add_theme_font_size_override("font_size", 16); (into if into else body).add_child(l); return l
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
	if ses.id != "garage": btn("Pack up and drive home", func(): ses.store(); close(); Game.prep(), null, Net.online and Net.my_pid() != 1)
	btn("Quit to title", func(): ses.store(); close(); Net.leave(); Game.menu())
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
		var b := Button.new(); b.custom_minimum_size = Vector2(248, 190); var im := Image.load_from_file(path); im.resize(480, 320); b.icon = ImageTexture.create_from_image(im); b.expand_icon = true; b.vertical_icon_alignment = VERTICAL_ALIGNMENT_TOP; b.icon_alignment = HORIZONTAL_ALIGNMENT_CENTER; b.text = ", ".join(q.poi).left(28) if q.poi else String(q.r).capitalize(); b.add_theme_font_size_override("font_size", 13); b.pressed.connect(_big.bind(path)); g.add_child(b)
func _big(path: String) -> void:
	var r := TextureRect.new(); r.texture = ImageTexture.create_from_image(Image.load_from_file(path)); r.set_anchors_and_offsets_preset(PRESET_FULL_RECT); r.expand_mode = TextureRect.EXPAND_IGNORE_SIZE; r.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED; var b := Button.new(); b.set_anchors_and_offsets_preset(PRESET_FULL_RECT); b.add_theme_stylebox_override("normal", StyleBoxFlat.new()); (b.get_theme_stylebox("normal") as StyleBoxFlat).bg_color = Color(0, 0, 0, 0.92); add_child(b); r.mouse_filter = MOUSE_FILTER_IGNORE; b.add_child(r); b.pressed.connect(b.queue_free); b.grab_focus()
func _p_settings() -> void: settings_into(self); btn("Back", go.bind("pause"))
static func settings_into(b: Board) -> void:
	b.title("Settings"); var v := b.scroll(); var tn := ["low", "medium", "high", "ultra"]; b.pick("Quality", ["Low", "Medium", "High", "Ultra"], tn.find(Settings.v.tier), func(i): Settings.set_opt("tier", tn[i]), v); b.note("Light bounce, scatter and trees change the next time a place loads.", 0.5, v)
	for q in [["Fullscreen", "fullscreen"], ["V-sync", "vsync"], ["Start in third person", "third"], ["Centre dot", "dot"], ["Action prompts", "verbs"], ["Invert look", "invert"]]: b.pick(q[0], ["Off", "On"], int(Settings.v[q[1]]), func(i): Settings.set_opt(q[1], i == 1), v)
	b.pick("Split screen", ["Side by side", "Stacked"], 0 if Settings.v.split == "side" else 1, func(i): Settings.set_opt("split", ["side", "stack"][i]), v)
	for q in [["Field of view", "fov", 60.0, 100.0], ["Mouse speed", "sens", 0.2, 3.0], ["Stick speed", "pad_sens", 0.3, 2.5], ["Head motion", "bob", 0.0, 1.0], ["Volume", "master", 0.0, 1.0], ["Ambience", "ambience", 0.0, 1.0], ["Effects", "effects", 0.0, 1.0]]: b.slide(q[0], q[2], q[3], Settings.v[q[1]], func(x): Settings.set_opt(q[1], x), v)
	var h := b.note("", 0.6, v); var s := "Controls\n"; for a in [["Move", "WASD", "Left stick"], ["Run / zoom in", "Shift", "L3"]]: s += "%s: %s  ·  %s\n" % a
	for a in ["interact", "alt", "jump", "crouch", "crawl", "use", "raise", "pack", "emote", "headlamp", "flashlight", "camera", "map", "view", "notes", "pause"]: s += "%s: %s  ·  %s\n" % [{"alt": "Second action", "jump": "Climb / jump", "use": "Shoot / draw", "raise": "Raise camera or plan", "pack": "Pack wheel (hold)", "emote": "Emote wheel (hold)", "view": "First / third person", "notes": "Field notes"}.get(a, a.capitalize()), Settings.label(a, false), Settings.label(a, true)]
	h.text = s
func _p_wardrobe() -> void:
	if pl.mirror < 0.5: pl.face_mirror()
	pl.set_hand("") if pl.hand else null; var i := Game.info(pid); var k: Dictionary = i.look; var l: Dictionary = i["load"]; title("Locker", "Clothes and what you wear. The pack is on the bench.")
	var v := scroll(); var set_l := func(key: String, x) -> void: var d: Dictionary = Game.info(pid).look.duplicate(true); d[key] = x; Game.edit(pid, "look", d); _weigh()
	var set_g := func(key: String, x: String) -> void: var d: Dictionary = Game.info(pid)["load"].duplicate(true); d[key] = x; Game.edit(pid, "load", d); _weigh()
	pick("Body", ["Masculine", "Feminine"], 0 if k.sex == "male" else 1, func(x): set_l.call("sex", ["male", "female"][x]), v); pick("Skin", ["1", "2", "3", "4", "5"], int(k.skin), func(x): set_l.call("skin", x), v); pick("Hair", ["Short", "Medium", "Tied back"], int(k.hair) % 3, func(x): set_l.call("hair", x), v); pick("Hair colour", ["Black", "Brown", "Fair", "Red", "Grey"], int(k.hair_col), func(x): set_l.call("hair_col", x), v)
	var os := ["jacket", "sweater", "workshirt"]; pick("Clothes", ["Field jacket", "Sweater", "Work shirt"], maxi(os.find(k.outfit), 0), func(x): set_l.call("outfit", os[x]); Sfx.ui("cloth"), v); pick("Colour", ["Plain", "Moss", "Rust", "Blue", "Charcoal", "Straw"], int(k.tint), func(x): set_l.call("tint", x), v)
	for s in [["Head", "hat", ["", "beanie", "hard_hat"]], ["Lamp", "lamp", ["", "headlamp"]], ["Face", "face", ["", "respirator"]], ["Feet", "feet", ["trainers", "boots"]], ["Hands", "hands", ["", "gloves"]]]: pick(s[0], s[2].map(func(g): return "%s, %.1f kg" % [Game.GEAR[g].name, Game.GEAR[g].kg] if g else "Nothing"), maxi(s[2].find(l.get(s[1], "")), 0), func(x): set_g.call(s[1], s[2][x]), v)
	slide("Turn", -3.0, 3.0, 0.0, func(x): pl.mirror_yaw = x, v); status = note("", 0.95); _weigh(); btn("Done", close)
func _weigh() -> void:
	var i := Game.info(pid); var kg := Game.weight(i["load"], i.look); var b := Game.pack_bulk(i["load"]); _say("%.1f kg carried, pack %d%% full. %s" % [kg, int(b / Game.PACK_ROOM * 100.0), feel(kg)])
static func feel(kg: float) -> String: return "Light on your feet." if kg < 6.0 else "Comfortable." if kg < 9.0 else "You'll feel the stairs." if kg < 13.0 else "Tiring, and rotten floors will notice." if kg < 17.0 else "Too much for an old house. Expect to go through something."
func _p_pack() -> void:
	title("The trunk" if ses.id != "garage" else "Your pack", "Everything you add, you carry. Everything you carry, the floor carries."); var v := scroll()
	for g in Game.GEAR: if Game.GEAR[g].slot == "pack": _gear_row(g, v)
	status = note("", 0.95); _weigh(); btn("Done", close)
func _gear_row(g: String, v: Node) -> void:
	var d: Dictionary = Game.GEAR[g]; var h := row(v); var n := Label.new(); n.custom_minimum_size.x = 26; h.add_child(n); var t := VBoxContainer.new(); t.size_flags_horizontal = SIZE_EXPAND_FILL; t.add_theme_constant_override("separation", 0); h.add_child(t); var a := Label.new(); a.text = "%s   %.2f kg" % [d.name, d.kg]; t.add_child(a); note(d.tip, 0.5, t).add_theme_font_size_override("font_size", 13)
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
func _p_corkboard() -> void:
	title("Corkboard", "Where to next, and who's coming."); var h := row(); h.size_flags_vertical = SIZE_EXPAND_FILL; var a := scroll(h); var guest := Net.online and Net.my_pid() != 1
	for i in Game.STAGES.size():
		var s: Dictionary = Game.STAGES[i]; var un: bool = Game.unlocked(i); var l := Label.new(); l.text = s.name; l.add_theme_font_override("font", Paper.font("hand")); l.add_theme_font_size_override("font_size", 27); a.add_child(l); note(s.place + "\n" + s.blurb, 0.65, a); var sv: Dictionary = Game.save_of(s.id)
		var t := "Drive out" if s.playable and un else "Not scouted yet" if un else "Finish the plan of the place before this one"; if s.playable and sv.get("_map", {}).get("rooms", {}).size() > 0: t = "Go back (%d rooms drawn)" % sv._map.rooms.size()
		btn(t if not guest else "Your partner drives", func(): close(); Game.depart(s.id), a, not (s.playable and un) or guest)
		if s.playable and not sv.is_empty() and not guest: btn("Start this place over", func(): _confirm(s.id), a)
	var b := scroll(h); var tl := Label.new(); tl.text = "Who's coming"; tl.add_theme_font_override("font", Paper.font("hand")); tl.add_theme_font_size_override("font_size", 27); b.add_child(tl); var names := []; for q in Net.roster: names.append(String(Net.roster[q].get("name", "?")))
	note("Here now: " + ", ".join(names), 0.9, b)
	if Net.online:
		if Net.my_pid() == 1: note("Your address on this network: %s\nOver the internet: %s" % [", ".join(_ips()), {"": "not opened", "?": "the router said no; forward UDP %d by hand" % Net.PORT}.get(Net.public_ip, "%s:%d" % [Net.public_ip, Net.PORT])], 0.8, b); btn("Ask the router to open a port", Net.map_port, b)
		btn("Go back to exploring alone", func(): Net.solo(), b)
	else:
		btn("Someone's on the couch with me" if Net.roster.size() < 2 else "Just me after all", func(): close(); (Net.couch() if Net.roster.size() < 2 else Net.solo()); Game.prep(), b); btn("Host for a friend online", func(): Net.host(), b); var e := LineEdit.new(); e.placeholder_text = "Friend's address, e.g. 192.168.1.20"; b.add_child(e); btn("Join them", func(): Net.browse(false); _say("Knocking..."); Net.join(e.text.strip_edges()) if e.text.strip_edges() else _say("Type an address first."), b)
		Net.browse(true); if not Net.lan_found.is_connected(_lan): Net.lan_found.connect(_lan)
		lan_box = VBoxContainer.new(); b.add_child(lan_box)
	status = note("", 0.9); btn("Step back", func(): Net.browse(false); close())
var lan_box: VBoxContainer
func _lan(l: Array) -> void:
	if not is_instance_valid(lan_box): return
	for c in lan_box.get_children(): c.queue_free()
	for q in l: btn("Join %s (%s)%s" % [q.name, q.ip, ", full" if q.full else ""], func(): Net.browse(false); Net.join(q.ip), lan_box, q.full)
static func _ips() -> Array: return Array(IP.get_local_addresses()).filter(func(i): return i.count(".") == 3 and not i.begins_with("127.") and not i.begins_with("169."))
func _confirm(i: String) -> void:
	for c in body.get_children(): c.queue_free()
	title("Start over?", "The plan, pins and everything you've opened here will be cleared. Photographs in your album stay."); btn("Keep it", go.bind("corkboard")).grab_focus(); btn("Clear it", func(): Game.p.stages.erase(i); Game.save_profile(); go("corkboard"))
