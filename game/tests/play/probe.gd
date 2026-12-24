static func run(t) -> void:
	await t.start("ashby"); var sp: PhysicsDirectSpaceState3D = t.p().get_world_3d().direct_space_state
	for z in [1.6, 1.3, 1.0, .5, 0.0, -.5, -1.0, -1.5, -2.0, -2.3, -2.6, -3.2]:
		var y := .6; var s := ""
		for k in 5:
			var h := sp.intersect_ray(PhysicsRayQueryParameters3D.create(Vector3(6.4, y, z), Vector3(6.4, -4, z), 1 | 16)); if not h: break
			s += "%.2f %s/%s | " % [h.position.y, h.collider.get_parent().name, h.collider.name]; y = h.position.y - .05
		print("  z ", z, " ", s)
	await t.put(12.9, .05, 11.9); var q: Node3D = t.thing("k_strong"); print("  at ", t.p().global_position, " key ", q.point(), " reach ", q.reach, " vis ", q.is_visible_in_tree(), " d ", q.point().distance_to(t.p().eye_pos())); await t.look_at(q.point()); await t.wait(.1)
	var o: Vector3 = t.p().eye_pos(); var h := sp.intersect_ray(PhysicsRayQueryParameters3D.create(o, q.point(), 1)); print("  hit ", h.collider.get_parent().name if h else "none", " ", h.position if h else ""); print("  focus ", t.p().focus)
	await t.put(6.4, .05, 1.75); t.p().yaw = 0.0; t.inp()["move"] = Vector2(0, -1); await t.wait(1.0); t.inp()["move"] = Vector2.ZERO
	for c in t.p().get_slide_collision_count(): var k: KinematicCollision3D = t.p().get_slide_collision(c); print("  blocked by ", k.get_collider().get_parent().name, "/", k.get_collider().name, " n ", k.get_normal(), " at ", k.get_position())
	print("  pos ", t.p().global_position)
