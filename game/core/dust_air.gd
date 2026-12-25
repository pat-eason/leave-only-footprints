class_name DustAir
extends Node3D
## The air in an abandoned house. Motes hang in it and only show where light falls; walking, doors, dropped floors and dragged furniture
## push them about and raise more, and the haze those leave thickens the light shafts until it settles.
const LAYER := 1 << 8       # windows shine on this layer alone when the room's own light is traced
const COUNT := {"low": 1200, "medium": 3000, "high": 6000, "ultra": 10000}
static var _noise: NoiseTexture3D
var w: StageWorld
var parts := {}             # camera -> GPUParticles3D
var haze: FogVolume
var puffs := []             # {n, t, d, k, v}
var q := []                 # {p, v, r, k, t}
var step := {}              # pid -> distance since the last footfall
var was := {}               # pid -> last position
func build(world: StageWorld) -> void:
	w = world; if DisplayServer.get_name() == "headless": set_process(false); return
	if _noise == null: var f := FastNoiseLite.new(); f.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH; f.frequency = 0.045; f.fractal_octaves = 3; _noise = NoiseTexture3D.new(); _noise.width = 48; _noise.height = 48; _noise.depth = 48; _noise.seamless = true; _noise.noise = f
	if Settings.tier().fogvol:
		haze = FogVolume.new(); haze.shape = RenderingServer.FOG_VOLUME_SHAPE_BOX; haze.size = Vector3(16, 6, 16); haze.material = _mat(false, float(w.def.get("light", {}).get("haze", 0.022))); add_child(haze)
		for i in 8: var n := FogVolume.new(); n.shape = RenderingServer.FOG_VOLUME_SHAPE_ELLIPSOID; n.material = _mat(true, 0.0); n.visible = false; add_child(n); puffs.append({"n": n, "t": 99.0, "d": 1.0, "k": 0.0, "v": Vector3.ZERO, "r": 1.0})
func _mat(p: bool, d: float) -> ShaderMaterial: var m := ShaderMaterial.new(); m.shader = load("res://shaders/haze.gdshader"); m.set_shader_parameter("noise", _noise); m.set_shader_parameter("puff", 1.0 if p else 0.0); m.set_shader_parameter("density", d); m.set_shader_parameter("seed", Vector3(randf(), randf(), randf())); return m
func _field(c: Camera3D) -> GPUParticles3D:
	var g := GPUParticles3D.new(); var pm := ShaderMaterial.new(); pm.shader = load("res://shaders/motes_move.gdshader"); pm.set_shader_parameter("eye", c.global_position); g.amount = COUNT.get(Settings.v.tier, 1600); g.lifetime = 600.0; g.explosiveness = 1.0; g.fixed_fps = 0; g.interpolate = false; g.local_coords = false; g.process_material = pm
	var m := QuadMesh.new(); m.size = Vector2(2, 2); var mt := ShaderMaterial.new(); mt.shader = load("res://shaders/motes.gdshader"); mt.set_shader_parameter("gain", float(w.def.get("light", {}).get("motes", 1.6))); m.material = mt; g.draw_pass_1 = m; g.layers = LAYER | (1 << (16 + parts.size())); g.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; g.custom_aabb = AABB(Vector3.ONE * -400, Vector3.ONE * 800); g.gi_mode = GeometryInstance3D.GI_MODE_DISABLED; add_child(g); return g
## v = which way and how fast, r = how wide, k = how much dust it lifts (1 is a slammed door)
func stir(p: Vector3, v: Vector3, r := 0.5, k := 0.5) -> void:
	q.append({"p": p, "v": v, "r": r, "k": k, "t": 0.0}); if q.size() > 40: q.pop_front()
	if k < 0.12 or puffs.is_empty() or w.water_depth(p) > 0.02: return
	var best: Dictionary = puffs[0]
	for u in puffs:
		if u.t < u.d * 0.6 and u.n.global_position.distance_to(p) < 0.5: u.k = minf(u.k + k * 0.35, 1.4); u.t = minf(u.t, u.d * 0.3); return
		if u.t / u.d > best.t / best.d: best = u
	best.n.global_position = p + Vector3.UP * 0.12; best.t = 0.0; best.d = lerpf(5.0, 16.0, clampf(k, 0, 1)); best.k = k; best.v = v * 0.22 + Vector3.UP * 0.05; best.r = r; best.n.visible = true
func _process(dt: float) -> void:
	for p: Player in w.players():
		if not is_instance_valid(p) or not p.is_inside_tree(): continue
		var at := p.global_position; var v: Vector3 = (at - was.get(p.pid, at)) / maxf(dt, 0.001); was[p.pid] = at; if v.length() > 8.0: continue
		if v.length() > 0.15:
			q.append({"p": at + Vector3.UP * p.eye * 0.62, "v": v * 0.75, "r": 0.62, "k": 0.10, "t": 0.05, "once": true}); step[p.pid] = float(step.get(p.pid, 0.0)) + v.length() * dt
			if step[p.pid] > 0.68: step[p.pid] = 0.0; if p.room != "": stir(at + Vector3.UP * 0.08, Vector3(v.x * 0.30, 0.22, v.z * 0.30), 0.42, 0.10 + 0.13 * clampf(v.length() - 0.8, 0.0, 2.0))
	var c := get_viewport().get_camera_3d(); var cams := {}
	for p: Player in w.players(): if p.local and p.cam: cams[p.cam] = true
	if cams.is_empty() and c: cams[c] = true
	for k in parts.keys(): if not is_instance_valid(k) or not cams.has(k): parts[k].queue_free(); parts.erase(k)
	var ps := PackedVector4Array(); var vs := PackedVector4Array()
	for s in q.slice(maxi(0, q.size() - 16)): var f: float = 1.0 if s.has("once") else exp(-s.t * 1.8); var sv: Vector3 = s.v * f; ps.append(Vector4(s.p.x, s.p.y, s.p.z, s.r * (1.0 + s.t * 0.7))); vs.append(Vector4(sv.x, sv.y, sv.z, s.k * f))
	var n := ps.size(); ps.resize(16); vs.resize(16)
	for s in q: s.t += dt; if not s.has("once"): s.p += s.v * dt * exp(-s.t * 1.8)
	q = q.filter(func(s): return not s.has("once") and s.t < 2.5)
	for k: Camera3D in cams:
		if not parts.has(k): parts[k] = _field(k)
		var f := k.global_position - k.global_basis.z * 1.6; var m: ShaderMaterial = parts[k].process_material; m.set_shader_parameter("eye", f); m.set_shader_parameter("stir_at", ps); m.set_shader_parameter("stir_by", vs); m.set_shader_parameter("stirs", n)
	var web: ShaderMaterial = Mats.get_mat("web"); web.set_shader_parameter("stir_at", ps); web.set_shader_parameter("stir_by", vs); web.set_shader_parameter("stirs", n)
	if haze and c: haze.global_position = c.global_position.snapped(Vector3.ONE * 0.5)
	for u in puffs:
		if not u.n.visible: continue
		u.t += dt; var a: float = u.t / u.d; if a >= 1.0: u.n.visible = false; continue
		var r: float = u.r * (1.3 + 2.6 * (1.0 - exp(-a * 2.6))); u.n.size = Vector3(r * 2, r * 1.5, r * 2); u.n.global_position += u.v * dt * exp(-u.t * 0.9); var m: ShaderMaterial = u.n.material; m.set_shader_parameter("age", a); m.set_shader_parameter("density", u.k * 0.42 * smoothstep(0.0, 0.05, a) * pow(1.0 - a, 1.6) / (1.0 + a * 2.0))
