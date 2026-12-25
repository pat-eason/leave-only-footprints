class_name Panes
## Window glass, whole and broken. A blow sends cracks out from where it lands (radial), and between those, short straight ones across them
## (concentric), each ending at a crack that was there before it. Heat, or a frame that has moved, makes one smooth crack instead: it leaves
## the edge square on and wanders. What the putty still grips stays; what it does not, falls. (SWGMAT, Glass Fractures, 2004)
var r := RandomNumberGenerator.new()
var g := SurfaceTool.new()
var e := SurfaceTool.new()
var any := false
var any_e := false
var fallen: Array[PackedVector2Array] = []
func _init(s: int) -> void: r.seed = s; g.begin(Mesh.PRIMITIVE_TRIANGLES); e.begin(Mesh.PRIMITIVE_TRIANGLES)
static func _side(n: Vector3) -> Vector3: return Vector3(0, 1, .001).cross(n).normalized()
## one light of glass, w x h, its lower left corner at x.origin; x.basis.z looks into the room
func pane(x: Transform3D, w: float, h: float, broken: bool, chance := .05) -> void:
	var sz := Vector2(w, h); var id := r.randf(); var lying := r.randf() < .4; var n0 := _tip(x, .0035)
	if not broken:
		if r.randf() >= chance: _sheet(x, [[_rect(sz), false, n0]], sz, id, lying); return
		var two := _wander(sz); var small := 0 if _area(two[0]) < _area(two[1]) else 1; var out := []
		for i in 2: out.append([two[i], i == small and _area(two[i]) < w * h * .24 and r.randf() < .45, _tip(x, .008)])
		_sheet(x, out, sz, id, lying); return
	var k := r.randf(); if k < .26: _slivers(x, sz, id, lying); return
	_sheet(x, _struck(x, sz, k < .62), sz, id, lying)
func _tip(x: Transform3D, a: float) -> Vector3: return (x.basis.z.normalized() + x.basis.x.normalized() * r.randfn(0, a) + x.basis.y.normalized() * r.randfn(0, a)).normalized()
static func _rect(s: Vector2) -> PackedVector2Array: return PackedVector2Array([Vector2.ZERO, Vector2(s.x, 0), s, Vector2(0, s.y)])
static func _area(p: PackedVector2Array) -> float:
	var a := 0.0; for i in p.size(): a += p[i].cross(p[(i + 1) % p.size()])
	return absf(a) * .5
# the way round the frame, in metres, anticlockwise from the lower left
static func _along(p: Vector2, s: Vector2) -> float:
	var d := [p.y, s.x - p.x, s.y - p.y, p.x]; var m: float = d.min()
	return p.x if m == d[0] else s.x + p.y if m == d[1] else s.x + s.y + s.x - p.x if m == d[2] else 2.0 * s.x + s.y + s.y - p.y
static func _corners(a: float, b: float, s: Vector2) -> PackedVector2Array:
	var o := PackedVector2Array(); var P := 2.0 * (s.x + s.y); if b <= a: b += P
	var c := [0.0, s.x, s.x + s.y, 2.0 * s.x + s.y]; var q := _rect(s)
	for t in 2: for i in 4: if c[i] + t * P > a + 1e-4 and c[i] + t * P < b - 1e-4: o.append(q[i])
	return o
static func _hit(p: Vector2, d: Vector2, s: Vector2) -> float:
	var t := 99.0
	if absf(d.x) > 1e-5: t = minf(t, ((s.x if d.x > 0 else 0.0) - p.x) / d.x)
	if absf(d.y) > 1e-5: t = minf(t, ((s.y if d.y > 0 else 0.0) - p.y) / d.y)
	return t
func _wander(s: Vector2) -> Array:
	var sd := r.randi() % 4; var f := r.randf_range(.18, .82); var p: Vector2 = [Vector2(s.x * f, 0), Vector2(s.x, s.y * f), Vector2(s.x * f, s.y), Vector2(0, s.y * f)][sd]; var a: float = [PI * .5, PI, -PI * .5, 0.0][sd]
	var o := PackedVector2Array([p]); var st := .016; var turn := 0.0; var pull := r.randf_range(-1.0, 1.0) * 1.9
	for i in 200:
		if i > 2: turn = clampf(turn + r.randfn(0, .035) + pull * .004, -.09, .09); a += turn
		var d := Vector2.from_angle(a); var t := _hit(p, d, s)
		if t <= st * 1.3: o.append((p + d * t).clamp(Vector2.ZERO, s)); break
		p += d * st; o.append(p)
	var s0 := _along(o[0], s); var s1 := _along(o[-1], s); var A := o.duplicate(); A.append_array(_corners(s1, s0, s)); var B := o.duplicate(); B.reverse(); B.append_array(_corners(s0, s1, s)); return [A, B]
func _struck(x: Transform3D, s: Vector2, hard: bool) -> Array:
	var c := Vector2(s.x * r.randf_range(.24, .76), s.y * r.randf_range(.24, .72)); var n := r.randi_range(7, 12) if hard else r.randi_range(5, 8); var R := minf(s.x, s.y); var r1 := R * (r.randf_range(.15, .26) if hard else r.randf_range(.07, .16)); var r2 := r1 + R * r.randf_range(.16, .34)
	var ray := []; var i1 := []; var i2 := []; var a0 := r.randf() * TAU
	for i in n:
		var a := a0 + TAU * (i + r.randf_range(-.30, .30)) / n; var d := Vector2.from_angle(a); var L := _hit(c, d, s); var bow := r.randfn(0, .035) * L; var ts := [0.0]; var q1 := r1 * r.randf_range(.78, 1.25) / L; var q2 := r2 * r.randf_range(.82, 1.22) / L
		if q1 > .8: q1 = -1.0
		if q2 > .84 or q1 < 0: q2 = -1.0
		if q1 > 0: ts.append(q1)
		if q2 > 0: ts.append((q1 + q2) * .5); ts.append(q2)
		var from: float = ts[-1]; for k in 4: ts.append(from + (1.0 - from) * (k + 1) / 4.0)
		var pts := PackedVector2Array(); for t in ts: pts.append((c + d * L * t + d.orthogonal() * bow * sin(PI * t)).clamp(Vector2.ZERO, s))
		pts[-1] = (c + d * L).clamp(Vector2.ZERO, s); ray.append(pts); i1.append(ts.find(q1) if q1 > 0 else -1); i2.append(ts.find(q2) if q2 > 0 else -1)
	var out := []
	for i in n:
		var j := (i + 1) % n; var A: PackedVector2Array = ray[i]; var B: PackedVector2Array = ray[j]; var end := _corners(_along(A[-1], s), _along(B[-1], s), s)
		var in1: bool = i1[i] > 0 and i1[j] > 0 and r.randf() < .92; var in2: bool = in1 and i2[i] > 0 and i2[j] > 0 and r.randf() < .72; var a1: int = i1[i] if in1 else 0; var b1: int = i1[j] if in1 else 0
		var bow1 := PackedVector2Array(); var bow2 := PackedVector2Array()
		if in1: var m := (A[a1] + B[b1]) * .5; bow1.append(m + (m - c) * r.randfn(0, .05))
		if in1: out.append([_ring(PackedVector2Array([c]), A.slice(1, a1 + 1), bow1, B.slice(1, b1 + 1)), true, x.basis.z])
		if in2:
			var a2: int = i2[i]; var b2: int = i2[j]; var m := (A[a2] + B[b2]) * .5; bow2.append(m + (m - c) * r.randfn(0, .04)); var mid := bow1.duplicate(); var far := _held(A[a2], B[b2], end, s)
			var stay := r.randf() > far * (1.1 if hard else .55); out.append([_ring(mid, A.slice(a1, a2 + 1), bow2, B.slice(b1, b2 + 1)), not stay or r.randf() < (.80 if hard else .42), _tip(x, .016)]); out.append([_ring(bow2, A.slice(a2), end, B.slice(b2)), not stay, _tip(x, .012)])
		else:
			var stay := r.randf() > _held(A[a1], B[b1], end, s) * (1.1 if hard else .55); out.append([_ring(bow1 if in1 else PackedVector2Array([c]), A.slice(maxi(a1, 0 if in1 else 1)), end, B.slice(maxi(b1, 0 if in1 else 1))), not stay, _tip(x, .014)])
	return out
# inner end, out along one crack, across, back along the next
static func _ring(start: PackedVector2Array, a: PackedVector2Array, across: PackedVector2Array, b: PackedVector2Array) -> PackedVector2Array:
	var o := start.duplicate(); o.append_array(a); o.append_array(across); var q := b.duplicate(); q.reverse(); o.append_array(q); return o
# how likely a piece is to have dropped: high ones hang by old putty, low ones sit in the rebate
static func _held(a: Vector2, b: Vector2, end: PackedVector2Array, s: Vector2) -> float:
	var y := (a.y + b.y) * .5
	for q in end: y = (y + q.y) * .5
	return clampf(lerpf(.22, .62, y / s.y) - .12 * end.size(), .06, .7)
# nothing left but what the putty holds
func _slivers(x: Transform3D, s: Vector2, id: float, lying: bool) -> void:
	var out := []; var P := 2.0 * (s.x + s.y); var at := func(t: float) -> Vector2:
		t = fposmod(t, P); return Vector2(t, 0) if t < s.x else Vector2(s.x, t - s.x) if t < s.x + s.y else Vector2(s.x - (t - s.x - s.y), s.y) if t < 2.0 * s.x + s.y else Vector2(0, s.y - (t - 2.0 * s.x - s.y))
	var t := r.randf_range(0, .1)
	while t < P - .06:
		var L := r.randf_range(.05, .26); if t + L > P: break
		var low := t < s.x; if r.randf() < (.72 if low else .34):
			var a: Vector2 = at.call(t); var b: Vector2 = at.call(t + L); var cs := _corners(t, t + L, s); var mid := s * .5; var base := (a + b) * .5
			if cs.is_empty():
				var nrm := (b - a).orthogonal().normalized(); if nrm.dot(mid - base) < 0: nrm = -nrm
				var top := a.lerp(b, r.randf_range(.1, .9)) + nrm * r.randf_range(.012, .085 if low else .05); out.append([PackedVector2Array([a, b, (b + top) * .5 + (base - (b + top) * .5) * r.randf_range(0, .3), top, (a + top) * .5 + (base - (a + top) * .5) * r.randf_range(0, .3)]), false, _tip(x, .02)])
			else: out.append([PackedVector2Array([a, cs[0], b, base.lerp(cs[0], r.randf_range(-.15, .35))]), false, _tip(x, .012)])
		t += L + r.randf_range(0, .12)
	_sheet(x, out, s, id, lying); for i in 4: fallen.append(PackedVector2Array([Vector2(0, 0), Vector2(r.randf_range(.06, .16), r.randf_range(-.03, .03)), Vector2(r.randf_range(.02, .12), r.randf_range(.05, .15))]))
func _sheet(x: Transform3D, pieces: Array, s: Vector2, id: float, lying: bool) -> void:
	var ends := {}
	for q in pieces:
		var p: PackedVector2Array = q[0]
		if q[1]: if _area(p) > .0008: fallen.append(p)
		if q[1]: continue
		var tr := Geometry2D.triangulate_polygon(p); if tr.is_empty(): continue
		var col := Color(id, 1.0 if lying else 0.0, r.randf()); any = true
		for i in tr: g.set_normal(q[2]); g.set_uv(p[i]); g.set_uv2(s); g.set_color(col); g.add_vertex(x * Vector3(p[i].x, p[i].y, 0))
		for i in p.size():
			var a := p[i]; var b := p[(i + 1) % p.size()]; if a.distance_to(b) < .0015 or _framed(a, b, s): continue
			var k := [Vector2i(a * 5000.0), Vector2i(b * 5000.0)]; k.sort(); if ends.has(k): ends[k][2] += 1
			else: ends[k] = [a, b, 1]
	for k in ends: _line(x, ends[k][0], ends[k][1], .0011 if ends[k][2] == 1 else .00035, ends[k][2] == 1, id)
static func _framed(a: Vector2, b: Vector2, s: Vector2) -> bool:
	return maxf(a.x, b.x) < .001 or maxf(a.y, b.y) < .001 or minf(a.x, b.x) > s.x - .001 or minf(a.y, b.y) > s.y - .001
func _line(x: Transform3D, a: Vector2, b: Vector2, half: float, open: bool, id: float) -> void:
	var n := x.basis.z.normalized(); var d := (x.basis * Vector3(b.x - a.x, b.y - a.y, 0)).normalized(); var side := n.cross(d); var u := _side(n); var v := n.cross(u); var w := Vector2(side.dot(u), side.dot(v)); var A := x * Vector3(a.x, a.y, 0); var B := x * Vector3(b.x, b.y, 0); var s0 := a.x * 1.7 + a.y; var s1 := s0 + a.distance_to(b); any_e = true
	for q in [[A, w, s0], [A, -w, s0], [B, w, s1], [B, w, s1], [A, -w, s0], [B, -w, s1]]: e.set_normal(n); e.set_uv(q[1]); e.set_uv2(Vector2(half, q[2])); e.set_color(Color(1.0 if open else 0.0, id, 0)); e.add_vertex(q[0])
## sky: how much of it the weather side sees; 0 for glass that has a room on both sides
func commit(n: Node3D, nm: String, sky: float, dirt: float) -> MeshInstance3D:
	if not any: return null
	g.set_material(Mats.get_mat("glass_dirty")); var m := g.commit(); if any_e: e.set_material(Mats.get_mat("glass_edge")); e.commit(m)
	var i := MeshInstance3D.new(); i.mesh = m; i.name = nm; i.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; i.gi_mode = GeometryInstance3D.GI_MODE_DISABLED; i.extra_cull_margin = .02; n.add_child(i); i.set_instance_shader_parameter("daylight", Vector3(sky, dirt, 0)); return i
## what left the frame, snapped again when it landed: long pieces break across, and nothing much bigger than a hand survives a floor
func shatter() -> Array:
	var todo := fallen.duplicate(); var out := []; var guard := 0
	while not todo.is_empty() and guard < 600:
		guard += 1; var p: PackedVector2Array = todo.pop_back(); var c := Vector2.ZERO; for q in p: c += q / p.size()
		var far := 0.0; for q in p: far = maxf(far, q.distance_to(c))
		if far < .035 + .10 * pow(r.randf(), 2.2) or _area(p) < .0006: out.append(p); continue
		var d := Vector2.from_angle(r.randf() * TAU); var o := c + d.orthogonal() * r.randfn(0, .12) * far; var hp := PackedVector2Array([o - d * 4, o + d * 4, o + d * 4 + d.orthogonal() * 4, o - d * 4 + d.orthogonal() * 4])
		for q in Geometry2D.intersect_polygons(p, hp) + Geometry2D.clip_polygons(p, hp): if q.size() > 2 and _area(q) > .00006: todo.append(q)
	for i in out.size(): var j := r.randi() % out.size(); var t = out[i]; out[i] = out[j]; out[j] = t
	return out
## strews pieces on the ground: x stands at the foot of the wall, its z away from it
func litter(n: Node3D, x: Transform3D, w: float, bits: Array, spread: float, sky: float, bad: Callable, sill: float) -> bool:
	var f := Panes.new(r.randi()); var up := x.basis.y.normalized(); var k := 0; var lean := 2 if sky == 0.0 else 0
	for p: PackedVector2Array in bits.slice(0, 64):
		var c := Vector2.ZERO; for q in p: c += q / p.size()
		var big := _area(p) > .006; var out := .05 + absf(r.randfn(0, spread)) * (.7 if big else 1.0); var o := Vector3(r.randfn(0, .30) * w, .0025 + r.randf() * .005, out); var B := Basis(x.basis.x, x.basis.z, -x.basis.y).orthonormalized()      # faces down, so that seen from above it is the weather side
		if sill > .3 and r.randf() < .10: o = Vector3(r.randf_range(-.45, .45) * w, sill + .001, .045)
		var tip := absf(r.randfn(0, .05)); if big and lean > 0: lean -= 1; tip = -1.25; o.z = .045; o.y = .06
		var at := x * o; if bad.call(at): continue
		B = B.rotated(up, r.randf() * TAU if tip > -1.0 else 0.0).rotated((x.basis.x.normalized() if tip < -1.0 else Vector3(r.randfn(0, 1), 0, r.randfn(0, 1)).normalized()), tip); at.y += absf(sin(tip)) * .02
		f._sheet(Transform3D(B, at) * Transform3D(Basis.IDENTITY, Vector3(-c.x, -c.y, 0)), [[p, false, B.z]], Vector2(9, 9), r.randf(), false); k += 1
	var m := f.commit(n, "shards", sky, .12); if m: m.set_meta("unlit", true); m.visibility_range_end = 16.0
	return k > 5
