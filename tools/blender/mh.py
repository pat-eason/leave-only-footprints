"""MakeHuman data read straight from disk as numpy: body, targets, garments, weights. All in metres, y up, the body looks along +z (glTF space).
Every garment vertex hangs from three body vertices, so refitting a coat to another face or build is one matrix product."""
import os, gzip, json, glob
import numpy as np
MP = glob.glob(os.path.expanduser("~/Library/Application Support/Blender/*/extensions/blender_org/mpfb/data"))[0]
AX = np.array([.1, .1, .1])
def _obj(path):
    v, t, f, g, cur = [], [], [], [], ""
    for l in open(path, encoding="utf8", errors="ignore"):
        w = l.split()
        if not w: continue
        if w[0] == "v": v.append([float(x) for x in w[1:4]])
        elif w[0] == "vt": t.append([float(x) for x in w[1:3]])
        elif w[0] == "g": cur = w[1] if len(w) > 1 else ""
        elif w[0] == "f":
            q = [x.split("/") for x in w[1:]]; f.append(([int(x[0]) - 1 for x in q], [int(x[1]) - 1 if len(x) > 1 and x[1] else 0 for x in q])); g.append(cur)
    return np.array(v), np.array(t if t else [[0, 0]]), f, g
class Base:
    def __init__(s):
        s.V0, s.T, s.F, s.G = _obj(MP + "/3dobjs/base.obj"); s.V0 = s.V0 * .1; s.n = len(s.V0); s.tc = {}
        s.groups = json.load(open(MP + "/mesh_metadata/basemesh_vertex_groups.json"))
        s.body = [i for i, g in enumerate(s.G) if g == "body"]
        r = json.load(open(MP + "/rigs/standard/rig.mixamo.json")); s.rig = r["bones"]
        w = json.load(open(MP + "/rigs/standard/weights.mixamo.json"))["weights"]; s.bones = [b.replace("mixamorig:", "") for b in s.rig]; s.W = np.zeros((s.n, len(s.bones)))
        for k, l in w.items():
            if k in s.rig: a = np.array(l); s.W[a[:, 0].astype(int), s.bones.index(k.replace("mixamorig:", ""))] = a[:, 1]
    def idx(s, g): return np.concatenate([np.arange(a, b + 1) for a, b in s.groups[g]])
    def target(s, name):
        """name like 'nose/nose-hump-incr'"""
        if name not in s.tc:
            p = f"{MP}/targets/{name}.target.gz"; d = np.zeros((s.n, 3))
            for l in gzip.open(p, "rt"):
                w = l.split()
                if len(w) == 4 and w[0][0] != "#": d[int(w[0])] = [float(x) * .1 for x in w[1:]]
            s.tc[name] = d
        return s.tc[name]
    def mix(s, tg):
        d = np.zeros((s.n, 3))
        for n, w in (tg.items() if isinstance(tg, dict) else tg): d += s.target(n) * w
        return d
    def joint(s, V, e):
        if e["strategy"] == "CUBE": return V[s.idx(e["cube_name"])].mean(0)
        return V[e["vertex_indices"]].mean(0)
class Cloth:
    """one .mhclo: garment, hair, brows, eyes"""
    def __init__(s, folder):
        p = glob.glob(folder + "/*.mhclo")[0]; s.dir = folder; st = ""; ids, ws, of = [], [], []; s.dele = []; s.sc = {}
        for l in open(p, encoding="utf8", errors="ignore"):
            w = l.split()
            if not w: st = ""; continue
            if w[0] == "#": continue
            if st == "v" and w[0].isdigit():
                if len(w) == 1: ids.append([int(w[0])] * 3); ws.append([1, 0, 0]); of.append([0, 0, 0])
                else: ids.append([int(x) for x in w[:3]]); ws.append([float(x) for x in w[3:6]]); of.append([float(x) for x in w[6:9]])
                continue
            if st == "d" and w[0].isdigit():
                sq = False; a = 0
                for x in w:
                    if x == "-": sq = True
                    else:
                        s.dele += list(range(a + 1, int(x) + 1)) if sq else [int(x)]; a = int(x); sq = False
                continue
            if ids or st == "d": st = ""      # some files put a material line between the heading and the numbers
            if w[0] == "obj_file": s.obj = os.path.join(folder, w[1])
            elif w[0] in ("x_scale", "y_scale", "z_scale"): s.sc[w[0][0]] = (int(w[1]), int(w[2]), float(w[3]))
            elif w[0] == "verts": st = "v"
            elif w[0] == "delete_verts": st = "d"
        s.ids = np.array(ids); s.w = np.array(ws); s.of = np.array(of); s.V0, s.T, s.F, s.G = _obj(s.obj)
        assert len(s.V0) == len(s.ids), (p, len(s.V0), len(s.ids))
    def fit(s, V):
        k = np.array([abs(V[s.sc[a][0]][i] - V[s.sc[a][1]][i]) / s.sc[a][2] if a in s.sc else .1 for i, a in enumerate("xyz")])
        return (V[s.ids] * s.w[:, :, None]).sum(1) + s.of * k
    def weights(s, W): r = (W[s.ids] * s.w[:, :, None]).sum(1); r = np.clip(r, 0, None); return r / np.maximum(r.sum(1, keepdims=True), 1e-6)
def islands(n, faces):
    """connected pieces: label per vertex"""
    p = list(range(n))
    def f(a):
        while p[a] != a: p[a] = p[p[a]]; a = p[a]
        return a
    for q in faces:
        a = f(q[0])
        for b in q[1:]: p[f(b)] = a
    return np.array([f(i) for i in range(n)])
def normals(V, tri):
    n = np.cross(V[tri[:, 1]] - V[tri[:, 0]], V[tri[:, 2]] - V[tri[:, 0]]); r = np.zeros_like(V)
    for k in range(3): np.add.at(r, tri[:, k], n)
    return r / np.maximum(np.linalg.norm(r, axis=1, keepdims=True), 1e-12)
def tris(F, which=None):
    """(tri vertex index, tri uv index) from polygons"""
    a, b = [], []
    for i in (range(len(F)) if which is None else which):
        v, t = F[i]
        for k in range(1, len(v) - 1): a.append((v[0], v[k], v[k + 1])); b.append((t[0], t[k], t[k + 1]))
    return np.array(a), np.array(b)
