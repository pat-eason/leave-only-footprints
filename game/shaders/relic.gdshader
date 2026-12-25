shader_type spatial;
render_mode ambient_light_disabled, cull_disabled;
// Brick, lead and rusted iron out in the weather. COLOR.rgb tints each piece, COLOR.a = how much sky reaches it.
#include "res://shaders/sky_fill.gdshaderinc"
uniform sampler2D tex_d : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tex_n : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D masks : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec3 shade : source_color = vec3(1.0);
uniform float rough = 0.9;
uniform float keep = 0.6;      // how much of the picture's own colour stays
void fragment() {
	vec3 t = texture(tex_d, UV).rgb; float l = dot(t, vec3(0.3, 0.59, 0.11)); vec4 m = texture(masks, UV * 0.7); vec3 c = mix(vec3(l), t, keep) * shade * COLOR.rgb * (0.75 + 0.5 * m.r); ALBEDO = c;
	NORMAL_MAP = texture(tex_n, UV).rgb; NORMAL_MAP_DEPTH = 1.0; vec3 wn = (INV_VIEW_MATRIX * vec4(FRONT_FACING ? NORMAL : -NORMAL, 0.0)).xyz; float open = COLOR.a * (FRONT_FACING ? 1.0 : 0.45);
	ROUGHNESS = rough; SPECULAR = 0.3 * open; AO = open; AO_LIGHT_AFFECT = 0.6; EMISSION = c * sky_fill(wn) * open;
}
