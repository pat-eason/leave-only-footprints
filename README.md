# Leave Only Footprints

A first- or third-person exploration game about urban exploration, for one or two people. No combat and nothing hunting you: just an abandoned place, what you brought, and whoever came with you.

This is a prototype with one complete location, **The Ashby House** (a Queen Anne mansion in Vermont: four levels, 37 rooms to draw), and the garage where you pack for it.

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
| Run | hold Shift | click L3 to start, again to stop |
| Use what's in hand (photo, sketch, drink) | Left mouse | RT |
| Raise it (viewfinder, map close-up) | Right mouse | LT |
| Headlamp, flashlight, camera, map | L, F, 2, M | D-pad up, left, right, down |
| Pack wheel | hold Q | hold LB |
| Emote wheel | hold T | hold RB |
| First / third person | V | R3 |
| Field notes / pause | Tab / Esc | Back / Start |
| Turn over what you're holding, zoom | mouse, W/S or wheel | right stick, left stick |

Prompts on screen follow whichever you touched last.

**Heading home.** Walk back to the van and hold Interact. In co-op everyone has to be beside it.

**Light.** Rooms away from the windows are dark. Without a lamp you trip, and you can't draw or photograph.

**Moving things.** Walk into a chair, box or barrel and it gives way; lean on it for longer to shove it aside. Where you leave it is saved.

**Water.** You can wade in up to your shoulders and no further.

**You.** The lockers in the garage hold the wardrobe: eight faces with sliders, hair, clothes, boots and a cap.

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

runs scripted playthroughs without a window (doors, keys, crank, cellar, dumbwaiter, attic, padlock, lamp, rotten floors, co-op, saves, controller, solo gear, yard, third-person camera, van, furniture overlaps, lifted objects, acoustics, pushing, wading, walking). Three more need a window: `tools/play.sh map`, `garage` and `people`, each followed by a folder for its pictures. `TIER=medium RES=1920x1080 GI=1 tools/play.sh perf /tmp/lof` measures frame time.

```bash
python3 tools/stage_check.py ashby
```

checks a location's files and proves its rooms can be reached.

After changing a building or what stands in it, retrace its daylight with `tools/bake_light.sh ashby` (needs [Blender](https://www.blender.org) 5.3). Until you do, the game says the baked light is out of date and falls back to a rougher look.
