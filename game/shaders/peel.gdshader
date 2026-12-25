shader_type spatial;
render_mode cull_disabled;
#include "res://shaders/lm_spot.gdshaderinc"
// Wallpaper letting go: pattern on the face, bare brown paper and old paste on the back. UV in metres.
uniform sampler2D top_d : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D top_n : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D masks : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D under_d : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec3 tint : source_color = vec3(1.0);
uniform float top_scale = 0.5;
uniform float fade = 0.4;
#include "res://shaders/paper.gdshaderinc"
void vertex() { if (abs(spot_on) > 0.5) UV2 = spot_uv(INSTANCE_CUSTOM, (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz, MODEL_MATRIX); }
void fragment() {
	vec4 a = texture(masks, UV * 0.7); vec4 b = texture(masks, UV * 2.3); vec3 t = texture(top_d, UV * top_scale).rgb * tint; float l = dot(t, vec3(0.3, 0.55, 0.15)); t = mix(t, vec3(l * 1.12, l * 1.08, l) + 0.02, fade); if (print_amt > 0.0) t = printed(t, UV, fade, 0.9);
	vec3 back = vec3(0.34, 0.27, 0.185) * mix(0.55, 1.1, a.g); back = mix(back, vec3(0.46, 0.43, 0.37), smoothstep(0.5, 0.75, b.r) * 0.6);
	ALBEDO = (FRONT_FACING ? t : back) * mix(0.7, 1.05, a.r); ROUGHNESS = 0.95; SPECULAR = 0.2; BACKLIGHT = vec3(0.08, 0.07, 0.05);
	if (COLOR.r < 0.5) { vec3 u = texture(under_d, UV * 0.5).rgb; ALBEDO = mix(vec3(dot(u, vec3(0.33))), u, 0.6) * vec3(1.0, 0.96, 0.88) * mix(0.72, 1.05, a.g); BACKLIGHT = vec3(0.0); }
	else if (FRONT_FACING) NORMAL_MAP = texture(top_n, UV * top_scale).rgb;
}
