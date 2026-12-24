## the real way in: title screen, garage, drive out, walk, pause, home again. Also renders the title picture with TITLE=1
static func run(t) -> void:
	if OS.get_environment("TITLE"):
		DisplayServer.window_set_size(Vector2i(1920, 1080)); await t.start("ashby"); t.ses.ui.visible = false; var p: Player = t.p(); p.third = false; await t.put(1.0, -.9, 23.5); p.yaw = -0.18; p.pitch = 0.13; p.rig.visible = false; await t.wait(1.6); await t.shot("title"); t.check(true, "rendered"); return
	Game.menu(); t.check(await t.until(func() -> bool: return Game.scene != null and not Game.scene is Session, 10.0), "title screen"); await t.wait(1.2); await t.shot("title_menu"); var bs: Array = Game.scene.find_children("*", "Button", true, false); print("  buttons ", bs.map(func(b): return b.text)); t.check(bs.size() >= 3 and t.get_viewport().gui_get_focus_owner() != null, "menu has pad focus")
	bs[0].pressed.emit(); t.check(await t.adopt("garage"), "first button leads to the garage"); await t.wait(.8); await t.shot("title_garage"); t.ses.open("corkboard", 1); await t.wait(.4); var go: Button = null
	for b in t.ses.ui.find_children("*", "Button", true, false): if b.text == "Drive out" and go == null: go = b
	t.check(go != null, "corkboard offers the house"); go.pressed.emit(); await t.wait(1.0); t.check(await t.adopt("ashby"), "arrived"); t.check(await t.walk([[8.0, 17.5]]), "can walk"); await t.shot("title_house")
	t.ses.open("pause", 1); await t.wait(.4); var home: Button = null
	for b in t.ses.ui.find_children("*", "Button", true, false):
		print("  pause: ", b.text)
		if "garage" in b.text.to_lower() or "home" in b.text.to_lower(): home = b
	t.check(home != null, "pause offers the way home"); if home: home.pressed.emit(); await t.wait(1.0); t.check(await t.adopt("garage"), "back in the garage")
