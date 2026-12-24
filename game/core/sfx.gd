extends Node
## Sound lookup and playback. Numbered takes (name_0, name_1 ...) are chosen at random without immediate repeats.
const DIR := "res://assets/sfx/"
## the recordings were made at very different levels; dB added so beds sit under the footsteps, not beneath hearing
const LEVEL := {"amb_attic": 8.0, "amb_cellar": 19.0, "amb_garage": 14.0, "amb_house": 20.0, "amb_outside": 9.0}
var bank := {}
var last := {}
var pool: Array[AudioStreamPlayer3D] = []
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
	for i in 28: var p := AudioStreamPlayer3D.new(); p.bus = "Room"; p.unit_size = 4.0; p.max_distance = 32.0; p.attenuation_filter_cutoff_hz = 9000.0; add_child(p); pool.append(p)
func pick(n: String) -> AudioStream:
	if not bank.has(n): return null
	var b: Array = bank[n]; var i := randi() % b.size()
	if b.size() > 1 and i == last.get(n, -1): i = (i + 1) % b.size()
	last[n] = i; return b[i]
func at(n: String, pos: Vector3, db := 0.0, pitch := 1.0) -> void:
	var s := pick(n); if s == null: return
	for p in pool: if not p.playing: p.stream = s; p.global_position = pos; p.volume_db = db; p.pitch_scale = pitch * randf_range(0.95, 1.05); p.play(); return
func ui(n: String, db := -6.0) -> void:
	var s := pick(n); if s == null: return
	var p := AudioStreamPlayer.new(); p.stream = s; p.volume_db = db; p.bus = "Effects"; add_child(p); p.play(); p.finished.connect(p.queue_free)
func loop3d(n: String, parent: Node3D, db := 0.0) -> AudioStreamPlayer3D:
	var p := AudioStreamPlayer3D.new(); p.stream = pick(n); p.volume_db = db; p.bus = "Room"; p.unit_size = 4.0; p.max_distance = 26.0; parent.add_child(p); return p
## Crossfade the ambience beds: {"amb_house": 1.0, "amb_outside": 0.2}
func beds(w: Dictionary) -> void:
	for n in w: if not amb.has(n) and bank.has(n): var p := AudioStreamPlayer.new(); p.stream = pick(n); p.bus = "Ambience"; p.volume_db = -60.0; add_child(p); p.play(randf() * 8.0); amb[n] = {"p": p, "v": 0.0}
	for n in amb: amb[n]["t"] = float(w.get(n, 0.0))
func _process(dt: float) -> void:
	_tunes(dt)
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
func reverb(room: float, wet: float) -> void:
	var r: AudioEffectReverb = AudioServer.get_bus_effect(AudioServer.get_bus_index("Room"), 0); r.room_size = lerpf(r.room_size, room, 0.08); r.wet = lerpf(r.wet, wet, 0.08)
