shader_type spatial;
render_mode blend_mix, depth_draw_always, cull_back, shadows_disabled;
// Bottle and jar glass that has stood for years: clear to look straight through, dark and coloured where it is seen edge on,
// a film of dust on the shoulders, and the window lying along it.
uniform sampler2D masks : hint_default_white, filter_linear_mipmap, repeat_enable;
uniform vec3 body : source_color = vec3(0.42, 0.46, 0.43);
uniform float dens = 0.25;       // how much it holds back seen square on
uniform float win_e = 2.0;
instance uniform vec4 rest : instance_index(4) = vec4(0.0, 1.0, 0.0, 9.0);
instance uniform vec2 years : instance_index(5) = vec2(0.0, 0.0);
instance uniform vec4 pane : instance_index(6) = vec4(0.0);
instance uniform vec4 pane_n : instance_index(7) = vec4(0.0);
varying vec3 wp; varying vec3 lp; varying flat vec3 up_v;
void vertex() { lp = VERTEX; wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; up_v = normalize((VIEW_MATRIX * MODEL_MATRIX * vec4(rest.xyz, 0.0)).xyz); }
#include "res://shaders/pane.gdshaderinc"
void fragment() {
	float nv = clamp(dot(NORMAL, VIEW), 0.0, 1.0); float wall = 1.0 / max(nv, 0.18); float hold = 1.0 - exp(-dens * wall * 1.25); vec3 c = body * mix(1.0, 0.45, smoothstep(0.55, 0.08, nv));
	vec4 m = texture(masks, vec2(lp.x + lp.z, lp.y) * 2.3 + years.y); vec4 f = texture(masks, vec2(lp.x - lp.z, lp.y) * 9.0 + years.y); float upw = dot(NORMAL, up_v);
	float tau = years.x * 0.5 * (smoothstep(0.1, 0.8, upw) * (0.35 + 0.4 * m.r) + 0.05 + 0.13 * smoothstep(0.45, 0.75, m.g)); float d = 1.0 - exp(-tau / max(nv, 0.2)); float tide = smoothstep(0.02, 0.0, abs(m.b - 0.52)) * 0.3 * years.x;
	ALBEDO = mix(c, vec3(0.145, 0.130, 0.105) * (0.9 + 0.2 * f.g), clamp(d + tide, 0.0, 1.0)); ROUGHNESS = mix(0.05, 0.85, d); SPECULAR = 0.5;
	vec3 Vw = (INV_VIEW_MATRIX * vec4(VIEW, 0.0)).xyz; vec3 Nw = (INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz; float fr = 0.04 + 0.96 * pow(1.0 - nv, 5.0); float g = pane_n.w > 0.0 ? glint(wp, reflect(-Vw, Nw), 0.012 + 0.5 * d) * pane_n.w * win_e : 0.0;
	EMISSION = vec3(0.93, 0.97, 1.0) * fr * g; ALPHA = clamp(max(hold, d * 0.9) + fr * 0.6 + tide, 0.0, 1.0);
}
