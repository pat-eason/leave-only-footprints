## records the engine's reverb for a grid of settings; tools/reverb_fit.py turns the decays into the table in acoustics.gd
static func run(t) -> void:
	var out := OS.get_environment("OUT"); var caps := []; var rate := AudioServer.get_mix_rate(); var f := FileAccess.open(out + "/meta.txt", FileAccess.WRITE); f.store_line(str(rate))
	var st := AudioStreamWAV.new(); st.format = AudioStreamWAV.FORMAT_16_BITS; st.mix_rate = int(rate); var n := int(rate * 0.25); var d := PackedByteArray(); d.resize(n * 2); seed(4)
	for i in n: d.encode_s16(i * 2, int(randf_range(-9000, 9000)))
	st.data = d
	for size in [0.0, 0.15, 0.3, 0.45, 0.6, 0.75, 0.9, 1.0]:
		for damp in [0.0, 0.5, 1.0]:
			var i := AudioServer.bus_count; AudioServer.add_bus(); AudioServer.set_bus_name(i, "cal%d" % i); var rv := AudioEffectReverb.new(); rv.room_size = size; rv.damping = damp; rv.dry = 0.0; rv.wet = 1.0; rv.predelay_msec = 20.0; rv.predelay_feedback = 0.0; AudioServer.add_bus_effect(i, rv)
			var c := AudioEffectCapture.new(); c.buffer_length = 6.0; AudioServer.add_bus_effect(i, c); caps.append([size, damp, c]); var p := AudioStreamPlayer.new(); p.stream = st; p.bus = "cal%d" % i; t.add_child(p); p.play()
	var i0 := AudioServer.bus_count; AudioServer.add_bus(); AudioServer.set_bus_name(i0, "raw"); var c0 := AudioEffectCapture.new(); c0.buffer_length = 6.0; AudioServer.add_bus_effect(i0, c0); var p0 := AudioStreamPlayer.new(); p0.stream = st; p0.bus = "raw"; t.add_child(p0); p0.play(); caps.append([-1.0, 0.0, c0])
	await t.wait(5.0)
	for k in caps.size():
		var c: AudioEffectCapture = caps[k][2]; var b := c.get_buffer(c.get_frames_available()); f.store_line("%s %s %d" % [caps[k][0], caps[k][1], b.size()]); var g := FileAccess.open(out + "/r%d.bin" % k, FileAccess.WRITE); g.store_buffer(b.to_byte_array())
	t.check(true, "recorded")
