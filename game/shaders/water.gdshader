shader_type spatial;
render_mode blend_mix, depth_draw_always, cull_disabled, ambient_light_disabled;
// Flood water: murky with depth, bends what is under it, mirrors the walls, and carries the waves of the simulation in Flood.
uniform sampler2D masks : hint_default_white, filter_linear_mipmap, repeat_enable;
uniform sampler2D waves : hint_default_black, filter_linear, repeat_disable;
uniform sampler2D screen_tex : hint_screen_texture, filter_linear_mipmap, repeat_disable;
uniform sampler2D depth_tex : hint_depth_texture, filter_nearest, repeat_disable;
uniform vec4 rect = vec4(0.0, 0.0, 16.0, 16.0);      // x, z, size
uniform float cell = 0.05;
uniform float live = 0.0;
uniform vec3 absorb = vec3(0.95, 1.12, 1.62);         // per metre, left alone: the mud has settled and what is left is tea-coloured and clear enough to see a floor through
uniform vec3 cloud = vec3(3.3, 3.8, 4.8);              // and where somebody has walked through it, a hand is gone at arm's length
uniform vec3 silt : source_color = vec3(0.245, 0.212, 0.155);
uniform float film_amt = 0.30;
varying vec3 wp;
float hgt(vec2 p) { return texture(waves, (p - rect.xy) / rect.zw).r * live; }
void vertex() { wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; float h = hgt(wp.xz); VERTEX.y += h; wp.y += h; }
float small_(vec2 p) { return texture(masks, p * 0.31 + TIME * vec2(0.008, 0.005)).g * 0.6 + texture(masks, p * 0.83 - TIME * vec2(0.006, 0.010)).g * 0.4; }
vec3 eye_at(vec2 uv, mat4 ip) { float d = texture(depth_tex, uv).r; vec4 u = ip * vec4(uv * 2.0 - 1.0, d, 1.0); return u.xyz / u.w; }
void fragment() {
	float e = cell; vec2 g = vec2(hgt(wp.xz + vec2(e, 0.0)) - hgt(wp.xz - vec2(e, 0.0)), hgt(wp.xz + vec2(0.0, e)) - hgt(wp.xz - vec2(0.0, e))) / (2.0 * e);
	float se = 0.05; float a = small_(wp.xz); g += vec2(small_(wp.xz + vec2(se, 0.0)) - a, small_(wp.xz + vec2(0.0, se)) - a) / se * 0.0035;
	vec3 n = normalize(vec3(-g.x, 1.0, -g.y)); vec3 vn = normalize((VIEW_MATRIX * vec4(n, 0.0)).xyz); vec3 up = normalize((VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz); bool under = !FRONT_FACING && dot(up, VIEW) < 0.0;
	// what lies below, shifted by the slope; anything in front of the surface is left alone
	vec3 flat_ = eye_at(SCREEN_UV, INV_PROJECTION_MATRIX); float th0 = max(0.0, VERTEX.z - flat_.z); vec2 bend = (vn - up).xy * clamp(th0, 0.0, 0.8) * 0.34 / max(-VERTEX.z, 0.4) ; vec2 uv = clamp(SCREEN_UV + bend * vec2(1.0, -1.0), vec2(0.002), vec2(0.998));
	vec3 bed = eye_at(uv, INV_PROJECTION_MATRIX); if (bed.z > VERTEX.z) { uv = SCREEN_UV; bed = flat_; }
	float len = distance(bed, VERTEX); float dep = max(0.0, wp.y - (INV_VIEW_MATRIX * vec4(bed, 1.0)).y); // silt stirred up by feet hangs in billows around where they went, wider than the path itself
	vec2 bw = wp.xz + (vec2(texture(masks, wp.xz * 0.23 + TIME * 0.004).r, texture(masks, wp.xz * 0.23 + 0.4 - TIME * 0.003).g) - 0.5) * 0.7; vec2 wu = (bw - rect.xy) / rect.zw; float wk = 0.0; for (int i = 0; i < 6; i++) { float q = float(i) * 1.047; wk += texture(waves, wu + vec2(cos(q), sin(q)) * (i % 2 == 0 ? 0.16 : 0.34) / rect.zw).b; }
	float stir = live * clamp(1.0 - wk / 6.0, 0.0, 1.0); stir = clamp(smoothstep(0.02, 0.75, stir) * (0.55 + 0.9 * texture(masks, bw * 0.6).g), 0.0, 1.0); float still = 0.06 + 0.08 * texture(masks, wp.xz * 0.11).r;
	float path = len * 0.75 + dep * 0.9; vec3 T = exp(-(absorb + cloud * stir) * path); float murk = 1.0 - exp(-path * (still + 3.4 * stir));
	float lap = (hgt(wp.xz + vec2(e, 0.0)) + hgt(wp.xz - vec2(e, 0.0)) + hgt(wp.xz + vec2(0.0, e)) + hgt(wp.xz - vec2(0.0, e)) - 4.0 * hgt(wp.xz)) / (e * e); float caus = clamp(1.0 - lap * 0.10 * smoothstep(0.0, 0.5, dep), 0.55, 2.2);
	vec3 below = textureLod(screen_tex, uv, clamp(len * 1.1, 0.0, 2.5)).rgb * caus;
	// dust and scum: a skin that parts where someone has waded and slowly closes again
	float skin = mix(1.0, texture(waves, (wp.xz - rect.xy) / rect.zw).b, live); vec2 dr = wp.xz + (vec2(texture(masks, wp.xz * 0.37).r, texture(masks, wp.xz * 0.37 + 0.5).g) - 0.5) * 0.5; float pat = texture(masks, dr * 0.13 + TIME * 0.0012 + g * 0.05).r * 0.20 + texture(masks, dr * vec2(0.52, 0.83) - TIME * 0.001).g * 0.36 + texture(masks, dr * 2.3).r * 0.28 + texture(masks, wp.xz * 9.0).g * 0.16; float shore = smoothstep(0.16, 0.0, th0);
	float film = smoothstep(0.550, 0.650, pat + (skin - 0.5) * 0.16 + shore * 0.12) * film_amt * smoothstep(0.02, 0.45, skin); film *= smoothstep(0.30, 0.72, texture(masks, wp.xz * 5.3).r * 0.6 + texture(masks, wp.xz * 21.0).g * 0.4);      // sheets that have torn, not smoke
	float grain = smoothstep(0.735, 0.77, texture(masks, wp.xz * 13.0 + g * 0.1).b * 0.6 + pat * 0.55) * 0.75 * smoothstep(0.05, 0.4, skin); film = max(film, grain); film = max(film, smoothstep(0.52, 0.60, shore * 0.6 + texture(masks, wp.xz * 3.7).g * 0.5) * 0.8 * step(0.001, th0));
	// bubbles: whitish rafts of them in the wake, drawn out into threads, gone in a couple of seconds
	float froth = texture(waves, (wp.xz - rect.xy) / rect.zw).a * live; if (froth > 0.01) { vec2 fp = wp.xz + g * 0.06; float cells = texture(masks, fp * 7.0).g * 0.55 + texture(masks, fp * 19.0).b * 0.45; froth = smoothstep(0.72 - 0.46 * froth, 0.84 - 0.32 * froth, cells) * smoothstep(0.01, 0.14, froth); }
	// mirror: march the reflected ray against the depth buffer
	float f = 0.02 + 0.98 * pow(1.0 - clamp(dot(vn, VIEW), 0.0, 1.0), 5.0); vec3 refl = vec3(0.0); float got = 0.0; vec2 last = SCREEN_UV; vec3 rd = reflect(-VIEW, normalize(mix(up, vn, 0.75)));
	if (!under && f > 0.025) {
		float t = 0.06; float st = 0.10; float jit = fract(52.9829189 * fract(dot(FRAGCOORD.xy, vec2(0.06711056, 0.00583715)))); t += st * jit;
		for (int i = 0; i < 22; i++) {
			vec3 p = VERTEX + rd * t; vec4 c = PROJECTION_MATRIX * vec4(p, 1.0); if (c.w <= 0.0) break; vec2 s = c.xy / c.w * 0.5 + 0.5; if (s.x < 0.0 || s.x > 1.0 || s.y < 0.0 || s.y > 1.0) break;
			last = s; float z = eye_at(s, INV_PROJECTION_MATRIX).z; if (z > p.z && z - p.z < st * 1.6 + 0.12) { vec2 ed = smoothstep(vec2(0.0), vec2(0.10), s) * smoothstep(vec2(1.0), vec2(0.90), s); got = ed.x * ed.y; refl = textureLod(screen_tex, s, 0.6).rgb; refl /= 1.0 + max(refl.r, max(refl.g, refl.b)) / 1.5; break; }
			st *= 1.20; t += st;
		}
	}
	// where the ray goes behind something or off the picture, a blurred guess from where it was last seen stands in, never a black hole
	if (!under && f > 0.025 && got < 0.98) { vec3 gs = textureLod(screen_tex, clamp(last, vec2(0.04), vec2(0.96)), 5.0).rgb * 0.8; gs /= 1.0 + max(gs.r, max(gs.g, gs.b)) / 1.5; refl = mix(gs, refl, got); got = 0.98; }
	float edge = smoothstep(0.0, 0.025, th0); vec3 body = silt * murk * (1.0 - 0.30 * stir);      // thick mud drinks some of the light it scatters
	ALBEDO = mix(body, vec3(0.085, 0.076, 0.058), film); EMISSION = mix(below * T, vec3(0.0), film * 0.85); EMISSION = mix(EMISSION, refl, f * got * (1.0 - film * 0.8)); EMISSION = mix(textureLod(screen_tex, SCREEN_UV, 0.0).rgb, EMISSION, edge);
	float men = smoothstep(0.022, 0.010, th0) * smoothstep(0.0, 0.004, th0); EMISSION *= 1.0 - 0.45 * men; ALBEDO = mix(ALBEDO, vec3(0.30, 0.275, 0.225), froth * 0.62); EMISSION *= 1.0 - froth * 0.55; ALBEDO *= edge; NORMAL = mix(vn, up, film * 0.5); ROUGHNESS = mix(0.035, 0.75, max(film, froth * 0.7)); SPECULAR = mix(0.5, 0.15, film) * (1.0 - got) * edge; ALPHA = 1.0;
}
// silt hangs in the water and throws a beam back from below the surface, whatever angle it comes in at
void light() {
	float nl = clamp(dot(NORMAL, LIGHT), 0.0, 1.0); vec3 in_ = LIGHT_COLOR * ATTENUATION; in_ /= 1.0 + max(in_.r, max(in_.g, in_.b)) / 2.6; float tl = 1.0 - (0.02 + 0.98 * pow(1.0 - nl, 5.0)); DIFFUSE_LIGHT += in_ * (0.10 + 0.90 * nl) * tl / PI;
	vec3 h = normalize(LIGHT + VIEW); float nh = clamp(dot(NORMAL, h), 0.0, 1.0); float a = max(ROUGHNESS * ROUGHNESS, 0.003); float d = nh * nh * (a * a - 1.0) + 1.0; float g = a * a / (PI * d * d);
	SPECULAR_LIGHT += ATTENUATION * LIGHT_COLOR * nl * min(g, 60.0) * (0.02 + 0.98 * pow(1.0 - clamp(dot(VIEW, h), 0.0, 1.0), 5.0)) * SPECULAR_AMOUNT * 0.5;
}
