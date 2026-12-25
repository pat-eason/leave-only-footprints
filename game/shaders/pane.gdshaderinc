// the window an object faces (instance uniforms pane, pane_n), mirrored in it
float erf_(float x) { float a = abs(x); float t = 1.0 / (1.0 + 0.47047 * a); return sign(x) * (1.0 - (t * (0.3480242 + t * (-0.0958798 + t * 0.7478556))) * exp(-a * a)); }
// the pane as a soft-edged bright rectangle in the mirror direction; the rougher the surface, the wider and dimmer
float glint(vec3 p, vec3 r, float a) {
	vec3 d = pane.xyz - p; float L = length(d); if (L < 0.05) return 0.0; d /= L; vec3 n = vec3(pane_n.x, 0.0, pane_n.y); float face = -dot(d, n); if (face <= 0.02) return 0.0;
	vec3 rt = vec3(n.z, 0.0, -n.x); float z = dot(r, d); if (z <= 0.0) return 0.0; vec3 o = r / z - d; float s = 0.010 + 1.05 * a;
	float hw = pane.w * max(face, 0.15) / L; float hh = pane_n.z / L; vec3 sx = normalize(rt - d * dot(rt, d)); float x = dot(o, sx); float y = dot(o, cross(sx, d));
	return 0.25 * (erf_((x + hw) / s) - erf_((x - hw) / s)) * (erf_((y + hh) / s) - erf_((y - hh) / s)) * smoothstep(0.0, 0.25, z);
}
