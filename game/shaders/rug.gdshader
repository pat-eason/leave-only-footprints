shader_type spatial;
render_mode cull_disabled;
// Persian-style carpet drawn from the mesh's own footprint (2 x 3 m), then worn, faded and dusted.
uniform sampler2D weave : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D weave_n : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D masks : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
varying vec3 lp; varying vec3 wp;
void vertex() { lp = VERTEX; wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; }
float dia(vec2 p, float s) { vec2 q = abs(fract(p / s) - 0.5); return q.x + q.y; }
void fragment() {
	vec2 p = lp.xz; vec2 e = vec2(1.0, 1.5) - abs(p); float d = min(e.x, e.y); vec3 red = vec3(0.23, 0.045, 0.035); vec3 navy = vec3(0.035, 0.045, 0.085); vec3 cream = vec3(0.42, 0.36, 0.25); vec3 gold = vec3(0.33, 0.21, 0.08);
	vec3 c = red; float f = dia(p, 0.17); c = mix(c, navy, smoothstep(0.24, 0.22, f)); c = mix(c, gold, smoothstep(0.10, 0.09, f)); c = mix(c, cream, smoothstep(0.03, 0.015, abs(f - 0.36)) * 0.6);
	vec2 m = p * vec2(1.0, 0.66); float r = length(m) * (1.0 + 0.07 * cos(atan(m.y, m.x) * 16.0)); float o = max(abs(m.x) * 1.15 + abs(m.y) * 0.8, r);
	c = mix(c, navy, smoothstep(0.50, 0.49, o)); c = mix(c, cream, smoothstep(0.018, 0.008, abs(o - 0.47))); c = mix(c, red, smoothstep(0.36, 0.35, o)); c = mix(c, gold, smoothstep(0.014, 0.006, abs(o - 0.33))); float g = dia(p + 0.04, 0.09); c = mix(c, cream, smoothstep(0.30, 0.0, o) * smoothstep(0.20, 0.17, g));
	if (d < 0.27) { float t = e.x < e.y ? p.y : p.x; vec2 q = vec2(t, d - 0.15); c = navy; float h = dia(q, 0.13); c = mix(c, red, smoothstep(0.34, 0.32, h)); c = mix(c, cream, smoothstep(0.15, 0.13, h)); }
	c = mix(c, cream, smoothstep(0.012, 0.006, abs(d - 0.27)) + smoothstep(0.012, 0.006, abs(d - 0.045))); c = mix(c, gold, smoothstep(0.008, 0.003, abs(d - 0.235))); if (d < 0.03) { c = red * 0.6; }
	vec4 a = texture(masks, wp.xz * 0.21); vec4 b = texture(masks, wp.xz * 1.3); float lum = dot(c, vec3(0.33)); c = mix(c, vec3(lum) * vec3(1.15, 1.0, 0.85), 0.25 + 0.35 * a.r); float wear = smoothstep(0.62, 0.86, a.g * 0.6 + b.r * 0.45); c = mix(c, vec3(0.20, 0.17, 0.13), wear * 0.75); float du = 0.25 + 0.45 * b.g * a.r;
	float w = texture(weave, lp.xz * 1.8).g; ALBEDO = mix(c * (0.55 + 3.2 * w), vec3(0.24, 0.22, 0.19), du * 0.5); NORMAL_MAP = texture(weave_n, lp.xz * 1.8).rgb; ROUGHNESS = 1.0; SPECULAR = 0.1;
}
