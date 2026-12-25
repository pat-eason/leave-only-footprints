"""Joinery and house furniture (doors, kitchen cupboards, icebox, safe, piano, dumbwaiter, easel, stool, tablecloth, trunk, jewel box) -> game/assets/kit/furn.glb
blender -b --factory-startup --python tools/blender/build_furn.py -- <out.glb> [set,set]     sets: doors white plank kitchen oak iron piano trunk cloth
A set not named is taken from the cache ($FURN_CACHE), so one piece can be reworked in a minute.
Every member is its own piece of wood: model -> unwrap -> bake position, normal, hollows and edges -> cut the boards out of a virtual log and
paint in metres on the real shape (so grain follows each stile and rail, and no seam or repeat shows) -> albedo, normal, ORM."""
import bpy,bmesh,sys,math,random,os,json,struct,hashlib,time
import numpy as np
from mathutils import Vector as V,Matrix
A=sys.argv[sys.argv.index("--")+1:]; OUT=A[0]; ONLY=A[1].split(",") if len(A)>1 else []; CACHE=os.environ.get("FURN_CACHE","/tmp/furn_cache"); os.makedirs(CACHE,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True); pi=math.pi; F32=np.float32; T3=Matrix.Translation
FONTS="/System/Library/Fonts/Supplemental/"     # only read as shapes for painted and raised lettering
SETS={}     # name: px, build, paint, compose, extra
def S(name,px,**kw):
    def d(f): SETS.setdefault(name,dict(px=px)).update(kw); SETS[name][f.__name__.split("_")[0]]=f; return f
    return d
# ---- flat drawings as signed distance: lettering, ornament, etched glass, chalk --------------------------------------------------
def ss(a,b,x): t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
class Cv:
    def __init__(s,w,h,px=.001): s.w,s.h,s.px=w,h,px; s.nx,s.ny=int(round(w/px)),int(round(h/px)); s.x,s.y=np.meshgrid(((np.arange(s.nx)+.5)*px-w/2).astype(F32),((np.arange(s.ny)+.5)*px-h/2).astype(F32)); s.d=np.full(s.x.shape,9.,F32)
    def put(s,d,k=0.,cut=False):
        if cut: s.d=np.maximum(s.d,-d)
        elif k>0: h=np.clip(.5+.5*(s.d-d)/k,0,1); s.d=(s.d*(1-h)+d*h-k*h*(1-h)).astype(F32)
        else: s.d=np.minimum(s.d,d)
        return s
    def line(s,pts,w0,w1=None,k=0.,cut=False):      # a stroke of varying width along points
        w1=w0 if w1 is None else w1; D=np.full(s.x.shape,9.,F32); L=[0]
        for a,b in zip(pts,pts[1:]): L.append(L[-1]+math.dist(a,b))
        for i,(a,b) in enumerate(zip(pts,pts[1:])):
            ra=w0+(w1-w0)*L[i]/L[-1]; rb=w0+(w1-w0)*L[i+1]/L[-1]; m=max(ra,rb)+.03; i0,i1=int((min(a[0],b[0])-m+s.w/2)/s.px),int((max(a[0],b[0])+m+s.w/2)/s.px)+1; j0,j1=int((min(a[1],b[1])-m+s.h/2)/s.px),int((max(a[1],b[1])+m+s.h/2)/s.px)+1
            q=(slice(max(j0,0),max(j1,0)),slice(max(i0,0),max(i1,0))); x=s.x[q]; y=s.y[q]; dx,dy=b[0]-a[0],b[1]-a[1]; t=np.clip(((x-a[0])*dx+(y-a[1])*dy)/max(dx*dx+dy*dy,1e-12),0,1); D[q]=np.minimum(D[q],np.hypot(x-a[0]-t*dx,y-a[1]-t*dy)-(ra+(rb-ra)*t))
        return s.put(D,k,cut)
    def disc(s,c,r,k=0.,cut=False): return s.put(np.hypot(s.x-c[0],s.y-c[1])-r,k,cut)
    def ring(s,c,r,w,k=0.): return s.put(abs(np.hypot(s.x-c[0],s.y-c[1])-r)-w,k)
    def rect(s,c,w,h,r=0.,k=0.,cut=False,line=None):
        qx=abs(s.x-c[0])-w/2+r; qy=abs(s.y-c[1])-h/2+r; d=np.hypot(np.maximum(qx,0),np.maximum(qy,0))+np.minimum(np.maximum(qx,qy),0)-r
        return s.put(abs(d)-line if line else d,k,cut)
    def leaf(s,a,b,w,k=0.):      # pointed leaf from a to b
        a,b=np.array(a),np.array(b); L=math.dist(a,b); t=(b-a)/L; u=((s.x-a[0])*t[0]+(s.y-a[1])*t[1])/L; v=(s.y-a[1])*t[0]-(s.x-a[0])*t[1]; return s.put(np.where((u>0)&(u<1),abs(v)-w*np.sin(pi*np.clip(u,0,1)**.8),np.hypot(np.maximum(-u,u-1)*L,v)).astype(F32),k)
    def scroll(s,c,r,a0,turns,w0,w1,k=0.,end=.18,n=40,sg=1):      # a C-scroll curling inward from radius r
        p=[]
        for i in range(n+1): t=i/n; q=r*((1-t)**1.15*(1-end)+end); a=a0+sg*t*turns*2*pi; p.append((c[0]+q*math.cos(a),c[1]+q*math.sin(a)))
        s.line(p,w0,w1,k); s.disc(p[-1],w1*1.9,k); return s
    def fold(s,x=True,y=False):
        if x: s.d=np.minimum(s.d,s.d[:,::-1])
        if y: s.d=np.minimum(s.d,s.d[::-1])
        return s
    def ink(s,soft=1.): return np.clip(.5-s.d/s.px/soft,0,1).astype(F32)
    def text(s,t,size,c,font="Copperplate.ttc",arc=None,sx=1.,space=1.):      # -> coverage 0..1
        cu=bpy.data.curves.new("t","FONT"); cu.body=t; cu.size=size; cu.align_x='CENTER'; cu.align_y='CENTER'; cu.space_character=space
        try: cu.font=bpy.data.fonts.load(FONTS+font,check_existing=True)
        except Exception: pass
        o=bpy.data.objects.new("t",cu); bpy.context.collection.objects.link(o); me=o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); me.calc_loop_triangles(); W=np.array([v.co[:2] for v in me.vertices]).reshape(-1,2); T=[t_.vertices[:] for t_ in me.loop_triangles]; W[:,0]*=sx
        if arc: a=pi/2-W[:,0]/arc; R=arc+W[:,1]; W=np.stack([np.cos(a)*R,np.sin(a)*R-arc],1)
        W=W+np.array(c); k=3; M=np.zeros((s.ny*k,s.nx*k),bool); G=((W+np.array([s.w,s.h])/2)/s.px*k-.5)
        for a,b,c_ in T:
            p=G[[a,b,c_]]; lo=np.maximum(np.floor(p.min(0)).astype(int),0); hi=np.minimum(np.ceil(p.max(0)).astype(int)+1,[M.shape[1],M.shape[0]])
            if (hi<=lo).any(): continue
            X,Y=np.meshgrid(np.arange(lo[0],hi[0]),np.arange(lo[1],hi[1])); e=[(p[(i+1)%3,0]-p[i,0])*(Y-p[i,1])-(p[(i+1)%3,1]-p[i,1])*(X-p[i,0]) for i in range(3)]; q=((e[0]>=0)&(e[1]>=0)&(e[2]>=0))|((e[0]<=0)&(e[1]<=0)&(e[2]<=0)); M[lo[1]:hi[1],lo[0]:hi[0]]|=q
        bpy.data.objects.remove(o); return M.reshape(s.ny,k,s.nx,k).mean((1,3)).astype(F32)
# ---- pieces of wood and metal ----------------------------------------------------------------------------------------------------
PARTS=[]
def K(kind,ax='z',face='y',**kw): PARTS.append(dict(kind=kind,ax='xyz'.index(ax),face='xyz'.index(face),**kw)); return len(PARTS)      # one stick: what it is, which way its grain runs, which way its broad side looks
def ap(o):
    bpy.context.view_layer.objects.active=o; bpy.ops.object.select_all(action='DESELECT'); o.select_set(True)
    for m in list(o.modifiers): bpy.ops.object.modifier_apply(modifier=m.name)
def join(obs):
    bpy.ops.object.select_all(action='DESELECT')
    for o in obs: o.select_set(True)
    bpy.context.view_layer.objects.active=obs[0]
    if len(obs)>1: bpy.ops.object.join()
    return bpy.context.view_layer.objects.active
def rnd(pts,r,n=4,closed=False):      # round the corners of a polyline
    pts=[V(p) for p in pts]; N=len(pts); o=[]
    for i,p in enumerate(pts):
        R=r[i] if isinstance(r,(list,tuple)) else r
        if (not closed and i in(0,N-1)) or R<=0: o.append(p.copy()); continue
        a=pts[i-1]-p; b=pts[(i+1)%N]-p; la,lb=a.length,b.length; a/=la; b/=lb; ang=a.angle(b)
        if ang>pi-.02 or ang<.02: o.append(p.copy()); continue
        t=min(R/math.tan(ang/2),la*.49,lb*.49); R_=t*math.tan(ang/2); m=(a+b).normalized(); c=p+m*(R_/math.sin(ang/2)); u=(p+a*t-c); w=(p+b*t-c); th=u.angle(w)
        for k in range(n+1): f=k/n; o.append(c+(u*math.sin((1-f)*th)+w*math.sin(f*th))/math.sin(th))
    return o
def along(d): d=V(d).normalized(); return d.to_track_quat('Z','Y').to_matrix().to_4x4()
def RX(a): return Matrix.Rotation(a,4,'X')
def RY(a): return Matrix.Rotation(a,4,'Y')
def RZ(a): return Matrix.Rotation(a,4,'Z')
FRONT=RX(pi/2)      # drawing (x,y) -> (x,z), its top towards -Y
def ogee(w,d,s=1,n=7,q=.0012): return [(0,0),(q*.4,q)]+[(q+(w-q)*t,q+(d-q)*(t+s*.13*math.sin(2*pi*t))) for t in[i/n for i in range(n+1)]]      # (in from the edge, down from the face), with a quirk
class P:
    """one kit piece, Z up, metres, front to -Y; g = group (0 = always there), w = share of the atlas"""
    def __init__(s,name,cuts=(),lg=.70): s.name=name; s.obs=[]; s.g=0; s.w=1.; s.cuts=cuts; s.M=None; s.lg=lg; s.k=1.
    def add(s,bm,pid,bevel=0,seg=2,sharp=35,M=None,w=None,hard=True,skip=None):
        if M is not None: bm.transform(M)
        me=bpy.data.meshes.new(s.name); bm.to_mesh(me); bm.free(); return s.mesh(me,pid,bevel,seg,sharp,w,hard,skip)
    def mesh(s,me,pid,bevel=0,seg=2,sharp=35,w=None,hard=True,skip=None):
        o=bpy.data.objects.new(s.name,me); bpy.context.collection.objects.link(o); me.shade_smooth(); bpy.context.view_layer.objects.active=o
        if bevel: b=o.modifiers.new("b","BEVEL"); b.width=bevel; b.segments=seg; b.limit_method='ANGLE'; b.angle_limit=math.radians(30); b.use_clamp_overlap=True; ap(o)
        bm=bmesh.new(); bm.from_mesh(me)
        if skip:      # sides nobody can see: 'x-' 'y+' ...
            for k in skip.split(): i='xyz'.index(k[0]); sg=1 if k[1]=='+' else -1; e=max(v.co[i]*sg for v in bm.verts); bmesh.ops.delete(bm,geom=[f for f in bm.faces if f.normal[i]*sg>.9 and all(abs(v.co[i]*sg-e)<1e-5 for v in f.verts)],context='FACES')
        if s.M is not None: bm.transform(s.M); PARTS[pid-1]["R"]=[list(r) for r in s.M.to_3x3().normalized()]      # the grain turns with the stick
        for i,at in s.cuts: n=V((0,0,0)); n[i]=1; c=V((0,0,0)); c[i]=at; bmesh.ops.bisect_plane(bm,geom=bm.verts[:]+bm.edges[:]+bm.faces[:],plane_co=c,plane_no=n)
        bm.to_mesh(me); bm.free()
        if sharp<180: me.set_sharp_from_angle(angle=math.radians(sharp))
        if hard: m=o.modifiers.new("w","WEIGHTED_NORMAL"); m.keep_sharp=True; m.weight=60; ap(o)
        for n,v in(("pid",pid),("grp",s.g),("uvw",(s.w if w is None else w)*s.k)): a=me.attributes.new(n,'FLOAT','FACE'); a.data.foreach_set("value",[float(v)]*len(me.polygons))
        s.obs.append(o); return o
    def bar(s,a,b,pid,r=.0015,seg=2,w=None,skip=None,M=None):      # a stick from corner a to corner b
        c=[(p+q)/2 for p,q in zip(a,b)]; d=[abs(q-p) for p,q in zip(a,b)]; bm=bmesh.new(); bmesh.ops.create_cube(bm,size=1)
        for v in bm.verts: v.co=V(v.co[i]*d[i]+c[i] for i in range(3))
        return s.add(bm,pid,min(r,min(d)*.45),seg,M=M,w=w,skip=skip)
    def skin(s,rings,pid,cap=(True,True),closed=True,sharp=35,w=None,M=None,loop=False,out=None,skip=None):      # rings of equal length, joined in order; out = the way an open strip looks
        bm=bmesh.new(); R=[[bm.verts.new(V(p)) for p in r] for r in rings]; n=len(R[0])
        for A_,B in list(zip(R,R[1:]))+([(R[-1],R[0])] if loop else []):
            for k in range(n if closed else n-1):
                u=[]
                for v in [A_[k],A_[(k+1)%n],B[(k+1)%n],B[k]]:
                    if not any((v.co-q.co).length<1e-7 for q in u): u.append(v)
                if len(u)>2: bm.faces.new(u)
        if closed and PARTS[pid-1].get("one"):      # where a rope or tube is slit to lie flat
            sl=bm.edges.layers.int.new("slit")
            for a_,b_ in zip(R,R[1:]):
                e=bm.edges.get((a_[0],b_[0]))
                if e: e[sl]=1
        if cap[0] and not loop: bm.faces.new(R[0][::-1])
        if cap[1] and not loop: bm.faces.new(R[-1])
        bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=1e-6); bmesh.ops.recalc_face_normals(bm,faces=bm.faces)
        if out is not None:
            t=sum((f.normal*f.calc_area() for f in bm.faces),V((0,0,0)))
            if t.dot(V(out))<0: bmesh.ops.reverse_faces(bm,faces=bm.faces)
        return s.add(bm,pid,0,2,sharp,M,w,True,skip)
    def lathe(s,prof,pid,c=(0,0,0),n=32,d=(0,0,1),r=0,rn=3,scale=(1,1),sharp=40,w=None):      # profile of (radius, height along d); r rounds its corners
        q=rnd([(p[0],0,p[1]) for p in prof],r,rn); M=T3(V(c))@along(d); rings=[[(max(p.x,0)*math.cos(2*pi*i/n)*scale[0],max(p.x,0)*math.sin(2*pi*i/n)*scale[1],p.z) for i in range(n)] for p in q]
        return s.skin(rings,pid,(q[0].x>1e-6,q[-1].x>1e-6),True,sharp,w,M)
    def tube(s,pts,r,pid,n=12,rfn=None,closed=False,cap=True,w=None,up=None,sharp=50,r2=None):      # frame carried along, so nothing twists or pinches
        pts=[V(p) for p in pts]; N=len(pts); T=[]; R=[]
        for i in range(N): a=pts[i-1] if closed or i else pts[0]; b=pts[(i+1)%N] if closed or i<N-1 else pts[-1]; T.append((b-a).normalized())
        u=V(up) if up else (V((0,0,1)) if abs(T[0].z)<.9 else V((0,1,0))); u=(u-T[0]*u.dot(T[0])).normalized()
        for i in range(N):
            if i: u=(u-T[i]*u.dot(T[i])).normalized()
            v=T[i].cross(u); f=rfn(i/(N-1)) if rfn else 1.; f=f if isinstance(f,tuple) else (f,f); R.append([pts[i]+u*math.cos(2*pi*k/n)*(r2 or r)*f[1]+v*math.sin(2*pi*k/n)*r*f[0] for k in range(n)])
        return s.skin(R,pid,(cap,cap),True,sharp,w,None,closed)
    def plate(s,loops,z,pid,bevel=.001,M=None,bn=2,w=None):      # flat outline(s) with holes, given thickness and rounded edges; z=(lo,hi)
        cu=bpy.data.curves.new("p","CURVE"); cu.dimensions='2D'; cu.fill_mode='BOTH'; cu.extrude=max((z[1]-z[0])/2-bevel,1e-5); cu.bevel_depth=bevel; cu.bevel_resolution=bn-1; cu.offset=-bevel
        for l in loops:
            sp=cu.splines.new('POLY'); sp.points.add(len(l)-1); sp.use_cyclic_u=True
            for p,q in zip(sp.points,l): p.co=(q[0],q[1],0,1)
        o=bpy.data.objects.new("p",cu); bpy.context.collection.objects.link(o); me=bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(o); me.transform((M or Matrix())@T3((0,0,(z[0]+z[1])/2)))
        bm=bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=1e-6); bmesh.ops.recalc_face_normals(bm,faces=bm.faces); bm.to_mesh(me); bm.free(); me.materials.clear(); return s.mesh(me,pid,0,2,60,w)
    # -- joinery: everything below stands in the XZ plane and looks to -Y; y = the face of the frame
    def mould(s,x0,x1,z0,z1,prof,kind,y,w=None,cuts=(),**kw):      # four mitred lengths round an opening
        cz=[z for z in cuts if z0+.05<z<z1-.05]
        for i in range(4):
            r=[]
            for e in ([0]+[(z-z0)/(z1-z0) for z in cz]+[1] if i%2 else (0,1)):
                q=[]
                for d,h in prof:
                    if i==0: q.append((x0+d if e==0 else x1-d,y+h,z0+d))
                    elif i==2: q.append((x0+d if e==0 else x1-d,y+h,z1-d))
                    else: X=x1-d if i==1 else x0+d; q.append((X,y+h,z0+d+(z1-z0-2*d)*e))
                r.append(q)
            s.skin(r,K(kind,'x' if i%2==0 else 'z',mitre=(x0,x1,z0,z1),**kw),(False,False),False,28,w,out=(0,-1,0))
    def panel(s,x0,x1,z0,z1,y,kind,ax='z',field=None,w=None,**kw):      # flat, or raised: field=(width of the bevel, how far it rises, little step)
        R=lambda d,h:[(x0+d,y+h,z0+d),(x1-d,y+h,z0+d),(x1-d,y+h,z1-d),(x0+d,y+h,z1-d)]
        r=[R(0,0)] if not field else [R(-.002,0),R(.004,0),R(field[0],-field[1]+field[2]),R(field[0]+.0026,-field[1]),R(field[0]+.0045,-field[1])]
        if len(r)==1: r=[R(0,0),R(.01,0)]
        s.skin(r,K(kind,ax,**kw),(False,True),True,12,w,out=(0,-1,0))
    def nails(s,pts,r,pid,d=(0,-1,0),h=.0012,n=8,w=1.,lo=False):      # lo: a plain low cone, enough for small heads by the hundred
        for c in pts: s.lathe(([(0,h),(r,0)] if lo else [(0,h),(r*.7,h*.8),(r,0)])[::-1],pid,c,n,d,w=w)
    def done(s,wall=None,floor=None): o=join(s.obs); unseen(o,wall,floor); o.name=s.name; o.data.name=s.name; o["cuts"]=json.dumps(s.cuts); o["longest"]=s.lg; return o
def unseen(o,wall,floor,rays=22):      # drop what nobody can ever see (backs against the wall, joints inside each other); little paint for what is hardly seen
    from mathutils.bvhtree import BVHTree
    bm=bmesh.new(); bm.from_mesh(o.data); T=BVHTree.FromBMesh(bm); D=[]; w=bm.faces.layers.float["uvw"]; l=bm.faces.layers.float["pid"]; dead=[]; n0=len(bm.faces)
    for i in range(rays): z=1-(i+.5)/rays; a=i*2.39996; r=math.sqrt(1-z*z); D.append(V((r*math.cos(a),r*math.sin(a),z*.98+.02)))
    for f in bm.faces:
        if f.normal.length<.5: continue
        c=f.calc_center_median(); q=f.normal.to_track_quat('Z','Y'); hit=0; n=0; vs=[c]+[c.lerp(v.co,.9) for v in f.verts][:6]
        if len(f.verts)==4 and f.calc_area()>.004: a,b,g,h=[v.co for v in f.verts]; m,k=[min(7,max(2,int(e/.05))) for e in((b-a).length,(h-a).length)]; vs=[a.lerp(b,(i+.5)/m).lerp(h.lerp(g,(i+.5)/m),(j+.5)/k) for i in range(m) for j in range(k)]
        if wall is not None and f.normal.y>.95 and c.y>wall-.004 or floor is not None and f.normal.z<-.95 and c.z<floor+.004: dead.append(f); continue
        for p in vs:
            p=p+f.normal*.0004
            for d in D:
                d=q@d; n+=1
                if wall is not None and d.y>.05 and p.y+d.y*2.5>wall-.002: continue
                if floor is not None and d.z<-.05 and p.z+d.z*2.5<floor+.002: continue
                if T.ray_cast(p,d,2.5)[0] is None: hit+=1
        if hit==0 and PARTS[round(f[l])-1]["kind"] not in("kin","dark","hole","vel","buff"): dead.append(f)
        elif hit/n<.06: f[w]*=.55
    bmesh.ops.delete(bm,geom=dead,context='FACES'); bm.to_mesh(o.data); bm.free(); print("unseen",o.name,len(dead),"of",n0)
def key(x,z,s=1.):      # keyhole outline
    p=[(x+.0045*s*math.cos(a),z+.0045*s*math.sin(a)) for a in np.linspace(-pi*.32,pi*1.32,16)]; return p+[(x-.0032*s,z-.0165*s),(x+.0032*s,z-.0165*s)]
def oval(x,z,a,b,n=36,k=1.): return [(x+a*abs(math.cos(t))**k*(1 if math.cos(t)>=0 else -1),z+b*abs(math.sin(t))**k*(1 if math.sin(t)>=0 else -1)) for t in np.linspace(0,2*pi,n,endpoint=False)]
def rr(x0,x1,z0,z1,r,n=5): return [(cx+r*math.cos(a+pi/2*i/n),cz+r*math.sin(a+pi/2*i/n)) for cx,cz,a in((x1-r,z1-r,0),(x0+r,z1-r,pi/2),(x0+r,z0+r,pi),(x1-r,z0+r,pi*1.5)) for i in range(n+1)]
# ---- unwrap and bake -------------------------------------------------------------------------------------------------------------
def whole(me):      # a moulding, a rope, a tube unrolls in one strip however much it curves
    bm=bmesh.new(); bm.from_mesh(me); l=bm.faces.layers.float["pid"]
    sl=bm.edges.layers.int.get("slit")
    for e in bm.edges:
        f=e.link_faces
        if sl and e[sl]: e.seam=True; continue
        if e.seam and len(f)==2 and f[0][l]==f[1][l] and PARTS[round(f[0][l])-1].get("one",PARTS[round(f[0][l])-1]["kind"].endswith('m')): e.seam=False
    bm.to_mesh(me); bm.free()
def unwrap(objs,px,ang=48,longest=.70):
    from bpy_extras.mesh_utils import mesh_linked_uv_islands
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True); (o.data.uv_layers.new(name="UVMap") if not o.data.uv_layers else 0)
    bpy.context.view_layer.objects.active=objs[0]; bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(ang),island_margin=0,area_weight=.0); bpy.ops.uv.seams_from_islands(); bpy.ops.object.mode_set(mode='OBJECT'); [whole(o.data) for o in objs]; bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.select_all(action='SELECT'); bpy.ops.uv.unwrap(method='ANGLE_BASED',margin=0); bpy.ops.uv.average_islands_scale(); bpy.ops.object.mode_set(mode='OBJECT'); tot=0; big=0
    for o in objs:
        me=o.data; uv=np.empty(len(me.loops)*2,F32); u=me.uv_layers[0].data; u.foreach_get("uv",uv); uv=uv.reshape(-1,2); w=np.empty(len(me.polygons),F32); me.attributes["uvw"].data.foreach_get("value",w); co=np.array([v.co[:] for v in me.vertices]); C=np.array([p.center[:] for p in me.polygons]); cuts=json.loads(o.get("cuts","[]")); lg=o.get("longest",longest); sh=0
        for isl in mesh_linked_uv_islands(me):
            f=float(w[isl[0]]); li=[l for p in isl for l in me.polygons[p].loop_indices]; q=co[[me.loops[l].vertex_index for l in li]]
            for i in sorted({c[0] for c in cuts}):      # a two-metre stile will not fit across the sheet: its paint is cut into lengths, the wood is not
                lo,hi=q[:,i].min(),q[:,i].max(); at=[c[1] for c in cuts if c[0]==i and lo+.08<c[1]<hi-.08]
                if at and hi-lo>lg and hi-lo>.8*max(np.ptp(q,axis=0)):
                    bk={}
                    for p in isl: bk.setdefault(sum(C[p][i]>a_ for a_ in at),[]).extend(me.polygons[p].loop_indices)
                    for g in bk.values(): sh+=1; c=uv[g].mean(0); uv[g]=c+(uv[g]-c)*f+(50.*sh,0)
                    li=[]; break
            if li and f!=1.: c=uv[li].mean(0); uv[li]=c+(uv[li]-c)*f
        u.foreach_set("uv",uv.ravel())
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.select_all(action='SELECT'); bpy.ops.uv.pack_islands(rotate=True,margin_method='FRACTION',margin=2.5/px,shape_method='CONCAVE'); bpy.ops.object.mode_set(mode='OBJECT')
def bake(objs,px,floor):
    sc=bpy.context.scene; sc.render.engine='CYCLES'
    try: pr=bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type='METAL'; pr.get_devices(); [setattr(d,"use",d.type!='CPU') for d in pr.devices]; sc.cycles.device='GPU'
    except Exception: pass
    m=bpy.data.materials.new("bake"); m.use_nodes=True; nt=m.node_tree; nt.nodes.clear(); N=lambda t:nt.nodes.new("ShaderNode"+t); out=N("OutputMaterial"); em=N("Emission"); nt.links.new(em.outputs[0],out.inputs[0]); L=nt.links.new; geo=N("NewGeometry"); im=N("TexImage"); nt.nodes.active=im
    def mad(src,k,a): q=N("VectorMath"); q.operation='MULTIPLY_ADD'; L(src,q.inputs[0]); q.inputs[1].default_value=(k,)*3; q.inputs[2].default_value=(a,)*3; return q.outputs[0]
    at=N("Attribute"); at.attribute_name="pid"; ob=N("ObjectInfo"); cb=N("CombineXYZ"); L(at.outputs["Fac"],cb.inputs[0]); L(ob.outputs["Object Index"],cb.inputs[1]); cb.inputs[2].default_value=1.; co=N("CombineXYZ")
    for i,(d,ins) in enumerate(((.16,False),(.004,True),(.016,False))): q=N("AmbientOcclusion"); q.samples=2; q.inside=ins; q.only_local=ins; q.inputs["Distance"].default_value=d; L(q.outputs["AO"],co.inputs[i])
    tc=N("TexCoord")
    for i,o in enumerate(objs): o.pass_index=i; o.data.materials.clear(); o.data.materials.append(m)
    fl=None; res={}
    if floor is not None: bpy.ops.mesh.primitive_plane_add(size=8,location=(0,0,floor)); fl=bpy.context.object
    sc.render.bake.use_selected_to_active=False; sc.render.bake.margin=0; sc.render.bake.use_clear=False
    for k,src,spp in(("pos",mad(tc.outputs["Object"],1.,5.),1),("nor",mad(geo.outputs["Normal"],.5,.5),4),("idx",cb.outputs[0],1),("occ",co.outputs[0],64)):
        img=bpy.data.images.new(k,px,px,alpha=True,float_buffer=True); img.colorspace_settings.name='Non-Color'; img.generated_color=(0,0,0,0); im.image=img; sc.cycles.samples=spp; sc.cycles.use_denoising=False
        for ln in list(em.inputs[0].links): nt.links.remove(ln)
        L(src,em.inputs[0])
        for o in objs:      # each piece alone on the bench, so neighbours at the same origin do not shade it
            for q in objs: q.hide_render=q is not o
            bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active=o; bpy.ops.object.bake(type='EMIT',margin=0,use_clear=False)
        a=np.empty(px*px*4,F32); img.pixels.foreach_get(a); res[k]=a.reshape(px,px,4)[...,:3].copy(); bpy.data.images.remove(img)
    if fl: bpy.data.objects.remove(fl)
    for o in objs: o.hide_render=False
    return res
# ---- paint -----------------------------------------------------------------------------------------------------------------------
def vol(n,beta,seed):      # tileable cloud: 1/f noise, flattened to 0..1
    r=np.random.default_rng(seed); f=np.fft.rfftn(r.standard_normal((n,n,n)).astype(F32)); k=[np.fft.fftfreq(n)*n]*2+[np.fft.rfftfreq(n)*n]; Q=np.sqrt(k[0][:,None,None]**2+k[1][None,:,None]**2+k[2][None,None,:]**2); Q[0,0,0]=1; f*=Q**(-beta); f[Q<2.]=0; v=np.fft.irfftn(f,s=(n,n,n)).astype(F32); v=(v-v.mean())/v.std(); return np.clip(.5+v*.19,0,1).astype(F32)
_v={}
C=lambda *c:np.array(c,F32)
def unlift(a,m):      # the object shader lifts anything darker than old varnish off black; take that back out here, so the grain keeps its contrast
    L=np.where(a<=.04045,a/12.92,((a+.055)/1.055)**2.4); W=C(.2126,.7152,.0722); y0=np.linspace(0,.075,600); t=np.clip(1-y0/.07,0,1); k0=.030*t*t*(3-2*t); Y=L@W; Y2=Y+.015*np.exp(-Y/.020); L=L*(Y2/np.maximum(Y,1e-4))[:,None]; Y=Y2; y=np.interp(Y,y0+k0,y0); k=np.interp(y,y0,k0)[:,None]; y=np.maximum(y,.004)[:,None]; f=np.maximum((L-.3*k)/(1+.7*k/y),L*.10); L=np.where(((Y<.074)&(m<.5))[:,None],f,L); return np.where(L<=.0031308,L*12.92,1.055*L**(1/2.4)-.055).astype(F32)
class X:
    """the valid texels of one atlas"""
    def __init__(s,b,px,parts):
        s.px=px; s.ok=(b["idx"][...,2]>.9)&(np.abs(b["nor"]-.5).sum(-1)>.05); s.i=np.nonzero(s.ok.ravel())[0]; g=lambda k:b[k].reshape(-1,3)[s.i].astype(F32); s.P=g("pos")-5; n=g("nor")*2-1; s.N=n/np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-6); q=g("idx"); s.pid=np.round(q[:,0]).astype(np.int32); s.ob=np.round(q[:,1]).astype(np.int16); del b["pos"],b["nor"],b["idx"]
        o=s.blur(b["occ"]); s.ao=o[:,0]; s.edge=np.clip((1-o[:,1])*1.6-.1,0,1); s.crev=1-o[:,2]; n=len(s.i); s.c=np.zeros((n,3),F32); s.r=np.full(n,.6,F32); s.m=np.zeros(n,F32); s.h=np.zeros(n,F32); s.x,s.y,s.z=s.P.T; s.nx,s.ny,s.nz=s.N.T; s.up=np.clip(s.nz,0,1)
        k=len(parts)+1; s.parts=[{}]+parts; s.kind=np.array([""]+[p["kind"] for p in parts]); r=np.random.default_rng(len(parts)); s.rv=r.random((k,8)).astype(F32); ax=np.array([2]+[p["ax"] for p in parts]); fa=np.array([1]+[p["face"] for p in parts]); fa=np.where(fa==ax,(ax+1)%3,fa); ot=3-ax-fa; ln=np.arange(n); Q=s.P.copy()
        for i,p in enumerate(parts):
            if "R" in p: m=s.pid==i+1; Q[m]=s.P[m]@np.array(p["R"],F32)
        s.G=np.stack([Q[ln,ax[s.pid]],Q[ln,ot[s.pid]],Q[ln,fa[s.pid]]],1)      # along the grain, across the board, into the board
        cnt=np.maximum(np.bincount(s.pid,minlength=k),1); s.mid=np.stack([np.bincount(s.pid,weights=s.G[:,i],minlength=k)/cnt for i in range(3)],1).astype(F32); s.off=(r.random((k,3))*20).astype(F32)
    def blur(s,a,n=2):      # the bake is grainy: average with the neighbours on the same island
        w=s.ok.astype(F32); a=a*w[...,None]
        for _ in range(n):
            for ax in(0,1): a=a+np.roll(a,1,ax)+np.roll(a,-1,ax); w=w+np.roll(w,1,ax)+np.roll(w,-1,ax)
        return (a/np.maximum(w,1e-6)[...,None]).reshape(-1,3)[s.i]
    def on(s,*k):      # texels of these kinds, as an index list
        t=np.zeros(len(s.kind),bool)
        for n in k: t|=s.kind==n
        return np.nonzero(t[s.pid])[0]
    def n(s,size,seed=0,beta=1.9,q=None,st=(1,1,1),g=False):      # cloud whose largest blobs are about `size` metres; g: in the frame of the grain, new for every board
        k=(beta,seed%2)
        if k not in _v: _v[k]=vol(112,beta,seed%2+int(beta*10)).ravel()
        v=_v[k]; N=112; r=random.Random(seed); P_=(s.G if g else s.P); P_=P_ if q is None else P_[q]
        if g: P_=P_+s.off[s.pid if q is None else s.pid[q]]
        P_=P_*np.array(st,F32)*(N/4/size)+np.array([r.random()*N for _ in range(3)],F32); f=np.floor(P_); t=(P_-f); t=t*t*(3-2*t); I=f.astype(np.int32)%N; J=(I+1)%N; o=0
        for a,wa in((I[:,0],1-t[:,0]),(J[:,0],t[:,0])):
            for b,wb in((I[:,1],1-t[:,1]),(J[:,1],t[:,1])): ab=(a*N+b)*N; o=o+wa*wb*(v[ab+I[:,2]]*(1-t[:,2])+v[ab+J[:,2]]*t[:,2])
        return o
    def cells(s,size,seed=0,q=None,st=(1,1,1),g=False,wob=0.):      # cracked pattern: distance to the nearest crack in cells, and a number per flake
        P_=(s.G if g else s.P); P_=P_ if q is None else P_[q]
        if g: P_=P_+s.off[s.pid if q is None else s.pid[q]]
        p=P_*np.array(st,F32)/size+seed*7.3
        if wob: w=s.n(size*1.6,seed+31,1.5,q,st,g)-.5; w2=s.n(size*1.6,seed+32,1.5,q,st,g)-.5; p=p+np.stack([w,w2,w-w2],1)*wob
        b=np.floor(p); f1=np.full(len(p),9.,F32); f2=f1.copy(); id_=np.zeros(len(p),F32); Mx=np.array([[127.1,269.5,113.5],[311.7,183.3,271.9],[74.7,246.1,124.6]],F32)
        for i in(-1,0,1):
            for j in(-1,0,1):
                for k in(-1,0,1): c=b+np.array([i,j,k],F32); h=np.sin(c@Mx)*437.585; h=h-np.floor(h); d=np.linalg.norm(c+h-p,axis=1); near=d<f1; f2=np.where(near,f1,np.minimum(f2,d)); id_=np.where(near,h[:,0],id_); f1=np.minimum(f1,d)
        return f2-f1,id_
    def mix(s,q,w,c=None,r=None,m=None,h=None):
        w=np.clip(w,0,1).astype(F32)
        if c is not None: s.c[q]+=(np.asarray(c,F32)-s.c[q])*w[:,None]
        if r is not None: s.r[q]+=(r-s.r[q])*w
        if m is not None: s.m[q]+=(m-s.m[q])*w
        if h is not None: s.h[q]+=h*w
    def sat(s,q,k): g=s.c[q]@C(.30,.55,.15); s.c[q]=g[:,None]+(s.c[q]-g[:,None])*k      # old finishes go brown, not orange
    def mul(s,q,w,k): s.c[q]*=1-np.clip(w,0,1)[:,None]*(1-np.asarray(k,F32))
    def decal(s,img,cv,o,ax,ay,q,depth=.03):      # look a flat drawing up on the surface; ax, ay = its x and y in space
        d=s.P[q]-np.array(o,F32); ax,ay=np.array(ax,F32),np.array(ay,F32); u=(d@ax+cv.w/2)/cv.px-.5; v=(d@ay+cv.h/2)/cv.px-.5; g=(u>0)&(u<cv.nx-1.01)&(v>0)&(v<cv.ny-1.01)&(abs(d@np.cross(ax,ay))<depth); o_=np.zeros(len(q),F32); u,v=u[g],v[g]; i,j=u.astype(int),v.astype(int); a,b=u-i,v-j; o_[g]=(img[j,i]*(1-a)+img[j,i+1]*a)*(1-b)+(img[j+1,i]*(1-a)+img[j+1,i+1]*a)*b; return o_
    # -- wood: every stick is cut from its own place in a log
    def wood(s,q,early,late,ring=.006,seed=0,fig=1.,var=.10,quarter=0.,pore=1.,rel=1.):
        p=s.pid[q]; R=s.rv[p]; L,A_,B=(s.G[q]-s.mid[p]).T; sg=np.where(R[:,0]>.5,1.,-1.); qs=R[:,6]<quarter
        w1=(s.n(.30,seed+1,2.1,q,(.30,1,1),True)-.5)*.07*fig; w2=(s.n(.09,seed+2,1.9,q,(.18,1,1),True)-.5)*.018*fig
        pa=np.where(qs,sg*(.12+.2*R[:,1]),(R[:,1]-.5)*.14); pb=np.where(qs,(R[:,2]-.5)*.05,sg*(.018+.085*R[:,2])); rr_=np.hypot(A_-pa+w1+w2+(R[:,3]-.5)*.05*L,B-pb+w1*.5+(R[:,4]-.5)*.06*L)
        t=rr_/(ring*(.75+.6*R[:,5])); t=t+(s.n(.22,seed+3,1.6,q,(.1,1,1),True)-.5)*1.2; k=np.floor(t); f=t-k; hs=np.sin(k*12.9898+p*3.1)*43.7585; hs-=np.floor(hs)
        la=ss(.25,.88,f)*(1-ss(.93,1.,f))*(.55+.45*hs); fib=s.n(.05,seed+4,.85,q,(.018,1,1),True); f2=s.n(.012,seed+5,.6,q,(.03,1,1),True); po=ss(.60,.70,s.n(.022,seed+6,.55,q,(.05,1,1),True))*(1-la*.8)*pore*.7
        tone=1+(R[:,7]-.5)*2*var+(s.n(.5,seed+7,1.9,q,(.4,1,1),True)-.5)*.3; mx=np.clip(la*.72+(fib-.5)*1.15+(f2-.5)*.6+.12,0,1); s.c[q]=(np.asarray(early,F32)+(np.asarray(late,F32)-np.asarray(early,F32))*mx[:,None])*(tone*(1-.42*po))[:,None]; s.r[q]=.62+(fib-.5)*.2; s.m[q]=0; s.h[q]=(-po*.00013+(fib-.5)*.00012+la*.00005+(f2-.5)*.00007)*rel
        return la,fib,po
    def fleck(s,q,seed=0,c=(1.25,1.2,1.1),amt=1.):      # silver grain of quarter-sawn oak
        a=s.n(.030,seed+21,1.3,q,(1.5,.42,.42),True); w=ss(.60,.66,a)*(s.rv[s.pid[q]][:,6]<.75)*amt; s.c[q]*=1+w[:,None]*(np.asarray(c,F32)-1); s.r[q]-=w*.08; return w
    # -- finishes
    def shellac(s,q,film,seed=0,cell=.0075,gator=1.,gloss=.30,where=None):      # old varnish: it shrinks into islands, dirt fills the cracks between
        v=s.n(.35,seed+41,1.9,q); wh=np.clip(ss(.30,.72,v)*gator,0,1) if where is None else np.clip(where*(.45+.55*ss(.35,.6,v)),0,1); d,i=s.cells(cell,seed+3,q,(.62,1,1),True,.5); d2,_=s.cells(cell*.36,seed+5,q,(1,1,1),True,.4); th=.72+.5*(s.n(.06,seed+42,1.7,q)-.5)+(i-.5)*.30*wh; s.c[q]*=np.exp(np.log(np.asarray(film,F32))[None]*(th*(1+.25*wh))[:,None])
        k=(1-ss(.02,.085,d))*ss(.12,.5,wh); k2=(1-ss(.02,.09,d2))*wh*.4; dome=np.sqrt(np.clip(d*1.6,0,1)); s.h[q]=s.h[q]*(1-.55*wh)+wh*dome*.00017-k2*.00004+(s.n(.004,seed+43,1.,q)-.5)*.00003; s.r[q]=gloss+(v-.5)*.16+k*.34+k2*.10+(i-.5)*.10*wh; s.mul(q,k*.75,(.62,.56,.50)); s.mix(q,k*.35,(.085,.052,.030)); return wh,k
    def coat(s,q,coats,seed=0,bias=0.,cell=.016,crack=.6,brush=1.,patch=1.):
        """oil paint over wood, coat by coat from the top: (colour, roughness, how readily it goes). It cracks with the grain, lifts at the cracks, and goes in flakes. -> what is gone, per coat"""
        a=s.n(.16,seed+1,1.7,q,(.34,1,1),True); b=s.n(.022,seed+2,1.3,q,(.35,1,1),True); d,i=s.cells(cell,seed+1,q,(.45,1,1),True,.7); dd,ii=s.cells(cell*.33,seed+2,q,(.55,1,1),True,.5); D=a*.60*patch+.60*(1-patch)*.5+b*.30+(i-.5)*.10+(ii-.5)*.09+bias+s.edge[q]*.05; H=np.zeros(len(q),F32); left=np.ones(len(q),F32); gone=[]; bs=s.h[q].copy()
        cz=ss(.50,.66,s.n(.28,seed+3,1.8,q)+bias*.6)*crack; ck=(1-ss(.015,.075,d))*cz; ck2=(1-ss(.02,.12,dd))*cz*ss(.55,.75,b*.4+a*.6+bias)*.8; br=(s.n(.0085,seed+4,.7,q,(.022,1,1),True)-.5)*brush; col=s.c[q].copy(); ro=s.r[q].copy()
        for j in range(len(coats)-1,-1,-1):      # from the wood outwards
            c,r,e=coats[j]; t=.80-.22*e; g=ss(t,t+.006,D); on=1-g; v=s.n(.45,seed+7+j,1.9,q); k=np.asarray(c,F32)[None]*(1+(v-.5)[:,None]*.14+br[:,None]*.05); col+=(k-col)*on[:,None]; ro+=(r+(v-.5)*.14+br*.10-ro)*on; H+=on*.00019; H+=on*ss(t-.035,t,D)*.00022; near=g*(1-ss(t+.006,t+.03,D)); col*=1-near[:,None]*.38; gone.append(g)
        g=gone[-1]; s.c[q]=col; s.r[q]=ro; s.h[q]=bs*(.25+.75*g)+H+(1-g)*br*.00011-(1-g)*(ck*.00022+ck2*.00012); s.mul(q,(1-g)*ck*.62,(.50,.42,.34)); s.mul(q,(1-g)*ck2*.45,(.58,.50,.42)); return gone[::-1]+[ck]
    def soil(s,q,w,c=(.105,.078,.050),r=.42,k=.8): w=np.clip(w*(.75+.5*s.n(.011,77,1.2,q)),0,1); s.mul(q,w*k,(.68,.62,.53)); s.mix(q,w*k*.40,c,r)      # hands: a brown film, thick enough to shine
    def hollow(s,q,k=1.,c=(.40,.32,.24),seed=0): s.mul(q,np.clip(ss(.12,.62,s.crev[q])*(.6+.8*s.n(.05,seed+61,1.6,q)),0,1)*k,c)
    RU=((.300,.175,.105),(.185,.108,.075),(.41,.255,.145))
    def rust(s,q,w,seed=0,k=1.):
        n1=s.n(.03,seed+11,q=q); n2=s.n(.008,seed+12,1.4,q); c=C(*s.RU[0])+(C(*s.RU[1])-C(*s.RU[0]))*ss(.42,.62,n1)[:,None]; c=c+(C(*s.RU[2])-c)*(ss(.56,.72,n2)*.7)[:,None]; w=np.clip(w,0,1); s.c[q]+=(c*k-s.c[q])*w[:,None]; s.r[q]+=(.86+.08*n2-s.r[q])*w; s.m[q]*=1-w; s.h[q]+=w*((n2-.5)*.0005+(n1-.5)*.0004)
    def brass(s,q,seed=0,rub=0.,c=(.60,.42,.17)):      # gone brown, green in the corners, bright only where it is handled; rub 0..1 per texel
        a=s.n(.05,seed+1,q=q); b=s.n(.010,seed+2,1.3,q); s.c[q]=c; s.r[q]=.34; s.m[q]=.92; t=np.clip(ss(.25,.62,a*.6+b*.4)*1.0+.35-np.clip(rub+s.edge[q]*.5,0,1)*.9,0,1); s.mix(q,t*.80,(.17,.105,.052),.56,.55); s.mix(q,ss(.62,.72,b*.5+s.crev[q]*.45+.05)*.6,(.10,.135,.095),.8,.05); s.mul(q,ss(.25,.7,s.crev[q])*.7,(.35,.30,.24)); s.h[q]+=(b-.5)*.00012
    def nickel(s,q,seed=0,rub=0.):
        a=s.n(.05,seed+1,q=q); b=s.n(.012,seed+2,1.3,q); s.c[q]=(.58,.555,.51); s.r[q]=.32; s.m[q]=.82; cl=ss(.42,.62,a); s.r[q]+=cl*.18+(b-.5)*.16; s.mul(q,cl*.5,(.78,.73,.64)); w=ss(.56,.66,a*.6+b*.4+s.edge[q]*.12+rub*.1); s.mix(q,w*.8,(.45,.34,.18),.42,.7); s.mix(q,ss(.62,.72,b*.55+s.crev[q]*.5)*.85,(.16,.12,.08),.75,.1)
    def iron(s,q,seed=0,c=(.105,.100,.096),r=.55,rusty=.5):      # black japanned or bare forged iron, browned
        a=s.n(.12,seed+1,q=q); b=s.n(.005,seed+2,1.,q); s.c[q]=c; s.c[q]*=1+((a-.5)*.4+(b-.5)*.25)[:,None]; s.r[q]=r+(a-.5)*.2+(b-.5)*.14; s.m[q]=.25; s.h[q]+=(b-.5)*.0002; s.mix(q,s.edge[q]*ss(.4,.6,a)*.5,(.27,.255,.24),.40,.8); s.rust(q,ss(.66-.22*rusty,.78-.18*rusty,a*.55+b*.3+s.crev[q]*.18),seed,.85)
    def out(s,name):      # -> three images on disk
        px=s.px; ok=s.ok; H=np.zeros(px*px,F32); H[s.i]=s.h; H=H.reshape(px,px); Q=np.zeros((px*px,3),F32); Q[s.i]=s.P; Q=Q.reshape(px,px,3); G=[]
        for ax in(1,0):
            num=np.zeros((px,px),F32); den=np.zeros((px,px),F32)
            for sg in(1,-1): o2=np.roll(ok,-sg,ax)&ok; dp=np.linalg.norm(np.roll(Q,-sg,ax)-Q,axis=-1); o2&=dp<.012; num+=np.where(o2,(np.roll(H,-sg,ax)-H)*sg,0); den+=np.where(o2,dp,0)
            G.append(num/np.maximum(den,1e-7))
        gx,gy=G; n=np.stack([-gx,-gy,np.ones_like(gx)*1.35],-1)/1.35; n[...,:2]*=1.; n/=np.linalg.norm(n,axis=-1,keepdims=True); n=np.where(n[...,2:]<.5,n*[.6,.6,1],n); n/=np.linalg.norm(n,axis=-1,keepdims=True); full=lambda a:(lambda z:(z.__setitem__(s.i,a),z.reshape(px,px,-1))[1])(np.zeros((px*px,a.shape[1]),F32))
        print("DENSITY",name,"px per metre: median %d, lowest tenth %d"%tuple(1/np.percentile(den.ravel()[s.i]/2,[50,90])),"used %.2f"%ok.mean())
        al=unlift(np.clip(s.c,.012,.95),s.m); orm=np.stack([np.clip(s.ao*(1-s.crev*.25),0,1),np.clip(s.r,.05,1),np.clip(s.m,0,1)],1); P_={}
        for k,a,bg in(("albedo",full(al),al.mean(0)),("normal",n*.5+.5,(.5,.5,1)),("orm",full(orm),(1,.7,0))): P_[k]=save(f"{name}_{k}",a,ok,bg,k=="normal",k!="albedo")
        return P_
def strokes(s,q,segs,ij=(0,1),soft=.0005):      # scratches and cuts: (a0,b0,a1,b1,half width)
    X_,Y=s.P[q,ij[0]],s.P[q,ij[1]]; o=np.zeros(len(q),F32)
    for a0,b0,a1,b1,w in segs:
        m=w+soft*3; k=np.nonzero((X_>min(a0,a1)-m)&(X_<max(a0,a1)+m)&(Y>min(b0,b1)-m)&(Y<max(b0,b1)+m))[0]; dx,dy=a1-a0,b1-b0; t=np.clip(((X_[k]-a0)*dx+(Y[k]-b0)*dy)/(dx*dx+dy*dy+1e-12),0,1); d=np.hypot(X_[k]-a0-t*dx,Y[k]-b0-t*dy); o[k]=np.maximum(o[k],(1-ss(w,w+soft,d))*(1-.6*t))
    return o
def save(name,a,ok,bg,png,raw,q=93,alpha=False):
    a=a.astype(F32); py,px=a.shape[:2]
    if name.endswith("normal"): a[...,2]=1.      # the game keeps x and y and works z out
    if ok is not None:
        w=ok.copy()
        for _ in range(16):      # bleed the edges outward for the mip levels
            acc=np.zeros_like(a); cn=np.zeros((py,px),F32)
            for dy,dx in((0,1),(0,-1),(1,0),(-1,0)): m=np.roll(w,(dy,dx),(0,1)); acc+=np.roll(a,(dy,dx),(0,1))*m[...,None]; cn+=m
            f=(~w)&(cn>0); a[f]=acc[f]/cn[f][:,None]; w|=f
        a[~w]=bg
    im=bpy.data.images.new(name,px,py,alpha=alpha); im.colorspace_settings.name='Non-Color' if raw else 'sRGB'; o=np.ones((py,px,4),F32); o[...,:a.shape[2]]=a; im.pixels.foreach_set(o.ravel()); im.file_format='PNG' if png else 'JPEG'; f=f"{CACHE}/{name}.{'png' if png else 'jpg'}"; im.filepath_raw=f; im.save(quality=q) if not png else im.save(); bpy.data.images.remove(im); return f
# ==== doors: .90 x 2.20 x .044, hinge at x=0, half modelled and mirrored so both faces are dressed alike ==============================
DT=.022; MIR=Matrix.Diagonal((1,-1,1,1)); KX,KZ=.825,.955
def hinges(p,zs):
    for z in zs:
        p.g=0; p.bar((-.0006,-DT,z-.05),(.0012,0,z+.05),K('br'),.0004,1,skip='y+ x+'); p.nails([(-.0006,-.014,z+k) for k in(-.04,-.013,.014,.041)],.0034,K('br'),(-1,0,0),.0004,8,.7)
        p.g=5      # the barrel is on one side only
        for i in range(5): p.lathe([(.0062,.0003),(.0066,.0012),(.0066,.0186),(.0062,.0195)],K('br'),(-.0035,-DT-.0052,z-.05+i*.02),10)
        for sg in(-1,1): p.lathe([(.0045,0),(.0068,.0015),(.0055,.0035),(.0066,.0065),(.0060,.0100),(.0035,.0135),(0,.015)],K('br'),(-.0035,-DT-.0052,z+sg*.05),10,(0,0,sg))
    p.g=0
def lockedge(p):
    p.bar((.8985,-.0125,.855),(.9005,0,1.055),K('br'),.0004,1,skip='y+ x-'); p.bar((.900,-.0062,.944),(.9085,0,.966),K('br'),.0012,2,skip='y+ x-'); p.bar((.900,-.0050,.868),(.9012,0,.898),K('br'),.0005,1,skip='y+ x-'); p.nails([(.9005,-.006,.862),(.9005,-.006,1.047)],.0034,K('br'),(1,0,0),.0004,8,.7)
KNOB=[(.0112,.004),(.0104,.012),(.0100,.024),(.0128,.0305),(.0185,.0335),(.0250,.0380),(.0285,.0450),(.0280,.0520),(.0235,.0575),(.0150,.0610),(.0060,.0622),(0,.0624)]
def knob(p,kind,y=-DT,n=32): p.lathe([(.0145,.0),(.0145,.0055),(.0125,.0075),(.0112,.0078)],K('br'),(KX,y-.003,KZ),24,(0,-1,0),w=1.3); p.lathe(KNOB[:3]+[(.0135,.0302),(.0150,.0312)],K('br'),(KX,y,KZ),24,(0,-1,0),w=1.3); p.lathe([(.0140,.0308)]+KNOB[4:],K(kind),(KX,y,KZ),n,(0,-1,0),.003,1,w=1.6)
def frame(p,kind,rails,st=.118,mu=.105,H=2.2,W=.9,cols=True):
    p.bar((0,-DT,0),(st,0,H),K(kind),.0022,3,skip='y+'); p.bar((W-st,-DT,0),(W,0,H),K(kind),.0022,3,skip='y+')
    for a,b in rails: p.bar((st,-DT,a),(W-st,0,b),K(kind,'x'),.0009,1,skip='y+ x- x+')
    o=[]
    for (a,b),(c,d) in zip(rails,rails[1:]):
        o.append(((st,W/2-mu/2),(W/2+mu/2,W-st),b,c))
    return o
def core(p,x0,x1,z0,z1): p.bar((x0,-.0045,z0),(x1,0,z1),K('hole'),0,skip='y+',w=.12)      # a dark heart, or daylight shows as white hairlines where the joints meet
def muntin(p,kind,b,c,mu=.105,W=.9): p.bar((W/2-mu/2,-DT,b),(W/2+mu/2,0,c),K(kind),.0009,1,skip='y+ z- z+')
@S("doors",2048,compose={"door_dark":[("dark",(0,1),[Matrix(),MIR]),("dark",(5,),[Matrix()])],"door_glass":[("dark",(0,),[Matrix(),MIR]),("dark",(5,),[Matrix()]),("light",None,[Matrix(),MIR])]})
def build():
    p=P("dark",[(2,.62),(2,1.24),(2,1.72)]); O=frame(p,'dk',[(0,.25),(.80,1.0),(2.082,2.2)])
    for i,(l,r,b,c) in enumerate(O):
        p.g=i; muntin(p,'dk',b,c)
        for x0,x1 in(l,r):
            p.mould(x0,x1,b,c,ogee(.013,.0105)+[(.0133,.0135)],'dkm',-DT,cuts=(.62,1.24,1.72)); p.panel(x0+.012,x1-.012,b+.012,c-.012,-DT+.0132,'dkp',field=(.034,.0065,.0018))
    core(p,.05,.85,.95,2.15); p.g=0; core(p,.05,.85,.04,.95); [core(p,*i) for i in((.03,.110,.95,2.16),(.790,.87,.95,2.16),(.110,.790,2.09,2.16))]; hinges(p,(.30,1.12,1.97)); lockedge(p)
    pl=[(KX+q.x,KZ-.050+q.y) for q in rnd([(-.0275,-.088,0),(-.011,-.103,0),(.011,-.103,0),(.0275,-.088,0),(.0275,.080,0),(.011,.095,0),(-.011,.095,0),(-.0275,.080,0)],.006,4,True)]
    p.plate([pl,key(KX,KZ-.070,1.05)[::-1]],(DT-.0005,DT+.0032),K('brp'),.0013,FRONT,3,w=1.7); p.bar((KX-.012,-DT-.0004,KZ-.098),(KX+.012,-DT+.002,KZ-.055),K('hole'),0,skip='y+ x- x+ z- z+'); p.nails([(KX,-DT-.0032,KZ+.034),(KX,-DT-.0032,KZ-.139)],.0042,K('br'),h=.0011,n=14); knob(p,'brk')
    q=P("light",[(2,1.24),(2,1.72)]); q.mould(.118,.782,1.0,2.082,[(-.015,.0),(-.015,-.0035),(-.0125,-.0065),(-.0085,-.0088),(-.0035,-.0094),(.0015,-.0080),(.0045,-.0050),(.0055,-.0040),(.0065,-.0040),(.0090,.0010),(.0135,.0068),(.0190,.0098),(.0200,.0098),(.0200,.0200)],'dkm',-DT,cuts=(1.24,1.72)); return [p.done(),q.done()]
def plate_art():      # Eastlake: reeded borders, a sunflower at each end
    c=Cv(.060,.210,.0002); c.rect((0,-.004),.047,.180,.008,line=.0007); c.rect((0,-.004),.041,.174,.006,line=.0004)
    for z in(.066,-.076):
        for i in range(10): a=i*pi/5; c.leaf((.0035*math.cos(a),z+.0035*math.sin(a)),(.0135*math.cos(a),z+.0135*math.sin(a)),.0021)
        c.disc((0,z),.0030); c.ring((0,z),.0158,.0006)
    for sg in(-1,1):
        for k in range(5): c.leaf((sg*.004,-.052+k*.0001),(sg*(.016-.001*k),-.040+k*.012-.02*(k==0)),.0016)
        for z0 in(.034,-.046): c.scroll((sg*.0135,z0),.0042,pi/2,1.1*sg,.0007,.0005)
    return c
@S("doors",2048)
def paint(s):
    w=s.on('dk','dkp','dkm'); x,z=s.x[w],s.z[w]; la,fib,po=s.wood(w,(.40,.262,.155),(.205,.120,.067),.0055,3,1.,.12); kn=np.exp(-(((x-.83)/.075)**2+((z-.96)/.16)**2)); n1=s.n(.12,5,1.7,w); n2=s.n(.03,6,1.5,w)
    near=ss(.35,.8,kn+(n1-.5)*.6); foot=ss(.26,.02,z+(n1-.5)*.16); lock=ss(.045,.004,.9-x)*ss(.35,.6,n1); wh,k=s.shellac(w,(.71,.605,.475),9,.0068,1.,.30); s.sat(w,.92); s.c[w]*=C(1.03,1.0,.90); bare=np.clip(ss(.50,.62,(n2*.5+n1*.5)+near*.20+foot*.16+lock*.30-.29+s.edge[w]*.18),0,1)
    s.mix(w,bare*.62,(.36,.235,.14),.60); s.soil(w,np.clip(near*1.1,0,1)*ss(.2,.5,n1),(.085,.055,.034),.30,.85); scr=ss(.70,.76,s.n(.05,8,1.1,w,(.10,1,1.6)))*foot; s.mix(w,scr*.55,(.44,.33,.22),.75,h=-.00012); s.hollow(w,.75,(.34,.27,.20),3); s.mix(w,ss(.66,.78,s.n(.08,14,1.6,w,(1,1,.25)))*foot*.5,(.10,.075,.055),.7)
    b=s.on('br'); s.brass(b,2); b=s.on('brk'); d=np.hypot(s.x[b]-KX,s.z[b]-KZ); s.brass(b,4,ss(.012,.026,d)*.8); s.h[b]+=ss(.0012,.0004,abs(d-.0165))*-.0003
    b=s.on('brp'); s.brass(b,6,.12); c=plate_art(); d=s.decal(c.ink(3.),c,(KX,-DT-.003,KZ-.050),(1,0,0),(0,0,1),b); s.h[b]+=d*.00055; gr=(1-d)*ss(.0265,.022,abs(s.x[b]-KX)); s.mul(b,gr*.55,(.42,.36,.28)); s.mix(b,d*.55,(.50,.345,.145),.36,.9)
    h=s.on('hole'); s.c[h]=(.012,.010,.009); s.r[h]=.9
def etched(name,W,H,sz=(1024,1688)):      # acid-etched light: frosted field, clear drawing, fifty years of weather on it
    c=Cv(W,H,W/sz[0]); hh=H/2; ww=W/2
    c.rect((0,0),W-.050,H-.050,.0,line=.0016); c.rect((0,0),W-.066,H-.066,0,line=.0007)
    f=Cv(W,H,W/sz[0]); f.rect((0,0),W-.130,H-.130,.05,line=.0030)      # ornament, drawn on the right half and folded
    FERN=[]
    for sg in(-1,1):
        f.scroll((ww-.115,sg*(hh-.115)),.045,-sg*pi*.25,1.35*sg,.0042,.0016); f.scroll((ww-.180,sg*(hh-.092)),.030,0,1.2*sg,.0030,.0012); f.scroll((ww-.092,sg*(hh-.185)),.030,pi/2,-1.2*sg,.0030,.0012)
        for i in range(3): a=sg*pi*.25+(i-1)*.62; o=(ww-.128,sg*(hh-.128)); l=.092 if i==1 else .066; e=(o[0]-l*math.cos(a),o[1]-l*math.sin(a)); FERN.append((o,((o[0]+e[0])/2+.008*(i-1)*sg,(o[1]+e[1])/2-.008*(i-1)),e,.015 if i==1 else .011))
    m=Cv(W,H,W/sz[0])      # the vase of flowers in the middle
    m.line([(0,-.196),(.040,-.196),(.046,-.190)],.0030,.0016); b=[np.array(i) for i in((.0,-.186),(.022,-.184),(.008,-.166),(.040,-.146),(.064,-.110),(.052,-.074),(.036,-.062),(.060,-.050))]
    for _ in range(4): b=[b[0]]+[q for u,v in zip(b,b[1:]) for q in(u*.75+v*.25,u*.25+v*.75)]+[b[-1]]      # corners cut till they are curves
    m.line([tuple(i) for i in b],.0022); m.line([(0,-.050),(.058,-.050)],.0022); m.line([(0,-.110),(.054,-.110)],.0016); m.line([(0,-.090),(.056,-.090)],.0016); m.scroll((.080,-.085),.026,pi*.8,-1.2,.0032,.0014)
    def fern(k,a,b,d,L,n=15):      # a frond: rib, and leaflets that shorten to the tip
        q=[(1-t)**2*np.array(a)+2*t*(1-t)*np.array(b)+t*t*np.array(d) for t in np.linspace(0,1,n+2)]; k.line([tuple(i) for i in q],.0013,.0004)
        for i in range(2,n+1):
            u=q[i+1]-q[i-1]; u=u/np.linalg.norm(u); l=L*math.sin(pi*min(1,(i/(n+1))**.75*.94+.06))**.8+.005
            for sg in(-1,1): v=np.array((u[0]*.62-sg*u[1]*.78,sg*u[0]*.78+u[1]*.62)); k.leaf(tuple(q[i]+v*.0014),tuple(q[i]+v*l),.0011+l*.105)
    for a,b,d,L in(((0,-.05),(.0,.07),(.0,.205),.036),((.006,-.05),(.022,.09),(.082,.170),.032),((.012,-.05),(.060,.060),(.150,.095),.030),((.020,-.05),(.090,.015),(.168,.000),.026),((.030,-.05),(.085,-.020),(.128,-.070),.018)): fern(m,a,b,d,L)
    for q in FERN: fern(f,*q,n=9)
    f.fold()
    for i in range(27): t=-pi/2+pi*(i+.5)/27; m.disc((.232*math.cos(t),.010+.318*math.sin(t)),.0030 if i%3 else .0050)      # a string of beads round it
    m.line([(.248*math.cos(t),.010+.334*math.sin(t)) for t in np.linspace(-pi/2,pi/2,40)],.0010)
    m.fold(); clear=np.maximum.reduce([c.ink(1.6),f.ink(1.6),m.ink(1.6)]); edge=ss(.014,.010,np.minimum(ww-abs(c.x),hh-abs(c.y))); y01=(c.y+hh)/H; r=np.random.default_rng(3)
    v=vol(112,1.6,9); w=vol(112,.7,10); smp=lambda q,sx,sy,k:q[np.floor((c.y+9)*sy).astype(int)%112,np.floor((c.x+9)*sx).astype(int)%112,k]
    def cl(q,sx,sy,k): a=lambda X,Y:q[Y%112,X%112,k]; u=(c.x+9)*sx; t=(c.y+9)*sy; i,j=np.floor(u).astype(int),np.floor(t).astype(int); fu,ft=u-i,t-j; return ((a(i,j)*(1-fu)+a(i+1,j)*fu)*(1-ft)+(a(i,j+1)*(1-fu)+a(i+1,j+1)*fu)*ft).astype(F32)
    cloud=cl(v,60,60,3); runs=cl(v,420,18,7)*.6+cl(v,1100,30,40)*.4; fine=cl(w,2200,2200,5); ex=np.minimum(ww-abs(c.x),hh-abs(c.y)); foot=np.exp(-y01*H/.05)+.7*np.exp(-ex/.014)
    dirt=np.clip(.10+.35*ss(.50,.72,runs)+.25*ss(.45,.75,cloud)+foot*.75*(.6+.8*fine)+.35*ss(.66,.74,fine)*ss(.4,.6,cloud),0,1); fr=(1-clear)*(1-edge*0)
    al=np.clip(.16+fr*.62+dirt*.55,0,.97); col=C(.60,.625,.60)*fr[...,None]+C(.33,.36,.34)*(1-fr[...,None]); col=col*(1-dirt[...,None]*.75)+C(.30,.265,.20)*dirt[...,None]*.75; col*=(1+(fine-.5)*.10)[...,None]; ro=np.clip(.05+fr*.72+dirt*.45,0,1); hgt=clear*-.00010+fr*(fine-.5)*.00005+(cloud-.5)*.0016
    crack=Cv(W,H,W/sz[0]); q=[(ww-.0,-hh+.17)]; rn=random.Random(4)
    while q[-1][0]>-ww and q[-1][1]>-hh and len(q)<26: q.append((q[-1][0]-.030,q[-1][1]-.004-.0009*len(q)+rn.uniform(-.004,.004)))      # one old crack across a corner
    crack.line(q,.0004); k=crack.ink(1.5); al=np.clip(al+k*.35,0,1); col=col*(1-k[...,None]*.3)+C(.75,.8,.78)*k[...,None]*.3; hgt=hgt-k*.0002
    gy,gx=np.gradient(hgt,W/sz[0]); n=np.stack([-gx,-gy,np.ones_like(gx)],-1); n/=np.linalg.norm(n,axis=-1,keepdims=True)
    half=lambda a:a[:a.shape[0]//2*2,:a.shape[1]//2*2].reshape(a.shape[0]//2,2,a.shape[1]//2,2,-1).mean((1,3)); orm=np.stack([np.ones_like(ro),ro,np.zeros_like(ro)],-1)
    return material("own_"+name,dict(albedo=save(name+"_albedo",np.concatenate([col,al[...,None]],-1),None,0,True,False,alpha=True),normal=save(name+"_normal",half(n*.5+.5),None,0,True,True),orm=save(name+"_orm",half(orm),None,0,False,True)),True)
def pane(x0,x1,z0,z1,y,m,flip):
    me=bpy.data.meshes.new("pane"); v=[(x0,y,z0),(x1,y,z0),(x1,y,z1),(x0,y,z1)]; u=[(0,0),(1,0),(1,1),(0,1)]; o=(0,3,2,1) if flip else (0,1,2,3); me.from_pydata(v,[],[o]); me.uv_layers.new(name="UVMap").data.foreach_set("uv",[c for i in o for c in u[i]]); me.materials.append(m); q=bpy.data.objects.new("pane",me); bpy.context.collection.objects.link(q); return q
@S("doors",2048)
def extra(): m=etched("etched_glass",.664,1.082); return {"door_glass":[pane(.120,.780,1.002,2.080,-.0012,m,False),pane(.120,.780,1.002,2.080,.0012,m,True)]}
@S("white",2048,compose={"door_white":[("whited",(0,),[Matrix(),MIR]),("whited",(5,),[Matrix()])]})
def build():
    p=P("whited",[(2,.62),(2,1.24),(2,1.72)]); O=frame(p,'wh',[(0,.245),(.80,.98),(1.60,1.705),(2.082,2.2)])
    for l,r,b,c in O:
        muntin(p,'wh',b,c)
        for x0,x1 in(l,r): p.mould(x0,x1,b,c,ogee(.0135,.0105)+[(.0145,.0105),(.0155,.0130)],'whm',-DT,cuts=(.62,1.24,1.72)); p.panel(x0+.0145,x1-.0145,b+.0145,c-.0145,-DT+.0128,'whp')
    core(p,.05,.85,.04,2.16); hinges(p,(.30,1.12,1.97)); lockedge(p)
    p.lathe([(.0290,-.0005),(.0290,.0016),(.0262,.0030),(.0245,.0026),(.0215,.0046),(.0165,.0052),(.013,.0052)],K('br'),(KX,-DT,KZ),32,(0,-1,0),w=1.6); knob(p,'knob'); p.nails([(KX+.0235*sg,-DT-.0030,KZ) for sg in(-1,1)],.0030,K('br'),h=.0010,n=12)
    p.plate([oval(KX,KZ-.076,.0135,.0235),key(KX,KZ-.071)[::-1]],(DT-.0005,DT+.0024),K('br'),.0009,FRONT,2,w=1.6); p.bar((KX-.010,-DT-.0004,KZ-.095),(KX+.010,-DT+.002,KZ-.060),K('hole'),0,skip='y+ x- x+ z- z+')
    c=[(KX+.0085*math.sin(a)*(1 if a<pi else 1)+.0,KZ-.0555-.012*(1-math.cos(a))) for a in np.linspace(0,2*pi,20,endpoint=False)]; R=T3((KX,0,KZ-.0555))@RY(.62)@T3((-KX,0,-(KZ-.0555))); p.plate([c],(DT+.0026,DT+.0040),K('br'),.0006,R@FRONT,2,w=1.4); p.nails([(KX,-DT-.0040,KZ-.0555)],.0026,K('br'),h=.0012,n=12); return [p.done()]
@S("white",2048)
def paint(s):
    w=s.on('wh','whp','whm'); x,z=s.x[w],s.z[w]; s.wood(w,(.50,.40,.285),(.33,.235,.15),.0060,3,1.,.10); s.mul(w,ss(.4,.7,s.n(.2,33,1.7,w))*.6,(.74,.76,.78)); mo=np.isin(s.kind[s.pid[w]],('whm',)); n1=s.n(.12,5,1.7,w); kn=np.exp(-(((x-.83)/.070)**2+((z-.945)/.125)**2)); foot=ss(.24,.0,z)
    bias=foot*.13+ss(.030,.0,.9-x)*.10+ss(.02,.0,x)*.05+kn*.10-mo*.05+s.edge[w]*.05-.015
    g=s.coat(w,[((.735,.705,.620),.40,.34),((.500,.545,.455),.50,.16),((.335,.215,.125),.62,.05)],7,bias,.017,.85); keep=1-g[0]
    s.mul(w,keep*ss(.40,.70,s.n(.55,9,1.9,w))*.55,(.93,.87,.74)); s.mul(w,keep*ss(.58,.70,s.n(.10,15,1.6,w,(2.2,1,.22)))*ss(1.4,.1,z)*.40,(.80,.70,.54))      # yellowed by smoke, streaked by damp
    s.soil(w,ss(.30,.85,kn+(n1-.5)*.75)*keep,(.200,.150,.095),.34,.62); s.soil(w,ss(.40,.9,np.exp(-(((x-.86)/.045)**2+((z-1.28)/.15)**2))+(n1-.5)*.8)*keep,(.26,.205,.14),.40,.35)
    sc=ss(.69,.74,s.n(.055,8,1.1,w,(.8,1,3.2)))*ss(.30,.06,z+(n1-.5)*.12); s.mix(w,sc*keep*.6,(.13,.115,.10),.55); s.hollow(w,.80,(.46,.38,.28),3); s.mul(w,ss(.10,.0,z)*ss(.3,.6,n1)*.5,(.60,.52,.42))
    b=s.on('br'); s.brass(b,2); e=b[(s.x[b]<.05)|(s.x[b]>.897)]; pt=ss(.44,.50,s.n(.03,21,1.4,e)); s.mix(e,pt*(1-s.edge[e])*(s.x[e]<.05),(.70,.67,.585),.45,0.,.0002)      # hinges were painted with the door
    k=s.on('knob'); a=s.n(.018,3,1.5,k,(1,1,2.6)); v=s.n(.010,4,1.2,k); s.c[k]=C(.115,.060,.032)+(C(.36,.205,.10)-C(.115,.060,.032))*ss(.42,.62,a)[:,None]; s.c[k]*=(1+(v-.5)*.5)[:,None]; s.r[k]=.14+.22*ss(.5,.7,v); d,_=s.cells(.006,3,k); s.mul(k,(1-ss(.02,.07,d))*.35,(.4,.35,.3))      # brown mineral knob, crazed
    h=s.on('hole'); s.c[h]=(.012,.010,.009); s.r[h]=.9
# ==== ledged and braced board door .90 x 2.00, and the dumbwaiter's car ================================================================
LED=(.235,1.165,1.800)
@S("plank",2048,compose={"door_plank":[("plankd",(0,),[Matrix(),MIR]),("plankd",(1,),[Matrix()])],"dumbwaiter_car":[("car",None,[Matrix()])]})
def build():
    p=P("plankd",[(2,.50),(2,1.0),(2,1.50)],.60); R=random.Random(4); W=[.148,.139,.163,.144,.158,.148]; x=0
    for i,w in enumerate(W):
        y=-.0140-R.uniform(-.0011,.0011); p.bar((x+.0009,y,[.004,.0,.007,.002,.005,.003][i]),(x+w-.0009,0,2.0-[0,.002,.0,.004,.001,.0][i]),K('bd'),.0034,1,skip='y+')
        for z in LED:
            for k in(.27,.73): p.g=1; p.nails([(x+w*k+R.uniform(-.006,.006),y-.0002,z+R.uniform(-.014,.014))],.0062,K('ir'),h=.0026,n=9,w=.9); p.g=0
        x+=w
    p.g=1
    for z in LED: p.bar((.035,.0135,z-.060),(.865,.0405,z+.060),K('bdl','x'),.0045,2,skip='y-')
    for a,b in((LED[0],LED[1]),(LED[1],LED[2])):
        A_=V((.10,0,a+.060)); B=V((.74,0,b-.060)); d=B-A_; p.M=T3(A_)@RY(-math.atan2(d.z,d.x)); c=.052; L=d.length; an=math.atan2(d.z,d.x); s0=c/math.tan(an); s1=c/math.tan(an)
        o=[(s0,c),(-s0,-c),(L-s1,-c),(L+s1,c)]; p.plate([[(u,v) for u,v in o]],(-.0385,-.0135),K('bdl','x'),.003,FRONT,2); p.M=None
    R=random.Random(9); x=0
    for w in W:      # the points hammered over on the inside
        for z in LED:
            for k in(.27,.73): a=R.uniform(-.5,.5)+pi/2*(R.random()<.4); c=V((x+w*k+R.uniform(-.006,.006),.0412,z+R.uniform(-.014,.014))); d=V((math.cos(a),0,math.sin(a))); p.tube([c-V((0,.002,0)),c+V((0,.0008,0)),c+d*.005+V((0,.0010,0)),c+d*.013-V((0,.0012,0))],.0017,K('ir'),5,w=.8)
        x+=w
    for z in(LED[0],LED[2]):      # strap hinges
        o=[(k.x,k.y) for k in rnd([(.004,-.021,0),(.06,-.020,0),(.36,-.011,0),(.385,-.019,0),(.425,0,0),(.385,.019,0),(.36,.011,0),(.06,.020,0),(.004,.021,0)],[0,.02,.01,.008,.004,.008,.01,.02,0],4,True)]
        p.plate([[(-a,z+b) for a,b in o]],(.0400,.0445),K('ir'),.0012,T3((0,0,0))@RZ(pi)@FRONT,1,w=1.1); p.lathe([(.0078,-.036),(.0084,-.034),(.0084,.034),(.0078,.036)],K('ir'),(-.002,.0440,z),12); p.lathe([(.006,0),(.009,.003),(.006,.008),(0,.0095)],K('ir'),(-.002,.0440,z+.036),12); p.nails([(q,.0440,z) for q in(.045,.13,.215,.30,.392)],.0068,K('ir'),(0,1,0),.0030,10)
    # rim lock on the inside, plate and knob both sides
    p.bar((.795,.0135,.862),(.893,.0350,1.010),K('ir'),.0022,2,skip='y-',w=1.3); p.bar((.889,.0130,.858),(.8935,.0365,1.014),K('ir'),.0008,1,skip='y-',w=1.1); p.nails([(a,.0350,b) for a,b in((.805,.872),(.805,1.000),(.882,.872),(.882,1.000))],.0042,K('ir'),(0,1,0),.0016,10); p.bar((.893,.0185,.945),(.9000,.0310,.966),K('ir'),.0015,1); p.lathe([(.0165,0),(.0165,.0016),(.0135,.0032),(.0105,.0036)],K('ir'),(KX,.0345,KZ),24,(0,1,0),w=1.2)
    p.plate([oval(-KX,KZ-.058,.0115,.0190,24),key(-KX,KZ-.054,.85)[::-1]],(.0345,.0366),K('br'),.0007,RZ(pi)@FRONT,1,w=1.4); p.bar((KX-.009,.0340,KZ-.075),(KX+.009,.0352,KZ-.042),K('hole'),0,skip='y- x- x+ z- z+')
    p.plate([oval(KX,KZ-.058,.0145,.0230,28),key(KX,KZ-.054,1.)[::-1]],(.0150,.0180),K('ir'),.0009,FRONT,1,w=1.4); p.bar((KX-.010,-.0156,KZ-.077),(KX+.010,-.013,KZ-.040),K('hole'),0,skip='y+ x- x+ z- z+'); p.nails([(KX,-.018,KZ-.0385),(KX,-.018,KZ-.0775)],.0026,K('ir'),h=.001,n=8)
    p.g=0; p.lathe([(.0300,-.001),(.0300,.0025),(.0250,.0050),(.0165,.0060),(.0125,.0100),(.0112,.0105)],K('ir'),(KX,-.0148,KZ),28,(0,-1,0),w=1.3); knob(p,'jet',-.0148,28)
    q=P("car",[(1,0.)],.60); q.k=.55; R=random.Random(6); H=.835
    def boards(a,b,n,f):      # beaded boards from a to b
        e=[a+(b-a)*i/n for i in range(n+1)]
        for i in range(n): f(e[i]+.0006,e[i+1]-.0006,R.uniform(-.0009,.0009))
    boards(-.43,.43,6,lambda u,v,d:q.bar((u,-.398,-.003+d),(v,.398,.024+d),K('cb','y','z'),.0022,1,w=1.)); boards(-.43,.43,6,lambda u,v,d:q.bar((u,-.398,H+d),(v,.398,H+.022+d),K('cb','y','z'),.0022,1,w=.7))
    for sg in(-1,1):
        lo,hi=(-.4320,-.4120) if sg<0 else(.4120,.4320); boards(-.355,.355,6,lambda u,v,d:q.bar((lo+d,u,.022),(hi+d,v,H+.002),K('cb','z','x'),.0024,1,w=.8))
        for y0,y1 in((-.400,-.355),(.355,.400)): q.bar((sg*.4335-(.045 if sg>0 else 0),y0,.022),(sg*.4335+(.045 if sg<0 else 0),y1,H+.002),K('cb','z','x'),.007,2,w=.8)
        for z in(.30,.575): q.bar((sg*.4120-(.020 if sg>0 else 0),-.355,z),(sg*.4120+(.020 if sg<0 else 0),.355,z+.030),K('cb','y','x'),.0035,2,w=.8); q.nails([(sg*.392,y,z+.015) for y in(-.29,-.06,.17,.31)],.0040,K('ir'),(-sg,0,0),.0010,8)
        q.bar((sg*.4335-.0020,-.30,-.004),(sg*.4335+.0020,-.262,.880),K('ir','z','x'),.0008,1,w=.6); q.bar((sg*.4335-.0020,.262,-.004),(sg*.4335+.0020,.30,.880),K('ir','z','x'),.0008,1,w=.6)
    boards(-.389,.389,6,lambda u,v,d:q.bar((u,.378+d,.022),(v,.397+d,H+.002),K('cb'),.0024,1,w=.9))
    q.bar((-.410,-.4,.0245),(.410,-.376,.050),K('cb','x'),.006,2); q.bar((-.45,-.032,.860),(.45,.032,.915),K('cb','x'),.005,2,w=.6); q.bar((-.45,-.036,.914),(.45,.036,.919),K('ir','x','z'),.001,1,w=.5); q.lathe([(.034,0),(.034,.005),(.020,.007),(.020,.018),(.0115,.0185),(.0115,.060)],K('ir'),(0,0,.918),16); q.tube([(.016*math.cos(a),0,.984+.016*math.sin(a)) for a in np.linspace(0,2*pi,14,endpoint=False)],.0058,K('ir'),7,closed=True)
    return [p.done(),q.done()]
@S("plank",2048)
def paint(s):
    w=s.on('bd','bdl'); x,y,z=s.x[w],s.y[w],s.z[w]; la,fib,po=s.wood(w,(.455,.345,.235),(.275,.190,.120),.0052,3,1.4,.16,rel=1.6); n1=s.n(.16,5,1.8,w); n2=s.n(.03,6,1.5,w); gr=ss(.35,.70,s.n(.5,7,1.9,w)); lum=s.c[w].mean(1,keepdims=True); s.c[w]+=((lum*C(1.02,.98,.92))-s.c[w])*(.35+.40*gr)[:,None]; s.r[w]=.80; s.h[w]+=(la-.5)*.00016
    kn=np.zeros(len(w),F32); kk=np.zeros(len(w),F32); R=random.Random(3); G=s.G[w]; pd=s.pid[w]
    for q in np.unique(pd):      # knots
        m=pd==q; lo,hi=G[m,0].min(),G[m,0].max(); c=s.mid[q]
        for _ in range(int((hi-lo)*1.6+.5)): L0=R.uniform(lo,hi); a0=c[1]+R.uniform(-.05,.05); r=R.uniform(.006,.013); d=np.hypot((G[m,0]-L0)*.62,G[m,1]-a0)/r; kn[m]=np.maximum(kn[m],1-ss(.85,1.15,d)); kk[m]=np.maximum(kk[m],(1-ss(1.,2.6,d))*(.5+.5*np.sin(d*9)))
    s.mul(w,kn*.8,(.42,.30,.22)); s.mul(w,kk*.4,(.70,.60,.50)); s.h[w]+=kn*.0003
    ck=ss(.695,.715,s.n(.05,44,1.0,w,(.022,1,1),True))*ss(.40,.62,n1); s.h[w]-=ck*.0011; s.mul(w,ck*.85,(.25,.21,.18))      # drying checks
    paint_=(s.kind[pd]=='bd')&(np.abs(s.nx[w])<2); g=s.coat(w,[((.365,.395,.355),.62,.90)],17,ss(.55,.0,z)*.10+kn*.1+ss(.25,.0,abs(x-.80))*.05+.075,.013,.8,patch=1.); 
    foot=ss(.20,.0,z+(n1-.5)*.22); s.mul(w,foot*.8,(.42,.37,.32)); hd=np.exp(-(((x-.83)/.07)**2+((z-.95)/.13)**2)); s.soil(w,ss(.3,.85,hd+(n1-.5)*.7),(.10,.075,.05),.42,.75); s.hollow(w,.8,(.36,.30,.25),3)
    for q in LED:
        for v in(x,): s.mul(w,np.exp(-((z-q+.03+.02*n2)/.03)**2)*ss(.66,.75,s.n(.045,13,1.2,w,(1,1,.2)))*.6,(.38,.30,.25))      # rust weeping from the nails
    c=s.on('cb'); x,y,z=s.x[c],s.y[c],s.z[c]; la,fib,po=s.wood(c,(.50,.375,.235),(.325,.215,.125),.0050,8,1.2,.13,rel=1.2); s.shellac(c,(.80,.68,.54),7,.008,.25,.55); s.sat(c,.78); n1=s.n(.14,5,1.8,c); n2=s.n(.03,6,1.5,c); s.mul(c,ss(.4,.7,n1)*.6,(.68,.62,.56)); u=np.where(np.abs(s.nz[c])>.7,x,np.where(np.abs(s.nx[c])>.7,y,x)); fl=(z<.03)&(s.nz[c]>.6); s.mix(c,fl*ss(.40,.65,n2*.6+n1*.4+ss(-.1,-.38,y)*.2)*.6,(.47,.375,.26),.74); s.mix(c,ss(.55,.75,s.edge[c]+n2*.4)*.55,(.55,.43,.29),.7); s.hollow(c,.9,(.34,.28,.22),3); s.mul(c,np.clip(1-s.ao[c],0,1)*.6,(.62,.55,.48))
    st=strokes(s,c,[(a,-.38,a+d,-.38+l,.0006) for a,d,l in((-.3,.02,.5),(-.18,-.03,.7),(.11,.02,.45),(.2,.04,.62),(.31,-.01,.5))]); s.mix(c,st*fl*.6,(.58,.46,.31),.8,h=-.0004); s.mix(c,ss(.85,.87,s.n(.02,19,1.2,c))*fl,(.12,.09,.06),.5)
    i=s.on('ir'); s.iron(i,3,rusty=.9); b=s.on('br'); s.brass(b,3); k=s.on('jet'); s.c[k]=(.030,.027,.026); v=s.n(.02,5,1.5,k); s.r[k]=.16+v*.25; s.mul(k,ss(.6,.7,v)*.3,(3,2.4,1.8)); h=s.on('hole'); s.c[h]=(.012,.010,.009); s.r[h]=.9
# ==== kitchen counter 1.66 x .64 x .905 and wall cupboard 1.60 x .36 x .90: inset doors in a face frame, cream over green over pine ======
def leaf(p,x0,x1,z0,z1,y,kind,st=.057,T=.022,back=False,b=None,prof=None,dep=.0085,field=None,r=.0022):      # a framed cupboard door; its face at y
    b=b or st; sk='' if back else 'y+'; p.bar((x0,y,z0),(x0+st,y+T,z1),K(kind),r,2,skip=sk); p.bar((x1-st,y,z0),(x1,y+T,z1),K(kind),r,2,skip=sk); p.bar((x0+st,y,z1-st),(x1-st,y+T,z1),K(kind,'x'),.0009,1,skip=(sk+' x- x+').strip()); p.bar((x0+st,y,z0),(x1-st,y+T,z0+b),K(kind,'x'),.0009,1,skip=(sk+' x- x+').strip())
    pr=prof or ogee(.009,dep-.0008)+[(.0098,dep-.0008)]; e=pr[-1][0]-.0008; p.mould(x0+st,x1-st,z0+b,z1-st,pr,kind+'m',y); p.panel(x0+st+e,x1-st-e,z0+b+e,z1-st-e,y+dep,kind+'p',field=field)
    if back: p.bar((x0+st-.004,y+T-.008,z0+b-.004),(x1-st+.004,y+T-.004,z1-st+.004),K(kind+'p'),0,skip='y- x- x+ z- z+')
def butt(p,x,y,zs,L=.05,r=.0036,k='hin'):      # ball-tipped hinge at a door's edge
    for z in zs:
        for i in range(3): p.lathe([(r*.94,.0002),(r,.0010),(r,L/3-.0012),(r*.94,L/3-.0004)],K(k),(x,y-r*.72,z-L/2+i*L/3),9)
        for sg in(-1,1): p.lathe([(r*.7,0),(r*1.05,.0012),(r*.95,.0045),(r*.5,.0066),(0,.0072)],K(k),(x,y-r*.72,z+sg*L/2),9,(0,0,sg))
        for sg in(-1,1): p.bar((x+sg*.0030-.0022*(sg<0),y-.0009,z-L/2),(x+sg*.0030+.0022*(sg>0),y+.001,z+L/2),K(k),.0004,1,skip='y+')
def cup(p,x,y,z,k='nk'):      # bin pull, a thin cast shell open below
    R=[]
    for i in range(12):
        a=pi*(.02+.96*i/11); sa=math.sin(a)**.75; o=[]
        for f,rg in((1.,[j/6 for j in range(7)]),(.88,[j/3 for j in range(3,-1,-1)])):
            for t in rg: b=t*1.95; o.append((x+.0415*math.cos(a)*(f+.02 if f<1 else 1),y-.0235*sa*math.sin(b)*f-.0002,z-.005+.0235*sa*math.cos(b)*f))
        R.append(o)
    p.skin(R,K(k),(True,True),True,50,1.4); p.plate([rr(x-.047,x+.047,z-.0165,z+.0215,.008)],(-y-.0005,-y+.0016),K(k),.0006,FRONT,1,w=1.3); p.nails([(x+sg*.0435,y-.0016,z+.001) for sg in(-1,1)],.0026,K(k),n=10)
def turn(p,x,y,z,sg=1,k='nk'):      # cupboard latch: case and knob on the door, keeper on the frame at the side sg
    p.bar((x-.022,y-.0065,z-.016),(x+.022,y+.001,z+.016),K(k),.0022,2,skip='y+',w=1.3); q=x+sg*.0245; p.bar((min(q,q+sg*.013),y-.0055,z-.016),(max(q,q+sg*.013),y+.001,z+.016),K(k),.0016,2,skip='y+',w=1.3); p.lathe([(.0060,0),(.0042,.004),(.0042,.010),(.0085,.0135),(.0112,.0175),(.0098,.0215),(.0050,.0236),(0,.024)],K(k),(x+sg*.004,y-.0060,z),18,(0,-1,0),.001,1,w=1.4)
KP=[]      # where hands go: (piece, x, z)
@S("kitchen",2048)
def build():
    KP.clear(); p=P("counter",[(0,0.)]); F=-.275; Z=dict(b0=0,b1=.100,d0=.150,d1=.674,w0=.706,w1=.836,t=.875)
    for sg in(-1,1):      # ends: a frame with one tall panel
        a,b=(-.80,-.778) if sg<0 else(.778,.80); X=sg*.80
        for y0,y1,kk in((F+.022,F+.085,'z'),(.235,.300,'z')): p.bar((a,y0,0),(b,y1,Z['t']),K('kp','z','x'),.0016,2,skip='z+')
        for z0,z1 in((0,.14),(.80,.875)): p.bar((a,F+.085,z0),(b,.235,z1),K('kp','y','x'),.0009,1,skip='y- y+')
        p.bar((X-sg*.010-.003,F+.08,.13),(X-sg*.010+.003,.24,.81),K('kpp','z','x'),0,w=.6)
    ed=[-.80,-.755,-.4225,-.3775,-.0225,.0225,.3775,.4225,.755,.80]
    for i in range(0,10,2): p.bar((ed[i],F,0 if i in(0,8) else Z['b1']),(ed[i+1],F+.022,Z['t']),K('kp'),.0011,1,skip='y+' if i in(0,8) else 'y+ z- z+')
    p.bar((-.80,F-.012,0),(.80,F+.002,Z['b1']-.012),K('kp','x'),.0015,2,skip='y+'); p.skin([[(x,F+.001,Z['b1']+.0006)]+[(x,F-.006-.0062*math.cos(t),Z['b1']-.006+.0062*math.sin(t)) for t in np.linspace(pi/2,-pi/2,9)]+[(x,F+.001,Z['b1']-.0126)] for x in(-.80,.80)],K('kpm','x'))
    for i in range(1,9,2):
        x0,x1=ed[i],ed[i+1]
        for z0,z1 in((Z['b1'],Z['d0']),(Z['d1'],Z['w0']),(Z['w1'],Z['t'])): p.bar((x0,F,z0),(x1,F+.022,z1),K('kp','x'),.0011,1,skip='y+ x- x+')
        n=i//2; g=.0024; bx=n==2; zs=(Z['d0']+.070,Z['d1']-.070)
        if not bx: p.bar((x0-.01,F+.0215,Z['d0']-.01),(x1+.01,F+.024,Z['w1']+.01),K('dark'),0,skip='y+',w=.12)
        else:      # the bay whose door has dropped on its hinge
            p.bar((x0-.01,F+.0215,Z['w0']-.01),(x1+.01,F+.024,Z['w1']+.01),K('dark'),0,skip='y+',w=.12)
            for X,sk in((x0-.010,'x-'),(x1+.010,'x+')): p.bar((X-.004,F+.022,Z['d0']-.012),(X+.004,.28,Z['d1']+.02),K('kin','z','x'),0,skip=sk+' y+',w=.3)
            p.bar((x0-.01,.276,Z['d0']-.01),(x1+.01,.284,Z['d1']+.02),K('kin'),0,skip='y+',w=.3); p.bar((x0-.01,F+.023,Z['d0']-.016),(x1+.01,.28,Z['d0']-.002),K('kin','x','z'),.001,1,w=.5); p.bar((x0-.008,F+.08,.40),(x1+.008,.28,.418),K('kin','x','z'),.002,1,w=.55); p.bar((x0-.01,F+.023,Z['d1']+.004),(x1+.01,.28,Z['d1']+.016),K('kin','x','z'),0,w=.3)
        L=n%2==0; hx=x0+g*.5 if L else x1-g*.5; lx=x1-g-.026 if L else x0+g+.026
        if bx: p.M=T3((hx,F,0))@RZ(-.15)@RY(.012)@T3((-hx,-F,-.004))
        leaf(p,x0+g,x1-g,Z['d0']+g,Z['d1']-g,F+.0006,'kp',back=bx); 
        turn(p,lx,F+.0006,.455,1 if L else -1); p.M=None; KP.append((0,lx,.455)); butt(p,hx,F,zs)
        out=.030 if n==1 else .0; y=F+.0004-out; p.bar((x0+g,y,Z['w0']+g),(x1-g,y+.020,Z['w1']-g),K('kp','x'),.0045,3,skip='y+' if not out else None)
        if out:
            for X in(x0+g+.004,x1-g-.016): p.bar((X,y+.019,Z['w0']+g+.004),(X+.012,F+.03,Z['w1']-g-.010),K('kin','y','x'),.001,1,skip='y- y+',w=.6)
            p.bar((x0+g+.01,y+.019,Z['w0']+g+.006),(x1-g-.01,F+.03,Z['w0']+g+.012),K('kin','x','z'),0,skip='y- y+',w=.6)
        cup(p,(x0+x1)/2,y,.772); KP.append((0,(x0+x1)/2,.765))
    yb=[-.300,-.095,.112,.320]      # three boards, one joint open
    for i in range(3): g=[0,.0004,.0016,0]; p.bar((-.83,yb[i]+(g[i] if i else 0),.875),(.83,yb[i+1]-(g[i+1] if i<2 else 0),.905+(-.0008 if i==1 else 0)),K('top','x','z'),.0045 if i!=1 else .0018,3,skip='z-' if i==1 else None)
    for y0,y1 in((-.300,.32),): p.bar((-.825,yb[1]-.01,.876),(.825,yb[2]+.012,.884),K('dark'),0,skip='z- x- x+ y- y+',w=.2)
    q=P("wall_cupboard",[(0,0.)]); H=.90; za,zb=.045,.812
    for sg in(-1,1): a,b=(-.80,-.782) if sg<0 else(.782,.80); q.bar((a,.022,0),(b,.30,H-.03),K('kp','z','x'),.0016,2,skip='y+')
    q.bar((-.782,.022,.012),(.782,.30,.026),K('kp','x','z'),.001,1,skip='y+ x- x+'); q.bar((-.80,.0,H-.030),(.80,.30,H-.012),K('kp','x','z'),.001,1,skip='y+')
    pr=[(0,-.052),(-.003,-.050),(-.004,-.044),(-.008,-.036),(-.016,-.026),(-.024,-.020),(-.026,-.016),(-.027,-.004),(-.027,0)]      # cornice
    c=[(-.80,.30),(-.80,0),(.80,0),(.80,.30)]; R=[]
    for d,h in pr: R.append([(c[0][0]+d,c[0][1],H+h),(c[1][0]+d,d,H+h),(c[2][0]-d,d,H+h),(c[3][0]-d,c[3][1],H+h)])
    q.skin(R+[[(-.80,.30,H),(-.80,0,H),(.80,0,H),(.80,.30,H)]],K('kpm','x'),(False,True),False,30,out=(0,-1,.3)); 
    for i in range(0,10,2): q.bar((ed[i],0,0),(ed[i+1],.022,H-.03),K('kp'),.0011,1,skip='y+ z+')
    for i in range(1,9,2):
        x0,x1=ed[i],ed[i+1]; n=i//2; g=.0024; bx=n==3; L=n%2==0
        for z0,z1 in((0,za),(zb,H-.03)): q.bar((x0,0,z0),(x1,.022,z1),K('kp','x'),.0011,1,skip='y+ x- x+')
        if not bx: q.bar((x0-.01,.0215,za-.01),(x1+.01,.024,zb+.01),K('dark'),0,skip='y+',w=.12)
        else:
            for X,sk in((x0-.010,'x-'),(x1+.010,'x+')): q.bar((X-.004,.022,za-.02),(X+.004,.292,zb+.02),K('kin','z','x'),0,skip=sk+' y+',w=.3)
            q.bar((x0-.01,.288,za-.02),(x1+.01,.296,zb+.02),K('kin'),0,skip='y+',w=.35); q.bar((x0-.01,.0225,za-.016),(x1+.01,.29,za-.002),K('kin','x','z'),.001,1,w=.5)
            for z in(.30,.56): q.bar((x0-.008,.030,z),(x1+.008,.29,z+.018),K('kin','x','z'),.002,1,w=.6)
        hx=x0+g*.5 if L else x1-g*.5; lx=x1-g-.0285 if L else x0+g+.0285
        if bx: q.M=T3((hx,0,0))@RZ(.24)@RY(-.008)@T3((-hx,0,-.003))
        leaf(q,x0+g,x1-g,za+g,zb-g,.0006,'kp',back=bx); q.lathe([(.0095,0),(.0070,.004),(.0072,.010),(.0125,.0145),(.0160,.0205),(.0150,.0265),(.0090,.0305),(0,.0315)],K('por'),(lx,.0006,.150),28,(0,-1,0),.002,1,w=1.5); q.nails([(lx,-.0308,.150)],.0030,K('nk'),h=.0010,n=10); q.M=None; KP.append((1,lx,.150)); butt(q,hx,0,(za+.085,zb-.085),.063)
    return [p.done(.32,0.),q.done(.30)]
@S("kitchen",2048)
def paint(s):
    w=s.on('kp','kpp','kpm'); x,y,z,o=s.x[w],s.y[w],s.z[w],s.ob[w]; s.wood(w,(.54,.415,.27),(.36,.24,.14),.0055,3,1.,.10); s.mul(w,ss(.4,.7,s.n(.2,33,1.7,w))*.5,(.76,.77,.78)); mo=s.kind[s.pid[w]]=='kpm'; n1=s.n(.10,5,1.7,w); n2=s.n(.028,6,1.5,w); hd=np.zeros(len(w),F32)
    for ob,a,b in KP: hd=np.maximum(hd,(o==ob)*np.exp(-(((x-a)/.062)**2+((z-b+(.012 if b<.5 else .0))/.070)**2))*(s.ny[w]<.2))
    low=(o==0)*ss(.15,.0,z); under=(o==0)*ss(.10,.0,abs(z-.845)); bias=low*.15+hd*.045+s.edge[w]*.10-mo*.03+(o==0)*ss(.45,.8,x)*.035-.012+ss(.02,.0,abs(z-.833))*.05*(o==0)
    g=s.coat(w,[((.690,.655,.550),.42,.32),((.345,.405,.325),.50,.14),((.60,.565,.47),.60,.04)],11,bias,.014,.75); keep=1-g[0]
    s.mul(w,keep*ss(.40,.70,s.n(.5,9,1.9,w))*.5,(.93,.87,.74)); s.mul(w,keep*ss(.60,.76,s.n(.13,15,1.7,w,(1.8,1,.16)))*.34,(.82,.74,.60))
    s.soil(w,ss(.32,.9,hd+(n1-.5)*.7)*keep,(.235,.185,.125),.33,.52); s.soil(w,under*ss(.40,.65,n1)*keep*.7,(.26,.20,.13),.38,.5); sc=ss(.69,.74,s.n(.05,8,1.1,w,(.7,1,3.2)))*ss(.22,.04,z)*(o==0); s.mix(w,sc*keep*.6,(.13,.115,.10),.55); s.hollow(w,.85,(.44,.36,.26),3)
    dr=np.zeros(len(w),F32)
    for k,(a,b,L,W_) in enumerate(((-.21,.85,.36,.010),(.30,.86,.25,.006),(-.47,.70,.30,.007),(.62,.86,.52,.012),(.655,.85,.30,.005))): t=b-z; wb=(s.n(.09,60+k,1.8,w,(0,0,1))-.5)*.014; dr=np.maximum(dr,(o==0)*np.exp(-((x-a+wb)/(W_*(.7+t)))**2)*ss(0,.01,t)*(1-ss(L*.5,L,t+(n2-.5)*.1))*(s.ny[w]<-.5))
    s.mul(w,dr*.55*(.5+n2),(.62,.48,.32))      # what boiled over ran down
    i=s.on('kin'); s.wood(i,(.50,.385,.25),(.34,.225,.13),.006,14); s.mul(i,ss(.4,.7,s.n(.12,3,1.7,i))*.6,(.70,.66,.60)); s.mul(i,np.clip(1-s.ao[i],0,1),(.55,.5,.45)); s.r[i]=.8
    t=s.on('top'); x,y=s.x[t],s.y[t]; la,fib,po=s.wood(t,(.56,.425,.275),(.375,.255,.155),.0050,5,1.2,.10); n1=s.n(.14,5,1.8,t); n2=s.n(.03,6,1.5,t); fr=ss(-.20,-.29,y+(n1-.5)*.07); s.mul(t,.75*(1-fr*.7),(.70,.62,.54)); s.r[t]=.58; s.mul(t,ss(.45,.70,n1)*.6,(.66,.58,.50)); s.mix(t,fr*ss(.3,.6,n2)*.45,(.60,.485,.335),.50)
    wet=ss(.42,.80,x+(n1-.5)*.35)*ss(.36,.56,s.n(.2,17,1.8,t)); s.mul(t,wet*.85,(.36,.31,.27)); s.h[t]-=wet*fib*.00022
    jo=np.minimum(abs(y+.095),abs(y-.112)); s.mul(t,ss(.022,.0,jo+(n2-.5)*.02)*.75,(.35,.29,.23)); rg=np.zeros(len(t),F32)
    for a,b,r,k,wd in((-.42,.02,.098,.9,.0032),(-.33,.06,.098,.35,.002),(.20,-.12,.044,.6,.0018),(.255,-.09,.044,.4,.0014),(.02,.14,.075,.55,.0024)): d=np.hypot(x-a,y-b); rg=np.maximum(rg,k*(1-ss(wd*.5,wd,abs(d-r)))*ss(.3,.55,n2+.12)); rg=np.maximum(rg,k*.18*(d<r))
    s.mix(t,rg*.85,(.075,.055,.040),.55); R=random.Random(5); s_=[]
    for _ in range(46): a,b=R.gauss(-.08,.16),R.gauss(-.17,.05); L=R.uniform(.03,.13); th=R.gauss(1.35,.22); s_.append((a,b,a+L*math.cos(th),b+L*math.sin(th),R.uniform(.0001,.0004)))
    for _ in range(26): a,b=R.uniform(-.8,.8),R.uniform(-.28,.28); L=R.uniform(.04,.25); th=R.uniform(-.5,.5); s_.append((a,b,a+L*math.cos(th),b+L*math.sin(th),.0002))
    k=strokes(s,t,s_); s.h[t]-=k*.00035; s.mul(t,k*.6,(.40,.33,.27)); sp=ss(.70,.74,s.n(.02,19,1.2,t))*ss(.4,.6,n1); s.mul(t,sp*.7,(.38,.33,.28)); s.soil(t,s.edge[t]*fr*.8,(.20,.14,.085),.40,.5); ch=ss(.62,.68,s.edge[t]*.35+n2*.8); s.mix(t,ch*(s.nz[t]<.95)*.8,(.60,.47,.31),.75,h=-.0003)
    b=s.on('nk'); s.nickel(b,3); s.rust(b,ss(.60,.72,s.n(.03,7,1.6,b)+s.crev[b]*.2)*.8,3,.8); h=s.on('hin'); s.iron(h,4); v=s.n(.02,9,1.5,h); on=1-ss(.54,.58,v+s.edge[h]*.10); s.mix(h,on,(.655,.605,.475),.45,0.,.0002)
    k=s.on('por'); v=s.n(.03,5,1.6,k); s.c[k]=(.80,.775,.70); s.r[k]=.16; d,_=s.cells(.005,4,k); s.mul(k,(1-ss(.02,.06,d))*.3,(.65,.56,.45)); s.mul(k,ss(.55,.75,v)*.35+ss(.3,.8,s.crev[k])*.5,(.80,.70,.55))
    d=s.on('dark'); s.c[d]=(.018,.015,.012); s.r[d]=.95
# ==== oak icebox .78 x .55 x 1.24, and the nursery easel ==============================================================================
def onside(sg,X): return T3((X,0,0))@RZ(pi/2*sg)      # what was drawn facing -Y now faces +-X at x=X; its x runs along y
ICE=[(.735,1.165),(.200,.685)]
@S("oak",2048)
def build():
    p=P("icebox",[(0,0.),(2,.62)]); F=-.258
    p.bar((-.378,F-.018,0),(.378,F+.004,.108),K('oak','x'),.0025,2,skip='y+ z-'); p.skin([[(x,F-.001,.1235)]+[(x,F-.016*math.cos(t)-.002+.0,.1080+.0150*math.sin(t)) for t in np.linspace(pi/2,0,7)]+[(x,F-.018,.1075),(x,F,.1075)] for x in(-.378,.378)],K('oakm','x'),(True,True))      # plinth and its bead
    for sg in(-1,1): p.bar((min(sg*.360,sg*.378),F+.004,0),(max(sg*.360,sg*.378),.25,.108),K('oak','y','x'),.0025,2,skip='z- y-'); p.bar((min(sg*.358,sg*.372),F+.004,.106),(max(sg*.358,sg*.372),.25,.118),K('oak','y','x'),.004,2,skip='z- y-')
    p.bar((-.250,F-.0205,.012),(.250,F-.0165,.098),K('oak','x'),.0016,2,skip='y+'); p.bar((-.253,F-.0184,.009),(.253,F-.0174,.101),K('dark'),0,skip='y+',w=.4); p.lathe([(.007,0),(.0055,.006),(.0105,.012),(.0115,.018),(.007,.022),(0,.0225)],K('br'),(0,F-.0205,.055),16,(0,-1,0)); butt(p,-.17,F-.0205,(),.05); 
    for x in(-.17,.17): p.tube([(x-.022,F-.022,.0995),(x+.022,F-.022,.0995)],.0034,K('br'),8)
    for x0,x1 in((-.360,-.268),(.268,.360)): p.bar((x0,F,.108),(x1,F+.022,1.212),K('oak'),.0016,2,skip='y+ z- z+')
    for z0,z1 in((.108,.225),(.660,.760),(1.140,1.212)): p.bar((-.268,F,z0),(.268,F+.022,z1),K('oak','x'),.0009,1,skip='y+ x- x+')
    for sg in(-1,1):      # each side three stacked panels in one frame
        p.M=onside(sg,sg*.360); a0,a1=(F+.022,.25) if sg>0 else(-.25,-F-.022); fr=[a0-.022*(sg>0),a0+.058,a1-.070,a1+.022*(sg<0)]
        p.bar((a0,0,.108),(a0+(.052 if sg>0 else .070),.020,1.212),K('oak'),.0016,2,skip='y+ z- z+'); p.bar((a1-(.070 if sg>0 else .052),0,.108),(a1,.020,1.212),K('oak'),.0016,2,skip='y+ z- z+'); l,r=a0+(.052 if sg>0 else .070),a1-(.070 if sg>0 else .052); zz=[.108,.195,.500,.565,.845,.910,1.140,1.212]
        for i in range(0,8,2): p.bar((l,0,zz[i]),(r,.020,zz[i+1]),K('oak','x'),.0009,1,skip='y+ x- x+')
        for i in range(1,7,2): p.mould(l,r,zz[i],zz[i+1],ogee(.011,.0088)+[(.0115,.0100)],'oakm',0); p.panel(l+.0105,r-.0105,zz[i]+.0105,zz[i+1]-.0105,.0098,'oakp')
        p.M=None
    p.bar((-.36,.244,.10),(.36,.250,1.212),K('oakb'),0,skip='y-',w=.4)
    p.bar((-.384,-.275,1.2135),(.384,.268,1.240),K('oak','x','z'),.0085,4,skip='z-'); p.bar((-.372,F-.012,1.203),(.372,.258,1.2140),K('oak','x','z'),.0035,2,skip='z- z+')
    for n,(z0,z1) in enumerate(ICE):
        D=F-.034; leaf(p,-.300,.300,z0,z1,D,'oak',st=.066,T=.034,prof=ogee(.012,.0100)+[(.0125,.0115)],dep=.0115,field=(.030,.0080,.0018),r=.0055); p.bar((-.296,F-.0015,z0+.004),(.296,F+.0008,z1-.004),K('dark'),0,skip='y+',w=.3)
        for z in(z0+.085,z1-.085):      # strap hinges with wide leaves
            o=[(q.x,q.y) for q in rnd([(0,-.017,0),(.020,-.017,0),(.034,-.010,0),(.052,-.013,0),(.074,0,0),(.052,.013,0),(.034,.010,0),(.020,.017,0),(0,.017,0)],[0,.004,.012,.008,.005,.008,.012,.004,0],4,True)]
            p.plate([[(-.300+a,z+b) for a,b in o]],(-D-.0004,-D+.0030),K('br'),.0008,FRONT,2,w=1.3); p.bar((-.3060,D-.003,z-.017),(-.3005,F,z+.017),K('br'),.0008,1,skip='y+'); p.bar((-.357,F-.0030,z-.017),(-.3035,F+.0005,z+.017),K('br'),.0009,2,skip='y+',w=1.3)
            for i in range(3): p.lathe([(.0055,.0003),(.0062,.001),(.0062,.0107),(.0055,.0114)],K('br'),(-.3035,D-.0045,z-.0175+i*.0117),12)
            for sg in(-1,1): p.lathe([(.005,0),(.0066,.002),(.0055,.006),(0,.008)],K('br'),(-.3035,D-.0045,z+sg*.0175),12,(0,0,sg))
            p.nails([(-.283,D-.003,z+.009),(-.283,D-.003,z-.009),(-.246,D-.003,z)]+[(-.342,F-.003,z+.008),(-.342,F-.003,z-.008),(-.318,F-.003,z)],.0040,K('br'),h=.0012,n=10,w=1.2)
        z=(z0+z1)/2; o=[(q.x,q.y) for q in rnd([(-.030,-.016,0),(.030,-.016,0),(.030,.016,0),(-.030,.016,0)],.006,4,True)]
        p.plate([[(.262+a,z+b) for a,b in o]],(-D-.0004,-D+.0038),K('br'),.0011,FRONT,2,w=1.3); p.lathe([(.0125,0),(.0125,.007),(.010,.011),(.0085,.0125),(0,.013)],K('br'),(.268,D-.0035,z),20,(0,-1,0),.0008,1,w=1.3)      # cam latch
        q=[(.318,D-.0085,z+.002),(.300,D-.0095,z+.001),(.268,D-.0105,z),(.240,D-.0125,z-.001),(.212,D-.019,z-.003),(.190,D-.0245,z-.004),(.176,D-.0245,z-.004)]; p.tube(q,.0095,K('br',one=1),12,lambda t:(((.75+.5*math.sin(pi*min(t*1.6,1))) if t<.62 else .95+.35*ss(.6,1,t)),.50+.12*math.sin(pi*t)),r2=.0095,w=1.3)
        p.bar((.303,D+.004,z-.014),(.348,F+.0006,z+.014),K('br'),.003,2,skip='y+',w=1.2); p.bar((.304,D-.006,z-.010),(.322,D+.006,z+.010),K('br'),.0025,2,w=1.2); p.nails([(.3375,D+.004,z+.007),(.3375,D+.004,z-.007)],.0038,K('br'),h=.0011,n=10)
        KP.append((9,.24,z))
    p.plate([rr(-.050,.050,.693,.727,.006)],(-F-.0004,-F+.0014),K('brt'),.0005,FRONT,1,w=1.7); p.nails([(sg*.0445,F-.0014,.710) for sg in(-1,1)],.0022,K('br'),h=.0010,n=10)
    q=P("chalk_easel"); tl=-.155; B=RX(tl)      # leans back nine degrees
    for sg in(-1,1): a=math.atan2(.235,1.36); q.M=B@T3((sg*.305,0,0))@RY(-sg*a); q.bar((-.021,0,.004),(.021,.021,1.405),K('pin'),.0035,3)
    q.M=B; q.bar((-.105,-.0195,1.300),(.105,.0005,1.352),K('pin','x'),.0035,2); q.bar((-.265,.0205,.215),(.265,.0385,.255),K('pin','x'),.003,2)
    W=.36; zl,zh=.610,1.130; yb=-.024
    for z0,z1 in((zl,zl+.036),(zh-.036,zh)): q.bar((-W,yb,z0),(W,yb+.020,z1),K('pin','x'),.0028,2)
    for x0,x1 in((-W,-W+.036),(W-.036,W)): q.bar((x0,yb+.0004,zl+.036),(x1,yb+.0196,zh-.036),K('pin'),.0014,1,skip='z- z+')
    q.panel(-W+.034,W-.034,zl+.034,zh-.034,yb+.006,'slate',w=1.3); q.bar((-W+.03,yb+.012,zl+.03),(W-.03,yb+.018,zh-.03),K('pin','x'),0,skip='y- x- x+ z- z+',w=.7)
    q.bar((-W+.01,yb-.052,zl-.016),(W-.01,yb+.021,zl-.001),K('pin','x','z'),.003,2); q.bar((-W+.01,yb-.056,zl-.016),(W-.01,yb-.050,zl+.010),K('pin','x'),.002,2)
    for sg in(-1,1): q.lathe([(.0045,-.030),(.0062,-.028),(.0062,.030),(.0095,.034),(.0100,.046),(.0060,.050),(0,.051)],K('pin','y'),(sg*.195,yb+.024,zl-.026),14,(0,-1,0),w=1.2)
    for x,L,a,c in((.205,.045,.3,'chw'),(.120,.022,-.5,'chw'),(.262,.031,1.1,'chr'),(-.02,.052,.12,'chb')): d=V((math.cos(a),math.sin(a)*.6,0)).normalized(); c0=V((x,yb-.030,zl+.0045)); q.lathe([(.0035,0),(.0050,.0012),(.0052,L-.002),(.0034,L)],K(c),c0,12,d,w=1.3)
    q.bar((-.262,yb-.047,zl-.0005),(-.140,yb-.006,zl+.010),K('pin','x','z'),.003,2,w=1.2); q.bar((-.260,yb-.045,zl+.010),(-.142,yb-.008,zl+.034),K('felt','x','z'),.006,3,w=1.2); q.M=None      # the duster
    top=B@V((0,.012,1.325)); foot=V((0,top.y+.46,.004)); d=(top-foot); q.M=T3(foot)@d.to_track_quat('Z','Y').to_matrix().to_4x4(); q.bar((-.021,-.010,0),(.021,.010,d.length),K('pin'),.0035,3); q.M=None
    a=B@V((0,.040,.235)); b=foot.lerp(top,.17)+V((0,-.012,0)); n=30
    for i in range(n):      # chain between the legs
        t=(i+.5)/n; c=a.lerp(b,t)-V((0,0,.055*math.sin(pi*t))); t2=t+.02; c2=a.lerp(b,t2)-V((0,0,.055*math.sin(pi*t2))); q.M=T3(c)@along(c2-c)@RZ(pi/2*(i%2)); q.tube([(.0032*math.cos(u),0,.0032*math.sin(u)+(.0045 if math.sin(u)>0 else -.0045)) for u in np.linspace(.2,2*pi+.2,8,endpoint=False)],.0010,K('ir'),4,closed=True,w=.7)
    q.M=None; [o.data.transform(T3((0,-.30,0))) for o in q.obs]; return [p.done(.275,0.),q.done(None,0.)]
def chalk():      # what the last child drew, half rubbed out: a house, a sun, two figures, letters
    c=Cv(.66,.46,.0005); R=random.Random(12); wob=lambda p,k=.0022:[(a+R.uniform(-k,k),b+R.uniform(-k,k)) for a,b in p]; seg=lambda a,b,n=7:[(a[0]+(b[0]-a[0])*i/n,a[1]+(b[1]-a[1])*i/n) for i in range(n+1)]; L=lambda pts,w=.0017:[c.line(wob(seg(a,b)),w) for a,b in zip(pts,pts[1:])]; O=lambda x,y,r,n=16:c.line(wob([(x+r*math.cos(2*pi*i/n+.3),y+r*math.sin(2*pi*i/n+.3)) for i in range(n+2)],.0014),.0016)
    L([(-.27,-.13),(-.27,.02),(-.115,.015),(-.105,-.135),(-.275,-.128)]); L([(-.285,.012),(-.195,.095),(-.09,.018)]); L([(-.20,-.13),(-.20,-.06),(-.165,-.062),(-.163,-.132)]); L([(-.255,-.035),(-.225,-.035),(-.225,-.005),(-.255,-.005),(-.255,-.035)]); L([(-.15,.052),(-.15,.10),(-.13,.10),(-.13,.035)])
    c.line(wob([(-.14+.012*math.sin(i*.9)+i*.004,.11+i*.009) for i in range(9)]),.0015)
    O(.235,.145,.030); [L([(.235+.040*math.cos(a),.145+.040*math.sin(a)),(.235+.062*math.cos(a),.145+.062*math.sin(a))]) for a in np.arange(0,2*pi,.7)]
    for x,h in((-.01,.105),(.075,.080)): O(x,-.13+h+.018,.017); L([(x,-.13+h),(x,-.13+h*.42)]); L([(x,-.13+h*.42),(x-.020,-.135)]); L([(x,-.13+h*.42),(x+.021,-.133)]); L([(x-.034,-.13+h*.62),(x+.034,-.13+h*.66)])
    L([(.045,-.044),(.060,-.052),(.105,-.050)]); L([(-.31,-.137),(.31,-.142)],.0013); d=c.ink(1.4)
    t=Cv(.66,.46,.0005); d2=t.text("A B C D",.078,(-.02,.155),"Bradley Hand Bold.ttf")*.95; d2=np.maximum(d2,t.text("a b c",.060,(.215,-.005),"Bradley Hand Bold.ttf")*.8); return c,np.maximum(d,d2)
@S("oak",2048)
def paint(s):
    w=s.on('oak','oakp','oakm','oakb'); x,y,z=s.x[w],s.y[w],s.z[w]; la,fib,po=s.wood(w,(.555,.385,.215),(.375,.235,.118),.0036,3,.8,.10,.6,1.5); s.fleck(w,4); n1=s.n(.12,5,1.7,w); n2=s.n(.03,6,1.5,w); hd=np.zeros(len(w),F32)
    for ob,a,b in KP:
        if ob==9: hd=np.maximum(hd,np.exp(-(((x-a)/.085)**2+((z-b)/.075)**2))*(y<-.2))
    s.shellac(w,(.72,.57,.40),9,.0060,.42,.33); s.sat(w,.86); s.c[w]*=C(1.03,1.0,.90); wet=np.clip(ss(.19,.02,z+(n1-.5)*.22)+ss(.55,.72,n1)*ss(.40,.1,z)*.6,0,1); s.mul(w,wet*.85,(.33,.30,.28)); s.r[w]+=wet*.28; s.mix(w,ss(.55,.68,n2*.6+wet*.38)*wet*.55,(.43,.375,.30),.85,h=-.0002)
    top=(s.nz[w]>.7)*(z>1.2); rg=np.zeros(len(w),F32)
    for a,b,r,k in((-.12,-.03,.062,.8),(-.05,.05,.062,.5),(.17,-.09,.040,.7)): d=np.hypot(x-a,y-b); rg=np.maximum(rg,k*(1-ss(.0012,.0035,abs(d-r)))*ss(.3,.55,n2+.12))
    s.mul(w,top*rg,(.30,.27,.25)); s.mix(w,top*ss(.52,.66,n1)*.5,(.50,.375,.235),.70); bare=np.clip(ss(.54,.64,n2*.5+n1*.5+hd*.14+s.edge[w]*.24-.19),0,1); s.mix(w,bare*.55,(.52,.375,.225),.62); s.soil(w,ss(.3,.85,hd+(n1-.5)*.7),(.095,.062,.036),.32,.85)
    dr=np.zeros(len(w),F32)
    for k,(a,b,L,W_) in enumerate(((-.16,.73,.42,.012),(.05,.73,.55,.016),(.21,.20,.16,.02),(-.27,.735,.5,.008))): t=b-z; wb=(s.n(.09,60+k,1.8,w,(0,0,1))-.5)*.02; dr=np.maximum(dr,np.exp(-((x-a+wb)/(W_*(.7+t)))**2)*ss(0,.01,t)*(1-ss(L*.5,L,t+(n2-.5)*.1))*(s.ny[w]<-.5))
    s.mul(w,dr*.55,(.45,.40,.36)); s.hollow(w,.85,(.34,.28,.21),3)      # meltwater out of the ice chest
    b=s.on('br','brt'); r=np.zeros(len(b),F32)
    for ob,a,q in KP:
        if ob==9: r=np.maximum(r,np.exp(-(((s.x[b]-.185)/.035)**2+((s.z[b]-q)/.03)**2))*(s.y[b]<-.3))
    s.brass(b,2,r*.8); b=s.on('brt'); c=Cv(.10,.034,.0002); d=np.maximum(c.text("POLAR KING",.0118,(0,.0045),sx=1.05),c.text("DRY AIR REFRIGERATOR",.0052,(0,-.0068),"Copperplate.ttc",space=1.1)); f=Cv(.10,.034,.0002).rect((0,0),.093,.0275,.004,line=.0005); d=np.maximum(d,f.ink(1.5)); e=s.decal(d,c,(0,-.2594,.710),(1,0,0),(0,0,1),b); s.h[b]+=e*.0003; s.mul(b,(1-e)*.6,(.40,.33,.25)); s.mix(b,e*.6,(.56,.40,.18),.35,.9)
    p=s.on('pin'); x,y,z=s.x[p],s.y[p],s.z[p]; s.wood(p,(.52,.375,.225),(.355,.225,.12),.0052,21,1.,.10); s.shellac(p,(.80,.68,.52),12,.006,.25,.45); s.sat(p,.78); n1=s.n(.10,5,1.7,p); n2=s.n(.02,16,1.3,p); s.mix(p,ss(.55,.65,n1*.5+n2*.35+s.edge[p]*.3-.05)*.6,(.55,.42,.28),.7); s.hollow(p,.7,(.42,.34,.26)); s.mul(p,ss(.12,0,z)*.6,(.55,.48,.40))
    for k,(cc,sd,t) in enumerate((((.45,.10,.075),31,.865),((.12,.22,.33),32,.87),((.66,.57,.20),33,.88))): s.mix(p,ss(t,t+.01,s.n(.022,sd,1.15,p))*ss(.4,.5,s.n(.2,sd+3,1.6,p)),cc,.5,h=.0002)      # drops of poster paint
    led=ss(.03,.0,abs(z-.610))*(s.nz[p]>.5)*(y<-.25); s.mix(p,led*ss(.35,.7,n2+n1*.4)*.7,(.70,.69,.66),.95)
    q=s.on('slate'); n1=s.n(.16,5,1.8,q); n2=s.n(.004,6,.8,q); s.c[q]=(.088,.093,.090); s.c[q]*=(1+(n1-.5)*.4)[:,None]; s.r[q]=.86; s.h[q]+=(n2-.5)*.00016; tl=-.155; ax=C(1,0,0); up=C(0,-math.sin(tl),math.cos(tl)); o=np.array(RX(tl)@V((0,-.018,.870))+V((0,-.30,0))); u=(s.P[q]-o.astype(F32))@ax; v=(s.P[q]-o.astype(F32))@up
    sm=np.zeros(len(q),F32)
    for a,b,r,w_,k in((.10,-.30,.34,.050,.8),(.02,-.34,.46,.055,.6),(-.20,-.42,.50,.05,.7),(.24,-.40,.52,.05,.55),(.0,-.5,.52,.05,.5)): d=np.hypot(u-a,v-b); st=s.n(.05,70+int(r*100),1.0,q); sm=np.maximum(sm,k*ss(w_,w_*.5,abs(d-r))*(.55+.8*(np.sin(d*900+st*9)*.5+.5)*st))
    s.mix(q,np.clip(sm*.34+ss(.4,.8,n1)*.14,0,1),(.46,.47,.455),.95); cv,ink=chalk(); e=s.decal(ink,cv,tuple(o),tuple(ax),tuple(up),q); rub=ss(.62,.40,s.n(.22,9,1.9,q)); s.mix(q,e*(.30+.70*rub)*ss(.30,.56,n2*.8+.14),(.80,.80,.775),.95); s.mix(q,s.decal(ink,cv,tuple(o+up*.006+ax*.004),tuple(ax),tuple(up),q)*(1-rub)*.18,(.6,.6,.58)); s.mix(q,ss(.62,.66,s.edge[q])*0+ss(.012,.0,np.minimum(.326-abs(u),.226-abs(v)))*.4,(.04,.04,.038)); ch=ss(.97,.985,s.n(.02,29,1.4,q)+ss(.03,0,np.minimum(.326-abs(u),.226-abs(v)))*.08); s.mix(q,ch,(.42,.30,.19),.8,h=-.0002)
    for k,cc in(('chw',(.80,.795,.77)),('chr',(.66,.35,.33)),('chb',(.42,.52,.60))): q=s.on(k); s.c[q]=cc; s.r[q]=.97; s.h[q]+=(s.n(.004,3,1.,q)-.5)*.0004
    q=s.on('felt'); n=s.n(.006,5,.9,q); s.c[q]=(.21,.205,.20); s.c[q]*=(.75+n*.6)[:,None]; s.r[q]=1.; st=(np.sin(s.x[q]*2*pi/.012)>.75); s.mul(q,st*.8,(.4,.4,.4)); s.h[q]+=(n-.5)*.0009-st*.001; s.mix(q,ss(.622,.612,s.z[q])*.75+n*.25,(.72,.715,.69),1.)
    b=s.on('ir'); s.iron(b,4,rusty=.8); d=s.on('dark'); s.c[d]=(.018,.015,.012); s.r[d]=.95
# ==== small safe: body .60 x .55 x .84, door hinged at (-.26, -.27, .06); and the dumbwaiter's wheel, hanger and rope ==================
def rq(x0,x1,z0,z1,r,y,n=4): return [(a,y,b) for a,b in rr(x0,x1,z0,z1,r,n)]
SO=(-.232,.232,.098,.742)      # the opening in the front
@S("iron",2048)
def build():
    p=P("strongbox",[(2,.42),(1,0.)],.40); x0,x1,z0,z1=SO; Z0,Z1=.066,.840; R=[]
    R.append(rq(-.166,.166,z0-.002,z1-.066,.004,.195)); R.append(rq(-.166,.166,z0-.002,z1-.066,.004,-.181)); p.skin(R,K('buff','y'),(True,False),True,30,.5,out=(0,-1,0)); R=[]
    for i in range(5,-1,-1):      # stepped jamb: five rebates, none on the sill
        d=i*.0125; y=-.275+.004+i*.0165; q=(x0+d,x1-d,z0-(.002 if i else 0),z1-d,.004)
        if i<5: R.append(rq(*q,y+.0165-.0008)); 
        else: R.append(rq(x0+d,x1-d,z0-.002,z1-d,.004,-.180))
        R.append(rq(*q,y))
    R.append(rq(x0-.0035,x1+.0035,z0-.0035,z1+.0035,.006,-.275)); p.skin(R,K('jamb'),(False,False),True,30,.8,out=(0,-1,0)); R=[rq(x0-.0035,x1+.0035,z0-.0035,z1+.0035,.006,-.275),rq(-.300+.010,.300-.010,Z0+.010,Z1-.010,.014,-.275)]
    for a in(.35,.75,1.15,pi/2): R.append(rq(-.300+.010*(1-math.sin(a)),.300-.010*(1-math.sin(a)),Z0+.010*(1-math.sin(a)),Z1-.010*(1-math.sin(a)),.014+.008*math.sin(a),-.265-.010*math.cos(a)))
    R+=[rq(-.300,.300,Z0,Z1,.022,y) for y in(0.,.262)]+[rq(-.292,.292,Z0+.008,Z1-.008,.016,.275)]; p.skin(R,K('safe'),(False,True),True,32)
    p.bar((-.166,-.170,.420),(.166,.190,.432),K('wal','x','z'),.002,1,w=.6); p.bar((-.166,-.150,.300),(.166,-.138,.419),K('wal','x'),.001,1,skip='x- x+ z+',w=.6); p.bar((-.003,-.1512,.302),(.003,-.149,.418),K('dark'),0,skip='y+',w=.3); p.bar((-.166,-.1512,.296),(.166,.18,.302),K('wal','x','z'),.001,1,w=.4)
    for sg in(-1,1): p.lathe([(.004,0),(.0035,.006),(.008,.011),(.0085,.015),(.004,.018),(0,.0185)],K('br'),(sg*.083,-.150,.360),16,(0,-1,0))
    for sx in(-1,1):
        for sy in(-1,1):      # cast wheels in their cheeks
            c=V((sx*.215,sy*.195,.0375)); p.lathe([(.012,-.022),(.028,-.018),(.0300,-.016),(.0375,-.015),(.0375,.015),(.0300,.016),(.028,.018),(.012,.022)],K('ir'),c,24,(1,0,0),.0015,1); p.lathe([(.009,-.034),(.009,.034)],K('ir'),c,10,(1,0,0))
            for k in(-1,1): p.bar((c.x+k*.029-.004,c.y-.020,.030),(c.x+k*.029+.004,c.y+.020,Z0+.002),K('ir'),.0015,1)
    for z in(.215,.625): p.bar((-.2990,-.2795,z-.045),(-.2650,-.2745,z+.045),K('safe'),.0016,2,skip='y+'); p.nails([(-.284,-.2795,z+k) for k in(-.028,.028)],.0062,K('safe'),h=.0025,n=12)
    q=P("strongbox_door",[(2,.36)],.40); a0,a1,b0,b1=.030,.490,.040,.680; R=[]; y=-.0050; R=[rq(a0+.0030,a1-.0030,b0+.0030,b1-.0030,.005,y),rq(a0+.0009,a1-.0009,b0+.0009,b1-.0009,.0042,y+.0009),rq(a0,a1,b0,b1,.004,y+.0030)]
    q.skin(R,K('safed'),(True,False),True,30,out=(0,-1,0)); R=[rq(a0,a1,b0,b1,.004,y+.0030)]
    for i in range(6):
        d=i*.0125; e=(a0+d,a1-d,b0,b1-d,.004); R.append(rq(*e,y+.0165*(i+1)-.002 if i<5 else .083))
        if i<5: d+=.0125; R.append(rq(a0+d,a1-d,b0,b1-d,.004,y+.0165*(i+1)-.002))
        else: R.append(rq(a0+d+.003,a1-d-.003,b0+.003,b1-d-.003,.004,.0855))
    q.skin(R,K('jamb'),(False,True),True,30,.8,out=(0,1,0)); q.bar((.135,.0850,.120),(.385,.0885,.560),K('buff'),.0012,1,skip='y-',w=.8); q.nails([(x,.0885,z) for x in(.150,.370) for z in(.135,.34,.545)],.0060,K('ir'),(0,1,0),.0025,12)
    for z in(.14,.36,.58): q.lathe([(.0125,-.02),(.0125,.0085),(.0105,.0105),(0,.0108)],K('steel'),(a1-.0372,.0565,z),20,(1,0,0))
    for z in(.155,.565):      # long barrels with acorn ends, a strap across the door
        for i in range(3): q.lathe([(.0128,.0004),(.0140,.0016),(.0140,.0410),(.0128,.0424)],K('safed'),(0,-.0050,z-.0645+i*.043),24)
        for sg in(-1,1): q.lathe([(.011,0),(.0158,.003),(.0150,.009),(.0095,.016),(.0050,.020),(.0045,.023),(0,.025)],K('safed'),(0,-.0050,z+sg*.0645),20,(0,0,sg))
        o=[(k.x,k.y) for k in rnd([(.006,-.030,0),(.062,-.030,0),(.084,0,0),(.062,.030,0),(.006,.030,0)],[0,.010,.010,.010,0],4,True)]; q.plate([[(a,z+b) for a,b in o]],(-y-.0005,-y+.0050),K('safed'),.0014,FRONT,2); q.nails([(.036,y-.0050,z+k) for k in(-.016,.016)]+[(.064,y-.0050,z)],.0062,K('safed'),h=.0025,n=12)
    c=(.300,y,.440); f=(0,-1,0); q.lathe([(.0450,-.001),(.0450,.0035),(.0425,.0050),(.0372,.0052),(.0368,.0040)],K('br'),c,56,f,w=1.8); kn=[]      # the dial: fixed ring, turning plate with its marks, knurled knob
    q.lathe([(.0362,.0025),(.0362,.0072),(.0350,.0082),(.0235,.0098),(.0190,.0100)],K('dial'),c,56,f,w=2.2)
    for r_,h in((.0170,.0095),(.0188,.0105),(.0188,.0265),(.0176,.0285),(.0120,.0292),(.0110,.0286)): kn.append([(c[0]+r_*(1-.045*(i%2)*(.0100<h<.027))*math.cos(2*pi*i/72),c[1]-h,c[2]+r_*(1-.045*(i%2)*(.0100<h<.027))*math.sin(2*pi*i/72)) for i in range(72)])
    q.skin(kn,K('brk'),(False,True),True,28,2.,out=(0,-1,0))
    c=(.168,y,.440); q.lathe([(.0270,-.001),(.0270,.0025),(.0235,.0055),(.0150,.0065),(.0130,.0110),(.0110,.0125),(.0095,.0135),(.0095,.0360)],K('nk'),c,32,f,w=1.4); q.lathe([(.0125,.030),(.0150,.034),(.0150,.046),(.0125,.050),(0,.051)],K('nk'),c,28,f,w=1.4)
    q.tube([(.168,y-.040,.446),(.168,y-.040,.425),(.169,y-.041,.395),(.172,y-.045,.366),(.175,y-.047,.350)],.0085,K('nk',one=1),16,lambda t:1.05-.32*t,w=1.4); q.lathe([(0,-.0105),(.0060,-.0088),(.0100,-.003),(.0100,.003),(.0060,.0088),(0,.0105)],K('nk'),(.176,y-.0475,.342),20,(.1,0,-1),.002,2,w=1.4)
    # -- dumbwaiter: grooved wheel (turns about its own Y), hanger on the wall, endless rope
    w=P("dw_sheave"); rm=[(.139,-.016),(.139,.016),(.1555,.021),(.1610,.0195),(.1610,.0155),(.1450,.0035),(.1450,-.0035),(.1610,-.0155),(.1610,-.0195),(.1555,-.021)]; w.skin([[(r*math.cos(2*pi*i/56),h,r*math.sin(2*pi*i/56)) for r,h in rm] for i in range(56)],K('ir'),(False,False),True,40,loop=True)
    w.lathe([(.012,-.034),(.026,-.032),(.028,-.026),(.024,-.018),(.032,-.010),(.032,.010),(.024,.018),(.028,.026),(.026,.032),(.012,.034)],K('ir'),(0,0,0),24,(0,1,0),.002,1)
    for k in range(6):
        a=2*pi*k/6; pt=[(r*math.cos(a+b),0,r*math.sin(a+b)) for r,b in((.026,0),(.055,.10),(.085,.20),(.115,.20),(.141,.10))]; w.tube(pt,.0095,K('ir'),8,lambda t:1.15-.35*math.sin(pi*t),r2=.0075,cap=False,up=(0,1,0))
    h=P("dw_hanger"); h.bar((-.085,.012,-.30),(.085,.060,.22),K('wal'),.003,2,skip='y+'); wl=-.050; pl=[(k.x,k.y) for k in rnd([(-.050,-.085,0),(.050,-.085,0),(.050,.085,0),(-.050,.085,0)],.014,4,True)]; h.plate([pl],(-.0125,-.0045),K('ir'),.0015,FRONT,1); h.lathe([(.030,.0),(.022,.012),(.018,.026)],K('ir'),(0,.0045,0),20,(0,-1,0)); h.lathe([(.0115,-.0),(.0115,.128),(.009,.131),(0,.1312)],K('steel'),(0,.020,0),16,(0,-1,0)); h.lathe([(.022,0),(.022,.003)],K('ir'),(0,-.0865,0),20,(0,-1,0)); h.lathe([(.0165,0),(.0165,.013),(.0145,.0145)],K('ir'),(0,-.0895,0),6,(0,-1,0),sharp=25)
    h.tube([(0,.0045,.135),(0,-.010,.185),(0,-.040,.198),(0,-.085,.190),(0,-.0985,.150),(0,-.0985,.05),(0,-.0985,-.018)],.013,K('ir',one=1),8,r2=.0045,up=(0,-.5,1)); h.nails([(sx*.036,.0045,sz*.068) for sx in(-1,1) for sz in(-1,1)],.0095,K('ir'),h=.006,n=6)
    r=P("dw_rope",[(2,k*.45-.9) for k in range(6)],.40); W=.1535; r.g=1; L=[]
    for sg in(-1,1): r.tube([(sg*W,-.050,z) for z in np.linspace(1.25,-.86,19)],.0098,K('rope',one=1,sg=sg),12,cap=False,up=(0,-1,0))
    r.tube([(W*math.cos(a),-.050,1.25+W*math.sin(a)) for a in np.linspace(0,pi,17)],.0098,K('rope',one=1,sg=2),10,cap=False,up=(0,-1,0),w=.6); r.tube([(W*math.cos(a),-.050,-.86-.19*math.sin(a)) for a in np.linspace(0,pi,21)],.0098,K('rope',one=1,sg=3),12,cap=False,up=(0,-1,0))
    r.lathe([(.0165,-.030),(.0125,-.024),(.0120,.024),(.0165,.030)],K('twine'),(W,-.050,.92),16,w=1.2); return [p.done(.275,0.),q.done(),w.done(),h.done(.06),r.done()]
@S("iron",2048)
def paint(s):
    w=s.on('safe','safed'); x,y,z=s.x[w].copy(),s.y[w].copy(),s.z[w].copy(); dr=s.kind[s.pid[w]]=='safed'; x[dr]-=.26; y[dr]-=.27; z[dr]+=.06; P_=np.stack([x,y,z],1); n1=s.n(.14,5,1.8,w); n2=s.n(.03,6,1.5,w); n3=s.n(.008,7,1.2,w)
    s.c[w]=(.064,.068,.063); s.c[w]*=(1+(n1-.5)*.35)[:,None]; s.r[w]=.36+(n1-.5)*.25; s.m[w]=0; s.h[w]+=(s.n(.016,9,1.9,w)-.5)*.00022; s.mul(w,ss(.5,.7,s.n(.4,11,1.9,w))*.5,(.95,.86,.72))
    cv=Cv(.60,.78,.0005); g=Cv(.60,.78,.0005).rect((0,.0),.556,.732,.030,line=.0016); g.rect((0,0),.543,.719,.026,line=.0006)      # gold lines, broken by wear
    for sx in(-1,1):
        for sz in(-1,1): g.scroll((sx*.236,sz*.324),.016,pi*(.25 if sx*sz>0 else .75)+(pi if sx<0 else 0)*0,1.1*sx*sz,.0012,.0007)
    front=(s.ny[w]<-.7)&(y<-.262); fr=front&~dr; q=np.zeros(len(w),F32); im=g.ink(1.3); u=(x+cv.w/2)/cv.px-.5; v=(z-.453+cv.h/2)/cv.px-.5; ok=(u>0)&(u<cv.nx-2)&(v>0)&(v<cv.ny-2); smp=lambda A:np.where(ok,A[np.clip(np.round(v).astype(int),0,cv.ny-1),np.clip(np.round(u).astype(int),0,cv.nx-1)],0)
    d=Cv(.60,.78,.0005).rect((0,-.033),.432,.612,.016,line=.0014); d.rect((0,-.033),.421,.601,.013,line=.0005); im2=np.maximum(d.ink(1.3),cv.text("HOLLOWAY & CRANE",.040,(0,.196),arc=.42,sx=1.0,space=1.05)); im2=np.maximum(im2,cv.text("FIRE PROOF",.021,(0,.150),space=1.3)); im2=np.maximum(im2,cv.text("PAT. APR. 8, 1890",.0125,(0,-.205),"Baskerville.ttc",space=1.15))
    q=np.where(dr,smp(im2),smp(im))*front; gold=q*ss(.34,.44,n2*.55+n1*.45); s.mix(w,gold,(.50,.365,.150),.42,.55)
    bias=ss(.17,.06,z)*.17+s.edge[w]*.16+ss(.815,.84,z)*.05; hx=np.exp(-(((x+.09)/.05)**2+((z-.47)/.09)**2))*dr; ch=ss(.655,.668,n1*.38+n2*.44+n3*.18+bias+hx*.10); halo=ss(.60,.66,n1*.38+n2*.44+n3*.18+bias+hx*.10); s.mul(w,halo*.6,(1.5,.85,.55)); s.h[w]+=(1-ch)*.0002; s.rust(w,ch,5,.8)
    ed=ss(.45,.8,s.edge[w]+(n2-.5)*.9); s.mix(w,ed*.7,(.33,.31,.29),.42,.9); sc=ss(.72,.76,s.n(.04,8,1.1,w,(.5,1,3.))); s.mix(w,sc*ss(.45,.6,n1)*.5,(.17,.155,.14),.5,.3); s.soil(w,hx*ss(.3,.6,n1),(.05,.045,.035),.28,.4)
    t=np.zeros(len(w),F32)
    for k,(a,b,L,W_) in enumerate(((-.262,.215+.03,.12,.008),(.12,.115,.05,.02),(-.2,.84,.25,.010),(.22,.84,.33,.014))): dz=b-z; wb=(s.n(.09,60+k,1.8,w,(0,0,1))-.5)*.02; t=np.maximum(t,np.exp(-((x-a+wb)/(W_*(.7+dz)))**2)*ss(0,.01,dz)*(1-ss(L*.4,L,dz+(n2-.5)*.1))*front)
    s.mix(w,t*.55*n2*1.6,(.26,.145,.08),.75)
    j=s.on('jamb'); s.c[j]=(.40,.385,.36); s.m[j]=.75; s.r[j]=.42+(s.n(.05,3,1.6,j)-.5)*.3; s.rust(j,ss(.58,.76,s.n(.05,13,1.6,j)*.62+s.n(.009,14,1.2,j)*.3+s.crev[j]*.12)*.85,4,.8)
    b=s.on('buff'); n1=s.n(.15,3,1.8,b); s.c[b]=(.560,.480,.340); s.r[b]=.55; s.mul(b,ss(.4,.7,n1)*.6,(.80,.72,.58)); s.mul(b,np.clip(1-s.ao[b],0,1)*.8,(.6,.52,.42)); s.rust(b,ss(.66,.72,n1*.5+s.n(.02,8,1.4,b)*.5+s.edge[b]*.1),6)
    i=s.on('ir'); s.iron(i,3,rusty=.75); i=s.on('steel'); s.c[i]=(.42,.41,.40); s.r[i]=.34; s.m[i]=.9; s.rust(i,ss(.56,.70,s.n(.02,5,1.5,i))*.8,7)
    n=s.on('nk'); s.nickel(n,3,ss(.40,.36,s.z[n])); b=s.on('br'); s.brass(b,3,.25); b=s.on('brk'); s.brass(b,4,.55)
    b=s.on('dial'); s.brass(b,5,.5); cx,cz=.300,.440; a=np.degrees(np.arctan2(s.x[b]-cx,s.z[b]-cz))+17.; r=np.hypot(s.x[b]-cx,s.z[b]-cz); k=np.round(a/3.6); da=np.abs(a-k*3.6)*pi/180*r; L=np.where(k%10==0,.0065,np.where(k%5==0,.0050,.0033)); mk=(1-ss(.00016,.00040,da))*(r>.0338-L)*(r<.0338); c=Cv(.08,.08,.0002); im=np.zeros(c.x.shape,F32)
    for n_ in range(10): th=math.radians(n_*36-17); im=np.maximum(im,c.text(str(n_*10),.0062,(.0247*math.sin(th),.0247*math.cos(th)),"Baskerville.ttc"))
    s.mix(b,ss(.0185,.0195,r)*.75,(.050,.045,.040),.42,.2); e=np.maximum(mk,s.decal(im,c,(cx,-.0150,cz),(1,0,0),(0,0,1),b)); s.mix(b,e*.9,(.72,.67,.54),.5,.1); b=s.on('br'); g=(np.abs(s.x[b]-cx)<.0010)&(s.z[b]>cz+.0368)&(s.z[b]<cz+.0445)&(s.y[b]<-.008); s.c[b[g]]=(.75,.70,.58)
    q=s.on('wal'); s.wood(q,(.40,.27,.165),(.24,.15,.09),.005,5); s.shellac(q,(.75,.60,.45),7,.006,.3,.5); s.hollow(q,.7)
    q=s.on('rope'); x,y,z=s.x[q],s.y[q],s.z[q]; kd=np.array([0]+[pp.get("sg",0) for pp in s.parts[1:]])[s.pid[q]]; W=.1535; top=kd==2; bot=kd==3; cz=np.where(top,1.25,-.86); th=np.arctan2((z-cz)*np.where(bot,W/.19,1),x); rad=np.hypot(x,(z-cz)*np.where(bot,W/.19,1)); arc=top|bot; al=np.where(arc,th*W,z); ph=np.where(arc,np.arctan2(y+.05,rad-W),np.arctan2(y+.05,(x-np.where(kd==-1,-W,W))))
    f=(ph*3/(2*pi)+al/.068*3)%1.; sd=np.sqrt(np.clip(1-(2*f-1)**2,0,1)); fb=np.sin((ph*3/(2*pi)-f*.0+al/.068*3)*2*pi*0+(al*900+ph*9)+(s.n(.02,4,1.2,q)-.5)*9)*.5+.5; n1=s.n(.12,5,1.7,q); n2=s.n(.006,6,1.,q); s.h[q]+=sd*.0024+fb*.00022*sd; s.c[q]=(.475,.385,.265); s.c[q]*=((.55+.45*sd)*(.80+.28*fb)*(.8+.4*n2))[:,None]; s.r[q]=.93; hand=(~arc)*np.exp(-((z+.02)/.42)**4); s.mul(q,hand*(.55+.6*n1),(.56,.50,.45)); s.r[q]-=hand*.25; s.mul(q,top*.6,(.45,.40,.36)); s.mix(q,ss(.70,.74,n2*.5+s.n(.05,8,1.4,q)*.5)*.5,(.62,.54,.40),1.)
    q=s.on('twine'); s.c[q]=(.24,.185,.125); t=np.sin(s.z[q]*2*pi/.0024+np.arctan2(s.y[q]+.05,s.x[q]-W)); s.c[q]*=(.75+.25*t)[:,None]; s.r[q]=.9; s.h[q]+=t*.0005; d=s.on('dark'); s.c[d]=(.018,.015,.012); s.r[d]=.95
# ==== cottage upright, about 1893: 1.52 x .61 x 1.29, the panel over the keys gone, and its revolving stool ==============================
YZ=Matrix(((0,0,1,0),(1,0,0,0),(0,1,0,0),(0,0,0,1)))      # an outline drawn in (y, z), given its thickness along x
FB=T3((0,-.080,.738))@RX(-math.radians(22))      # the fallboard, folded back
@S("piano",2048)
def build():
    p=P("upright_piano",[(0,-.38),(0,0.),(0,.38),(2,.42),(2,.86)],.50); R=random.Random(7); ST=.7053; kz=.7165
    for sg in(-1,1):
        x0,x1=sorted((sg*ST,sg*.735)); p.bar((x0,-.012,.047),(x1,.302,1.2625),K('mah','z','x'),.0025,2,skip='z- z+')
        p.bar((sg*.672-.034,-.016,.79),(sg*.672+.034,.030,1.222),K('mah'),.003,2,skip='z- z+'); p.mould(sg*.672-.024,sg*.672+.024,.905,1.195,[(0,0),(.002,-.004),(.007,-.0045),(.010,-.001),(.010,0)],'mahm',-.016,w=.8)      # pilaster and its little frame
        c=[(-.030,.600),(-.215,.600)]+[(-.256+.030*math.cos(a),.634+.034*math.sin(a)) for a in np.linspace(-1.2,-pi,7)]+[(-.284,.672),(-.262,.700),(-.225,.716),(-.170,.728),(-.120,.752),(-.085,.790),(-.062,.816),(-.030,.822)]
        a,b=sorted((sg*.6480,sg*ST)); p.plate([c],(a,b),K('mah','y','x'),.004,YZ,3); p.lathe([(.022,0),(.022,.003),(.017,.0045),(.013,.003),(.010,.0055),(0,.007)],K('mah','x'),(sg*.648,-.250,.640),24,(-sg,0,0),w=.7)
        a,b=sorted((sg*.6125,sg*.6480)); p.bar((a,-.262,.640),(b,-.075,.7265),K('mah','x','z'),.003,2)      # key block
        X=sg*.672; q=lambda w,z:[(X+u,-.232+v,z) for u,v in rr(-w,w,-w,w,min(w*.14,.006),2)]      # truss
        p.skin([q(*i) for i in((.050,.600),(.050,.583),(.046,.578),(.043,.566),(.036,.560),(.0345,.553),(.0375,.545),(.0385,.520),(.034,.430),(.0275,.300),(.0245,.215),(.0245,.196),(.030,.190),(.030,.180),(.0265,.175),(.0265,.166),(.037,.156),(.037,.136),(.034,.132))],K('mah','z','y'),(False,False),True,28)
        c=[(-.012,.047),(-.262,.047),(-.284,.060),(-.288,.080),(-.280,.100),(-.262,.108),(-.250,.112),(-.246,.134),(-.215,.134),(-.150,.134),(-.090,.128),(-.030,.150),(-.012,.180)]; p.plate([c],(X-.0385,X+.0385),K('mah','y','x'),.004,YZ,3)      # toe block
        for y in(-.225,.255): p.lathe([(.008,-.012),(.0205,-.011),(.0225,-.008),(.0225,.008),(.0205,.011),(.008,.012)],K('br'),(X,y,.0225),18,(1,0,0),w=.7); p.lathe([(.019,0),(.019,.004),(.011,.008),(.009,.020)],K('br'),(X,y,.0465),16,(0,0,-1),w=.6); [p.bar((X+k*.0155-.0015,y-.008,.018),(X+k*.0155+.0015,y+.008,.043),K('br'),.0008,1,w=.5) for k in(-1,1)]
    # lid in two leaves, with the brass hinge between; frieze under it
    p.bar((-.760,-.050,1.2625),(.760,.1262,1.2880),K('mah','x','z'),.0075,4); p.bar((-.760,.1290,1.2625),(.760,.320,1.2880),K('mah','x','z'),.0075,4,skip='z-'); p.tube([(-.752,.1276,1.2868),(.752,.1276,1.2868)],.0026,K('br',one=1),8,w=.8)
    p.bar((-ST,-.018,1.200),(ST,.012,1.2625),K('mah','x'),.0025,2,skip='x- x+ z+'); p.skin([[(x,-.018-d,z) for d,z in((0,1.2300),(.004,1.2300),(.005,1.2345),(.012,1.2420),(.017,1.2520),(.019,1.2540),(.019,1.2625))] for x in(-ST,ST)],K('mahm','x'),(False,False),False,30,out=(0,-1,0))
    # keybed, slip, fallboard
    p.bar((-.7053,-.262,.5830),(.7053,.05,.6300),K('mah','x','z'),.004,2,skip='x- x+ y+'); p.bar((-.6480,-.2790,.6050),(.6480,-.2570,.6990),K('mah','x'),.0035,3,skip='x- x+'); p.bar((-.6125,-.256,.628),(.6125,.06,.6400),K('dark','x','z'),0,skip='x- x+ y+ z-',w=.3)
    p.M=FB; p.bar((-.6460,-.0085,.004),(.6460,.0085,.152),K('mah','x'),.0025,2,skip='x- x+'); p.tube([(-.6460,-.0045,.157),(.6460,-.0045,.157)],.0085,K('mah','x',one=1),14,w=.8); p.tube([(-.6460,-.004,.004),(.6460,-.004,.004)],.0030,K('br',one=1),8,w=.7); p.M=None; p.bar((-.6480,-.010,.795),(.6480,.030,.806),K('mah','x','z'),.002,1,skip='x- x+',w=.6)
    # 52 whites from A to C, 36 blacks; some have sunk, some have lost their ivory
    PI=.0235; lost={3,9,10,17,24,25,31,38,44,46,50}; sunk={5:.004,12:.0075,13:.003,20:.006,27:.0035,33:.0085,34:.002,41:.005,47:.007}
    for i in range(52):
        x=(i-25.5)*PI; d=sunk.get(i,0)+R.uniform(0,.0007); t=kz-d-(.0014 if i in lost else 0); M=T3((R.uniform(-.0003,.0003),0,0)); k='spr' if i in lost else 'ivo'; p.M=M
        p.bar((x-.01130,-.2525,t-.0165),(x+.01130,-.0700,t),K(k,'y','z',i=i),.0011,1 if i in lost else 2,skip='y+ z-',w=1.3); p.bar((x-.0108,-.2490,.640),(x+.0108,-.2470,t-.016),K('spr','x'),0,skip='y+ x- x+ z- z+',w=.4); p.M=None
        if i%7 in(1,4) or i==51: continue
        x+=PI/2+{0:-.0012,2:-.0018,3:.0018,5:-.0025,6:.0}[i%7]; d=R.uniform(0,.0008)+(.006 if i in(12,33) else 0); z=kz-d; o=[]
        for a,b in((.0068,z-.012),(.0066,z+.0040),(.0051,z+.0108),(.0040,z+.0120)): f=(b-z)*.9 if b>z else 0; f2=min((.0108 if b>z+.005 else .001),.02); o.append([(x-a,-.1640+f,b),(x+a,-.1640+f,b),(x+a,-.0700,b),(x-a,-.0700,b)])
        p.skin(o,K('ebo','y','z'),(False,True),True,50,1.1)
    # the open action: rails, brackets, 88 hammers, the gilt plate with its strings behind
    p.bar((-.640,.030,.800),(.640,.075,.850),K('spr','x'),.003,1,skip='x- x+ z-',w=.7); p.bar((-.640,.018,.930),(.640,.040,.962),K('spr','x'),.004,2,skip='x- x+',w=.8); p.bar((-.640,.0405,.932),(.640,.0500,.960),K('felt','x'),.003,1,skip='x- x+ y+',w=.6); p.bar((-.640,.110,.965),(.640,.122,.985),K('dark','x'),.001,1,skip='x- x+',w=.4)
    for i in range(88):
        x=-.590+i*.01345+(0 if i<26 else .010 if i<58 else .020); s=1-.0042*i; y=.052+R.uniform(-.003,.004); d=R.uniform(-.0035,.0035)*(4 if i in(14,37,61,62) else 1); zt=1.066-.00045*i+d; L=.046*s+.008
        p.M=T3((x,y,.845))@RY(R.uniform(-.006,.006)*(5 if i in(14,61) else 1))@RX(-d*2)@T3((-x,-y,-.845)); w_=.0048
        p.bar((x-w_,y-.012,.845),(x+w_,y+.008,.885),K('spr'),.002,1,skip='z-',w=.6); p.tube([(x,y-.002,.882),(x,y,zt-.004)],.0026,K('spr',one=1),5,cap=False,w=.6)
        o=[(y-.004-.013*s,zt-.008),(y+.004,zt-.0135*s),(y+.004+L*.45,zt-.0135*s),(y+.004+L*.78,zt+.001),(y+.004+L*.45,zt+.0155*s),(y+.002,zt+.0155*s),(y-.002-.013*s,zt+.007)]; p.skin([[(x+a,u,v) for u,v in o] for a in(-w_,w_)],K('hf','y','x',i=i),(True,True),True,60,1.1); p.M=None
    p.bar((-.7053,.140,.62),(.7053,.150,1.2625),K('gold','x'),0,skip='y+ x- x+ z- z+ ',w=1.1)
    for x,a in((-.232,.0),(.205,.0),(.560,.0)): p.skin([[(x-.017,.141,z),(x-.012,.118,z),(x-.007,.114,z),(x+.007,.114,z),(x+.012,.118,z),(x+.017,.141,z)] for z in(.62,1.17)],K('gold'),(False,False),False,40,.7,out=(0,-1,0))      # iron struts
    p.bar((-.7053,.1255,1.165),(.7053,.1410,1.200),K('gold','x'),.004,2,skip='x- x+ y+',w=.8)
    for x in(-.644,-.232+.02,.205-.02,.640): p.bar((x-.006,.012,.80),(x+.006,.030,1.115),K('ir'),.002,1,w=.7); p.lathe([(.013,0),(.013,.006),(.008,.010),(0,.0105)],K('br'),(x,.0125,1.095),14,(0,-1,0),w=.8)
    # lower door: frame, moulding, book-matched field; toe rail and pedals
    f=.012
    for x0,x1 in((-ST,-.590),(.590,ST)): p.bar((x0,f,.150),(x1,f+.022,.5835),K('mah'),.0009,1,skip='y+ x- x+ z- z+')
    for z0,z1 in((.150,.222),(.512,.5835)): p.bar((-.590,f,z0),(.590,f+.022,z1),K('mah','x'),.0009,1,skip='y+ x- x+ z- z+')
    p.mould(-.590,.590,.222,.512,[(0,0),(.001,-.006),(.006,-.0085),(.012,-.006),(.016,.001),(.0215,.0035),(.024,.0075),(.0255,.0125)],'mahm',f); p.panel(-.5655,0,.2465,.4875,f+.0125,'ven'); p.panel(0,.5655,.2465,.4875,f+.0125,'ven')
    p.bar((-ST,-.002,.047),(ST,.030,.150),K('mah','x'),.003,2,skip='x- x+ y+'); p.bar((-ST,-.010,.142),(ST,.012,.153),K('mahm','x'),.004,2,skip='x- x+ y+',w=.8)
    for k in(-1,0,1):
        x=k*.078; p.bar((x-.011,-.0032,.060),(x+.011,-.0018,.104),K('dark'),0,skip='y+',w=.4); q=[(x,.02,.078),(x,-.03,.0785),(x,-.065,.084),(x,-.095,.092),(x,-.125,.093),(x,-.150,.088),(x,-.158,.083)]; p.tube(q,.012,K('br',one=1),14,lambda t:(.62+1.30*ss(.35,.72,t)-.75*ss(.90,1.,t),1.-.45*ss(.95,1.,t)),r2=.0052,up=(0,0,1),w=1.5)
    # the stool: turned column, three sabre legs, round seat in worn leather cloth
    q=P("piano_stool"); q.lathe([(0,.0),(.150,.0),(.163,.003),(.168,.010),(.166,.018),(.158,.022)],K('mah','x','z'),(0,0,.452),48); pr=[(.160,.0),(.161,.006),(.156,.016),(.140,.026),(.110,.0325),(.070,.0355),(.030,.0365),(0,.0367)]; q.lathe(pr,K('lea','x','z'),(0,0,.474),48,w=1.2)
    [q.lathe([(.0042,0),(.0036,.0014),(0,.0022)],K('br'),(.1615*math.cos(a),.1615*math.sin(a),.4800),6,(math.cos(a),math.sin(a),.2),w=.8) for a in np.linspace(0,2*pi,54,endpoint=False)]
    q.lathe([(.060,.452),(.058,.440),(.024,.436),(.0125,.430),(.0125,.352)],K('ir'),(0,0,0),20,w=.8); q.lathe([(.0,.356),(.028,.356),(.034,.350),(.034,.342),(.027,.336),(.024,.326),(.030,.312),(.039,.290),(.041,.268),(.034,.246),(.024,.232),(.022,.226),(.030,.220),(.032,.213),(.030,.206),(.036,.200),(.038,.150),(.036,.128),(.028,.120),(.024,.108),(.014,.096),(0,.092)],K('mah'),(0,0,0),32,sharp=50)
    for k in range(3):
        q.M=RZ(2*pi*k/3+pi/2); o=[(.030,.196),(.052,.198),(.082,.186),(.112,.158),(.136,.118),(.158,.078),(.184,.050),(.212,.036),(.226,.030),(.228,.018),(.220,.0),(.196,.0),(.176,.012),(.150,.036),(.126,.070),(.104,.106),(.082,.130),(.060,.140),(.030,.138)]
        o=[(v.x,v.y) for v in rnd([(a,b,0) for a,b in o],.012,2,True)]; q.plate([o],(-.0125,.0125),K('mah','x','y'),.0055,Matrix(((1,0,0,0),(0,0,1,0),(0,1,0,0),(0,0,0,1))),3); q.M=None
    return [p.done(.302,0.),q.done(None,0.)]
@S("piano",2048)
def paint(s):
    w=s.on('mah','mahm'); s.wood(w,(.400,.240,.145),(.200,.108,.066),.0045,3,1.1,.10,.3,.8); v=s.on('ven'); x,z=s.x[v],s.z[v]; ax=np.abs(x)      # one sheet opened like a book: the figure mirrors at the middle
    n=lambda size,seed,b,st=(1,1,1):(lambda P0:(s.P.__setitem__(v,np.stack([ax,P0[:,1]*0,P0[:,2]],1)),s.n(size,seed,b,v,st),s.P.__setitem__(v,P0))[1])(s.P[v].copy())
    t=(ax*.55+.16*np.sin(z*7+1.2)+.10*(n(.45,3,2.)-.5)*2+ (z-.36)**2*1.6)/.0115; t+=n(.12,5,1.6,(1,1,.3))*1.6; k=np.abs(t%2-1); fib=n(.05,8,.9,(1,1,.03)); cu=np.sin((z+n(.12,9,1.8)*.05)*2*pi/.016)*.5+.5; m=np.clip(ss(.15,.9,k)*.8+(fib-.5)*.9+(cu-.5)*.28*ss(.3,.6,n(.3,10,1.9)),0,1); s.c[v]=C(.425,.240,.135)+(C(.165,.082,.050)-C(.425,.240,.135))*m[:,None]; s.r[v]=.5; s.m[v]=0; s.h[v]=(fib-.5)*.00004
    w=s.on('mah','mahm','ven'); x,y,z=s.x[w],s.y[w],s.z[w]; s.shellac(w,(.68,.60,.51),5,.0065,.75,.27); s.sat(w,.84); s.c[w]*=C(1.03,1.0,.90); n1=s.n(.14,5,1.8,w); n2=s.n(.03,6,1.5,w); n3=s.n(.009,7,1.3,w)
    pc=s.on('mah')
    def deco(cv,o,q,h):      # shallow carving, dirt in its hollows
        im=np.clip(.5-cv.d/.0028,0,1).astype(F32); im=im*im*(3-2*im); e=s.decal(im,cv,o,(1,0,0),(0,0,1),q,.05)*(s.ny[q]<-.5); s.h[q]+=e*h; a=s.decal((np.exp(-(cv.d/.0016)**2)).astype(F32),cv,o,(1,0,0),(0,0,1),q,.05)*(s.ny[q]<-.5); s.mul(q,a*.75,(.40,.32,.26)); s.mul(q,e*.2,(1.25,1.2,1.15))
    c=Cv(.40,.16,.0005); c.leaf((0,-.060),(0,.066),.020,.004)
    for i in range(3): a=.50+i*.42; c.leaf((.006,-.040+i*.012),(.006+.075*math.sin(a),-.040+i*.012+.075*math.cos(a)),.012,.003)
    c.scroll((.100,-.012),.030,pi*.9,1.4,.0060,.0022,.003); c.scroll((.148,.012),.018,-pi*.2,-1.3,.0042,.0016,.002); c.leaf((.098,-.040),(.176,-.022),.0085,.003); c.leaf((.120,.012),(.092,.050),.0075,.002); c.fold(); deco(c,(0,.0245,.367),v,.0016)
    for sg in(-1,1):
        c=Cv(.05,.30,.0004); c.line([(0,.125),(0,-.115)],.0010,.0006); c.scroll((.008,.118),.0065,pi/2,-1.1,.0022,.0010)
        for i in range(6): c.leaf((.001,.092-i*.034),(.0135-i*.0009,.110-i*.034),.0042-i*.0003,.0015); c.disc((0,.080-i*.034),.0024-i*.0002)
        c.fold(); deco(c,(sg*.672,-.016,1.050),pc,.0011); c=Cv(.07,.16,.0004); c.leaf((0,-.060),(0,.050),.0150,.003); c.leaf((.004,-.030),(.026,.028),.0075,.002); c.leaf((.003,-.050),(.019,-.010),.0060,.002); c.scroll((.016,.046),.0085,pi/2,-1.2,.0028,.0012); c.fold(); deco(c,(sg*.672,-.270,.480),pc,.0013)
    fy=np.array(FB.inverted(),F32); L_=s.P[pc]@fy[:3,:3].T+fy[:3,3]; c=Cv(.62,.10,.0004); im=np.maximum(c.text("Pembury & Thorne",.046,(0,.012),"SnellRoundhand.ttc"),c.text("WORCESTER, MASS.",.0095,(0,-.026),space=1.4)); f=Cv(.62,.10,.0004); f.scroll((.215,.004),.013,pi,1.3,.0016,.0006); f.scroll((.245,.002),.009,0,-1.2,.0013,.0005); f.leaf((.225,-.010),(.285,-.004),.0035); f.fold(); im=np.maximum(im,f.ink(1.4)*.9)
    o=np.array(FB@V((0,-.0085,.080))); up=np.array(FB.to_3x3()@V((0,0,1))); e=s.decal(im,c,tuple(o),(1,0,0),tuple(up),pc,.006)*(s.ny[pc]<-.5); g=e*ss(.26,.42,s.n(.02,21,1.4,pc)*.6+s.n(.09,22,1.8,pc)*.4); s.mix(pc,g,(.60,.43,.17),.36,.6)
    # rings on the lid, bleaching at one end, damp and lifted veneer low down
    T=(s.nz[w]>.7)*(z>1.27); rg=np.zeros(len(w),F32)
    for a,b,r,k in((-.42,.05,.040,.8),(-.36,.10,.040,.5),(.30,.20,.075,.9),(.12,.02,.036,.6)): d=np.hypot(x-a,y-b); rg=np.maximum(rg,k*(1-ss(.0012,.0045,abs(d-r)))*ss(.28,.5,n2+.12)+k*.35*(d<r))
    s.mix(w,T*rg*.65,(.52,.40,.30),.62); s.mix(w,T*ss(.05,.7,x+(n1-.5)*.5)*.30,(.48,.32,.20),.55); stl=s.ob[w]==1; wet=np.clip(ss(.26,.03,z*np.where(stl,2.6,1.)+(n1-.5)*np.where(stl,.10,.26)),0,1); s.mul(w,wet*.75,(.50,.46,.43)); s.r[w]+=wet*.25; s.mix(w,ss(.52,.64,n2*.6+wet*.36)*wet*.5,(.40,.32,.25),.85)
    fb_=(np.abs(z-.80)<.09)*(y>-.10)*(y<-.03)*(np.abs(x)<.647)*.05; bf=n2*.42+n1*.42+n3*.16+s.edge[w]*.26-.115+wet*.13-fb_-stl*.045; bk=np.clip(ss(.60,.64,bf),0,1); s.mix(w,bk*.75,(.47,.315,.19),.70,h=-.00035); halo=ss(.55,.60,bf)*(1-bk); s.mul(w,halo*.5,(.6,.55,.5))
    s.soil(w,ss(.3,.8,np.exp(-((y+.27)/.02)**2)*np.exp(-((z-.69)/.03)**2)*ss(.2,.5,s.n(.12,30,1.6,w))),(.09,.055,.035),.30,.6); s.hollow(w,.9,(.34,.27,.22),3)
    q=s.on('ivo'); x,y,z=s.x[q],s.y[q],s.z[q]; pt=s.rv[s.pid[q]]; g=s.n(.03,4,1.,q,(1,.06,1)); s.c[q]=(.735,.670,.520); s.c[q]*=(1+(pt[:,1]-.5)*.16+(g-.5)*.10)[:,None]; s.mix(q,ss(.35,.8,pt[:,2]+(s.n(.05,5,1.7,q)-.5)*.8)*.45,(.660,.560,.370)); s.r[q]=.30+(pt[:,3]-.5)*.10; j=np.exp(-((y+.2025)/.00035)**2)*(s.nz[q]>.5); s.mul(q,j*.8,(.35,.27,.18)); s.h[q]-=j*.0002
    s.mul(q,ss(.3,.75,s.crev[q])*.8,(.42,.34,.25)); pl=np.exp(-((y+.215)/.022)**2)*ss(.30,.6,s.n(.02,8,1.4,q)); s.soil(q,pl*.55*(pt[:,4]>.35),(.33,.25,.15),.34,.5); ck=ss(.70,.715,s.n(.02,9,1.,q,(1,.05,1)))*(pt[:,5]>.55); s.mul(q,ck*.7,(.38,.29,.2)); ch=ss(.74,.76,s.n(.012,10,1.4,q)+s.edge[q]*.12)*(y<-.235); s.mix(q,ch,(.50,.385,.24),.8,h=-.0008)
    q=s.on('ebo'); n_=s.n(.02,4,1.4,q); s.c[q]=(.040,.035,.032); s.r[q]=.33+(n_-.5)*.2; s.mix(q,s.edge[q]*.5+ss(.60,.72,n_)*.25,(.13,.095,.07),.5)
    q=s.on('spr'); s.wood(q,(.60,.47,.31),(.46,.33,.20),.0022,9,.4,.14); gl=ss(.45,.6,s.n(.012,11,1.3,q))*(s.y[q]<-.06)*(s.nz[q]>.6); s.mix(q,gl*.7,(.36,.255,.13),.42); s.mul(q,ss(.4,.7,s.n(.1,12,1.8,q))*.5,(.72,.66,.58)); s.hollow(q,.8)
    q=s.on('hf'); y,z=s.y[q],s.z[q]; ii=np.array([a.get('i',0) for a in s.parts])[s.pid[q]]; L=.046*(1-.0042*ii)+.008; u=(y-.052)/L; fe=ss(-.02,.04,u); s.c[q]=(.52,.38,.24); s.r[q]=.7; nf=s.n(.005,3,1.,q); s.mix(q,fe,(.690,.665,.600),1.); un=fe*(1-ss(.10,.15,u)); s.mix(q,un*.8,(.42,.12,.11),1.); s.c[q]*=(.82+nf*.36)[:,None]; s.h[q]+=fe*(nf-.5)*.0007; s.mix(q,ss(.62,.78,u)*(.5+.5*(np.sin(s.x[q]*2*pi/.0021)>.2))*.35,(.36,.34,.31)); mo=ss(.66,.72,s.n(.02,13,1.4,q))*fe; s.mix(q,mo*.7,(.40,.33,.22),1.,h=-.0010)
    q=s.on('felt'); n_=s.n(.008,3,1.,q); s.c[q]=(.33,.10,.085); s.c[q]*=(.75+n_*.5)[:,None]; s.r[q]=1.; s.h[q]+=(n_-.5)*.0006
    q=s.on('gold'); x,z=s.x[q],s.z[q]; n1=s.n(.12,3,1.8,q); n2=s.n(.01,4,1.4,q); s.c[q]=(.47,.355,.175); s.c[q]*=(1+(n1-.5)*.35)[:,None]; s.r[q]=.46+(n1-.5)*.2; s.m[q]=.45; s.h[q]+=(n2-.5)*.00025; s.mul(q,ss(.4,.7,n1)*.6,(.58,.50,.42)); fl=(s.y[q]>.1385)
    for lo,hi,pi_,ti in((-.70,-.245,.0120,.20),(-.215,.190,.0088,.0),(.220,.545,.0072,-.04),(.575,.70,.0072,-.04)):      # wound bass strings, steel trebles, each with its shadow on the plate
        b=fl*(x>lo)*(x<hi)*(z<1.165); u=(x+(1.165-z)*ti)/pi_; a=np.abs(u-np.round(u))*pi_; r_=.0016 if ti>0 else .0008; s.mul(q,b*(1-ss(r_,r_*3.4,a)),(.25,.22,.18)); wi=b*(1-ss(r_*.7,r_*1.1,a)); s.mix(q,wi,(.46,.27,.15) if ti>0 else (.40,.38,.35),.38,.9); s.h[q]+=wi*.0012*np.sqrt(np.clip(1-(a/r_)**2,0,1))
    pn=fl*(z>1.204); 
    for r0 in range(4): zz=1.214+r0*.0115; u=(x+r0*.0033)/.0132; a=np.hypot((u-np.round(u))*.0132,z-zz); s.mul(q,pn*(1-ss(.0030,.0055,a)),(.35,.30,.25)); s.mix(q,pn*(1-ss(.0026,.0031,a)),(.30,.31,.34),.40,.9); s.h[q]+=pn*(1-ss(.0020,.0032,a))*.0018
    s.rust(q,ss(.63,.74,n1*.55+n2*.45),6,.8); s.hollow(q,.6)
    b=s.on('br'); s.brass(b,2,.75*(s.y[b]<-.10)*(s.z[b]<.12)*(s.z[b]>.07)); i=s.on('ir'); s.iron(i,3,rusty=.5); d=s.on('dark'); s.c[d]=(.020,.016,.013); s.r[d]=.95
    q=s.on('lea'); x,y,z=s.x[q],s.y[q],s.z[q]; r=np.hypot(x,y); n1=s.n(.07,3,1.7,q); d,i_=s.cells(.0042,4,q,wob=.5); s.c[q]=(.150,.080,.060); s.c[q]*=(1+(n1-.5)*.5+(i_-.5)*.10)[:,None]; s.r[q]=.52-(1-ss(.05,.14,r))*.14; s.h[q]+=ss(0,.35,d)*.00012; s.mul(q,(1-ss(.0,.14,d))*.35,(.6,.5,.45)); d2,_=s.cells(.030,8,q,wob=1.2); ck=(1-ss(.0,.035,d2))*ss(.40,.6,n1); s.mix(q,ck*.75,(.36,.22,.14),.8,h=-.0004); s.mix(q,ss(.72,.76,n1*.6+s.n(.012,9,1.3,q)*.4+ss(.13,.16,r)*.08),(.43,.33,.225),.9,h=-.0005)
# ==== flat-topped trunk of about 1890, canvas and slats; walnut jewel box with a lid that lifts =========================================
def quarter(r,n=7,bump=.10): return [(0,0),(r,0)]+[(r*(1-bump*math.sin(3*t)**2*0+bump*(.5-.5*math.cos(4*t)))*math.cos(t),r*(1+bump*(.5-.5*math.cos(4*t)))*math.sin(t)) for t in np.linspace(0,pi/2,n)[1:-1]]+[(0,r)]
JB,JT=.093,.130      # where the box parts, and its full height
@S("trunk",2048)
def build():
    p=P("steamer_trunk",[(0,-.15),(0,.15)],.50); X,Y=.440,.250; Z0,ZS,Z1=.014,.4425,.5700; R=random.Random(5)
    p.bar((-X,-Y,Z0),(X,Y,ZS-.0015),K('cvs','x'),.007,3); p.bar((-X,-Y,ZS+.0015),(X,Y,Z1),K('cvs','x'),.007,3)
    def ring(z0,z1,o,k='tin'):      # a sheet-iron band round all four sides, and its nails
        p.bar((-X-o,-Y-o,z0),(X+o,-Y+.002,z1),K(k,'x'),.0008,1,skip='y+',w=.9); p.bar((-X-o,Y-.002,z0),(X+o,Y+o,z1),K(k,'x'),.0008,1,skip='y-',w=.5)
        for sg in(-1,1): a,b=sorted((sg*(X-.002),sg*(X+o))); p.bar((a,-Y,z0),(b,Y,z1),K(k,'y','x'),.0008,1,skip='y- y+',w=.8)
        z=(z0+z1)/2; p.nails([(x,-Y-o,z) for x in np.arange(-.40,.41,.08)],.0036,K('nl'),h=.0016,n=7,lo=True); [p.nails([(sg*(X+o),y,z) for y in np.arange(-.20,.21,.08)],.0036,K('nl'),(sg,0,0),.0016,7,lo=True) for sg in(-1,1)]
    ring(ZS-.024,ZS-.0020,.0016); ring(ZS+.0020,ZS+.024,.0018)
    for z0,z1 in((Z0-.0012,Z0+.024),(Z1-.024,Z1+.0012)): ring(z0,z1,.0014)
    for sg in(-1,1):      # top edges folded over; uprights at the corners
        a,b=sorted((sg*(Y-.026),sg*(Y+.0010))); p.bar((-X,a,Z1-.001),(X,b,Z1+.0014),K('tin','x','z'),.0006,1,skip='z-'); a,b=sorted((sg*(X-.026),sg*(X+.0010))); p.bar((a,-Y,Z1-.001),(b,Y,Z1+.0014),K('tin','y','z'),.0006,1,skip='z-')
        for sy in(-1,1):
            a,b=sorted((sg*(X-.022),sg*(X+.0012))); c,d=sorted((sy*(Y-.022),sy*(Y+.0012)))
            for z0,z1 in((Z0+.02,ZS-.02),(ZS+.02,Z1-.02)): p.bar((a,c,z0),(b,d,z1),K('tin','z','y'),.0040,2,w=.8)
            for z,uz in((Z0-.0012,1),(ZS-.0030,-1),(ZS+.0030,1),(Z1+.0014,-1)):      # pressed corners, a fan on each face
                if z<.02 and sy>0: continue
                rad=.052 if uz<0 and z>.5 else .044; cx,cy=sg*(X+.0016),sy*(Y+.0016); q=quarter(rad)
                p.plate([[(cx-sg*u,z+uz*v) for u,v in q]],(0,.0014),K('tin','x'),.0006,T3((0,cy,0))@(FRONT if sy<0 else Matrix(((1,0,0,0),(0,0,1,0),(0,1,0,0),(0,0,0,1)))),1,w=1.1); p.plate([[(cy-sy*u,z+uz*v) for u,v in q]],(0,.0014) if sg>0 else (-.0014,0),K('tin','y','x'),.0006,T3((cx,0,0))@YZ,1,w=1.1)
                if z>.5: p.plate([[(cx-sg*u,cy-sy*v) for u,v in q]],(Z1+.0010,Z1+.0026),K('tin','x','z'),.0006,None,1,w=1.2); p.lathe([(.0165,0),(.0150,.0020),(.0090,.0038),(0,.0044)],K('tin','x','z'),(cx-sg*.0175,cy-sy*.0175,Z1+.0022),14); p.nails([(cx-sg*a,cy-sy*b,Z1+.0026) for a,b in((.041,.010),(.010,.041),(.036,.036))],.0036,K('nl'),(0,0,1),.0014,7,lo=True)
    def slat(a,b,ax,n):      # ash batten with a tin shoe at each end
        p.bar(a,b,K('ash',ax,n),.0032,2); i='xyz'.index(ax); o='xyz'.index(n); j=3-i-o; s_=1 if (a[o]+b[o])>0 else -1
        for e in(0,1):
            lo=[min(u,v)-.0010 for u,v in zip(a,b)]; hi=[max(u,v)+.0010 for u,v in zip(a,b)]
            if e: lo[i]=hi[i]-.040
            else: hi[i]=lo[i]+.040
            p.bar(lo,hi,K('tin',ax,n),.0030,2,w=1.1); c=[(u+v)/2 for u,v in zip(lo,hi)]; c[o]=hi[o] if s_>0 else lo[o]; d=[0,0,0]; d[o]=s_
            for k in(-1,1): u=list(c); u[j]+=k*.011; p.nails([u],.0042,K('nl'),d,.0020,8,lo=True)
        for t in(.30,.5,.70): u=[a[q]+(b[q]-a[q])*t for q in range(3)]; u[j]=(a[j]+b[j])/2; u[o]=max(a[o],b[o]) if s_>0 else min(a[o],b[o]); d=[0,0,0]; d[o]=s_; p.nails([u],.0040,K('nl'),d,.0014,8,lo=True)
    for y in(-.158,-.053,.053,.158): slat((-X+.030,y-.021,Z1-.002),(X-.030,y+.021,Z1+.0095),'x','z')
    for z in(.120,.285): slat((-X+.026,-Y-.0095,z-.020),(X-.026,-Y+.002,z+.020),'x','y'); [slat((sg*(X-.002),-Y+.028,z-.020),(sg*(X+.0095),Y-.028,z+.020),'y','x') for sg in(-1,1)]
    for y in(-.17,.17): p.bar((-X+.03,y-.024,0),(X-.03,y+.024,Z0+.002),K('ash','x','z'),.003,1,skip='z- z+')
    for sg in(-1,1):      # handles: whole on the right, on the left only a stub hangs
        M=T3((sg*(X+.0005),0,.362))@RZ(pi/2 if sg>0 else -pi/2); p.M=M
        for k in(-1,1):
            c=[(k*.082+a,b) for a,b in rr(-.024,.024,-.021,.021,.007,3)]; p.plate([c],(0,.0018),K('tin'),.0007,FRONT,1,w=1.2); p.tube([(k*.082,-.0010,.022),(k*.082,-.0110,.017),(k*.082,-.0135,.0),(k*.082,-.0110,-.017),(k*.082,-.0010,-.022)],.0135,K('tin',one=1),8,lambda t:(1.,1.),r2=.0011,up=(0,0,1),w=1.1); p.nails([(k*.082+a,-.0018,b) for a in(-.018,.018) for b in(-.015,.015)],.0034,K('nl'),h=.0016,n=7,lo=True)
        if sg>0: q=[(-.110,-.0062,.0),(-.082,-.0068,0),(-.050,-.013,0),(-.025,-.022,-.002),(0,-.026,-.004),(.025,-.022,-.002),(.050,-.013,0),(.082,-.0068,0),(.110,-.0062,0)]; p.tube(q,.0125,K('lea','x',one=1),10,lambda t:(1.+.12*math.cos(4*pi*t),1.),r2=.0036,up=(0,1,0),w=1.3)
        else: p.tube([(-.108,-.0062,.0),(-.082,-.0068,0),(-.062,-.012,-.003),(-.047,-.0155,-.018),(-.041,-.0140,-.045),(-.043,-.0105,-.072)],.0125,K('lea','x',one=1),10,lambda t:(1.-.35*ss(.85,1,t),1.-.4*ss(.85,1,t)),r2=.0034,up=(0,1,0),w=1.3)
        p.M=None
    yb=-Y-.0016; o=[(v.x,v.y) for v in rnd([(-.040,.438,0),(-.040,.380,0),(-.022,.352,0),(0,.340,0),(.022,.352,0),(.040,.380,0),(.040,.438,0)],[.003,.010,.012,.008,.012,.010,.003],4,True)]; p.plate([o,key(0,.372,1.)[::-1]],(-yb-.0002,-yb+.0030),K('br'),.0010,FRONT,2,w=1.8); p.bar((-.010,yb-.0004,.350),(.010,yb+.001,.385),K('dark'),0,skip='y+')      # lock
    p.nails([(sg*.032,yb-.0030,z) for sg in(-1,1) for z in(.388,.430)]+[(0,yb-.0030,.348)],.0034,K('br'),h=.0014,n=8); o=[(v.x,v.y) for v in rnd([(-.024,.500,0),(-.028,.452,0),(-.017,.440,0),(-.014,.402,0),(0,.396,0),(.014,.402,0),(.017,.440,0),(.028,.452,0),(.024,.500,0),(0,.512,0)],.004,3,True)]; p.plate([o],(-yb+.0028,-yb+.0056),K('br'),.0010,FRONT,2,w=1.8); p.bar((-.012,yb-.0085,.404),(.012,yb-.0050,.428),K('br'),.0012,2,w=1.3); p.nails([(sg*.016,yb-.0056,.486) for sg in(-1,1)],.0036,K('br'),h=.0015,n=8)
    for x in(-.255,.255):      # spring catches either side
        p.plate([rr(x-.017,x+.017,.374,.4385,.005,3)],(-yb-.0002,-yb+.0020),K('br'),.0007,FRONT,1,w=1.4); p.plate([rr(x-.017,x+.017,.4465,.486,.005,3)],(-yb-.0002,-yb+.0020),K('br'),.0007,FRONT,1,w=1.4); p.tube([(x,yb-.004,.386),(x,yb-.0085,.402),(x,yb-.0085,.440),(x,yb-.0060,.462),(x,yb-.0100,.474)],.0095,K('br',one=1),8,lambda t:(1.-.35*t,1.),r2=.0022,up=(0,1,0),w=1.4); p.nails([(x+a,yb-.0020,z) for a in(-.0125,.0125) for z in(.380,.480)],.0028,K('br'),h=.0012,n=7)
    for x in(-.28,.28): p.bar((x-.020,Y,.40),(x+.020,Y+.0035,.49),K('tin','z','y'),.001,1,skip='y-',w=.6); p.lathe([(.0045,-.022),(.0045,.022)],K('tin'),(x,Y+.0045,ZS),8,(1,0,0),w=.6)
    # -- jewel box: origin on the floor; the lid's origin is its hinge, at the back edge, .093 up
    q=P("jewel_box"); hx,hy=.140,.100; rg=lambda dx,z,r=.0022:[(a,b,z) for a,b in rr(-hx+dx,hx-dx,-hy+dx,hy-dx,max(r,.0004),3)]
    q.skin([rg(.0030,0),rg(.0004,.0004),rg(.0,.0015),rg(.0,.0070),rg(.0008,.0090),rg(.0030,.0108),rg(.0036,.0120)],K('wal','x'),(True,False),True,30,1.4); q.skin([rg(.0036,.0120),rg(.0036,JB-.0008),rg(.0044,JB)],K('wal','x'),(False,False),True,30,1.8); q.skin([rg(.0044,JB),rg(.0125,JB),rg(.0133,JB-.0008),rg(.0133,JB-.0070)],K('wal','x','z'),(False,False),True,30,1.6,out=(0,0,1))
    q.skin([rg(.0128,JB-.0055,.004),rg(.0145,JB-.0060,.004),rg(.0160,JB-.0085,.004),rg(.0165,.030,.004),rg(.0215,.0225,.006),rg(.040,.0200,.010)],K('vel','x','z'),(False,True),True,60,1.4)
    for i in range(4): y=-.058+i*.020; q.tube([(-.118,y,.031),(-.004,y,.031)],.0112,K('vel','x',one=1),12,w=1.3)      # ring rolls; the rest is an open well
    q.bar((-.003,-.080,.018),(.003,.080,.070),K('vel','y','x'),.0020,2,w=1.2)
    f=-hy+.0036; q.plate([[(0+a,.066+b) for a,b in oval(0,0,.0085,.0125,24)],key(0,.0675,.62)[::-1]],(-f-.0004,-f+.0004),K('mop'),.00015,FRONT,1,w=2.5); q.bar((-.004,f-.0001,.054),(.004,f+.001,.076),K('dark'),0,skip='y+',w=.6); q.bar((-.018,-hy+.0045,JB-.0002),(.018,-hy+.0122,JB+.0004),K('br','x','z'),.0002,1,w=1.6)
    for x in(-.085,.085): q.bar((x-.014,hy-.0118,JB-.0002),(x+.014,hy-.0044,JB+.0004),K('br','x','z'),.0002,1,w=1.4); q.lathe([(.0021,-.014),(.0021,.014)],K('br'),(x,hy-.0025,JB),10,(1,0,0),w=1.4)
    l=P("jewel_box_lid"); H=JT-JB; rl=lambda dx,z,r=.0022:[(a,b-hy,z) for a,b in rr(-hx+dx,hx-dx,-hy+dx,hy-dx,max(r,.0004),3)]
    l.skin([rl(.0044,.0004),rl(.0125,.0004),rl(.0133,.0012),rl(.0133,.0150)],K('wal','x','z'),(False,False),True,30,1.6,out=(0,0,-1)); l.skin([rl(.0044,.0004),rl(.0036,.0012),rl(.0036,.0215)],K('wal','x'),(False,False),True,30,1.8); l.skin([rl(.0036,.0215),rl(.0012,.0225),rl(.0002,.0240),rl(.0002,.0262),rl(.0016,.0282)],K('wal','x'),(False,False),True,30,1.4); l.skin([rl(.0016,.0282),rl(.012,.0310,.004),rl(.030,.0340,.008),rl(.055,.0362,.012),rl(.080,H,.010)],K('wat','x','z'),(False,True),True,60,2.)
    N,Mm=36,26; g=[]      # quilted lid lining: sunk where the buttons draw it in
    for j in range(Mm+1):
        r=[]
        for i in range(N+1): x=-(hx-.0133)+i/N*2*(hx-.0133); y=-(hy-.0133)+j/Mm*2*(hy-.0133); e=min(hx-.0133-abs(x),hy-.0133-abs(y)); d=min(math.hypot(x-a,y-b) for a in(-.075,0,.075) for b in(-.043,.043)); r.append((x,y-hy,.0128-.0068*ss(0,.014,e)+.0060*math.exp(-(d/.010)**2)))
        g.append(r)
    l.skin(g,K('vel','x','z'),(False,False),False,180,1.4,out=(0,0,-1)); [l.lathe([(.0036,0),(.0030,.0012),(0,.0018)],K('vel','x','z'),(a,b-hy,.0116),10,(0,0,-1),w=1.) for a in(-.075,0,.075) for b in(-.043,.043)]
    return [p.done(None,0.),q.done(None,0.),l.done()]
@S("trunk",2048)
def paint(s):
    q=s.on('cvs'); x,y,z=s.x[q],s.y[q],s.z[q]; a=np.where(np.abs(s.nx[q])>.7,y,x); b=np.where(np.abs(s.nz[q])>.7,y,z); wv=np.sin(a*2*pi/.0021)*np.sin(b*2*pi/.0021); n1=s.n(.18,3,1.8,q); n2=s.n(.03,4,1.5,q); n3=s.n(.007,5,1.2,q); s.c[q]=(.205,.168,.126); s.c[q]*=(1+(n1-.5)*.5+wv*.05+(n3-.5)*.12)[:,None]; s.r[q]=.72+(n3-.5)*.1; s.m[q]=0; s.h[q]+=wv*.00010+(n1-.5)*.0004+(n2-.5)*.0002
    we=n2*.32+n1*.32+n3*.36+s.edge[q]*.34-.012; s.mix(q,ss(.605,.72,we)*.62,(.390,.330,.245),.92,h=-.00012); s.mix(q,ss(.74,.76,we)*.8,(.30,.215,.13),.9,h=-.0005); wet=ss(.16,.0,z+(n1-.5)*.22); s.mul(q,wet*.7,(.48,.43,.38)); s.mix(q,ss(.0,.05,wet)*(1-ss(.05,.30,wet))*.18,(.36,.31,.24))
    s.mul(q,ss(.35,.75,n1)*(s.nz[q]>.5)*.5,(.72,.68,.62)); sc=strokes(s,q,[(-.36,.05,-.20,-.10,.0007),(.02,.20,.16,.10,.0006),(.20,-.12,.36,-.02,.0008),(-.12,-.2,.02,-.17,.0006)])*(s.nz[q]>.5); s.mix(q,sc*.7,(.47,.40,.29),.9,h=-.0003); s.hollow(q,1.,(.34,.29,.24),2)
    c=Cv(.13,.085,.0004); tr=Cv(.13,.085,.0004).rect((0,0),.118,.072,.002).ink(1.5); t=np.maximum.reduce([c.text("STEAMER TRUNK",.0080,(0,.020),"Baskerville.ttc",space=1.1),c.text("NOT WANTED",.0165,(0,.002),"Copperplate.ttc"),c.text("ON VOYAGE",.0125,(0,-.018),"Copperplate.ttc",space=1.1),Cv(.13,.085,.0004).rect((0,0),.108,.062,.001,line=.0006).ink(1.4)]); o=(-.27,-.2500,.202); ar=((.9986,0,.052),(-.052,0,.9986)); e=s.decal(tr,c,o,*ar,q,.004); g=e*ss(.44,.46,s.n(.05,21,1.5,q)*.8+.16); tk=s.decal(t,c,o,*ar,q,.004); s.mix(q,g,(.62,.535,.38),.85,h=.0002); s.mix(q,g*ss(.5,.8,n1),(.44,.35,.22)); s.mix(q,g*tk*.8,(.26,.085,.06))      # what is left of a label
    w=s.on('ash'); s.wood(w,(.56,.42,.26),(.38,.255,.145),.0040,3,.8,.12); s.shellac(w,(.72,.58,.42),4,.006,.35,.42); s.sat(w,.75); n1=s.n(.10,5,1.7,w); n2=s.n(.02,6,1.4,w); bk=ss(.55,.63,n1*.5+n2*.4+s.edge[w]*.30-.02); s.mix(w,bk*.65,(.50,.405,.285),.78); s.mul(w,ss(.66,.72,n1*.4+n2*.6)*.6,(.42,.36,.30)); s.mul(w,ss(.15,0,s.z[w]+(n1-.5)*.1)*.6,(.5,.45,.4)); s.hollow(w,.9,(.36,.30,.24))
    t=s.on('tin'); n1=s.n(.08,3,1.7,t); n2=s.n(.012,4,1.4,t); s.c[t]=(.135,.128,.118); s.r[t]=.46+(n1-.5)*.3; s.m[t]=.35; s.mix(t,ss(.45,.8,s.edge[t]*.8+(n2-.5)*.8+(n1-.5)*.4),(.40,.385,.36),.38,.9); s.rust(t,ss(.52,.64,n1*.5+n2*.4+s.crev[t]*.15+ss(.12,0,s.z[t])*.12),5,.95); s.h[t]+=(n2-.5)*.00012; s.hollow(t,.6)
    k=s.on('nl'); s.iron(k,3,(.19,.175,.155),.45,.7); s.mix(k,s.edge[k]*.5,(.42,.40,.36),.35,.9); b=s.on('br'); s.brass(b,2,.25)
    l=s.on('lea'); n1=s.n(.03,3,1.6,l); d,_=s.cells(.0035,4,l,wob=.6); d2,_=s.cells(.012,5,l,(1,2.4,1),wob=.8); s.c[l]=(.205,.115,.065); s.c[l]*=(1+(n1-.5)*.6)[:,None]; s.r[l]=.62; s.h[l]+=ss(0,.3,d)*.0001; ck=1-ss(0,.09,d2); s.mul(l,ck*.7,(.4,.32,.26)); s.h[l]-=ck*.0003; s.mix(l,ss(.55,.68,n1+s.edge[l]*.2)*.6,(.385,.265,.165),.85)
    w=s.on('wal','wat'); tp=s.kind[s.pid[w]]=='wat'; x,y,z=s.x[w].copy(),s.y[w].copy(),s.z[w]; s.wood(w,(.420,.270,.160),(.190,.110,.065),.0030,8,1.6,.05,.0,1.1); b1=s.n(.035,11,1.8,w); b2=s.n(.012,12,1.5,w); bu=np.sin(b1*38+b2*7)*.5+.5; s.mix(w,ss(.2,.9,bu)*.55,(.165,.092,.055)); s.mix(w,ss(.66,.70,s.n(.007,13,1.,w))*ss(.5,.65,b1)*.8,(.10,.055,.035)); s.shellac(w,(.80,.68,.55),6,.0035,.35,.22); s.sat(w,.80)
    yl=y+.100; dx=.140-np.abs(x); dy=.100-np.abs(np.where(tp,yl,y)); ed=np.minimum(dx,dy); ln=lambda d,a,h:1-ss(h,h+.00022,np.abs(d-a)); st=tp*np.maximum(ln(ed,.0150,.00055),ln(ed,.0195,.00030)); s.mix(w,st*.9,(.66,.52,.32),.32); s.mix(w,tp*ln(ed,.0168,.00085)*.9,(.055,.040,.032),.3); fr=(~tp)*(s.ny[w]<-.7)*(z<.088)*(z>.014)*(y>-.0975); s.mix(w,(np.maximum(ln(np.minimum(.1364-np.abs(x),np.minimum(z-.012,.093-z)),.0070,.00045),0)*fr)*.9,(.66,.52,.32),.32)
    r=np.abs(x)/.034+np.abs(yl)/.022; mp=tp*(1-ss(.985,1.,r)); s.mix(w,tp*(1-ss(1.08,1.10,r))*.95,(.60,.46,.27),.32); irr=s.n(.010,15,1.6,w); s.mix(w,mp,(.66,.645,.585),.20); s.c[w]+=(mp*(irr-.5))[:,None]*C(.22,.05,-.20); n1=s.n(.05,16,1.6,w); s.mix(w,ss(.60,.68,n1*.5+b2*.3+s.edge[w]*.3-.03)*.7,(.43,.30,.185),.6); s.mix(w,tp*(1-ss(.0008,.0022,np.abs(np.hypot(x+.07,yl-.02)-.026)))*ss(.4,.6,b1)*.6,(.55,.43,.31),.6); s.hollow(w,.8)
    m=s.on('mop'); i_=s.n(.006,4,1.5,m); s.c[m]=(.68,.66,.60); s.c[m]+=((i_-.5))[:,None]*C(.20,.04,-.18); s.r[m]=.22
    v=s.on('vel'); n1=s.n(.05,3,1.7,v); n2=s.n(.008,4,1.2,v); n3=s.n(.0015,5,.6,v); s.c[v]=(.190,.050,.060); s.c[v]*=(.70+n1*.45+(n3-.5)*.45)[:,None]; s.r[v]=1.; s.h[v]+=(n3-.5)*.00030+(n2-.5)*.0002; ba=ss(.57,.66,n1*.5+n2*.35+s.edge[v]*.30); s.mix(v,ba*.75,(.330,.225,.185),1.,h=-.0003); s.mix(v,ss(.5,.8,n1)*.30,(.33,.15,.13)); s.mul(v,np.clip(1-s.ao[v],0,1)*.5,(.55,.5,.5))
    d=s.on('dark'); s.c[d]=(.015,.013,.011); s.r[d]=.95
# ==== linen damask cloth for the dining table: cut flat, dropped on the table, left there ================================================
CW,CH=2.62,1.72
@S("cloth",2048)
def custom():
    q=[]
    IN=[(0,.754),(.010,.755),(.030,.763),(.044,.777),(.055,.7805),(.075,.7862)]; hx,hy=1.025,.577      # dining_table's own edge, measured: flat, then a slope over the last 7 cm
    R=[(0,.728)]+IN; bm=bmesh.new(); vv=[[bm.verts.new((sx*(hx-d),.006+sy*(hy-d),z+.0004)) for sx,sy in((-1,-1),(1,-1),(1,1),(-1,1))] for d,z in R]
    for a,b in zip(vv,vv[1:]): [bm.faces.new((a[k],a[(k+1)%4],b[(k+1)%4],b[k])) for k in range(4)]
    bm.faces.new(vv[-1]); bm.faces.new(vv[0][::-1]); me=bpy.data.meshes.new("c"); bm.to_mesh(me); bm.free(); o=bpy.data.objects.new("c",me); bpy.context.collection.objects.link(o); o.modifiers.new("c","COLLISION"); o.collision.thickness_outer=.0045; o.collision.cloth_friction=22; q.append(o)
    nx,ny=164,108; a=math.radians(-1.6); from mathutils import noise; vs=[]; fs=[(j*(nx+1)+i,j*(nx+1)+i+1,(j+1)*(nx+1)+i+1,(j+1)*(nx+1)+i) for j in range(ny) for i in range(nx)]
    for j in range(ny+1):
        for i in range(nx+1): x=(i/nx-.5)*CW; y=(j/ny-.5)*CH; vs.append((x*math.cos(a)-y*math.sin(a)+.012,x*math.sin(a)+y*math.cos(a)-.014,.800+.010*noise.noise(V((x*3,y*3,2)))))
    me=bpy.data.meshes.new("table_cloth_dining"); me.from_pydata(vs,[],fs); u=me.uv_layers.new(name="UVMap").data
    for l in me.loops: k=l.vertex_index; u[l.index].uv=((k%(nx+1))/nx,(k//(nx+1))/ny)
    o=bpy.data.objects.new("table_cloth_dining",me); bpy.context.collection.objects.link(o); m=o.modifiers.new("c","CLOTH"); s=m.settings; s.quality=7; s.mass=.16; s.tension_stiffness=24; s.compression_stiffness=20; s.shear_stiffness=7; s.bending_stiffness=.16; s.air_damping=1.6; s.tension_damping=9; s.bending_damping=.6; cs=m.collision_settings; cs.collision_quality=4; cs.distance_min=.003; cs.use_self_collision=True; cs.self_distance_min=.004; N=int(os.environ.get("CLOTHF",85)); m.point_cache.frame_end=N; sc=bpy.context.scene; sc.frame_end=N
    for f in range(1,N+1): sc.frame_set(f)
    me=bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); [bpy.data.objects.remove(i) for i in q+[o]]; o=bpy.data.objects.new("table_cloth_dining__",me); bpy.context.collection.objects.link(o); bpy.context.view_layer.objects.active=o; z0=min(v.co.z for v in me.vertices)
    n=len(me.vertices); src=o.copy(); src.data=me.copy(); bpy.context.collection.objects.link(src); g=o.vertex_groups.new(name="e"); g.add([i for i in range(n) if not .03<(i%(nx+1))/nx<.97 or not .04<(i//(nx+1))/ny<.96],1.,"REPLACE"); d=o.modifiers.new("d","DECIMATE"); d.ratio=.22; d.vertex_group="e"; d.invert_vertex_group=True; d.vertex_group_factor=.25; ap(o); t=o.modifiers.new("t","DATA_TRANSFER"); t.object=src; t.use_loop_data=True; t.data_types_loops={'CUSTOM_NORMAL'}; t.loop_mapping='POLYINTERP_NEAREST'; o.data.shade_smooth(); src.data.shade_smooth(); ap(o); bpy.data.objects.remove(src)      # fewer triangles, the folds of the fine cloth in the normals
    for v in o.data.vertices:      # thinning cuts corners: keep every point clear of the real table
        ax,ay=hx-abs(v.co.x),hy-abs(v.co.y-.006); d=min(ax,ay)
        if d<=-.002: continue
        z=float(np.interp(d,*zip(*IN)))+.0045
        if v.co.z>.74 or d>.03: v.co.z=max(v.co.z,z)
        elif ax<ay: v.co.x=math.copysign(hx+.003,v.co.x)
        else: v.co.y=.006+math.copysign(hy+.003,v.co.y-.006)
    me=o.data; me.calc_loop_triangles(); print("PIECE",o.name,"tris",len(me.loop_triangles),"z",[round(f(v.co.z for v in me.vertices),3) for f in(min,max)],"x",[round(f(v.co.x for v in me.vertices),3) for f in(min,max)],"y",[round(f(v.co.y for v in me.vertices),3) for f in(min,max)])
    # what sixty years of dinners and twenty-five of damp left on it; drawn flat, before it was laid
    W=2048; H=int(W*CH/CW/4)*4; px=CW/W; x,y=np.meshgrid(((np.arange(W)+.5)*px-CW/2).astype(F32),((np.arange(H)+.5)*px-CH/2).astype(F32)); 
    def cl(size,seed,beta=1.8,sx=1.,sy=1.): q=vol(112,beta,seed); u=(x/size/sx*4+40.); t=(y/size/sy*4+40.); i,j=np.floor(u).astype(int),np.floor(t).astype(int); a,b=u-i,t-j; g=lambda p,r:q[r%112,p%112,seed%112]; return ((g(i,j)*(1-a)+g(i+1,j)*a)*(1-b)+(g(i,j+1)*(1-a)+g(i+1,j+1)*a)*b).astype(F32)
    n1,n2,n3=cl(.9,3),cl(.16,4,1.6),cl(.03,5,1.2); th=cl(.010,6,.6,12,1)*.5+cl(.010,7,.6,1,12)*.5; e=np.minimum(CW/2-abs(x),CH/2-abs(y)); c=np.ones((H,W,3),F32)*C(.735,.700,.610); c*=(1+(n1-.5)*.16+(th-.5)*.13)[...,None]; mul=lambda w,k:c.__imul__(1-np.clip(w,0,1)[...,None]*(1-C(*k))); r=np.full((H,W),.88,F32); h=(th-.5)*.00012
    dm=Cv(CW,CH,px); k=Cv(.40,.40,px)      # the damask: wreaths in the field, a leaf border, seen only in the sheen
    for i in range(12): a=2*pi*i/12; k.leaf((.090*math.cos(a),.090*math.sin(a)),(.128*math.cos(a+.36),.128*math.sin(a+.36)),.011); k.leaf((.090*math.cos(a),.090*math.sin(a)),(.066*math.cos(a+.40),.066*math.sin(a+.40)),.008)
    k.ring((0,0),.090,.0016); [k.leaf((.006*math.cos(a),.006*math.sin(a)),(.040*math.cos(a),.040*math.sin(a)),.010) for a in np.arange(0,2*pi,pi/4)]; [k.leaf((sx*.200,sy*.200),(sx*.150,sy*.165),.010) for sx in(-1,1) for sy in(-1,1)]
    t=k.ink(1.5); u=((x+CW/2)/.40%1*(t.shape[1]-1)).astype(int); v=((y+CH/2-.06)/.40%1*(t.shape[0]-1)).astype(int); f=t[v,u]*(e>.27); b=np.zeros((H,W),F32); al=np.where(CW/2-abs(x)<CH/2-abs(y),y,x); p=(al/.058)%1-.5; f=np.maximum(f,(1-ss(.0,.0016,np.abs(e-.195-.018*np.sin(al*2*pi/.232))-.0022))*1.); f=np.maximum(f,1-ss(.85,1.,np.hypot((p*.058)/.020,(e-.195-.018*np.sin(al*2*pi/.232)-.018*np.sign(np.sin(al*2*pi/.116)))/.0085))); f=np.maximum(f,np.maximum(1-ss(0,.0014,abs(e-.250)-.0025),1-ss(0,.0014,abs(e-.140)-.0025)))
    r-=f*.30; c*=(1+f*.10)[...,None]; h+=f*.00005
    hem=1-ss(.0,.0012,abs(e-.018)); st=hem*(np.sin(al*2*pi/.0034)>0); h+=ss(.0195,.0175,e)*.0004-hem*.00025; mul(st*.35+hem*.2,(.70,.66,.58)); mul(ss(.010,.0,e)*.5,(.70,.62,.50))
    for ax,L in((x,(-.98,-.655,-.33,0,.33,.655,.98)),(y,(-.43,0,.43))):      # folded away in a drawer for years
        for i,g in enumerate(L): d=ax-g+(n2-.5)*.004; w=(.55+.9*n2)*(.7 if i%2 else 1); h+=(1 if i%2 else -1)*np.exp(-np.abs(d)/.0045)*.0016*w; mul(np.exp(-(d/.0032)**2)*.45*w,(.72,.64,.50))
    R=random.Random(8)
    for a,b,q,k_,co in((-.42,.16,.052,.9,(.62,.45,.26)),(-.36,.12,.052,.55,(.62,.45,.26)),(.55,-.22,.040,.8,(.60,.42,.25)),(.18,.30,.075,.7,(.52,.30,.26)),(-.78,-.25,.034,.7,(.60,.44,.28)),(.84,.24,.10,.55,(.66,.54,.36)),(.30,-.55,.13,.5,(.68,.56,.38)),(-1.12,.50,.20,.7,(.66,.55,.38)),(1.05,-.62,.24,.75,(.64,.52,.35))):      # tea, wine, and damp
        d=np.hypot(x-a,y-b)*(1+(n2-.5)*.5+(n1-.5)*.5)/q; mul((ss(1.,.90,d)*(.10+.55*n2)*(.5+.5*d)+np.exp(-((d-.96)/(.02+.04*n1))**2)*(.25+.8*n2))*k_,co)
    sp=np.zeros((H,W),F32)      # foxing: small soft rusty dots in drifts
    for a,b,q in [(R.gauss(u,.16),R.gauss(v,.13),R.choice((.0014,.0018,.0022,.0030,.0045))) for u,v,m in((-.8,.1,60),(.35,-.35,70),(.95,.3,60),(-.25,.55,45),(.1,.1,30),(-1.05,-.6,40)) for _ in range(m)]:
        i,j,o_=int((a+CW/2)/px),int((b+CH/2)/px),int(q*3/px)+2; g=(slice(max(j-o_,0),max(j+o_,0)),slice(max(i-o_,0),max(i+o_,0))); sp[g]=np.maximum(sp[g],np.exp(-(((x[g]-a)**2+(y[g]-b)**2)/(q*q))**.8)*(.35+.65*R.random()))
    mul(sp*.75,(.66,.47,.28)); mul(ss(.45,.8,n1)*.45,(.88,.80,.64)); mul(ss(.60,.72,cl(.25,9))*ss(.30,.05,e)*.45,(.70,.60,.44))
    gy,gx=np.gradient(h,px); n=np.stack([-gx,-gy,np.ones_like(gx)],-1); n/=np.linalg.norm(n,axis=-1,keepdims=True); orm=np.stack([np.ones_like(r),np.clip(r,0,1),r*0],-1); ok=np.ones((H,W),bool)
    o.data.materials.clear(); o.data.materials.append(material("own_table_cloth",{k:save("table_cloth_"+k,a,ok,None,k=="normal",k!="albedo") for k,a in(("albedo",np.clip(c,.02,.95)),("normal",n*.5+.5),("orm",orm))},two=True)); return [o]
# ---- put together ----------------------------------------------------------------------------------------------------------------
def material(name,t,blend=False,two=False):
    m=bpy.data.materials.new(name); m.use_nodes=True; m.use_backface_culling=not two; nt=m.node_tree; bs=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED'); L=nt.links.new; T={}
    for k in t: T[k]=nt.nodes.new("ShaderNodeTexImage"); T[k].image=bpy.data.images.load(t[k]); T[k].image.name=os.path.splitext(os.path.basename(t[k]))[0]; T[k].image.colorspace_settings.name='sRGB' if k=="albedo" else 'Non-Color'
    nm=nt.nodes.new("ShaderNodeNormalMap"); sp=nt.nodes.new("ShaderNodeSeparateColor"); L(T["albedo"].outputs[0],bs.inputs["Base Color"]); L(T["normal"].outputs[0],nm.inputs["Color"]); L(nm.outputs[0],bs.inputs["Normal"]); L(T["orm"].outputs[0],sp.inputs[0]); L(sp.outputs[1],bs.inputs["Roughness"]); L(sp.outputs[2],bs.inputs["Metallic"])
    if blend: L(T["albedo"].outputs[1],bs.inputs["Alpha"]); m.surface_render_method='BLENDED'
    return m
class Mesh:      # gathers patches of finished meshes, turned or mirrored, and keeps the normals they were given
    def __init__(s): s.v=[]; s.f=[]; s.u=[]; s.n=[]; s.mi=[]; s.mats=[]
    def add(s,o,M=None,groups=None,mat=None):
        me=o.data; M=M or Matrix(); nv=len(me.vertices); co=np.empty(nv*3,F32); me.vertices.foreach_get("co",co); co=co.reshape(-1,3)@np.array(M.to_3x3()).T+np.array(M.translation); nr=np.empty(len(me.loops)*3,F32); me.corner_normals.foreach_get("vector",nr); nr=nr.reshape(-1,3)@np.array(M.to_3x3().inverted_safe()); nr/=np.maximum(np.linalg.norm(nr,axis=1,keepdims=True),1e-9); uv=np.empty(len(me.loops)*2,F32); me.uv_layers[0].data.foreach_get("uv",uv); uv=uv.reshape(-1,2); g=me.attributes.get("grp"); flip=M.determinant()<0; base=sum(map(len,s.v)); s.v.append(co)
        if mat not in s.mats: s.mats.append(mat)
        k=s.mats.index(mat)
        for p in me.polygons:
            if groups is not None and g and round(g.data[p.index].value) not in groups: continue
            l=list(p.loop_indices); l=l[::-1] if flip else l; s.f.append([base+me.loops[i].vertex_index for i in l]); s.u+=[uv[i] for i in l]; s.n+=[nr[i] for i in l]; s.mi.append(k)
    def build(s,name):
        me=bpy.data.meshes.new(name); me.from_pydata(np.concatenate(s.v),[],s.f); me.uv_layers.new(name="UVMap").data.foreach_set("uv",np.array(s.u,F32).ravel()); me.polygons.foreach_set("material_index",s.mi)
        for m in s.mats: me.materials.append(m)
        me.shade_smooth(); me.normals_split_custom_set([tuple(map(float,n)) for n in s.n]); bm=bmesh.new(); bm.from_mesh(me); bmesh.ops.delete(bm,geom=[v for v in bm.verts if not v.link_faces],context='VERTS'); bm.to_mesh(me); bm.free(); o=bpy.data.objects.new(name,me); bpy.context.collection.objects.link(o); me.calc_loop_triangles()
        c=[v.co for v in me.vertices]; print("PIECE",name,"tris",len(me.loop_triangles),"x %.3f %.3f y %.3f %.3f z %.3f %.3f"%tuple(f_(v[i] for v in c) for i in range(3) for f_ in(min,max)),flush=True); return o
def keep(name,res):      # finished pieces wait in the cache, so one set can be worked on without the rest
    for o in res: o.name=o.name[:-2]; o.data.name=o.name
    bpy.data.libraries.write(f"{CACHE}/{name}.blend",set(res),fake_user=True)
    for o in res: bpy.data.objects.remove(o)
def make(name):
    t0=time.time(); e=SETS[name]; PARTS.clear(); random.seed(name)
    if "custom" in e: return keep(name,e["custom"]())
    objs=e["build"]()
    unwrap(objs,e["px"]); h=hashlib.md5(str(e["px"]).encode())
    for o in objs:
        me=o.data; a=np.empty(len(me.vertices)*3,F32); me.vertices.foreach_get("co",a); u=np.empty(len(me.loops)*2,F32); me.uv_layers[0].data.foreach_get("uv",u); i=np.empty(len(me.polygons),F32); me.attributes["pid"].data.foreach_get("value",i); h.update(np.round(a,5).tobytes()+np.round(u,4).tobytes()+i.tobytes())
    z=f"{CACHE}/{name}_{h.hexdigest()[:10]}.npz"
    if os.path.exists(z): b=dict(np.load(z))
    else:
        for q in os.listdir(CACHE): (os.remove(f"{CACHE}/{q}") if q.startswith(name+"_") and q.endswith(".npz") else 0)
        b=bake(objs,e["px"],e.get("floor")); np.savez(z,**b)
    t1=time.time(); x=X(b,e["px"],list(PARTS)); e["paint"](x); t=x.out(name); m=material("own_"+name,t,two=e.get("two",False)); by={o.name:o for o in objs}; res=[]; ex=e["extra"]() if "extra" in e else {}
    for n,ps in (e["compose"] if "compose" in e else {o.name:[(o.name,None,[Matrix()])] for o in objs}).items():
        M=Mesh()
        for on,gs,Ms in ps: [M.add(by[on],q,gs,m) for q in Ms]
        for o in ex.get(n,[]): M.add(o,None,None,o.data.materials[0])
        res.append(M.build(n+"__"))
    for o in objs: bpy.data.objects.remove(o)
    print("SET",name,"model and bake %.0fs, paint %.0fs"%(t1-t0,time.time()-t1),flush=True); keep(name,res)
for n in SETS:
    if not ONLY or n in ONLY or not os.path.exists(f"{CACHE}/{n}.blend"): make(n)
for c in(bpy.data.objects,bpy.data.meshes,bpy.data.materials,bpy.data.images): [c.remove(o) for o in list(c)]
for n in SETS:
    with bpy.data.libraries.load(f"{CACHE}/{n}.blend") as (a,b): b.objects=a.objects
    for o in b.objects: bpy.context.collection.objects.link(o); o.location=(0,0,0)
bpy.ops.export_scene.gltf(filepath=OUT,export_format='GLB',export_yup=True,export_apply=False,export_tangents=False,export_image_format='AUTO',export_attributes=False,export_vertex_color='NONE',export_extras=False)
d=open(OUT,"rb").read(); n=struct.unpack("<I",d[12:16])[0]; j=json.loads(d[20:20+n])      # the red channel of ORM is occlusion: the exporter has no slot for it
for m in j["materials"]:
    if m.get("alphaMode")!="BLEND": m["occlusionTexture"]={"index":m["pbrMetallicRoughness"]["metallicRoughnessTexture"]["index"]}
    m["doubleSided"]=m["name"].endswith("_cloth")
t=json.dumps(j,separators=(",",":")).encode(); t+=b" "*(-len(t)%4); b=d[20+n:]; open(OUT,"wb").write(struct.pack("<III",0x46546C67,2,20+len(t)+len(b))+struct.pack("<II",len(t),0x4E4F534A)+t+b)
