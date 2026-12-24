shader_type canvas_item;
// The title picture, kept alive: mist crossing the yard, a lamp in the tower that should not be lit, film grain.
uniform sampler2D masks : repeat_enable, filter_linear_mipmap;
uniform vec2 lamp = vec2(0.5, 0.3);
uniform vec2 lamp_size = vec2(0.021, 0.058);
uniform float aspect = 1.78;
uniform float lit = 1.0;
float h(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
void fragment() {
	vec2 sway = vec2(sin(TIME * 0.09), cos(TIME * 0.07)) * 0.004; vec2 uv = (UV - 0.5) * (0.965 + 0.012 * sin(TIME * 0.05)) + 0.5 + sway; vec3 c = texture(TEXTURE, uv).rgb;
	float l = dot(c, vec3(0.3, 0.59, 0.11)); c = mix(vec3(l), c, 0.62) * vec3(0.50, 0.60, 0.74); c = pow(c, vec3(1.45)) * 1.15;
	float m = texture(masks, uv * vec2(0.55, 0.9) + vec2(TIME * 0.0052, 0.0)).r * 0.6 + texture(masks, uv * vec2(1.1, 1.9) - vec2(TIME * 0.0085, TIME * 0.001)).g * 0.4; float low = smoothstep(0.35, 0.95, uv.y); c = mix(c, vec3(0.20, 0.235, 0.27), clamp(smoothstep(0.35, 0.75, m) * (0.16 + 0.60 * low), 0.0, 0.75));
	float fl = (0.80 + 0.10 * sin(TIME * 7.3) * sin(TIME * 3.1) + 0.10 * sin(TIME * 1.7)) * lit; vec2 d = (uv - lamp); vec2 b = abs(d) / lamp_size; float pane = smoothstep(1.0, 0.7, max(b.x, b.y)); float glow = exp(-length(d * vec2(aspect, 1.0)) * 16.0); c += vec3(1.0, 0.56, 0.20) * (pane * 0.55 + glow * 0.30) * fl;
	vec2 v = UV - 0.5; c *= 1.0 - dot(v, v) * 1.05; c += (h(UV * 900.0 + fract(TIME) * 61.0) - 0.5) * 0.035; COLOR = vec4(c, 1.0);
}
