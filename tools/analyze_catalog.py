#!/usr/bin/env python3
"""Mines the downloaded catalog (transcripts + metadata) for what they explore and how."""
import re,glob,json,os,collections as C
R=os.path.join(os.path.dirname(os.path.abspath(__file__)),"..","research","catalog"); T={}
for f in glob.glob(R+"/subs/*.vtt"):
    out=[];t=0
    for l in open(f,errors="ignore"):
        m=re.match(r"(\d+):(\d+):(\d+)",l)
        if m and "-->" in l: t=int(m[1])*3600+int(m[2])*60+int(m[3]); continue
        l=re.sub(r"<[^>]+>","",l).strip()
        if not l or l.startswith(("WEBVTT","Kind:","Language:")): continue
        if not out or out[-1][1]!=l: out.append((t,l))
    T[os.path.basename(f).split(".")[0]]=out
V={l.split("\t")[0]:l.rstrip("\n").split("\t") for l in open(R+"/videos.tsv")}
kinds={"asylum / mental hospital":"asylum|mental|psychiatric|kirkbride|insane","hospital / lab / medical":"hospital|sanator|sanitar|laborator|research|clinic|morgue|medical","power plant":"power plant|powerhouse|hydroelectric|control room","factory / mill / steel / mine":"factory|mill|steel|mine|industrial|coaling|quarry|phosphate|furnace|foundry","mall / retail":"mall|store|dealership","prison":"prison|penitentiary|jail|detention","school / college / seminary":"school|college|seminary|academy","house / mansion / estate":"house|mansion|manor|chateau|castle|estate|lynnewood|penthouse|neighborhood","hotel / resort":"hotel|resort|retreat|golf","theater / arena / temple":"theater|auditorium|arena|temple|stadium|bowling|venue|dome","religious":"church|cathedral|convent|monastery|megachurch","theme / water park":"theme park|water park|six flags|dreamland|roller|zoo|ghost town|festival","military / bunker / tunnel":"military|bunker|navy|missile|radar|subway|tunnel|ammo|armory"}
print("## What they explore (titles)"); c=C.Counter()
for v in V.values():
    for k,p in kinds.items():
        if re.search(p,v[3].lower()): c[k]+=1; break
    else: c["vlog / other"]+=1
for k,n in c.most_common(): print(f"- {k}: {n}")
text={k:" ".join(l for _,l in v).lower() for k,v in T.items()}
W=sum(len(t.split()) for t in text.values()); print(f"\n{len(T)} transcripts, {W:,} words")
def count(title,terms):
    print("\n## "+title); r=[]
    for name,p in terms.items():
        n=sum(len(re.findall(p,t)) for t in text.values()); d=sum(bool(re.search(p,t)) for t in text.values()); r.append((d,n,name))
    for d,n,name in sorted(r,reverse=True): print(f"- {name}: {d} videos, {n} mentions")
count("Hazards and obstacles they talk about",{"soft / rotten / collapsing floor":r"floor(?:s)? (?:is|are|looks?|seems?|feels?) (?:\w+ )?(?:soft|rotten|sketchy|collaps|spongy|weak|bad)|soft floor|rotten floor|floor collaps|collapsed floor|fall through|spongy","hole in the floor":r"hole in the floor|holes in the floor|big hole","locked":r"\blocked\b","stuck door":r"door (?:is|'s) (?:stuck|jammed)|won't open|push (?:it|the door) open","ladder":r"\bladder","crawl / squeeze":r"\bcrawl|squeeze","climb":r"\bclimb","flooded / water":r"\bflooded|standing water|water in here","mold":r"\bmold","asbestos":r"asbestos","respirator / mask":r"respirator|\bmask","security / alarm / motion sensor":r"security|alarm|motion (?:sensor|detector)","basement / tunnel":r"basement|tunnel","attic":r"\battic","roof":r"\broof","pitch black / dark":r"pitch black|so dark|really dark|flashlight","careful":r"\bcareful","animals":r"\bbats?\b|raccoon|pigeon|\bbirds?\b|\bdeer\b"})
count("What catches their eye",{"paperwork / files / letters":r"paperwork|\bfiles\b|\bletters?\b|documents","dates / newspapers / calendars":r"newspaper|calendar|\bdated\b|magazine","peeling paint / plaster":r"peeling|paint chip|plaster","natural decay":r"decay","staircase":r"stair","fireplace":r"fireplace","chandelier / light fixtures":r"chandelier|light fixture|\bsconce","piano":r"\bpiano","photos / portraits":r"\bportrait|photograph|old photo|pictures of","safe / vault":r"\bsafe\b|\bvault","wheelchair / bed":r"wheelchair|\bbed(?:s)?\b","clock":r"\bclock","woodwork / molding / tile":r"woodwork|molding|crown|\btile|marble","graffiti / vandalism":r"graffiti|vandal","maps / blueprints":r"\bmap\b|blueprint|floor plan","lighting / shots":r"\bshot\b|\blighting|tripod|light paint","sunlight":r"sunlight|sun is|light (?:coming|shining) (?:in|through)"})
print("\n## Partner phrases (sample)"); rx=re.compile(r"(hold (?:the|this) (?:door|light|flashlight|ladder)|give me (?:a|your) (?:hand|boost)|boost (?:you|me)|shine (?:your|the|a) light|you go first|watch your (?:step|head)|stay (?:on|to|near) the|walk (?:on|along) the|step (?:on|where)|test the floor|hand me|pass me)")
seen=C.Counter(); ex=C.defaultdict(list)
for k,t in text.items():
    for m in rx.finditer(t): seen[m[1]]+=1; ex[m[1]].append((k,t[max(0,m.start()-70):m.end()+90]))
for p,n in seen.most_common(22): print(f"- \"{p}\" x{n}: …{ex[p][0][1]}… [{ex[p][0][0]}]")
json.dump({k:v for k,v in T.items()},open(R+"/transcripts.json","w"))
