class_name Outside
## What the weather has left of the roofs: slates laid one by one, ridge irons, a sagging gutter, brick chimneys. All of it is looks only: the boards underneath (StageBuilder._roofs) keep the shape, the colliders and the shadow.
const SHOWN := .19; const LONG := .40; const WIDE := .245
var b: StageBuilder; var root: Node3D; var rng := RandomNumberGenerator.new(); var laid := [[], [], []]; var seen := 0
func _init(sb: StageBuilder, under: Node3D, sd := 77) -> void: b = sb; root = under; rng.seed = sd
## the ridge has sunk in the middle; nothing may sink into the boards, so the ends stand up instead
static func sag(t: float) -> float: var q := clampf(t, 0.0, 1.0) * 2.0 - 1.0; return .052 * q * q + .007 * sin(t * 23.0)
## One slope. P(u, v, d): a point u along the eave, v down from the ridge, d above the boards. span(v) -> [from, to]. skip(u, v) -> bool. soot(u, v), moss: 0..1
func slope(P: Callable, SL: float, span: Callable, skip: Callable, soot: Callable, moss: float, lift := Callable()) -> void:
	var row := 0; var v := SL + .035
	while v > LONG * .3:
		var s: Array = span.call(v - SHOWN * .5); var n := maxi(1, int(round((s[1] - s[0]) / WIDE))); var w: float = (s[1] - s[0]) / n; var band := row % 23 in [9, 10, 11, 12]
		for i in n + (row % 2):
			var u: float = s[0] + (i + .5 - .5 * (row % 2)) * w; var ww := 1.0; if row % 2 == 1 and (i == 0 or i == n): ww = .5; u += w * .25 * (1.0 if i == 0 else -1.0)
			if skip.call(u, v - .10) or skip.call(u, v - .30): continue
			var near: float = 1.0 if skip.call(u + .5, v - .1) or skip.call(u - .5, v - .1) or skip.call(u, v + .4) or skip.call(u, v - .7) else 0.0
			if rng.randf() < .007 + near * .16: continue      # gone: the boards show
			var slip := 0.0; var twist := rng.randfn(0.0, .010); if rng.randf() < .009 + near * .10: slip = rng.randf_range(.04, .15); twist = rng.randf_range(-.30, .30)
			var up: float = lift.call(u, v) if lift.is_valid() else 0.0; var e := .05; var A: Vector3 = P.call(u - e, v, 0.0); var B: Vector3 = P.call(u + e, v, 0.0); var X := (B - A).normalized(); var T: Vector3 = P.call(u, v + slip, .0); var H: Vector3 = P.call(u, v + slip - .1, .0); var Y := (H - T).normalized(); var N = (P.call(u, v, 1.0) as Vector3 - P.call(u, v, 0.0)).normalized()
			if X.cross(Y).dot(N) < 0.0: X = -X
			var bas := Basis(X, Y, N) * Basis(Vector3(0, 0, 1), twist) * Basis(Vector3.RIGHT, -.050 + rng.randfn(0.0, .010)) * Basis(Vector3.UP, rng.randfn(0.0, .012)) * Basis.from_scale(Vector3(w / WIDE * ww * rng.randf_range(.965, .995), rng.randf_range(.985, 1.02), rng.randf_range(.8, 1.5)))
			laid[2 if band else (1 if rng.randf() < .13 else 0)].append([Transform3D(bas, T + N * (.078 + up + (.010 if slip > 0.0 else 0.0))), Color(rng.randf(), soot.call(u, v), moss, 1.0 if band else 0.0)])
		v -= SHOWN; row += 1
func done(name: String) -> void:
	for k in 3:
		if laid[k].is_empty(): continue
		var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.use_custom_data = true; mm.mesh = slate(k); mm.instance_count = laid[k].size(); seen += laid[k].size()
		for i in laid[k].size(): mm.set_instance_transform(i, laid[k][i][0]); mm.set_instance_custom_data(i, laid[k][i][1])
		var m := MultiMeshInstance3D.new(); m.multimesh = mm; m.name = name + "_slates"; m.gi_mode = GeometryInstance3D.GI_MODE_DISABLED; m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; root.add_child(m)
	laid = [[], [], []]
## whole, with a corner off, and round-tailed for the coloured bands: a face, a tail and two edges
static var _slate := []
static func slate(k: int) -> Mesh:
	if _slate.is_empty():
		for j in 3:
			var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES); st.set_material(Mats.get_mat("slates")); var h := WIDE * .5
			var o: Array = [[Vector2(-h, LONG), Vector2(-h, .003), Vector2(-h * .2, .0), Vector2(h, .004), Vector2(h, LONG)], [Vector2(-h, LONG), Vector2(-h, .045), Vector2(-h * .45, .004), Vector2(h, .0), Vector2(h, LONG)], [Vector2(-h, LONG), Vector2(-h, .085), Vector2(-h * .62, .022), Vector2(0, .0), Vector2(h * .62, .022), Vector2(h, .085), Vector2(h, LONG)]][j]
			var put := func(p: Vector2, z: float, n: Vector3) -> void: st.set_normal(n); st.set_uv(Vector2(p.x / WIDE + .5, p.y / LONG)); st.add_vertex(Vector3(p.x, p.y, z))
			for i in range(1, o.size() - 1): for q in [o[0], o[i + 1], o[i]]: put.call(q, .0, Vector3(0, 0, 1))
			for i in o.size() - 1: var p: Vector2 = o[i]; var r: Vector2 = o[i + 1]; var d := (r - p).orthogonal().normalized(); var n := Vector3(d.x, d.y, 0) if d.dot(Vector2(0, .2) - p) < 0.0 else Vector3(-d.x, -d.y, 0); for q in [[p, 0.0], [r, 0.0], [r, -.012], [p, 0.0], [r, -.012], [p, -.012]]: put.call(q[0], q[1], n)
			_slate.append(st.commit())
	return _slate[k]
# ---------------------------------------------------------------- the front boundary
## Two granite piers for the gate to hang on, and a run of iron railings on a granite kerb going off into the trees on both sides:
## {at: middle of the gate, rot, half: from there to the middle of a pier, w: width of a pier, h: its height, runs: [bays left, bays right], bay: length, down/gone/lean: {"-3": 1, ...} bay numbers, left ones negative}
func fence(f: Dictionary, ground: Callable) -> void:
	var o := Vector2(f.at[0], f.at[1]); var e := Vector3(1, 0, 0).rotated(Vector3.UP, deg_to_rad(float(f.get("rot", 0)))); var N := e.cross(Vector3.UP); var on := func(u: float) -> Vector3: var p := o + Vector2(e.x, e.z) * u; return Vector3(p.x, ground.call(p), p.y)
	var half := float(f.half); var w := float(f.w); var h := float(f.h); var bay := float(f.bay); var g0: Vector3 = on.call(0.0); var n := Node3D.new(); n.name = "Boundary"; root.add_child(n); var iron := Sheet.new(Mats.get_mat("iron_out")); var st := Sheet.new(Mats.get_mat("granite_out")); var B := Basis(e, Vector3.UP, N)
	for sd in [-1, 1]:
		var at: Vector3 = on.call(sd * half); at.y = g0.y; pier(st, Transform3D(B, at), w, h, sd); b._box_body(n, Transform3D(B, at + Vector3.UP * h * .5), Vector3(w + .06, h, w + .06))
		for y in [.46, 1.94]:      # pintles let into the stone, and the strap of the gate dropped over them
			var a = g0 + e * sd * (half - w * .5 + .03) + Vector3.UP * y; var c = g0 + e * sd * (half - w * .5 - .10) + Vector3.UP * y; iron.bar(a, c, Vector3.UP, .045, .022, Color(.30, .23, .19, .8)); iron.bar(c + Vector3.UP * -.05, c + Vector3.UP * .09, e, .030, .030, Color(.34, .22, .16, .8)); iron.box(Transform3D(B, a - e * sd * .034 + Vector3.UP * .0), Vector3(.012, .16, .10), Color(.28, .20, .16, .8))
		var post := []; var m := int(f.runs[0 if sd < 0 else 1])
		for i in m + 1: var p: Vector3 = on.call(sd * (half + w * .5 + i * bay)); post.append([p + Vector3.UP * .17, (Vector3.UP + (e * rng.randfn(0, .012) + N * rng.randfn(0, .022)) * (0.0 if i == 0 else 1.0)).normalized()])
		for i in m:
			var id := str(sd * (i + 1)); var A: Array = post[i]; var Z: Array = post[i + 1]; _kerb(st, A[0], Z[0], N, i + sd * 7); if i > 0: _iron_post(iron, A[0], A[1], e, N, i % 2 == 0)
			if i == m - 1: _iron_post(iron, Z[0], Z[1], e, N, true)
			var ua: Vector3 = A[1]; var uz: Vector3 = Z[1]
			if f.get("down", {}).has(id): ua = (N * -1.0 + Vector3.UP * .10).normalized(); uz = (N * -1.0 + Vector3.UP * .03 + e * .05).normalized(); A = [A[0] - N * .16 + e * sd * .1 - Vector3.UP * .10, ua]; Z = [Z[0] - N * .34 - Vector3.UP * .15, uz]
			elif f.get("lean", {}).has(id): uz = (uz + N * float(f.lean[id])).normalized()
			if not f.get("gone", {}).has(id): _bay(iron, A[0], ua, Z[0], uz, N, e)
			if not f.get("gone", {}).has(id) and not f.get("down", {}).has(id): var c: Vector3 = ((A[0] as Vector3) + (Z[0] as Vector3)) * .5; b._box_body(n, Transform3D(B, c + Vector3.UP * .62), Vector3(bay, 1.5, .12))
	st.commit(n, "Granite"); iron.commit(n, "Railings")
static func fenced(f: Dictionary, p: Vector2, r: float) -> bool:      # too near the line of it for a tree
	if f.is_empty(): return false
	var d := Vector2(1, 0).rotated(-deg_to_rad(float(f.get("rot", 0)))); var o := Vector2(f.at[0], f.at[1]); return Geometry2D.get_closest_point_to_segment(p, o - d * (f.half + f.runs[0] * f.bay), o + d * (f.half + f.runs[1] * f.bay)).distance_to(p) < r
## one face of a rock-faced block: flat margin, rough middle standing proud. x: right, up, out of the face
func rock(s: Sheet, x: Transform3D, w: float, h: float, proud: float, c: Color, nx := 0) -> void:
	var m := .018; var gx := maxi(3, nx if nx > 0 else int(w / .06)); var gy := maxi(3, int(h / .06)); var X := [-w * .5]; var Y := [-h * .5]; var off := Vector2(rng.randf(), rng.randf()) * 5.0; var P := []; var tilt := Vector2(rng.randfn(0, .25), rng.randfn(0, .25))
	for i in gx - 1: X.append(lerpf(-w * .5 + m, w * .5 - m, i / float(gx - 2)))
	for i in gy - 1: Y.append(lerpf(-h * .5 + m, h * .5 - m, i / float(gy - 2)))
	X.append(w * .5); Y.append(h * .5)
	for j in gy + 1: for i in gx + 1:
		var in_ := i > 1 and i < gx - 1 and j > 1 and j < gy - 1; var edge := i == 0 or j == 0 or i == gx or j == gy; var z := 0.0 if edge else .004; if in_: z = proud * clampf(.75 + rng.randfn(0, .28) + tilt.x * X[i] / w + tilt.y * Y[j] / h, .15, 1.5)
		P.append(x * Vector3(X[i] + (rng.randfn(0, .006) if in_ else 0.0), Y[j] + (rng.randfn(0, .006) if in_ else 0.0), z))
	for j in gy: for i in gx:
		var q := [P[j * (gx + 1) + i], P[j * (gx + 1) + i + 1], P[(j + 1) * (gx + 1) + i + 1], P[(j + 1) * (gx + 1) + i]]; var n: Vector3 = (q[2] - q[0]).cross(q[3] - q[1]).normalized(); if n.dot(x.basis.z) < 0: n = -n
		var k := Color(c.r, c.g, c.b) * rng.randf_range(.93, 1.05); k.a = c.a; s.quad(q, n, [Vector2(X[i], Y[j]) * 1.7 + off, Vector2(X[i + 1], Y[j]) * 1.7 + off, Vector2(X[i + 1], Y[j + 1]) * 1.7 + off, Vector2(X[i], Y[j + 1]) * 1.7 + off], k)
func _granite(up: float) -> Color:      # grey, a pinker stone now and then, green where the damp climbs, pale crusts of lichen
	var c := Color(.60, .595, .575).lerp(Color(.52, .515, .51), rng.randf()); if rng.randf() < .2: c = c.lerp(Color(.60, .53, .48), .6)
	if rng.randf() < .25: c = c.lerp(Color(.68, .69, .58), .5)
	c = c.lerp(Color(.22, .25, .13), .62 * smoothstep(.55, .0, up) * rng.randf_range(.6, 1.0)) * rng.randf_range(.90, 1.04); c.a = lerpf(.62, .95, smoothstep(0, .6, up)); return c
func pier(s: Sheet, x: Transform3D, w: float, h: float, sd: int) -> void:
	var y := -.25; var i := 0; var mortar := Color(.36, .34, .29, .5); s.box(x * Transform3D(Basis(), Vector3(0, h * .5 - .15, 0)), Vector3(w - .024, h + .2, w - .024), mortar)
	while y < h - .02:
		var ch := .56 if i == 0 else minf([.30, .24, .34, .27][(i + sd + 4) % 4], h - y); if h - y - ch < .12: ch = h - y
		var ww := w + (.10 if i == 0 else 0.0); if i == 0: s.box(x * Transform3D(Basis(), Vector3(0, y + ch * .5 - .006, 0)), Vector3(ww - .012, ch - .002, ww - .012), _granite(.3))
		for k in 4:
			var F := x * Transform3D(Basis(Vector3.UP, k * PI * .5), Vector3.ZERO); var cut := (0.0 if (i + k) % 2 == 0 else (rng.randf_range(-.12, .12))); var parts := [[-ww * .5, ww * .5]] if (i + k) % 2 == 0 or i == 0 else [[-ww * .5, cut], [cut, ww * .5]]
			for q in parts: rock(s, F * Transform3D(Basis(), Vector3((q[0] + q[1]) * .5, y + ch * .5, ww * .5 - .004)), q[1] - q[0] - .009, ch - .009, .026, _granite(y + ch * .5))
		y += ch; i += 1
	# the cap: a heavy slab, weathered to a low point; one of the two has shifted
	var C := x * Transform3D(Basis(Vector3.UP, .10 if sd > 0 else -.015) * Basis(Vector3(0, 0, 1), .018 if sd > 0 else 0.0), Vector3(.025 if sd > 0 else 0.0, h, 0)); var cw := w + .17; var t := .15; var top := Color(.50, .51, .45, 1.0)
	for k in 4: rock(s, C * Transform3D(Basis(Vector3.UP, k * PI * .5), Vector3(0, t * .5, 0)) * Transform3D(Basis(), Vector3(0, 0, cw * .5)), cw, t, .016, _granite(2.0), 12)
	s.box(C * Transform3D(Basis(), Vector3(0, .001, 0)), Vector3(cw - .01, .002, cw - .01), Color(.30, .30, .27, .35))
	for k in 4:
		var F := C * Transform3D(Basis(Vector3.UP, k * PI * .5), Vector3(0, t, 0)); var hw := cw * .5; var m := 5
		for j in m: for q in m:      # four slopes, lichened, a little uneven
			var pt := func(u: float, v: float) -> Vector3: var k_ := 1.0 - v; return Vector3((u * 2.0 - 1.0) * hw * k_, .15 * v + .004 * sin(u * 19.0 + v * 23.0 + k) * (1.0 if u > .01 and u < .99 and v > .01 else 0.0), hw * k_)
			var a: Vector3 = pt.call(q / float(m), j / float(m)); var c: Vector3 = pt.call((q + 1) / float(m), j / float(m)); var d: Vector3 = pt.call((q + 1) / float(m), (j + 1) / float(m)); var e: Vector3 = pt.call(q / float(m), (j + 1) / float(m))
			var col := top.lerp(Color(.66, .68, .56), .8 if rng.randf() < .22 else 0.0).lerp(Color(.24, .27, .14), .5 if rng.randf() < .35 else 0.0); col.a = 1.0; var nn := (F.basis * Vector3(0, hw, .15)).normalized()
			if j < m - 1: s.quad([F * a, F * c, F * d, F * e], nn, [Vector2(a.x, a.z), Vector2(c.x, c.z), Vector2(d.x, d.z), Vector2(e.x, e.z)], col)
			else: s.tri([F * a, F * c, F * d], nn, [Vector2(a.x, a.z), Vector2(c.x, c.z), Vector2(d.x, d.z)], col)
## a length of kerb, its top where the irons are let in
func _kerb(s: Sheet, a: Vector3, z: Vector3, N: Vector3, _k: int) -> void:
	var L := a.distance_to(z); var d := (z - a) / L; var up := N.cross(d).normalized(); if up.y < 0: up = -up
	var w := .21; var h := .34; var mid := (a + z) * .5 + N * rng.randfn(0, .012) - up * absf(rng.randfn(0, .010)); var c := _granite(.35); s.box(Transform3D(Basis(d, up, d.cross(up)), mid - up * h * .5), Vector3(L - .012, h, w - .01), c)
	for g in [-1.0, 1.0]: var o: Vector3 = N * g; rock(s, Transform3D(Basis(up.cross(o), up, o), mid - up * h * .5 + o * (w * .5 - .006)), L - .014, h, .020, c)
static func _rust(q: float) -> Color: var c := Color(.165, .155, .150).lerp(Color(.40, .235, .155), clampf(q * q * 1.5, 0, 1)); c.a = .95; return c
func _iron_post(s: Sheet, p: Vector3, up: Vector3, e: Vector3, N: Vector3, stay: bool) -> void:
	var c := _rust(rng.randf_range(.1, .5)); var B := Basis(e, up, e.cross(up)).orthonormalized(); s.box(Transform3D(B, p + up * .71), Vector3(.062, 1.44, .062), c); s.box(Transform3D(B, p + up * .03), Vector3(.13, .07, .13), _rust(.6)); s.box(Transform3D(B, p + up * 1.44), Vector3(.095, .028, .095), c)
	var R := [.018, .030, .047, .052, .044, .026, .012, .017, .002]; var Y := [1.455, 1.475, 1.50, 1.53, 1.56, 1.585, 1.60, 1.625, 1.665]      # a turned finial
	for j in R.size() - 1: for i in 8:
		var a0 := i * TAU / 8; var a1 := (i + 1) * TAU / 8; var pt := func(k: int, an: float) -> Vector3: return p + B * Vector3(cos(an) * R[k], Y[k], sin(an) * R[k])
		var nn := B * Vector3(cos((a0 + a1) * .5), (R[j] - R[j + 1]) / (Y[j + 1] - Y[j]), sin((a0 + a1) * .5)); s.quad([pt.call(j, a0), pt.call(j, a1), pt.call(j + 1, a1), pt.call(j + 1, a0)], nn.normalized(), [Vector2(i * .05, Y[j]), Vector2(i * .05 + .05, Y[j]), Vector2(i * .05 + .05, Y[j + 1]), Vector2(i * .05, Y[j + 1])], c)
	if stay: s.bar(p + up * .95 - N * .02, p - N * .52 - Vector3.UP * .16, e, .030, .016, _rust(.55))
## one bay of railings hung between two uprights that need not agree
func _bay(s: Sheet, a: Vector3, ua: Vector3, z: Vector3, uz: Vector3, N: Vector3, e: Vector3) -> void:
	var at := func(u: float, h: float) -> Vector3: return (a + ua * h).lerp(z + uz * h, u) + Vector3.UP * -.018 * sin(u * PI) * minf(h, 1.0)
	var L := a.distance_to(z); var k := roundi((L - .10) / .118); var hurt := rng.randf()
	for h in [.10, .92, 1.08]: for j in 2: s.bar(at.call(j * .5, h), at.call((j + 1) * .5, h), ua, .034, .015, _rust(.25 + .4 * rng.randf()))
	for i in k:
		var u = ((i + .5) * (L - .10) / k + .05) / L; if rng.randf() < (.05 if hurt < .6 else .13): continue
		var bent := rng.randfn(0, .004) + (rng.randfn(0, .035) if rng.randf() < .05 else 0.0); var p0: Vector3 = at.call(u, .03); var p1: Vector3 = at.call(u, 1.24); p1 += e * bent + N * bent * .6; var q := rng.randf() * .55; var d := (p1 - p0).normalized(); s.bar(p0, p1, e, .016, .016, _rust(q)); s.spear(Transform3D(Basis(e, d, e.cross(d)).orthonormalized(), p1 - d * .004), .024, .125, _rust(q * .8))
		if i < k - 1 and rng.randf() > .06: var v = u + (L - .10) / k / L * .5; var q0: Vector3 = at.call(v, .03); var q1: Vector3 = at.call(v, .40); var d2 := (q1 - q0).normalized(); s.bar(q0, q1, e, .012, .012, _rust(q + .15)); s.spear(Transform3D(Basis(e, d2, e.cross(d2)).orthonormalized(), q1 - d2 * .004), .017, .075, _rust(q))
# ---------------------------------------------------------------- iron, lead and brick
class Sheet:      # triangles with a colour each: rgb tint, a = sky that reaches it
	var st := SurfaceTool.new(); var any := false
	func _init(m: Material) -> void: st.begin(Mesh.PRIMITIVE_TRIANGLES); st.set_material(m)
	func quad(p: Array, n: Vector3, uv: Array, c: Color) -> void:
		any = true; var o := [0, 1, 2, 0, 2, 3]; if (p[1] - p[0]).cross(p[2] - p[0]).dot(n) > 0.0: o = [0, 2, 1, 0, 3, 2]
		for i in o: st.set_normal(n); st.set_uv(uv[i]); st.set_color(c); st.add_vertex(p[i])
	func box(x: Transform3D, s: Vector3, c: Color, off := Vector2.ZERO, k := 1.0) -> void:
		var h := s * .5
		for a in 3:
			var u := (a + 1) % 3; var w := (a + 2) % 3; if u == 1: var t := u; u = w; w = t
			for g in [-1.0, 1.0]:
				var n := Vector3.ZERO; n[a] = g; var P := []; var U := []
				for q in [[-1, -1], [1, -1], [1, 1], [-1, 1]]: var p := Vector3.ZERO; p[a] = g * h[a]; p[u] = q[0] * h[u]; p[w] = q[1] * h[w]; P.append(x * p); U.append(Vector2(p[u], p[w]) * k + off)
				quad(P, (x.basis * n).normalized(), U, c)
	## a pipe or half pipe along the points; from..to = the part of the round that is there, down = where its middle faces
	func pipe(pts: Array, r: float, n: int, from: float, to: float, tint: Callable) -> void:
		var L := 0.0
		for i in pts.size() - 1:
			var a: Vector3 = pts[i]; var z: Vector3 = pts[i + 1]; var d := (z - a).normalized(); var s := d.cross(Vector3.UP).normalized() if absf(d.y) < .95 else d.cross(Vector3.RIGHT).normalized(); var t := s.cross(d).normalized(); var l := a.distance_to(z)
			for j in n: var q0 := lerpf(from, to, j / float(n)); var q1 := lerpf(from, to, (j + 1) / float(n)); var v0 := s * cos(q0) + t * sin(q0); var v1 := s * cos(q1) + t * sin(q1); quad([a + v0 * r, z + v0 * r, z + v1 * r, a + v1 * r], ((v0 + v1) * .5).normalized(), [Vector2(L, q0 * r), Vector2(L + l, q0 * r), Vector2(L + l, q1 * r), Vector2(L, q1 * r)], tint.call(L + l * .5))
			L += l
	func tri(p: Array, n: Vector3, uv: Array, c: Color) -> void:
		any = true
		for i in ([0, 1, 2] if (p[1] - p[0]).cross(p[2] - p[0]).dot(n) < 0.0 else [0, 2, 1]): st.set_normal(n); st.set_uv(uv[i]); st.set_color(c); st.add_vertex(p[i])
	## a square bar from a to z, w wide along `side`, t deep
	func bar(a: Vector3, z: Vector3, side: Vector3, w: float, t: float, c: Color) -> void:
		var d := (z - a).normalized(); var o := side.cross(d).normalized(); var q := o.cross(d).normalized() * -1.0; box(Transform3D(Basis(q, d, q.cross(d)), (a + z) * .5), Vector3(w, a.distance_to(z), t), c, Vector2(a.x + a.z, a.y))
	## the head of a railing: out to a shoulder, then up to a point
	func spear(x: Transform3D, w: float, h: float, c: Color) -> void:
		var lo := [Vector3(-w * .35, 0, -w * .3), Vector3(w * .35, 0, -w * .3), Vector3(w * .35, 0, w * .3), Vector3(-w * .35, 0, w * .3)]; var up := [Vector3(-w, h * .32, 0), Vector3(0, h * .32, -w * .45), Vector3(w, h * .32, 0), Vector3(0, h * .32, w * .45)]; var tip := Vector3(0, h, 0)
		var F := [[lo[0], lo[1], up[1]], [lo[0], up[1], up[0]], [lo[1], lo[2], up[2]], [lo[1], up[2], up[1]], [lo[2], lo[3], up[3]], [lo[2], up[3], up[2]], [lo[3], lo[0], up[0]], [lo[3], up[0], up[3]], [up[0], up[1], tip], [up[1], up[2], tip], [up[2], up[3], tip], [up[3], up[0], tip]]
		for f in F:
			var n: Vector3 = (f[1] - f[0]).cross(f[2] - f[0]).normalized(); if n.dot((f[0] + f[1] + f[2]) / 3.0 - Vector3(0, h * .3, 0)) < 0: n = -n
			tri([x * f[0], x * f[1], x * f[2]], (x.basis * n).normalized(), [Vector2(f[0].x, f[0].y) * 4.0, Vector2(f[1].x, f[1].y) * 4.0, Vector2(f[2].x, f[2].y) * 4.0], c)
	func commit(to: Node3D, name: String, shadow := true) -> void:
		if not any: return
		st.index(); st.generate_tangents(); var m := MeshInstance3D.new(); m.mesh = st.commit(); m.name = name; m.set_meta("unlit", true); m.gi_mode = GeometryInstance3D.GI_MODE_DISABLED; if not shadow: m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		to.add_child(m)
## rusted sheet folded over a ridge or a hip, in lengths, some sprung at the joint. a, z: ends; l, r: directions down either side; up(t) = how far it stands up
func ridge(s: Sheet, a: Vector3, z: Vector3, l: Vector3, r: Vector3, w: float, up: Callable) -> void:
	var n := maxi(2, int(a.distance_to(z) / .9)); var N := -(l + r).normalized()
	for i in n:
		var t0 := i / float(n); var t1 := (i + 1) / float(n) + .02; var spring := rng.randf_range(.0, .006) + (.025 if rng.randf() < .12 else 0.0); var p = a.lerp(z, t0) + N * (up.call(t0) + spring); var q = a.lerp(z, minf(t1, 1.0)) + N * (up.call(minf(t1, 1.0)) + .004); var c := Color(1, 1, 1) * rng.randf_range(.65, 1.15); c.a = 1.0; var L := a.distance_to(z); var y := rng.randf() * 3.0
		for d: Vector3 in [l, r]:
			var nn := (z - a).cross(d).normalized(); if nn.dot(N) < 0.0: nn = -nn
			s.quad([p, q, q + d * w, p + d * w], nn, [Vector2(t0 * L, y), Vector2(t1 * L, y), Vector2(t1 * L, y + w), Vector2(t0 * L, y + w)], c)
	var roll := []; for i in n * 2 + 1: roll.append(a.lerp(z, i / (n * 2.0)) + N * (up.call(i / (n * 2.0)) + .018))
	s.pipe(roll, .024, 7, 0.0, TAU, func(L: float) -> Color: return Color(.85, .8, .78) * (.8 + .3 * sin(L * 3.1)) + Color(0, 0, 0, 1))
## half-round gutter along an eave: dips between its brackets, choked with leaves, the last length torn down
func gutter(s: Sheet, a: Vector3, z: Vector3, out: Vector3, torn: float) -> Vector3:
	var L := a.distance_to(z); var n := int(L / .4); var pts := []
	for i in n + 1:
		var u := i / float(n) * L; var dip := .018 * pow(sin(u * PI / 2.4), 2.0) + .012 * sin(u * .9 + a.x); var fall := clampf((u - (L - torn)) / maxf(torn, .01), 0.0, 1.0) if torn > 0.0 else 0.0
		pts.append(a.lerp(z, i / float(n)) + Vector3.DOWN * (dip + fall * fall * .62) + out * fall * fall * .20)
	s.pipe(pts, .066, 7, PI, TAU, func(q: float) -> Color: var k := .75 + .3 * sin(q * 1.7 + a.z); return Color(k, k * .95, k * .92, .8))
	for i in range(0, n - 1, 2): var p: Vector3 = pts[i]; s.box(Transform3D(Basis(out.cross(Vector3.UP), Vector3.UP, out), p + Vector3.DOWN * .03 - out * .03), Vector3(.022, .09, .14), Color(.5, .45, .42, .7))
	return pts[-1]
## A chimney stack above the slates, brick by brick: eroded joints round a core of mortar, a corbelled head, soot at the lip, lime run down from the joints, a course gone from one side
func chimney(ch: Dictionary, foot: float, roof: Callable, sd: int) -> void:
	var s := Sheet.new(Mats.get_mat("brick_out")); var lead := Sheet.new(Mats.get_mat("lead_out")); var o := Vector2(ch.at[0], ch.at[1]); var W: float = ch.size[0]; var D: float = ch.size[1]; var top: float = ch.top; var H := .072; var n := int((top - foot) / H); var r := RandomNumberGenerator.new(); r.seed = 300 + sd; var lost := n - 11 - sd * 2
	for i in n:
		var y := foot + (i + .5) * H; var k := n - 1 - i; var step: float = {0: .055, 1: .085, 2: .085, 3: .060, 4: .034, 5: .010, 13: .022, 14: .022}.get(k, 0.0); var w := W * .5 + step; var d := D * .5 + step; var soot := smoothstep(.85, .02, top - y); var core := Color(.30, .27, .22).lerp(Color(.035, .032, .030), soot * .9); core.a = .55
		s.box(Transform3D(Basis(), Vector3(o.x, y, o.y)), Vector3(w * 2 - .022, H + .001, d * 2 - .022), core, Vector2(0, y))
		for side in 4:
			var along := d if side % 2 == 0 else w; var out := w if side % 2 == 0 else d; var N := [Vector3.RIGHT, Vector3.BACK, Vector3.LEFT, Vector3.FORWARD][side] as Vector3; var X := Vector3.UP.cross(N); var u := -along + (.0 if (i + side) % 2 == 0 else .1025)
			while u < along - .02:
				var l := minf(.205 if u > -along + .001 or (i + side) % 2 == 0 else .1025, along - u); var gone := (i == lost and side == sd % 2 * 2 and r.randf() < .85) or r.randf() < (.012 + .10 * smoothstep(.16, .0, top - y)); var mid := u + l * .5; u += l
				if gone or l < .03: continue
				var lime := smoothstep(.50, .80, sin(mid * 21.0 + sd * 2.0 + side * 1.7) * .5 + .5 + r.randf() * .12) * smoothstep(1.9, .5, top - y) * smoothstep(.10, .45, top - y); var c := Color(.36, .098, .052).lerp(Color(.235, .062, .038), r.randf()).lerp(Color(.30, .15, .085), .7 if r.randf() < .10 else 0.0) * r.randf_range(.72, 1.16); c = c.lerp(Color(.46, .43, .37), lime * .80).lerp(Color(.036, .032, .030), clampf(soot * r.randf_range(.70, 1.05), 0, .94)); c.a = .92 if step > 0.0 or k > 6 else .7
				var P := Vector3(o.x, y, o.y) + X * mid + N * (out - .045 + r.randf_range(-.004, .003)); s.box(Transform3D(Basis(X, Vector3.UP, N) * Basis(Vector3.UP, r.randfn(0, .012)), P), Vector3(l - .009, H - .010, .09), c, Vector2(r.randf() * 4.0, r.randf() * 4.0), .9)
	var flue := Color(.05, .05, .05, .2); s.box(Transform3D(Basis(), Vector3(o.x, top - .01, o.y)), Vector3(W * .55, .03, D * .7), flue)
	for g in [-1.0, 1.0]:      # clay pots, one of them leaning
		if sd == 1 and g > 0.0: continue
		var q := Vector3(o.x, top - .02, o.y + g * D * .24); var x := q + Vector3(.05 * sd, .42, .03 * g); s.pipe([q, q.lerp(x, .12), q.lerp(x, .85), x], .095, 12, 0.0, TAU, func(L: float) -> Color: var z := Color(.36, .16, .085).lerp(Color(.045, .035, .032), smoothstep(.05, .42, L)); z.a = .9; return z)
	for g in [-1.0, 1.0]:      # lead: stepped up the sides, dressed over the slates before and behind
		var m := 9
		for i in m:
			var z0 := o.y - D * .5 - .02 + (D + .04) * i / m; var z1 := o.y - D * .5 - .02 + (D + .04) * (i + 1) / m; var x: float = o.x + g * (W * .5 + .006); var y0: float = roof.call(Vector2(x, z0)); var y1: float = roof.call(Vector2(x, z1)); var tp := maxf(y0, y1) + .17; var c := Color(1, 1, 1) * r.randf_range(.75, 1.05); c.a = .8
			lead.quad([Vector3(x, y0, z0), Vector3(x, y1, z1), Vector3(x, tp, z1), Vector3(x, tp, z0)], Vector3(g, 0, 0), [Vector2(z0, 0), Vector2(z1, 0), Vector2(z1, .2), Vector2(z0, .2)], c); lead.quad([Vector3(x, y0 + .095, z0), Vector3(x, y1 + .095, z1), Vector3(x + g * .15, y1 + .105, z1), Vector3(x + g * .15, y0 + .105, z0)], Vector3.UP, [Vector2(z0, 0), Vector2(z1, 0), Vector2(z1, .2), Vector2(z0, .2)], c)
		var z: float = o.y + g * (D * .5 + .008); var yy: float = roof.call(Vector2(o.x, z)); var ye: float = roof.call(Vector2(o.x, z + g * .20)); var hw := W * .5 + .09; var c2 := Color(.9, .9, .92, .9)
		lead.quad([Vector3(o.x - hw, yy, z), Vector3(o.x + hw, yy, z), Vector3(o.x + hw, yy + .22, z), Vector3(o.x - hw, yy + .22, z)], Vector3(0, 0, g), [Vector2(0, 0), Vector2(.8, 0), Vector2(.8, .2), Vector2(0, .2)], c2); lead.quad([Vector3(o.x - hw, yy + .115, z), Vector3(o.x + hw, yy + .115, z), Vector3(o.x + hw, ye + .115, z + g * .20), Vector3(o.x - hw, ye + .115, z + g * .20)], Vector3(0, 1, g).normalized(), [Vector2(0, 0), Vector2(.8, 0), Vector2(.8, .2), Vector2(0, .2)], c2)
	s.commit(root, "Stack"); lead.commit(root, "Lead", false)
## rain has carried green and rust down from every sill: thin dark films on the boards, multiplied over them
func stains() -> void:
	var xf := []; var cd := []
	for w in b.windows:
		var x: Transform3D = w.x; var n := -x.basis.z.normalized(); if x.origin.y < -.2: continue
		var h := rng.randf_range(.55, 1.05); var ww: float = float(w.w) + .34; xf.append(Transform3D(Basis(Vector3.UP.cross(n) * ww, Vector3.UP * h, n), x.origin + Vector3.DOWN * (h * .5 + .10) + n * (StageBuilder.EXT + .030))); cd.append(Color(rng.randf(), rng.randf(), h, 0))
	if xf.is_empty(): return
	var q := QuadMesh.new(); q.material = Mats.get_mat("stain_out"); var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.use_custom_data = true; mm.mesh = q; mm.instance_count = xf.size()
	for i in xf.size(): mm.set_instance_transform(i, xf[i]); mm.set_instance_custom_data(i, cd[i])
	var m := MultiMeshInstance3D.new(); m.multimesh = mm; m.name = "Stains"; m.gi_mode = GeometryInstance3D.GI_MODE_DISABLED; m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; m.visibility_range_end = 40.0; root.add_child(m)
# ---------------------------------------------------------------- grass
## blade_a: a tuft of dead grass, some of it lodged; blade_b: the same with stalks gone to seed; thatch: what lies flat between them. Ribbons without width: blade.gdshader gives them that
static func tuft(kind: String) -> Mesh:
	var rng := RandomNumberGenerator.new(); rng.seed = hash(kind); var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES); st.set_material(Mats.get_mat("blade")); var flat := kind == "thatch"
	for i in (46 if flat else 58):
		var a := rng.randf() * TAU; var r := sqrt(rng.randf()) * (.36 if flat else .27); var az := a + rng.randfn(0.0, .7); var stalk := kind == "blade_b" and i < 9; var lodged := rng.randf() < .22 and not stalk
		var lean := rng.randf_range(.02, .16) if stalk else rng.randf_range(1.05, 1.45) if flat else rng.randf_range(.05, .50) + (r / .27) * .25; var bend := rng.randf_range(.10, .45) if stalk else rng.randf_range(.1, .5) if flat else rng.randf_range(1.5, 2.3) if lodged else rng.randf_range(.35, 1.45)
		var L := rng.randf_range(.80, 1.12) if stalk else rng.randf_range(.10, .32) if flat else rng.randf_range(.42, 1.0) * (.9 if kind == "blade_b" else 1.0); var w := .0016 if stalk else rng.randf_range(.0022, .0046); var n := 4 if not flat else 3
		var c := Color(0, rng.randf(), 0, 1); var p := Vector3(cos(a) * r, rng.randf_range(.0, .035) if flat else -.02, sin(a) * r); var P := []; var D := []
		for j in n + 1: var t := j / float(n); var q := minf(lean + bend * t, 2.2); var d := Vector3(cos(az) * sin(q), cos(q), sin(az) * sin(q)); P.append(p); D.append(d); p += d * L / n; p.y = maxf(p.y, .012 + rng.randf() * .02)
		_ribbon(st, P, D, w, c, L if not flat else .1, stalk, false, .30 if flat else 0.0)
		if stalk:
			for k in 11:      # the seed head: spikelets up the last hand's breadth
				var t := k / 10.0; var o: Vector3 = (P[n - 1] as Vector3).lerp(P[n], .30 + .70 * t); var ang := k * 2.4; var d := (D[n] as Vector3 + Vector3(cos(ang), .2, sin(ang)) * .55 * (1.0 - t * .6)).normalized(); var l := lerpf(.050, .022, t)
				_ribbon(st, [o, o + d * l * .5, o + d * l], [d, d, d], .0030, Color(1, rng.randf(), .9, 0), 1.0, false, true)
	return st.commit()
static func _ribbon(st: SurfaceTool, P: Array, D: Array, w: float, c: Color, L: float, stiff: bool, head := false, open := 0.0) -> void:
	var n := P.size() - 1; var V := []
	for j in n + 1:
		var t := j / float(n); var wide := w * (sin(PI * clampf(t, .12, .97)) if head else 1.0 if stiff else pow(1.0 - t, .55) * smoothstep(-.35, .25, t)); var q := c
		if not head: q.r = clampf((P[j] as Vector3).y / .75, open, 1); q.b = pow(t, 1.6) * L
		for s in [-1.0, 1.0]: V.append([P[j], D[j], Vector2(s, wide if (j < n or stiff) else 0.0), q])
	for j in n:
		var o := j * 2; for i in ([o, o + 1, o + 3, o, o + 3, o + 2] if j < n - 1 or stiff else [o, o + 1, o + 3]): st.set_normal(V[i][1]); st.set_uv(V[i][2]); st.set_color(V[i][3]); st.add_vertex(V[i][0])
## one dry leaf, curled up at the edges the way it dried: two maples, a beech, a black maple
static func leaf(k: int) -> Mesh:
	const CELL := [Vector2(2, 4), Vector2(0, 5), Vector2(5, 5), Vector2(4, 5)]; const N := 4
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES); st.set_material(Mats.get_mat("leaf")); var side: float = [.115, .100, .085, .105][k]; var up: float = [.75, 1.15, .95, .5][k]
	var at := func(i: int, j: int) -> Vector3: var u := i / float(N) * 2.0 - 1.0; var v := j / float(N) * 2.0 - 1.0; return Vector3(u * .5, up * (.13 * u * u + .09 * v * v * (1.0 if v < 0 else .3) + .03 * sin(u * 3.0 + v * 4.0 + k)), v * .5) * side
	for i in N + 1: for j in N + 1:
		var c: Vector2 = (CELL[k] + Vector2(i, j) / N * .98 + Vector2(.01, .01)) * .125; var a: Vector3 = at.call(mini(i + 1, N), j) - at.call(maxi(i - 1, 0), j); var b: Vector3 = at.call(i, mini(j + 1, N)) - at.call(i, maxi(j - 1, 0)); st.set_normal(b.cross(a).normalized()); st.set_uv(c); st.add_vertex(at.call(i, j) + Vector3(0, .002, 0))
	for i in N: for j in N: var o := i * (N + 1) + j; for q in [o, o + N + 1, o + 1, o + 1, o + N + 1, o + N + 2]: st.add_index(q)
	st.generate_tangents(); return st.commit()
## what the wind has pushed into a corner: a hundred and thirty of them, lapped over each other, thinning out at the edge
static func leaf_drift() -> Mesh:
	var rng := RandomNumberGenerator.new(); rng.seed = 8; var st := SurfaceTool.new(); var one := []
	for k in 4: one.append(leaf(k))
	for i in 130:
		var r := absf(rng.randfn(0.0, .30)); var a := rng.randf() * TAU; var high := .075 * exp(-r * r / .06) * rng.randf(); var tilt := rng.randf_range(.0, .18 + high * 7.0)
		var x := Transform3D(Basis(Vector3.UP, rng.randf() * TAU) * Basis(Vector3.RIGHT, tilt) * Basis(Vector3(0, 0, 1), PI if rng.randf() < .35 else 0.0) * Basis.from_scale(Vector3.ONE * rng.randf_range(.6, 1.15)), Vector3(cos(a) * r * 1.25, .004 + high + tilt * .02, sin(a) * r * .8)); st.append_from(one[rng.randi() % 4], 0, x)
	st.set_material(Mats.get_mat("leaf")); return st.commit()
