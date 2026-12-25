shader_type spatial;
render_mode cull_disabled, blend_mix, depth_draw_never;
// net curtains: you see out between the threads, less where the cloth is gathered or turns away
#include "res://shaders/drape.gdshaderinc"
void fragment() {
	vec3 orm = texture(orm_t, UV).rgb; vec3 t = texture(alb_t, UV).rgb; t = mix(t, vec3(dot(t, vec3(0.3, 0.6, 0.1))) * vec3(1.03, 1.0, 0.92), 0.45); vec3 N0 = normalize(NORMAL); vec3 tn = texture(nor_t, UV).xyz * 2.0 - 1.0; tn.z = sqrt(max(1.0 - dot(tn.xy, tn.xy), 0.04)); vec3 N = normalize(TANGENT * tn.x + BINORMAL * tn.y + N0 * tn.z);
	float thin = smoothstep(0.02, 0.62, orm.b); float a1 = mix(0.80, 0.22, thin) * (1.0 - smoothstep(0.62, 0.80, orm.b)); float ndv = clamp(abs(dot(N0, VIEW)), 0.10, 1.0); float a = 1.0 - pow(1.0 - a1, 1.0 / ndv);
	vec3 pn = normalize(vec3(win_n.x, 0.0, win_n.y)); vec3 Nw = (INV_VIEW_MATRIX * vec4(N, 0.0)).xyz; float face = mix(0.45, 1.0, abs(dot(Nw, pn))); float open = COLOR.r; float inside = step(0.0, dot((INV_VIEW_MATRIX * vec4(VIEW, 0.0)).xyz, pn));
	vec3 c = t * dye; ALBEDO = c * mix(0.6, 1.0, open); NORMAL = N; ROUGHNESS = 1.0; SPECULAR = 0.1; BACKLIGHT = thru * t; EMISSION = thru * t * face * mix(0.5, 1.0, COLOR.g) * sky_at(wp, pn) * win_e * win_n.w * inside; ALPHA = a;
}
