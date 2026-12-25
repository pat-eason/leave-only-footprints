class_name LightData
extends Resource
## A stage's traced daylight. Made by tools/bake_light.sh, read by LightBake.apply().
@export var sign := 0
@export var pages: Texture2DArray      # four layers a page: flat light, then its lean along y, z and x
@export var users := {}                # surface index -> [page, atlas rect]
@export var meshes := {}               # building surfaces, unwrapped
@export var points := PackedVector3Array()
@export var sh := PackedColorArray()
@export var tets := PackedInt32Array()
@export var bsp := PackedInt32Array()
@export var box := AABB()
