class_name WeakFloor
extends Node3D
## A rotten bay. It carries `cap` kilograms in calm use; going over, running or landing builds stress until it lets go.
var id := ""
var q: Array
var cap := 95.0
var y := 0.0
var b: StageBuilder
var room := {}
var stress := 0.0
var broken := false
var top: MeshInstance3D
var body: StaticBody3D
var last_creak := 0.0
var dust: GPUParticles3D
func setup(builder: StageBuilder, d: Dictionary, r: Dictionary) -> void:
	b = builder; id = d.get("id", str(name)); q = d.rect; cap = float(d.cap); room = r; y = r.y; var g := Geo.new(); var m := b.floor_mat(r); var N := 7; var sag := 0.055
	for i in N: for j in N:     # a visible dish in the boards is the tell
		var ps := []; var uv := []; var cl := []
		for c in [[0, 0], [1, 0], [1, 1], [0, 1]]: var u: float = (i + c[0]) / float(N); var v: float = (j + c[1]) / float(N); var p := Vector2(lerpf(q[0], q[2], u), lerpf(q[1], q[3], v)); var k := sin(u * PI) * sin(v * PI); ps.append(Vector3(p.x, y - sag * k, p.y)); uv.append(p); cl.append(Color(k * 1.15, 0, 0))
		var n: Vector3 = (ps[1] - ps[0]).cross(ps[2] - ps[0]).normalized(); if n.y < 0: n = -n
		g.quad(m, ps, n, uv, [], cl)
	top = g.commit(self, "boards"); body = top.get_child(0); var up := Geo.new(); var under: Array = []; for rid in b.rooms: var rr: Dictionary = b.rooms[rid]; if absf(rr.y + rr.h - (y - StageBuilder.SLAB)) < 0.35 and rr.def.has("rect"): under.append(rr)
	var cy := y - StageBuilder.SLAB; var cm: Material = Mats.get_mat("wood_old"); for rr in under: if Geometry2D.is_point_in_polygon(Vector2((q[0] + q[2]) * .5, (q[1] + q[3]) * .5), rr.poly): cm = b.wall_mat(rr, true) if not rr.st.get("beams", false) else cm; cy = rr.y + rr.h
	var qv := [Vector2(q[0], q[1]), Vector2(q[2], q[1]), Vector2(q[2], q[3]), Vector2(q[0], q[3])]; var pv := []; for v in qv: pv.append(Vector3(v.x, cy, v.y))
	up.quad(cm, pv, Vector3.DOWN, qv, [Vector2(0, .8), Vector2(0, .8), Vector2(0, .8), Vector2(0, .8)], [], false); var cl := up.commit(top, "ceiling", false); cl.gi_mode = 1
	World.register("weak_" + id, self)
	dust = GPUParticles3D.new(); dust.amount = 60; dust.lifetime = 2.6; dust.one_shot = true; dust.emitting = false; dust.explosiveness = 0.8; var pm := ParticleProcessMaterial.new(); pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX; pm.emission_box_extents = Vector3((q[2] - q[0]) * .5, .05, (q[3] - q[1]) * .5); pm.gravity = Vector3(0, -0.7, 0); pm.initial_velocity_max = 0.4; pm.scale_min = 0.5; pm.scale_max = 1.6; dust.process_material = pm; var dm := QuadMesh.new(); dm.size = Vector2(.22, .22); var mt := StandardMaterial3D.new(); mt.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA; mt.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES; mt.albedo_color = Color(.62, .58, .50, .10); var gt := GradientTexture2D.new(); gt.fill = GradientTexture2D.FILL_RADIAL; gt.fill_from = Vector2(.5, .5); gt.fill_to = Vector2(.5, .0); var gr := Gradient.new(); gr.set_color(0, Color(1, 1, 1, 1)); gr.set_color(1, Color(1, 1, 1, 0)); gt.gradient = gr; mt.albedo_texture = gt; dm.material = mt; dust.draw_pass_1 = dm; dust.position = Vector3((q[0] + q[2]) * .5, y - StageBuilder.SLAB - .05, (q[1] + q[3]) * .5); add_child(dust)
func inside(p: Vector3) -> bool: return not broken and p.x > q[0] and p.x < q[2] and p.z > q[1] and p.z < q[3] and p.y > y - 0.3 and p.y < y + 0.5
## fraction of capacity a person is using here; joists every 0.4 m near the rim carry more
func use_of(p: Player, k: float) -> float: var e := minf(minf(p.global_position.x - q[0], q[2] - p.global_position.x), minf(p.global_position.z - q[1], q[3] - p.global_position.z)); return p.load_kg() * k / (cap * (1.35 if e < 0.18 else 1.0))
func step(p: Player, k: float) -> void:
	if not inside(p.global_position): return
	var u := use_of(p, k); World.event("sound", {"n": "creak", "p": p.global_position, "db": lerpf(-13.0, 0.0, clampf(u, 0, 1))}); if p.local and u > 0.75: p.inp.rumble(0.2 * u, 0.1, 0.12)
	if u > 0.98: World.act("weak_" + id, "stress", {"d": clampf((u - 0.98) * 0.9 + 0.10, 0.0, 1.2)}, p.pid)
func _physics_process(dt: float) -> void:
	if broken or not b: return
	var tot := 0.0; var w: Node = get_viewport().get_tree().get_first_node_in_group("session"); if w == null: return
	for p in w.players.values(): if inside(p.global_position) and p.is_on_floor(): tot += p.load_kg() * (0.72 if p.stance == "crawl" else 1.0)
	if tot > cap and World.is_host():
		stress += dt * (tot / cap - 1.0) * 1.1
		if stress > 1.0: World.host_patch("weak_" + id, {"broken": true})
	elif tot <= 0.0: stress = move_toward(stress, 0.0, dt * 0.04)
	if tot > cap * 0.94: last_creak -= dt; top.position.y = -0.02 * clampf(tot / cap, 0, 1.4) + randf_range(-.002, .002) * clampf(stress, 0, 1)
	if tot > cap * 0.94 and last_creak < 0.0: last_creak = randf_range(1.0, 2.0); World.event("sound", {"n": "strain", "p": global_position + Vector3(q[0], y, q[1]), "db": lerpf(-14, 0, clampf(stress, 0, 1))}); dust.restart()
func handle(a: String, args: Dictionary, _pid: int) -> Dictionary:
	if a != "stress" or broken: return {}
	stress += float(args.d); return {"broken": true} if stress > 1.0 else {"s": stress}
func apply_state(s: Dictionary, _patch: Dictionary, instant: bool) -> void:
	if not s.get("broken", false) or broken: return
	broken = true; top.visible = false; body.collision_layer = 0; var n := Node3D.new(); add_child(n); var g := Geo.new(); b.collapse_dressing(g, n, q, y, true); g.commit(n, "edge")
	if instant: return
	Sfx.at("floor_break", Vector3((q[0] + q[2]) * .5, y, (q[1] + q[3]) * .5), 3.0); dust.amount = 200; dust.restart()
	for i in 9: var p := RigidBody3D.new(); p.collision_layer = 0; p.collision_mask = 1; p.mass = 1.5; var m := Kit.inst("plank_broken_%d" % (i % 3)); p.add_child(m); var c := CollisionShape3D.new(); var bx := BoxShape3D.new(); bx.size = Vector3(.8, .03, .13); c.shape = bx; p.add_child(c); add_child(p); p.global_position = Vector3(randf_range(q[0], q[2]), y - .2, randf_range(q[1], q[3])); p.rotation = Vector3(randf() * .6, randf() * TAU, randf() * .6); p.angular_velocity = Vector3(randf() * 3, 0, randf() * 3)
