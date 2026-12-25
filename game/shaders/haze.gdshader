shader_type fog;
// Uneven haze: one box round the viewer with slow wisps in it, and a puff wherever something has been disturbed.
uniform sampler3D noise : repeat_enable, filter_linear;
uniform float density = 0.02;
uniform float puff = 0.0;        // 0 = room haze, 1 = a cloud with an age
uniform float age = 0.0;
uniform vec3 seed;
void fog() {
	vec3 p = WORLD_POSITION; float a = texture(noise, p * 0.16 + vec3(TIME * 0.004, -TIME * 0.002, TIME * 0.003)).r; float b = texture(noise, p * 0.43 - vec3(TIME * 0.007, TIME * 0.003, 0.0) + seed).r;
	float w = smoothstep(0.30, 0.85, a * 0.62 + b * 0.38);
	if (puff > 0.5) { float r = length(UVW * 2.0 - 1.0); float c = smoothstep(1.0, 0.15, r + (b - 0.5) * 0.9 * (0.3 + age)); DENSITY = density * c * (0.25 + 1.5 * w); }
	else { vec3 e = abs(UVW * 2.0 - 1.0); DENSITY = density * (0.22 + 1.7 * w) * (1.0 - smoothstep(0.8, 1.0, max(e.x, max(e.y, e.z)))); }
	ALBEDO = vec3(0.88, 0.84, 0.77);
}
