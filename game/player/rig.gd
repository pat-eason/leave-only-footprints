class_name Rig
extends Node3D
## The explorer's body: outfit, animation tree, IK and worn gear. Used for every player, first and third person alike.
const LOCO := {"Idle": 1, "Walk": 1, "Jog_Fwd": 1, "Sprint": 1, "Crouch_Idle": 1, "Crouch_Fwd": 1, "Crawl": 1, "Crawl_Idle": 1, "Climb": 1, "Clamber": 0, "Jump": 1, "Jump_Land": 0, "Sitting_Idle": 1, "Push": 1, "Fixing_Kneeling": 1, "Death01": 0, "Dance": 1}
## metres per second each clip was made to move at, so feet do not slide
const PACE := {"walk": 1.36, "jog": 3.6, "crouch": 0.90, "crawl": 0.46}
const EMOTES := ["Wave", "Point", "Beckon", "Stop", "ThumbsUp", "Shush", "Shrug", "Clap", "Dance"]
const UPPER := ["Spine1", "Spine2", "Neck", "Head", "LeftShoulder", "RightShoulder", "LeftArm", "RightArm", "LeftForeArm", "RightForeArm", "LeftHand", "RightHand"]
const CH := "res://assets/characters/"
## how each stuff behaves: weave tile and its size in metres, depth, roughness, shine, nap, how it fades, how much of the photograph's own hue it keeps
const STUFF := {"denim": ["twill", .013, .55, .90, .20, .10, .60, .15], "jacket": ["plain", .016, .50, .93, .18, .15, .45, .20], "inner": ["plain", .010, .30, .92, .18, .15, .2, .12], "cotton": ["plain", .009, .30, .92, .20, .15, .3, .75], "jersey": ["plain", .008, .38, .94, .16, .30, .3, .10], "pique": ["plain", .013, .45, .93, .18, .20, .3, .10], "knit": ["plain", .011, .22, .97, .12, .55, .2, .10], "wool": ["plain", .012, .50, .97, .12, .45, .3, .15],
	"leather": ["leather", .026, .22, .54, .42, .0, .55, .35], "shaft": ["leather", .030, .30, .60, .40, .0, .55, 0.0], "sock": ["knit", .012, .7, .97, .12, .4, 0.0, 0.0], "trainer": ["leather", .020, .15, .68, .35, .0, .3, .8], "ankle": ["leather", .032, .30, .50, .45, .0, .55, .30], "metal": ["leather", .030, .05, .36, .60, .0, .0, .4], "strap": ["twill", .008, .5, .88, .22, .1, .2, 0.0], "plastic": ["leather", .014, .10, .46, .48, .0, .0, 0.0], "lens": ["leather", .5, 0.0, .07, .65, .0, .0, 0.0], "cap": ["twill", .015, .45, .96, .12, .35, .3, .1], "rib": ["knit", .0165, 1.0, .97, .10, .60, 0.0, 0.0], "gloves": ["leather", .022, .35, .72, .32, .05, .5, .2],
	"canvas": ["plain", .021, .80, .92, .20, .12, .75, 0.0], "tape": ["twill", .010, .75, .86, .22, .05, .55, 0.0], "webbing": ["twill", .0085, .75, .84, .24, .06, .35, 0.0], "hide": ["leather", .024, .34, .52, .42, .0, .62, 0.0], "brass": ["leather", .040, .06, .36, .62, .0, .35, 0.0], "blanket": ["plain", .020, .85, .98, .10, .60, .25, 0.0], "thread": ["plain", .004, .3, .85, .2, .1, 0.0, 0.0], "dark": ["plain", .01, 0.0, .95, .05, .0, 0.0, 0.0]}
## the pack and its straps, undyed
const PACK := {"canvas": Color(.335, .325, .262), "webbing": Color(.250, .238, .190), "tape": Color(.205, .195, .150), "hide": Color(.250, .150, .092), "brass": Color(.500, .430, .300), "blanket": Color(.235, .240, .262), "thread": Color(.560, .520, .420), "dark": Color(.03, .025, .02)}
const FOLDS := ["jacket", "work", "stripe", "tee", "overalls", "sweater", "shoes", "ankle", "cap", "polo"]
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
var look := {}           # the finished look, see Looks
var facts := {}          # what the build script measured on this body
var sv := {}             # blend shape name -> value: face, sliders, build, expression
var faces: Array[MeshInstance3D] = []     # everything that moves with the face
var lens: ShaderMaterial
var lit := false         # the lamp on the brow glows while it is on
var plug: MeshInstance3D  # closes the collar for the first-person camera, which does not see its own head
func build(look_: Dictionary, load_: Dictionary, p := 1) -> void:
	add_to_group("rigs")
	pid = p; own_layer = 1 << (10 + pid); var want := held_id; look = Looks.fix(look_); facts = _facts(look.sex)
	for c in get_children(): if not c is Decal: c.queue_free(); remove_child(c)
	att.clear(); worn.clear(); faces.clear(); mouth.clear(); held = null; held_id = ""; cur = ""; back = null; lens = null      # the pack's frame went with the old body
	model = load(CH + "explorer_%s.glb" % look.sex).instantiate(); model.rotation.y = PI; model.scale = Vector3.ONE * (1.0 + float(look.height) * 0.055); add_child(model)
	sk = model.find_children("*", "Skeleton3D", true, false)[0]; ap = model.find_children("*", "AnimationPlayer", true, false)[0]
	for m in model.find_children("*", "MeshInstance3D", true, false): m.get_parent().remove_child(m); m.free()
	for a in ap.get_animation_list(): ap.get_animation(a).loop_mode = Animation.LOOP_LINEAR if LOCO.get(String(a), 0) == 1 else Animation.LOOP_NONE
	_dress(load_); _tree(); mod = BodyMod.new(); mod.rig = self; sk.add_child(mod); _shape(); var lt := Late.new(); lt.rig = self; sk.add_child(lt); wear(load_); _plug()
	if want: hold(want)
static func _facts(sex: String) -> Dictionary: return (load(CH + sex + ".json") as JSON).data
static func _tex(n: String) -> Texture2D: return load(CH + "tex/" + n)
## one wearable or bodily part, bound to this skeleton and bent to this face and build
func part(n: String, head := false, shadow := true) -> MeshInstance3D:
	var s: Node = load(CH + "parts/%s_%s.glb" % [look.sex, n]).instantiate(); var m: MeshInstance3D = s.find_children("*", "MeshInstance3D", true, false)[0]; m.owner = null; m.get_parent().remove_child(m); s.free(); sk.add_child(m); m.transform = Transform3D(); m.skeleton = NodePath(".."); m.name = "Boots" if n.begins_with("feet_") else "Eyes" if n == "eyes" else "P_" + n      # the walk reads the soles and the eyes by these names
	m.layers = own_layer if head else body_layer(pid); m.gi_mode = GeometryInstance3D.GI_MODE_DYNAMIC      # anything less and it gets no bounced light at all where the room was baked: black eyes in the garage
	m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if shadow and not (Settings.v.tier in ["low", "medium"] and (n.begins_with("straps_") or n.begins_with("brow") or n.begins_with("lashes") or n in ["teeth", "tongue", "lamp"])) else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; m.extra_cull_margin = 1.0; one_light(m)
	for i in m.get_blend_shape_count(): m.set_blend_shape_value(i, float(sv.get(String(m.mesh.get_blend_shape_name(i)), 0.0)))
	if n in ["teeth", "tongue"]: mouth.append(m)
	if head and m.find_blend_shape_by_name("e_blinkL") >= 0 or n in ["teeth", "tongue"]: faces.append(m)
	return m
static func _mat(sh: String, d: Dictionary) -> ShaderMaterial:
	var m := ShaderMaterial.new(); m.shader = load("res://shaders/%s.gdshader" % sh)
	for k in d: m.set_shader_parameter(k, d[k])
	return m
func _uvm(n: String, s: String) -> float: return float(facts.uvm.get(n, {}).get(s, 1.0))
func _skin(m: MeshInstance3D, n: String) -> void:
	var t: float = look.tone; var k := Vector3(pow(1.0 + absf(t) * (.20 if t > 0 else -.26), 1.0), 1.0 + absf(t) * (.26 if t > 0 else -.32), 1.0 + absf(t) * (.32 if t > 0 else -.36)); var bare: bool = look.hs == "bald"
	m.material_override = _mat("skin_lite" if Settings.v.tier in ["low", "medium"] else "skin", {"skin": load(CH + "skins/%s_%d.jpg" % [look.sex, look.face]), "mask_a": _tex("skin_a.png"), "mask_b": _tex("skin_b.png"), "pores": _tex("w_skin.png"), "stubble": _tex("w_stubble.png"), "tone": k, "hair": _hair(0.0) * .8 if not look.hs.begins_with("bob") else _hair() * .7, "beard": look.beard, "crop": .10 if bare else .85 if look.hs == "crop" else lerpf(.60, .22, look.grey) if look.hs.begins_with("bob") else 0.0, "match": 0.0 if n == "head" else 1.0, "under": 0.0 if bare or look.hs == "crop" else 1.0, "uvm": _uvm(n, "skin"), "dirt": look.dirt * .6})
func _hair(g := -1.0) -> Vector3: var c: Vector3 = Looks.lin(Looks.HAIR_COL[look.hc][1]); return c.lerp(Vector3(.30, .29, .28), float(look.grey) * .7 if g < 0.0 else g)
func _strands(m: MeshInstance3D, t: String, d := {}) -> void: var q := {"strands": _tex(t), "col": Looks.lin(Looks.HAIR_COL[look.hc][1]), "grey": look.grey}; q.merge(d, true); m.material_override = _mat("hair", q)
## dyes a garment: every surface by the stuff it is made of. c = colour, or one per surface name
func _cloth(m: MeshInstance3D, n: String, c, d := {}) -> void:
	for i in m.mesh.get_surface_count():
		var s := String(m.mesh.surface_get_material(i).resource_name); var kind: String = s if n != "hat_cap" and n != "hat_beanie" and n != "gloves" else {"hat_cap": "cap", "hat_beanie": "rib", "gloves": "gloves"}[n]; var f: Array = STUFF[kind]; var ph: Array = facts.photo.get(n, {}).get(s, ["", [.5, .5, .5]]); var photo: String = ph[0] if not kind in ["shaft", "sock", "rib"] else ""
		var col: Color = c if c is Color else c.get(s, Color(.5, .5, .5)); var q := {"weave": _tex("w_%s.png" % f[0]), "stains": _tex("w_stubble.png"), "tile": f[1], "thread": f[2], "rough": f[3], "spec": f[4], "fuzz": f[5], "fade": f[6], "keep": f[7], "col": Looks.lin(col), "uvm": _uvm(n, s), "dirt": look.dirt, "crease": {"jersey": .5, "pique": .4, "wool": .3, "knit": .3, "blanket": .35, "canvas": .32}.get(kind, 0.0), "contrast": .62 if kind in ["denim", "cotton", "inner"] else 1.0}
		if photo: q.photo = _tex(photo + "_c.jpg"); q.mean = Vector3(ph[1][0], ph[1][1], ph[1][2])
		else: q.mean = Vector3.ONE
		if photo in FOLDS: q.folds = _tex(photo + "_n.jpg")
		q.merge(d.get(s, d.get("*", {})), true); m.set_surface_override_material(i, _mat("cloth_body", q))
func _shape() -> void:
	sv = {"f%d" % look.face: 1.0, "b_heavy": maxf(look.build, 0.0), "b_slim": maxf(-float(look.build), 0.0), "b_muscle": look.muscle, "puff": sv.get("puff", 0.0), "slack": sv.get("slack", 0.0), "press": sv.get("press", 0.0)}
	for k in look.sl: sv["s_" + k] = look.sl[k]
	if mod: mod.mv.arm_out = (10.5 if look.sex == "female" else 8.5) + maxf(look.build, 0.0) * 3.5      # hips are wider for the shoulders on one, and thighs on a heavy build
func _brow(m: MeshInstance3D) -> void: _strands(m, "brow%d.png" % look.brow, {"col": _hair(0.0) * .62, "grey": float(look.grey) * .35, "shine": .15, "solid": .75, "fill": 1.0 + .6 * float(look.browfill)})
## a slider moved in the wardrobe: bends and tints what is already worn instead of dressing again
func touch(l: Dictionary) -> void:
	look = Looks.fix(l); _shape(); model.scale = Vector3.ONE * (1.0 + float(look.height) * 0.055)
	_seat()
	for m in sk.get_children() + ([sack] if is_instance_valid(sack) else []):
		if not m is MeshInstance3D or not (String(m.name).begins_with("P_") or String(m.name).begins_with("Boots")): continue
		var n := String(m.name).trim_prefix("P_"); for i in m.get_blend_shape_count(): m.set_blend_shape_value(i, float(sv.get(String(m.mesh.get_blend_shape_name(i)), 0.0)))
		if n in ["head", "hands"] or n.begins_with("body_"): _skin(m, n)
		elif n.begins_with("brow"): _brow(m)
		elif n.begins_with("hair_") or n.begins_with("fine_"): m.material_override.set_shader_parameter("grey", look.grey)
		elif m.material_override == null: for i in m.mesh.get_surface_count(): if m.get_surface_override_material(i) is ShaderMaterial: m.get_surface_override_material(i).set_shader_parameter("dirt", look.dirt)
func _dress(l: Dictionary) -> void:
	_shape()
	_skin(part("head", true), "head"); var e := part("eyes", true, false); var ic: Array = Looks.IRIS[look.iris]; var old: float = 1.0 if look.face >= 5 else 0.0
	e.material_override = _mat("eye", {"iris": _tex("iris.png"), "sclera": _tex("sclera.jpg"), "inner": ic[1], "outer": ic[2], "shift": old}); part("wet", true, false).material_override = _mat("eye_wet", {})
	var ls := "lashes_long" if look.sex == "female" else "lashes"; _strands(part(ls, true, false), ls + ".png", {"col": Vector3(.022, .016, .013), "grey": 0.0, "shine": 0.0, "solid": 1.0, "fill": .72 if look.sex == "female" else .55}); _brow(part("brow%d" % look.brow, true, false))
	for n in ["teeth", "tongue"]: var m := part(n, true, false); var t := StandardMaterial3D.new(); t.roughness = .25; t.albedo_color = Color(.72, .66, .58) if n == "teeth" else Color(.45, .20, .18); t.albedo_texture = _tex("teeth.jpg") if n == "teeth" else null; m.material_override = t; m.visible = false
	if not look.hs in ["bald", "crop"]: var h := part("hair_" + look.hs, true); h.set_meta("hair", true); _strands(h, "hair_cards.png" if look.hs.begins_with("bob") else "hair_%s.png" % look.hs)
	if Settings.v.tier in ["high", "ultra"] and ResourceLoader.exists(CH + "parts/%s_fine_%s.glb" % [look.sex, look.hs]): var h := part("fine_" + look.hs, true); h.set_meta("hair", true); h.visibility_range_end = 7.0; h.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; _strands(h, "hair_cards.png")      # loose strands
	# clothes, each drawn in where the next one covers it
	var top: String = look.top; var cc: Color = Looks.CLOTH[look.topc][1]; var legs: String = look.legs; var hem: Dictionary = facts.hem; var tk := "top_" + top; var lk := "legs_" + legs; var bare := top == "overalls"; var cuff: float = hem[tk][0] if bare else hem[lk][0]
	_skin(part("body_" + top), "body_" + top); _skin(part("hands"), "hands") if l.get("hands", "") != "gloves" else _cloth(part("gloves"), "gloves", Color(.20, .19, .18))
	var tucked := top == "shirt"; var waist: float = hem[lk][1]
	_cloth(part(tk), tk, {"denim": cc, "jacket": cc, "inner": Color(.40, .33, .32), "knit": cc, "cotton": cc.lerp(Color(.42, .40, .38), .35), "pique": cc, "metal": Color(.55, .52, .46), "jersey": cc if top == "tee" else Color(.52, .50, .46), "rib": cc if top == "tee" else Color(.52, .50, .46)} , {"*": {"tuck_low": Vector3(waist - .012, waist - .035, .010), "cut": Vector2(waist - .06, 9.0)}} if tucked else {})
	if not bare: _cloth(part(lk), lk, Looks.DENIM[look.legc][1], {} if tucked else {"*": {"tuck": Vector3(hem[tk][0] + .015, hem[tk][0] + .045, .012), "cut": Vector2(-1.0, hem[tk][0] + .055)}})
	var sh: String = Looks.shoes(l)[look.shoe][0]; var fk := "feet_" + sh; var lc: Color = Looks.LEATHER[look.shoec][1]; var under := {"tuck": Vector3(cuff + .012, cuff + .040, .014), "cut": Vector2(-1.0, cuff + .065)}; _cloth(part(fk), fk, {"leather": lc, "shaft": lc * Color(.86, .86, .86), "ankle": lc, "trainer": lc.lerp(Color(.38, .38, .37), .45), "sock": Color(.30, .30, .31)}, {"shaft": under, "sock": under, "ankle": under})
## a stop for the neck hole, seen only from inside
func _plug() -> void:
	plug = MeshInstance3D.new(); var s := SphereMesh.new(); s.radius = 0.074; s.height = 0.07; s.radial_segments = 20; s.rings = 8; plug.mesh = s; var m := StandardMaterial3D.new(); m.albedo_texture = load(CH + "skins/%s_%d.jpg" % [look.sex, look.face]); m.uv1_scale = Vector3(0.04, 0.04, 1); m.uv1_offset = Vector3(0.22, 0.30, 0); m.albedo_color = Color(0.5, 0.46, 0.44); m.roughness = 0.8; plug.material_override = m
	var nk := sk.get_bone_global_rest(sk.find_bone("Neck")); bone("Neck").add_child(plug); plug.transform = nk.affine_inverse() * Transform3D(Basis(), nk.origin + Vector3(0, 0.035, 0.012)); plug.layers = body_layer(pid); plug.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; plug.visible = false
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
	mood = MOOD.get(n, {})
	(bt.get_node("e") as AnimationNodeAnimation).animation = "Emote_" + n if ap.has_animation("Emote_" + n) else n; tree.set("parameters/emote/request", AnimationNodeOneShot.ONE_SHOT_REQUEST_FIRE)
func emoting() -> bool: return tree != null and tree.get("parameters/emote/active")
func stop_emote() -> void: tree.set("parameters/emote/request", AnimationNodeOneShot.ONE_SHOT_REQUEST_FADE_OUT)
func bone(b: String) -> BoneAttachment3D:
	if not att.has(b): var a := BoneAttachment3D.new(); a.bone_name = b; sk.add_child(a); att[b] = a
	return att[b]
func bone_pos(b: String) -> Vector3: return sk.global_transform * sk.get_bone_global_pose(sk.find_bone(b)).origin
## world-aligned placement on a bone's rest pose (model space, model faces +Z)
## A pack hangs from the shoulders and lies along the back, so it follows the line from waist to neck and not any one vertebra
var back: Node3D
func back_line(rest := false) -> Transform3D:
	var g := func(n: String) -> Transform3D: var i := sk.find_bone(n); return sk.get_bone_global_rest(i) if rest else sk.get_bone_global_pose(i)
	var a: Transform3D = g.call("Spine"); var c: Transform3D = g.call("Neck"); var l: Transform3D = g.call("LeftArm"); var r: Transform3D = g.call("RightArm")
	var y := (c.origin - a.origin).normalized(); var x := (l.origin - r.origin); x = (x - y * x.dot(y)).normalized(); var z := x.cross(y); var top := (l.origin + r.origin) * 0.5
	return Transform3D(Basis(x, y, z), a.origin + y * (top - a.origin).dot(y))
func hang() -> void: if is_instance_valid(back): back.transform = back_line()
## puts the pack against the back of whatever is worn, for this build
var sack: MeshInstance3D
func _seat() -> void:
	if not is_instance_valid(sack): return
	var q: Dictionary = facts.pack[look.top]; var z: float = q.at[1]; for k in ["b_heavy", "b_slim", "b_muscle"]: z += float(q[k]) * float(sv[k])
	sack.transform = back_line(true).affine_inverse() * Transform3D(Basis(Vector3.RIGHT, q.tilt), Vector3(0, q.at[0], z))
func _pin(b: String, n: Node3D, at: Vector3, rot := Vector3.ZERO, sc := 1.0) -> void:
	if b == "back":
		if not is_instance_valid(back): back = Node3D.new(); back.name = "back"; sk.add_child(back); hang()
		back.add_child(n); n.transform = back_line(true).affine_inverse() * Transform3D(Basis.from_euler(rot * PI / 180.0).scaled(Vector3.ONE * sc), at); worn.append(n); return
	var r := sk.get_bone_global_rest(sk.find_bone(b)); bone(b).add_child(n); n.transform = r.affine_inverse() * Transform3D(Basis.from_euler(rot * PI / 180.0).scaled(Vector3.ONE * sc), at); worn.append(n)
## The engine samples baked light once per mesh, at the middle of its box. Head, coat, hat and pack each had their own middle, so the
## seams between them showed as patches and whatever hung closest to a wall went black. Give them all the same one, in the chest.
func one_light(m: MeshInstance3D) -> void:
	var x := Transform3D(); var q: Node = m
	while q and q != self:
		if q is BoneAttachment3D: x = _to_me(sk) * sk.get_bone_global_rest(sk.find_bone(q.bone_name)) * x; break
		if q == back: x = _to_me(sk) * back_line(true) * x; break
		if q is Node3D: x = q.transform * x
		q = q.get_parent()
	var c := x.affine_inverse() * Vector3(0, 1.22, 0.02); var h := Vector3.ONE * 1.3 / maxf(x.basis.get_scale().abs()[x.basis.get_scale().abs().min_axis_index()], 0.01); m.custom_aabb = AABB(c - h, h * 2.0)
func _to_me(n: Node3D) -> Transform3D:
	var x := Transform3D(); var q: Node = n
	while q and q != self: x = q.transform * x if q is Node3D else x; q = q.get_parent()
	return x
## how far this face moves a measured thing from where it sits on the plain head
func _fit(k: String) -> float:
	var r := 0.0; for q in facts[k]: r += float(facts[k][q]) * float(sv.get(q, 0.0))
	return r
func wear(l: Dictionary) -> void:
	for w in worn: if is_instance_valid(w): w.queue_free()
	worn.clear(); lens = null; lit = false; var o: Array = facts.old_head; var hr := Vector3(o[0], o[1], o[2]); var full := clampf(Game.pack_bulk(l) / Game.PACK_ROOM, 0.0, 1.0)
	sv.slack = 1.0 - full; sack = part("pack"); sk.remove_child(sack); sack.skin = null; sack.skeleton = NodePath(); _cloth(sack, "pack", PACK); _pin("back", sack, Vector3.ZERO); _seat(); var st := part("straps_" + look.top); _cloth(st, "straps", PACK); worn.append(st)
	var add := func(id: String, off: Vector3, s := 1.0) -> void: var n := Kit.inst(Game.GEAR[id].model); _pin("Head", n, hr + off, Vector3.ZERO, s); for m in ([n] if n is MeshInstance3D else n.find_children("*", "MeshInstance3D", true, false)): m.layers = own_layer
	var hat: String = l.get("hat", ""); var cap: bool = hat == "" and int(look.cap) == 1; var es := Vector2.ZERO
	for q in facts.eye_shift: var a: Array = facts.eye_shift[q]; es += Vector2(a[1] + a[4], a[2] + a[5]) * .5 * float(sv.get(q, 0.0))
	if hat == "beanie": var b := part("hat_beanie", true); _cloth(b, "hat_beanie", Looks.CLOTH[look.capc][1]); worn.append(b)
	elif hat != "": add.call(hat, Vector3(0, 0.125 + _fit("crown_shift"), 0.02 + es.y * .5), 1.0 + maxf(_fit("wide"), 0.0))
	if cap: var b := part("hat_cap", true); _cloth(b, "hat_cap", Looks.CLOTH[look.capc][1]); worn.append(b)
	if l.get("lamp", "") != "":
		var lift: float = .0125 if hat == "beanie" else .030 if hat != "" else .012 if cap else float(facts.get("hair_" + look.hs, 0.0)) * .42; sv.puff = lift / .010; var b := part("lamp", true); _cloth(b, "lamp", {"strap": Color(.23, .235, .245), "plastic": Color(.165, .165, .17), "lens": Color(.36, .38, .40)}); worn.append(b)
		for i in b.mesh.get_surface_count(): if b.mesh.surface_get_material(i).resource_name == "lens": lens = b.get_surface_override_material(i)
	if l.get("face", "") != "": add.call(l.face, Vector3(0, 0.035 + es.x, 0.105 + _fit("nose")), 0.95)
	sv.press = 1.0 if hat != "" or cap else 0.0
	for m in sk.get_children(): if m.has_meta("hair"): var i: int = m.find_blend_shape_by_name("press"); if i >= 0: m.set_blend_shape_value(i, sv.press)
	for m in sk.get_children(): if m.has_meta("hair"): (m as MeshInstance3D).material_override.set_shader_parameter("hat", .012 if hat == "beanie" else .045 if cap else .030 if hat else 0.0)
	var hangs := func(id: String, at: Vector3, rot: float, sc: float) -> void: var n := Kit.inst(id); sack.add_child(n); n.transform = Transform3D(Basis(Vector3.UP, rot).scaled(Vector3.ONE * sc), at)      # strapped to the pack, so they sit wherever it does
	var tie := func(k: String) -> void: var m := part("ties_" + k); sk.remove_child(m); m.skin = null; m.skeleton = NodePath(); _cloth(m, "straps", PACK); sack.add_child(m)
	var kp := .92 if look.sex == "female" else 1.0; var top := lerpf(.113, .188, full) * kp; var low := lerpf(.138, .217, full) * kp      # the ladder leans on the roll's straps above and the pocket below; the ties are made for the same lean
	if l.pack.has("scope_ladder"): hangs.call("scope_ladder", Vector3(0, -.30, -low - (low - top) * .05), 0.0, .85); sack.get_child(-1).rotate_object_local(Vector3.RIGHT, atan2(low - top, .345)); tie.call("ladder")
	if l.pack.has("rope"): hangs.call("rope_coil", Vector3(.185 + .15 * (kp - 1.0), -.20, -.060), PI / 2.0, .8); tie.call("rope")
	for w in worn: for m in (([w] if w is MeshInstance3D else []) + w.find_children("*", "MeshInstance3D", true, false)): m.gi_mode = GeometryInstance3D.GI_MODE_DYNAMIC; one_light(m)
# ---- the living part: forearms that twist along their length, blinking, small movements of the eyes, a face that goes with a gesture
class Late extends SkeletonModifier3D:
	var rig: Rig
	func _process_modification_with_delta(dt: float) -> void: if rig: rig._late(dt)
const MOOD := {"Wave": {"smile": .8, "brow": .4}, "ThumbsUp": {"smile": .7}, "Dance": {"smile": .9, "brow": .3}, "Clap": {"smile": .8}, "Shrug": {"brow": .8}, "Stop": {"frown": .7}, "Point": {"brow": .3}, "Shush": {"frown": .3, "open": .12}, "Beckon": {"brow": .5, "smile": .3}}
var mood := {}
var gaze := Vector2.ZERO        # yaw, pitch of the eyes in the head, radians
var gaze_to := Vector2.ZERO
var gaze_t := 1.0
var blink_t := 2.0              # until the next blink; below zero while one runs
var ex := {"blink": 0.0, "brow": 0.0, "frown": 0.0, "open": 0.0, "smile": 0.0}
## how far bone b has turned about its own length since rest, seen from bone a
func _roll(a: int, b: int) -> float:
	var q := (sk.get_bone_global_pose(a).basis.orthonormalized().inverse() * sk.get_bone_global_pose(b).basis.orthonormalized()).get_rotation_quaternion(); var r := (sk.get_bone_global_rest(a).basis.orthonormalized().inverse() * sk.get_bone_global_rest(b).basis.orthonormalized()).get_rotation_quaternion()
	var d := r.inverse() * q; return wrapf(2.0 * atan2(d.y, d.w), -PI, PI)
## who these eyes could rest on: another person near by, or whoever holds the camera if it stands in front
var mark: Node3D
var mouth: Array[MeshInstance3D] = []
var far := 3.0                  # how far off the eyes meet, metres
func _mid() -> Vector3: var o: Array = facts.eyes[0]; return Vector3(0, o[1], o[2])
var eyes_at := Vector3.ZERO     # between the eyes, in the world, as last drawn: the pose is only whole while the bones are being set
func _eyes_of(n: Node3D) -> Vector3: return n.eyes_at if "eyes_at" in n else n.global_position
func _someone() -> Node3D:
	var at := eyes_at; var best: Node3D = null; var near := 6.0
	for n in get_tree().get_nodes_in_group("rigs") + [get_viewport().get_camera_3d()]:
		if n == null or n == self or not is_instance_valid(n) or not n.is_visible_in_tree(): continue
		var d := at.distance_to(_eyes_of(n)); if d > .35 and d < near and (n is Camera3D or n.sk): near = d; best = n
	return best
func _late(dt: float) -> void:
	for m in mouth: if is_instance_valid(m): m.visible = ex.open > .01 or ex.smile > .15      # seven thousand triangles nobody sees behind closed lips
	for sd in (["Left", "Right"] if mod == null or not "twist" in mod or mod.get("twist").is_empty() else []):      # the walk code turns them itself if it knows them
		var f := sk.find_bone(sd + "ForeArm"); var a := _roll(f, sk.find_bone(sd + "Hand"))
		for q in [["ForeArmTwist1", .5], ["ForeArmTwist2", .92]]: var i := sk.find_bone(sd + q[0]); sk.set_bone_pose_rotation(i, sk.get_bone_rest(i).basis.get_rotation_quaternion() * Quaternion(Vector3.UP, a * q[1]))
		var u := sk.find_bone(sd + "Arm"); var i := sk.find_bone(sd + "ArmTwist"); sk.set_bone_pose_rotation(i, sk.get_bone_rest(i).basis.get_rotation_quaternion() * Quaternion(Vector3.UP, -.7 * _roll(sk.find_bone(sd + "Shoulder"), u)))
	var hb := sk.find_bone("Head"); var hx := sk.global_transform * sk.get_bone_global_pose(hb) * sk.get_bone_global_rest(hb).affine_inverse(); eyes_at = hx * _mid()
	# eyes jump, rest, jump again; a big jump usually brings a blink
	gaze_t -= dt; blink_t -= dt; var still := cur == "Death01"
	if gaze_t < 0.0:
		gaze_t = randf_range(.5, 2.6); var was := gaze_to; mark = _someone() if randf() < .7 else null; far = randf_range(1.2, 6.0); gaze_to = Vector2(randfn(0.0, .10), randfn(0.0, .045)).clamp(Vector2(-.26, -.12), Vector2(.26, .12))
		if was.distance_to(gaze_to) > .22 and blink_t > .3: blink_t = 0.0
	if is_instance_valid(mark):      # on somebody's eyes, small jumps and all, for as long as the neck allows it
		var p: Vector3 = hx.affine_inverse() * _eyes_of(mark) - _mid(); far = maxf(p.length(), .3)
		if p.z > .1 and absf(p.x) < p.z * .62 and absf(p.y) < p.z * .42: gaze_to = Vector2(atan2(p.x, p.z), atan2(p.y, p.z)) + Vector2(sin(gaze_t * 5.0), cos(gaze_t * 3.0)) * .006
		else: mark = null; gaze_t = 0.0
	gaze = gaze.lerp(gaze_to, 1.0 - exp(-38.0 * dt)); var x := sk.get_bone_global_rest(sk.find_bone("Head")).basis.orthonormalized()
	for k in 2:
		var i := sk.find_bone(["Left", "Right"][k] + "Eye"); var r := sk.get_bone_rest(i); var d := Vector3.ZERO; for q in facts.eye_shift: var v: float = sv.get(q, 0.0); if v != 0.0: var a: Array = facts.eye_shift[q]; d += Vector3(a[k * 3], a[k * 3 + 1], a[k * 3 + 2]) * v
		var t := Basis.from_euler(Vector3(-gaze.y, gaze.x + (-.031 if k == 0 else .031) / far, 0)); sk.set_bone_pose_rotation(i, (x.inverse() * t * x * r.basis).get_rotation_quaternion()); sk.set_bone_pose_position(i, r.origin + x.inverse() * (d - t * d))      # the face moved the eye off its bone; turn it about its own middle all the same
	var b := 0.0
	if still: b = 1.0
	elif blink_t < 0.0: var t := -blink_t; b = smoothstep(0.0, .075, t) * (1.0 - smoothstep(.10, .26, t)); if t > .26: blink_t = randf_range(2.0, 6.0) if randf() > .12 else .12
	b = lerpf(.13 if look.sex == "female" else .05, 1.0, b) + clampf(-gaze.y, 0.0, .12) * 1.2 * (1.0 - b)      # lids rest a little way down, and follow the eye
	var want := {"blink": b, "brow": gaze.y * 1.2, "frown": 0.0, "open": 0.0, "smile": 0.0}
	if emoting(): want.merge(mood, true)
	var pl := get_parent() as Player
	if pl and lens and lit != (pl.lamp_on and pl.battery.lamp > 0.0): lit = not lit; lens.set_shader_parameter("glow", 6.0 if lit else 0.0)
	var mv: Variant = mod.get("mv") if mod else null; var pf: float = mv.puff if mv else 0.0; if pf > .35 and want.open == 0.0: want.open = (pf - .35) * (.20 + .12 * sin(float(mv.breath)))      # out of breath
	for k in ex:
		var v: float = want[k] if k == "blink" else lerpf(ex[k], want[k], 1.0 - exp(-7.0 * dt)); if absf(v - ex[k]) < .001 and k != "blink" or v == ex[k]: continue
		ex[k] = v; _face(k, v)
func _face(k: String, v: float) -> void:
	for m in faces:
		if not is_instance_valid(m): continue
		if k == "open" and m.name in ["P_teeth", "P_tongue"]: m.visible = v > .02
		for n in (["e_blinkL", "e_blinkR"] if k == "blink" else ["e_" + k]):
			var i := m.find_blend_shape_by_name(n); if i >= 0: m.set_blend_shape_value(i, v * (float(facts.blink[look.face][0 if n == "e_blinkL" else 1]) if k == "blink" else 1.0))
## body and held things sit on their own layer so a headlamp does not burn out its wearer's hands
static func body_layer(p: int) -> int: return 1 << p      # 2nd to 5th render layer; heads have the 11th to 14th
func hold(id: String) -> Node3D:
	if id == held_id and is_instance_valid(held): return held
	if is_instance_valid(held): held.queue_free()
	held = null; held_id = id
	if id == "": return null
	held = Node3D.new(); held.name = "Held"; add_child(held); held.top_level = true; var m: Node3D = Kit.inst(id if Kit.has(id) else "flashlight"); held.add_child(m); m.name = "model"
	for q in ([m] if m is MeshInstance3D else m.find_children("*", "MeshInstance3D", true, false)): q.gi_mode = GeometryInstance3D.GI_MODE_DYNAMIC; q.layers = body_layer(pid)
	return held
