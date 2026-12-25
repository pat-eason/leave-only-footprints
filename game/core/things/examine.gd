class_name Examine
extends Interactable
## Something you can pick up, turn over and read, then put back where it was. May be hiding a key.
var node: Node3D
var tex_done := false
func build(wd: Node, d: Dictionary) -> Examine:
	node = Node3D.new(); add_child(node); node.add_child(make(d)); spread = 0.18; setup(wd, d.id, d)
	if d.has("later"): World.patched.connect(func(i, _p): if i == d.later.id: _later()); _later()
	return self
## some things only make sense once something else has happened
func _later() -> void:
	if not def.has("later") or not World.get_state(def.later.id).get(def.later.key, false): return
	var l: Dictionary = def.later; def = def.duplicate(true); def.erase("later"); def.erase("say"); def.erase("pw"); def.erase("ph"); def.merge(l, true)
	for c in node.get_children(): c.queue_free()
	node.add_child(make(def)); for p in world.players(): if p.local: Game.say("There was a letter, on the floor by the front door.", p.pid)
static func make(d: Dictionary) -> Node3D:
	var m := Kit.inst(d.model); m.scale *= float(d.get("s", 1.0)); if d.has("rot3"): m.rotation_degrees = Vector3(d.rot3[0], d.rot3[1], d.rot3[2])
	if d.model == "jewel_box": var q := Kit.inst("jewel_box_lid"); m.add_child(q); q.position = Vector3(0, .093, -.1); q.rotation.x = -1.75
	for q in ([m] if m is MeshInstance3D else m.find_children("*", "MeshInstance3D", true, false)): q.gi_mode = GeometryInstance3D.GI_MODE_DYNAMIC; q.visibility_range_end = 22.0
	if d.has("text") or d.has("art"): Paper.skin(m, d)
	return m
func point() -> Vector3: return global_position + Vector3.UP * 0.02
func verb(p: Player) -> String: return String(def.get("verb", "Read" if def.has("text") else "Pick up")) if p.carry == "" and visible else ""
func use(p: Player) -> void:
	p.hud.inspect(self)
	if def.has("say"): Game.say(def.say, p.pid)
	if def.has("text"): World.act("_notes", "set", {id: true}, p.pid)
func handle(a: String, _args: Dictionary, _pid: int) -> Dictionary:
	if a == "found" and def.has("gives") and not st().get("found", false): World.host_patch("_keys", {def.gives: true}); return {"found": true}
	return {}
