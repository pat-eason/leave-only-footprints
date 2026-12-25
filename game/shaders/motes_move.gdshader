shader_type particles;
// Dust in the air. The motes never respawn: they fill a box round the viewer and wrap at its edges, so a disturbed patch stays disturbed.
// VELOCITY is what people have done to the air; the slow drift is added on top. CUSTOM: x phase, y how thick (0 only the odd mote shows .. 1 kicked up), z size, w pick
uniform vec3 eye;
uniform vec3 half_box = vec3(3.2, 1.7, 3.2);
uniform vec4 stir_at[16];        // xyz, radius
uniform vec4 stir_by[16];        // velocity, how much dust it raises
uniform int stirs = 0;
uniform float calm = 0.42;       // share of the motes that show in still air
float h1(uint n) { n = (n << 13U) ^ n; n = n * (n * n * 15731U + 789221U) + 1376312589U; return float(n & 0x7fffffffU) / float(0x7fffffff); }
vec3 drift(vec3 p, float t) { return vec3(sin(p.y * 1.7 + t * 0.21) + sin(p.z * 2.9 - t * 0.13), 0.55 * sin(p.x * 1.9 + t * 0.17) + 0.4 * sin(p.z * 2.3 + t * 0.11), sin(p.x * 2.3 - t * 0.19) + sin(p.y * 3.1 + t * 0.15)) * 0.011 - vec3(0.0, 0.004, 0.0); }
void start() {
	uint n = INDEX * 7919U + 17U; vec3 r = vec3(h1(n), h1(n + 1U), h1(n + 2U)); TRANSFORM = mat4(1.0); TRANSFORM[3].xyz = eye + (r * 2.0 - 1.0) * half_box; VELOCITY = vec3(0.0); CUSTOM = vec4(h1(n + 3U) * 6.283, 0.0, mix(0.55, 1.5, pow(h1(n + 4U), 3.0)), h1(n + 5U));
}
void process() {
	vec3 p = TRANSFORM[3].xyz; vec3 v = VELOCITY; float up = CUSTOM.y;
	for (int i = 0; i < stirs; i++) {
		vec3 d = p - stir_at[i].xyz; float k = 1.0 - smoothstep(0.0, stir_at[i].w, length(d)); if (k <= 0.0) continue;
		vec3 s = stir_by[i].xyz; float sp = length(s); vec3 out_ = d / max(length(d), 0.05);
		v += ((s - v) * 3.2 + (out_ * 0.7 + cross(out_, vec3(0.0, 1.0, 0.0)) * 0.9 * sign(sin(CUSTOM.x))) * sp * 1.4) * k * DELTA; up += k * stir_by[i].w * DELTA * 2.2;
	}
	v *= exp(-1.1 * DELTA); v += vec3(sin(p.z * 5.0 + TIME + CUSTOM.x), sin(p.x * 4.0 - TIME * 0.8 + CUSTOM.x), cos(p.x * 5.0 + TIME * 0.9)) * length(v) * 0.9 * DELTA;
	up = clamp(up - DELTA * 0.09, 0.0, 1.0); p += (v + drift(p, TIME)) * DELTA;
	vec3 q = p - eye; vec3 w = mod(q + half_box, half_box * 2.0) - half_box; if (distance(q, w) > 0.01) { v = vec3(0.0); up = 0.0; }
	VELOCITY = v; TRANSFORM[3].xyz = eye + w - VELOCITY * 0.0; CUSTOM.y = up;
	float show = smoothstep(CUSTOM.w - 0.05, CUSTOM.w + 0.05, calm + up * 0.75); vec3 e = abs(w) / half_box; COLOR = vec4(CUSTOM.x, CUSTOM.z, up, show * (1.0 - smoothstep(0.78, 1.0, max(e.x, max(e.y, e.z)))));
}
