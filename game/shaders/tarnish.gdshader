shader_type spatial;
// Old silvered glass: the frame keeps its own finish. The silver fails from the edges and the foot upward, brown first and black last;
// what is left in the middle still mirrors, through a film of dust.
uniform sampler2D diff : source_color, filter_linear_mipmap_anisotropic;
uniform sampler2D arm : filter_linear_mipmap_anisotropic;
uniform sampler2D nor : hint_normal, filter_linear_mipmap_anisotropic;
uniform sampler2D masks : hint_default_white, filter_linear_mipmap, repeat_enable;
varying vec3 lp;
void vertex() { lp = VERTEX; }
void fragment() {
	vec3 a = texture(arm, UV).rgb; vec3 d = texture(diff, UV).rgb; float glass = smoothstep(0.25, 0.08, a.g);
	// how near the frame: the glass is the only smooth part of the map, so a blurred copy of it falls off toward the frame
	float mid = smoothstep(0.30, 0.10, textureLod(arm, UV, 4.5).g) * 0.6 + smoothstep(0.42, 0.10, textureLod(arm, UV, 6.0).g) * 0.4;
	float n1 = texture(masks, lp.xy * 1.3).r; float n2 = texture(masks, lp.xy * 6.1).g; float n3 = texture(masks, lp.xy * 19.0).b; float fail = (1.0 - mid) * 0.75 + (n1 - 0.5) * 0.55 + (n2 - 0.5) * 0.34 + (n3 - 0.5) * 0.16;
	float haze = smoothstep(0.20, 0.55, fail); float gone = smoothstep(0.50, 0.62, fail); float pin = smoothstep(0.74, 0.80, n3 * 0.55 + n2 * 0.45) * 0.7;
	vec3 mir = mix(vec3(0.70, 0.695, 0.66), vec3(0.42, 0.34, 0.23), haze); mir = mix(mir, vec3(0.055, 0.045, 0.034), max(gone, pin)); float film = 0.10 + 0.16 * n1; float bad = max(gone, pin);
	ALBEDO = mix(d, mix(mir, vec3(0.30, 0.285, 0.25), film), glass); METALLIC = mix(a.b, (1.0 - film) * mix(1.0 - 0.35 * haze, 0.05, bad), glass);
	ROUGHNESS = mix(a.g, mix(0.09 + 0.10 * n2 * n1 + 0.22 * haze, 0.72, bad), glass); AO = a.r; NORMAL_MAP = mix(texture(nor, UV).rgb, vec3(0.5, 0.5, 1.0), glass);
}
