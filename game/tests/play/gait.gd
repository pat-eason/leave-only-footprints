## How people move, in numbers: feet that stay where they are put, steps to turn, a relaxed stance, and a walk with human angles. Run headless.
## A stance is the time a heel or the ball of a foot is on the floor; slide is how far it travels over the floor meanwhile.
const O := Vector3(8, 60, 60)
class Log:
	var sk: Skeleton3D
	var p: Player
	var b := {}
	var rest := {}
	var sole := 0.0
	var on := false
	var rows := []
	func bind(q: Player) -> void:
		p = q; sk = p.rig.sk; for n in ["Hips", "Spine2", "Neck", "Head", "LeftUpLeg", "LeftLeg", "LeftFoot", "LeftToeBase", "RightUpLeg", "RightLeg", "RightFoot", "RightToeBase", "LeftArm", "LeftForeArm", "LeftHand", "LeftHandMiddle1", "LeftHandMiddle2", "LeftHandMiddle3", "RightArm", "RightHand"]: b[n] = sk.find_bone(n); rest[n] = sk.get_bone_global_rest(b[n])
		for m in p.rig.model.find_children("Boots*", "MeshInstance3D", true, false): sole = minf(sole, m.mesh.get_aabb().position.y)
		sk.skeleton_updated.connect(_row)
	func _row() -> void:
		if not on: return
		var x := sk.global_transform; var r := {"t": Time.get_ticks_usec() / 1e6, "gp": p.global_position, "v": p.speed_now, "yaw": x.basis.get_euler().y}
		for n in b: r[n] = x * sk.get_bone_global_pose(b[n]).origin
		for n in ["Hips", "Spine2", "Head"]: r["r" + n] = (sk.get_bone_global_pose(b[n]).basis * rest[n].basis.inverse()).orthonormalized().get_euler(EULER_ORDER_YXZ)
		for sd in ["Left", "Right"]:
			var f: Transform3D = x * sk.get_bone_global_pose(b[sd + "Foot"]) * rest[sd + "Foot"].affine_inverse(); var t: Transform3D = x * sk.get_bone_global_pose(b[sd + "ToeBase"]) * rest[sd + "ToeBase"].affine_inverse(); var a: Vector3 = rest[sd + "Foot"].origin; var c: Vector3 = rest[sd + "ToeBase"].origin
			r[sd + "Heel"] = f * Vector3(a.x, sole, a.z - 0.06); r[sd + "Ball"] = t * Vector3(c.x, sole, c.z); r[sd + "Out"] = f.basis.z
			r[sd + "Knee"] = rad_to_deg((r[sd + "Leg"] - r[sd + "UpLeg"]).angle_to(r[sd + "Foot"] - r[sd + "Leg"]))
		rows.append(r)
static func col(R: Array, k: String) -> Array: return R.map(func(r): return r[k])
static func avg(a: Array) -> float: return a.reduce(func(m, x): return m + x, 0.0) / maxf(a.size(), 1)
static func corr(a: Array, b: Array) -> float:
	var ma := avg(a); var mb := avg(b); var ab := 0.0; var aa := 0.0; var bb := 0.0
	for i in a.size(): ab += (a[i] - ma) * (b[i] - mb); aa += pow(a[i] - ma, 2); bb += pow(b[i] - mb, 2)
	return ab / maxf(sqrt(aa * bb), 1e-6)
## every stance in a recording: [foot, slide in metres, start, end]
static func stances(R: Array) -> Array:
	var out := []
	for k in ["LeftHeel", "LeftBall", "RightHeel", "RightBall"]:
		var ys := R.map(func(r): return r[k].y); ys.sort(); var fl: float = ys[ys.size() / 20]; var box := Rect2(); var since := -1.0; var last := 0.0
		for r in R:
			var q := Vector2(r[k].x, r[k].z)
			if r[k].y < fl + 0.015 and r[k].y < r.gp.y + 0.05:
				if since < 0.0: since = r.t; box = Rect2(q, Vector2.ZERO)
				box = box.expand(q); last = r.t
			elif since >= 0.0: out.append([k, box.size.length(), since, last]); since = -1.0
		if since >= 0.0: out.append([k, box.size.length(), since, last])
	return out.filter(func(s): return s[3] - s[2] > 0.05)
static func worst(R: Array) -> float: return stances(R).reduce(func(m, s): return maxf(m, s[1]), 0.0)
static func typical(R: Array) -> float: var a := stances(R).map(func(s): return s[1]); a.sort(); return a[a.size() / 2] if a else 0.0
static func run(t) -> void:
	await t.start("ashby"); Engine.max_fps = 60; var p: Player = t.p(); p.third = true; var w: Node3D = t.ses.world; var fl := StaticBody3D.new(); fl.collision_layer = 1; var cs := CollisionShape3D.new(); cs.shape = BoxShape3D.new(); cs.shape.size = Vector3(40, 1, 40); fl.add_child(cs); w.add_child(fl); fl.global_position = O - Vector3.UP * 0.5
	var only := OS.get_environment("SEX")
	for sex in ["male", "female"]:
		if only and sex != only: continue
		print("  -- ", sex); p.dress({"look": {"sex": sex, "outfit": "jacket"}, "load": {"lamp": "", "hat": "", "face": "", "feet": "boots", "hands": "", "pack": {}}}); p.stance = "stand"; var g := Log.new(); g.bind(p); p.pitch = 0.0
		var rec := func(mv: Vector2, secs: float, pre := 1.2, run := false) -> Array:
			p.fatigue = 0.0; p.warp(O + Vector3(0, 0.02, 0) - Vector3(mv.x, 0, mv.y) * 4.0, 0.0); await t.wait(0.8); t.inp()["move"] = mv; p.inp.pad_last = false; await t.wait(0.1); t.inp()["sprint"] = run; await t.wait(pre); g.rows = []; g.on = true; await t.wait(secs); g.on = false; t.inp()["move"] = Vector2.ZERO; await t.wait(0.5); return g.rows
		# standing
		var R: Array = await rec.call(Vector2.ZERO, 6.0, 0.8); var r: Dictionary = R[R.size() / 3]; var hd: Vector3 = r.LeftHeel - r.RightHeel; var fw := Vector3(sin(r.yaw), 0, cos(r.yaw)); var sx := Vector3(cos(r.yaw), 0, -sin(r.yaw))
		var out: float = (rad_to_deg(atan2(r.LeftOut.dot(sx), r.LeftOut.dot(fw))) + rad_to_deg(atan2(-r.RightOut.dot(sx), r.RightOut.dot(fw)))) * 0.5; var curl := rad_to_deg((r.LeftHandMiddle2 - r.LeftHandMiddle1).angle_to(r.LeftHandMiddle3 - r.LeftHandMiddle2)); var knee := minf(avg(col(R, "LeftKnee")), avg(col(R, "RightKnee"))); var head := rad_to_deg(avg(R.map(func(q): return q.rHead.x)))
		print("  standing: heels %.2f m apart, %.2f m fore and aft, feet %.0f deg out, knees %.0f/%.0f, finger joint %.0f, head pitch %.0f, foot sinks %.3f m" % [absf(hd.dot(sx)), absf(hd.dot(fw)), out, avg(col(R, "LeftKnee")), avg(col(R, "RightKnee")), curl, head, r.gp.y - minf(r.LeftHeel.y, r.RightHeel.y)])
		t.check(absf(hd.dot(sx)) > 0.11 and absf(hd.dot(sx)) < 0.24 and absf(hd.dot(fw)) < 0.12, "feet under the hips"); t.check(out > 7.0 and out < 22.0, "feet turned out a little"); t.check(knee < 9.0, "knees nearly straight"); t.check(curl < 32.0, "fingers relaxed"); t.check(absf(head) < 7.0, "head level")
		var br := R.map(func(q): return q.rSpine2.x); t.check(rad_to_deg(br.max() - br.min()) > 0.4, "chest breathes (%.1f deg)" % rad_to_deg(br.max() - br.min()))
		# moving steadily
		for q in [["walk", Vector2(0, -1), 3.0], ["half stick", Vector2(0, -0.45), 4.0], ["jog", Vector2(0, -1), 2.2], ["strafe", Vector2(1, 0), 2.5], ["backward", Vector2(0, 1), 2.5], ["diagonal", Vector2(0.7, -0.7), 2.5]]:
			R = await rec.call(q[1], q[2], 1.2, q[0] == "jog"); t.inp()["sprint"] = false; var S := stances(R).filter(func(s): return s[0].ends_with("Ball")); var n := S.size(); var span: float = R[-1].t - R[0].t; var v := avg(col(R, "v")); var starts := S.map(func(s): return s[2]).filter(func(z): return z > R[0].t + 0.001); starts.sort(); n = starts.size(); var cad: float = 60.0 * (n - 1) / maxf(starts[-1] - starts[0], 0.1) if n > 1 else 0.0
			var kn: float = maxf(col(R, "LeftKnee").max(), col(R, "RightKnee").max()); var wd := avg(R.map(func(z): var e: Vector3 = z.LeftFoot - z.RightFoot; return absf(e.x * cos(z.yaw) - e.z * sin(z.yaw))))
			var th := R.map(func(z): var e: Vector3 = z.LeftLeg - z.LeftUpLeg; return atan2(e.x * sin(z.yaw) + e.z * cos(z.yaw), -e.y)); var pel := R.map(func(z): return -z.rHips.y); var chest := R.map(func(z): return -z.rSpine2.y); var lean := rad_to_deg(avg(R.map(func(z): var e: Vector3 = z.Neck - z.Hips; return atan2(e.x * sin(z.yaw) + e.z * cos(z.yaw), e.y)))); var hy := R.map(func(z): return z.Hips.y - z.gp.y)
			print("  %s: %.2f m/s, %.0f steps/min of %.2f m, slide %.1f cm typical %.1f worst, knee peak %.0f, thighs %.0f..%.0f, step width %.2f, pelvis yaw %.0f deg (with the leg %.2f), chest against pelvis %.2f, lean %.1f, hips rise %.1f cm" % [q[0], v, cad, v * 60.0 / maxf(cad, 1), typical(R) * 100, worst(R) * 100, kn, rad_to_deg(th.min()), rad_to_deg(th.max()), wd, rad_to_deg(pel.max() - pel.min()), corr(pel, th), corr(chest, pel), lean, (hy.max() - hy.min()) * 100])
			t.check(worst(R) < 0.03, "%s: feet stay put" % q[0])
			if q[0] == "walk": t.check(kn > 50.0 and kn < 72.0, "knee bends about 60 at most"); t.check(wd > 0.06 and wd < 0.14, "walks on a narrow line"); t.check(corr(pel, th) > 0.5 and corr(chest, pel) < -0.3, "hip goes with the leg, chest against it"); t.check(lean > 0.0 and lean < 6.0, "upright"); t.check(cad > 100.0 and cad < 130.0, "walking pace")
			if q[0] == "half stick": t.check(cad > 68.0 and cad < 100.0, "slow walk is shorter steps, not slow motion")
			if q[0] == "jog": t.check(cad > 140.0 and cad < 185.0, "running pace"); t.check((hy.max() - hy.min()) < 0.11, "run stays near the ground")
		# a slow machine: the feet still keep up
		Engine.max_fps = 14; R = await rec.call(Vector2(0, -1), 3.0); Engine.max_fps = 60; print("  at 14 pictures a second: slide %.1f cm worst, knee peak %.0f" % [worst(R) * 100, maxf(col(R, "LeftKnee").max(), col(R, "RightKnee").max())]); t.check(worst(R) < 0.04 and col(R, "LeftKnee").max() < 80.0, "a slow picture does not leave the feet behind")
		# on hands and knees: palms and knees stay where they are put
		p.stance = "crawl"; await t.wait(0.8); t.inp()["move"] = Vector2(0, -1); await t.wait(1.0); var mv = p.rig.mod.mv; var held4 := {}; var slid := 0.0; var hand_off := 0.0
		for i in 150:
			await t.get_tree().process_frame
			for k in 4:
				if mv.sw4[k] < 1.0: held4.erase(k); continue
				if not held4.has(k): held4[k] = mv.lock[k]
				slid = maxf(slid, held4[k].distance_to(mv.lock[k])); if k > 1: hand_off = maxf(hand_off, p.rig.mod.own_miss[k - 2])
		t.inp()["move"] = Vector2.ZERO; p.set_stance("stand"); await t.wait(0.6); print("  crawl: planted hands and knees slide %.1f cm, palms miss their place by %.1f cm at most" % [slid * 100, hand_off * 100]); t.check(slid < 0.01 and hand_off < 0.05, "crawls on planted hands and knees")
		# starting, stopping, turning
		p.warp(O + Vector3(0, 0.02, 3), 0.0); await t.wait(1.0); g.rows = []; g.on = true; t.inp()["move"] = Vector2(0, -1); await t.wait(1.2); g.on = false; var a := worst(g.rows); await t.wait(0.3); g.rows = []; g.on = true; t.inp()["move"] = Vector2.ZERO; await t.wait(1.4); g.on = false; var b := worst(g.rows); r = g.rows[-1]; hd = r.LeftHeel - r.RightHeel
		print("  start slides %.1f cm, stop %.1f cm, ends with the feet %.2f m apart" % [a * 100, b * 100, hd.length()]); t.check(a < 0.06 and b < 0.06, "starts and stops on planted feet"); t.check(hd.length() < 0.30, "stop finishes the step")
		p.yaw = deg_to_rad(38.0); g.rows = []; g.on = true; await t.wait(1.0); var held: float = absf(rad_to_deg(wrapf(g.rows[-1].yaw + g.rows[-1].rHips.y - g.rows[0].yaw - g.rows[0].rHips.y, -PI, PI))); p.yaw = deg_to_rad(95.0); g.rows = []; await t.wait(1.8); g.on = false; var S := stances(g.rows).filter(func(s): return s[0].ends_with("Ball")); var now := rad_to_deg(wrapf(g.rows[-1].yaw + g.rows[-1].rHips.y - PI, -PI, PI))
		print("  turn: hips moved %.0f deg for a 38 degree look, then to %.0f of 95, %d footfalls, slide %.1f cm" % [held, now, S.size(), worst(g.rows) * 100]); t.check(held < 6.0, "a glance does not turn the feet"); t.check(absf(now - 95.0) < 25.0 and S.size() >= 2, "turns by stepping"); t.check(worst(g.rows) < 0.03, "no skating on the spot")
		p.yaw = 0.0; await t.wait(1.0)
		if sex == "male":
			var c1 := INF
			for k in 8:
				var u := Time.get_ticks_usec(); for i in 60: p.rig.mod._process_modification_with_delta(0.016)
				c1 = minf(c1, (Time.get_ticks_usec() - u) / 60.0)
			print("  cost of one body for one frame: %.0f us" % c1); t.check(c1 < 700.0, "cheap enough")
		g.on = false
	# deep in the flood the torch is held up out of the water
	p.dress({"look": {"sex": "male", "outfit": "jacket"}, "load": {"lamp": "", "hat": "", "face": "", "feet": "boots", "hands": "", "pack": {"flashlight": 1}}}); p.warp(Vector3(8.6, w.water_y - 0.5, 1.6), 0); await t.wait(1.0); await t.tap("flashlight"); await t.wait(1.5)
	for y in [0.2, 0.0, -0.6]: p.pitch = y; await t.wait(0.6); var up: float = p.torch.global_position.y - w.water_y; print("  wading %.2f m deep, looking %.1f: torch %.2f m above the water" % [w.water_depth(p.global_position), y, up]); t.check(w.water_depth(p.global_position) > 0.7 and p.torch.visible and up >= 0.20 and up < 0.6, "torch lit and dry")
	Engine.max_fps = 0
