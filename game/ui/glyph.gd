class_name Glyph
## Draws the button or key for an action the way it looks on whatever the player is holding.
const CREAM := Color(0.93, 0.90, 0.82)
const DARK := Color(0.045, 0.045, 0.045)
## bottom, right, left, top face buttons
const FACE := {
	"xbox": [["A", Color(0.42, 0.75, 0.30)], ["B", Color(0.86, 0.27, 0.22)], ["X", Color(0.25, 0.52, 0.90)], ["Y", Color(0.93, 0.75, 0.20)]],
	"switch": [["B", CREAM], ["A", CREAM], ["Y", CREAM], ["X", CREAM]],
	"ps": [["cross", Color(0.55, 0.70, 0.95)], ["circle", Color(0.92, 0.42, 0.40)], ["square", Color(0.88, 0.58, 0.80)], ["tri", Color(0.45, 0.80, 0.66)]],
}
const SHOULDER := {"xbox": ["LB", "RB", "LT", "RT"], "ps": ["L1", "R1", "L2", "R2"], "switch": ["L", "R", "ZL", "ZR"]}
const FACE_BTN := [JOY_BUTTON_A, JOY_BUTTON_B, JOY_BUTTON_X, JOY_BUTTON_Y]
const DPAD := [JOY_BUTTON_DPAD_UP, JOY_BUTTON_DPAD_RIGHT, JOY_BUTTON_DPAD_DOWN, JOY_BUTTON_DPAD_LEFT]

static func style_of(joy_name: String) -> String:
	var n := joy_name.to_lower()
	for k in ["playstation", "dualsense", "dualshock", "ps4", "ps5", "sony"]:
		if k in n: return "ps"
	for k in ["nintendo", "switch", "joy-con", "joycon"]:
		if k in n: return "switch"
	return "xbox"

## width the glyph will take at height h
static func width(action: String, pad: bool, h: float) -> float:
	if pad: return h * (1.35 if _is_shoulder(action) else 1.0)
	if _mouse(action) > 0: return h * 0.8
	var f := ThemeDB.fallback_font
	return maxf(h, f.get_string_size(_key(action), HORIZONTAL_ALIGNMENT_LEFT, -1, int(h * 0.58)).x + h * 0.6)

## draws centred vertically on `at.y`, left edge at `at.x`; returns the width used
static func draw(ci: CanvasItem, action: String, pad: bool, at: Vector2, h := 30.0, a := 1.0) -> float:
	var w := width(action, pad, h)
	var c := at + Vector2(w * 0.5, 0.0)
	if pad: _pad(ci, action, c, w, h, a)
	elif _mouse(action) > 0: _draw_mouse(ci, _mouse(action), c, h, a)
	else: _draw_key(ci, _key(action), c, w, h, a)
	return w

static func _pad_button(action: String) -> int:
	if action == "crawl": return JOY_BUTTON_B
	if action == "ui_accept": return JOY_BUTTON_A
	if action == "ui_cancel": return JOY_BUTTON_B
	if action == "zoom_in": return JOY_BUTTON_RIGHT_SHOULDER
	if action == "zoom_out": return JOY_BUTTON_LEFT_SHOULDER
	if not Settings.ACT.has(action): return -1
	var l: Array = Settings.ACT[action][2]
	return l[0] if l else -1

static func _axis(action: String) -> int: return Settings.ACT[action][3] if Settings.ACT.has(action) else -1
static func _is_shoulder(action: String) -> bool: return _axis(action) >= 0 or _pad_button(action) in [JOY_BUTTON_LEFT_SHOULDER, JOY_BUTTON_RIGHT_SHOULDER]

static func _key(action: String) -> String:
	if action == "ui_accept": return "Enter"
	if action == "ui_cancel": return "Esc"
	var k: String = Settings.label(action, false)
	return {"Escape": "Esc"}.get(k, k)

## 0 not a mouse button, 1 left, 2 right, 3 wheel
static func _mouse(action: String) -> int:
	if not Settings.ACT.has(action) or Settings.ACT[action][1].is_empty(): return 0
	if action in ["zoom_in", "zoom_out"]: return 3
	if Settings.ACT[action][0]: return 0
	return {MOUSE_BUTTON_LEFT: 1, MOUSE_BUTTON_RIGHT: 2}.get(Settings.ACT[action][1][0], 3)

static func _text(ci: CanvasItem, t: String, c: Vector2, sz: float, col: Color) -> void:
	var f := ThemeDB.fallback_font
	var s := int(sz)
	var w := f.get_string_size(t, HORIZONTAL_ALIGNMENT_LEFT, -1, s).x
	ci.draw_string(f, c + Vector2(-w * 0.5, s * 0.36), t, HORIZONTAL_ALIGNMENT_LEFT, -1, s, col)

static func _box(ci: CanvasItem, r: Rect2, rad: float, bg: Color, bd: Color) -> void:
	var s := StyleBoxFlat.new()
	s.bg_color = bg; s.border_color = bd; s.set_border_width_all(2); s.set_corner_radius_all(int(rad)); s.anti_aliasing = true
	ci.draw_style_box(s, r)

static func _pad(ci: CanvasItem, action: String, c: Vector2, w: float, h: float, a: float) -> void:
	var st: String = Settings.pad_style
	var b := _pad_button(action)
	var r := h * 0.5
	if _is_shoulder(action):
		var i := 3 if _axis(action) == JOY_AXIS_TRIGGER_RIGHT else 2 if _axis(action) == JOY_AXIS_TRIGGER_LEFT else 1 if b == JOY_BUTTON_RIGHT_SHOULDER else 0
		_box(ci, Rect2(c - Vector2(w, h) * 0.5, Vector2(w, h)), h * 0.3, Color(DARK, 0.85 * a), Color(CREAM, 0.8 * a))
		_text(ci, SHOULDER[st][i], c, h * 0.52, Color(CREAM, a))
		return
	if b in FACE_BTN:
		var f: Array = FACE[st][FACE_BTN.find(b)]
		var col := Color(f[1], a)
		ci.draw_circle(c, r, Color(DARK, 0.88 * a), true, -1, true)
		ci.draw_arc(c, r - 1.0, 0, TAU, 40, col, 2.0, true)
		var q := r * 0.46
		match f[0]:
			"cross":
				ci.draw_line(c - Vector2(q, q), c + Vector2(q, q), col, 2.5, true)
				ci.draw_line(c + Vector2(-q, q), c + Vector2(q, -q), col, 2.5, true)
			"circle": ci.draw_arc(c, q * 1.1, 0, TAU, 28, col, 2.5, true)
			"square": ci.draw_rect(Rect2(c - Vector2(q, q) * 0.95, Vector2(q, q) * 1.9), col, false, 2.5)
			"tri": ci.draw_polyline(PackedVector2Array([c + Vector2(0, -q * 1.15), c + Vector2(q * 1.1, q * 0.75), c + Vector2(-q * 1.1, q * 0.75), c + Vector2(0, -q * 1.15)]), col, 2.5, true)
			_: _text(ci, f[0], c, h * 0.62, col)
		return
	if b in DPAD:
		var on := DPAD.find(b)
		var t := h * 0.155
		for k in [[t + 3.5, Color(DARK, 0.88 * a)], [t + 1.8, Color(CREAM, 0.75 * a)], [t, Color(DARK, a)]]:      # the whole cross, outlined, so it reads on any background
			var L: float = h * 0.31 + k[0]; ci.draw_rect(Rect2(c - Vector2(k[0], L), Vector2(k[0], L) * 2.0), k[1]); ci.draw_rect(Rect2(c - Vector2(L, k[0]), Vector2(L, k[0]) * 2.0), k[1])
		for i in 4:
			var d := Vector2.UP.rotated(i * PI * 0.5)
			var q := c + d * h * 0.29
			ci.draw_rect(Rect2(q - Vector2(t, t), Vector2(t, t) * 2.0), Color(CREAM, a) if i == on else Color(CREAM, 0.0))
		return
	if b in [JOY_BUTTON_LEFT_STICK, JOY_BUTTON_RIGHT_STICK]:
		ci.draw_circle(c, r, Color(DARK, 0.88 * a), true, -1, true)
		ci.draw_arc(c, r - 1.0, 0, TAU, 40, Color(CREAM, 0.8 * a), 2.0, true)
		ci.draw_circle(c, r * 0.62, Color(CREAM, 0.18 * a), true, -1, true)
		_text(ci, "L" if b == JOY_BUTTON_LEFT_STICK else "R", c, h * 0.5, Color(CREAM, a))
		return
	# menu and view buttons
	ci.draw_circle(c, r, Color(DARK, 0.88 * a), true, -1, true)
	ci.draw_arc(c, r - 1.0, 0, TAU, 40, Color(CREAM, 0.8 * a), 2.0, true)
	if b == JOY_BUTTON_START:
		for i in 3: ci.draw_line(c + Vector2(-r * 0.4, (i - 1) * r * 0.32), c + Vector2(r * 0.4, (i - 1) * r * 0.32), Color(CREAM, a), 2.0, true)
	else:
		ci.draw_rect(Rect2(c + Vector2(-r * 0.45, -r * 0.4), Vector2(r * 0.55, r * 0.5)), Color(CREAM, a), false, 1.5)
		ci.draw_rect(Rect2(c + Vector2(-r * 0.1, -r * 0.1), Vector2(r * 0.55, r * 0.5)), Color(CREAM, a), false, 1.5)

static func _draw_key(ci: CanvasItem, t: String, c: Vector2, w: float, h: float, a: float) -> void:
	_box(ci, Rect2(c - Vector2(w, h) * 0.5, Vector2(w, h)), h * 0.2, Color(DARK, 0.88 * a), Color(CREAM, 0.75 * a))
	_text(ci, t, c, h * 0.56, Color(CREAM, a))

static func _draw_mouse(ci: CanvasItem, btn: int, c: Vector2, h: float, a: float) -> void:
	var w := h * 0.66
	_box(ci, Rect2(c - Vector2(w, h) * 0.5, Vector2(w, h)), w * 0.48, Color(DARK, 0.88 * a), Color(CREAM, 0.8 * a))
	var col := Color(CREAM, a)
	if btn == 3:
		ci.draw_rect(Rect2(c + Vector2(-w * 0.09, -h * 0.34), Vector2(w * 0.18, h * 0.28)), col)
	else:
		var x := -w * 0.40 if btn == 1 else w * 0.06
		_box(ci, Rect2(c + Vector2(x, -h * 0.40), Vector2(w * 0.34, h * 0.34)), 3.0, col, col)
	ci.draw_line(c + Vector2(-w * 0.45, -h * 0.02), c + Vector2(w * 0.45, -h * 0.02), Color(CREAM, 0.5 * a), 1.5)
