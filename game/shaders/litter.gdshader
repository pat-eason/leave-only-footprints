shader_type spatial;
render_mode cull_disabled;
// Debris: chips, flakes, lath, paper, leaves. Same look as the material it stands in for, lit by the floor it lies on, and grey with the same dust.
#include "res://shaders/lm_spot.gdshaderinc"
uniform sampler2D tex_d : source_color, hint_default_white, filter_linear_mipmap, repeat_enable;
uniform sampler2D tex_n : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D tex_r : hint_default_white, filter_linear_mipmap, repeat_enable;
uniform sampler2D masks : hint_default_white, filter_linear_mipmap, repeat_enable;
uniform vec4 tint : source_color = vec4(1.0);
uniform float rough = 1.0;
uniform float scale = 1.0;
uniform float vc = 0.0;
uniform float cut = 0.0;       // leaves are cut out of their picture
varying vec3 wp; varying float up; varying float id;
void vertex() {
	wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; up = abs(normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz).y); id = fract(dot(MODEL_MATRIX[3].xz, vec2(7.13, 3.71)));
	if (abs(spot_on) > 0.5) UV2 = spot_uv(INSTANCE_CUSTOM, wp, MODEL_MATRIX);
}
void fragment() {
	vec2 uv = UV * scale; vec4 t = texture(tex_d, uv); if (t.a < cut) discard; vec3 c = t.rgb * tint.rgb * mix(vec3(1.0), COLOR.rgb, vc); float n = texture(masks, wp.xz * 1.3).r;
	c *= mix(0.72, 1.12, id); c = max(c, vec3(0.045, 0.038, 0.030)); float d = smoothstep(0.2, 0.9, up) * (0.25 + 0.5 * n); ALBEDO = mix(c, vec3(0.20, 0.183, 0.155), d * 0.55);
	NORMAL_MAP = texture(tex_n, uv).rgb; ROUGHNESS = max(texture(tex_r, uv).g * rough, 0.75); SPECULAR = 0.15; AO = 0.72 + 0.28 * smoothstep(-0.2, 0.8, up); AO_LIGHT_AFFECT = 0.5;
}
