extends Node
## Two-player sessions over ENet: direct IP, LAN discovery and optional UPnP. Swap `peer` creation for a platform relay (Steam/PSN/Xbox/NEX) later.
signal roster_changed
signal joined
signal failed(why: String)
signal partner_left
signal lan_found(list: Array)
const PORT := 27611
const LAN_PORT := 27612
const VERSION := 1
var online := false
var roster := {1: {"peer": 1, "look": {}, "load": {}, "name": "Explorer"}}   # pid -> info; at most two
var udp: PacketPeerUDP
var lan := {}
var beat := 0.0
var public_ip := ""
var _up: Thread
func _ready() -> void:
	process_mode = PROCESS_MODE_ALWAYS
	multiplayer.peer_connected.connect(func(_id): pass)
	multiplayer.peer_disconnected.connect(_gone)
	multiplayer.connected_to_server.connect(func(): _hello.rpc_id(1, VERSION, Game.me()))
	multiplayer.connection_failed.connect(func(): leave(); failed.emit("No answer from that address."))
	multiplayer.server_disconnected.connect(func(): leave(); partner_left.emit())
func owner_of(pid: int) -> int: return roster.get(pid, {}).get("peer", 0)
func my_pid() -> int:
	if not online: return 1
	for p in roster: if roster[p].peer == multiplayer.get_unique_id(): return p
	return 1
func is_local(pid: int) -> bool: return not online or owner_of(pid) == multiplayer.get_unique_id()
func solo() -> void: leave(); roster = {1: Game.me()}; roster[1]["peer"] = 1; roster_changed.emit()
func couch() -> void: solo(); roster[2] = Game.me(2); roster[2]["peer"] = 1; roster_changed.emit()
func host(port := PORT) -> Error:
	leave(); var p := ENetMultiplayerPeer.new(); var e := p.create_server(port, 1)
	if e != OK: failed.emit("Could not open port %d." % port); return e
	multiplayer.multiplayer_peer = p; online = true; roster = {1: Game.me()}; roster[1]["peer"] = 1; roster_changed.emit()
	udp = PacketPeerUDP.new(); udp.set_broadcast_enabled(true); udp.set_dest_address("255.255.255.255", LAN_PORT); return OK
func map_port() -> void:   # opt-in: ask the router to forward the port
	if _up and _up.is_alive(): return
	_up = Thread.new(); _up.start(func():
		var u := UPNP.new(); if u.discover(2000) == OK and u.get_gateway() and u.get_gateway().is_valid_gateway(): u.add_port_mapping(PORT, PORT, "Leave Only Footprints", "UDP"); var ip := u.query_external_address(); (func(): public_ip = ip; roster_changed.emit()).call_deferred()
		else: (func(): public_ip = "?"; roster_changed.emit()).call_deferred())
func join(addr: String, port := PORT) -> Error:
	leave(); if ":" in addr: port = int(addr.get_slice(":", 1)); addr = addr.get_slice(":", 0)
	var p := ENetMultiplayerPeer.new(); var e := p.create_client(addr, port)
	if e != OK: failed.emit("That address doesn't look right."); return e
	multiplayer.multiplayer_peer = p; online = true; return OK
func leave() -> void:
	if online: multiplayer.multiplayer_peer.close(); multiplayer.multiplayer_peer = OfflineMultiplayerPeer.new()
	online = false; if udp: udp.close(); udp = null
@rpc("any_peer", "call_remote", "reliable")
func _hello(ver: int, info: Dictionary) -> void:
	var id := multiplayer.get_remote_sender_id()
	if ver != VERSION or roster.size() > 1: _sorry.rpc_id(id, "That session is full." if ver == VERSION else "Different game version."); return
	info["peer"] = id; roster[2] = info; _roster.rpc(roster, Game.where()); roster_changed.emit()
@rpc("authority", "call_remote", "reliable")
func _sorry(why: String) -> void: leave(); failed.emit(why)
@rpc("authority", "call_remote", "reliable")
func _roster(r: Dictionary, where: Dictionary) -> void:
	var first := not roster.has(my_pid()) or roster.size() < 2; roster = r; roster_changed.emit(); if first or Game.scene == null: joined.emit(); Game.follow(where)
func push_me() -> void:    # look or loadout changed
	var pid := my_pid(); var i := Game.me(); i["peer"] = roster.get(pid, {}).get("peer", 1); roster[pid] = i; roster_changed.emit(); if online: _info.rpc(pid, i)
@rpc("any_peer", "call_remote", "reliable")
func _info(pid: int, i: Dictionary) -> void:
	if owner_of(pid) == multiplayer.get_remote_sender_id(): roster[pid] = i; roster_changed.emit()
func _gone(id: int) -> void:
	for p in roster.keys(): if roster[p].peer == id: roster.erase(p)
	roster_changed.emit(); partner_left.emit()
# ---- LAN discovery
func browse(on: bool) -> void:
	if udp and not online: udp.close(); udp = null
	if on and not online: lan.clear(); udp = PacketPeerUDP.new(); if udp.bind(LAN_PORT) != OK: udp = null
func _process(dt: float) -> void:
	if udp == null: return
	if online:
		beat -= dt; if beat < 0.0 and multiplayer.is_server(): beat = 1.5; udp.put_packet(JSON.stringify({"g": "lof", "v": VERSION, "n": roster[1].get("name", "Explorer"), "p": PORT, "full": roster.size() > 1}).to_utf8_buffer())
		return
	var dirty := false
	while udp.get_available_packet_count() > 0:
		var j = JSON.parse_string(udp.get_packet().get_string_from_utf8()); if j is Dictionary and j.get("g") == "lof": lan[udp.get_packet_ip()] = j; dirty = true
	if dirty: lan_found.emit(lan.keys().map(func(k): return {"ip": k, "name": String(lan[k].n).left(24), "full": lan[k].full}))
