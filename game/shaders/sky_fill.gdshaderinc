// What the closed sky and the wet ground send a surface outdoors: the stage's own sky, summed over the half it faces. n in world space.
// Plants and roof coverings carry their own shade (how much sky each spot sees), which the engine's fill has no way to know.
const vec3 SKY_UP = vec3(1.12, 1.20, 1.36);
const vec3 SKY_SIDE = vec3(0.66, 0.69, 0.76);
const vec3 SKY_EARTH = vec3(0.115, 0.095, 0.070);
vec3 sky_fill(vec3 n) { return n.y > 0.0 ? mix(SKY_SIDE, SKY_UP, n.y) : mix(SKY_SIDE, SKY_EARTH, sqrt(-n.y)); }
