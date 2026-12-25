#!/usr/bin/env python3
"""Take the pictures out of a kit .glb once Godot has written them beside it (<kit>_<picture>.png/.jpg), and point the model at those files.
   python3 tools/blender/slim_glb.py game/assets/kit/furn.glb ...      Run after the import that follows a build_*.py; import again afterwards."""
import json, os, struct, sys
def slim(path):
    b = open(path, 'rb').read(); n = struct.unpack('<I', b[12:16])[0]; j = json.loads(b[20:20 + n]); body = b[28 + n:]; stem = os.path.splitext(path)[0]; views = j['bufferViews']; gone = set()
    for im in j.get('images', []):
        if 'bufferView' not in im: continue
        ext = {'image/png': '.png', 'image/jpeg': '.jpg'}[im['mimeType']]; f = '%s_%s%s' % (stem, im['name'], ext); v = views[im['bufferView']]
        if not os.path.exists(f): return print(path, 'left alone: no', os.path.basename(f))
        if open(f, 'rb').read() != body[v.get('byteOffset', 0):v.get('byteOffset', 0) + v['byteLength']]: return print(path, 'left alone: picture differs', os.path.basename(f))
        gone.add(im.pop('bufferView')); im.pop('mimeType'); im['uri'] = os.path.basename(f)
    if not gone: return print(path, 'nothing to do')
    new, out, at = [], bytearray(), {}
    for i, v in enumerate(views):
        if i in gone: continue
        o = v.get('byteOffset', 0); at[i] = len(new); v = dict(v, byteOffset=len(out)); out += body[o:o + v['byteLength']]; out += b'\0' * (-len(out) % 4); new.append(v)
    for a in j['accessors']:
        if 'bufferView' in a: a['bufferView'] = at[a['bufferView']]
        assert 'sparse' not in a
    j['bufferViews'] = new; j['buffers'][0]['byteLength'] = len(out); t = json.dumps(j, separators=(',', ':')).encode(); t += b' ' * (-len(t) % 4)
    tmp = path + '.tmp'; open(tmp, 'wb').write(struct.pack('<4sII', b'glTF', 2, 28 + len(t) + len(out)) + struct.pack('<I4s', len(t), b'JSON') + t + struct.pack('<I4s', len(out), b'BIN\0') + bytes(out)); os.replace(tmp, path)
    print(path, round(len(b) / 1e6, 1), '->', round(os.path.getsize(path) / 1e6, 1), 'MB')
for p in sys.argv[1:]: slim(p)
