class_name Drips
extends Node3D
## Rain that got in this morning is still working its way down. Where a leak is live a drop swells, falls, and rings the puddle under it;
## feet and dragged furniture ring puddles too. The rings themselves are drawn by floor_decay.gdshader from six global values.
const N := 6
var w: StageWorld
var live := []          # {p, y, t, node}
var ring := []          # [x, z, age, how strong]
var mesh: SphereMesh
func build(world: StageWorld) -> Drips:
	w = world; name = "Drips"; mesh = SphereMesh.new(); mesh.radius = .0026; mesh.height = .0085; mesh.radial_segments = 8; mesh.rings = 4; var m := StandardMaterial3D.new(); m.albedo_color = Color(.55, .55, .52); m.metallic = .3; m.roughness = .05; m.metallic_specular = .9; mesh.material = m
	for i in N: RenderingServer.global_shader_parameter_set("ring_%d" % i, Vector4(0, 0, 9, 0))
	for q in w.def.get("leaks", []):
		if not q.get("drip", false): continue
		var y := 0.0; for l in w.def.levels: if l.id == q.level: y = float(l.y) + float(q.get("y", l.h))
		var fl := 0.0; for l in w.def.levels: if l.id == q.level: fl = float(l.y)
		for i in 2: var n := MeshInstance3D.new(); n.mesh = mesh; n.visible = false; n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; add_child(n); live.append({"p": Vector2(q.at[0], q.at[1]) + Vector2.from_angle(i * 2.6 + float(q.at[0])) * float(q.r) * .13 * (i + .5), "y": y, "f": fl, "at": fl, "t": -randf_range(.5, 6.0), "n": n, "gap": [2.7, 5.3][i]})
	return self
func puddle(p: Vector3) -> bool:
	for d in live: if absf(p.y - d.f) < .4 and Vector2(p.x, p.z).distance_to(d.p) < .42: return true
	return false
func hit(p: Vector3, k: float) -> void:
	if ring.size() >= N: ring.pop_front()
	ring.append([p.x, p.z, 0.0, k])
func _process(dt: float) -> void:
	for d in live:
		var before: float = d.t; d.t += dt; if d.t < 0.0: continue
		if before < 0.0:      # what is under it now: the floor, something pushed there since, or the storey below if the boards have gone
			var q := PhysicsRayQueryParameters3D.create(Vector3(d.p.x, d.y - .08, d.p.y), Vector3(d.p.x, d.y - 9.0, d.p.y)); var r := get_world_3d().direct_space_state.intersect_ray(q); d.at = r.position.y if r else d.f
		var y: float = d.y - 4.9 * d.t * d.t; var at := Vector3(d.p.x, y, d.p.y); d.n.visible = true; d.n.position = at
		if y > d.at + .004: continue
		d.n.visible = false; d.t = -d.gap * randf_range(.75, 1.3); if d.at < w.water_y and w.water_depth(Vector3(at.x, d.at, at.z)) > 0.0 and w.water_node is Flood: w.water_node.poke(Vector3(at.x, w.water_y, at.z), .05, -1.4)
		hit(Vector3(at.x, d.at, at.z), .8); var c := get_viewport().get_camera_3d(); if c and c.global_position.distance_to(at) < 12.0: Sfx.at("drip", Vector3(at.x, d.at, at.z), -9.0)
	if ring.is_empty(): return
	for q in ring: q[2] += dt
	for i in N: RenderingServer.global_shader_parameter_set("ring_%d" % i, Vector4(ring[i][0], ring[i][1], ring[i][2], ring[i][3]) if i < ring.size() else Vector4(0, 0, 9, 0))
	ring = ring.filter(func(q) -> bool: return q[2] < 1.8)
