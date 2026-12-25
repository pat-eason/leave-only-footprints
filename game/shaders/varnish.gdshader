shader_type spatial;
// Shellac over walnut, a century old: nearly black in the corners nobody wiped, crazed, rubbed through to brown wood on the arrises, bloomed white where damp got in.
// COLOR.r = how deep in a groove, COLOR.b = how near a worn edge (Geo's c).
uniform sampler2D wood_d : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D wood_n : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D streak_d : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D crack_n : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D masks : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec3 deep = vec3(0.0135, 0.0062, 0.0036);      // linear: the finish where it lies thick
uniform vec3 warm = vec3(0.068, 0.028, 0.0125);        // where the light gets into it
uniform vec3 raw = vec3(0.135, 0.075, 0.039);         // bare, greyed wood
uniform float dusty = 1.0;
#include "res://shaders/open_air.gdshaderinc"
varying vec3 wp; varying vec3 wn; varying vec3 on;
void vertex() { on = NORMAL; wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; wn = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz); }
void fragment() {
	// every board its own cut of the tree: the grain runs along v
	vec2 u = UV.yx * vec2(0.62, 1.55); vec4 a = texture(masks, UV * 0.31 + wp.xz * 0.05); vec4 b = texture(masks, UV * 1.7); vec4 c = texture(masks, vec2(UV.x * 7.0, UV.y * 0.55) + wp.xz * 0.11);      // stretched along the grain
	float st = dot(texture(streak_d, u).rgb, vec3(0.5, 0.35, 0.15)); float gr = dot(texture(wood_d, u * vec2(1.0, 1.3)).rgb, vec3(0.333));
	float g = clamp((st - 0.085) * 4.2 + (gr - 0.17) * 5.0, 0.0, 1.0); g *= g * (3.0 - 2.0 * g);
	float low = smoothstep(0.40, 0.0, fract(wp.y / 3.6 + 0.0001) * 3.6);
	vec3 col = mix(deep, warm, g * (0.35 + 0.45 * b.r)) * (0.75 + 0.5 * a.r);
	// where hands, sun and coal heat have thinned it the figure of the wood glows through in streaks
	float thin = smoothstep(0.50, 0.74, a.r * 0.55 + b.g * 0.30 + a.g * 0.18); col = mix(col, vec3(0.175, 0.068, 0.022) * (0.12 + 1.05 * g), thin * 0.80);
	// crazing: the finish has shrunk into islands
	vec3 cr = texture(crack_n, UV * 1.35).rgb; float craze = smoothstep(0.06, 0.34, length(cr.xy - 0.5)) * smoothstep(0.35, 0.7, a.g);
	col = mix(col, deep * 0.6, craze * 0.55);
	// rubbed through on edges, kicked near the floor
	float k = COLOR.b * 0.50 + low * 0.14 + (b.g - 0.5) * 0.45 + (c.g - 0.5) * 0.40 + (g - 0.5) * 0.20; float bare = smoothstep(0.36, 0.56, k);
	col = mix(col, raw * (0.45 + 0.9 * g), bare * 0.75);
	// damp bloom: a milky haze in the shellac, never on the bare wood
	float bloom = smoothstep(0.60, 0.92, texture(masks, wp.xz * 0.27 + wp.y * vec2(0.21, 0.33)).r + low * 0.22) * (1.0 - bare) * 0.30; col = mix(col, vec3(0.125, 0.112, 0.095), bloom);
	float gunk = COLOR.r * (0.65 + 0.35 * c.g); col *= 1.0 - 0.55 * gunk; AO = 1.0 - 0.45 * COLOR.r; AO_LIGHT_AFFECT = 0.25;
	float ro = mix(0.30 + 0.20 * a.g + 0.14 * c.g - 0.10 * g, 0.86, max(bare, max(bloom * 1.6, gunk * 0.7))); ro = mix(ro, 0.72, craze * 0.6);
	vec3 n = mix(texture(wood_n, u).rgb, cr, 0.35 * smoothstep(0.35, 0.7, a.g)); n.xy = (n.xy - 0.5) * mix(1.15, 1.6, max(bare, thin * 0.6)) + 0.5;
	// years of dust on every ledge, a breath of it on the upright
	vec4 d = texture(masks, wp.xz * 0.83); vec4 h = texture(masks, wp.xz * 6.1); float lie = smoothstep(0.35, 0.95, wn.y);
	float tau = dusty * (lie * (0.34 + 0.60 * smoothstep(0.25, 0.7, d.r) + 0.2 * (h.g - 0.5)) + 0.030 * h.r + 0.05 * COLOR.r); float du = clamp(1.0 - exp(-tau / max(dot(NORMAL, VIEW), 0.18)), 0.0, 0.93);
	ALBEDO = mix(col, vec3(0.150, 0.135, 0.110) * (0.88 + 0.24 * h.g), du); ROUGHNESS = mix(ro, 1.0, du); SPECULAR = 0.5 * (1.0 - 0.8 * du); NORMAL_MAP = mix(n, vec3(0.5, 0.5, 1.0), du * 0.6);
	EMISSION = outdoors(ALBEDO, on, wn);
}
