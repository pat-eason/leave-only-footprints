shader_type spatial;
// Finish floor + dust, plaster rubble drifts near walls (COLOR.r = wall proximity) and standing water.
uniform sampler2D base_d : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D base_n : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D base_r : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D rub_d : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D rub_n : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D masks : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec3 tint : source_color = vec3(1.0);
uniform float base_scale = 0.5;
uniform float base_gain = 1.0;
uniform float base_sat = 1.0;
uniform float rot = 0.0;
uniform float dust : hint_range(0.0, 1.0) = 0.5;
uniform float rubble : hint_range(0.0, 1.0) = 0.4;
uniform float wet : hint_range(0.0, 1.0) = 0.0;
uniform vec2 seed = vec2(0.0);
uniform sampler2D base_h : hint_default_white, filter_linear_mipmap, repeat_enable;
uniform vec2 lohi = vec2(0.0, 1.0);
uniform float deep = 0.0;      // metres from the top of a board to the bottom of a gap
#include "res://shaders/relief.gdshaderinc"
#include "res://shaders/leak.gdshaderinc"
global uniform float water_y;
global uniform float flood_top;
global uniform vec4 ring_0; global uniform vec4 ring_1; global uniform vec4 ring_2; global uniform vec4 ring_3; global uniform vec4 ring_4; global uniform vec4 ring_5;
// a drop or a foot in a puddle: a packet of short waves running outwards, dying within a second or two
vec2 rings(vec2 p) {
	vec4 q[6] = { ring_0, ring_1, ring_2, ring_3, ring_4, ring_5 }; vec2 g = vec2(0.0);
	for (int i = 0; i < 6; i++) { vec2 h = p - q[i].xy; float d = length(h); float a = q[i].z; if (a > 1.8 || d > 0.7) continue; float s = d - a * 0.30; float wd = 0.022 + 0.030 * a; g += h / max(d, 0.004) * sin(s * 230.0 / (1.0 + a)) * exp(-s * s / (wd * wd)) * exp(-a * 2.3) * q[i].w; }
	return g;
}
varying vec3 wp;
void vertex() { wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; }
void fragment() {
	vec2 uv = UV; float low = 0.0; float near = relief_fade(length(VERTEX)); if (deep > 0.0 && relief_steps > 0 && near > 0.0) uv += dig(base_h, uv, base_scale, rot > 0.5, lohi, deep * near, sight(VIEW, TANGENT, BINORMAL, NORMAL), low);
	else if (deep > 0.0) low = 1.0 - clamp((texture(base_h, (rot > 0.5 ? uv.yx : uv) * base_scale).r - lohi.x) / (lohi.y - lohi.x), 0.0, 1.0);
	vec2 bu = (rot > 0.5 ? uv.yx : uv) * base_scale;
	vec4 a = texture(masks, uv * 0.11 + seed); vec4 b = texture(masks, uv * 0.43 + seed.yx); vec4 c = texture(masks, uv * 1.7);
	vec3 base = texture(base_d, bu).rgb * tint; base = mix(vec3(dot(base, vec3(0.2126, 0.7152, 0.0722))), base, base_sat) * base_gain; vec3 bn = texture(base_n, bu).rgb; vec3 arm = texture(base_r, bu).rgb;
	vec3 rd = texture(rub_d, uv * 0.62).rgb; float lum = dot(rd, vec3(0.33)); rd = mix(vec3(lum), rd, 0.45) * vec3(1.05, 1.0, 0.92);
	float r = a.r * 0.5 + b.g * 0.35 + COLOR.r * 0.38 + (lum - 0.35) * 0.3;
	float rm = smoothstep(0.0, 0.10, r - mix(1.15, 0.42, rubble));
	// dust: a film everywhere, drifts along the skirting and in the joints, thin where people have walked since (COLOR.b)
	float fine = texture(masks, uv * 6.7 + seed).g; float grit = texture(masks, uv * 27.0).r; float way = COLOR.b * smoothstep(0.25, 0.60, a.b * 0.5 + b.g * 0.6);
	float d = dust * (0.42 + 0.62 * smoothstep(0.30, 0.70, b.r) + 0.22 * COLOR.r + 0.55 * smoothstep(0.84, 1.0, COLOR.r + (c.r - 0.5) * 0.12)) * (0.66 + 0.68 * fine) * mix(0.86, 1.40, smoothstep(0.25, 0.85, low)) * (1.0 - 0.55 * way); d = clamp(d * 1.25, 0.0, 0.92);
	vec3 col = mix(base * mix(0.74, 1.04, a.g), vec3(0.262, 0.244, 0.212) * (0.72 + 0.34 * grit + 0.20 * fine), d * 0.90);
	col *= 1.0 - 0.55 * smoothstep(0.45, 1.0, low) * step(0.0001, deep); col = mix(col, rd * 0.9, rm);
	float join = smoothstep(0.80, 1.0, COLOR.r + (c.g - 0.5) * 0.16); col = mix(col, vec3(0.055, 0.045, 0.034), join * 0.62 * (1.0 - rm * 0.6));      // the line of dirt no broom reaches
	float w = smoothstep(0.0, 0.05, wet * 1.25 - (1.0 - a.r) - rm * 0.25) * step(0.001, wet); float dampm = smoothstep(0.35, 0.0, (1.0 - a.r) - wet * 1.25) * step(0.001, wet);
	vec4 sk = leaks > 0 ? soak(wp, 2) : vec4(0.0); if (sk.x > 0.0 || sk.y > 0.0) {      // boards under a leak go black with tannin and iron, and what falls on them washes the dust into rings
		col = mix(col, base * vec3(0.17, 0.145, 0.12) + vec3(0.004), sk.x * 0.80 * (1.0 - rm)); col = mix(col, vec3(0.20, 0.18, 0.15), sk.y * 0.55 * (1.0 - rm)); col = mouldy(col, mildew(uv, sk.x * 0.55) * (1.0 - rm)); w = max(w, smoothstep(0.42, 0.58, sk.w + (c.g - 0.5) * 0.35)); d *= 1.0 - 0.75 * sk.x;
	}
	col *= mix(1.0, 0.45, max(w, dampm * 0.8)); ALBEDO = col;
	vec3 nm = mix(mix(bn, vec3(0.5, 0.5, 1.0), d * 0.45), texture(rub_n, uv * 0.62).rgb, rm);
	NORMAL_MAP = mix(nm, vec3(0.5 + (w > 0.05 ? rings(wp.xz) : vec2(0.0)) * vec2(0.75, -0.75), 1.0), w); ROUGHNESS = mix(mix(arm.g, 0.96, max(d, rm)), 0.04, w); SPECULAR = mix(0.4, 0.5, w);
	AO = mix(arm.r, 1.0, 0.3) * (1.0 - 0.5 * smoothstep(0.5, 1.0, low) * (1.0 - rm));
	#include "res://shaders/wet.gdshaderinc"
}
