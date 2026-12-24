static func run(t) -> void:
	await t.start("ashby"); t.check(t.p() != null, "player spawned"); await t.wait(1.0); print(t.p().global_position, " on floor ", t.p().is_on_floor()); await t.shot("a_spawn")
	t.p().pitch = -0.9; await t.wait(0.4); await t.shot("b_down"); t.p().third = true; t.p().pitch = -0.1; await t.wait(0.5); await t.shot("c_third"); t.p().third = false
	await t.put(8, 0.05, 11.5); t.p().yaw = 0.0; await t.tap("flashlight"); await t.wait(0.8); await t.shot("d_torch"); await t.tap("camera"); await t.wait(0.6); await t.shot("e_camera"); t.inp()["raise"] = true; await t.wait(0.8); await t.shot("f_finder"); await t.tap("use"); await t.wait(0.6); await t.shot("g_review"); t.inp()["raise"] = false; await t.wait(2.6)
	await t.tap("map"); await t.wait(0.5); await t.hold("use", 3.0); await t.shot("h_map"); t.check(World.state._map.rooms.has("foyer"), "foyer sketched"); t.inp()["raise"] = true; await t.wait(0.8); await t.shot("i_mapclose"); t.inp()["raise"] = false; await t.tap("map")
	await t.put(-1.2, 0.05, 1) ; await t.put(8.0, 0.05, 11.7); var v: String = await t.use(t.thing("n_letter").point()); print("  verb ", v); await t.wait(1.2); await t.shot("j_inspect")
