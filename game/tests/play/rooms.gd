## a slow look at every room with real light. Pass ROOMS=a,b to limit
static func run(t) -> void:
	await t.start("ashby"); var want := OS.get_environment("ROOMS").split(",", false); var n := 0
	for q in [["parlor", 5.2, .05, 10.5, 1.2, -.05], ["dining", 10.6, .05, 5.2, -1.2, 0.1], ["library", 10.5, .05, 9.4, -2.2, -.1], ["kitchen", 11.5, .05, -1.6, 2.6, -.1], ["nursery", 10.7, 3.65, 3.2, -2.5, -.1], ["ruth", 5.4, 3.65, 3.2, 2.4, -.1], ["thomas", 10.6, 3.65, 8.7, -2.2, -.1], ["master", 5.3, 3.65, 8.6, 2.3, -.1], ["trunk", 10.5, 6.95, 9.0, 1.0, -.1], ["hidden", 4.4, 6.95, 5.2, 2.4, -.1], ["lamp", -.6, 6.95, 10.5, 1.57, -.1], ["cellar", 8.5, -2.85, 11.5, 0.0, 0.0], ["coal", 11.0, -2.85, 3.2, -2.4, 0.0], ["strong", 4.4, -2.85, 12.3, 1.0, 0.0]]:
		if want.size() and q[0] not in want: continue
		t.p().warp(Vector3(q[1], q[2], q[3]), q[4]); t.p().pitch = q[5]; await t.wait(1.5); await t.shot("r_" + q[0]); print("  %s -> %s" % [q[0], t.p().room]); n += 1
	t.check(n > 0, "%d rooms" % n)
