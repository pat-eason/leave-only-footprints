## the real way in: title screen, garage, drive out, walk, pause, home again. Also renders the title picture with TITLE=1
static func run(t) -> void:
	if OS.get_environment("TITLE"):
		DisplayServer.window_set_size(Vector2i(1920, 1080)); await t.start("ashby"); t.ses.ui.visible = false; var p: Player = t.p(); p.third = false; p.rig.visible = false; var c := Camera3D.new(); t.ses.world.add_child(c); c.fov = 46; c.far = 300; c.environment = p.cam.environment; c.attributes = p.cam.attributes; c.current = true; p.global_position = Vector3(8, -.8, 19); var i := 0
		for v in [[Vector3(-11, .4, 24), Vector3(-4.5, 5.2, 9)], [Vector3(-3, -.1, 27), Vector3(-4, 5.4, 9)], [Vector3(-15, .6, 16), Vector3(-6, 5.4, 11.5)], [Vector3(2, 0, 26), Vector3(-1.5, 5.2, 8)]]: c.global_position = v[0]; c.look_at(v[1]); await t.wait(1.0); await t.shot("title" if i == 0 else "title%d" % i); i += 1
		t.check(true, "rendered"); return
	Game.menu(); t.check(await t.until(func() -> bool: return Game.scene != null and not Game.scene is Session, 10.0), "title screen"); await t.wait(3.0); var bs: Array = Game.scene.find_children("*", "Button", true, false); print("  buttons ", bs.map(func(b): return b.text)); t.check(bs.size() >= 3 and t.get_viewport().gui_get_focus_owner() != null, "menu has pad focus")
	for b in bs: if b.text == "Settings": b.pressed.emit()
	await t.wait(.5); await t.shot("title_settings"); t.check(t.get_viewport().gui_get_focus_owner() != null, "settings opens from the title"); t.pad(JOY_BUTTON_B); await t.wait(.5); bs = Game.scene.menu.find_children("*", "Button", true, false).filter(func(b): return not b.is_queued_for_deletion()); t.check(Game.scene.menu.visible and t.get_viewport().gui_get_focus_owner() == bs[0], "B goes back, first item has focus"); t.pad(JOY_BUTTON_DPAD_DOWN); await t.wait(.2); t.check(t.get_viewport().gui_get_focus_owner() == bs[1], "d-pad moves down"); t.pad(JOY_BUTTON_DPAD_UP); await t.wait(.2); await t.shot("title_menu")
	t.pad(JOY_BUTTON_A); t.check(await t.adopt("garage"), "A on the first item leads to the garage"); await t.wait(.8); await t.shot("title_garage"); t.ses.open("drive", 1); await t.wait(.4); await t.shot("title_drive"); var go: Button = null
	for b in t.ses.ui.find_children("*", "Button", true, false): if b.text == "Drive out" and go == null: go = b
	t.check(go != null, "corkboard offers the house"); go.pressed.emit(); await t.wait(1.0); t.check(await t.adopt("ashby"), "arrived"); t.check(await t.walk([[8.0, 17.5]]), "can walk"); await t.shot("title_house")
	t.ses.open("pause", 1); await t.wait(.4); t.check(not t.ses.ui.find_children("*", "Button", true, false).any(func(b): return "home" in b.text.to_lower()), "pause doesn't offer a way home"); t.ses.ui.get_node("Board").close(); await t.wait(.2)
	t.ses.open("home", 1); await t.wait(.4); await t.shot("title_home"); var home: Button = null
	for b in t.ses.ui.find_children("*", "Button", true, false): if b.text == "Drive home": home = b
	t.check(home != null, "the van does"); if home: home.pressed.emit(); await t.wait(1.0); t.check(await t.adopt("garage"), "back in the garage")
