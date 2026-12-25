class_name Contact
## The soft dark patch where something meets the floor. Fixed furniture has it in the traced light; things that move carry one with them.
static var _t: ImageTexture
static func _tex() -> ImageTexture:
	if _t == null:
		var im := Image.create_empty(64, 64, false, Image.FORMAT_RGBA8)
		for y in 64: for x in 64: var d := Vector2(absf(x - 31.5), absf(y - 31.5)) / 31.5; var o := Vector2(maxf(d.x - .52, 0), maxf(d.y - .52, 0)).length() / .48; var k := pow(clampf(1.0 - o, 0, 1), 1.8); im.set_pixel(x, y, Color(0, 0, 0, k))
		im.generate_mipmaps(); _t = ImageTexture.create_from_image(im)
	return _t
static var _g: ImageTexture
## dirt that has gathered round something nobody has moved in years: ragged, brown, thickest against it
static func _soil() -> ImageTexture:
	if _g == null:
		var im := Image.create_empty(128, 128, false, Image.FORMAT_RGBA8); var f := FastNoiseLite.new(); f.seed = 7; f.frequency = .05; f.fractal_octaves = 4
		for y in 128: for x in 128:
			var d := Vector2(absf(x - 63.5), absf(y - 63.5)) / 63.5; var o := Vector2(maxf(d.x - .60, 0), maxf(d.y - .60, 0)).length() / .40; var q := f.get_noise_2d(x, y) * .5 + .5; var k := clampf(1.0 - o - (q - .35) * .9, 0, 1) * smoothstep(1.0, .86, maxf(d.x, d.y)); im.set_pixel(x, y, Color(.055 + q * .03, .044 + q * .025, .033 + q * .02, clampf(k * 1.25, 0, 1) * (.55 + .6 * q)).clamp())
		im.generate_mipmaps(); _g = ImageTexture.create_from_image(im)
	return _g
static func soil(n: Node3D, box: AABB, k := 0.75) -> Decal:
	var d := under(n, box, 1.0, clampf(maxf(box.size.x, box.size.z) * .22, .07, .24)); d.texture_albedo = _soil(); d.modulate = Color(1, 1, 1, k); d.distance_fade_begin = 9.0; d.distance_fade_length = 3.0; return d
static func under(n: Node3D, box: AABB, k := 0.8, spread := 0.10) -> Decal:
	var d := Decal.new(); d.texture_albedo = _tex(); d.size = Vector3(box.size.x + spread * 2, 0.24, box.size.z + spread * 2); d.position = Vector3(box.get_center().x, box.position.y, box.get_center().z); d.modulate = Color(0, 0, 0, k); d.albedo_mix = 1.0; d.cull_mask = 1; d.normal_fade = 0.6; d.upper_fade = 0.4; d.lower_fade = 0.6; d.distance_fade_enabled = true; d.distance_fade_begin = 14.0; d.distance_fade_length = 4.0; n.add_child(d); return d
