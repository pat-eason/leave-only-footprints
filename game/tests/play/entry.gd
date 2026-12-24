## car -> round the side -> back door -> every open ground-floor room
static func run(t) -> void:
	await t.start("ashby"); t.check(await t.walk([[11.5, 17.2], [17.8, 16.4], [18.6, 6], [17.4, -7.9], [8.3, -7.9]], 1, 14.0), "path round the side"); t.check(await t.walk([[8.3, -5.2]]), "back steps")
	var v: String = await t.use(t.thing("d_back").point()); t.check(v in ["Open", "Close"], "back door says " + v); if v == "Close": await t.wait(1.0); await t.use(t.thing("d_back").point())
	await t.wait(1.6); t.check(await t.walk([[8.35, -3.6]]), "into the mudroom"); t.check(t.p().room == "mudroom", "room=" + t.p().room)
	t.check(await t.walk([[8.35, -1.6], [8.0, 1.2]]), "kitchen"); await t.walk([[9.1, 1.4]]); await t.open("d_kh"); t.check(await t.walk([[9.2, 3.4]]), "stair hall"); t.check(await t.walk([[9.3, 5.2], [11.2, 5.5]]), "dining " + t.p().room); t.check(await t.walk([[9.35, 5.2], [9.3, 7.9], [9.0, 8.8], [9.0, 9.8], [8, 10.6], [5.2, 10.6]]), "foyer to parlor"); t.check(t.p().room == "front_parlor", "room=" + t.p().room)
	t.check(await t.walk([[4.9, 9.6], [1.8, 9.6], [.6, 9.9], [-1.0, 10.4]]), "tower nook"); t.check(t.p().room == "tower_nook", "room=" + t.p().room); t.check(await t.walk([[.6, 9.9], [1.8, 9.6], [4.9, 9.6], [5.2, 10.6], [7, 10.6], [7.0, 9.6], [7.0, 8.8], [6.75, 7.9], [6.75, 5.3]]), "back hall")
	await t.open("d_backparlor"); t.check(await t.walk([[5, 5.2]]), "back parlor, " + t.p().room)
