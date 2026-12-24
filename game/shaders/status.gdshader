shader_type canvas_item;
// How the body feels: worn out drains the color and closes in black, hurt closes in red with the pulse.
uniform sampler2D screen : hint_screen_texture, filter_linear, repeat_disable;
uniform float tired = 0.0;
uniform float hurt = 0.0;
uniform float beat = 0.0;
void fragment() {
	vec3 c = texture(screen, SCREEN_UV).rgb;
	float g = dot(c, vec3(0.299, 0.587, 0.114));
	c = mix(c, vec3(g), tired * 0.92);
	vec2 q = (UV - 0.5) * vec2(1.0, 0.92);
	float r = length(q) * 1.414;
	float black = smoothstep(mix(1.05, 0.28, tired), mix(1.45, 0.98, tired), r) * tired;
	c *= 1.0 - 0.97 * black;
	float edge = smoothstep(mix(1.0, 0.42, hurt) - 0.10 * beat * hurt, 1.04, r);
	float red = edge * hurt * (0.62 + 0.38 * beat);
	c = mix(c, vec3(0.42, 0.012, 0.008) * (0.35 + g), clamp(red, 0.0, 0.95));
	COLOR = vec4(c, 1.0);
}
