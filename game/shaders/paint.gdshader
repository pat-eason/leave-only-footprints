shader_type spatial;
// Old oil paint on wood: yellowed, grimy, crazed and chipped back to timber.
uniform sampler2D wood_d : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D wood_n : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D crack_n : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D masks : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec3 paint : source_color = vec3(0.74, 0.71, 0.62);
uniform float dusty = 1.0;       // 0 outdoors, where the rain sees to it
uniform float turn = 0.0;        // 1 where the boards run along V: the grain goes with them
uniform float weather = 0.0;     // 1 outdoors: tops worn to grey wood, green where it stays wet, splashed near the ground
uniform float chip : hint_range(0.0, 1.0) = 0.35;
#include "res://shaders/open_air.gdshaderinc"
varying vec3 wp; varying vec3 wn; varying vec3 on;
void vertex() { on = NORMAL; wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; wn = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz); }
void fragment() {
	vec4 a = texture(masks, UV * 0.37 + wp.xz * 0.05); vec4 b = texture(masks, UV * 1.9); vec4 c = texture(masks, UV * 5.3);
	vec2 gv = (turn > 0.5 ? UV.yx : UV) * 0.8;
	float low = smoothstep(0.55, 0.0, fract(wp.y / 3.6 + 0.0001) * 3.6) * 0.10;
	float k = a.r * 0.45 + b.g * 0.35 + c.r * 0.20 + low; float worn = weather * smoothstep(0.6, 0.95, wn.y) * 0.34; k += worn; float bare = smoothstep(0.0, 0.035, k - mix(1.02, 0.52, chip));
	float edge = smoothstep(-0.05, 0.0, k - mix(1.02, 0.52, chip)) * (1.0 - bare);
	vec3 wd = texture(wood_d, gv).rgb * vec3(0.52, 0.43, 0.36);
	wd = mix(wd, vec3(dot(wd, vec3(0.33))) * vec3(1.45, 1.42, 1.36), weather * 0.85);
	vec3 pt = paint * (0.80 + 0.22 * b.r) * mix(vec3(1.0), vec3(0.62, 0.56, 0.46), clamp(smoothstep(0.45, 0.9, a.g) * 0.6 + low * 2.0, 0.0, 1.0));
	pt = mix(pt, pt * 1.12, edge); ALBEDO = mix(pt, wd, bare);
	NORMAL_MAP = mix(mix(vec3(0.5, 0.5, 1.0), texture(crack_n, UV * 0.8).rgb, 0.55), texture(wood_n, gv).rgb, bare); ROUGHNESS = mix(0.52 + 0.3 * a.g, 0.95, bare); SPECULAR = 0.4;
	if (weather > 0.0) { float splash = smoothstep(0.45, -0.55, wp.y + (b.r - 0.5) * 0.5) * (1.0 - smoothstep(0.6, 0.95, wn.y) * 0.5); vec4 e = texture(masks, UV * vec2(0.55, 1.10) + wp.zx * 0.05); ALBEDO = mix(ALBEDO, vec3(0.085, 0.098, 0.042), smoothstep(0.52, 0.84, e.g * 0.6 + b.r * 0.4 + splash * 0.14) * 0.38); ALBEDO = mix(ALBEDO, vec3(0.082, 0.064, 0.044), splash * 0.62); }
	// ledges: sills, rails, the tops of skirtings and door panels
	vec4 d = texture(masks, wp.xz * 0.83); vec4 g = texture(masks, wp.xz * 6.1); float lie = smoothstep(0.35, 0.95, wn.y); float tau = dusty * (lie * (0.30 + 0.55 * smoothstep(0.25, 0.7, d.r) + 0.2 * (g.g - 0.5)) + 0.025 * g.r); float du = 1.0 - exp(-tau / max(dot(NORMAL, VIEW), 0.18));
	ALBEDO = mix(ALBEDO, vec3(0.150, 0.135, 0.110) * (0.88 + 0.24 * g.g), clamp(du, 0.0, 0.93)); ROUGHNESS = mix(ROUGHNESS, 1.0, du); SPECULAR *= 1.0 - 0.8 * du; NORMAL_MAP = mix(NORMAL_MAP, vec3(0.5, 0.5, 1.0), du * 0.6);
	EMISSION = outdoors(ALBEDO, on, wn);
}
