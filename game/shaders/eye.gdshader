shader_type spatial;
// One globe for white, iris and pupil. UV is flat across the front, 32 mm wide; the iris lies behind the clear cornea, so it shifts as you move round it.
uniform sampler2D iris : filter_linear_mipmap;
uniform sampler2D sclera : source_color, filter_linear_mipmap;
uniform vec3 inner : source_color = vec3(.36, .22, .10);
uniform vec3 outer : source_color = vec3(.20, .12, .06);
uniform float pupil = 2.15;           // mm, radius
uniform float shift = 0.0;            // yellowing and redness with age
const float R = 5.9;
void fragment() {
	vec2 p = (UV - .5) * 32.0; float r0 = length(p); vec3 v = vec3(dot(VIEW, TANGENT), dot(VIEW, BINORMAL), max(dot(VIEW, normalize(cross(TANGENT, BINORMAL)) * sign(dot(cross(TANGENT, BINORMAL), NORMAL))), .25));
	float inside = 1.0 - smoothstep(R - .5, R + .35, r0); vec2 q = p - v.xy / v.z / 1.376 * 2.3 * inside * (1.0 - .45 * smoothstep(0.0, R, r0)) * vec2(1.0, -1.0); float r = length(q);
	vec2 f = texture(iris, q / (R * 2.0) + .5).rg; float k = clamp((r - pupil) / (R - pupil), 0.0, 1.0);
	vec3 c = mix(inner, outer, smoothstep(.12, .62, k + (f.g - .5) * .5)); c *= .28 + .95 * f.r; c *= 1.0 - .30 * exp(-pow((k - .30) / .06, 2.0)) * f.g; c *= mix(1.0, .22, smoothstep(.70, 1.0, k));      // fibres, collarette, limbal ring
	c *= smoothstep(pupil - .22, pupil + .30, r + (f.g - .5) * .25) * .985 + .015; c *= mix(.45, 1.0, smoothstep(-R * 1.1, R * .4, p.y));      // the brow side of the iris lies in shadow
	vec3 s = texture(sclera, UV).rgb; s = mix(s, s * vec3(.98, .90, .76), shift); s *= vec3(.70, .655, .62); s *= 1.0 - .22 * smoothstep(R + 1.6, R, r0); s = mix(s, s * vec3(1.0, .74, .68), smoothstep(8.0, 13.0, abs(p.x)) * .55);
	float lim = smoothstep(R - .55, R + .55, r0); ALBEDO = mix(c, s, lim);
	ROUGHNESS = mix(.045, .13, lim); SPECULAR = mix(.42, .50, lim); SSS_STRENGTH = .10 * lim;
}
