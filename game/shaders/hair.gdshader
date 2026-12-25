shader_type spatial;
render_mode cull_disabled;
// Hair, brows and lashes. The strands' light and dark come from the picture, the colour from the player.
// COLOR r = openness to light, g = distance off the scalp, b = height above the hat line, a = above the line a fringe is cut to. Edges are dithered and smoothed over frames, the inside is solid.
uniform sampler2D strands : filter_linear_mipmap_anisotropic;
uniform vec3 col = vec3(.08, .05, .03);
uniform vec3 col_grey = vec3(.42, .40, .36);
uniform float grey = 0.0;
uniform float shine = 1.0;
uniform float solid = .62;            // alpha at which a strand is fully there
uniform float fill = 1.0;             // thicker or thinner brows
uniform float hat = 0.0;              // 0 none, else how far above the hat line the hair still shows, metres
varying vec3 along;      // which way the strands run
varying float slip;
varying float open;
varying vec3 tone;
float h(float n) { return fract(sin(n * 91.345) * 47453.5453); }
void fragment() {
	vec4 t = texture(strands, UV); float a = smoothstep(.10, solid, t.a * fill);
	if (hat > 0.0 && COLOR.b > .5 + hat * 5.0) discard;
	a *= smoothstep(-.10, .04, COLOR.a - .5 + (t.r - .45) * .5);
	vec3 c = mix(col, col_grey, clamp(grey * (.62 + .76 * t.r), 0.0, 1.0));      // the light strands go grey first
	float l = mix(1.0, t.r * 2.0, 1.0 - .45 * grey); float ao = COLOR.r; c *= mix(mix(.42, .66, grey), 1.0, smoothstep(.0, .75, ao)) * (.42 + .62 * l); c *= mix(.72, 1.06, COLOR.g);
	c += vec3(.0105, .0100, .0095) * l * smoothstep(.1, .8, ao) * (1.0 - grey);      // even black hair gives a little back, or it reads as a hole in a dim room
	ALBEDO = c; ALPHA = a; ALPHA_HASH_SCALE = 1.0; AO = mix(.35, 1.0, ao); AO_LIGHT_AFFECT = .5;
	// locks: neighbours differ a little in colour and in where their sheen sits
	float k = UV.x * 90.0; float n0 = h(floor(k)); float n1 = h(floor(k) + 1.0); float lock = mix(n0, n1, smoothstep(0.0, 1.0, fract(k))); float fine = h(floor(UV.x * 620.0));
	c *= mix(1.0, .74 + .36 * lock + .20 * fine, min(shine, 1.0) * .9); ALBEDO = c;
	along = normalize(BINORMAL); slip = (lock - .5) * .30 + (fine - .5) * .16 + (t.r - .5) * .22; open = smoothstep(.10, .75, ao) * mix(.35, 1.15, clamp(t.r * 1.5, 0.0, 1.0)); tone = clamp(c * 3.2 / max(max(c.r, max(c.g, c.b)) * 3.2, .35), 0.0, 1.0);
	ROUGHNESS = .78; SPECULAR = .18 * shine * ao;
	NORMAL_MAP = vec3(.5 + (t.r - .5) * .55 * shine, .5, 1.0); BACKLIGHT = c * .35 * shine * (1.0 - .6 * ao);
}
// A strand is a glassy tube: a narrow white glint off its near side, and a wider one, coloured by the hair, that has been through it and back.
void light() {
	float nl = dot(NORMAL, LIGHT); vec3 L = ATTENUATION * LIGHT_COLOR; DIFFUSE_LIGHT += clamp((nl + .30) / 1.69, 0.0, 1.0) * L / PI;
	DIFFUSE_LIGHT += BACKLIGHT * clamp(-nl, 0.0, 1.0) * L / PI;
	if (shine > 0.2) {
		vec3 H = normalize(LIGHT + VIEW); float a = dot(normalize(along + NORMAL * (slip - .10)), H); float b = dot(normalize(along + NORMAL * (slip + .14)), H); float face = smoothstep(-.15, .35, nl);
		SPECULAR_LIGHT += (vec3(.013) * pow(max(1.0 - a * a, 0.0), 45.0) + tone * .017 * pow(max(1.0 - b * b, 0.0), 9.0)) * open * shine * face * L;
	}
}
