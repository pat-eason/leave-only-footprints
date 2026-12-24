class_name Garage
extends Node
## Prep room logic: the shelf holds everything you own, the bench holds what you're taking, the scale tells you the truth.
var ses: Session
var shelf := {}
var bench := {}            # pid -> {gear: GearSpot}
var scale_l: Label3D
class GearSpot extends Interactable:
	var g := ""
	var owner_pid := 0      # 0 = shelf
	var gar: Garage
	func verb(p: Player) -> String:
		if owner_pid and owner_pid != p.pid: return ""
		var d: Dictionary = Game.GEAR[g]; if owner_pid == 0: return "" if (int(p.info["load"].pack.get(g, 0)) > 0 and g not in ["water", "snack", "batteries", "wedge"]) else "Pack: %s, %.1f kg" % [d.name, d.kg]
		return "Leave behind: %s" % d.name
	func use(p: Player) -> void:
		var e = Board.pack(p.pid, g, 1 if owner_pid == 0 else -1, gar.ses); if e: Game.say(e, p.pid)
		elif owner_pid == 0: Game.say(Game.GEAR[g].tip, p.pid)
func build(s: Session) -> void:
	ses = s; name = "Garage"; s.add_child(self); var L: Dictionary = s.world.def.prep; var i := 0
	for g in Game.GEAR:
		if Game.GEAR[g].slot != "pack": continue
		shelf[g] = _spot(g, 0, Vector3(L.shelf[i][0], L.shelf[i][1], L.shelf[i][2])); i += 1
	scale_l = Label3D.new(); scale_l.font_size = 34; scale_l.pixel_size = 0.001; scale_l.modulate = Color(0.2, 0.24, 0.18); scale_l.shaded = false; scale_l.no_depth_test = false; s.world.add_child(scale_l); scale_l.position = Vector3(L.scale[0], L.scale[1], L.scale[2]); scale_l.rotation_degrees = Vector3(-90, L.scale[3], 0)
func _spot(g: String, pid: int, at: Vector3) -> GearSpot:
	var q := GearSpot.new(); q.g = g; q.owner_pid = pid; q.gar = self; q.world = ses.world; q.spread = 0.15; q.reach = 2.3; ses.world.add_child(q); q.global_position = at; var m := Kit.inst(Game.GEAR[g].model); q.add_child(m); var b := Kit.aabb(m); var k := minf(0.42 / maxf(maxf(b.size.x, b.size.z), 0.01), 1.0); if b.size.y > 0.5: m.rotation.x = -PI / 2; k = minf(0.62 / b.size.y, 1.0); b = Kit.aabb(m)
	m.scale *= k; m.position.y = -Kit.aabb(m).position.y * k if b.size.y <= 0.5 else 0.05; for v in ([m] if m is MeshInstance3D else m.find_children("*", "MeshInstance3D", true, false)): v.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
	return q
func refresh() -> void:
	var L: Dictionary = ses.world.def.prep; var t := []
	for pid in bench.keys(): for g in bench[pid].keys(): if not Net.roster.has(pid) or not Net.roster[pid]["load"].pack.has(g): bench[pid][g].queue_free(); bench[pid].erase(g)
	for pid in Net.roster:
		var l: Dictionary = Net.roster[pid].get("load", {}); if l.is_empty(): continue
		if not bench.has(pid): bench[pid] = {}
		var i := 0; for g in l.pack: if not bench[pid].has(g): bench[pid][g] = _spot(g, pid, Vector3.ZERO)
		for g in bench[pid]: var a: Array = L.bench[(pid - 1) % 2]; bench[pid][g].global_position = Vector3(a[0] + (i % 5) * 0.215, a[1], a[2] + (i / 5) * 0.24); i += 1
		t.append("%.1f kg" % Game.weight(l, Net.roster[pid].look))
	if scale_l: scale_l.text = "  ".join(t)
