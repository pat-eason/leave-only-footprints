## furniture feet, fabric, paper: does it belong to the floor it stands on?   VIEWS=0,1,2
const V := [[4.6, 10.2, -1.2, -.6, "spill"], [2.9, 11.6, 0.15, -.75, "mags"], [1.9, 4.6, .3, -.5, "clothes"], [8.6, 4.2, 1.5, -.3, "library"], [3.6, 11.9, .3, -.35, "chair"], [2.0, 9.6, .9, -.7, "floor"], [4.6, 5.0, .2, -.4, "back"], [11.5, -1.6, 2.6, -.45, "kitchen"], [8.0, 8.2, 0.0, -.4, "hall"], [3.6, 11.2, 0.0, -.1, "mantel"]]
static func run(t) -> void:
	await t.start("ashby"); var p: Player = t.p(); p.third = false; p.hud.visible = false; await t.wait(2.5)
	for v in (V.slice(0, 4) if OS.get_environment("SET") == "a" else V.slice(4)): p.warp(Vector3(v[0], .05, v[1]), v[2]); p.pitch = v[3]; await t.wait(2.6); await t.shot("close_" + v[4])
	t.check(true, "x")
