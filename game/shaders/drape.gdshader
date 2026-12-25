shader_type spatial;
render_mode cull_disabled;
uniform bool threads = false;      // the ravelled edge: its picture is cut out by its alpha
// velvet and cotton curtains
#include "res://shaders/drape.gdshaderinc"
void fragment() {
	vec3 orm = texture(orm_t, UV).rgb; vec4 t4 = texture(alb_t, UV); if (threads ? t4.a < 0.42 : orm.b > 0.72) discard;
	vec3 t = t4.rgb; vec3 N0 = normalize(NORMAL); vec3 tn = texture(nor_t, UV).xyz * 2.0 - 1.0; tn.xy *= 1.2; tn.z = sqrt(max(1.0 - dot(tn.xy, tn.xy), 0.04)); vec3 N = normalize(TANGENT * tn.x + BINORMAL * tn.y + N0 * tn.z);
	float open = COLOR.r; float lay = COLOR.g; float crest = COLOR.b; float ndv = clamp(dot(N, VIEW), 0.0, 1.0); vec4 m = texture(masks, wp.xy * 1.3 + wp.z * vec2(1.3, 0.7)); vec4 f = texture(masks, wp.zy * 5.1 + wp.x * vec2(5.1, 2.0));
	vec3 c = t * dye; float lum = dot(c, vec3(0.3, 0.6, 0.1)); float worn = clamp(smoothstep(0.35, 0.95, crest + (m.g - 0.5) * 0.7 + (f.r - 0.5) * 0.4), 0.0, 1.0);
	c = mix(c, vec3(lum) * vec3(1.25, 1.12, 0.88) * 1.25 + 0.02, worn * mix(0.22, 0.42, pile)); c = mix(c, c * 0.45, (1.0 - smoothstep(0.10, 0.75, open)) * 0.7);
	c *= 1.0 + pile * (1.5 * pow(1.0 - ndv, 3.0) - 0.12);
	vec3 up = normalize(mat3(VIEW_MATRIX) * vec3(0.0, 1.0, 0.0)); float dust = smoothstep(0.0, 0.6, dot(N, up)) * (0.25 + 0.5 * m.r); c = mix(c, vec3(0.155, 0.142, 0.118), clamp(dust + 0.10 * f.g * open, 0.0, 0.5));
	vec3 pn = normalize(vec3(win_n.x, 0.0, win_n.y)); vec3 Nw = (INV_VIEW_MATRIX * vec4(N, 0.0)).xyz; float face = mix(0.16, 1.0, pow(abs(dot(Nw, pn)), 1.3));
	vec3 through = thru * mix(vec3(1.0), t / 0.62, 0.8) * pow(lay, 1.35) * (1.0 + 5.0 * orm.b); float inside = step(0.0, dot((INV_VIEW_MATRIX * vec4(VIEW, 0.0)).xyz, pn));      // seen from the garden it only reflects
	ALBEDO = c; NORMAL = N; ROUGHNESS = clamp(orm.g, 0.6, 1.0); SPECULAR = 0.18; AO = mix(0.35, 1.0, open) * orm.r; AO_LIGHT_AFFECT = 0.45; BACKLIGHT = through * (0.35 + 0.65 * open);
	EMISSION = through * face * mix(0.22, 1.0, smoothstep(0.15, 0.85, open)) * sky_at(wp, pn) * win_e * win_n.w * inside;
}
