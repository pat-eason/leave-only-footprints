shader_type spatial;
render_mode blend_mix, depth_draw_always, cull_disabled;
uniform sampler2D masks : hint_default_white, filter_linear_mipmap, repeat_enable;
uniform sampler2D depth_tex : hint_depth_texture;
uniform vec3 deep : source_color = vec3(0.10, 0.105, 0.085);
varying vec3 wp;
void vertex() { wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; }
float h(vec2 p) { return texture(masks, p * 0.22 + TIME * vec2(0.006, 0.004)).g + texture(masks, p * 0.47 - TIME * vec2(0.004, 0.007)).g; }
void fragment() {
	float e = 0.03; float a = h(wp.xz); vec3 n = normalize(vec3((a - h(wp.xz + vec2(e, 0.0))) * 0.16, 1.0, (a - h(wp.xz + vec2(0.0, e))) * 0.16));
	NORMAL = normalize((VIEW_MATRIX * vec4(n, 0.0)).xyz);
	float dz = texture(depth_tex, SCREEN_UV).r; vec4 up = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, dz, 1.0); float th = max(0.0, VERTEX.z - up.z / up.w);
	float scum = smoothstep(0.60, 0.95, texture(masks, wp.xz * 0.5 + TIME * 0.002).r) * 0.35;
	ALBEDO = mix(deep, vec3(0.055, 0.050, 0.034), scum); ALPHA = clamp(0.35 + th * 2.2 + scum, 0.0, 0.97); ROUGHNESS = mix(0.04, 0.25, scum); SPECULAR = mix(0.6, 0.2, scum);
}
