class_name PInput
extends RefCounted
## Input for one local player. device: ALL = keyboard/mouse plus any pad (solo), KBM = keyboard/mouse only, >=0 = that pad only.
const ALL := -2
const KBM := -1
var device := ALL
var now := {}
var was := {}
var held := {}          # seconds each action has been down
var mouse := Vector2.ZERO
var pad_last := false   # which glyphs to show
var fake := {}          # tests drive the player through this: {"move": Vector2, "look": Vector2, "<action>": bool}
var wheel := {}
var mute := {}          # held when a menu closed: ignored until let go
func _pads() -> Array: return Input.get_connected_joypads() if device == ALL else ([device] if device >= 0 else [])
func event(e: InputEvent) -> void:
	if device > KBM: return
	if e is InputEventMouseMotion: mouse += e.relative
	elif e is InputEventMouseButton and e.pressed and e.button_index in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN]: wheel[e.button_index] = true
func poll(dt: float) -> void:
	was = now; now = {}
	for a in Settings.ACT:
		var d: Array = Settings.ACT[a]; var on: bool = fake.get(a, false)
		if device <= KBM:
			for k in d[0]: on = on or Input.is_physical_key_pressed(k)
			for m in d[1]: on = on or Input.is_mouse_button_pressed(m) or wheel.has(m)
		for p in _pads():
			for b in d[2]: if Input.is_joy_button_pressed(p, b): on = true
			if d[3] >= 0 and Input.get_joy_axis(p, d[3]) > 0.4: on = true
		if mute.has(a):
			if on: on = false
			else: mute.erase(a)
		now[a] = on; held[a] = held.get(a, 0.0) + dt if on else 0.0
	wheel.clear()
	pad_last = true if device >= 0 else false if device == KBM else Settings.pad_active
func swallow() -> void:
	for a in now: if now[a]: mute[a] = true; now[a] = false
func down(a: String) -> bool: return now.get(a, false)
func just(a: String) -> bool: return now.get(a, false) and not was.get(a, false)
func up(a: String) -> bool: return was.get(a, false) and not now.get(a, false)
func _stick(p: int, ax: int, ay: int) -> Vector2:
	var s := Vector2(Input.get_joy_axis(p, ax), Input.get_joy_axis(p, ay)); var l := s.length(); return s / l * minf((l - 0.16) / 0.80, 1.0) if l > 0.16 else Vector2.ZERO
func move() -> Vector2:
	var m: Vector2 = fake.get("move", Vector2.ZERO)
	if device <= KBM: m += Vector2(float(Input.is_physical_key_pressed(KEY_D)) - float(Input.is_physical_key_pressed(KEY_A)), float(Input.is_physical_key_pressed(KEY_S)) - float(Input.is_physical_key_pressed(KEY_W)))
	for p in _pads(): var s := _stick(p, JOY_AXIS_LEFT_X, JOY_AXIS_LEFT_Y); m += s
	return m.limit_length(1.0)
## radians this frame
func look(dt: float) -> Vector2:
	var l: Vector2 = mouse * 0.0022 * float(Settings.v.sens) + fake.get("look", Vector2.ZERO); mouse = Vector2.ZERO
	for p in _pads(): var s := _stick(p, JOY_AXIS_RIGHT_X, JOY_AXIS_RIGHT_Y); l += s * s.length() * dt * 3.0 * float(Settings.v.pad_sens)
	if Settings.v.invert: l.y = -l.y
	return l
## raw direction for radial menus / cursors
func aim(dt: float) -> Vector2:
	var l := mouse * 0.012; mouse = Vector2.ZERO
	for p in _pads(): l += _stick(p, JOY_AXIS_RIGHT_X, JOY_AXIS_RIGHT_Y) * dt * 14.0 + _stick(p, JOY_AXIS_LEFT_X, JOY_AXIS_LEFT_Y) * dt * 14.0
	return l + fake.get("aim", Vector2.ZERO)
func rumble(lo: float, hi: float, t: float) -> void:
	if pad_last: for p in _pads(): Input.start_joy_vibration(p, lo, hi, t)
func glyph(a: String) -> String: return Settings.label(a, pad_last)
