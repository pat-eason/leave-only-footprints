// Curtains. One picture of a flat length of cloth; the dye is the room's. What the window does to them is worked out here: the sky behind
// shines through one thickness, less through every further one, least where a fold turns side on. The sun does the same through BACKLIGHT.
// The mesh carries in its colours: r how open the fold is, g how much light its other layers let by, b crests and edges.
// The picture's third ORM channel is how thin the cloth has worn: 0 sound, 1 a hole.
uniform sampler2D alb_t : source_color, filter_linear_mipmap_anisotropic, repeat_enable, hint_default_white;
uniform sampler2D nor_t : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D orm_t : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D masks : hint_default_white, filter_linear_mipmap, repeat_enable;
uniform vec3 dye : source_color = vec3(1.0);
uniform vec3 thru : source_color = vec3(0.1);      // what one thickness lets through
uniform float pile = 0.0;                          // 1 velvet: light catches the tips of the pile at a grazing angle
uniform float win_e = 2.0;                         // radiance of the overcast sky, as in prop.gdshaderinc
instance uniform vec4 win = vec4(0.0);            // middle of its window, half the width
instance uniform vec4 win_n = vec4(0.0, 1.0, 1.0, 0.0);      // xz of the way into the room, half the height, how much of it is not boarded up
varying vec3 wp;
void vertex() { wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; }
// share of the sky that reaches a point close in front of the window
float sky_at(vec3 p, vec3 n) {
	vec3 v = p - win.xyz; float d = max(dot(v, n), 0.03); float a = dot(v, vec3(n.z, 0.0, -n.x)); float h = v.y;
	float fx = 0.5 * ((a + win.w) / length(vec2(a + win.w, d)) - (a - win.w) / length(vec2(a - win.w, d))); float fy = 0.5 * ((h + win_n.z) / length(vec2(h + win_n.z, d)) - (h - win_n.z) / length(vec2(h - win_n.z, d)));
	return clamp(fx, 0.0, 1.0) * clamp(fy, 0.0, 1.0) * mix(0.45, 1.0, smoothstep(-0.9, 0.7, h / max(win_n.z, 0.1)));      // less from the garden than from above
}
