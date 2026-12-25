"""Fixtures of the house (stove, bath, sinks, closet, radiator, furnace, register, sluice box) -> game/assets/kit/wares.glb
blender -b --factory-startup --python tools/blender/build_wares.py -- <out.glb> [set,set]     sets: crank hall stove tub bath sink furnace
Every set shares one painted atlas. A set not named is taken from the cache ($WARES_CACHE), so one piece can be reworked in a minute.
Model -> unwrap -> bake position, normal, hollows and edges -> paint in metres on the real shape (so no seam or repeat shows) -> albedo, normal, ORM."""
import bpy,bmesh,sys,math,random,os,json,struct,hashlib
import numpy as np
from mathutils import Vector as V,Matrix
A=sys.argv[sys.argv.index("--")+1:]; OUT=A[0]; ONLY=A[1].split(",") if len(A)>1 else []; CACHE=os.environ.get("WARES_CACHE","/tmp/wares_cache"); os.makedirs(CACHE,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True); random.seed(5); pi=math.pi; F32=np.float32
FONTS="/System/Library/Fonts/Supplemental/"     # only read as shapes for the raised lettering
SETS={}     # name: (pixels, builder, painter)
def S(name,px):
    def d(f): SETS.setdefault(name,{})["px"]=px; SETS[name][f.__name__.split("_")[0]]=f; return f
    return d
# ---- flat drawings: signed distance on a grid, for pierced castings, ornament and lettering ----------------------------------------
class Cv:
    def __init__(s,w,h,px=.001): s.w,s.h,s.px=w,h,px; s.nx,s.ny=int(round(w/px)),int(round(h/px)); s.x,s.y=np.meshgrid((np.arange(s.nx)+.5)*px-w/2,(np.arange(s.ny)+.5)*px-h/2); s.d=np.full(s.x.shape,9.,F32)
    def put(s,d,k=0.,cut=False):
        if cut: s.d=np.maximum(s.d,-d)
        elif k>0: h=np.clip(.5+.5*(s.d-d)/k,0,1); s.d=(s.d*(1-h)+d*h-k*h*(1-h)).astype(F32)
        else: s.d=np.minimum(s.d,d)
        return s
    def line(s,pts,w0,w1=None,k=0.,cut=False):      # a bar of varying width along points
        w1=w0 if w1 is None else w1; n=len(pts)-1; D=np.full(s.x.shape,9.,F32); L=[0]
        for a,b in zip(pts,pts[1:]): L.append(L[-1]+math.dist(a,b))
        for i,(a,b) in enumerate(zip(pts,pts[1:])):
            ra=w0+(w1-w0)*L[i]/L[-1]; rb=w0+(w1-w0)*L[i+1]/L[-1]; m=max(ra,rb)+.02; i0,i1=int((min(a[0],b[0])-m+s.w/2)/s.px),int((max(a[0],b[0])+m+s.w/2)/s.px)+1; j0,j1=int((min(a[1],b[1])-m+s.h/2)/s.px),int((max(a[1],b[1])+m+s.h/2)/s.px)+1
            q=(slice(max(j0,0),max(j1,0)),slice(max(i0,0),max(i1,0))); x=s.x[q]; y=s.y[q]; dx,dy=b[0]-a[0],b[1]-a[1]; t=np.clip(((x-a[0])*dx+(y-a[1])*dy)/max(dx*dx+dy*dy,1e-12),0,1); D[q]=np.minimum(D[q],np.hypot(x-a[0]-t*dx,y-a[1]-t*dy)-(ra+(rb-ra)*t)/1)
        return s.put(D,k,cut)
    def disc(s,c,r,k=0.,cut=False): return s.put(np.hypot(s.x-c[0],s.y-c[1])-r,k,cut)
    def ring(s,c,r,w,k=0.): return s.put(abs(np.hypot(s.x-c[0],s.y-c[1])-r)-w,k)
    def rect(s,c,w,h,r=0.,k=0.,cut=False,line=None):
        qx=abs(s.x-c[0])-w/2+r; qy=abs(s.y-c[1])-h/2+r; d=np.hypot(np.maximum(qx,0),np.maximum(qy,0))+np.minimum(np.maximum(qx,qy),0)-r
        return s.put(abs(d)-line if line else d,k,cut)
    def scroll(s,c,r,a0,turns,w0,w1,k=0.,end=.18,n=40,sg=1,mir=None):      # a C-scroll curling inward from radius r
        p=[]
        for i in range(n+1): t=i/n; q=r*((1-t)**1.15*(1-end)+end); a=a0+sg*t*turns*2*pi; p.append((c[0]+q*math.cos(a),c[1]+q*math.sin(a)))
        s.line(p,w0,w1,k); s.disc(p[-1],w1*1.9,k)
        return s
    def fold(s,x=True,y=False):      # mirror what is drawn on the + side
        if x: s.d=np.minimum(s.d,s.d[:,::-1])
        if y: s.d=np.minimum(s.d,s.d[::-1])
        return s
    def text(s,t,size,c,font="Copperplate.ttc",arc=None,sx=1.,space=1.):
        cu=bpy.data.curves.new("t","FONT"); cu.body=t; cu.size=size; cu.align_x='CENTER'; cu.align_y='CENTER'; cu.space_character=space
        try: cu.font=bpy.data.fonts.load(FONTS+font,check_existing=True)
        except Exception: pass
        o=bpy.data.objects.new("t",cu); bpy.context.collection.objects.link(o); me=o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); me.calc_loop_triangles(); W=np.array([v.co[:2] for v in me.vertices]).reshape(-1,2); T=[t_.vertices[:] for t_ in me.loop_triangles]; W[:,0]*=sx
        if arc: a=pi/2-W[:,0]/abs(arc)*(1 if arc>0 else -1); R=abs(arc)+W[:,1]*(1 if arc>0 else -1); a=a if arc>0 else a+pi; W=np.stack([np.cos(a)*R,np.sin(a)*R],1)
        W=W+np.array(c); k=2; M=np.zeros((s.ny*k,s.nx*k),bool); G=((W+np.array([s.w,s.h])/2)/s.px*k-.5)
        for a,b,c_ in T:
            p=G[[a,b,c_]]; lo=np.maximum(np.floor(p.min(0)).astype(int),0); hi=np.minimum(np.ceil(p.max(0)).astype(int)+1,[M.shape[1],M.shape[0]])
            if (hi<=lo).any(): continue
            X,Y=np.meshgrid(np.arange(lo[0],hi[0]),np.arange(lo[1],hi[1])); e=[(p[(i+1)%3,0]-p[i,0])*(Y-p[i,1])-(p[(i+1)%3,1]-p[i,1])*(X-p[i,0]) for i in range(3)]; q=((e[0]>=0)&(e[1]>=0)&(e[2]>=0))|((e[0]<=0)&(e[1]<=0)&(e[2]<=0)); M[lo[1]:hi[1],lo[0]:hi[0]]|=q
        bpy.data.objects.remove(o); m=M.reshape(s.ny,k,s.nx,k).mean((1,3)); return m.astype(F32)
    def dome(s,H,w,flat=1.): t=np.clip(-s.d/w,0,1); return (H*np.sqrt(np.clip(1-(1-t)**2,0,1))).astype(F32)
    def loops(s,tol=.0003):      # outlines of the drawing
        d=np.pad(s.d,1,constant_values=.01); d=np.where(d==0,1e-7,d); ny,nx=d.shape; E={}; ins=d<0
        def pt(i,j,hz):
            if hz: a,b=d[j,i],d[j,i+1]; return ((i-.5+a/(a-b))*s.px-s.w/2,(j-.5)*s.px-s.h/2)
            a,b=d[j,i],d[j+1,i]; return ((i-.5)*s.px-s.w/2,(j-.5+a/(a-b))*s.px-s.h/2)
        q=ins[:-1,:-1]*1+ins[:-1,1:]*2+ins[1:,1:]*4+ins[1:,:-1]*8
        T={1:[(3,0)],2:[(0,1)],3:[(3,1)],4:[(1,2)],5:[(3,2),(1,0)],6:[(0,2)],7:[(3,2)],8:[(2,3)],9:[(2,0)],10:[(0,3),(2,1)],11:[(2,1)],12:[(1,3)],13:[(1,0)],14:[(0,3)]}
        for j,i in zip(*np.nonzero((q>0)&(q<15))):
            k=[(i,j,1),(i+1,j,0),(i,j+1,1),(i,j,0)]
            for a,b in T[int(q[j,i])]: E[k[a]]=k[b]
        out=[]
        while E:
            st=next(iter(E)); l=[st]; c=E.pop(st)
            while c!=st and c in E: l.append(c); c=E.pop(c)
            P=np.array([pt(*k) for k in l])
            if len(P)>7: out.append(thin(P,tol))
        return [l for l in out if len(l)>2]
def thin(P,tol):      # closed Douglas-Peucker
    i=int(np.argmax(((P-P[0])**2).sum(1)))
    def dp(Q):
        if len(Q)<3: return Q[:1]
        a,b=Q[0],Q[-1]; n=b-a; L=np.hypot(*n); d=abs((Q[:,0]-a[0])*n[1]-(Q[:,1]-a[1])*n[0])/L if L>1e-9 else np.hypot(*(Q-a).T); k=int(np.argmax(d))
        return np.vstack([dp(Q[:k+1]),dp(Q[k:])]) if d[k]>tol else Q[:1]
    return np.vstack([dp(P[:i+1]),dp(np.vstack([P[i:],P[:1]]))])
# ---- solids ------------------------------------------------------------------------------------------------------------------------
def rnd(pts,r,n=4,closed=False):      # round the corners of a polyline (2D or 3D); r a number or one per point
    pts=[V(p) for p in pts]; N=len(pts); o=[]
    for i,p in enumerate(pts):
        R=r[i] if isinstance(r,(list,tuple)) else r
        if (not closed and i in(0,N-1)) or R<=0: o.append(p.copy()); continue
        a=pts[i-1]-p; b=pts[(i+1)%N]-p; la,lb=a.length,b.length; a/=la; b/=lb; ang=a.angle(b)
        if ang>pi-.02 or ang<.02: o.append(p.copy()); continue
        t=min(R/math.tan(ang/2),la*.49,lb*.49); R_=t*math.tan(ang/2); m=(a+b).normalized(); c=p+m*(R_/math.sin(ang/2)); u=(p+a*t-c); w=(p+b*t-c); th=u.angle(w)
        for k in range(n+1): f=k/n; o.append(c+(u*math.sin((1-f)*th)+w*math.sin(f*th))/math.sin(th))
    return o
def rrect(x0,x1,y0,y1,r,nc=6,ns=(4,4)):      # rounded rectangle, counter-clockwise, always the same number of points
    o=[]; r=min(r,(x1-x0)/2-1e-5,(y1-y0)/2-1e-5)
    for (cx,cy,a),(nx,ny),k in zip(((x1-r,y0+r,-pi/2),(x1-r,y1-r,0),(x0+r,y1-r,pi/2),(x0+r,y0+r,pi)),((0,1),(-1,0),(0,-1),(1,0)),(ns[1],ns[0],ns[1],ns[0])):
        for i in range(nc+1): b=a+pi/2*i/nc; o.append((cx+r*math.cos(b),cy+r*math.sin(b)))
        L=(y1-y0-2*r) if ny else (x1-x0-2*r); p=o[-1]
        for i in range(1,k): o.append((p[0]+nx*L*i/k,p[1]+ny*L*i/k))
    return o
def along(d,up=V((0,0,1))):      # matrix whose Z looks along d
    d=V(d).normalized(); return d.to_track_quat('Z','Y').to_matrix().to_4x4()
class P:
    """one kit piece, Z up, metres, front to -Y"""
    def __init__(s,name): s.name=name; s.obs=[]; s.reps=[]; s.g=0; s.w=1.
    def add(s,bm,pid,bevel=0,seg=2,sharp=40,hard=False,M=None,w=None):
        if M is not None: bm.transform(M)
        me=bpy.data.meshes.new(s.name); bm.to_mesh(me); bm.free(); return s.mesh(me,pid,bevel,seg,sharp,hard,w)
    def mesh(s,me,pid,bevel=0,seg=2,sharp=40,hard=False,w=None,flat=0):
        o=bpy.data.objects.new(s.name,me); bpy.context.collection.objects.link(o); me.shade_smooth(); bpy.context.view_layer.objects.active=o
        if bevel: b=o.modifiers.new("b","BEVEL"); b.width=bevel; b.segments=seg; b.limit_method='ANGLE'; b.angle_limit=math.radians(30); b.use_clamp_overlap=True
        ap(o)
        if sharp<180: me.set_sharp_from_angle(angle=math.radians(sharp))
        if hard or bevel: m=o.modifiers.new("w","WEIGHTED_NORMAL"); m.keep_sharp=True; m.weight=60; ap(o)
        for n,v in(("pid",pid),("grp",s.g),("uvw",s.w if w is None else w),("flat",flat)): a=me.attributes.new(n,'FLOAT','FACE'); a.data.foreach_set("value",[float(v)]*len(me.polygons))
        s.obs.append(o); return o
    def box(s,c,d,pid,bevel=.002,rot=None,seg=2,w=None,taper=None):
        bm=bmesh.new(); bmesh.ops.create_cube(bm,size=1)
        for v in bm.verts:
            t=taper if taper and v.co.z>0 else (1,1); v.co=V((v.co.x*d[0]*t[0],v.co.y*d[1]*t[1],v.co.z*d[2])); v.co=(rot@v.co if rot else v.co)+V(c)
        return s.add(bm,pid,min(bevel,min(d)*.45),seg,w=w)
    def skin(s,rings,pid,cap=(True,True),closed=True,sharp=40,w=None,M=None,loop=False,face=0):      # rings of equal length, joined in order; face: an open bowl cannot tell its inside, so say whether its bottom looks up (1) or down (-1)
        bm=bmesh.new(); R=[[bm.verts.new(V(p)) for p in r] for r in rings]; n=len(R[0])
        for A_,B in list(zip(R,R[1:]))+([(R[-1],R[0])] if loop else []):
            for k in range(n if closed else n-1):
                f=[A_[k],A_[(k+1)%n],B[(k+1)%n],B[k]]; u=[]
                for v in f:
                    if not any((v.co-q.co).length<1e-7 for q in u): u.append(v)
                if len(u)>2: bm.faces.new(u)
        if cap[0] and not loop: bm.faces.new(R[0][::-1])
        if cap[1] and not loop: bm.faces.new(R[-1])
        bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=1e-6); bmesh.ops.recalc_face_normals(bm,faces=bm.faces); bm.faces.ensure_lookup_table()
        if face and max(bm.faces,key=lambda f:len(f.verts)).normal.z*face<0: bmesh.ops.reverse_faces(bm,faces=bm.faces)
        elif not face and closed and not loop and not(cap[0] and cap[1]):      # an open pipe: outside is away from its own middle line
            vol=tot=0
            for a,r in zip(R,rings):
                m=sum((V(p) for p in r),V())/n
                for v in a:
                    if v.is_valid:
                        for f in v.link_faces: d=(f.calc_center_median()-m).dot(f.normal)*f.calc_area(); vol+=d; tot+=(f.calc_center_median()-m).length*f.calc_area()
            if vol<-.25*tot: bmesh.ops.reverse_faces(bm,faces=bm.faces)
        return s.add(bm,pid,0,2,sharp,False,M,w)
    def lathe(s,prof,pid,c=(0,0,0),n=32,d=(0,0,1),r=0,rn=3,scale=(1,1),sharp=40,w=None,closed=False):
        """profile of (radius, height along d); r rounds its corners"""
        q=rnd([(p[0],0,p[1]) for p in prof],r,rn,closed); M=Matrix.Translation(V(c))@along(d); rings=[[(max(p.x,0)*math.cos(2*pi*i/n)*scale[0],max(p.x,0)*math.sin(2*pi*i/n)*scale[1],p.z) for i in range(n)] for p in q]
        return s.skin(rings,pid,(q[0].x>1e-6 and not closed,q[-1].x>1e-6 and not closed),True,sharp,w,M,closed)
    def pipe(s,a,b,r,pid,n=20,k=3,w=None):      # long straight run, cut into lengths so the atlas is not ruled by one strip
        a,b=V(a),V(b)
        for i in range(k): s.tube([a.lerp(b,i/k),a.lerp(b,(i+1)/k)],r,pid,n,cap=False,w=w)
    def tube(s,pts,r,pid,n=12,rfn=None,closed=False,r2=None,cap=True,w=None,up=None,sharp=50,rn=False):      # frame carried along, so nothing twists or pinches
        pts=[V(p) for p in pts]; N=len(pts); T=[]; R=[]
        for i in range(N): a=pts[i-1] if closed or i else pts[0]; b=pts[(i+1)%N] if closed or i<N-1 else pts[-1]; T.append((b-a).normalized())
        u=V(up) if up else (V((0,0,1)) if abs(T[0].z)<.9 else V((0,1,0))); u=(u-T[0]*u.dot(T[0])).normalized()
        for i in range(N):
            if i: u=(u-T[i]*u.dot(T[i])).normalized()
            v=T[i].cross(u); f=rfn(i/(N-1)) if rfn else 1.; f=f if isinstance(f,tuple) else (f,f); R.append([pts[i]+u*math.cos(2*pi*k/n)*(r2 or r)*f[1]+v*math.sin(2*pi*k/n)*r*f[0] for k in range(n)])
        if rn and not closed:      # rounded ends
            for e,k in((0,1),(-1,-2)):
                c=pts[e]; t=T[e]*(-1 if e==0 else 1); ex=[[c+(q-c)*math.cos(a)+t*r*math.sin(a) for q in R[e]] for a in(.5,1.0,1.4)]; R=(ex[::-1]+R) if e==0 else R+ex
        return s.skin(R,pid,(cap,cap),True,sharp,w,None,closed)
    def plate(s,loops,z,pid,bevel=.001,M=None,bn=2,w=None,sharp=60):      # flat outline(s) with holes, given thickness and rounded edges; z=(lo,hi)
        from mathutils.geometry import delaunay_2d_cdt as cdt
        Ls=[np.asarray(l,float)[:,:2] for l in loops]; M=M or Matrix()
        def inside(q):
            r=np.zeros(len(q),bool)
            for l in Ls:
                m=np.roll(l,-1,0)
                for i0 in range(0,len(q),4000): x=q[i0:i0+4000,None,0]; y=q[i0:i0+4000,None,1]; c=((l[:,1]>y)!=(m[:,1]>y)); X_=l[:,0]+(y-l[:,1])/np.where(m[:,1]==l[:,1],1e-12,m[:,1]-l[:,1])*(m[:,0]-l[:,0]); r[i0:i0+4000]^=((c&(x<X_)).sum(1)%2).astype(bool)
            return r
        bm=bmesh.new(); u=bm.loops.layers.uv.new("UVMap"); top=[]; edges=[]; rows=[]; k0=0; uvo={}
        for l in Ls:
            e=np.roll(l,-1,0)-l; e/=np.maximum(np.hypot(*e.T),1e-9)[:,None]; n=np.stack([-e[:,1],e[:,0]],1); q=n+np.roll(n,1,0); L_=np.maximum(np.hypot(*q.T),.3); q/=L_[:,None]; f=np.minimum(2/L_,1.6)[:,None]; mid=(l+np.roll(l,-1,0))/2
            if inside(mid[::max(1,len(l)//9)]+n[::max(1,len(l)//9)]*2e-5).mean()<.5: q=-q
            R=[(l+q*f*bevel*(1-math.sin(pi/2*i/bn)),z[1]-bevel*(1-math.cos(pi/2*i/bn)) ) for i in range(bn+1)]+[(l,z[0])]; vs=[]
            for j,(p_,zz) in enumerate(R):
                vv=[bm.verts.new((*c,zz)) for c in p_]; vs.append(vv); o_=[0,*[bevel*i/bn for i in range(1,bn+1)],bevel+(z[1]-bevel-z[0])*.45][j]
                for v,c,d in zip(vv,l+q*f*bevel,q): uvo[v]=(c[0]-d[0]*o_,c[1]-d[1]*o_)
            N=len(l)
            for A_,B in zip(vs,vs[1:]):
                for i in range(N):
                    if (A_[i].co-A_[(i+1)%N].co).length<1e-7 and (B[i].co-B[(i+1)%N].co).length<1e-7: continue
                    bm.faces.new((A_[i],A_[(i+1)%N],B[(i+1)%N],B[i]))
            top+=[tuple(v.co[:2]) for v in vs[0]]; rows.append((vs[0],vs[-1])); edges+=[(k0+i,k0+(i+1)%N) for i in range(N)]; k0+=N
        tv=[v for r_ in rows for v in r_[0]]; bv=[v for r_ in rows for v in r_[1]]; back=set()
        for lv,pts,zz in((tv,top,z[1]),(bv,[tuple(v.co[:2]) for v in bv],z[0])):
            V_,_,Fs,ov,_,_=cdt([V(p) for p in pts],edges,[],0,1e-7); C=np.array([sum((V_[i] for i in f),V((0,0)))/3 for f in Fs]); ok=inside(C); nv=[]
            for v,o_ in zip(V_,ov):
                if len(o_): nv.append(lv[o_[0]])
                else: w_=bm.verts.new((v.x,v.y,zz)); uvo[w_]=(v.x,v.y); nv.append(w_)
            for f,g in zip(Fs,ok):
                t=[nv[i] for i in f]
                if not g or len(set(t))<3: continue
                try: fc=bm.faces.new(t)
                except ValueError: continue
                if zz==z[0]: back.add(fc)
        for f in bm.faces:
            for l in f.loops: l[u].uv=(l.vert.co.x+9,l.vert.co.y) if f in back else uvo[l.vert]      # flat map: the face with its edges folded outward round it, the back a sheet of its own
        bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=1e-7); bmesh.ops.recalc_face_normals(bm,faces=bm.faces); bm.transform(M); me=bpy.data.meshes.new("p"); bm.to_mesh(me); bm.free(); me.uv_layers[0].name="UVMap"
        return s.mesh(me,pid,0,2,sharp,True,w,1)
    def cast(s,parts,pid,vox=.004,smooth=4,tris=3000,w=None,fac=.5):      # melt closed solids into one casting with soft joints, as iron and china come out of a mould
        obs=[]; keep=s.obs[:]; g=s.g
        for f in parts: f()
        obs=[o for o in s.obs if o not in keep]; s.obs=keep; o=join(obs); m=o.modifiers.new("r","REMESH"); m.mode='VOXEL'; m.voxel_size=vox; ap(o)
        if smooth: m=o.modifiers.new("s","SMOOTH"); m.factor=fac; m.iterations=smooth; ap(o)
        o.data.calc_loop_triangles(); m=o.modifiers.new("d","DECIMATE"); m.ratio=min(1,tris/max(len(o.data.loop_triangles),1)); ap(o); me=o.data.copy(); bpy.data.objects.remove(o)
        for a in list(me.attributes):
            if a.name in("pid","grp","uvw","flat","sharp_edge","custom_normal"): me.attributes.remove(a)
        return s.mesh(me,pid,0,2,180,False,w,2)
    def bolt(s,c,d,a,h,pid,kind="hex",washer=0,turn=0.,w=None):      # a = across flats
        q=along(d); k={"hex":6,"square":4}.get(kind); M=Matrix.Translation(V(c))
        if washer: s.lathe([(0,0),(washer/2,0),(washer/2,a*.13),(0,a*.13)],pid,c,20,d,.0006,1,w=w); M=Matrix.Translation(V(c)+V(d).normalized()*a*.12)
        if k: R=a/2/math.cos(pi/k); rings=[[(R*f*math.cos(2*pi*(i+.5)/k+turn),R*f*math.sin(2*pi*(i+.5)/k+turn),z) for i in range(k)] for f,z in((1,0),(1,h*.8),(.86,h))]; s.skin(rings,pid,M=M@q,sharp=25,w=w)
        else: s.lathe([(0,h),(a*.25,h*.96),(a*.42,h*.6),(a*.5,0)],pid,c,14,d,w=w)      # round or slotted head
    def rep(s,g,M): s.reps.append((g,M))
    def done(s,wall=None,floor=0.): o=join(s.obs); unseen(o,wall,floor); o.name=s.name; o.data.name=s.name; o["reps"]=[(g,*[x for r in M for x in r]) for g,M in s.reps]; return o
def ap(o):
    bpy.context.view_layer.objects.active=o; bpy.ops.object.select_all(action='DESELECT'); o.select_set(True)
    for m in list(o.modifiers): bpy.ops.object.modifier_apply(modifier=m.name)
def unseen(o,wall,floor,rays=48):      # drop what nobody can ever see (backs against the wall, joints inside each other), give little paint to what is hardly seen
    from mathutils.bvhtree import BVHTree
    bm=bmesh.new(); bm.from_mesh(o.data); bm.faces.ensure_lookup_table(); T=BVHTree.FromBMesh(bm); D=[]; w=bm.faces.layers.float["uvw"]; dead=[]
    for i in range(rays): z=1-(i+.5)/rays; a=i*2.39996; r=math.sqrt(1-z*z); D.append(V((r*math.cos(a),r*math.sin(a),z*.98+.02)))
    for f in bm.faces:
        c=f.calc_center_median(); q=f.normal.to_track_quat('Z','Y') if f.normal.length>.5 else None; hit=0; n=0
        if q is None: continue
        ps=[c]+[c.lerp(v.co,.85) for v in f.verts][:4]; k=min(40,int(f.calc_area()/.0004))      # big faces are looked at in many places
        for i in range(k): a,b=f.verts[i%len(f.verts)].co,f.verts[(i+1)%len(f.verts)].co; u,v=(i*.618)%1,(i*.414)%1; ps.append(c+(a-c)*math.sqrt(u)*(1-v)+(b-c)*math.sqrt(u)*v)
        for p in ps:
            p=p+f.normal*.0006
            for d in D:
                d=q@d; n+=1
                if wall is not None and d.y>.05 and p.y+d.y*1.0>wall-.002: continue
                if floor is not None and d.z<-.05 and p.z+d.z*2.5<floor+.002: continue
                if T.ray_cast(p,d,2.5)[0] is None: hit+=1
        if hit==0: dead.append(f)
        elif hit/n<.05: f[w]*=.6
    D_=set(dead); dead=[f for f in dead if all(g in D_ or g.normal.dot(f.normal)<.6 for v in f.verts for g in v.link_faces)]      # keep one ring round whatever shows, or slits open in tight corners
    bmesh.ops.delete(bm,geom=dead,context='FACES'); bm.to_mesh(o.data); bm.free()
def join(obs):
    bpy.ops.object.select_all(action='DESELECT')
    for o in obs: o.select_set(True)
    bpy.context.view_layer.objects.active=obs[0]
    if len(obs)>1: bpy.ops.object.join()
    return bpy.context.view_layer.objects.active
T3=Matrix.Translation
def RX(a): return Matrix.Rotation(a,4,'X')
def RY(a): return Matrix.Rotation(a,4,'Y')
def RZ(a): return Matrix.Rotation(a,4,'Z')
FRONT=RX(pi/2)      # drawing (x,y) -> (x,z), its top towards -Y
# ---- unwrap and bake ----------------------------------------------------------------------------------------------------------------
def unwrap(objs,px,ang=48):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True); (o.data.uv_layers.new(name="UVMap") if not o.data.uv_layers else 0)
    bpy.context.view_layer.objects.active=objs[0]
    K=[]      # 0 ordinary, 1 pierced plates that bring their own flat map, 2 melted castings
    for o in objs: me=o.data; a=np.empty(len(me.polygons),F32); me.attributes["flat"].data.foreach_get("value",a); n=np.empty(len(me.polygons),np.int32); me.polygons.foreach_get("loop_total",n); K.append(np.repeat(np.round(a),n))
    def get(): r=[np.empty(len(o.data.loops)*2,F32) for o in objs]; [o.data.uv_layers[0].data.foreach_get("uv",q) for o,q in zip(objs,r)]; return [q.reshape(-1,2) for q in r]
    def back(old,k): new=get(); [o.data.uv_layers[0].data.foreach_set("uv",np.where((q==k)[:,None],a,b).ravel()) for o,q,a,b in zip(objs,K,old,new)]
    def ops(*f): bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.select_all(action='SELECT'); [g() for g in f]; bpy.ops.object.mode_set(mode='OBJECT')
    own=get(); ops(lambda:bpy.ops.uv.smart_project(angle_limit=math.radians(ang),island_margin=0)); a=get(); ops(lambda:bpy.ops.uv.smart_project(angle_limit=math.radians(74),island_margin=0,area_weight=.5)); back(a,0)
    ops(lambda:bpy.ops.uv.seams_from_islands(),lambda:bpy.ops.uv.unwrap(method='ANGLE_BASED',margin=0)); back(own,1); ops(lambda:bpy.ops.uv.average_islands_scale())
    from bpy_extras.mesh_utils import mesh_linked_uv_islands
    for o in objs:
        me=o.data; uv=np.empty(len(me.loops)*2,F32); u=me.uv_layers[0].data; u.foreach_get("uv",uv); uv=uv.reshape(-1,2); w=np.empty(len(me.polygons),F32); me.attributes["uvw"].data.foreach_get("value",w)
        I=mesh_linked_uv_islands(me); print('ISLANDS',o.name,len(I),'tiny',sum(len(i)<3 for i in I))
        for isl in I:
            f=float(w[isl[0]]); li=[l for p in isl for l in me.polygons[p].loop_indices]
            if f!=1.: c=uv[li].mean(0); uv[li]=c+(uv[li]-c)*f
        u.foreach_set("uv",uv.ravel())
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.select_all(action='SELECT'); bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.select_all(action='SELECT'); bpy.ops.uv.pack_islands(rotate=True,margin_method='FRACTION',margin=3./px,shape_method='CONCAVE'); bpy.ops.object.mode_set(mode='OBJECT')
def bake(objs,px,floor):
    sc=bpy.context.scene; sc.render.engine='CYCLES'
    try: pr=bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type='METAL'; pr.get_devices(); [setattr(d,"use",d.type!='CPU') for d in pr.devices]; sc.cycles.device='GPU'
    except Exception: pass
    m=bpy.data.materials.new("bake"); m.use_nodes=True; nt=m.node_tree; nt.nodes.clear(); N=lambda t:nt.nodes.new("ShaderNode"+t); out=N("OutputMaterial"); em=N("Emission"); nt.links.new(em.outputs[0],out.inputs[0]); L=nt.links.new; geo=N("NewGeometry"); im=N("TexImage"); nt.nodes.active=im
    def mad(src,k,a): q=N("VectorMath"); q.operation='MULTIPLY_ADD'; L(src,q.inputs[0]); q.inputs[1].default_value=(k,)*3; q.inputs[2].default_value=(a,)*3; return q.outputs[0]
    at=N("Attribute"); at.attribute_name="pid"; ob=N("ObjectInfo"); cb=N("CombineXYZ"); L(at.outputs["Fac"],cb.inputs[0]); L(ob.outputs["Object Index"],cb.inputs[1]); cb.inputs[2].default_value=1.; co=N("CombineXYZ")
    for i,(d,ins) in enumerate(((.16,False),(.007,True),(.022,False))): q=N("AmbientOcclusion"); q.samples=2; q.inside=ins; q.only_local=ins; q.inputs["Distance"].default_value=d; L(q.outputs["AO"],co.inputs[i])
    tc=N("TexCoord")
    for i,o in enumerate(objs): o.pass_index=i; o.data.materials.clear(); o.data.materials.append(m)
    fl=None; res={}
    if floor is not None: bpy.ops.mesh.primitive_plane_add(size=8,location=(0,0,floor)); fl=bpy.context.object
    sc.render.bake.use_selected_to_active=False; sc.render.bake.margin=0; sc.render.bake.use_clear=False
    for key,src,spp in(("pos",mad(tc.outputs["Object"],1.,5.),1),("nor",mad(geo.outputs["Normal"],.5,.5),4),("idx",cb.outputs[0],1),("occ",co.outputs[0],96)):
        img=bpy.data.images.new(key,px,px,alpha=True,float_buffer=True); img.colorspace_settings.name='Non-Color'; img.generated_color=(0,0,0,0); im.image=img; sc.cycles.samples=spp; sc.cycles.use_denoising=False
        for ln in list(em.inputs[0].links): nt.links.remove(ln)
        L(src,em.inputs[0])
        for o in objs:      # each piece alone on the bench, so neighbours at the same origin do not shade it
            for q in objs: q.hide_render=q is not o
            bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active=o; bpy.ops.object.bake(type='EMIT',margin=0,use_clear=False)
        a=np.empty(px*px*4,F32); img.pixels.foreach_get(a); res[key]=a.reshape(px,px,4)[...,:3].copy(); bpy.data.images.remove(img)
    if fl: bpy.data.objects.remove(fl)
    for o in objs: o.hide_render=False
    return res
# ---- paint --------------------------------------------------------------------------------------------------------------------------
def vol(n,beta,seed):      # tileable cloud: 1/f noise, flattened to 0..1
    r=np.random.default_rng(seed); f=np.fft.rfftn(r.standard_normal((n,n,n)).astype(F32)); k=[np.fft.fftfreq(n)*n]*2+[np.fft.rfftfreq(n)*n]; K=np.sqrt(k[0][:,None,None]**2+k[1][None,:,None]**2+k[2][None,None,:]**2); K[0,0,0]=1; f*=K**(-beta); f[K<2.]=0; v=np.fft.irfftn(f,s=(n,n,n)).astype(F32); v=(v-v.mean())/v.std(); return np.clip(.5+v*.19,0,1).astype(F32)
_v={}
def ss(a,b,x): t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
TILT=np.array(Matrix.Rotation(.63,3,'X')@Matrix.Rotation(.47,3,'Y')@Matrix.Rotation(.81,3,'Z'),F32)
class X:
    """the valid texels of one atlas"""
    def __init__(s,b,px):
        s.px=px; s.ok=(b["idx"][...,2]>.9)&(np.abs(b["nor"]-.5).sum(-1)>.05); s.i=np.nonzero(s.ok.ravel())[0]; g=lambda k:b[k].reshape(-1,3)[s.i].astype(F32); s.P=g("pos")-5; n=g("nor")*2-1; s.N=n/np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-6); q=g("idx"); s.pid=np.round(q[:,0]).astype(np.int16); s.ob=np.round(q[:,1]).astype(np.int16)
        o=s.blur(s.seams(b["occ"])); s.ao=o[:,0]; s.edge=np.clip((1-o[:,1])*1.6-.1,0,1); s.crev=1-o[:,2]; n=len(s.i); s.c=np.zeros((n,3),F32); s.r=np.full(n,.6,F32); s.m=np.zeros(n,F32); s.h=np.zeros(n,F32); s.x,s.y,s.z=s.P.T; s.nx,s.ny,s.nz=s.N.T; s.bias=np.zeros(n,F32); s.up=np.clip(s.nz,0,1)
    def seams(s,a):      # some seams bake a black line three or four pixels deep; a real contact shadow is wider, so the rim may not be much darker than the surface just inside it
        N8=((0,1),(0,-1),(1,0),(-1,0),(1,1),(1,-1),(-1,1),(-1,-1)); a=a.astype(F32); w=s.ok.copy()
        for _ in range(5): w=np.logical_and.reduce([w]+[np.roll(w,q,(0,1)) for q in N8])
        f=np.where(w[...,None],a,0)
        for _ in range(6):
            acc=np.zeros_like(a); n=np.zeros(w.shape,F32)
            for q in N8: m=np.roll(w,q,(0,1)); acc+=np.roll(f,q,(0,1))*m[...,None]; n+=m
            g=s.ok&~w&(n>0); f[g]=acc[g]/n[g][:,None]; w|=g
        for k in(0,2): a[...,k]=np.where(w,np.maximum(a[...,k],f[...,k]-.10),a[...,k])
        return a
    def blur(s,a,n=2):      # the bake is grainy: average with the neighbours on the same island
        w=s.ok.astype(F32); a=a*w[...,None]
        for _ in range(n): 
            for ax in(0,1): a=a+np.roll(a,1,ax)+np.roll(a,-1,ax); w=w+np.roll(w,1,ax)+np.roll(w,-1,ax)
        return (a/np.maximum(w,1e-6)[...,None]).reshape(-1,3)[s.i]
    # (the lattice is tilted, or its rows would show on every flat wall)
    def n(s,size,seed=0,beta=1.9,q=None,st=(1,1,1)):      # cloud whose largest blobs are about `size` metres
        k=(beta,seed%3)
        if k not in _v: _v[k]=vol(96,beta,seed%3+int(beta*10)).ravel()
        v=_v[k]; N=96; r=random.Random(seed); P_=((s.P if q is None else s.P[q])*np.array(st,F32))@TILT*(N/4/size)+np.array([r.random()*N for _ in range(3)],F32); f=np.floor(P_); t=(P_-f); t=t*t*(3-2*t); I=f.astype(np.int64)%N; J=(I+1)%N; o=0
        for a,wa in((I[:,0],1-t[:,0]),(J[:,0],t[:,0])):
            for b,wb in((I[:,1],1-t[:,1]),(J[:,1],t[:,1])):
                ab=(a*N+b)*N; w=wa*wb; o=o+w*(v[ab+I[:,2]]*(1-t[:,2])+v[ab+J[:,2]]*t[:,2])
        return o
    def cells(s,size,seed=0,q=None):      # distance to the nearest wall of a cracked pattern, in cells
        p=(s.P if q is None else s.P[q])/size+seed*7.3; b=np.floor(p); f1=np.full(len(p),9.,F32); f2=f1.copy()
        for i in(-1,0,1):
            for j in(-1,0,1):
                for k in(-1,0,1): c=b+np.array([i,j,k],F32); h=np.sin(c@np.array([[127.1,269.5,113.5],[311.7,183.3,271.9],[74.7,246.1,124.6]],F32))*4375.85; d=np.linalg.norm(c+(h-np.floor(h))-p,axis=1); f2=np.where(d<f1,f1,np.minimum(f2,d)); f1=np.minimum(f1,d)
        return f2-f1
    def on(s,*ids): return np.isin(s.pid,ids)
    def mix(s,w,c=None,r=None,m=None,h=None,q=None):
        w=np.clip(w,0,1).astype(F32); w=w*q if q is not None else w
        if c is not None: c=np.asarray(c,F32); s.c+=(c-s.c)*w[:,None]
        if r is not None: s.r+=(r-s.r)*w
        if m is not None: s.m+=(m-s.m)*w
        if h is not None: s.h+=h*w
        return w
    def set(s,q,c,r,m=0.): s.c[q]=c; s.r[q]=r; s.m[q]=m
    def mul(s,w,k): s.c*=(1-np.clip(w,0,1)[:,None]*(1-np.asarray(k,F32)))
    def decal(s,img,cv,o,ax,ay,q,depth=.03):      # look a flat drawing up on the surface; ax, ay = its x and y in space
        d=s.P-np.array(o,F32); ax,ay=np.array(ax,F32),np.array(ay,F32); u=(d@ax+cv.w/2)/cv.px-.5; v=(d@ay+cv.h/2)/cv.px-.5; g=q&(u>0)&(u<cv.nx-1.01)&(v>0)&(v<cv.ny-1.01)&(abs(d@np.cross(ax,ay))<depth); o_=np.zeros(len(s.P),F32); u,v=u[g],v[g]; i,j=u.astype(int),v.astype(int); a,b=u-i,v-j; o_[g]=(img[j,i]*(1-a)+img[j,i+1]*a)*(1-b)+(img[j+1,i]*(1-a)+img[j+1,i+1]*a)*b; return o_
    def run(s,p,w,L,wob=.004,seed=0,n=(0,-1,0),depth=.02):      # a stain that ran down from p
        n=np.array(n,F32); t=np.cross(n,(0,0,1)); d=s.P-np.array(p,F32); u=d@t; dz=-d[:,2]; wb=(s.n(.09,seed,st=(0,0,1))-.5)*wob*3; W=w*(.75+.5*np.clip(dz/L,0,1)); k=np.exp(-((u+wb)/W)**2)*ss(-.004,.006,dz)*(1-ss(.35,1.,dz/L+(s.n(.02,seed+1)-.5)*.5)); return k*(abs(d@n)<depth)*ss(.1,.45,s.N@n)
    # -- what old surfaces are made of --
    RU=((.275,.170,.110),(.175,.108,.078),(.375,.245,.150))
    def rust(s,w,seed=0,k=1.):
        n1=s.n(.03,seed+11); n2=s.n(.008,seed+12,1.4); c=np.array(s.RU[0],F32)+(np.array(s.RU[1],F32)-s.RU[0])*ss(.42,.62,n1)[:,None]; c=c+(np.array(s.RU[2],F32)-c)*(ss(.56,.72,n2)*.7)[:,None]; w=np.clip(w,0,1); s.c+=(c*k-s.c)*w[:,None]; s.r+=(.88+.08*n2-s.r)*w; s.m*=1-w; s.h+=w*((n2-.5)*.0005+(n1-.5)*.0004)
    def chips(s,pts,q,iron=True,seed=0):      # shell-shaped flakes at the places where things were knocked: (x,y,z,radius)
        nz=(s.n(.012,seed+3)-.5)*1.0+(s.n(.004,seed+4,1.4)-.5)*.5
        for p in pts:
            d=np.linalg.norm(s.P-np.array(p[:3],F32),axis=1)/p[3]+nz*.9; w=(1-ss(.96,1.02,d))*q; s.mix(w,(.17,.18,.21) if iron else (.74,.66,.52),.42 if iron else .85,0.,-.0009); k=(1-ss(.60,.72,d))*q
            if iron: s.rust(k,seed,.75); s.h-=k*.0004; s.mul((1-ss(1.,1.5,d))*q*(1-w)*.5,(.80,.62,.42))
    def enamel(s,q,seed=0,c=(.765,.738,.660),r=.17):      # white glass on iron, dulled, yellowed unevenly, faintly rippled
        a=s.n(.5,seed+1); b=s.n(.05,seed+2); s.set(q,c,r); s.mul(q*ss(.45,.75,a)*.6,(.93,.885,.78)); s.mul(q*ss(.5,.75,b)*.25,(.93,.90,.84)); s.r+=q*((a-.5)*.12+ss(.52,.70,b)*.10); s.h+=q*(s.n(.022,seed+5,2.4)-.5)*.00013
        sp=s.n(.011,seed+6,1.2); s.mul(q*ss(.80,.85,sp)*ss(.50,.72,s.n(.22,seed+7))*.7,(.55,.42,.30))      # pinholes, in patches
    def china(s,q,seed=0,c=(.785,.758,.685)):
        s.enamel(q,seed,c,.10); g=np.nonzero(q)[0]; e=s.cells(.010,seed+1,g); cr=np.zeros(len(q),F32); cr[g]=(1-ss(.01,.07,e))*ss(.50,.70,s.n(.22,seed+8,q=g)); s.mul(cr*.30,(.74,.61,.46)); s.h-=cr*.00002
    def blacked(s,q,seed=0,c=(.150,.146,.142),r=.50,grain=1.):      # stove-blacked casting
        a=s.n(.18,seed+1); b=s.n(.0035,seed+2,1.0); s.set(q,c,r); s.c*=1+q[:,None]*((a-.5)*.5+(b-.5)*.18)[:,None]; s.r+=q*((a-.5)*.22+(b-.5)*.12); s.h+=q*(b-.5)*.00022*grain; s.mix(q*s.edge*ss(.35,.6,s.n(.05,seed+4))*.65,(.29,.28,.27),.34)
    def nickel(s,q,seed=0,wear=.3):
        a=s.n(.05,seed+1); b=s.n(.012,seed+2,1.3); s.set(q,(.62,.585,.520),.32,.50); cl=ss(.42,.62,a); s.r+=q*(cl*.20+(b-.5)*.18); s.mul(q*cl*.5,(.80,.76,.68)); w=ss(.60-wear*.22,.86-wear*.22,a*.75+b*.15+s.edge*.16); s.mix(q*w*.75,(.45,.365,.23),.42,.50); t=ss(.60,.78,b*.60+s.crev*.5); s.mix(q*t*.7,(.17,.135,.10),.72,.15); s.mul(q*ss(.3,.8,s.crev)*.6,(.45,.40,.32))
    def coat(s,q,c,seed=0,r=.5,flake=.5,size=.05,under=((.30,.21,.13),),thick=.00035):      # paint over iron: it lets go in plates, at edges and in the wet first; returns where it is gone
        a=s.n(size,seed+1); b=s.n(size*.2,seed+2,1.7); d=a*.66+b*.34+s.bias+s.edge*.10; t=.74-.16*flake; gone=ss(t,t+.012,d)*q; s.set(q,c,r); v=s.n(.3,seed+3); s.c*=1+q[:,None]*((v-.5)*.22)[:,None]; s.r+=q*(v-.5)*.2; s.mul(q*ss(t-.05,t,d)*.55,(.86,.76,.62)); s.h+=q*(1-gone)*thick+q*(s.n(.012,seed+4,2.2)-.5)*.00012; s.rust(gone,seed); k=gone*(1-ss(t+.018,t+.05,d)); s.mix(k*.9,under[0],.75,0.); return gone
    def out(s,name):      # -> three images on disk
        px=s.px; g=lambda a,k:np.zeros((px*px,k),F32); ok=s.ok
        H=np.zeros(px*px,F32); H[s.i]=s.h; H=H.reshape(px,px); Q=np.zeros((px*px,3),F32); Q[s.i]=s.P; Q=Q.reshape(px,px,3); G=[]
        for ax in(1,0):
            num=np.zeros((px,px),F32); den=np.zeros((px,px),F32)
            for sg in(1,-1):
                o2=np.roll(ok,-sg,ax)&ok; dp=np.linalg.norm(np.roll(Q,-sg,ax)-Q,axis=-1); o2&=dp<.012; num+=np.where(o2,(np.roll(H,-sg,ax)-H)*sg,0); den+=np.where(o2,dp,0)
            G.append(num/np.maximum(den,1e-7))
        gx,gy=G; n=np.stack([-gx,-gy,np.ones_like(gx)],-1)/1.35*[1,1,1.35]; l=np.linalg.norm(n,axis=-1,keepdims=True); n=n/l; n=np.where((n[...,2:]<.45),n*[.6,.6,1],n); n/=np.linalg.norm(n,axis=-1,keepdims=True); full=lambda a:(lambda z:(z.__setitem__(s.i,a),z.reshape(px,px,-1))[1])(np.zeros((px*px,a.shape[1]),F32))
        print("DENSITY",name,"px per metre: median %d, lowest tenth %d"%tuple(1/np.percentile(den.ravel()[s.i]/2,[50,90])))
        al=np.clip(s.c,.012,.95); orm=np.stack([np.clip(s.ao*(1-s.crev*.25),0,1),np.clip(s.r,.05,1),np.clip(s.m,0,1)],1)
        nb=lambda m,f:f(np.stack([np.roll(m,d,(0,1)) for d in((0,1),(0,-1),(1,0),(-1,0),(1,1),(1,-1),(-1,1),(-1,-1))]),0); core=ok&nb(ok,np.all); keep=core|(ok&~nb(core,np.any))      # pixels only half covered were baked half dark: fill them again from inside, or every seam shows as a line
        P_={}
        for k,a,bg in(("albedo",full(al),al.mean(0)),("normal",n*.5+.5,(.5,.5,1)),("orm",full(orm),(1,.7,0))):
            a=a.astype(F32); w=keep.copy()
            for _ in range(24):      # bleed the edges outward for the mip levels
                acc=np.zeros_like(a); cn=np.zeros((px,px),F32)
                for dy,dx in((0,1),(0,-1),(1,0),(-1,0)): q=np.roll(w,(dy,dx),(0,1)); acc+=np.roll(a,(dy,dx),(0,1))*q[...,None]; cn+=q
                f=(~w)&(cn>0); a[f]=acc[f]/cn[f][:,None]; w|=f
            a[~w]=bg; im=bpy.data.images.new(f"{name}_{k}",px,px,alpha=False); im.colorspace_settings.name='sRGB' if k=="albedo" else 'Non-Color'; q=np.ones((px,px,4),F32); q[...,:3]=a; im.pixels.foreach_set(q.ravel()); png=k=="normal"; im.file_format='PNG' if png else 'JPEG'; P_[k]=f"{CACHE}/{name}_{k}.{'png' if png else 'jpg'}"; im.filepath_raw=P_[k]; im.save(quality=93) if not png else im.save(); bpy.data.images.remove(im)
        return P_
# ==== high-tank closet and pedestal basin ============================================================================================
def egg(cy,a,bf,bb,z,n=48,pw=2.0):      # closet-bowl outline: rounder in front (-Y), squarer behind
    o=[]
    for i in range(n):
        t=2*pi*i/n; c,s_=math.cos(t),math.sin(t); k=1.0 if s_<0 else .86; o.append((a*math.copysign(abs(c)**k,c),cy+(bf if s_<0 else bb)*math.copysign(abs(s_)**(1 if s_<0 else .9),s_),z))
    return o
def cock(p,x,y,z,flip=1):      # pillar tap: body, bonnet, china-buttoned cross, spout
    p.lathe([(.0245,0),(.0245,.004),(.018,.009),(.0135,.012),(.0125,.030),(.0155,.036),(.0165,.046),(.0145,.052),(.0145,.056),(.0175,.057),(.0175,.066),(.0115,.074),(.0065,.076),(.0065,.088)],2,(x,y,z),24,(0,0,1),.0009,1)
    cross(p,(x,y,z+.094),(0,0,1),.030,.4*flip+.35,2,2,4,.0052); p.lathe([(0,.0030),(.0065,.0028),(.0078,.0008),(.0078,-.002)],1,(x,y,z+.107),16)
    p.tube(rnd([(x,y,z+.040),(x,y-.070,z+.046),(x,y-.092,z+.020)],.02,6),.0105,2,14,rfn=lambda t:1.12-.22*t,cap=False); p.lathe([(.0098,-.001),(.0118,0),(.0118,.007),(.0085,.008),(.0080,.001),(0,.0008)],2,(x,y-.0905,z+.0235),16,(0,-.6,-1),.0005,1)
@S("bath",2048)
def build_bath():
    p=P("toilet"); cy=-.165
    # china: rim, bowl, trap and foot come out of one mould
    def shell():
        R=[egg(cy,a,f,b,z) for a,f,b,z in((.104,.150,.166,.004),(.104,.150,.166,.014),(.102,.146,.164,.034),(.098,.140,.160,.070),(.094,.132,.155,.110),(.104,.142,.158,.160),(.126,.168,.170,.215),(.150,.196,.182,.270),(.168,.215,.192,.318),(.174,.221,.196,.345),(.186,.232,.203,.350),(.1885,.235,.205,.362),(.1885,.235,.205,.384),(.183,.229,.200,.393),(.170,.214,.188,.3955),(.150,.192,.168,.392),(.143,.184,.160,.383),(.143,.184,.160,.366),(.150,.192,.166,.360),(.140,.180,.150,.325),(.118,.146,.115,.275),(.088,.100,.070,.225),(.066,.066,.040,.190),(.056,.052,.032,.165),(.050,.046,.030,.150))]; p.skin(R,1)
    def trap(): p.tube(rnd([(0,-.06,.10),(0,.030,.262),(0,.105,.215),(0,.112,.075)],.075,8),.062,1,24,rfn=lambda t:(1.05-.12*t,1.0-.05*t),rn=True)
    def horn(): p.lathe([(0,-.06),(.030,-.06),(.030,.030),(.034,.034),(.034,.046),(0,.046)],1,(0,.075,.335),24,(0,1,.1))
    def foot(): p.skin([egg(-.085,a,f,b,z,48,2.) for a,f,b,z in((.134,.252,.262,0),(.136,.254,.264,.006),(.136,.254,.264,.018),(.128,.244,.254,.027),(.112,.226,.236,.032))],1)
    p.cast([shell,trap,horn,foot],1,.0040,5,6400,1.05)
    for sx in(-1,1):
        for y in(-.225,.060): p.lathe([(0,.030),(.008,.028),(.013,.021),(.0145,.010),(.0145,0)],1,(sx*.090,y,.0290),18)
    # oak seat and lid on a brass post hinge
    def ring(d,z): return egg(cy,.186+d,.233+d,.205+d,z,56)
    inn=lambda d,z:egg(cy-.006,.122-d,.158-d,.118-d,z,56)
    p.skin([ring(-.006,.4055),ring(.001,.408),ring(.003,.4155),ring(.001,.4235),ring(-.006,.427),ring(-.022,.4285),inn(-.016,.4280),inn(-.005,.4255),inn(.0,.419),inn(-.002,.410),inn(-.010,.4055)],3,sharp=60,loop=True,w=1.1)
    hy=.052; T=T3((0,hy,.432))@RX(math.radians(-97)); L=lambda d,t:[T@V((x,y-hy,t)) for x,y,_ in egg(cy,.186+d,.233+d,.200+d,0,56)]
    p.skin([L(-.150,.0195),L(-.020,.0195),L(-.004,.0170),L(.002,.0110),L(.001,.0040),L(-.006,.0005),L(-.150,.0005)],3,(True,True),True,60,.95)
    for sx in(-1,1):
        p.lathe([(0,0),(.0135,0),(.0135,.004),(.0085,.008),(.0085,.030),(.0,.033)],2,(sx*.072,hy+.004,.3955),18,(0,0,1),.001,1); p.box((sx*.072,hy-.026,.4305),(.026,.056,.004),2,.001); p.plate([rloop(.026,.060,.008,3)],(0,.004),2,.001,T@T3((sx*.072,-.034,.0195)),1)
        for k in(-.016,-.036): p.bolt((sx*.072,hy+k,.4322),(0,0,1),.008,.002,2,"round")
        for y in(-.300,-.040): p.lathe([(0,0),(.009,0),(.009,.010),(0,.010)],4,(sx*(.115 if y<-.2 else .160),y,.3955),14,w=.6)
    p.tube([(-.095,hy+.004,.4215),(.095,hy+.004,.4215)],.0058,2,12)
    # flush pipe: nut under the tank, straight drop, bend into the back of the bowl through a rubber cone
    fy=.168; pts=rnd([(0,fy,1.86),(0,fy,.352),(0,.098,.345)],.055,7); p.pipe((0,fy,1.862),(0,fy,.42),.019,2,20,4,.8); p.tube([V((0,fy,.4205))]+[q for q in pts if q.z<.4205],.019,2,20,cap=False); p.lathe([(.0195,0),(.031,.004),(.0345,.012),(.0345,.034),(.030,.040),(.0195,.043)],4,(0,.148,.351),24,(0,-1,-.1),.002,1)
    p.bolt((0,fy,1.832),(0,0,1),.056,.022,2,"hex"); p.lathe([(.034,0),(.034,.003),(.024,.006)],2,(0,fy,1.8625),24,(0,0,-1),.0008,1)
    for z in(.78,1.42): p.lathe([(.0205,-.009),(.0225,-.008),(.0225,.008),(.0205,.009)],2,(0,fy,z),20,(0,0,1),.0006,1); p.box((0,.205,z),(.052,.004,.018),2,.001); p.box((0,.192,z),(.014,.026,.010),2,.001)
    # tank: oak boards, corner joints, cove under the lid, copper lining showing, iron brackets
    x1,y0,y1,z0,z1=.236,.000,.2005,1.866,2.122
    p.box((0,y0+.010,(z0+z1)/2),(2*x1,.020,z1-z0),3,.0035); p.box((0,y1-.006,(z0+z1)/2),(2*x1-.04,.012,z1-z0),3,.002,w=.4)
    for sx in(-1,1): p.box((sx*(x1-.010),(y0+y1)/2+.0095,(z0+z1)/2),(.020,y1-y0-.019,z1-z0),3,.0035)
    p.box((0,(y0+y1)/2,z0+.006),(2*x1-.02,y1-y0-.012,.016),3,.002,w=.8); hoop(p,-x1,x1,y0,y1,.004,[(.0005,2.094),(.002,2.095),(.004,2.103),(.009,2.111),(.016,2.117),(.019,2.121),(.019,2.126)],3,3,(3,2)); hoop(p,-x1,x1,y0,y1,.004,[(.0005,1.892),(.006,1.888),(.0075,1.880),(.006,1.872),(.0,1.868)],3,3,(3,2))
    p.box((0,(y0+y1)/2-.004,2.136),(2*x1+.044,y1-y0+.036,.020),3,.005); p.box((0,(y0+y1)/2,2.1235),(2*x1-.036,y1-y0-.034,.003),5,0,w=.5)
    c=Cv(.21,.19,.001); c.line([(-.092,-.085),(-.092,.080),(.090,.080)],.0075,k=.003); c.scroll((-.018,.012),.055,pi*.98,1.35,.0070,.0042,.005,.24,42,-1); c.scroll((.042,.052),.022,pi*.5,1.1,.0050,.0035,.004,.3,28); c.line([(-.088,-.05),(-.070,-.044),(-.055,-.030)],.006,.003,.005)
    for sx in(-1,1): p.plate(c.loops(.0008),(-.0045,.0045),6,.0015,T3((sx*.165,.110,1.772))@END,1); p.box((sx*.165,.2065,1.768),(.030,.008,.178),6,.002); [p.bolt((sx*.165,.2025,z),(0,-1,0),.013,.004,6,"round") for z in(1.70,1.75)]
    # lever, chain, pull; stop valve and supply on the other side
    p.lathe([(0,0),(.016,0),(.016,.004),(.009,.008),(.009,.020),(0,.022)],2,(x1,.100,2.045),18,(1,0,0),.001,1); p.tube(rnd([(x1+.014,.150,2.052),(x1+.014,.10,2.045),(x1+.014,-.035,2.020)],.03,4),.0045,2,10,rfn=lambda t:(1.3-.6*abs(t-.4),1.8-.8*abs(t-.4)),rn=True)
    z=2.012; k=0; cx,cyy=x1+.014,-.031
    while z>1.300:
        a=[(.0034*math.cos(t),.0062*math.sin(t)) for t in np.linspace(0,2*pi,6,endpoint=False)]; sw=.004*math.sin((z-1.3)*4); p.tube([(cx+sw+(u if k%2 else 0),cyy+(0 if k%2 else u),z+v) for u,v in a],.0010,2,3,closed=True,w=.6,sharp=180); z-=.0098; k+=1
    p.lathe([(0,.046),(.0045,.045),(.006,.040),(.005,.034),(.0095,.026),(.0145,.008),(.0150,-.010),(.0115,-.026),(.0060,-.034),(0,-.036)],1,(cx,cyy,1.262),24)
    sx=-.196; p.pipe((sx,.176,0),(sx,.176,1.93),.0068,2,12,4,.7); p.tube(rnd([(sx,.176,1.93),(sx,.176,2.0),(sx-.055,.176,2.0),(sx-.055,.13,2.0),(-x1-.001,.13,2.0)],.018,4),.0068,2,12,cap=False); p.bolt((-x1,.13,2.0),(-1,0,0),.026,.009,2,"hex")
    p.lathe([(.027,0),(.027,.002),(.020,.008),(.0075,.012)],2,(sx,.176,0),24,(0,0,1),.0008,1); p.lathe([(.007,-.022),(.012,-.021),(.012,-.012),(.0105,-.010),(.0135,0),(.0105,.010),(.012,.012),(.012,.021),(.007,.022)],2,(sx,.176,.20),18,(0,0,1),.0008,1); p.tube([(sx,.176,.20),(sx,.140,.20)],.0065,2,10); p.lathe([(0,.0),(.006,0),(.0185,.002),(.020,.006),(.0185,.010),(.006,.012),(0,.012)],2,(sx,.140,.20),18,(0,-1,0),.0008,1)
    # ---- basin
    b=P("pedestal_sink"); W0,W1,Y0,Y1,Z=-.313,.313,-.279,.236,.800; nc,ns=8,(12,17); N=len(rrect(0,1,0,1,.1,nc,ns)); lip=lambda y:.034*float(ss(.153,.222,y))
    O=lambda d,z,l=0:[(x,y,z+(lip(y) if l else 0)) for x,y in rrect(W0+d,W1-d,Y0+d*(1.0),Y1-d*.35,max(.062-d,.010),nc,ns)]
    ob=O(0,0); c0=V((0,-.062,0)); an=[math.atan2(y+.062,x) for x,y,_ in ob]
    def ov(a,b_,z,m=2.5): return [(a*math.copysign(abs(math.cos(t))**(2/m),math.cos(t)),-.062+b_*math.copysign(abs(math.sin(t))**(2/m),math.sin(t)),z) for t in an]
    lerp=lambda A_,B,k:[tuple(u+(v-u)*k for u,v in zip(p_,q)) for p_,q in zip(A_,B)]
    R=[ov(.120,.105,.640),ov(.170,.150,.652),ov(.225,.180,.668),O(.030,.680),O(.012,.6845),O(.004,.692)]
    for z in np.linspace(.700,.782,14): u=(z-.704)/.0215; f=u%1; R.append(O(.0035*float(ss(.30,.42,f)*(1-ss(.62,.74,f)))*(0<u<3.2),float(z)))
    R+=[O(.0015,Z-.010,1),O(.0050,Z-.0035,1),O(.0110,Z-.0002,1),O(.018,Z,1),O(.024,Z,1),O(.032,Z,1),O(.044,Z,1),O(.060,Z,1)]; r1=ov(.215,.153,Z+.0); R+=[[(x,y,Z+lip(y)) for x,y,z in lerp(O(.060,Z),r1,k)] for k in(.35,.7)]+[r1]
    R+=[ov(.2095,.1475,Z-.0012),ov(.204,.142,Z-.006),ov(.200,.138,Z-.015),ov(.194,.131,Z-.045,2.45),ov(.184,.121,Z-.080,2.4),ov(.166,.106,Z-.110,2.3),ov(.138,.086,Z-.129,2.2),ov(.100,.062,Z-.139,2.1),ov(.055,.038,Z-.143,2.),ov(.022,.022,Z-.145,2.),ov(.0212,.0212,Z-.1565,2.)]
    b.skin(R,1,(True,True),True,55,1.05)
    def sq(a,d,z,r=.03,cy_=.02): return [(x,y+cy_,z) for x,y in rrect(-a/2,a/2,-d/2,d/2,r,6,(3,3))]
    b.skin([sq(.262,.232,0),sq(.264,.234,.004),sq(.264,.234,.030),sq(.258,.228,.036),sq(.238,.208,.038),sq(.234,.204,.042),sq(.234,.204,.062),sq(.228,.198,.068),sq(.206,.180,.074),sq(.182,.160,.098),sq(.166,.146,.150),sq(.156,.136,.240),sq(.150,.130,.36),sq(.150,.130,.46),sq(.158,.138,.56),sq(.178,.156,.625),sq(.196,.172,.6465)],1,(False,False),True,55,.95)
    for sg in(-1,1): cock(b,sg*.125,.128,Z-.001,sg); b.pipe((sg*.125,.150,0),(sg*.125,.150,.70),.0062,2,10,2,.6); b.lathe([(.026,0),(.026,.002),(.018,.008),(.007,.011)],2,(sg*.125,.150,0),20,w=.8); b.lathe([(.0065,-.018),(.0115,-.017),(.0115,.017),(.0065,.018)],2,(sg*.125,.150,.30),14,w=.7); b.lathe([(0,0),(.0165,.002),(.0165,.009),(0,.011)],2,(sg*.125,.128,.30),14,(0,-1,0),w=.7); b.tube([(sg*.125,.150,.30),(sg*.125,.128,.30)],.005,2,8,cap=False,w=.6)
    b.lathe([(.0285,-.0005),(.028,.0018),(.022,.0022),(.0175,.0005),(.0165,-.003)],2,(0,-.062,Z-.1445),30,(0,0,1),.0006,1); b.lathe([(.0165,-.003),(.016,-.02),(0,-.02)],4,(0,-.062,Z-.1445),16,w=.5); [b.box((0,-.062,Z-.148),(.034,.0026,.003),2,.0006,RZ(a).to_3x3()) for a in(.5,.5+pi/2)]
    b.tube(rnd([(.0,.05,.60),(0,.105,.50),(0,.105,.40),(0,.17,.40),(0,.17,.47),(0,.236,.47)],.03,5),.0165,2,14,cap=False,w=.6); b.lathe([(.036,0),(.036,.002),(.026,.008),(.018,.011)],2,(0,.236,.47),22,(0,-1,0),w=.7)
    # plug on its chain, over the rim of the basin
    c=rnd([(0,.118,Z+.001),(.010,.095,Z+.002),(.030,.078,Z-.012),(.052,.045,Z-.085),(.060,.005,Z-.1300),(.052,-.030,Z-.1355)],.02,4); b.tube(c,.0013,2,4,w=.7); d=0
    for u,v in zip(c,c[1:]):
        l=(v-u).length
        while d<l: b.lathe([(0,-.0021),(.0021,0),(0,.0021)],2,u.lerp(v,d/l),5,(v-u),w=.5); d+=.0062
        d-=l
    b.lathe([(0,0),(.0135,0),(.0155,.003),(.0175,.011),(.0165,.013),(.006,.0135),(.005,.0155),(0,.016)],4,(.050,-.040,Z-.1405),20,(-.25,.2,1),.0008,1); b.lathe([(0,.004),(.005,.003),(.006,0)],2,(0,.118,Z),12)
    return [p.done(.2205,0.),b.done(.2405,0.)]
@S("bath",2048)
def paint_bath(s):
    x,y,z=s.x,s.y,s.z; to=s.ob==0; bs=s.ob==1; s.china(s.on(1),1)
    # closet: hard-water line and rust in the bowl, black silt in the dry trap, grime where it is bedded in putty
    q=to&s.on(1)&(z<.6); r=np.hypot(x/1.0,(y+.165)); ins=q&(((s.nx*x+s.ny*(y+.17))<.002)&(z>.14)&(r<.21)|((s.nz>.6)&(r<.10)&(z<.30)&(z>.14))); zz=z+(s.n(.10,5)-.5)*.012
    s.mix(ins*np.exp(-((zz-.232)/.007)**2)*.8,(.42,.27,.13),.55); s.mix(ins*ss(.236,.215,zz)*.55,(.55,.43,.27),.45); s.mix(ins*ss(.192,.176,zz),(.055,.045,.035),.85,0.,.0008)
    an=np.arctan2(x,-(y+.17)); st=s.n(.05,6,st=(1,1,.12)); s.mix(ins*(z<.365)*ss(.52,.70,st)*ss(.20,.34,z)*.65,(.62,.42,.21),.45); s.mix(ins*np.exp(-(x/.026)**2)*(y>-.10)*(z<.36)*(.55+.5*s.n(.02,7)),(.45,.245,.10),.5)      # the cistern's rust, straight down from the flush
    s.mix(q*ss(.028,.004,z)*ss(.25,.6,s.n(.03,8)),(.22,.18,.13),.9); s.mul(q*(1-ins)*ss(.34,.02,z)*ss(.40,.75,s.n(.13,9))*.6,(.74,.63,.46)); s.mul(q*ss(.25,.8,s.crev)*.7,(.50,.40,.28))
    s.mix(s.run((0,.045,.325),.012,.20,.005,12,(0,1,0),.08)*q*.7,(.50,.31,.15),.5); h=q*np.exp(-((y+.02+.35*(x+.09)+.012*np.sin(z*38)+(s.n(.10,13,2.6)-.5)*.03)/.0009)**2)*(x>0)*(z<.30)*(1-ins); s.mix(h*.5,(.24,.17,.10),.5)      # one hairline through the glaze
    s.chips([(.187,-.20,.378,.007),(-.108,-.215,.020,.009)],q,False,14)
    # oak: grain along each board, varnish crazed and gone grey on top
    q=to&s.on(3); seat=q&(z<1.2); tank=q&(z>1.2); side=tank&(abs(s.nx)>.6)&(abs(x)>.20); g=np.zeros(len(x),F32); f=g.copy()
    for m,st1 in((seat&(z<.44),(1,.09,1)),(seat&(z>=.44),(1,1,.09)),(tank&~side,(.07,1,1)),(side,(1,.07,1))): g[m]=s.n(.035,20,1.5,m,st1); f[m]=s.n(.007,21,1.0,m,tuple(k*.55 if k<1 else 1 for k in st1))
    c=np.array((.355,.215,.110),F32); s.c[q]=c; s.c*=1+q[:,None]*((g-.5)*.95)[:,None]; s.mul(q*ss(.60,.74,f)*.65,(.45,.38,.30)); s.r[q]=.40; s.r+=q*((f-.5)*.3+(g-.5)*.2); s.h-=q*ss(.60,.72,f)*.00022; w=s.n(.09,22)
    dry=q*ss(.42,.86,w*.7+.25*s.up+.22*(tank*ss(2.06,2.15,z))+.10*s.edge); s.mix(dry*.62,(.375,.325,.265),.82); cr=np.zeros(len(x),F32); i=np.nonzero(q)[0]; cr[i]=(1-ss(.02,.09,s.cells(.006,23,i)))*(1-dry[i]); s.mul(cr*.45,(.45,.34,.24)); s.h-=cr*.00004
    s.mul(tank*ss(1.93,1.87,z)*ss(.35,.65,s.n(.05,24,st=(1,1,.4)))*.8,(.38,.33,.30)); s.mul(q*ss(.25,.7,s.crev)*.7,(.42,.34,.26)); s.mul(seat*(s.nz>.5)*(y<.0)*ss(.38,.62,s.n(.07,25))*.5,(.72,.60,.48)); jt=tank*(s.ny<-.8)*np.exp(-((abs(x)-.216)/.0009)**2)*(z<2.09)*(z>1.895); s.mul(jt,(.35,.28,.22)); s.h-=jt*.0004
    # plated brass
    q=s.on(2); s.nickel(q,40,.55); s.mix(q*ss(.60,.74,s.n(.02,41,1.7)+.12*s.crev)*.6,(.29,.37,.31),.8,.05); s.rust(q*(z<.025)*ss(.35,.55,s.n(.02,42))*.7,43); s.mix(q*to*(z<.55)*ss(.55,.75,s.n(.05,44))*.5,(.20,.15,.10),.7,.2)
    q=s.on(4); s.set(q,(.055,.048,.042),.82); s.c*=1+q[:,None]*((s.n(.01,45)-.5)*.8)[:,None]; q=s.on(5); s.set(q,(.40,.24,.15),.45,.7); s.mix(q*ss(.4,.6,s.n(.03,46)),(.25,.36,.30),.85,.0)
    q=s.on(6); s.coat(q,(.095,.092,.088),50,.5,.7,.03)
    # basin: rust below each tap, soap film, crazed yellow edges, dirty joint
    q=bs&s.on(1); inn=q&(z<.799)&(((s.nx*x+s.ny*(y+.062))<0)|(z<.70))&(np.hypot(x/1.5,y+.062)<.155)&(z>.65); flo=inn*ss(.700,.672,z); r=np.hypot(x,y+.062)
    s.r+=inn*(.10+.22*ss(.745,.70,z)); s.mix(inn*np.exp(-((z+(s.n(.12,60)-.5)*.010-.738)/.0055)**2)*.6,(.47,.41,.31),.6); s.mix(inn*(z<.738)*ss(.42,.72,s.n(.06,61))*.35,(.60,.55,.45),.55)
    for sg in(-1,1):
        u=(x-sg*(.125-.088*ss(.775,.665,z)**1.3)+(s.n(.10,58+sg,2.4)-.5)*.012); m=inn*(y>-.066)*ss(.776,.755,z)*(1. if sg<0 else .45); v=s.n(.05,63+sg,1.7); s.mix(m*np.exp(-(u/(.026+.016*v))**2)*(.25+.45*v),(.66,.53,.36),.5); s.mix(m*np.exp(-((u+.003)/(.007+.006*v))**2)*(.05+.75*v),(.47,.31,.18),.55)
        s.mix(q*(s.nz>.7)*(z<.803)*np.exp(-((np.hypot(x-sg*.125,y-.128)-.030)/.010)**2)*ss(.35,.65,s.n(.02,64))*.75,(.45,.28,.14),.6)
    s.mix(inn*np.exp(-((r-.034)/.012)**2)*.75*flo,(.36,.20,.10),.65); s.mul(q*ss(.20,.7,s.crev)*.75,(.52,.43,.31)); s.mul(q*s.edge*ss(.4,.7,s.n(.08,65))*.5,(.90,.80,.60)); s.mix(q*ss(.05,.004,z)*ss(.25,.6,s.n(.03,66)),(.22,.185,.14),.92)
    s.mix(inn*(y>-.05)*(1-ss(.0036,.0056,np.hypot(np.maximum(abs(x)-.014,0),z-.768))),(.03,.027,.024),.9); w=inn*(y>-.05)*np.exp(-((np.hypot(np.maximum(abs(x)-.014,0),z-.768)-.0065)/.002)**2); s.h+=w*.0008      # overflow slot
    for sg in(-1,1): d=np.maximum(abs(x-sg*.246)-.022,0)**2+np.maximum(abs(y+.10)-.050,0)**2; d=np.sqrt(d); w=q*(s.nz>.6)*(z>.79)*(1-ss(.006,.020,d)); s.h-=w*.0045; s.ao*=1-.18*w; s.mix(w*ss(.25,.95,s.n(.045,67))*.55,(.66,.60,.49),.55)      # soap hollows
    h=q*np.exp(-((x-.19-.30*(y+.2)+.010*np.sin(y*46)+(s.n(.10,68,2.6)-.5)*.03)/.0009)**2)*(y<-.05)*(z>.69); s.mix(h*.55,(.36,.27,.17),.4); s.chips([(-.312,-.24,.787,.010),(.300,-.268,.700,.007),(.125,-.1325,.035,.008)],q,False,69)
    b=s.n(.05,70); s.mul(q*(z<.68)*ss(.45,.8,b)*.35,(.86,.77,.62))
# ==== the sluice's gear box ==========================================================================================================
# origin 0.10 off the wall, front to -Y; the crank handle is its own piece, socket at the origin, turning about Y
def lid_art():
    c=Cv(.26,.26,.0005); t=c.text("CELLAR SLUICE",.034,(0,0),"Rockwell.ttc",arc=.094,space=1.06); t=np.maximum(t,c.text("HARROW IRON WKS.",.0165,(0,0),"Rockwell.ttc",arc=-.099,space=1.05)); t=np.maximum(t,c.text("OPEN",.019,(-.053,-.036),"Rockwell.ttc")); t=np.maximum(t,c.text("SHUT",.019,(.053,-.036),"Rockwell.ttc")); t=np.maximum(t,c.text("PAT'D 1911",.010,(0,-.072),"Rockwell.ttc"))
    a=[(-.058*math.sin(b),.058*math.cos(b)) for b in np.linspace(-.9,1.25,24)]; c.line(a,.0022); q=a[-1]; b=1.25; d=(-math.cos(b),-math.sin(b)); n=(-d[1],d[0]); c.line([(q[0]+d[0]*.013,q[1]+d[1]*.013),(q[0],q[1])],.0002,.007); return c,np.maximum(t,np.clip(-c.d/.001,0,1))
@S("crank",1024)
def build_crank():
    p=P("crank_box"); Y=lambda y:T3((0,y,0))@FRONT      # drawing plane at depth y, thickness towards the viewer
    c=Cv(.36,.46,.001); c.rect((0,0),.34,.44,.028); p.plate(c.loops(),(0,.014),1,.002,Y(.099),3)
    c=Cv(.36,.46,.001); c.rect((0,.0),.05,.40,.01,0); c.rect((0,0),.30,.05,.01,.02); c.disc((0,0),.13,.03); p.plate(c.loops(),(0,.012),1,.003,Y(.0855),3)      # webs behind the drum
    p.lathe([(.146,0),(.146,.006),(.140,.010),(.140,.074),(.147,.076),(.147,.090),(.140,.093)],1,(0,.082,0),72,(0,-1,0),.0018,2)
    p.lathe([(.141,.0),(.141,.008),(.136,.010),(.120,.010),(.118,.0075),(.052,.0075),(.047,.012),(.047,.022),(.040,.024),(.040,.026)],1,(0,-.009,0),72,(0,-1,0),.0014,2,w=1.45)      # lid with its raised rim and the hub boss
    p.lathe([(.040,.0),(.040,.004),(.027,.006)],3,(0,-.034,0),48,(0,-1,0),.001,2); p.lathe([(.0275,0),(.0275,.070),(.0245,.073),(.0,.073)],4,(0,-.038,0),40,(0,-1,0),.001,2)
    p.box((0,-.149,0),(.0215,.060,.0215),4,.0015,RY(.35).to_3x3(),3); p.lathe([(0,0),(.0245,0),(.0245,.003)],4,(0,-.1105,0),32,(0,-1,0),.0006,2)
    for i in range(8): a=pi/8+i*pi/4; p.bolt((.1285*math.cos(a),-.0185,.1285*math.sin(a)),(0,-1,0),.0125,.0065,1,"hex",0,.4*i)
    for sx,sz,tn in((-1,-1,.2),(1,-1,.7),(-1,1,.45),(1,1,.05)): p.bolt((sx*.140,.085,sz*.190),(0,-1,0),.020,.013,1,"square",.044,tn)
    p.lathe([(.0045,0),(.0045,.004),(.0065,.005),(.0065,.010),(.003,.013),(.003,.016),(0,.0175)],3,(.030,-.0335,-.024),14,(.5,-.8,-.3),.0008,2)      # grease nipple
    # lower gland: the shaft that lifts the gate goes down through the floor
    p.lathe([(.047,0),(.047,.03),(.040,.036),(.040,.060),(.052,.064),(.052,.078),(.020,.082)],1,(0,.030,-.128),40,(0,0,-1),.002,2)
    for i in range(3): a=.5+i*2*pi/3; p.bolt((.043*math.cos(a),.030+.043*math.sin(a),-.206),(0,0,-1),.010,.007,1)
    p.pipe((0,.030,-.20),(0,.030,-1.118),.016,5,20,4,.55); p.lathe([(.060,0),(.060,.008),(.034,.014),(.026,.050),(.0175,.054)],1,(0,.030,-1.119),40,(0,0,1),.0018,2); p.lathe([(.024,0),(.024,.045)],1,(0,.030,-.66),20,(0,0,1),.002,2)      # floor sleeve and coupling
    for i in range(2): p.bolt((0,.005,-.650+i*.02),(0,-1,0),.010,.006,1)
    p.w=1.; k=P("crank_handle")      # socket, curved arm, turned grip on a bolt
    k.lathe([(.0,.050),(.026,.050),(.029,.047),(.030,.006),(.028,.0),(.0165,.0),(.0165,.018),(0,.018)],1,(0,0,0),36,(0,-1,0),.0012,2)
    k.tube(rnd([(0,-.028,.018),(0,-.034,.07),(0,-.037,.20),(0,-.037,.256)],.05,5),.0095,1,16,rfn=lambda t:(1.6-.75*t+.25*max(0,(t-.86)/.14)**2*2,.95),r2=.0082,up=(0,1,0),rn=True)
    k.lathe([(0,.019),(.017,.018),(.0185,.015),(.0185,.0),(.0185,-.006),(.014,-.009),(0,-.009)],1,(0,-.037,.25),28,(0,-1,0),.0015,2)
    k.lathe([(.0,.122),(.0075,.122),(.0095,.119),(.0135,.118),(.0165,.112),(.0170,.10),(.0150,.075),(.0158,.045),(.0172,.026),(.0160,.016),(.0125,.0135),(.0125,.0125),(0,.0125)],2,(0,-.044,.25),28,(0,-1,0),.0012,2); k.bolt((0,-.1655,.25),(0,-1,0),.013,.004,1,"round"); k.bolt((0,-.028,.25),(0,1,0),.016,.007,1,"hex",.022)
    return [p.done(.1,-1.12),k.done(None,None)]
@S("crank",1024)
def paint_crank(s):
    bx=s.ob==0; hd=s.ob==1; all_=np.ones(len(s.P),bool); lid=bx&s.on(1)&(s.ny<-.9)&(s.y>-.03)&(s.y<-.010)&(np.hypot(s.x,s.z)<.121)&(np.hypot(s.x,s.z)>.05); cv,t=lid_art(); T=s.decal(t,cv,(0,-.0165,0),(1,0,0),(0,0,1),lid)
    s.bias=.16*ss(-.02,-.22,s.z)*bx+.05*s.crev; ir=bx&s.on(1); s.h+=T*.0020      # it stands on a damp wall: the lower third goes first
    g=s.coat(ir,(.115,.150,.125),3,.46,.62,.05,((.33,.32,.29),)); s.h+=ir*(s.n(.004,9,1.)-.5)*.00012
    s.mix(T*(1-g)*.55*ss(.35,.6,s.n(.03,21)),(.30,.31,.28),.40)      # letters rubbed to the primer
    for sx in(-1,1):
        for sz in(-1,1):
            q=(np.hypot(s.x-sx*.140,s.z-sz*.190)<.0235)&(s.y<.092)&bx; s.rust(q*ss(.30,.55,s.n(.012,31)+.15),4); s.rust(s.run((sx*.140,.085,sz*.190-.02),.010,.16 if sz>0 else .03,.003,41+sx+sz*2)*bx*.75,5)
    for i in range(8): a=pi/8+i*pi/4; q=(np.hypot(s.x-.1285*math.cos(a),s.z-.1285*math.sin(a))<.0085)&(s.y<-.015)&bx; s.rust(q*ss(.35,.55,s.n(.01,32)+.1),6); s.rust(s.run((.1285*math.cos(a),-.0195,.1285*math.sin(a)-.006),.0045,.05,.002,50+i)*lid*.7,7)
    s.rust(ir*ss(.45,.95,s.crev)*ss(.4,.6,s.n(.03,33))*.8,8)
    q=bx&s.on(3); s.set(q,(.44,.325,.155),.38,.7); s.mul(q*ss(.4,.7,s.n(.02,14)),(.55,.52,.45)); s.r+=q*(s.n(.01,15)-.5)*.3
    q=s.on(4); s.set(q,(.33,.32,.31),.34,.75); s.h+=q*(s.n(.02,16,1.2,st=(1,20,1))-.5)*.00006; s.rust(q*ss(.52,.62,s.n(.012,17))*.8,9)
    q=s.on(5); s.set(q,(.30,.28,.26),.5,.5); s.rust(q*ss(.36,.50,s.n(.06,18,st=(1,1,.35))),10)
    R=np.hypot(s.x,s.z); gr=bx&(s.y<-.02)&(R<.075)&(s.y>-.125); w=ss(.52,.60,s.n(.03,22)*.6+.75*(1-ss(.026,.066,R)))*gr; s.mix(w,(.050,.041,.032),.36,0.,.0009); s.h+=w*(s.n(.007,23,2.2)-.5)*.0012; s.mix(w*ss(.50,.9,s.n(.018,24))*.8,(.15,.13,.105),.9)      # old grease with grit in it
    # handle: bare iron worn bright where it is held, PANTRY in dribbled white paint down the arm
    q=hd&s.on(1); s.blacked(q,60,(.17,.155,.145),.52); s.rust(q*ss(.50,.60,s.n(.022,61)+s.crev*.15)*.85,62); s.mix(q*s.edge*.6,(.36,.34,.32),.33,.5)
    cv=Cv(.17,.034,.0005); t=cv.text("PANTRY",.030,(0,0),"Rockwell.ttc",space=1.12); a=s.decal(t,cv,(0,-.045,.150),(0,0,1),(-1,0,0),q&(s.ny<-.25),.02); s.mix(a*ss(.36,.42,s.n(.008,63,1.3)+.03),(.72,.69,.60),.55,0.,.00015)
    q=hd&s.on(2); g=s.n(.016,64,1.6,st=(1,.10,1)); s.set(q,(.40,.255,.145),.42); s.c*=1+q[:,None]*((g-.5)*.9)[:,None]; s.h+=q*(g-.5)*.0004; s.mul(q*ss(.42,.7,s.n(.03,65))*.6,(.62,.55,.48)); s.mix(q*s.crev*.6,(.09,.07,.05),.8)
# ==== the octopus: gravity furnace, every arm carried up to the ceiling =================================================================
DR,FY=.560,-.645      # drum radius, face of the cast front
ARMS=[(1.2,.533),(.30,1.0),(-1.10,1.0),(-1.25,-.40),(1.15,-.867)]      # where the arms go up, always between two joists
def fire_art():
    c=Cv(.30,.22,.0008); t=c.text("HARROW",.040,(0,.050),"Rockwell.ttc",space=1.1); t=np.maximum(t,c.text("No. 24",.030,(0,-.008),"Rockwell.ttc",space=1.1)); t=np.maximum(t,c.text("TROY, N.Y.",.020,(0,-.058),"Rockwell.ttc",space=1.15)); return c,t
def soft(t,n):      # dirt gathers in a halo round raised letters
    for _ in range(n): t=(t+np.roll(t,1,0)+np.roll(t,-1,0)+np.roll(t,1,1)+np.roll(t,-1,1))/5
    return t
@S("furnace",2048)
def build_furnace():
    p=P("furnace")
    # sheet-iron drum on a cast ring, lapped and riveted, with two swaged beads
    p.lathe([(.612,0),(.612,.030),(.600,.042),(.585,.060),(.572,.066),(.556,.068)],3,(0,0,0),52,(0,0,1),.003,1,w=.8)
    bead=lambda z:[(DR,z-.014),(DR+.006,z-.007),(DR+.008,z),(DR+.006,z+.007),(DR,z+.014)]
    for a,b in(((.060,.655)),((.655,1.345))): p.lathe([(DR,a)]+bead(a+.075)+[(DR,(a+b)/2)]+bead(b-.075)+[(DR,b)],1,(0,0,0),52,sharp=60)
    p.lathe([(DR+.0005,.632),(DR+.0035,.634),(DR+.0035,.676),(DR+.0005,.678)],4,(0,0,0),52,sharp=50); p.lathe([(DR,1.328),(DR+.012,1.330),(DR+.012,1.362),(DR+.002,1.366)],4,(0,0,0),52,(0,0,1),.002,1)
    for a0,z0,z1 in((-2.45,.095,.625),(-.62,.690,1.320)):      # the laps
        sh=[[((DR+o)*math.cos(a0+k*.021),(DR+o)*math.sin(a0+k*.021),z) for k,o in((-1.5,.0004),(-1.4,.0024),(0,.0024),(1.4,.0024),(1.5,.0004))] for z in np.linspace(z0,z1,5)]; p.skin(sh,1,(False,False),False,40,w=.8)
        for i in range(7): z=z0+.03+(z1-z0-.06)*i/6; p.bolt(((DR+.0022)*math.cos(a0),(DR+.0022)*math.sin(a0),z),(math.cos(a0),math.sin(a0),0),.012,.0045,6,"round",w=.7)
    # bonnet: sheet cone, plastered board on its shoulder
    p.lathe([(DR+.004,1.360),(DR-.004,1.372),(.440,1.548),(.330,1.710)],2,(0,0,0),52,(0,0,1),.012,1,sharp=60,w=.9); p.lathe([(.352,1.690),(.360,1.697),(.360,1.722),(.350,1.733),(.250,1.747),(0,1.753)],2,(0,0,0),44,(0,0,1),.005,1,sharp=60,w=.8)
    # arms: collar on the cone, wrapped pipe, tin straps at the laps, boot at the ceiling
    r=.118
    for k,(tx,ty) in enumerate(ARMS):
        d=V((tx,ty,0)).normalized(); L=math.hypot(tx,ty); s0=d*.34+V((0,0,1.500)); s1=d*.60+V((0,0,1.640)); s2=d*(L-.03)+V((0,0,2.235)); s3=V((tx,ty,2.235)); s4=V((tx,ty,2.600)); q=rnd([s0,s1,s2.lerp(s3,.6),s4],.23,5); n0=(s1-s0).normalized(); c0=s0+n0*.150
        cum=[0]
        for a,b in zip(q,q[1:]): cum.append(cum[-1]+(b-a).length)
        def on(s_,cum=cum,q=q): i=min(max(np.searchsorted(cum,s_)-1,0),len(q)-2); f=(s_-cum[i])/max(cum[i+1]-cum[i],1e-6); return q[i].lerp(q[i+1],f),(q[i+1]-q[i]).normalized()
        T_=cum[-1]; rr=random.Random(k); st=np.linspace(.20,T_-.04,max(5,int(T_/.32))); fine=[on(v)[0] for v in np.linspace(.10,T_,int(T_/.085))]
        m=len(fine); cut=[0,m//3+rr.randint(-1,1),2*m//3+rr.randint(-1,1),m-1]
        for a,b in zip(cut,cut[1:]):
            ph=rr.random()*6; p.tube(fine[max(a-1,0):b+1],r,2,22,rfn=lambda t,ph=ph:(1+.012*math.sin(t*9+ph)+.008*math.sin(t*23+ph),1+.012*math.sin(t*11+ph)),cap=False,rn=False)
        p.lathe([(r+.030,-.030),(r+.026,.004),(r+.012,.010),(r+.012,.040),(r+.004,.044)],4,c0,28,n0,.002,1,w=.8)
        for v in st[1:-1]: c,t=on(v+rr.uniform(-.03,.03)); p.lathe([(r+.0025,-.013),(r+.0055,-.012),(r+.0055,.012),(r+.0025,.013)],4,c,24,t,w=.6,sharp=40)
        p.lathe([(r+.004,-.080),(r+.014,-.078),(r+.014,-.030),(r+.050,-.012),(r+.055,-.003),(r+.055,0)],4,s4,28,(0,0,1),.002,1,w=.8)
        c,t=on(.36); u=t.cross(V((0,0,1))).normalized()      # damper key
        p.lathe([(0,0),(.014,0),(.014,.004),(.007,.007),(.007,.026),(0,.028)],6,c+u*(r+.001),14,u); p.tube([c+u*(r+.022)-t*.045,c+u*(r+.024),c+u*(r+.022)+t*.045],.0075,6,8,rfn=lambda f:(1.25-.9*abs(f-.5),.6),up=u)
        c,t=on(T_*.52); u=t.cross(V((0,0,1))).normalized(); R_=r+.007; o=[c+u*sg*R_ for sg in(1,-1)]; vv=u.cross(t).normalized(); vv=vv if vv.z<0 else -vv      # iron strap up to the joists
        p.tube([V((o[0].x,o[0].y,2.60)),o[0]]+[c+u*R_*math.cos(a)+vv*R_*math.sin(a) for a in np.linspace(0,pi,12)[1:-1]]+[o[1],V((o[1].x,o[1].y,2.60))],.0125,6,4,r2=.0013,up=t,w=.5,sharp=30)
        if k in(0,3,4):      # wrap let go: a sheet peeled off the underside, hanging
            c,t=on(T_*(.40 if k!=3 else .66)); u=t.cross(V((0,0,1))).normalized(); w_=.085+.03*rr.random(); rg=[]
            for i in range(10):
                f=i/9; a=.35+1.1*min(f*1.8,1); base=c+u*(r+.004)*math.cos(a+.3)-V((0,0,1))*(r+.004)*math.sin(a+.3); base=base-V((0,0,1))*max(0,f-.45)*.26+u*(-.10*max(0,f-.45)**1.5+.03*math.sin(f*7)*f); hw=w_*(1-.35*f+.10*math.sin(f*13+k)); m=[-1,-.5,0,.5,1]; z=u*.0016+V((0,0,.0008)); cu=lambda g:u*(.014*f*(g*g))
                rg.append([base+t*hw*g+cu(g)+z for g in m]+[base+t*hw*g+cu(g)-z for g in m[::-1]])
            p.skin(rg,2,sharp=60,w=.8)
    # smoke pipe from the back, cold-air return on the right
    sp=rnd([(-.10,.46,1.16),(-.14,.76,1.16),(-.38,1.0,1.30),(-.38,1.0,2.60)],.10,5); p.tube([q for q in sp if q.z<1.45],.088,5,24,cap=False,sharp=22); zc=[q.z for q in sp if q.z<1.45][-1]; p.pipe((-.38,1.0,zc),(-.38,1.0,2.60),.088,5,24,3)
    for z in(zc,1.92,2.30): p.lathe([(.0885,-.022),(.0915,-.020),(.0915,.020),(.0885,.022)],5,(-.38,1.0,z),28,w=.6); p.bolt((-.38,1.0-.0912,z),(0,-1,0),.009,.004,6,"round",w=.6)
    p.lathe([(.092,-.05),(.092,-.004),(.128,-.0005),(.128,.004)],5,(-.38,1.0,2.60),32,(0,0,1),.002,1,w=.7); p.lathe([(.090,0),(.104,.002),(.104,.018),(.090,.020)],3,(-.106,.555,1.16),28,(-.13,1,0),.002,1,w=.7)
    cx,cy=1.0,.067; ra=.150; ret=rnd([(cx,cy,.62),(cx,cy,.230),(.50,cy*.6,.230)],.17,6); p.tube(ret,ra,4,28,cap=False,sharp=20,w=.8); p.pipe((cx,cy,2.60),(cx,cy,.62),ra,4,28,4,.8)
    for z in(.62,1.115,1.61,2.105): p.lathe([(ra+.0004,-.026),(ra+.0035,-.024),(ra+.0035,-.004),(ra+.0065,0),(ra+.0035,.004),(ra+.0035,.024),(ra+.0004,.026)],4,(cx,cy,z),28,w=.7,sharp=50)
    p.lathe([(ra+.004,-.06),(ra+.008,-.058),(ra+.008,-.012),(ra+.048,-.003),(ra+.048,0)],4,(cx,cy,2.60),28,(0,0,1),.002,1,w=.7); p.lathe([(ra+.001,0),(ra+.040,.002),(ra+.040,.010),(ra+.004,.014),(ra+.004,.045),(ra,.046)],4,(.548,cy*.6,.230),40,(1,0,0),.002,1,w=.7)
    # cast front, standing proud of the drum
    p.box((0,-.560,.665),(.440,.150,1.210),3,.010,w=.8); p.plate([rloop(.500,1.265,.030)],(0,.016),3,.004,at(0,.6625,FY+.016),2); p.plate([rloop(.476,1.241,.022),rloop(.452,1.217,.014)],(.015,.021),3,.0025,at(0,.6625,FY+.016),1)
    c=Cv(.50,.13,.001); c.line([(-.235,-.045),(-.17,-.030),(-.10,.012),(0,.030),(.10,.012),(.17,-.030),(.235,-.045)],.020,.009,.004); c.line([(-.24,-.050),(.24,-.050)],.014); c.scroll((-.060,-.018),.024,pi*.9,1.2,.0055,.0035,.003,.25,34); c.scroll((.060,-.018),.024,pi*.1,1.2,.0055,.0035,.003,.25,34,-1); p.plate(c.loops(.0009),(-.007,.007),3,.002,at(0,1.352,FY+.008),1)
    F=FY; door(p,at(0,1.170,F),.250,.105,3,hinge=1); door(p,at(0,.850,F),.350,.285,3,.014,.014,.020,hinge=1); door(p,at(0,.360,F),.350,.245,3,.014,.014,.020,hinge=1)
    for x,z,l in((-.135,.850,.115),(-.135,.360,.105)): latch(p,at(x,z,F-.018),l,10)
    for k in range(5): a=2*pi*k/5+.3; p.lathe([(0,0),(.0115,0),(.0115,.002),(0,.0022)],7,(math.cos(a)*.030,F-.0145,.350+math.sin(a)*.030),12,(0,-1,0),w=.6)
    p.lathe([(.0,.0),(.050,.0),(.052,.002),(.050,.007),(.012,.010),(.012,.016),(0,.017)],3,(0,F-.0165,.350),36,(0,-1,0),.0015,1)
    for sx in(-1,1):
        for z in(.075,.600,1.250): p.bolt((sx*.236,F+.0005,z),(0,-1,0),.017,.008,6,"square",w=.7)
    # check-damper chain, over a pulley to the hall above
    ch=[V((0.05,F-.030,1.205)),V((.052,F-.030,1.60)),V((.05,F-.028,2.585))]; p.lathe([(0,-.008),(.030,-.008),(.030,-.005),(.024,-.002),(.024,.002),(.030,.005),(.030,.008),(0,.008)],6,(.05,F-.004,2.560),24,(1,0,0)); p.box((.05,F-.004,2.585),(.030,.010,.030),6,.001); z=1.215; k=0
    p.tube([(.05,F-.012,1.205),(.05,F-.030,1.203),(.05,F-.032,1.212)],.0028,6,6)
    while z<2.55: p.tube([(.05+(.0052*math.cos(t) if k%2 else 0),F-.030+(0 if k%2 else .0052*math.cos(t)),z+.0165*math.sin(t)) for t in np.linspace(0,2*pi,6,endpoint=False)],.0014,6,3,closed=True,w=.6,sharp=180); z+=.0285; k+=1
    # ash raked out and left
    rr=random.Random(9); bm=bmesh.new(); bmesh.ops.create_grid(bm,x_segments=26,y_segments=18,size=.5)
    for v in bm.verts:
        x,y=v.co.x*2,v.co.y*2; e=1-(x*x+y*y); v.co=V((.03+x*.27*(1+.10*math.sin(y*5+1)),-.770+y*.135*(1+.12*math.sin(x*6)),max(-.004,.040*max(0,e)**.8*(1+.30*math.sin(x*9+y*4)*math.sin(y*11+2))-.002)))
    p.add(bm,8,0,2,60,w=.8)
    for i in range(26):
        s_=rr.choice((.007,.009,.012,.017)); a=rr.random()*6.28; d=rr.random()**.6; x,y=.03+math.cos(a)*d*.30,-.775+math.sin(a)*d*.15; bm=bmesh.new(); bmesh.ops.create_icosphere(bm,subdivisions=1,radius=s_)
        for v in bm.verts: v.co*=rr.uniform(.65,1.15)
        p.add(bm,9,0,2,20,M=T3((x,y,.034*max(0,1-d*d)+s_*.45))@RZ(rr.random()*6),w=.7)
    return [p.done(None,0.)]
@S("furnace",2048)
def paint_furnace(s):
    x,y,z=s.x,s.y,s.z; q=s.on(1); s.coat(q,(.205,.200,.190),1,.46,.42,.11,((.23,.15,.10),),.00015); s.mix(q*ss(.42,.75,s.n(.25,2,st=(1,1,.6)))*.35,(.275,.262,.242),.6); s.h+=q*(s.n(.16,3)-.5)*.0022
    s.rust(q*ss(.50,.66,s.n(.09,4)*.6+s.n(.014,5,1.6)*.2+.34*ss(.26,.03,z)+.10*ss(.05,.0,abs(z-.655))),6,.9); st=s.n(.030,7,1.,None,(1,1,.05)); s.mul(q*ss(.52,.74,st)*ss(.2,.7,s.n(.3,8))*.6,(.60,.44,.32))
    # wrap: damp-laid paper in overlapping turns, soot-grey on top, brown where the floor above leaked
    q=s.on(2); a=s.n(.30,20); b=s.n(.04,21); s.set(q,(.715,.690,.615),.93); s.c*=1+q[:,None]*((a-.5)*.26+(b-.5)*.16)[:,None]; s.h+=q*((s.n(.035,22,1.2)-.5)*.0016+(s.n(.007,23,1.)-.5)*.00035+(s.n(.12,24)-.5)*.0030)
    cr=np.zeros(len(x),F32); i=np.nonzero(q)[0]; e=s.cells(.085,25,i); cr[i]=(1-ss(.008,.030,e))*ss(.45,.65,s.n(.20,26,q=i)); s.mul(cr*.75,(.42,.36,.28)); s.h-=cr*.0009
    w=s.n(.24,27)*.75+s.n(.05,28)*.25; lv=lambda t,k:np.exp(-((w-t)/k)**2); s.mix(q*ss(.54,.66,w)*.48,(.55,.43,.27),.9); s.mix(q*lv(.565,.006)*.75,(.33,.21,.11),.85); s.mix(q*lv(.615,.005)*.55,(.36,.24,.13),.85); s.mix(q*ss(.64,.70,w)*.45,(.40,.28,.165),.85)
    s.mul(q*ss(.30,.70,s.n(.10,29))*(.25+.45*ss(-.2,-.8,s.nz)),(.70,.66,.60)); s.mix(q*(z<1.45)*ss(1.44,1.36,z+(s.n(.05,30)-.5)*.05)*.6,(.27,.235,.20),.9); s.mul(q*ss(.2,.7,s.crev)*.6,(.50,.42,.33)); br=q*(z<1.74)*(s.nz<.8)*ss(.70,.725,s.n(.12,31)*.7+s.n(.022,32,1.5)*.3+.12*(z<1.60)); s.mix(br*.8,(.40,.365,.32),.95,0.,-.0016)      # top layer torn, grey core under it
    # cast front
    q=s.on(3); s.blacked(q,40,(.195,.190,.182),.50); s.h+=q*(s.n(.05,41)-.5)*.0005; s.rust(q*ss(.52,.68,s.n(.07,42)*.60+s.n(.011,43,1.6)*.22+.34*ss(.22,.02,z)+.10*s.crev),44); c,t=fire_art(); fr0=q*(y<FY+.03); d=s.decal(t,c,(0,FY-.014,.862),(1,0,0),(0,0,1),q,.02); s.h+=d*.0040; s.mix(d*ss(.20,.6,s.n(.03,45))*.60,(.33,.32,.30),.36); s.mul(fr0*(1-d)*np.clip(s.decal(soft(t,9),c,(0,FY-.014,.862),(1,0,0),(0,0,1),q,.02)*1.6,0,1)*.45,(.4,.4,.4))
    fr=q*(y<-.60); so=fr*np.exp(-(np.maximum(abs(x)-.13,0)/.055)**2)*np.exp(-((z-1.035)/.055)**2); s.mix(so*ss(.25,.60,s.n(.05,46)+.15),(.035,.033,.031),.93); s.mix(fr*np.exp(-(x/.15)**2)*ss(.235,.20,z)*ss(.05,.18,z)*ss(.35,.7,s.n(.05,47,st=(1,1,.35)))*.8,(.42,.395,.36),.95); s.mix(fr*np.exp(-((z-.60)/.10)**2)*ss(.50,.72,s.n(.06,48))*.5,(.24,.17,.12),.8)      # soot over the fire door, ash below the pit
    # galvanised iron: dull spangle, white rust, red at the cut edges
    q=s.on(4); i=np.nonzero(q)[0]; s.set(q,(.400,.398,.380),.52,.35); sp=np.zeros(len(x),F32); sp[i]=s.n(.016,50,.6,i)-.5; s.c*=1+(sp*.5)[:,None]; s.r+=sp*.35; s.mix(q*ss(.48,.70,s.n(.08,51))*.65,(.47,.465,.44),.80,.10); s.rust(q*ss(.54,.68,s.n(.10,52)*.62+s.n(.014,53,1.5)*.24+.14*s.edge+.28*ss(.40,.05,z)+.12*ss(2.40,2.6,z)),54); s.h+=q*(s.n(.11,55)-.5)*.0014
    q=s.on(5); s.blacked(q,60,(.165,.160,.152),.58,.6); s.rust(q*ss(.48,.64,s.n(.09,61)*.7+s.n(.013,62,1.5)*.3+.12*ss(2.35,2.6,z)+.10*ss(1.32,1.12,z)),63); s.mix(q*np.exp(-((x+.38)/.03)**2)*(y<.95)*ss(.4,.7,s.n(.12,64,st=(1,1,.2)))*.5,(.30,.19,.10),.75)
    q=s.on(6); s.set(q,(.165,.150,.138),.62,.25); s.rust(q*ss(.36,.56,s.n(.03,70)),71); s.nickel(s.on(10),75,.8); q=s.on(7); s.set(q,(.02,.019,.018),.9)
    q=s.on(8); s.set(q,(.395,.370,.335),.97); s.c*=1+q[:,None]*((s.n(.05,80)-.5)*.55+(s.n(.006,81,1.)-.5)*.45)[:,None]; s.h+=q*(s.n(.012,82,1.1)-.5)*.0030; s.mix(q*ss(.62,.72,s.n(.009,83,1.2)),(.12,.11,.10),.95); q=s.on(9); s.set(q,(.235,.200,.175),.92); s.c*=1+q[:,None]*((s.n(.012,84)-.5)*1.1)[:,None]
# ==== radiator and floor register ====================================================================================================
RX_=[-.355+.0775*i for i in range(10)]
def leaf_art():      # acanthus climbing a column: used the right way up at the foot and upside down at the head
    c=Cv(.07,.24,.0005); c.line([(0,-.112),(.001,-.02),(0,.105)],.0028,.0012)
    for i in range(7):
        y=-.114+.030*i; k=1-.08*i; a=.020*k
        c.scroll((a*.60,y+.020*k),a*.58,-pi*.62,.95,.0036*k,.0016*k,.001,.30,28); c.line([(.001,y-.002),(.012*k,y+.003),(.022*k,y+.016*k),(.0265*k,y+.032*k)],.0040*k,.0008)
        c.line([(.002,y+.010),(.007*k,y+.021*k),(.009*k,y+.034*k)],.0022*k,.0006); c.line([(.018*k,y+.010*k),(.030*k,y+.016*k),(.036*k,y+.028*k)],.0030*k,.0006,.001)
    c.fold(); c.disc((0,.112),.0055,.002); return c
def register_art():      # one casting: ring, eight curls round a rosette, a pair of C-scrolls to each corner, a border of small squares
    N=lambda:Cv(.626,.626,.001); q=N(); f=N(); po=lambda r,a:(r*math.cos(math.radians(a)),r*math.sin(math.radians(a)))
    q.rect((0,0),.429,.429,.002,line=.0032)
    for a in range(1): f.line([(.036,0),(.214,0)],.0030); f.disc(po(.166,0),.0085,.004); f.disc(po(.075,0),.0055,.004)
    f.scroll(po(.0845,22.5),.0318,math.radians(22.5+180),1.35,.0036,.0024,.003,.28,44); f.line([po(.113,22.5),po(.119,22.5)],.0034,k=.004)
    c=po(.166,28.2); f.scroll(c,.0480,math.radians(28.2+180),-1.42,.0048,.0030,.003,.24,56); f.line([(c[0]+.046,c[1]),(.215,c[1])],.0034,k=.005); f.line([(c[0],c[1]-.047),(c[0],0)],.0030,k=.005); f.disc((c[0],c[1]-.052),.0048,.004)
    f.line([tuple(v[:2]) for v in rnd([(c[0]-.004,c[1]+.046,0),(c[0]+.020,c[1]+.068,0),(c[0]+.046,c[1]+.070,0),(c[0]+.058,c[1]+.052,0)],.03,8)],.0036,.0022,.004); f.disc((c[0]+.058,c[1]+.052),.0052,.003); f.line([(c[0]+.058,c[1]+.052),(.215,c[1]+.052)],.0028,k=.003)
    f.d=np.minimum(f.d,f.d.T); f.line([po(.036,45),po(.120,45)],.0030); f.line([po(.150,45),po(.232,45)],.0036,k=.006); f.disc(po(.075,45),.0055,.004); f.ring((.1835,.1835),.0265,.0034,.004); f.disc((.1835,.1835),.0085,.003); f.line([po(.232,45),(.215,.215)],.0030)
    f.ring((0,0),.1165,.0036,.004); f.ring((0,0),.0335,.0038,.004); f.disc((0,0),.0095,.003)
    for i in range(8): f.disc(po(.0215,22.5+45*i),.0066,.003)
    f.fold(True,True); q.fold(True,True); c=N(); c.d=np.minimum(f.d,q.d); fr=N().rect((0,0),.618,.618,.006).rect((0,0),.532,.532,.003,cut=True); return c.put(fr.d,.002)
@S("hall",2048)
def build_hall():
    p=P("radiator"); zt,zb=.742,.142
    def sec(x,leg):
        def col():
            for y in(-.066,0,.066):
                rr=[]; hs=[zb-.012+(zt-zb+.024)*i/18 for i in range(19)]
                for z in hs: t=(z-zb)/(zt-zb); k=1+.13*math.exp(-((t-.02)/.16)**2)+.15*math.exp(-((t-.98)/.18)**2); rr.append([(x+.0168*k*math.cos(a*pi/12),y+.0245*k*math.sin(a*pi/12),z) for a in range(24)])
                p.skin(rr,1)
        def head(z,up):
            p.tube([(x,-.070,z),(x,-.035,z+.004*up),(x,0,z+.009*up),(x,.035,z+.004*up),(x,.070,z)],.0195,1,16,r2=.027,rn=True); p.lathe([(0,-.0362),(.031,-.0362),(.034,-.030),(.034,.030),(.031,.0362),(0,.0362)],1,(x,0,z),24,(1,0,0))
            
            if up>0: p.skin([[(x+sx*.008*(1-abs(a-6.5)/14),y_,z+h_) for sx,y_,h_ in [(sd,.062*math.cos(pi*k/12),(.026+.032*math.sin(pi*k/12)**1.5+.004*math.cos(k*pi*5/6))) for k in range(13)]]+[(x+sd*.008,-.05,z),(x+sd*.008,.05,z)] for a,sd in((0,-1),(0,1))],1)
        def legs():
            for sg in(-1,1): p.tube(rnd([(x,sg*.060,zb),(x,sg*.066,.07),(x,sg*.080,.026),(x,sg*.082,.0)],.04,4),.017,1,16,rfn=lambda t:1.05-.32*t+.75*max(0,(t-.74)/.26)**1.6)
        p.cast([col,lambda:head(zt,1),lambda:head(zb,-1)]+([legs] if leg else []),1,.0030,8,1750 if leg else 1300)
    for i in(0,1,2,3,9): p.g=i+1; sec(RX_[i],i in(0,9))
    for j,i,t in((4,1,1),(5,3,1),(6,2,1),(7,1,0),(8,3,0)): p.rep(i+1,T3((RX_[j],0,0))@(RZ(pi) if t else Matrix())@T3((-RX_[i],0,0)))
    p.g=0
    for z in(zt,zb): p.tube([(RX_[0]-.02,0,z),(RX_[9]+.02,0,z)],.0245,4,16,cap=False,w=.4); p.lathe([(0,.046),(.012,.046),(.012,.040),(.027,.038),(.030,.034),(.030,.02)],1,(RX_[0],0,z),24,(-1,0,0),.001,1)
    p.box((RX_[0]-.049,0,zb),(.010,.015,.015),1,.0015); p.box((RX_[0]-.049,0,zt),(.010,.015,.015),1,.0015); p.lathe([(0,.046),(.012,.046),(.012,.040),(.027,.038),(.030,.034),(.030,.02)],1,(RX_[9],0,zt),24,(1,0,0),.001,1); p.box((RX_[9]+.049,0,zt),(.010,.015,.015),1,.0015)
    # steam valve: pipe out of the floor, angle body, union nut, wheel
    vx=.462; p.lathe([(.052,0),(.052,.003),(.044,.009),(.026,.012),(.0225,.016)],2,(vx,0,0),36,(0,0,1),.001,2); p.pipe((vx,0,0),(vx,0,.105),.0165,4,18,1); p.lathe([(.0165,0),(.026,0),(.026,.022),(.0215,.026),(.0215,.044),(.024,.05),(.0245,.066),(.021,.074),(.021,.080),(.0235,.080),(.0235,.090),(.012,.097),(.010,.112),(.0055,.113),(.0055,.128)],2,(vx,0,.098),28,(0,0,1),.0012,2)
    p.lathe([(.017,.0),(.019,.022),(.0265,.024),(.0265,.044),(.020,.047),(.020,.062)],2,(vx-.010,0,zb),28,(-1,0,0),.0012,1); p.bolt((vx-.034,0,zb),(-1,0,0),.050,.018,2,"hex")
    p.lathe([(.0,.0),(.012,.001),(.022,.004),(.034,.004),(.0385,.009),(.036,.016),(.026,.017),(.016,.021),(.0,.022)],3,(vx,0,.222),32,(0,0,1),.0015,2); p.bolt((vx,0,.2435),(0,0,1),.010,.004,2)
    # air valve on the far end section
    p.tube([(RX_[0]-.012,0,.52),(RX_[0]-.034,0,.52)],.005,2,10); p.lathe([(0,-.026),(.0085,-.024),(.0105,-.018),(.0105,.020),(.0085,.026),(.004,.029),(.0035,.036),(0,.037)],2,(RX_[0]-.036,0,.532),18,(0,0,1),.001,2)
    g=P("register_grate"); c=register_art(); L=c.loops(.00045); g.plate(L,(-.0125,-.0004),5,.0014,None,1,w=1.0)
    for k in range(4):      # the border of small squares: straight bars, too fine to trace
        M=RZ(k*pi/2); R3=M.to_3x3(); g.box(tuple(M@V((0,.2430,-.0063))),(.536,.0044,.0118),5,.0008,R3,1)
        for i in range(-11,12): g.box(tuple(M@V((i*.0221,.2412,-.0065))),(.0042,.0535,.0118),5,.0008,R3,1)
    c2=Cv(.626,.626,.001).rect((0,0),.622,.622,.007).rect((0,0),.606,.606,.003,cut=True); g.plate(c2.loops(),(-.0062,-.0010),5,.0012,None,2)      # lip on the boards
    for k in range(4): g.box(tuple(RZ(k*pi/2)@V((0,.290,-.052))),(.58,.0012,.082),6,0,RZ(k*pi/2).to_3x3(),w=.55)
    for sx in(-1,1): g.bolt((sx*.288,0,-.0008),(0,0,1),.011,.0014,5,"slot")
    g.box((.2835,.115,-.006),(.012,.05,.004),5,.001); g.lathe([(0,-.0045),(.019,-.0045),(.021,-.003),(.021,.003),(.019,.0045),(0,.0045)],5,(.2835,.115,-.0155),30,(1,0,0),.0008,1)
    return [p.done(None,0.),g.done(None,None)]
@S("hall",2048)
def paint_hall(s):
    ra=s.ob==0; lf=leaf_art(); D=lf.dome(.0024,.0030); q=ra&s.on(1); O=np.zeros(len(s.P),F32)
    for i in(0,1,2,3,9):
        for z0,sg in((.235,1),(.650,-1)):
            for y in(-.066,.066): O+=s.decal(D,lf,(RX_[i],y,z0),(1,0,0),(0,0,sg),q&(np.sign(s.ny)==np.sign(y))&(abs(s.ny)>.42)&(abs(s.y)>.066),.05)
            for y in(-.066,0,.066):
                for sx in(-1,1): O=np.maximum(O,s.decal(D,lf,(RX_[i],y,z0),(0,1,0),(0,0,sg),q&(s.nx*sx>.42)&(abs(s.ny)<=.72)&(abs(s.y-y)<.034)&((s.x-RX_[i])*sx>0),.05)*ss(.42,.60,abs(s.nx)))
    s.h+=O; s.bias=.05*ss(.12,0,s.z)+.07*s.edge+.05*ss(.0012,.0022,O)+.09*(1-ss(.03,.12,np.hypot(s.x-.36,s.z-.12)))+.05*s.crev; s.bias[~ra]=0
    c=np.array((.505,.490,.445),F32); g=s.coat(q,c,3,.44,.36,.075,((.115,.135,.105),),.00030); s.m+=q*(1-g)*.22; s.mul(q*ss(.0004,.0016,O)*(1-ss(.0016,.0023,O))*.35,(.70,.66,.58)); s.mul(q*ss(.2,.8,s.crev)*.6,(.62,.55,.46)); s.mul(q*ss(.45,.72,s.n(.16,8))*.45,(.86,.79,.66))      # bronze paint yellows and goes dull
    for z in(.742,.142): s.rust(q*ss(.010,.004,abs(((s.x+.355+.03875)%.0775)-0.0)+0*s.x)*(abs(s.z-z)<.040)*ss(.40,.55,s.n(.02,12)+.10*s.crev),13)      # the joints weep
    for i in(1,2,3,9): x=RX_[i]-.03875; s.rust(s.run((x+.02,-.075,.72),.010,.45,.004,20+i,depth=.05)*q*.0+q*(abs(s.x-x)<.012)*ss(.105,.125,s.z)*(1-ss(.13,.14,s.z))*.8,14)
    s.rust(s.run((-.355,-.068,.50),.009,.30,.004,31,depth=.06)*q*.7,15); w=(1-ss(.012,.05,np.hypot(s.x-.36,s.z-.142)))*q*ss(.40,.6,s.n(.02,16)); s.mix(w*.8,(.66,.64,.58),.9,0.,.0006)      # lime where the union leaked
    q=ra&s.on(2); s.nickel(q,40,.6); q=ra&s.on(3); s.set(q,(.075,.055,.042),.42); s.mul(q*ss(.5,.7,s.n(.03,41)),(1.5,1.4,1.3)); s.mix(q*s.edge*.5,(.24,.16,.10),.6); q=ra&s.on(4); s.set(q,(.28,.26,.24),.6,.3); s.rust(q*ss(.35,.55,s.n(.04,42)),43)
    # register: black japan left in the hollows, tops polished by a century of soles, brown at the rim
    q=(s.ob==1)&s.on(5); s.blacked(q,50,(.088,.083,.078),.40,.7); R=np.maximum(abs(s.x),abs(s.y)); tp=q*ss(.55,.92,s.nz); tr=ss(.34,.62,s.n(.22,51)*.6+.42*(1-ss(.10,.31,R))); s.mix(tp*tr*.85,(.30,.285,.265),.36,.45); s.rust(tp*ss(.60,.72,s.n(.05,52)*.55+s.n(.010,58,1.6)*.2+.30*ss(.18,.31,R))*.8,53,.72); s.rust(q*ss(.5,.2,s.nz)*ss(.46,.60,s.n(.03,54))*.8,55)
    fr=tp*(R>.2705)*(R<.3015); k=.0032; kn=(np.maximum(abs(((s.x+s.y)/k)%1-.5),abs(((s.x-s.y)/k)%1-.5))); s.h+=fr*ss(.30,.46,kn)*.0004; s.mul(fr*ss(.36,.48,kn)*.6,(.55,.5,.45))
    q=(s.ob==1)&s.on(6); s.set(q,(.25,.24,.225),.62,.35); s.rust(q*ss(.42,.60,s.n(.05,56)),57); s.mul(q*ss(-.03,-.09,s.z),(.5,.46,.42))
# ==== the kitchen sink: apron, board, bowl and splash are one casting ===================================================================
BX,BY,BH,BV=.22,-.045,.282,.207
def sdeck(x): return .8365-.0105*float(ss(-.60,-.09,x))*float(1-ss(.52,.62,x)*.5)
@S("sink",2048)
def build_sink():
    p=P("kitchen_sink"); X0,X1,Y0,Y1,rc=-.65,.65,-.300,.288,.046; ob=rrect(X0,X1,Y0,Y1,rc,6,(38,11)); nv=[]
    for x,y in ob: c=(min(max(x,X0+rc),X1-rc),min(max(y,Y0+rc),Y1-rc)); l=math.dist((x,y),c); nv.append(((x-c[0])/l,(y-c[1])/l))
    at_=lambda d,z:[(x-n[0]*di,y-n[1]*di,zi) for (x,y),n,di,zi in zip(ob,nv,d,z)]; K=len(ob); full=lambda v:[v]*K
    lipz=[.850+.350*float(ss(-.085,.262,y))**1.25 for x,y in ob]; T=[.036-.008*float(ss(.10,.27,y)) for x,y in ob]; zd=[sdeck(x-n[0]*.06) for (x,y),n in zip(ob,nv)]; R=[]
    for d,z in((.026,.7625),(.0125,.760),(.0040,.7630),(.0004,.7710),(0,.790)): R.append(at_(full(d),full(z)))
    R.append(at_(full(0),[.79+(h-t/2-.79)*.5 for h,t in zip(lipz,T)])); 
    for a in(0,25,50,72,90): a=math.radians(a); R.append(at_([t/2*(1-math.cos(a)) for t in T],[h-t/2+t/2*math.sin(a) for h,t in zip(lipz,T)]))
    M_=9
    for k in range(1,M_+1):      # over the roll and down to the board: a low ease in front, a proper wall and cove where the splash stands up
        D=[];Z=[]
        for h,t,z in zip(lipz,T,zd):
            u=k/M_; low=(t/2+.034*u,z+(h-z)*(1-float(ss(0,1,u)))); rf=.030; tall=[(t/2+t/2*math.sin(a),h-t/2+t/2*math.cos(a)) for a in(pi/6,pi/3,pi/2)]+[(t,z+rf+(h-t/2-z-rf)*.5)]+[(t+rf*(1-math.cos(b)),z+rf*(1-math.sin(b))) for b in(0,pi/8,pi/4,3*pi/8,pi/2)]; w=float(ss(.035,.085,h-z)); D.append(low[0]+(tall[k-1][0]-low[0])*w); Z.append(low[1]+(tall[k-1][1]-low[1])*w)
        R.append(at_(D,Z))
    edge=R[-1]; an=[math.atan2((y-BY)/BV,(x-BX)/BH) for x,y,_ in edge]
    def bowl(ins,z,m):
        o=[]
        for a in an: c,s_=math.cos(a),math.sin(a); r=(abs(c)**m+abs(s_)**m)**(-1/m); o.append((BX+(BH-ins)*r*c,BY+(BV-ins)*r*s_,z))
        return o
    e0=bowl(-.016,.8262,8.); e0=[(x,y,sdeck(x)-.0002) for x,y,_ in e0]
    for k in(.3,.6,.85): R.append([(a[0]+(b[0]-a[0])*k,a[1]+(b[1]-a[1])*k,sdeck(a[0]+(b[0]-a[0])*k)) for a,b in zip(edge,e0)])
    R+=[e0,bowl(-.009,.8245,8.),bowl(-.003,.8200,8.),bowl(0,.8130,8.),bowl(.006,.770,7.5),bowl(.012,.722,7.),bowl(.019,.695,6.5),bowl(.032,.6765,6.),bowl(.052,.6665,5.5),bowl(.080,.6630,5.),bowl(.120,.6610,4.),bowl(.158,.6592,3.)]; q=[(BX+.049*math.cos(t),BY+.049*math.sin(t),.6572) for t in an]; R+=[q,[(BX+.047*math.cos(t),BY+.047*math.sin(t),.630) for t in an]]
    p.skin(R,1,(False,True),True,50,1.0,face=1)
    U=[at_(full(.026),full(.7625)),at_(full(.030),full(.812)),[(a[0]+(b[0]-a[0])*.5,a[1]+(b[1]-a[1])*.5,.812) for a,b in zip(edge,bowl(-.02,.812,8.))],bowl(-.020,.812,8.),bowl(-.010,.800,8.),bowl(-.003,.75,7.),bowl(.008,.695,6.5),bowl(.028,.664,6.),bowl(.075,.651,5.),bowl(.150,.648,3.)]; p.skin(U,2,(False,True),True,50,.55,face=-1)
    # strainer, trap
    p.lathe([(.049,.0002),(.0475,.0026),(.043,.0030),(.0385,.0012),(.0365,-.004),(.0350,-.016),(0,-.018)],3,(BX,BY,.6572),40,(0,0,1),.0009,1)
    for k in range(-2,3): L=.034*math.sqrt(1-(k*.0125/.036)**2); p.box((BX+k*.0125,BY,.6532),(.0034,2*L,.003),3,.0009,w=.8)
    p.box((BX,BY,.6524),(.068,.0036,.003),3,.0009,w=.8); p.lathe([(.040,0),(.040,-.014),(.028,-.024),(.0205,-.040)],4,(BX,BY,.648),26,w=.7,sharp=50)
    tr=rnd([(BX,BY,.612),(BX,BY,.430),(BX,BY+.105,.430),(BX,BY+.105,.520),(BX,.300,.520)],.050,8); p.tube(tr,.0195,4,18,cap=False,w=.9)
    for c,d in(((BX,BY,.600),(0,0,1)),((BX,BY,.500),(0,0,1)),((BX,BY+.170,.520),(0,1,0))): p.bolt(V(c)-V(d)*.012,d,.054,.022,3,"hex",w=.7); p.lathe([(.0197,-.018),(.0235,-.017),(.0235,.0),(.0197,.0)],3,V(c)-V(d)*.012,20,d,w=.6)
    p.lathe([(.048,0),(.048,.003),(.036,.011),(.0215,.015)],3,(BX,.288,.520),32,(0,-1,0),.0012,1,w=.8); p.bolt((BX,BY+.052,.4105),(0,0,-1),.018,.009,3,"square",w=.7)
    # mixer: two valves on a bridge, swinging spout, soap dish on top
    F=.262; yb=.206; z=.985
    for sg in(-1,1):
        x=BX+sg*.1015; p.lathe([(.034,0),(.034,.0025),(.028,.008),(.017,.011),(.0145,.014),(.0145,.030),(.0170,.031),(.0170,.040),(.0145,.041),(.0145,F-yb)],3,(x,F,z),22,(0,-1,0),.0010,1)
        p.lathe([(0,-.026),(.010,-.025),(.0165,-.020),(.0190,-.006),(.0190,.010),(.0155,.018),(.0155,.022),(.0185,.023),(.0185,.032),(.0120,.040),(.0068,.042),(.0068,.058)],3,(x,yb,z),20,(0,-.10,1),.0010,1); cross(p,(x,yb-.0065,z+.065),(0,-.10,1),.033,.25 if sg<0 else .95,3,3,4,.0062); p.lathe([(0,.003),(.007,.0026),(.0085,.0006),(.0085,-.002)],5,(x,yb-.0080,z+.0785),18,(0,-.10,1))
    p.tube([(BX-.1015,yb,z),(BX+.1015,yb,z)],.0125,3,16,cap=False); p.lathe([(0,-.030),(.013,-.029),(.0185,-.024),(.0205,-.008),(.0205,.010),(.016,.018),(.016,.024),(.012,.030),(0,.031)],3,(BX,yb,z),26,(0,0,1),.0012,1)
    sp=rnd([(BX,yb,z-.004),(BX,yb-.055,z-.004),(BX,yb-.165,z+.018),(BX,yb-.188,z-.030)],.034,7); p.tube(sp,.0112,3,16,rfn=lambda t:1.15-.2*t,cap=False); e=sp[-1]; p.lathe([(.0095,-.004),(.0130,-.002),(.0130,.010),(.0105,.012),(.0088,.012),(.0085,.002),(0,.0015)],3,e,18,(0,-.40,-1),.0006,1)
    p.lathe([(0,.030),(.006,.031),(.006,.052),(.012,.055),(0,.055)],3,(BX,yb,z),14); dish=lambda d,zz:[(BX+x,yb-.018+y,z+zz) for x,y in rrect(-.058+d,.058-d,-.038+d,.038-d,.026-d*.5,5,(3,2))]; p.skin([dish(.016,.054),dish(.004,.058),dish(0,.066),dish(.001,.0675),dish(.003,.066),dish(.007,.060),dish(.018,.0575)],3,(True,True),True,50)
    p.skin([[(BX+a_,yb-.018+b_,zz) for a_,b_ in rrect(-s1,s1,-s2,s2,.012,3,(2,2))] for s1,s2,zz in((.026,.017,z+.0572),(.029,.0195,z+.061),(.028,.0185,z+.067),(.020,.012,z+.0695))],6,sharp=70)      # what is left of the soap
    # legs, each with a screw foot; hanger bolts through the splash
    for sg in(-1,1):
        x,y=sg*.565,-.215; p.lathe([(0,0),(.026,0),(.030,.004),(.030,.010),(.022,.016),(.011,.018),(.011,.046),(.0165,.047),(.0215,.052),(.0235,.066),(.0205,.080),(.0170,.090),(.0180,.110),(.0205,.200),(.0235,.330),(.0250,.440),(.0245,.520),(.0220,.565),(.0220,.572),(.0290,.578),(.0315,.590),(.0290,.602),(.0220,.608),(.0220,.616),(.0270,.640),(.0300,.690),(.0300,.735),(.0400,.744),(.0400,.812)],7,(x,y,0),20,(0,0,1),.0022,1,w=.9)
    for sg in(-1,1): p.bolt((sg*.555,F+.0005,1.115),(0,-1,0),.017,.007,4,"round",.030)
    return [p.done(.2885,0.)]
@S("sink",2048)
def paint_sink(s):
    x,y,z=s.x,s.y,s.z; q=s.on(1); s.enamel(q,1); s.h+=q*(s.n(.09,3)-.5)*.0009
    bx,by=x-BX,y-BY; inn=q&(abs(bx)<.284)&(abs(by)<.209)&(z<.822); flo=inn*ss(.690,.668,z); top=q&(s.nz>.6)&(z<.845)&~inn; spl=q&(y>.235)&(s.ny<0)
    # ribs of the drainboard run down towards the bowl
    u=(y+.0125)/.0255; near=np.clip(np.round(u),-8,8); d=(u-near)*.0255; ex=np.maximum(np.maximum(x+.105,-.590-x),0); rr=np.sqrt(d*d+ex*ex); rib=top*(1-ss(.0030,.0088,rr)); s.h+=rib*.0030; s.ao*=1-.20*top*(x<-.09)*(x>-.60)*(abs(y+.0125)<.22)*(1-rib)
    s.mix(rib*ss(.40,.75,s.n(.045,10))*.62,(.50,.49,.465),.34); s.r+=top*.10; gr=top*(1-rib)*ss(-.045,-.13,x+(s.n(.06,14)-.5)*.05); s.mul(gr*ss(.25,.85,s.n(.08,11))*.7,(.68,.58,.43))
    f=s.n(.006,12,1.2,None,(.12,1,1)); s.mix((top*(x<-.08)*ss(.70,.76,f)+flo*ss(.70,.77,s.n(.006,13,1.2,None,(1,.14,1))))*.45,(.42,.41,.39),.36)      # pan and knife marks
    # bowl: etched floor, scum line, rust fan at the strainer, green below the spout
    s.r+=inn*(.12+.25*ss(.70,.67,z)); zz=z+(s.n(.14,20)-.5)*.010+(s.n(.02,21)-.5)*.003; s.mix(inn*np.exp(-((zz-.748)/.006)**2)*.62*ss(-.10,.65,s.n(.07,22)),(.40,.345,.25),.62); s.mix(inn*ss(.752,.735,zz)*(.18+.30*s.n(.08,23)),(.55,.48,.36),.55)
    r=np.hypot(bx,by); th=np.arctan2(by,bx); st=s.n(.016,24); wob=.075+.050*s.n(.05,25); s.mix(flo*np.exp(-((np.maximum(r-.048,0))/wob)**1.5)*(.55+.55*st),(.40,.215,.10),.68); s.mix(flo*np.exp(-((r-.051)/.0035)**2)*.9,(.12,.075,.05),.85)
    dr=inn*np.exp(-(bx/(.013+.020*ss(.80,.67,z)*s.n(.03,26)))**2)*(by>-.02)*ss(.20,.60,s.n(.03,27)+.2); s.mix(dr*ss(.822,.80,z)*.35,(.45,.36,.22),.55); s.mix(flo*np.exp(-(bx/.020)**2-((by-.055)/.030)**2)*.75,(.35,.47,.40),.55)
    # splash: rust and lime under the flanges, kitchen grease creeping up, dirt in the cove
    for sg in(-1,1): s.mix(np.minimum(1,s.run((BX+sg*.1015,.262,.955),.014,.125,.005,30+sg,(0,-1,0),.05)*1.2)*q*.8,(.45,.26,.12),.6); s.mix(s.run((BX+sg*.1015+.006,.262,.955),.004,.10,.003,33+sg,(0,-1,0),.05)*q*.7,(.25,.14,.075),.7)
    for sg in(-1,1): s.mix(s.run((sg*.555,.262,1.100),.006,.20,.004,36+sg,(0,-1,0),.05)*q*.65,(.43,.26,.13),.65)
    s.mul(spl*(ss(.36,.90,s.n(.14,40,1.7,st=(1,1,.40)))*.75+ss(.20,.0,abs(x-BX)-.05)*ss(1.12,.86,z)*.25),(.80,.71,.54)); bk=ss(.185,.232,y+(s.n(.03,43)-.5)*.02); en=ss(.575,.612,abs(x)+(s.n(.03,44)-.5)*.02)*ss(-.02,.14,y); cov=q*(z>.815)*(abs(x)<.632)*np.maximum(bk,en)*ss(.866,.834,z+(s.n(.02,45)-.5)*.012); s.mix(cov*ss(.15,.80,s.n(.05,41))*.6,(.30,.245,.175),.8); s.mul(q*ss(.25,.75,s.crev)*.6,(.55,.46,.34))
    s.mul(q*ss(.828,.775,z)*(s.nz<.6)*(y<.2)*~inn*ss(.38,.90,s.n(.10,42,1.7,st=(1,1,.5)))*.6,(.80,.70,.54))
    s.chips([(-.31,-.298,.842,.015),(-.285,-.300,.828,.006),(.47,-.297,.843,.010),(.648,-.17,.842,.009),(-.63,-.283,.764,.012),(.07,-.300,.762,.008),(.36,-.130,.665,.010),(.16,.05,.666,.006),(-.647,.09,.93,.008),(.12,.276,1.199,.009),(-.09,-.10,.828,.007)],q,True,50)
    for i,(cx,cz,l) in enumerate(((-.31,.828,.055),(.47,.832,.045))): s.mix(s.run((cx,-.300,cz),.006,l,.002,55+i,(0,-1,0),.05)*q*.7,(.42,.24,.115),.7)
    q=s.on(2); s.set(q,(.215,.205,.19),.82); s.c*=1+q[:,None]*((s.n(.05,60)-.5)*.5)[:,None]; s.h+=q*(s.n(.0035,61,1.)-.5)*.0004; s.rust(q*ss(.52,.66,s.n(.07,62)+.25*np.exp(-(np.hypot(bx,by)/.10)**2)),63)
    q=s.on(3); s.nickel(q,70,.65); s.mix(q*ss(.58,.72,s.n(.018,71,1.6)+.14*s.crev)*.6,(.30,.40,.33),.8,.05); s.mix(q*(z<.67)*(z>.63)*ss(.35,.65,s.n(.015,72)),(.26,.165,.10),.75,.2)
    q=s.on(3)&(z<.6535)&(z>.62); s.mix(q*ss(.6535,.6500,z),(.018,.014,.011),.9,0.)
    q=s.on(4); s.set(q,(.255,.245,.235),.55,.35); s.c*=1+q[:,None]*((s.n(.04,73)-.5)*.5)[:,None]; s.mix(q*ss(.55,.70,s.n(.03,74)),(.40,.39,.37),.8,0.)      # lead trap, bloomed
    s.china(s.on(5),80); q=s.on(6); s.set(q,(.44,.37,.27),.62); s.c*=1+q[:,None]*((s.n(.008,81)-.5)*.7)[:,None]; cr=np.zeros(len(x),F32); i=np.nonzero(q)[0]; cr[i]=1-ss(.02,.10,s.cells(.009,82,i)); s.mul(cr*.7,(.30,.24,.18)); s.h-=cr*.0006
    q=s.on(7); s.coat(q,(.72,.70,.62),90,.38,.50,.045,((.13,.12,.11),),.00035); s.rust(q*ss(.10,.0,z)*ss(.35,.6,s.n(.02,91)),92); s.mix(q*(z<.047)*(z>.017),(.20,.13,.09),.8,.2)
# ==== the kitchen range ==============================================================================================================
LIDS=[(x,y) for y in(-.19,.045) for x in(-.235,.02,.275)]; SX=.1475
END=Matrix(((0,0,-1,0),(-1,0,0,0),(0,1,0,0),(0,0,0,1)))      # a drawing on the left end, seen from outside
def at(x,z,y,M=FRONT): return (T3((x,y,z))@M) if M is FRONT else T3((y,x,z))@M
def circ(c,r,n=48): return [(c[0]+r*math.cos(2*pi*i/n),c[1]+r*math.sin(2*pi*i/n)) for i in range(n)]
def rloop(w,h,r,n=6): return rrect(-w/2,w/2,-h/2,h/2,r,n,(1,1))
def hoop(p,x0,x1,y0,y1,r,prof,pid,nc=8,ns=(3,3),w=None,sharp=40): p.skin([[(a,b,z) for a,b in rrect(x0-d,x1+d,y0-d,y1+d,r+d,nc,ns)] for d,z in prof],pid,(False,False),True,sharp,w)
def door(p,M,w,h,pid,r=.012,t=.011,bead=.016,hinge=-1,sunk=True):      # a cast door: slab, raised border bead, two hinge knuckles
    p.plate([rloop(w,h,r,3)],(0,t),pid,.0025,M,1); p.plate([rloop(w-.012,h-.012,max(r-.004,.003),4),rloop(w-.012-bead*2,h-.012-bead*2,max(r-.006,.003),4)],(t-.001,t+.0055),pid,.0032,M,2)
    for sg in(-1,1) if hinge else ():
        z=sg*h*.32; q=M@V((hinge*(w/2+.006),z,t*.6)); d=(M.to_3x3()@V((0,1,0))); p.lathe([(0,-.019),(.0045,-.018),(.0065,-.014),(.0065,-.005),(.0058,-.0045),(.0058,.0045),(.0065,.005),(.0065,.014),(.0045,.018),(0,.019)],pid,q,10,d,w=.8); p.plate([rloop(.034,.020,.006,2)],(0,t+.004),pid,.0015,M@T3((hinge*(w/2-.012),z,0)),1,w=.8)
def latch(p,M,L=.082,pid=2):      # nickelled lift handle on a stud
    q=lambda x,y,z:M@V((x,y,z)); p.lathe([(0,0),(.015,0),(.015,.003),(.008,.006),(.007,.022),(.010,.026),(.010,.033),(0,.035)],pid,q(0,L*.42,0),14,M.to_3x3()@V((0,0,1)),.001,2)
    p.tube([q(0,L*.42,.030),q(0,L*.26,.036),q(0,0,.041),q(0,-L*.28,.037),q(0,-L*.50,.030)],.0085,pid,12,rfn=lambda t:(.62+.62*math.sin(pi*min(1,t*1.05))**1.3+.10*t,.55+.30*math.sin(pi*t)),up=M.to_3x3()@V((0,0,1)),rn=True)
def oven_art():
    c=Cv(.40,.34,.0008); t=c.text("ASHBY",.074,(0,-.012),"Rockwell.ttc",space=1.06); t=np.maximum(t,c.text("GRAND",.034,(0,-.068),"Rockwell.ttc",space=1.5)); t=np.maximum(t,c.text("HARROW STOVE WORKS",.0155,(0,-.106),"Rockwell.ttc",space=1.12)); t=np.maximum(t,c.text("TROY, N.Y.",.0125,(0,-.127),"Rockwell.ttc",space=1.15))
    for y in(-.036,-.058): pass
    o=Cv(.40,.34,.0008); o.scroll((.135,.105),.024,pi*.95,1.2,.0040,.0018,.002,.25,34); o.line([(.111,.107),(.100,.085),(.080,.074),(.055,.074)],.0038,.0008,.002); o.scroll((.150,.062),.017,pi*.5,1.1,.0032,.0014,.002,.3,30,-1); o.line([(.160,.130),(.171,.098),(.172,.040),(.166,-.02)],.0032,.0007,.002)
    o.scroll((.150,-.112),.018,-pi*.1,1.15,.0034,.0015,.002,.28,30,-1); o.line([(.166,-.10),(.172,-.06),(.170,-.035)],.0030,.0006,.002); o.line([(.140,-.130),(.110,-.142),(.070,-.140)],.0030,.0006,.002); o.fold(); return c,t,o
def closet_art():
    c=Cv(.40,.16,.0008); t=c.text("ASHBY",.050,(0,0),"Rockwell.ttc",space=1.15); o=Cv(.40,.16,.0008); o.scroll((.142,.010),.030,pi*.98,1.25,.0040,.0016,.002,.25,34); o.line([(.112,.012),(.126,-.030),(.160,-.046),(.176,-.040)],.0036,.0007,.002); o.scroll((.160,-.024),.014,pi*.6,1.1,.0028,.0012,.002,.3,26,-1); o.line([(.150,.042),(.170,.040),(.178,.014)],.0030,.0006,.002); return c,t,o.fold()
@S("stove",2048)
def build_stove():
    p=P("cookstove"); X0,X1,Y0,Y1=-.40,.60,-.36,.315
    # top: plate with six rings cut out, lids lying flush in them, a nickel band round the edge
    out=rrect(X0+.004,X1-.004,Y0+.004,Y1-.002,.05,10,(1,1)); p.plate([out]+[circ(c,.1046) for c in LIDS],(.842,.858),3,.0014,None,2,w=1.1)
    hoop(p,X0,X1,Y0,Y1,.055,[(-.003,.8585),(.001,.8605),(.0065,.8575),(.0085,.850),(.0065,.841),(.0015,.8365),(-.006,.8365)],2,10,(3,3))
    p.box((.11,-.02,.812),(.90,.60,.018),5,0,w=.5)
    for i,c in enumerate(LIDS):
        M=T3((c[0],c[1],.858)) if i!=0 else T3((c[0]+.030,c[1]+.022,.8655))@RX(.045)@RY(-.055); p.skin([[(r*math.cos(2*pi*k/48),r*math.sin(2*pi*k/48),z) for k in range(48)] for r,z in((.02,0),(.090,0),(.1008,0),(.1024,-.0014),(.1024,-.0070))],3,(True,False),True,50,1.15,M)
    p.plate([rrect(.418,.588,-.300,.262,.02,6,(1,1))],(.8575,.8655),3,.002,None,2); p.lathe([(0,.0),(.011,0),(.011,.004),(.006,.008),(.006,.014),(.014,.020),(.015,.026),(.010,.031),(0,.032)],2,(.503,-.235,.8652),22,(0,0,1),.001,2)      # reservoir cover
    # lifter with its coiled grip, left lying on the cover
    L0=V((.472,-.10,.8715)); L1=V((.520,.115,.8712)); d=(L1-L0).normalized(); sd=V((-d.y,d.x,0)); p.tube([L0-d*.012+V((0,0,-.002)),L0,L0+d*.03,L1],.0042,3,10,w=.9,rn=True); p.tube([L0.lerp(L1,.42+.58*k/64)+(sd*math.cos(k*.98)+V((0,0,1))*math.sin(k*.98))*.0068 for k in range(65)],.0016,2,5,w=.8)
    # body
    p.box((.11,-.02,.571),(.90,.565,.545),1,.008); hoop(p,-.34,.56,-.3025,.2625,.008,[(.0,.318),(.010,.314),(.013,.304),(.009,.294),(.002,.290)],1,3,(2,2)); hoop(p,-.34,.56,-.3025,.2625,.008,[(.0,.838),(.012,.835),(.012,.826),(.005,.818),(.0,.812)],1,3,(2,2))
    p.plate([rloop(.2775,.492,.006)],(0,.008),1,.002,at(-.2000,.564,-.3015),1); p.plate([rloop(.6095,.492,.006)],(0,.008),1,.002,at(.2455,.564,-.3015),1)
    F=-.309; door(p,at(-.208,.722,F),.206,.128,1,hinge=1); door(p,at(-.208,.560,F),.206,.150,1,hinge=1); latch(p,at(-.284,.722,F-.016),.070); latch(p,at(-.284,.560,F-.016),.070)
    p.plate([rloop(.206,.092,.010)]+[[(a+x,b) for a,b in rloop(.014,.046,.0069,4)] for x in(-.066,-.033,0,.033,.066)],(0,.009),1,.0012,at(-.208,.400,F),2); p.box((-.208,F+.001,.400),(.19,.003,.07),5,0); p.box((-.200,F-.0095,.400),(.150,.003,.018),2,.0012); p.lathe([(0,0),(.005,0),(.005,.007),(.009,.010),(.009,.015),(0,.017)],2,(-.128,F-.0105,.400),16,(0,-1,0),.0008,1)
    door(p,at(.248,.582,F),.470,.400,1,.016,.012,.018,hinge=1); latch(p,at(.040,.600,F-.016),.095)
    p.lathe([(.0,.004),(.0305,.004),(.0325,.010),(.0365,.0125),(.0405,.009),(.0415,.0)],2,(.262,F-.012,.695),44,(0,-1,0),.0012,2); p.lathe([(0,.0050),(.031,.0050)],6,(.262,F-.012,.695),32,(0,-1,0),w=1.3); p.tube([(.262,F-.0178,.695),(.244,F-.0178,.711)],.0011,5,5)      # oven dial
    # base: a bell-shaped skirt that sinks into four cabriole legs
    out=rrect(-.335,.555,-.2975,.2575,.05,6,(26,16)); cn=[(-.335,-.2975),(.555,-.2975),(.555,.2575),(-.335,.2575)]
    def skirt():
        R=[]
        for t,th in[(i/8,0) for i in range(9)]+[(1-i/4,1) for i in range(5)]:
            r=[]
            for x,y in out:
                k=1-float(ss(.03,.27,min(math.dist((x,y),c) for c in cn))); zl=.178-.090*k; o=-.016*math.sin(pi*t*.9)+.060*t**2.2*(.55+.45*k)-.016*th; cx=min(max(x,-.285),.505); cy=min(max(y,-.2475),.2075); nn=V((x-cx,y-cy,0)).normalized(); r.append((x+nn.x*o,y+nn.y*o,.302-(.302-zl)*t))
            R.append(r)
        p.skin(R,1,sharp=60,loop=True)
    def leg(sx,sy,x,y): w=lambda o,z:(x+sx*o*.72,y+sy*o*.72,z); return lambda:(p.tube(rnd([w(-.034,.235),w(.012,.170),w(.046,.105),w(.034,.058),w(.048,.020),w(.076,.011)],.05,4),.024,1,16,rfn=lambda t:(.55+.85*float(ss(0,.24,t)))-.85*float(ss(.24,.72,t))+.36*float(ss(.72,1,t)),rn=True),p.lathe([(.0,0),(.021,0),(.0245,.005),(.019,.012),(0,.016)],1,w(.060,0),20))
    p.cast([skirt]+[leg(*a) for a in((-1,-1,-.335,-.2975),(1,-1,.555,-.2975),(1,1,.555,.2575),(-1,1,-.335,.2575))],1,.0052,3,3400)
    p.tube(rnd([(.005,-.335,.268),(.005,-.372,.268),(.505,-.372,.268),(.505,-.335,.268)],.022,5),.0095,2,14)      # kicker rail
    for x in(.005,.505): p.lathe([(.016,0),(.016,.004),(.0105,.010)],2,(x,-.325,.268),18,(0,-1,0),.001,1)
    # hearth and ash door on the firebox end
    h=rrect(-.590,-.33,-.215,.135,.045,8,(1,1)); p.plate([h],(.376,.390),3,.003,None,2); hoop(p,-.5905,-.33,-.2155,.1355,.045,[(-.002,.3915),(.002,.3935),(.0075,.389),(.0075,.379),(.002,.374),(-.005,.374)],2,8,(2,2))
    c=Cv(.26,.17,.001); c.line([(-.125,.075),(.10,.075)],.0065); c.line([(-.12,.075),(-.12,-.07)],.0075); c.scroll((-.035,.010),.052,pi*.6,1.25,.0065,.0045,.004,.28,36,-1); c.line([(-.115,-.05),(-.075,-.035),(-.03,-.045)],.006,.004,.006)
    for y in(-.15,.07): p.plate(c.loops(.0009),(-.005,.005),1,.0018,T3((-.465,y,.290))@RZ(pi)@RX(pi/2),1,w=.7)
    door(p,at(-.04,.500,-.340,END),.260,.180,1,hinge=1); latch(p,at(.055,.500,-.356,END),.075); door(p,at(-.02,.715,-.340,END),.330,.180,1,hinge=1)
    for y in(-.12,-.06,0,.06): p.lathe([(0,0),(.0075,0),(.0075,.001)],5,(-.3575,y,.452),16,(-1,0,0),w=.7)
    # high shelf: sheet back, two scrolled brackets, a closet with two drop doors, a scrolled crest
    p.box((.10,.1565,1.108),(.870,.003,.500),7,.0008)
    c=Cv(.24,.26,.001); c.line([(-.105,-.125),(-.105,.12),(.105,.12)],.0085,k=.004); c.scroll((-.0235,.030),.080,pi*.98,1.35,.0085,.0050,.006,.22,48,-1); c.scroll((-.0695,-.072),.034,pi*.98,1.2,.0065,.0040,.005,.28,34); c.line([(.030,.085),(.066,.098),(.098,.118)],.0075,.0075,.008)
    for x in(-.322,.522): p.plate(c.loops(.0009),(-.006,.006),1,.002,T3((x,.045,1.235))@END,1); p.box((x,.148,.985),(.030,.012,.245),1,.003)
    p.box((.10,.0275,1.482),(.930,.255,.244),1,.006); hoop(p,-.365,.565,-.10,.155,.012,[(.0,1.598),(.012,1.602),(.017,1.609),(.012,1.617),(.0,1.620),(-.05,1.620),(-.12,1.620)],2,5,(3,2)); hoop(p,-.365,.565,-.10,.155,.012,[(-.12,1.360),(.004,1.360),(.012,1.365),(.012,1.374),(.004,1.379),(.0,1.380)],2,5,(3,2)); p.box((.10,.0275,1.6185),(.86,.20,.005),1,.001)
    for x in(-.128,.328): door(p,at(x,1.489,-.1005),.440,.200,1,.012,.010,.012,hinge=0); p.lathe([(0,0),(.012,0),(.012,.003),(.006,.007),(.006,.014),(.0125,.020),(.0125,.026),(0,.031)],2,(x,-.111,1.572),20,(0,-1,0),.001,2)
    c=Cv(.80,.16,.001); c.line([(0,.030),(.10,.022),(.20,-.02),(.38,-.058)],.013,.009); c.line([(0,-.062),(.385,-.062)],.010); c.scroll((.075,-.012),.040,pi*.5,1.25,.0065,.0045,.005,.25,40); c.scroll((.180,-.028),.028,pi*.45,1.2,.0055,.0040,.005,.28,34); c.disc((0,.052),.024,.012); c.line([(0,-.06),(0,.03)],.007,k=.006); c.line([(.275,-.06),(.275,-.03)],.006,k=.006); c.fold(); p.plate(c.loops(.0009),(-.004,.004),1,.0018,at(.10,1.690,.120),1)
    # smoke pipe: collar, lapped lengths, damper key, gored elbow into the wall
    py=.236
    for z0,z1,r in((.86,1.44,.0765),(1.41,2.02,.0755),(1.99,2.365,.0765)): p.lathe([(r-.001,z0),(r,z0),(r,z0+.030),(r+.0022,z0+.034),(r,z0+.038),(r,z1),(r-.0008,z1)],4,(SX,py,0),40,w=.8)
    a=[(SX,py+.097-.097*math.cos(t),2.365+.097*math.sin(t)) for t in np.linspace(0,pi/2,6)]; p.tube(a+[(SX,.352,2.462)],.0772,4,40,cap=False,sharp=12,w=.8)
    for q,t in zip(a,np.linspace(0,pi/2,6)): p.lathe([(.0770,-.0030),(.0795,0),(.0770,.0030)],4,q,32,(0,math.sin(t),math.cos(t)),w=.5)
    p.lathe([(.078,.0),(.080,.006),(.098,.008),(.112,.004),(.114,0)],2,(SX,.3495,2.462),48,(0,-1,0),.0012,2)
    p.tube([(SX,py-.105,1.90),(SX,py+.095,1.90)],.0032,3,8); p.tube([(SX+.011*math.cos(k*.42)*(1-k/60)+.012*(k/34),py-.108-.0018*k,1.90+.016*math.sin(k*.42)) for k in range(34)],.0022,2,6,w=.8); p.lathe([(0,0),(.016,0),(.016,.002),(0,.003)],3,(SX,py-.0785,1.90),18,(0,-1,0))
    return [p.done(.351,0.)]
@S("stove",2048)
def paint_stove(s):
    a1=s.on(1); F=-.309; s.blacked(a1,1); x,y,z=s.x,s.y,s.z; topq=s.on(3)
    c,t,o=oven_art(); q=a1&(s.ny<-.6)&(y>-.330)&(y<-.31)&(x>.02)&(x<.475)&(z>.40)&(z<.77); T=s.decal(t,c,(.248,F-.012,.572),(1,0,0),(0,0,1),q); O=s.decal(o.dome(.0024,.0032),o,(.248,F-.012,.572),(1,0,0),(0,0,1),q); hole=ss(.040,.046,np.hypot(x-.262,z-.695)); O*=hole; s.h+=T*.0024+O
    s.mix((T*.8+ss(.0010,.0022,O)*.6)*ss(.30,.58,s.n(.05,5)),(.315,.305,.29),.33)
    c,t,o=closet_art()
    for cx in(-.128,.328): q=a1&(s.ny<-.6)&(y<-.10)&(abs(x-cx)<.20)&(z>1.38); T=s.decal(t,c,(cx,-.1105,1.478),(1,0,0),(0,0,1),q); O=s.decal(o.dome(.0022,.0030),o,(cx,-.1105,1.478),(1,0,0),(0,0,1),q); s.h+=T*.0022+O; s.mix((T*.8+ss(.001,.002,O)*.6)*ss(.30,.58,s.n(.05,6)),(.315,.305,.29),.33)
    # top: burnt grey round the fire end, seams between the plates, keyholes in the lids, rust where the kettle dripped
    s.set(topq,(.225,.215,.205),.62); a=s.n(.12,10); b=s.n(.004,11,1.); s.c*=1+topq[:,None]*((a-.5)*.7+(b-.5)*.2)[:,None]; s.r+=topq*(a-.5)*.25; s.h+=topq*(b-.5)*.00018; tp=topq&(s.nz>.6)&(z>.84)
    for i,(cx,cy) in enumerate(LIDS):
        if i==0: cx+=.030; cy+=.022
        r=np.hypot(x-cx,y-cy); heat=1-abs(cx+.10)*1.2; ld=tp*(r<.1026)*((z>.862) if i==0 else (z>.8566)); s.mix(tp*np.exp(-((r-.098)/.030)**2)*(.30+.25*heat)*ss(.2,.9,s.n(.05,12+i)),(.34,.32,.30),.72); s.h+=ld*(-.0007*np.exp(-((r-.078)/.0022)**2)+.0004*ss(.080,.077,r))
        an=[.7,2.2,-.6,1.2,3.6,-1.9][i]; u=(x-cx)*math.cos(an)+(y-cy)*math.sin(an); v=-(x-cx)*math.sin(an)+(y-cy)*math.cos(an); k=np.minimum(np.hypot(u-.060,v)-.0075,np.maximum(abs(v)-.0040,np.maximum(u-.082,.060-u))); w=ld*(1-ss(-.0006,.0006,k)); s.mix(w,(.02,.018,.016),.9,0.); s.h-=w*.0035; s.ao*=1-.75*w
    s.mix(tp*ss(.10,-.25,x)*ss(.42,.85,s.n(.09,20))*.4,(.34,.30,.265),.8); s.rust(tp*ss(.57,.72,s.n(.075,21)*.72+s.n(.012,22,1.5)*.28+.05*(np.hypot(x-SX,y-.2)<.17))*.8,23,.85); g=tp*ss(.50,.85,s.n(.05,24)); s.mix(g*.6,(.055,.045,.036),.30)      # burnt-on fat
    hq=topq&(z<.40)&(z>.36); s.mix(hq*ss(.3,.8,s.n(.05,25))*ss(-.60,-.36,x)*.8,(.50,.48,.45),.95,0.,.0004); s.rust(hq*ss(.52,.6,s.n(.04,26))*.8,27)
    # soot above the doors, ash at the draught, rust creeping up from the floor and along the bottom of every door
    for cx,cz,w_,h_ in((-.208,.722,.206,.128),(-.208,.560,.206,.150),(.248,.582,.47,.40)):
        dz=z-(cz+h_/2); s.mix(a1*(s.ny<-.3)*(y<-.29)*(abs(x-cx)<w_*.55)*ss(-.004,.003,dz)*np.exp(-np.maximum(dz,0)/.028)*.75,(.045,.042,.040),.9); s.rust(a1*(y<-.300)*(abs(x-cx)<w_*.5)*np.exp(-((z-(cz-h_/2+.004))/.010)**2)*ss(.42,.6,s.n(.04,30))*.8,31)
    s.mix(a1*(np.hypot((x+.208)/1.3,z-.372)<.07)*(y<-.29)*ss(.30,.85,s.n(.03,32))*.85,(.40,.385,.36),.95)
    s.rust(a1*ss(.55,.68,s.n(.07,33)*.56+s.n(.012,34,1.6)*.22+.32*ss(.30,.02,z)+.12*s.crev),35); s.rust(a1*(z>1.36)*ss(.62,.70,s.n(.08,36)*.75+s.n(.012,37,1.6)*.25),38)
    for i in range(5): s.rust(s.run((-.30+i*.19+.02*(i%2),-.112,1.42-.01*(i%3)),.008,.05,.003,60+i,depth=.03)*a1*.5,61)
    q=s.on(2); s.nickel(q,40,.35); s.mul(q*(z>.35)*ss(.55,.7,s.n(.04,45))*.35,(.60,.52,.42)); s.rust(q*ss(.62,.70,s.n(.03,46)*.7+s.n(.007,47,1.5)*.3+.05*(z<.4)),48)
    q=s.on(4); g=s.n(.14,50); s.set(q,(.145,.145,.150),.46,.25); s.c*=1+q[:,None]*((g-.5)*.6)[:,None]; s.mix(q*ss(.48,.66,s.n(.10,51,st=(1,1,.5)))*.55,(.235,.225,.215),.62,.1); se=q*np.exp(-((np.arctan2(x-SX,-(y-.235))-1.9)*.077/.0035)**2)*(z<2.36); s.h+=se*.0012; s.mul(se*.4,(.6,.55,.5))
    s.rust(q*ss(.50,.62,s.n(.06,52)*.7+s.n(.012,53,1.6)*.2+.16*np.exp(-((z-1.44)/.05)**2)+.16*np.exp(-((z-2.02)/.05)**2)+.20*ss(2.30,2.45,z)),54); rr=sum(np.exp(-((x-SX-dx)/.010)**2)*(y<.24)*ss(1.6,2.3,z)*k for dx,k in((-.03,.8),(.02,1.),(.05,.6))); s.rust(q*rr*ss(.35,.6,s.n(.05,55,st=(1,1,.2)))*.7,56)      # creosote and rain came down the pipe
    q=s.on(7); s.blacked(q,60,(.16,.156,.150),.55,.6); s.h+=q*.0018*np.exp(-((np.maximum(abs(x-.10)/.435,abs(z-1.108)/.250)-.90)/.014)**2); s.mix(q*ss(.35,.9,s.n(.10,62))*.6,(.075,.066,.058),.34); s.rust(q*ss(.64,.78,s.n(.08,63)*.7+s.n(.012,64,1.6)*.3+.16*ss(1.02,.87,z)),65,.8)
    q=s.on(5); s.set(q,(.028,.025,.022),.95); q=s.on(6); s.set(q,(.70,.655,.53),.35); an=np.arctan2(z-.695,x-.262); r=np.hypot(z-.695,x-.262); tk=(abs(((an/(pi/12))%1)-.5)>.42)*(r>.0205)*(r<.0265); s.mix(q*tk*1.,(.07,.06,.05)); s.mix(q*np.exp(-((r-.0275)/.0006)**2),(.07,.06,.05)); s.mix(q*ss(.4,.7,s.n(.02,70))*.6,(.42,.32,.19),.6)
    cv=Cv(.07,.07,.0003); t=cv.text("OVEN",.0075,(0,-.012),"Rockwell.ttc"); s.mix(s.decal(t,cv,(.262,F-.0165,.695),(1,0,0),(0,0,1),q),(.07,.06,.05))
# ==== the bath =======================================================================================================================
def cr(P_,t):      # smooth curve through rows of numbers; t from 0 to 1
    P_=np.asarray(P_,float); f=np.clip(t,0,1)*(len(P_)-1); i=min(int(f),len(P_)-2); u=f-i; a,b,c,d=P_[max(i-1,0)],P_[i],P_[i+1],P_[min(i+2,len(P_)-1)]; return .5*((2*b)+(c-a)*u+(2*a-5*b+4*c-d)*u*u+(3*b-a-3*c+d)*u**3)
def plan(xl,xr,hw,rc,z):      # round foot end, straight sides, squarish tap end
    o=[]; arc=lambda cx,cy,r,a,b,n:[(cx+r*math.cos(a+(b-a)*i/n),cy+r*math.sin(a+(b-a)*i/n)) for i in range(n)]; rc=min(rc,hw-.001)
    o+=arc(xr-rc,-hw+rc,rc,-pi/2,0,10); o+=[(xr,-hw+rc+(2*hw-2*rc)*i/6) for i in range(6)]; o+=arc(xr-rc,hw-rc,rc,0,pi/2,10); L=xr-rc-xl-hw; o+=[(xr-rc-L*i/14,hw) for i in range(14)]; o+=arc(xl+hw,0,hw,pi/2,3*pi/2,36); o+=[(xl+hw+L*i/14,-hw) for i in range(14)]
    return [(x,y,z) for x,y in o]
TUB=[(.573,-.750,.705,.318,.165),(.50,-.722,.702,.314,.165),(.40,-.668,.696,.305,.162),(.32,-.600,.688,.290,.155),(.26,-.520,.676,.268,.145),(.222,-.440,.655,.238,.125),(.200,-.360,.625,.200,.10),(.191,-.270,.570,.150,.08)]
def cross(p,c,d,L,turn,hub=2,arm=5,n=4,r=.0065):      # four-armed tap handle: china arms on a metal hub
    M=T3(V(c))@along(d)@RZ(turn); p.lathe([(0,-.010),(.0095,-.010),(.0115,-.006),(.0115,.006),(.0085,.011),(0,.012)],hub,c,18,d,.001,1); p.lathe([(0,0),(.0088,0),(.0088,.002),(.006,.0045),(0,.0055)],arm,V(c)+V(d).normalized()*.0115,16,d)
    for i in range(n): a=2*pi*i/n; e=(M.to_3x3()@V((math.cos(a),math.sin(a),0))); p.lathe([(0,.007),(r*.72,.008),(r*.66,.012),(r*.8,L*.45),(r*1.12,L*.80),(r*1.0,L*.94),(r*.55,L),(0,L*1.01)],arm,c,9,e)
@S("tub",2048)
def build_tub():
    p=P("clawfoot_tub"); N=14; rows=[cr(TUB,i/N) for i in range(N+1)]; fl=lambda r:[(x,y,z-.009*float(ss(-.5,.55,x))*float(ss(.26,.19,z))) for x,y,z in r]
    ring=lambda q,d,dz:plan(q[1]-d,q[2]+d,q[3]+d,q[4]+d,q[0]+dz); R=[]
    for i in range(13): a=math.radians(-132+312*i/12); R.append(ring(rows[0],.027+.027*math.cos(a),.027*math.sin(a)))      # the roll rim, curled right under
    R+=[fl(ring(q,0,0)) for q in rows[1:]]; c=rows[-1]; cx=.18
    for k in(.72,.42,.15): R.append(fl([(cx+(x-cx)*(.35+.65*k),y*k,z-.0012*(1-k)) for x,y,z in ring(c,0,0)]))
    p.skin(R,1,(False,True),True,60,1.0,face=1)
    p.skin([fl(ring(rows[0],.0165,-.022))]+[fl(ring(q,.009+.003*(i==0),-.007*i/N)) for i,q in enumerate(rows[1:])]+[fl([(cx+(x-cx)*.75,y*.7,z-.008) for x,y,z in ring(c,0,0)])],2,(False,True),True,60,.72,face=-1)
    # claw feet: ball, four toes and a spur, S-shaped ankle, shield against the shell; sculpted once, melted into one casting
    def foot(sx,sy,x0):
        o=V((sx*.30,sy*.954,0)).normalized(); t=V((-o.y,o.x,0))*sx*sy; b=V((x0,sy*.226,0)); q=lambda u,v,z:b+o*u+t*v+V((0,0,z)); parts=[]
        parts.append(lambda:p.lathe([(0,-.0285),(.012,-.0285),(.0205,-.0215),(.0275,-.009),(.029,.002),(.0255,.014),(.017,.0235),(0,.029)],4,q(.036,0,.0295),28))
        def toe(an,L,r):
            c_=(.036,0,.031); P_=[]
            for e in(78,55,28,2,-26,-50): R_=.0335 if e>0 else .0325; P_.append(q(c_[0]+R_*math.cos(math.radians(e))*math.cos(an)*L,R_*math.cos(math.radians(e))*math.sin(an)*1.12,c_[2]+R_*math.sin(math.radians(e))))
            return lambda:p.tube(P_,r,4,10,rfn=lambda f:(.95+.35*math.exp(-((f-.38)/.12)**2)+.22*math.exp(-((f-.68)/.10)**2)-.72*max(0,(f-.72)/.28)**1.3),rn=True)
        for an in(-.98,-.34,.34,.98): parts.append(toe(an,1.0,.0082))
        parts.append(toe(pi,.9,.0080))
        parts.append(lambda:p.tube([q(.034,0,.052),q(.030,0,.074),q(.016,0,.100),q(.004,0,.130),q(.010,0,.168),q(.036,0,.206),q(.062,0,.240)],.0165,4,16,rfn=lambda f:(1.28-.62*math.sin(pi*min(1,f*1.05))+.75*max(0,f-.6)*1.6,1.15-.45*math.sin(pi*f)),rn=True))
        def shield():      # follows the belly of the shell, so it lies tight against it
            rg=[]; zs=[fl([(x0,0,r_[0]-.007*i/N)])[0][2] for i,r_ in enumerate(rows)][::-1]; hs=lambda z:float(np.interp(z,zs,[r_[3] for r_ in rows[::-1]]))+.009
            for f in np.linspace(0,1,13): z=.196+.118*f; w=.010+.042*math.sin(pi*min(1,.12+f*.84))**.65+.006*math.exp(-((f-.62)/.10)**2); y=hs(z)+.0005; rg.append([(x0+w*math.cos(t),sy*(y+max(-.003,(.0085+.006*(1-f))*math.sin(t))),z) for t in np.linspace(0,2*pi,24,endpoint=False)])
            p.skin(rg,4)
        parts.append(shield)
        for sg in(-1,1): parts.append(lambda sg=sg:p.tube([q(.016,sg*.012,.172),q(.038,sg*.028,.200),q(.058,sg*.040,.232),q(.068,sg*.034,.258),q(.066,sg*.023,.248)],.0070,4,8,rfn=lambda f:1.15-.4*f,rn=True))
        p.cast(parts,4,.0020,2,1800,1.15)
    p.g=1; foot(1,-1,.475); p.g=2; foot(-1,-1,-.25); p.g=0
    p.rep(2,RZ(pi)@T3((-.225,0,0))); p.rep(1,RZ(pi)@T3((-.225,0,0)))
    # waste, overflow, chain and plug
    wz=.1815; p.lathe([(.0365,-.002),(.036,.0014),(.031,.0024),(.0215,.0012),(.0195,-.003)],3,(.535,0,wz),36,(0,0,1),.0008,1); p.lathe([(.0195,-.003),(.019,-.03),(0,-.03)],6,(.535,0,wz),20,w=.4)
    for a in(0,pi/2): p.box((.535,0,wz-.0025),(.040,.0034,.003),3,.0008,RZ(a+.4).to_3x3())
    ox=.6965; p.lathe([(0,.0015),(.010,.0015),(.031,.0015),(.0345,.004),(.0365,.003),(.037,-.003)],3,(ox,0,.415),40,(-1,0,.05),.0008,1); p.lathe([(0,.0055),(.005,.0055),(.006,.003)],3,(ox,0,.415),14,(-1,0,.05))
    ov=rnd([(.709,0,.415),(.768,0,.415),(.768,0,.062)],.035,5); p.tube(ov,.0195,3,18,cap=False,w=.6); p.tube(rnd([(.535,0,.176),(.535,0,.062),(.768,0,.062)],.03,5),.0195,3,18,cap=False,w=.5); p.lathe([(.026,-.024),(.026,.024),(.021,.03)],3,(.768,0,.062),20,w=.6); p.pipe((.768,0,.06),(.768,0,0),.0205,3,18,1,.6); p.bolt((.535,0,.150),(0,0,1),.060,.016,3,"hex",w=.6); p.bolt((.716,0,.415),(1,0,0),.056,.012,3,"hex",w=.6)
    p.lathe([(.046,0),(.046,.003),(.036,.010),(.0215,.014)],3,(.768,0,0),30,(0,0,1),.0012,1,w=.8)
    ch=rnd([(.692,.004,.400),(.688,.010,.33),(.678,.022,.225),(.640,.040,.1845),(.575,.062,.1845),(.520,.050,.1845),(.482,.066,.186),(.462,.072,.197)],.03,5); K=[]
    L=0; pts=[ch[0]]
    for a,b in zip(ch,ch[1:]): L+=(b-a).length; pts.append(b)
    p.tube(pts,.0016,3,5,w=.8); s_=0; d=0
    for a,b in zip(pts,pts[1:]):
        l=(b-a).length
        while d<l: c=a.lerp(b,d/l); p.lathe([(0,-.0024),(.0024,0),(0,.0024)],3,c,5,(b-a),w=.5); d+=.0088
        d-=l
    p.lathe([(0,0),(.0165,0),(.0195,.003),(.0225,.014),(.0215,.0165),(.008,.017),(.006,.019),(0,.020)],6,(.452,.078,.1835),24,(.25,.18,.95),.001,1)
    # bath cock through the steep end, supplies outside
    for sg in(-1,1):
        y=sg*.043; p.lathe([(.0,-.030),(.009,-.029),(.0145,-.024),(.0155,-.010),(.0155,.010),(.013,.014),(.013,.018),(.0165,.020),(.0165,.030),(.011,.036),(.0062,.037),(.0062,.052)],3,(.652,y,.498),24,(0,0,1),.001,1); cross(p,(.652,y,.560),(0,0,1),.034,.35 if sg>0 else .9,3,5)
        p.tube([(.652,y,.498),(.700,y,.498)],.0095,3,14,cap=False); p.bolt((.690,y,.498),(1,0,0),.030,.010,3,"hex"); p.lathe([(.024,.0),(.024,.002),(.017,.005)],3,(.7015,y,.498),24,(-1,0,0),.0006,1)
        p.bolt((.712,y,.498),(1,0,0),.032,.012,3,"hex",w=.7); p.tube(rnd([(.722,y,.498),(.812,y,.498),(.812,y,.42)],.028,6),.0105,3,14,cap=False,w=.8); p.pipe((.812,y,.42),(.812,y,0),.0105,3,14,1,.8); p.lathe([(.030,0),(.030,.002),(.026,.008),(.014,.013),(.0115,.018)],3,(.812,y,0),28,(0,0,1),.001,1); p.lathe([(.0105,-.013),(.0145,-.012),(.0145,.012),(.0105,.013)],3,(.812,y,.30),18,(0,0,1),.001,1,w=.8)
    p.tube([(.652,-.043,.498),(.652,.043,.498)],.0095,3,14,cap=False); p.lathe([(.0,.016),(.013,.014),(.0155,.006),(.0155,-.010),(.0,-.014)],3,(.652,0,.498),20,(0,0,1),.001,1)
    p.tube(rnd([(.652,0,.498),(.600,0,.498),(.588,0,.448)],.026,7),.0115,3,16,cap=False); p.lathe([(.0115,0),(.0145,.001),(.0145,.010),(.012,.0115),(.0095,.0115),(.0095,.002)],3,(.5905,0,.459),18,(-.23,0,-1),.0006,1); p.lathe([(.0095,.004),(0,.004)],6,(.5905,0,.459),12,(-.23,0,-1),w=.5)
    r=random.Random(4)      # plaster that has come down off the ceiling
    for i in range(34):
        s=r.choice((.004,.006,.006,.009,.013,.019)); x=.10+r.gauss(-.05,.19); y=r.gauss(.01,.055); bm=bmesh.new(); bmesh.ops.create_icosphere(bm,subdivisions=1,radius=s)
        for v in bm.verts: v.co*=r.uniform(.65,1.15); v.co.z*=.42
        if abs(y)<.12 and -.26<x<.50: p.add(bm,7,0,2,25,M=T3((x,y,.1905-.009*float(ss(-.5,.55,x))+s*.26))@RZ(r.random()*6)@RX(r.uniform(-.3,.3)),w=.8)
    return [p.done(None,0.)]
@S("tub",2048)
def paint_tub(s):
    x,y,z=s.x,s.y,s.z; q=s.on(1); s.enamel(q,1); ins=q&((s.nz>-.2)&((s.nx*(x-.0)+s.ny*y)<0)|(z<.30)); flo=ss(.245,.20,z)*ins
    a=s.n(.18,5); b=s.n(.03,6); s.r+=ins*(ss(.42,.36,z)*.18+flo*.30+(b-.5)*.12); s.mul(ins*ss(.44,.36,z)*(.35+.5*a),(.90,.86,.76)); s.h+=flo*(s.n(.0035,7,1.)-.5)*.00010
    for zt,w,k in((.402,.0045,.85),(.392,.012,.45),(.345,.004,.35)):      # the water line: soap and dirt, drawn by years of baths
        d=z-(zt+(s.n(.22,8)-.5)*.010+(s.n(.02,9)-.5)*.004); s.mix(ins*np.exp(-(d/w)**2)*k*ss(-.15,.60,s.n(.06,10)),(.42,.365,.27),.62)
    s.mix(ins*ss(.395,.375,z)*ss(.50,.72,s.n(.07,11,st=(1,1,.35)))*.32,(.55,.49,.38),.5)
    dx,dy=x-.535,y; r=np.hypot(dx,dy); fan=flo*np.exp(-(np.maximum(-dx,0)/.17)**2-(np.maximum(dx,0)/.08)**2-(dy/(.030+.20*np.maximum(-dx,0)))**2); s.mix(fan*(.45+.75*s.n(.03,12)),(.40,.225,.105),.62); s.mix(flo*np.exp(-((r-.040)/.012)**2)*.85,(.20,.12,.07),.75)
    s.mix(flo*np.exp(-((x-.585)/.028)**2-(y/.022)**2)*ss(.25,.6,s.n(.02,13)),(.33,.42,.35),.6)      # green under the dripping spout
    for sg in(-1,1): s.mix(np.minimum(1,s.run((.70,sg*.043,.482),.011,.30,.004,20+sg,(-1,0,0),.03)*1.3)*q,(.42,.235,.105),.55); s.mix(s.run((.70,sg*.043+.004,.480),.004,.24,.004,24+sg,(-1,0,0),.03)*q*.8,(.24,.13,.07),.7)
    s.mix(s.run((.697,0,.385),.009,.17,.004,27,(-1,0,0),.03)*q*.8,(.40,.26,.14),.55)
    sl=flo*ss(.44,.70,s.n(.13,14)+.25*np.exp(-((x-.2)/.3)**2)-.2*ss(.05,.14,abs(y))); s.mix(sl*.62,(.36,.315,.245),.95,0.,.0003)      # silt left when the last water dried
    s.chips([(-.803,.05,.575,.011),(-.70,-.292,.586,.0085),(.10,-.372,.580,.014),(.128,-.372,.572,.006),(.752,.17,.578,.010),(.60,.362,.590,.007),(-.32,.371,.576,.009),(.30,.02,.187,.008),(-.12,-.05,.190,.005)],q,True,30)
    q=s.on(2); g=s.coat(q,(.565,.545,.470),40,.62,.60,.085,((.12,.115,.105),),.00040); s.h+=q*(s.n(.0045,41,1.3)-.5)*.00035; s.mul(q*ss(.4,.75,s.n(.2,42))*.4,(.80,.74,.62)); lo=q*(1-g)*ss(.30,.19,z)*ss(.45,.6,s.n(.05,43)); s.rust(lo*.8,44)
    for i,(cx,cy) in enumerate(((.10,-.33),(-.45,-.32),(.42,-.33),(-.15,.33))): s.mix(s.run((cx,cy,.548),.010,.22,.006,50+i,(0,math.copysign(1,cy),0),.06)*q*.8,(.33,.19,.10),.8)
    q=s.on(3); s.nickel(q,60,.75); s.mix(q*ss(.56,.70,s.n(.018,61,1.6)+.12*s.crev)*.65,(.29,.37,.30),.8,.05); s.rust(q*(z<.03)*ss(.35,.55,s.n(.02,62))*.7,63)
    q=s.on(4); s.blacked(q,70,(.13,.125,.118),.55); s.rust(q*ss(.50,.62,s.n(.035,71)*.65+s.n(.008,72,1.5)*.25+.22*ss(.05,.0,z)+.10*s.crev),73); s.mix(q*s.edge*ss(.4,.6,s.n(.03,74))*.6,(.34,.32,.29),.40)
    s.china(s.on(5),80); q=s.on(6); s.set(q,(.045,.040,.036),.75); q=s.on(7); s.set(q,(.60,.575,.52),.95); s.c*=1+q[:,None]*((s.n(.02,81)-.5)*.6)[:,None]

# ---- run ----------------------------------------------------------------------------------------------------------------------------
def make(name):
    e=SETS[name]; f=f"{CACHE}/{name}.blend"; objs=e["build"](); unwrap(objs,e["px"]); h=hashlib.md5(str(e["px"]).encode())
    for o in objs:
        me=o.data; a=np.empty(len(me.vertices)*3,F32); me.vertices.foreach_get("co",a); u=np.empty(len(me.loops)*2,F32); me.uv_layers[0].data.foreach_get("uv",u); i=np.empty(len(me.polygons),F32); me.attributes["pid"].data.foreach_get("value",i); h.update(np.round(a,5).tobytes()+np.round(u,4).tobytes()+i.tobytes())
    z=f"{CACHE}/{name}_{h.hexdigest()[:10]}.npz"
    if os.path.exists(z): b=dict(np.load(z))
    else:
        for q in os.listdir(CACHE): (os.remove(f"{CACHE}/{q}") if q.startswith(name+"_") and q.endswith(".npz") else 0)
        b=bake(objs,e["px"],e.get("floor")); np.savez(z,**b)
    x=X(b,e["px"]); e["paint"](x); t=x.out(name); use=float(x.ok.mean()); m=bpy.data.materials.new("own_"+name); m.use_nodes=True; nt=m.node_tree; bs=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED'); T={}
    for k in t: T[k]=nt.nodes.new("ShaderNodeTexImage"); T[k].image=bpy.data.images.load(t[k]); T[k].image.name=f"{name}_{k}"; T[k].image.colorspace_settings.name='sRGB' if k=="albedo" else 'Non-Color'
    nm=nt.nodes.new("ShaderNodeNormalMap"); sp=nt.nodes.new("ShaderNodeSeparateColor"); L=nt.links.new; L(T["albedo"].outputs[0],bs.inputs["Base Color"]); L(T["normal"].outputs[0],nm.inputs["Color"]); L(nm.outputs[0],bs.inputs["Normal"]); L(T["orm"].outputs[0],sp.inputs[0]); L(sp.outputs[1],bs.inputs["Roughness"]); L(sp.outputs[2],bs.inputs["Metallic"])
    res=[]
    for o in objs:      # copies of a painted part reuse its patch of the atlas
        n=o.name; parts=[o]
        for r in list(o.get("reps",[])):
            r=list(r); q=o.copy(); q.data=o.data.copy(); bpy.context.collection.objects.link(q); bm=bmesh.new(); bm.from_mesh(q.data); g=bm.faces.layers.float["grp"]; bmesh.ops.delete(bm,geom=[f_ for f_ in bm.faces if abs(f_[g]-r[0])>.1],context='FACES'); bm.to_mesh(q.data); bm.free(); q.data.transform(Matrix([r[1+4*i:5+4*i] for i in range(4)])); parts.append(q)
        o=join(parts); o.name=n; o.data.name=n; o.data.materials.clear(); o.data.materials.append(m); o.data.polygons.foreach_set("material_index",[0]*len(o.data.polygons)); o.data.calc_loop_triangles()
        c=[v.co for v in o.data.vertices]; print("PIECE",n,"tris",len(o.data.loop_triangles),"x %.3f %.3f y %.3f %.3f z %.3f %.3f"%tuple(f_(v[i] for v in c) for i in range(3) for f_ in(min,max)),"atlas %d used %.2f"%(e["px"],use))
        for a in("pid","grp","uvw","flat"): o.data.attributes.remove(o.data.attributes[a])
        if "reps" in o: del o["reps"]
        res.append(o)
    bpy.data.libraries.write(f,set(res),fake_user=True)
    for o in res: bpy.data.objects.remove(o)
for n in SETS:
    if not ONLY or n in ONLY or not os.path.exists(f"{CACHE}/{n}.blend"): make(n)
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
for m in list(bpy.data.materials): bpy.data.materials.remove(m)
for m in list(bpy.data.images): bpy.data.images.remove(m)
for n in SETS:
    with bpy.data.libraries.load(f"{CACHE}/{n}.blend") as (a,b): b.objects=a.objects
    for o in b.objects: bpy.context.collection.objects.link(o); o.location=(0,0,0)
bpy.ops.export_scene.gltf(filepath=OUT,export_format='GLB',export_yup=True,export_apply=False,export_tangents=False,export_image_format='AUTO',export_attributes=False,export_vertex_color='NONE',export_extras=False)
d=open(OUT,"rb").read(); n=struct.unpack("<I",d[12:16])[0]; j=json.loads(d[20:20+n])      # the red channel of ORM is occlusion: the exporter has no slot for it
for m in j["materials"]: m["occlusionTexture"]={"index":m["pbrMetallicRoughness"]["metallicRoughnessTexture"]["index"]}; m["doubleSided"]=False
t=json.dumps(j,separators=(",",":")).encode(); t+=b" "*(-len(t)%4); b=d[20+n:]; open(OUT,"wb").write(struct.pack("<III",0x46546C67,2,20+len(t)+len(b))+struct.pack("<II",len(t),0x4E4F534A)+t+b)
