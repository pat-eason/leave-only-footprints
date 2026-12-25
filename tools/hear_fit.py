"""Loudness per octave, clarity (first 50 ms against the rest) and decay of the recordings made by tests/play/hear. usage: python hear_fit.py <dir>"""
import sys, numpy as np
d = sys.argv[1]; L = open(d + "/meta.txt").read().split(); sr = float(L[0])
def band(x, f): X = np.fft.rfft(x); q = np.fft.rfftfreq(len(x), 1 / sr); return np.fft.irfft(X * np.exp(-(np.log2(np.maximum(q, 1) / f) / .42) ** 2), len(x))
print("%-12s peak   |  125   500  2000  4000 dB | clarity dB | decay 500 / 2000 s" % "")
for n in L[1:]:
    x = np.pad(np.fromfile(f"{d}/{n}.bin", "<f4").reshape(-1, 2).mean(1), (4000, int(sr))); on = np.argmax(np.abs(x) > np.abs(x).max() * .05); o = []; T = []
    for f in (125, 500, 2000, 4000):
        y = band(x, f) ** 2; o.append(10 * np.log10(y.sum() + 1e-12))
        if f in (500, 2000): e = 10 * np.log10(np.cumsum(y[::-1])[::-1] / y.sum() + 1e-12); a = np.argmax(e < -8); b = np.argmax(e < -28); T.append(3 * (b - a) / sr)
    k = on + int(.05 * sr); c = 10 * np.log10((x[:k] ** 2).sum() / ((x[k:] ** 2).sum() + 1e-12)); print(f"{n:12s} {np.abs(x).max():.3f}  | " + " ".join(f"{v:5.1f}" for v in o) + f" | {c:6.1f}     | {T[0]:.2f} / {T[1]:.2f}")
