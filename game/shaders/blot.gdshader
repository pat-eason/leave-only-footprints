shader_type spatial;
render_mode unshaded, blend_mix, depth_draw_never, shadows_disabled, fog_disabled, cull_disabled;
// the dark under something very small, on whatever it stands on; gone as soon as it lifts off
uniform sampler2D dep : hint_depth_texture, filter_nearest;
void fragment() {
	vec2 q = (UV - 0.5) * 2.0; float r = length(q); float a = smoothstep(1.0, 0.15, r); a *= a;
	vec4 p = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, texture(dep, SCREEN_UV).r, 1.0); float gap = abs(-p.z / p.w + VERTEX.z) * abs(dot(NORMAL, VIEW));
	ALBEDO = vec3(0.0); ALPHA = a * 0.80 * smoothstep(0.014, 0.004, gap);
}
