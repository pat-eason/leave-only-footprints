## host half of the online test: garage -> partner joins -> drive out together -> shared world
static func run(t) -> void:
	t.check(Net.host() == OK, "hosting"); Game.prep(); t.check(await t.adopt("garage"), "in the garage"); t.check(await t.until(func() -> bool: return t.ses.players.size() == 2 and t.ses.peer_ready, 45.0), "partner arrived"); await t.wait(1.0)
	Game.depart("ashby"); await t.wait(1.0); t.check(await t.adopt("ashby"), "at the house"); t.check(await t.until(func() -> bool: return t.ses.players.size() == 2 and t.ses.peer_ready, 45.0), "partner at the house")
	await t.put(8.2, -.9, -5.9); await t.put(8.2, .05, -5.1); await t.open("d_back"); World.act("_flags", "set", {"host_done": true})
	t.check(await t.until(func() -> bool: return World.has_key("key_library")), "partner's key is in the shared pocket"); var q: Player = t.p(2); t.check(q.global_position.distance_to(Vector3(1.6, 0, 6.6)) < .6, "partner stands where they should: %s" % q.global_position)
	t.check(await t.until(func() -> bool: return q.rig.emoting()), "partner's emote plays here"); t.check(await t.until(func() -> bool: return q.hand == "flashlight"), "partner's flashlight shows")
	t.check(await t.until(func() -> bool: return World.state._map.rooms.has("back_parlor")), "partner's sketch is on the plan"); t.p().warp(Vector3(2.2, .05, 5.6)); await t.wait(.3); t.p().hurt_by(200); World.act("_flags", "set", {"host_down": true}); t.check(await t.until(func() -> bool: return t.p().mode == Player.M.WALK and t.p().health > 0, 5.5), "partner got me up at %d" % t.p().health); t.check(t.p().global_position.z < 10, "here, not at the car")
	t.check(await t.until(func() -> bool: return t.ses.players.size() == 1), "partner left cleanly"); t.check(World.has_key("key_library"), "their key stays")
