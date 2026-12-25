shader_type spatial;
// The yard: dead grass over soil, leaf litter toward the trees, a drive and a footpath worn through it. UV = world metres.
uniform sampler2D grass_d : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D grass_n : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D litter_d : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D litter_n : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D path_d : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D path_n : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D mud_d : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D mud_n : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D masks : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec4 segs[16];
uniform float widths[16];
uniform int count = 0;
uniform vec4 house = vec4(0.0, -5.0, 16.0, 13.0);
uniform vec2 centre = vec2(7.0);
uniform vec4 porch_a = vec4(0.0);      // no sky reaches the ground beneath these
uniform vec4 porch_b = vec4(0.0);
float under(vec2 p, vec4 r) { vec2 q = min(p - r.xy, r.zw - p); return smoothstep(-0.10, 0.45, min(q.x, q.y)); }
varying float wy;
void vertex() { wy = (MODEL_MATRIX * vec4(VERTEX, 1.0)).y; }
float sd(vec2 p, vec2 a, vec2 b) { vec2 q = p - a; vec2 d = b - a; return length(q - d * clamp(dot(q, d) / dot(d, d), 0.0, 1.0)); }
void fragment() {
	vec2 p = UV; vec4 a = texture(masks, p * 0.045); vec4 b = texture(masks, p * 0.21); vec4 c = texture(masks, p * 0.9); float n = (a.r - 0.5) * 0.9 + (b.g - 0.5) * 0.8 + (c.r - 0.5) * 0.35;
	float road = 1e3; float wide = 0.0;
	for (int i = 0; i < count; i++) { float d = sd(p, segs[i].xy, segs[i].zw) - widths[i] * 0.5; if (d < road) { road = d; wide = widths[i]; } }
	float path = smoothstep(0.42, -0.25, road + n * 0.55); float rut = wide > 2.0 ? smoothstep(0.55, 0.15, abs(abs(road + 1.3) - 0.72)) : 0.0;
	vec2 hc = max(max(house.xy - p, p - house.zw), vec2(0.0)); float hd = length(hc); float far = smoothstep(13.0, 24.0, length(p - centre) + n * 7.0);
	float lit = clamp(max(far, smoothstep(0.62, 0.88, a.g + b.r * 0.25)) , 0.0, 1.0); float bare = smoothstep(1.1, 0.2, hd + n * 1.2) * 0.8;
	// worn stuff: a drive is gravel pressed into earth, bare in the ruts and grown over between them; a footpath is mostly earth
	vec3 g = texture(grass_d, p / 2.3).rgb; vec3 l = texture(litter_d, p / 2.6).rgb; vec4 e = texture(masks, p * 2.7); vec3 r = texture(path_d, mat2(vec2(0.8, 0.6), vec2(-0.6, 0.8)) * p / 1.1 + b.xy * 0.02).rgb; vec3 m = texture(mud_d, p / 2.4).rgb; vec3 lu = vec3(0.33);
	g = mix(vec3(dot(g, lu)), g, 0.75) * vec3(0.34, 0.325, 0.22); l = mix(vec3(dot(l, lu)), l, 0.75) * vec3(0.56, 0.48, 0.41); r = mix(vec3(dot(r, lu)), r, 0.5) * vec3(0.300, 0.228, 0.155) * mix(0.50, 1.35, smoothstep(0.30, 0.70, e.b * 0.6 + e.g * 0.4)); m = mix(vec3(dot(m, lu)), m, 0.7) * vec3(0.33, 0.275, 0.215);
	float drive = step(2.0, wide); float edge = smoothstep(0.45, 0.05, abs(road + 0.10 + n * 0.35)); lit = max(lit, edge * smoothstep(0.30, 0.55, b.r * 0.6 + c.g * 0.4));
	vec3 col = mix(g, l, lit); float earth = max(bare, smoothstep(1.2, -0.1, road + n) * 0.85) * (1.0 - edge * 0.55 * step(0.4, c.g)); col = mix(col, m, earth);
	float stones = path * smoothstep(0.42, 0.78, b.g * 0.62 + rut * 0.12 + c.b * 0.34 + drive * 0.06) * 0.85; col = mix(col, r, stones);
	float crown = path * drive * (1.0 - rut) * smoothstep(0.50, 0.70, a.g * 0.5 + b.b * 0.5); float mossy = max(crown, path * smoothstep(0.56, 0.70, b.b * 0.65 + c.r * 0.35) * smoothstep(-0.55, -0.05, road)); col = mix(col, vec3(0.052, 0.062, 0.022) * (0.6 + 0.9 * e.g), mossy * 0.80);
	float hollow = a.g * 0.42 + b.r * 0.40 + rut * 0.17 + c.g * 0.08; float wetp = path * smoothstep(0.46, 0.70, hollow); float pool = smoothstep(0.5, 0.8, path) * smoothstep(0.715, 0.735, hollow + (e.r - 0.5) * 0.03) * (1.0 - mossy * 0.6);      // rain stands in the ruts
	col *= mix(1.0, 0.52, wetp) * mix(0.72, 1.08, a.b); col = mix(col, m * vec3(0.30, 0.27, 0.20) * (0.55 + 0.6 * c.g), pool * 0.92); ALBEDO = col * (1.0 - 0.93 * max(under(p, porch_a), under(p, porch_b)));
	vec3 nm = mix(mix(texture(grass_n, p / 2.3).rgb, texture(litter_n, p / 2.6).rgb, lit), texture(mud_n, p / 2.4).rgb, earth); nm = mix(nm, texture(path_n, mat2(vec2(0.8, 0.6), vec2(-0.6, 0.8)) * p / 1.1 + b.xy * 0.02).rgb, stones); NORMAL_MAP = mix(nm, vec3(0.5, 0.5, 1.0), pool); NORMAL_MAP_DEPTH = 1.5; ROUGHNESS = mix(mix(0.96, 0.58, max(wetp, bare * 0.3)), 0.05, pool); SPECULAR = mix(0.25, 0.0, pool);
	if (pool > 0.01) {      // standing water shows what is over it: the house, the line of the woods, then sky
		vec3 V = -normalize((INV_VIEW_MATRIX * vec4(VIEW, 0.0)).xyz); vec3 at = vec3(p.x, wy, p.y); vec3 R = reflect(V, normalize(vec3((c.r - 0.5) * 0.020, 1.0, (e.g - 0.5) * 0.020))); vec3 iv = 1.0 / (R + vec3(1e-5)); vec3 t0 = (vec3(house.x, -1.0, house.y) - at) * iv; vec3 t1 = (vec3(house.z, 9.4, house.w) - at) * iv; vec3 lo = min(t0, t1); vec3 hi = max(t0, t1); float en = max(max(lo.x, lo.y), lo.z); float ex = min(min(hi.x, hi.y), hi.z);
		vec3 sky = mix(vec3(0.62, 0.64, 0.68), vec3(0.80, 0.84, 0.92), R.y) * mix(0.8, 1.1, a.b); float trees = smoothstep(0.40, 0.26, R.y + (texture(masks, vec2(atan(R.x, R.z) * 1.3, 0.37)).g - 0.5) * 0.30); sky = mix(sky, vec3(0.085, 0.060, 0.038), trees * 0.88);
		if (en < ex && ex > 0.0) { float y = at.y + R.y * max(en, 0.0); sky = y > 6.9 ? vec3(0.090, 0.092, 0.092) : y > 2.4 && y < 3.4 ? vec3(0.07, 0.085, 0.07) : vec3(0.215, 0.225, 0.190) * (0.8 + 0.3 * step(0.5, fract(y * 4.0))); }
		EMISSION = sky * (0.025 + 0.975 * pow(1.0 - clamp(-V.y, 0.0, 1.0), 4.6)) * pool;
	}
}
