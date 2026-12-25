shader_type spatial;
render_mode ambient_light_disabled;
// Trunks and limbs. COLOR: r sky that reaches it, g kind (0 furrowed maple, .5 pine, 1 smooth grey beech), b swing.
#include "res://shaders/sky_fill.gdshaderinc"
uniform sampler2D bark_d : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D bark_n : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D masks : hint_default_white, filter_linear_mipmap, repeat_enable;
uniform float sway = 0.05;
varying vec3 wp; varying vec3 wn;
void vertex() {
	vec3 o = MODEL_MATRIX[3].xyz; vec3 w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; float g = 0.55 + 0.45 * sin(TIME * 0.31 + o.x * 0.05); w.xz += vec2(sin(TIME * 1.1 + w.x * 0.45 + w.z * 0.2), cos(TIME * 0.87 + w.z * 0.5)) * sway * COLOR.b * g;
	VERTEX = (inverse(MODEL_MATRIX) * vec4(w, 1.0)).xyz; wp = w; wn = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}
void fragment() {
	float smooth_ = smoothstep(0.6, 0.9, COLOR.g); vec3 c = texture(bark_d, UV).rgb; float l = dot(c, vec3(0.33)); vec4 a = texture(masks, UV * vec2(0.6, 0.25) + wp.y * 0.07); vec4 b = texture(masks, UV * vec2(2.0, 1.1));
	c = mix(mix(vec3(l), c, 0.45) * vec3(0.80, 0.76, 0.70), vec3(0.215, 0.203, 0.178) * (0.45 + 0.95 * a.r) * (0.70 + 0.6 * b.g) * (0.70 + 2.3 * l) * mix(1.0, 0.62, smoothstep(0.62, 0.70, b.b * 0.6 + a.g * 0.4)), smooth_); float north = smoothstep(-0.1, 0.9, -wn.z * 0.8 + wn.y * 0.7);
	c = mix(c, vec3(0.120, 0.132, 0.058) * (0.7 + 0.8 * b.r) * (0.6 + 1.2 * l), smoothstep(0.46, 0.84, a.g * 0.55 + north * 0.42 * smoothstep(3.0, -0.8, wp.y) + b.b * 0.10) * 0.7); c = mix(c, vec3(0.30, 0.33, 0.27), smoothstep(0.66, 0.74, b.g * 0.6 + a.b * 0.4) * 0.45);
	c *= mix(0.55, 1.0, smoothstep(-0.95, 0.1, wp.y)); ALBEDO = c; NORMAL_MAP = texture(bark_n, UV).rgb; NORMAL_MAP_DEPTH = mix(1.6, 0.70, smooth_); ROUGHNESS = 0.9; SPECULAR = 0.2; AO = COLOR.r; AO_LIGHT_AFFECT = 0.4;
	EMISSION = c * sky_fill(normalize(wn)) * mix(0.42, 1.0, COLOR.r) * mix(0.70, 1.0, smoothstep(0.05, 0.30, l));
}
