// A person's skin: photographed colour, pores and creases at their true size, more shine on nose and brow, lips, beard, shaved scalp.
// COLOR r = how open the spot is to light (nostrils, lip line, behind the ears). Masks: see tools/blender/build_character_textures.py
uniform sampler2D skin : source_color, filter_linear_mipmap_anisotropic;
uniform sampler2D mask_a : filter_linear_mipmap;
uniform sampler2D mask_b : filter_linear_mipmap;
uniform sampler2D pores : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D stubble : filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec3 tone = vec3(1.0);        // lighter or darker than the face came
uniform vec3 hair = vec3(.05, .035, .025);
uniform float beard = 0.0;
uniform float crop = 0.0;             // hair shaved to the scalp
uniform float under = 0.0;            // scalp darkened under longer hair
uniform float uvm = 1.2;              // metres per picture width
uniform float relief = 1.0;
uniform float dirt = 0.0;
uniform float match = 0.0;            // hands and arms: palms and wrists in the pictures are far paler than the face, so they are held to the cheek's own tone
float g(vec2 u) { return dot(texture(skin, u).rgb, vec3(.35, .45, .20)); }
#ifndef DEEP
varying float f0;
varying float thin;
#endif
void fragment() {
	vec3 c = texture(skin, UV).rgb; vec3 a = texture(mask_a, UV).rgb; vec3 b = texture(mask_b, UV).rgb; vec2 px = vec2(1.0 / 2048.0, 0.0);
	float h = dot(c, vec3(.35, .45, .20)); if (match > 0.0) { vec3 f = textureLod(skin, vec2(.894, .481), 5.0).rgb; vec3 r = c / max(f, vec3(.004)); c = f * mix(r, min(r, 1.15 + (r - 1.15) * .28), match); }
	vec2 crease = vec2(g(UV + px.xy) - h, g(UV + px.yx) - h) / max(h, .02);      // painted wrinkles and moles stand up a little
	vec3 p = texture(pores, UV * uvm / .020).rgb; vec2 n = (p.rg * 2.0 - 1.0) * .30 * (1.0 - a.r * .6); n += vec2(-crease.x, crease.y) * .85;
	float lips = a.r; c *= tone * vec3(.84, .765, .71) * mix(vec3(1.0), vec3(.68, .63, .60), smoothstep(.16, .55, c.r)); c = mix(c, c * vec3(1.03, .90, .88), a.b * .5 * (1.0 - .6 * b.b)); c *= mix(.90, 1.0, p.b);
	float dens = clamp(b.r * beard + b.g * crop, 0.0, 1.0); vec3 s = texture(stubble, UV * uvm / .030).rgb; float on = s.r * smoothstep(s.g - .05, s.g + .05, dens * (.72 + .56 * s.b) * 1.05); float s2 = texture(stubble, UV.yx * uvm / .023 + .37).r * smoothstep(.2, .9, dens);
	c = mix(c, c * mix(vec3(1.0), hair * 1.6 + vec3(.36, .37, .40), .75), smoothstep(0.0, .8, dens) * .62); c = mix(c, hair * .9, clamp(on * .85 + s2 * .5, 0.0, .92));
	c = mix(c, hair * .8, b.g * under * .80);
	float soot = dirt * smoothstep(.42, .75, texture(stubble, UV * uvm / .21).b) * .55; c = mix(c, c * vec3(.46, .42, .37), soot);
	float ao = COLOR.r; c *= mix(vec3(ao * .62 + .38) * vec3(1.0, .93, .90), vec3(1.0), smoothstep(.25, 1.0, ao));
	ALBEDO = c; AO = mix(.35, 1.0, ao); AO_LIGHT_AFFECT = .35;
	NORMAL_MAP = vec3(n * relief * .5 + .5, 1.0); NORMAL_MAP_DEPTH = 1.0;
	ROUGHNESS = clamp(mix(.58, .40, a.g) - lips * .16 + (1.0 - p.b) * .22 + dens * .10 + soot * .3, .28, .95); SPECULAR = mix(.42, .30, clamp(dens + (1.0 - ao), 0.0, 1.0)) * smoothstep(.10, .55, ao);
#ifdef DEEP
	SSS_STRENGTH = .16 * (1.0 - dens * .4); BACKLIGHT = vec3(.05, .012, .007) * b.b * tone;
#else
	f0 = .16 * SPECULAR * SPECULAR; thin = b.b;
#endif
}
#ifndef DEEP
// Medium and Low: no blurring pass over the whole screen. Red light creeps further past the edge of a shadow than green or blue, which is most of what the eye reads as skin.
void light() {
	float nl = dot(NORMAL, LIGHT); vec3 w = vec3(.115, .060, .042) + vec3(.10, .03, .02) * thin; vec3 L = ATTENUATION * LIGHT_COLOR; DIFFUSE_LIGHT += clamp((nl + w) / ((1.0 + w) * (1.0 + w)), 0.0, 1.0) * L / PI;
	if (nl > 0.0) {
		vec3 H = normalize(LIGHT + VIEW); float a = ROUGHNESS * ROUGHNESS; float a2 = a * a; float nh = clamp(dot(NORMAL, H), 0.0, 1.0); float nv = max(dot(NORMAL, VIEW), .001); float lh = clamp(dot(LIGHT, H), 0.0, 1.0);
		float q = nh * nh * (a2 - 1.0) + 1.0; float D = a2 / (PI * q * q); float G = .5 / mix(2.0 * nl * nv, nl + nv, a); float F = f0 + (1.0 - f0) * pow(1.0 - lh, 5.0) * clamp(50.0 * f0, 0.0, 1.0);
		SPECULAR_LIGHT += D * G * F * nl * L * SPECULAR_AMOUNT;
	}
}
#endif
