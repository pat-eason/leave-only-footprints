class_name Looks
extends RefCounted
## What a person can look like: every choice in the wardrobe, its name, and the rules that turn any saved or received look into a whole one.
## A look keeps the first version's keys (sex, skin, hair, hair_col, outfit, tint) up to date, so an older copy of the game can still draw it, and weight and falls still read "outfit".
const HAIR := [["bald", "Shaved smooth"], ["crop", "Clipped to stubble"], ["short03", "Short, neat"], ["short02", "Short, tousled"], ["short01", "Curly, short"], ["short04", "Swept back"], ["afro01", "Afro"], ["bob02", "Chin-length bob"], ["bob01", "Bob with a long fringe"], ["ponytail01", "Ponytail"], ["braid01", "Braid"], ["long01", "Long, straight"]]
const HAIR_COL := [["Black", Color(.050, .042, .040)], ["Dark brown", Color(.130, .085, .062)], ["Brown", Color(.200, .148, .110)], ["Chestnut", Color(.260, .165, .112)], ["Auburn", Color(.300, .165, .105)], ["Copper", Color(.440, .250, .145)], ["Dark blond", Color(.400, .300, .185)], ["Blond", Color(.590, .460, .295)]]
const IRIS := [["Dark brown", Color(.24, .13, .07), Color(.13, .07, .045)], ["Brown", Color(.42, .24, .12), Color(.25, .145, .08)], ["Hazel", Color(.50, .33, .15), Color(.30, .31, .17)], ["Amber", Color(.62, .41, .17), Color(.45, .28, .12)], ["Green", Color(.41, .38, .23), Color(.26, .33, .26)], ["Blue-grey", Color(.42, .44, .42), Color(.27, .33, .37)], ["Blue", Color(.40, .47, .51), Color(.22, .31, .41)], ["Grey", Color(.50, .53, .53), Color(.36, .40, .42)]]
const BROWS := ["Straight", "Full", "Arched", "Thin", "Angled", "Bushy"]
const TOPS := [["jacket", "Field jacket"], ["sweater", "Fisherman's sweater"], ["shirt", "Work shirt"], ["stripe", "Striped shirt"], ["tee", "T-shirt"], ["polo", "Polo shirt"], ["overalls", "Dungarees"]]
const LEGS := [["jeans", "Jeans"], ["work", "Worn work denim"], ["wool", "Wool trousers"]]
const SHOES := {"boots": [["boots", "Laced work boots"], ["ankle", "Pull-on boots"]], "trainers": [["trainers", "Trainers"], ["shoes", "Leather shoes"]]}
const CLOTH := [["Charcoal", Color(.200, .205, .215)], ["Black", Color(.105, .105, .110)], ["Olive", Color(.275, .275, .215)], ["Forest", Color(.170, .235, .195)], ["Navy", Color(.130, .152, .205)], ["Slate blue", Color(.335, .378, .420)], ["Rust", Color(.390, .235, .170)], ["Oxblood", Color(.310, .130, .130)], ["Khaki", Color(.505, .445, .335)], ["Brown", Color(.300, .220, .165)], ["Oatmeal", Color(.650, .610, .535)], ["Grey", Color(.455, .460, .460)]]
const DENIM := [["Indigo", Color(.165, .195, .255)], ["Mid blue", Color(.290, .350, .420)], ["Washed", Color(.455, .505, .550)], ["Black", Color(.130, .130, .138)], ["Grey", Color(.330, .340, .350)], ["Tan", Color(.480, .400, .290)], ["Olive", Color(.300, .305, .225)], ["Brown", Color(.290, .220, .165)]]
const LEATHER := [["Tan", Color(.440, .275, .160)], ["Brown", Color(.270, .165, .105)], ["Dark brown", Color(.165, .110, .080)], ["Black", Color(.090, .085, .082)], ["Grey", Color(.330, .325, .315)], ["Oxblood", Color(.265, .115, .095)]]
const SLIDES := [["width", "Head width"], ["length", "Head length"], ["brow", "Brow"], ["eyes", "Eye size"], ["tilt", "Eye tilt"], ["lids", "Eyelids"], ["bridge", "Nose bridge"], ["nose", "Nose length"], ["nosewide", "Nose width"], ["cheekbone", "Cheekbones"], ["cheeks", "Cheeks"], ["mouth", "Mouth width"], ["lips", "Lips"], ["jaw", "Jaw"], ["chin", "Chin"], ["ears", "Ears"], ["age", "Lines"]]
## what goes naturally with each face: hair colours, eye colours, grey
const SUITS := {"male": [[[1, 2, 6, 3], [5, 6, 2, 1], 0.0], [[0], [0, 1], 0.0], [[0, 1], [0, 1], 0.0], [[0, 1], [0, 1, 2], 0.0], [[0, 1], [0, 1, 2], .12], [[2, 6, 1], [5, 6, 7], .85], [[0], [0], .5], [[0, 1], [0], .6]],
	"female": [[[3, 6, 5, 7, 2], [6, 4, 2, 5], 0.0], [[0], [0], 0.0], [[0, 1], [0, 1], 0.0], [[0, 1], [0, 1, 2], 0.0], [[0, 1], [1, 2, 0], .05], [[2, 6, 7], [5, 6, 4], .85], [[0], [0], .4], [[0, 1], [0], .55]]}
const DEFAULT := {"v": 2, "sex": "male", "face": 0, "tone": 0.0, "hs": "short02", "hc": 1, "grey": 0.0, "brow": 0, "browfill": 0.0, "iris": 1, "beard": 0.0, "build": 0.0, "muscle": 0.0, "height": 0.0, "sl": {}, "top": "jacket", "topc": 2, "legs": "jeans", "legc": 0, "shoe": 0, "shoec": 1, "cap": 0, "capc": 0, "dirt": 0.35}
static func ids(t: Array) -> Array: return t.map(func(q): return q[0])
static func names(t: Array) -> Array: return t.map(func(q): return q[1] if q[1] is String else q[0])
static func shoes(load_: Dictionary) -> Array: return SHOES["boots" if load_.get("feet", "boots") == "boots" else "trainers"]
static func lin(c: Color) -> Vector3: var l := c.srgb_to_linear(); return Vector3(l.r, l.g, l.b)
## Any look, from this version, an older save or another machine, made whole and safe: unknown things become ordinary ones, numbers are held in range.
static func fix(l: Dictionary) -> Dictionary:
	var o := DEFAULT.duplicate(true); o.sex = "female" if str(l.get("sex", "male")) == "female" else "male"
	if not l.has("v"): _from_first(l, o)
	else:
		for k in o:
			if k in ["sex", "sl", "v"] or not l.has(k): continue
			var x = l[k]
			if o[k] is String and x is String: o[k] = x
			elif not o[k] is String and (x is float or x is int): o[k] = int(x) if o[k] is int else float(x)
		if l.get("sl") is Dictionary: for q in SLIDES: if l.sl.get(q[0]) is float or l.sl.get(q[0]) is int: o.sl[q[0]] = clampf(float(l.sl[q[0]]), -1.0, 1.0)
	for q in [["face", 8], ["hc", HAIR_COL.size()], ["brow", BROWS.size()], ["iris", IRIS.size()], ["topc", CLOTH.size()], ["legc", DENIM.size()], ["shoe", 2], ["shoec", LEATHER.size()], ["cap", 2], ["capc", CLOTH.size()]]: o[q[0]] = clampi(o[q[0]], 0, q[1] - 1)
	for k in ["tone", "browfill", "build", "height"]: o[k] = _num(o[k], -1.0)
	for k in ["grey", "beard", "muscle", "dirt"]: o[k] = _num(o[k], 0.0)
	for q in [["hs", HAIR], ["top", TOPS], ["legs", LEGS]]: if not o[q[0]] in ids(q[1]): o[q[0]] = DEFAULT[q[0]]
	return _first(o)
static func _num(x: float, lo: float) -> float: return clampf(x, lo, 1.0) if is_finite(x) else 0.0
## the first version's five skins, three haircuts, three outfits and six tints, carried over to the nearest thing
static func _from_first(l: Dictionary, o: Dictionary) -> void:
	var n := func(k: String, d: int, m: int) -> int: var x = l.get(k, d); return posmod(int(x), m) if x is int or x is float else d
	var f: int = n.call("skin", 0, 5); var h: int = n.call("hair", 0, 3); var fem: bool = o.sex == "female"; o.face = [0, 1, 2, 5, 6][f] if not fem else [0, 1, 2, 5, 6][f]; o.hs = (["bob02", "bob01", "ponytail01"] if fem else ["short02", "short04", "short01"])[h]
	var c: int = n.call("hair_col", 1, 5); o.hc = [0, 2, 6, 4, 2][c]; o.grey = .85 if c == 4 else 0.0; o.iris = SUITS[o.sex][o.face][1][0]
	var of := str(l.get("outfit", "jacket")); o.top = {"jacket": "jacket", "sweater": "sweater", "workshirt": "shirt"}.get(of, "jacket"); o.topc = [2 if of == "jacket" else 4 if of == "workshirt" else 7, 3, 6, 5, 0, 8][n.call("tint", 0, 6)]; o.legs = "work" if o.top == "shirt" else "jeans"
static func _first(o: Dictionary) -> Dictionary:
	o.skin = [0, 1, 2, 1, 2, 3, 4, 2][o.face]; o.hair = 0 if o.hs in ["bald", "crop", "short02", "short03", "bob02"] else 1 if o.hs in ["short04", "bob01", "long01"] else 2; o.hair_col = 4 if o.grey > .5 else [0, 1, 1, 1, 3, 3, 2, 2][o.hc]
	o.outfit = {"jacket": "jacket", "sweater": "sweater", "overalls": "sweater"}.get(o.top, "workshirt"); o.tint = [4, 4, 0, 1, 3, 3, 2, 2, 5, 2, 5, 0][o.topc]; return o
## a believable stranger: colours and grey that go with the face, features near the middle, clothes that suit
static func surprise(sex := "") -> Dictionary:
	var o := DEFAULT.duplicate(true); var g := func(sd: float) -> float: return clampf(randfn(0.0, sd), -1.0, 1.0)
	o.sex = sex if sex else ["male", "female"].pick_random(); o.face = randi() % 8; var fem: bool = o.sex == "female"; var s: Array = SUITS[o.sex][o.face]
	for q in SLIDES: if q[0] != "age": o.sl[q[0]] = snappedf(g.call(.38), .05)
	o.sl.age = snappedf(g.call(.25), .05); o.tone = snappedf(g.call(.3), .05); o.hc = s[0].pick_random(); o.iris = s[1].pick_random(); o.grey = snappedf(clampf(s[2] + randf_range(-.2, .2), 0, 1), .05) if s[2] > 0.0 else 0.0; o.brow = ([0, 2, 3, 4] if fem else [0, 1, 4, 5]).pick_random(); o.browfill = snappedf(g.call(.4), .05)
	var hs := ["short04", "bob02", "bob01", "ponytail01", "ponytail01", "braid01", "long01"] if fem else ["bald", "crop", "short03", "short02", "short02", "short04", "short01"]; if o.face in [1, 6]: hs = ["afro01", "crop", "braid01", "ponytail01"] if fem else ["afro01", "crop", "bald", "short01"]
	if o.face == 3 and randf() < .4: hs = ["afro01"]
	o.hs = hs.pick_random(); o.beard = 0.0 if fem else [0.0, 0.15, .35, .6, .85].pick_random(); o.build = snappedf(g.call(.45), .05); o.muscle = snappedf(maxf(g.call(.35), 0.0), .05); o.height = snappedf(g.call(.45), .05)
	o.top = ids(TOPS).pick_random(); o.topc = randi() % CLOTH.size(); o.legs = ids(LEGS).pick_random(); o.legc = randi() % DENIM.size(); o.shoe = randi() % 2; o.shoec = randi() % LEATHER.size(); o.cap = int(randf() < .15); o.capc = randi() % CLOTH.size(); o.dirt = snappedf(randf_range(.1, .6), .05)
	return _first(o)
