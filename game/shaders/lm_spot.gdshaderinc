// Lets small instanced things borrow the traced light of the exact spot they lie on (floor) or hang on (wall).
// INSTANCE_CUSTOM = lightmap position under the origin (xy) and how it moves per metre (zw). Filled in by LightBake.
uniform float spot_on = 0.0;      // +1 / -1: handedness of the chart, 0: off
uniform float spot_wall = 0.0;
vec2 spot_uv(vec4 c, vec3 world, mat4 m) {
	vec3 d = world - m[3].xyz; vec2 q = spot_wall > 0.5 ? vec2(dot(d, normalize(m[0].xyz)), d.y) : d.xz; q.y *= spot_on;
	return c.xy + vec2(c.z * q.x - c.w * q.y, c.w * q.x + c.z * q.y);
}
