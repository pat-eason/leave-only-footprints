shader_type spatial;
// Lapped weatherboards drawn from world height: each course leans out, throws a thin shadow, and sheds paint on its own schedule.
uniform sampler2D wood_d : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D wood_n : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D masks : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec3 paint : source_color = vec3(0.37, 0.315, 0.225);
uniform float chip : hint_range(0.0, 1.0) = 0.66;
uniform float course = 0.115;
uniform vec3 scales = vec3(7.05, 6.62, 7.62);      // round-tailed shingles: in the gables above x, and in a band round the tower from y to z
uniform vec3 scale_paint : source_color = vec3(0.300, 0.262, 0.178);
uniform float tower_z = 8.2;      // the tower stands against the west wall, south of this
varying vec3 wp; varying vec3 wn;
void vertex() { wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; wn = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz); }
float h1(float n) { return fract(sin(n * 91.7) * 43758.5); }
void fragment() {
	vec3 n = normalize(wn); vec3 side = normalize(cross(vec3(0.0, 1.0, 0.0), n) + vec3(1e-5)); float u = dot(wp, side); float row = floor(wp.y / course); float f = fract(wp.y / course);
	float bl = 3.2 + h1(row) * 1.6; float bu = u + h1(row + 7.0) * 4.0; float butt = abs(fract(bu / bl) - 0.5); float id = row * 13.0 + floor(bu / bl);
	vec2 uv = vec2(u * 0.45 + h1(id) * 5.0, wp.y * 0.45 + h1(id + 3.0)); vec4 a = texture(masks, vec2(u, wp.y) * 0.11); vec4 b = texture(masks, vec2(u * 0.5, wp.y * 1.5) + h1(id)); vec4 c = texture(masks, vec2(u * 1.6, wp.y * 4.5));
	float low = smoothstep(1.4, -0.9, wp.y) * 0.16; float k = a.r * 0.42 + b.g * 0.36 + c.g * 0.18 + low + (h1(id + 9.0) - 0.5) * 0.16 + smoothstep(0.35, 0.0, f) * 0.05; float bare = smoothstep(0.0, 0.03, k - mix(0.98, 0.50, chip));
	vec3 wd = texture(wood_d, uv).rgb; wd = mix(vec3(dot(wd, vec3(0.33))), wd, 0.35) * vec3(0.62, 0.59, 0.55); vec3 pt = paint * (0.82 + 0.26 * h1(id + 5.0)) * (0.78 + 0.32 * b.r); pt = mix(pt, vec3(0.13, 0.15, 0.09), smoothstep(0.55, 0.95, a.g + low * 1.8) * 0.45);
	float lap = smoothstep(0.0, 0.07, f) * (1.0 - 0.45 * smoothstep(0.90, 1.0, f)); float seam = smoothstep(0.4990, 0.4965, butt);
	bool fish = wp.x < 0.3 && wp.z > tower_z ? (wp.y > scales.y && wp.y < scales.z) : wp.y > scales.x;
	if (fish) {      // each course hangs over the one below, every tail a half round with a shadow under it
		vec2 q = vec2(u / 0.150, wp.y / 0.125); float r = floor(q.y); float cx = fract(q.x + mod(r, 2.0) * 0.5) - 0.5; float t = 0.42 - 0.84 * sqrt(max(0.25 - cx * cx, 0.0)); float in_ = q.y - r - t; float shade = 1.0; if (in_ < 0.0) { r -= 1.0; shade = mix(0.22, 1.0, smoothstep(0.0, 0.17, -in_)); } else { shade = 1.0 + 0.22 * smoothstep(0.10, 0.02, in_); }
		float sid = r * 17.0 + floor(q.x + mod(r, 2.0) * 0.5); lap = shade; seam = 1.0; pt = scale_paint * (0.70 + 0.55 * h1(sid)) * (0.78 + 0.32 * b.r); bare = smoothstep(0.0, 0.03, a.r * 0.40 + c.g * 0.22 + h1(sid + 2.0) * 0.30 - 0.64);
	}
	float studs = abs(fract(u / 0.406 + 0.5) - 0.5) * 0.406; float nid = h1(row * 3.0 + floor(u / 0.406 + 0.5) * 17.0); float iron = fish ? 0.0 : step(0.52, nid) * smoothstep(0.006 + 0.006 * nid, 0.0, studs + (c.r - 0.5) * 0.004) * smoothstep(0.32, 0.28, f + 0.0) + step(0.80, nid) * smoothstep(0.012, 0.0, studs + (c.r - 0.5) * 0.010) * 0.6;      // nail heads weep rust down the board
	float splash = smoothstep(0.42, -0.22, wp.y + (b.r - 0.5) * 0.34 + (c.g - 0.5) * 0.10); pt = mix(pt, vec3(0.105, 0.080, 0.052), splash * 0.72); wd = mix(wd, vec3(0.080, 0.062, 0.042), splash * 0.6);
	pt = mix(pt, vec3(0.150, 0.066, 0.030), clamp(iron, 0.0, 1.0) * 0.62);
	ALBEDO = mix(pt, wd, bare) * mix(0.22, 1.0, lap) * mix(0.35, 1.0, seam); vec3 nt = texture(wood_n, uv).rgb * 2.0 - 1.0; vec3 g = normalize(n + side * nt.x * (0.10 + 0.35 * bare) + vec3(0.0, 1.0, 0.0) * (nt.y * (0.08 + 0.35 * bare) + 0.16 - 0.9 * (1.0 - smoothstep(0.0, 0.06, f))));
	NORMAL = normalize((VIEW_MATRIX * vec4(g, 0.0)).xyz); ROUGHNESS = mix(0.72, 0.95, bare); SPECULAR = 0.3; AO = lap; AO_LIGHT_AFFECT = 0.6;
}
