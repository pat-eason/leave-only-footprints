shader_type canvas_item;
// Menu surfaces: 0 a loose sheet, 1 an open notebook page, 2 a corkboard in its frame. Everything is drawn in pixels so it never stretches.
uniform int kind = 0;
uniform vec2 px = vec2(560.0, 800.0);
uniform float seed = 0.0;
uniform float lines = 0.0;       // ruled line spacing in pixels, 0 = plain
float h(vec2 p) { return fract(sin(dot(p + seed * 17.0, vec2(127.1, 311.7))) * 43758.5453); }
float n(vec2 p) { vec2 i = floor(p); vec2 f = fract(p); f = f * f * (3.0 - 2.0 * f); return mix(mix(h(i), h(i + vec2(1, 0)), f.x), mix(h(i + vec2(0, 1)), h(i + vec2(1, 1)), f.x), f.y); }
float fb(vec2 p) { float a = 0.0; float w = 0.5; for (int i = 0; i < 5; i++) { a += n(p) * w; p = p * 2.03 + 9.1; w *= 0.5; } return a; }
void fragment() {
	vec2 p = UV * px; vec4 c;
	if (kind == 2) {
		vec2 e2 = min(p, px - p); float fr = 26.0; float e = min(e2.x, e2.y);
		float g = fb(p * 0.10); float s = n(p * 0.55); vec3 ck = mix(vec3(0.44, 0.27, 0.13), vec3(0.70, 0.49, 0.28), smoothstep(0.25, 0.75, g)); ck *= mix(0.72, 1.12, s); ck = mix(ck, vec3(0.20, 0.11, 0.05), smoothstep(0.70, 0.82, n(p * 0.23 + 40.0)) * 0.7);
		bool vert = e2.x < e2.y; vec2 w = vert ? p.yx : p; float gr = fb(vec2(w.x * 0.012, w.y * 0.45)); vec3 wd = mix(vec3(0.16, 0.09, 0.045), vec3(0.34, 0.20, 0.10), gr) * mix(1.25, 0.75, smoothstep(0.0, fr, e));
		float sh = smoothstep(fr + 22.0, fr, e); c = vec4(e < fr ? wd : ck * mix(1.0, 0.45, sh), 1.0); c.rgb *= 0.80;
	} else {
		float rag = (fb(p * 0.035) - 0.5) * 5.0; vec2 e2 = min(p, px - p); float e = min(e2.x, e2.y) + rag * (kind == 0 ? 1.0 : 0.3);
		float f = fb(p * 0.011); float fib = n(vec2(p.x * 0.9, p.y * 0.16)) * 0.5 + n(p * 0.7) * 0.5; vec3 pc = mix(vec3(0.86, 0.80, 0.67), vec3(0.78, 0.70, 0.55), smoothstep(0.35, 0.72, f)); pc *= 0.95 + 0.07 * fib;
		pc = mix(pc, vec3(0.52, 0.38, 0.22), smoothstep(46.0, 0.0, e + fb(p * 0.02) * 30.0) * 0.42);
		vec2 q = p - px * vec2(0.80, 0.86); float r = length(q * vec2(1.0, 1.05)) + (fb(p * 0.03) - 0.5) * 7.0; pc = mix(pc, vec3(0.42, 0.27, 0.13), (smoothstep(5.0, 0.0, abs(r - 58.0)) * 0.35 + smoothstep(58.0, 40.0, r) * 0.05) * step(0.5, h(vec2(3.0, 1.0)) + float(kind)));
		if (kind == 0) { float fy = abs(p.y - px.y * 0.5); pc *= 1.0 - 0.10 * smoothstep(3.0, 0.0, fy); pc *= 1.0 + 0.05 * smoothstep(14.0, 2.0, fy) * sign(p.y - px.y * 0.5); }
		if (lines > 0.0 && p.y > 110.0 && p.y < px.y - 30.0) pc = mix(pc, vec3(0.38, 0.48, 0.62), smoothstep(1.1, 0.3, abs(mod(p.y - 110.0, lines) - lines * 0.5)) * 0.35);
		float a = smoothstep(0.0, 1.6, e - 2.0);
		if (kind == 1) { pc = mix(pc, vec3(0.70, 0.22, 0.18), smoothstep(1.2, 0.4, abs(p.x - 62.0)) * 0.55); vec2 s = vec2(p.x - 22.0, mod(p.y, 42.0) - 21.0); float hole = length(s); a *= smoothstep(6.0, 7.2, hole); pc *= mix(0.55, 1.0, smoothstep(6.0, 13.0, hole)); pc *= mix(0.62, 1.0, smoothstep(0.0, 70.0, p.x)); }
		c = vec4(pc * 0.90, a);
	}
	COLOR = c * vec4(vec3(1.0), COLOR.a);
}
