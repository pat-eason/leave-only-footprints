class_name Pickup
extends Interactable
## A key or part that goes to the shared ring once taken.
var node: Node3D
func build(wd: Node, d: Dictionary) -> Pickup:
	node = Kit.inst(d.model); add_child(node); if d.has("rot3"): node.rotation_degrees = Vector3(d.rot3[0], d.rot3[1], d.rot3[2])
	node.scale *= float(d.get("s", 1.0)); setup(wd, d.id, d); return self
func verb(_p: Player) -> String: return "Take " + String(def.get("name", "it")) if not st().get("taken", false) else ""
func use(p: Player) -> void: World.act(id, "take", {}, p.pid); if def.has("say"): Game.say(def.say, p.pid)
func handle(a: String, _args: Dictionary, _pid: int) -> Dictionary:
	if a != "take" or st().get("taken", false): return {}
	World.host_patch("_keys", {def.key: true}); return {"taken": true}
func apply_state(s: Dictionary, _patch: Dictionary, instant: bool) -> void:
	visible = not s.get("taken", false); if not instant: sound("pickup", -4.0)
