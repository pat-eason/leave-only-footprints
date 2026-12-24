shader_type spatial;
render_mode unshaded, blend_mix, depth_draw_never, depth_test_disabled, cull_back, shadows_disabled, fog_disabled;
stencil_mode write, compare_always, 1;
// invisible: only marks where the object is, so the rim can stay outside it
void fragment() { ALBEDO = vec3(0.0); ALPHA = 0.0; }
