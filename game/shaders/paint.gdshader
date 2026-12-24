shader_type spatial;
// Old oil paint on wood: yellowed, grimy, crazed and chipped back to timber.
uniform sampler2D wood_d : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D wood_n : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D crack_n : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D masks : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec3 paint : source_color = vec3(0.74, 0.71, 0.62);
uniform float chip : hint_range(0.0, 1.0) = 0.35;
varying vec3 wp; varying vec3 wn;
void vertex() { wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; wn = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz); }
void fragment() {
	vec4 a = texture(masks, UV * 0.37 + wp.xz * 0.05); vec4 b = texture(masks, UV * 1.9); vec4 c = texture(masks, UV * 5.3);
	float low = smoothstep(0.55, 0.0, fract(wp.y / 3.6 + 0.0001) * 3.6) * 0.10;
	float k = a.r * 0.45 + b.g * 0.35 + c.r * 0.20 + low; float bare = smoothstep(0.0, 0.035, k - mix(1.02, 0.52, chip));
	float edge = smoothstep(-0.05, 0.0, k - mix(1.02, 0.52, chip)) * (1.0 - bare);
	vec3 wd = texture(wood_d, UV * 0.8).rgb * vec3(0.52, 0.43, 0.36);
	vec3 pt = paint * (0.80 + 0.22 * b.r) * mix(vec3(1.0), vec3(0.62, 0.56, 0.46), clamp(smoothstep(0.45, 0.9, a.g) * 0.6 + low * 2.0, 0.0, 1.0));
	pt = mix(pt, pt * 1.12, edge); ALBEDO = mix(pt, wd, bare);
	NORMAL_MAP = mix(mix(vec3(0.5, 0.5, 1.0), texture(crack_n, UV * 0.8).rgb, 0.55), texture(wood_n, UV * 0.8).rgb, bare); ROUGHNESS = mix(0.52 + 0.3 * a.g, 0.95, bare); SPECULAR = 0.4;
}
