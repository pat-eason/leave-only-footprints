class_name Flood
extends MeshInstance3D
## Standing water. A height field runs on the graphics card (about 5 cm a cell, walls reflect it); anything that moves through it leaves a wake,
## parts the dust lying on top and carries the floating litter along.
const CELL := 0.05
var w: StageWorld
var rect := Rect2()
var n := Vector2i()
var live := false
var tex: Texture2DRD
var mat: ShaderMaterial
var rd: RenderingDevice
var sh: RID; var pipe: RID; var im := [RID(), RID()]; var mask: RID; var buf: RID; var sets := [RID(), RID()]
var q := []            # [x, z, radius m, push, vx, vz]
var was := {}
var acc := 0.0
var bits: MultiMeshInstance3D
var bit := []          # {p, v, a, s}
var drops: Array[GPUParticles3D] = []
func build(world: StageWorld, r: Array, open_at: Callable) -> void:
	w = world; name = "Water"; rect = Rect2(r[0], r[1], r[2] - r[0], r[3] - r[1]); n = Vector2i((rect.size / CELL).ceil()); mat = Mats.get_mat("water"); material_override = mat; gi_mode = GeometryInstance3D.GI_MODE_DYNAMIC; cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; extra_cull_margin = 0.3
	var img := Image.create_empty(n.x, n.y, false, Image.FORMAT_R8); for y in n.y: for x in n.x: if open_at.call(rect.position + Vector2(x + .5, y + .5) * CELL): img.set_pixel(x, y, Color.WHITE)
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES); var g := 0.125; var nx := ceili(rect.size.x / g); var nz := ceili(rect.size.y / g); st.set_normal(Vector3.UP)
	for i in nx: for j in nz:
		var c := rect.position + Vector2(i + .5, j + .5) * g; var any := false
		for o in [Vector2(-.1, -.1), Vector2(.1, -.1), Vector2(.1, .1), Vector2(-.1, .1)]: any = any or open_at.call(c + o)
		if not any: continue
		var a := rect.position + Vector2(i, j) * g; for v in [[0, 0], [1, 0], [1, 1], [0, 0], [1, 1], [0, 1]]: st.set_normal(Vector3.UP); st.add_vertex(Vector3(a.x + v[0] * g, 0, a.y + v[1] * g))
	st.index(); mesh = st.commit(); mat.set_shader_parameter("rect", Vector4(rect.position.x, rect.position.y, n.x * CELL, n.y * CELL)); mat.set_shader_parameter("cell", CELL); mat.set_shader_parameter("live", 0.0)
	if DisplayServer.get_name() == "headless": return
	_litter(open_at); RenderingServer.call_on_render_thread(_gpu.bind(img))
func _gpu(img: Image) -> void:
	rd = RenderingServer.get_rendering_device(); if rd == null: return
	var spv: RDShaderSPIRV = load("res://shaders/ripple.glsl").get_spirv(); if spv.compile_error_compute != "": push_error(spv.compile_error_compute); return
	sh = rd.shader_create_from_spirv(spv); pipe = rd.compute_pipeline_create(sh); var f := RDTextureFormat.new(); f.width = n.x; f.height = n.y; f.format = RenderingDevice.DATA_FORMAT_R16G16B16A16_SFLOAT; f.usage_bits = RenderingDevice.TEXTURE_USAGE_STORAGE_BIT | RenderingDevice.TEXTURE_USAGE_SAMPLING_BIT | RenderingDevice.TEXTURE_USAGE_CAN_UPDATE_BIT | RenderingDevice.TEXTURE_USAGE_CAN_COPY_TO_BIT
	var start := Image.create_empty(n.x, n.y, false, Image.FORMAT_RGBAH); start.fill(Color(0, 0, 0.8, 0)); for i in 2: im[i] = rd.texture_create(f, RDTextureView.new(), [start.get_data()])
	var fm := RDTextureFormat.new(); fm.width = n.x; fm.height = n.y; fm.format = RenderingDevice.DATA_FORMAT_R8_UNORM; fm.usage_bits = RenderingDevice.TEXTURE_USAGE_STORAGE_BIT | RenderingDevice.TEXTURE_USAGE_CAN_UPDATE_BIT; mask = rd.texture_create(fm, RDTextureView.new(), [img.get_data()]); buf = rd.storage_buffer_create(32 * 16)
	for i in 2:
		var us := []; for k in 3: var u := RDUniform.new(); u.uniform_type = RenderingDevice.UNIFORM_TYPE_IMAGE; u.binding = k; u.add_id([im[i], im[1 - i], mask][k]); us.append(u)
		var ub := RDUniform.new(); ub.uniform_type = RenderingDevice.UNIFORM_TYPE_STORAGE_BUFFER; ub.binding = 3; ub.add_id(buf); us.append(ub); sets[i] = rd.uniform_set_create(us, sh, 0)
	_ready_gpu.call_deferred()
func _ready_gpu() -> void: tex = Texture2DRD.new(); tex.texture_rd_rid = im[0]; mat.set_shader_parameter("waves", tex); mat.set_shader_parameter("live", 1.0); live = true
func _exit_tree() -> void:
	if not live: return
	live = false; tex.texture_rd_rid = RID(); mat.set_shader_parameter("live", 0.0); var all := [sets[0], sets[1], pipe, sh, im[0], im[1], mask, buf]; var d := rd
	RenderingServer.call_on_render_thread(func() -> void: for r in all: if r.is_valid(): d.free_rid(r))
func _step(b: PackedByteArray, count: int, times: int, dt: float) -> void:
	if not pipe.is_valid(): return
	rd.buffer_update(buf, 0, b.size(), b); var cl := rd.compute_list_begin(); rd.compute_list_bind_compute_pipeline(cl, pipe); var c := 1.15
	var pc := PackedFloat32Array([minf(pow(c * dt / CELL, 2.0), 0.24), 0.9955, dt, count]).to_byte_array()
	for i in times * 2: rd.compute_list_bind_uniform_set(cl, sets[i % 2], 0); rd.compute_list_set_push_constant(cl, pc, pc.size()); rd.compute_list_dispatch(cl, ceili(n.x / 8.0), ceili(n.y / 8.0), 1); rd.compute_list_add_barrier(cl)
	rd.compute_list_end()
## push > 0 lifts the water, < 0 presses it down; v is the way the thing is going
func poke(p: Vector3, r: float, push: float, v := Vector3.ZERO) -> void: if q.size() < 16: q.append([p.x, p.z, r, push, v.x, v.z])
func splash(p: Vector3, k: float) -> void:
	poke(p, 0.16, -2.4 * k); World.event("sound", {"n": "wade", "p": p, "db": lerpf(-16.0, -2.0, clampf(k, 0, 1)), "pitch": lerpf(1.25, 0.85, clampf(k, 0, 1))}); _fling(p, k)
func _fling(p: Vector3, k: float) -> void:
	if DisplayServer.get_name() == "headless": return
	var g: GPUParticles3D = null
	for d in drops: if not d.emitting: g = d
	if g == null:
		if drops.size() > 5: return
		g = GPUParticles3D.new(); g.amount = 34; g.lifetime = 0.7; g.one_shot = true; g.explosiveness = 0.92; var pm := ParticleProcessMaterial.new(); pm.direction = Vector3.UP; pm.spread = 52.0; pm.initial_velocity_min = 0.5; pm.initial_velocity_max = 2.2; pm.gravity = Vector3(0, -9.8, 0); pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_RING; pm.emission_ring_axis = Vector3.UP; pm.emission_ring_radius = 0.15; pm.emission_ring_inner_radius = 0.06; pm.emission_ring_height = 0.01; pm.scale_min = 0.4; pm.scale_max = 1.3; g.process_material = pm
		var m := SphereMesh.new(); m.radius = 0.0045; m.height = 0.013; m.radial_segments = 6; m.rings = 3; var mt := StandardMaterial3D.new(); mt.albedo_color = Color(0.62, 0.60, 0.55, 0.5); mt.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA; mt.roughness = 0.05; mt.metallic_specular = 0.8; m.material = mt; g.draw_pass_1 = m; g.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; g.top_level = true; add_child(g); drops.append(g)
	g.global_position = Vector3(p.x, w.water_y + 0.01, p.z); g.amount_ratio = clampf(k, 0.2, 1.0); g.restart()
# ---------------------------------------------------------------- leaves, lath and plaster that float
func _enter_tree() -> void: layers = 1 | 0x1E      # the faint light that keeps people from being cut-outs shows the waves they make as well
func _by_wall(open_at: Callable, p: Vector2) -> bool:
	for a in 8: if not open_at.call(p + Vector2.from_angle(a * TAU / 8.0) * 0.32): return true
	return false
func _litter(open_at: Callable) -> void:
	var rng := RandomNumberGenerator.new(); rng.seed = 5
	# leaves blown down the bulkhead, lath and plaster scum from the ceiling: most of it has drifted to the edges
	for kind in [["leaf", 150, 0.30, 0.55, 0.002], ["lath_stick", 16, 0.7, 1.1, -0.004], ["chip_1", 90, 0.5, 1.2, 0.001], ["flake_0", 120, 0.35, 0.9, 0.001]]:
		if not Kit.has(kind[0]): continue
		var mine := []; var tries := 0
		while mine.size() < int(kind[1]) and tries < 6000:
			tries += 1; var p := rect.position + Vector2(rng.randf(), rng.randf()) * rect.size; if not open_at.call(p) or rng.randf() > 0.16 and not _by_wall(open_at, p): continue
			mine.append({"p": p, "v": Vector2.ZERO, "a": rng.randf() * TAU, "s": rng.randf_range(kind[2], kind[3]), "y": float(kind[4]), "i": mine.size()})
		var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.mesh = Kit.mesh(kind[0]); mm.instance_count = mine.size(); bits = MultiMeshInstance3D.new(); bits.multimesh = mm; bits.physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF; bits.name = kind[0]; bits.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; bits.gi_mode = GeometryInstance3D.GI_MODE_DYNAMIC; bits.set_meta("open", open_at); add_child(bits)
		for b in mine: b["mm"] = mm; mm.set_instance_transform(b.i, _lie(b, 0.0))
		bit.append_array(mine)
func _lie(b: Dictionary, tip: float) -> Transform3D: return Transform3D((Basis(Vector3.UP, b.a) * Basis(Vector3.RIGHT, tip)).scaled(Vector3(b.s, b.s * 0.35, b.s)), Vector3(b.p.x, b.y, b.p.y))
## A beam that meets water is thrown back up: a mirrored lamp under the surface, broken into ripples, stronger the flatter the beam comes in
var thrown := {}
func _throw(p: Player) -> void:
	var src: SpotLight3D = p.torch if p.torch and p.torch.visible else p.lamp if p.lamp and p.lamp.visible else null; var l: SpotLight3D = thrown.get(p.pid); var k := 0.0
	if src:
		var o := src.global_position; var d := -src.global_basis.z; var up := o.y - w.water_y
		if up > 0.02 and d.y < 0.12 and w.water_depth(Vector3(o.x, w.water_y - 0.05, o.z)) > 0.0:
			var a := minf(d.y - 0.06, -0.04); var reach := up / -a; k = clampf(1.0 - reach / 7.0, 0.0, 1.0) * (0.05 + 0.95 * pow(1.0 - clampf(-a, 0.0, 1.0), 5.0)) * smoothstep(0.12, -0.02, d.y)
			if k > 0.002:
				if l == null: l = SpotLight3D.new(); l.name = "Thrown"; l.shadow_enabled = false; l.light_specular = 0.0; l.light_volumetric_fog_energy = 0.0; l.light_projector = load("res://assets/generated/caustic.png"); l.light_bake_mode = Light3D.BAKE_DISABLED; add_child(l); thrown[p.pid] = l
				var t := Time.get_ticks_msec() * 0.001; var f := Vector3(d.x, -a, d.z).normalized(); l.global_transform = Transform3D(Basis.looking_at(f.rotated(Vector3.UP, sin(t * 0.7) * 0.02), Vector3.UP), Vector3(o.x, w.water_y - up, o.z)); l.rotate_object_local(Vector3.BACK, sin(t * 0.23) * 0.5 + sin(t * 1.1) * 0.03)
				l.spot_angle = clampf(src.spot_angle * 0.95 + sin(t * 1.7) * 0.6, 10.0, 60.0); l.spot_range = src.spot_range * 0.7; l.spot_attenuation = src.spot_attenuation; l.light_color = src.light_color * Color(1.0, 0.97, 0.88); l.light_energy = src.light_energy * minf(k, 0.10) * 1.5
	if l: l.visible = k > 0.002
## what a body does to the water besides pushing through it: turning, sinking and rising, shifting its weight, kicking up spray, and running with water afterwards
var st := {}
func _body(p: Player, at: Vector3, v: Vector3, d: float, dt: float) -> void:
	var o: Dictionary = st.get_or_add(p.pid, {"yaw": p.yaw, "eye": p.eye, "spray": 0.0, "foot": 0, "wet": 0.0, "t": 0.0}); var s := Vector2(v.x, v.z).length(); var side := p.rig.global_basis.x if p.rig else Vector3.RIGHT
	var turn: float = clampf(angle_difference(o.yaw, p.yaw) / maxf(dt, .001), -6.0, 6.0); var sink: float = clampf((p.eye - o.eye) / maxf(dt, .001), -3.0, 3.0); o.yaw = p.yaw; o.eye = p.eye; o.wet = maxf(o.wet, minf(d, 1.2)); o.t += dt
	if absf(turn) > .5: for k in [-1.0, 1.0]: var a: Vector3 = side * .20 * k; poke(at + a, .11, -.10 * absf(turn), Vector3(-a.z, 0, a.x).normalized() * turn * -.16)
	if absf(sink) > .15 and d > .25: poke(at, .26, sink * .9)
	if s < .08 and d > .3 and o.t > 1.7: o.t = randf() * .7; poke(at + side * randf_range(-.15, .15), .20, -.55)      # nobody stands quite still
	if d <= .45 and s > .08:      # shin deep it is the feet that count, one and then the other
		o.foot = int(fmod(Time.get_ticks_msec() * .001 * (1.2 + s * .8), 2.0)); var f := at + side * (.12 if o.foot else -.12); movers_add.append([Vector2(f.x, f.z), Vector2(v.x, v.z), .22]); poke(f, .10, -.9 * minf(s, 1.6), v * 1.5)
	o.spray -= dt * s
	if s > .9 and o.spray < 0.0: o.spray = randf_range(.30, .55); _fling(at + Vector3(v.x, 0, v.z).normalized() * .22 + side * randf_range(-.2, .2), clampf((s - .6) * .30, .1, .55))
var movers_add := []
## out of the water, it runs off your clothes: into the flood while you stand over it, on to the floor after
func _drip(p: Player, d: float, dt: float) -> void:
	var o: Dictionary = st.get(p.pid, {}); if o.is_empty() or o.wet <= .05: return
	if d < o.wet - .08: o.wet -= dt * (.05 + .06 * o.wet)
	else: return
	if randf() < dt * 16.0 * o.wet:
		var at := p.global_position + Vector3(randfn(0, .16), 0, randfn(0, .16))
		if d > .02: poke(at, .05, -1.2)
		elif w.drips: w.drips.hit(at, .5)
		if randf() < .2: Sfx.at("drip", at, -20.0, 1.3)
func _process(dt: float) -> void:
	if not visible: return
	var y := w.water_y; var movers := []; movers_add.clear()
	for p: Player in w.players():
		if not is_instance_valid(p) or not p.is_inside_tree(): continue
		_throw(p); var at := p.global_position; var v: Vector3 = (at - was.get(p.pid, at)) / maxf(dt, 0.001); was[p.pid] = at; var d := w.water_depth(at); _drip(p, d, dt); if d < 0.03 or v.length() > 8.0: continue
		_body(p, at, v, d, dt)
		var s := Vector2(v.x, v.z).length(); if s > 0.08 and d > 0.45: movers.append([Vector2(at.x, at.z), Vector2(v.x, v.z), 0.34]); poke(at, lerpf(0.13, 0.24, clampf(d, 0, 1)), -0.35 * minf(s, 1.5) + sin(Time.get_ticks_msec() * 0.011) * 0.22 * minf(s, 1.0), v)
	movers.append_array(movers_add)
	for l: Loose in get_tree().get_nodes_in_group("afloat"): if l.linear_velocity.length() > 0.05: var v := l.linear_velocity; movers.append([Vector2(l.global_position.x, l.global_position.z), Vector2(v.x, v.z), 0.3]); poke(l.global_position, 0.18, clampf(v.y, -1.0, 1.0) * 1.2, v)
	if randf() < dt * 0.35 and bit.size(): var b: Dictionary = bit.pick_random(); poke(Vector3(b.p.x, y, b.p.y), 0.05, -1.4)      # a drip from the ceiling now and then
	if live:
		acc = minf(acc + dt, 0.05); var h := 1.0 / 120.0; var times := int(acc / (h * 2.0)); acc -= times * h * 2.0
		if times > 0:
			var fl := PackedFloat32Array(); for e in q: fl.append_array([(e[0] - rect.position.x) / CELL, (e[1] - rect.position.y) / CELL, e[2] / CELL, e[3], e[4], e[5], 0.0, 0.0])
			var c := q.size(); fl.resize(128); q.clear(); RenderingServer.call_on_render_thread(_step.bind(fl.to_byte_array(), c, times, h))
	if bits == null or movers.is_empty() and Engine.get_process_frames() % 3: return
	var op: Callable = bits.get_meta("open"); var T := Time.get_ticks_msec() * 0.001
	for i in bit.size():
		var b: Dictionary = bit[i]; var v: Vector2 = b.v; for m in movers: var e: Vector2 = b.p - m[0]; var L := e.length(); if L < 0.85: v += (e / maxf(L, 0.05) * 0.9 * (m[1] as Vector2).length() + m[1] * 0.5) * (1.0 - L / 0.85) * dt * 5.0
		if v.length() < 0.004 and movers.is_empty(): continue
		v *= exp(-0.8 * dt); var np: Vector2 = b.p + v * dt; if op.call(np + v.normalized() * 0.05): b.p = np
		else: v *= -0.3
		b.v = v; b.a += v.length() * dt * 2.0; b.mm.set_instance_transform(b.i, _lie(b, sin(T * 3.0 + i) * minf(v.length(), 0.25)))
