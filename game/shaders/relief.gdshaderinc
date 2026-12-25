// Real depth from the scans' height maps: the surface is marched through until the line of sight meets it.
// Lengths in metres. Steps come from the quality tier (project.godot [shader_globals] relief_steps, set by Settings).
global uniform int relief_steps;
/// sight line in surface space, z out of the surface, held off the grazing angles where marching falls apart
vec3 sight(vec3 v, vec3 t, vec3 b, vec3 n) { vec3 q = vec3(dot(v, t), -dot(v, b), dot(v, n)); q.z = max(q.z, 0.24); return q; }
float relief_fade(float d) { return smoothstep(5.5, 2.8, d); }
/// how far across the surface (in metres) the sight line lands. rng: the part of the 0..1 range the map really uses. k: uv per metre. low: 0 top .. 1 bottom
vec2 dig(sampler2D h, vec2 uv, float k, bool turn, vec2 rng, float depth, vec3 v, out float low) {
	vec2 slide = -v.xy / v.z * depth; int n = max(int(mix(float(relief_steps), float(relief_steps) * 0.45, clamp(v.z, 0.0, 1.0))), 2); float s = 1.0 / float(n); vec2 du = dFdx(uv) * k; vec2 dv = dFdy(uv) * k; if (turn) { du = du.yx; dv = dv.yx; }
	float t = 0.0; float pt = 0.0; float pd = 0.0; float d = 0.0;
	for (int i = 0; i <= n; i++) {
		vec2 q = (uv + slide * t) * k; d = 1.0 - clamp((textureGrad(h, turn ? q.yx : q, du, dv).r - rng.x) / (rng.y - rng.x), 0.0, 1.0);
		if (d <= t) break; pt = t; pd = d; t += s;
	}
	float a = pd - pt; float b = t - d; t = mix(pt, t, clamp(a / max(a + b, 1e-4), 0.0, 1.0)); low = clamp(t, 0.0, 1.0); return slide * low;
}
