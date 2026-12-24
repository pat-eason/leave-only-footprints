shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_disabled, shadows_disabled;
uniform sampler2D masks : hint_default_white, filter_linear_mipmap, repeat_enable;
uniform float grime = 0.5;
varying vec3 wp;
void vertex() { wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; }
void fragment() {
	vec2 u = vec2(wp.x + wp.z, wp.y); float n = texture(masks, u * 0.6).r * 0.6 + texture(masks, u * 2.7).g * 0.4; float edge = smoothstep(0.32, 0.5, max(abs(UV.x - 0.5), abs(UV.y - 0.5)));
	float g = clamp(grime * (n * 1.1 + edge * 0.7 - 0.12), 0.0, 0.92);
	ALBEDO = vec3(0.34, 0.33, 0.29); ALPHA = 0.08 + g * 0.72; ROUGHNESS = mix(0.06, 0.8, g); SPECULAR = 0.5; METALLIC = 0.0;
	BACKLIGHT = vec3(0.35);
}
