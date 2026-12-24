shader_type spatial;
// Old silvered glass: the frame keeps its own finish, the mirror goes cloudy, brown at the edges and spotted.
uniform sampler2D diff : source_color, filter_linear_mipmap_anisotropic;
uniform sampler2D arm : filter_linear_mipmap_anisotropic;
uniform sampler2D nor : hint_normal, filter_linear_mipmap_anisotropic;
uniform sampler2D masks : hint_default_white, filter_linear_mipmap, repeat_enable;
void fragment() {
	vec3 a = texture(arm, UV).rgb; vec3 d = texture(diff, UV).rgb; float glass = smoothstep(0.25, 0.08, a.g);
	float m = texture(masks, UV * 1.1).r * 0.6 + texture(masks, UV * 4.0).g * 0.4; float spot = smoothstep(0.52, 0.72, m);
	ALBEDO = mix(d, mix(vec3(0.50, 0.49, 0.45), vec3(0.09, 0.075, 0.055), spot), glass); METALLIC = mix(a.b, mix(0.92, 0.2, spot), glass);
	ROUGHNESS = mix(a.g, mix(0.34, 0.75, spot) + m * 0.12, glass); AO = a.r; NORMAL_MAP = texture(nor, UV).rgb;
}
