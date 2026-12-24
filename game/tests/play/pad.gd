## drives the player with real controller events, no fake input
static func ev(t, b: int, on: bool) -> void: var e := InputEventJoypadButton.new(); e.device = 0; e.button_index = b as JoyButton; e.pressed = on; e.pressure = 1.0 if on else 0.0; Input.parse_input_event(e); await t.wait(.08)
static func ax(t, a: int, v: float) -> void: var e := InputEventJoypadMotion.new(); e.device = 0; e.axis = a as JoyAxis; e.axis_value = v; Input.parse_input_event(e); await t.wait(.02)
static func press(t, b: int) -> void: await ev(t, b, true); await ev(t, b, false); await t.wait(.1)
static func run(t) -> void:
	for a in Settings.ACT:
		var q: Array = Settings.ACT[a]; t.check((q[2] is Array and not q[2].is_empty()) or int(q[3]) >= 0 or a in ["crawl", "zoom_in", "zoom_out"], "%s is on the pad%s" % [a, " (hold B)" if a == "crawl" else " (L3 / B, or stick)" if a.begins_with("zoom") else ""])
	await t.start("ashby"); var p: Player = t.p(); t.ses.bots.clear(); p.inp = PInput.new(); p.inp.device = 0; await t.put(8.6, .05, 11.8); var z0 := p.global_position.z
	await ax(t, JOY_AXIS_LEFT_Y, -1.0); await t.wait(.9); await ax(t, JOY_AXIS_LEFT_Y, 0.0); t.check(p.global_position.z < z0 - .6, "left stick walks: %.2f m" % (z0 - p.global_position.z)); var y0 := p.yaw; await ax(t, JOY_AXIS_RIGHT_X, 1.0); await t.wait(.4); await ax(t, JOY_AXIS_RIGHT_X, 0.0); t.check(absf(p.yaw - y0) > .3, "right stick looks: %.2f rad" % (p.yaw - y0))
	await ax(t, JOY_AXIS_LEFT_Y, .12); await t.wait(.3); var v := Vector2(p.velocity.x, p.velocity.z).length(); await ax(t, JOY_AXIS_LEFT_Y, 0.0); t.check(v < .05, "stick drift ignored")
	for a in ["flashlight", "camera", "map", "headlamp"]:
		if not Settings.ACT.has(a) or not Settings.ACT[a][2] is Array or Settings.ACT[a][2].is_empty(): continue
		var h0 := p.hand; var l0 := p.lamp_on; await press(t, Settings.ACT[a][2][0]); await t.wait(.3); t.check(p.hand != h0 or p.lamp_on != l0, "%s button: hand '%s' lamp %s" % [a, p.hand, p.lamp_on])
	print("  prompts: ", p.inp.glyph("interact"), " ", p.inp.glyph("use"), " ", p.inp.glyph("raise"), " ", p.inp.glyph("emote"))
