extends Node
## User options, quality tiers and the input map. Saved to user://settings.json.
signal changed
const PATH := "user://settings.json"
## Tiers are ordered so a console target is just a default: Switch 2 -> low, Series S -> medium, PS5 / Series X -> high.
const TIERS := {
	"low": {"scale": 0.6, "gi": false, "fogvol": false, "ssao": 1, "shadow": 2048, "scatter": 0.35, "window_lights": 0, "msaa": 0, "taa": false, "trees": 0.5, "sdf": false},
	"medium": {"scale": 0.67, "gi": true, "fogvol": true, "ssao": 1, "shadow": 2048, "scatter": 0.6, "window_lights": 6, "msaa": 0, "taa": false, "trees": 0.75, "sdf": false},
	"high": {"scale": 0.77, "gi": true, "fogvol": true, "ssao": 2, "shadow": 4096, "scatter": 1.0, "window_lights": 10, "msaa": 0, "taa": false, "trees": 1.0, "sdf": false},
	"ultra": {"scale": 1.0, "gi": true, "fogvol": true, "ssao": 3, "shadow": 8192, "scatter": 1.3, "window_lights": 14, "msaa": 0, "taa": true, "trees": 1.0, "sdf": true},
}
var v := {"tier": "high", "fov": 78.0, "sens": 1.0, "pad_sens": 1.0, "invert": false, "bob": 1.0, "dot": true, "verbs": true, "master": 0.9, "ambience": 0.8, "effects": 1.0, "fullscreen": false, "vsync": true, "split": "side", "third": false, "hold_crouch": false}
## action -> [keys], [mouse buttons], [pad buttons], pad axis (or -1)
const ACT := {
	"interact": [[KEY_E], [], [JOY_BUTTON_X], -1], "alt": [[KEY_R], [], [JOY_BUTTON_Y], -1], "jump": [[KEY_SPACE], [], [JOY_BUTTON_A], -1], "crouch": [[KEY_C], [], [JOY_BUTTON_B], -1], "crawl": [[KEY_Z, KEY_CTRL], [], [], -1],
	"sprint": [[KEY_SHIFT], [], [JOY_BUTTON_LEFT_STICK], -1], "use": [[], [MOUSE_BUTTON_LEFT], [], JOY_AXIS_TRIGGER_RIGHT], "raise": [[], [MOUSE_BUTTON_RIGHT], [], JOY_AXIS_TRIGGER_LEFT],
	"pack": [[KEY_Q], [], [JOY_BUTTON_LEFT_SHOULDER], -1], "emote": [[KEY_T], [MOUSE_BUTTON_MIDDLE], [JOY_BUTTON_RIGHT_SHOULDER], -1], "view": [[KEY_V], [], [JOY_BUTTON_RIGHT_STICK], -1],
	"headlamp": [[KEY_L], [], [JOY_BUTTON_DPAD_UP], -1], "flashlight": [[KEY_F, KEY_1], [], [JOY_BUTTON_DPAD_LEFT], -1], "camera": [[KEY_2], [], [JOY_BUTTON_DPAD_RIGHT], -1], "map": [[KEY_3, KEY_M], [], [JOY_BUTTON_DPAD_DOWN], -1],
	"pause": [[KEY_ESCAPE], [], [JOY_BUTTON_START], -1], "notes": [[KEY_TAB], [], [JOY_BUTTON_BACK], -1], "zoom_in": [[KEY_EQUAL], [MOUSE_BUTTON_WHEEL_UP], [], -1], "zoom_out": [[KEY_MINUS], [MOUSE_BUTTON_WHEEL_DOWN], [], -1],
}
const PAD_NAMES := {JOY_BUTTON_A: "A", JOY_BUTTON_B: "B", JOY_BUTTON_X: "X", JOY_BUTTON_Y: "Y", JOY_BUTTON_LEFT_SHOULDER: "LB", JOY_BUTTON_RIGHT_SHOULDER: "RB", JOY_BUTTON_DPAD_UP: "D-pad up", JOY_BUTTON_DPAD_DOWN: "D-pad down", JOY_BUTTON_DPAD_LEFT: "D-pad left", JOY_BUTTON_DPAD_RIGHT: "D-pad right", JOY_BUTTON_START: "Menu", JOY_BUTTON_BACK: "View", JOY_BUTTON_LEFT_STICK: "L3", JOY_BUTTON_RIGHT_STICK: "R3"}
func _ready() -> void:
	process_mode = PROCESS_MODE_ALWAYS
	if FileAccess.file_exists(PATH):
		var d = JSON.parse_string(FileAccess.get_file_as_string(PATH)); if d is Dictionary: v.merge(d, true)
	for b in ["Ambience", "Effects", "Room"]:
		if AudioServer.get_bus_index(b) < 0: AudioServer.add_bus(); AudioServer.set_bus_name(AudioServer.bus_count - 1, b)
	AudioServer.set_bus_send(AudioServer.get_bus_index("Room"), "Effects")
	var rv := AudioEffectReverb.new(); rv.room_size = 0.45; rv.wet = 0.18; rv.dry = 1.0; rv.damping = 0.6; AudioServer.add_bus_effect(AudioServer.get_bus_index("Room"), rv)
	apply()
func tier() -> Dictionary: return TIERS.get(v.tier, TIERS.high)
func set_opt(k: String, x) -> void: v[k] = x; save(); apply()
func save() -> void:
	var f := FileAccess.open(PATH, FileAccess.WRITE); if f: f.store_string(JSON.stringify(v, " "))
func apply() -> void:
	AudioServer.set_bus_volume_db(0, linear_to_db(maxf(v.master, 0.0001))); AudioServer.set_bus_volume_db(AudioServer.get_bus_index("Ambience"), linear_to_db(maxf(v.ambience, 0.0001))); AudioServer.set_bus_volume_db(AudioServer.get_bus_index("Effects"), linear_to_db(maxf(v.effects, 0.0001)))
	if DisplayServer.get_name() != "headless":
		if not OS.has_feature("editor") or DisplayServer.window_get_mode() != DisplayServer.WINDOW_MODE_MAXIMIZED: DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_FULLSCREEN if v.fullscreen else DisplayServer.WINDOW_MODE_WINDOWED)
		DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_ENABLED if v.vsync else DisplayServer.VSYNC_DISABLED)
	RenderingServer.directional_shadow_atlas_set_size(tier().shadow, true); changed.emit()
## Applies the tier to one viewport (the root, or each half of a split screen).
func apply_viewport(vp: Viewport, share := 1.0) -> void:
	var t := tier(); var up := Viewport.SCALING_3D_MODE_METALFX_TEMPORAL if RenderingServer.get_current_rendering_driver_name() == "metal" else Viewport.SCALING_3D_MODE_FSR2
	vp.scaling_3d_mode = up if t.scale < 1.0 else Viewport.SCALING_3D_MODE_BILINEAR; vp.scaling_3d_scale = t.scale * share; vp.use_taa = t.taa and t.scale >= 1.0
	vp.positional_shadow_atlas_size = t.shadow; vp.mesh_lod_threshold = 1.0 if t.scatter >= 1.0 else 2.0
func label(action: String, pad: bool) -> String:
	var a: Array = ACT[action]
	if pad:
		if a[2]: return PAD_NAMES.get(a[2][0], "?")
		return "RT" if a[3] == JOY_AXIS_TRIGGER_RIGHT else "LT" if a[3] == JOY_AXIS_TRIGGER_LEFT else "B (hold)" if action == "crawl" else "-"
	if a[0]: return OS.get_keycode_string(a[0][0])
	return {MOUSE_BUTTON_LEFT: "Left mouse", MOUSE_BUTTON_RIGHT: "Right mouse", MOUSE_BUTTON_MIDDLE: "Middle mouse", MOUSE_BUTTON_WHEEL_UP: "Wheel up", MOUSE_BUTTON_WHEEL_DOWN: "Wheel down"}.get(a[1][0], "?")
