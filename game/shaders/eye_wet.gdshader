shader_type spatial;
render_mode depth_draw_never;
// Laid over the eye along the lids. COLOR r = shade under the lid, g = the wet line, b = the pink inner corner
void fragment() {
	float w = COLOR.g; float k = COLOR.b; vec3 c = mix(vec3(.040, .016, .012), vec3(.46, .20, .16), clamp(k + w * .65, 0.0, 1.0));
	ALBEDO = c; ALPHA = clamp(COLOR.r * (.80 - .35 * w) + k * .75, 0.0, .95); ROUGHNESS = mix(.40, .20, max(w, k)); SPECULAR = mix(.12, .36, max(w, k));
}
