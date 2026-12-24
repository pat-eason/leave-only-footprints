class_name Interactable
extends Node3D
## Anything a player can touch. Subclasses answer verb()/use(); shared changes go through World.act -> handle -> apply_state.
static var all: Array[Interactable] = []
static var viewer: Player      # whoever is asking right now
var id := ""
var def := {}
var spread := 0.16      # how far off-centre you can look and still pick it
var reach := 1.9
var world: Node         # StageWorld
var kg := 0.0
func _enter_tree() -> void: all.append(self)
func _exit_tree() -> void: all.erase(self)
func setup(w: Node, i: String, d := {}) -> Interactable:
	world = w; id = i; def = d
	if id: World.register(id, self)
	return self
func point() -> Vector3: return global_position
func grip_point(_p: Player) -> Vector3: return point()
func verb(_p: Player) -> String: return ""
func alt_verb(_p: Player) -> String: return ""
func hold_time(_p: Player) -> float: return 0.0
func use(_p: Player) -> void: pass
func alt(_p: Player) -> void: pass
func working(_p: Player, _dt: float) -> bool: return false
func done(_p: Player) -> void: pass
func handle(_a: String, _args: Dictionary, _pid: int) -> Dictionary: return {}
func apply_state(_s: Dictionary, _patch: Dictionary, _instant: bool) -> void: pass
func st() -> Dictionary: return World.get_state(id)
func sound(n: String, db := -4.0, pitch := 1.0) -> void: Sfx.at(n, point(), db, pitch)
static func pick(p: Player) -> Interactable:
	viewer = p; var o := p.eye_pos(); var d := p.look_dir(); var best: Interactable = null; var bs := INF; var sp := p.get_world_3d().direct_space_state
	for t in all:
		if not t.is_visible_in_tree(): continue
		var v := t.point() - o; var L := v.length(); if L > t.reach or L < 0.05: continue
		var along := v.dot(d); if along < 0.0: continue
		var off := (v - d * along).length(); var r := t.spread + 0.05 * L; if off > r: continue
		var s := off / r + L * 0.25; if s >= bs or t.verb(p) == "" and t.alt_verb(p) == "": continue
		var h := sp.intersect_ray(PhysicsRayQueryParameters3D.create(o, o + v * (1.0 - 0.06 / L), 1)); if h and h.position.distance_to(t.point()) > 0.24 and not t.is_ancestor_of(h.collider): continue
		best = t; bs = s
	return best
