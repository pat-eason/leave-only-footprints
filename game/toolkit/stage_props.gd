class_name StageProps
extends RefCounted
## Places everything in a *.props.json: furniture, story objects, points of interest, scatter and grounds.
var b: StageBuilder
var w: Node                    # StageWorld
var story := {}
var pois := []                 # {id, name, hint, p, r}
var dens := 1.0
const NO_COLLIDE := ["paper", "photo", "envelope", "newspaper", "journal", "leaf"]
const DUSTY := ["Sofa", "sofa", "Chair", "chair", "cabinet", "Cabinet", "Commode", "table", "piano", "Bed", "bed", "drawer", "shelf", "clock", "Console", "Night", "night", "suitcase", "chest", "tub", "sink", "stove", "Ottoman", "mattress", "quilt"]
func build(world: Node, builder: StageBuilder, d: Dictionary, st: Dictionary) -> void:
	w = world; b = builder; story = st; dens = float(Settings.tier().scatter)
	for o in b.openings:
		if o.has("bolt_room"): o["bolt_side"] = _side(o, o.bolt_room)
		if o.has("out_room"): o["out"] = _side(o, o.out_room)
		if o.has("door") and o.has("id"): var q := Door.new(); b.actors.add_child(q); q.build(w, o)
		elif o.get("type", "") == "panel": var q := LiftPanel.new(); b.actors.add_child(q); q.build(w, o)
	for i in d.get("props", []): one(i)
	for k in d.get("ladders", []): var q := LadderSpot.new(); b.actors.add_child(q); q.build(w, k); w.ladders.append(q)
	_scatter(); _dress(); if d.has("grounds"): _grounds(d.grounds)
func _side(o: Dictionary, room: String) -> float:
	var c := Vector2.ZERO; var py: Array = Array(b.rooms[room].poly); for v in py: c += v / py.size()
	var x: Transform3D = o._x; return signf((x.affine_inverse() * Vector3(c.x, x.origin.y, c.y)).z)
func level_y(i: Dictionary) -> float:
	if i.has("room"): return b.rooms[i.room].y
	if i.has("level"): return float(b.levels[i.level].y)
	return float(b.def.get("ground_y", 0.0))
## wall/u: stand something against a wall and face it into the room. n = smallest z, s = largest z, w = smallest x, e = largest x.
func _wall(i: Dictionary) -> void:
	if not i.has("wall") or i.has("_snapped"): return
	i["_snapped"] = true; var bb := Rect2(b.rooms[i.room]["in"][0], Vector2.ZERO); for v in b.rooms[i.room]["in"]: bb = bb.expand(v)
	var d := float(i.get("gap", 0.012))
	if i.has("m"):
		var n := Kit.inst(i.m); var a := Kit.aabb(n); var s = i.get("s", 1.0); d += -a.position.z * n.scale.z * (float(s[2]) if s is Array else float(s)); n.free()
	match String(i.wall):
		"n": i["at"] = [i.u, bb.position.y + d]; i["rot"] = i.get("rot", 0)
		"s": i["at"] = [i.u, bb.end.y - d]; i["rot"] = i.get("rot", 0) + 180
		"w": i["at"] = [bb.position.x + d, i.u]; i["rot"] = i.get("rot", 0) + 90
		"e": i["at"] = [bb.end.x - d, i.u]; i["rot"] = i.get("rot", 0) - 90
func xf(i: Dictionary) -> Transform3D:
	_wall(i); return Transform3D(Basis.from_euler(Vector3(deg_to_rad(float(i.get("rx", 0))), deg_to_rad(float(i.get("rot", 0))), deg_to_rad(float(i.get("rz", 0))))), Vector3(i.at[0], level_y(i) + float(i.get("y", 0.0)), i.at[1]))
func one(i: Dictionary) -> Node3D:
	var x := xf(i); var n: Node3D; var t: String = i.get("t", "model")
	match t:
		"model": n = Kit.inst(i.m); _place(n, x, i); _finish(n, i)
		"note", "examine":
			n = Examine.new(); _place(n, x, i); var e: Dictionary = i.duplicate(); e.merge(story.notes.get(i.id, {}), false); e["model"] = e.get("model", "paper"); n.build(w, e)
		"pickup": n = Pickup.new(); _place(n, x, i); n.build(w, i)
		"seat": n = Misc.Seat.new(); _place(n, x, i); n.build(w, i)
		"piano":
			n = Kit.inst("upright_piano"); _place(n, x, i); _finish(n, i); var q := Misc.Piano.new(); n.add_child(q); q.build(w, i)
		"lamp": n = Misc.Lamp.new(); _place(n, x, i); n.build(w, i)
		"station": n = Misc.Station.new(); _place(n, x, i); n.build(w, i)
		"safe": n = Misc.Safe.new(); _place(n, x, i); n.build(w, i); b._box_body(n, Transform3D(Basis(), Vector3(0, .42, 0)), Vector3(.6, .84, .55))
		"sluice": n = Sluice.new(); _place(n, x, i); n.build(w, i); w.sluice = n
		"wood_ladder": n = WoodLadder.new(); b.actors.add_child(n); i["p"] = [x.origin.x, x.origin.y, x.origin.z]; i["yaw"] = i.get("rot", 0); n.build(w, i)
		"dumbwaiter": n = Dumbwaiter.new(); b.actors.add_child(n); n.build(w, _dw(i))
		"art": n = art(i, x)
		"light":
			n = OmniLight3D.new(); n.omni_range = float(i.get("range", 5)); n.light_energy = float(i.get("e", 1)); var c: Array = i.get("col", [1, .9, .75]); n.light_color = Color(c[0], c[1], c[2]); n.shadow_enabled = i.get("shadow", true); n.light_size = float(i.get("size", 0.0)); n.light_specular = float(i.get("spec", 1.0)); _place(n, x, i)
		"box":
			var g := Geo.new(); var s: Array = i.size; g.box(Mats.get_mat(i.mat), x, Vector3(s[0], s[1], s[2]), i.get("solid", true)); n = g.commit(b.props_root, "box")
		"poi": n = Node3D.new(); _place(n, x, i)
		"look": n = Misc.Look.new(); _place(n, x, i); n.build(w, i)
	if n == null: push_error("unknown prop type " + str(i)); return null
	n.set_meta("def", i)
	if i.has("fill"): _fill(n, i)
	if i.has("poi"):
		var ps: Dictionary = story.pois.get(i.poi, {"name": i.poi, "hint": ""}); var px: Array = i.get("px", [0, 0.5, 0]); pois.append({"id": i.poi, "name": ps.name, "hint": ps.get("hint", ""), "p": x * Vector3(px[0], px[1], px[2]), "r": float(ps.get("r", 6.0))})
	return n
func _dw(i: Dictionary) -> Dictionary:
	var hs := []
	for h in i.hatch_ids:
		for o in b.openings:
			if o.get("id", "") != h: continue
			var hx: Transform3D = o._x; if (hx.affine_inverse() * Vector3(i.at[0], hx.origin.y, i.at[1])).z > 0.0: hx = Transform3D(hx.basis * Basis(Vector3.UP, PI), hx.origin)
			hs.append(hx)      # +z now points out of the shaft, into the room
	var d := i.duplicate(); d["hatches"] = hs; return d
func _place(n: Node3D, x: Transform3D, i: Dictionary) -> void:
	b.props_root.add_child(n); var s = i.get("s", 1.0); if n is MeshInstance3D or i.get("t", "model") == "model": n.transform = Transform3D(x.basis * Basis.from_scale(n.scale * (Vector3.ONE * s if not s is Array else Vector3(s[0], s[1], s[2]))), x.origin)
	else: n.transform = x
const INDOOR := 1 << 9     # render layer for small indoor things: torches shadow them, the sun does not bother
func _finish(n: Node3D, i: Dictionary) -> void:
	if String(i.get("m", "")).begins_with("painted_") and not i.has("tint"): i["tint"] = [0.70, 0.66, 0.56]
	var bb := Kit.aabb(n); var big := bb.size.length() * n.scale.x; var dusty := false; for k in DUSTY: dusty = dusty or String(i.m if i.has("m") else "piano").contains(k)
	for m: MeshInstance3D in ([n] if n is MeshInstance3D else n.find_children("*", "MeshInstance3D", true, false)):
		m.gi_mode = GeometryInstance3D.GI_MODE_STATIC if big > 1.6 else GeometryInstance3D.GI_MODE_DISABLED; m.visibility_range_end = clampf(big * 26.0, 14.0, 90.0) if not i.get("far", false) else 0.0; if big < 0.5: m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF if big < 0.2 else GeometryInstance3D.SHADOW_CASTING_SETTING_ON
		if i.has("room") and big < 1.5: m.layers = INDOOR
		if dusty and dens > 0.5 and float(i.get("dust", 0.6)) > 0.0: m.material_overlay = Mats.dust(float(i.get("dust", 0.6)))
		if i.has("mat"): m.material_override = Mats.get_mat(i.mat)
		if i.has("tint"): for k in m.mesh.get_surface_count(): var mt := m.get_active_material(k); if mt is BaseMaterial3D: var mm: BaseMaterial3D = mt.duplicate(); mm.albedo_color *= Color(i.tint[0], i.tint[1], i.tint[2]); m.set_surface_override_material(k, mm)
	if i.get("nc", false) or (big < 0.45 and not i.has("solid")) or i.get("m", "") in NO_COLLIDE: return
	if not i.has("solid") and float(i.get("y", 0.0)) < 0.05 and (n.transform * bb).size.y < 0.2: return     # low enough to step over
	var bd := StaticBody3D.new(); bd.collision_layer = 1; bd.collision_mask = 0; var cs := CollisionShape3D.new(); var bx := BoxShape3D.new(); bx.size = (bb.size * 0.96).max(Vector3.ONE * 0.03); cs.shape = bx; cs.position = bb.get_center(); bd.add_child(cs); n.add_child(bd)
## picture on a wall (or drawn straight on it): {at, y, rot, aw, ah, art | text+style, frame, clear}
func art(i: Dictionary, x: Transform3D) -> Node3D:
	var n := Node3D.new(); b.props_root.add_child(n); n.transform = x; var aw := float(i.get("aw", 0.4)); var ah := float(i.get("ah", 0.5)); var q := MeshInstance3D.new(); var pm := QuadMesh.new(); pm.size = Vector2(aw, ah); q.mesh = pm; q.position.z = float(i.get("off", 0.012)); q.gi_mode = GeometryInstance3D.GI_MODE_DISABLED; var m := Paper.mat(); q.material_override = m; n.add_child(q); q.visibility_range_end = 26.0; q.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	if i.has("art"): m.albedo_texture = load("res://assets/generated/%s.png" % i.art); m.albedo_color = Color(0.72, 0.66, 0.54)
	else:
		var e: Dictionary = i.duplicate(); e.merge(story.notes.get(i.get("text_id", ""), {}), false); e["pw"] = aw; e["ph"] = ah; if i.get("clear", false): m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA; m.albedo_color = Color(1, 1, 1, 0.0)
		Paper.texture(e, func(t: Texture2D) -> void: m.albedo_texture = t; m.albedo_color = Color(0.9, 0.9, 0.9, float(i.get("alpha", 0.85))))
	if i.has("id"): w.named[i.id] = q
	if i.get("frame", "") != "":
		var g := Geo.new(); var fm := Mats.get_mat(i.frame); var t := float(i.get("ft", 0.045)); for sg in [-1.0, 1.0]: g.box(fm, Transform3D(Basis(), Vector3(sg * (aw + t) * .5, 0, .014)), Vector3(t, ah + t * 2, .03)); g.box(fm, Transform3D(Basis(), Vector3(0, sg * (ah + t) * .5, .014)), Vector3(aw, t, .03))
		g.box(fm, Transform3D(Basis(), Vector3(0, 0, .004)), Vector3(aw, ah, .006)); g.commit(n, "frame", false)
	return n
# ---------------------------------------------------------------- scatter
func _free(level: String, p: Vector2) -> bool:
	for h in b._holes_for(level): if p.x > h[0] - .12 and p.x < h[2] + .12 and p.y > h[1] - .12 and p.y < h[3] + .12: return false
	return true
func _scatter() -> void:
	var rng := RandomNumberGenerator.new(); rng.seed = 77
	for id in b.rooms:
		var r: Dictionary = b.rooms[id]; if r.def.get("minor", false) or r.def.get("clean", false): continue
		var fl: Dictionary = r.st.floor; var rub := float(fl.get("rubble", .3)); var bb := Rect2(r["in"][0], Vector2.ZERO); for v in r["in"]: bb = bb.expand(v)
		var area := bb.get_area(); var wall: Dictionary = r.st.wall; var lath := float(wall.get("ceil_lath", 0.0)); var bins := {}
		var put := func(piece: String, count: int, edge: float, s0: float, s1: float, flat := true, y := 0.004) -> void:
			var a := []; for i in count:
				var p := Vector2(rng.randf_range(bb.position.x, bb.end.x), rng.randf_range(bb.position.y, bb.end.y))
				if rng.randf() < edge:
					var o := absf(rng.randfn(0.0, .22))
					match rng.randi() % 4:
						0: p.x = bb.position.x + o
						1: p.x = bb.end.x - o
						2: p.y = bb.position.y + o
						3: p.y = bb.end.y - o
				if not Geometry2D.is_point_in_polygon(p, r["in"]) or not _free(r.def.level, p): continue
				var sc := rng.randf_range(s0, s1); var ba := Basis(Vector3.UP, rng.randf() * TAU) * Basis(Vector3.RIGHT, rng.randf_range(-.12, .12) if flat else rng.randf_range(-.5, .5)) * Basis(Vector3(0, 0, 1), rng.randf_range(-.12, .12) + (PI if rng.randf() < .5 and flat else 0.0)); a.append(Transform3D(ba.scaled(Vector3.ONE * sc), Vector3(p.x, r.y + y + sc * .004, p.y)))
			bins[piece] = bins.get(piece, []) + a
		var k := area * dens; var stone: bool = r.st.has("wall_solid")
		if not stone:
			for q in 4: put.call("chip_%d" % q, int(k * rub * 9.0), .62, .35, 1.7)
			for q in 2: put.call("flake_%d" % q, int(k * float(wall.get("decay", .4)) * 5.0), .75, .4, 1.3)
			put.call("lath_stick", int(k * lath * rub * 1.1), .3, .4, 1.2)
			put.call("paper", int(area * .10 * dens), .4, .9, 1.1)
		else:
			for q in 4: put.call("chip_%d" % q, int(k * 1.6), .6, .3, 1.0)
		var lv := 0.0; for o in b.openings: if id in o.get("_sides", []) and (float(o.get("broken", 0.0)) > .3 or o.get("id", "") in ["d_back"]): lv += 1.0
		if lv > 0.0: put.call("leaf", int(70 * lv * dens), .35, .6, 1.4, false)
		var n := Node3D.new(); n.name = "Scatter_" + id; b.props_root.add_child(n)
		for q in bins: var mm: Node = b._multi(n, q, bins[q], 15.0 if q != "lath_stick" else 22.0); if mm: mm.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
## what time does to a room by itself: paper letting go, webs in the corners, heaps under bad ceilings, leaves under broken windows
func _near_opening(level: String, p: Vector2, r: float, doors_only := false) -> bool:
	for o in b.openings:
		if o.level == level and not (doors_only and o.get("type", "") == "window") and Vector2(o.at[0], o.at[1]).distance_to(p) < float(o.get("w", 1.0)) * 0.5 + r: return true
	return false
func _dress() -> void:
	var rng := RandomNumberGenerator.new(); rng.seed = 4242
	for id in b.rooms:
		var r: Dictionary = b.rooms[id]; if r.def.get("open", false) or r.def.get("minor", false): continue
		var lv: String = r.def.level; var ins: PackedVector2Array = r["in"]; var k := ins.size(); var wall: Dictionary = r.st.get("wall", {}); var decay := float(wall.get("decay", 0.4)); var solid: bool = r.st.has("wall_solid"); var bins := {}
		var add := func(piece: String, x: Transform3D) -> void:
			if not bins.has(piece): bins[piece] = []
			bins[piece].append(x)
		var ww := float(r.st.get("wainscot", 0.0))
		for i in k:
			var a := ins[i]; var e := ins[(i + 1) % k]; var L := a.distance_to(e); var n2 := StageBuilder.edge_n(r.poly, i); var N := Vector3(n2.x, 0, n2.y)
			if not solid and L > 0.9 and not r.def.has("roof"):
				for q in int(round(L * (0.25 + decay * 1.1) * clampf(dens, .5, 1.2))):
					var p := a.lerp(e, rng.randf_range(0.06, 0.94)); var kind := rng.randi() % 4; if _near_opening(lv, p, 0.42) or _on_breast(id, p): continue
					var top := float(r.h) - float(r.st.get("crown", 0.0)) - rng.randf_range(0.05, 0.9); var ln: float = [1.1, .8, 1.5, 1.7][kind]; var sc := rng.randf_range(0.6, 1.0); if top - ln * sc < maxf(ww, 0.25): top = maxf(ww, 0.25) + ln * sc
					if top > float(r.h) - 0.1: continue
					add.call("paper_peel_" + "abcd"[kind], Transform3D(Basis(Vector3.UP.cross(N), Vector3.UP, N).scaled_local(Vector3(sc * rng.randf_range(.7, 1.2), sc, sc)), Vector3(p.x, r.y + top, p.y) + N * 0.012))
			var pr := ins[(i - 1 + k) % k]; var d0 := (e - a).normalized(); var d1 := (pr - a).normalized()
			if absf(d0.dot(d1)) < 0.2 and not r.def.has("roof") and L > .8 and a.distance_to(pr) > .8 and rng.randf() < 0.8:
				var X := Vector3(d0.x, 0, d0.y); var Z := Vector3(d1.x, 0, d1.y); if Vector3.UP.cross(Z).dot(X) < 0.0: var sw := X; X = Z; Z = sw
				add.call("cobweb_corner", Transform3D(Basis(X, Vector3.UP, Z).scaled_local(Vector3.ONE * rng.randf_range(.6, 1.25)), Vector3(a.x, r.y + r.h - 0.02 - float(r.st.get("crown", 0.0)) * .4, a.y)))
		if not solid and not r.def.get("clean", false):
			var bb := Rect2(ins[0], Vector2.ZERO)
			for v in ins: bb = bb.expand(v)
			for q in int(bb.get_area() * float(r.st.floor.get("rubble", .3)) * 0.22 + rng.randf()):
				for tr in 8:
					var p := Vector2(rng.randf_range(bb.position.x + .5, bb.end.x - .5), rng.randf_range(bb.position.y + .5, bb.end.y - .5)); if not Geometry2D.is_point_in_polygon(p, ins) or not _free(lv, p) or _near_opening(lv, p, 0.7, true): continue
					var s := rng.randf_range(.35, .8); add.call("plaster_heap_" + "ac"[rng.randi() % 2], Transform3D(Basis(Vector3.UP, rng.randf() * TAU).scaled(Vector3(s, s * rng.randf_range(.5, .9), s)), Vector3(p.x, r.y, p.y))); break
			for q in int(bb.get_area() * 0.05): var p := Vector2(rng.randf_range(bb.position.x + .4, bb.end.x - .4), rng.randf_range(bb.position.y + .4, bb.end.y - .4)); if Geometry2D.is_point_in_polygon(p, ins) and not r.def.has("roof") and _free(b._above(lv), p): add.call("cobweb_strands", Transform3D(Basis(Vector3.UP, rng.randf() * TAU).scaled(Vector3.ONE * rng.randf_range(.5, 1.0)), Vector3(p.x, r.y + r.h, p.y)))
		for o in b.openings:
			if o.level != lv or not id in o.get("_sides", []) or float(o.get("broken", 0.0)) < .3: continue
			var c := Vector2(o.at[0], o.at[1]); var m := Vector2.ZERO
			for v in ins: m += v / k
			var p := c + (m - c).normalized() * rng.randf_range(.4, .7); if _free(lv, p): add.call("leaf_drift", Transform3D(Basis(Vector3.UP, rng.randf() * TAU).scaled(Vector3.ONE * rng.randf_range(.8, 1.2)), Vector3(p.x, r.y, p.y)))
		if bins.is_empty(): continue
		var n := Node3D.new(); n.name = "Dress_" + id; b.props_root.add_child(n)
		for q in bins:
			var mm := b._multi(n, q, bins[q], 20.0); mm.layers = INDOOR; if String(q).begins_with("cobweb"): mm.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			if String(q).begins_with("paper_peel"): var w2 := wall.duplicate(); w2["tint"] = b.col_of(wall.get("tint")); mm.material_override = Mats.peel("peel:" + id, w2)
func _on_breast(id: String, p: Vector2) -> bool:
	for q in b.def.get("breasts", []): if q.room == id and Vector2(q.at[0], q.at[1]).distance_to(p) < 1.25: return true
	return false
## shelves that hold something: finds the level boards in the model and stands rows of things on them. fill = kind, full = how much is left
const ROWS := {"books": ["books_row_a", "books_row_b", "books_row_c", "books_stack_a"], "jars": ["jars_row", "tins_row", "jars_row", "bottles_group"], "dishes": ["plates_stack", "cups_row", "plates_stack", "jars_row"], "mixed": ["books_row_b", "tins_row", "bottles_group", "newspapers_a", "box_shut"]}
static var _lev := {}
static func shelves(m: String) -> Array:       # [[y, x0, x1, z0, z1, clear height]]
	if _lev.has(m): return _lev[m]
	var n := Kit.inst(m); var acc := {}; var ms: Array = n.find_children("*", "MeshInstance3D", true, false); if n is MeshInstance3D: ms.append(n)
	for c: MeshInstance3D in ms:
		var x := Transform3D.IDENTITY; var q: Node = c
		while q != n and q is Node3D: x = q.transform * x; q = q.get_parent()
		var f := c.mesh.get_faces()
		for i in range(0, f.size(), 3):
			var A := x * f[i]; var B := x * f[i + 1]; var C := x * f[i + 2]; var cr := (C - A).cross(B - A); var ar := cr.length() * .5; if ar < 1e-6 or cr.y / (ar * 2.0) < 0.96: continue
			var ky := int(round((A.y + B.y + C.y) / 3.0 / 0.02)); if not acc.has(ky): acc[ky] = [0.0, INF, -INF, INF, -INF, 0.0]
			var g: Array = acc[ky]; g[0] += ar; g[5] += ar * (A.y + B.y + C.y) / 3.0
			for v: Vector3 in [A, B, C]: g[1] = minf(g[1], v.x); g[2] = maxf(g[2], v.x); g[3] = minf(g[3], v.z); g[4] = maxf(g[4], v.z)
	var bb := Kit.aabb(n); n.free(); var out := []; var ks := acc.keys(); ks.sort()
	for ky in ks: var g: Array = acc[ky]; if g[0] > bb.size.x * bb.size.z * 0.30 and (out.is_empty() or g[5] / g[0] - out[-1][0] > .12): out.append([g[5] / g[0], g[1], g[2], g[3], g[4], 9.0])
	for i in out.size() - 1: out[i][5] = out[i + 1][0] - out[i][0] - .03
	_lev[m] = out; return out
func _fill(n: Node3D, i: Dictionary) -> void:
	var rng := RandomNumberGenerator.new(); rng.seed = hash(str(i.at)); var full := float(i.get("full", .65))
	for L in shelves(i.m):
		if L[0] < .03 and i.fill == "books": continue
		var x: float = L[1] + .05
		while x < L[2] - .15:
			var kind: String = ROWS[i.fill][rng.randi() % ROWS[i.fill].size()]; var k := Kit.inst(kind); var a := Kit.aabb(k); var w := a.size.x; var s := minf(1.0, minf(L[5] / a.size.y, (L[4] - L[3]) * .96 / a.size.z)); if s < .55 or x + w * s > L[2] - .03: s = minf(s, (L[2] - .04 - x) / w)
			if s < .55 or rng.randf() > full: k.free(); x += rng.randf_range(.2, .45); continue
			n.add_child(k); k.scale = Vector3.ONE * s; k.position = Vector3(x - a.position.x * s, L[0], (L[3] + L[4]) * .5 - a.get_center().z * s)
			for m: MeshInstance3D in [k]: m.gi_mode = GeometryInstance3D.GI_MODE_DISABLED; m.layers = INDOOR; m.visibility_range_end = 18.0
			x += w * s + rng.randf_range(.0, .12)
# ---------------------------------------------------------------- outdoors
func ground_h(p: Vector2) -> float:
	var g: Dictionary = w.gdef; var gy := float(b.def.get("ground_y", 0.0)); var q := Vector2(clampf(p.x, g.flat[0], g.flat[2]), clampf(p.y, g.flat[1], g.flat[3])); var d := p.distance_to(q); return gy + (sin(p.x * .13) * cos(p.y * .11) * .55 + sin(p.x * .05 + 2.0) * .8 + maxf(d - 18.0, 0) * .05) * smoothstep(0.0, 14.0, d) - .02
## the ground is cut away under every room that sits below grade, plus an optional hand-drawn "hole"
var _holes: Array[Rect2] = []
## tall grass and weeds over everything that is not house, porch or path, in drifts
func _lawn(n: Node3D, g: Dictionary, rng: RandomNumberGenerator) -> void:
	var c := Vector2(g.center[0], g.center[1]); var ch := {}; var foot := []
	for r in b.rooms.values(): if r.def.level == "first": foot.append(Geometry2D.offset_polygon(r.poly, .22)[0])
	for q in b.def.get("porches", []): var R: Array = q.rect; foot.append(PackedVector2Array([Vector2(R[0], R[1]), Vector2(R[2], R[1]), Vector2(R[2], R[3]), Vector2(R[0], R[3])]))
	var noise := FastNoiseLite.new(); noise.seed = 3; noise.frequency = .11
	for i in int(9500 * clampf(dens, .3, 1.2)):
		var p := c + Vector2.from_angle(rng.randf() * TAU) * lerpf(1.0, 32.0, pow(rng.randf(), .62)); if foot.any(func(f): return Geometry2D.is_point_in_polygon(p, f)): continue
		var road := INF
		for path in g.get("paths", []): for k in path.pts.size() - 1: road = minf(road, Geometry2D.get_closest_point_to_segment(p, Vector2(path.pts[k][0], path.pts[k][1]), Vector2(path.pts[k + 1][0], path.pts[k + 1][1])).distance_to(p) - float(path.w) * .5)
		if road < .12 and rng.randf() > .05: continue
		var d := noise.get_noise_2dv(p) * .5 + .5; if rng.randf() > d * 1.5: continue
		var s := lerpf(.45, 1.12, d) * rng.randf_range(.7, 1.2) * lerpf(.42, 1.0, smoothstep(.0, 1.7, road)); var kd := "weed" if rng.randf() < (.10 if d < .6 else .03) else "grass_a" if rng.randf() < .55 else "grass_b"
		var ky := [kd, floori(p.x / 9.0), floori(p.y / 9.0)]; if not ch.has(ky): ch[ky] = []
		ch[ky].append(Transform3D((Basis(Vector3.UP, rng.randf() * TAU) * Basis(Vector3.RIGHT, rng.randf_range(-.15, .15))).scaled(Vector3(s, s * rng.randf_range(.75, 1.15), s)), Vector3(p.x, ground_h(p) - .04, p.y)))
	for ky in ch: b._multi(n, ky[0], ch[ky], 36.0)
## ivy up the outside: {room, edges, h, d}. Thick at the foot, thinning to runners, mostly leaving the glass alone
func _ivy(n: Node3D, g: Dictionary, rng: RandomNumberGenerator) -> void:
	var gy := float(b.def.get("ground_y", 0.0)); var xf := []; var noise := FastNoiseLite.new(); noise.seed = 9; noise.frequency = .5
	for v in g.get("ivy", []):
		var poly: PackedVector2Array = b.rooms[v.room].poly; var out := StageBuilder.inset(poly, -StageBuilder.EXT)
		for e0 in v.edges:
			var e := int(e0)
			var a := out[e]; var z := out[(e + 1) % out.size()]; var L := a.distance_to(z); var n2 := -StageBuilder.edge_n(poly, e); var N := Vector3(n2.x, 0, n2.y); var u0 := float(v.get("u0", 0.0)); var u1 := float(v.get("u1", 1.0))
			for i in maxi(2, int(L * (u1 - u0) * 3.2 * float(v.get("d", 1.0)))):      # each runner climbs from the ground, wandering
				var u := rng.randf_range(u0, u1) * L; var y := 0.0; var top := float(v.h) * lerpf(.18, 1.1, pow(rng.randf(), 1.4)); var lean := rng.randf_range(-.25, .25)
				while y < top:
					var k := y / top; var s := rng.randf_range(.75, 1.15) * lerpf(.95, .38, k); y += .19 * lerpf(1.0, .75, k); lean = clampf(lean + rng.randf_range(-.16, .16), -.6, .6); u = clampf(u + lean * .19, .06, L - .06)
					for q in (2 if rng.randf() < .8 - k * .7 else 1):
						var p := a.lerp(z, clampf((u + rng.randf_range(-.22, .22) * q) / L, .02, .98)); var wy := gy + y; var glass := false
						for o in b.windows: var ob: Vector3 = o.x.origin; if Vector2(ob.x, ob.z).distance_to(p) < float(o.w) * .5 - .02 and wy > ob.y + .1 and wy < ob.y + float(o.h) - .1: glass = true
						if glass and rng.randf() < .85: continue
						xf.append(Transform3D(Basis(Vector3.UP.cross(N), Vector3.UP, N) * Basis(Vector3(0, 0, 1), -lean + rng.randf_range(-.5, .5)) * Basis.from_scale(Vector3(s * rng.randf_range(.7, 1.0), s, s * rng.randf_range(.6, 1.6))), Vector3(p.x, wy, p.y) + N * rng.randf_range(.0, .05)))
	if not xf.is_empty(): var m := b._multi(n, "ivy", xf); m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
func in_hole(p: Vector2) -> bool:
	for r in _holes:
		if r.has_point(p): return true
	return false
func _dug(g: Dictionary) -> Array[Rect2]:
	var out: Array[Rect2] = []; var gy := float(b.def.get("ground_y", 0.0))
	if g.has("hole"): out.append(Rect2(g.hole[0], g.hole[1], g.hole[2] - g.hole[0], g.hole[3] - g.hole[1]))
	for r in b.rooms.values():
		if r.y > gy - 0.5: continue
		var bb := Rect2(r.poly[0], Vector2.ZERO)
		for v in r.poly: bb = bb.expand(v)
		out.append(bb.grow(0.08))
	return out
func _grounds(g: Dictionary) -> void:
	w.gdef = g; var gg := Geo.new(); var gm := Mats.get_mat("ground"); var S := 78.0; var c := Vector2(g.center[0], g.center[1]); _holes = _dug(g); var st := 2.0; var xs := []; var zs := []; var x := -S
	while x <= S: xs.append(c.x + x); zs.append(c.y + x); x += st if absf(x) < 34 else 6.0
	for r in _holes: xs.append_array([r.position.x, r.end.x]); zs.append_array([r.position.y, r.end.y])
	xs.sort(); zs.sort()
	for i in xs.size() - 1: for j in zs.size() - 1:
		var m := Vector2((xs[i] + xs[i + 1]) * .5, (zs[j] + zs[j + 1]) * .5); if xs[i + 1] - xs[i] < .001 or zs[j + 1] - zs[j] < .001 or in_hole(m): continue
		var ps := [Vector2(xs[i], zs[j]), Vector2(xs[i + 1], zs[j]), Vector2(xs[i + 1], zs[j + 1]), Vector2(xs[i], zs[j + 1])]; var v3 := []; for q in ps: v3.append(Vector3(q.x, ground_h(q), q.y))
		var nn: Vector3 = (v3[1] - v3[0]).cross(v3[2] - v3[0]).normalized(); if nn.y < 0: nn = -nn
		gg.quad(gm, v3, nn, ps)
	var sg := PackedVector4Array(); var wd := PackedFloat32Array()
	for path in g.get("paths", []): for i in path.pts.size() - 1: sg.append(Vector4(path.pts[i][0], path.pts[i][1], path.pts[i + 1][0], path.pts[i + 1][1])); wd.append(float(path.w))
	gm.set_shader_parameter("count", sg.size()); sg.resize(16); wd.resize(16); gm.set_shader_parameter("segs", sg); gm.set_shader_parameter("widths", wd); gm.set_shader_parameter("centre", c)
	var mi := gg.commit(b.root, "Ground"); mi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED; mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_DOUBLE_SIDED     # keeps low sun out of the cellar
	var rng := RandomNumberGenerator.new(); rng.seed = 5; var bins := {}; var trees := float(Settings.tier().trees); var body := StaticBody3D.new(); body.collision_layer = 1; b.root.add_child(body); var used: Array[Vector2] = []
	var clear := func(p: Vector2, r: float) -> bool:
		for k in g.keep: if p.x > k[0] - r and p.x < k[2] + r and p.y > k[1] - r and p.y < k[3] + r: return false
		for path in g.get("paths", []): for i in path.pts.size() - 1: if Geometry2D.get_closest_point_to_segment(p, Vector2(path.pts[i][0], path.pts[i][1]), Vector2(path.pts[i + 1][0], path.pts[i + 1][1])).distance_to(p) < r + float(path.w) * .5: return false
		return true
	for i in int(520 * trees):
		var p := c + Vector2.from_angle(rng.randf() * TAU) * lerpf(13.0, 74.0, sqrt(rng.randf())); if not clear.call(p, 1.6) or used.any(func(u): return u.distance_to(p) < 1.9): continue
		used.append(p); var kd: String = ["beech_0", "beech_1", "beech_2", "beech_0", "beech_1", "maple_0", "maple_1", "beech_2", "tree_dead", "tree_3"][rng.randi() % 10]; var sc := rng.randf_range(.75, 1.25)
		if not bins.has(kd): bins[kd] = []
		bins[kd].append(Transform3D(Basis(Vector3.UP, rng.randf() * TAU).scaled(Vector3(sc, sc * rng.randf_range(.9, 1.15), sc)), Vector3(p.x, ground_h(p), p.y)))
		if p.distance_to(c) < 34.0: var cs := CollisionShape3D.new(); var cy := CylinderShape3D.new(); cy.radius = .22 * sc; cy.height = 5.0; cs.shape = cy; cs.position = Vector3(p.x, ground_h(p) + 2.4, p.y); body.add_child(cs)
	for i in int(330 * trees):
		var p := c + Vector2.from_angle(rng.randf() * TAU) * lerpf(9.0, 48.0, sqrt(rng.randf()))
		if not clear.call(p, .8): continue
		var kd: String = ["thicket_0", "bush_0", "sapling_0", "sapling_1", "bush_0", "sapling_0"][rng.randi() % 6]
		if not bins.has(kd): bins[kd] = []
		bins[kd].append(Transform3D(Basis(Vector3.UP, rng.randf() * TAU).scaled(Vector3.ONE * rng.randf_range(.7, 1.6)), Vector3(p.x, ground_h(p), p.y)))
	var n := Node3D.new(); n.name = "Woods"; b.root.add_child(n)
	for q in bins:       # chunk by quadrant ring so culling and LOD can work
		var ch := {}
		for t in bins[q]:
			var ky := Vector2i(floori(t.origin.x / 26.0), floori(t.origin.z / 26.0))
			if not ch.has(ky): ch[ky] = []
			ch[ky].append(t)
		for ky in ch: var mm := b._multi(n, q, ch[ky]); mm.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if Vector2(ky.x * 26.0 + 13 - c.x, ky.y * 26.0 + 13 - c.y).length() < 24.0 else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_lawn(n, g, rng); _ivy(n, g, rng)
	var lf := []; for i in int(2600 * dens): var p := c + Vector2.from_angle(rng.randf() * TAU) * lerpf(4.0, 26.0, sqrt(rng.randf())); if not in_hole(p): lf.append(Transform3D(Basis.from_euler(Vector3(rng.randf_range(-.6, .6), rng.randf() * TAU, 0)).scaled(Vector3.ONE * rng.randf_range(.8, 1.7)), Vector3(p.x, ground_h(p) + .02, p.y)))
	b._multi(n, "leaf", lf, 30.0)
	for gr in g.get("grass", []): var m := Kit.inst(gr.m); b.props_root.add_child(m); m.position = Vector3(gr.at[0], ground_h(Vector2(gr.at[0], gr.at[1])), gr.at[1]); m.rotation.y = rng.randf() * TAU; m.scale *= float(gr.get("s", 1.0)); for q in m.find_children("*", "MeshInstance3D", true, false): q.gi_mode = 0; q.visibility_range_end = 40.0
	var wall := StaticBody3D.new(); wall.collision_layer = 16; b.root.add_child(wall)   # edge of the play area
	for i in 24: var an := i / 24.0 * TAU; var cs := CollisionShape3D.new(); var bx := BoxShape3D.new(); bx.size = Vector3(9.2, 8, .4); cs.shape = bx; var R := float(g.get("radius", 32.0)); cs.transform = Transform3D(Basis(Vector3.UP, -an + PI / 2), Vector3(c.x + cos(an) * R, 2, c.y + sin(an) * R)); wall.add_child(cs)
