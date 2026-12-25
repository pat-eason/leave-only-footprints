## the sums behind the sound: rooms ring as long as they should, doors shut sound out, sound comes from the doorway. VERBOSE=1 prints the table
static func run(t) -> void:
	await t.start("ashby"); var w: Node = t.ses.world; var a: Acoustics = w.sound; await t.wait(.6); var R := a.rooms
	if OS.get_environment("VERBOSE"): for id in R: var r = R[id]; print("  %-14s vol %5.0f m3  absorb %5.1f %5.1f %5.1f %5.1f  decay %.2f %.2f %.2f %.2f s" % [id, r.vol, r.a.x, r.a.y, r.a.z, r.a.w, r.t.x, r.t.y, r.t.z, r.t.w])
	print("  openings %d, solve %.2f ms" % [a.ports.size(), a.cost_ms])
	var full: float = R.arch_cellar.t.y; w.set_water(0.0, true); await t.wait(.6); print("  long cellar: %.2f s flooded, %.2f s drained" % [full, R.arch_cellar.t.y]); t.check(R.arch_cellar.t.y > R.front_parlor.t.y * 1.2, "the drained stone cellar rings longer than the furnished parlor (%.2f, %.2f s)" % [R.arch_cellar.t.y, R.front_parlor.t.y]); t.check(R.arch_cellar.t.y > full, "and longer than when it was half full of water")
	t.check(R.library.t.w < R.library.t.y, "treble dies first"); var bad := []; for id in R: if not id.begins_with("dw_") and R[id].t.y < .15 or R[id].t.y > 4.0: bad.append(id)
	t.check(bad.is_empty(), "every room's decay is believable %s" % str(bad))
	# a door between listener and sound
	var d: Node = w.builder.actors.get_children().filter(func(n: Node) -> bool: return str(n.get("id")) == "d_library")[0]; t.p().warp(Vector3(8.2, .05, 10.6), -PI / 2); await t.wait(.4); var src := Vector3(12.5, 1.2, 10.6)
	d.a = 0.0; await t.wait(.7); var shut: Dictionary = a.best(src, "library"); d.a = 1.4; await t.wait(.7); var open: Dictionary = a.best(src, "library"); d.a = .25; await t.wait(.7); var ajar: Dictionary = a.best(src, "library"); d.a = 0.0
	print("  library, listener in the foyer: shut %s  ajar %s  open %s" % [shut.loss, ajar.loss, open.loss]); t.check(shut.loss.y > open.loss.y + 10.0, "shutting the door cuts the middle by 10 dB or more (%.0f)" % (shut.loss.y - open.loss.y)); t.check(shut.loss.z - open.loss.z > shut.loss.x - open.loss.x, "and the treble more than the bass"); t.check(ajar.loss.y > open.loss.y + 2.0 and ajar.loss.y < shut.loss.y - 2.0, "ajar is in between")
	t.check(shut.rev.y > open.rev.y + 8.0, "its echo is shut in with it")
	# round a corner the sound comes from the doorway
	t.p().warp(Vector3(8.0, .05, 3.6), 0); await t.wait(.7); var s2 := Vector3(15.0, 1.2, 3.0); var h: Dictionary = a.best(s2, "dining"); var way: Vector3 = (h.at - t.p().eye_pos()).normalized(); var door: Vector3 = (Vector3(10, 1.2, 5.2) - t.p().eye_pos()).normalized(); print("  round the dining arch: loss %s, %.1f m, off the doorway by %.0f deg" % [h.loss, h.d, rad_to_deg(way.angle_to(door))]); t.check(way.angle_to(door) < .5, "comes from the arch"); t.check(h.loss.w > h.loss.x + 1.0, "corner dulls it")
	# from the cellar, up through the stair
	var c: Dictionary = a.best(Vector3(8, -1.6, 8), "arch_cellar"); print("  from the long cellar: loss %s d %.1f" % [c.loss, c.d]); t.check(c.loss.w > 18.0, "a noise in the cellar is faint and dull upstairs")
	# outdoors
	t.p().warp(Vector3(3, .05, 10.5), 0); await t.wait(.7); var o1: Vector4 = Acoustics.db(a.leak("")); t.p().warp(Vector3(3, -2.85, 5), 0); await t.wait(.7); var o2: Vector4 = Acoustics.db(a.leak("")); print("  outdoors: parlor -%s dB, root cellar -%s dB" % [o1, o2]); t.check(o2.y > o1.y + 6.0, "the yard is quieter in the cellar"); t.check(Acoustics.db(a.leak("amb_cellar")).y < .1, "in the cellar you hear the cellar")
	t.p().warp(Vector3(8, -.9, 20), 0); await t.wait(.7); t.check(a.leak("").y == 1.0, "outside is outside")
	Sfx.at("floor_break", t.p().eye_pos() + Vector3(1, 0, 0)); await t.wait(.1); t.check(Sfx.voices[0].dry.playing, "sounds play"); await t.wait(.3)
