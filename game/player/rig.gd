class_name Rig
extends Node3D
## The explorer's body: outfit, animation tree, IK and worn gear. Used for every player, first and third person alike.
const LOCO := {"Idle": 1, "Walk": 1, "Jog_Fwd": 1, "Sprint": 1, "Crouch_Idle": 1, "Crouch_Fwd": 1, "Crawl": 1, "Crawl_Idle": 1, "Climb": 1, "Clamber": 0, "Jump": 1, "Jump_Land": 0, "Sitting_Idle": 1, "Push": 1, "Fixing_Kneeling": 1, "Death01": 0, "Dance": 1}
## metres per second each clip was made to move at, so feet do not slide
const PACE := {"walk": 1.36, "jog": 3.6, "crouch": 0.90, "crawl": 0.46}
const EMOTES := ["Wave", "Point", "Beckon", "Stop", "ThumbsUp", "Shush", "Shrug", "Clap", "Dance"]
const UPPER := ["Spine1", "Spine2", "Neck", "Head", "LeftShoulder", "RightShoulder", "LeftArm", "RightArm", "LeftForeArm", "RightForeArm", "LeftHand", "RightHand"]
const HAIR := [Color(0.10, 0.08, 0.07), Color(0.30, 0.19, 0.12), Color(0.62, 0.45, 0.26), Color(0.55, 0.22, 0.10), Color(0.55, 0.54, 0.52)]
const TINT := [Color(1, 1, 1), Color(0.60, 0.66, 0.56), Color(0.80, 0.52, 0.40), Color(0.50, 0.58, 0.74), Color(0.42, 0.42, 0.44), Color(0.92, 0.78, 0.48)]
const SKINS := 5
var model: Node3D
var sk: Skeleton3D
var ap: AnimationPlayer
var tree: AnimationTree
var bt: AnimationNodeBlendTree
var mod: BodyMod
var cur := ""
var att := {}            # bone name -> BoneAttachment3D
var pid := 1
var own_layer := 0       # render layer for this player's head, hidden from their own first-person camera
var held: Node3D
var held_id := ""
var worn: Array[Node] = []
func build(look: Dictionary, load_: Dictionary, p := 1) -> void:
	pid = p; own_layer = 1 << (10 + pid); var want := held_id
	for c in get_children(): c.queue_free(); remove_child(c)
	att.clear(); worn.clear(); held = null; held_id = ""; cur = ""
	model = load("res://assets/characters/explorer_%s.glb" % look.get("sex", "male")).instantiate(); model.rotation.y = PI; add_child(model)
	sk = model.find_children("*", "Skeleton3D", true, false)[0]; ap = model.find_children("*", "AnimationPlayer", true, false)[0]
	for a in ap.get_animation_list(): ap.get_animation(a).loop_mode = Animation.LOOP_LINEAR if LOCO.get(String(a), 0) == 1 else Animation.LOOP_NONE
	_dress(look, load_); _tree(); mod = BodyMod.new(); mod.rig = self; sk.add_child(mod); wear(load_)
	if want: hold(want)
func _dress(look: Dictionary, l: Dictionary) -> void:
	var of: String = look.get("outfit", "jacket"); var sex: String = look.get("sex", "male"); var hat: bool = l.get("hat", "") != ""
	for m: MeshInstance3D in model.find_children("*", "MeshInstance3D", true, false):
		var n := String(m.name); var on := true
		if n.begins_with("Body_") or n.begins_with("Head_"): on = n.get_slice("_", 1) == of
		elif n.begins_with("Outfit_"): on = n.get_slice("_", 1) == of
		elif n.begins_with("Hair_"): on = int(n.get_slice("_", 1)) == int(look.get("hair", 0)) and not (hat and int(look.get("hair", 0)) == 2)
		elif n == "Gloves": on = l.get("hands", "") == "gloves"
		if not on: m.queue_free(); m.get_parent().remove_child(m); continue
		var headish := n.begins_with("Head_") or n.begins_with("Hair_") or n in ["Eyes", "Brows", "Lashes"]; m.layers = own_layer if headish else body_layer(pid); m.gi_mode = GeometryInstance3D.GI_MODE_STATIC
		m.extra_cull_margin = 1.0
		for i in m.mesh.get_surface_count():
			var src := m.mesh.surface_get_material(i) as BaseMaterial3D; if src == null: continue
			var s: StandardMaterial3D = src.duplicate(); s.transparency = BaseMaterial3D.TRANSPARENCY_DISABLED; s.cull_mode = BaseMaterial3D.CULL_BACK; s.metallic = 0.0
			if n.begins_with("Body_") or n.begins_with("Head_"):
				if "body" in String(src.resource_name).to_lower(): s.albedo_texture = load("res://assets/characters/skins/%s_%d.jpg" % [sex, int(look.get("skin", 0)) % SKINS]); s.albedo_color = Color(0.86, 0.84, 0.82); s.roughness = 0.62; s.subsurf_scatter_enabled = true; s.subsurf_scatter_strength = 0.12
			elif n.begins_with("Hair_") or n in ["Brows", "Lashes"]:
				s.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR; s.alpha_scissor_threshold = 0.42; s.cull_mode = BaseMaterial3D.CULL_DISABLED; s.albedo_color = HAIR[int(look.get("hair_col", 0)) % HAIR.size()] * 1.6 if n != "Lashes" else Color(0.05, 0.04, 0.04); s.roughness = 0.75
			elif n == "Eyes": s.roughness = 0.12
			elif n.begins_with("Outfit_"):
				s.roughness = 0.95; s.cull_mode = BaseMaterial3D.CULL_DISABLED
				if not n.ends_with("_0"): s.albedo_color = Color(0.42, 0.42, 0.44)
				if n.ends_with("_0"): s.albedo_color = TINT[int(look.get("tint", 0)) % TINT.size()]
			else: s.roughness = 0.85
			if n == "Gloves": s.grow = true; s.grow_amount = 0.0035
			m.set_surface_override_material(i, s)
func _tree() -> void:
	bt = AnimationNodeBlendTree.new(); var tr := AnimationNodeTransition.new(); tr.xfade_time = 0.22; bt.add_node("loco", tr); var i := 0
	for c in LOCO:
		if not ap.has_animation(c): continue
		tr.add_input(c); var a := AnimationNodeAnimation.new(); a.animation = c; bt.add_node("a_" + c, a); bt.connect_node("loco", i, "a_" + c); i += 1
	bt.add_node("speed", AnimationNodeTimeScale.new()); bt.connect_node("speed", 0, "loco")
	var os := AnimationNodeOneShot.new(); os.fadein_time = 0.18; os.fadeout_time = 0.3; os.filter_enabled = true; bt.add_node("emote", os); var e := AnimationNodeAnimation.new(); e.animation = "Emote_Wave"; bt.add_node("e", e); bt.connect_node("emote", 0, "speed"); bt.connect_node("emote", 1, "e")
	var base := String(ap.get_node(ap.root_node).get_path_to(sk))
	for b in sk.get_bone_count(): var bn := sk.get_bone_name(b); os.set_filter_path(NodePath(base + ":" + bn), bn in UPPER or bn.contains("Hand"))
	bt.connect_node("output", 0, "emote"); tree = AnimationTree.new(); tree.tree_root = bt; ap.get_parent().add_child(tree); tree.anim_player = tree.get_path_to(ap); tree.active = true
func clip(n: String, speed := 1.0) -> void:
	if tree == null: return
	if n != cur and LOCO.has(n): cur = n; tree.set("parameters/loco/transition_request", n)
	tree.set("parameters/speed/scale", speed)
func emote(n: String) -> void:
	(bt.get_node("e") as AnimationNodeAnimation).animation = "Emote_" + n if ap.has_animation("Emote_" + n) else n; tree.set("parameters/emote/request", AnimationNodeOneShot.ONE_SHOT_REQUEST_FIRE)
func emoting() -> bool: return tree != null and tree.get("parameters/emote/active")
func stop_emote() -> void: tree.set("parameters/emote/request", AnimationNodeOneShot.ONE_SHOT_REQUEST_FADE_OUT)
func bone(b: String) -> BoneAttachment3D:
	if not att.has(b): var a := BoneAttachment3D.new(); a.bone_name = b; sk.add_child(a); att[b] = a
	return att[b]
func bone_pos(b: String) -> Vector3: return sk.global_transform * sk.get_bone_global_pose(sk.find_bone(b)).origin
## world-aligned placement on a bone's rest pose (model space, model faces +Z)
func _pin(b: String, n: Node3D, at: Vector3, rot := Vector3.ZERO, sc := 1.0) -> void:
	var r := sk.get_bone_global_rest(sk.find_bone(b)); bone(b).add_child(n); n.transform = r.affine_inverse() * Transform3D(Basis.from_euler(rot * PI / 180.0).scaled(Vector3.ONE * sc), at); worn.append(n)
func wear(l: Dictionary) -> void:
	for w in worn: if is_instance_valid(w): w.queue_free()
	worn.clear(); var hr := sk.get_bone_global_rest(sk.find_bone("Head")).origin; var pk := Kit.inst("backpack"); var full := clampf(Game.pack_bulk(l) / Game.PACK_ROOM, 0.0, 1.0); var sp := sk.get_bone_global_rest(sk.find_bone("Spine2")).origin
	_pin("Spine2", pk, Vector3(0, sp.y + 0.10, sp.z - 0.105), Vector3.ZERO); pk.scale *= Vector3(1, 1, lerpf(0.72, 1.0, full))
	var add := func(id: String, off: Vector3, s := 1.0) -> void: var n := Kit.inst(Game.GEAR[id].model); _pin("Head", n, hr + off, Vector3.ZERO, s); for m in ([n] if n is MeshInstance3D else n.find_children("*", "MeshInstance3D", true, false)): m.layers = own_layer
	if l.get("hat", "") != "": add.call(l.hat, Vector3(0, 0.125, 0.02), 1.0)
	if l.get("lamp", "") != "": add.call(l.lamp, Vector3(0, 0.150, 0.025), 1.02)
	if l.get("face", "") != "": add.call(l.face, Vector3(0, 0.035, 0.105), 0.95)
	for side in (["scope_ladder"] if l.pack.has("scope_ladder") else []): var n := Kit.inst("scope_ladder"); _pin("Spine2", n, Vector3(0.0, sp.y - 0.22, sp.z - 0.36), Vector3(0, 0, 0), 0.85)
	if l.pack.has("rope"): var n := Kit.inst("rope_coil"); _pin("Spine2", n, Vector3(0.19, sp.y - 0.02, sp.z - 0.22), Vector3(0, 90, 0), 0.8)
	for w in worn: for m in ([w] if w is MeshInstance3D else w.find_children("*", "MeshInstance3D", true, false)): m.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
## body and held things sit on their own layer so a headlamp does not burn out its wearer's hands
static func body_layer(p: int) -> int: return 1 << (12 + p)
func hold(id: String) -> Node3D:
	if id == held_id and is_instance_valid(held): return held
	if is_instance_valid(held): held.queue_free()
	held = null; held_id = id
	if id == "": return null
	held = Node3D.new(); held.name = "Held"; add_child(held); held.top_level = true; var m: Node3D = Kit.inst(id if Kit.has(id) else "flashlight"); held.add_child(m); m.name = "model"
	for q in ([m] if m is MeshInstance3D else m.find_children("*", "MeshInstance3D", true, false)): q.gi_mode = GeometryInstance3D.GI_MODE_STATIC; q.layers = body_layer(pid)
	return held
