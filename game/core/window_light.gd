class_name WindowLight
extends Node3D
## Daylight through the actual windows: one soft rectangular light per window, handed out to the windows nearest the players.
## Everything a window does not reach is left dark on purpose.
var w: StageWorld
var pool: Array[Light3D] = []
var spots := []          # [{x, size, e, col, p, n, level}]
var held := {}           # spot index -> light
var t := 0.0
func build(world: StageWorld) -> void:
	w = world; var q: Dictionary = w.def.get("light", {}); var base := float(q.get("window", 5.0)); var c: Array = q.get("window_col", [0.80, 0.89, 1.0]); var sn := Vector3.ZERO; if w.sun: sn = w.sun.global_basis.z
	for i in w.builder.windows:
		var x: Transform3D = i.x; var n := x.basis.z.normalized(); var o: Dictionary = i.o; var cur: String = o.get("curtain", ""); var e := base * float(i.open) * float({"": 1.0, "one": 0.72, "sheer": 0.62, "heavy": 0.5}.get(cur, 1.0)); if float(o.get("broken", 0.12)) > 0.5: e *= 1.25
		var warm := clampf(-n.dot(sn), 0.0, 1.0); var col := Color(c[0], c[1], c[2]).lerp(Color(1.0, 0.92, 0.80), warm * 0.55)
		if cur == "sheer": col = col.lerp(Color(1.0, 0.93, 0.80), 0.35)
		spots.append({"x": Transform3D(Basis(-x.basis.x.normalized(), Vector3.UP, -n), x * Vector3(0, float(i.h) * 0.5, 0) + n * (0.26 if cur != "" else 0.17)), "size": Vector2(float(i.w) * 0.86, float(i.h) * 0.92), "e": e * (1.0 + warm * 0.5), "col": col, "p": x.origin + Vector3.UP * float(i.h) * 0.5, "n": n, "level": i.level})
func _process(dt: float) -> void:
	for l in pool: if l.visible: l.light_energy = move_toward(l.light_energy, float(l.get_meta("to", 0.0)), dt * 9.0)
	t -= dt; if t > 0.0: return
	t = 0.3; var want := int(Settings.tier().window_lights); var eyes := []; for q in w.players(): if q.local: eyes.append(q.global_position + Vector3.UP * 1.4)
	if eyes.is_empty() and w.get_viewport().get_camera_3d(): eyes.append(w.get_viewport().get_camera_3d().global_position)
	if want == 0 or eyes.is_empty(): return
	var r := []
	for i in spots.size():
		var s: Dictionary = spots[i]; var best := INF
		for e: Vector3 in eyes: var d: Vector3 = e - s.p; var k: float = d.length() + (20.0 if absf(d.y) > 2.4 else 0.0) + (14.0 if d.dot(s.n) < -0.3 else 0.0); best = minf(best, k)
		r.append([best - (1.0 if held.has(i) else 0.0), i])
	r.sort_custom(func(a, b): return a[0] < b[0]); var keep := {}
	for q in r.slice(0, want): if q[0] < 17.0: keep[q[1]] = true
	for i in held.keys(): if not keep.has(i): var l: Light3D = held[i]; l.set_meta("to", 0.0); if l.light_energy < 0.02: l.visible = false; held.erase(i)
	for i in keep:
		if held.has(i): held[i].set_meta("to", spots[i].e); continue
		var l := _free_light(want); if l == null: continue
		var s: Dictionary = spots[i]; l.light_color = s.col
		if l is AreaLight3D: l.global_transform = s.x; l.area_size = s.size
		else: l.global_transform = Transform3D(s.x.basis.rotated(s.x.basis.x.normalized(), -0.16), s.x.origin + s.x.basis.z * 0.55); l.spot_angle = clampf(rad_to_deg(atan(maxf(s.size.x, s.size.y) * 0.5 / 0.55)) + 8.0, 50.0, 74.0); l.light_size = 0.28 if Settings.v.tier == "high" else 0.0
		l.light_energy = 0.0 if w.is_inside_tree() and Time.get_ticks_msec() > 9000 else s.e; l.set_meta("to", s.e); l.visible = true; held[i] = l
## Ultra gets true rectangles; the rest a wide soft spot set just outside the glass, at about a fifth of the cost
func _free_light(cap: int) -> Light3D:
	var area: bool = Settings.tier().area
	for l in pool.duplicate(): if (l is AreaLight3D) != area and not l.visible: pool.erase(l); l.queue_free()
	for l in pool: if not l.visible and (l is AreaLight3D) == area: return l
	if pool.size() >= cap + 4: return null
	var l: Light3D
	if area: var q := AreaLight3D.new(); q.area_range = 7.5; q.area_attenuation = 1.0; q.area_normalize_energy = false; l = q
	else: var q := SpotLight3D.new(); q.spot_range = 8.5; q.spot_attenuation = 0.9; q.spot_angle_attenuation = 0.55; q.shadow_blur = 2.6; l = q
	l.shadow_enabled = true; l.light_bake_mode = Light3D.BAKE_DISABLED; l.light_specular = 0.6; l.shadow_bias = 0.04; l.shadow_normal_bias = 1.2; l.light_volumetric_fog_energy = 0.5; add_child(l); pool.append(l); return l
