shader_type spatial;
render_mode blend_mul, unshaded, depth_draw_never, shadows_disabled, fog_disabled;
// Algae and rust washed down a wall from the ends of a sill. Multiplies what is behind it.
uniform sampler2D masks : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
varying vec4 own;
void vertex() { own = INSTANCE_CUSTOM; }
void fragment() {
	float d = UV.y; float x = UV.x - 0.5; vec4 a = texture(masks, vec2(UV.x * 1.4 + own.x * 7.0, d * 0.10 + own.y)); vec4 b = texture(masks, vec2(UV.x * 0.5 + own.y * 5.0, d * 0.35)); float ends = exp(-pow((abs(x) - 0.37 + (b.r - 0.5) * 0.10 * (0.3 + d)) * 9.5, 2.0));
	float run = smoothstep(0.50 + d * 0.30, 0.98, a.r * 0.80 + b.g * 0.22 + ends * 0.30) * smoothstep(1.0, 0.45, d) * smoothstep(0.5, 0.44, abs(x)); float top = smoothstep(0.16, 0.0, d) * smoothstep(0.5, 0.42, abs(x));
	vec3 green = vec3(0.36, 0.40, 0.24); vec3 rust = vec3(0.52, 0.31, 0.18); vec3 c = mix(green, rust, smoothstep(0.5, 0.7, fract(own.x * 3.7 + step(0.0, x) * 0.37)) * ends); ALBEDO = mix(vec3(1.0), c, clamp(run * 0.80 + top * 0.45, 0.0, 0.85));
}
