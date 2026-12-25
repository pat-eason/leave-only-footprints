shader_type spatial;
render_mode cull_disabled;
// Fruiting body of the dry rot fungus (Serpula lacrymans): a fleshy pancake, rust red and folded like a brain where it spores, grey-yellow further out, with a cottony white rim.
// COLOR: r how far from the middle (1 at the rim), g a number of its own. UV: metres across it.
uniform sampler2D masks : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
float folds(vec2 p) {      // meandering ridges some 4 mm apart, closer in the middle
	vec2 q = p + (vec2(texture(masks, p * 2.1).r, texture(masks, p * 2.1 + 0.4).g) - 0.5) * 0.050 + (vec2(texture(masks, p * 7.0 + 0.2).g, texture(masks, p * 7.0 + 0.7).r) - 0.5) * 0.014; vec2 c = q * 190.0;
	return 0.5 + 0.5 * sin(c.x + 1.6 * sin(c.y * 0.62)) * cos(c.y * 0.8 + 1.4 * sin(c.x * 0.47));
}
void fragment() {
	vec2 p = UV + COLOR.g * 3.0; float n = texture(masks, p * 3.0).r; float d = COLOR.r + (n - 0.5) * 0.20; float mid = 1.0 - smoothstep(0.50, 0.78, d); float rim = smoothstep(0.80, 0.93, d); float e = 0.0006;
	float h = folds(p); vec2 g = vec2(folds(p + vec2(e, 0.0)) - h, folds(p + vec2(0.0, e)) - h) / e * 0.0011 * (1.0 - rim) * (0.35 + 0.65 * mid); float cot = texture(masks, p * 23.0).b;
	vec3 rust = mix(vec3(0.040, 0.014, 0.007), vec3(0.150, 0.062, 0.026), h * 0.75 + 0.25 * n); vec3 flesh = mix(vec3(0.165, 0.110, 0.055), vec3(0.215, 0.180, 0.120), n); vec3 white = vec3(0.300, 0.285, 0.240) * (0.70 + 0.3 * cot);
	ALBEDO = mix(mix(flesh, rust, mid), white, rim) * (0.55 + 0.45 * mix(h, 1.0, rim)); NORMAL_MAP = vec3(0.5 - g.x * 0.5, 0.5 - g.y * 0.5, 1.0); NORMAL_MAP_DEPTH = 1.0; ROUGHNESS = mix(0.72, 0.95, rim); SPECULAR = 0.35; ALPHA = smoothstep(1.02, 0.95, d + (cot - 0.5) * 0.12); ALPHA_SCISSOR_THRESHOLD = 0.5;
	BACKLIGHT = white * rim * 0.12; AO = mix(0.55 + 0.45 * h, 1.0, rim);
}
