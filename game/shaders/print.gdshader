shader_type spatial;
render_mode cull_disabled;
// Loose sheets: a printed or typed page, foxed and dusty. UV.x/y whole part picks the page, fraction is the position on it. COLOR = paper stock.
uniform sampler2D masks : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
float h1(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
void fragment() {
	vec2 pg = floor(UV + 0.0001); vec2 u = fract(UV + 0.0001); float kind = h1(pg + 3.7);
	vec4 a = texture(masks, UV * 0.31 + pg * 0.17); vec4 b = texture(masks, UV * 1.3);
	float cols = kind < 0.45 ? 1.0 : (kind < 0.75 ? 3.0 : 2.0); float rows = kind < 0.45 ? 34.0 : 64.0;
	vec2 m = (u - 0.08) / 0.84; float inside = step(0.0, m.x) * step(m.x, 1.0) * step(0.0, m.y) * step(m.y, 1.0);
	float c = floor(m.x * cols); float x = fract(m.x * cols); float r = floor(m.y * rows); float y = fract(m.y * rows);
	float word = step(0.24, h1(vec2(floor(x * (22.0 + 6.0 * h1(vec2(r, c))) / (cols > 1.0 ? 1.6 : 1.0)), r + c * 91.0) + pg));
	float end = step(x, 0.55 + 0.45 * step(0.16, h1(vec2(r * 3.1, c) + pg))) * step(0.04, x) * step(x, 0.95); float blank = step(0.07, h1(vec2(r, c + 7.0) + pg));
	float ink = word * end * blank * smoothstep(0.25, 0.32, y) * smoothstep(0.80, 0.72, y) * inside;
	float pic = step(0.6, h1(pg + 9.1)) * step(0.52, m.y) * step(m.y, 0.86) * step(0.06, m.x) * step(m.x, cols > 1.0 ? 0.62 : 0.94); float ph = texture(masks, u * 0.5 + pg * 0.37).r * 0.7 + texture(masks, u * 2.1).g * 0.3;
	float fade = fwidth(m.y * rows); ink = mix(ink, 0.30 * inside, smoothstep(0.25, 0.9, fade));
	vec3 col = COLOR.rgb * mix(0.72, 1.06, a.g); col = mix(col, COLOR.rgb * vec3(0.62, 0.42, 0.24), smoothstep(0.55, 0.85, a.r) * 0.7);
	col = mix(col, vec3(0.05, 0.045, 0.04), ink * 0.72 * (1.0 - pic)); col = mix(col, mix(vec3(0.05), COLOR.rgb * 0.8, smoothstep(0.3, 0.7, ph)), pic * inside * 0.9);
	float edge = smoothstep(0.05, 0.0, min(min(u.x, 1.0 - u.x), min(u.y, 1.0 - u.y))); col *= 1.0 - edge * 0.28 * b.r;
	ALBEDO = mix(col, vec3(0.24, 0.22, 0.19), b.g * 0.22); ROUGHNESS = 0.96; SPECULAR = 0.2; BACKLIGHT = COLOR.rgb * 0.25;
}
