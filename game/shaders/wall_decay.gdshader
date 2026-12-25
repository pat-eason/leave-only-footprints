shader_type spatial;
// Layered wall/ceiling: finish -> plaster -> lath, broken by tileable masks. UV is in metres; COLOR.g = height fraction.
uniform sampler2D top_d : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D top_n : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D top_r : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D under_d : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D under_n : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D masks : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec3 tint : source_color = vec3(1.0);
uniform vec3 under_tint : source_color = vec3(1.0);
uniform float top_scale = 0.5;
uniform float under_scale = 0.5;
uniform float decay : hint_range(0.0, 1.0) = 0.5;
uniform float lath_amt : hint_range(0.0, 1.0) = 0.5;
uniform float damp : hint_range(0.0, 1.0) = 0.4;
uniform float top_rough = 0.85;
uniform vec2 seed = vec2(0.0);
uniform float is_ceiling = 0.0;
uniform float top_gain = 1.0;    // the scans come in far darker than lime plaster or distemper is; Mats works this out from their average
uniform float under_gain = 1.0;
uniform float fade : hint_range(0.0, 1.0) = 0.4;   // a century of light: colour goes, value stays
#include "res://shaders/paper.gdshaderinc"
uniform sampler2D under_h : hint_default_white, filter_linear_mipmap, repeat_enable;
uniform vec2 lohi = vec2(0.65, 0.87);
#include "res://shaders/relief.gdshaderinc"
#include "res://shaders/leak.gdshaderinc"
varying vec3 wpos;
void vertex() { wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; }
float field(vec2 uv, float hf, float ko) {
	vec4 a = texture(masks, uv * 0.13 + seed);
	vec4 b = texture(masks, uv * 0.47 + seed.yx);
	float bias = mix(smoothstep(0.55, 1.0, hf) * 0.16 + smoothstep(0.22, 0.0, hf) * 0.13, 0.08, is_ceiling);
	return a.r * 0.62 + b.g * 0.26 + b.b * 0.05 + bias + ko;
}
// how far back from the finish the surface lies: plaster face 5 mm, its own roughness, lath 17 mm, the gaps between laths 26 mm
float back(vec2 uv, float hf, float tp, float tl, float ko) {
	float f = field(uv, hf, ko); float p = smoothstep(tp - 0.004, tp + 0.004, f); float l = smoothstep(tl - 0.004, tl + 0.004, f); float sv = fract(uv.y / 0.044);
	return mix(p * (0.004 + 0.0035 * (1.0 - clamp((texture(under_h, uv * under_scale).r - lohi.x) / (lohi.y - lohi.x), 0.0, 1.0))), 0.017 + 0.009 * (1.0 - smoothstep(0.0, 0.08, sv) * smoothstep(1.0, 0.84, sv)), l);
}
void fragment() {
	vec2 uv = UV; float hf = COLOR.g; vec4 sk = leaks > 0 ? soak(wpos, is_ceiling > 0.5 ? 1 : 0) : vec4(0.0); float ko = sk.w * mix(0.10, 0.20, is_ceiling);
	float f = field(uv, hf, ko);
	float near = relief_fade(length(VERTEX)); float tp0 = mix(1.05, 0.40, decay);
	if (relief_steps > 0 && near > 0.0 && f > tp0 - 0.05) {      // whole paper has no depth worth looking for
		float tl0_ = mix(1.25, 0.60, decay * (0.4 + lath_amt * 0.6)) + (1.0 - lath_amt) * 0.25; float full = f > tl0_ - 0.06 ? 0.026 : 0.0078; vec3 v = sight(VIEW, TANGENT, BINORMAL, NORMAL); vec2 go = -v.xy / v.z * near; int n = max(int(mix(float(relief_steps), float(relief_steps) * 0.45, v.z)), 2); float s = full / float(n); float t = 0.0; float pt = 0.0; float pd = 0.0; float d = 0.0;
		for (int i = 0; i <= n; i++) { d = back(uv + go * t, hf, tp0, tl0_, ko); if (d <= t) break; pt = t; pd = d; t += s; }
		float a = pd - pt; float b = t - d; t = mix(pt, t, clamp(a / max(a + b, 1e-5), 0.0, 1.0)); uv += go * t; f = field(uv, hf, ko);
	}
	float e = 0.006;
	vec2 grad = vec2(field(uv + vec2(e, 0.0), hf, ko) - f, field(uv + vec2(0.0, e), hf, ko) - f) / e;
	float tp = mix(1.05, 0.40, decay), tl = mix(1.25, 0.60, decay * (0.4 + lath_amt * 0.6)) + (1.0 - lath_amt) * 0.25;
	float w = 0.006;
	float peel = smoothstep(tp - w, tp + w, f);
	float lath = smoothstep(tl - w, tl + w, f);
	vec3 tn = texture(top_n, uv * top_scale).rgb; vec3 un = texture(under_n, uv * under_scale).rgb;
	vec3 top = texture(top_d, uv * top_scale).rgb * tint; top = mix(vec3(dot(top, vec3(0.2126, 0.7152, 0.0722))), top, 1.0 - 0.5 * is_ceiling) * top_gain;
	float tl0 = dot(top, vec3(0.3, 0.55, 0.15)); top = mix(top, vec3(tl0 * 1.12, tl0 * 1.08, tl0) + 0.02, fade * mix(0.75, 1.25, texture(masks, uv * 0.21 + seed).b));
	if (print_amt > 0.0) top = printed(top, uv, fade, mix(0.55, 1.0, smoothstep(0.25, 0.6, texture(masks, uv * 0.8 + seed).g)));
	vec3 und = texture(under_d, uv * under_scale).rgb * under_tint; und = min(mix(vec3(dot(und, vec3(0.2126, 0.7152, 0.0722))), und, 0.35) * under_gain, vec3(0.78));
	vec4 m2 = texture(masks, uv * vec2(0.55, 0.07) + seed * 1.7);
	vec4 m3 = texture(masks, uv * 0.31 + seed * 2.3);
	vec4 fine = texture(masks, uv * 1.9);
	// hairline cracks in what is left of the plaster
	float crack = (1.0 - smoothstep(0.0, 0.10, texture(masks, uv * 0.36 + seed).a)) * smoothstep(0.25, 0.7, decay) * step(0.42, m3.r);
	// lath strips
	float sv = fract(uv.y / 0.044); float gap = smoothstep(0.0, 0.08, sv) * smoothstep(1.0, 0.84, sv);
	float row = floor(uv.y / 0.044); float grain = texture(masks, vec2(uv.x * 0.9 + row * 0.371, uv.y * 9.0)).g;
	vec3 lathc = mix(vec3(0.012, 0.010, 0.008), mix(vec3(0.16, 0.105, 0.065), vec3(0.33, 0.24, 0.16), grain), gap);
	vec3 col = mix(top, und, peel);
	col = mix(col, lathc, lath);
	// darkening just inside the broken edge = contact shadow, bright rim outside = curled paper
	float in_p = smoothstep(tp + 0.045, tp, f) * peel; float rim = smoothstep(tp - 0.007, tp - 0.002, f) * (1.0 - peel);
	float in_l = smoothstep(tl + 0.03, tl, f) * lath;
	// the paper hangs over the break: shade under it is deepest along its lower lip
	float lip = peel * (1.0 - smoothstep(tp - 0.004, tp + 0.004, field(uv - vec2(0.0, 0.007), hf, ko))); col *= 1.0 - 0.34 * in_p - 0.62 * in_l - 0.30 * lip; col = mix(col, vec3(0.60, 0.565, 0.49), rim * 0.55);
	col *= 1.0 - crack * 0.55 * (1.0 - lath);
	// water staining, soot and mould
	float stain = smoothstep(0.50, 0.78, m2.r + (mix(hf, 0.7, is_ceiling) - 0.6) * 0.22) * damp;
	float ring = smoothstep(0.02, 0.0, abs(m3.r - 0.60)) * damp * mix(0.35, 0.9, is_ceiling);
	col = mix(col, col * vec3(0.55, 0.41, 0.26), stain * 0.75); col = mix(col, col * vec3(0.45, 0.31, 0.18), ring * 0.7);
	col = water_mark(col, sk * (1.0 - 0.6 * lath), fine.r * 0.6 + texture(masks, uv * 7.0).g * 0.4);
	// mould: in what still gets wet, along the cold foot and head of an outside wall, and wherever the air stands still
	float still = smoothstep(0.50, 0.80, m3.g * 0.55 + m3.r * 0.45) * damp * 0.75 + (1.0 - is_ceiling) * damp * 0.55 * (smoothstep(0.20, 0.0, hf) + smoothstep(0.86, 1.0, hf)) * smoothstep(0.38, 0.62, m3.r);
	vec2 mo = mildew(uv, clamp(still + sk.x * (0.35 + 0.55 * m3.g), 0.0, 1.0) * (1.0 - lath)); col = mouldy(col, mo);
	col *= mix(1.0, 0.72 + 0.28 * fine.g, 0.6);
	float low = smoothstep(0.0, 0.16, hf + (fine.g - 0.5) * 0.07 + (m3.r - 0.5) * 0.06); float high = smoothstep(1.0, 0.90, hf + (m3.g - 0.5) * 0.08);
	col *= mix(mix(0.42, 1.0, low) * mix(0.66, 1.0, high), 1.0, is_ceiling);      // splash and scuff below, soot and cobweb above
	ALBEDO = col;
	vec3 nm = mix(mix(tn, un, peel), vec3(0.5, 0.5 + (sv - 0.5) * 0.35 * gap, 1.0), lath);
	float edge = smoothstep(0.018, 0.0, abs(f - tp)) * 0.95 + smoothstep(0.03, 0.0, abs(f - tl)) * 0.9;
	nm.xy += clamp(grad * edge * 0.16, vec2(-0.35), vec2(0.35)); NORMAL_MAP = nm; NORMAL_MAP_DEPTH = 1.0;
	ROUGHNESS = mix(mix(texture(top_r, uv * top_scale).g * top_rough, 0.94, peel), 0.9, lath) * mix(1.0, 0.72, max(stain, sk.y)); ROUGHNESS = mix(ROUGHNESS, 1.0, max(mo.x, sk.z * 0.6));
	SPECULAR = 0.35;
	AO = 1.0 - 0.35 * in_p - 0.6 * lath * (1.0 - gap); AO_LIGHT_AFFECT = 0.4;
}
