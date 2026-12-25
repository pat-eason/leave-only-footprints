shader_type spatial;
render_mode blend_premul_alpha, depth_draw_never, cull_disabled, shadows_disabled, ambient_light_disabled, fog_disabled;
// The broken edge of a sheet two millimetres thick, seen as a line: light runs along inside the glass and leaves by its edges, green with iron.
// UV: which way the line widens (in the pane, x along the wall, y up). UV2: x half its width in metres, y metres run along it. COLOR: a hairline (r 0) or an open edge (r 1), g number of its own.
#include "res://shaders/sky_fill.gdshaderinc"
instance uniform vec3 daylight : instance_index(0) = vec3(0.0);
varying float cover; varying vec3 wn; varying vec3 wp;
void vertex() {
	vec3 d = normalize(TANGENT * UV.x + BINORMAL * UV.y); vec4 vp = MODELVIEW_MATRIX * vec4(VERTEX, 1.0); float px = -vp.z / (PROJECTION_MATRIX[1][1] * VIEWPORT_SIZE.y * 0.5) * 0.5; float hw = max(UV2.x, px * 0.9);
	cover = clamp(UV2.x / hw, 0.0, 1.0); VERTEX += d * hw; wn = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz); wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}
void fragment() {
	float side = sign(dot(CAMERA_POSITION_WORLD - wp, wn)); float r = fract(sin(floor(UV2.y * 90.0) * 12.9898 + COLOR.g * 78.0) * 43758.5); float slow = 0.5 + 0.5 * sin(UV2.y * 37.0 + COLOR.g * 90.0) * sin(UV2.y * 13.0 + COLOR.g * 40.0); float hackle = mix(0.45, 1.5, r * r) * mix(0.10 + 0.95 * slow * slow, 0.45 + 0.75 * slow, COLOR.r);
	vec3 Ev = SKY_SIDE * daylight.x; vec3 green = vec3(0.50, 0.78, 0.64); float lit = side > 0.0 ? 0.34 : 0.50; float a = cover * mix(0.18 + 0.34 * slow, 0.90, COLOR.r);
	EMISSION = Ev * green * hackle * lit * a; ALBEDO = green * 0.35 * a; ALPHA = a; ROUGHNESS = 0.25; SPECULAR = 0.5;
}
