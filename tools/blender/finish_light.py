"""Third part of tools/bake_light.sh: solves each texel's light into a flat and a directional term, removes noise, fills chart edges.
blender -b --factory-startup -P finish_light.py -- <dir>      writes <dir>/page<N>_<0..3>.f16 (RGBA half float, top row first) and probes.f32"""
import bpy, sys, json, os, time
import numpy as np
D = sys.argv[sys.argv.index("--") + 1]; J = json.load(open(D + "/scene.json")); PAGE = J["page"]; S3 = 3 ** .5
sc = bpy.context.scene; sc.render.resolution_x = sc.render.resolution_y = PAGE; sc.render.resolution_percentage = 100; sc.view_settings.view_transform = "Raw"
def img(name, a):
    i = bpy.data.images.new(name, PAGE, PAGE, float_buffer=True, alpha=True); i.colorspace_settings.name = "Non-Color"; i.pixels.foreach_set(np.concatenate([a.astype("f4"), np.ones((PAGE, PAGE, 1), "f4")], 2).ravel()); i.update(); p = f"{D}/tmp_{name}.exr"; i.filepath_raw = p; i.file_format = "OPEN_EXR"; i.save(); bpy.data.images.remove(i); return p
def denoise(a, nrm, chart):
    g = bpy.data.node_groups.new("dn", "CompositorNodeTree"); sc.compositing_node_group = g; g.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor"); N = g.nodes; L = g.links; q = N.new("CompositorNodeDenoise"); q.inputs["HDR"].default_value = True; q.inputs["Prefilter"].default_value = "None" 
    src = []
    for nm, x, s in (("img", a, "Image"), ("nrm", nrm, "Normal"), ("alb", chart, "Albedo")):
        i = bpy.data.images.load(img(nm, x)); i.colorspace_settings.name = "Non-Color"; n = N.new("CompositorNodeImage"); n.image = i; L.new(n.outputs[0], q.inputs[s]); src.append(i)
    out = N.new("NodeGroupOutput"); L.new(q.outputs[0], out.inputs[0]); sc.render.use_compositing = True; sc.render.image_settings.file_format = "OPEN_EXR"; sc.render.image_settings.color_depth = "32"; sc.render.filepath = D + "/tmp_out.exr"
    if not sc.camera: c = bpy.data.objects.new("c", bpy.data.cameras.new("c")); sc.collection.objects.link(c); sc.camera = c
    sc.render.engine = "CYCLES"; sc.cycles.samples = 1; bpy.ops.render.render(write_still=True)
    r = bpy.data.images.load(D + "/tmp_out.exr"); r.colorspace_settings.name = "Non-Color"; o = np.empty(PAGE * PAGE * 4, "f4"); r.pixels.foreach_get(o); bpy.data.images.remove(r); [bpy.data.images.remove(i) for i in src]; bpy.data.node_groups.remove(g); return o.reshape(PAGE, PAGE, 4)[:, :, :3]
def frame(n): t = np.cross(n, np.array([0.2672612, 0.5345225, 0.8017837], "f4")); t /= np.maximum(np.linalg.norm(t, axis=2, keepdims=True), 1e-6); return t, np.cross(n, t)
def zup(n): return np.stack([n[:, :, 0], -n[:, :, 2], n[:, :, 1]], 2)
def yup(n): return np.stack([n[:, :, 0], n[:, :, 2], -n[:, :, 1]], 2)
def grow(a, c, k=4):      # push colour past chart edges so filtering never picks up black
    a = a.copy(); c = c.copy()
    for _ in range(k):
        s = np.zeros_like(a); w = np.zeros(c.shape, "f4")
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (-1, -1), (1, -1), (-1, 1)): m = np.roll(c, (dy, dx), (0, 1)); s += np.roll(a, (dy, dx), (0, 1)) * m[:, :, None]; w += m
        f = (~c) & (w > 0); a[f] = s[f] / w[f][:, None]; c |= f
    return a
def label(c, nrm):      # neighbouring texels facing the same way share a colour: tells the denoiser where one surface ends
    k = np.round(nrm * 3).astype("i4"); h = (k[:, :, 0] * 73 + k[:, :, 1] * 151 + k[:, :, 2] * 283) % 1009; r = np.stack([(h * 37 % 101) / 101, (h * 59 % 103) / 103, (h * 83 % 107) / 107], 2); r[~c] = 0; return r.astype("f4") * .8 + .1
W3 = np.array([.3, .55, .15], "f4")
def calm(E, c, ch):
    """The darkest corners get the fewest paths, and raising them shows it as clouds. Smooth those (only those) along their own surface."""
    y = np.maximum((E[0] * W3).sum(2), 1e-6); k = np.clip((np.log(.22) - np.log(y)) / (np.log(.22) - np.log(.04)), 0, 1); k = (k * k * (3 - 2 * k))[:, :, None]
    tol = .9 + 2.4 * np.clip((np.log(.05) - np.log(y)) / (np.log(.05) - np.log(.006)), 0, 1)      # in the blackest rooms the noise itself spans several stops
    if not (k[c] > 0).any(): return E
    A = np.moveaxis(E, 0, 2).reshape(PAGE, PAGE, -1).astype("f4"); key = (ch[:, :, 0] * 311 + ch[:, :, 1] * 17 + ch[:, :, 2]).astype("f4")
    for st in (1, 2, 4, 8, 14):
        ly = np.log(np.maximum((A[:, :, :3] * W3).sum(2), 1e-6)); o = A * .25; w = np.full((PAGE, PAGE, 1), .25, "f4")
        for dy, dx, g in ((0, 1, .15), (0, -1, .15), (1, 0, .15), (-1, 0, .15), (1, 1, .09), (-1, -1, .09), (1, -1, .09), (-1, 1, .09)):
            r = (dy * st, dx * st); d = np.roll(ly, r, (0, 1)) - ly; q = (g * np.exp(-(d / tol) ** 2) * np.roll(c, r, (0, 1)) * (np.abs(np.roll(key, r, (0, 1)) - key) < 1e-3))[:, :, None].astype("f4"); o += np.roll(A, r, (0, 1)) * q; w += q
        A = A * (1 - k) + o / w * k
    # rooms with no window of their own: a few thousandths of daylight, more noise than signal. Light that far from an opening has no edges, so blur it wide
    q0 = (np.clip((np.log(.010) - np.log(y)) / (np.log(.010) - np.log(.002)), 0, 1) * c)[:, :, None].astype("f4")
    if (q0 > 0).any():
        for st in (3, 7, 15, 26, 11, 5, 2):
            o = A * .25; w = np.full((PAGE, PAGE, 1), .25, "f4")
            for dy, dx, g in ((0, 1, .15), (0, -1, .15), (1, 0, .15), (-1, 0, .15), (1, 1, .09), (-1, -1, .09), (1, -1, .09), (-1, 1, .09)):
                r = (dy * st, dx * st); q = g * np.roll(q0, r, (0, 1)) * (np.abs(np.roll(key, r, (0, 1)) - key) < 1e-3)[:, :, None]; o += np.roll(A, r, (0, 1)) * q; w += q
            A = A * (1 - q0) + o / w * q0
    return np.moveaxis(A.reshape(PAGE, PAGE, E.shape[0], 3), 2, 0)
mean = []
# Light in a room spans thousands to one; a screen shows a few hundred. As a colourist would, the deepest shade is raised toward a pivot and
# the bright parts are left alone, so a dark hall is dark but still has shapes in it. "fill" in the stage's light block: 1 = as measured.
FILL, PIVOT = float(J.get("fill", 1.0)), .42
def raise_shade(a, y):
    k = np.minimum(np.maximum(y, 1e-7) / PIVOT, 1) ** (FILL - 1); k = np.minimum(k, 14); g = (a * np.array([.3, .55, .15], "f4")).sum(-1, keepdims=True); s = np.clip(1.15 - .11 * k, .22, 1) * (.12 + .88 * np.clip((np.log(np.maximum(y, 1e-7)) - np.log(.0004)) / (np.log(.006) - np.log(.0004)), 0, 1))      # nobody sees colour in the near dark
    lift = np.sqrt(1 + (.00035 / np.maximum(y, 1e-6)) ** 2)      # and the black holes between the few paths that arrived are filled to a level floor
    return (g + (a - g) * s) * k * np.minimum(lift, 12)
for p in range(J["pages"]):
    if not os.path.exists(f"{D}/raw_{p}.npz"): continue
    t0 = time.time(); z = np.load(f"{D}/raw_{p}.npz"); c = z["cover"]; n = z["normal"].astype("f4"); n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-6); nz = zup(n); ch = label(c, n)
    # a stray black texel is a corner buried in a wall: treat it as empty so its neighbours fill it
    E = z["E"]; bad = c & (E.sum((0, 3)) <= 1e-7); c = c & ~bad
    E = np.stack([denoise(grow(e, c, 3), n, ch) for e in E]); E = calm(np.maximum(E, 0), c, ch)
    L0 = np.maximum((E[1] + E[2] + E[3]) / S3 - E[0], 0) / (S3 - 1); mid = E[0]; L0 = np.clip(L0, mid * .35, mid * 1.6); T, Bt = frame(nz); a = (0, 2 * np.pi / 3, 4 * np.pi / 3); g = [E[i + 1] - L0 for i in range(3)]; dirs = [nz / S3 + (2 / 3) ** .5 * (np.cos(x) * T + np.sin(x) * Bt) for x in a]
    L1 = sum(q[:, :, None, :] * d[:, :, :, None] for q, d in zip(g, dirs))                 # [y,x,axis,rgb], z-up
    L1 = np.stack([L1[:, :, 0], L1[:, :, 2], -L1[:, :, 1]], 2); m = np.maximum(L0, 1e-6)[:, :, None, :]; r = L1 / m; ln = np.linalg.norm(r, axis=2, keepdims=True); r *= np.minimum(1, 1.15 / np.maximum(ln, 1e-6))
    rl = (r * W3).sum(3, keepdims=True); hue = np.clip((np.log(np.maximum((L0 * W3).sum(2), 1e-7)) - np.log(.02)) / (np.log(.30) - np.log(.02)), 0, 1)[:, :, None, None] * .7; r = rl + (r - rl) * hue; en = r / 8 + .5      # in the dark, three colours that each arrive from their own side are only noise
    L0 = raise_shade(L0, (L0 * np.array([.3, .55, .15], "f4")).sum(2, keepdims=True))
    lay = [L0, en[:, :, 1], en[:, :, 2], en[:, :, 0]]      # the engine reads y, z, x
    for i, x in enumerate(lay): x = grow(np.where(c[:, :, None], x, 0 if i == 0 else .5), c, 6); np.concatenate([x, np.ones((PAGE, PAGE, 1), "f4")], 2).astype("<f2")[::-1].tofile(f"{D}/page{p}_{i}.f16")
    mean.append(L0[c].mean(0).tolist()); print("page", p, "mean", mean[-1], round(time.time() - t0, 1), "s", flush=True)
z = np.load(D + "/raw_probes.npz")["E"][0]; k = len(np.fromfile(D + "/probe.bin", "f4")) // 3; PS = 6; COL = PAGE // 36; o = np.empty((k, 6, 3), "f4")
for i in range(k):      # rows were written from the top
    y = (i // COL) * PS; x = (i % COL) * 36; q = z[PAGE - y - PS + 1:PAGE - y - 1, x:x + 36]
    for f in range(6): o[i, f] = q[:, f * 6 + 1:f * 6 + 5].reshape(-1, 3).mean(0)
o = raise_shade(o, np.maximum((o.mean(1, keepdims=True) * np.array([.3, .55, .15], "f4")).sum(2, keepdims=True), 1e-7)).astype("f4"); o.tofile(D + "/probes.f32"); print("probes", k, "mean", o.mean((0, 1)), "dark", int((o.sum((1, 2)) < 1e-4).sum()))
for f in os.listdir(D):
    if f.startswith("tmp_"): os.remove(f"{D}/{f}")
