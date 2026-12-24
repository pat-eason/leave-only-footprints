shader_type spatial;
render_mode cull_disabled, blend_mix, depth_draw_never;
// Dusty web: torn sheet of threads, only really visible when light rakes it.
uniform sampler2D masks : hint_default_white, filter_linear_mipmap, repeat_enable;
void fragment() {
	vec4 a = texture(masks, UV * 0.9 + 0.31); vec4 b = texture(masks, vec2(UV.x * 3.0 - UV.y * 2.0, UV.y * 0.35)); vec4 c = texture(masks, vec2(UV.y * 3.4, (UV.x + UV.y) * 0.3)); vec4 f = texture(masks, UV * 5.0);
	float th = max(smoothstep(0.60, 0.72, b.g), smoothstep(0.62, 0.74, c.g)); float sheet = smoothstep(0.34, 0.66, a.r) * 0.22; float edge = smoothstep(0.0, 0.10, min(min(UV.x + 0.02, 1.02 - UV.x), min(UV.y + 0.02, 1.02 - UV.y)));
	ALPHA = clamp((th * 0.30 + sheet) * (0.55 + 0.6 * f.g) * mix(0.5, 1.0, edge), 0.0, 0.5); ALBEDO = vec3(0.36, 0.34, 0.31); ROUGHNESS = 1.0; SPECULAR = 0.05; BACKLIGHT = vec3(0.35);
}
