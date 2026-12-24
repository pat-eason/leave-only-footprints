shader_type spatial;
render_mode unshaded, blend_mix, depth_draw_never, cull_disabled, shadows_disabled, fog_disabled;
stencil_mode read, compare_not_equal, 1;
uniform vec4 tint : source_color = vec4(1.0, 0.93, 0.76, 1.0);
uniform float px = 3.2;
instance uniform vec3 middle = vec3(0.0);
instance uniform float strength = 1.0;
void vertex() {
	// hard edges have split normals, so lean on the direction from the middle to keep the rim closed
	vec3 n = normalize(normalize(NORMAL) + normalize(VERTEX - middle + vec3(1e-5)) * 0.9);
	vec4 c = PROJECTION_MATRIX * MODELVIEW_MATRIX * vec4(VERTEX, 1.0);
	vec4 d = PROJECTION_MATRIX * MODELVIEW_MATRIX * vec4(VERTEX + n * 0.01, 1.0);
	vec2 s = (d.xy / d.w - c.xy / c.w) * VIEWPORT_SIZE;
	float l = length(s);
	if (l > 1e-5) c.xy += s / l * px * (VIEWPORT_SIZE.y / 1080.0) * 2.0 / VIEWPORT_SIZE * c.w;
	c.z += 0.0006 * c.w;
	POSITION = c;
}
void fragment() { ALBEDO = tint.rgb * 1.6; ALPHA = tint.a * strength; }
