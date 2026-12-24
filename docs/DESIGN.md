# Design

*Contains the whole story of the Ashby House.*

## The idea

You and a friend park outside somewhere nobody has lived for decades. You read the floors, find the way in, draw a map, take photographs, and work out what happened there. The only threats are the building and your own judgement.

## What the research said

I read the transcripts of 274 videos by The Proper People (536,000 words) and studied about 15 in full. Full counts are in `research/catalog_analysis.md`. What shaped the game:

| They talk about | Videos | So in the game |
|---|---|---|
| Staircases | 203 | The broken grand stair is the first thing you see inside, and you can't use it |
| Basements and tunnels | 123 | A flooded cellar you have to drain |
| Locked doors | 84 | Every lock opens with something found. Nothing is forced: their rule and ours |
| Mould, respirators | 79, 54 | Bad air tires you unless you brought a mask |
| Darkness | 54 | Rooms without windows really are dark, so lights are worth their weight |
| Crawling and squeezing | 46 | One space can only be crossed on your stomach |
| Dates, newspapers, calendars, letters | 59, 56 | How the story is told |
| Holes and rotten floors | 15, 12 | Weak bays you can see, hear and overload |

Urbex guides add the etiquette (take nothing, break nothing, go with someone) and the kit list the garage is built from.

From other games: Firewatch for a map as a thing in your hands; Dead Space for putting status on the character instead of the screen; Resident Evil and Silent Hill for turning objects over; PEAK and Lethal Company for weight and needing each other. The urbex games I found are nearly all horror. I found none pairing co-op with threat-free photography.

## Rules

**Weight.** You weigh 75 kg plus everything you carry. Weight drains stamina, slows you, and counts against floors. Each rotten bay has a limit. Every footstep tests it: running counts your load 1.6 times, crouching 0.6, crawling 0.45, and the joists near the edge hold more. Simply being on it counts too, at full weight, or 0.72 if you're flat on your stomach, and two people on one bay add together. Damage builds up, with creaks first, until it goes.

**Body.** No meters. Breathing, sway, slumping and a limp say how you are. As stamina runs out colour drains away and a black vignette closes in, both easing off as you recover. As health falls the edges redden and a heartbeat gets louder. Being knocked out never ends a session: a partner can help you up, or you wake at the car.

**Map.** One of you draws it, by standing in a room and sketching. You can write on it and pin photographs to it. It is saved, shared, and is how you finish a place: **drawing every core room unlocks the next location.**

**Photographs.** 28 subjects, listed as hints in the field notes and never shown while exploring. For completionists only.

**Light.** Daylight comes in at the windows and nowhere else. In the dark you stumble, and can't draw or photograph, so a lamp is worth its weight.

**Hands on things.** Anything you can use gets an outline and a button prompt beside it when you are near and roughly facing it. Lifting something brings it into your hands and the camera in with it. In third person the camera sits close behind the right shoulder, and the left trigger tightens it on whatever you hold.

**Leaving.** You go home by walking back to the van.

**Teamwork, and going alone.** Nothing needs two people if you pack for it, but gear is heavy.

| Obstacle | Two people | Alone |
|---|---|---|
| Attic hatch | A boost, then let the ladder down | House ladder from the linen room, or a 5.2 kg telescoping ladder |
| Sliding panel to the crawlspace | One holds it, one crawls and pins it | A wedge |
| Chalk in the cellar | One shines a light down through the hall grate | An LED panel left on the grate |
| Dumbwaiter | One rides, one hauls | Haul yourself, if your gear is 6.5 kg or less |

`tools/stage_check.py ashby` confirms this: with no gear at all, one person reaches 34 of 37 rooms.

## The Ashby House

Built 1889 by a woollen-mill owner in Harrow's End, Vermont.

In October 1918 **Thomas Ashby** deserted from Camp Devens during the influenza epidemic. His family told the town he had died, and buried an empty coffin. He lived in a hidden attic room until 14 September 1919, when he left by the coal door. He told his sister **Ruth** he would write when it was safe. She lit the tower lamp every night so he could find the house again, until 30 November 1988. The letter came two months after she died. It is on the foyer floor when you arrive, and it isn't yours to open until you have lit the lamp.

None of this is told to you outright. The grave has never sunk. The maid sets five plates for four people. The padlock code is a date.

**The way through:** back door → library key (Ruth's nightstand) → strongroom key (library desk) · crank handle (pantry) → drain the cellar → strongroom, chalk date · dumbwaiter → unbolt the service stair → jewellery box → Thomas's room · attic hatch → panel → crawlspace → hidden room · padlock 0914 → tower lamp → the letter.

## Where the house comes from

The layout follows published 1880s plans, mainly Designs 305 and 306 in *Shoppell's Modern Houses* (1887): a stair hall in the middle, parlor and library at the front, dining room beside the pantry, and a service wing at the back with its own stair. Sources are in `CREDITS.md`.

## Performance

Median frame time in five heavy spots, one player, M1 Pro, 1920×1080 output. Every tier except Ultra draws fewer pixels than that and upscales, so these are not native-1080p figures:

| Tier | Render scale | Frame | About |
|---|---|---|---|
| Low | 60% | 9–10 ms | 99–116 fps |
| Medium | 59% | 15–20 ms | 51–68 fps |
| High | 77% | 22–29 ms | 34–45 fps |
| Ultra | 100% | 32–71 ms | 14–31 fps |

The slowest 5% of frames in the foyer and kitchen took 26–28 ms on Medium and 38–40 ms on High. Split screen has not been measured since the lighting and foliage were rebuilt. An earlier version of this table was measured in a 1600×900 window by mistake, so the two can't be compared.

Ultra lights each window with a true rectangular light. The other tiers use a soft spot light instead, which is far cheaper.

Low turns off bounce light, volumetric fog and most scatter, and is the starting point for Switch 2.

## Not done yet

- **Harrow Woolen Mill**, the second location, is a locked entry on the corkboard.
- Internet play is by address. Console and Steam versions need their own invites; `core/net.gd` keeps the connection in one place for that.
- Handwriting uses fonts installed on the computer, so it looks different on Windows. Ship an open-licence font.
- Characters use stock motion with IK on top, and still look it. Climbing and dumbwaiter motion would benefit most from custom animation.
- Faces, hands and hair are the weakest models.
- Never tested with real people, on Windows, or over a real internet connection.
