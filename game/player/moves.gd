class_name Moves
extends RefCounted
## Works out how a person would be standing, walking, crawling, climbing or sitting right now. The feet lead: each one is either on the floor,
## and then it does not move, or in the air on its way to where it will be needed; hips, chest, head and arms follow from that.
## Angles through a stride come from published gait curves. All lengths are taken from the rig, so other body sizes work.
## World space for feet and hands on things, skeleton space (x left, y up, z ahead) for the pose handed to BodyMod.
signal stepped(foot: int, weight: float, travelling: bool)      # a foot, or a hand when crawling, has just taken weight
const D := PI / 180.0
const TOE := 26.0           # a boot breaks across the ball about this far, then it comes up onto its tip
# one swing of a leg, toe-off to heel strike in tenths: how far along the ankle is, how high, and how the foot is tipped (toes up +, degrees)
const WALK_X := [0.0, 0.075, 0.172, 0.275, 0.395, 0.53, 0.68, 0.815, 0.91, 0.972, 1.0]
const WALK_Y := [0.180, 0.208, 0.214, 0.203, 0.182, 0.162, 0.142, 0.126, 0.121, 0.120, 0.1155]
const WALK_A := [-58.0, -64.0, -58.0, -46.0, -32.0, -17.0, -3.0, 8.0, 15.0, 19.0, 18.0]
const RUN_X := [0.0, 0.02, 0.08, 0.18, 0.30, 0.44, 0.58, 0.725, 0.865, 0.965, 1.0]
const RUN_Y := [0.165, 0.245, 0.305, 0.325, 0.300, 0.245, 0.190, 0.150, 0.135, 0.125, 0.106]
const RUN_A := [-55.0, -66.0, -72.0, -72.0, -62.0, -46.0, -27.0, -10.0, 3.0, 10.0, 7.0]
# the body, measured by BodyMod from the rest pose
var leg1 := 0.44
var leg2 := 0.45
var hip_w := 0.11           # hip joint to middle
var hip_y := 0.05           # hip joints below the hip bone
var hip_z := 0.0
var ankle := 0.10           # ankle above the sole
var heel := -0.06           # back edge of the heel, from the ankle
var ball := Vector2(0.15, 0.055)      # toe joint ahead of the ankle and above the sole
var tip := 0.21
var arm := 0.54
var trunk := 0.47           # hip joint to shoulder joint
var size := 1.0             # against a leg of 0.89 m
var set_ := 0.0             # how far the rest pose itself leans
# what the player tells us
var mode := "foot"          # foot, crawl, ladder, clamber, sit, ride, air, limp body = down
var crouch := false
var vel := Vector3.ZERO     # over the ground, world
var facing_held := false    # the body is waiting for the look to go far enough before it turns
var pack := 0.0             # weight carried, 0..1
var tired := 0.0
var hurt := 0.0
var look := Vector2.ZERO    # yaw against the body, pitch; radians
var bend := 0.0             # share of the look the back takes
var stoop := 0.0            # leaning into something, radians
var shove := 0.0            # 0..1 pushing furniture
var wade := 0.0             # 0..1 deep in water: the arms stay out of it
var busy_hands := 0.0       # 1 = the arms are holding something up, so the chest goes with the look
var space: PhysicsDirectSpaceState3D
var spot := {}              # ladder: {foot, up, out, first, gap, rope}; clamber: {edge, f, t, a, b}; seat height for sit
var seed := 0.0
# the pose, skeleton space
var hips := Vector3.ZERO
var qp := Quaternion.IDENTITY
var qc := Quaternion.IDENTITY
var qh := Quaternion.IDENTITY
var ank: Array[Vector3] = [Vector3.ZERO, Vector3.ZERO]
var qf: Array[Quaternion] = [Quaternion.IDENTITY, Quaternion.IDENTITY]
var toe: Array[float] = [0.0, 0.0]
var pole: Array[Vector3] = [Vector3.BACK, Vector3.BACK]      # which way each knee points
var limb: Array = [PackedFloat32Array([0.0, 0.1, 0.5, 0.2, 0.4, 0.1]), PackedFloat32Array([0.0, 0.1, 0.5, 0.2, 0.4, 0.1])]      # free arm: swing, out, turned in, elbow, palm back, wrist
var lift: Array[float] = [0.0, 0.0]      # shoulders raised, metres
var own := [null, null]     # where the motion itself wants a hand (world Transform3D), or null
var close := 0.22           # how far the free fingers curl
var kneel: Array = [null, null]      # crawling: knee positions, skeleton space
var lock: Array[Vector3] = [Vector3.ZERO, Vector3.ZERO, Vector3.ZERO, Vector3.ZERO]      # crawling: left and right knee, left and right palm, world
var breath := 0.0
var puff := 0.0             # how hard they are breathing, 0..1
# feet
var at: Array[Vector3] = [Vector3.ZERO, Vector3.ZERO]        # sole under the ankle, world
var dir: Array[float] = [0.0, 0.0]        # which way the toes point, world
var nrm: Array[Vector3] = [Vector3.UP, Vector3.UP]
var down: Array[bool] = [true, true]
var sw: Array[float] = [0.0, 0.0]         # how far through its swing
var goal: Array[Vector3] = [Vector3.ZERO, Vector3.ZERO]      # where it will come down, from the body
var tilt: Array[float] = [0.0, 0.0]       # foot pitch now, degrees
var from_a: Array[Vector3] = [Vector3.ZERO, Vector3.ZERO]
var from_t: Array[float] = [0.0, 0.0]
var from_d: Array[float] = [0.0, 0.0]
var from_g: Array[float] = [0.0, 0.0]
var goal_y: Array[float] = [0.0, 0.0]
var fell: Array[float] = [0.0, 0.0]       # tilt it landed with, wearing off
var rise: Array[float] = [0.0, 0.0]       # heel coming up behind
var armed: Array[bool] = [true, true]
var strode: Array[bool] = [false, false]  # this swing is part of walking, not a shuffle on the spot
var ph := 0.0               # the stride, 0..1, from left heel strike
var T := 1.0
var duty := 0.62
var go := 0.0               # 0 standing .. 1 walking
var run := 0.0
var low := 0.0
var hy := 0.0               # which way the hips point, world
var hv := 0.0
var swinging_round := false
var settle := false
var moving := false
var base := 0.0             # floor height under the hips
var sag := 0.0
var sink := 0.0             # spring in the knees after a landing
var sink_v := 0.0
var weight := 0.0           # -1 on the right leg .. 1 on the left
var weight_to := 0.0
var pose := 0
var pose_t := 6.0
var side := 0.0
var acc := 0.0
var last_v := Vector3.ZERO
var last_o := Vector3.ZERO
var vy := 0.0
var X := Transform3D()
var th := 0.0
var t := 0.0
var was := ""
var cap := {}
var cap_t := 1.0
var cap_d := 0.3
var fresh := true
var tk := 0
func _tab(a: Array, s: float) -> float:
	var x := clampf(s, 0.0, 1.0) * 10.0; var i := mini(int(x), 9); return cubic_interpolate(a[i], a[i + 1], a[maxi(i - 1, 0)], a[mini(i + 2, 10)], x - i)
static func turn(yaw: float, pitch: float, roll: float) -> Quaternion: return Quaternion(Vector3.UP, yaw) * Quaternion(Vector3.RIGHT, pitch) * Quaternion(Vector3.BACK, roll)
func _ahead(y: float) -> Vector3: return Vector3(sin(y), 0, cos(y))
func _left(y: float) -> Vector3: return Vector3(cos(y), 0, -sin(y))
func _floor(p: Vector3) -> Vector3:      # returns the height, keeps the slope in _n
	if space == null: _n = Vector3.UP; return Vector3(p.x, X.origin.y, p.z)
	var h := space.intersect_ray(PhysicsRayQueryParameters3D.create(Vector3(p.x, X.origin.y + 0.46, p.z), Vector3(p.x, X.origin.y - 0.55, p.z), 1 | 8)); _n = h.normal if h else Vector3.UP
	return h.position if h else Vector3(p.x, X.origin.y, p.z)
var _n := Vector3.UP
## where the ankle is when a foot stands at p, pointing d, tipped by a degrees: rolls over the heel, then over the ball with the toes still flat
func _over(p: Vector3, d: float, a: float, n: Vector3) -> Vector3:
	var r := a * D; var z := 0.0; var y := 0.0
	if a > 0.0: z = heel - heel * cos(r) - ankle * sin(r); y = -heel * sin(r) + ankle * cos(r)
	else:
		var up := ankle - ball.y; z = ball.x - ball.x * cos(r) - up * sin(r); y = ball.y - ball.x * sin(r) + up * cos(r)
		if a < -TOE: y += (tip - ball.x) * sin(-r - TOE * D)
	var q := _slope(n); return p + q * (_ahead(d) * z + Vector3.UP * y)
func _slope(n: Vector3) -> Quaternion: return Quaternion.IDENTITY if n.y > 0.999 else Quaternion.IDENTITY.slerp(Quaternion(Vector3.UP, n), 0.8)
## one frame. A long one is taken in several short strides of time, so that a hitch does not leave the feet behind the body.
func step(dt: float, x: Transform3D) -> void:
	dt = minf(dt, 0.4); var n := ceili(dt / 0.035); var a := last_o
	if n > 1 and not fresh and mode == was and a.distance_to(x.origin) < 0.9:
		for i in n - 1: _step(dt / n, Transform3D(x.basis, a.lerp(x.origin, float(i + 1) / n)))
		_step(dt / n, x)
	else: _step(minf(dt, 0.06), x)
func _step(dt: float, x: Transform3D) -> void:
	X = x; t += dt; tk += 1; th = atan2(x.basis.z.x, x.basis.z.z); var o := x.origin
	if fresh: fresh = false; base = o.y; hy = th; last_o = o; for i in 2: _plant(i, _floor(_home(i)), th + (0.24 if i == 0 else -0.24))
	var jump := o.distance_to(last_o) > 0.9; vy = lerpf(vy, clampf((o.y - last_o.y) / maxf(dt, 0.001), -9.0, 5.0) if not jump else 0.0, 1.0 - exp(-20.0 * dt)); last_o = o
	if mode != was: _switch(mode)
	elif jump and mode == "foot": base = o.y; hy = th; go = 0.0; moving = false; for i in 2: _plant(i, _floor(_home(i)), th + (0.24 if i == 0 else -0.24))
	low = move_toward(low, 1.0 if crouch and mode == "foot" else 0.0, dt * 3.2); side = move_toward(side, 0.0, dt)
	var a := vel - last_v; last_v = vel; acc = lerpf(acc, clampf(a.dot(_ahead(th)) / maxf(dt, 0.001), -6.0, 6.0), 1.0 - exp(-7.0 * dt))
	sink_v += (-sink * 190.0 - sink_v * 19.0) * dt; sink += sink_v * dt
	var hard := clampf(vel.length() / 2.9, 0.0, 1.0) * (0.7 if run > 0.5 else 0.12) + (0.5 if mode in ["ladder", "clamber"] else 0.0) + shove * 0.5; puff = lerpf(puff, clampf(hard * (1.0 + pack * 0.6) + tired * 0.35, 0.0, 1.0), 1.0 - exp(-(0.14 if hard > puff else 0.06) * dt)); breath = fposmod(breath + dt * lerpf(14.0, 34.0, puff) / 60.0, 1.0)
	own[0] = null; own[1] = null; kneel[0] = null; kneel[1] = null; lift[0] = 0.0; lift[1] = 0.0
	match mode:
		"foot": _on_foot(dt)
		"crawl": _crawl(dt)
		"ladder": _ladder(dt)
		"clamber": _clamber(dt)
		"sit": _sit(dt)
		"ride": _ride(dt)
		_: _air(dt)
	if mode == "foot": qc = qc * Quaternion(Vector3.RIGHT, -set_)
	var w := sin(breath * TAU) + 0.22 * sin(breath * TAU * 2.0 + 0.6); var am := lerpf(0.65, 1.9, puff) * D; qc = qc * Quaternion(Vector3.RIGHT, -w * am); qh = qh * Quaternion(Vector3.RIGHT, w * am * 0.3); for i in 2: lift[i] += (w * 0.5 + 0.5) * lerpf(0.004, 0.011, puff)
	_blend(dt)
# ------------------------------------------------------------------ from one thing to another
## remember the pose in the world and let the new one take over from it
func _switch(m: String) -> void:
	var secs: float = {"sit": 0.95, "crawl": 0.45, "clamber": 0.16, "air": 0.14, "ladder": 0.35, "ride": 0.6}.get(m, 0.3); if m == "foot": secs = {"sit": 0.75, "crawl": 0.5, "clamber": 0.22, "air": 0.10, "ride": 0.6}.get(was, 0.3)
	if was != "":
		var y := lastX.basis.get_rotation_quaternion(); cap = {"p": lastX * hips, "qp": y * qp, "qc": y * qc, "qh": y * qh, "a": [lastX * ank[0], lastX * ank[1]], "qf": [y * qf[0], y * qf[1]], "pole": [y * pole[0], y * pole[1]], "toe": toe.duplicate(), "limb": [limb[0].duplicate(), limb[1].duplicate()], "from": was}; cap_t = 0.0; cap_d = secs
		if (cap.p as Vector3).distance_to(X.origin) > 2.6: cap_t = 1.0
	var o := X.origin
	if m == "foot":
		if was == "air": sink_v = clampf(vy * 0.55, -2.6, 0.0)
		base = o.y; go = 0.0; moving = false; settle = true; run = 0.0
		if was != "sit" and was != "ride": hy = th
		for i in 2:
			var p: Vector3 = lastX * ank[i]; var near := p.y - o.y < 0.34 and Vector2(p.x - o.x, p.z - o.z).length() < 0.62 and was != "crawl" and was != ""
			_plant(i, _floor(p) if near else _floor(_home(i)), th + (0.2 if i == 0 else -0.2))
	elif m == "crawl": hy = th; ph = 0.0; go = 0.0; for i in 4: lock[i] = _floor(_crawl_home(i)); armed4[i] = true; sw4[i] = 1.0
	elif m == "ladder" or m == "clamber": hy = th
	was = m
var lastX := Transform3D()
func _blend(dt: float) -> void:
	if cap_t < 1.0:
		cap_t = minf(cap_t + dt / cap_d, 1.0); var k := smoothstep(0.0, 1.0, cap_t); var inv := X.affine_inverse(); var y := inv.basis.get_rotation_quaternion(); var sitting: bool = mode == "sit" or cap.from == "sit"; var kp := k; var p: Vector3 = inv * (cap.p as Vector3)
		# down onto a chair: back first, then down; up again: forward over the feet, then up
		if mode == "sit": hips = Vector3(lerpf(p.x, hips.x, k), lerpf(p.y, hips.y, smoothstep(0.12, 0.92, cap_t)), lerpf(p.z, hips.z, smoothstep(0.0, 0.75, cap_t)))
		elif cap.from == "sit": hips = Vector3(lerpf(p.x, hips.x, k), lerpf(p.y, hips.y, smoothstep(0.25, 1.0, cap_t)), lerpf(p.z, hips.z, smoothstep(0.0, 0.7, cap_t)))
		else: hips = p.lerp(hips, k)
		qp = (y * (cap.qp as Quaternion)).slerp(qp, kp); qc = (y * (cap.qc as Quaternion)).slerp(qc, kp); qh = (y * (cap.qh as Quaternion)).slerp(qh, kp)
		if sitting: var b := sin(PI * smoothstep(0.0, 1.0, cap_t)); qc = Quaternion(Vector3.RIGHT, 34.0 * D * b) * qc; qp = Quaternion(Vector3.RIGHT, 20.0 * D * b) * qp
		if mode != "foot" or cap.from == "crawl" or cap.from == "clamber" or cap.from == "ladder":
			for i in 2:
				var kf := smoothstep(0.12 * i, 0.78 + 0.22 * i, cap_t); var a0: Vector3 = inv * (cap.a[i] as Vector3); var far := a0.distance_to(ank[i]); ank[i] = a0.lerp(ank[i], kf) + Vector3.UP * sin(PI * kf) * minf(far * 0.25, 0.07); qf[i] = (y * (cap.qf[i] as Quaternion)).slerp(qf[i], kf); toe[i] = lerpf(cap.toe[i], toe[i], kf); pole[i] = (y * (cap.pole[i] as Vector3)).lerp(pole[i], kf)
				if k < 1.0: kneel[i] = null
		for i in 2: for j in 6: limb[i][j] = lerpf(cap.limb[i][j], limb[i][j], k)
	lastX = X
# ------------------------------------------------------------------ on two feet
func _plant(i: int, p: Vector3, d: float) -> void: at[i] = p; dir[i] = d; nrm[i] = Vector3.UP; down[i] = true; sw[i] = 0.0; fell[i] = 0.0; rise[i] = 0.0; armed[i] = true; tilt[i] = 0.0
## where a foot rests when nothing is happening
func _home(i: int) -> Vector3:
	var s := 1.0 if i == 0 else -1.0; var out: float = [0.098, 0.105, 0.100][pose]; var fore: float = [0.0, -0.05 * s, 0.045 * s][pose]
	out = lerpf(out, 0.125, low); fore = lerpf(fore, 0.17 * s, low); fore = lerpf(fore, 0.20 * s - 0.16, shove); return X.origin + (_left(hy_to()) * s * out + _ahead(hy_to()) * (fore - 0.012)) * size
func hy_to() -> float: return th if swinging_round else hy
func _on_foot(dt: float) -> void:
	var v := vel.length(); var o := X.origin; var was_moving := moving; moving = v > (0.10 if moving else 0.16); go = move_toward(go, 1.0 if moving else 0.0, dt * (5.0 if moving else 3.4)); run = move_toward(run, smoothstep(1.7, 2.15, v) * (1.0 - low), dt * 4.0)
	# hips: they wait, turn when the look has gone far enough, and point more or less along the way you walk
	var want := th; var back := 0.0; var across := 0.0
	if moving:
		var an := wrapf(atan2(vel.x, vel.z) - th, -PI, PI); back = 1.0 if absf(an) > 1.9 else 0.0; if back > 0.0: an = wrapf(an + PI, -PI, PI)
		want = th + clampf(an, -0.80, 0.80) * lerpf(1.0, 0.5, low); swinging_round = false
	else:
		var e := absf(wrapf(th - hy, -PI, PI)); if e > (0.10 if not facing_held else 0.87) or shove > 0.5 and e > 0.2: swinging_round = true
		if swinging_round: settle = true; if e < 0.02 and absf(hv) < 0.1 and down[0] and down[1]: swinging_round = false
		if not swinging_round: want = hy
	var er := wrapf(want - hy, -PI, PI); var stiff := 9.5 if moving else 8.0; hv += (er * stiff * stiff - hv * 2.0 * stiff) * dt; hv = clampf(hv, -6.5, 6.5); hy = wrapf(hy + hv * dt, -PI, PI)
	var rel := wrapf(atan2(vel.x, vel.z) - hy, -PI, PI); across = absf(sin(rel)) * go; back = maxf(-cos(rel), 0.0) if moving else 0.0
	# the stride: longer and quicker together, about as the square root of the speed
	var L := lerpf(0.735 * sqrt(v / 1.42), 1.07 * pow(maxf(v, 0.1) / 2.9, 0.75), run); L = lerpf(L, 0.43 * sqrt(v / 0.82), low) * sqrt(size) * lerpf(1.0, 0.70, across) * lerpf(1.0, 0.86, back) * (1.0 - 0.10 * pack - 0.08 * tired - 0.25 * shove)
	if moving: T = clampf(2.0 * L / maxf(v, 0.05), 0.42, 1.7); duty = lerpf(lerpf(0.655, 0.615, clampf(v / 1.42, 0.0, 1.0)), 0.37, run); duty = lerpf(duty, 0.66, maxf(low, shove))
	var Ts := (1.0 - duty) * T; var free := down[0] and down[1]
	if moving and not was_moving: _set_off(Ts)
	elif moving: ph = fposmod(ph + dt / T, 1.0)
	for i in 2:
		var p := fposmod(ph + 0.5 * i, 1.0); var s := 1.0 if i == 0 else -1.0
		if down[i]:
			if moving:
				if p < duty: armed[i] = true
				elif armed[i] and (down[1 - i] or run > 0.3): _raise(i, true)
			elif free and settle: pass
		else:
			var tk_s := Ts if strode[i] else 0.30 + 0.06 * low; if strode[i] and not moving: tk_s = clampf(Ts, 0.26, 0.36)
			sw[i] += dt / maxf(tk_s, 0.12); if strode[i] and moving and p > duty: sw[i] = lerpf(sw[i], (p - duty) / (1.0 - duty), 1.0 - exp(-10.0 * dt))
			_aim_foot(i, s, v, Ts, across, back, dt)
			if sw[i] >= 1.0: _land(i, v)
	if not moving and down[0] and down[1]: _shuffle()
	_stand(dt, v, across, back, o)
## first step: the foot that is further behind goes, or the one already in the air
func _set_off(Ts: float) -> void:
	var u := vel.normalized(); var lead := 0 if (at[0] - at[1]).dot(u) < (0.02 if weight > 0.0 else -0.02) else 1
	for i in 2: if not down[i]: lead = i
	var p := duty + (1.0 - duty) * (sw[lead] if not down[lead] else 0.0); ph = fposmod(p - 0.5 * lead, 1.0); armed[0] = true; armed[1] = true; strode[lead] = true
	if down[lead]: _raise(lead, true)
func _raise(i: int, walking: bool) -> void:
	down[i] = false; sw[i] = 0.0; armed[i] = false; strode[i] = walking; from_a[i] = _over(at[i], dir[i], tilt[i], nrm[i]); from_t[i] = tilt[i]; from_d[i] = dir[i]; from_g[i] = at[i].y; goal[i] = at[i] - X.origin; goal_y[i] = at[i].y; fell[i] = 0.0; fresh_goal[i] = true
var fresh_goal: Array[bool] = [true, true]
var ask: Array[Vector3] = [Vector3.ZERO, Vector3.ZERO]       # the two halves of goal: where it should stand once there, and how far the body gets meanwhile
var ahead_: Array[Vector3] = [Vector3.ZERO, Vector3.ZERO]
func _aim_foot(i: int, s: float, v: float, Ts: float, across: float, back: float, dt: float) -> void:
	var o := X.origin; var g: Vector3; var soon := Vector3.ZERO; var d := hy_to() + s * lerpf(14.0, lerpf(6.0, 3.0, run), go) * D; var left := (1.0 - sw[i]) * Ts
	if moving and strode[i]:
		var fore := lerpf(lerpf(0.405, 0.36, run), 0.54, back); var out := lerpf(lerpf(0.050, 0.040, run), 0.095, maxf(low, maxf(across, shove * 0.8))); g = vel * (duty * T * fore) + _left(hy) * s * out * size; soon = vel * left
		if across > 0.25 and down[1 - i]:      # sideways: bring the feet together, do not tie them in a knot
			var gap := (g + soon - (at[1 - i] - o)).dot(_left(hy)) * s; var z := absf((g + soon - (at[1 - i] - o)).dot(_ahead(hy))); if gap < 0.11 and z < 0.24: g += _left(hy) * s * (0.11 - gap)
	else: g = _home(i) - o; d = hy_to() + s * [14.0, 18.0, 12.0][pose] * D
	d = hy + clampf(wrapf(d - hy, -PI, PI), -0.95, 0.95)
	ask[i] = g if fresh_goal[i] else ask[i].lerp(g, 1.0 - exp(-16.0 * dt)); ahead_[i] = soon if fresh_goal[i] or strode[i] and moving else ahead_[i].lerp(Vector3.ZERO, 1.0 - exp(-16.0 * dt)); goal[i] = ask[i] + ahead_[i]; fresh_goal[i] = false
	if (tk + i) % 2 == 0 or sw[i] > 0.85: goal_y[i] = _floor(o + goal[i]).y; nrm[i] = _n
	var to := Vector3(o.x + goal[i].x, goal_y[i], o.z + goal[i].z); var q := clampf(sw[i], 0.0, 1.0)
	var big := clampf(v / 1.42, 0.0, 1.0) * go if strode[i] else 0.0; big *= (1.0 - 0.55 * across); var land := lerpf(lerpf(_tab(WALK_A, 1.0), _tab(RUN_A, 1.0), run) * lerpf(0.4, 1.0, big) * (1.0 - low * 0.7), -20.0, back) if strode[i] and moving else 2.0
	var end := _over(to, d, land, nrm[i]); var a: Vector3; var kx: float; var h: float; var ti: float
	if strode[i]:
		# a foot that was flat on the floor, not rolled onto its toes, only skims: nobody marches off
		var flat := clampf(-from_t[i] / 35.0, 0.0, 1.0) if back < 0.5 and across < 0.5 else 1.0; var hm := lerpf(0.62, 1.0, big) * lerpf(0.55, 1.0, flat); var tm := lerpf(0.45, 1.0, big) * lerpf(0.60, 1.0, flat)
		if back < 0.5: kx = lerpf(_tab(WALK_X, q), _tab(RUN_X, q), run); h = lerpf(_tab(WALK_Y, q), _tab(RUN_Y, q), run); ti = lerpf(_tab(WALK_A, q), _tab(RUN_A, q), run)
		else: kx = smoothstep(0.0, 1.0, q); h = 0.105 + 0.075 * sin(PI * q); ti = lerpf(6.0, -20.0, q)
		h = 0.1 + (h - 0.1) * hm; ti *= tm; kx = lerpf(smoothstep(0.0, 1.0, q), kx, big)
		var h0 := 0.1 + (lerpf(WALK_Y[0], RUN_Y[0], run) if back < 0.5 else 0.105) * 1.0 - 0.1; h0 = 0.1 + (h0 - 0.1) * hm; var h1 := 0.1 + ((lerpf(WALK_Y[10], RUN_Y[10], run) if back < 0.5 else 0.105) - 0.1) * hm; var t0 := (lerpf(WALK_A[0], RUN_A[0], run) if back < 0.5 else 6.0) * tm; var t1 := (lerpf(WALK_A[10], RUN_A[10], run) if back < 0.5 else -20.0) * tm
		var e0 := (1.0 - q) * (1.0 - q) * (1.0 - q); var e1 := q * q * q; h = h * size + (from_a[i].y - from_g[i] - h0 * size) * e0 + (end.y - to.y - h1 * size) * e1; ti += (from_t[i] - t0) * e0 + (land - t1) * e1
	else: kx = smoothstep(0.05, 0.95, q); var hi := 0.055 + 0.03 * low; h = lerpf(from_a[i].y - from_g[i], end.y - to.y, kx) + hi * sin(PI * q); ti = lerpf(from_t[i], land, kx) - 16.0 * sin(PI * minf(q * 1.25, 1.0))
	a = from_a[i].lerp(end, kx); var up := to.y - from_g[i]; var gl := from_g[i] + up * (smoothstep(0.0, 0.62, q) if up > 0.0 else smoothstep(0.35, 1.0, q)); a.y = gl + h + maxf(absf(up) - 0.03, 0.0) * 0.45 * sin(PI * q)
	# the sole clears the floor by a couple of centimetres all the way
	var ra := ti * D; var need := ankle * cos(ra) + (-heel * sin(ra) if ti > 0.0 else -lerpf(ball.x + 0.02, tip, smoothstep(0.1, 0.45, q)) * sin(ra)) + 0.026 * smoothstep(0.0, 0.14, q) * (1.0 - smoothstep(0.88, 1.0, q)); a.y = maxf(a.y, gl + need * smoothstep(0.0, 0.10, q))
	# round the other ankle, not through it
	var c := at[1 - i] - a; var lat := -c.dot(_left(hy)) * s; var zz := absf(c.dot(_ahead(hy))); if down[1 - i] and zz < 0.26 and lat < 0.095: a += _left(hy) * s * (0.095 - lat) * smoothstep(0.26, 0.10, zz) * sin(PI * q)
	from_w[i] = a; tilt[i] = ti; dir[i] = from_d[i] + wrapf(d - from_d[i], -PI, PI) * smoothstep(0.1, 0.9, q); at[i] = Vector3(to.x, lerpf(from_g[i], to.y, q), to.z)
var from_w: Array[Vector3] = [Vector3.ZERO, Vector3.ZERO]      # the ankle on its way
func _land(i: int, v: float) -> void:
	down[i] = true; at[i].y = goal_y[i]; at[i].x = X.origin.x + goal[i].x; at[i].z = X.origin.z + goal[i].z; fell[i] = tilt[i]; rise[i] = 0.0; stepped.emit(i, clampf(v / 1.42, 0.25, 2.0) if strode[i] else 0.25, strode[i] and moving)
	var p := fposmod(ph + 0.5 * i, 1.0); if strode[i] and moving and (p > 0.04 and p < 0.5 or p > 0.5 and p < 0.90): ph = fposmod(-0.5 * i + (0.04 if p < 0.5 else 0.90), 1.0)      # the clock follows the foot, not the other way round
	elif not moving: settle = true
## standing: put a foot right if it is not where it should be, one at a time
func _shuffle() -> void:
	var best := -1; var most := 0.0; var lim := 0.045 if settle else 0.13
	for i in 2:
		var s := 1.0 if i == 0 else -1.0; var h := _home(i); var e := Vector2(at[i].x - h.x, at[i].z - h.z).length(); var y := wrapf(hy_to() + s * [14.0, 18.0, 12.0][pose] * D - dir[i], -PI, PI); var bad := e / lim + absf(y) / (0.30 if settle else 0.8) * (1.0 if not swinging_round or y * s > 0.0 else 0.7); if e > lim or absf(y) > (0.30 if settle else 0.8): if bad > most: most = bad; best = i
	if best >= 0: _raise(best, false)
	else: settle = false
func _stand(dt: float, v: float, across: float, back: float, o: Vector3) -> void:
	var inv := X.affine_inverse(); var hr := wrapf(hy - th, -PI, PI); var big := sqrt(clampf(v / 1.42, 0.0, 1.0)) * go; var fw := go * (1.0 - across * 0.7) * (1.0 - 0.5 * back)
	# standing still: shift the weight now and then
	pose_t -= dt
	if pose_t < 0.0 and not moving: pose_t = randf_range(5.0, 11.0); weight_to = [-0.9, 0.9, 0.15, -0.4][randi() % 4] if absf(weight_to) < 0.5 else -weight_to * randf_range(0.2, 1.0); if randf() < 0.35 and low < 0.1 and busy_hands < 0.5: pose = randi() % 3; settle = true
	if moving: weight_to = 0.0; pose = 0; pose_t = maxf(pose_t, 3.0)
	var lean_to := weight_to * (1.0 - low); if not down[0] and not strode[0]: lean_to = -1.2
	elif not down[1] and not strode[1]: lean_to = 1.2
	weight = lerpf(weight, lean_to, 1.0 - exp(-(9.0 if absf(lean_to) > 1.0 else 2.2) * dt))
	var c1 := cos(TAU * (ph - 0.31)); var c0 := cos(TAU * ph)
	var sway := weight * 0.026 * (1.0 - go) + c1 * lerpf(0.021, 0.010, run) * go * (1.0 - 0.5 * across) + sin(t * 0.83 + seed) * 0.003
	# hips: highest over a straight leg, lowest between the feet; running it is the other way about
	var Lm := leg1 + leg2; var front := clampf(v * duty * T * 0.40 - 0.035, 0.0, 0.40 * size); var top := ankle + Lm * 0.9955; var bot := ankle * 1.12 + sqrt(maxf(Lm * Lm * 0.992 - front * front, 0.3)); var hj := lerpf((top + bot) * 0.5 + (top - bot) * 0.5 * cos(2.0 * TAU * (ph - 0.31)), ankle + Lm * (0.948 + 0.030 * cos(2.0 * TAU * (ph - 0.43))), run)
	hj = lerpf(ankle + Lm * 0.9988 - absf(weight) * 0.0035, hj, go) - 0.010 * go * (1.0 - run); hj = lerpf(hj, (0.525 + 0.012 * cos(2.0 * TAU * (ph - 0.31)) * go) * size, smoothstep(0.0, 1.0, low)) - 0.05 * shove - 0.014 * pack - hurt * 0.02 * go * (1.0 + cos(TAU * ph)) + clampf(sink, -0.32, 0.03)
	var g0 := at[0].y; var g1 := at[1].y; var g := clampf((g0 + g1) * 0.5, o.y - 0.36, o.y + 0.30); base = lerpf(base, g, 1.0 - exp(-11.0 * dt)); base = clampf(base, o.y - 0.40, o.y + 0.32)
	# turn of the hips: the side that swings forward goes forward; the free side drops a little
	var yaw := hr - c0 * lerpf(4.6, 5.5, run) * D * fw * (1.0 + 0.5 * back) * (1.0 if back < 0.5 else -1.0) * lerpf(0.55, 1.0, big); var roll := (cos(TAU * (ph - 0.15)) * lerpf(3.6, 3.0, run) * go + weight * 2.6 * (1.0 - go) * (1.0 - low)) * D
	var lean := (lerpf(2.6, 8.0, run) * go * (1.0 - 1.4 * back) + pack * 8.0 + tired * 4.0) * D + clampf(acc * 0.011, -0.07, 0.10) + stoop + shove * 0.30 + clampf(-sink, 0.0, 0.3) * 1.5; var l := smoothstep(0.0, 1.0, low)
	var pitch := lerpf(1.0 * D + lean * 0.45, 26.0 * D + lean * 0.4, l); var chest := lerpf(lean, 47.0 * D + lean * 0.5, l) - look.y * bend * 0.55
	qp = turn(yaw, pitch, roll); var ahead := _left(hr) * 0.0 + Vector3(sin(hr), 0, cos(hr)); var lft := Vector3(cos(hr), 0, -sin(hr))
	hips = Vector3(0, base - o.y + hj, 0) + lft * sway * size + ahead * (-0.012 - 0.20 * l - sin(chest) * 0.10 * (1.0 - l) - 0.10 * shove + 0.008 * sin(2.0 * TAU * ph) * go) * size; hips -= qp * Vector3(0, -hip_y, hip_z)
	for i in 2: _leg(i, dt, inv, fw, back, v)
	# no leg is longer than it is: whatever the heel could not make up, the hips give
	var short := 0.0
	for i in 2:
		if not down[i]: continue
		var j := hips + qp * Vector3(hip_w if i == 0 else -hip_w, -hip_y, hip_z); var q := ank[i] - j; var r := Lm * 0.9992; if q.length() > r: var flat := q.x * q.x + q.z * q.z; if flat < r * r: short = maxf(short, -q.y - sqrt(r * r - flat))
	sag = maxf(short, lerpf(sag, 0.0, 1.0 - exp(-9.0 * dt))); if sag > 0.0: hips.y -= sag
	if sag > 0.13 and down[0] and down[1] and not moving: settle = true
	_upper(dt, v, hr, big, fw, across, back, lean, chest, l, c0, c1)
func _leg(i: int, dt: float, inv: Transform3D, fw: float, back: float, v: float) -> void:
	if down[i]:
		var p := fposmod(ph + 0.5 * i, 1.0); var u := clampf(p / duty, 0.0, 1.0) if moving else 0.0; fell[i] = move_toward(fell[i], 0.0, dt * absf(18.0 / maxf((0.13 if back < 0.5 else 0.3) * duty * T, 0.05))) if moving else lerpf(fell[i], 0.0, 1.0 - exp(-14.0 * dt))
		var up := pow(clampf((u - lerpf(0.55, 0.42, run)) / lerpf(0.45, 0.58, run), 0.0, 1.0), lerpf(1.8, 1.4, run)) * 57.0 * lerpf(0.5, 1.0, clampf(v / 1.42, 0.0, 1.0)) * fw if moving and back < 0.5 else 0.0
		var rest := low * (34.0 if i == 1 else 4.0) * (1.0 - go) + (shove * 30.0 if i == 1 else shove * 8.0) * (1.0 - go) + low * go * 10.0; up = maxf(up, rest); rise[i] = lerpf(rise[i], up, 1.0 - exp(-(60.0 if moving else 9.0) * dt)); if back > 0.5 and moving: fell[i] = maxf(fell[i], 7.0 * clampf((u - 0.7) / 0.3, 0.0, 1.0)) if fell[i] >= 0.0 else fell[i]
		var j := X * (hips + qp * Vector3(hip_w if i == 0 else -hip_w, -hip_y, hip_z)); var a := fell[i] - rise[i]; var w := _over(at[i], dir[i], a, nrm[i]); var far := (leg1 + leg2) * 0.9985; var n := 0; var behind := (w - j).dot(X.basis.z) < 0.0
		while back > 0.5 and moving and not behind and w.distance_to(j) > far and a < 24.0 and n < 8: a += 3.0; n += 1; w = _over(at[i], dir[i], a, nrm[i])      # walking backward the last thing down is the heel
		if n > 0: fell[i] = maxf(a, 0.0); rise[i] = 0.0; n = 0
		while behind and w.distance_to(j) > far and a > -56.0 and n < 14: a -= 4.0; n += 1; w = _over(at[i], dir[i], a, nrm[i])
		if low > 0.05 or shove > 0.05 or sink < -0.05:      # an ankle only folds so far: with the knee well over the toes the heel has to come up
			for _k in 12: if _fold(j, w) + a > 21.0 and a > -56.0: a -= 4.0; n = maxi(n, 1); w = _over(at[i], dir[i], a, nrm[i])
		if n > 0: rise[i] = fell[i] - a
		tilt[i] = a; from_w[i] = w
		if n >= 14 and moving and down[1 - i] and w.distance_to(j) > far + 0.04 and armed[i]: _raise(i, true); ph = fposmod(duty - 0.5 * i, 1.0)
	elif low > 0.05: tilt[i] = minf(tilt[i], 24.0 - _fold(X * (hips + qp * Vector3(hip_w if i == 0 else -hip_w, -hip_y, hip_z)), from_w[i]))
	var y := wrapf(dir[i] - th, -PI, PI); ank[i] = inv * from_w[i]; var b := clampf(-tilt[i], 0.0, TOE) if down[i] else clampf(-tilt[i], 0.0, TOE) * maxf(1.0 - sw[i] * 2.4, 0.0) + 6.0; toe[i] = b * D
	var sl := inv.basis.get_rotation_quaternion() * _slope(nrm[i]) * inv.basis.get_rotation_quaternion().inverse() if nrm[i].y < 0.999 else Quaternion.IDENTITY; qf[i] = sl * turn(y, -tilt[i] * D, 0.0); var hp := wrapf(hy - th, -PI, PI); var ky := hp + wrapf(y - hp, -PI, PI) * 0.6 + (0.10 + 0.16 * low * (1.0 - go)) * (1.0 if i == 0 else -1.0); pole[i] = Vector3(sin(ky), 0, cos(ky))
## how far the shin leans over the foot, degrees, for a hip at j and an ankle at w
func _fold(j: Vector3, w: Vector3) -> float:
	var f := _ahead(hy); var k := BodyMod._elbow(j, w, f, leg1, leg2) - w; return atan2(k.dot(f), k.y) / D
var arm_out := 9.0      # degrees a hanging arm stands off, so the hand clears the thigh; set by the rig for each build
func _upper(dt: float, v: float, hr: float, big: float, fw: float, across: float, back: float, lean: float, chest: float, l: float, c0: float, c1: float) -> void:
	# chest turns against the hips, the head stays with what they are looking at
	var follow := clampf(look.x, -1.3, 1.3); var cy := follow * lerpf(0.30, 0.62, busy_hands); cy = clampf(cy, hr - 0.80, hr + 0.80); var counter := c0 * lerpf(4.8, 8.0, run) * D * fw * lerpf(0.5, 1.0, big) * (1.0 - 0.45 * pack) * (1.0 - 0.6 * busy_hands) * (1.0 if back < 0.5 else -1.0)
	qc = turn(cy + counter, chest, (-c1 * 1.4 * go - weight * 1.7 * (1.0 - go) * (1.0 - low)) * D); var hp := clampf(-look.y * 0.82 + 0.03 + tired * 0.10 + lean * 0.12 - pack * 0.03, -1.0, 1.05); var bob := -cos(2.0 * TAU * (ph - 0.31)) * 0.9 * D * go
	qh = turn(clampf(follow, cy - 1.05, cy + 1.05) * 0.96, hp + bob, sin(t * 0.61 + seed) * 0.012 + weight * 0.02 * (1.0 - go))
	close = lerpf(lerpf(0.20, 0.26, go), 0.62, run)
	for i in 2:
		var s := 1.0 if i == 0 else -1.0; var c := -cos(TAU * (ph - 0.02)) * s * (1.0 if back < 0.5 else -0.6); var c2 := -cos(TAU * (ph - 0.075)) * s; var am := lerpf(15.0, 27.0, run) * lerpf(0.35, 1.0, big) * go * (1.0 - 0.3 * pack) * (1.0 - 0.5 * across) * (1.0 + 0.06 * sin(t * 0.37 + i * 2.0 + seed))
		var wob := sin(t * 0.7 + i * 1.7 + seed) * 0.6; var A: PackedFloat32Array = limb[i]; var k := 1.0 - exp(-14.0 * dt) if go < 0.98 or run > 0.02 and run < 0.98 else 1.0
		var f := (lerpf(1.0, -2.0, go) + lerpf(0.0, -8.0, run) + c * am + wob * (1.0 - go) + pack * 5.0) * D; var ab := (lerpf(arm_out, arm_out - 0.5, go) + run * 6.0 + 1.0 * absf(c) * go) * D; var tw := (lerpf(16.0, 14.0, go) - run * 11.0) * D; var el := (lerpf(12.0, 17.0 + 9.0 * (c2 + 0.6) * big, go) * (1.0 - run) + run * (86.0 + 14.0 * c2) + wob) * D; var pr := lerpf(15.0, 13.0, maxf(go, run)) * D; var wf := (9.0 + 5.0 * c2 * go) * D
		if l > 0.0: f = lerpf(f, (34.0 + c * 9.0 * go) * D, l); ab = lerpf(ab, 17.0 * D, l); el = lerpf(el, (46.0 + c2 * 8.0 * go) * D, l); tw = lerpf(tw, 32.0 * D, l)
		if wade > 0.0: f = lerpf(f, (20.0 + c * 7.0 * go) * D, wade); ab = lerpf(ab, (38.0 + 3.0 * wob) * D, wade); el = lerpf(el, 82.0 * D, wade); tw = lerpf(tw, 0.35, wade); pr = lerpf(pr, 0.9, wade)
		A[0] = lerpf(A[0], f, k); A[1] = lerpf(A[1], ab, k); A[2] = lerpf(A[2], tw, k); A[3] = lerpf(A[3], el, k); A[4] = lerpf(A[4], pr, k); A[5] = lerpf(A[5], wf, k); limb[i] = A
# ------------------------------------------------------------------ on hands and knees
var armed4: Array[bool] = [true, true, true, true]
var sw4: Array[float] = [1.0, 1.0, 1.0, 1.0]      # 1 = down
var from4: Array[Vector3] = [Vector3.ZERO, Vector3.ZERO, Vector3.ZERO, Vector3.ZERO]
var aim4: Array[Vector3] = [Vector3.ZERO, Vector3.ZERO, Vector3.ZERO, Vector3.ZERO]
var hipy4 := Vector2(0.5, 0.5)
func _crawl_home(k: int) -> Vector3: var s := 1.0 if k % 2 == 0 else -1.0; return X.origin + (_left(th) * s * ([0.105, 0.17][k / 2] as float) + _ahead(th) * ([-0.17, 0.395][k / 2] as float)) * size
func _crawl(dt: float) -> void:
	var v := vel.length(); moving = v > (0.05 if moving else 0.09); go = move_toward(go, 1.0 if moving else 0.0, dt * 4.0); var TT := clampf(0.60 * size * sqrt(maxf(v, 0.02) / 0.5) / maxf(v, 0.02), 0.7, 2.4); var dd := 0.62; var o := X.origin
	hy = lerp_angle(hy, th, 1.0 - exp(-7.0 * dt)); if moving: ph = fposmod(ph + dt / TT, 1.0)
	for k in 4:      # a knee and the opposite palm go nearly together, the palm a touch later
		var p := fposmod(ph + [0.0, 0.5, 0.44, 0.94][k], 1.0); var h := _crawl_home(k)
		if sw4[k] >= 1.0:
			if p < dd: armed4[k] = true
			var off := Vector2(lock[k].x - h.x, lock[k].z - h.z).length(); if moving and p >= dd and armed4[k] or off > (0.26 if moving else 0.12) and (sw4[[1, 0, 3, 2][k]] >= 1.0 or off > 0.33): sw4[k] = 0.0; from4[k] = lock[k]; armed4[k] = false
		if sw4[k] < 1.0:
			sw4[k] = minf(sw4[k] + dt / ((1.0 - dd) * TT if moving else 0.34), 1.0); var g := h + vel * ((1.0 - sw4[k]) * (1.0 - dd) * TT + dd * TT * 0.5) if moving else h; g.y = _floor(g).y; lock[k] = from4[k].lerp(g, smoothstep(0.0, 1.0, sw4[k])); aim4[k] = g
			if sw4[k] >= 1.0 and k > 1: stepped.emit(k - 2, 0.45, moving)
	var inv := X.affine_inverse(); var kr := 0.058 * size; var c := cos(TAU * (ph - 0.31)) * go; var y: Array[float] = [0.0, 0.0]; var K: Array[Vector3] = [Vector3.ZERO, Vector3.ZERO]
	var yaw := wrapf(hy - th, -PI, PI) - cos(TAU * ph) * 5.0 * D * go; var mid := Vector3(c * 0.026 + sin(t * 0.7) * 0.004, 0, -0.175 * size); var lx := Vector3(cos(yaw), 0, -sin(yaw)) * hip_w
	for i in 2:
		var up := sin(PI * sw4[i]) if sw4[i] < 1.0 else 0.0; K[i] = inv * lock[i] + Vector3.UP * (kr + up * 0.045); var q := K[i] - (mid + lx * (1.0 if i == 0 else -1.0)); y[i] = K[i].y - up * 0.045 * 0.8 + sqrt(maxf(leg1 * leg1 - q.x * q.x - q.z * q.z, 0.05))
	hipy4 = hipy4.lerp(Vector2(y[0], y[1]), 1.0 - exp(-30.0 * dt)); var roll := atan2(hipy4.x - hipy4.y, hip_w * 2.0) * 0.8; mid.y = (hipy4.x + hipy4.y) * 0.5
	qp = turn(yaw, 80.0 * D, 0.0); qp = Quaternion(Vector3.BACK, roll) * qp; hips = mid - qp * Vector3(0, -hip_y, hip_z)
	# the shoulders are as high as the arms are long. The back is not a board: the shoulders go the other way, and it sags and rounds a little with each reach
	qc = Quaternion(Vector3.BACK, -roll * 0.6 + c * 2.5 * D) * turn(-yaw * 0.7, acos(clampf((arm * 0.94 + 0.015 * size - mid.y) / trunk, -0.25, 0.20)) - 2.0 * D * cos(2.0 * TAU * ph) * go, 0.0)
	qh = turn(clampf(look.x, -0.9, 0.9) * 0.9, clampf(-look.y * 0.8 + 0.42, 0.30, 1.2), sin(t * 0.6 + seed) * 0.02)
	for i in 2:
		var s := 1.0 if i == 0 else -1.0; var j := hips + qp * Vector3(hip_w * s, -hip_y, hip_z); var u := (K[i] - j).normalized(); kneel[i] = j + u * leg1; var up := sin(PI * sw4[i]) if sw4[i] < 1.0 else 0.0
		var b := Vector3(0.10 * s + sin(yaw) * -1.0, 0.0, -1.0).normalized(); ank[i] = kneel[i] + (b * sqrt(maxf(leg2 * leg2 - pow(0.078 * size + up * 0.05 - (kneel[i] as Vector3).y, 2.0), 0.1)) + Vector3.UP * (0.078 * size + up * 0.05 - (kneel[i] as Vector3).y)); qf[i] = turn(atan2(-b.x, -b.z), 148.0 * D, 0.0); toe[i] = 22.0 * D; pole[i] = Vector3(0.1 * s, -0.4, 1.0)
		var hk := inv * lock[2 + i]; var hu := sin(PI * sw4[2 + i]) if sw4[2 + i] < 1.0 else 0.0; hk.y += 0.030 * size + hu * 0.055; var fd := Vector3(-0.10 * s, -0.10 - hu * 0.35, 1.0); own[i] = X * BodyMod.grip(hk - Vector3(0, 0, 0.09 * size), fd, Vector3.DOWN + Vector3(0, 0, hu * 0.3)); limb[i][3] = 0.4; limb[i][0] = 1.2
	close = 0.06; base = o.y; low = 0.0
# ------------------------------------------------------------------ up a ladder or a rope
var rung_was := [0, 0]
func _ladder(_dt: float) -> void:
	if spot.is_empty(): return _air(_dt)
	var f: Vector3 = spot.foot; var u: Vector3 = spot.up; var out: Vector3 = spot.out; var gap: float = spot.gap; var h := (X.origin - f).dot(u); var inv := X.affine_inverse(); var lf := _left(th); var rope: bool = spot.rope; var fw := inv.basis * -out; hy = th; moving = false; go = 0.0
	var load_l := 0.0; var up2 := inv.basis * u
	for k in 4:      # each hand and foot goes up two rungs at a time; a hand and the opposite foot move together
		var i := k % 2; var s := 1.0 if i == 0 else -1.0; var hand := k > 1; var par := i if hand else 1 - i; var mid := (trunk + leg1 + leg2 - 0.06 * size) if hand else 0.27; var c := (h + mid - float(spot.first)) / (2.0 * gap) - par * 0.5; var n := floorf(c); var m := smoothstep(0.34, 0.66, c - n); var y: float = float(spot.first) + (2.0 * (n + m) + par) * gap; var away := sin(PI * m) * 0.075
		if hand:
			var at_ := f + u * y + out * (0.005 + away) + lf * s * (0.015 if rope else 0.155); own[i] = BodyMod.grip(at_ + out * 0.078 + u * 0.022, -out + u * (0.12 if not rope else 0.5), -u - out * 0.15 if not rope else -lf * s - out * 0.3); y += 0.0
			if n != rung_was[i]: rung_was[i] = n
		else:
			if y < 0.06: y = 0.0; away += 0.12
			var a := f + u * y + out * (0.115 * size + away * 1.5) + lf * s * (0.035 if rope else 0.105); ank[i] = inv * a + up2 * (ankle + 0.016 if y > 0.0 else ankle); qf[i] = turn((0.06 if not rope else 0.35) * s, (4.0 + away * 160.0) * D, 0.0); toe[i] = 0.0; pole[i] = Vector3(1.0 * s, 0.0, 1.0); load_l += (1.0 - 2.0 * minf(absf(c - n - 0.5) * 2.0, 1.0)) * -s * 0.5
	var sh := clampf(load_l, -1.0, 1.0); qp = turn(sh * 4.0 * D, 5.0 * D, sh * 3.5 * D); var j := inv * (f + u * h) - fw * 0.41 + Vector3.UP * (leg1 + leg2 + ankle - 0.055 * size); j.x += sh * 0.028; hips = j - qp * Vector3(0, -hip_y, hip_z)
	qc = turn(-sh * 5.0 * D, 9.0 * D + pack * 3.0 * D, -sh * 2.0 * D); qh = turn(clampf(look.x, -1.1, 1.1), clampf(-look.y * 0.8 - 0.05, -0.75, 0.9), 0.0); close = 0.9
# ------------------------------------------------------------------ over an edge
func _clamber(dt: float) -> void:
	if spot.is_empty(): return _air(dt)
	var k: float = spot.t; var inv := X.affine_inverse(); var e: Vector3 = inv * (spot.edge as Vector3); var a: Vector3 = inv * (spot.a as Vector3); var b: Vector3 = inv * (spot.b as Vector3); var hgt := b.y - a.y; var fw := (inv.basis * (spot.f as Vector3)).normalized(); var lf := Vector3(fw.z, 0, -fw.x); hy = th
	# lead foot onto the edge, stand up on it, bring the other one after
	var on := e + fw * 0.13 * size; on.y = b.y; var up1 := smoothstep(0.16, 0.42, k); var up2 := smoothstep(0.58, 0.88, k); var hang := Vector3(0, minf(a.y, 0.0), 0)
	for i in 2:
		var s := 1.0 if i == 0 else -1.0; var lead := i == 1; var g0 := a + lf * s * 0.10; var g1 := (on if lead else on.lerp(b, 0.7)) + lf * s * 0.105; var kk := up1 if lead else up2; if not lead and hgt > 0.7: g0 = g0.lerp(Vector3(e.x, 0, e.z) - fw * 0.09 + Vector3.UP * (b.y - 0.52 * size) + lf * s * 0.10, smoothstep(0.30, 0.60, k))
		var p := g0.lerp(g1, smoothstep(0.35, 1.0, kk)); p.y = lerpf(g0.y, g1.y, smoothstep(0.0, 0.7, kk)) + sin(PI * kk) * 0.09; var last := b + lf * s * 0.105; p = p.lerp(last, smoothstep(0.90, 1.0, k)) if lead else p.lerp(last, smoothstep(0.88, 1.0, k)); var ti := -30.0 * sin(PI * kk) - (28.0 if not lead else 0.0) * smoothstep(0.1, 0.5, k) * (1.0 - kk); ank[i] = inv * _over(X * p, th, ti, Vector3.UP); qf[i] = turn(0.10 * s, -ti * D, 0.0); toe[i] = clampf(-ti, 0.0, 30.0) * D; pole[i] = Vector3(0.34 * s, 0.15, 1.0)
	var crouched := sin(PI * smoothstep(0.02, 0.98, k)); var st: float = spot.get("tall", 1.0); var lean := (46.0 * crouched + 40.0 * (1.0 - st) * smoothstep(0.5, 1.0, k)) * D; var full := leg1 + leg2 + ankle; qp = turn(0.0, lean * 0.55, 4.0 * crouched * D); qc = turn(5.0 * D * crouched, lean, 0.0); qh = turn(look.x * 0.5, clampf(0.45 * crouched - look.y * 0.4 * (1.0 - crouched), -0.8, 0.9), 0.0)
	var y0 := a.y + full - 0.02 - 0.10 * smoothstep(0.0, 0.18, k); var y1 := b.y + lerpf(0.525 * size, full - 0.01, st); var low_ := b.y + 0.50 * size; var hy_ := lerpf(y0, low_, smoothstep(0.12, 0.60, k)); hy_ = lerpf(hy_, y1, smoothstep(0.55, 1.0, k)); var c := a.lerp(on, smoothstep(0.18, 0.66, k)).lerp(b, smoothstep(0.62, 1.0, k)); var j := Vector3(c.x, hy_, c.z) - fw * 0.13 * crouched
	hips = j - qp * Vector3(0, -hip_y, hip_z)
	for i in 2:
		var q := ank[i] - (hips + qp * Vector3(hip_w if i == 0 else -hip_w, -hip_y, hip_z)); var r := leg1 + leg2; if q.length() > r * 0.998: ank[i] -= q * (1.0 - r * 0.998 / q.length()); toe[i] = 0.4
		var ease := 1.0 - exp(-10.0 * dt); limb[i][0] = lerpf(limb[i][0], lerpf(0.6, 0.12, smoothstep(0.66, 0.9, k)), ease); limb[i][3] = lerpf(limb[i][3], lerpf(0.6, 0.32, smoothstep(0.66, 0.9, k)), ease)
	close = 0.15
# ------------------------------------------------------------------ on a chair, in the dumbwaiter, off the ground
func _sit(dt: float) -> void:
	var h: float = spot.get("seat", 0.47); weight = lerpf(weight, sin(t * 0.21 + seed) * 0.7, 1.0 - exp(-1.5 * dt)); hy = th; moving = false; go = 0.0; qp = turn(0.0, -13.0 * D, weight * 1.5 * D); hips = Vector3(weight * 0.012, h + 0.088 * size, -0.27) - qp * Vector3(0, -hip_y, hip_z)
	qc = turn(look.x * 0.35, 7.0 * D + tired * 9.0 * D - look.y * 0.12, -weight * 1.5 * D); qh = turn(clampf(look.x, -1.3, 1.3) * 0.96, clampf(-look.y * 0.8 + 0.05 + tired * 0.15, -0.9, 1.0), weight * 0.03); close = 0.24; pose_t = 3.0
	for i in 2:
		var s := 1.0 if i == 0 else -1.0; var g := _floor(X.origin + (_left(th) * s * 0.125 + _ahead(th) * (0.13 + 0.05 * s)) * size); ank[i] = X.affine_inverse() * _over(g, th, 0.0, _n); qf[i] = turn(0.17 * s, 0.0, 0.0); toe[i] = 0.0; pole[i] = Vector3(0.16 * s, 0.6, 1.0); at[i] = g; dir[i] = th + 0.17 * s
		own[i] = X * BodyMod.grip(Vector3(0.150 * s, h + 0.182 * size, 0.045 * size + 0.02 * s), Vector3(-0.30 * s, -0.12, 1.0), Vector3(-0.20 * s, -1.0, 0.0)); limb[i][0] = 0.4; limb[i][3] = 1.1
func _ride(_dt: float) -> void:
	hy = th; moving = false; go = 0.0; qp = turn(0.0, -4.0 * D, 0.0); hips = Vector3(0.0, 0.10 * size, -0.20) - qp * Vector3(0, -hip_y, hip_z); qc = turn(look.x * 0.25, 27.0 * D, 0.0); qh = turn(clampf(look.x, -1.1, 1.1), clampf(-look.y * 0.8 + 0.20, -0.4, 1.1), 0.0); close = 0.5
	for i in 2: var s := 1.0 if i == 0 else -1.0; ank[i] = Vector3(0.095 * s, ankle, 0.155 * size); qf[i] = turn(0.1 * s, 0.0, 0.0); toe[i] = 0.0; pole[i] = Vector3(0.10 * s, 1.0, 0.35); own[i] = X * BodyMod.grip(Vector3(0.115 * s, 0.40 * size, 0.165 * size), Vector3(-0.75 * s, -0.40, 0.55), Vector3(-0.35 * s, -0.15, -1.0)); limb[i][0] = 0.7; limb[i][3] = 1.2
func _air(dt: float) -> void:
	hy = lerp_angle(hy, th, 1.0 - exp(-6.0 * dt)); moving = false; go = 0.0; var up := clampf(vy / 2.5, -1.0, 1.0); var drop := clampf(-vy / 6.0, 0.0, 1.0); var kn := lerpf(0.90, 0.965, absf(up)); base = X.origin.y; qp = turn(0.0, (6.0 - 6.0 * drop) * D, 0.0); qc = turn(look.x * 0.3, (10.0 + 6.0 * drop) * D, 0.0); qh = turn(clampf(look.x, -1.1, 1.1), clampf(-look.y * 0.8 + 0.15 + drop * 0.25, -0.9, 1.0), 0.0); close = 0.12
	hips = Vector3(0, leg1 + leg2 + ankle - 0.03, 0) - qp * Vector3(0, -hip_y, hip_z)
	for i in 2:
		var s := 1.0 if i == 0 else -1.0; var j := hips + qp * Vector3(hip_w * s, -hip_y, hip_z); var L := (leg1 + leg2) * (kn - (0.07 if i == 1 and up > 0.0 else 0.0)); ank[i] = j + Vector3(0.03 * s, -1.0, (0.12 * drop - 0.13 * maxf(up, 0.0)) + (0.10 if i == 1 else -0.03)).normalized() * L; var ti := lerpf(34.0, 12.0, drop); qf[i] = turn(0.12 * s, ti * D, 0.0); toe[i] = 0.1; pole[i] = Vector3(0.14 * s, 0.1, 1.0)
		var A: PackedFloat32Array = limb[i]; var k := 1.0 - exp(-7.0 * dt); A[0] = lerpf(A[0], (18.0 + 22.0 * drop + 8.0 * s) * D, k); A[1] = lerpf(A[1], (22.0 + 26.0 * drop) * D, k); A[2] = lerpf(A[2], 0.5, k); A[3] = lerpf(A[3], (42.0 + 12.0 * drop) * D, k); limb[i] = A
# ------------------------------------------------------------------ gestures
## Wrists are measured from between the shoulders. The chest goes first, then the arm, the wrist and the fingers a little after: g is filled for time s of n.
var g := {"w": 0.0, "p": [Vector3.ZERO, Vector3.ZERO], "f": [Vector3.UP, Vector3.UP], "n": [Vector3.BACK, Vector3.BACK], "c": [null, null], "on": [0.0, 0.0], "chest": Vector3.ZERO, "head": Vector3.ZERO, "up": Vector2.ZERO, "wt": 0.0}
var mouth := Vector3(0, 0.17, 0.15)      # from between the shoulders, looking ahead
const FIST := [1.35, 1.45, 1.5, 1.5, 1.1]
const OPEN := [0.06, 0.05, 0.09, 0.14, 0.05]
func gesture(n: String, s: float, dur: float) -> void:
	var env := func(q: float) -> float: return smoothstep(0.0, 0.34, q) * (1.0 - smoothstep(dur - 0.42, dur - 0.04, q))
	var a: float = env.call(s); var b: float = env.call(s + 0.09); var c: float = env.call(s - 0.06); var d: float = env.call(s - 0.10); g.w = a; g.on = [0.0, 1.0]; g.chest = Vector3.ZERO; g.head = Vector3.ZERO; g.up = Vector2.ZERO; g.wt = 0.0; g.c = [null, null]
	var R := Vector3(-0.30, -0.30, 0.16); var pull := sin(PI * smoothstep(0.0, 0.30, s)) * (1.0 - smoothstep(0.24, 0.34, s))
	match n:
		"Wave":
			var w := sin((s - 0.25) * TAU * 1.75); var w2 := sin((s - 0.33) * TAU * 1.75); var fade := smoothstep(0.2, 0.45, s) * (1.0 - smoothstep(dur - 0.7, dur - 0.35, s)); g.p[1] = Vector3(-0.37 + 0.055 * w * fade, 0.13 + 0.012 * w * w, 0.23); g.f[1] = Vector3(0.05 + 0.34 * w2 * fade, 1.0, 0.06); g.n[1] = Vector3(0.10, -0.06, 1.0); g.c[1] = [0.10, 0.12, 0.18, 0.26, 0.10]; g.chest = Vector3(-2.0, 4.0, 2.6 + 0.8 * w * fade) * b; g.head = Vector3(-3.0, 0.0, -4.0) * b; g.wt = 0.7 * b; g.up = Vector2(0.0, 0.018) * a
		"Point": g.p[1] = Vector3(-0.115, -0.02 + 0.01 * sin(s * 2.6), 0.50 - 0.16 * pull); g.f[1] = Vector3(0.03, 0.03, 1.0); g.n[1] = Vector3(0.75, -0.66, 0.0); g.c[1] = [0.03, 1.25, 1.4, 1.45, 0.75]; g.chest = Vector3(4.0, 12.0 - 8.0 * pull, 0.0) * b; g.head = Vector3(-1.0, -2.0, 1.5) * b; g.wt = -0.55 * b; g.up = Vector2(0.0, 0.012) * a
		"Beckon":
			var w := 0.5 - 0.5 * cos(maxf(s - 0.3, 0.0) * TAU * 1.5); var w2 := 0.5 - 0.5 * cos(maxf(s - 0.38, 0.0) * TAU * 1.5); g.p[1] = Vector3(-0.23, -0.10 + 0.06 * w, 0.40 - 0.09 * w); g.f[1] = Vector3(0.18, 0.55 + 0.8 * w2, 1.0 - 1.25 * w2); g.n[1] = Vector3(0.10, 0.80 - 0.4 * w2, -0.55); g.c[1] = [0.15 + 0.55 * w2, 0.2 + 0.6 * w2, 0.28 + 0.65 * w2, 0.35 + 0.7 * w2, 0.2]; g.chest = Vector3(2.5 - 3.5 * w, 5.0, 1.0) * b; g.head = Vector3(1.0 - 4.5 * w2, 0.0, 3.0) * b; g.wt = 0.45 * b
		"Stop": g.p[1] = Vector3(-0.17, 0.02, 0.47 - 0.14 * pull); g.f[1] = Vector3(0.05, 1.0, 0.16); g.n[1] = Vector3(0.02, -0.05, 1.0); g.c[1] = [0.04, 0.03, 0.06, 0.10, 0.02]; g.chest = Vector3(-3.0 + 5.0 * pull, 8.0, 0.0) * b; g.head = Vector3(2.0, -2.0, 0.0) * b; g.wt = -0.5 * b; g.up = Vector2(0.0, 0.02) * a
		"ThumbsUp": var w := sin(maxf(s - 0.32, 0.0) * TAU * 2.0) * exp(-maxf(s - 0.32, 0.0) * 2.4); g.p[1] = Vector3(-0.185, -0.15 + 0.035 * w, 0.37); g.f[1] = Vector3(0.42, 0.08 + 0.12 * w, 1.0); g.n[1] = Vector3(1.0, 0.0, -0.35); g.c[1] = [1.4, 1.5, 1.5, 1.5, -0.35]; g.chest = Vector3(0.0, 4.0, 1.5) * b; g.head = Vector3(5.0 * sin(maxf(s - 0.5, 0.0) * TAU * 1.3) * exp(-maxf(s - 0.5, 0.0) * 1.4), 0.0, -3.0) * b; g.wt = 0.6 * b
		"Shush": g.p[1] = mouth + Vector3(-0.040, -0.172, 0.040 - 0.006 * sin(s * 3.0)); g.f[1] = Vector3(0.10, 1.0, -0.02); g.n[1] = Vector3(0.88, 0.0, -0.5); g.c[1] = [0.02, 1.25, 1.4, 1.45, 0.8]; g.chest = Vector3(7.0, 4.0, 0.0) * b; g.head = Vector3(3.0, 0.0, 0.0) * b; g.wt = -0.4 * b; g.up = Vector2(0.012, 0.016) * a
		"Shrug":
			var w := 1.0 - 0.45 * smoothstep(0.62, 1.0, s); g.on = [1.0, 1.0]; g.head = Vector3(3.0, 0.0, 8.5 * w) * d; g.chest = Vector3(-2.0, 0.0, -1.5) * b; g.up = Vector2(0.046, 0.042) * w * a; g.wt = 0.35 * b
			for i in 2: var q := 1.0 if i == 0 else -1.0; g.p[i] = Vector3((0.345 + 0.02 * i) * q, -0.26 + 0.03 * w + 0.012 * i, 0.235); g.f[i] = Vector3(0.70 * q, -0.05, 0.75); g.n[i] = Vector3(0.12 * q, 1.0, 0.12); g.c[i] = [0.18, 0.22, 0.30, 0.38, 0.12]
		"Clap":
			var q0 := maxf(s - 0.32, 0.0) * 2.9; var w := absf(sin(PI * q0)) * (1.0 - smoothstep(dur - 0.6, dur - 0.4, s)); w = pow(w, 0.8); g.on = [1.0, 1.0]; g.chest = Vector3(2.0 + 0.8 * w, 0.0, 0.0) * b; g.head = Vector3(-2.0 - 1.6 * w, 0.0, 3.0) * b; g.up = Vector2(0.01, 0.01) * a; g.wt = -0.3 * b
			for i in 2: var q := 1.0 if i == 0 else -1.0; g.p[i] = Vector3((0.030 + 0.105 * w) * q + 0.012, -0.135 - 0.015 * q, 0.315 + 0.01 * w); g.f[i] = Vector3((-0.10 + 0.16 * w) * q, 0.62 + 0.10 * q, 0.80); g.n[i] = Vector3(-q, -0.10, 0.05); g.c[i] = [0.12, 0.12, 0.16, 0.22, 0.12]
		"Dance": var w := s * TAU * 1.0; g.on = [0.0, 0.0]; g.w = 0.0; g.wt = sin(w) * 1.1 * b
	for v in ["chest", "head"]: g[v] = g[v] * D
	g.p[1] = R.lerp(g.p[1], clampf(a * 1.4, 0.0, 1.0)) if n not in ["Shrug", "Clap", "Dance"] else g.p[1]; g.w = maxf(a, 0.0); g.late = c
