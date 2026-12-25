class_name LightBake
## Path-traced daylight. tools/bake_light.sh exports a finished stage from here, Blender traces it, and the result is loaded back in one call.
##   gather()   every surface that never moves, in a fixed order
##   export()   raw triangles, atlas UVs and light probes for tools/blender/bake_light.py
##   pack()     traced images -> stages/<id>/<id>.light.res
##   apply()    puts that on a running stage. Things that move take their light from the probes instead.
const PAGE := 2048
const DENSE := 24.0        # texels per metre indoors
const OUT := 9.0           # outside of the house
const LAWN := 2.4
static var exporting := false
static func file(id: String) -> String: return "res://stages/%s/%s.light.res" % [id, id]
static func _skip(n: Node, w: Node) -> bool:
	var q := n
	while q and q != w:
		if q is Interactable or q is RigidBody3D or q is Player or q.has_meta("loose") or q.name == "Water": return true
		q = q.get_parent()
	return false
static func gather(w: Node) -> Array:
	var out := []
	for m: MeshInstance3D in w.find_children("*", "MeshInstance3D", true, false):
		if m.mesh == null or m.has_meta("curtain") or m.name == "glass" or m.has_meta("unlit") or _skip(m, w): continue
		if m.mesh is PrimitiveMesh and not m.mesh is QuadMesh: continue
		var mt := m.get_active_material(0)
		if mt is BaseMaterial3D and mt.transparency != BaseMaterial3D.TRANSPARENCY_DISABLED and not m.mesh is QuadMesh: continue
		var p := str(w.get_path_to(m)); out.append({"n": m, "d": LAWN if m.name == "Ground" else OUT if m.name in ["Exterior", "Roof", "Porch"] or p.contains("Porch") else DENSE, "x": m.global_transform})
	return out
## identifies the build this light belongs to, whatever the quality tier
static func sign_of(l: Array) -> int:
	var h := l.size()
	for q in l: var c: Vector3 = (q.x as Transform3D) * q.n.mesh.get_aabb().get_center(); h = hash([h, roundi(c.x * 20.0), roundi(c.y * 20.0), roundi(c.z * 20.0)])
	return h
static func _own(m: Mesh) -> bool: return m is ArrayMesh and m.resource_path == "" and m.lightmap_size_hint == Vector2i.ZERO
# ---------------------------------------------------------------- export
static var _avg := {}
static func _mean(t: Texture2D) -> Color:
	if t == null: return Color.WHITE
	if not _avg.has(t):
		var im := t.get_image(); if im == null: return Color(.5, .5, .5)
		if im.is_compressed(): im.decompress()
		im.srgb_to_linear() if im.get_format() in [Image.FORMAT_RGB8, Image.FORMAT_RGBA8] else null; im.resize(1, 1, Image.INTERPOLATE_TRILINEAR); _avg[t] = im.get_pixel(0, 0)
	return _avg[t]
static func _tint(m: ShaderMaterial, k: String) -> Color: var c = m.get_shader_parameter(k); return c.srgb_to_linear() if c is Color else Color.WHITE
static func _num(m: ShaderMaterial, k: String) -> float: var v = m.get_shader_parameter(k); return float(v) if v != null else 1.0
static func _pale(c: Color, sat: float, gain: float) -> Color: var y := Mats.lum(c); return Color(lerpf(y, c.r, sat), lerpf(y, c.g, sat), lerpf(y, c.b, sat)) * gain
static func albedo(m: Material) -> Color:
	if m is BaseMaterial3D: return m.albedo_color.srgb_to_linear() * _mean(m.albedo_texture) if m.albedo_texture else m.albedo_color.srgb_to_linear()
	if m is ShaderMaterial:
		match m.shader.resource_path.get_file().get_basename():
			"wall_decay": return _pale(_mean(m.get_shader_parameter("top_d")) * _tint(m, "tint"), 1.0 - .5 * m.get_shader_parameter("is_ceiling"), m.get_shader_parameter("top_gain")).lerp(_pale(_mean(m.get_shader_parameter("under_d")) * _tint(m, "under_tint"), .35, m.get_shader_parameter("under_gain")), .3) * .78
			"floor_decay": return _pale(_mean(m.get_shader_parameter("base_d")) * _tint(m, "tint"), _num(m, "base_sat"), _num(m, "base_gain")).lerp(Color(.26, .24, .21), clampf(float(m.get_shader_parameter("dust")) * .85, 0, .8)) * .85
			"paint", "clapboard": return (_tint(m, "paint") if m.get_shader_parameter("paint") is Color else Color(.5, .46, .34)) * .75
			"ground": return Color(.10, .085, .05)
			"varnish": return Color(.046, .025, .015)
			"rug": return Color(.09, .045, .035)
	return Color(.18, .16, .13)
static func export(w: Node, dir: String) -> void:
	DirAccess.make_dir_recursive_absolute(dir); var l := gather(w); var meshes := {}; var todo := []; var used := 0.0
	for i in l.size():
		var q: Dictionary = l[i]; var m: MeshInstance3D = q.n; var me: Mesh = m.mesh
		if me is QuadMesh: me = me.duplicate(); me.add_uv2 = true; q["me"] = me; var s: Vector2 = me.size * q.x.basis.get_scale().x; q["sz"] = Vector2i(maxi(8, int(s.x * q.d) + 4), maxi(8, int(s.y * q.d) + 4))
		elif _own(me):
			var c := ArrayMesh.new()
			for k in me.get_surface_count(): c.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, me.surface_get_arrays(k))
			if c.lightmap_unwrap(q.x, 1.0 / q.d) != OK: push_warning("no unwrap " + str(m.get_path())); continue
			q["me"] = c; q["sz"] = c.lightmap_size_hint + Vector2i(2, 2); meshes[i] = c
		else:
			var hint: Vector2i = me.lightmap_size_hint if me is ArrayMesh else Vector2i.ZERO; if hint == Vector2i.ZERO: push_warning("no lightmap uv: " + m.name); continue
			var k: float = q.x.basis.get_scale().length() / sqrt(3.0) * q.d * 0.04; q["me"] = me; q["sz"] = Vector2i(clampi(int(hint.x * k), 8, 1024) + 2, clampi(int(hint.y * k), 8, 1024) + 2)
		q["i"] = i; todo.append(q); used += q.sz.x * q.sz.y
	todo.sort_custom(func(a, b): return a.sz.y > b.sz.y or a.sz.y == b.sz.y and a.i < b.i)
	var pages := []      # each a list of shelves [y, h, x]
	for q in todo:
		var done := false
		for p in pages.size():
			for s in pages[p].s: if q.sz.y <= s[1] and s[2] + q.sz.x <= PAGE and q.sz.y > s[1] * .55: q["r"] = Rect2i(s[2], s[0], q.sz.x, q.sz.y); s[2] += q.sz.x; done = true; break
			if not done and pages[p].y + q.sz.y <= PAGE: pages[p].s.append([pages[p].y, q.sz.y, q.sz.x]); q["r"] = Rect2i(0, pages[p].y, q.sz.x, q.sz.y); pages[p].y += q.sz.y; done = true
			if done: q["p"] = p; break
		if not done: pages.append({"y": q.sz.y, "s": [[0, q.sz.y, q.sz.x]]}); q["p"] = pages.size() - 1; q["r"] = Rect2i(0, 0, q.sz.x, q.sz.y)
	print("  items %d of %d, texels %.1fM on %d pages" % [todo.size(), l.size(), used / 1e6, pages.size()])
	var V := PackedVector3Array(); var N := PackedVector3Array(); var U := PackedVector2Array(); var P := PackedByteArray(); var A := PackedFloat32Array(); var K := PackedByteArray(); var users := {}
	var add := func(me: Mesh, mi: Node, x: Transform3D, page: int, r: Rect2, kind: int, vc := true) -> void:
		var nb := x.basis.inverse().transposed(); var flip := x.basis.determinant() < 0.0
		for k in me.get_surface_count():
			var a: Array = me.surface_get_arrays(k); var vs: PackedVector3Array = a[Mesh.ARRAY_VERTEX]; var ns = a[Mesh.ARRAY_NORMAL]; var u2 = a[Mesh.ARRAY_TEX_UV2]; var ix = a[Mesh.ARRAY_INDEX]; if ix == null or ix.is_empty(): ix = PackedInt32Array(range(vs.size()))
			var mt: Material = null
			if mi is MeshInstance3D: mt = mi.get_active_material(k) if k < mi.mesh.get_surface_count() else null
			elif mi is GeometryInstance3D: mt = mi.material_override if mi.material_override else me.surface_get_material(k)
			var c := albedo(mt); var cs = a[Mesh.ARRAY_COLOR]
			if mt is BaseMaterial3D and mt.vertex_color_use_as_albedo and cs: var m := Color(0, 0, 0); for j in range(0, cs.size(), maxi(1, cs.size() / 64)): m += cs[j]; c *= m / m.a if m.a > 0 else Color.WHITE
			for t in range(0, ix.size(), 3):
				for j in ([0, 2, 1] if not flip else [0, 1, 2]): var v: int = ix[t + j]; V.append(x * vs[v]); N.append((nb * ns[v]).normalized()); U.append(r.position + u2[v] * r.size if u2 != null and page < 255 else Vector2.ZERO)
				P.append(page); K.append(kind); A.append_array([c.r, c.g, c.b])
	for q in todo:
		var r := Rect2(Vector2(q.r.position + Vector2i.ONE) / PAGE, Vector2(q.r.size - Vector2i(2, 2)) / PAGE); add.call(q.me, q.n, q.x, q.p, r, 0); users[q.i] = [q.p, r]
	# things that only stop or soften light
	for m: MeshInstance3D in w.find_children("*", "MeshInstance3D", true, false):
		if m.mesh == null: continue
		if m.name == "glass": add.call(m.mesh, m, m.global_transform, 255, Rect2(), 1)
		elif m.has_meta("stops"): add.call(m.mesh, m, m.global_transform, 255, Rect2(), 0)
		elif m.has_meta("curtain"): add.call(m.mesh, m, m.global_transform, 255, Rect2(), 2 if m.get_meta("curtain") == "sheer" else 3)
		elif m.get_parent() and m.get_parent().get_parent() is Door: add.call(m.mesh, m, m.global_transform, 255, Rect2(), 0)
	var mid := Vector3(6, 0, 4); var g: Dictionary = w.gdef; if g.has("center"): mid = Vector3(g.center[0], 0, g.center[1])
	for mm: MultiMeshInstance3D in w.find_children("*", "MultiMeshInstance3D", true, false):
		var big: bool = str(mm.name).begins_with("beech") or str(mm.name).begins_with("maple") or str(mm.name).begins_with("tree") or str(mm.name).begins_with("bush") or str(mm.name).begins_with("ivy")
		if not big: continue
		for i in mm.multimesh.instance_count: var x: Transform3D = mm.global_transform * mm.multimesh.get_instance_transform(i); if Vector2(x.origin.x - mid.x, x.origin.z - mid.z).length() < 27.0: add.call(mm.multimesh.mesh, mm, x, 255, Rect2(), 4)
	var pr := probes(w)
	for q in [["v", V.to_byte_array()], ["n", N.to_byte_array()], ["u", U.to_byte_array()], ["p", P], ["k", K], ["a", A.to_byte_array()], ["probe", (pr.at as PackedVector3Array).to_byte_array()]]: var f := FileAccess.open(dir + "/%s.bin" % q[0], FileAccess.WRITE); f.store_buffer(q[1])
	var wins := []; for i in w.builder.windows: var x: Transform3D = i.x; wins.append({"p": _a(x.origin + Vector3.UP * i.h * .5), "n": _a(x.basis.z.normalized()), "u": _a(x.basis.x.normalized()), "w": i.w, "h": i.h, "ext": StageBuilder.EXT})
	var lamps := []
	for o: Light3D in w.find_children("*", "OmniLight3D", true, false): if o.visible and o.light_energy > 0.0 and not _skip(o, w): lamps.append({"p": _a(o.global_position), "e": o.light_energy, "c": [o.light_color.srgb_to_linear().r, o.light_color.srgb_to_linear().g, o.light_color.srgb_to_linear().b], "r": o.omni_range, "s": o.shadow_enabled, "size": o.light_size})
	var sky: Material = w.env.sky.sky_material; var sun := {}; if w.sun: var c: Color = w.sun.light_color.srgb_to_linear(); sun = {"d": _a(-w.sun.global_basis.z), "e": w.sun.light_energy, "c": [c.r, c.g, c.b]}
	var f := FileAccess.open(dir + "/scene.json", FileAccess.WRITE); f.store_string(JSON.stringify({"page": PAGE, "pages": pages.size(), "windows": wins, "sun": sun, "lamps": lamps, "sky": ProjectSettings.globalize_path(sky.panorama.resource_path), "sky_e": sky.energy_multiplier, "fill": float(w.def.get("light", {}).get("fill", 1.0)), "tris": P.size(), "outdoor": w.def.has("ground_y")})); f.close()
	var keep := {"sign": sign_of(l), "users": users, "meshes": meshes, "bsp": pr.bsp, "tets": pr.tets, "at": pr.at, "box": pr.box}; var fs := FileAccess.open(dir + "/keep.bin", FileAccess.WRITE); var ms := {}
	for i in meshes: ResourceSaver.save(meshes[i], dir + "/m%d.res" % i); ms[i] = 1
	keep.meshes = ms; fs.store_var(keep, true); print("  triangles %d, probes %d, windows %d, lamps %d" % [P.size(), pr.at.size(), wins.size(), lamps.size()])
static func _a(v: Vector3) -> Array: return [v.x, v.y, v.z]
# ---------------------------------------------------------------- probes: a grid per room, so light never leaks through a wall
static func _boxes(w: Node) -> Array:
	var out := []; var b: StageBuilder = w.builder
	for id in b.rooms:
		var r: Dictionary = b.rooms[id]; var p: PackedVector2Array = r.poly; var y0: float = r.y - .28; var y1: float = r.y + r.h + .02; var diag := false
		for i in p.size(): var e := p[(i + 1) % p.size()] - p[i]; if absf(e.x) > .01 and absf(e.y) > .01: diag = true
		var bb := Rect2(p[0], Vector2.ZERO); for v in p: bb = bb.expand(v)
		if diag or p.size() == 4: out.append([AABB(Vector3(bb.position.x, y0, bb.position.y), Vector3(bb.size.x, y1 - y0, bb.size.y)), id]); continue
		var zs := []; for v in p: if not zs.any(func(q): return absf(q - v.y) < .001): zs.append(v.y)
		zs.sort()
		for i in zs.size() - 1:
			var zc: float = (zs[i] + zs[i + 1]) * .5; var xs := []
			for k in p.size(): var a := p[k]; var c := p[(k + 1) % p.size()]; if (a.y > zc) != (c.y > zc): xs.append(a.x)
			xs.sort(); for k in range(0, xs.size() - 1, 2): out.append([AABB(Vector3(xs[k], y0, zs[i]), Vector3(xs[k + 1] - xs[k], y1 - y0, zs[i + 1] - zs[i])), id])
	return out
static func probes(w: Node) -> Dictionary:
	var S := {"at": PackedVector3Array(), "tets": PackedInt32Array(), "bsp": PackedInt32Array(), "w": w, "grid": {}}
	var bx := _boxes(w); var all := AABB(); for i in bx.size(): all = bx[i][0] if i == 0 else all.merge(bx[i][0])
	if w.def.has("ground_y"): all = all.grow(14.0); all.position.y = float(w.def.ground_y) - 3.0; all = all.merge(bx[0][0].grow(.1)); all.size.y = 13.0 - all.position.y
	S["all"] = all; _split(S, bx, all.position, all.end); S["box"] = all; S.erase("w"); return S
static func _node(S: Dictionary, n: Vector3, d: float) -> int:
	var i: int = S.bsp.size() / 6; S.bsp.append_array(PackedFloat32Array([n.x, n.y, n.z, d]).to_byte_array().to_int32_array()); S.bsp.append_array([-2147483648, -2147483648]); return i
static func _split(S: Dictionary, bx: Array, lo: Vector3, hi: Vector3) -> int:
	var inn := bx.filter(func(q): var a: AABB = q[0]; return a.position.x < hi.x - .01 and a.end.x > lo.x + .01 and a.position.y < hi.y - .01 and a.end.y > lo.y + .01 and a.position.z < hi.z - .01 and a.end.z > lo.z + .01)
	if inn.is_empty(): return _yard(S, lo, hi)
	var best := [INF]
	for q in inn:
		var a: AABB = q[0]
		for ax in 3: for v in [a.position[ax], a.end[ax]]:
			if v <= lo[ax] + .01 or v >= hi[ax] - .01: continue
			var cut := 0; var L := 0; var R := 0
			for r in inn: var c: AABB = r[0]; if c.position[ax] < v - .01 and c.end[ax] > v + .01: cut += 1
			for r in inn: if (r[0] as AABB).get_center()[ax] < v: L += 1
			R = inn.size() - L; var s := cut * 3.0 + absf(L - R); if s < best[0]: best = [s, ax, v]
	if best[0] == INF: return _grid(S, inn[0][0], inn[0][1])
	var n := Vector3.ZERO; n[best[1]] = 1.0; var me := _node(S, n, best[2]); var l2 := lo; l2[best[1]] = best[2]; var h2 := hi; h2[best[1]] = best[2]
	S.bsp[me * 6 + 4] = _split(S, inn, l2, hi); S.bsp[me * 6 + 5] = _split(S, inn, lo, h2); return me
static func _grid(S: Dictionary, a: AABB, id: String) -> int:
	var b: StageBuilder = S.w.builder; var r: Dictionary = b.rooms[id]; var nx := maxi(1, ceili(a.size.x / 1.5)); var nz := maxi(1, ceili(a.size.z / 1.5)); var ny := 2; var base: int = S.at.size(); var c2 := Vector2.ZERO; for v in r.poly: c2 += v / r.poly.size()
	for k in nz + 1: for j in ny + 1: for i in nx + 1:
		var p := a.position + a.size * Vector3(float(i) / nx, float(j) / ny, float(k) / nz); var y0: float = r.y + .10
		p.x = clampf(p.x, a.position.x + .20, a.end.x - .20); p.z = clampf(p.z, a.position.z + .20, a.end.z - .20); var g := Vector2(p.x, p.z)
		for q in 12: if not Geometry2D.is_point_in_polygon(g, r["in"]): g = g.lerp(c2, .12)
		var top := b.ceil_at(r, g); p = Vector3(g.x, lerpf(y0, r.y + maxf(top - .15, .12), float(j) / ny), g.y); S.at.append(p)
	return _cells(S, a.position, a.size / Vector3(nx, ny, nz), Vector3i.ZERO, Vector3i(nx, ny, nz), func(v: Vector3i) -> int: return base + v.x + (nx + 1) * (v.y + (ny + 1) * v.z))
static func _yard(S: Dictionary, lo: Vector3, hi: Vector3) -> int:
	var A: AABB = S.all; if not S.w.def.has("ground_y") or hi.y < float(S.w.def.ground_y) - 1.0: return -2147483648
	var n := Vector3i(ceili(A.size.x / 4.0), 4, ceili(A.size.z / 4.0)); var st := A.size / Vector3(n); var i0 := Vector3i(((lo - A.position) / st).floor()); var i1 := Vector3i(((hi - A.position) / st).ceil()).min(n)
	var at := func(v: Vector3i) -> int:
		if not S.grid.has(v):
			var p := A.position + st * Vector3(v); var gy: float = S.w.props.ground_h(Vector2(p.x, p.z)); p.y = maxf(p.y, gy + .5 + v.y * .4); var b: StageBuilder = S.w.builder; var c := Vector2(6, 4)
			for k in 30:
				var inside := false; for r in b.rooms.values(): if Geometry2D.is_point_in_polygon(Vector2(p.x, p.z), StageBuilder.inset(r.poly, -.7)) and p.y < 11.0: inside = true
				if not inside: break
				var d := (Vector2(p.x, p.z) - c).normalized(); p.x += d.x * .8; p.z += d.y * .8
			S.grid[v] = S.at.size(); S.at.append(p)
		return S.grid[v]
	return _cells(S, A.position, st, i0, i1, at)
## halve down to one cell, then sort the cell's axes: that ordering picks one of its six tetrahedra
static func _cells(S: Dictionary, o: Vector3, st: Vector3, a: Vector3i, b: Vector3i, at: Callable) -> int:
	var d := b - a; var ax := d.max_axis_index()
	if d[ax] > 1:
		var m := a[ax] + d[ax] / 2; var n := Vector3.ZERO; n[ax] = 1.0; var me := _node(S, n, o[ax] + st[ax] * m); var a2 := a; a2[ax] = m; var b2 := b; b2[ax] = m
		S.bsp[me * 6 + 4] = _cells(S, o, st, a2, b, at); S.bsp[me * 6 + 5] = _cells(S, o, st, a, b2, at); return me
	var p := o + st * Vector3(a)
	var cmp := func(i: int, j: int) -> int: var n := Vector3.ZERO; n[i] = 1.0 / st[i]; n[j] = -1.0 / st[j]; var L := n.length(); return _node(S, n / L, (p[i] / st[i] - p[j] / st[j]) / L)
	var tet := func(q: Array) -> int:
		var v := a; S.tets.append(at.call(v)); for i in q: v[i] += 1; S.tets.append(at.call(v))
		return -(S.tets.size() / 4)
	var xy: int = cmp.call(0, 1); var yz: int = cmp.call(1, 2); var yz2: int = cmp.call(1, 2); var xz: int = cmp.call(0, 2); var xz2: int = cmp.call(0, 2)      # children must come after their parent
	S.bsp[xy * 6 + 4] = yz; S.bsp[xy * 6 + 5] = yz2           # x>y : x<y
	S.bsp[yz * 6 + 4] = tet.call([0, 1, 2]); S.bsp[yz * 6 + 5] = xz        # x>y>z : z>y, x?z
	S.bsp[xz * 6 + 4] = tet.call([0, 2, 1]); S.bsp[xz * 6 + 5] = tet.call([2, 0, 1])
	S.bsp[yz2 * 6 + 4] = xz2; S.bsp[yz2 * 6 + 5] = tet.call([2, 1, 0])     # y>x, y>z : z>y>x
	S.bsp[xz2 * 6 + 4] = tet.call([1, 0, 2]); S.bsp[xz2 * 6 + 5] = tet.call([1, 2, 0]); return xy
# ---------------------------------------------------------------- the traced result
static func pack(dir: String, id: String) -> void:
	var f := FileAccess.open(dir + "/keep.bin", FileAccess.READ); var keep: Dictionary = f.get_var(true); var js: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(dir + "/scene.json")); var ims: Array[Image] = []; var n := int(js.page)
	for p in int(js.pages): for i in 4:
		var im := Image.create_from_data(n, n, false, Image.FORMAT_RGBAH, FileAccess.get_file_as_bytes("%s/page%d_%d.f16" % [dir, p, i])); var e := im.compress(Image.COMPRESS_BPTC, Image.COMPRESS_SOURCE_GENERIC); if e != OK: push_error("compress %d" % e)
		ims.append(im)
	var t := Texture2DArray.new(); t.create_from_images(ims); var sh := PackedColorArray(); var pf := FileAccess.get_file_as_bytes(dir + "/probes.f32").to_float32_array()
	for i in pf.size() / 18:
		var q := []; for k in 6: q.append(Vector3(pf[i * 18 + k * 3], pf[i * 18 + k * 3 + 1], pf[i * 18 + k * 3 + 2]))
		var ax := [(q[0] + q[1]) * .5, (q[2] + q[3]) * .5, (q[4] + q[5]) * .5]; var av: Vector3 = (ax[0] + ax[1] + ax[2]) / 3.0; var o := []; o.resize(9); o.fill(Vector3.ZERO); o[0] = av / .886227; o[1] = (q[2] - q[3]) * .5 / 1.023327; o[2] = (q[4] - q[5]) * .5 / 1.023327; o[3] = (q[0] - q[1]) * .5 / 1.023327
		var rz: Vector3 = ax[2] - av; o[6] = rz / .495416; o[8] = (ax[0] - av + rz * .5) / .429043
		for v: Vector3 in o: sh.append(Color(v.x, v.y, v.z))
	var r := LightData.new(); r.sign = keep.sign; r.pages = t; r.users = keep.users; r.points = keep.at; r.sh = sh; r.tets = keep.tets; r.bsp = keep.bsp; r.box = keep.box
	for i in keep.meshes: r.meshes[i] = ResourceLoader.load(dir + "/m%d.res" % i, "", ResourceLoader.CACHE_MODE_IGNORE); r.meshes[i].resource_path = ""
	print("  saved ", error_string(ResourceSaver.save(r, file(id), ResourceSaver.FLAG_COMPRESS)))
## Small clutter with parts thinner than a texel comes out black in patches. Better lit whole from the probes: take it off the map.
static func prune(r: LightData, l: Array) -> Array:
	var pg := {}; var out := []
	for i in r.users.keys():
		var m: MeshInstance3D = l[i].n; var me: Mesh = r.meshes[i] if r.meshes.has(i) else m.mesh; var big: float = (l[i].x as Transform3D).basis.get_scale().x * me.get_aabb().size.length(); var ma := m.get_active_material(0); var ours: bool = ma is BaseMaterial3D and ma.vertex_color_use_as_albedo and big < 3.2; if m.mesh is QuadMesh or big > 1.3 and not ours: continue
		if big < 0.8 or ours: out.append(str(m.name)); r.users.erase(i); r.meshes.erase(i); continue
		var u: Array = r.users[i]; var rc: Rect2 = u[1]; var p := int(u[0]) * 4; var all := 0.0; var dark := 0.0; var sum := []
		if not pg.has(p): pg[p] = r.pages.get_layer_data(p); pg[p].decompress()
		var im: Image = pg[p]; var sz := im.get_width()
		for k in me.get_surface_count():
			var a := me.surface_get_arrays(k); var v: PackedVector3Array = a[Mesh.ARRAY_VERTEX]; var u2: PackedVector2Array = a[Mesh.ARRAY_TEX_UV2]; var ix: PackedInt32Array = a[Mesh.ARRAY_INDEX]
			for q in range(0, ix.size() - 2, 3 * maxi(1, ix.size() / 1800)):
				var ar := (v[ix[q + 1]] - v[ix[q]]).cross(v[ix[q + 2]] - v[ix[q]]).length(); var c := (rc.position + (u2[ix[q]] + u2[ix[q + 1]] + u2[ix[q + 2]]) / 3.0 * rc.size) * sz; var y := im.get_pixel(clampi(int(c.x), 0, sz - 1), clampi(int(c.y), 0, sz - 1)).get_luminance(); all += ar; sum.append([y, ar])
		var top := 0.0; for q in sum: top += q[0] * q[1] / maxf(all, 1e-9)
		for q in sum: if q[0] < top * 0.12 or q[0] < 0.002: dark += q[1]
		if dark > all * 0.16: out.append(str(m.name)); r.users.erase(i); r.meshes.erase(i)
	return out
## true if the stage now carries its traced light
static func apply(w: Node, id: String) -> bool:
	if exporting or not ResourceLoader.exists(file(id)) or DisplayServer.get_name() == "headless": return false
	var r: LightData = load(file(id)); var l := gather(w)
	if sign_of(l) != r.sign: push_warning("baked light is out of date: run tools/bake_light.sh " + id); return false
	var rs := RenderingServer; var lm := rs.lightmap_create(); rs.lightmap_set_textures(lm, r.pages.get_rid(), true); rs.lightmap_set_probe_bounds(lm, r.box); rs.lightmap_set_probe_interior(lm, true); rs.lightmap_set_probe_capture_data(lm, r.points, r.sh, r.tets, r.bsp); rs.lightmap_set_baked_exposure_normalization(lm, 1.0 / float(w.def.get("light", {}).get("lift", 1.0))); w.set_meta("lm", lm); rs.lightmap_set_probe_capture_update_speed(8.0)
	var li := rs.instance_create2(lm, w.get_world_3d().scenario); rs.lightmaps_set_bicubic_filter(Settings.v.tier != "low"); w.tree_exiting.connect(func() -> void: rs.free_rid(li); rs.free_rid(lm)); w.set_meta("light", r); var done := {}
	for i in r.users:
		var m: MeshInstance3D = l[i].n; var u: Array = r.users[i]
		if m.mesh is QuadMesh: m.mesh.add_uv2 = true
		elif r.meshes.has(i):
			var old: Mesh = m.mesh; var me: ArrayMesh = r.meshes[i]
			for k in me.get_surface_count(): me.surface_set_material(k, old.surface_get_material(k))
			m.mesh = me
		m.gi_mode = GeometryInstance3D.GI_MODE_STATIC; rs.instance_geometry_set_lightmap(m.get_instance(), li, u[1], u[0]); done[m] = true
	_litter(w, l, r, li, done)
	for n: GeometryInstance3D in w.find_children("*", "GeometryInstance3D", true, false):
		if not done.has(n): n.gi_mode = GeometryInstance3D.GI_MODE_DYNAMIC
	# lamps that never change are in the traced light now, soft shadows and all; what is left of them only touches things that move
	for o: OmniLight3D in w.find_children("*", "OmniLight3D", true, false): if not _skip(o, w): o.visible = false
	return true
## debris and loose wallpaper: each piece takes the traced light of the floor or wall it is on
static func _litter(w: Node, l: Array, r: LightData, li: RID, done: Dictionary) -> void:
	var shells := {}; for i in r.users: if l[i].n.name == "shell": shells[str(l[i].n.get_parent().name).trim_prefix("Room_")] = i
	for g: Node in w.builder.props_root.get_children():
		var nm := str(g.name); var id := nm.get_slice("_", 0); if not id in ["Scatter", "Dress"]: continue
		id = nm.trim_prefix(id + "_"); if not shells.has(id) or g.get_child_count() == 0: continue
		var si: int = shells[id]; var me: ArrayMesh = r.meshes[si]; var x: Transform3D = l[si].x; var fl := {}; var wa := []
		for k in me.get_surface_count():
			var a := me.surface_get_arrays(k); var vs: PackedVector3Array = a[Mesh.ARRAY_VERTEX]; var ns: PackedVector3Array = a[Mesh.ARRAY_NORMAL]; var u2: PackedVector2Array = a[Mesh.ARRAY_TEX_UV2]; var ix: PackedInt32Array = a[Mesh.ARRAY_INDEX]
			for t in range(0, ix.size(), 3):
				var n := ns[ix[t]]; var q := [x * vs[ix[t]], x * vs[ix[t + 1]], x * vs[ix[t + 2]], u2[ix[t]], u2[ix[t + 1]], u2[ix[t + 2]], n]
				if n.y > .9:
					var bb := Rect2(q[0].x, q[0].z, 0, 0).expand(Vector2(q[1].x, q[1].z)).expand(Vector2(q[2].x, q[2].z))
					for cx in range(floori(bb.position.x), floori(bb.end.x) + 1): for cz in range(floori(bb.position.y), floori(bb.end.y) + 1): var c := Vector2i(cx, cz); if not fl.has(c): fl[c] = []
					for cx in range(floori(bb.position.x), floori(bb.end.x) + 1): for cz in range(floori(bb.position.y), floori(bb.end.y) + 1): fl[Vector2i(cx, cz)].append(q)
				elif absf(n.y) < .1: wa.append(q)
		for m: MultiMeshInstance3D in g.get_children():
			var peel := str(m.name).begins_with("paper_peel"); if str(m.name).begins_with("cobweb"): continue
			var mm := MultiMesh.new(); var old := m.multimesh; mm.transform_format = MultiMesh.TRANSFORM_3D; mm.use_custom_data = true; mm.mesh = old.mesh; mm.instance_count = old.instance_count; var hand := 1.0
			for i in mm.instance_count:
				var t := old.get_instance_transform(i); mm.set_instance_transform(i, t); var o := t.origin; var U := t.basis.x.normalized() if peel else Vector3.RIGHT; var V := Vector3.UP if peel else Vector3.BACK; var N := t.basis.z.normalized() if peel else Vector3.UP
				var best := []; var bd := INF
				for q in (wa if peel else fl.get(Vector2i(floori(o.x), floori(o.z)), [])):
					if peel and ((q[6] as Vector3).dot(N) < .9 or absf(N.dot(o - q[0])) > .08): continue
					var A := Vector2(U.dot(q[0]), V.dot(q[0])); var B := Vector2(U.dot(q[1]), V.dot(q[1])); var C := Vector2(U.dot(q[2]), V.dot(q[2])); var P := Vector2(U.dot(o), V.dot(o)); var den := (B - A).cross(C - A); if absf(den) < 1e-7: continue
					var b1 := (P - A).cross(C - A) / den; var b2 := (B - A).cross(P - A) / den; var out := maxf(maxf(-b1, -b2), b1 + b2 - 1.0); if out >= bd: continue
					bd = out; b1 = clampf(b1, 0, 1); b2 = clampf(b2, 0, 1 - b1); var e1: Vector2 = q[4] - q[3]; var e2: Vector2 = q[5] - q[3]; var du := (e1 * (C - A).y - e2 * (B - A).y) / den; var dv := (e2 * (B - A).x - e1 * (C - A).x) / den; best = [q[3] + e1 * b1 + e2 * b2, du, signf(du.cross(dv))]
					if out <= 0.0: break
				if best: hand = best[2]; mm.set_instance_custom_data(i, Color(best[0].x, best[0].y, best[1].x, best[1].y))
			m.multimesh = mm; var mt: ShaderMaterial = m.material_override if peel else Mats.litter(old.mesh.surface_get_material(0)); mt.set_shader_parameter("spot_on", hand); mt.set_shader_parameter("spot_wall", 1.0 if peel else 0.0); m.material_override = mt; m.gi_mode = GeometryInstance3D.GI_MODE_STATIC
			RenderingServer.instance_geometry_set_lightmap(m.get_instance(), li, r.users[si][1], r.users[si][0]); done[m] = true
## The light file keeps its own unwrapped copy of every wall and beam, so a change to how a texture lies on them would never show. This lays the fresh texture coordinates onto those copies; the light itself is untouched.
static func _at(p: Vector3, n: Vector3) -> String: return "%d %d %d %d %d %d" % [roundi(p.x * 200), roundi(p.y * 200), roundi(p.z * 200), roundi(n.x * 9), roundi(n.y * 9), roundi(n.z * 9)]
static func refit(w: Node, id: String) -> Array:
	var r: LightData = ResourceLoader.load(file(id), "", ResourceLoader.CACHE_MODE_IGNORE); var l := gather(w); var done := 0; var odd := 0
	if sign_of(l) != r.sign: return [0, -1]
	assert(DisplayServer.get_name() != 'headless' or OS.has_environment('LOOK'), 'the light pictures only survive a save with a real renderer')
	for i in r.meshes:
		var fresh: Mesh = l[i].n.mesh; var kept: ArrayMesh = r.meshes[i]; var was := odd; var out := ArrayMesh.new(); out.lightmap_size_hint = kept.lightmap_size_hint
		for k in kept.get_surface_count():
			var a := fresh.surface_get_arrays(k); var b := kept.surface_get_arrays(k); var fmt := kept.surface_get_format(k)
			var ai = a[Mesh.ARRAY_INDEX]; if ai == null or ai.is_empty(): ai = PackedInt32Array(range(a[Mesh.ARRAY_VERTEX].size()))
			var bi: PackedInt32Array = b[Mesh.ARRAY_INDEX]; var av: PackedVector3Array = a[Mesh.ARRAY_VERTEX]; var bv: PackedVector3Array = b[Mesh.ARRAY_VERTEX]
			var all := {}
			if ai.size() == bi.size():
				var auv: PackedVector2Array = a[Mesh.ARRAY_TEX_UV]; var buv: PackedVector2Array = b[Mesh.ARRAY_TEX_UV]; var at: PackedFloat32Array = a[Mesh.ARRAY_TANGENT]; var bt: PackedFloat32Array = b[Mesh.ARRAY_TANGENT]; var an: PackedVector3Array = a[Mesh.ARRAY_NORMAL]; var bn: PackedVector3Array = b[Mesh.ARRAY_NORMAL]
				for j in bi.size():
					var p: int = ai[j]; var q: int = bi[j]
					if av[p].distance_squared_to(bv[q]) > 1e-5:      # turning a board's grain also turns the order its corners are written in
						p = -1
						for z in range(maxi(0, j - 6), mini(ai.size(), j + 7)): if av[ai[z]].distance_squared_to(bv[q]) < 1e-5 and an[ai[z]].dot(bn[q]) > .99: p = ai[z]; break
						if p < 0:
							if all.is_empty(): for z in ai: all[_at(av[z], an[z])] = z
							p = all.get(_at(bv[q], bn[q]), -1)
						if p < 0: odd += 1; print("    ", kept.surface_get_material(k), bv[q], bn[q]) if odd < 4 else null; continue
					buv[q] = auv[p]; done += 1
					for c in 4: bt[q * 4 + c] = at[p * 4 + c]
				b[Mesh.ARRAY_TEX_UV] = buv; b[Mesh.ARRAY_TANGENT] = bt
			else: print("    left as it was: ", w.get_path_to(l[i].n), " surface ", k, ", kept ", bi.size(), " fresh ", ai.size())
			out.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, b, [], {}, fmt & Mesh.ARRAY_FLAG_COMPRESS_ATTRIBUTES)
		if odd > was: print('    differs: ', w.get_path_to(l[i].n), ' ', odd - was)
		r.meshes[i] = out
	if odd == 0 and DisplayServer.get_name() != 'headless': ResourceSaver.save(r, file(id), ResourceSaver.FLAG_COMPRESS)
	return [done, odd]
