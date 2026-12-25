class_name StageBuilder
extends RefCounted
## Turns a *.stage.json into a playable building. See docs/STAGE_TOOLKIT.md for the format.
const T := 0.08        # half thickness of an interior partition
const EXT := 0.14      # exterior skin offset beyond the room line
const SLAB := 0.30     # floor/ceiling structure depth
var def := {}
var root: Node3D
var rooms := {}        # id -> {def, poly, level, y, h, inset, style}
var levels := {}
var openings := []
var holes := []
var rng := RandomNumberGenerator.new()
var props_root: Node3D
var actors: Node3D
var windows := []      # [{pos, normal, w, h}] for lights and fog
static func load_def(path: String) -> Dictionary:
	var j := JSON.new(); var txt := FileAccess.get_file_as_string(path); var err := j.parse(txt)
	if err != OK: push_error("%s:%d %s" % [path, j.get_error_line(), j.get_error_message()]); return {}
	return j.data
func build(d: Dictionary, parent: Node3D) -> Node3D:
	def = d; root = Node3D.new(); root.name = "Stage"; parent.add_child(root); rng.seed = hash(d.id)
	props_root = _grp("Props"); actors = _grp("Actors")
	for l in d.levels: levels[l.id] = l
	for r in d.rooms: _prep_room(r)
	openings = d.get("openings", []).filter(func(o): return o.get("type", "") != "skip"); holes = d.get("holes", [])
	for o in openings: o["_y"] = float(levels[o.level].y)
	for id in rooms: _room(rooms[id])
	for o in openings: _opening(o)
	_exterior(); _roofs()
	for s in d.get("stairs", []): _stairs(s)
	for r in d.get("rails", []): rail(r)
	for w in d.get("weak", []): _weak(w)
	for h in holes: _hole_dressing(h)
	for b in d.get("breasts", []): _breast(b)
	for q in d.get("porches", []): Porch.new(self, q)
	for h in holes:      # grated openings pass light and sight, not feet
		if h.get("kind", "") == "register":
			var c := Vector3((h.rect[0] + h.rect[2]) * .5, float(levels[h.level].y) - .04, (h.rect[1] + h.rect[3]) * .5)
			_box_body(root, Transform3D(Basis(), c), Vector3(h.rect[2] - h.rect[0] + .1, .08, h.rect[3] - h.rect[1] + .1), 16)
	_occluder()
	return root
func _grp(n: String) -> Node3D:
	var g := Node3D.new(); g.name = n; root.add_child(g); return g
# ---------------------------------------------------------------- helpers
func poly_of(r: Dictionary) -> PackedVector2Array:
	var p := PackedVector2Array()
	if r.has("rect"): var q: Array = r.rect; p = PackedVector2Array([Vector2(q[0], q[1]), Vector2(q[2], q[1]), Vector2(q[2], q[3]), Vector2(q[0], q[3])])
	else: for v in r.poly: p.append(Vector2(v[0], v[1]))
	if Geometry2D.is_polygon_clockwise(p): p.reverse()
	return p
## inward normal of edge i for our (counter-clockwise in Godot's y-down sense) winding
static func edge_n(p: PackedVector2Array, i: int) -> Vector2:
	var a := p[i]; var b := p[(i + 1) % p.size()]; var n := (b - a).normalized().orthogonal(); var m := (a + b) * 0.5
	return n if Geometry2D.is_point_in_polygon(m + n * 0.02, p) else -n
static func inset(p: PackedVector2Array, d: float) -> PackedVector2Array:
	var o := PackedVector2Array(); var k := p.size()
	for i in k:
		var n0 := edge_n(p, (i - 1 + k) % k); var n1 := edge_n(p, i); var c := 1.0 + n0.dot(n1); o.append(p[i] + (n0 + n1) * (d / max(c, 0.2)))
	return o
func _seed2(s: String) -> Vector2: var h := hash(s); return Vector2((h % 997) / 997.0, (h / 997 % 991) / 991.0)
func col_of(a, dflt := Color.WHITE) -> Color: return Color(a[0], a[1], a[2]) if a is Array else dflt
## roof height above level floor at a point (attic rooms), or the flat room height
func ceil_at(r: Dictionary, p: Vector2) -> float:
	if not r.def.has("roof"): return r.h
	return clampf(roof_y(def.roofs[int(r.def.roof)], p) - r.y - 0.12, 0.02, r.h)
static func roof_y(rf: Dictionary, p: Vector2) -> float:
	var q: Array = rf.rect; var ax: bool = rf.get("axis", "x") == "x"
	var lo: float = q[1] if ax else q[0]; var hi: float = q[3] if ax else q[2]; var v := p.y if ax else p.x
	var half := (hi - lo) * 0.5; return float(rf.eave) + (half - absf(v - (lo + hi) * 0.5)) * float(rf.pitch)
func _prep_room(r: Dictionary) -> void:
	var l: Dictionary = levels[r.level]; var st: Dictionary = def.styles[r.style].duplicate(true); st.merge(r.get("over", {}), true); var p := poly_of(r)
	rooms[r.id] = {"def": r, "poly": p, "in": inset(p, T), "y": float(l.y) + float(r.get("dy", 0.0)), "h": float(r.get("h", l.h)), "st": st, "style_surface": st.get("surface", ""), "id": r.id, "sd": _seed2(r.id)}
## openings crossing segment a-b on this level -> [{o, t0, t1}]
func _ops_on(a: Vector2, b: Vector2, level: String, tol := 0.24) -> Array:
	var d := (b - a).normalized(); var L := a.distance_to(b); var out := []
	for o in openings:
		if o.level != level: continue
		var c := Vector2(o.at[0], o.at[1]) - a; var t := c.dot(d); var hw := float(o.w) * 0.5
		if absf(c.cross(d)) < tol and t > -0.05 and t < L + 0.05: out.append({"o": o, "t0": t - hw, "t1": t + hw})
	return out
# ---------------------------------------------------------------- walls
func _wall(g: Geo, m: Material, a: Vector2, b: Vector2, n: Vector2, y0: float, top: Callable, ops: Array, solid := true, uo := 0.0) -> void:
	var d := (b - a); var L := d.length(); d /= L; var xs := [0.0, L]
	for q in ops: xs.append_array([clampf(q.t0, 0, L), clampf(q.t1, 0, L)])
	for i in 17: 
		if absf(top.call(a) - top.call(b)) > 0.01 or absf(top.call(a.lerp(b, 0.5)) - top.call(a)) > 0.01: xs.append(L * i / 16.0)
	xs.sort(); var N := Vector3(n.x, 0, n.y)
	for i in xs.size() - 1:
		var x0: float = xs[i]; var x1: float = xs[i + 1]
		if x1 - x0 < 1e-4: continue
		var pa := a + d * x0; var pb := a + d * x1; var ta: float = y0 + top.call(pa); var tb: float = y0 + top.call(pb); var spans := [[y0, INF]]; var mid := (x0 + x1) * 0.5
		for q in ops:
			if mid > q.t0 and mid < q.t1:
				var s: float = q.o._y + float(q.o.get("sill", 0.0)); var hd: float = s + float(q.o.h); var ns := []
				for sp in spans:
					if s > sp[0] + 0.01: ns.append([sp[0], minf(s, sp[1])])
					if hd < sp[1]: ns.append([maxf(hd, sp[0]), sp[1]])
				spans = ns
		for sp in spans:
			var a1 := minf(ta, sp[1]); var b1 := minf(tb, sp[1])
			if a1 <= sp[0] + 1e-3 and b1 <= sp[0] + 1e-3: continue
			a1 = maxf(a1, sp[0]); b1 = maxf(b1, sp[0]); var H := maxf(ta - y0, 0.5)
			g.quad(m, [Vector3(pa.x, sp[0], pa.y), Vector3(pb.x, sp[0], pb.y), Vector3(pb.x, b1, pb.y), Vector3(pa.x, a1, pa.y)], N,
				[Vector2(uo + x0, -sp[0]), Vector2(uo + x1, -sp[0]), Vector2(uo + x1, -b1), Vector2(uo + x0, -a1)], [Vector2(0, (sp[0] - y0) / H), Vector2(0, (sp[0] - y0) / H), Vector2(0, (b1 - y0) / H), Vector2(0, (a1 - y0) / H)], [], solid)
## moulding profile [[out,up],...] swept round a room, broken at openings lower than `below`
func _mould(g: Geo, m: Material, r: Dictionary, prof: Array, y: float, flip: bool, clear: float) -> void:
	var k: int = r.poly.size(); var ring := []
	for q in prof: ring.append(inset(r.poly, T + q[0]))
	var age := [Color(0, .5, 0)]      # dirt lies in the hollows of a moulding, and its arrises are rubbed
	for j in range(1, prof.size() - 1):
		var e0 := Vector2(prof[j][0] - prof[j - 1][0], prof[j][1] - prof[j - 1][1]).normalized(); var e1 := Vector2(prof[j + 1][0] - prof[j][0], prof[j + 1][1] - prof[j][1]).normalized(); var turn := e0.cross(e1) * (1.0 if flip else -1.0); age.append(Color(clampf(-turn * 1.6, 0, 1), clampf(turn * 1.3, 0, 1), 0))
	age.append(Color(.8, 0, 0))
	for i in k:
		if r.def.has("roof") and absf(ceil_at(r, r.in[i]) - ceil_at(r, r.in[(i + 1) % k])) > 0.01 and flip: continue
		var a: Vector2 = r.poly[i]; var b: Vector2 = r.poly[(i + 1) % k]; var L := a.distance_to(b); var cuts := [[0.0, L]]
		for q in _ops_on(a, b, r.def.level):
			var s := float(q.o.get("sill", 0.0)); var hit: bool = s < 0.25 if not flip else s + float(q.o.h) > r.h - 0.2
			if hit:
				var n2 := []
				for c in cuts:
					if q.t0 - clear > c[0]: n2.append([c[0], minf(c[1], q.t0 - clear)])
					if q.t1 + clear < c[1]: n2.append([maxf(c[0], q.t1 + clear), c[1]])
				cuts = n2
		var n := edge_n(r.poly, i); var yy: float = y if not flip else y
		if flip and r.def.has("roof"): yy = r.y + ceil_at(r, r.in[i]);
		if flip and yy - r.y < 1.0: continue
		for c in cuts:
			if c[1] - c[0] < 0.02: continue
			for j in prof.size() - 1:
				var A0: Vector2 = ring[j][i]; var A1: Vector2 = ring[j][(i + 1) % k]; var B0: Vector2 = ring[j + 1][i]; var B1: Vector2 = ring[j + 1][(i + 1) % k]
				var d := (b - a).normalized(); var f := func(p0: Vector2, p1: Vector2, t: float) -> Vector2: return a + d * clampf(t, (p0 - a).dot(d), (p1 - a).dot(d)) + n * (p0 - a).dot(n)
				var y0: float = yy + prof[j][1]; var y1: float = yy + prof[j + 1][1]; var pn := Vector2(prof[j + 1][1] - prof[j][1], -(prof[j + 1][0] - prof[j][0])).normalized()
				if pn.x < 0.0 or (pn.x == 0 and flip): pn = -pn
				var p: Array = [f.call(A0, A1, c[0]), f.call(A0, A1, c[1]), f.call(B0, B1, c[1]), f.call(B0, B1, c[0])]
				var N := Vector3(n.x * pn.x, pn.y, n.y * pn.x).normalized(); var v0 := j * 0.05
				g.quad(m, [Vector3(p[0].x, y0, p[0].y), Vector3(p[1].x, y0, p[1].y), Vector3(p[2].x, y1, p[2].y), Vector3(p[3].x, y1, p[3].y)], N, [Vector2(c[0], v0), Vector2(c[1], v0), Vector2(c[1], v0 + 0.05), Vector2(c[0], v0 + 0.05)], [], [age[j], age[j], age[j + 1], age[j + 1]], false)
func _holes_for(level: String) -> Array:
	var o := []
	for h in holes: if h.level == level: o.append(h.rect)
	for w in def.get("weak", []): if w.level == level: o.append(w.rect)
	return o
func _above(level: String) -> String:
	var y: float = levels[level].y; var best := ""; var by := INF
	for l in levels: if float(levels[l].y) > y and float(levels[l].y) < by: by = levels[l].y; best = l
	return best
## the ways people take through a room, doorway to doorway
func _ways(r: Dictionary) -> Array:
	var d := []; var out := []; var k: int = r.poly.size()
	for i in k: for q in _ops_on(r.poly[i], r.poly[(i + 1) % k], r.def.level): if q.o.get("type", "door") in ["door", "arch", "break"]: d.append(Vector2(q.o.at[0], q.o.at[1]))
	var c := Vector2.ZERO; for v in r.poly: c += v / k
	if d.size() == 1: out.append([d[0], c])
	for i in d.size(): for j in range(i + 1, d.size()): var m: Vector2 = (d[i] + d[j]) * 0.5; m = m.lerp(c, 0.35); out.append([d[i], m]); out.append([m, d[j]])
	return out
func _walked(ways: Array, p: Vector2) -> float:
	var b := 9.0; for s in ways: b = minf(b, Geometry2D.get_closest_point_to_segment(p, s[0], s[1]).distance_to(p))
	return 1.0 - smoothstep(0.25, 0.95, b)
## horizontal surface as a grid of cells, minus holes
func _slab(g: Geo, m: Material, r: Dictionary, y: float, up: bool, cut: Array, solid := true) -> void:
	var N := Vector3.UP if up else Vector3.DOWN; var p: PackedVector2Array = r.poly
	if not r.def.has("rect") :
		var t := Geometry2D.triangulate_polygon(p)
		for i in range(0, t.size(), 3):
			var v := []; var u := []
			for j in 3: v.append(Vector3(p[t[i + j]].x, y, p[t[i + j]].y)); u.append(p[t[i + j]])
			g.tri(m, v, N, u, [Vector2(0, .8), Vector2(0, .8), Vector2(0, .8)], [Color(.3, 0, 0), Color(.3, 0, 0), Color(.3, 0, 0)], solid)
		return
	var q: Array = r.def.rect; var xs := [float(q[0]), float(q[2])]; var zs := [float(q[1]), float(q[3])]; var lim := q
	for i in range(1, int((q[2] - q[0]) / 0.5)): xs.append(q[0] + i * 0.5)
	for i in range(1, int((q[3] - q[1]) / 0.5)): zs.append(q[1] + i * 0.5)
	for c in cut:
		for v in [c[0], c[2]]: if v > q[0] and v < q[2]: xs.append(float(v))
		for v in [c[1], c[3]]: if v > q[1] and v < q[3]: zs.append(float(v))
	if r.def.has("roof"):
		var rf: Dictionary = def.roofs[int(r.def.roof)]; var ax: bool = rf.get("axis", "x") == "x"; var lo: float = rf.rect[1] if ax else rf.rect[0]; var hi: float = rf.rect[3] if ax else rf.rect[2]
		for e in [r.h, 0.05]:
			var w: float = (e + r.y + 0.12 - float(rf.eave)) / float(rf.pitch); for v in [lo + w, hi - w]:
				if ax and v > q[1] and v < q[3]: zs.append(v)
				if not ax and v > q[0] and v < q[2]: xs.append(v)
		var c := (lo + hi) * 0.5
		if ax and c > q[1] and c < q[3]: zs.append(c)
		if not ax and c > q[0] and c < q[2]: xs.append(c)
	xs.sort(); zs.sort()
	var ways := _ways(r) if up else []
	var near := func(x: float, z: float) -> Color: var dd := minf(minf(x - lim[0], lim[2] - x), minf(z - lim[1], lim[3] - z)); return Color(clampf(1.0 - dd / 0.9, 0, 1), _walked(ways, Vector2(x, z)) if up else 0.0, 0)
	for i in xs.size() - 1:
		for j in zs.size() - 1:
			var x0: float = xs[i]; var x1: float = xs[i + 1]; var z0: float = zs[j]; var z1: float = zs[j + 1]
			if x1 - x0 < 1e-3 or z1 - z0 < 1e-3: continue
			var mx := (x0 + x1) * 0.5; var mz := (z0 + z1) * 0.5; var skip := false
			for c in cut: if mx > c[0] and mx < c[2] and mz > c[1] and mz < c[3]: skip = true
			if skip: continue
			var ps := [Vector2(x0, z0), Vector2(x1, z0), Vector2(x1, z1), Vector2(x0, z1)]; var v := []; var u := []; var cc := []
			for s in ps:
				var yy = y if up else r.y + ceil_at(r, s); v.append(Vector3(s.x, yy, s.y)); u.append(s); cc.append(near.call(s.x, s.y))
			var nn: Vector3 = (v[1] - v[0]).cross(v[3] - v[0]).normalized(); if nn.dot(N) < 0: nn = -nn
			g.quad(m, v, nn, u, [Vector2(0, .8), Vector2(0, .8), Vector2(0, .8), Vector2(0, .8)], cc, solid)
func wall_mat(r: Dictionary, ceiling := false) -> Material:
	var s: Dictionary = r.st; var w: Dictionary = (s.get("ceiling", {}) if ceiling else s.get("wall", {})).duplicate(); w["seed"] = r.sd; w["ceiling"] = ceiling; w["tint"] = col_of(w.get("tint")); w["under_tint"] = col_of(w.get("under_tint"), Color(0.92, 0.88, 0.80))
	if not w.has("tex"): w["tex"] = "worn_plaster_wall"
	if ceiling and not w.has("decay"): w["decay"] = clampf(float(s.wall.get("decay", 0.5)) + 0.08, 0, 1); w["lath"] = s.wall.get("ceil_lath", 0.7)
	return _soaked(Mats.wall(("c:" if ceiling else "w:") + r.id, w), r)
func floor_mat(r: Dictionary) -> Material:
	var f: Dictionary = r.st.floor.duplicate(); f["seed"] = r.sd; f["tint"] = col_of(f.get("tint")); return _soaked(Mats.floor_mat("f:" + r.id, f), r)
## Hands a room's surfaces the leaks that reach it: the stage's own ("leaks": from the roof, a chimney, a pipe) and one at either end of every sill whose glass has gone
func _soaked(m: Material, r: Dictionary) -> Material:
	if not m is ShaderMaterial or m.has_meta("soaked"): return m
	m.set_meta("soaked", true); var a := PackedVector4Array(); var k := PackedVector4Array(); var box := Rect2(r.poly[0], Vector2.ZERO)
	for p in r.poly: box = box.expand(p)
	for q in leaks_in(r.def.level): if box.grow(.45).has_point(Vector2(q[0].x, q[0].z)) and a.size() < 8: a.append(q[0]); k.append(q[1])
	if a.is_empty(): return m
	m.set_shader_parameter("leaks", a.size()); a.resize(8); k.resize(8); m.set_shader_parameter("leak", a); m.set_shader_parameter("leak_k", k); return m
var _leaks := {}
func leaks_in(lv: String) -> Array:
	if _leaks.has(lv): return _leaks[lv]
	var o := []; var y := 0.0; var h := 3.0
	for l in def.levels: if l.id == lv: y = float(l.y); h = float(l.h)
	for q in def.get("leaks", []): if q.level == lv: o.append([Vector4(q.at[0], y + float(q.get("y", h)), q.at[1], q.get("r", .8)), Vector4(q.get("k", .8), fmod(q.at[0] * 7.13 + q.at[1] * 3.71, 6.28) + 7.0, q.get("run", 1.2), .3 if q.get("drip", false) else 0.0)])
	for q in def.openings:
		if q.get("type", "") != "window" or q.level != lv or float(q.get("broken", 0.0)) < .4: continue
		var c := Vector2(q.at[0], q.at[1]); var f := Vector2.RIGHT
		for i in rooms: if rooms[i].def.level == lv: for j in rooms[i].poly.size(): var a: Vector2 = rooms[i].poly[j]; var e: Vector2 = rooms[i].poly[(j + 1) % rooms[i].poly.size()]; if Geometry2D.get_closest_point_to_segment(c, a, e).distance_to(c) < .06: f = (e - a).normalized()
		for s in [-1.0, 1.0]: o.append([Vector4(c.x + f.x * s * float(q.w) * .5, y + float(q.sill), c.y + f.y * s * float(q.w) * .5, .34), Vector4(clampf(float(q.broken) * 1.2, .5, 1.0), fmod(c.x * 5.3 + c.y * 2.9 + s, 6.28) + 7.0, float(q.sill) * 1.15, 1.0)])
	_leaks[lv] = o; return o
func _room(r: Dictionary) -> void:
	if r.def.get("open", false): return
	var n := Node3D.new(); n.name = "Room_" + r.id; root.add_child(n); var g := Geo.new(); var gm := Geo.new(); var k: int = r.poly.size(); var lvl: String = r.def.level
	var top := func(p: Vector2) -> float: return ceil_at(r, p)
	var per := 0.0
	if not r.st.has("wall_solid"): 
		var wm := wall_mat(r)
		for i in k:
			var a: Vector2 = r.in[i]; var b: Vector2 = r.in[(i + 1) % k]; _wall(g, wm, a, b, edge_n(r.poly, i), r.y, top, _ops_on(a, b, lvl), true, per); per += a.distance_to(b)
	else:
		var sm := Mats.get_mat(r.st.wall_solid)
		for i in k: var a: Vector2 = r.in[i]; var b: Vector2 = r.in[(i + 1) % k]; _wall(g, sm, a, b, edge_n(r.poly, i), r.y, top, _ops_on(a, b, lvl), true, per); per += a.distance_to(b)
	if not r.def.get("no_floor", false): _slab(g, floor_mat(r), r, r.y, true, _holes_for(lvl))
	if not r.def.get("no_ceiling", false):
		var up := _above(lvl); var beams: bool = r.st.get("beams", false)
		_slab(g, wall_mat(r, true) if not beams else Mats.get_mat("wood_old"), r, r.y + r.h, false, _holes_for(up) if up != "" and not r.def.has("roof") else [])
		if beams: _joists(gm, r)
	var tm := Mats.get_mat(r.st.get("trim", "trim_white"))
	var bh: float = r.st.get("base", 0.2)
	if bh > 0.0: _mould(gm, tm, r, [[0.0, bh + 0.035], [0.012, bh + 0.03], [0.018, bh], [0.024, bh - 0.02], [0.024, 0.03], [0.038, 0.02], [0.04, 0.0]], r.y, false, 0.108)
	var cr: float = r.st.get("crown", 0.0)
	if cr > 0.0: _mould(gm, tm, r, [[0.0, -cr], [0.02, -cr + 0.005], [0.024, -cr * 0.8], [0.05, -cr * 0.55], [cr * 0.6, -cr * 0.28], [cr * 0.72, -cr * 0.2], [cr * 0.95, -0.02], [cr, 0.0]], r.y + r.h, true, 0.0)
	var ws: float = r.st.get("wainscot", 0.0)
	if ws > 0.0: _wainscot(gm, tm, r, ws)
	elif r.st.get("rail", 0.0) > 0.0: var ry: float = r.st.rail; _mould(gm, tm, r, [[0.0, ry + 0.03], [0.022, ry + 0.022], [0.03, ry], [0.02, ry - 0.03], [0.0, ry - 0.036]], r.y, false, 0.108)
	occ.append_array(g.col); g.commit(n, "shell"); var t := gm.commit(n, "trim", false)
	if t: t.visibility_range_end = 45.0
func _joists(g: Geo, r: Dictionary) -> void:
	var q: Array = r.def.rect; var m := Mats.get_mat("wood_beam"); var ax: bool = r.st.get("joist_axis", "x") == "x"; var span: float = (q[3] - q[1]) if ax else (q[2] - q[0]); var n := int(span / 0.45)
	var cut := _holes_for(_above(r.def.level)) if _above(r.def.level) != "" else []
	for i in range(1, n):
		var c: float = (q[1] if ax else q[0]) + span * i / n; var segs := [[float(q[0] if ax else q[1]) + T, float(q[2] if ax else q[3]) - T]]
		for h in cut:
			var lo: float = h[1] if ax else h[0]; var hi: float = h[3] if ax else h[2]; var a: float = h[0] if ax else h[1]; var b: float = h[2] if ax else h[3]
			if c > lo and c < hi:
				var ns := []; for s in segs:
					if a > s[0]: ns.append([s[0], minf(a, s[1])])
					if b < s[1]: ns.append([maxf(b, s[0]), s[1]])
				segs = ns
		for s in segs:
			if r.def.has("roof"):      # under a slope a ceiling joist stops where the roof comes down to meet it
				while s[1] > s[0] and ceil_at(r, Vector2(s[0], c) if ax else Vector2(c, s[0])) < r.h - 0.06: s[0] += 0.05
				while s[1] > s[0] and ceil_at(r, Vector2(s[1], c) if ax else Vector2(c, s[1])) < r.h - 0.06: s[1] -= 0.05
			var L: float = s[1] - s[0]; var mid: float = (s[0] + s[1]) * 0.5; if L < 0.05: continue
			var o := Vector3(mid, r.y + r.h - 0.09, c) if ax else Vector3(c, r.y + r.h - 0.09, mid)
			if r.def.has("roof"): o.y = r.y + ceil_at(r, Vector2(o.x, o.z)) - 0.06
			g.box(m, Transform3D(Basis(), o), Vector3(L, 0.18, 0.055) if ax else Vector3(0.055, 0.18, L))
func _wainscot(g: Geo, m: Material, r: Dictionary, h: float) -> void:
	var k: int = r.poly.size(); _mould(g, m, r, [[0.0, h + 0.035], [0.034, h + 0.03], [0.04, h + 0.01], [0.022, h - 0.02], [0.016, h - 0.035]], r.y, false, 0.108); _mould(g, m, r, [[0.014, h], [0.014, 0.2]], r.y, false, 0.108)
	for i in k:
		var a: Vector2 = r.in[i]; var b: Vector2 = r.in[(i + 1) % k]; var d := (b - a).normalized(); var n := edge_n(r.poly, i); var L := a.distance_to(b); var cuts := [[0.0, L]]
		for q in _ops_on(a, b, r.def.level):
			var s := float(q.o.get("sill", 0.0)); var ns := []; if s >= h: continue
			for c in cuts:
				if q.t0 - 0.112 > c[0]: ns.append([c[0], minf(c[1], q.t0 - 0.112)])
				if q.t1 + 0.112 < c[1]: ns.append([maxf(c[0], q.t1 + 0.112), c[1]])
			cuts = ns
		var B := Basis(Vector3(d.x, 0, d.y), Vector3.UP, Vector3(d.x, 0, d.y).cross(Vector3.UP)); var y0: float = r.y + 0.22; var y1: float = r.y + h - 0.03
		for c in cuts:
			var W: float = c[1] - c[0]; if W < 0.25: continue
			var np := maxi(1, int(round(W / 0.55))); var pw := W / np
			for yy in [y0 + 0.04, y1 - 0.035]: var ce = a + d * ((c[0] + c[1]) * 0.5) + n * 0.02; g.box(m, Transform3D(B, Vector3(ce.x, yy, ce.y)), Vector3(W, 0.08, 0.02))
			for j in np + 1: var ce := a + d * clampf(c[0] + pw * j, c[0] + 0.035, c[1] - 0.035) + n * 0.02; g.box(m, Transform3D(B, Vector3(ce.x, (y0 + y1) * 0.5, ce.y)), Vector3(0.07, y1 - y0, 0.0205))
			for j in np:
				var ce = a + d * (c[0] + pw * (j + 0.5)); var x0 := 0.035 if j > 0 else 0.07; var x1 := 0.035 if j < np - 1 else 0.07      # the end stiles stand whole inside the run
				_panel(g, m, Transform3D(B, Vector3(ce.x, (y0 + y1) * 0.5, ce.y)), -pw * .5 + x0, pw * .5 - x1, -(y1 - y0) * .5 + 0.08, (y1 - y0) * .5 - 0.075, B.z.dot(Vector3(n.x, 0, n.y)))
## one raised and fielded panel: a moulding stuck round the opening, a sunk groove, a wide bevel, and the field standing proud again
func _panel(g: Geo, m: Material, x: Transform3D, u0: float, u1: float, v0: float, v1: float, sg: float) -> void:
	if u1 - u0 < 0.12 or v1 - v0 < 0.12: g.box(m, x * Transform3D(Basis(), Vector3((u0 + u1) * .5, (v0 + v1) * .5, 0.016 * sg)), Vector3(u1 - u0, v1 - v0, 0.008)); return
	const P := [[0.0, 0.030, 0.0, 0.8], [0.005, 0.0315, 0.0, 1.0], [0.014, 0.024, 0.3, 0.3], [0.019, 0.016, 1.0, 0.0], [0.024, 0.0155, 1.0, 0.0], [0.060, 0.0225, 0.1, 0.2], [0.062, 0.0265, 0.0, 1.0]]
	var o := Vector2(x.origin.x * 1.7 + x.origin.z * 2.3, x.origin.y + x.origin.x)
	var at := func(q: Array, i: int) -> Vector3: return Vector3([u0 + q[0], u1 - q[0], u1 - q[0], u0 + q[0]][i], [v0 + q[0], v0 + q[0], v1 - q[0], v1 - q[0]][i], q[1] * sg)
	for j in P.size() - 1:
		var p: Array = P[j]; var q: Array = P[j + 1]; var c0 := Color(p[2], p[3], 0); var c1 := Color(q[2], q[3], 0)
		for i in 4:
			var k := (i + 1) % 4; var a: Vector3 = at.call(p, i); var b: Vector3 = at.call(p, k); var c: Vector3 = at.call(q, k); var e: Vector3 = at.call(q, i); var nn := (b - a).cross(c - a).normalized(); nn = nn if nn.z * sg > 0.0 else -nn
			var f := func(t: Vector3) -> Vector2: return (Vector2(t.y, t.x) if i % 2 == 0 else Vector2(t.x, t.y)) + o      # the grain follows the longer way of each strip
			g.quad(m, [x * a, x * b, x * c, x * e], x.basis * nn, [f.call(a), f.call(b), f.call(c), f.call(e)], [], [c0, c0, c1, c1], false)
	var z: Array = P[-1]; var cs := []; var us := []; for i in 4: var t: Vector3 = at.call(z, i); cs.append(x * t); us.append(Vector2(t.x, t.y) + o)
	g.quad(m, cs, x.basis * Vector3(0, 0, sg), us, [], [], false)
# ---------------------------------------------------------------- openings
func frame_of(o: Dictionary) -> Dictionary:
	var c := Vector2(o.at[0], o.at[1]); var best := {}; var bd := 0.3; var sides := []
	for id in rooms:
		var r: Dictionary = rooms[id]; if r.def.level != o.level: continue
		for i in r.poly.size():
			var a: Vector2 = r.poly[i]; var b: Vector2 = r.poly[(i + 1) % r.poly.size()]; var d := (b - a).normalized(); var t := (c - a).dot(d); var e := absf((c - a).cross(d))
			if t > 0.0 and t < a.distance_to(b) and e < bd: sides.append(id); if best.is_empty(): best = {"d": d, "n": edge_n(r.poly, i), "r": r}
	if best.is_empty(): push_error("opening not on any wall: " + str(o)); return {}
	best["sides"] = sides; var d3 := Vector3(best.d.x, 0, best.d.y); var n3 := Vector3(best.n.x, 0, best.n.y); if d3.cross(Vector3.UP).dot(n3) < 0: d3 = -d3
	best["x"] = Transform3D(Basis(d3, Vector3.UP, n3), Vector3(c.x, o._y + float(o.get("sill", 0.0)), c.y)); return best   # +z points into best.r
func _opening(o: Dictionary) -> void:
	var f := frame_of(o); if f.is_empty(): return
	var w := float(o.w); var h := float(o.h); var x: Transform3D = f.x; var g := Geo.new(); var st: Dictionary = f.r.st; var tm := Mats.get_mat(o.get("trim", st.get("trim", "trim_white"))); var ext: bool = f.sides.size() == 1
	var z0 := -(T + EXT - T) if ext else -T; if ext: z0 = -EXT
	var z1 := T; var dep := z1 - z0; var zc := (z0 + z1) * 0.5; var at := func(p: Vector3) -> Transform3D: return Transform3D(x.basis, x * p)
	var n := Node3D.new(); n.name = "Opening"; root.add_child(n); o["_x"] = x; o["_sides"] = f.sides
	var kind: String = o.get("type", "door")
	if kind == "transom": _transom(n, o, x, w, h, zc, dep, tm); return
	if kind == "break":   # ragged hole through plaster: lath stubs and studs showing
		var lm := Mats.get_mat("wood_lath")
		for sg in [-1.0, 1.0]: g.box(Mats.get_mat("wood_beam"), at.call(Vector3(sg * w * 0.5, h * 0.5, zc)), Vector3(0.05, h, dep - 0.03), true)
		g.box(Mats.get_mat("wood_beam"), at.call(Vector3(0, h, zc)), Vector3(w, 0.05, dep - 0.03), true)
		for i in int(h / 0.05):
			for sg in [-1.0, 1.0]:
				var l := rng.randf_range(0.02, 0.17); for zz in [z0 + 0.012, z1 - 0.012]: g.box(lm, at.call(Vector3(sg * (w * 0.5 - l * 0.5), i * 0.05 + 0.03, zz)), Vector3(l, 0.034, 0.008))
		g.commit(n, "break"); return
	var jt := 0.022
	for sg in [-1.0, 1.0]: g.box(tm, at.call(Vector3(sg * (w * 0.5 - jt * 0.5), h * 0.5, zc)), Vector3(jt, h, dep), true)
	g.box(tm, at.call(Vector3(0, h - jt * 0.5, zc)), Vector3(w, jt, dep), true)
	var cw := 0.12
	for side in ([1.0] if ext else [1.0, -1.0]):
		var zf: float = (z1 if side > 0 else z0) + side * 0.012
		for sg in [-1.0, 1.0]:
			g.box(tm, at.call(Vector3(sg * (w * 0.5 + cw * 0.5 - 0.012), h * 0.5, zf)), Vector3(cw, h, 0.024)); g.box(tm, at.call(Vector3(sg * (w * 0.5 + cw - 0.022), h * 0.5, zf + side * 0.012)), Vector3(0.022, h, 0.018)); g.box(tm, at.call(Vector3(sg * (w * 0.5 + 0.004), h * 0.5, zf + side * 0.009)), Vector3(0.014, h, 0.014))
			if kind != "window": g.box(tm, at.call(Vector3(sg * (w * 0.5 + cw * 0.5 - 0.012), 0.12, zf + side * 0.006)), Vector3(cw + 0.012, 0.24, 0.034))
		g.box(tm, at.call(Vector3(0, h + 0.075, zf)), Vector3(w + cw * 2 - 0.024, 0.15, 0.026)); g.box(tm, at.call(Vector3(0, h + 0.16, zf + side * 0.018)), Vector3(w + cw * 2 + 0.05, 0.03, 0.06)); g.box(tm, at.call(Vector3(0, h + 0.006, zf + side * 0.008)), Vector3(w + cw * 2, 0.018, 0.03))
	if ext:   # exterior casing
		var em := Mats.get_mat(def.get("ext_trim", "trim_green")); var zf := z0 - 0.015
		for sg in [-1.0, 1.0]: g.box(em, at.call(Vector3(sg * (w * 0.5 + 0.06), h * 0.5, zf)), Vector3(0.13, h + 0.02, 0.04))
		g.box(em, at.call(Vector3(0, h + 0.09, zf)), Vector3(w + 0.30, 0.18, 0.045)); g.box(em, at.call(Vector3(0, h + 0.195, zf - 0.03)), Vector3(w + 0.38, 0.035, 0.11))
		if kind == "window": g.box(em, at.call(Vector3(0, -0.03, zf - 0.03)), Vector3(w + 0.30, 0.055, 0.12))
	if kind == "window": _window(g, n, o, x, w, h, z0, z1, tm)
	elif float(o.get("sill", 0.0)) == 0.0: g.box(Mats.get_mat("stair_tread"), at.call(Vector3(0, 0.006, zc)), Vector3(w, 0.014, dep + 0.02))
	g.commit(n, "frame")
## a glazed light inside the house: over a door, or high in a wall to lend a dark room some of its neighbour's daylight
func _transom(n: Node3D, o: Dictionary, x: Transform3D, w: float, h: float, zc: float, dep: float, tm: Material) -> void:
	var g := Geo.new(); var glass = Panes.new(hash(Vector3i(x.origin * 100.0))); var at := func(p: Vector3) -> Transform3D: return Transform3D(x.basis, x * p)
	for sg in [-1.0, 1.0]: g.box(tm, at.call(Vector3(sg * (w * 0.5 - 0.011), h * 0.5, zc)), Vector3(0.022, h, dep))
	for yy in [0.011, h - 0.011]: g.box(tm, at.call(Vector3(0, yy, zc)), Vector3(w, 0.022, dep))
	for side in [1.0, -1.0]:
		var zf: float = zc + side * (dep * 0.5 + 0.012)
		for sg in [-1.0, 1.0]: g.box(tm, at.call(Vector3(sg * (w * 0.5 + 0.04), h * 0.5, zf)), Vector3(0.10, h + 0.02, 0.024))
		for yy in ([h + 0.045] if o.get("over", true) else [h + 0.045, -0.045]): g.box(tm, at.call(Vector3(0, yy, zf)), Vector3(w + 0.18, 0.10, 0.026))
		g.box(tm, at.call(Vector3(0, h + 0.10, zf + side * 0.012)), Vector3(w + 0.24, 0.024, 0.05))
	var li: Array = o.get("lights", [2, 1]); var nx := int(li[0]); var ny := int(li[1]); var fw := 0.036; var iw := w - 0.044 - fw * 2; var ih := h - 0.044 - fw * 2; var y0 := 0.022 + fw
	for sg in [-1.0, 1.0]: g.box(tm, at.call(Vector3(sg * (iw + fw) * 0.5, h * 0.5, zc)), Vector3(fw, h - 0.044, 0.032))
	for yy in [y0 - fw * 0.5, y0 + ih + fw * 0.5]: g.box(tm, at.call(Vector3(0, yy, zc)), Vector3(w - 0.044, fw, 0.032))
	for i in range(1, nx): g.box(tm, at.call(Vector3(-iw * 0.5 + iw * i / nx, h * 0.5, zc)), Vector3(0.018, ih, 0.024))
	for i in range(1, ny): g.box(tm, at.call(Vector3(0, y0 + ih * i / ny, zc)), Vector3(iw, 0.018, 0.024))
	for i in nx: for j in ny:
		if rng.randf() < float(o.get("broken", 0.0)): continue
		var a := Vector2(-iw * 0.5 + iw * i / nx, y0 + ih * j / ny); var b := a + Vector2(iw / nx, ih / ny); glass.pane(Transform3D(x.basis, x * Vector3(a.x, a.y, zc)), b.x - a.x, b.y - a.y, false)
	glass.commit(n, "glass", 0.0, glass.r.randf_range(.12, .4))
	var body := StaticBody3D.new(); body.collision_layer = 1; var cs := CollisionShape3D.new(); var bs := BoxShape3D.new(); bs.size = Vector3(w, h, 0.05); cs.shape = bs; body.add_child(cs); body.transform = at.call(Vector3(0, h * 0.5, zc)); n.add_child(body); g.commit(n, "frame")
## Every piece that left the frame lies somewhere: most of it on the side it was knocked towards, a little on the other, some on the sill
var shards: Array[Vector3] = []
func _shards(n: Node3D, gl: Panes, x: Transform3D, w: float, sill: float, z0: float, z1: float) -> void:
	var inward := gl.r.randf() < .62; var bits := gl.shatter(); var room := x * Vector3(0, -sill, z1); var gy := float(def.get("ground_y", 0.0)); var yard := x * Vector3(0, 0, z0 - .05); var drop := yard.y - gy; yard.y = gy
	var bad := func(p: Vector3) -> bool:
		for q in def.get("weak", []): if absf(float(levels[q.level].y) - p.y) < .5 and p.x > q.rect[0] and p.x < q.rect[2] and p.z > q.rect[1] and p.z < q.rect[3]: return true
		return false
	var cut := int(bits.size() * (.84 if inward else .20)); var c := gl.litter(n, Transform3D(x.basis, room), w, bits.slice(0, cut), .30, 0.0, bad, sill); if c: shards.append(room + x.basis.z.normalized() * .35)
	if drop > .2: c = gl.litter(n, Transform3D(x.basis.rotated(Vector3.UP, PI), yard), w, bits.slice(cut), .35 + drop * .09, .7, bad, 0.0); if c: shards.append(yard - x.basis.z.normalized() * .4)
## how much sky a window sees from outside: less under a porch roof, less again from a well below the ground
func _sky(o: Dictionary, x: Transform3D) -> float:
	var p := x * Vector3(0, 0, -.6)
	for q in def.get("porches", []):
		if float(q.get("roof", 0)) > p.y and p.y > -.3 and Rect2(q.rect[0], q.rect[1], q.rect[2] - q.rect[0], q.rect[3] - q.rect[1]).grow(.2).has_point(Vector2(p.x, p.z)): return .42
	return .5 if p.y < -.3 else .85
func _window(g: Geo, n: Node3D, o: Dictionary, x: Transform3D, w: float, h: float, z0: float, z1: float, tm: Material) -> void:
	var at := func(p: Vector3) -> Transform3D: return Transform3D(x.basis, x * p)
	g.box(tm, at.call(Vector3(0, -0.018, z1 + 0.035)), Vector3(w + 0.30, 0.032, 0.11)); g.box(tm, at.call(Vector3(0, -0.085, z1 + 0.012)), Vector3(w + 0.2, 0.10, 0.022))
	var iw := w - 0.044; var ih := h - 0.022; var glass = Panes.new(hash(Vector3i(x.origin * 100.0))); var broken := float(o.get("broken", 0.12)); var open := float(o.get("open", 0.0))
	var zc := (z0 + z1) * 0.5 - 0.02; var mun: Array = o.get("lights", [2, 1])
	for s in 2:
		var zz: float = zc + (0.02 if s == 0 else -0.02); var y0 := ih * 0.5 * s; if s == 0: y0 += open * ih * 0.45
		var y1 := y0 + ih * 0.5 + (0.02 if s == 0 else 0.0); var sw := 0.045; var cy := (y0 + y1) * 0.5
		for sg in [-1.0, 1.0]: g.box(tm, at.call(Vector3(sg * (iw * 0.5 - sw * 0.5), cy, zz)), Vector3(sw, y1 - y0, 0.034))
		g.box(tm, at.call(Vector3(0, y0 + 0.03, zz)), Vector3(iw, 0.06 if s == 0 else 0.04, 0.034)); g.box(tm, at.call(Vector3(0, y1 - 0.02, zz)), Vector3(iw, 0.04, 0.034))
		var nx := int(mun[0]); var ny := int(mun[1]); var gx := iw - sw * 2; var gy := y1 - y0 - 0.09
		for i in range(1, nx): g.box(tm, at.call(Vector3(-gx * 0.5 + gx * i / nx, cy, zz)), Vector3(0.018, gy, 0.026))
		for i in range(1, ny): g.box(tm, at.call(Vector3(0, y0 + 0.055 + gy * i / ny, zz)), Vector3(gx, 0.018, 0.026))
		for i in nx: for j in ny:
			var a := Vector2(-gx * 0.5 + gx * i / nx, y0 + 0.055 + gy * j / ny); var b := a + Vector2(gx / nx, gy / ny)
			var hit := rng.randf() < broken; if hit: for k in 4: rng.randf_range(.3, .8)      # keeps the later dice where they were
			glass.pane(Transform3D(x.basis, x * Vector3(a.x, a.y, zz)), b.x - a.x, b.y - a.y, hit)
	glass.commit(n, "glass", _sky(o, x), glass.r.randf_range(.12, .55)); if not glass.fallen.is_empty(): _shards(n, glass, x, w, float(o.get("sill", 0.0)), z0, z1)
	var body := StaticBody3D.new(); body.collision_layer = 1; var cs := CollisionShape3D.new(); var bs := BoxShape3D.new(); bs.size = Vector3(w, h, 0.05); cs.shape = bs; body.add_child(cs); body.transform = at.call(Vector3(0, h * 0.5, zc)); n.add_child(body)
	var bd := int(o.get("boards", 0)); var bm := Mats.get_mat("wood_old")
	for i in bd: g.box(bm, Transform3D(x.basis * Basis(Vector3(0, 0, 1), rng.randf_range(-0.07, 0.07)), x * Vector3(rng.randf_range(-.03, .03), h * (i + 0.5) / bd + rng.randf_range(-.04, .04), z0 - 0.055 - 0.004 * i)), Vector3(w + 0.26, 0.18, 0.024))
	var cur: String = o.get("curtain", "")
	if cur != "":
		var rod := Transform3D(x.basis * Basis(Vector3(0, 0, 1), PI / 2), x * Vector3(0, h + 0.10, z1 + 0.10)); var cy := CylinderMesh.new(); cy.top_radius = 0.013; cy.bottom_radius = 0.013; cy.height = w + 0.5; var ri := MeshInstance3D.new(); ri.mesh = cy; ri.material_override = Mats.get_mat("brass"); ri.transform = rod; n.add_child(ri)
		_curtains(n, o, x, w, h, z1, 1.0 - bd * 0.2)
	if bd < 4: windows.append({"o": o, "x": x, "w": w, "h": h, "open": 1.0 - bd * 0.2, "level": o.level, "room": o._sides[0]})
## modelled lengths of cloth (tools/blender/build_cloth2.py): the two of a pair always differ, and here and there a tie is gone and the cloth hangs straight
const DRAPES := [["curtain_tied_a", "curtain_tied_b"], ["curtain_straight_a", "curtain_tied_a"], ["curtain_tied_b", "curtain_tied_a"], ["curtain_tied_a", "curtain_straight_b"]]
var hung := 0
func _curtains(n: Node3D, o: Dictionary, x: Transform3D, w: float, h: float, z1: float, open: float) -> void:
	var cur: String = o.curtain; var tint: Color = col_of(o.curtain_tint) if o.has("curtain_tint") else Color(0.36, 0.135, 0.115); var net := cur == "sheer" and not o.has("curtain_tint"); var cotton := not net and tint.get_luminance() > 0.33
	var pair: Array = ["curtain_sheer_a", "curtain_sheer_b"] if net else ["curtain_cotton_a", "curtain_cotton_b"] if cotton else DRAPES[hung % 4]; var k := 0; var flip := hung % 2 == 1; if flip and (net or cotton): pair = [pair[1], pair[0]]
	hung += 1; var size := Vector2(0.545, 2.10) if net else Vector2(0.515, 2.09) if cotton else Vector2(0.515, 2.375); var drop := h + (0.06 if cur == "sheer" else 0.30)
	for sg in ([-1.0, 1.0] if cur != "one" else [-1.0]):
		var c := MeshInstance3D.new(); var cn: String = pair[k]; k += 1; c.mesh = Kit.mirror(cn) if sg > 0 else Kit.mesh(cn); c.name = "curtain"; var reach := (w * 0.5 + 0.03) / size.x
		c.transform = Transform3D(x.basis * Basis.from_scale(Vector3(reach, drop / size.y, 1.0)), x * Vector3(sg * (w * 0.5 + 0.05), h + 0.10, z1 + 0.10)); if sg < 0: rng.randf_range(-0.02, 0.05)      # keeps the later dice where they were
		c.set_meta("curtain", "sheer" if cur == "sheer" else "heavy"); if cur == "sheer": c.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		for i in c.mesh.get_surface_count(): var m := Mats.drape(c.mesh.surface_get_material(i), tint if not net else Color(0.82, 0.80, 0.73), net, cotton); if m: c.set_surface_override_material(i, m)
		var at := x * Vector3(0, h * 0.5, z1); c.set_instance_shader_parameter("win", Vector4(at.x, at.y, at.z, w * 0.5)); c.set_instance_shader_parameter("win_n", Vector4(x.basis.z.normalized().x, x.basis.z.normalized().z, h * 0.5, open))
		c.gi_mode = GeometryInstance3D.GI_MODE_DISABLED; n.add_child(c)
# ---------------------------------------------------------------- outside
func _exterior() -> void:
	var g := Geo.new(); var sid := Mats.get_mat(def.get("siding", "siding")); var tr := Mats.get_mat(def.get("ext_trim", "trim_green")); var ys := []
	for l in levels: ys.append(float(levels[l].y))
	ys.sort()
	for l in levels:
		var y: float = levels[l].y; if y < -0.01: continue
		var u: Array[PackedVector2Array] = []
		for id in rooms: if rooms[id].def.level == l and not rooms[id].def.get("open", false) and not rooms[id].def.get("inner", false): u.append(Geometry2D.offset_polygon(rooms[id].poly, 0.004, Geometry2D.JOIN_MITER)[0])
		var merged := true
		while merged:
			merged = false
			for i in u.size():
				for j in range(i + 1, u.size()):
					var m := Geometry2D.merge_polygons(u[i], u[j]); var outer: Array[PackedVector2Array] = []; for q in m: if not Geometry2D.is_polygon_clockwise(q): outer.append(q)
					if outer.size() == 1: u[i] = outer[0]; u.remove_at(j); merged = true; break
				if merged: break
		var nx: int = ys.find(y) + 1; var top_y: float = (ys[nx] - SLAB) if nx < ys.size() else y + float(levels[l].h); var roofs: Array = def.get("roofs", []); var last := nx >= ys.size()
		for p0 in u:
			var p := p0; if Geometry2D.is_polygon_clockwise(p): p.reverse()
			var o := inset(p, -EXT); var k := o.size(); var per := 0.0; var y0 := y - SLAB if y > 0.5 else y - SLAB
			for i in k:
				var a := o[i]; var b := o[(i + 1) % k]; if a.distance_to(b) < 0.05: continue
				var n := -edge_n(o, i); var under := -1
				if last: for q in roofs.size(): if _in_rect(roofs[q].rect, (a + b) * 0.5, 0.3): under = q
				var top := func(pt: Vector2) -> float: return (roof_y(roofs[under], pt) - 0.10 if under >= 0 else top_y) - y0
				_wall(g, sid, a, b, n, y0, top, _ops_on(a, b, l, 0.3), true, per); per += a.distance_to(b)
				if not last or under < 0:
					var B := Basis(Vector3(b.x - a.x, 0, b.y - a.y).normalized(), Vector3.UP, Vector3(n.x, 0, n.y)); var mid := (a + b) * 0.5 + n * 0.02
					g.box(tr, Transform3D(B, Vector3(mid.x, y0 + 0.09, mid.y)), Vector3(a.distance_to(b) + 0.06, 0.18, 0.05)); 
				var h2: float = top.call(a); if h2 > 1.0 and under < 0: g.box(tr, Transform3D(Basis(), Vector3(a.x, y0 + h2 * 0.5, a.y)), Vector3(0.16, h2, 0.16))
			if y < 0.5:   # foundation
				var f := inset(p, -EXT + 0.04); var gy: float = def.get("ground_y", -0.9)
				for i in k: var a := f[i]; var b := f[(i + 1) % k]; var n := -edge_n(f, i); _wall(g, Mats.get_mat("stone"), a, b, n, gy - 0.4, func(_p): return y - SLAB - gy + 0.4, _ops_on(a, b, "_none"), true)
	occ.append_array(g.col); g.commit(root, "Exterior")
func _in_rect(q: Array, p: Vector2, tol: float) -> bool: return p.x > q[0] - tol and p.x < q[2] + tol and p.y > q[1] - tol and p.y < q[3] + tol
func _roofs() -> void:
	var g := Geo.new(); var un := Mats.get_mat("wood_old"); var sh := un; var tr := Mats.get_mat(def.get("ext_trim", "trim_green"))      # boards only: the slates lie on them one by one
	var skin := Node3D.new(); skin.name = "Weather"; root.add_child(skin); var ws := Outside.new(self, skin); var iron := Outside.Sheet.new(Mats.get_mat("iron_out")); var stacks: Array = def.get("chimneys", [])
	for rf in def.get("roofs", []):
		var q: Array = rf.rect; var ax: bool = rf.get("axis", "x") == "x"; var ov: float = rf.get("overhang", 0.45); var lo: float = q[1] if ax else q[0]; var hi: float = q[3] if ax else q[2]; var s0: float = (q[0] if ax else q[1]) - ov; var s1: float = (q[2] if ax else q[3]) + ov; var c := (lo + hi) * 0.5; var pit: float = rf.pitch; var pk: float = float(rf.eave) + (hi - lo) * 0.5 * pit; var ey: float = float(rf.eave) - ov * pit
		for side in [-1.0, 1.0]:
			var N := (Vector3(0, 1.0, side * pit) if ax else Vector3(side * pit, 1.0, 0)).normalized(); var e: float = (lo - ov) if side < 0 else (hi + ov); var SL := Vector2(e - c, ey - pk).length(); var us := [s0, s1]; var vs := [0.0, SL]; var cuts := []
			for h in rf.get("holes", []):
				if (h.side < 0) == (side < 0): cuts.append(h); us.append_array([float(h.u0), float(h.u1)]); vs.append_array([float(h.v0), float(h.v1)])
			if rf.has("over"):
				for i in 24: us.append(lerpf(s0, s1, i / 24.0)); vs.append(SL * i / 24.0)
			us.sort(); vs.sort()
			var P := func(u: float, v: float, d: float) -> Vector3:
				var t := v / SL; var cr := lerpf(c, e, t); var yy := lerpf(pk, ey, t); return (Vector3(u, yy, cr) if ax else Vector3(cr, yy, u)) + N * d
			for i in us.size() - 1: for j in vs.size() - 1:
				var mu: float = (us[i] + us[i + 1]) * 0.5; var mv: float = (vs[j] + vs[j + 1]) * 0.5; var skip := false
				for h in cuts: if mu > h.u0 and mu < h.u1 and mv > h.v0 and mv < h.v1: skip = true
				if rf.has("over"):
					var pc: Vector3 = P.call(mu, mv, 0.0); var over: Dictionary = def.roofs[int(rf.over)]
					if _in_rect(over.rect, Vector2(pc.x, pc.z), 0.5) and pc.y < roof_y(over, Vector2(pc.x, pc.z)) + 0.02: skip = true
				if skip or us[i + 1] - us[i] < 1e-4 or vs[j + 1] - vs[j] < 1e-4: continue
				var uv := [Vector2(us[i], vs[j]), Vector2(us[i + 1], vs[j]), Vector2(us[i + 1], vs[j + 1]), Vector2(us[i], vs[j + 1])]
				g.quad(sh, [P.call(us[i], vs[j], .05), P.call(us[i + 1], vs[j], .05), P.call(us[i + 1], vs[j + 1], .05), P.call(us[i], vs[j + 1], .05)], N, uv); g.quad(un, [P.call(us[i], vs[j], -.04), P.call(us[i + 1], vs[j], -.04), P.call(us[i + 1], vs[j + 1], -.04), P.call(us[i], vs[j + 1], -.04)], -N, uv, [], [], false)
			for h in cuts:   # snapped rafters across the opening
				if h.get("clean", false): continue      # something is built there: a tower, a dormer
				var u: float = h.u0 + 0.15
				while u < h.u1: var a: Vector3 = P.call(u, h.v0 - .1, -.1); var b: Vector3 = P.call(u, h.v1 + .1 if rng.randf() < .55 else lerpf(h.v0, h.v1, rng.randf_range(.2, .7)), -.1); _beam(g, Mats.get_mat("wood_beam"), a, b, .05, .13); u += 0.42
			_beam(g, tr, P.call(s0, SL, 0), P.call(s1, SL, 0), .05, .2)
			var main: bool = not rf.has("over"); var lift := func(u: float, v: float) -> float: return Outside.sag((u - s0) / (s1 - s0)) * lerpf(1.0, .25, v / SL) * (1.0 if main else .4)
			var bare := func(u: float, v: float) -> bool:
				if u < s0 or u > s1: return true
				for h in cuts: if u > h.u0 - .06 and u < h.u1 + .06 and v > h.v0 - .10 and v < h.v1 + .08: return true
				if main: return false
				var pc: Vector3 = P.call(u, v, 0.0); var o2: Dictionary = def.roofs[int(rf.over)]; return _in_rect(o2.rect, Vector2(pc.x, pc.z), 0.5) and pc.y < roof_y(o2, Vector2(pc.x, pc.z)) + .02
			var soot := func(u: float, v: float) -> float:
				var k := 0.0
				if main: for ch in stacks: k = maxf(k, smoothstep(.75, .15, absf(u - float(ch.at[0])) - v * .03) * exp(-v * .34))
				return k
			ws.slope(P, SL, func(_v: float) -> Array: return [s0, s1], bare, soot, .85 if (side < 0) == ax else .30, lift)
			if main:      # gutters on the long eaves; the front one is coming away at the far end, with its pipe
				var out := (Vector3(0, 0, side) if ax else Vector3(side, 0, 0)); var ua := (.10 if side > 0 else s0 + .05); var e0: Vector3 = P.call(ua, SL, 0.0) + out * .085 + Vector3.UP * .02; var e1: Vector3 = P.call(s1 - .05, SL, 0.0) + out * .085 + Vector3.UP * .02; var tip := ws.gutter(iron, e0, e1, out, 2.2 if side > 0 else 0.0)
				if side > 0: var wall := Vector3(tip.x - .42, 0, hi + EXT + .07); var hang := [Vector3(wall.x + .1, tip.y + .30, tip.z - .06), Vector3(wall.x + .02, tip.y - .10, wall.z + .16), Vector3(wall.x, tip.y - .45, wall.z + .03), Vector3(wall.x - .10, tip.y - 1.9, wall.z + .22), Vector3(wall.x - .30, tip.y - 3.3, wall.z + .52)]; iron.pipe(hang, .042, 9, 0.0, TAU, func(q: float) -> Color: var k := .7 + .25 * sin(q * 2.3); return Color(k, k, k, .8)); iron.pipe([Vector3(wall.x + .25, float(def.get("ground_y", -.9)) + .05, wall.z + 1.0), Vector3(wall.x - 1.9, float(def.get("ground_y", -.9)) + .16, wall.z + 1.7)], .042, 9, 0.0, TAU, func(_q: float) -> Color: return Color(.75, .7, .68, .6))
			for u in [s0, s1]:
				var at := 0.0
				for h in cuts: if h.get("clean", false) and u > h.u0 - .01 and u < h.u1 + .01: _beam(g, tr, P.call(u, at, 0), P.call(u, h.v0, 0), .05, .24); at = h.v1
				if at < SL: _beam(g, tr, P.call(u, at, 0), P.call(u, SL, 0), .05, .24)
		var ra := Vector3(s0, pk + .10, c) if ax else Vector3(c, pk + .10, s0); var rz := Vector3(s1, pk + .10, c) if ax else Vector3(c, pk + .10, s1)
		var dl := (Vector3(0, -pit, -1) if ax else Vector3(-1, -pit, 0)).normalized(); var dr := (Vector3(0, -pit, 1) if ax else Vector3(1, -pit, 0)).normalized(); ws.ridge(iron, ra, rz, dl, dr, .17, func(t: float) -> float: return Outside.sag(t) * (.4 if rf.has("over") else 1.0)); ws.done("Roof")
	for rf in def.get("roofs", []):      # boarded gable ends where there is no attic room behind to close them
		for end in rf.get("gables", []):
			var q: Array = rf.rect; var ax: bool = rf.get("axis", "x") == "x"; var lo: float = (q[1] if ax else q[0]) - EXT; var hi: float = (q[3] if ax else q[2]) + EXT; var mid := (lo + hi) * .5; var u: float = (q[0] if ax else q[1]) - EXT if int(end) == 0 else (q[2] if ax else q[3]) + EXT; var N := (Vector3(1, 0, 0) if ax else Vector3(0, 0, 1)) * (-1.0 if int(end) == 0 else 1.0); var P := []
			for v in [lo, hi, mid]: P.append(Vector3(u, roof_y(rf, Vector2(u, v)) - .03, v) if ax else Vector3(v, roof_y(rf, Vector2(v, u)) - .03, u))
			var base: float = float(rf.eave) - 0.45; var A: Vector3 = P[0]; var C: Vector3 = P[1]; var A0 := Vector3(A.x, base, A.z); var C0 := Vector3(C.x, base, C.z); var gs := Mats.get_mat(def.get("siding", "siding"))
			g.tri(gs, [A, C, P[2]], N, [Vector2.ZERO, Vector2.RIGHT, Vector2.UP]); g.quad(gs, [A0, C0, C, A], N, [Vector2.ZERO, Vector2.RIGHT, Vector2.ONE, Vector2.UP]); g.tri(un, [A, C, P[2]], -N, [Vector2.ZERO, Vector2.RIGHT, Vector2.UP], [], [], false)
	for t in def.get("towers", []):
		var p := inset(poly_of(t), -EXT - 0.35); var y: float = t.eave; var pk: float = t.peak; var cc := Vector2.ZERO; for v in p: cc += v / p.size()
		for i in p.size():
			var a := p[i]; var b := p[(i + 1) % p.size()]; var A := Vector3(a.x, y, a.y); var B := Vector3(b.x, y, b.y); var C := Vector3(cc.x, pk, cc.y); var N := (B - A).cross(C - A).normalized(); if N.dot(Vector3(a.x + b.x - 2 * cc.x, 0, a.y + b.y - 2 * cc.y)) < 0: N = -N
			var mid := (A + B) * .5; var dn := (mid - C); var run := dn.length(); dn /= run; var al := (B - A).normalized(); var half := A.distance_to(B) * .5; ws.slope(func(u: float, v: float, d: float) -> Vector3: return C + dn * v + al * u + N * (d - .05), run, func(v: float) -> Array: return [-half * minf(v / run, 1.02), half * minf(v / run, 1.02)], func(_u: float, _v: float) -> bool: return false, func(_u: float, _v: float) -> float: return 0.0, clampf(.45 - N.z * .4, .1, .9))
			ws.ridge(iron, C + N * .02, A + (A - C).normalized() * .05 + Vector3.UP * .03, (al - dn * .15).normalized(), ((p[(i - 1 + p.size()) % p.size()] - a).normalized().x * Vector3.RIGHT + (p[(i - 1 + p.size()) % p.size()] - a).normalized().y * Vector3.BACK - dn * .15).normalized(), .085, func(_t: float) -> float: return .03)
			var L := A.distance_to(B); g.tri(sh, [A, B, C], N, [Vector2(0, 0), Vector2(L, 0), Vector2(L * .5, -A.distance_to(C))]); g.tri(un, [A, B, C], -N, [Vector2(0, 0), Vector2(L, 0), Vector2(L * .5, -A.distance_to(C))], [], [], false); _beam(g, tr, A, B, .06, .22)
		ws.done("Tower"); _beam(g, Mats.get_mat("iron"), Vector3(cc.x, pk - .1, cc.y), Vector3(cc.x, pk + 1.1, cc.y), .035, .035)
	for ch in def.get("chimneys", []):
		var y1: float = ch.top; var y0: float = ch.get("from", 0.0); var body := Geo.new(); body.box(un, Transform3D(Basis(), Vector3(ch.at[0], (y0 + y1) * 0.5, ch.at[1])), Vector3(ch.size[0], y1 - y0, ch.size[1]), true); g.col.append_array(body.col)      # felt and shot against as one block, seen as bricks
		var up := func(p: Vector2) -> float:
			var t := -99.0
			for rf in def.get("roofs", []): if _in_rect(rf.rect, p, .5): t = maxf(t, roof_y(rf, p))
			return t
		var foot: float = up.call(Vector2(ch.at[0], ch.at[1] + ch.size[1] * .5)) - .25; g.box(Mats.get_mat("brick"), Transform3D(Basis(), Vector3(ch.at[0], (y0 + foot) * 0.5, ch.at[1])), Vector3(ch.size[0], foot - y0, ch.size[1])); ws.chimney(ch, foot, up, stacks.find(ch))
	ws.stains(); iron.commit(skin, "Irons"); occ.append_array(g.col); g.commit(root, "Roof")
static func _beam(g: Geo, m: Material, a: Vector3, b: Vector3, w: float, h: float, solid := false) -> void:
	var d := b - a; var L := d.length(); if L < 0.01: return
	var z := d / L; var up := Vector3.UP if absf(z.y) < 0.95 else Vector3.RIGHT; var x := up.cross(z).normalized(); g.box(m, Transform3D(Basis(x, z.cross(x), z), (a + b) * 0.5), Vector3(w, h, L), solid)
# ---------------------------------------------------------------- stairs / floors
const DIR := {"n": Vector3(0, 0, -1), "s": Vector3(0, 0, 1), "e": Vector3(1, 0, 0), "w": Vector3(-1, 0, 0)}
## {level, at:[x,z] (centre of the bottom nosing), dir, w, run, rise, y (offset), missing:[a,b], rails:"l|r|lr", style}
func _stairs(s: Dictionary) -> void:
	var y0: float = float(levels[s.level].y) + float(s.get("y", 0.0)); var rise: float = s.rise; var run: float = s.run; var n := int(round(rise / 0.19)); var rh := rise / n; var tr := run / n; var d: Vector3 = DIR[s.dir]; var x := Vector3.UP.cross(d) * -1.0; var B := Basis(x, Vector3.UP, -d); var o := Vector3(s.at[0], y0, s.at[1]); var w: float = s.w; var g := Geo.new(); var grand: bool = s.get("style", "") == "grand"
	var tm := Mats.get_mat("stair_tread" if s.get("style", "") != "cellar" else "wood_old"); var wm := Mats.get_mat("wood_white" if s.get("style", "") != "cellar" else "wood_old"); var dk := Mats.get_mat("trim_dark"); var miss: Array = s.get("missing", [999, 999]); var node := Node3D.new(); node.name = "Stairs"; root.add_child(node); var bal := []; var rails: String = s.get("rails", "")
	for i in n:
		if i >= miss[0] and i < miss[1]: continue
		var c := o + d * (tr * (i + 0.5)) + Vector3.UP * (rh * (i + 1)); g.box(tm, Transform3D(B, c + Vector3.DOWN * 0.016 - d * 0.014), Vector3(w, 0.032, tr + 0.03), true)
		if s.get("style", "") != "cellar": g.box(wm, Transform3D(B, o + d * (tr * i + 0.008) + Vector3.UP * (rh * (i + 0.5) - 0.016)), Vector3(w - 0.02, rh, 0.016), true)
		for r in rails:
			var sx := -1.0 if r == "l" else 1.0
			for q in ([0.25, 0.75] if s.get("style", "") != "cellar" else []): if rng.randf() > float(s.get("lost", 0.08)): bal.append(Transform3D(Basis(), o + d * (tr * (i + q)) + Vector3.UP * (rh * (i + 1)) + x * sx * (w * 0.5 - 0.05)))
	var segs := [[0.0, float(n)]] if miss[0] > n else [[0.0, float(miss[0])], [float(miss[1]), float(n)]]
	for sg in segs:
		var a = o + d * (tr * sg[0]) + Vector3.UP * (rh * sg[0]); var b = o + d * (tr * sg[1]) + Vector3.UP * (rh * sg[1])
		for sx in [-1.0, 1.0]: _beam(g, wm if s.get("style", "") != "cellar" else tm, a + x * sx * (w * 0.5 + 0.012) + Vector3.DOWN * 0.06, b + x * sx * (w * 0.5 + 0.012) + Vector3.DOWN * 0.06, 0.035, 0.30, true)
		if s.get("style", "") != "cellar": _beam(g, Mats.get_mat("wood_old"), a + Vector3.DOWN * 0.17, b + Vector3.DOWN * 0.17, w, 0.02, true)
		# invisible ramp for smooth movement (movement-only layer; IK feet use the real treads)
		var L = a.distance_to(b); var z = (b - a).normalized(); var up = z.cross(x).normalized(); if up.y < 0: up = -up
		var body := StaticBody3D.new(); body.collision_layer = 1 << 4; body.collision_mask = 0; var cs := CollisionShape3D.new(); var hull := ConvexPolygonShape3D.new(); var pts := PackedVector3Array()
		# the ramp rides just above the nosings, then flattens so it meets both floors without a lip
		var lift := rh * 0.55; var back := lift * tr / rh; var foot = a - d * back; var brow = b - d * back
		for sx in [-0.5, 0.5]: for q in [foot, brow, b, foot + Vector3.DOWN * 0.12, b + Vector3.DOWN * 0.12]: pts.append(q + x * w * sx)
		hull.points = pts; cs.shape = hull; body.add_child(cs); node.add_child(body)
		for r in rails:
			var sx := -1.0 if r == "l" else 1.0; var off := x * sx * (w * 0.5 - 0.05) + Vector3.UP * 0.90; _beam(g, dk, a + off, b + off, 0.062, 0.05, true); _beam(g, dk, a + off + Vector3.UP * .03, b + off + Vector3.UP * .03, 0.045, 0.02)
			var wall := StaticBody3D.new(); wall.collision_layer = 1 << 4; var wc := CollisionShape3D.new(); var wb := BoxShape3D.new(); wb.size = Vector3(0.05, 1.5, L); wc.shape = wb; wall.add_child(wc); wall.transform = Transform3D(Basis(up.cross(z), up, z), (a + b) * 0.5 + x * sx * (w * 0.5 - 0.03) + Vector3.UP * 0.5); node.add_child(wall)
	g.commit(node, "flight", true, 1 << 3 | 1 << 2); _multi(node, "baluster", bal)
	for r in rails:
		var sx := -1.0 if r == "l" else 1.0
		for e in [0.0, 1.0]:
			if s.get("style", "") == "cellar": continue
			var nw := Kit.inst("newel"); nw.position = o + d * (run * e + (-0.06 if e == 0.0 else 0.06)) + Vector3.UP * (rise * e) + x * sx * (w * 0.5 - 0.05); node.add_child(nw); nw.gi_mode = 1
## straight guard rail along a landing: {level, a:[x,z], b:[x,z]}
func rail(r: Dictionary) -> void:
	var y: float = float(levels[r.level].y); var a := Vector3(r.a[0], y, r.a[1]); var b := Vector3(r.b[0], y, r.b[1]); var g := Geo.new(); var n := Node3D.new(); n.name = "Rail"; root.add_child(n); var L := a.distance_to(b); var bal := []; var gap: Array = r.get("gap", [9.0, 9.0])
	for i in int(L / 0.13): var t := (i + 0.5) * 0.13 / L; if rng.randf() > float(r.get("lost", 0.1)) and not (t > gap[0] and t < gap[1]): bal.append(Transform3D(Basis(), a.lerp(b, t)))
	for s in ([[0.0, 1.0]] if gap[0] > 1.0 else [[0.0, gap[0]], [gap[1], 1.0]]):
		_beam(g, Mats.get_mat("trim_dark"), a.lerp(b, s[0]) + Vector3.UP * .9, a.lerp(b, s[1]) + Vector3.UP * .9, .062, .05); _beam(g, Mats.get_mat("trim_dark"), a.lerp(b, s[0]) + Vector3.UP * .012, a.lerp(b, s[1]) + Vector3.UP * .012, .09, .024)
		var body := StaticBody3D.new(); var cs := CollisionShape3D.new(); var bx := BoxShape3D.new(); var l2: float = L * (s[1] - s[0]); if l2 < .05: continue
		bx.size = Vector3(.06, .95, l2); cs.shape = bx; body.add_child(cs); var z := (b - a).normalized(); body.transform = Transform3D(Basis(Vector3.UP.cross(z), Vector3.UP, z), a.lerp(b, (s[0] + s[1]) * .5) + Vector3.UP * .47); n.add_child(body)
	g.commit(n, "rail", false); _multi(n, "baluster", bal)
	for e in ([a, b] if r.get("posts", true) else []): var nw := Kit.inst("newel"); nw.position = e; n.add_child(nw)
func _multi(parent: Node3D, piece: String, xf: Array, vis := 0.0) -> MultiMeshInstance3D:
	if xf.is_empty(): return null
	var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.mesh = Kit.mesh(piece); mm.instance_count = xf.size()
	for i in xf.size(): mm.set_instance_transform(i, xf[i])
	var mi := MultiMeshInstance3D.new(); mi.multimesh = mm; mi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED; mi.name = piece
	if vis > 0.0: mi.visibility_range_end = vis; mi.visibility_range_end_margin = 2.0; mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(mi); return mi
func room_at(level: String, p: Vector2) -> String:
	for id in rooms: if rooms[id].def.level == level and Geometry2D.is_point_in_polygon(p, rooms[id].poly): return id
	return ""
func _weak(w: Dictionary) -> void:
	var rid := room_at(w.level, Vector2((w.rect[0] + w.rect[2]) * .5, (w.rect[1] + w.rect[3]) * .5)); if rid == "": push_error("weak floor outside rooms " + str(w)); return
	var W: GDScript = load("res://core/weak_floor.gd"); var n: Node3D = W.new(); n.name = "Weak_" + str(w.get("id", "w%d" % actors.get_child_count())); actors.add_child(n); n.setup(self, w, rooms[rid])
func _hole_dressing(h: Dictionary) -> void:
	var q: Array = h.rect; var y: float = levels[h.level].y; var g := Geo.new(); var lm := Mats.get_mat("wood_old"); var kind: String = h.get("kind", "stair"); var n := Node3D.new(); n.name = "Hole"; root.add_child(n)
	for e in [[Vector2(q[0], q[1]), Vector2(q[2], q[1])], [Vector2(q[2], q[1]), Vector2(q[2], q[3])], [Vector2(q[2], q[3]), Vector2(q[0], q[3])], [Vector2(q[0], q[3]), Vector2(q[0], q[1])]]:
		var a := Vector3(e[0].x, y - SLAB * .5 - .002, e[0].y); var b := Vector3(e[1].x, y - SLAB * .5 - .002, e[1].y); _beam(g, lm if kind != "stair" else Mats.get_mat("trim_white"), a, b, .03, SLAB, true)
	if kind == "collapse": collapse_dressing(g, n, q, y)
	g.commit(n, "edge")
## joists left spanning a collapsed bay + snapped boards round the rim. Joists are walkable.
## fresh = it has just gone from under someone: every joist has snapped off short and nothing is left to stand on.
func collapse_dressing(g: Geo, n: Node3D, q: Array, y: float, fresh := false) -> void:
	var ax: bool = (q[2] - q[0]) < (q[3] - q[1]); var c: float = (q[1] if ax else q[0]) + .2; var hi: float = q[3] if ax else q[2]; var bm := Mats.get_mat("wood_beam")
	while c < hi: 
		var a := Vector3(q[0], y - .14, c) if ax else Vector3(c, y - .14, q[1]); var b := Vector3(q[2], y - .14, c) if ax else Vector3(c, y - .14, q[3])
		if fresh: _beam(g, bm, a, a.lerp(b, rng.randf_range(.06, .24)) + Vector3.DOWN * .05, .07, .2); _beam(g, bm, b, b.lerp(a, rng.randf_range(.06, .24)) + Vector3.DOWN * .08, .07, .2)
		elif rng.randf() < .6: _beam(g, bm, a, b, .07, .2, true)
		else: _beam(g, bm, a, a.lerp(b, rng.randf_range(.15, .4)) + Vector3.DOWN * .05, .07, .2); _beam(g, bm, b, b.lerp(a, rng.randf_range(.1, .4)) + Vector3.DOWN * .08, .07, .2)
		c += .42
	for i in int(((q[2] - q[0]) + (q[3] - q[1])) * 5):
		var side := rng.randi() % 4; var t := rng.randf(); var p := Vector3(lerpf(q[0], q[2], t), y, q[1] if side == 0 else q[3]) if side < 2 else Vector3(q[0] if side == 2 else q[2], y, lerpf(q[1], q[3], t)); var inw := (Vector3((q[0] + q[2]) * .5, y, (q[1] + q[3]) * .5) - p); inw = (Vector3(0, 0, signf(inw.z)) if side < 2 else Vector3(signf(inw.x), 0, 0))
		var pl := Kit.inst("plank_broken_%d" % (rng.randi() % 2)); var zz := inw; pl.transform = Transform3D(Basis(zz, Vector3.UP, zz.cross(Vector3.UP)).rotated(zz.cross(Vector3.UP), rng.randf_range(-.5, .1)), p + inw * rng.randf_range(-.1, .15) + Vector3.DOWN * rng.randf_range(.0, .05)); n.add_child(pl)

## chimney breast with a fireplace in it: {room, at:[x,z] on the wall line, face:"n|s|e|w" the way it looks, w, depth, wall_tex from the room}
func _breast(b: Dictionary) -> void:
	var r: Dictionary = rooms[b.room]; var f: Vector3 = DIR[b.face]; var x := Vector3.UP.cross(f); var B := Basis(x, Vector3.UP, f); var D := float(b.get("depth", 0.34)); var W := float(b.get("w", 1.9)); var o := Vector3(b.at[0], r.y, b.at[1]) + f * T; var g := Geo.new(); var m := wall_mat(r); var ow := 1.24; var oh := 0.93
	var parts := [[Vector3(-(W + ow) * .25, oh * .5, D * .5), Vector3((W - ow) * .5, oh, D)], [Vector3((W + ow) * .25, oh * .5, D * .5), Vector3((W - ow) * .5, oh, D)], [Vector3(0, (oh + r.h) * .5, D * .5), Vector3(W, r.h - oh, D)]]
	for q in parts: _uvbox(g, m, o, B, q[0], q[1], r.h)
	g.box(Mats.get_mat("brick_soot"), Transform3D(B, o + B * Vector3(0, oh * .5, .1)), Vector3(ow, oh, .02), true); var tm := Mats.get_mat(r.st.get("trim", "trim_white")); var cr: float = r.st.get("crown", 0.1); g.box(tm, Transform3D(B, o + B * Vector3(0, r.h - cr * .5, D * .5 + cr * .25)), Vector3(W + cr, cr, D + cr * .5))
	for sg in [-1.0, 1.0]: g.box(tm, Transform3D(B, o + B * Vector3(sg * (W * .5 - .06), .12, D * .5 + .012)), Vector3(.13, .24, D + .024))
	var n := Node3D.new(); n.name = "Breast"; root.add_child(n); g.commit(n, "breast"); var fp := Kit.inst("fireplace"); n.add_child(fp); fp.transform = Transform3D(B, o + f * D); fp.gi_mode = 1; _box_body(n, Transform3D(B, o + f * (D + .13) + Vector3.UP * .6), Vector3(1.7, 1.2, .26))
## walls, floors and roof hide what's behind them from the renderer
var occ := PackedVector3Array()
func _occluder() -> void:
	if occ.is_empty(): return
	var idx := PackedInt32Array(); idx.resize(occ.size()); for i in occ.size(): idx[i] = i
	var o := ArrayOccluder3D.new(); o.set_arrays(occ, idx); var n := OccluderInstance3D.new(); n.occluder = o; root.add_child(n); print("occluder tris ", occ.size() / 3)
func _uvbox(g: Geo, m: Material, o: Vector3, B: Basis, c: Vector3, s: Vector3, H: float) -> void:
	var h := s * .5
	for q in [[Vector3(0, 0, 1), Vector3(-h.x, 0, h.z), Vector3(h.x, 0, h.z)], [Vector3(1, 0, 0), Vector3(h.x, 0, h.z), Vector3(h.x, 0, -h.z)], [Vector3(-1, 0, 0), Vector3(-h.x, 0, -h.z), Vector3(-h.x, 0, h.z)]]:
		var a: Vector3 = c + q[1]; var b: Vector3 = c + q[2]; var u0 := a.x + a.z; var L := a.distance_to(b); var y0 := c.y - h.y; var y1 := c.y + h.y
		g.quad(m, [o + B * Vector3(a.x, y0, a.z), o + B * Vector3(b.x, y0, b.z), o + B * Vector3(b.x, y1, b.z), o + B * Vector3(a.x, y1, a.z)], B * q[0], [Vector2(u0, -y0), Vector2(u0 + L, -y0), Vector2(u0 + L, -y1), Vector2(u0, -y1)], [Vector2(0, y0 / H), Vector2(0, y0 / H), Vector2(0, y1 / H), Vector2(0, y1 / H)])
func _box_body(n: Node3D, x: Transform3D, s: Vector3, layer := 1) -> StaticBody3D:
	var b := StaticBody3D.new(); b.collision_layer = layer; b.collision_mask = 0; var c := CollisionShape3D.new(); var bx := BoxShape3D.new(); bx.size = s; c.shape = bx; b.add_child(c); n.add_child(b); b.transform = x; return b
func _trim(to: Node3D, piece: String, x: Transform3D) -> void: var m := MeshInstance3D.new(); m.mesh = Kit.mesh(piece); m.name = piece; m.transform = x; m.gi_mode = GeometryInstance3D.GI_MODE_STATIC; to.add_child(m)