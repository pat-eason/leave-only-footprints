// Hand-blown cylinder glass of the 1880s, unwashed for decades. UV: metres from the lower left corner of the pane. UV2: size of the pane.
// COLOR: r a number of its own, g the way the sheet was drawn (0 upright, 1 lying), b a second number per broken piece.
//  - the sheet is never flat: long, nearly parallel ripples bend what lies behind it by a few thousandths of a radian, and what it mirrors by many times that
//  - two faces mirror 2F/(1+F) of the light between them: 8 % head on, nearly all at a glance, so from the yard a pane is a dark mirror
//  - dirt veils and speckles, it does not blur: a thin film adds a little scattered daylight, thick dirt only stops it
#include "res://shaders/sky_fill.gdshaderinc"
uniform sampler2D masks : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
instance uniform vec3 daylight : instance_index(0) = vec3(0.0);      // x: how much sky the weather side sees (0: indoors on both sides), y: how dirty, z: spare
varying vec3 wp; varying vec3 wn; varying vec3 wt;
void vertex() { wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; wn = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz); wt = normalize(cross(vec3(0.0, 1.0, 0.001), wn)); }
// how the sheet leans at a point: long, nearly parallel swells that wander and fade in and out. Summed waves, so that it is smooth however close you look
vec2 lean(vec2 p, float k) {
	float w = 1.1 * sin(p.y * 5.3 + k * 9.0) + 0.7 * sin(p.y * 11.7 + p.x * 4.0 + k * 23.0); float m = 0.55 + 0.45 * sin(p.x * 7.1 + p.y * 3.7 + k * 40.0);
	vec2 s = vec2(1.0, 0.10) * cos(p.x * 43.0 + w * 1.3 + k * 61.0) * 0.0105 + vec2(1.0, -0.22) * cos(p.x * 71.0 - p.y * 9.0 + w * 2.1 + k * 17.0) * 0.0060 * m;
	s += vec2(1.0, 0.35) * cos(p.x * 21.0 + p.y * 7.0 + w + k * 31.0) * 0.0095 + vec2(0.9, 0.5) * cos(p.x * 119.0 + p.y * 21.0 - w * 3.0 + k * 77.0) * 0.0022 * (1.0 - m) + vec2(0.15, 1.0) * cos(p.y * 17.0 + w * 0.8 + k * 53.0) * 0.0060; return s;
}
// what stands round the house, for the mirror: closed sky over a ragged line of bare trees, wet ground below
vec3 yard(vec3 d) {
	float az = atan(d.x, d.z) * 0.95; float top = 0.13 + 0.16 * texture(masks, vec2(az * 0.33, 0.21)).r + 0.16 * (texture(masks, vec2(az * 2.6, d.y * 0.9)).g - 0.5);
	vec3 sky = mix(SKY_SIDE, SKY_UP, clamp(d.y, 0.0, 1.0)); float twig = smoothstep(top + 0.16, top - 0.03, d.y); return mix(mix(sky, vec3(0.085, 0.080, 0.070), twig * 0.90), SKY_EARTH, smoothstep(0.02, -0.06, d.y));
}
void fragment() {
	vec2 q = UV; vec2 sz = UV2; float id = COLOR.r; vec2 seed = vec2(id * 7.31, id * 3.77); vec3 Vw = normalize(CAMERA_POSITION_WORLD - wp); float side = sign(dot(Vw, wn)); vec3 up = cross(wn, wt);
	// ripples
	vec2 g = (COLOR.g > 0.5 ? q.yx : q) + seed * 3.0; vec2 sl = lean(g, fract(id * 5.17)); if (COLOR.g > 0.5) sl = sl.yx; 
	// seeds: bubbles drawn long by the blowing
	vec2 cg = g * vec2(22.0, 11.0); vec2 ci = floor(cg); vec4 r = fract(sin(vec4(dot(ci, vec2(12.99, 78.23)), dot(ci, vec2(39.35, 11.14)), dot(ci, vec2(73.16, 52.24)), dot(ci, vec2(9.71, 61.7)))) * 43758.5);
	vec2 b = (fract(cg) - 0.2 - 0.6 * r.xy) / vec2(22.0, 11.0); float br = mix(0.0004, 0.0016, r.z * r.z); float bd = length(b * vec2(1.0, 0.42)) / br; float px = length(fwidth(q)) / br; float bub = step(0.74, r.w) * (1.0 - smoothstep(0.8, 1.2, bd)) * clamp(1.6 - px, 0.0, 1.0);
	vec2 bend = sl * 0.20 + bub * b / br * 0.05;
	// dirt
	vec2 ed = min(q, sz - q); float n1 = texture(masks, (q + seed) * 1.3).r; float n2 = texture(masks, (q + seed) * 4.7).g; float n3 = texture(masks, (q + seed) * 11.0).b;
	float run = texture(masks, vec2((q.x + seed.x) * 1.1 + 0.03 * n1, q.y * 0.16 + seed.y)).g * 0.75 + texture(masks, vec2((q.x + seed.y) * 4.0 + 0.02 * n1, q.y * 0.34)).r * 0.25;
	float film = 0.030 + 0.075 * n1 + 0.11 * smoothstep(0.40, 0.80, run) + 0.05 * id * id; float ragged = 0.5 + n2;
	float foot = exp(-q.y / (0.018 + 0.040 * n1 * n1)) ; float corner = exp(-length(vec2(ed.x, q.y)) / (0.030 + 0.035 * id)); float bead = exp(-min(ed.x, ed.y) / 0.0035);
	film = clamp((film * mix(0.8, 1.25, n2) + (0.55 * foot + 0.60 * corner + 0.45 * bead) * ragged) * (0.55 + daylight.y), 0.0, 0.94);
	float sp = texture(masks, (q + seed.yx) * 7.3).b; float specks = smoothstep(0.71, 0.79, sp + 0.07 * smoothstep(0.3, 0.8, n1)) * 0.75 + smoothstep(0.80, 0.86, n3) * 0.35;
	// light
	vec3 Nw = normalize(wn * side + wt * sl.x * side + up * sl.y * side); float c = clamp(dot(Nw, Vw), 0.0, 1.0); float F = 0.043 + 0.957 * pow(1.0 - c, 5.0); float R = 2.0 * F / (1.0 + F); float cg2 = sqrt(1.0 - (1.0 - c * c) / 2.31);
	vec3 body = exp(-vec3(0.034, 0.012, 0.024) / cg2); float open = (1.0 - film) * (1.0 - clamp(specks, 0.0, 0.92)); vec3 T = body * (1.0 - R) * open;
	vec3 add = vec3(0.0); float out_side = step(side, 0.0);      // normals look into the room
	if (daylight.x > 0.0) {
		vec3 Ev = SKY_SIDE * daylight.x; vec3 dirt = vec3(0.36, 0.33, 0.27);
		add = out_side > 0.5 ? Ev * dirt * (film * 0.42 + specks * 0.08) + yard(reflect(-Vw, normalize(Nw + (wt * sl.x + up * sl.y) * side * 2.0))) * R * (1.0 - film * 0.8) * daylight.x : Ev * vec3(1.0, 0.95, 0.84) * film * (1.0 - film) * 0.55;
	}
#ifdef BEND
	// where a point behind the pane appears: thrown sideways by the wedge of the sheet, more the further behind it lies; never by anything standing in front
	vec4 cp = PROJECTION_MATRIX * vec4(VERTEX, 1.0); vec3 off_v = (VIEW_MATRIX * vec4(wt * bend.x + up * bend.y, 0.0)).xyz; float zb = texture(depth_tex, SCREEN_UV).r; vec4 bp = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, zb, 1.0); float behind = clamp(1.0 + VERTEX.z / max(-bp.z / bp.w, 0.01), 0.0, 1.0);
	vec2 o = vec2(off_v.x * PROJECTION_MATRIX[0][0], -off_v.y * PROJECTION_MATRIX[1][1]) * 0.5 * behind * sign(-side); vec2 to = SCREEN_UV + o; float zo = texture(depth_tex, to).r;
	if (zo < FRAGCOORD.z) { vec3 here = textureLod(screen_tex, SCREEN_UV, 0.0).rgb; vec3 there = textureLod(screen_tex, to, 0.0).rgb; add += T * (min(there, vec3(12.0)) - min(here, vec3(12.0))); }
#endif
	ALBEDO = vec3(0.36, 0.33, 0.27) * film * 0.55; EMISSION = add * (1.0 - 0.5 * bub); ALPHA = clamp(1.0 - dot(T, vec3(0.333)), 0.0, 1.0); NORMAL = normalize((VIEW_MATRIX * vec4(Nw, 0.0)).xyz); ROUGHNESS = mix(0.06, 0.9, clamp(film * 1.7, 0.0, 1.0)); SPECULAR = 0.5 * (1.0 - film); METALLIC = 0.0;
}
