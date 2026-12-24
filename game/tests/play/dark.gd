## how dark is the house without a torch, and what does the torch do? one pair of shots per room, plus mean brightness
static func run(t) -> void:
	await t.start("ashby")
	for q in [["hall", 7.0, .05, 8.4, 0.3, 0.0], ["backparlor", 2.6, .05, 3.2, 3.7, -.15], ["larder", 11.4, .05, -2.9, 0.4, -.1], ["trunk", 10.5, 6.95, 9.0, 1.0, -.1], ["cellar", 8.5, -2.85, 11.5, 0.0, 0.0], ["gallery", 6.6, 3.65, 8.4, 0.0, -.1]]:
		t.p().warp(Vector3(q[1], q[2], q[3]), q[4]); t.p().pitch = q[5]
		for on in [false, true]:
			if t.p().torch_on != on: await t.tap("flashlight")
			await t.wait(1.6); await t.shot("d_%s_%s" % [q[0], "torch" if on else "none"]); var im: Image = t.get_viewport().get_texture().get_image(); im.resize(1, 1, Image.INTERPOLATE_TRILINEAR); print("  %-10s torch=%s mean %.3f" % [q[0], on, im.get_pixel(0, 0).get_luminance()])
	t.check(true, "measured")
