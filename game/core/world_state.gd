extends Node
## Host-authoritative world state. Things register under an id; players send actions; the host validates and broadcasts patches.
signal patched(id: String, patch: Dictionary)
var things := {}        # id -> Node with handle(action, args, pid) and apply_state(state, patch, instant)
var state := {}         # id -> Dictionary, the whole save file for a stage
var stage_id := ""
var persist := true
func is_host() -> bool: return not Net.online or multiplayer.is_server()
func begin(id: String, saved: Dictionary) -> void:
	things.clear(); state = saved.duplicate(true); stage_id = id
	for k in ["_keys", "_map", "_pois", "_notes", "_flags"]: if not state.has(k): state[k] = {}
	for k in ["rooms", "pins", "strokes"]: if not state._map.has(k): state._map[k] = {}
func register(id: String, n: Node) -> void:
	if things.has(id): push_error("duplicate thing id " + id)
	things[id] = n
	if state.has(id) and not state[id].is_empty(): n.apply_state(state[id], state[id], true)
func get_state(id: String) -> Dictionary: return state.get(id, {})
func has_key(k: String) -> bool: return state.get("_keys", {}).has(k)
## Ask for something to happen. Safe to call from any peer.
func act(id: String, action: String, args := {}, pid := 1) -> void:
	if is_host(): _do(id, action, args, pid)
	else: _do.rpc_id(1, id, action, args, pid)
@rpc("any_peer", "call_remote", "reliable")
func _do(id: String, action: String, args: Dictionary, pid: int) -> void:
	if not is_host(): return
	var from := multiplayer.get_remote_sender_id() if Net.online else 0
	if from > 1 and Net.owner_of(pid) != from: return    # a peer may only act for its own players
	var patch := {}
	if id.begins_with("_"): patch = args if action == "set" else {}
	elif things.has(id): patch = things[id].handle(action, args, pid)
	if patch.is_empty(): return
	if Net.online: _apply.rpc(id, patch)
	else: _apply(id, patch)
@rpc("authority", "call_local", "reliable")
func _apply(id: String, patch: Dictionary) -> void:
	if not state.has(id): state[id] = {}
	_merge(state[id], patch)
	if things.has(id): things[id].apply_state(state[id], patch, false)
	patched.emit(id, patch)
func _merge(a: Dictionary, b: Dictionary) -> void:
	for k in b:
		if b[k] == null: a.erase(k)
		elif b[k] is Dictionary and a.get(k) is Dictionary: _merge(a[k], b[k])
		else: a[k] = b[k].duplicate(true) if b[k] is Dictionary or b[k] is Array else b[k]
## host-side patch from game logic (timers, pressure plates)
func host_patch(id: String, patch: Dictionary) -> void:
	if not is_host(): return
	if Net.online: _apply.rpc(id, patch)
	else: _apply(id, patch)
@rpc("any_peer", "call_remote", "reliable")
func ask_snapshot() -> void: if is_host(): _snapshot.rpc_id(multiplayer.get_remote_sender_id(), state)
@rpc("authority", "call_remote", "reliable")
func _snapshot(s: Dictionary) -> void:
	state = s
	for id in things: if state.has(id): things[id].apply_state(state[id], state[id], true)
	for k in state: if k.begins_with("_"): patched.emit(k, state[k])
## one-off cosmetic events (sounds, chalk marks) that do not need saving
func event(ev: String, args := {}) -> void:
	if Net.online: _event.rpc(ev, args)
	else: _event(ev, args)
signal happened(ev: String, args: Dictionary)
@rpc("any_peer", "call_local", "reliable")
func _event(ev: String, args: Dictionary) -> void:
	if ev == "sound": Sfx.at(args.n, args.p, args.get("db", 0.0), args.get("pitch", 1.0))
	happened.emit(ev, args)
