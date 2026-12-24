#!/usr/bin/env python3
"""Turn raw sound takes into game-ready files.
  import_sfx.py fetch <status.json|transcript> ...   download takes listed in tools/sfx_manifest.json
  import_sfx.py slice                                 split multi-hit takes, normalise, write game/assets/sfx
"""
import sys, re, json, subprocess, pathlib, array, math
R = pathlib.Path(__file__).resolve().parent.parent; RAW = R/"assets_src/sfx_raw"; OUT = R/"game/assets/sfx"; M = json.loads((R/"tools/sfx_manifest.json").read_text())
def fetch(files):
    RAW.mkdir(parents=True, exist_ok=True); urls = {}
    for f in files:
        for m in re.finditer(r'https://elevenlabsusercontent\.com/[^"\\ ]*?/content_generation/(\w+)/\w+/content\.mp3\?Expires=\d+&KeyName=[^&"\\]+&Signature=[\w\-]+=*', pathlib.Path(f).read_text(errors="ignore")): urls[m[1]] = m[0]
    ps = []
    for n, d in M.items():
        dst = RAW/f"{n}.mp3"
        if dst.exists(): continue
        if d["session"] not in urls: print("no url for", n); continue
        ps.append((n, subprocess.Popen(["curl", "-sfL", "-m", "60", "-o", str(dst), urls[d["session"]]])))
    for n, p in ps:
        if p.wait(): print("FAILED", n)
def pcm(p, sr=44100):
    a = array.array("h"); a.frombytes(subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), "-ac", "1", "-ar", str(sr), "-f", "s16le", "-"], capture_output=True, check=True).stdout); return a
def wav(p, a, sr=44100): subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ar", str(sr), "-ac", "1", "-i", "-", str(p)], input=a.tobytes(), check=True)
def slice_():
    OUT.mkdir(parents=True, exist_ok=True)
    for f in OUT.glob("*.wav"): f.unlink()
    for n, d in M.items():
        src = RAW/f"{n}.mp3"
        if not src.exists(): continue
        if d.get("loop"):
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-af", f"volume={d.get('gain', 0)}dB", "-b:a", "160k", str(OUT/f"{n}.mp3")], check=True); continue
        a = pcm(src); B = 441; env = [math.sqrt(sum(x*x for x in a[i:i+B])/B) for i in range(0, len(a)-B, B)]; pk = max(env); th = pk*d.get("th", 0.06); segs = []
        if d.get("hits"):
            on = None; quiet = 0
            for i, e in enumerate(env + [0]*30):
                if e > th:
                    if on is None: on = i
                    quiet = 0
                elif on is not None:
                    quiet += 1
                    if quiet > d.get("gap", 14):
                        if i-quiet-on >= 3: segs.append((max(0, on-2), i-quiet+6))
                        on = None
        else:
            idx = [i for i, e in enumerate(env) if e > pk*0.015]; segs = [(max(0, idx[0]-1), min(len(env), idx[-1]+4))]
        k = 0
        for s, e in segs:
            c = a[s*B:e*B]; m = max(1, max(abs(x) for x in c))
            if m < 0.12*max(abs(x) for x in a): continue
            g = min(32767*0.80/m, 40); F = min(600, len(c)//4); c = array.array("h", (int(x*g*min(1, i/60)*min(1, (len(c)-i)/F)) for i, x in enumerate(c)))
            wav(OUT/(f"{n}_{k}.wav" if d.get("hits") else f"{n}.wav"), c); k += 1
        print(n, k, [round((e-s)/100, 2) for s, e in segs])
if __name__ == "__main__": fetch(sys.argv[2:]) if sys.argv[1] == "fetch" else slice_()
