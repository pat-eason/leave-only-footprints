"""Flashlight projector picture: hot spot, soft corona, faint reflector rings, and the wide dim spill a real reflector throws.
Run with a Python that has numpy (Blender's own does)."""
import numpy as np, struct, sys, zlib
HALF = 62.0      # must match Player.BEAM
n = 1024; v = (np.arange(n) + .5) / n * 2 - 1; x, y = np.meshgrid(v, v); th = np.degrees(np.arctan(np.hypot(x, y) * np.tan(np.radians(HALF)))); az = np.arctan2(y, x)
f = .42 * np.exp(-(th / 6.5) ** 2) + .42 * np.exp(-(th / 15.0) ** 2) + .035 * np.exp(-((th - 19) / 2.2) ** 2) + .02 * np.exp(-((th - 27) / 3.0) ** 2)
f += .085 * np.clip((HALF - 1.5 - th) / 26.0, 0, 1) ** 1.6 * (1 + .06 * np.sin(az * 3 + .7) + .04 * np.sin(az * 7))
f *= 1 + .03 * np.sin(az * 2 + th * .3) + np.random.default_rng(3).normal(0, .004, f.shape); im = (np.clip(f / f.max(), 0, 1) ** (1 / 2.2) * 255 + .5).astype(np.uint8)
raw = b"".join(b"\0" + r.tobytes() for r in im); ch = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
open(sys.argv[1], "wb").write(b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", n, n, 8, 0, 0, 0, 0)) + ch(b"IDAT", zlib.compress(raw, 9)) + ch(b"IEND", b""))
