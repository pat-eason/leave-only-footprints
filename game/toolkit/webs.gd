class_name Webs
## Spiders' work, thread by thread. A comb-footed spider fills a corner with a loose tangle; a funnel weaver lays a dished sheet with a tube at the back;
## what is left of either after some years hangs in dusty strings. x and z run along the two walls of a corner, y up; the corner is the origin.
var st := SurfaceTool.new()
var r := RandomNumberGenerator.new()
func _init(s: int) -> void: r.seed = s; st.begin(Mesh.PRIMITIVE_TRIANGLES)
static func all() -> Dictionary:
	var o := {}
	for i in 4: var w := Webs.new(100 + i); w.tangle(.62 + .06 * i, [46, 60, 38, 70][i]); o["cobweb_corner_%d" % i] = w.done()
	for i in 2: var w := Webs.new(200 + i); w.sheet(.34 + .08 * i); o["cobweb_sheet_%d" % i] = w.done()
	for i in 4: var w := Webs.new(300 + i); w.strings([5, 9, 3, 7][i]); o["cobweb_string_%d" % i] = w.done()
	return o
func done() -> ArrayMesh: st.set_material(Mats.get_mat("web")); return st.commit()
## a thread through these points; wide = half its width; free = how far each point can swing (0 tied)
func thread(p: PackedVector3Array, wide: float, dust: float, free: PackedFloat32Array) -> void:
	var id := r.randf(); var run := r.randf(); var prev := []
	for i in p.size():
		var t := (p[mini(i + 1, p.size() - 1)] - p[maxi(i - 1, 0)]).normalized(); if i > 0: run += p[i].distance_to(p[i - 1])
		var clot := wide * (1.0 + (2.6 * dust * pow(r.randf(), 5.0)) + .5 * r.randf()); var now := [p[i], t, clot, free[i], run]
		if i > 0: for k in [[prev, -1.0], [prev, 1.0], [now, 1.0], [prev, -1.0], [now, 1.0], [now, -1.0]]: var a: Array = k[0]; st.set_normal(a[1]); st.set_uv(Vector2(k[1], a[4])); st.set_uv2(Vector2(a[2], a[3])); st.set_color(Color(dust, id, 0)); st.add_vertex(a[0])
		prev = now
## tied at both ends, sagging under its dust
func span(a: Vector3, b: Vector3, wide: float, dust: float, sag: float, n := 7, base := 0.0) -> PackedVector3Array:
	var p := PackedVector3Array(); var f := PackedFloat32Array(); var L := a.distance_to(b); var off := Vector3(r.randfn(0, 1), 0, r.randfn(0, 1)) * L * .02
	for i in n + 1: var t := i / float(n); var k := 4.0 * t * (1.0 - t); p.append(a.lerp(b, t) + (Vector3.DOWN * sag * L + off) * k); f.append(base + k * minf(L * 2.2, 1.0))
	thread(p, wide, dust, f); return p
## one end tied; the loose end hangs and curls
func hang(a: Vector3, L: float, wide: float, dust: float, base := 0.0) -> void:
	var p := PackedVector3Array(); var f := PackedFloat32Array(); var q := a; var lean := Vector3.ZERO; var d := Vector3(r.randfn(0, .4), -.6, r.randfn(0, .4)).normalized(); var n := 9
	for i in n + 1: p.append(q); f.append(base + (i / float(n)) * (.4 + L)); lean = lean * .7 + Vector3(r.randfn(0, .10), 0, r.randfn(0, .10)); d = (d + lean + Vector3.DOWN * .35).normalized(); q += d * L / n
	thread(p, wide, dust, f)
func tangle(s: float, n: int) -> void:
	var on := func(k: int) -> Vector3:
		var a := s * pow(r.randf(), .7); var b := s * r.randf() * (1.0 - .6 * a / s); return Vector3(a, -b, 0) if k == 0 else Vector3(0, -b, a) if k == 1 else Vector3(a, 0, b)
	var lines: Array[PackedVector3Array] = []
	for i in n / 3: var k := r.randi() % 3; lines.append(span(on.call(k), on.call((k + 1 + r.randi() % 2) % 3), r.randf_range(.00008, .00026), r.randf_range(.3, .9), r.randf_range(.05, .24), 11))
	for i in n * 4:      # the tangle proper: short threads from one line to the next, thickest towards the corner
		var a := lines[r.randi() % lines.size()]; var b := lines[r.randi() % lines.size()]; var p := a[r.randi_range(1, a.size() - 2)]; var q := b[r.randi_range(1, b.size() - 2)]
		if p.distance_to(q) > s * .55 or p.distance_to(q) < .015: continue
		var l := span(p, q, r.randf_range(.00008, .00026), r.randf_range(.2, .9), r.randf_range(.0, .30), 5, .55); if r.randf() < .3: lines.append(l)
	for i in n / 5: var a := lines[r.randi() % lines.size()]; hang(a[r.randi_range(1, a.size() - 2)], r.randf_range(.06, .42) * s, r.randf_range(.00014, .00045), r.randf_range(.8, 1.0), .5)
func sheet(s: float) -> void:
	var edge := func(t: float) -> Vector3: return Vector3(s * t * 2.0, .02 * sin(t * 9.0), 0) if t < .5 else Vector3(0, .02 * cos(t * 7.0), s * (t - .5) * 2.0)
	var dish := func(x: float, z: float) -> float: var m := 1.0 - clampf((x + z) / s, 0, 1); return -.05 * sin(PI * clampf(m, 0, 1)) - .09 * exp(-(x * x + z * z) / .0035)      # the funnel's mouth, back in the corner
	for i in 190:
		var a := Vector2(r.randf(), r.randf()) * s; var an := r.randf() * TAU; var L := r.randf_range(.05, .22); var b := a + Vector2.from_angle(an) * L; if a.x + a.y > s or b.x + b.y > s * 1.05 or b.x < 0 or b.y < 0: continue
		var p := PackedVector3Array(); var f := PackedFloat32Array()
		for k in 5: var q := a.lerp(b, k / 4.0); p.append(Vector3(q.x, dish.call(q.x, q.y), q.y)); f.append(.25)
		thread(p, r.randf_range(.00008, .00022), r.randf_range(.3, 1.0), f)
	for i in 16: var q := Vector2(r.randf(), r.randf()) * s * .5; span(Vector3(q.x, dish.call(q.x, q.y), q.y), (edge.call(r.randf()) as Vector3) + Vector3.UP * r.randf_range(.05, .22), r.randf_range(.00008, .0002), .4, .02)
	for i in 5: var t := r.randf(); hang(Vector3(s * t, -.02, s * (1.0 - t)), r.randf_range(.03, .12), .0005, .9)
func strings(n: int) -> void:
	for i in n: hang(Vector3(r.randfn(0, .10), 0, r.randfn(0, .10)), r.randf_range(.06, .20) if i else r.randf_range(.28, .62), r.randf_range(.0002, .0007), r.randf_range(.75, 1.0))
	for i in n / 2: var a := Vector3(r.randfn(0, .1), 0, r.randfn(0, .1)); span(a, a + Vector3(r.randfn(0, .14), 0, r.randfn(0, .14)), .0005, .9, r.randf_range(.3, .9))
## what spiders have done since with the lamps, the balustrades and the bottoms of corners. Its own dice, and none of it is in the traced light.
static func dress(w: StageWorld, props: Array) -> void:
	var r := RandomNumberGenerator.new(); r.seed = 41; var b := w.builder
	for q in props:
		if not String(q.get("m", "")).begins_with("Chandelier") or not q.has("at"): continue
		var it := Kit.inst(q.m); var bx := AABB(); for m in ([it] if it is MeshInstance3D else it.find_children("*", "MeshInstance3D", true, false)): bx = m.get_aabb() if bx.size == Vector3.ZERO else bx.merge(m.get_aabb())
		it.free(); var g := Webs.new(r.randi()); var R := minf(bx.size.x, bx.size.z) * .5; var top := bx.end.y; var arm := bx.position.y + bx.size.y * .42; var pts := []
		for i in 9: var an := i * TAU / 9.0 + r.randf() * .3; pts.append(Vector3(cos(an) * R * .86, arm + r.randf_range(-.05, .06), sin(an) * R * .86))
		for i in 9: g.span(pts[i], pts[(i + 1 + r.randi() % 2) % 9], r.randf_range(.0001, .0003), r.randf_range(.5, 1.0), r.randf_range(.08, .35), 9); g.span(pts[i], Vector3(0, lerpf(arm, top, r.randf_range(.3, .95)), 0), r.randf_range(.0001, .0002), .7, r.randf_range(.02, .12), 8)
		for i in 7: g.hang(pts[r.randi() % 9], r.randf_range(.05, .28), .0003, .95)
		_put(w, g, Transform3D(Basis(Vector3.UP, deg_to_rad(float(q.get("rot", 0)))), Vector3(q.at[0], float(b.rooms[q.room].y) + float(q.get("y", 0.0)), q.at[1])), 14.0)
	for q in w.def.get("rails", []):
		var y := 0.0; for l in w.def.levels: if l.id == q.level: y = float(l.y)
		var A := Vector3(q.a[0], y, q.a[1]); var B := Vector3(q.b[0], y, q.b[1]); var L := A.distance_to(B); var d := (B - A) / L; var g := Webs.new(r.randi()); var u := .15
		while u < L - .3:
			var s := r.randf_range(.10, .30); for i in 2 + r.randi() % 5: g.span(d * (u + r.randf_range(-.02, .02)) + Vector3.UP * r.randf_range(.12, .84), d * (u + s) + Vector3.UP * r.randf_range(.10, .84), r.randf_range(.00008, .0002), r.randf_range(.4, .9), r.randf_range(.02, .3), 6)
			if r.randf() < .4: g.hang(d * u + Vector3.UP * .8, r.randf_range(.08, .25), .0003, .9)
			u += s + r.randf_range(.0, .7)
		_put(w, g, Transform3D(Basis(), A), 8.0)
	var floor_: Array[Array] = [[], []]
	for id in b.rooms:
		var rm: Dictionary = b.rooms[id]; if rm.def.get("minor", false): continue
		var p: PackedVector2Array = rm["in"]
		for i in p.size():
			if r.randf() > .38: continue
			var a := p[i]; var X := (p[(i + 1) % p.size()] - a).normalized(); var Z := (p[(i - 1 + p.size()) % p.size()] - a).normalized(); if absf(X.dot(Z)) > .3: continue
			var at := Vector3(a.x, float(rm.y) + r.randf_range(.24, .42), a.y); if w.water_top > at.y: continue
			var near := false; for o in b.openings: near = near or o.level == rm.def.level and Vector2(o.at[0], o.at[1]).distance_to(a) < float(o.w) * .5 + .3
			if not near: floor_[r.randi() % 2].append(Transform3D(Basis(Vector3(X.x, 0, X.y), Vector3.UP, Vector3(Z.x, 0, Z.y)), at))
	for k in 2: var mm := b._multi(w, "cobweb_sheet_%d" % k, floor_[k], 9.0); if mm: mm.layers = StageProps.INDOOR; mm.gi_mode = GeometryInstance3D.GI_MODE_DYNAMIC; mm.extra_cull_margin = .3
static func _put(w: StageWorld, g: Webs, x: Transform3D, see: float) -> void:
	var n := MeshInstance3D.new(); n.mesh = g.done(); n.transform = x; n.name = "cobweb"; n.layers = StageProps.INDOOR; n.gi_mode = GeometryInstance3D.GI_MODE_DYNAMIC; n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; n.extra_cull_margin = .3; n.visibility_range_end = see; w.add_child(n)
