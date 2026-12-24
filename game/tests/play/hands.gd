## close-ups of every held thing, lit properly
static func run(t) -> void:
	await t.start("ashby"); await t.put(8.6, -2.85, 11.0); t.p().yaw = 0.0; await t.tap("flashlight"); await t.wait(1.6); await t.shot("torch_dark"); await t.put(5.2, .05, 10.5); t.p().yaw = 1.2; await t.wait(1.5); await t.shot("torch")
	await t.tap("camera"); await t.wait(.8); await t.shot("camera"); await t.tap("map"); await t.wait(.8); await t.shot("map"); t.inp()["use"] = true; await t.wait(1.5); await t.shot("map_draw"); t.inp()["use"] = false; await t.tap("map"); await t.wait(.4)
	await t.put(8.0, .05, 11.7); await t.use(t.thing("n_letter").point()); await t.wait(1.4); await t.shot("letter"); await t.tap("interact"); await t.wait(1.2)
	await t.put(1.6, .05, 6.6); t.p().third = true; t.p().yaw = 0.3; await t.tap("flashlight"); await t.wait(1.0); await t.shot("third_torch"); t.check(true, "shot")
