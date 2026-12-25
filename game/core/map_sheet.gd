class_name MapSheet
extends Node
## The paper plan. One SubViewport redrawn only when something changes, shown on whichever board is in someone's hands.
const PX := Vector2(1080, 1440)
var ses: Session
var vp: SubViewport
var page_: Page
var level := "first"
var cursor := Vector2(0.5, 0.5)
var cursor_on := false
var live := []
var ghost := {}
var board := AABB()
var levels := []
var ext := Rect2()
class Page extends Control:
	var m: MapSheet
	func _draw() -> void: m.paint(self)
func setup(s: Session) -> void:
	ses = s; vp = SubViewport.new(); vp.size = Vector2i(PX); vp.disable_3d = true; vp.render_target_update_mode = SubViewport.UPDATE_ONCE; add_child(vp); page_ = Page.new(); page_.m = self; page_.size = PX; vp.add_child(page_); levels = ses.world.def.levels.map(func(l): return l.id)
	var first := true
	for r in ses.world.builder.rooms.values(): for v in r.poly: ext = Rect2(v, Vector2.ZERO) if first else ext.expand(v); first = false
	ext = ext.grow(0.8); if not levels.has(level): level = levels[0]
	board = Kit.mesh("map_board").get_aabb()
func dirty() -> void: page_.queue_redraw(); vp.render_target_update_mode = SubViewport.UPDATE_ONCE
func page(l: String) -> void: if l != level: level = l; Sfx.ui("paper", -16.0); dirty()
func turn(d: int) -> void: page(levels[wrapi(levels.find(level) + d, 0, levels.size())])
func _scale() -> float: return minf((PX.x - 70) / ext.size.x, (PX.y - 190) / ext.size.y)
func to_px(p: Vector2) -> Vector2: return PX * 0.5 + Vector2(0, 26) + (p - ext.get_center()) * _scale()
func room_uv(r: String) -> Vector2:
	var c := Vector2.ZERO; if not ses.world.builder.rooms.has(r): return Vector2(0.5, 0.5)
	var py: Array = Array(ses.world.builder.rooms[r].poly); for v in py: c += v / py.size()
	return to_px(c) / PX
func _size() -> Vector2: var w := board.size.x * 0.90; return Vector2(w, w * PX.y / PX.x)
func local_point(uv: Vector2) -> Vector3: var s := _size(); return Vector3((uv.x - 0.5) * s.x, board.end.y + 0.004, (uv.y - 0.5) * s.y + board.get_center().z + board.size.z * 0.02)
func attach(held: Node3D) -> void:
	var q := MeshInstance3D.new(); q.name = "sheet"; q.mesh = Paper.sheet_mesh(_size().x, _size().y, 0.002); var m := Paper.mat(vp.get_texture()); m.albedo_color = Color(0.95, 0.94, 0.9); q.material_override = m; q.position = Vector3(0, board.end.y + 0.002, board.get_center().z + board.size.z * 0.02); q.gi_mode = GeometryInstance3D.GI_MODE_DISABLED; held.add_child(q); dirty()
	var pc := Kit.inst("pencil") if Kit.has("pencil") else null; if pc: pc.name = "pencil"; held.add_child(pc); pc.position = Vector3(board.size.x * 0.46, board.end.y + 0.006, 0.0)
func needle(p: Player) -> void:
	var h := p.rig.held; if not h.has_node("compass"): var c := Kit.inst("seadogs_compass"); c.name = "compass"; h.add_child(c); var b := Kit.aabb(c); c.scale *= 0.055 / maxf(b.size.x, 0.001); c.position = Vector3(board.size.x * 0.40, board.end.y + 0.002, board.end.z - 0.045)
	if not h.has_node("ndl"): var n := MeshInstance3D.new(); n.name = "ndl"; var bx := BoxMesh.new(); bx.size = Vector3(0.0035, 0.001, 0.036); n.mesh = bx; var mt := StandardMaterial3D.new(); mt.albedo_color = Color(0.6, 0.06, 0.04); mt.emission_enabled = true; mt.emission = Color(0.25, 0.02, 0.01); n.material_override = mt; h.add_child(n); n.position = Vector3(board.size.x * 0.40, board.end.y + 0.026, board.end.z - 0.045)
	var nd: Node3D = h.get_node("ndl"); var hy := atan2(-h.global_basis.z.x, -h.global_basis.z.z) if absf(h.global_basis.y.y) > 0.2 else p.yaw; nd.rotation.y = -hy + sin(Time.get_ticks_msec() * 0.002) * 0.05
func erase_last(pid: int) -> void:
	var best := ""; for k in World.state._map.strokes: if World.state._map.strokes[k].l == level and (best == "" or int(k.get_slice("_", 1)) > int(best.get_slice("_", 1))): best = k
	if best: World.act("_map", "set", {"strokes": {best: null}}, pid)
# ---- drawing
func _wob(a: Vector2, b: Vector2, sd: float) -> PackedVector2Array:
	var o := PackedVector2Array(); var L := a.distance_to(b); var n := maxi(2, int(L / 22.0)); var nn := (b - a).orthogonal().normalized()
	for i in n + 1: var t := i / float(n); o.append(a.lerp(b, t) + nn * (sin(t * 5.0 + sd) * 1.6 + sin(t * 13.0 + sd * 2.0) * 0.8))
	return o
func paint(c: Control) -> void:
	c.draw_rect(Rect2(Vector2.ZERO, PX), Color(0.80, 0.755, 0.63)); c.draw_texture_rect(Mats.tex("yellow_plaster", "diff"), Rect2(-200, -100, 1700, 1700), false, Color(0.80, 0.74, 0.60, 0.30)); var g := Color(0.35, 0.45, 0.55, 0.16)
	for i in range(0, int(PX.x), 30): c.draw_line(Vector2(i, 0), Vector2(i, PX.y), g, 1.0)
	for i in range(0, int(PX.y), 30): c.draw_line(Vector2(0, i), Vector2(PX.x, i), g, 1.0)
	var ink := Color(0.16, 0.16, 0.20, 0.88); var f := Paper.font("hand"); var bl = ses.world.builder; var nm := ""
	for l in ses.world.def.levels: if l.id == level: nm = l.get("name", l.id)
	c.draw_string(f, Vector2(50, 96), "%s — %s" % [ses.world.def.name, nm], HORIZONTAL_ALIGNMENT_LEFT, PX.x - 190, 58, ink); var np := Vector2(PX.x - 80, 96); c.draw_polyline(_wob(np + Vector2(0, 34), np - Vector2(0, 30), 1.0), ink, 3.0); c.draw_polyline(PackedVector2Array([np + Vector2(-9, -16), np - Vector2(0, 30), np + Vector2(9, -16)]), ink, 3.0); c.draw_string(f, np + Vector2(-9, 62), "N", HORIZONTAL_ALIGNMENT_LEFT, -1, 28, ink)
	var rooms: Dictionary = World.state._map.rooms
	for id in bl.rooms:
		var r: Dictionary = bl.rooms[id]; if r.def.level != level or not (rooms.has(id) or ghost.get("room", "") == id): continue
		var k: float = 1.0 if rooms.has(id) else clampf(ghost.t, 0, 1); var py: Array = Array(r.poly); var ce := Vector2.ZERO; for v in py: ce += v / py.size()
		var fl := PackedVector2Array(); for v in py: fl.append(to_px(v))
		if k >= 1.0: c.draw_colored_polygon(fl, Color(0.95, 0.92, 0.82, 0.42))
		for i in py.size():
			if (i + 1) / float(py.size()) > k + 0.001 and k < 1.0: continue
			var a: Vector2 = py[i]; var b: Vector2 = py[(i + 1) % py.size()]; var cuts := []; var L := a.distance_to(b); var d := (b - a) / maxf(L, 0.001)
			for o in bl.openings:
				if o.level != level or o.get("type", "") in ["skip", "hatch", "transom"]: continue
				var q := Vector2(o.at[0], o.at[1]); var t := (q - a).dot(d); if t < 0 or t > L or absf((q - a).cross(d)) > 0.12: continue
				cuts.append([t - o.w * 0.5, t + o.w * 0.5, o])
			cuts.sort_custom(func(x, y): return x[0] < y[0]); var s := 0.0
			for q in cuts: 
				c.draw_polyline(_wob(to_px(a + d * s), to_px(a + d * q[0]), i + s), ink, 6.0, true); s = q[1]; var pa := to_px(a + d * q[0]); var pb := to_px(a + d * q[1])
				if q[2].get("type", "") == "window": var n2 := d.orthogonal() * 3.0; c.draw_line(pa + n2, pb + n2, ink, 2.4, true); c.draw_line(pa - n2, pb - n2, ink, 1.6, true)
				elif q[2].has("door"): var inn := d.orthogonal() * (1.0 if (ce - a).cross(d) < 0 else -1.0); c.draw_arc(pa, pa.distance_to(pb), (inn * 1.0).angle(), d.angle() + (TAU if absf(wrapf(d.angle() - inn.angle(), -PI, PI) + inn.angle() - d.angle()) > 0.01 else 0.0) if false else inn.angle() + wrapf(d.angle() - inn.angle(), -PI, PI), 14, Color(ink, 0.45), 1.6, true)
			c.draw_polyline(_wob(to_px(a + d * s), to_px(b), i + s), ink, 6.0, true)
		if k >= 1.0:
			var nme: String = r.def.name; var bb := Rect2(fl[0], Vector2.ZERO); for v in fl: bb = bb.expand(v)
			var fs := 32; while f.get_multiline_string_size(nme, HORIZONTAL_ALIGNMENT_CENTER, bb.size.x - 10, fs).y > bb.size.y - 8 or f.get_string_size(nme.split(" ")[0], HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x > bb.size.x - 8: fs -= 1; if fs < 12: break
			c.draw_multiline_string(f, Vector2(bb.position.x + 5, to_px(ce).y - f.get_multiline_string_size(nme, HORIZONTAL_ALIGNMENT_CENTER, bb.size.x - 10, fs).y * 0.5 + fs * 0.8), nme, HORIZONTAL_ALIGNMENT_CENTER, bb.size.x - 10, fs, -1, ink)
	for s in ses.world.def.get("stairs", []): _stair(c, s, rooms, ink)
	for h in ses.world.def.get("holes", []): if h.level == level and h.kind in ["collapse", "hatch"]: var rm = bl.room_at(level, Vector2((h.rect[0] + h.rect[2]) * .5, (h.rect[1] + h.rect[3]) * .5)); if rooms.has(rm): var a := to_px(Vector2(h.rect[0], h.rect[1])); var b := to_px(Vector2(h.rect[2], h.rect[3])); var red := Color(0.55, 0.12, 0.08, 0.8); for i in 6: c.draw_line(Vector2(lerpf(a.x, b.x, i / 6.0), a.y), Vector2(lerpf(a.x, b.x, (i + 1) / 6.0), b.y), red, 2.0, true)
	for w in ses.world.weak: if w.broken and w.room.def.level == level and rooms.has(w.room.def.id): var a := to_px(Vector2(w.q[0], w.q[1])); var b := to_px(Vector2(w.q[2], w.q[3])); var red := Color(0.55, 0.12, 0.08, 0.9); c.draw_line(a, b, red, 4.0, true); c.draw_line(Vector2(a.x, b.y), Vector2(b.x, a.y), red, 4.0, true)
	for s in World.state._map.strokes.values(): if s.l == level: _stroke(c, s.p, Color(0.45, 0.10, 0.08, 0.85))
	_stroke(c, live, Color(0.45, 0.10, 0.08, 0.85))
	for k in World.state._map.pins:
		var q: Dictionary = World.state._map.pins[k]; if q.l != level: continue
		var at := to_px(Vector2(q.x, q.z)); var tx := ses_photo(k); var sz := Vector2(96, 64); var pos := (at + Vector2(-48, -84)).clamp(Vector2(8, 8), PX - sz - Vector2(8, 8)); c.draw_line(at, pos + sz * 0.5, Color(0.5, 0.08, 0.06, 0.8), 2.0, true); c.draw_rect(Rect2(pos - Vector2(3, 3), sz + Vector2(6, 6)), Color(0.94, 0.92, 0.86)); if tx: c.draw_texture_rect(tx, Rect2(pos, sz), false)
		else: c.draw_rect(Rect2(pos, sz), Color(0.3, 0.3, 0.3))
		c.draw_circle(at, 5.0, Color(0.62, 0.10, 0.08)); var dr := Vector2(-sin(q.a), -cos(q.a)); c.draw_line(at, at + dr * 18.0, Color(0.62, 0.10, 0.08), 3.0, true)
	if cursor_on: var u := cursor * PX; c.draw_circle(u, 4.0, Color(0.2, 0.05, 0.05, 0.9)); c.draw_arc(u, 9.0, 0, TAU, 20, Color(0.2, 0.05, 0.05, 0.5), 1.5, true)
func _stroke(c: Control, pts: Array, col: Color) -> void:
	if pts.size() < 2: return
	var v := PackedVector2Array(); for q in pts: v.append(Vector2(q[0], q[1]) * PX)
	c.draw_polyline(v, col, 4.0, true)
func _stair(c: Control, s: Dictionary, rooms: Dictionary, ink: Color) -> void:
	var i: int = levels.find(s.level); if level != s.level and (i + 1 >= levels.size() or level != levels[i + 1]): return
	var d: Vector2 = {"n": Vector2(0, -1), "s": Vector2(0, 1), "e": Vector2(1, 0), "w": Vector2(-1, 0)}[s.dir]; var a := Vector2(s.at[0], s.at[1]); var b: Vector2 = a + d * float(s.run); var rm = ses.world.builder.room_at(level, (a + b) * 0.5); if not rooms.has(rm): return
	var n := d.orthogonal() * float(s.w) * 0.5; for k in 13: var q := a.lerp(b, k / 12.0); c.draw_line(to_px(q - n), to_px(q + n), Color(ink, 0.6), 1.6, true)
	c.draw_line(to_px(a), to_px(b), Color(ink, 0.7), 2.0, true); c.draw_string(Paper.font("hand"), to_px(b) + Vector2(4, 0), "up" if level == s.level else "down", HORIZONTAL_ALIGNMENT_LEFT, -1, 18, ink)
var _ph := {}
func ses_photo(k: String) -> Texture2D:
	if not _ph.has(k): var p := "user://photos/%s.jpg" % k; if not FileAccess.file_exists(p): return null
	if not _ph.has(k): var im := Image.load_from_file("user://photos/%s.jpg" % k); if im: im.resize(264, 176); _ph[k] = ImageTexture.create_from_image(im)
	return _ph.get(k)
