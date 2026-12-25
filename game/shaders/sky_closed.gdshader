shader_type sky;
// A closed October sky. What lights the world is still the stage's own sky (glow); what is seen has cloud in it (seen, plus ragged lower cloud).
uniform sampler2D glow : source_color, filter_linear, repeat_enable;
uniform sampler2D seen : source_color, filter_linear, repeat_enable;
uniform sampler2D masks : hint_default_white, filter_linear_mipmap, repeat_enable;
uniform float energy = 1.0;
void sky() {
	vec2 uv = vec2(atan(EYEDIR.x, -EYEDIR.z) * 0.15915494 + 0.5, acos(clamp(EYEDIR.y, -1.0, 1.0)) * 0.31830989);
	if (AT_CUBEMAP_PASS) { COLOR = texture(glow, uv).rgb * energy; }
	else {
		vec3 c = texture(seen, vec2(uv.x + 0.31, min(uv.y, 0.492))).rgb; float y = dot(c, vec3(0.3, 0.59, 0.11)); c *= pow(max(y, 0.05) / 0.95, 0.75); y = dot(c, vec3(0.3, 0.59, 0.11)); c *= min(1.0, (1.45 + 0.22 * log(max(y / 1.45, 1.0))) / max(y, 0.01));      // the sun is a bright place in the cloud, no more
		vec2 p = EYEDIR.xz / (max(EYEDIR.y, 0.0) + 0.22); float a = texture(masks, p * 0.045 + 0.13).r; float b = texture(masks, p * vec2(0.13, 0.10) + a * 0.06).r; float d = texture(masks, p * 0.36 + b * 0.05).g;
		float low = smoothstep(0.36, 0.74, a * 0.52 + b * 0.36 + d * 0.14); c = mix(c * 1.06, c * vec3(0.60, 0.63, 0.68), low * smoothstep(0.02, 0.30, EYEDIR.y) * 0.85); c = mix(c, vec3(0.66, 0.68, 0.70), smoothstep(0.16, 0.0, EYEDIR.y) * 0.75); COLOR = c * energy;
	}
}
