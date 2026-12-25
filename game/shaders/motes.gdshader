shader_type spatial;
render_mode blend_add, depth_draw_never, cull_disabled, shadows_disabled, ambient_light_disabled, fog_disabled, specular_disabled;
// One speck. It has no light of its own: it shows when the sun, a window or a torch actually reaches it, brightest looking towards the source.
uniform float size = 0.00050;
uniform float gain = 1.0;
uniform sampler2D depth_tex : hint_depth_texture, filter_nearest;
varying flat float a_; varying flat float ph;
void vertex() {
	vec3 c = (VIEW_MATRIX * vec4(MODEL_MATRIX[3].xyz, 1.0)).xyz; float d = max(-c.z, 0.05); float s = size * COLOR.g; float px = d * 1.1 / VIEWPORT_SIZE.y / PROJECTION_MATRIX[1][1] * 2.0; float r = max(s, px);
	a_ = COLOR.a * min((s * s) / (r * r), 1.0) * smoothstep(0.18, 0.55, d); ph = COLOR.r; POSITION = PROJECTION_MATRIX * vec4(c + vec3(VERTEX.xy * r, 0.0), 1.0); VERTEX = c + vec3(VERTEX.xy * r, 0.0); NORMAL = vec3(0.0, 0.0, 1.0);
}
void fragment() {
	vec2 q = UV * 2.0 - 1.0; float m = exp(-dot(q, q) * 3.0); float dz = texture(depth_tex, SCREEN_UV).r; vec4 b = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, dz, 1.0); m *= smoothstep(0.0, 0.03, VERTEX.z - b.z / b.w);
	ALBEDO = vec3(1.0, 0.95, 0.86); ALPHA = clamp(m * a_ * (0.72 + 0.28 * sin(TIME * 1.7 + ph * 9.0)), 0.0, 1.0); ROUGHNESS = 1.0;
}
void light() { float mu = dot(-VIEW, LIGHT); float g = 0.62; float hg = (1.0 - g * g) / pow(1.0 + g * g - 2.0 * g * mu, 1.5); DIFFUSE_LIGHT += LIGHT_COLOR * ATTENUATION * (0.012 + 0.26 * hg) * gain; }
