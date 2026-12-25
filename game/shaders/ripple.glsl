#[compute]
#version 450
// Height-field water. r height (m), g speed (m/s), b film of dust and scum lying on it (0..1), a bubbles and froth beaten into it (0..1).
layout(local_size_x = 8, local_size_y = 8, local_size_z = 1) in;
layout(rgba16f, set = 0, binding = 0) uniform restrict readonly image2D src;
layout(rgba16f, set = 0, binding = 1) uniform restrict writeonly image2D dst;
layout(r8, set = 0, binding = 2) uniform restrict readonly image2D open_;
layout(set = 0, binding = 3, std430) restrict readonly buffer Push { vec4 p[32]; } b;      // pairs: x, y (texels), radius (texels), push (m/s) | drag x, y, 0, 0
layout(push_constant, std430) uniform C { float c2; float damp; float dt; float n; } k;
void main() {
	ivec2 q = ivec2(gl_GlobalInvocationID.xy); ivec2 s = imageSize(src); if (q.x >= s.x || q.y >= s.y) return;
	if (imageLoad(open_, q).r < 0.5) { imageStore(dst, q, vec4(0.0)); return; }
	vec4 c = imageLoad(src, q); float sum = 0.0; float film = 0.0; float fr = 0.0; vec2 g = vec2(0.0); ivec2 o[4] = ivec2[4](ivec2(1, 0), ivec2(-1, 0), ivec2(0, 1), ivec2(0, -1));
	for (int i = 0; i < 4; i++) { ivec2 t = q + o[i]; bool in_ = t.x >= 0 && t.y >= 0 && t.x < s.x && t.y < s.y && imageLoad(open_, t).r > 0.5; vec4 v = in_ ? imageLoad(src, t) : c; sum += v.r; film += v.b; fr += v.a; g += vec2(o[i]) * v.r; }
	float vel = (c.g + (sum - 4.0 * c.r) * k.c2 / k.dt) * k.damp; float f = mix(c.b, film * 0.25, 0.02); vec2 pull = -g * 0.6; float froth = mix(c.a, fr * 0.25, 0.03);
	for (int i = 0; i < int(k.n); i++) {
		vec4 a = b.p[i * 2]; vec4 d = b.p[i * 2 + 1]; vec2 e = vec2(q) - a.xy; float w = exp(-dot(e, e) / (a.z * a.z)); float ring = dot(e, e) / (a.z * a.z);
		float fore = dot(normalize(e + 1e-4), d.xy); vel += (a.w * (1.0 - ring) + fore * 0.85) * w * k.dt * 14.0; froth += w * k.dt * smoothstep(0.45, 1.8, length(d.xy) + max(-a.w, 0.0) * 0.8) * 2.6; f = max(f - w * k.dt * (0.5 + length(d.xy) * 5.0), 0.0); pull += d.xy * w * 1.5;
	}
	float h = clamp(c.r + vel * k.dt, -0.09, 0.09) * 0.9994; froth += k.dt * smoothstep(0.30, 0.9, abs(vel)) * 1.2; froth = clamp(froth - k.dt * (0.16 + froth * 0.55), 0.0, 1.0); f = clamp(f - length(pull) * k.dt * 0.02 + k.dt * 0.006, 0.0, 1.0);
	imageStore(dst, q, vec4(h, clamp(vel, -1.6, 1.6), f, froth));
}
