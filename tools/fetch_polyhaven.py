#!/usr/bin/env python3
"""Fetch CC0 models / textures / HDRIs from Poly Haven into the Godot project.

usage: fetch_polyhaven.py manifest.json   (idempotent: skips files already present)
manifest = {"models":{id:res}, "textures":{id:res}, "hdris":{id:res}}
"""
import json, sys, os, urllib.request, concurrent.futures as cf
ROOT=os.path.join(os.path.dirname(os.path.abspath(__file__)),"..","game","assets")
UA={"User-Agent":"asset-fetch/1.0"}
def get(url):
    return urllib.request.urlopen(urllib.request.Request(url,headers=UA),timeout=120).read()
def save(url,path):
    if os.path.exists(path) and os.path.getsize(path)>0: return
    os.makedirs(os.path.dirname(path),exist_ok=True)
    b=get(url); open(path+".part","wb").write(b); os.replace(path+".part",path)
def model(a,res):
    d=json.loads(get("https://api.polyhaven.com/files/"+a))["gltf"]
    g=d.get(res,d.get("1k"))["gltf"]; base=os.path.join(ROOT,"models",a)
    save(g["url"],os.path.join(base,a+".gltf"))
    for rel,x in g["include"].items():
        assert ".." not in rel and not rel.startswith("/")
        save(x["url"],os.path.join(base,rel))
def tex(a,res):
    d=json.loads(get("https://api.polyhaven.com/files/"+a)); base=os.path.join(ROOT,"textures",a)
    if "Diffuse" not in d:   # some fabrics ship several colourways instead
        d["Diffuse"]=next((d[k] for k in ("coll1","col_1","col_01","col1") if k in d),None) or print("no diffuse",a,list(d))
        if not d["Diffuse"]: del d["Diffuse"]
    for k,n in (("Diffuse","diff"),("nor_gl","nor"),("arm","arm"),("Displacement","disp")):
        if k not in d: continue
        r=d[k].get(res if n!="disp" else "1k") or d[k]["1k"]
        f=r.get("jpg") or r.get("png"); save(f["url"],os.path.join(base,f"{n}."+f["url"].rsplit(".",1)[1]))
def hdri(a,res):
    d=json.loads(get("https://api.polyhaven.com/files/"+a))["hdri"][res]["hdr"]
    save(d["url"],os.path.join(ROOT,"hdri",a+".hdr"))
def main():
    m=json.load(open(sys.argv[1])); jobs=[]
    with cf.ThreadPoolExecutor(10) as ex:
        for k,f in (("models",model),("textures",tex),("hdris",hdri)):
            for a,r in m.get(k,{}).items(): jobs.append((k,a,ex.submit(f,a,r)))
        bad=0
        for k,a,j in jobs:
            try: j.result()
            except Exception as e: bad+=1; print("FAIL",k,a,repr(e))
    print("done",len(jobs)-bad,"ok",bad,"failed")
main()
