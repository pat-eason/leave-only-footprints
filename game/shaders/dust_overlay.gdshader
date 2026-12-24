shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_back, shadows_disabled;
// Settled dust / plaster powder on every upward face. Used as GeometryInstance3D.material_overlay.
uniform sampler2D masks : hint_default_white, filter_linear_mipmap, repeat_enable;
uniform float amount : hint_range(0.0, 1.0) = 0.6;
uniform vec3 color : source_color = vec3(0.33, 0.305, 0.26);
varying vec3 wp; varying vec3 wn;
void vertex() { wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; wn = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz); }
void fragment() {
	float n = texture(masks, wp.xz * 0.55).r * 0.55 + texture(masks, wp.xz * 2.3 + wp.y).g * 0.45;
	float side = texture(masks, wp.xy * 0.9 + wp.z).g * 0.10;
	ALBEDO = color * (0.75 + 0.4 * n); ROUGHNESS = 1.0; SPECULAR = 0.1;
	ALPHA = clamp(smoothstep(0.35, 0.95, wn.y) * (0.25 + 1.1 * n) + side, 0.0, 0.8) * amount;
}
