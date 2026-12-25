class_name Vermin
extends Node3D
## What lives here now. Nothing in this file matters to the game: every machine keeps its own animals, none can be caught or hurt, and all of them would
## rather be somewhere else. Mice and rats keep to the foot of a wall and freeze or bolt; cluster flies wake in the windows; damp-lovers run from a light.
const LOOK := {      # insect, wing beats, wing reach, roughness, fur, seen from (m), length of a stride (m)
	"mouse": [0, 0, 0, .82, .35, 14.0, .075], "rat": [0, 0, 0, .80, .35, 18.0, .19], "fly": [1, 170, 1.0, .35, 0, 6.0, .007], "fly_dead": [1, 0, 0, .4, 0, 5.0, 1], "moth": [1, 11, 1.1, .95, .2, 12.0, 1],
	"spider_house": [1, 0, 0, .7, .15, 8.0, .035], "spider_cellar": [1, 0, 0, .55, 0, 7.0, .05], "silverfish": [1, 0, 0, .3, 0, 5.0, .006], "woodlouse": [1, 0, 0, .45, 0, 5.0, .006], "beetle": [1, 0, 0, .22, 0, 6.0, .014], "bat_hang": [0, 0, 0, .85, .3, 16.0, 1], "bat_fly": [0, 9, .95, .85, .2, 22.0, 1]}
static var _mats := {}
var w: StageWorld
var a := []            # every animal: {kind, n, pos, up, dir, state, t, ...}
var rng := RandomNumberGenerator.new()
var clock := 0.0
static func mat(k: String) -> ShaderMaterial:
	if _mats.has(k): return _mats[k]
	var q: Array = LOOK[k]; var m := ShaderMaterial.new(); m.shader = load("res://shaders/critter.gdshader"); m.set_shader_parameter("skin", load("res://assets/kit/vermin_c.png")); m.set_shader_parameter("relief", load("res://assets/kit/vermin_n.png"))
	var J: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://assets/kit/vermin.json")).get(k, {}).get("parts", {}); var js := PackedVector3Array(); js.resize(13)
	for p in J: js[int(p)] = Vector3(J[p].joint[0], J[p].joint[1], J[p].joint[2])
	m.set_shader_parameter("joint", js); m.set_shader_parameter("insect", float(q[0])); m.set_shader_parameter("beat", float(q[1])); m.set_shader_parameter("reach", float(q[2])); m.set_shader_parameter("surf", load("res://assets/kit/vermin_orm.png")); m.set_shader_parameter("fuzz", q[4]); _mats[k] = m; return m
func build(world: StageWorld) -> Vermin:
	w = world; name = "Vermin"; physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF; rng.seed = 77; if DisplayServer.get_name() == "headless" and not OS.has_environment("VERMIN"): set_process(false); return self
	var L: Dictionary = w.def.get("vermin", {})
	if not Kit.has("mouse"): L = {"strands": L.get("strands", [])}
	for q in L.get("mouse", []): _runner("mouse", q)
	for q in L.get("rat", []): _runner("rat", q)
	for id in L.get("flies", {}): _flies(id, int(L.flies[id]))
	for id in L.get("spiders", {}): _spiders(id, L.spiders[id])
	for q in L.get("damp", []): _damp(q)
	for q in L.get("bats", []): _bats(q)
	for q in L.get("strands", []):
		for op in w.builder.openings: if op.level == q.level and op.has("_x") and Vector2(op.at[0], op.at[1]).distance_to(Vector2(q.at[0], q.at[1])) < .1: _strand(op)
	if L.get("moths", false): for i in 2: a.append({"kind": "moth", "n": _node("moth", true), "state": "away", "t": rng.randf_range(8, 20), "seed": i * 7.0, "pos": Vector3.ZERO})
	return self
func _node(k: String, shade := true) -> MeshInstance3D:
	var n := MeshInstance3D.new(); n.mesh = Kit.mesh(k); n.material_override = mat(k); n.layers = StageProps.INDOOR; n.gi_mode = GeometryInstance3D.GI_MODE_DYNAMIC; n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if shade else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; n.visibility_range_end = LOOK[k][5]; n.extra_cull_margin = .05
	n.set_instance_shader_parameter("pose", Vector4.ZERO); n.visible = false; add_child(n)
	if not k in ["bat_hang", "bat_fly", "spider_cellar", "moth"]:
		var b := n.mesh.get_aabb() if n.mesh else AABB(); var q := PlaneMesh.new(); var W := b.size.x * (.95 if LOOK[k][0] == 0 else .62); q.size = Vector2(W, W * 2.0 if LOOK[k][0] == 0 else b.size.z * .72); var s := MeshInstance3D.new(); s.mesh = q; s.material_override = _blot(); s.layers = n.layers
		s.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; s.gi_mode = GeometryInstance3D.GI_MODE_DISABLED; s.position = Vector3(0, .0008, .004 if k == "mouse" else .01 if k == "rat" else 0.0); s.visibility_range_end = 5.0; n.add_child(s)
	return n
static var _dark: ShaderMaterial
static func _blot() -> ShaderMaterial:
	if _dark == null: _dark = ShaderMaterial.new(); _dark.shader = load("res://shaders/blot.gdshader")
	return _dark
static func stand(up: Vector3, dir: Vector3) -> Basis: var z := -(dir - up * dir.dot(up)).normalized(); return Basis(up.cross(z).normalized(), up, z)
# ---------------------------------------------------------------- who is near, and who has a light on it
func _near(p: Vector3) -> Array:
	var best: Player = null; var bd := 99.0
	for q: Player in w.players(): if is_instance_valid(q) and q.is_inside_tree(): var d := q.global_position.distance_to(p) + absf(q.global_position.y - p.y) * 1.5; if d < bd: bd = d; best = q
	return [best, bd]
func _lit(p: Vector3) -> bool:
	for q: Player in w.players():
		if not is_instance_valid(q) or not q.is_inside_tree(): continue
		for l: SpotLight3D in [q.torch, q.lamp]:
			if l == null or not l.visible: continue
			var d := p - l.global_position; if d.length() < 7.0 and d.normalized().dot(-l.global_basis.z) > .955: return true
	return false
# ---------------------------------------------------------------- threads across a way nobody has gone in years
func _strand(op: Dictionary) -> void:
	var x: Transform3D = op._x; var W := float(op.w); var H := float(op.h); var g := Webs.new(rng.randi()); var mid := Webs.new(rng.randi())
	for i in 9: var y0 := rng.randf_range(.45, .98) * H; mid.span(Vector3(-W * .5 + .02, y0, 0), Vector3(W * .5 - .02, clampf(y0 + rng.randfn(0, .28), .4, H - .03), rng.randf_range(-.05, .05)), rng.randf_range(.0001, .0003), rng.randf_range(.5, 1.0), rng.randf_range(.05, .2), 12)
	for i in 6: g.hang(Vector3(rng.randf_range(-.48, .48) * W, H - .02, rng.randf_range(-.05, .05)), rng.randf_range(.1, .5), rng.randf_range(.0002, .0005), .9)
	for sg in [-1.0, 1.0]: for i in 3: g.hang(Vector3(sg * (W * .5 - .025), rng.randf_range(.6, .95) * H, 0), rng.randf_range(.15, .5), .0002, .8)
	var ns := []; for s in [mid, g]: var n := MeshInstance3D.new(); n.mesh = s.done(); n.transform = x; n.layers = StageProps.INDOOR; n.gi_mode = GeometryInstance3D.GI_MODE_DYNAMIC; n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; n.extra_cull_margin = .3; n.visibility_range_end = 9.0; add_child(n); ns.append(n)
	ns[1].visible = false; a.append({"kind": "strand", "n": ns[0], "rest": ns[1], "state": "whole", "x": x, "W": W, "pos": x * Vector3(0, 1.2, 0)})
func _snap(o: Dictionary) -> void:
	if o.state == "torn": return
	for p: Player in w.players():
		if is_instance_valid(p) and p.is_inside_tree(): var q: Vector3 = (o.x as Transform3D).affine_inverse() * p.global_position; if absf(q.z) < .30 and absf(q.x) < o.W * .5 and absf(q.y) < 1.2: o.state = "torn"; o.n.visible = false; o.rest.visible = true; w.stir(p.eye_pos(), Vector3(randfn(0, .3), .1, randfn(0, .3)), .5, .16); return
	o.n.visible = true
# ---------------------------------------------------------------- mice and rats
## q: {room, from [x, z], to [x, z]} along the foot of a wall; each end is a hole
func _runner(k: String, q: Dictionary) -> void:
	var r: Dictionary = w.builder.rooms[q.room]; var p0 := Vector2(q.from[0], q.from[1]); var p1 := Vector2(q.to[0], q.to[1]); var c := Rect2(r.poly[0], Vector2.ZERO); for v in r.poly: c = c.expand(v)
	var d := (p1 - p0).normalized(); var n := d.orthogonal(); if n.dot(c.get_center() - p0) < 0: n = -n
	var big := 1.9 if k == "rat" else 1.0; var n3 := Vector3(n.x, 0, n.y); var skirt := .024 if float(r.st.get("base", .2)) > 0.0 and r.style_surface != "stone" else .004; var ends := []
	for e in [p0, p1]: var f := Rot.face(w, Vector3(e.x, r.y + .05, e.y), n3); f.y = r.y; _hole(f, n3, big, skirt > .01); ends.append(f + n3 * skirt)
	var off := .045 * big; var A: Vector3 = ends[0] + n3 * off + Vector3.UP * .002; var B: Vector3 = ends[1] + n3 * off + Vector3.UP * .002; a.append({"kind": k, "n": _node(k), "state": "hid", "t": rng.randf_range(2, 14), "A": A, "B": B, "u": 0.0, "to": 0.0, "v": 0.0, "way": 1.0, "L": A.distance_to(B), "pos": A, "run": 0.0, "bend": 0.0})
	_sweep(q.room, A, B, off * 1.5)
	# what they leave: droppings strewn along the run, thickest by the holes
	var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; var cm := CapsuleMesh.new(); cm.radius = .0011 * big; cm.height = .0055 * big; cm.radial_segments = 6; cm.rings = 2; var m := StandardMaterial3D.new(); m.albedo_color = Color(.028, .022, .017); m.roughness = .55; cm.material = m; mm.mesh = cm; mm.instance_count = 46
	for i in 46: var u := pow(rng.randf(), 2.2); u = u if i % 2 else 1.0 - u; var at := A.lerp(B, u) + Vector3(n.x, 0, n.y) * absf(rng.randfn(0, .05)) + Vector3(d.x, 0, d.y) * rng.randfn(0, .05); mm.set_instance_transform(i, Transform3D(Basis(Vector3(cos(i * 2.4), 0, sin(i * 2.4)), PI * .5), at + Vector3.UP * .0005))
	var mi := MultiMeshInstance3D.new(); mi.multimesh = mm; mi.layers = StageProps.INDOOR; mi.gi_mode = GeometryInstance3D.GI_MODE_DYNAMIC; mi.visibility_range_end = 6.0; mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; add_child(mi)
## a run in daily use is kept clear: nothing loose lies along it
func _sweep(id: String, A: Vector3, B: Vector3, r: float) -> void:
	for g: Node in w.builder.props_root.get_children():
		if not str(g.name) in ["Scatter_" + id, "Dress_" + id]: continue
		for m: MultiMeshInstance3D in g.find_children("*", "MultiMeshInstance3D", true, false):
			if str(m.name).begins_with("cobweb") or str(m.name).begins_with("paper_peel"): continue
			var bb := m.multimesh.mesh.get_aabb(); var wide := minf(maxf(bb.size.x, bb.size.z) * .35, .12)
			for i in m.multimesh.instance_count:
				var x := m.multimesh.get_instance_transform(i); var o := m.global_transform * x.origin
				if absf(o.y - A.y) < .1 and Geometry3D.get_closest_point_to_segment(o, A, B).distance_to(o) < r + wide * x.basis.get_scale().x: m.multimesh.set_instance_transform(i, Transform3D(Basis().scaled(Vector3.ONE * .0001), x.origin + Vector3.DOWN * .2))
## gnawed through the skirting: black inside, pale chewed wood round the edge
func _hole(p: Vector3, n: Vector3, s: float, skirting: bool) -> void:
	var proud := func(y: float) -> Vector3: return n * ((lerpf(.0410, .0250, smoothstep(.016, .032, y)) if y < .16 else .02) if skirting else .006)      # follows the moulding it was gnawed through
	var side := Vector3.UP.cross(n); var rim := SurfaceTool.new(); var dark := SurfaceTool.new(); rim.begin(Mesh.PRIMITIVE_TRIANGLES); dark.begin(Mesh.PRIMITIVE_TRIANGLES); var N := 15; var inn := []; var out := []
	for i in N + 1:
		var t := PI * i / N; var k := s * (1.0 + rng.randf_range(-.10, .10)); var o := Vector2(cos(t) * .021, .006 + sin(t) * .034) * k; if i == 0 or i == N: o.y = 0.0
		inn.append(p + side * o.x + Vector3.UP * o.y + proud.call(o.y)); var o2 := o + Vector2(cos(t), sin(t) * .9) * rng.randf_range(.0015, .0060) * s; if i == 0 or i == N: o2.y = 0.0
		out.append(p + side * o2.x + Vector3.UP * o2.y + proud.call(o2.y) + n * .0004)
	for i in N:
		for v in [p + Vector3.UP * .012 * s + proud.call(.012 * s), inn[i + 1], inn[i]]: dark.set_normal(n); dark.add_vertex(v)
		for v in [inn[i], inn[i + 1], out[i + 1], inn[i], out[i + 1], out[i]]: rim.set_normal(n); rim.add_vertex(v)
	var md := StandardMaterial3D.new(); md.albedo_color = Color(.004, .004, .004); md.metallic_specular = 0.0; md.roughness = 1.0; md.cull_mode = BaseMaterial3D.CULL_DISABLED; var mr := md.duplicate(); mr.albedo_color = Color(.30, .225, .145); dark.set_material(md); rim.set_material(mr)
	var me := dark.commit(); rim.commit(me); var mi := MeshInstance3D.new(); mi.mesh = me; mi.layers = StageProps.INDOOR; mi.gi_mode = GeometryInstance3D.GI_MODE_DYNAMIC; mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; mi.visibility_range_end = 9.0; mi.name = "gnawed"; add_child(mi)
func _run(o: Dictionary, dt: float) -> void:
	var rat: bool = o.kind == "rat"; var q := _near(o.pos); var far: float = q[1]; o.t -= dt; var fast := 2.4 if rat else 2.0; var shy := 3.4 if rat else 2.1
	if o.state == "hid":
		o.n.visible = false
		if o.t > 0.0 or far > 13.0 or far < shy + .6 or w.water_depth(o.A) > .01: return
		o.way = 1.0 if o.u < .5 else -1.0; o.state = "sniff"; o.t = rng.randf_range(.5, 1.6); o.n.visible = true; o.v = 0.0; o.u = .0 if o.way > 0 else 1.0
	var p: Player = q[0]; var alarm: bool = far < shy or _lit(o.pos) and far < 6.0 and rng.randf() < dt * 1.6 or p != null and far < 5.0 and p.speed_now > 2.4
	if alarm and o.state != "flee": o.state = "flee"; o.way = -1.0 if o.u < .5 else 1.0; _squeak(o, .35)
	match o.state:
		"sniff":
			o.v = move_toward(o.v, 0.0, dt * 14.0); o.bend = lerpf(o.bend, sin(clock * 2.3 + o.L) * .5, dt * 4.0)
			if o.t <= 0.0: o.state = "dash"; o.t = rng.randf_range(.22, .85); _squeak(o, .02)
		"dash":
			o.v = move_toward(o.v, fast * .55, dt * 12.0); o.bend = lerpf(o.bend, 0.0, dt * 8.0); if o.t <= 0.0: o.state = "sniff"; o.t = rng.randf_range(.3, 2.6)
		"flee": o.v = move_toward(o.v, fast, dt * 22.0)
	if o.v > .4 and fmod(o.u * o.L, .5) + o.v * dt > .5:      # something has been pushed against the wall: turn round
		var s := get_world_3d().direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(o.pos + Vector3.UP * .03, o.pos + Vector3.UP * .03 + (o.B - o.A).normalized() * o.way * .45)); if s: o.way = -o.way
	var before: float = o.u; o.u = clampf(o.u + o.way * o.v * dt / o.L, 0.0, 1.0); var gone := absf(o.u - before) * float(o.L); o.run += gone / float(LOOK[o.kind][6]); var d: Vector3 = (o.B - o.A).normalized() * o.way; o.pos = o.A.lerp(o.B, o.u)
	var face: Vector3 = d; o.n.global_transform = Transform3D(stand(Vector3.UP, _turn(-o.n.global_basis.z, face, dt)), o.pos); o.n.set_instance_shader_parameter("pose", Vector4(o.run, clampf(o.v / fast * 1.3, 0, 1), 0, o.bend))
	if o.v > .5: o["pat"] = float(o.get("pat", 0.0)) - dt; if o.pat < 0.0: o.pat = 1.3; Sfx.at("scurry", o.pos, -17.0 if rat else -23.0, .8 if rat else 1.1); w.stir(o.pos + Vector3.UP * .02, d * o.v * .35, .14, .05)
	if (o.u <= 0.0 or o.u >= 1.0) and o.v > .1 and (o.u <= 0.0) == (o.way < 0.0): o.state = "hid"; o.v = 0.0; o.t = rng.randf_range(14, 50) * (1.6 if alarm else 1.0)
## swings round on the spot, the short way
static func _turn(a: Vector3, b: Vector3, dt: float) -> Vector3: var y := lerp_angle(atan2(a.x, a.z), atan2(b.x, b.z), 1.0 - exp(-dt * 16.0)); return Vector3(sin(y), 0, cos(y))
func _squeak(o: Dictionary, chance: float) -> void: if rng.randf() < chance: Sfx.at("squeak", o.pos, -14.0, .75 if o.kind == "rat" else 1.1)
# ---------------------------------------------------------------- cluster flies: come in for the winter, wake on the warm side of the glass
func _flies(id: String, n: int) -> void:
	for op in w.builder.openings:
		if op.get("type", "") != "window" or not op.has("_x") or not id in op.get("_sides", []): continue
		var x: Transform3D = op._x; var W := float(op.w); var H := float(op.h)
		for i in n: a.append({"kind": "fly", "n": _node("fly", false), "state": "sit", "t": rng.randf_range(1, 9), "x": x, "W": W, "H": H, "p": Vector2(rng.randf_range(-.4, .4) * W, H * rng.randf_range(.05, .95)), "ang": rng.randf() * TAU, "run": 0.0, "pos": x.origin, "from": Vector3.ZERO, "seed": rng.randf() * 90.0})
		var dead := MultiMesh.new(); dead.transform_format = MultiMesh.TRANSFORM_3D; dead.mesh = Kit.mesh("fly_dead"); dead.instance_count = n * 3
		for i in n * 3: dead.set_instance_transform(i, Transform3D(Basis(Vector3.UP, rng.randf() * TAU).scaled(Vector3.ONE * rng.randf_range(.8, 1.1)), x * Vector3(rng.randf_range(-.44, .44) * W, .002, rng.randf_range(.02, .075))))
		var mi := MultiMeshInstance3D.new(); mi.multimesh = dead; mi.material_override = mat("fly_dead"); mi.layers = StageProps.INDOOR; mi.gi_mode = GeometryInstance3D.GI_MODE_DYNAMIC; mi.visibility_range_end = 5.0; add_child(mi)
func _fly(o: Dictionary, dt: float) -> void:
	var x: Transform3D = o.x; var up := x.basis.z.normalized(); o.t -= dt; var pose := Vector4(o.run, 0, 0, 0)
	if o.state == "sit":
		if o.t <= 0.0:
			var r := rng.randf()
			if r < .55: o.state = "walk"; o.t = rng.randf_range(.3, 1.8); o.ang += rng.randfn(0, 1.0)
			elif r < .72 or _near(o.pos)[1] < .9: o.state = "air"; o.t = rng.randf_range(1.2, 3.6); o["T"] = o.t; o.from = o.pos; o["to"] = Vector2(rng.randf_range(-.4, .4) * o.W, o.H * rng.randf_range(.1, .95)); Sfx.at("fly_buzz", o.pos, -21.0, rng.randf_range(.95, 1.1))
			else: o.t = rng.randf_range(1, 7)
	elif o.state == "walk":
		var d := Vector2.from_angle(o.ang) * dt * .035; var np: Vector2 = o.p + d; o.run += .035 * dt / .007; pose = Vector4(o.run, 1, 0, 0)
		if absf(np.x) > o.W * .44 or np.y < .03 or np.y > o.H - .05: o.ang += PI * .6
		else: o.p = np
		if o.t <= 0.0: o.state = "sit"; o.t = rng.randf_range(.6, 8.0)
	elif o.state == "air":
		var k := 1.0 - clampf(o.t / o.T, 0, 1); var s: float = clock * 5.0 + o.seed; var loop := Vector3(sin(s * 1.3) + sin(s * 2.9) * .5, sin(s * 1.7) * .8, 1.1 + cos(s * 2.1) * .8) * .16 * sin(PI * k); var tgt: Vector3 = x * Vector3(o.to.x, o.to.y, .012)
		var np: Vector3 = o.from.lerp(tgt, smoothstep(.55, 1.0, k)) + x.basis * loop; var v: Vector3 = np - o.pos; o.pos = np; if v.length() > 1e-4 and absf(v.normalized().y) < .98: o.n.global_transform = Transform3D(stand(Vector3.UP, v), np)
		o.n.visible = true; o.n.set_instance_shader_parameter("pose", Vector4(o.seed, 0, 1, 0)); if o.t <= 0.0: o.state = "sit"; o.p = o.to; o.t = rng.randf_range(1, 6)
		return
	o.pos = x * Vector3(o.p.x, o.p.y, .012); o.n.visible = true; var dir := x.basis * Vector3(cos(o.ang), sin(o.ang), 0); o.n.global_transform = Transform3D(stand(up, dir), o.pos); o.n.set_instance_shader_parameter("pose", pose)
# ---------------------------------------------------------------- spiders
func _spiders(id: String, q: Array) -> void:
	var r: Dictionary = w.builder.rooms[id]
	for i in int(q[0]):      # cellar spiders, belly up under the ceiling by the corners where the webs are
		var c: Vector2 = r["in"][i % r["in"].size()]; var m := Vector2.ZERO; for v in r.poly: m += v / r.poly.size()
		var d := (m - c).normalized(); var at := c + d.rotated(rng.randfn(0, .45)) * rng.randf_range(.22, .5); a.append({"kind": "spider_cellar", "n": _node("spider_cellar"), "state": "hang", "t": 0.0, "pos": _under(Vector3(at.x, r.y + r.h - rng.randf_range(.07, .30), at.y)), "yaw": rng.randf() * TAU, "whirl": 0.0, "seed": rng.randf() * 9.0})
	for i in int(q[1]):
		var P: PackedVector2Array = r["in"]; var e := rng.randi() % P.size(); var p := P[e].lerp(P[(e + 1) % P.size()], [.06, .94][i % 2]); var n := StageBuilder.edge_n(r.poly, e); var up := Vector3(n.x, 0, n.y); a.append({"kind": "spider_house", "n": _node("spider_house"), "state": "sit", "t": 0.0, "pos": Vector3(p.x, r.y + rng.randf_range(1.2, 2.3), p.y) + up * .003, "up": up, "dir": Vector3.UP.rotated(up, rng.randf() * TAU), "run": 0.0, "v": 0.0, "y0": r.y})
## clear of the beams, so it hangs where it can be seen
func _under(p: Vector3) -> Vector3: var h := get_world_3d().direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(p + Vector3.DOWN * 1.2, p + Vector3.UP * .12)); return h.position + Vector3.DOWN * .035 if h else p
func _spider(o: Dictionary, dt: float) -> void:
	o.n.visible = true
	if o.kind == "spider_cellar":      # touched or breathed on, it whirls round in its web until it is only a blur
		var g := 0.0; for s in w.air.q: if s.p.distance_to(o.pos) < .9: g = maxf(g, s.v.length())
		if g > .5 or _lit(o.pos) and _near(o.pos)[1] < 1.3: o.whirl = minf(o.whirl + dt * 2.0, 1.0)
		else: o.whirl = maxf(o.whirl - dt * .35, 0.0)
		var k: float = o.whirl; var s: float = clock * 26.0; var off := Vector3(cos(s), 0, sin(s)) * .012 * k + Vector3(sin(clock * .7 + o.seed), 0, cos(clock * .5 + o.seed)) * .0015; o.n.global_transform = Transform3D(Basis(Vector3.UP, o.yaw), o.pos + off); return
	o.t -= dt; if o.t <= 0.0 and (_lit(o.pos) and _near(o.pos)[1] < 3.0 or rng.randf() < dt * .02): o.t = rng.randf_range(.35, .9); o.v = .42; o.dir = (Vector3.UP * (1.0 if o.pos.y > o.y0 + 1.0 else 2.0)).rotated(o.up, rng.randfn(0, .8)).normalized(); o["rest"] = rng.randf_range(3, 9)
	if o.v > 0.0:
		var np: Vector3 = o.pos + o.dir * o.v * dt; o.run += o.v * dt / .035
		var h := get_world_3d().direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(np + o.up * .06, np - o.up * .06)); if h.is_empty() or absf((h.position - np).dot(o.up)) > .03 or np.y > o.y0 + 2.7: o.dir = -o.dir
		else: o.pos = np
		if o.t <= 0.0: o.v = 0.0; o.t = o.rest
	o.n.global_transform = Transform3D(stand(o.up, o.dir), o.pos); o.n.set_instance_shader_parameter("pose", Vector4(o.run, 1.0 if o.v > 0.0 else 0.0, 0, 0))
# ---------------------------------------------------------------- things that live in the damp
## q: {level, at [x, z], r, silverfish, woodlouse, beetle}
func _damp(q: Dictionary) -> void:
	var y := 0.0; for l in w.def.levels: if l.id == q.level: y = float(l.y)
	for k in ["silverfish", "woodlouse", "beetle"]:
		for i in int(q.get(k, 0)): var p := Vector2(q.at[0], q.at[1]) + Vector2.from_angle(rng.randf() * TAU) * sqrt(rng.randf()) * float(q.r); a.append({"kind": k, "n": _node(k, k == "beetle"), "state": "sit", "t": rng.randf_range(0, 5), "home": Vector3(q.at[0], y, q.at[1]), "R": float(q.r), "pos": Vector3(p.x, y + .001, p.y), "ang": rng.randf() * TAU, "run": 0.0, "fear": 0.0})
func _crawl(o: Dictionary, dt: float) -> void:
	var fast: float = {"silverfish": .34, "woodlouse": .035, "beetle": .16}[o.kind]; o.t -= dt; var lit := _lit(o.pos); o.fear = 1.6 if lit else maxf(o.fear - dt, 0.0); var go: bool = o.state == "walk" or o.fear > 0.0; var v := 0.0
	if go:
		v = fast * (1.0 if o.fear > 0.0 else .35); if o.fear > 0.0 and lit: var p: Player = _near(o.pos)[0]; if p: var d: Vector3 = o.pos - p.global_position; o.ang = lerp_angle(o.ang, atan2(d.z, d.x) + sin(clock * 3.0 + o.R * 9.0) * .7, dt * 6.0)
		o.ang += sin(clock * 1.7 + o.home.x + o.run) * dt * 1.5; var np: Vector3 = o.pos + Vector3(cos(o.ang), 0, sin(o.ang)) * v * dt
		if Vector2(np.x - o.home.x, np.z - o.home.z).length() > o.R * 1.5: o.ang = atan2(o.home.z - np.z, o.home.x - np.x)
		else: o.pos = np
		o.run += v * dt / float(LOOK[o.kind][6])
	if o.t <= 0.0: o.state = "walk" if o.state == "sit" and rng.randf() < .6 else "sit"; o.t = rng.randf_range(1, 7)
	o.n.visible = w.water_depth(o.pos) <= 0.0; o.n.global_transform = Transform3D(stand(Vector3.UP, Vector3(cos(o.ang), 0, sin(o.ang))), o.pos); o.n.set_instance_shader_parameter("pose", Vector4(o.run, 1.0 if go else 0.0, 0, .25 * sin(o.run * .6)))
# ---------------------------------------------------------------- bats, wintering under the ridge; and a moth that has found your lamp
## q: {at [x, z], n, room, loop [x0, z0, x1, z1]}
func _bats(q: Dictionary) -> void:
	var r: Dictionary = w.builder.rooms[q.room]
	for i in int(q.n):
		var p := Vector2(q.at[0], q.at[1]) + (Vector2((i % 2) * .046 - .02 + rng.randfn(0, .006), (i / 2) * .052 + rng.randfn(0, .008)) if i else Vector2(.03, -.19)); var y: float = r.y + w.builder.ceil_at(r, p) - float(q.get("drop", .03)); var f := {} if i else {"fly": _node("bat_fly"), "loop": q.loop, "y": r.y + 1.75}
		var o := {"kind": "bat_hang", "n": _node("bat_hang"), "state": "hang", "t": 0.0, "pos": Vector3(p.x, y, p.y), "yaw": rng.randfn(0, .5) + PI * .5, "seed": rng.randf() * 9.0}; o.merge(f); a.append(o)
func _bat(o: Dictionary, dt: float) -> void:
	if o.state == "hang":
		o.n.visible = true; var k := sin(clock * .8 + o.seed); o.n.global_transform = Transform3D(Basis(Vector3.UP, o.yaw) * Basis(Vector3.RIGHT, .02 * k), o.pos); o.t -= dt
		if o.has("fly") and o.t <= 0.0: var q := _near(o.pos); if q[1] < 3.6 and (_lit(o.pos) or q[0].speed_now > 2.2 and q[1] < 2.6): o.state = "out"; o.t = 0.0; o["at"] = o.pos + Vector3.DOWN * .1; o["v"] = Vector3.DOWN * .6; o["turns"] = rng.randf_range(9, 15); Sfx.at("bat_wing", o.pos, -7.0)
		return
	o.n.visible = false; var f: MeshInstance3D = o.fly; f.visible = true; o.t += dt; var L: Array = o.loop; var th: float = o.t * 2.1; var home: bool = o.t > o.turns
	var tgt = Vector3(lerpf(L[0], L[2], .5 + .5 * cos(th)), o.y + .22 * sin(o.t * 3.7), lerpf(L[1], L[3], .5 + .5 * sin(th))) if not home else o.pos + Vector3.DOWN * .10
	o.v = (o.v as Vector3).lerp((tgt - o.at).limit_length(1.0) * (4.6 if not home else 3.0), 1.0 - exp(-dt * 4.5)); var np: Vector3 = o.at + o.v * dt; o.at = np; var d: Vector3 = o.v.normalized(); var turn: float = clampf((-f.global_basis.z).cross(d).y * 3.0, -.8, .8)
	if absf(d.y) < .97: f.global_transform = Transform3D(stand(Vector3.UP, d).rotated(d, -turn), np)
	f.set_instance_shader_parameter("pose", Vector4(0, 0, .75 + .25 * sin(o.t * 5.0), 0)); w.stir(np, o.v * .35, .4, .03)
	o["snd"] = float(o.get("snd", 1.6)) - dt; if o.snd < 0.0: o.snd = 1.9; Sfx.at("bat_wing", np, -11.0)
	if home and np.distance_to(tgt) < .16: o.state = "hang"; o.t = rng.randf_range(70, 140); f.visible = false
func _moth(o: Dictionary, dt: float) -> void:
	o.t -= dt; var p: Player = null; for q: Player in w.players(): if is_instance_valid(q) and q.is_inside_tree() and q.local and q.room != "" and q.level in ["first", "second", "attic"] and (q.torch.visible or q.lamp.visible): p = q
	if p == null: o.n.visible = false; o.t = maxf(o.t, 6.0); o.state = "away"; return
	var l: SpotLight3D = p.torch if p.torch.visible else p.lamp
	if o.state == "away":
		if o.t > 0.0: return
		o.state = "in"; o.t = rng.randf_range(9, 20); o.pos = l.global_position - l.global_basis.z * 2.4 + l.global_basis.x * (1.8 if rng.randf() < .5 else -1.8) + Vector3.UP * .4
	var s: float = clock * 2.6 + o.seed; var out: float = smoothstep(1.2, 0.0, o.t) * 3.0; var tgt := l.global_position - l.global_basis.z * (1.15 + .45 * sin(s * .9)) + l.global_basis.x * (sin(s * 1.9) * .30 + sin(s * 4.3) * .12 + out) + l.global_basis.y * (cos(s * 1.4) * .24 + sin(s * 5.1) * .10)
	var np: Vector3 = o.pos + (tgt - o.pos) * (1.0 - exp(-dt * 3.2)); var v: Vector3 = np - o.pos; o.pos = np; o.n.visible = true; if v.length() > 1e-4 and absf(v.normalized().y) < .97: o.n.global_transform = Transform3D(stand((Vector3.UP + v.normalized() * -.5).normalized(), v), np)
	o.n.set_instance_shader_parameter("pose", Vector4(o.seed, 0, 1, 0)); if o.t <= 0.0: o.state = "away"; o.t = rng.randf_range(25, 80); o.n.visible = false
func _process(dt: float) -> void:
	clock += dt; var cams: Array[Vector3] = []; for p: Player in w.players(): if is_instance_valid(p) and p.local and p.cam: cams.append(p.cam.global_position)
	var c := get_viewport().get_camera_3d(); if c: cams.append(c.global_position)
	for o in a:
		if o.kind != "moth" and o.kind != "strand" and o.state != "out":      # nobody there to see it
			var r: float = LOOK[o.kind][5] + 1.0; var near := false; for q in cams: near = near or q.distance_squared_to(o.pos) < r * r
			if not near: o.n.visible = false; continue
		match o.kind:
			"mouse", "rat": _run(o, dt)
			"fly": _fly(o, dt)
			"spider_house", "spider_cellar": _spider(o, dt)
			"bat_hang": _bat(o, dt)
			"moth": _moth(o, dt)
			"strand": _snap(o)
			_: _crawl(o, dt)
