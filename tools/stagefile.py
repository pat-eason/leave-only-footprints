"""Read and write stage files with one entry per line, so diffs stay readable."""
import json
def load(p): return json.load(open(p))
def save(p,d):
    j=lambda v: json.dumps(v,ensure_ascii=False,separators=(',',':')); o=[]
    for k,v in d.items():
        if isinstance(v,list) and v and isinstance(v[0],dict): o.append('%s:[\n%s\n]'%(j(k),',\n'.join(map(j,v))))
        elif isinstance(v,dict) and v and all(isinstance(x,dict) for x in v.values()): o.append('%s:{\n%s\n}'%(j(k),',\n'.join(j(a)+':'+j(b) for a,b in v.items())))
        else: o.append(j(k)+':'+j(v))
    open(p,'w').write('{\n'+',\n'.join(o)+'\n}\n')
