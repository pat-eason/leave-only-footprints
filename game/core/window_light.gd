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
	w = world; var q: Dictionary = w.def.get("light", {}); var base := float(q.get("window", 5.0)); var c: Array = q.get("window_col", [0.90, 0.95, 1.0]); var sn := Vector3.ZERO; if w.sun: sn = w.sun.global_basis.z
	for i in w.builder.windows:
		var x: Transform3D = i.x; var n := x.basis.z.normalized(); var o: Dictionary = i.o; var cur: String = o.get("curtain", ""); var e := base * float(i.open) * float({"": 1.0, "one": 0.72, "sheer": 0.62, "heavy": 0.5}.get(cur, 1.0)); if float(o.get("broken", 0.12)) > 0.5: e *= 1.25
		var warm := clampf(-n.dot(sn), 0.0, 1.0); var col := Color(c[0], c[1], c[2]).lerp(Color(1.0, 0.92, 0.80), warm * 0.55)
		if cur == "sheer": col = col.lerp(Color(1.0, 0.93, 0.80), 0.35)
		spots.append({"x": Transform3D(Basis(-x.basis.x.normalized(), Vector3.UP, -n), x * Vector3(0, float(i.h) * 0.5, 0) + n * (0.26 if cur != "" else 0.17)), "size": Vector2(float(i.w) * 0.86, float(i.h) * 0.92), "e": e * (1.0 + warm * 0.5), "col": col, "p": x.origin + Vector3.UP * float(i.h) * 0.5, "n": n, "level": i.level, "warm": warm, "gobo": _gobo(float(i.w), float(i.h), o)})
## the window itself as a slide: sashes, glazing bars, curtains. Without it the light in the haze would be a round beam from a square hole
static var _slides := {}
func _gobo(ww: float, hh: float, o: Dictionary) -> Texture2D:
	var cur: String = o.get("curtain", ""); var li: Array = o.get("lights", [2, 1]); var k := "%.2f|%.2f|%s|%s" % [ww, hh, cur, li]; if _slides.has(k): return _slides[k]
	var size := Vector2(ww * 0.86, hh * 0.92); var half := tan(atan(size.length() * 0.5 / 2.9) + deg_to_rad(5.0)) * 3.01; var n := 96; var im := Image.create_empty(n, n, false, Image.FORMAT_RGB8); var side: float = {"": 0.0, "one": 0.30, "sheer": 0.42, "heavy": 0.34}.get(cur, 0.0); var thru := 0.45 if cur == "sheer" else 0.06
	for y in n:
		for x in n:
			var p := Vector2((x + .5) / n * 2.0 - 1.0, 1.0 - (y + .5) / n * 2.0) * half; p.y /= 0.93; var a := smoothstep(0.03, -0.03, absf(p.x) - ww * 0.47) * smoothstep(0.03, -0.03, absf(p.y) - hh * 0.47); if a <= 0.0: continue
			var bar := smoothstep(0.012, 0.035, absf(p.y)); var nx := int(li[0]); for i in range(1, nx): bar = minf(bar, smoothstep(0.004, 0.024, absf(p.x + ww * 0.45 - ww * 0.9 * i / nx)))
			var ny := int(li[1]) * 2; for i in range(1, ny): bar = minf(bar, smoothstep(0.004, 0.024, absf(p.y + hh * 0.45 - hh * 0.9 * i / ny)))
			a *= bar; var c := smoothstep(-0.05, 0.05, absf(p.x) - ww * (0.5 - side)) if cur != "one" else smoothstep(-0.05, 0.05, -p.x - ww * (0.5 - side * 1.4)); if side > 0.0: a *= lerpf(1.0, thru, c)
			im.set_pixel(x, y, Color(a, a, a))
	im.generate_mipmaps(); var t := ImageTexture.create_from_image(im); _slides[k] = t; return t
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
		elif w.lit:      # well back from the glass, so sashes and curtains cut shafts of the right size instead of throwing bars across the room
			var back: Vector3 = s.x.basis.z; l.global_transform = Transform3D(Basis.IDENTITY, s.x.origin + back * 2.8 + Vector3.UP * 1.1).looking_at(s.x.origin - Vector3.UP * 0.1); l.spot_range = 3.1 + _deep(s); l.spot_angle = minf(rad_to_deg(atan(s.size.length() * 0.5 / 2.9)) + 5.0, _tight(s)); l.light_size = 0.0; l.shadow_blur = 3.5; l.light_projector = s.gobo; l.light_volumetric_fog_energy = 0.40 + 0.75 * float(s.warm)
		else: l.global_transform = Transform3D(s.x.basis.rotated(s.x.basis.x.normalized(), -0.16), s.x.origin + s.x.basis.z * 0.55); l.spot_angle = clampf(rad_to_deg(atan(maxf(s.size.x, s.size.y) * 0.5 / 0.55)) + 8.0, 50.0, 74.0); l.light_size = 0.28 if Settings.v.tier == "high" else 0.0
		l.light_energy = 0.0 if w.is_inside_tree() and Time.get_ticks_msec() > 9000 else s.e; l.set_meta("to", s.e); l.visible = true; held[i] = l
## how far into the house this window looks: the dust behind the first wall is not lit by it
func _deep(s: Dictionary) -> float:
	if s.has("deep"): return s.deep
	var o: Vector3 = s.p + s.n * 0.35; var far := 1.5; var sp := w.get_world_3d().direct_space_state
	for a in [-0.35, 0.0, 0.35]: var h := sp.intersect_ray(PhysicsRayQueryParameters3D.create(o, o + (s.n as Vector3).rotated(Vector3.UP, a) * 8.0, 1)); far = maxf(far, (o.distance_to(h.position) if h else 8.0) * cos(a))
	s["deep"] = far; return far
## Haze takes only a soft shadow: a beam brushing a side wall would glow in the room behind it, whatever stands between. So the cone
## (its tip is 2.9 m outside the glass) is kept narrow enough to clear the walls either side of the window all the way in.
func _tight(s: Dictionary) -> float:
	if s.has("tight"): return s.tight
	var sp := w.get_world_3d().direct_space_state; var sd: Vector3 = (s.n as Vector3).cross(Vector3.UP).normalized(); var best := 1.0; var q := 0.3; var far := _deep(s)
	while q < far:
		var o: Vector3 = s.p + s.n * q
		for g in [-1.0, 1.0]: var h := sp.intersect_ray(PhysicsRayQueryParameters3D.create(o, o + sd * g * 3.0, 1)); if h: best = minf(best, o.distance_to(h.position) / (2.9 + q))
		q += 0.45
	s["tight"] = maxf(rad_to_deg(atan(best)), 7.0); return s.tight
## Ultra gets true rectangles; the rest a wide soft spot set just outside the glass, at about a fifth of the cost
func _free_light(cap: int) -> Light3D:
	var area: bool = Settings.tier().area and not w.lit
	for l in pool.duplicate(): if (l is AreaLight3D) != area and not l.visible: pool.erase(l); l.queue_free()
	for l in pool: if not l.visible and (l is AreaLight3D) == area: return l
	if pool.size() >= cap + 4: return null
	var l: Light3D
	if area: var q := AreaLight3D.new(); q.area_range = 7.5; q.area_attenuation = 1.0; q.area_normalize_energy = false; l = q
	else: var q := SpotLight3D.new(); q.spot_range = 8.5; q.spot_attenuation = 0.9; q.spot_angle_attenuation = 0.55; q.shadow_blur = 2.6; l = q
	l.shadow_enabled = true; l.light_bake_mode = Light3D.BAKE_DISABLED; l.light_specular = 0.6; l.shadow_bias = 0.04; l.shadow_normal_bias = 1.2; l.light_volumetric_fog_energy = 0.5; if w.lit: l.light_cull_mask = DustAir.LAYER; l.light_specular = 0.0; l.light_volumetric_fog_energy = 1.1      # the room already has this light; here it only shows up in the dust
	add_child(l); pool.append(l); return l
