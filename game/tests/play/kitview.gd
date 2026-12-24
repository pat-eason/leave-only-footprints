## contact sheets of kit pieces and scanned props in plain daylight. KITS=a,b,c
static func run(t) -> void:
	var L := OS.get_environment("KITS").split(",", false); var w := Node3D.new(); t.add_child(w); var e := Environment.new(); e.background_mode = Environment.BG_COLOR; e.background_color = Color(.32, .33, .35); e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; e.ambient_light_color = Color(.8, .85, .95); e.ambient_light_energy = .35; e.tonemap_mode = Environment.TONE_MAPPER_AGX; e.ssao_enabled = true; var we := WorldEnvironment.new(); we.environment = e; w.add_child(we)
	var s := DirectionalLight3D.new(); s.rotation_degrees = Vector3(-38, 40, 0); s.shadow_enabled = true; s.light_energy = 1.5; w.add_child(s); var c := Camera3D.new(); c.fov = 30; w.add_child(c); c.current = true
	var f := MeshInstance3D.new(); var pm := PlaneMesh.new(); pm.size = Vector2(400, 400); f.mesh = pm; f.material_override = Mats.get_mat("concrete"); w.add_child(f); var per := 6; var pg := 0
	for k in range(0, L.size(), per):
		var row := []; var x := 0.0
		for n in L.slice(k, k + per):
			var i := Kit.inst(n); var b := Kit.aabb(i); var hang := b.end.y < .08 and b.size.y > .15; w.add_child(i); x += b.size.x * .5 + .12; i.position = Vector3(x - b.get_center().x, -b.position.y if hang else 0.0, -b.get_center().z); x += b.size.x * .5 + .12; row.append([i, b])
		var hh := .2
		for q in row: hh = maxf(hh, q[1].size.y)
		var d := maxf(x / 1.75, hh * 1.25) / (2.0 * tan(deg_to_rad(15.0))) + .5; c.global_position = Vector3(x * .5, d * .42 + hh * .4, d * .92); c.look_at(Vector3(x * .5, hh * .42, 0)); await t.wait(.5); await t.shot("k_%02d" % pg); pg += 1
		for q in row: q[0].queue_free()
	t.check(true, "drawn")
