extends Node
## Sound lookup and playback. Numbered takes (name_0, name_1 ...) are chosen at random without immediate repeats.
const DIR := "res://assets/sfx/"
## the recordings were made at very different levels; dB added so beds sit under the footsteps, not beneath hearing
const LEVEL := {"amb_attic": 8.0, "amb_cellar": 19.0, "amb_garage": 14.0, "amb_house": 20.0, "amb_outside": 9.0}
var bank := {}
var last := {}
var amb := {}
var settle := 12.0
func _ready() -> void:
	process_mode = PROCESS_MODE_ALWAYS
	for f in ResourceLoader.list_directory(DIR):
		var n := f.get_basename(); if f.get_extension() not in ["wav", "mp3", "ogg"]: continue
		var s: AudioStream = load(DIR + f); var i := n.rfind("_"); var key := n.substr(0, i) if i > 0 and n.substr(i + 1).is_valid_int() else n
		if s is AudioStreamMP3: s.loop = true
		if not bank.has(key): bank[key] = []
		bank[key].append(s)
	_buses(); for i in 28: voices.append(Voice.new(self))
func pick(n: String) -> AudioStream:
	if not bank.has(n): return null
	var b: Array = bank[n]; var i := randi() % b.size()
	if b.size() > 1 and i == last.get(n, -1): i = (i + 1) % b.size()
	last[n] = i; return b[i]
func at(n: String, pos: Vector3, db := 0.0, pitch := 1.0) -> void:
	var s := pick(n); if s == null: return
	for v in voices: if not v.dry.playing and not v.wet.playing: v.start(s, pos, db, pitch * randf_range(0.95, 1.05)); return
func ui(n: String, db := -6.0) -> void:
	var s := pick(n); if s == null: return
	var p := AudioStreamPlayer.new(); p.stream = s; p.volume_db = db; p.bus = "Effects"; add_child(p); p.play(); p.finished.connect(p.queue_free)
## a sound that stays with `parent`; the caller starts, stops and sets volume_db, the room does the rest
func loop3d(n: String, parent: Node3D, db := 0.0) -> AudioStreamPlayer3D:
	var p := AudioStreamPlayer3D.new(); p.stream = pick(n); p.volume_db = db; p.bus = "Room"; p.unit_size = UNIT; p.max_distance = 60.0; parent.add_child(p); loops.append(p); return p
## ------------------------------------------------------------------ the room around the sound (the sums are in acoustics.gd)
## Each room being heard borrows a pair of buses: one for what comes straight from the source, one for its echo. Both carry a tone
## control set to what the path between that room and the listener lets through. "Room" is the listener's own room answering back.
const UNIT := 4.0
const PAIRS := 8
const WET := -17.0      # the echo against the direct sound, set by ear and meter; the differences between rooms are the computed ones
## measured from the engine's reverb (tests/play/reverbcal, tools/reverb_fit.py): room_size -> [decay at 500 Hz, level in dB]
const DECAY := [[0.0, .59, 4.3], [.15, .74, 5.5], [.30, .95, 6.7], [.45, 1.18, 8.1], [.60, 1.58, 9.8], [.75, 2.48, 11.8], [.90, 4.3, 14.9], [1.0, 7.6, 18.8]]
var voices: Array[Voice] = []
var loops: Array[AudioStreamPlayer3D] = []
var ac: Acoustics
var slots := []            # {room, used, loss, rev, want_l, want_r, size, damp, wet}
var vent: Array[AudioStreamPlayer3D] = []
var clock := 0.0
class Voice:
	var dry := AudioStreamPlayer3D.new()
	var wet := AudioStreamPlayer3D.new()
	var src := Vector3.ZERO
	var room := ""
	var vol := 0.0
	var next := 0.0
	var fx: Node
	func _init(f: Node) -> void:
		fx = f; dry.unit_size = UNIT; dry.max_distance = 60.0; dry.attenuation_filter_cutoff_hz = 20500.0; wet.attenuation_model = AudioStreamPlayer3D.ATTENUATION_DISABLED; wet.attenuation_filter_cutoff_hz = 20500.0; dry.bus = "Room"; wet.bus = "Room"; f.add_child(dry); f.add_child(wet)
	func start(s: AudioStream, p: Vector3, db: float, pitch: float) -> void:
		src = p; vol = db; dry.stream = s; dry.pitch_scale = pitch; dry.volume_db = db; dry.global_position = p
		if fx.ac == null: dry.bus = "Room"; dry.play(); return
		room = fx.ac.w.locate(p)[1]; wet.stream = s; wet.pitch_scale = pitch; place(true); dry.play(); wet.play()
	func place(now: bool) -> void:
		var h: Dictionary = fx.ac.best(src, room); if h.is_empty(): dry.bus = "Room"; return
		var i: int = fx.slot(room, h, now); dry.bus = "D%d" % i; wet.bus = "W%d" % i; dry.global_position = h.at if now else dry.global_position.lerp(h.at, .4)
		wet.global_position = h.ear.p + (h.at - h.ear.p).normalized() * 2.0; wet.panning_strength = .25 if h.here else 1.0; wet.volume_db = vol + fx.slots[i].wet; next = .1
func _buses() -> void:
	for i in PAIRS:
		for k in ["D%d" % i, "W%d" % i]:
			var n := AudioServer.bus_count; AudioServer.add_bus(); AudioServer.set_bus_name(n, k); send(n, "Room")
			if k[0] == "W": var r := AudioEffectReverb.new(); r.dry = 0.0; r.wet = 1.0; r.predelay_msec = 20.0; r.predelay_feedback = 0.0; r.spread = 1.0; AudioServer.add_bus_effect(n, r)
			else: var d := AudioEffectDelay.new(); d.feedback_active = false; d.tap1_level_db = -60.0; d.tap2_level_db = -60.0; d.tap1_pan = -.8; d.tap2_pan = .8; AudioServer.add_bus_effect(n, d)
			AudioServer.add_bus_effect(n, AudioEffectEQ6.new())
		slots.append({"room": "-", "used": 0.0, "loss": Vector4.ZERO, "rev": Vector4.ZERO, "wl": Vector4.ZERO, "wr": Vector4.ZERO, "wet": -20.0, "here": true})
	var o := AudioServer.bus_count; AudioServer.add_bus(); AudioServer.set_bus_name(o, "Outdoors"); send(o, "Ambience"); AudioServer.add_bus_effect(o, AudioEffectEQ6.new())
	var rv: AudioEffectReverb = AudioServer.get_bus_effect(AudioServer.get_bus_index("Room"), 0); rv.predelay_msec = 20.0; rv.predelay_feedback = 0.0
func slot(room: String, h: Dictionary, now: bool) -> int:
	var i := -1; var old := INF
	for k in PAIRS: if slots[k].room == room: i = k; break
	if i < 0:
		for k in PAIRS: if slots[k].used < old: old = slots[k].used; i = k
		now = true
	var s: Dictionary = slots[i]; s.room = room; s.used = clock; s.wl = h.loss; s.wr = h.rev; s.here = h.here; send(AudioServer.get_bus_index("D%d" % i), "Effects" if h.here else "Room"); send(AudioServer.get_bus_index("W%d" % i), "Effects" if h.here else "Room")
	if now: s.loss = s.wl; s.rev = s.wr; _tone(i); _echo(i)
	return i
## the mixer reads a bus's destination on its own thread and Godot does not guard it, so changing one unguarded can crash the game
static func send(i: int, to: StringName) -> void:
	if AudioServer.get_bus_send(i) == to: return
	AudioServer.lock(); AudioServer.set_bus_send(i, to); AudioServer.unlock()
static func eq(e: AudioEffectEQ, l: Vector4) -> void:
	for k in 6: e.set_band_gain_db(k, -minf([l.x, l.x, lerpf(l.x, l.y, .7), lerpf(l.y, l.z, .5), lerpf(l.z, l.w, .7), l.w * 1.1][k], 60.0))
func _tone(i: int) -> void: eq(AudioServer.get_bus_effect(AudioServer.get_bus_index("D%d" % i), 1), slots[i].loss); eq(AudioServer.get_bus_effect(AudioServer.get_bus_index("W%d" % i), 1), slots[i].rev)
static func size_for(t: float) -> Array:
	for k in range(1, DECAY.size()): if t < DECAY[k][1]: var f := clampf((t - DECAY[k - 1][1]) / (DECAY[k][1] - DECAY[k - 1][1]), 0.0, 1.0); return [lerpf(DECAY[k - 1][0], DECAY[k][0], f), lerpf(DECAY[k - 1][2], DECAY[k][2], f)]
	return [1.0, 18.8]
## the room's own echo: how long it lasts, how fast the treble goes, how loud it stands against the source
func set_echo(r: AudioEffectReverb, q: Acoustics.Room) -> float:
	var s := size_for(q.t.y); r.room_size = s[0]; r.damping = clampf((q.t.w / q.t.y - .30) / .45, 0.0, 1.0); r.predelay_msec = clampf(4000.0 * q.vol / q.surf / Acoustics.C, 4.0, 60.0); r.hipass = 0.0
	return minf(20.0 * log(UNIT) / log(10.0) + 10.0 * log(50.27 / maxf(q.a.y, .5)) / log(10.0) - s[1] + WET, 6.0) - 6.0 * clampf(.59 / maxf(q.t.y, .1) - 1.0, 0.0, 2.0)
func _echo(i: int) -> void:
	var s: Dictionary = slots[i]; var q: Acoustics.Room = ac.rooms.get(s.room) if ac else null; if q == null: s.wet = -60.0; return
	s.wet = set_echo(AudioServer.get_bus_effect(AudioServer.get_bus_index("W%d" % i), 0), q)
func enter(a: Acoustics) -> void:
	ac = a; for s in slots: s.room = "-"; s.used = 0.0
	for v in voices: v.dry.stop(); v.wet.stop()
	loops = loops.filter(func(p) -> bool: return is_instance_valid(p))
	if a: a.tree_exiting.connect(func() -> void: if ac == a: ac = null)
func _space(dt: float) -> void:
	clock += dt
	if ac == null or ac.ears.is_empty():
		for v in vent: v.stream_paused = true
		return
	for v in voices: if v.dry.playing or v.wet.playing: v.next -= dt; if v.next < 0.0: v.place(false)
	for p in loops:
		if not is_instance_valid(p) or not p.playing: continue
		var s: Vector3 = p.get_parent().global_position + (Vector3.UP * 1.5 if p.get_parent() is Player else Vector3.ZERO); var h := ac.best(s, ac.w.locate(s)[1]); if h.is_empty(): continue
		var i := slot(ac.w.locate(s)[1], h, false); p.bus = "D%d" % i; p.global_position = h.at
	var e: Dictionary = ac.ears[0]; var k := 1.0 - exp(-dt * 9.0)
	for i in PAIRS:
		var s: Dictionary = slots[i]; if clock - s.used > .5: continue
		s.loss = s.loss.lerp(s.wl, k); s.rev = s.rev.lerp(s.wr, k); _tone(i)
	beat -= dt
	if beat < 0.0:
		beat = .2; var me: Acoustics.Room = ac.rooms.get(e.room); var rv: AudioEffectReverb = AudioServer.get_bus_effect(AudioServer.get_bus_index("Room"), 0)
		if me: rv.wet = db_to_linear(set_echo(rv, me) - 8.0)
		else: rv.wet = 0.0
		var cam := get_viewport().get_camera_3d(); var sl := ac.slaps(cam, e.room) if cam and me else []
		for i in PAIRS:
			if clock - slots[i].used < 3.0: _echo(i)
			var d: AudioEffectDelay = AudioServer.get_bus_effect(AudioServer.get_bus_index("D%d" % i), 0); var on: bool = not sl.is_empty() and slots[i].room == e.room
			d.tap1_level_db = sl[0][1] if on else -60.0; d.tap2_level_db = sl[1][1] if on else -60.0
			if on: d.tap1_delay_ms = lerpf(d.tap1_delay_ms, sl[0][0] * 1000.0, .5) if d.tap1_delay_ms < 90.0 else sl[0][0] * 1000.0; d.tap2_delay_ms = lerpf(d.tap2_delay_ms, sl[1][0] * 1000.0, .5) if d.tap2_delay_ms < 90.0 else sl[1][0] * 1000.0
		_outdoors(e)
var beat := 0.0
var out_loss := Vector4.ZERO
## the wind and the birds come in by the windows and doors nearest you, as loud and as dull as those let them
func _outdoors(e: Dictionary) -> void:
	if not bank.has("amb_outside"): return
	var inside: bool = ac.rooms.has(e.room) and not ac.w.def.has("prep"); var l := Acoustics.db(ac.leak("")); out_loss = out_loss.lerp(l, .35); eq(AudioServer.get_bus_effect(AudioServer.get_bus_index("Outdoors"), 0), out_loss)
	while vent.size() < 3: var p := AudioStreamPlayer3D.new(); p.stream = pick("amb_outside"); p.bus = "Ambience"; p.unit_size = 1.6; p.max_distance = 26.0; p.volume_db = -60.0; add_child(p); p.play(vent.size() * 7.3 + 1.0); vent.append(p)
	var q := ac.vents(3) if inside else []
	for i in 3:
		var p := vent[i]; var to := -60.0 if i >= q.size() else 10.0 * log(maxf(q[i][1], 1e-6)) / log(10.0) + float(LEVEL.amb_outside) + 3.0
		if i < q.size() and p.volume_db < -34.0: p.global_position = q[i][0]
		elif i < q.size() and p.global_position.distance_to(q[i][0]) > 1.0: to = -60.0      # fade out here before moving to the next opening
		p.volume_db = move_toward(p.volume_db, maxf(to, -60.0), 6.0); p.stream_paused = p.volume_db < -48.0
## Crossfade the ambience beds: {"amb_house": 1.0, "amb_outside": 0.2}
func beds(w: Dictionary) -> void:
	for n in w: if not amb.has(n) and bank.has(n): var p := AudioStreamPlayer.new(); p.stream = pick(n); p.bus = "Outdoors" if n == "amb_outside" else "Ambience"; p.volume_db = -60.0; add_child(p); p.play(randf() * 8.0); amb[n] = {"p": p, "v": 0.0}
	for n in amb: amb[n]["t"] = float(w.get(n, 0.0))
func _process(dt: float) -> void:
	_tunes(dt); _space(dt)
	for n in amb: var a: Dictionary = amb[n]; a.v = move_toward(a.v, a.get("t", 0.0), dt * 0.7); a.p.volume_db = linear_to_db(maxf(a.v, 0.0005)) + float(LEVEL.get(n, 0.0)); a.p.stream_paused = a.v < 0.001
## one piece of music at a time, faded in and out; "" for silence
var tune := ""
var radio := true
var songs := {}
func music(n: String) -> void: tune = n
func _tunes(dt: float) -> void:
	if tune != "" and not songs.has(tune) and ResourceLoader.exists("res://assets/music/%s.ogg" % tune): var s: AudioStreamOggVorbis = load("res://assets/music/%s.ogg" % tune); s.loop = true; var q := AudioStreamPlayer.new(); q.stream = s; q.bus = "Music"; q.volume_db = -60.0; add_child(q); q.play(); songs[tune] = {"p": q, "v": 0.0}
	for k in songs:
		var a: Dictionary = songs[k]; var on: bool = k == tune and (radio or k != "garage"); a.v = move_toward(a.v, 1.0 if on else 0.0, dt * (0.30 if on else 0.45)); a.p.volume_db = linear_to_db(maxf(a.v * a.v, 0.0005)); a.p.stream_paused = a.v < 0.001
