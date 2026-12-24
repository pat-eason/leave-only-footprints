extends Node
## Profile, gear, stages and scene flow.
signal profile_changed
signal toast(text: String, pid: int)
const PATH := "user://profile.json"
const BODY_KG := 75.0
const PACK_ROOM := 12.0
## slot: where it goes; kg: weight; bulk: backpack space; model: kit piece; tip: what it does for you
const GEAR := {
	"headlamp": {"name": "Headlamp", "slot": "lamp", "kg": 0.12, "model": "headlamp", "tip": "Hands-free light. Short throw, but it is always where you look."},
	"beanie": {"name": "Wool beanie", "slot": "hat", "kg": 0.08, "model": "beanie", "tip": "Warm. That's it. That's the feature."},
	"hard_hat": {"name": "Hard hat", "slot": "hat", "kg": 0.42, "model": "hard_hat", "tip": "Takes a good share of the hurt out of a fall."},
	"respirator": {"name": "Respirator", "slot": "face", "kg": 0.32, "model": "respirator", "tip": "Half mask with P100 filters. Mould and plaster dust stop wearing you down."},
	"boots": {"name": "Work boots", "slot": "feet", "kg": 1.5, "model": "", "tip": "Steel shank and ankle support: you land better and tire more."},
	"trainers": {"name": "Trainers", "slot": "feet", "kg": 0.6, "model": "", "tip": "Light and quiet. No help at all if you land badly."},
	"gloves": {"name": "Gloves", "slot": "hands", "kg": 0.1, "model": "", "tip": "Climbing and cranking take less out of you."},
	"flashlight": {"name": "Flashlight", "slot": "pack", "kg": 0.35, "bulk": 1.0, "model": "flashlight", "hand": true, "tip": "Long throw. Good for reading a floor before you trust it."},
	"batteries": {"name": "Spare batteries", "slot": "pack", "kg": 0.2, "bulk": 0.5, "model": "batteries", "tip": "One full recharge for every light you carry."},
	"panel_light": {"name": "LED panel & stand", "slot": "pack", "kg": 1.9, "bulk": 3.0, "model": "panel_light", "place": true, "tip": "Leave it burning somewhere. It stands in for a partner holding a light."},
	"mirrorless": {"name": "Mirrorless camera", "slot": "pack", "kg": 0.9, "bulk": 1.5, "model": "mirrorless", "hand": true, "tip": "Long zoom, clean in the dark. Your phone works, but not from across a room."},
	"map_board": {"name": "Map board & pencil", "slot": "pack", "kg": 0.4, "bulk": 1.0, "model": "map_board", "hand": true, "tip": "One of you has to draw the plan. No board, no map, no next location."},
	"compass": {"name": "Compass", "slot": "pack", "kg": 0.1, "bulk": 0.25, "model": "seadogs_compass", "tip": "Sits on the map board and shows which way the paper goes."},
	"rope": {"name": "Rope, 20 m", "slot": "pack", "kg": 1.7, "bulk": 2.5, "model": "rope_coil", "place": true, "tip": "Tie it off at a hole and climb down, or back up. Needs something solid."},
	"scope_ladder": {"name": "Telescoping ladder", "slot": "pack", "kg": 5.2, "bulk": 4.0, "model": "scope_ladder", "place": true, "tip": "Gets one person anywhere two could. You will feel every gram."},
	"wedge": {"name": "Door wedge", "slot": "pack", "kg": 0.15, "bulk": 0.25, "model": "wedge", "place": true, "tip": "Holds what a partner would hold."},
	"water": {"name": "Water bottle", "slot": "pack", "kg": 0.8, "bulk": 1.0, "model": "water_bottle", "consume": true, "tip": "Knocks back fatigue. Empty bottles weigh nothing."},
	"snack": {"name": "Granola bar", "slot": "pack", "kg": 0.06, "bulk": 0.25, "model": "snack", "consume": true, "tip": "A little energy when the stairs start to feel long."},
	"first_aid": {"name": "First-aid kit", "slot": "pack", "kg": 0.6, "bulk": 1.0, "model": "first_aid", "consume": true, "tip": "Wrap an ankle, tape a hand. Works on your partner too."},
}
const OUTFIT_KG := {"jacket": 1.4, "sweater": 0.8, "workshirt": 0.4}
const OUTFIT_TIP := {"jacket": "Field jacket: takes the edge off a fall, 1.4 kg", "sweater": "Sweater: in between, 0.8 kg", "workshirt": "Work shirt: light, no protection, 0.4 kg"}
const STAGES := [
	{"id": "ashby", "name": "The Ashby House", "place": "Harrow's End, Vermont", "blurb": "A mill owner's Queen Anne, empty since 1988. Locals say a lamp burned in the tower every night for seventy years.", "playable": true},
	{"id": "mill", "name": "Harrow Woolen Mill", "place": "Harrow's End, Vermont", "blurb": "Four floors of looms on a river that no longer turns them. Opens when the Ashby map is filled in.", "playable": false},
]
const DEFAULT := {
	"name": "Explorer", "look": {"sex": "male", "skin": 0, "hair": 0, "hair_col": 1, "outfit": "jacket", "tint": 0},
	"look2": {"sex": "female", "skin": 1, "hair": 1, "hair_col": 2, "outfit": "sweater", "tint": 2},
	"load": {"lamp": "headlamp", "hat": "beanie", "face": "", "feet": "boots", "hands": "gloves", "pack": {"flashlight": 1, "mirrorless": 1, "map_board": 1, "compass": 1, "water": 1}},
	"load2": {"lamp": "headlamp", "hat": "", "face": "", "feet": "trainers", "hands": "gloves", "pack": {"flashlight": 1, "first_aid": 1, "water": 1, "rope": 1}},
	"stages": {}, "photos": [], "hints": {}}
var p := {}
var scene: Node = null         # current Session (prep room or stage) or menu
var in_stage := false
var ui_block := {}             # pid -> number of open full-screen panels
var test_mode := false
func _ready() -> void:
	process_mode = PROCESS_MODE_ALWAYS; load_profile()
func load_profile() -> void:
	p = DEFAULT.duplicate(true)
	if test_mode: return
	if FileAccess.file_exists(PATH):
		var d = JSON.parse_string(FileAccess.get_file_as_string(PATH))
		if d is Dictionary: p.merge(d, true)
func save_profile() -> void:
	if test_mode: return
	var f := FileAccess.open(PATH + ".tmp", FileAccess.WRITE)
	if f: f.store_string(JSON.stringify(p)); f.close(); DirAccess.rename_absolute(PATH + ".tmp", PATH)
func me(slot := 1) -> Dictionary: return {"look": p["look" if slot == 1 else "look2"].duplicate(true), "load": p["load" if slot == 1 else "load2"].duplicate(true), "name": p.name if slot == 1 else "Player 2"}
func info(pid: int) -> Dictionary: return Net.roster.get(pid, {"look": p.look, "load": p.load, "name": p.name})
func edit(pid: int, key: String, value) -> void:     # change one of my own players
	var second := not Net.online and pid == 2; p[(key + "2") if second else key] = value; save_profile()
	if Net.online: Net.push_me()
	else: Net.roster[pid][key] = value; Net.roster_changed.emit()
	profile_changed.emit()
static func pack_bulk(l: Dictionary) -> float:
	var b := 0.0; for g in l.pack: b += float(GEAR[g].get("bulk", 0.0)) * int(l.pack[g])
	return b
func weight(l: Dictionary, look: Dictionary) -> float:
	var w := 0.9 + float(OUTFIT_KG.get(look.get("outfit", "jacket"), 1.0))      # the empty pack itself, plus clothes
	for s in ["lamp", "hat", "face", "feet", "hands"]: if l.get(s, "") != "": w += float(GEAR[l[s]].kg)
	for g in l.pack: w += float(GEAR[g].kg) * int(l.pack[g])
	return w
# ---- stages
func save_of(id: String) -> Dictionary: return p.stages.get(id, {}).get("world", {})
func store_stage(id: String, world: Dictionary, done: bool) -> void:
	if id == "" or id == "garage": return
	if not p.stages.has(id): p.stages[id] = {}
	p.stages[id]["world"] = world.duplicate(true); p.stages[id]["done"] = done or p.stages[id].get("done", false); save_profile()
func unlocked(i: int) -> bool: return i == 0 or p.stages.get(STAGES[i - 1].id, {}).get("done", false)
func where() -> Dictionary: return {"stage": World.stage_id if scene else "", "host_save": {}}
# ---- flow
func menu() -> void: _swap("res://ui/main.tscn", {})
func prep() -> void:
	if Net.online: _go.rpc("garage", {})
	else: _go("garage", {})
func depart(id: String) -> void:
	if Net.online and not multiplayer.is_server(): return
	if Net.online: _go.rpc(id, save_of(id))
	else: _go(id, save_of(id))
func follow(w: Dictionary) -> void:
	if w.get("stage", "") != "": _go(w.stage, {})
@rpc("authority", "call_local", "reliable")
func _go(id: String, saved: Dictionary) -> void: _swap("res://core/session.tscn", {"id": id, "saved": saved})
func _swap(path: String, args: Dictionary) -> void:
	get_tree().paused = false; ui_block.clear(); Curtain.cover(_load_scene.bind(path, args))
func _load_scene(path: String, args: Dictionary) -> void:
	if scene and is_instance_valid(scene): scene.queue_free()
	elif get_tree().current_scene: get_tree().current_scene.queue_free()
	scene = null; await get_tree().process_frame; await get_tree().process_frame
	var s: Node = load(path).instantiate(); in_stage = args.has("id"); if in_stage: s.name = "Session"; s.setup(args.id, args.saved)
	scene = s; get_tree().root.add_child(s); get_tree().current_scene = s; mouse()
	if s.has_signal("ready_to_show") and not s.get("shown"): await s.ready_to_show
func block(pid: int, on: bool) -> void:
	ui_block[pid] = maxi(0, int(ui_block.get(pid, 0)) + (1 if on else -1)); mouse()
func blocked(pid: int) -> bool: return int(ui_block.get(pid, 0)) > 0
func mouse() -> void:
	if DisplayServer.get_name() == "headless": return
	var free := not in_stage; for k in ui_block: free = free or ui_block[k] > 0
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE if free else Input.MOUSE_MODE_CAPTURED
## teach a control once, then never again
func hint(key: String, t: String, pid := 1) -> void:
	if p.hints.has(key) or test_mode: return
	p.hints[key] = true; toast.emit(t, pid)
func say(t: String, pid := 1) -> void: toast.emit(t, pid)
