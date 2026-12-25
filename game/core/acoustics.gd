class_name Acoustics
extends Node
## How the building carries sound, worked out from the stage itself.
##  - Every room has a volume and a surface; each surface, prop, curtain and person soaks up its share of sound, which gives the
##    room's decay time per octave band (Eyring's formula, with the air's own loss) and how loud its echo is.
##  - Every doorway, window, stair and hole is a path. Sound takes the best route through them, loses a little at every corner
##    (Maekawa's barrier curve: treble bends worst), and arrives from the opening, not through the wall.
##  - A closed door or a wall lets through what its weight lets through (transmission loss), bass first.
##  - Rooms joined by an open door share their echo.
## Bands are octaves at 125, 500, 2000 and 4000 Hz, kept in a Vector4. Losses are in dB, positive = quieter.
const C := 343.0
const AIR := Vector4(0.0004, 0.0024, 0.0096, 0.029)
## absorption of a square metre (published octave-band tables)
const ABS := {
	"plaster": Vector4(.02, .04, .04, .03), "lath": Vector4(.18, .11, .08, .07), "brick": Vector4(.03, .03, .05, .07), "stone": Vector4(.02, .03, .04, .05), "wood": Vector4(.15, .10, .06, .07), "boards": Vector4(.19, .13, .10, .11),
	"glass": Vector4(.35, .18, .07, .04), "sheer": Vector4(.05, .20, .40, .45), "heavy": Vector4(.12, .50, .70, .65), "one": Vector4(.06, .25, .35, .33), "rug": Vector4(.05, .20, .45, .50), "water": Vector4(.01, .01, .02, .02), "litter": Vector4(.02, .06, .14, .20), "concrete": Vector4(.01, .02, .02, .03)}
## what one object soaks up, in square metres of perfect absorber
const THING := {"sofa": Vector4(1.2, 2.2, 2.4, 2.2), "bed": Vector4(1.4, 2.8, 3.0, 2.8), "mattress": Vector4(1.0, 2.0, 2.2, 2.0), "chair": Vector4(.10, .15, .15, .12), "ArmChair": Vector4(.6, 1.0, 1.0, .9), "GreenChair": Vector4(.5, .9, .9, .8), "sheet": Vector4(.2, .6, .9, .9), "Ottoman": Vector4(.3, .5, .5, .5),
	"bookshelf": Vector4(.5, .9, 1.0, .9), "books": Vector4(.03, .08, .12, .12), "clothes": Vector4(.1, .3, .5, .5), "blanket": Vector4(.1, .4, .6, .6), "quilt": Vector4(.2, .6, .8, .8), "coat": Vector4(.1, .3, .4, .4), "rag": Vector4(.02, .06, .1, .1), "box": Vector4(.12, .15, .15, .15), "crate": Vector4(.12, .12, .10, .10), "cabinet": Vector4(.5, .3, .2, .2),
	"Cabinet": Vector4(.6, .35, .2, .2), "Commode": Vector4(.4, .25, .15, .15), "table": Vector4(.2, .15, .1, .1), "piano": Vector4(.8, .5, .4, .4), "papers": Vector4(.01, .05, .1, .12), "newspapers": Vector4(.01, .05, .1, .12), "pillow": Vector4(.05, .15, .2, .2), "shelves": Vector4(.3, .3, .3, .3), "barrel": Vector4(.15, .12, .1, .1), "coal": Vector4(.02, .05, .08, .08), "bag": Vector4(.05, .15, .2, .2), "plaster_heap": Vector4(.05, .12, .2, .2)}
const PERSON := Vector4(.2, .45, .55, .55)
## transmission loss. An old panel door with gaps all round measures about STC 20; the walls are lath and plaster on studs
const TL := {"door": Vector4(12, 17, 21, 21), "pane": Vector4(17, 22, 27, 27), "wall": Vector4(20, 32, 41, 44), "floor": Vector4(20, 33, 43, 48), "outer": Vector4(23, 35, 45, 48), "ground": Vector4(38, 48, 56, 60), "hatch": Vector4(9, 14, 18, 18), "none": Vector4.ZERO}
const FAR := 34.0
class Room:
	var id := ""; var level := ""; var y := 0.0; var h := 3.0; var floor_a := 0.0; var vol := 1.0; var surf := 1.0; var per := 0.0; var skin := Vector4.ZERO; var soak := Vector4.ZERO; var at := Vector3.ZERO; var tone := "amb_house"; var ports: Array = []
	var a := Vector4.ONE; var t := Vector4.ONE      # total absorption, decay time
class Port:
	var i := 0; var a := ""; var b := ""; var p := Vector3.ZERO; var n := Vector3.BACK; var u := Vector3.RIGHT; var w := 1.0; var h := 2.0; var area := 2.0; var tl := Vector4.ZERO; var open := 1.0; var gate := Callable(); var tau := Vector4.ONE
var w: Node
var rooms := {}
var ports: Array[Port] = []
var ears: Array = []           # one per local player: {p, room, dist[], loss[], rev[], from[]}
var tick := 0.0
var slow := 0.0
var cost_ms := 0.0
var serial := -1.0
func build(world: Node) -> void:
	w = world; name = "Acoustics"; var b: StageBuilder = w.builder
	for id in b.rooms:
		var r: Dictionary = b.rooms[id]; var q := Room.new(); q.id = id; q.level = r.def.level; q.y = r.y; q.h = r.h; var per := 0.0; var ar := 0.0; var poly: PackedVector2Array = r.poly; var mid := Vector2.ZERO
		for i in poly.size(): var c := poly[i]; var d := poly[(i + 1) % poly.size()]; ar += c.cross(d) * .5; per += c.distance_to(d); mid += c / poly.size()
		q.floor_a = absf(ar); var attic: bool = r.def.has("roof"); q.vol = q.floor_a * q.h * (.62 if attic else 1.0); var wall := per * q.h * (.6 if attic else 1.0); q.surf = q.floor_a * 2.0 + wall; q.at = Vector3(mid.x, q.y + 1.4, mid.y); q.tone = {"cellar": "amb_cellar", "attic": "amb_attic"}.get(q.level, "amb_house")
		if w.def.has("prep"): q.tone = "amb_garage"
		var st: Dictionary = r.st; var solid: bool = st.has("wall_solid") or q.level == "cellar"; var ruin := float(st.get("wall", {}).get("lath", .2)) if st.get("wall") is Dictionary else .2; var skin: Vector4 = ABS.boards if attic or w.def.has("prep") else ABS.brick if solid else ABS.plaster.lerp(ABS.lath, ruin)
		var fl: Vector4 = ABS.stone if solid else ABS.concrete if w.def.has("prep") else ABS.wood; var up: Vector4 = ABS.boards if solid or attic or w.def.has("prep") else ABS.plaster.lerp(ABS.lath, .35)
		q.soak = skin * wall + (fl + ABS.litter * (.0 if w.def.has("prep") else .15 if solid else .45)) * q.floor_a + up * q.floor_a; q.per = per; q.skin = skin; rooms[id] = q
	for o in b.openings:
		if not o.has("_x"): continue
		var s: Array = o.get("_sides", []); if s.is_empty(): continue
		var x: Transform3D = o._x; var k: String = o.get("type", ""); var p := _port(s[0], s[1] if s.size() > 1 else "", x.origin + Vector3.UP * float(o.h) * .5, x.basis.z.normalized(), x.basis.x.normalized(), float(o.w), float(o.h))
		if k == "window":
			p.tl = TL.pane; p.open = clampf(float(o.get("broken", 0.0)) * .35, 0.0, 1.0) * (.25 if o.has("boards") else 1.0); var cu: String = o.get("curtain", ""); var ar := p.area
			if rooms.has(p.a): rooms[p.a].soak += (ABS.glass * (1.0 - p.open)) * ar + (ABS[cu] * ar * 1.3 if ABS.has(cu) else Vector4.ZERO)
		elif k == "transom": p.tl = TL.pane; p.open = 0.0
		elif o.has("door"): p.tl = TL.door; p.open = 0.0; _hang(p, o.id, func(d: Node) -> float: return clampf(2.0 * sin(absf(d.a) * .5), 0.0, 1.0))
		elif k == "hatch": p.tl = TL.hatch; p.open = .12
		elif k == "panel": p.tl = TL.hatch; p.open = .02; _hang(p, o.id, func(d: Node) -> float: return maxf(.02, float(d.up)))
	for h in b.holes:
		var c := Vector2((h.rect[0] + h.rect[2]) * .5, (h.rect[1] + h.rect[3]) * .5); var up := b.room_at(h.level, c); var below := ""; var ly := float(b.levels[h.level].y); var by := -INF
		for l in b.levels: var yy := float(b.levels[l].y); if yy < ly - .1 and yy > by and b.room_at(l, c) != "": by = yy; below = b.room_at(l, c)
		if up == "" or below == "": continue
		var p := _port(up, below, Vector3(c.x, ly - .1, c.y), Vector3.UP, Vector3.RIGHT, float(h.rect[2]) - float(h.rect[0]), float(h.rect[3]) - float(h.rect[1])); p.tl = TL.none; p.open = {"register": .5}.get(h.kind, 1.0)
	for id in b.rooms:      # shafts run on from floor to floor
		if not b.rooms[id].def.get("no_floor", false): continue
		var c := Vector2(rooms[id].at.x, rooms[id].at.z); var below := ""; var by := -INF
		for l in b.levels: var yy := float(b.levels[l].y); if yy < rooms[id].y - .5 and yy > by and b.room_at(l, c) != "": by = yy; below = b.room_at(l, c)
		if below: _port(id, below, Vector3(c.x, rooms[id].y - .1, c.y), Vector3.UP, Vector3.RIGHT, 1.0, 1.0)
	for f in w.weak:
		var c := Vector2((f.q[0] + f.q[2]) * .5, (f.q[1] + f.q[3]) * .5); var below := ""; var by := -INF
		for l in b.levels: var yy := float(b.levels[l].y); if yy < f.y - .5 and yy > by and b.room_at(l, c) != "": by = yy; below = b.room_at(l, c)
		if below: var p := _port(f.room.def.id, below, Vector3(c.x, f.y - .1, c.y), Vector3.UP, Vector3.RIGHT, f.q[2] - f.q[0], f.q[3] - f.q[1]); p.tl = TL.floor; p.gate = func() -> float: return 1.0 if f.broken else 0.0
	for i in w.props.items:
		var r: String = i.get("room", ""); var m := str(i.get("m", i.get("model", ""))); if not rooms.has(r) or m == "": continue
		if m.ends_with("rug"): rooms[r].soak += ABS.rug * 4.5; continue
		for k in THING: if m.contains(k): rooms[r].soak += THING[k]; break
	refresh()
func _port(a: String, b: String, p: Vector3, n: Vector3, u: Vector3, ww: float, h: float) -> Port:
	var q := Port.new(); q.i = ports.size(); q.a = a; q.b = b; q.p = p; q.n = n; q.u = u; q.w = ww; q.h = h; q.area = maxf(ww * h, .05); ports.append(q)
	for r in [a, b]: if rooms.has(r): rooms[r].ports.append(q)
	return q
func _hang(p: Port, id: String, f: Callable) -> void:
	for d in w.builder.actors.get_children():
		if str(d.get("id")) != id: continue
		p.gate = func() -> float: return f.call(d) if is_instance_valid(d) else 1.0
		return
static func pw(db: Vector4) -> Vector4: return Vector4(pow(10.0, -db.x * .1), pow(10.0, -db.y * .1), pow(10.0, -db.z * .1), pow(10.0, -db.w * .1))
static func db(e: Vector4) -> Vector4: return Vector4(_d(e.x), _d(e.y), _d(e.z), _d(e.w))
static func _d(x: float) -> float: return -10.0 * log(maxf(x, 1e-9)) / log(10.0)
## how much of each band every opening lets through, and with that every room's decay
func refresh() -> void:
	var sum := 0.0
	for p in ports: if p.gate.is_valid(): p.open = p.gate.call()
	for p in ports: p.tau = Vector4.ONE * p.open + pw(p.tl) * (1.0 - p.open); sum += p.open * (p.i + 1)
	if absf(sum - serial) > .02: serial = sum; tick = 0.0
	var heads := {}; for q in (w.players() if w.session else []): heads[q.room] = heads.get(q.room, 0) + 1
	for id in rooms:
		var r: Room = rooms[id]; var a := r.soak + PERSON * float(heads.get(id, 0)); var vol := r.vol; var wet := clampf((w.water_y - r.y) if w.water_node else 0.0, 0.0, r.h - .3)
		var surf := r.surf
		if wet > .02: a += (ABS.water - ABS.stone - ABS.litter * .15) * r.floor_a - r.skin * r.per * wet; vol -= r.floor_a * wet; surf -= r.per * wet
		for p: Port in r.ports:
			var o: String = p.b if p.a == id else p.a; var s := p.tau * p.area
			if rooms.has(o): var q: Vector4 = rooms[o].soak; s = Vector4(s.x * q.x / (q.x + s.x), s.y * q.y / (q.y + s.y), s.z * q.z / (q.z + s.z), s.w * q.w / (q.w + s.w))     # some of it comes back
			a += s
		r.a = a; for k in 4: r.t[k] = .161 * vol / (-surf * log(1.0 - clampf(a[k] / surf, .01, .95)) + AIR[k] * vol)
## a corner costs what the detour round it costs; `d` is that detour in metres
static func bend(d: float) -> Vector4:
	if d < .002: return Vector4.ZERO
	var k := 40.0 * d / C; return Vector4(_b(k * 125.0), _b(k * 500.0), _b(k * 2000.0), _b(k * 4000.0))
static func _b(n: float) -> float: return minf(10.0 * log(1.0 + n) / log(10.0), 24.0)
## where a line from a to b would slip through the opening, or the edge nearest to it
static func through(p: Port, a: Vector3, b: Vector3) -> Vector3:
	var d := b - a; var k := d.dot(p.n); var x := a + d * clampf((p.p - a).dot(p.n) / k, 0.0, 1.0) if absf(k) > .001 else p.p; var v := p.n.cross(p.u); var o := x - p.p
	return p.p + p.u * clampf(o.dot(p.u), -p.w * .5, p.w * .5) + v * clampf(o.dot(v), -p.h * .5, p.h * .5)
static func mean(v: Vector4) -> float: return v.x * .15 + v.y * .4 + v.z * .3 + v.w * .15
## best way from one listener to every opening in the house
func _spread(e: Dictionary) -> void:
	var n := ports.size(); var dist := PackedFloat32Array(); dist.resize(n); dist.fill(INF); var score := PackedFloat32Array(); score.resize(n); score.fill(INF); var loss := []; loss.resize(n); var rev := []; rev.resize(n); var first := PackedInt32Array(); first.resize(n); var prev: Array[Vector3] = []; prev.resize(n); var into := []; into.resize(n); var todo := []
	var push := func(i: int, from: Vector3, room: String, d0: float, l0: Vector4, r0: Vector4, f: int) -> void:
		var p := ports[i]; var d := d0 + from.distance_to(p.p); if d > FAR: return
		var l := l0 + db(p.tau); var sc := 20.0 * log(maxf(d, 1.0)) / log(10.0) + mean(l); if sc >= score[i]: return
		var near: float = 4.0 * PI * d * d; var s := db(p.tau * p.area); var a: Vector4 = rooms[room].a if rooms.has(room) else Vector4.ONE * near
		var g := Vector4(maxf(s.x + 10.0 * log(a.x) / log(10.0), 0.0), maxf(s.y + 10.0 * log(a.y) / log(10.0), 0.0), maxf(s.z + 10.0 * log(a.z) / log(10.0), 0.0), maxf(s.w + 10.0 * log(a.w) / log(10.0), 0.0))
		score[i] = sc; dist[i] = d; loss[i] = l; rev[i] = r0 + g; first[i] = i if f < 0 else f; prev[i] = from; into[i] = p.b if p.a == room else p.a
		if not todo.has(i): todo.append(i)
	var start: Array = rooms[e.room].ports if rooms.has(e.room) else ports.filter(func(q: Port) -> bool: return q.b == "" or q.a == "")
	for p: Port in start: push.call(p.i, e.p, e.room, 0.0, Vector4.ZERO, Vector4.ZERO, -1)
	while todo:
		var bi := 0; for k in range(1, todo.size()): if score[todo[k]] < score[todo[bi]]: bi = k
		var i: int = todo[bi]; todo.remove_at(bi); var r: String = into[i]; if not rooms.has(r) or score[i] > 62.0: continue
		for q: Port in rooms[r].ports:
			if q.i == i: continue
			var c := through(ports[i], prev[i], q.p); push.call(q.i, ports[i].p, r, dist[i], loss[i] + bend(prev[i].distance_to(c) + c.distance_to(q.p) - prev[i].distance_to(q.p)), rev[i], first[i])
	e.dist = dist; e.loss = loss; e.rev = rev; e.first = first; e.prev = prev; e.into = into
## what `e` hears of a sound at `s` in `room`: loss per band, how far it has come, which way it comes from, and what is lost of its echo
func hear(e: Dictionary, s: Vector3, room: String) -> Dictionary:
	if room == e.room:
		var l := Vector4.ZERO; if room != "" and _behind(e.p, s): l = bend(.12)
		return {"loss": l, "d": e.p.distance_to(s), "at": s, "rev": Vector4.ZERO, "here": true}
	var out := {"loss": Vector4.ONE * 90.0, "d": e.p.distance_to(s), "at": s, "rev": Vector4.ONE * 90.0, "here": false}; var best := INF; var list: Array = rooms[room].ports if rooms.has(room) else ports.filter(func(q: Port) -> bool: return q.b == "" or q.a == "")
	for p: Port in list:
		if e.dist[p.i] == INF or e.into[p.i] != room: continue
		var c := through(p, e.prev[p.i], s); var d: float = e.dist[p.i] - e.prev[p.i].distance_to(p.p) + e.prev[p.i].distance_to(c) + c.distance_to(s); var l: Vector4 = e.loss[p.i] + bend(e.prev[p.i].distance_to(c) + c.distance_to(s) - e.prev[p.i].distance_to(s)); var sc := 20.0 * log(maxf(d, 1.0)) / log(10.0) + mean(l)
		if sc < best: best = sc; var f := ports[e.first[p.i]]; var ap: Vector3 = c if f == p else f.p; out.loss = l; out.d = d; out.at = e.p + (ap - e.p).normalized() * d if e.p.distance_to(ap) > .3 else s; out.rev = e.rev[p.i]; out["port"] = f.i
	# straight through the structure as well: quiet and dull, but it is how you hear someone upstairs
	var solid := walls(e.p, s); var real: float = e.p.distance_to(s); var sum := pw(out.loss) / maxf(out.d * out.d, 1.0) + pw(solid) / maxf(real * real, 1.0)
	if 20.0 * log(maxf(real, 1.0)) / log(10.0) + mean(solid) < best: out.at = s; out.d = real; out.erase("port"); out["wall"] = true
	out.loss = db(sum * maxf(out.d * out.d, 1.0)); out.rev = db(pw(out.rev) + pw(solid + Vector4.ONE * 3.0)); return out
## loss of everything solid between two points
func walls(a: Vector3, b: Vector3) -> Vector4:
	var n := clampi(ceili(a.distance_to(b) / .45), 2, 60); var l := Vector4.ZERO; var last: Array = w.locate(a)
	for i in range(1, n + 1):
		var q: Array = w.locate(a.lerp(b, float(i) / n)); if q == last: continue
		if q[0] != last[0] and q[1] != "" and last[1] != "": l += TL.floor
		elif q[1] != last[1]: l += TL.outer if q[1] == "" or last[1] == "" else TL.ground if q[0] == "cellar" else TL.wall
		last = q
	return Vector4(minf(l.x, 70), minf(l.y, 80), minf(l.z, 95), minf(l.w, 100)) if l != Vector4.ZERO else TL.wall
func _behind(a: Vector3, b: Vector3) -> bool:
	var d := b - a; if d.length() < 1.2: return false
	var q := PhysicsRayQueryParameters3D.create(a, b - d.normalized() * .45, 1); return not w.get_world_3d().direct_space_state.intersect_ray(q).is_empty()
## the listener who gets the most of it
func best(s: Vector3, room: String) -> Dictionary:
	var o := {}; var bs := INF
	for e in ears: var h := hear(e, s, room); var sc := 20.0 * log(maxf(h.d, 1.0)) / log(10.0) + mean(h.loss); if sc < bs: bs = sc; o = h; o["ear"] = e
	return o
func _physics_process(dt: float) -> void:
	tick -= dt; slow -= dt; if slow < 0.0: slow = .2; refresh()
	var ps: Array = (w.players() if w.session else []).filter(func(q: Node) -> bool: return q.local); var moved := ears.size() != ps.size()
	for i in mini(ps.size(), ears.size()): if ears[i].room != ps[i].room or ears[i].p.distance_squared_to(ps[i].eye_pos()) > .09: moved = true
	if tick > 0.0 and not moved or ps.is_empty(): return
	if tick > .45: return      # never more often than ten times a second
	var t := Time.get_ticks_usec(); tick = .5; ears.clear()
	for q in ps: var e := {"p": q.eye_pos(), "room": q.room}; _spread(e); ears.append(e)
	cost_ms = (Time.get_ticks_usec() - t) / 1000.0
## share of a place's own sound (its drips, its wind) that reaches the listener, per band, 0..1. `tone` "" is the open air
func leak(tone: String) -> Vector4:
	var top := Vector4.ZERO
	for e in ears:
		var here: String = rooms[e.room].tone if rooms.has(e.room) else ""; if here == tone: return Vector4.ONE
		var sum := Vector4.ZERO
		for p in ports: if e.dist[p.i] < INF and (rooms[e.into[p.i]].tone if rooms.has(e.into[p.i]) else "") == tone: sum += pw(e.rev[p.i])
		top = Vector4(maxf(top.x, sum.x), maxf(top.y, sum.y), maxf(top.z, sum.z), maxf(top.w, sum.w))
	return top.clamp(Vector4.ZERO, Vector4.ONE)
## the openings outdoors comes in by, loudest first: [[position, share], ...]
func vents(n: int) -> Array:
	var o := []; if ears.is_empty() or not rooms.has(ears[0].room): return o
	var e: Dictionary = ears[0]
	for p in ports: if (p.a == "" or p.b == "") and e.dist[p.i] < INF: var f := ports[e.first[p.i]]; o.append([f.p, pw(e.rev[p.i]).y, f.i])
	o.sort_custom(func(a, b) -> bool: return a[1] > b[1]); var seen := {}; var out := []
	for q in o: if not seen.has(q[2]): seen[q[2]] = true; out.append(q); if out.size() == n: break
	return out
## first echoes off the nearest walls to the left and right: [[seconds, dB], ...]
func slaps(cam: Node3D, room: String) -> Array:
	var o := []; var s: PhysicsDirectSpaceState3D = w.get_world_3d().direct_space_state; var a := cam.global_position
	for d in [-cam.global_basis.x, cam.global_basis.x]:
		var h := s.intersect_ray(PhysicsRayQueryParameters3D.create(a, a + d * 14.0, 1)); var r := 14.0 if h.is_empty() else a.distance_to(h.position); var k: Room = rooms.get(room); var keep := 1.0 - clampf(k.a.y / k.surf, 0.0, .9) if k else .5
		o.append([2.0 * maxf(r, .5) / C, -20.0 * log(1.0 + 2.0 * r) / log(10.0) + 10.0 * log(keep) / log(10.0) - (0.0 if not h.is_empty() else 30.0)])
	return o
