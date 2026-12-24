# Leave Only Footprints

A first- or third-person exploration game about urban exploration, for one or two people. No combat and nothing hunting you: just an abandoned place, what you brought, and whoever came with you.

This is a prototype with one complete location, **The Ashby House** (a Queen Anne mansion in Vermont: four levels, 35 rooms), and the garage where you pack for it.

![Title](game/ui/title.jpg)

## Run it

Needs [Godot 4.8](https://godotengine.org). The first launch imports the assets and takes a few minutes.

```bash
godot --path game
```

| | Keyboard and mouse | Controller |
|---|---|---|
| Move / look | WASD / mouse | Left / right stick |
| Interact | E | X |
| Second action (wedge, plain text, pin a photo) | R | Y |
| Jump, climb, stand up | Space | A |
| Crouch / crawl | C / Z | B / hold B |
| Sprint | Shift | L3 |
| Use what's in hand (photo, sketch, drink) | Left mouse | RT |
| Raise it (viewfinder, map close-up) | Right mouse | LT |
| Headlamp, flashlight, camera, map | L, F, 2, M | D-pad up, left, right, down |
| Pack wheel | hold Q | hold LB |
| Emote wheel | hold T | hold RB |
| First / third person | V | R3 |
| Field notes / pause | Tab / Esc | Back / Start |

**Two players.** Split screen: "Two on this screen" (needs a controller). Online: one person hosts, the other joins by address or picks the game from the local network list. Over the internet the host has to forward UDP port 27611.

## Where things are

| | |
|---|---|
| `game/` | The Godot project |
| `game/stages/<id>/` | A location: three JSON files |
| `game/toolkit/` | Turns those files into a building |
| `docs/DESIGN.md` | What the game is and why |
| `docs/STAGE_TOOLKIT.md` | How to make the next location |
| `docs/CREDITS.md` | Every asset source and licence |
| `tools/` | Asset fetching, Blender scripts, tests |

## Tests

```bash
tools/playall.sh /tmp/lof
```

runs scripted playthroughs without a window (doors, keys, crank, cellar, dumbwaiter, attic, padlock, lamp, rotten floors, co-op, saves, controller, solo gear).

```bash
python3 tools/stage_check.py ashby
```

checks a location's files and proves its rooms can be reached.
