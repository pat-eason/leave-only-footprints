# Making a location

A location is three files in `game/stages/<id>/`. There is no scene to edit: the toolkit builds walls, trim, windows, doors, stairs, roof, decay, collisions and map from them.

| File | Holds |
|---|---|
| `<id>.stage.json` | The building: levels, rooms, openings, stairs, roofs, weak floors, water, light |
| `<id>.props.json` | What's in it: furniture, pickups, notes, ladders, grounds |
| `<id>.story.json` | Words: photo subjects and documents |

Units are metres and degrees. x is east, z is south (the front of the Ashby House), y is up.

## Quickest start

1. Copy `stages/ashby` to `stages/<id>`, rename the files and set `"id"`. Cut it down to two rooms.
2. Add the location to `STAGES` in `game/core/game.gd`.
3. Run `python3 tools/stage_check.py <id>` after every edit.
4. Look at it: `STAGE=<id> tools/shot.sh /tmp/shots name:x,y,z:tx,ty,tz` (eye, then target; add `:flash` for a torch).

The first load bakes bounce light (about 6 seconds) and caches it as `<id>.voxel.res`. It rebakes itself when the stage or props change. The cache isn't in git, so load each location once before exporting a build.

## Building

```json
"levels": [{"id": "first", "name": "Ground floor", "y": 0, "h": 3.3}],
"rooms":  [{"id": "library", "name": "Library", "level": "first", "rect": [10, 8, 16, 13], "style": "library", "core": true}],
"openings": [
  {"id": "d_library", "level": "first", "at": [10, 10.6], "w": 0.95, "h": 2.25, "door": "door_dark", "lock": "key_library"},
  {"type": "window", "level": "first", "at": [16, 10], "w": 1.1, "h": 1.7, "sill": 0.6, "broken": 0.2}
]
```

- **Rooms** use `rect` [x0, z0, x1, z1] or a `poly`. `core: true` means it counts towards finishing the plan. `minor` rooms are never drawn. `air` above 0.5 needs a respirator.
- **Openings** sit on the shared wall. `type` can be `window`, `arch`, `hatch`, `panel` (lift and hold) or `break`; with `door` it's a door. `ajar` is how far open it starts, in radians.
- **Locks:** `key_*` (someone gives that key), `code_*` with `code`, `bolt_*` with `bolt_room` (opens from that side only), `sealed`.
- **Styles** set wallpaper, floor, trim, wainscot, crown and `decay`.
- **Stairs:** `at` is the bottom, `dir` is the way you climb, plus `run` and `rise`. `missing: [from, to]` takes treads out.
- **Weak floors:** `{"id", "level", "rect", "cap"}`. `cap` in kg; a light person with a light pack is about 82.
- **Water:** `top`, `low` and `wade` heights. A `sluice` prop drains it.
- **Leaks:** `{"level", "at", "r", "k", "run"}`, where the water comes through a ceiling: `r` how wide, `k` how bad (0 to 1), `run` how far down the wall it got (m). Stains, mould, fallen plaster and a blackened floor underneath all follow. `"drip": true` keeps it dripping into a puddle. Put one wherever the roof, a tank, a flashing or a gutter has failed. Badly broken windows add their own.
- **Glass:** `broken` is the share of panes that are gone. The missing pieces land on the floor, the sill and the ground outside, and crunch underfoot.
- **Dry rot:** `rot` is a list of `{"level", "at": [x, height, z], "n": [x, y, z], "r"}`. `n` points out of the wall or floor it grows on.
- **Vermin:** `vermin` holds `mouse` and `rat` runs (`room`, `from`, `to`: two holes at the foot of one wall), `flies` per window in each named room, `spiders` as `[cellar spiders, house spiders]`, `damp` patches with `silverfish`, `woodlouse` and `beetle`, `bats` (`at`, `n`, and the `loop` one flies when woken), `moths`, and `strands` (doorways with cobwebs across them).
- **Porches:** `rect`, `dir` (the side with the steps), `step_at`, `step_w` and `roof` (0 for an open stoop). `posts` lists where each post stands; put two of them either side of the steps. Lattice, closed-in steps, railings and handrails follow from that.
- **Front boundary:** `fence` inside `grounds`. `at` and `rot` match the gate, `half` is from the middle of the gate to the middle of a pier, `runs` is how many bays of railing go each way. `down`, `gone` and `lean` name the bays that have suffered, counted out from the gate and negative on the left.

## Props

```json
{"m": "ArmChair_01", "room": "library", "at": [13, 10.1], "rot": 0},
{"m": "wooden_bookshelf_worn", "room": "library", "wall": "e", "u": 12.2}
```

`wall` + `u` pushes something against a wall (n, s, e, w) at that coordinate and turns it to face the room. At `rot` 0 props face +z. `y` is height above the floor, `s` scale, `nc` no collision, `mat` or `tint` recolours. Anything under 20 cm tall can be stepped over.

More keys: `dust` 0 to 1 is how much has settled on it (left out, the stage decides), `drop` removes a part of a library model by name, `gap` is the distance from the wall, `rx: 0` turns off the contact shadow of something flat on a wall.

Pictures and lettering are `{"t": "art", "aw", "ah", "text", "style"}`. `style` is `hand`, `copper`, `type`, `print` or `kid`; `ink` and `paper` are colours; `clear` writes straight onto the wall.

Set `t` for things that do something: `pickup`, `note`, `examine` (add `gives` to hide a key in it), `look`, `seat`, `piano`, `lamp`, `station`, `safe`, `sluice`, `wood_ladder`, `dumbwaiter`, `art`, `light`, `poi`. Add `poi` to any prop to make it a photo subject. Ladder spots go in `ladders`; the outdoors goes in `grounds`.

Every location needs a way home: `{"t": "station", "station": "home", "hold": 1.0, "of": "van"}` beside a van. `of` names the model that lights up when someone looks at it.

Start from a real floor plan of the right period, then furnish each room for what it was used for before you age it. `tools/play.sh overlap` finds furniture inside furniture.

## Light

Daylight is path traced and stored in `<id>.light.res`. After changing the building or moving anything that stays put, run:

```bash
tools/bake_light.sh <id> 160
```

Leave the stage alone until it finishes: the light belongs to the exact build it was traced from. If they don't match, the game warns that the baked light is out of date and uses a rougher look.

The light file keeps its own copy of every wall and beam. If you only change how a texture lies on them, there is no need to trace again. Run this in a window, not headless:

```bash
STAGE=<id> tools/play.sh lightfit /tmp/out
```

The `light` block sets the mood: `exposure`, `haze`, `sky`, `sun`, `fill` and `lift` for the shadows, `eye` and `eye_max` for how far the eye adapts, `sat` for colour.

## Making models

Each `tools/blender/build_*.py` writes one book of models to `game/assets/kit/`, listed in `game/toolkit/kit.gd`. A later book replaces a piece of the same name in an earlier one. After adding or changing models:

1. `python3 tools/blender/slim_glb.py <file.glb>` takes the pictures back out of the file. Godot has already extracted them beside it.
2. `tools/make_feet.sh` works out the shadow each model leaves where it touches the floor.
3. Retrace the light.

Name a material `own_…` if it brings its own colour, normal and roughness pictures. The game still adds dust, damp and window reflections to it. Work from photographs of the real thing, with real sizes and depth in the surface, and look at it in the room where it belongs, not only on its own.

`*.unwrap_cache` files hold Godot's atlas layout for the traced light. Keep them in git: without them every import lays the surfaces out again, and the light no longer fits.

## What the checker proves

`tools/stage_check.py` catches missing keys, duplicate ids, notes without text and photo subjects nobody placed. It then plays the lock-and-key graph as two people, one well-packed person and one person with nothing, and lists the core rooms each can't reach. It knows logic, not furniture: a wardrobe across a doorway needs a playthrough.

## Playthroughs

Add `game/tests/play/<name>.gd`:

```gdscript
static func run(t) -> void:
	await t.start("mill")
	t.check(await t.walk([[8, 4], [8, 1]]), "through the gate")
	await t.open("d_office")
	await t.use(t.thing("k_boiler").point())
	t.check(World.has_key("key_boiler"), "found the key")
```

Run it with `tools/play.sh <name> /tmp/out`, adding `--headless` for no window. `walk` reports what blocked it.
