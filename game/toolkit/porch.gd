class_name Porch
## A raised wooden porch or stoop: {rect, y, dir (side the steps are on), step_at, step_w, roof: height or 0, posts: [x or z of each post], lost: share of floorboards gone}
## Stone piers under the posts with framed lattice between them, steps closed in at both sides, turned posts, railings and a handrail.
## Worked out in the porch's own frame: x along the front, y up from the floor, z out towards the steps.
var b: StageBuilder; var g := Geo.new(); var n := Node3D.new(); var F: Transform3D; var s: Outside.Sheet; var tr: Material; var bd: Material; var r := RandomNumberGenerator.new()
var W := 0.0; var D := 0.0; var H := 0.0      # width, depth, floor to ground
func _init(sb: StageBuilder, p: Dictionary) -> void:
	b = sb; n.name = "Porch"; b.root.add_child(n); r.seed = hash(str(p.rect)); tr = Mats.get_mat(b.def.get("ext_trim", "trim_green")); bd = Mats.get_mat("deck_out"); s = Outside.Sheet.new(Mats.get_mat("slat_out"))
	var q: Array = p.rect; var y: float = p.get("y", 0.0) - .04; var d: Vector3 = StageBuilder.DIR[p.dir]; var along_x := absf(d.z) > .5; H = y - float(b.def.get("ground_y", -.9)); W = (q[2] - q[0]) if along_x else (q[3] - q[1]); D = (q[3] - q[1]) if along_x else (q[2] - q[0])
	F = Transform3D(Basis(Vector3.UP.cross(d), Vector3.UP, d), Vector3((q[0] + q[2]) * .5, y, (q[1] + q[3]) * .5))
	var sa := float(p.get("step_at", 0.0)); var sw := float(p.get("step_w", 1.8)); var rf := float(p.get("roof", 0.0)); var px := []; var mid := F.origin.x if along_x else F.origin.z; var sg: float = F.basis.x.x + F.basis.x.z
	if p.get("posts") is Array: for v in p.posts: px.append((float(v) - mid) * sg)
	else: px = [-W * .5 + .12, W * .5 - .12]
	px.sort(); _floor(float(p.get("lost", .03))); _skirt(px, sa, sw); _steps(sa, sw, rf > 0.0)
	if rf > 0.0: _roof(px, sa, sw, rf)
	s.commit(n, "Lattice"); var lat := n.get_node_or_null("Lattice"); if lat: lat.set_meta("stops", true)      # the light tracer has to know the sky does not get in under here
	g.commit(n, "porch")
func board(m: Material, at: Vector3, size: Vector3, turn := Basis(), solid := false) -> void: g.box(m, F * Transform3D(turn, at), size, solid)
func beam(a: Vector3, z: Vector3, w: float, h: float) -> void: StageBuilder._beam(g, tr, F * a, F * z, w, h)
func _floor(lost: float) -> void:
	var k := int(W / .14)
	for i in k: if r.randf() > lost: board(bd, Vector3(-W * .5 + (i + .5) * W / k, -.015 - r.randf() * .006, 0), Vector3(W / k - .008, .03, D + .03), Basis(Vector3.RIGHT, r.randf_range(-.004, .004)))
	b._box_body(n, F * Transform3D(Basis(), Vector3(0, -.06, 0)), Vector3(W, .12, D)); board(tr, Vector3(0, -.13, D * .5 + .012), Vector3(W + .05, .20, .03))
	for e in [-1.0, 1.0]: board(tr, Vector3(e * (W * .5 + .012), -.13, 0), Vector3(.03, .20, D))
# ---------------------------------------------------------------- lattice
func _skirt(px: Array, sa: float, sw: float) -> void:
	var st := Mats.get_mat("stone"); var top := -.23; var low := -H + .035; var zf := D * .5 - .02; var hw := .15
	for x: float in px: board(st, Vector3(x, (top - H - .12) * .5, D * .5 - .16), Vector3(hw * 2, H + .12 + top, .30))
	for i in px.size() - 1:
		var a: float = px[i] + hw; var z: float = px[i + 1] - hw; if z - a < .2 or (a > sa - sw * .5 - .1 and z < sa + sw * .5 + .1): continue
		var m := 2 if z - a > 1.75 else 1
		for j in m: _panel(Transform3D(Basis(), Vector3(a + (z - a) * j / m, low, zf)), (z - a) / m, top - low, i == px.size() - 2)
	for e in [-1.0, 1.0]:      # the two ends, back to the wall of the house
		var L := D - .31; _panel(Transform3D(Basis(Vector3.UP, e * PI * .5), Vector3(e * (W * .5 - .02), low, D * .5 - .31 if e > 0 else -D * .5)), L, top - low, false)
		board(st, Vector3(e * (W * .5 - .16), (top - H - .12) * .5, D * .5 - .16), Vector3(.30, H + .12 + top, .30))
## a frame of boards with two layers of thin slats behind it. An animal has been in and out of one of them.
func _panel(x: Transform3D, w: float, h: float, den: bool) -> void:
	var f := .075; for q in [[w * .5, f * .5, w, .022], [w * .5, h - f * .5, w, .022]]: g.box(tr, F * x * Transform3D(Basis(), Vector3(q[0], q[1], 0)), Vector3(q[2], f, q[3]))
	for u in [f * .5, w - f * .5]: g.box(tr, F * x * Transform3D(Basis(), Vector3(u, h * .5, -.001)), Vector3(f, h - f * 2 + .004, .020))
	var fr := PackedVector2Array([Vector2(f * .5, f * .5), Vector2(w - f * .5, f * .5), Vector2(w - f * .5, h - f * .5), Vector2(f * .5, h - f * .5)]); var step := .079; var hole := Vector2(w * r.randf_range(.3, .7), .10)
	for lay in 2:
		var dv := Vector2(1, 1).normalized() if lay == 0 else Vector2(1, -1).normalized(); var nv := dv.orthogonal(); var lo := INF; var hi := -INF
		for c in fr: lo = minf(lo, c.dot(nv)); hi = maxf(hi, c.dot(nv))
		var o := lo + step * r.randf_range(.3, .7)
		while o < hi:
			var ln := PackedVector2Array([nv * o - dv * 9.0, nv * o + dv * 9.0]); var cut := Geometry2D.intersect_polyline_with_polygon(ln, fr); o += step + r.randfn(0, .0012); if cut.is_empty() or r.randf() < .022: continue
			var a: Vector2 = cut[0][0]; var z: Vector2 = cut[0][cut[0].size() - 1]; if r.randf() < .03: z += nv * r.randf_range(-.02, .02) - dv * .03      # come off its nail
			var L := a.distance_to(z); var k := maxi(1, int(L / .11)); var worn := r.randf(); var t0 := r.randf() * 9.0
			for j in k:
				var p0 := a.lerp(z, j / float(k)); var p1 := a.lerp(z, (j + 1) / float(k)); var md := (p0 + p1) * .5; if den and md.distance_to(hole) < .15 + .03 * sin(o * 91.0): continue
				var bare := clampf(smoothstep(.45, .95, worn * .6 + .5 * (sin(t0 + md.x * 17.0) * .5 + .5) * r.randf_range(.7, 1.2)) + .8 * smoothstep(.16, .0, md.y), 0, 1); var c := Color(.86, .82, .69).lerp(Color(.40, .365, .315), bare).lerp(Color(.17, .19, .10), .55 * smoothstep(.22, .02, md.y)) * r.randf_range(.90, 1.06); c.a = .88 - .25 * smoothstep(.2, .0, md.y)
				_slat(F * x, p0, p1, nv * .0185, -.012 - .007 * lay, .0065, c, Vector2(t0 + j * .11, lay * .5))
			o += 0.0
func _slat(x: Transform3D, a: Vector2, z: Vector2, h: Vector2, d: float, t: float, c: Color, uv: Vector2) -> void:
	var L := a.distance_to(z); var v := func(p: Vector2, q: float) -> Vector3: return x * Vector3(p.x, p.y, q)
	for e in [[a - h, z - h, d, a + h, z + h, d, Vector3(0, 0, 1), .037], [a - h, z - h, d - t, a + h, z + h, d - t, Vector3(0, 0, -1), .037], [a + h, z + h, d, a + h, z + h, d - t, Vector3(h.x, h.y, 0), t], [a - h, z - h, d, a - h, z - h, d - t, Vector3(-h.x, -h.y, 0), t]]:
		s.quad([v.call(e[0], e[2]), v.call(e[1], e[2]), v.call(e[4], e[5]), v.call(e[3], e[5])], (x.basis * e[6]).normalized(), [uv, uv + Vector2(L, 0), uv + Vector2(L, e[7]), uv + Vector2(0, e[7])], c)
# ---------------------------------------------------------------- steps
func _steps(sa: float, sw: float, grand: bool) -> void:
	var ns := maxi(2, int(round(H / .19))); var rh := H / ns; var go := .29; var z0 := D * .5
	for i in ns:
		if i < ns - 1: board(bd, Vector3(sa, -rh * (i + 1) - .02, z0 + .15 + i * go), Vector3(sw, .04, .315), Basis(), true)
		board(tr, Vector3(sa, -rh * (i + .5) - .02, z0 + .01 + i * go), Vector3(sw, rh, .02), Basis(), true)
	var ra := Vector3(sa, 0, z0); var rb := Vector3(sa, -H, z0 + ns * go); var zz := (F.basis * (rb - ra)).normalized(); var up := zz.cross(F.basis.x).normalized(); if up.y < 0: up = -up
	b._box_body(n, Transform3D(Basis(up.cross(zz), up, zz), F * ((ra + rb) * .5) + up * -.02), Vector3(sw, .08, ra.distance_to(rb) + .1), 16)
	var k := rh / go; var line := func(z: float) -> float: return -rh - k * (z - z0 - .307)      # through the noses of the treads
	var ze := z0 + .307 + (ns - 2) * go + .035; var foot := -H - .06; var deep := .20 * sqrt(1.0 + k * k); board(Mats.get_mat("stone"), Vector3(sa, -H - .045, ze + .12), Vector3(sw + .34, .15, .52), Basis(Vector3.UP, .012))
	for e in [-1.0, 1.0]:
		var xi = sa + e * sw * .5; var xo = xi + e * .042; var a: float = minf(line.call(z0) + .045, .0); var z: float = line.call(ze) + .045; var zk = z0 + (line.call(z0) + .045 - a) / k
		_slab(tr, xi, xo, [Vector2(z0, a), Vector2(zk, a), Vector2(ze, z), Vector2(ze, maxf(z - deep, foot)), Vector2(z0, a - deep)], true)      # the string: one long board that takes the ends of the treads
		var bw := .092; var m := int((ze - z0) / bw)
		for i in m:      # matched boards close the triangle under it
			var u0 := z0 + i * bw + .0025; var u1 := u0 + bw - .005; var t0: float = line.call(u0) + .06 - deep; var t1: float = line.call(u1) + .06 - deep; if t1 < foot + .03: break
			if grand or r.randf() > .10: _slab(tr, xi, xo - e * .016, [Vector2(u0, t0), Vector2(u1, t1), Vector2(u1, foot + r.randf() * .02), Vector2(u0, foot + r.randf() * .02)], false)
		if grand: _handrail(sa + e * (sw * .5 + .021), ze - .055, line)
		elif e > 0: _plain_rail(sa + e * (sw * .5 + .021), ze - .05, line)
## a board standing on edge between x0 and x1, its outline given in z and y
func _slab(m: Material, x0: float, x1: float, o: Array, lengthways: bool) -> void:
	var P := PackedVector2Array(o); var dr := (P[2] - P[1]).normalized() if lengthways else Vector2(0, 1); var ac := dr.orthogonal(); var off := r.randf() * 7.0; var uv := func(p: Vector2) -> Vector2: return Vector2(p.dot(dr) + off, p.dot(ac) + off * .3)
	for side: float in [x0, x1]:
		var N := F.basis * Vector3(signf(side - (x0 + x1) * .5), 0, 0); var t := Geometry2D.triangulate_polygon(P)
		for i in range(0, t.size(), 3): var a := P[t[i]]; var c := P[t[i + 1]]; var e := P[t[i + 2]]; g.tri(m, [F * Vector3(side, a.y, a.x), F * Vector3(side, c.y, c.x), F * Vector3(side, e.y, e.x)], N, [uv.call(a), uv.call(c), uv.call(e)], [], [], false)
	var mid := Vector2.ZERO; for p in P: mid += p / P.size()
	for i in P.size():
		var a := P[i]; var c := P[(i + 1) % P.size()]; var nn := (c - a).orthogonal().normalized(); if nn.dot((a + c) * .5 - mid) < 0: nn = -nn
		var L := a.distance_to(c); g.quad(m, [F * Vector3(x0, a.y, a.x), F * Vector3(x0, c.y, c.x), F * Vector3(x1, c.y, c.x), F * Vector3(x1, a.y, a.x)], F.basis * Vector3(0, nn.y, nn.x), [Vector2(off, 0), Vector2(off + L, 0), Vector2(off + L, absf(x1 - x0)), Vector2(off, absf(x1 - x0))], [], [], false)
func _handrail(x: float, z1: float, line: Callable) -> void:
	var z0 := D * .5 - .06; var y0: float = line.call(z0); var y1: float = line.call(z1); var top := y1 + .90; board(tr, Vector3(x, (top - H - .05) * .5, z1), Vector3(.115, top + H + .05, .115)); board(tr, Vector3(x, top + .012, z1), Vector3(.165, .028, .165)); board(tr, Vector3(x, top - .10, z1), Vector3(.135, .03, .135))
	b._trim(n, "newel_ball", F * Transform3D(Basis(), Vector3(x, top + .026, z1))); beam(Vector3(x, y0 + .78, z0), Vector3(x, y1 + .78, z1), .075, .05); beam(Vector3(x, y0 + .12, z0), Vector3(x, y1 + .12, z1), .05, .05); var m := int((z1 - z0 - .12) / .135)
	for i in m: if r.randf() > .10: var z := lerpf(z0 + .06, z1 - .06, (i + .5) / m); b._trim(n, "baluster_out", F * Transform3D(Basis(Vector3(1, 0, 0), r.randfn(0, .012)).scaled_local(Vector3(1, .635 / .74, 1)), Vector3(x, float(line.call(z)) + .135, z)))
	_guard(x, z0, y0, z1, y1)
func _plain_rail(x: float, z1: float, line: Callable) -> void:      # the kitchen steps: two posts and two lengths of plank, nailed up by somebody's handyman
	var z0 := D * .5 - .10; var y0: float = line.call(z0); var y1: float = line.call(z1); board(tr, Vector3(x + .03, .30, z0), Vector3(.085, 1.10, .085), Basis(Vector3(1, 0, 0), .02)); board(tr, Vector3(x + .03, (y1 + .86 - H - .05) * .5, z1), Vector3(.085, y1 + .86 + H + .05, .085), Basis(Vector3(0, 0, 1), -.03))
	for q in [[.82, .035, .09], [.42, .022, .085]]: beam(Vector3(x - .025, y0 + q[0], z0 - .06), Vector3(x - .025, y1 + q[0] - .01, z1 + .07), q[1], q[2])
	_guard(x, z0, y0, z1, y1)
func _guard(x: float, z0: float, y0: float, z1: float, y1: float) -> void:
	var a := F * Vector3(x, y0 + .45, z0); var c := F * Vector3(x, y1 + .45, z1); var zz := (c - a).normalized(); var xx := F.basis.x; b._box_body(n, Transform3D(Basis(xx, zz.cross(xx).normalized(), zz), (a + c) * .5), Vector3(.07, .85, a.distance_to(c)))
# ---------------------------------------------------------------- posts, railings, roof
func _roof(px: Array, sa: float, sw: float, rf: float) -> void:
	var zp := D * .5 - .12; var xe := W * .5 - .12; var zw := -D * .5 + .10; var turned := Vector3(1, (rf - .02) / 2.86, 1)
	for x: float in px: _post(Vector3(x, 0, zp), turned, rf)
	for i in px.size() - 1: var a := Vector3(px[i], 0, zp); var z := Vector3(px[i + 1], 0, zp); _crown(a, z, rf, Basis()); if absf((a.x + z.x) * .5 - sa) > sw * .5: _railing(a, z, Basis())
	for e in [-1.0, 1.0]:
		var a := Vector3(e * xe, 0, zp); var z := Vector3(e * xe, 0, zw); var B := Basis(Vector3.UP, PI * .5); _post(z, turned, rf); _crown(z if e > 0 else z, a, rf, B); _railing(z, a, B); beam(Vector3(e * xe, rf + .06, -D * .5), Vector3(e * xe, rf + .06, zp), .14, .16)
	beam(Vector3(-W * .5, rf + .06, zp), Vector3(W * .5, rf + .06, zp), .14, .16); var a0 := F * Vector3(0, rf + .75, -D * .5); var a1 := F * Vector3(0, rf + .1, D * .5 + .3); var x := F.basis.x; var N := (a1 - a0).cross(x).normalized(); if N.y < 0: N = -N
	var hw := x * (W * .5 + .25); var L := a0.distance_to(a1); var po := Outside.new(b, n, 5); var dv := (a1 - a0) / L; var ww := W
	po.slope(func(u: float, v: float, e: float) -> Vector3: return a0 + x * u + dv * v + N * (e - .05), L, func(_v: float) -> Array: return [-ww * .5 - .25, ww * .5 + .25], func(_u: float, _v: float) -> bool: return false, func(_u: float, _v: float) -> float: return 0.0, .55); po.done("Porch")
	g.quad(bd, [a0 - hw, a0 + hw, a1 + hw, a1 - hw], N, [Vector2(0, 0), Vector2(W, 0), Vector2(W, L), Vector2(0, L)]); var dn := Vector3.DOWN * .06; g.quad(bd, [a0 - hw + dn, a0 + hw + dn, a1 + hw + dn, a1 - hw + dn], -N, [Vector2(0, 0), Vector2(0, W), Vector2(L, W), Vector2(L, 0)], [], [], false); StageBuilder._beam(g, tr, a1 - hw, a1 + hw, .04, .16)
	for e in [-1.0, 1.0]:      # boarded gable at either end, under the slates
		var X: float = e * (W * .5 - .12); g.tri(tr, [F * Vector3(X, rf + .13, -D * .5), F * Vector3(X, rf + .13, D * .5 + .05), F * Vector3(X, rf + .69, -D * .5)], F.basis * Vector3(e, 0, 0), [Vector2(0, 0), Vector2(D, 0), Vector2(0, .56)], [], [], false)
func _post(at: Vector3, sc: Vector3, rf: float) -> void:
	b._box_body(n, F * Transform3D(Basis(), at + Vector3.UP * .55), Vector3(.16, 1.1, .16)); b._box_body(n, F * Transform3D(Basis(), at + Vector3.UP * (rf * .5 + .5)), Vector3(.11, rf - 1.0, .11)); b._trim(n, "post_out", F * Transform3D(Basis.from_scale(sc), at))
## brackets and spindles between two post heads
func _crown(a: Vector3, z: Vector3, rf: float, B: Basis) -> void:
	var gap := a.distance_to(z); var d := (z - a) / gap; var k := maxi(1, roundi((gap - .10) / 1.44)); var up := Vector3.UP * (rf - .405); if B.x.dot(d) < 0: B = B * Basis(Vector3.UP, PI)
	b._trim(n, "bracket_out", F * Transform3D(B, a + d * .058 + up)); b._trim(n, "bracket_out", F * Transform3D(B * Basis(Vector3.UP, PI), z - d * .058 + up))
	for i in k: b._trim(n, "frieze_out", F * Transform3D(B.scaled_local(Vector3((gap - .10) / k / 1.44, 1, 1)), a + d * (.05 + (gap - .10) * (i + .5) / k) + up))
func _railing(a: Vector3, z: Vector3, B: Basis) -> void:
	beam(a + Vector3.UP * .88, z + Vector3.UP * .88, .07, .05); beam(a + Vector3.UP * .14, z + Vector3.UP * .14, .05, .05); var L := a.distance_to(z); b._box_body(n, F * Transform3D(B, (a + z) * .5 + Vector3.UP * .5), Vector3(L, 1.0, .06)); var k := int(L / .14)
	for j in k: if r.randf() > .16: b._trim(n, "baluster_out", F * Transform3D(B * Basis(Vector3(0, 0, 1), r.randfn(0, .013)) * Basis.from_scale(Vector3(1, .82, 1)), a.lerp(z, (j + .5) / k) + Vector3.UP * .15))
