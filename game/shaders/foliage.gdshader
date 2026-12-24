shader_type spatial;
render_mode cull_disabled, diffuse_burley;
// Leaf and grass cards: alpha-tested, lit through, moving a little. bend = how much the tips travel, by UV height (grass) or by world height (trees).
uniform sampler2D tex : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D masks : hint_default_white, filter_linear_mipmap, repeat_enable;
uniform vec3 tint : source_color = vec3(1.0);
uniform float sat = 0.62;
uniform float sway = 0.05;
uniform float ground = 0.0;       // 1 = rooted card: darker at the foot, pinned there
uniform float up = 0.0;           // bend normals toward the sky so a lawn shades as one surface
uniform float cut = 0.36;
varying vec3 hue;
float h1(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
void vertex() {
	vec3 o = MODEL_MATRIX[3].xyz; vec3 w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; float k = mix(1.0, 1.0 - UV.y, ground); float g = 0.6 + 0.4 * sin(TIME * 0.31 + o.x * 0.05);
	vec2 d = vec2(sin(TIME * 1.1 + w.x * 0.45 + w.z * 0.2), cos(TIME * 0.87 + w.z * 0.5)) + 0.4 * vec2(sin(TIME * 3.1 + w.x * 2.1), sin(TIME * 2.7 + w.z * 2.3)); w.xz += d * sway * k * g;
	VERTEX = (inverse(MODEL_MATRIX) * vec4(w, 1.0)).xyz; if (up > 0.0) NORMAL = normalize(mix(NORMAL, normalize((inverse(MODEL_MATRIX) * vec4(0.0, 1.0, 0.0, 0.0)).xyz), up));
	float r = h1(floor(o.xz * 3.0)); float r2 = h1(floor(o.zx * 3.0) + 5.0); hue = mix(vec3(0.82, 0.92, 0.78), vec3(1.14, 1.02, 0.76), r) * mix(0.78, 1.12, r2);
}
void fragment() {
	vec4 t = texture(tex, UV); vec3 c = t.rgb * tint * hue; float l = dot(c, vec3(0.3, 0.59, 0.11)); c = mix(vec3(l), c, sat);
	c *= mix(1.0, mix(0.28, 1.0, smoothstep(1.0, 0.45, UV.y)), ground);
	ALBEDO = c; vec2 rim = min(UV, 1.0 - UV); vec3 fn = normalize(cross(dFdx(VERTEX), dFdy(VERTEX))); float face = mix(smoothstep(0.12, 0.48, abs(dot(fn, normalize(VIEW)))), 1.0, ground); ALPHA = t.a * face * smoothstep(0.0, 0.03, min(rim.x, mix(rim.y, 1.0, step(0.5, UV.y)))); ALPHA_SCISSOR_THRESHOLD = cut; ROUGHNESS = 0.85; SPECULAR = 0.18; BACKLIGHT = c * 0.75; if (!FRONT_FACING) NORMAL = -NORMAL;
}
