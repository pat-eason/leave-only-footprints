class_name BodyMod
extends SkeletonModifier3D
## Poses the skeleton. Moves decides what the body is doing; this turns it into bones: back, legs that reach their feet, arms that reach what the
## hands were sent to, wrists that only bend so far, and fingers that close until they touch.
var rig: Rig
var mv = Moves.new()
var code := 1.0             # 1 = posed here, 0 = the clip underneath (lying on the floor)
var code_to := 1.0
var part := 1.0             # the same for the arms alone, while they dance
var hand := [{"w": 0.0, "to": 0.0, "x": Transform3D(), "rate": 8.0}, {"w": 0.0, "to": 0.0, "x": Transform3D(), "rate": 8.0}]     # 0 left, 1 right; x = wrist, y fingers, z palm
var curl := [0.0, 0.0]
var shape := ["", ""]       # what each hand is round: cyl, box, knob, sheet, bar, flat, pencil or nothing in particular
var solid := [null, null]   # the thing itself, so the fingers can find it: [kind, world transform, half size]
var palm := [Vector3.ZERO, Vector3.ZERO]
var high := [0.0, 0.0]      # 1 = held up out of the water, so the elbow comes out and up too
var own_miss := [0.0, 0.0]       # the same where the movement itself placed the hand
var short := [0.0, 0.0]          # how far each hand falls short of where it was sent
var gaze := Vector3.ZERO    # something to look at while the hands are on it
var gaze_to := 0.0
var gaze_w := 0.0
# how the fingers lie on things: index, middle, ring, pinky, thumb (radians over the whole finger), spread, how far the thumb swings across the palm
const GRIPS := {"": [1.0, 1.05, 1.1, 1.15, 0.8, 0.0, 0.0], "cyl": [1.10, 1.20, 1.25, 1.25, 0.75, 0.0, 0.75], "box": [0.55, 0.70, 0.80, 0.85, 0.35, 0.04, 0.35], "knob": [0.95, 1.05, 1.10, 1.10, 0.55, 0.10, 0.70], "sheet": [0.30, 0.42, 0.55, 0.70, 0.50, 0.03, 0.55], "bar": [1.05, 1.10, 1.15, 1.20, 0.60, 0.0, 0.50], "flat": [0.05, 0.04, 0.07, 0.10, 0.02, 0.10, -0.15], "pencil": [0.95, 1.05, 1.30, 1.40, 0.70, 0.0, 0.80]}
const RATIO := [[0.70, 1.10, 0.75], [0.45, 0.75, 0.80]]      # knuckle, middle, tip; thumb
const FN := ["Index", "Middle", "Ring", "Pinky", "Thumb"]
const RELAX := [1.05, 1.2, 1.35, 1.5, 1.1]
var ids := {}
var pr: Array[Vector3] = []          # rest places and turns of every bone, skeleton space
var qr: Array[Quaternion] = []
var R: Array[Quaternion] = []        # how far each bone is turned from rest, this frame
var par: PackedInt32Array = []
var own_x := [Transform3D(), Transform3D()]
var own_w := [0.0, 0.0]
var over := [0.0, 0.0]               # reaching past an easy arm's length: the shoulder and chest go too
var fin := [[], []]                  # per hand: [bone, bend axis, spread axis, swing axis, rest turn, rest offset, finger, joint]
var ang := [PackedFloat32Array(), PackedFloat32Array()]
var fit := [null, null]
var fit_t := [0, 0]
var spread := [0.0, 0.0]
var opp := [0.0, 0.0]
var rl := {}                         # rest frames of the limbs, inverted
var len := {}
var twist := []                      # helper bones along the limbs, if the rig has them: [bone, limb, side, share]
var em := ""
var em_t := 0.0
var em_n := 2.0
var em_w := 0.0
var S := [Vector3.ZERO, Vector3.ZERO]
var frames := 0
func _ready() -> void:
	var s := get_skeleton()
	for i in s.get_bone_count(): var g := s.get_bone_global_rest(i); pr.append(g.origin); qr.append(g.basis.get_rotation_quaternion()); R.append(Quaternion.IDENTITY); par.append(s.get_bone_parent(i))
	for n in ["Hips", "Spine", "Spine1", "Spine2", "Neck", "Head"]: ids[n] = s.find_bone(n)
	for k in 2:
		var sd: String = ["Left", "Right"][k]; for n in ["Shoulder", "Arm", "ForeArm", "Hand", "UpLeg", "Leg", "Foot", "ToeBase"]: ids[sd + n] = s.find_bone(sd + n)
		var hb: int = ids[sd + "Hand"]; var h := s.get_bone_global_rest(hb).basis; var a := pr[s.find_bone(sd + "HandIndex1")] - pr[s.find_bone(sd + "HandPinky1")]; var n := a.cross(h.y).normalized() * (1.0 if k == 1 else -1.0); var l := h.inverse() * n; l.y = 0.0; palm[k] = l.normalized(); var pl: Vector3 = palm[k]; rl[sd + "H"] = Basis(Vector3.UP.cross(pl), Vector3.UP, pl).inverse().get_rotation_quaternion()
		# each finger joint gets its own bend axis (towards the palm), whatever way the rig's bones are rolled
		for f in 5: for j in 3:
			var b := s.find_bone("%sHand%s%d" % [sd, FN[f], j + 1]); if b < 0: continue
			var g := s.get_bone_global_rest(b).basis.orthonormalized(); var to: Vector3 = n if f < 4 else (n * 0.75 + g.y.cross(n).cross(g.y).normalized() * 0.3 - a.normalized() * 0.85)
			fin[k].append([b, (g.inverse() * g.y.cross(to)).normalized(), (g.inverse() * n).normalized(), (g.inverse() * h.y).normalized(), s.get_bone_rest(b).basis.get_rotation_quaternion(), s.get_bone_rest(b).origin, f, j]); ang[k].append(0.0)
		var A := pr[ids[sd + "Arm"]]; var E := pr[ids[sd + "ForeArm"]]; var W := pr[hb]; var bend := (W - E).normalized(); rl[sd + "A"] = _frame((E - A).normalized(), bend).inverse(); rl[sd + "E"] = _frame(bend, -(E - A).normalized()).inverse(); len[sd + "A"] = A.distance_to(E); len[sd + "E"] = E.distance_to(W)
		var U := pr[ids[sd + "UpLeg"]]; var K := pr[ids[sd + "Leg"]]; var F := pr[ids[sd + "Foot"]]; rl[sd + "U"] = _frame((K - U).normalized(), Vector3.BACK).inverse(); rl[sd + "K"] = _frame((F - K).normalized(), Vector3.BACK).inverse(); len[sd + "U"] = U.distance_to(K); len[sd + "K"] = K.distance_to(F)
		for b in s.get_bone_count():
			var bn := s.get_bone_name(b); if not bn.contains(sd) or not (bn.containsn("twist") or bn.containsn("roll")): continue
			var kid := s.get_bone_children(b); var top: String = "E" if bn.contains("ForeArm") else "A" if bn.contains("Arm") else ""; if top and kid.is_empty(): var r0: Vector3 = E if top == "E" else A; var r1: Vector3 = W if top == "E" else E; twist.append([b, top, k, clampf((pr[b] - r0).dot((r1 - r0).normalized()) / r0.distance_to(r1), 0.0, 1.0)])
	var m = mv; m.leg1 = len["LeftU"]; m.leg2 = len["LeftK"]; var f0 := pr[ids["LeftFoot"]]; var t0 := pr[ids["LeftToeBase"]]; var hj := pr[ids["LeftUpLeg"]]; var hp := pr[ids["Hips"]]; m.hip_w = hj.x; m.hip_y = hp.y - hj.y; m.hip_z = hj.z - hp.z; m.size = (m.leg1 + m.leg2) / 0.893
	var sole := 0.0; var bb := AABB()
	for q in (rig.model.find_children("*", "MeshInstance3D", true, false) if rig else []):
		if String(q.name).begins_with("Boots"): bb = q.mesh.get_aabb(); sole = bb.position.y
		elif String(q.name) == "Eyes": var e: AABB = q.mesh.get_aabb(); m.mouth = Vector3(0, e.position.y - 0.062 - pr[ids["LeftArm"]].y, e.end.z + 0.012 - pr[ids["LeftArm"]].z)
	m.ankle = f0.y - sole; m.ball = Vector2(t0.z - f0.z, t0.y - sole); m.heel = (bb.position.z - f0.z) * 0.9 if bb.size.z > 0.1 else -0.06; m.tip = bb.end.z - f0.z - 0.015 if bb.size.z > 0.1 else m.ball.x + 0.06; m.arm = len["LeftA"] + len["LeftE"]; m.set_ = atan2(pr[ids["Neck"]].z - hj.z, pr[ids["Neck"]].y - hj.y) * 0.7; m.trunk = pr[ids["LeftArm"]].y - hj.y; m.seed = float(rig.pid) * 2.3 if rig else 0.0
static func _frame(y: Vector3, z: Vector3) -> Quaternion: z = (z - y * z.dot(y)).normalized(); return Basis(y.cross(z), y, z).get_rotation_quaternion()
## wrist transform from grip point, finger direction and palm direction (all world space)
static func grip(p: Vector3, fingers: Vector3, palm_dir: Vector3) -> Transform3D:
	var y := fingers.normalized(); var z := (palm_dir - y * palm_dir.dot(y)).normalized(); return Transform3D(Basis(y.cross(z), y, z), p)
## the wrist that puts the point p under the palm: along = how far up the hand it lies, off = how far it stands off the bones
static func hold_at(p: Vector3, fingers: Vector3, palm_dir: Vector3, along: float, off: float) -> Transform3D:
	var x := grip(p, fingers, palm_dir); x.origin -= x.basis.y * along + x.basis.z * off; return x
func reach(i: int, x: Transform3D, w := 1.0, rate := 8.0) -> void: hand[i].x = x; hand[i].to = w; hand[i].rate = rate
func relax(i: int, rate := 6.0) -> void: hand[i].to = 0.0; hand[i].rate = rate
## what a hand is round, for the fingers: kind of grip, and the thing itself if its shape is known
func about(i: int, k: String, thing: Variant = null) -> void: shape[i] = k; solid[i] = thing
func _put(s: Skeleton3D, b: int, r: Quaternion) -> void:
	R[b] = r; var p := par[b]; s.set_bone_pose_rotation(b, _mix(s, b, (R[p] * qr[p]).inverse() * r * qr[b] if p >= 0 else r * qr[b]))
func _mix(s: Skeleton3D, b: int, q: Quaternion) -> Quaternion: return q if code * part > 0.999 else s.get_bone_pose_rotation(b).slerp(q, code * part)
func _from(b: int, p: Vector3, c: int) -> Vector3: return p + R[b] * (pr[c] - pr[b])
func _process_modification_with_delta(dt: float) -> void:
	var s := get_skeleton(); if s == null or ids.is_empty(): return
	code = move_toward(code, code_to, dt * 5.0); if code <= 0.001:
		if rig: rig.hang()
		return
	frames += 1; var X := s.global_transform; var inv := X.affine_inverse(); var m = mv; var dance := _gesture(dt); m.step(dt, X)
	gaze_w = move_toward(gaze_w, gaze_to, dt * 4.5); var gw := smoothstep(0.0, 1.0, gaze_w)
	var qp = m.qp; var qc = m.qc; var qh = m.qh
	# reaching: the chest turns and tips towards it and the shoulder follows, once the arm alone would be stretched
	for i in 2:
		var h: Dictionary = hand[i]; var want := 0.0; if h.w > 0.01: want = clampf(((inv * (h.x as Transform3D).origin).distance_to(S[i]) / m.arm - 0.80) / 0.22, 0.0, 1.0) * h.to
		over[i] = lerpf(over[i], want, 1.0 - exp(-9.0 * dt))
	var ov: float = over[1] - over[0]; var both := minf(over[0], over[1]); qc = Quaternion(Vector3.UP, ov * 15.0 * Moves.D) * qc * Quaternion(Vector3.RIGHT, (maxf(over[0], over[1]) * 5.0 + both * 5.0) * Moves.D)
	if em_w > 0.0: var gc: Vector3 = m.g.chest; var gh: Vector3 = m.g.head; qc = qc * Moves.turn(gc.y, gc.x, gc.z); qh = qh * Moves.turn(gh.y, gh.x, gh.z)
	# back and head
	R[ids["Hips"]] = qp; var hb: int = ids["Hips"]; s.set_bone_pose_position(hb, m.hips if code > 0.999 else s.get_bone_pose_position(hb).lerp(m.hips, code)); _put(s, hb, qp); var p0 := _from(hb, m.hips, ids["Spine"]); _put(s, ids["Spine"], qp.slerp(qc, 0.36)); var p1 := _from(ids["Spine"], p0, ids["Spine1"]); _put(s, ids["Spine1"], qp.slerp(qc, 0.72)); var p2 := _from(ids["Spine1"], p1, ids["Spine2"])
	_put(s, ids["Spine2"], qc); var pn := _from(ids["Spine2"], p2, ids["Neck"])
	if gw > 0.0: var g = inv * gaze - (pn + qc * Vector3(0, 0.12, 0.05)); var gy := clampf(atan2(g.x, g.z), -1.3, 1.3); qh = qh.slerp(Moves.turn(gy, clampf(-atan2(g.y, Vector2(g.x, g.z).length()) * 0.85, -0.8, 0.8), 0.0), gw * 0.9)
	var bent = qc.angle_to(qh); if bent > 1.25: qh = qc.slerp(qh, 1.25 / bent)
	_put(s, ids["Neck"], qc.slerp(qh, 0.45)); _put(s, ids["Head"], qh)
	# legs
	for i in 2:
		var sd: String = ["Left", "Right"][i]; var u: int = ids[sd + "UpLeg"]; var k: int = ids[sd + "Leg"]; var A := _from(hb, m.hips, u); var l1: float = len[sd + "U"]; var l2: float = len[sd + "K"]; var T = m.ank[i]; var K: Vector3; var pl = m.pole[i]
		if m.kneel[i] != null: K = A + ((m.kneel[i] as Vector3) - A).normalized() * l1; T = K + (T - K).normalized() * l2
		else: K = _elbow(A, T, pl, l1, l2); T = K + (T - K).normalized() * l2
		_put(s, u, _frame((K - A).normalized(), pl) * (rl[sd + "U"] as Quaternion)); _put(s, k, _frame((T - K).normalized(), pl) * (rl[sd + "K"] as Quaternion)); _put(s, ids[sd + "Foot"], m.qf[i]); _put(s, ids[sd + "ToeBase"], m.qf[i] * Quaternion(Vector3.RIGHT, -m.toe[i]))
	# arms
	var heading = qc * Vector3.BACK; var cy := atan2(heading.x, heading.z) if absf(heading.y) < 0.9 else 0.0; var mid := (_from(ids["Spine2"], p2, ids["LeftArm"]) + _from(ids["Spine2"], p2, ids["RightArm"])) * 0.5
	for i in 2: _arm(s, i, dt, inv, p2, qc, Quaternion(Vector3.UP, cy), mid, dance)
	if rig: rig.hang()
static func _elbow(A: Vector3, T: Vector3, pl: Vector3, l1: float, l2: float) -> Vector3:
	var d := T - A; var L := clampf(d.length(), absf(l1 - l2) + 0.01, (l1 + l2) * 0.9996); d = d.normalized(); var x := (l1 * l1 - l2 * l2 + L * L) / (2.0 * L); return A + d * x + (pl - d * pl.dot(d)).normalized() * sqrt(maxf(l1 * l1 - x * x, 0.0))
func _arm(s: Skeleton3D, i: int, dt: float, inv: Transform3D, p2: Vector3, qc: Quaternion, cy: Quaternion, mid: Vector3, dance: float) -> void:
	var sd: String = ["Left", "Right"][i]; var sg := 1.0 if i == 0 else -1.0; var m = mv; var sb: int = ids[sd + "Shoulder"]; var ab: int = ids[sd + "Arm"]; var eb: int = ids[sd + "ForeArm"]; var hb: int = ids[sd + "Hand"]; var l1: float = len[sd + "A"]; var l2: float = len[sd + "E"]
	var h: Dictionary = hand[i]; h.w = move_toward(h.w, h.to, dt * h.rate); var w := smoothstep(0.0, 1.0, float(h.w)); var ps := _from(ids["Spine2"], p2, sb); var a0 := pr[ab] - pr[sb]; var up = Vector3.UP * (m.lift[i] + (m.g.up[i] * em_w if em_w > 0.0 else 0.0)); if over[i] > 0.01: up += ((inv * (h.x as Transform3D).origin) - S[i]).normalized() * 0.04 * over[i]
	var a1 = a0 + qc.inverse() * up; _put(s, sb, qc * Quaternion(a0.normalized(), a1.normalized())); var A := _from(sb, ps, ab); S[i] = A
	# the arm as it hangs: down from the shoulder, only half following the lean of the chest
	var q := cy.slerp(qc, 0.35 if m.mode != "crawl" else 0.0); var L: PackedFloat32Array = m.limb[i]; var d := q * Vector3(sin(L[1]) * sg, -cos(L[1]) * cos(L[0]), cos(L[1]) * sin(L[0])); var fr := q * Vector3(0, sin(L[0]), cos(L[0])); var inn := q * Vector3(-sg, 0, 0); var pl := (fr * cos(L[2]) + inn * sin(L[2])); pl = (pl - d * pl.dot(d)).normalized(); var fd := d * cos(L[3]) + pl * sin(L[3]); var W := A + d * l1 + fd * l2
	var pn := (inn - fd * inn.dot(fd)).normalized(); pn = (pn * cos(L[4]) - (pl - fd * pl.dot(fd)).normalized() * sin(L[4])).normalized(); var ff := fd * cos(L[5]) + pn * sin(L[5]); var H := _frame(ff, pn) * (rl[sd + "H"] as Quaternion); var E := -pl
	# where the movement itself puts the hand, then a gesture, then whatever it was sent to
	var o = m.own[i]; own_w[i] = move_toward(own_w[i], 1.0 if o != null else 0.0, dt * 5.0); if o != null: own_x[i] = o
	var ow := smoothstep(0.0, 1.0, float(own_w[i])); if ow > 0.0: var x: Transform3D = inv * (own_x[i] as Transform3D); W = W.lerp(x.origin, ow); H = H.slerp(x.basis.get_rotation_quaternion() * (rl[sd + "H"] as Quaternion), ow); E = E.lerp(cy * Vector3(0.45 * sg, -1.0, -0.30) if m.mode != "crawl" else Vector3(0.35 * sg, 0.15, -1.0), ow)
	var gw: float = em_w * float(m.g.on[i]); if gw > 0.0:
		var gp: Vector3 = m.g.p[i]; W = W.lerp(mid + cy * (gp * m.size), gw); H = H.slerp(_frame((cy * (m.g.f[i] as Vector3)).normalized(), cy * (m.g.n[i] as Vector3)) * (rl[sd + "H"] as Quaternion), smoothstep(0.0, 1.0, float(m.g.get("late", gw))) if gw < 0.999 else 1.0); E = E.lerp(cy * Vector3(0.62 * sg, -1.0, -0.25), gw)
	if w > 0.001: var x: Transform3D = inv * h.x; W = W.lerp(x.origin, w); H = H.slerp(x.basis.orthonormalized().get_rotation_quaternion() * (rl[sd + "H"] as Quaternion), w); E = E.lerp(cy * Vector3(0.50 * sg, -1.0, -0.35).lerp(Vector3(0.78 * sg, -0.72, -0.25), high[i]), w)
	if (W - A).length() > 0.02 and absf((W - A).normalized().dot(E.normalized())) > 0.985: E += cy * Vector3(0.3 * sg, 0, -0.3)
	var K := _elbow(A, W, E, l1, l2); var T := K + (W - K).normalized() * l2; if w > 0.5: short[i] = T.distance_to(inv * (h.x as Transform3D).origin)
	elif ow > 0.9: own_miss[i] = T.distance_to(W)
	var u := (K - A).normalized(); var v := (T - K).normalized(); var ref := v if u.dot(v) < 0.995 else pl; var ra := _frame(u, ref) * (rl[sd + "A"] as Quaternion); var re := _frame(v, -u if u.dot(v) < 0.995 else pl) * (rl[sd + "E"] as Quaternion)
	# the wrist bends so far and no further; turning the palm over is the forearm's job, spread along it
	var rh := H * qr[hb].inverse(); var dq := rh * re.inverse(); if dq.w < 0.0: dq = -dq
	var tw := 2.0 * atan2(Vector3(dq.x, dq.y, dq.z).dot(v), dq.w); tw = wrapf(tw, -PI, PI); var tq := Quaternion(v, tw); var sq := dq * tq.inverse(); var an := sq.get_angle(); an = TAU - an if an > PI else an
	if an > 1.12: sq = Quaternion.IDENTITY.slerp(sq, 1.12 / an); rh = sq * tq * re
	part = 1.0 - dance
	if twist.is_empty(): _put(s, ab, ra); _put(s, eb, Quaternion(v, clampf(tw * 0.5, -0.9, 0.9)) * re)
	else:
		_put(s, ab, ra); _put(s, eb, re); var rr := qc * Quaternion((pr[eb] - pr[ab]).normalized(), (qc.inverse() * u).normalized()); var aq := ra * rr.inverse(); if aq.w < 0.0: aq = -aq
		var at := 2.0 * atan2(Vector3(aq.x, aq.y, aq.z).dot(u), aq.w); at = wrapf(at, -PI, PI)
		for z in twist: if z[2] == i: _put(s, z[0], Quaternion(v, tw * float(z[3])) * re if z[1] == "E" else Quaternion(u, -at * (1.0 - float(z[3])) * 0.7) * ra)
	_put(s, hb, rh); _fingers(s, i, dt, w, gw, ow, s.global_transform * Transform3D(Basis(rh * qr[hb]), T)); part = 1.0
# ------------------------------------------------------------------ fingers
func _fingers(s: Skeleton3D, i: int, dt: float, w: float, gw: float, ow: float, H: Transform3D) -> void:
	var F: Array = fin[i]; var A: PackedFloat32Array = ang[i]; var k: String = shape[i] if w > 0.3 else ("flat" if mv.mode == "crawl" else "bar" if mv.mode == "ladder" else "") if ow > 0.3 else ""; var G: Array = GRIPS[k]; var c: float = curl[i] if w > 0.3 else mv.close; var gc = mv.g.c[i] if gw > 0.25 else null; var r := 1.0 - exp(-13.0 * dt)
	var sol = solid[i] if w > 0.6 and gc == null else null; var sp: float = G[5] if gc == null else 0.05; var op: float = G[6] if gc == null else (0.9 if float(gc[1]) > 1.0 and float(gc[4]) > 0.3 else 0.0)
	if gc == null and k == "" and (w <= 0.3 or curl[i] < 0.05): sp = -0.13; op = 0.55      # an idle hand folds together, thumb along the forefinger
	if sol != null: _close_on(i, H, sol)
	elif fit[i] != null: fit[i] = null
	spread[i] = lerpf(spread[i], sp, r); opp[i] = lerpf(opp[i], op, r)
	for n in F.size():
		var q: Array = F[n]; var f: int = q[6]; var j: int = q[7]; var a: float
		if gc != null: a = float(gc[f]) * float(RATIO[1 if f == 4 else 0][j])
		elif sol != null: a = fit[i].a[n]
		elif w > 0.3 or ow > 0.3 and k: a = (float(G[f]) * (clampf(c, 0.0, 1.6) if k == "" else 1.0)) * float(RATIO[1 if f == 4 else 0][j])
		else: a = c * float(RELAX[f]) * float(RATIO[1 if f == 4 else 0][j])
		A[n] = lerpf(A[n], a, r); var b: Quaternion = (q[4] as Quaternion)
		if j == 0: b = b * (Quaternion(q[2], spread[i] * [1.0, 0.25, -0.5, -1.2, 0.0][f] * (1.0 if i == 1 else -1.0)) if f < 4 else Quaternion(q[3], opp[i] * (-1.0 if i == 1 else 1.0)))
		s.set_bone_pose_rotation(q[0], _mix(s, q[0], b * Quaternion(q[1], A[n])))
	ang[i] = A
## Close each finger joint by joint until it touches. Only worked out again when the thing moves in the hand.
func _close_on(i: int, H: Transform3D, sol: Array) -> void:
	var L := H.affine_inverse() * (sol[1] as Transform3D); var f = fit[i]
	if f != null and f.k == sol[0] and (fit_t[i] > frames - 5 or (f.x as Transform3D).origin.distance_to(L.origin) < 0.004 and f.x.basis.x.dot(L.basis.x) > 0.997 and f.x.basis.y.dot(L.basis.y) > 0.997): return
	fit_t[i] = frames; var a := PackedFloat32Array(); var li := L.affine_inverse(); var hs: Vector3 = sol[2]; var k: String = sol[0]; var G: Array = GRIPS[shape[i]]; var x := Transform3D(); var F: Array = fin[i]
	for n in F.size():
		var q: Array = F[n]; var j: int = q[7]; var fi: int = q[6]; if j == 0: x = Transform3D()
		var r0: Quaternion = q[4]; if j == 0: r0 = r0 * (Quaternion(q[2], float(G[5]) * [1.0, 0.25, -0.5, -1.2, 0.0][fi] * (1.0 if i == 1 else -1.0)) if fi < 4 else Quaternion(q[3], float(G[6]) * (-1.0 if i == 1 else 1.0)))
		x = x * Transform3D(Basis(r0), q[5]); var ln: float = (F[n + 1][5] as Vector3).length() if j < 2 else 0.022; var rad := 0.0085 if fi < 4 else 0.0105; if j == 2: rad -= 0.001
		var top: float = [1.25, 1.55, 1.0][j] if fi < 4 else [0.6, 0.8, 0.9][j]; var best := -0.12 if j == 0 else 0.0; var hit := false; var st := top / 9.0; var y := best
		while y < top:
			var tip := x * (Quaternion(q[1], y) * Vector3(0, ln, 0)); if _gap(k, li * tip, hs) < rad or _gap(k, li * x.origin.lerp(tip, 0.55), hs) < rad: hit = true; break
			best = y; y += st
		if hit: for _n in 3: st *= 0.5; var z := best + st; var tip := x * (Quaternion(q[1], z) * Vector3(0, ln, 0)); best = z if minf(_gap(k, li * tip, hs), _gap(k, li * x.origin.lerp(tip, 0.55), hs)) >= rad else best
		else: best = minf(best, float(G[fi]) * float(RATIO[1 if fi == 4 else 0][j]) * 1.1)      # nothing there to close on: stay a natural curl
		a.append(best); x = x * Transform3D(Basis(Quaternion(q[1], best)), Vector3.ZERO)
	fit[i] = {"x": L, "a": a, "k": k}
static func _gap(k: String, p: Vector3, h: Vector3) -> float:      # distance from the surface; cylinders lie along z
	if k == "cyl": var d := Vector2(Vector2(p.x, p.y).length() - h.x, absf(p.z) - h.z); return minf(maxf(d.x, d.y), 0.0) + Vector2(maxf(d.x, 0.0), maxf(d.y, 0.0)).length()
	if k == "ball": return p.length() - h.x
	var q := p.abs() - h; return Vector3(maxf(q.x, 0.0), maxf(q.y, 0.0), maxf(q.z, 0.0)).length() + minf(maxf(q.x, maxf(q.y, q.z)), 0.0)
# ------------------------------------------------------------------ gestures
func _gesture(dt: float) -> float:
	var on := rig != null and rig.emoting(); var n := ""; if on: n = String((rig.bt.get_node("e") as AnimationNodeAnimation).animation).trim_prefix("Emote_")
	if on and n != em: em = n; em_t = 0.0; em_n = rig.ap.get_animation(rig.bt.get_node("e").animation).length
	if em == "": return 0.0
	em_t += dt; if not on: em_n = minf(em_n, em_t + 0.40)
	mv.gesture(em, em_t, em_n); em_w = mv.g.w; if em_t < 0.02 or not mv.moving: mv.weight_to = lerpf(mv.weight_to, mv.g.wt, clampf(dt * 8.0, 0.0, 1.0)) if em_w > 0.05 else mv.weight_to
	if em_t >= em_n: em = ""; em_w = 0.0; return 0.0
	return smoothstep(0.0, 0.3, em_t) * (1.0 - smoothstep(em_n - 0.4, em_n, em_t)) if em == "Dance" else 0.0
