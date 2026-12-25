"""Decay time (RT60) per octave band and wet level of every recorded reverb setting. usage: python reverb_fit.py <dir>"""
import sys, numpy as np
d = sys.argv[1]; L = open(d + "/meta.txt").read().split("\n"); sr = float(L[0]); rows = [l.split() for l in L[1:] if l]
sig = [np.pad(np.fromfile(f"{d}/r{k}.bin", "<f4").reshape(-1, 2)[:, 0], (int(sr), int(sr))) for k in range(len(rows))]
def band(x, f):
    X = np.fft.rfft(x); q = np.fft.rfftfreq(len(x), 1 / sr); X *= np.exp(-(np.log2(np.maximum(q, 1) / f) / .42) ** 2); return np.fft.irfft(X, len(x))
raw = {f: (band(sig[-1], f) ** 2).sum() for f in (125, 500, 2000, 4000)}
print("size damp | RT60 125 500 2000 4000 | wet energy dB")
for (s, dm, n), x in list(zip(rows, sig))[:-1]:
    T, E = [], []
    for f in raw:
        y = band(x, f) ** 2; E.append(10 * np.log10(y.sum() / raw[f] + 1e-12)); e = np.cumsum(y[::-1])[::-1]; e = 10 * np.log10(e / e[0] + 1e-12); on = np.argmax(np.abs(x) > 1e-3); st = on + int(.25 * sr); e = e - e[st]
        a = st + np.argmax(e[st:] < -5); b = st + np.argmax(e[st:] < -25); T.append(3 * (b - a) / sr)
    print(f"{float(s):.2f} {float(dm):.1f} | " + " ".join(f"{t:5.2f}" for t in T) + " | " + " ".join(f"{v:6.1f}" for v in E))
