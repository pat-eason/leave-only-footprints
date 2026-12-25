shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_disabled, shadows_disabled, specular_disabled;
// Old silk, furred with dust. Each thread is a strip that turns to face the viewer and never gets thinner than a pixel: past that it fades instead.
// Silk scatters light forwards, so a web is all but gone with the light behind you and blazes with the light behind it.
// NORMAL: which way the thread runs. UV: x side, y along. UV2: x half its width, y how freely it can move. COLOR: r dust on it, g number of its own.
uniform vec4 stir_at[16]; uniform vec4 stir_by[16]; uniform int stirs = 0;      // the same gusts that push the motes, see DustAir
uniform sampler2D masks : hint_default_white, filter_linear_mipmap, repeat_enable;
varying float cover; varying float fur; varying vec2 run;
void vertex() {
	vec3 p = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; vec3 t = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz); float ph = COLOR.g * 40.0 + p.x * 2.0 + p.z * 1.6; float free = UV2.y;
	vec3 sway = vec3(sin(TIME * 0.53 + ph), 0.35 * sin(TIME * 0.41 + ph * 1.7), cos(TIME * 0.47 + ph * 1.3)) * 0.0035;
	for (int i = 0; i < stirs; i++) { vec3 d = p - stir_at[i].xyz; float k = 1.0 - smoothstep(0.1, stir_at[i].w * 2.6 + 0.3, length(d)); if (k > 0.0) sway += stir_by[i].xyz * k * (0.055 + 0.030 * sin(TIME * 7.0 + ph)); }
	float sl = length(sway); sway *= min(sl, 0.16) / max(sl, 1e-5); p += sway * free; p.y -= dot(sway.xz, sway.xz) * free * 1.6;
	vec3 to = CAMERA_POSITION_WORLD - p; float dist = max(length(to), 0.05); vec3 side = cross(t, to / dist); side /= max(length(side), 0.02); float px = dist / (PROJECTION_MATRIX[1][1] * VIEWPORT_SIZE.y); float hw = max(UV2.x, px * 0.85);
	cover = UV2.x / hw; p += side * UV.x * hw; VERTEX = (inverse(MODEL_MATRIX) * vec4(p, 1.0)).xyz; NORMAL = normalize((inverse(MODEL_MATRIX) * vec4(to, 0.0)).xyz); fur = COLOR.r; run = vec2(UV.x, UV.y);
}
void fragment() {
	float n = texture(masks, vec2(run.y * 9.0, fur * 3.0)).g; float edge = 1.0 - smoothstep(0.35 + 0.5 * n, 1.0, abs(run.x)); ALPHA = clamp(pow(cover, 1.15) * mix(0.40, 0.90, fur) * mix(edge, 0.8, step(cover, 0.9)) * mix(1.0, 0.65 + 0.6 * n, smoothstep(0.5, 0.95, cover)), 0.0, 0.92);
	ALBEDO = mix(vec3(0.42, 0.41, 0.38), vec3(0.235, 0.215, 0.185), fur); ROUGHNESS = 1.0; SPECULAR = 0.0; AO = 0.26; AO_LIGHT_AFFECT = 0.0;      // it hangs in the darkest corner, but is lit as if it were out in the room
}
void light() { float mu = dot(-VIEW, LIGHT); float g = 0.55; float hg = min((1.0 - g * g) / pow(1.0 + g * g - 2.0 * g * mu, 1.5), 2.6); DIFFUSE_LIGHT += LIGHT_COLOR * ATTENUATION * (0.10 + 0.34 * hg) / PI; }
