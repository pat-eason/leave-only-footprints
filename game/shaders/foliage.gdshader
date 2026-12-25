shader_type spatial;
render_mode cull_disabled, diffuse_lambert, ambient_light_disabled;
// Sprays of modelled leaves on curved cards. Each leaf has its own slope and hollow (nrm: slope xy, hollow, thinness), the crown lends its roundness,
// and COLOR says how much sky gets in this deep, so one bough holds lit leaves, shaded leaves and leaves with the light coming through.
#include "res://shaders/sky_fill.gdshaderinc"
uniform sampler2D tex : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D nrm : hint_default_white, filter_linear_mipmap, repeat_disable;
uniform sampler2D masks : hint_default_white, filter_linear_mipmap, repeat_enable;
uniform vec3 tint : source_color = vec3(1.0);
uniform float sat = 0.80;
uniform float sway = 0.05;
uniform float ground = 0.0;       // 1 = a tuft of grass: rooted, dark at the foot, no slope map
uniform float round_ = 0.42;      // how much of the light follows the crown and not the leaf
uniform float cut = 0.40;
uniform float near = 0.0;         // nearer than this a tuft is drawn blade by blade (blade.gdshader)
varying vec3 hue; varying float deep; varying vec3 crown;
float h1(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
void vertex() {
	vec3 o = MODEL_MATRIX[3].xyz; vec3 w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; float k = ground > 0.5 ? 1.0 - UV.y : COLOR.b; float g = 0.55 + 0.45 * sin(TIME * 0.31 + o.x * 0.05);
	vec2 d = vec2(sin(TIME * 1.1 + w.x * 0.45 + w.z * 0.2), cos(TIME * 0.87 + w.z * 0.5)) + 0.45 * vec2(sin(TIME * 3.3 + w.x * 2.3 + COLOR.g * 9.0), sin(TIME * 2.9 + w.z * 2.5)); w.xz += d * sway * k * g;
	if (near > 0.0 && !IN_SHADOW_PASS && distance(o.xz, CAMERA_POSITION_WORLD.xz) + (h1(o.xz) - 0.5) * 2.0 <= near) w = o;
	VERTEX = (inverse(MODEL_MATRIX) * vec4(w, 1.0)).xyz; crown = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz); deep = ground > 0.5 ? 1.0 : COLOR.r;
	float r = h1(floor(o.xz * 3.0) + floor(COLOR.g * 40.0)); float r2 = h1(floor(o.zx * 3.0) + 5.0); float r3 = h1(vec2(COLOR.g * 61.0, r2)); hue = mix(vec3(0.90, 0.95, 0.88), vec3(1.10, 0.99, 0.86), mix(r, r2, 0.5)) * mix(0.72, 1.16, r3) * mix(0.86, 1.08, r2);
	if (ground < 0.5) { float turned = h1(floor(o.xz * 0.7) + 11.0); hue *= mix(vec3(1.0), turned < 0.5 ? vec3(0.66, 0.60, 0.62) : vec3(1.04, 1.12, 0.92), abs(turned - 0.5) * 1.7); }      // some trees are further gone: brown, or still ochre
}
void fragment() {
	vec4 t = texture(tex, UV); vec4 m = texture(nrm, UV); vec3 dx = dFdx(VERTEX); vec3 dy = dFdy(VERTEX); vec3 F = normalize(cross(dx, dy)); F *= sign(dot(F, VIEW) + 1e-6);
	vec3 c = t.rgb * tint * hue; float l = dot(c, vec3(0.3, 0.59, 0.11)); c = mix(vec3(l), c, sat); vec3 up = crown; vec3 n; float open; float thin;
	if (ground > 0.5) {
		n = normalize((VIEW_MATRIX * vec4(normalize(up * 0.35 + vec3(0.0, 1.0, 0.0)), 0.0)).xyz + F * 0.45); open = mix(0.10, 1.0, smoothstep(1.0, 0.30, UV.y)) * mix(0.75, 1.0, texture(masks, UV * vec2(3.0, 1.5)).g); thin = 0.7; c = mix(vec3(dot(c, vec3(0.4))) * vec3(1.1, 0.95, 0.72), c, smoothstep(0.95, 0.45, UV.y)) * mix(0.55, 1.0, smoothstep(1.0, 0.55, UV.y));
	} else {
		vec2 a = dFdx(UV); vec2 b = dFdy(UV); vec3 T = normalize((dx * b.y - dy * a.y) * sign(a.x * b.y - b.x * a.y) + 1e-9); vec3 U = -normalize((dy * a.x - dx * b.x) * sign(a.x * b.y - b.x * a.y) + 1e-9); float side = sign(dot(cross(T, U), F));
		vec2 s = (m.xy * 2.0 - 1.0) * side; vec3 leaf = normalize(T * s.x + U * s.y + F * max(sqrt(max(1.0 - dot(s, s), 0.0)), 0.25)); n = normalize(mix(leaf, (VIEW_MATRIX * vec4(up, 0.0)).xyz, round_)); open = deep * mix(0.30, 1.0, m.b); thin = m.a;
	}
	float foot = ground > 0.5 ? smoothstep(0.985, 0.90, UV.y + 0.07 * texture(masks, vec2(UV.x * 2.7, 0.3)).r) : 1.0;      // a tuft thins into the litter, it does not end in a line
	// Near by a leaf has a clean edge. Far off a pixel holds many leaves and gaps: it is kept as often as it is covered, and the upscaler's memory evens that out
	float mip = log2(max(length(dFdx(UV)), length(dFdy(UV))) * float(textureSize(tex, 0).x) + 1e-6); float dots = fract(52.9829189 * fract(dot(FRAGCOORD.xy + 5.588238 * floor(mod(TIME * 60.0, 64.0)), vec2(0.06711056, 0.00583715)))); float lim = IN_SHADOW_PASS ? cut : mix(cut, 0.10 + 0.78 * dots, smoothstep(0.6, 2.0, mip));
	vec3 wn = (INV_VIEW_MATRIX * vec4(n, 0.0)).xyz; NORMAL = n; ALBEDO = c; ALPHA = t.a * foot; ALPHA_SCISSOR_THRESHOLD = lim; ROUGHNESS = 0.70; SPECULAR = 0.22 * open; vec3 glow = c * vec3(1.10, 0.98, 0.70) * thin;
	BACKLIGHT = glow * 0.62; AO = open; AO_LIGHT_AFFECT = 0.55; EMISSION = c * sky_fill(wn) * open + glow * sky_fill(-wn) * open * 0.30;
}
