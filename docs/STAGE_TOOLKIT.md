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

## Props

```json
{"m": "ArmChair_01", "room": "library", "at": [13, 10.1], "rot": 0},
{"m": "wooden_bookshelf_worn", "room": "library", "wall": "e", "u": 12.2}
```

`wall` + `u` pushes something against a wall (n, s, e, w) at that coordinate and turns it to face the room. At `rot` 0 props face +z. `y` is height above the floor, `s` scale, `nc` no collision, `mat` or `tint` recolours. Anything under 20 cm tall can be stepped over.

Set `t` for things that do something: `pickup`, `note`, `examine` (add `gives` to hide a key in it), `look`, `seat`, `piano`, `lamp`, `station`, `safe`, `sluice`, `wood_ladder`, `dumbwaiter`, `art`, `light`, `poi`. Add `poi` to any prop to make it a photo subject. Ladder spots go in `ladders`; the outdoors goes in `grounds`.

Every location needs a way home: `{"t": "station", "station": "home", "hold": 1.0, "of": "van"}` beside a van. `of` names the model that lights up when someone looks at it.

Start from a real floor plan of the right period, then furnish each room for what it was used for before you age it. `tools/play.sh overlap` finds furniture inside furniture.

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
