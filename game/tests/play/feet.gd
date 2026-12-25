## tools/make_feet.sh: works out the contact shadow of every model the stages use -> OUT/feet.raw (R8, 1280x1280) + assets/generated/feet.json
static func run(t) -> void:
	var names := {}; for id in ["ashby", "garage"]: _names(JSON.parse_string(FileAccess.get_file_as_string("res://stages/%s/%s.props.json" % [id, id])), names)
	var ks := names.keys(); ks.sort(); var im := Image.create_empty(Feet.N * Feet.PX, Feet.N * Feet.PX, false, Image.FORMAT_L8); var tab := {}; var S := Feet.PX
	for y in S: for x in S: var d := Vector2(absf(x - 31.5), absf(y - 31.5)) / 31.5; var o := Vector2(maxf(d.x - .60, 0), maxf(d.y - .60, 0)).length() / .40; im.set_pixel(x, y, Color.WHITE * (pow(clampf(1.0 - o, 0, 1), 1.8) * .8))
	var at := 1
	for n: String in ks:
		if at >= Feet.N * Feet.N: break
		if not (Kit.has(n) or ResourceLoader.exists("res://assets/models/%s/%s.gltf" % [n, n])): continue
		var o := Kit.inst(n); if o == null: continue
		var bb := Kit.aabb(o); var g := clampf(maxf(bb.size.x, bb.size.z) * .35, .03, .26); var w := bb.size.x + g * 2; var d := bb.size.z + g * 2; var x0 := bb.position.x - g; var z0 := bb.position.z - g; var lay := [PackedFloat32Array(), PackedFloat32Array(), PackedFloat32Array()]; var lim := [.012, minf(.10, bb.size.y * .5 + .01), minf(.45, bb.size.y + .01)]
		for l in lay.size(): lay[l].resize(S * S); lay[l].fill(0.0)
		for m: MeshInstance3D in ([o] if o is MeshInstance3D else []) + o.find_children("*", "MeshInstance3D", true, false):
			var x := Transform3D(); var q: Node = m
			while q and q != o: x = (q as Node3D).transform * x; q = q.get_parent()
			for s in m.mesh.get_surface_count():
				var a := m.mesh.surface_get_arrays(s); var v: PackedVector3Array = x * (a[Mesh.ARRAY_VERTEX] as PackedVector3Array); var ix: PackedInt32Array = a[Mesh.ARRAY_INDEX] if a[Mesh.ARRAY_INDEX] else PackedInt32Array(range(v.size()))
				for k in range(0, ix.size() - 2, 3):
					var A := v[ix[k]]; var B := v[ix[k + 1]]; var C := v[ix[k + 2]]; var lo := minf(A.y, minf(B.y, C.y)) - bb.position.y; if lo > lim[2]: continue
					var a2 := Vector2((A.x - x0) / w * S, (A.z - z0) / d * S); var b2 := Vector2((B.x - x0) / w * S, (B.z - z0) / d * S); var c2 := Vector2((C.x - x0) / w * S, (C.z - z0) / d * S)
					var ar := (b2 - a2).cross(c2 - a2); var xa := clampi(floori(minf(a2.x, minf(b2.x, c2.x))), 0, S - 1); var xb := clampi(ceili(maxf(a2.x, maxf(b2.x, c2.x))), 0, S - 1); var ya := clampi(floori(minf(a2.y, minf(b2.y, c2.y))), 0, S - 1); var yb := clampi(ceili(maxf(a2.y, maxf(b2.y, c2.y))), 0, S - 1)
					for py in range(ya, yb + 1):
						for px in range(xa, xb + 1):
							if (xb - xa > 1 or yb - ya > 1) and absf(ar) > .01:
								var p := Vector2(px + .5, py + .5); var u := (b2 - a2).cross(p - a2) / ar; var vv := (c2 - b2).cross(p - b2) / ar; var ww := 1.0 - u - vv; if u < -.02 or vv < -.02 or ww < -.02: continue
							for l in 3: if lo < lim[l]: lay[l][py * S + px] = 1.0
		var out := PackedFloat32Array(); out.resize(S * S); out.fill(1.0); var gp := g / maxf(w, d) * S
		for l in 3:
			var f := _blur(_blur(lay[l], S, maxi(1, roundi(gp * [.10, .28, .52][l]))), S, maxi(1, roundi(gp * [.08, .22, .42][l])))
			for k in S * S: out[k] *= 1.0 - clampf(f[k], 0, 1) * [.62, .50, .34][l]
		for k in S * S: im.set_pixel((at % Feet.N) * S + k % S, (at / Feet.N) * S + k / S, Color.WHITE * ((1.0 - out[k]) * smoothstep(0.0, 5.0, minf(minf(k % S, S - 1 - k % S), minf(k / S, S - 1 - k / S)))))
		tab[n] = [at, snappedf(x0 + w * .5, .001), snappedf(z0 + d * .5, .001), snappedf(w, .001), snappedf(d, .001), snappedf(bb.position.y, .001)]; at += 1; o.free()
	var fo := FileAccess.open(t.out + "/feet.raw", FileAccess.WRITE); fo.store_buffer(im.get_data()); fo.close(); fo = FileAccess.open(ProjectSettings.globalize_path("res://assets/generated/feet.json"), FileAccess.WRITE); fo.store_string(JSON.stringify(tab)); fo.close(); print("  feet ", at - 1); t.check(at > 200, "every model has its shadow")
static func _names(o, d: Dictionary) -> void:
	if o is Dictionary:
		if o.get("m") is String: d[o.m] = 1
		for k in o: _names(o[k], d)
	elif o is Array: for q in o: _names(q, d)
static func _blur(a: PackedFloat32Array, S: int, r: int) -> PackedFloat32Array:
	var b := PackedFloat32Array(); b.resize(S * S); var c := PackedFloat32Array(); c.resize(S * S); var k := 1.0 / (2 * r + 1)
	for y in S:
		var s := 0.0; for x in range(-r, S): s += (a[y * S + x + r] if x + r < S else 0.0) - (a[y * S + x - r - 1] if x - r - 1 >= 0 else 0.0); if x >= 0: b[y * S + x] = s * k
	for x in S:
		var s := 0.0; for y in range(-r, S): s += (b[(y + r) * S + x] if y + r < S else 0.0) - (b[(y - r - 1) * S + x] if y - r - 1 >= 0 else 0.0); if y >= 0: c[y * S + x] = s * k
	return c
