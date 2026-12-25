shader_type spatial;
render_mode cull_disabled;
// Small animals, moved entirely here. COLOR: r part/16 (0 body, 1-8 legs front to back left then right, 9 left wing, 10 right wing, 11 tail, 12 head), g how far along the part (0 at its joint), b its place in the stride (0.5 + half the phase).
// pose: x strides taken so far, y how hard it is running (0 still, 1 flat out), z wings (0 folded or still, 1 beating), w which way the hind end and head bend (turning, sniffing)
uniform sampler2D skin : source_color, filter_linear_mipmap_anisotropic;
uniform sampler2D relief : hint_normal, filter_linear_mipmap_anisotropic;
uniform sampler2D surf : filter_linear_mipmap_anisotropic;      // r how thin (light comes through ears and wings), g roughness
uniform vec3 joint[13];
uniform float insect = 0.0;       // legs row sideways instead of swinging under the body
uniform float beat = 10.0;        // wing beats a second
uniform float reach = 1.0;        // radians a wing travels each way
uniform float fuzz = 0.0;         // light caught in fur at the edges
instance uniform vec4 pose : instance_index(0) = vec4(0.0);
mat3 rx(float a) { float s = sin(a); float c = cos(a); return mat3(vec3(1.0, 0.0, 0.0), vec3(0.0, c, s), vec3(0.0, -s, c)); }
mat3 ry(float a) { float s = sin(a); float c = cos(a); return mat3(vec3(c, 0.0, -s), vec3(0.0, 1.0, 0.0), vec3(s, 0.0, c)); }
mat3 rz(float a) { float s = sin(a); float c = cos(a); return mat3(vec3(c, s, 0.0), vec3(-s, c, 0.0), vec3(0.0, 0.0, 1.0)); }
void vertex() {
	int part = int(COLOR.r * 16.0 + 0.5); float w = COLOR.g; float soft = smoothstep(0.0, 0.18, w); vec3 j = joint[clamp(part, 0, 12)]; vec3 d = VERTEX - j; vec3 n = NORMAL; vec3 t = TANGENT;
	if (part >= 1 && part <= 8) {
		float a = (pose.x + COLOR.b * 2.0 - 1.0) * TAU; float sw = sin(a) * pose.y; float up = max(cos(a), 0.0) * pose.y; float left = j.x < 0.0 ? -1.0 : 1.0; mat3 m;
		if (insect > 0.5) m = ry(sw * 0.42 * left * soft) * rz(up * 0.22 * left * soft); else m = rx(sw * 0.75 * soft);
		d = m * d; n = m * n; t = m * t; if (insect < 0.5) d.y += up * 0.16 * length(VERTEX - j) * w;
	} else if (part == 9 || part == 10) {
		float s = part == 9 ? -1.0 : 1.0; float a = sin((TIME * beat + pose.x) * TAU); mat3 m = rz(s * a * reach * pose.z * soft) * rz(s * -0.35 * reach * pose.z * w * cos((TIME * beat + pose.x) * TAU)); d = m * d; n = m * n; t = m * t;
	} else if (part == 11) {
		float a = pose.w * 0.9 * w + pose.y * sin(pose.x * TAU - w * 4.0) * 0.16 * w + 0.05 * sin(TIME * 0.9 + w * 3.0) * w * (1.0 - pose.y); mat3 m = ry(a); d = m * d; n = m * n; t = m * t;
	} else if (part == 12) {
		float idle = (1.0 - pose.y) * (0.05 * sin(TIME * 2.1) * sin(TIME * 0.7) + 0.012 * sin(TIME * 31.0) * step(0.0, sin(TIME * 1.3))); mat3 m = ry(-pose.w * 0.7 * soft) * rx(idle * soft); d = m * d; n = m * n; t = m * t;
	}
	VERTEX = j + d; VERTEX.y += pose.y * 0.04 * abs(sin(pose.x * TAU)) * max(joint[1].y, 0.0); NORMAL = normalize(n); TANGENT = normalize(t);
}
void fragment() {
	vec4 c = texture(skin, UV); ALBEDO = c.rgb; ALPHA = c.a; ALPHA_SCISSOR_THRESHOLD = 0.4; NORMAL_MAP = texture(relief, UV).rgb; vec4 o = texture(surf, UV); ROUGHNESS = o.g; BACKLIGHT = c.rgb * o.r * 0.7; SPECULAR = 0.4; RIM = fuzz * (1.0 - o.r) * 0.6; RIM_TINT = 0.7; if (!FRONT_FACING) NORMAL = -NORMAL;
}
