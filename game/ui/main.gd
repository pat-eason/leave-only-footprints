extends Control
## Title screen over a slow drift across a photograph of the house.
var pic: TextureRect
var t := 0.0
var menu: VBoxContainer
var msg: Label
var sett: Board
func _ready() -> void:
	theme = Board.make_theme(); Net.solo(); Game.scene = self; Game.in_stage = false; Game.mouse(); var bg := ColorRect.new(); bg.color = Color(0.03, 0.03, 0.028); bg.set_anchors_and_offsets_preset(PRESET_FULL_RECT); add_child(bg)
	if ResourceLoader.exists("res://ui/title.jpg"): pic = TextureRect.new(); pic.texture = load("res://ui/title.jpg"); pic.set_anchors_and_offsets_preset(PRESET_FULL_RECT); pic.expand_mode = TextureRect.EXPAND_IGNORE_SIZE; pic.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED; add_child(pic)
	var gr := TextureRect.new(); var gt := GradientTexture2D.new(); var g := Gradient.new(); g.set_color(0, Color(0.01, 0.01, 0.01, 0.85)); g.set_color(1, Color(0.01, 0.01, 0.01, 0.0)); gt.gradient = g; gt.fill_to = Vector2(0.62, 0); gr.texture = gt; gr.set_anchors_and_offsets_preset(PRESET_FULL_RECT); gr.expand_mode = TextureRect.EXPAND_IGNORE_SIZE; add_child(gr)
	menu = VBoxContainer.new(); menu.position = Vector2(90, 200); menu.custom_minimum_size.x = 380; menu.add_theme_constant_override("separation", 10); add_child(menu); Net.failed.connect(func(w): msg.text = w); Sfx.beds({"amb_outside": 0.8}); _main()
func _clear() -> void: for c in menu.get_children(): menu.remove_child(c); c.queue_free()
func _btn(s: String, f: Callable, off := false) -> Button: var b := Button.new(); b.text = s; b.alignment = HORIZONTAL_ALIGNMENT_LEFT; b.disabled = off; b.pressed.connect(func(): Sfx.ui("dial_click", -12.0); f.call()); menu.add_child(b); return b
func _main() -> void:
	_clear(); var l := Label.new(); l.text = "Leave Only\nFootprints"; l.add_theme_font_override("font", Paper.font("hand")); l.add_theme_font_size_override("font_size", 76); l.add_theme_constant_override("line_spacing", -14); menu.add_child(l); var s := Label.new(); s.text = "An exploration for one or two"; s.modulate.a = 0.65; menu.add_child(s)
	_btn("Explore alone", func(): Net.solo(); Game.prep()).grab_focus(); _btn("Two on this screen", func(): Net.couch(); Game.prep()); _btn("Host online", func(): if Net.host() == OK: Game.prep()); _btn("Join a friend", _join); _btn("Quit", func(): get_tree().quit()); msg = Label.new(); msg.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART; menu.add_child(msg)
func _join() -> void:
	_clear(); var l := Label.new(); l.text = "Join a friend"; l.add_theme_font_override("font", Paper.font("hand")); l.add_theme_font_size_override("font_size", 48); menu.add_child(l); var e := LineEdit.new(); e.placeholder_text = "Address, e.g. 192.168.1.20"; menu.add_child(e); _btn("Join", func(): if e.text.strip_edges(): Net.browse(false); msg.text = "Knocking..."; Net.join(e.text.strip_edges())); var lan := VBoxContainer.new(); menu.add_child(lan); msg = Label.new(); msg.text = "Looking for games on this network..."; msg.modulate.a = 0.6; menu.add_child(msg); _btn("Back", func(): Net.browse(false); _main()); Net.browse(true); e.grab_focus()
	Net.lan_found.connect(func(q: Array):
		if not is_instance_valid(lan): return
		for c in lan.get_children(): c.queue_free()
		for g in q: var b := Button.new(); b.text = "%s  (%s)%s" % [g.name, g.ip, ", full" if g.full else ""]; b.disabled = g.full; b.pressed.connect(func(): Net.browse(false); Net.join(g.ip)); lan.add_child(b))
func _process(dt: float) -> void:
	t += dt; if pic: pic.pivot_offset = size * Vector2(0.62, 0.45); pic.scale = Vector2.ONE * (1.06 + 0.04 * sin(t * 0.05))
