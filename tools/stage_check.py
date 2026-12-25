#!/usr/bin/env python3
"""Stage validator. Usage: python3 tools/stage_check.py ashby [-v]
Reads the three stage files and (1) lints ids, keys, notes, photo subjects and models, then
(2) plays the lock-and-key graph from the spawn point for several parties, and reports any core room nobody can reach."""
import json, os, sys, collections
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "game")
sid = sys.argv[1]; V = "-v" in sys.argv; d = f"{ROOT}/stages/{sid}/{sid}."
S, P, T = (json.load(open(d + k + ".json")) for k in ("stage", "props", "story"))
errs, warns = [], []
rooms = {}
for r in S["rooms"]:
    q = r.get("rect"); poly = r.get("poly") or ([[q[0], q[1]], [q[2], q[1]], [q[2], q[3]], [q[0], q[3]]] if q else None)
    if not poly: errs.append(f"room {r['id']} has no rect or poly"); continue
    if r["id"] in rooms: errs.append(f"duplicate room {r['id']}")
    rooms[r["id"]] = {**r, "poly": poly}
levels = {l["id"]: l for l in S["levels"]}
def inside(poly, x, y):
    c = False; j = len(poly) - 1
    for i in range(len(poly)):
        (xi, yi), (xj, yj) = poly[i], poly[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi: c = not c
        j = i
    return c
def room_at(l, x, y): return next((k for k, r in rooms.items() if r["level"] == l and inside(r["poly"], x, y)), "outside")
def level_at(y): return min(levels.values(), key=lambda l: abs(l["y"] - y))["id"]
def sides(o):
    x, y = o["at"]; e = .35
    for a, b in (((x - e, y), (x + e, y)), ((x, y - e), (x, y + e))):
        p, q = room_at(o["level"], *a), room_at(o["level"], *b)
        if p != q: return p, q
    return None
# --- graph: (a, b, needs) with needs a function(party, have) -> bool; one-way
edges = []; keys_wanted = set()
def link(a, b, f, tag, back=None): edges.append((a, b, f, tag)); edges.append((b, a, back or f, tag))
free = lambda p, h: True
for o in S.get("openings", []):
    t = o.get("type", "door"); lk = o.get("lock", "")
    if t in ("window", "skip", "hatch", "transom"): continue
    s = sides(o)
    if not s: errs.append(f"opening {o.get('id', o['at'])} does not sit between two rooms"); continue
    a, b = s; tag = o.get("id", t)
    if t == "panel":
        out = o["out_room"]; inn = b if out == a else a; link(out, inn, lambda p, h: p["two"] or "wedge" in p["gear"], tag, free)
    elif lk == "": link(a, b, free, tag)
    elif lk == "sealed": pass
    elif lk.startswith("key_"): keys_wanted.add(lk); link(a, b, lambda p, h, k=lk: k in h, tag)
    elif lk.startswith("code_"): link(a, b, lambda p, h, k=lk: k in h, tag)
    elif lk.startswith("bolt_"):
        br = o["bolt_room"]
        if br not in (a, b): errs.append(f"{tag}: bolt_room {br} is not beside the door"); continue
        ot = b if br == a else a; link(br, ot, free, tag, lambda p, h, k=tag, r=br: ("at", r) in h)
D = {"n": (0, -1), "s": (0, 1), "e": (1, 0), "w": (-1, 0)}; order = list(levels)
for st in S.get("stairs", []):
    dx, dy = D[st["dir"]]; x, y = st["at"]; bot = room_at(st["level"], x - dx * .3, y - dy * .3)
    if bot == "outside": bot = room_at(st["level"], x + dx * .3, y + dy * .3)
    up = level_at(levels[st["level"]]["y"] + st["rise"]); top = room_at(up, x + dx * (st["run"] + .3), y + dy * (st["run"] + .3))
    if st.get("missing"): continue
    link(bot, top, free, "stairs " + st["level"])
for l in P.get("ladders", []):
    a, b = room_at(level_at(l["y0"]), *l["at"]), room_at(level_at(l["y1"]), *l["exit"])
    up = lambda p, h, l=l: "scope_ladder" in p["gear"] or (l.get("boost") and p["two"]) or "ladder_wood" in h
    link(a, b, up, l["id"], lambda p, h, l=l, u=up: u(p, h) or bool(l.get("fixed")) or (l.get("rope") and "rope" in p["gear"]))
pts = P.get("props", [])
for i in pts:
    if i.get("t") == "dumbwaiter":
        hs = [sides(next(o for o in S["openings"] if o.get("id") == h)) for h in i["hatch_ids"]]; hr = [next((r for r in s if not rooms[r].get("minor")), s[0]) for s in hs]
        for a in range(len(hr)):
            for b in range(a + 1, len(hr)): link(hr[a], hr[b], lambda p, h: p["two"] or p["kg"] <= 6.5, "dumbwaiter")
w = S.get("water"); wet = set()
if w: wet = {k for k, r in rooms.items() if levels[r["level"]]["y"] < w["wade"] and r["level"] == order[0]}
dry_side = {a for a, b, f, t in edges if b in wet and a not in wet and t.startswith("stairs")}
gives = collections.defaultdict(list)
for i in pts:
    k = i.get("key") or i.get("gives") or (i.get("id") if i.get("t") == "wood_ladder" else None)
    if k: gives[i["room"]].append(k)
sluice = next((i for i in pts if i.get("t") == "sluice"), None)
def play(p):
    seen = {"outside"}; have = set(); how = {}
    while True:
        n = (len(seen), len(have))
        for r in list(seen):
            have.update(gives.get(r, [])); have.add(("at", r))
        if sluice and sluice["room"] in seen and "crank_handle" in have: have.add("drained")
        if "drained" in have and wet & seen and (p["two"] or "panel_light" in p["gear"]): have.update(o["lock"] for o in S["openings"] if o.get("lock", "").startswith("code_"))
        for a, b, f, t in edges:
            if a in seen and b not in seen and f(p, have) and not (b in wet and "drained" not in have and t != "stairs " + order[0]): seen.add(b); how[b] = (a, t)
        if (len(seen), len(have)) == n: return seen, have, how
core = [k for k, r in rooms.items() if r.get("core")]
parties = {"two people, no special gear": dict(two=True, gear=set(), kg=8), "alone: wedge + LED panel, light pack": dict(two=False, gear={"wedge", "panel_light"}, kg=6.4), "alone: wedge + LED panel + telescoping ladder, heavy": dict(two=False, gear={"wedge", "panel_light", "scope_ladder"}, kg=14), "alone: nothing": dict(two=False, gear=set(), kg=4)}
res = {}
for n, p in parties.items():
    seen, have, how = play(p); miss = [r for r in core if r not in seen]; res[n] = miss
    print(f"{len(core) - len(miss):3d}/{len(core)} core rooms  {n}" + (f"   misses: {', '.join(miss)}" if miss else ""))
    if V and not miss: print("     " + "; ".join(f"{b} <- {a} ({t})" for b, (a, t) in how.items()))
if core and all(res.values()): errs.append("no party can finish the plan")
# --- lint
given = {k for v in gives.values() for k in v}
for k in keys_wanted - given: errs.append(f"nothing gives {k}")
ids = collections.Counter(i["id"] for i in pts if "id" in i)
errs += [f"duplicate id {k}" for k, n in ids.items() if n > 1]
notes, pois = T.get("notes", {}), T.get("pois", {})
for i in pts:
    if i.get("room") and i["room"] not in rooms: errs.append(f"{i.get('id', i.get('m'))} is in unknown room {i['room']}")
    if i.get("t") == "note" and i["id"] not in notes: errs.append(f"note {i['id']} has no text")
    if i.get("poi") and i["poi"] not in pois: errs.append(f"photo subject {i['poi']} has no entry in the story file")
    if i.get("room") and "at" in i and i["room"] in rooms and not inside(rooms[i["room"]]["poly"], *i["at"]): warns.append(f"{i.get('id', i.get('m', i.get('t')))} sits outside {i['room']} at {i['at']}")
placed = {i.get("poi") for i in pts} | {o.get("poi") for o in S.get("openings", [])} | {x.get("poi") for k in ("holes", "breasts", "stairs", "weak") for x in S.get(k, [])}
errs += [f"photo subject {k} is never placed" for k in pois if k not in placed and not (isinstance(pois[k], dict) and pois[k].get("auto"))]
warns += [f"note {k} is never placed" for k in notes if k not in ids]
print(f"{len(pts)} props, {len(pois)} photo subjects, {len(notes)} notes, {len(keys_wanted)} locks with keys")
for x in warns: print("warn ", x)
for x in errs: print("ERROR", x)
print("RESULT", sid, "FAIL" if errs else "PASS"); sys.exit(bool(errs))
