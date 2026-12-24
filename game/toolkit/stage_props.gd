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
	_scatter(); if d.has("grounds"): _grounds(d.grounds)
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
			n = OmniLight3D.new(); n.omni_range = float(i.get("range", 5)); n.light_energy = float(i.get("e", 1)); var c: Array = i.get("col", [1, .9, .75]); n.light_color = Color(c[0], c[1], c[2]); n.shadow_enabled = i.get("shadow", true); n.light_size = float(i.get("size", 0.0)); _place(n, x, i)
		"box":
			var g := Geo.new(); var s: Array = i.size; g.box(Mats.get_mat(i.mat), x, Vector3(s[0], s[1], s[2]), i.get("solid", true)); n = g.commit(b.props_root, "box")
		"poi": n = Node3D.new(); _place(n, x, i)
		"look": n = Misc.Look.new(); _place(n, x, i); n.build(w, i)
	if n == null: push_error("unknown prop type " + str(i)); return null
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
# ---------------------------------------------------------------- outdoors
func ground_h(p: Vector2) -> float:
	var g: Dictionary = w.gdef; var gy := float(b.def.get("ground_y", 0.0)); var q := Vector2(clampf(p.x, g.flat[0], g.flat[2]), clampf(p.y, g.flat[1], g.flat[3])); var d := p.distance_to(q); return gy + (sin(p.x * .13) * cos(p.y * .11) * .55 + sin(p.x * .05 + 2.0) * .8 + maxf(d - 18.0, 0) * .05) * smoothstep(0.0, 14.0, d) - .02
## the ground is cut away under every room that sits below grade, plus an optional hand-drawn "hole"
var _holes: Array[Rect2] = []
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
	var gv := Mats.get_mat("gravel")
	for path in g.get("paths", []):
		for i in range(1, path.pts.size() - 1):
			var hub := Vector2(path.pts[i][0], path.pts[i][1])
			for q in 12:
				var f1 := hub + Vector2.from_angle(q * TAU / 12.0) * float(path.w) * .5; var f2 := hub + Vector2.from_angle((q + 1) * TAU / 12.0) * float(path.w) * .5
				var fan := [hub, f1, f2, hub]; var f3 := []
				for z in fan: f3.append(Vector3(z.x, ground_h(z) + .018, z.y))
				gg.quad(gv, f3, Vector3.UP, fan, [], [], false)
		for i in path.pts.size() - 1:
			var a := Vector2(path.pts[i][0], path.pts[i][1]); var e := Vector2(path.pts[i + 1][0], path.pts[i + 1][1]); var L := a.distance_to(e); var k := int(ceilf(L / 1.0)); var sd := (e - a).normalized().orthogonal() * float(path.w) * .5
			for q in k:
				var p0 := a.lerp(e, q / float(k)); var p1 := a.lerp(e, (q + 1.06) / float(k)); var c4 := [p0 - sd, p0 + sd, p1 + sd, p1 - sd]; var v4 := []; for z in c4: v4.append(Vector3(z.x, ground_h(z) + .022, z.y))
				gg.quad(gv, v4, Vector3.UP, c4, [], [], false)
	var mi := gg.commit(b.root, "Ground"); mi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED; mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_DOUBLE_SIDED     # keeps low sun out of the cellar
	var rng := RandomNumberGenerator.new(); rng.seed = 5; var bins := {}; var trees := float(Settings.tier().trees); var body := StaticBody3D.new(); body.collision_layer = 1; b.root.add_child(body); var used: Array[Vector2] = []
	var clear := func(p: Vector2, r: float) -> bool:
		for k in g.keep: if p.x > k[0] - r and p.x < k[2] + r and p.y > k[1] - r and p.y < k[3] + r: return false
		for path in g.get("paths", []): for i in path.pts.size() - 1: if Geometry2D.get_closest_point_to_segment(p, Vector2(path.pts[i][0], path.pts[i][1]), Vector2(path.pts[i + 1][0], path.pts[i + 1][1])).distance_to(p) < r + float(path.w) * .5: return false
		return true
	for i in int(520 * trees):
		var p := c + Vector2.from_angle(rng.randf() * TAU) * lerpf(13.0, 74.0, sqrt(rng.randf())); if not clear.call(p, 1.6) or used.any(func(u): return u.distance_to(p) < 1.9): continue
		used.append(p); var kd: String = ["tree_0", "tree_1", "tree_2", "tree_3", "tree_3", "tree_dead"][rng.randi() % 6]; var sc := rng.randf_range(.75, 1.25)
		if not bins.has(kd): bins[kd] = []
		bins[kd].append(Transform3D(Basis(Vector3.UP, rng.randf() * TAU).scaled(Vector3(sc, sc * rng.randf_range(.9, 1.15), sc)), Vector3(p.x, ground_h(p), p.y)))
		if p.distance_to(c) < 34.0: var cs := CollisionShape3D.new(); var cy := CylinderShape3D.new(); cy.radius = .22 * sc; cy.height = 5.0; cs.shape = cy; cs.position = Vector3(p.x, ground_h(p) + 2.4, p.y); body.add_child(cs)
	for i in int(170 * trees):
		var p := c + Vector2.from_angle(rng.randf() * TAU) * lerpf(9.0, 48.0, sqrt(rng.randf()))
		if not clear.call(p, .8): continue
		var kd := "thicket_%d" % (rng.randi() % 2)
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
	var lf := []; for i in int(2600 * dens): var p := c + Vector2.from_angle(rng.randf() * TAU) * lerpf(4.0, 26.0, sqrt(rng.randf())); if not in_hole(p): lf.append(Transform3D(Basis.from_euler(Vector3(rng.randf_range(-.6, .6), rng.randf() * TAU, 0)).scaled(Vector3.ONE * rng.randf_range(.8, 1.7)), Vector3(p.x, ground_h(p) + .02, p.y)))
	b._multi(n, "leaf", lf, 30.0)
	for gr in g.get("grass", []): var m := Kit.inst(gr.m); b.props_root.add_child(m); m.position = Vector3(gr.at[0], ground_h(Vector2(gr.at[0], gr.at[1])), gr.at[1]); m.rotation.y = rng.randf() * TAU; m.scale *= float(gr.get("s", 1.0)); for q in m.find_children("*", "MeshInstance3D", true, false): q.gi_mode = 0; q.visibility_range_end = 40.0
	var wall := StaticBody3D.new(); wall.collision_layer = 16; b.root.add_child(wall)   # edge of the play area
	for i in 24: var an := i / 24.0 * TAU; var cs := CollisionShape3D.new(); var bx := BoxShape3D.new(); bx.size = Vector3(9.2, 8, .4); cs.shape = bx; var R := float(g.get("radius", 32.0)); cs.transform = Transform3D(Basis(Vector3.UP, -an + PI / 2), Vector3(c.x + cos(an) * R, 2, c.y + sin(an) * R)); wall.add_child(cs)
