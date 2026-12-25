// Where water has got in, and what it leaves. Every leak is a point (the crack in the ceiling, the end of a sill) that marks the ceiling round it, runs down
// the wall nearest to it and falls on the floor below. It has come and gone with the rain for years: each wetting carries dirt and tannin to its own edge and
// dries there, so the stain is a set of brown lines, one inside the other, pale between them. Salts bloom white just past the last line. What stays damp grows mould.
uniform vec4 leak[8];          // where, and how far it has spread (0: none)
uniform vec4 leak_k[8];        // how bad, a number of its own, how far down the wall it ran, 1 if it came in by a sill
uniform int leaks = 0;
float tide(float d, float at, float w) { return smoothstep(at + 0.012, at - 0.004, d) * smoothstep(at - w, at - 0.002, d); }
// x how wet it gets, y the brown lines, z salts, w how far the plaster has let go
vec4 soak(vec3 p, int kind) {      // kind: 0 wall, 1 ceiling, 2 floor
	vec4 o = vec4(0.0);
	for (int i = 0; i < leaks; i++) {
		vec4 L = leak[i]; vec4 K = leak_k[i]; vec2 h = p.xz - L.xz; float dy = L.y - p.y; float d;
		if (kind == 1) { if (abs(dy) > 0.4 || K.w > 0.5) continue; h = mat2(vec2(cos(K.y), sin(K.y)), vec2(-sin(K.y), cos(K.y))) * h * vec2(1.0, 0.72 + 0.4 * fract(K.y * 3.7)); d = length(h) / L.w; if (d > 1.7) continue; vec2 q = p.xz + K.y; d += (textureLod(masks, q * 0.23, 3.0).r - 0.5) * 0.62 + (textureLod(masks, q * 0.71, 2.0).g - 0.5) * 0.17 + (texture(masks, q * 2.3).b - 0.5) * 0.03; }
		else if (kind == 0) {
			float far = length(h) / L.w; if (dy < -0.12 || far > 1.5 || dy > K.z * 1.5) continue; float u = p.x - p.z + K.y; float finger = textureLod(masks, vec2(u * 0.9, 0.3), 1.0).r - 0.5; float fine = texture(masks, vec2(u * 2.7, p.y * 0.05)).g - 0.5;
			float wid = mix(0.95, 0.55, smoothstep(0.0, 1.0, dy / K.z)); d = max(far / wid + finger * 0.55 + fine * 0.30 + (texture(masks, vec2(u, p.y) * 0.5).r - 0.5) * 0.35, dy / K.z + finger * 1.1 + fine * 0.5);
		} else { if (dy < 0.35 || dy > 4.2) continue; float R = L.w * (K.w > 0.5 ? 1.5 : 0.55); d = length(h) / R; if (d > 1.7) continue; vec2 q = p.xz + K.y; d += (textureLod(masks, q * 0.31, 1.0).r - 0.5) * 0.9 + (texture(masks, q * 1.1).g - 0.5) * 0.4; }
		float body = smoothstep(1.02, 0.55, d); float s1 = 0.62 + 0.14 * fract(K.y * 5.1); float s2 = 0.34 + 0.12 * fract(K.y * 8.3);
		float lines = max(max(tide(d, 1.0, 0.10), tide(d, s1, 0.16) * 0.8), max(tide(d, s1 - 0.12, 0.05) * 0.5, tide(d, s2, 0.12) * 0.7));
		o = max(o, vec4(body, lines, smoothstep(0.90, 1.02, d) * smoothstep(1.34, 1.08, d), kind == 2 ? step(0.1, K.w) * step(K.w, 0.5) * smoothstep(0.62, 0.40, d) : smoothstep(0.62, 0.05, d)) * K.x);
	}
	return clamp(o, 0.0, 1.0);
}
// Mould grows in colonies: round, a few millimetres to a coin across, thick in the damp and thinning out from it, grey-green where young and soot-black where old
float spots(vec2 uv, float per_m, float amt, float salt) {
	vec2 q = uv * per_m; vec2 c = floor(q); vec3 r = fract(sin(vec3(dot(c, vec2(127.1, 311.7)), dot(c, vec2(269.5, 183.3)), dot(c, vec2(419.2, 371.9))) + salt) * 43758.5453); float rad = 0.40 * sqrt(max(amt - r.z * 0.92, 0.0)); vec2 o = fract(q) - (0.5 + (r.xy - 0.5) * (1.0 - 2.0 * rad));
	return smoothstep(rad, rad * 0.35, length(o)) * step(0.02, rad);
}
vec2 mildew(vec2 uv, float amt) {      // x how black, y the grey-green bloom round it
	if (amt <= 0.02) return vec2(0.0); vec2 w = uv + (texture(masks, uv * 3.1).rg - 0.5) * 0.030; float clump = smoothstep(0.30, 0.68, texture(masks, uv * 0.9 + 0.17).g * 0.6 + texture(masks, uv * 3.7).r * 0.4); float a = amt * mix(0.25, 1.35, clump);
	float s = max(max(spots(w, 34.0, a * 0.75, 0.0), spots(w + 3.3, 71.0, a, 1.7)), spots(w + 7.7, 160.0, a * 1.15, 4.1) * 0.85); return vec2(clamp(s * (0.45 + 0.75 * a), 0.0, 0.95), smoothstep(0.25, 1.1, a) * 0.55);
}
vec3 water_mark(vec3 c, vec4 k, float salt_noise) {
	c = mix(c, c * vec3(0.80, 0.66, 0.46), k.x * 0.62); c = mix(c, c * vec3(0.34, 0.215, 0.115), k.y * 0.86); return mix(c, max(c, vec3(0.50, 0.49, 0.45)), k.z * smoothstep(0.52, 0.72, salt_noise) * 0.65);
}
vec3 mouldy(vec3 c, vec2 m) { c = mix(c, vec3(0.095, 0.105, 0.080), m.y * 0.6); return mix(c, vec3(0.018, 0.020, 0.016), m.x); }
