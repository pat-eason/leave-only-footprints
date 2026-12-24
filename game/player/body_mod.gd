class_name BodyMod
extends SkeletonModifier3D
## Runs after the animation tree: spine/head aim, foot planting, hand IK, limp and fatigue posture.
var rig: Rig
var pitch := 0.0            # where the player looks, radians
var head_yaw := 0.0
var aim_share := 0.7        # how much of the pitch the spine takes
var slump := 0.0            # fatigue, 0..1
var limp := 0.0
var feet_on := 0.0          # weight of foot planting
var foot := [{"y": 0.0, "n": Vector3.UP, "ok": false}, {"y": 0.0, "n": Vector3.UP, "ok": false}]   # ground under each foot, world space
var ground := 0.0           # y of the body origin
var hand := [{"w": 0.0, "to": 0.0, "x": Transform3D(), "rate": 8.0}, {"w": 0.0, "to": 0.0, "x": Transform3D(), "rate": 8.0}]     # 0 left, 1 right; x = wrist, y fingers, z palm
var curl := [0.0, 0.0]
var palm := [Vector3.ZERO, Vector3.ZERO]
var short := [0.0, 0.0]          # how far each hand falls short of where it was sent
var ids := {}
var hip := 0.0
var fo := [0.0, 0.0]
var t := 0.0
func _ready() -> void:
	var s := get_skeleton()
	for n in ["Hips", "Spine", "Spine1", "Spine2", "Neck", "Head"]: ids[n] = s.find_bone(n)
	for sd in ["Left", "Right"]:
		for n in ["Arm", "ForeArm", "Hand", "UpLeg", "Leg", "Foot"]: ids[sd + n] = s.find_bone(sd + n)
		var h := s.get_bone_global_rest(ids[sd + "Hand"]); var a := s.get_bone_global_rest(s.find_bone(sd + "HandIndex1")).origin - s.get_bone_global_rest(s.find_bone(sd + "HandPinky1")).origin; var n := a.cross(h.basis.y).normalized() * (1.0 if sd == "Right" else -1.0)
		var l := h.basis.inverse() * n; l.y = 0.0; palm[0 if sd == "Left" else 1] = l.normalized(); ids[sd + "f"] = []
		# each finger joint gets its own bend axis (towards the palm), whatever way the rig's bones are rolled
		for f in ["Index", "Middle", "Ring", "Pinky", "Thumb"]: for j in 3:
			var b := s.find_bone("%sHand%s%d" % [sd, f, j + 1]); if b < 0: continue
			var g := s.get_bone_global_rest(b).basis.orthonormalized(); var to: Vector3 = n if f != "Thumb" else (n + g.y.cross(n).cross(g.y).normalized() * 0.4 - a.normalized() * 0.7)
			ids[sd + "f"].append([b, (g.inverse() * g.y.cross(to)).normalized(), [0.85, 1.05, 0.75][j] if f != "Thumb" else [0.15, 0.45, 0.55][j], s.get_bone_rest(b).basis.get_rotation_quaternion()])
## wrist transform from grip point, finger direction and palm direction (all world space)
static func grip(p: Vector3, fingers: Vector3, palm_dir: Vector3) -> Transform3D:
	var y := fingers.normalized(); var z := (palm_dir - y * palm_dir.dot(y)).normalized(); return Transform3D(Basis(y.cross(z), y, z), p)
func reach(i: int, x: Transform3D, w := 1.0, rate := 8.0) -> void: hand[i].x = x; hand[i].to = w; hand[i].rate = rate
func relax(i: int, rate := 6.0) -> void: hand[i].to = 0.0; hand[i].rate = rate
func _process_modification_with_delta(dt: float) -> void:
	var s := get_skeleton(); if s == null or ids.is_empty(): return
	t += dt; var inv := s.global_transform.affine_inverse()
	# spine and head
	var p := pitch * aim_share; var back := slump * 0.16
	for q in [["Spine", 0.2, 0.3], ["Spine1", 0.25, 0.35], ["Spine2", 0.25, 0.35], ["Neck", 0.15, -0.3], ["Head", 0.15, -0.4]]: _turn(s, ids[q[0]], Vector3.RIGHT, -p * q[1] + back * q[2])
	_turn(s, ids["Neck"], Vector3.UP, head_yaw * 0.4); _turn(s, ids["Head"], Vector3.UP, head_yaw * 0.6); _turn(s, ids["Head"], Vector3.RIGHT, -pitch * (1.0 - aim_share) * 0.8)
	# feet
	var hips: int = ids["Hips"]; var want := 0.0
	for i in 2: fo[i] = lerpf(fo[i], clampf(foot[i].y - ground, -0.34, 0.34) if foot[i].ok else 0.0, 1.0 - exp(-14.0 * dt))
	want = minf(fo[0], fo[1]) if feet_on > 0.01 else 0.0; hip = lerpf(hip, minf(want, 0.0) * feet_on, 1.0 - exp(-12.0 * dt)); var limp_y := -absf(sin(t * 5.0)) * 0.035 * limp
	if absf(hip + limp_y) > 0.0005: var hp := s.get_bone_global_pose(hips); hp.origin.y += hip + limp_y; s.set_bone_global_pose(hips, hp)
	if feet_on > 0.01:
		for i in 2:
			var sd: String = ["Left", "Right"][i]; var f := s.get_bone_global_pose(ids[sd + "Foot"]); var lift: float = fo[i] * feet_on - hip; if absf(lift) < 0.004: continue
			var to := f; to.origin.y += lift; _two(s, ids[sd + "UpLeg"], ids[sd + "Leg"], ids[sd + "Foot"], to.origin, Vector3(0, 0, 1), 1.0); var fb := f.basis
			var nl: Vector3 = (inv.basis * Vector3(foot[i].n)).normalized(); fb = Basis(Quaternion(Vector3.UP, nl)).slerp(Basis(), 0.3) * fb; s.set_bone_global_pose(ids[sd + "Foot"], Transform3D(fb, s.get_bone_global_pose(ids[sd + "Foot"]).origin))
	# hands
	for i in 2:
		var h: Dictionary = hand[i]; h.w = move_toward(h.w, h.to, dt * h.rate); var w := smoothstep(0.0, 1.0, float(h.w)); if w < 0.001: continue
		var sd: String = ["Left", "Right"][i]; var x: Transform3D = inv * h.x; var hb: int = ids[sd + "Hand"]; var pole := Vector3(-0.55 if i == 1 else 0.55, -1.0, -0.35)
		_two(s, ids[sd + "Arm"], ids[sd + "ForeArm"], hb, x.origin, pole, w); short[i] = s.get_bone_global_pose(hb).origin.distance_to(x.origin)
		var g := s.get_bone_global_pose(hb); var pl: Vector3 = palm[i]; var loc := Basis(Vector3.UP.cross(pl), Vector3.UP, pl); var want_b := x.basis.orthonormalized() * loc.inverse(); s.set_bone_global_pose(hb, Transform3D(Basis(g.basis.get_rotation_quaternion().slerp(want_b.get_rotation_quaternion(), w)), g.origin))
		if curl[i] > 0.01:
			for q in ids[sd + "f"]: s.set_bone_pose_rotation(q[0], s.get_bone_pose_rotation(q[0]).slerp(q[3] * Quaternion(q[1], float(curl[i]) * q[2]), w))
func _turn(s: Skeleton3D, b: int, axis: Vector3, a: float) -> void:
	if absf(a) < 0.0005: return
	var g := s.get_bone_global_pose(b); g.basis = Basis(axis, a) * g.basis; s.set_bone_global_pose(b, g)
func _two(s: Skeleton3D, a: int, b: int, c: int, to: Vector3, pole: Vector3, w: float) -> void:
	var A := s.get_bone_global_pose(a); var B := s.get_bone_global_pose(b); var C := s.get_bone_global_pose(c); to = C.origin.lerp(to, w)
	var l1 := A.origin.distance_to(B.origin); var l2 := B.origin.distance_to(C.origin); var d := to - A.origin; var L := clampf(d.length(), absf(l1 - l2) + 0.01, (l1 + l2) * 0.998); d = d.normalized()
	var cur := (B.origin - A.origin); var mix_p := (cur - d * cur.dot(d)).normalized().lerp((pole - d * pole.dot(d)).normalized(), 0.65 * w).normalized()
	var x := (l1 * l1 - l2 * l2 + L * L) / (2.0 * L); var h := sqrt(maxf(l1 * l1 - x * x, 0.0)); var E := A.origin + d * x + mix_p * h; var T := A.origin + d * L
	A.basis = Basis(Quaternion((B.origin - A.origin).normalized(), (E - A.origin).normalized())) * A.basis; s.set_bone_global_pose(a, A)
	B = s.get_bone_global_pose(b); C = s.get_bone_global_pose(c); B.basis = Basis(Quaternion((C.origin - B.origin).normalized(), (T - B.origin).normalized())) * B.basis; s.set_bone_global_pose(b, B)
