extends Node
## User options, quality tiers and the input map. Saved to user://settings.json.
signal changed
signal device_changed
const PATH := "user://settings.json"
## Tiers are ordered so a console target is just a default: Switch 2 -> low, Series S -> medium, PS5 / Series X -> high.
const TIERS := {
	"low": {"haze": 64, "scale": 0.6, "relief": 0, "gi": false, "fogvol": false, "ssao": 1, "shadow": 2048, "scatter": 0.35, "window_lights": 0, "area": false, "msaa": 0, "taa": false, "trees": 0.5, "sdf": false},
	"medium": {"haze": 96, "scale": 0.59, "relief": 10, "gi": true, "fogvol": true, "ssao": 1, "shadow": 2048, "scatter": 0.6, "window_lights": 4, "area": false, "msaa": 0, "taa": false, "trees": 0.6, "sdf": false},
	"high": {"haze": 128, "scale": 0.77, "relief": 18, "gi": true, "fogvol": true, "ssao": 2, "shadow": 4096, "scatter": 1.0, "window_lights": 8, "area": false, "msaa": 0, "taa": false, "trees": 1.0, "sdf": false},
	"ultra": {"haze": 160, "scale": 1.0, "relief": 32, "gi": true, "fogvol": true, "ssao": 3, "shadow": 8192, "scatter": 1.3, "window_lights": 10, "area": true, "msaa": 0, "taa": true, "trees": 1.0, "sdf": true},
}
var pad_active := false        # the last thing touched was a controller
var pad_style := "xbox"        # whose buttons to draw: xbox, ps, switch
var v := {"tier": "high", "hfov": 86.0, "sens": 1.0, "pad_sens": 1.0, "invert": false, "bob": 1.0, "dot": true, "verbs": true, "master": 0.9, "ambience": 0.8, "effects": 1.0, "fullscreen": false, "vsync": true, "split": "side", "third": false, "hold_crouch": false, "music": 0.7}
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
	process_mode = PROCESS_MODE_ALWAYS; _menu_buttons(); Input.joy_connection_changed.connect(func(_a: int, _b: bool) -> void: _style())
	_style()
	if FileAccess.file_exists(PATH):
		var d = JSON.parse_string(FileAccess.get_file_as_string(PATH)); if d is Dictionary: v.merge(d, true)
	for b in ["Ambience", "Effects", "Room", "Music"]:
		if AudioServer.get_bus_index(b) < 0: AudioServer.add_bus(); AudioServer.set_bus_name(AudioServer.bus_count - 1, b)
	AudioServer.set_bus_send(AudioServer.get_bus_index("Room"), "Effects")
	var rv := AudioEffectReverb.new(); rv.room_size = 0.45; rv.wet = 0.18; rv.dry = 1.0; rv.damping = 0.6; AudioServer.add_bus_effect(AudioServer.get_bus_index("Room"), rv)
	apply()
## the engine ships accept and cancel without controller buttons
func _menu_buttons() -> void:
	for q in [["ui_accept", JOY_BUTTON_A], ["ui_cancel", JOY_BUTTON_B]]:
		var e := InputEventJoypadButton.new(); e.device = -1; e.button_index = q[1]
		if not InputMap.action_has_event(q[0], e): InputMap.action_add_event(q[0], e)
func _style() -> void:
	var l := Input.get_connected_joypads()
	if l: pad_style = Glyph.style_of(Input.get_joy_name(l[0]))
func _input(e: InputEvent) -> void:
	var was := pad_active
	if e is InputEventJoypadButton and e.pressed: pad_active = true; pad_style = Glyph.style_of(Input.get_joy_name(e.device))
	elif e is InputEventJoypadMotion and absf(e.axis_value) > 0.4: pad_active = true
	elif (e is InputEventKey or e is InputEventMouseButton) and e.is_pressed(): pad_active = false
	elif e is InputEventMouseMotion and e.relative.length() > 6.0: pad_active = false
	if was != pad_active: device_changed.emit()
## vertical angle for a camera, from the horizontal one people expect to set
func vfov() -> float: return rad_to_deg(2.0 * atan(tan(deg_to_rad(float(v.hfov)) * 0.5) / 1.7778))
func tier() -> Dictionary: return TIERS.get(v.tier, TIERS.high)
func set_opt(k: String, x) -> void: v[k] = x; save(); apply()
func save() -> void:
	var f := FileAccess.open(PATH, FileAccess.WRITE); if f: f.store_string(JSON.stringify(v, " "))
func apply() -> void:
	AudioServer.set_bus_volume_db(0, linear_to_db(maxf(v.master, 0.0001))); AudioServer.set_bus_volume_db(AudioServer.get_bus_index("Ambience"), linear_to_db(maxf(v.ambience, 0.0001))); AudioServer.set_bus_volume_db(AudioServer.get_bus_index("Effects"), linear_to_db(maxf(v.effects, 0.0001))); AudioServer.set_bus_volume_db(AudioServer.get_bus_index("Music"), linear_to_db(maxf(v.music, 0.0001)))
	if DisplayServer.get_name() != "headless":
		if not OS.has_feature("editor") or DisplayServer.window_get_mode() != DisplayServer.WINDOW_MODE_MAXIMIZED: DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_FULLSCREEN if v.fullscreen else DisplayServer.WINDOW_MODE_WINDOWED)
		DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_ENABLED if v.vsync else DisplayServer.VSYNC_DISABLED)
	RenderingServer.global_shader_parameter_set("relief_steps", int(tier().relief)); RenderingServer.directional_shadow_atlas_set_size(tier().shadow, true); var hi: bool = v.tier == "ultra"; RenderingServer.voxel_gi_set_quality(RenderingServer.VOXEL_GI_QUALITY_HIGH if hi else RenderingServer.VOXEL_GI_QUALITY_LOW)
	Mats.bend_glass(v.tier != "low")
	RenderingServer.environment_set_volumetric_fog_volume_size(int(tier().haze), 80)
	RenderingServer.positional_soft_shadow_filter_set_quality({"low": RenderingServer.SHADOW_QUALITY_HARD, "medium": RenderingServer.SHADOW_QUALITY_SOFT_LOW, "high": RenderingServer.SHADOW_QUALITY_SOFT_LOW}.get(v.tier, RenderingServer.SHADOW_QUALITY_SOFT_MEDIUM)); changed.emit()
## Applies the tier to one viewport (the root, or each half of a split screen).
func apply_viewport(vp: Viewport, share := 1.0) -> void:
	var t := tier(); var up := Viewport.SCALING_3D_MODE_METALFX_TEMPORAL if RenderingServer.get_current_rendering_driver_name() == "metal" else Viewport.SCALING_3D_MODE_FSR2
	vp.scaling_3d_mode = up if t.scale < 1.0 else Viewport.SCALING_3D_MODE_BILINEAR; vp.scaling_3d_scale = t.scale * share; vp.use_taa = t.taa and t.scale >= 1.0
	vp.positional_shadow_atlas_size = t.shadow; vp.positional_shadow_atlas_quad_0 = Viewport.SHADOW_ATLAS_QUADRANT_SUBDIV_1; vp.positional_shadow_atlas_quad_1 = Viewport.SHADOW_ATLAS_QUADRANT_SUBDIV_1; vp.positional_shadow_atlas_quad_2 = Viewport.SHADOW_ATLAS_QUADRANT_SUBDIV_4; vp.positional_shadow_atlas_quad_3 = Viewport.SHADOW_ATLAS_QUADRANT_SUBDIV_16;      # a beam this wide needs a whole quarter to itself, or its shadows come out in steps
	vp.mesh_lod_threshold = 1.0 if t.scatter >= 1.0 else 2.0
func label(action: String, pad: bool) -> String:
	var a: Array = ACT[action]
	if pad:
		var fi: int = Glyph.FACE_BTN.find(a[2][0]) if a[2] else 1 if action == "crawl" else -1; var sh: Array = Glyph.SHOULDER[pad_style]
		if fi >= 0:
			var n: String = Glyph.FACE[pad_style][fi][0]; n = {"cross": "Cross", "circle": "Circle", "square": "Square", "tri": "Triangle"}.get(n, n); return n if action != "crawl" else n + " (hold)"
		if action in ["pack", "zoom_out"]: return sh[0]
		if action in ["emote", "zoom_in"]: return sh[1]
		if a[2]: return PAD_NAMES.get(a[2][0], "?")
		return sh[3] if a[3] == JOY_AXIS_TRIGGER_RIGHT else sh[2] if a[3] == JOY_AXIS_TRIGGER_LEFT else "-"
	if a[0]: return OS.get_keycode_string(a[0][0])
	return {MOUSE_BUTTON_LEFT: "Left mouse", MOUSE_BUTTON_RIGHT: "Right mouse", MOUSE_BUTTON_MIDDLE: "Middle mouse", MOUSE_BUTTON_WHEEL_UP: "Wheel up", MOUSE_BUTTON_WHEEL_DOWN: "Wheel down"}.get(a[1][0], "?")
