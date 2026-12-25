// The print on the paper: rolls 21 inches wide, each hung a hair higher or lower than the last, with the seam showing.
uniform sampler2D print_t : hint_default_black, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec3 ink_a : source_color = vec3(0.5);
uniform vec3 ink_b : source_color = vec3(0.5);
uniform float print_amt : hint_range(0.0, 1.0) = 0.0;
vec3 printed(vec3 ground, vec2 uv, float fd, float wear) {
	float roll = floor(uv.x / 0.53); vec2 p = vec2(uv.x / 0.53, (uv.y + (fract(sin(roll * 12.99) * 437.5) - 0.5) * 0.012) / 0.53); vec3 k = texture(print_t, p).rgb; float l = dot(ground, vec3(0.3, 0.55, 0.15));
	vec3 a = mix(ink_a, vec3(dot(ink_a, vec3(0.3, 0.55, 0.15))), fd * 0.6) * (0.35 + l); vec3 b = mix(ink_b, vec3(dot(ink_b, vec3(0.3, 0.55, 0.15))), fd * 0.6) * (0.35 + l);
	vec3 c = mix(ground, a, k.r * 0.85); c = mix(c, b, k.g * 0.9); c *= 1.0 - k.b * 0.45;
	float sx = abs(fract(uv.x / 0.53 + 0.5) - 0.5) * 0.53; c = mix(ground, c, print_amt * wear); return c * (1.0 - smoothstep(0.0022, 0.0004, sx) * 0.38 * step(0.01, print_amt));
}
