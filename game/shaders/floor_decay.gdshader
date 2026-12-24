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
uniform float rot = 0.0;
uniform float dust : hint_range(0.0, 1.0) = 0.5;
uniform float rubble : hint_range(0.0, 1.0) = 0.4;
uniform float wet : hint_range(0.0, 1.0) = 0.0;
uniform vec2 seed = vec2(0.0);
void fragment() {
	vec2 uv = UV; vec2 bu = (rot > 0.5 ? uv.yx : uv) * base_scale;
	vec4 a = texture(masks, uv * 0.11 + seed); vec4 b = texture(masks, uv * 0.43 + seed.yx); vec4 c = texture(masks, uv * 1.7);
	vec3 base = texture(base_d, bu).rgb * tint; vec3 bn = texture(base_n, bu).rgb; vec3 arm = texture(base_r, bu).rgb;
	vec3 rd = texture(rub_d, uv * 0.62).rgb; float lum = dot(rd, vec3(0.33)); rd = mix(vec3(lum), rd, 0.45) * vec3(1.05, 1.0, 0.92);
	float r = a.r * 0.5 + b.g * 0.35 + COLOR.r * 0.38 + (lum - 0.35) * 0.3;
	float rm = smoothstep(0.0, 0.10, r - mix(1.15, 0.42, rubble));
	float d = clamp(dust * (0.35 + 0.8 * b.r + 0.5 * COLOR.r) * (0.70 + 0.45 * c.r), 0.0, 0.93);
	vec3 col = mix(base * mix(0.62, 1.0, a.g), vec3(0.235, 0.215, 0.185) * (0.75 + 0.4 * c.r), d * 0.62);
	col = mix(col, rd * 0.9, rm);
	float w = smoothstep(0.0, 0.05, wet * 1.25 - (1.0 - a.r) - rm * 0.25) * step(0.001, wet); float dampm = smoothstep(0.35, 0.0, (1.0 - a.r) - wet * 1.25) * step(0.001, wet);
	col *= mix(1.0, 0.45, max(w, dampm * 0.8)); ALBEDO = col;
	vec3 nm = mix(mix(bn, vec3(0.5, 0.5, 1.0), d * 0.45), texture(rub_n, uv * 0.62).rgb, rm);
	NORMAL_MAP = mix(nm, vec3(0.5, 0.5, 1.0), w); ROUGHNESS = mix(mix(arm.g, 0.96, max(d, rm)), 0.04, w); SPECULAR = mix(0.4, 0.5, w);
	AO = mix(arm.r, 1.0, 0.3); 
}
