shader_type spatial;
render_mode unshaded, blend_mix, depth_draw_never, shadows_disabled, fog_disabled, cull_back;
// contact shadow of one object, lying on whatever holds it up; not drawn where there is nothing under it
uniform sampler2D cells : filter_linear_mipmap, repeat_disable;
uniform sampler2D dep : hint_depth_texture, filter_nearest;
varying flat vec3 c; varying float up;
void vertex() { c = INSTANCE_CUSTOM.xyz; up = normalize(MODEL_MATRIX[1].xyz).y; }
void fragment() {
	vec2 q = clamp(UV, 0.012, 0.988); float a = textureLod(cells, (c.xy + q) / 20.0, 0.0).r;
	vec4 p = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, texture(dep, SCREEN_UV).r, 1.0); float gap = abs(-p.z / p.w + VERTEX.z) * abs(dot(NORMAL, VIEW));
	a *= c.z * smoothstep(0.035, 0.012, gap) * smoothstep(0.9, 0.97, up) * smoothstep(16.0, 11.0, length(VERTEX));
	a = clamp(a, 0.0, 1.0); a *= mix(0.80, 1.0, a);      // tight and dark where it touches, quickly gone beside it: the traced light already holds the wide part
	ALBEDO = vec3(0.0); ALPHA = a * 0.92;      // plain blending: a multiplying one also dimmed the floor where there was no shadow at all
}
