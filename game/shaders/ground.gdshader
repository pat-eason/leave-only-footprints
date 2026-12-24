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
float sd(vec2 p, vec2 a, vec2 b) { vec2 q = p - a; vec2 d = b - a; return length(q - d * clamp(dot(q, d) / dot(d, d), 0.0, 1.0)); }
void fragment() {
	vec2 p = UV; vec4 a = texture(masks, p * 0.045); vec4 b = texture(masks, p * 0.21); vec4 c = texture(masks, p * 0.9); float n = (a.r - 0.5) * 0.9 + (b.g - 0.5) * 0.8 + (c.r - 0.5) * 0.35;
	float road = 1e3; float wide = 0.0;
	for (int i = 0; i < count; i++) { float d = sd(p, segs[i].xy, segs[i].zw) - widths[i] * 0.5; if (d < road) { road = d; wide = widths[i]; } }
	float path = smoothstep(0.42, -0.25, road + n * 0.55); float rut = wide > 2.0 ? smoothstep(0.55, 0.15, abs(abs(road + 1.3) - 0.72)) : 0.0;
	vec2 hc = max(max(house.xy - p, p - house.zw), vec2(0.0)); float hd = length(hc); float far = smoothstep(13.0, 24.0, length(p - centre) + n * 7.0);
	float lit = clamp(max(far, smoothstep(0.62, 0.88, a.g + b.r * 0.25)) , 0.0, 1.0); float bare = smoothstep(1.1, 0.2, hd + n * 1.2) * 0.8;
	vec3 g = texture(grass_d, p / 2.3).rgb; vec3 l = texture(litter_d, p / 2.6).rgb; vec3 r = texture(path_d, p / 2.0).rgb; vec3 m = texture(mud_d, p / 2.4).rgb;
	g = mix(vec3(dot(g, vec3(0.33))), g, 0.75) * vec3(0.62, 0.66, 0.50); l = mix(vec3(dot(l, vec3(0.33))), l, 0.7) * vec3(0.72, 0.66, 0.60); r = mix(vec3(dot(r, vec3(0.33))), r, 0.6) * vec3(0.62, 0.60, 0.56); m = mix(vec3(dot(m, vec3(0.33))), m, 0.7) * vec3(0.62, 0.58, 0.52);
	vec3 col = mix(g, l, lit); col = mix(col, m, max(bare, smoothstep(1.4, 0.0, road + n) * 0.6)); float pm = path * mix(0.65, 1.0, max(rut, step(wide, 2.0))); pm *= smoothstep(0.1, 0.45, b.g + rut * 0.5 + 0.12); col = mix(col, r, pm);
	ALBEDO = col * mix(0.72, 1.08, a.b); vec3 nm = mix(mix(texture(grass_n, p / 2.3).rgb, texture(litter_n, p / 2.6).rgb, lit), texture(mud_n, p / 2.4).rgb, bare); NORMAL_MAP = mix(nm, texture(path_n, p / 2.0).rgb, pm); NORMAL_MAP_DEPTH = 1.2; ROUGHNESS = mix(0.96, 0.62, max(bare, path) * smoothstep(0.5, 0.8, b.b) * 0.6); SPECULAR = 0.3;
}
