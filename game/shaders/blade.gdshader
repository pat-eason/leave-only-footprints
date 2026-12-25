shader_type spatial;
render_mode cull_disabled, diffuse_lambert, ambient_light_disabled;
// Dead grass near the eye: every blade a ribbon of its own along a bent centre line. NORMAL holds the way the blade runs, UV = (side, half width in metres),
// COLOR = height, a number of its own, how freely it moves, 0 for a seed head. Beyond `near` metres the painted tufts (foliage.gdshader) stand in the same spots.
#include "res://shaders/sky_fill.gdshaderinc"
uniform sampler2D masks : hint_default_white, filter_linear_mipmap, repeat_enable;
uniform float near = 8.0;
uniform float sway = 0.045;
varying vec3 hue; varying vec3 lay; varying flat float seed;
float h1(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
void vertex() {
	vec3 o = MODEL_MATRIX[3].xyz; vec3 w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; vec3 run = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz); float big = length(MODEL_MATRIX[1].xyz);
	float g = 0.55 + 0.45 * sin(TIME * 0.31 + o.x * 0.05); vec2 d = vec2(sin(TIME * 1.1 + w.x * 0.45 + w.z * 0.2), cos(TIME * 0.87 + w.z * 0.5)) + 0.45 * vec2(sin(TIME * 3.3 + w.x * 2.3 + COLOR.g * 9.0), sin(TIME * 2.9 + w.z * 2.5 + COLOR.g * 7.0)); w.xz += d * sway * COLOR.b * g;
	vec3 V = CAMERA_POSITION_WORLD - w; float far = length(V); vec3 side = normalize(cross(run, V / far) + vec3(1e-5)); float px = far * 2.0 / (abs(PROJECTION_MATRIX[1][1]) * VIEWPORT_SIZE.y);
	float edge = mix(0.40, 1.0, fract(COLOR.g * 17.3));      // turned more or less edge on
	float hw = UV.y > 0.0 ? max(UV.y * edge * big, px * 0.42) : 0.0;      // never thinner than the picture can show
	bool out_ = distance(o.xz, CAMERA_POSITION_WORLD.xz) + (h1(o.xz) - 0.5) * 2.0 > near; w = out_ ? o : w + side * UV.x * hw;
	VERTEX = (inverse(MODEL_MATRIX) * vec4(w, 1.0)).xyz; lay = side; seed = COLOR.g; NORMAL = normalize(cross(side, run)) * mat3(MODEL_MATRIX);
	float r = fract(COLOR.g * 7.13); float r2 = fract(COLOR.g * 31.7); float t = h1(floor(o.xz * 1.3));
	vec3 straw = mix(vec3(0.195, 0.128, 0.060), vec3(0.285, 0.212, 0.120), r2); vec3 gone = vec3(0.105, 0.068, 0.036); vec3 green = vec3(0.075, 0.092, 0.030);
	hue = mix(straw, gone, smoothstep(0.52, 0.95, r + (t - 0.5) * 0.5)); hue = mix(hue, green, step(0.90, r2 + t * 0.06) * (1.0 - COLOR.r * 0.6)); hue *= mix(0.72, 1.12, fract(COLOR.g * 53.1)); if (COLOR.a < 0.5) hue = mix(vec3(0.20, 0.125, 0.065), vec3(0.29, 0.21, 0.13), r);
}
void fragment() {
	vec3 F = normalize(cross(dFdx(VERTEX), dFdy(VERTEX))); F *= sign(dot(F, VIEW) + 1e-6); vec3 S = normalize((VIEW_MATRIX * vec4(lay, 0.0)).xyz);
	vec3 n = normalize(F + S * UV.x * 0.75 + (VIEW_MATRIX * vec4(0.0, 0.55, 0.0, 0.0)).xyz); float open = mix(0.10, 1.0, smoothstep(0.0, 0.50, COLOR.r));
	vec3 c = hue * mix(0.62, 1.0, smoothstep(0.0, 0.35, COLOR.r)) * (0.86 + 0.14 * abs(UV.x)); c *= 0.80 + 0.40 * texture(masks, vec2(seed * 9.0, COLOR.r * 0.7)).g;
	vec3 wn = (INV_VIEW_MATRIX * vec4(n, 0.0)).xyz; NORMAL = n; ALBEDO = c; ROUGHNESS = 0.62; SPECULAR = 0.28 * open; vec3 glow = c * vec3(1.12, 0.98, 0.66); BACKLIGHT = glow * 0.55; AO = open; AO_LIGHT_AFFECT = 0.65;
	EMISSION = c * sky_fill(wn) * open + glow * sky_fill(-wn) * open * 0.28;
}
