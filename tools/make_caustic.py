"""Draws game/assets/generated/caustic.png: light thrown on a ceiling by gently moving water. Photons bounced off a wavy sheet and counted where they land.
python3.13 (with numpy) tools/make_caustic.py"""
import numpy as np, zlib, struct
N = 512; r = np.random.default_rng(7); M = 3000; x, y = np.meshgrid(np.arange(M) / M, np.arange(M) / M); gx = np.zeros_like(x); gy = np.zeros_like(y)
for i in range(46):
    k = r.uniform(3, 15); t = r.uniform(0, 2 * np.pi); a, b = round(k * np.cos(t)), round(k * np.sin(t)); q = np.hypot(a, b)
    if q < 2: continue
    s = np.cos(2 * np.pi * (a * x + b * y) + r.uniform(0, 6.28)) * q ** -1.6; gx += a * s; gy += b * s
g = 0.022 / np.hypot(gx, gy).std(); u = (x + gx * g) % 1; v = (y + gy * g) % 1
h = np.histogram2d(v.ravel(), u.ravel(), bins=N, range=[[0, 1], [0, 1]])[0] / (M * M / N / N)
f = np.fft.fft2(h); w = np.fft.fftfreq(N)[:, None] ** 2 + np.fft.fftfreq(N)[None] ** 2; h = np.fft.ifft2(f * np.exp(-w * 25)).real
c = (np.arange(N) + .5) / N * 2 - 1; R = np.hypot(c[:, None], c[None]); h = np.clip((h - .35) / 3.2, 0, 1) * np.clip((1 - R) / .45, 0, 1) ** 1.3
im = (np.clip(h, 0, 1) ** (1 / 2.2) * 255).astype("u1"); raw = b"".join(b"\0" + im[j].tobytes() for j in range(N)); ch = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
open("game/assets/generated/caustic.png", "wb").write(b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", N, N, 8, 0, 0, 0, 0)) + ch(b"IDAT", zlib.compress(raw, 9)) + ch(b"IEND", b"")); print("caustic mean", im.mean())
