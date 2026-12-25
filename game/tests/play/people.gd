## A line-up of varied people, close up and full length, in daylight, in a room and by torchlight. Checks that every choice in the wardrobe has its parts, and that old and broken looks are made whole.
## LOCKER=1 works the wardrobe with a controller instead.   AT=yard,room,torch   SHOW=line,face,side,eye,hand,full,back,feet   WHO=0,3   COST=1 measures what two people in view add to a frame (TIER=medium)
const BASE := {"lamp": "", "hat": "", "face": "", "feet": "boots", "hands": "", "pack": {}}
const CAST := [
	[{"sex": "male", "face": 0, "hs": "short02", "hc": 2, "iris": 5, "beard": .35, "top": "jacket", "topc": 2, "legs": "jeans", "legc": 0, "shoec": 1, "sl": {"jaw": .3}}, {}],
	[{"sex": "female", "face": 1, "hs": "afro01", "hc": 0, "iris": 0, "brow": 2, "top": "stripe", "topc": 7, "legs": "jeans", "legc": 3, "shoe": 1, "shoec": 3}, {"feet": "trainers"}],
	[{"sex": "male", "face": 2, "hs": "short03", "hc": 0, "iris": 0, "brow": 1, "top": "sweater", "topc": 4, "legs": "wool", "legc": 4, "shoe": 0, "shoec": 3, "height": -.3}, {"feet": "trainers", "face": ""}],
	[{"sex": "female", "face": 0, "hs": "ponytail01", "hc": 4, "iris": 4, "brow": 2, "top": "shirt", "topc": 5, "legs": "work", "legc": 0, "shoec": 0}, {"lamp": "headlamp"}],
	[{"sex": "male", "face": 6, "hs": "crop", "hc": 0, "grey": .55, "iris": 0, "beard": .8, "build": .55, "top": "overalls", "topc": 5, "shoec": 2, "height": .5}, {"hands": "gloves"}],
	[{"sex": "female", "face": 5, "hs": "bob02", "hc": 6, "grey": .85, "iris": 6, "brow": 3, "top": "sweater", "topc": 10, "legs": "wool", "legc": 7, "shoe": 1, "shoec": 1, "build": .3}, {}],
	[{"sex": "male", "face": 4, "hs": "short01", "hc": 1, "iris": 1, "beard": .6, "build": -.4, "top": "tee", "topc": 0, "legs": "work", "legc": 4, "shoe": 1, "shoec": 2, "height": .3}, {"hat": "beanie", "lamp": "headlamp"}],
	[{"sex": "female", "face": 2, "hs": "bob01", "hc": 0, "iris": 1, "brow": 0, "top": "jacket", "topc": 8, "legs": "jeans", "legc": 1, "shoec": 1, "cap": 1, "capc": 9, "height": -.4}, {"hands": "gloves"}]]
static func stand(w: Node3D, who: Array, at: Vector3, yaw: float, pid := 2) -> Rig:
	var r := Rig.new(); w.add_child(r); r.build({"v": 2}.merged(who[0]), BASE.merged(who[1], true), pid); var h := w.get_world_3d().direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(at + Vector3.UP * .6, at - Vector3.UP * 1.0, 1 | 8)); if h: at.y = h.position.y
	r.global_transform = Transform3D(Basis(Vector3.UP, yaw), at); r.clip("Idle", randf_range(.85, 1.1)); Contact.under(r, AABB(Vector3(-0.20, 0, -0.18), Vector3(0.40, 0.1, 0.36)), 0.62, 0.16); return r
static func eyes(r: Rig) -> Vector3: return r._eyes_of(r)
static func run(t) -> void:
	for sex in ["male", "female"]:
		var need := ["head", "hands", "gloves", "eyes", "wet", "lashes", "lashes_long", "teeth", "tongue", "lamp", "hat_beanie", "hat_cap", "pack", "ties_ladder", "ties_rope"]; for i in Looks.BROWS.size(): need.append("brow%d" % i)
		for h in Looks.HAIR.slice(2): need.append("hair_" + h[0])
		for q in Looks.TOPS: need.append_array(["top_" + q[0], "body_" + q[0], "straps_" + q[0]])
		for q in Looks.LEGS: need.append("legs_" + q[0])
		for k in Looks.SHOES: for q in Looks.SHOES[k]: need.append("feet_" + q[0])
		var gone := need.filter(func(n): return not ResourceLoader.exists(Rig.CH + "parts/%s_%s.glb" % [sex, n])); t.check(gone.is_empty(), "%s: all %d parts there %s" % [sex, need.size(), gone])
	var odd := 0; for i in 300: var a := Looks.surprise(); if Looks.fix(a) != a or JSON.stringify(Looks.fix(JSON.parse_string(JSON.stringify(a)))) != JSON.stringify(a): odd += 1
	t.check(odd == 0, "300 strangers survive saving and sending (%d changed)" % odd)
	var bad := Looks.fix({"v": 9, "sex": 4, "face": 99, "hs": "../x", "tone": NAN, "beard": "much", "sl": {"nose": 40, "nope": 1}, "top": null}); t.check(bad.face == 7 and bad.hs == "short02" and bad.tone == 0.0 and bad.sl == {"nose": 1.0} and bad.top == "jacket", "a broken look is made whole")
	var old := Looks.fix({"sex": "female", "skin": 1.0, "hair": 2.0, "hair_col": 4.0, "outfit": "workshirt", "tint": 3.0}); t.check(old.face == 1 and old.hs == "ponytail01" and old.top == "shirt" and old.outfit == "workshirt" and old.grey > .5, "a look from the first version carries over")
	if not OS.get_environment("COST"): t.get_tree().process_frame.connect(func(): if not DisplayServer.window_can_draw(): RenderingServer.force_draw(false))      # a covered window draws nothing by itself, and a picture would wait for ever
	if OS.get_environment("LOCKER"): await locker(t); return
	if OS.get_environment("TIER") or OS.get_environment("COST"): Settings.v.tier = OS.get_environment("TIER") if OS.get_environment("TIER") else "medium"
	if OS.get_environment("COST"): DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await t.start("ashby"); var p: Player = t.p(); p.hud.visible = false; p.third = true; var w: Node3D = t.ses.world
	if OS.get_environment("COST"): await cost(t, p, w); return
	var c := Camera3D.new(); c.near = .03; c.cull_mask = 0xFFFFF & ~(p.rig.own_layer | Rig.body_layer(p.pid)); w.add_child(c); c.attributes = p.cam.attributes; var torch := SpotLight3D.new(); torch.light_energy = 1.6; torch.spot_range = 9; torch.spot_angle = 24; torch.shadow_enabled = true; torch.light_size = .03; torch.light_color = Color(1, .95, .86); c.add_child(torch); torch.position = Vector3(.32, -.22, 0); torch.rotation = Vector3(.05, .06, 0)
	var env := func(k: String, d: String) -> PackedStringArray: return (OS.get_environment(k) if OS.get_environment(k) else d).split(",")
	var at := {"yard": [Vector3(8, -.9, 17.2), Vector3(7.2, -.9, 21.6)], "room": [Vector3(3.0, .05, 9.4), Vector3(3.0, .05, 12.5)], "torch": [Vector3(3.0, 3.65, 4.3), Vector3(3.0, 3.65, 7.5)]}; var show: PackedStringArray = env.call("SHOW", "line,face"); var who: PackedStringArray = env.call("WHO", "0,1,2,3,4,5,6,7")
	for place in env.call("AT", "yard,room,torch"):
		p.warp(at[place][1] + Vector3(0, 0, 1.0 if place == "yard" else 0.0), 0.0); torch.visible = place == "torch"; await t.wait(1.2); c.environment = p.cam.environment; c.current = true; var rs: Array[Rig] = []; var n := who.size(); var gap := .82
		for i in n: rs.append(stand(w, CAST[int(who[i])], at[place][0] + (Vector3((i - (n - 1) * .5) * gap, 0, 0) if place == "yard" else Vector3((i % 4 - (mini(n, 4) - 1) * .5) * .85 + (i / 4) * .4, 0, (i / 4) * -.9)), PI))
		await t.wait(1.6)
		if "line" in show: c.fov = 46 if place == "yard" else 55; c.look_at_from_position(at[place][1] + Vector3(0, 1.45, 0), at[place][0] + Vector3(0, .92, 0)); await t.wait(.6); await t.shot("%s_line" % place)
		for i in n:
			var r := rs[i]; var f := -r.global_basis.z; var rt := r.global_basis.x
			for q in rs: q.visible = q == r
			var e := eyes(r)
			if "face" in show: c.fov = 24; var d := (f * .92 + rt * .39).normalized(); c.look_at_from_position(e + d * .95 + Vector3.UP * .02, e - Vector3.UP * .035); await t.wait(.35); await t.shot("%s_face_%s" % [place, who[i]])
			if "side" in show: c.fov = 24; c.look_at_from_position(e - rt * .95 + Vector3.UP * .02, e - Vector3.UP * .035 - f * .06); await t.wait(.35); await t.shot("%s_side_%s" % [place, who[i]])
			if "eye" in show: c.fov = 15; c.look_at_from_position(e + (f * .97 + rt * .22) * .42, e); await t.wait(.35); await t.shot("%s_eye_%s" % [place, who[i]])
			if "hand" in show: c.fov = 20; var g := r.bone_pos("LeftHand") + Vector3.DOWN * .06; c.look_at_from_position(g + (f * .75 - rt * .65) * .75 + Vector3.UP * .1, g); await t.wait(.35); await t.shot("%s_hand_%s" % [place, who[i]])
			if "full" in show or "back" in show: c.fov = 30; var g := r.global_position + Vector3.UP * .90; for k in (["full"] if "full" in show else []) + (["back"] if "back" in show else []): r.rotation.y = PI if k == "full" else 0.0; c.look_at_from_position(g + (f * .9 + rt * .5) * 3.7 + Vector3.UP * .15, g); await t.wait(.35); await t.shot("%s_%s_%s" % [place, k, who[i]])
			if "feet" in show: c.fov = 24; var g := r.global_position + Vector3.UP * .16; c.look_at_from_position(g + (f * .8 + rt * .6) * 1.3 + Vector3.UP * .35, g); await t.wait(.35); await t.shot("%s_feet_%s" % [place, who[i]])
		for r in rs: r.queue_free()
	p.cam.current = true; t.check(true, "photographed")
## shown and hidden turn about, so whatever else the machine is doing falls on both
static func cost(t, p: Player, w: Node3D) -> void:
	p.third = false; t.root.mode = Window.MODE_WINDOWED; t.root.size = Vector2i(1920, 1080)
	var frame := func() -> void:
		await t.get_tree().process_frame
		if not DisplayServer.window_can_draw(): RenderingServer.force_draw(false)      # a covered window, or a sleeping screen, draws nothing by itself
	for s in [["yard", Vector3(8, -.9, 19)], ["room", Vector3(3.6, .05, 10.6)]]:
		if OS.get_environment("AT") and OS.get_environment("AT") != s[0]: continue
		p.warp(s[1], 0.0); await t.wait(1.0); var rs := []
		for i in 2: rs.append(stand(w, CAST[[0, 3][i]], p.cam.global_position * Vector3(1, 0, 1) + Vector3(-.42 + .84 * i, p.global_position.y, -1.35), PI + .3 - .6 * i))
		await t.wait(1.5); await t.shot("cost_" + s[0]); var vp: RID = t.root.get_viewport_rid(); RenderingServer.viewport_set_measure_render_time(vp, true); var g := [[], []]; var f := [[], []]
		for k in 8: for on in 2:
			for r in rs: r.visible = on == 1
			for j in 10: await frame.call()
			var a := []; var b := []; var last := Time.get_ticks_usec()
			for j in 40: await frame.call(); var n := Time.get_ticks_usec(); b.append((n - last) / 1000.0); last = n; a.append(RenderingServer.viewport_get_measured_render_time_gpu(vp))
			a.sort(); b.sort(); g[on].append(a[20]); f[on].append(b[20])
		for q in [g, f]: q[0].sort(); q[1].sort()
		if not DisplayServer.window_can_draw(): print("  (window covered: drawing by force)")
		print("  %s: two people cost %.2f ms on the GPU, %.2f ms of frame (GPU %.1f, frame %.1f in all)" % [s[0], g[1][4] - g[0][4], f[1][4] - f[0][4], g[1][4], f[1][4]]); for r in rs: r.queue_free()
	t.check(true, "measured")
## every page of the wardrobe, worked with a controller only
static func press(t, b: int) -> void:
	for on in [true, false]: var e := InputEventJoypadButton.new(); e.button_index = b as JoyButton; e.pressed = on; Input.parse_input_event(e); await t.wait(.06)
static func locker(t) -> void:
	await t.start("garage"); var p: Player = t.p(); await t.wait(.5); await t.put(1.0, .05, 3.0); t.ses.open("wardrobe", 1); await t.wait(1.2); var b: Board = null
	for n in t.get_tree().root.find_children("*", "", true, false): if n is Board: b = n
	t.check(b != null and b.lcam.is_current(), "locker open, its own camera on"); if b == null: return
	var kind := func() -> String: var f: Control = b.get_viewport().gui_get_focus_owner(); return f.get_class() if f else "nothing"
	for i in 5: await t.wait(.9); await t.shot("locker_%d" % i); t.check(b.tab == i and kind.call() == "Button", "page %s has the focus on a %s" % [b.TABS[b.tab], kind.call()]); await press(t, JOY_BUTTON_RIGHT_SHOULDER); await t.wait(.3)
	t.check(b.tab == 0, "shoulder button goes round"); await press(t, JOY_BUTTON_DPAD_RIGHT); t.check(Game.info(1).look.face == (Looks.fix(Game.DEFAULT.look).face + 1) % 8, "right picks the next face"); var rig0: Node = p.rig.sk
	await press(t, JOY_BUTTON_DPAD_DOWN); t.check(kind.call() == "HSlider", "down reaches the skin slider"); for k in 4: await press(t, JOY_BUTTON_DPAD_RIGHT)
	var v: float = p.rig.look.tone; await t.wait(.7); t.check(v > .3 and is_equal_approx(Game.info(1).look.tone, v) and p.rig.sk == rig0, "slider shows at once (%.1f), is kept, and nobody was dressed again" % v)
	b.light = 1; b._lamp(); await t.wait(.8); await t.shot("locker_soft"); b.light = 2; b._lamp(); await t.wait(.8); await t.shot("locker_torch"); b.light = 0; b._lamp()
	for i in 4: seed(11 + i); b.lk = Looks.surprise(); b._keep(true); b._tab(0 if i % 2 else 3); await t.wait(1.3); await t.shot("locker_surprise_%d" % i)
	var was: Dictionary = Game.info(1).look; await press(t, JOY_BUTTON_B); await t.wait(.4); t.check(not is_instance_valid(b) and p.cam.is_current(), "closed, own eyes again"); t.check(p.rig.look == Looks.fix(was), "still wearing it")
