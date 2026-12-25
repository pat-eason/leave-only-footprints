## Every object in the stage, checked against every other object, the walls, doors, windows, chimney breasts and stairs.
const LOOSE := ["rug", "garage_rug", "basin_water", "quilt", "mattress", "register_grate", "sheet_drop"]
static func _name(i: Dictionary) -> String: return "%s%s @%s" % [i.get("m", i.get("model", i.get("t", "?"))), "#" + String(i.id) if i.has("id") else "", str(i.get("at", []))]
static func _box(n: Node3D) -> Dictionary:
	var a := Kit.aabb(n); var x := n.global_transform; var hx := x.basis.x * a.size.x * .5; var hy := x.basis.y * a.size.y * .5; var hz := x.basis.z * a.size.z * .5
	return {"c": x * a.get_center(), "h": [hx, hy, hz], "y0": 0.0, "y1": 0.0}
static func _reach(o: Dictionary, ax: Vector3) -> float: return absf(o.h[0].dot(ax)) + absf(o.h[1].dot(ax)) + absf(o.h[2].dot(ax))
## how deep two oriented boxes are into each other along the shallowest direction; <= 0 means apart
static func _depth(a: Dictionary, b: Dictionary) -> float:
	var best := INF; var axes := []; for q in [a, b]: for h: Vector3 in q.h: if h.length() > .001: axes.append(h.normalized())
	for i in 3: for j in 3: var c: Vector3 = a.h[i].cross(b.h[j]); if c.length() > .0001: axes.append(c.normalized())
	for ax: Vector3 in axes: best = minf(best, _reach(a, ax) + _reach(b, ax) - absf((b.c - a.c).dot(ax)))
	return best
static func _slab(c: Vector3, x: Vector3, z: Vector3, s: Vector3) -> Dictionary: return {"c": c, "h": [x * s.x * .5, Vector3.UP * s.y * .5, z * s.z * .5]}
static func run(t) -> void:
	await t.start("ashby"); var b: StageBuilder = t.ses.world.builder; var L := []; var bad := []
	for n in b.props_root.get_children():
		if not n.has_meta("def"): continue
		var i: Dictionary = n.get_meta("def"); var k: String = i.get("t", "model"); if k in ["poi", "look", "seat", "light", "station", "art", "lamp", "sluice"] or i.get("ov", false): continue
		var o := _box(n); o["i"] = i; o["top"] = o.c.y + _reach(o, Vector3.UP); o["bot"] = o.c.y - _reach(o, Vector3.UP); o["small"] = Vector3(o.h[0].length(), o.h[1].length(), o.h[2].length()).length() < .16; o["loose"] = i.get("m", "") in LOOSE; L.append(o)
	for a in L.size():
		for c in range(a + 1, L.size()):
			var A: Dictionary = L[a]; var B: Dictionary = L[c]; if A.loose or B.loose or A.i.get("nc", false) or B.i.get("nc", false) or absf(A.c.y - B.c.y) > 3.0: continue
			if A.bot > B.top - .06 or B.bot > A.top - .06: continue      # standing on it
			var pr := String(A.i.get("m", "")) + "|" + String(B.i.get("m", "")); if ("hair" in pr or "tool" in pr) and "able" in pr: continue      # tucked under a table
			var d := _depth(A, B); if d > .035: bad.append("into each other %.2f m  %s: %s  +  %s" % [d, A.i.get("room", "yard"), _name(A.i), _name(B.i)])
	for A in L:
		if not A.i.has("room") or A.loose: continue
		var r: Dictionary = b.rooms[A.i.room]; var out := 0.0
		for sx in [-1, 1]: for sz in [-1, 1]:
			var q: Vector3 = A.c + A.h[0] * sx + A.h[2] * sz; var p := Vector2(q.x, q.z); if Geometry2D.is_point_in_polygon(p, r["in"]): continue
			var m := INF; var py: PackedVector2Array = r["in"]; for e in py.size(): m = minf(m, p.distance_to(Geometry2D.get_closest_point_to_segment(p, py[e], py[(e + 1) % py.size()])))
			out = maxf(out, m)
		if out > .05: bad.append("through the wall %.2f m  %s: %s" % [out, A.i.room, _name(A.i)])
		if A.small or A.i.get("nc", false): continue
		for o in b.openings:
			if o.level != r.def.level or not A.i.room in o.get("_sides", [A.i.room]): continue
			var x: Transform3D = o._x; var door: bool = o.has("door") or o.get("type", "") in ["arch", "panel", "hatch"]; var sill := float(o.get("sill", 0.0)); var y0: float = x.origin.y + (sill if not door or o.get("type", "") == "hatch" else 0.0)
			var B := _slab(Vector3(x.origin.x, y0 + float(o.h) * .5, x.origin.z), x.basis.x.normalized(), x.basis.z.normalized(), Vector3(float(o.w) - .06, float(o.h), 1.1 if door else .5)); if A.top < y0 + (.25 if door else .22): continue
			var d := _depth(A, B); if d > .06: bad.append("%s %.2f m  %s: %s  at %s" % ["blocks doorway" if door else "covers window", d, A.i.room, _name(A.i), o.get("id", str(o.at))])
		for q in b.def.get("breasts", []):
			if q.room != A.i.room: continue
			var f: Vector3 = b.DIR[q.face]; var B := _slab(Vector3(q.at[0], r.y + 1.1, q.at[1]) + f * .31, Vector3.UP.cross(f), f, Vector3(1.9, 2.2, .62)); if A.bot > r.y + 1.1: continue
			var d := _depth(A, B); if d > .05: bad.append("into the chimney %.2f m  %s: %s" % [d, A.i.room, _name(A.i)])
	bad.sort(); for q in bad: print("  ! ", q)
	t.check(bad.is_empty(), "nothing overlaps: %d problems among %d objects" % [bad.size(), L.size()])
