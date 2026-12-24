#!/usr/bin/env python3
"""Compile every script; auto-relax `:=` where the type can't be inferred. Prints what is left."""
import subprocess,re,os
G=os.path.join(os.path.dirname(os.path.abspath(__file__)),"..","game")
for it in range(12):
    r=subprocess.run(["godot","--headless","--path",G,"-s","tests/compile_all.gd"],capture_output=True,text=True,timeout=90); L=(r.stdout+r.stderr).split("\n"); n=0; left=[]
    broken=any("Could not parse global class" in l or "Could not resolve" in l for l in L)      # types are missing only because another script is broken: report, touch nothing
    seen=set()
    for i,l in enumerate(L):
        if "Parse Error" in l or "Compile Error" in l:
            m=re.search(r'Cannot infer the type of "(\w+)"',l); at=next((re.search(r"res://(.+?\.gd):(\d+)",x) for x in L[i+1:i+4] if "res://" in x),None)
            if m and at and not broken:
                p=os.path.join(G,at[1]); s=open(p).read().split("\n"); k=int(at[2])-1; new=re.sub(r"\b(var|const) "+m[1]+r"\s*:=",r"\1 "+m[1]+" =",s[k])
                if new!=s[k]: s[k]=new; open(p,"w").write("\n".join(s)); n+=1; continue
            t=(l.strip(),at.group(0) if at else ""); 
            if t not in seen: seen.add(t); left.append(t)
    if n==0: break
left.sort(key=lambda t: "Could not" in t[0] or "Cannot infer" in t[0])      # causes first, knock-on errors last
for t in left[:25]: print(*t)
print([l for l in L if "compile check" in l or l.startswith("BAD")])
