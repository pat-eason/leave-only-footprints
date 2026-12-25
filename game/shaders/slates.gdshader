shader_type spatial;
render_mode ambient_light_disabled;
// One slate of a roof, seen a few thousand times. UV: x across, y up from its tail. CUSTOM: x its own number, y soot and lime washed down from a chimney, z how much moss will grow here, w 1 = band of coloured slates
#include "res://shaders/sky_fill.gdshaderinc"
uniform sampler2D masks : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform float shown = 0.475;      // part of its length the course above leaves bare
varying vec4 own; varying vec3 wp;
float h1(float n) { return fract(sin(n * 91.7) * 43758.5); }
void vertex() { own = INSTANCE_CUSTOM; wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; }
void fragment() {
	float id = own.x * 977.0; vec2 q = UV * vec2(0.24, 0.40); vec4 a = texture(masks, wp.xz * 0.13 + wp.y * 0.09); vec4 b = texture(masks, q * vec2(1.7, 0.7) + vec2(h1(id), h1(id + 3.0))); vec4 c = texture(masks, q * 5.0 + h1(id + 5.0));
	float pick = h1(id + 1.0); vec3 s = vec3(0.098, 0.102, 0.110); s = pick < 0.16 ? vec3(0.100, 0.112, 0.098) : pick < 0.29 ? vec3(0.100, 0.090, 0.097) : pick < 0.36 ? vec3(0.150, 0.146, 0.138) : s;      // grey, sea green, purple, and a few that have faded
	s = mix(s, vec3(0.098, 0.074, 0.068), own.w * 0.60); s *= mix(0.66, 1.42, h1(id + 2.0)) * (0.70 + 0.62 * b.r) * (0.86 + 0.28 * c.g);
	s = mix(s, vec3(0.155, 0.125, 0.090), smoothstep(0.62, 0.9, b.g) * 0.35);      // iron in the stone comes out brown
	float up = UV.y / shown; s = mix(s, vec3(0.245, 0.255, 0.215), smoothstep(0.66, 0.74, c.r * 0.55 + a.b * 0.45) * 0.55);      // lichen
	float moss = smoothstep(0.52, 0.74, a.r * 0.45 + b.b * 0.22 + own.z * 0.42 + smoothstep(0.55, 1.0, up) * 0.10 + smoothstep(0.12, 0.0, UV.y) * 0.08); s = mix(s, vec3(0.062, 0.074, 0.024) * (0.6 + 0.9 * c.g), moss * 0.92);
	s = mix(s, vec3(0.022, 0.020, 0.018), clamp(own.y * (0.55 + 0.7 * a.g), 0.0, 0.88));
	float tail = smoothstep(0.0, 0.035, UV.y); float lap = smoothstep(1.02, 0.86, up); float side = smoothstep(0.0, 0.045, min(UV.x, 1.0 - UV.x)); float open = mix(0.10, 1.0, lap) * mix(0.45, 1.0, side);
	ALBEDO = s * mix(0.62, 1.0, tail) * mix(0.35, 1.0, lap); vec3 n = normalize(NORMAL + (VIEW_MATRIX * vec4((c.r - 0.5) * 0.30, 0.0, (b.g - 0.5) * 0.30, 0.0)).xyz * 0.6); NORMAL = n; vec3 wn = (INV_VIEW_MATRIX * vec4(n, 0.0)).xyz;
	ROUGHNESS = mix(0.46 + 0.30 * b.r, 1.0, moss); SPECULAR = 0.42 * open * (1.0 - moss); AO = open; AO_LIGHT_AFFECT = 0.8; EMISSION = ALBEDO * sky_fill(wn) * open;
}
