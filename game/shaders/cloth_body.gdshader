shader_type spatial;
render_mode cull_disabled, diffuse_burley;
// Everything a person wears. The photograph keeps its folds, stitching and stains; its dye is divided out and the chosen one put in.
// COLOR r = openness to light, g = where cloth rubs thin, b = hems. UV2.x = height above the floor at rest
uniform sampler2D photo : source_color, filter_linear_mipmap_anisotropic, hint_default_white;
uniform sampler2D folds : filter_linear_mipmap_anisotropic, hint_normal;
uniform sampler2D weave : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D stains : filter_linear_mipmap, repeat_enable;
uniform vec3 mean = vec3(.5);         // the photograph's own average colour, linear
uniform vec3 col = vec3(.2);
uniform float keep = .3;              // how much of the photograph's own hue stays (stripes, buttons)
uniform float contrast = 1.0;
uniform float fold = 1.0;
uniform float uvm = 1.5;
uniform float tile = .02;             // metres
uniform float thread = .6;            // depth of the weave
uniform float crease = 0.0;           // soft pulls and folds for garments whose picture has none
uniform float rough = .92;
uniform float spec = .25;
uniform float fuzz = .25;             // nap that catches light at the edge
uniform float fade = .5;              // how pale it goes where it rubs
uniform float dirt = .3;
uniform float glow = 0.0;              // a lamp's lens while it is lit
uniform vec3 tuck = vec3(9.0, 9.1, 0.0);   // from, to (height), and how far to draw in: hidden under the next garment
uniform vec3 tuck_low = vec3(-1.0, -1.1, 0.0);
uniform vec2 cut = vec2(-1.0, 9.0);    // nothing is drawn below or above these heights: it is well under the next garment
void vertex() {
	VERTEX -= NORMAL * (tuck.z * smoothstep(tuck.x, tuck.y, UV2.x) + tuck_low.z * smoothstep(tuck_low.x, tuck_low.y, UV2.x));
}
void fragment() {
	if (UV2.x < cut.x || UV2.x > cut.y) discard;
	vec3 t = texture(photo, UV).rgb / max(mean, vec3(.004)); float l = dot(t, vec3(.30, .55, .15)); vec3 k = mix(vec3(l), t, keep); k = pow(max(k, vec3(.001)), vec3(contrast)); k = min(k, vec3(3.2));
	vec2 w2 = UV * uvm / tile; vec3 w = texture(weave, w2).rgb; float big = texture(stains, UV * uvm / .55).b; float mid = texture(stains, UV * uvm / .13 + .3).b;
	float rub = COLOR.g; float ao = COLOR.r; vec3 c = col * k; float nv = clamp(dot(NORMAL, VIEW), 0.0, 1.0);
	c *= mix(1.0, .62 + .55 * w.b, thread * .8); c = mix(c, mix(c, vec3(dot(c, vec3(.33))), .35) * 1.35 + .012, fade * clamp(rub * (.35 + 1.1 * mid) + COLOR.b * .35, 0.0, 1.0));
	float low = smoothstep(.42, .02, UV2.x); float d = clamp(dirt * (low * .85 + rub * .45 + .20) * smoothstep(.36, .68, mix(big, mid, .45)), 0.0, 1.0); c = mix(c, mix(c * vec3(.62, .54, .45), vec3(.105, .085, .064), .32), d * .85);
	c *= mix(.55, 1.0, smoothstep(0.0, .7, ao)); c *= 1.0 + fuzz * pow(1.0 - nv, 3.0) * 1.6;
	ALBEDO = c; AO = mix(.25, 1.0, ao); AO_LIGHT_AFFECT = .3; ROUGHNESS = clamp(rough + d * .25 + (1.0 - w.b) * .10 * thread, .05, 1.0); SPECULAR = spec * (1.0 - d * .5) * smoothstep(.05, .5, ao);
	EMISSION = vec3(1.0, .96, .88) * glow;
	vec2 n = (texture(folds, UV).rg * 2.0 - 1.0) * fold + (w.rg * 2.0 - 1.0) * thread;
	if (crease > 0.0) {      // long pulls down the cloth and shorter slack across it; the hollows also see less light
		vec2 q = UV * uvm * vec2(1.0, .38) / .34 + mid * .05; vec2 r = mat2(vec2(.8, .6), vec2(-.6, .8)) * UV * uvm * vec2(1.0, .5) / .17 + .37; float h = texture(stains, q).b; float g = texture(stains, r).b;
		n += crease * (3.2 * vec2(h - texture(stains, q + vec2(.05, 0.0)).b, h - texture(stains, q + vec2(0.0, .05)).b) + 1.5 * vec2(g - texture(stains, r + vec2(.05, 0.0)).b, g - texture(stains, r + vec2(0.0, .05)).b));
		ALBEDO *= 1.0 - crease * .20 * smoothstep(.62, .30, h * .65 + g * .35);
	}
	NORMAL_MAP = vec3(n * .5 + .5, 1.0);
}
