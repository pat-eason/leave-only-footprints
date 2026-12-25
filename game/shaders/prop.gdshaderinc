// Every loose object in a house. The scanned (or painted) surface, fine grain nobody can scan at this size, grime in the hollows,
// the window reflected in whatever sheen is left, and the dust of all the years since: thickest on what faces up, caught in the relief,
// pale at a low angle, and it stays on the object when the object is moved.
uniform sampler2D alb_t : source_color, filter_linear_mipmap_anisotropic, repeat_enable, hint_default_white;
uniform sampler2D nor_t : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D orm_t : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D det_n : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D masks : hint_default_white, filter_linear_mipmap, repeat_enable;
uniform vec4 col : source_color = vec4(1.0);
uniform vec2 uv_s = vec2(1.0);
uniform float rough = 1.0;
uniform float metal = 0.0;
uniform float metal_tex = 0.0;   // 1: blue channel is metal
uniform float ao_tex = 0.0;      // 1: red channel is occlusion
uniform float vc = 0.0;
uniform float relief = 1.35;     // scans are photographed flat and shrunk to 2K; this gives back what that lost
uniform float det = 0.35;        // strength of the grain
uniform float det_s = 3.0;       // grain tiles per metre
uniform int kind = 0;            // 0 scanned, 1 painted card/leather/cloth board, 2 page edges, 3 glaze and enamel, 4 bare metal
uniform float iron = 1.0;        // glaze over iron rusts where it chips; over clay it does not
uniform float hold = 1.0;        // how much of its dust a stuff shows: cloth takes it in, varnish wears it
uniform float scissor = 0.0;
uniform vec3 powder : source_color = vec3(0.425, 0.405, 0.365);
uniform sampler2D hgt_t : hint_default_white, filter_linear_mipmap, repeat_enable;
uniform vec2 lohi = vec2(0.0, 1.0);
uniform float deep = 0.0;        // metres of real relief in the height map, 0 none
#include "res://shaders/relief.gdshaderinc"
global uniform float water_y;
global uniform float flood_top;
uniform float sunned = 0.0;     // printed plastic and card left in daylight: dyes go first, whites yellow
uniform float win_e = 2.0;    // radiance of the overcast sky the house was lit with
instance uniform vec4 rest : instance_index(4) = vec4(0.0, 1.0, 0.0, 9.0);      // which way was up while the dust fell (mesh space), height of the origin above the floor
instance uniform vec2 years : instance_index(5) = vec2(0.0, 0.0);               // how much dust, and a number of its own
instance uniform vec4 pane : instance_index(6) = vec4(0.0);                      // middle of the window it faces, half its width
instance uniform vec4 pane_n : instance_index(7) = vec4(0.0);                    // xz of its inward normal, half its height, how bright (0 none)
#include "res://shaders/open_air.gdshaderinc"
varying vec3 lp; varying vec3 ln; varying vec3 wp; varying flat vec3 up_v; varying flat vec3 ax; varying flat vec3 ay;
void vertex() {
	vec3 sc = vec3(length(MODEL_MATRIX[0].xyz), length(MODEL_MATRIX[1].xyz), length(MODEL_MATRIX[2].xyz)); lp = VERTEX * sc; ln = NORMAL; UV *= uv_s; wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	mat3 r = mat3(MODEL_MATRIX[0].xyz / sc.x, MODEL_MATRIX[1].xyz / sc.y, MODEL_MATRIX[2].xyz / sc.z); up_v = normalize(mat3(VIEW_MATRIX) * (r * rest.xyz));
	ax = normalize(abs(rest.y) < 0.9 ? cross(rest.xyz, vec3(0.0, 1.0, 0.0)) : cross(rest.xyz, vec3(1.0, 0.0, 0.0))); ay = cross(rest.xyz, ax);
}
#include "res://shaders/pane.gdshaderinc"
void fragment() {
	vec2 uv = UV; float low = 0.0; float near = relief_fade(length(VERTEX)); if (deep > 0.0 && relief_steps > 0 && near > 0.0) uv += dig(hgt_t, uv, 1.0, false, lohi, deep * near * uv_s.x, sight(VIEW, TANGENT, BINORMAL, NORMAL), low);
	vec4 t = texture(alb_t, uv) * vec4(col.rgb, 1.0); if (scissor > 0.0 && t.a < scissor) discard;
	vec3 orm = texture(orm_t, uv).rgb; vec3 c = t.rgb * mix(vec3(1.0), COLOR.rgb, vc); float ro = clamp(orm.g * rough, 0.04, 1.0); float me = metal * mix(1.0, orm.b, metal_tex); float ao = mix(1.0, orm.r, ao_tex) * (1.0 - 0.55 * smoothstep(0.5, 1.0, low));
	vec3 w = pow(abs(normalize(ln)), vec3(5.0)); w /= w.x + w.y + w.z; vec3 q = lp + years.y * vec3(3.1, 1.7, 2.3);
	vec3 dn = texture(det_n, q.zy * det_s).xyz * w.x + texture(det_n, q.xz * det_s).xyz * w.y + texture(det_n, q.xy * det_s).xyz * w.z; dn = dn * 2.0 - 1.0;
	vec4 m = texture(masks, q.zy * 0.9) * w.x + texture(masks, q.xz * 0.9) * w.y + texture(masks, q.xy * 0.9) * w.z; vec4 f = texture(masks, q.zy * 5.3) * w.x + texture(masks, q.xz * 5.3) * w.y + texture(masks, q.xy * 5.3) * w.z;
	vec3 tn = texture(nor_t, uv).xyz * 2.0 - 1.0; tn.xy *= relief; tn.z = sqrt(max(1.0 - dot(tn.xy, tn.xy), 0.04)); tn.xy += dn.xy * det; vec3 N = normalize(TANGENT * tn.x + BINORMAL * tn.y + NORMAL * tn.z);
	float uneven = (m.r - 0.5) * 0.30 + (f.g - 0.5) * 0.22;
	if (kind == 0) { ro = clamp(ro + uneven * 0.45, 0.05, 1.0); c *= 1.0 + uneven * 0.35; }
	else if (kind == 1) { float rub = smoothstep(0.56, 0.80, f.r * 0.6 + m.g * 0.5); float g = dot(c, vec3(0.3, 0.55, 0.15)); c = mix(c, vec3(g), 0.22) * (1.0 + uneven * 0.22); c = mix(c, vec3(g * 0.7 + 0.06) * vec3(1.05, 0.97, 0.84), rub * 0.10); c *= 1.0 - 0.12 * smoothstep(0.55, 0.85, m.b); ro = clamp(ro + rub * 0.25 + uneven * 0.5, 0.2, 1.0); }
	else if (kind == 2) { float l = texture(masks, vec2(lp.x * 0.7 + lp.z * 0.7, dot(lp, rest.xyz) * 42.0)).g; float edge = 1.0 - abs(dot(normalize(ln), rest.xyz)); c *= mix(1.0, 0.62 + 0.62 * l, edge); c = mix(c, c * vec3(0.70, 0.56, 0.38), smoothstep(0.48, 0.74, m.r) * 0.75); }
	else if (kind == 3) { float aged = clamp(years.x * 1.4, 0.0, 1.0);
		float craze = (1.0 - smoothstep(0.0, 0.07, f.a)) * aged; c *= 1.0 - craze * 0.28; float st = smoothstep(0.50, 0.78, m.r) * 0.55 + smoothstep(0.02, 0.0, abs(m.g - 0.55)) * 0.25; st *= aged; c *= mix(vec3(1.0), vec3(0.66, 0.50, 0.32), st); ro = clamp(ro + st * 0.35 + uneven * 0.2, 0.08, 1.0);
		// it chips where it gets knocked: rims, corners, feet. Found from how tightly the surface bends outward
		vec3 gn = normalize(NORMAL); vec3 px = dFdx(VERTEX); vec3 py = dFdy(VERTEX); float bend = max(dot(dFdx(gn), px) / max(dot(px, px), 1e-9), dot(dFdy(gn), py) / max(dot(py, py), 1e-9)); float knock = smoothstep(14.0, 70.0, bend) * iron * aged;
		vec4 g = texture(masks, q.zy * 2.17 + 0.31) * w.x + texture(masks, q.xz * 2.17 + 0.31) * w.y + texture(masks, q.xy * 2.17 + 0.31) * w.z; float cs = f.r * 0.45 + g.b * 0.34 + m.r * 0.23; float ct = mix(1.2, 0.60, knock); float chip = smoothstep(ct, ct + 0.012, cs); float halo = smoothstep(ct - 0.05, ct + 0.01, cs); c = mix(mix(c, c * vec3(0.74, 0.47, 0.28), halo * 0.75 * iron), mix(vec3(0.42, 0.36, 0.27), vec3(0.040, 0.024, 0.017), iron), chip); ro = mix(ro, 0.9, chip);
	} else if (kind == 4) { float ta = clamp(smoothstep(0.30, 0.66, m.r * 0.65 + f.g * 0.40) + (1.0 - ao) * 0.6, 0.0, 1.0) * mix(0.35, 1.0, clamp(years.x * 1.4, 0.0, 1.0)); c = mix(c, c * vec3(0.34, 0.27, 0.22), ta * 0.85); c = mix(c, vec3(0.10, 0.15, 0.11), smoothstep(0.66, 0.82, m.g * 0.6 + f.b * 0.4) * 0.5); ro = clamp(mix(ro, 0.78, ta) + uneven * 0.3, 0.12, 1.0); me *= 1.0 - ta * 0.45; }
	if (sunned > 0.0) { float g = dot(c, vec3(0.3, 0.55, 0.15)); c = mix(c, vec3(g * 0.85 + 0.045) * vec3(1.06, 1.0, 0.84), sunned * (0.8 + 0.4 * m.r)); ro = mix(ro, max(ro, 0.42), sunned); }
	float y0 = dot(c, vec3(0.2126, 0.7152, 0.0722)); if (kind == 0 && me < 0.5) { float up = smoothstep(0.06, 0.0, y0); c = mix(c, vec3(y0), 0.18 * up) * (1.0 + 0.75 * up) + vec3(0.0075, 0.0068, 0.0058) * up; }      // no varnish is as black as a scan of it
	c *= mix(0.62, 1.0, smoothstep(0.15, 0.95, ao));      // sixty years of hands and smoke in every hollow
	// grime rising from the floor, and old drips
	float h = dot(lp, rest.xyz) + rest.w; float foot = smoothstep(0.012 + 0.075 * m.r * (0.5 + f.g), 0.0, h) * years.x; c *= 1.0 - 0.48 * min(foot, 1.0);
	// dust
	vec3 Nd = normalize(mix(NORMAL, N, 0.38)); float upw = dot(Nd, up_v); float ndv = max(dot(N, VIEW), 0.0); vec2 g2 = vec2(dot(q, ax), dot(q, ay)); vec4 d1 = texture(masks, g2 * 0.62); vec4 d2 = texture(masks, g2 * 3.7);
	float lie = smoothstep(0.55, 0.96, upw); vec2 sw = vec2(g2.x * 0.8 + g2.y * 0.6, g2.y * 0.8 - g2.x * 0.6); float swipe = smoothstep(0.52, 0.76, texture(masks, sw * vec2(0.45, 2.1) + years.y).g) * smoothstep(0.45, 0.6, texture(masks, g2 * 0.31 + years.y).b); float tau = lie * (0.07 + 0.50 * smoothstep(0.28, 0.78, d1.r) + 0.12 * (d2.g - 0.5)) * (1.0 - 0.7 * swipe) + lie * (1.0 - ao) * 0.8 + 0.012 + 0.04 * smoothstep(-0.2, 0.6, upw) * f.g; tau = max(tau, 0.0) * years.x * hold;
	float dust = 1.0 - exp(-tau / max(ndv, 0.16)); float lint = smoothstep(0.80, 0.90, d2.b) * lie * years.x * hold * (hold < 0.9 ? 0.12 : 0.045);      // lint clings to cloth, much less to anything smooth
	c = mix(c, powder * (0.92 + 0.16 * d2.g), clamp(dust + lint, 0.0, 0.94)); float hide = 1.0 - exp(-tau * 2.2); ro = mix(ro, 1.0, hide); me *= 1.0 - dust;
	NORMAL = normalize(mix(N, NORMAL, hide * 0.35)); ALBEDO = c; ROUGHNESS = ro; METALLIC = me; SPECULAR = 0.5 * (1.0 - hide * 0.8); AO = ao; AO_LIGHT_AFFECT = 0.25;
	#include "res://shaders/wet.gdshaderinc"
	if (pane_n.w > 0.0) {
		vec3 Vw = (INV_VIEW_MATRIX * vec4(VIEW, 0.0)).xyz; vec3 Nw = (INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz; float nv = max(dot(Nw, Vw), 0.02); vec3 R = reflect(-Vw, Nw); float a = ro * ro;
		vec3 f0 = mix(vec3(0.08 * SPECULAR), c, me); vec4 r4 = ro * vec4(-1.0, -0.0275, -0.572, 0.022) + vec4(1.0, 0.0425, 1.04, -0.04); float a4 = min(r4.x * r4.x, exp2(-9.28 * nv)) * r4.x + r4.y; vec2 ab = vec2(-1.04, 1.04) * a4 + r4.zw;
		EMISSION = (f0 * ab.x + ab.y) * glint(wp, R, a) * pane_n.w * win_e * ao * vec3(0.93, 0.97, 1.0);
	}
	EMISSION += outdoors(ALBEDO, ln, (INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz);
}
