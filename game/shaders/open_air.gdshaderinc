// The weather side of a door to the outside. x: which way out is along the door's own z (+1, -1, 0 = an inside door), y: how much sky it sees.
#include "res://shaders/sky_fill.gdshaderinc"
instance uniform vec2 open_air : instance_index(8) = vec2(0.0);
vec3 outdoors(vec3 c, vec3 ln, vec3 wn) { return c * sky_fill(normalize(wn)) * open_air.y * smoothstep(-0.05, 0.35, ln.z * open_air.x) * step(0.5, abs(open_air.x)); }
