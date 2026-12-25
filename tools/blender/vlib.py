"""Shared tools of build_vermin.py: lofts, sheets, fur cards, an atlas painter and an exact GLB writer. Units inside: millimetres.
Blender axes while modelling: +Y forward, +X the animal's right, +Z up.  Written out in glTF/Godot axes: x right, y up, -z forward."""
import numpy as np, math, json, struct, zlib
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree
pi=math.pi; A_=np.array; SZ=1024; SS=2; R=np.random.RandomState(11)
nrm=lambda v:v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-12)
sst=lambda a,b,x:(lambda t:t*t*(3-2*t))(np.clip((np.asarray(x,float)-a)/(b-a),0,1))
mix=lambda a,b,t:a+(b-a)*t
def sp(k,v,q):
    if np.ndim(q)>1: return sp(k,v,np.ravel(q)).reshape(np.shape(q)+np.shape(v)[1:])
    return sp_(k,v,q)
def sp_(k,v,q):      # Catmull-Rom through keys (k increasing), clamped ends; v (n,) or (n,d)
    k=A_(k,float); v=A_(v,float); q=np.clip(A_(q,float),k[0],k[-1]); i=np.clip(np.searchsorted(k,q,side='right')-1,0,len(k)-2)
    s=(v[1:]-v[:-1])/((k[1:]-k[:-1]).reshape((-1,)+(1,)*(v.ndim-1))); m=np.empty_like(v); m[0]=s[0]; m[-1]=s[-1]
    if len(k)>2:
        h=(k[1:]-k[:-1]).reshape((-1,)+(1,)*(v.ndim-1)); m[1:-1]=(s[:-1]*h[1:]+s[1:]*h[:-1])/(h[1:]+h[:-1])
        if v.ndim==1: m[1:-1]=np.where(s[:-1]*s[1:]<=0,0,np.sign(m[1:-1])*np.minimum(abs(m[1:-1]),3*np.minimum(abs(s[:-1]),abs(s[1:]))))
    h=(k[i+1]-k[i]); t=(q-k[i])/h; sh=(-1,)+(1,)*(v.ndim-1); t=t.reshape(sh); h=h.reshape(sh)
    return (2*t**3-3*t**2+1)*v[i]+(t**3-2*t**2+t)*h*m[i]+(-2*t**3+3*t**2)*v[i+1]+(t**3-t**2)*h*m[i+1]
def arc(P): d=np.linalg.norm(np.diff(P,axis=0),axis=1); return np.r_[0,np.cumsum(d)]
def path(pts,n=None,rs=None,q=None):      # smooth path through points; rs: radii at the points -> resampled too
    pts=A_(pts,float); L=arc(pts); L/=L[-1]; q=np.linspace(0,1,n) if q is None else A_(q,float); P=sp(L,pts,q)
    return (P,sp(L,A_(rs,float),q)) if rs is not None else P
# ---- atlas layout --------------------------------------------------------------------------------------------------------------
RECT={}
def pack(items,pad=5):      # free-rectangle packing; the best of several orders and rules
    keys=[lambda t:-max(t[1:]),lambda t:-t[1]*t[2],lambda t:-t[2],lambda t:-t[1],lambda t:-t[1]-t[2]]
    for ky in keys:
        for rule in(lambda f,w,h:(min(f[2]-w,f[3]-h),max(f[2]-w,f[3]-h)),lambda f,w,h:(f[1]+h,f[0]),lambda f,w,h:(f[2]*f[3]-w*h,min(f[2]-w,f[3]-h))):
            free=[(0,0,SZ+pad,SZ+pad)]; out={}
            for n,w,h in sorted(items,key=ky):
                W,H=w+pad,h+pad; c=[f for f in free if f[2]>=W and f[3]>=H]
                if not c: out=None; break
                x,y=min(c,key=lambda f:rule(f,W,H))[:2]; out[n]=(x+2,y+2,w-2,h-2); nf=[]
                for a,b,p,q in free:
                    if x>=a+p or x+W<=a or y>=b+q or y+H<=b: nf.append((a,b,p,q)); continue
                    if x>a: nf.append((a,b,x-a,q))
                    if x+W<a+p: nf.append((x+W,b,a+p-x-W,q))
                    if y>b: nf.append((a,b,p,y-b))
                    if y+H<b+q: nf.append((a,y+H,p,b+q-y-H))
                nf=list(set(nf)); free=[f for f in nf if not any(g!=f and g[0]<=f[0] and g[1]<=f[1] and g[0]+g[2]>=f[0]+f[2] and g[1]+g[3]>=f[1]+f[3] for g in nf)]
            if out: RECT.update(out); print("atlas filled %.0f%%"%(100*sum(w*h for _,w,h in items)/SZ**2)); return
    raise SystemExit("atlas full")
def uv(name,s,t):      # s 0..1 left to right, t 0..1 bottom to top of the rectangle (glTF v runs down)
    x,y,w,h=RECT[name]; return np.stack([(x+np.clip(s,0,1)*w)/SZ,(y+(1-np.clip(t,0,1))*h)/SZ],-1)
# ---- pieces --------------------------------------------------------------------------------------------------------------------
class Pc:
    def __init__(s,P,F,UV,N=None,part=0,w=0.,ph=0.): s.P=A_(P,float); s.F=A_(F,int).reshape(-1,3); s.UV=A_(UV,float); n=len(s.P); s.part=np.full(n,part); s.w=np.broadcast_to(np.clip(w,0,1),(n,)).astype(float).copy(); s.ph=np.full(n,float(ph)); s.N=normals(s.P,s.F) if N is None else A_(N,float); s.dir=None
    def xf(s,M,o=(0,0,0)): M=A_(M,float); s.P=s.P@M.T+A_(o); s.N=nrm(s.N@M.T); s.dir=None if s.dir is None else s.dir@M.T; return s
def normals(P,F):      # smooth over equal positions, so uv seams never show
    _,ix=np.unique(np.round(P,5),axis=0,return_inverse=True); ix=ix.ravel(); a,b,c=P[F[:,0]],P[F[:,1]],P[F[:,2]]; fn=np.cross(b-a,c-a); N=np.zeros((ix.max()+1,3))
    for q in range(3): np.add.at(N,ix[F[:,q]],fn)
    return nrm(N[ix])
def flip_out(P,F):
    a,b,c=P[F[:,0]],P[F[:,1]],P[F[:,2]]; o=P.mean(0); return F if np.einsum('ij,ij->i',a-o,np.cross(b-o,c-o)).sum()>0 else F[:,::-1]
def loft(C,W,HU,HD,seg,rect,up=(0,0,1),s=None,n=2.,cap=(1,1),part=0,w=0.,ph=0.,sr=(0,1),tr=(0,1),mod=None,phase=0.):      # rings along C; belly t=0, back t=1, mirrored left/right so the seam is invisible
    C=A_(C,float); k=len(C); W,HU,HD,n=[np.broadcast_to(A_(q,float),(k,)) for q in(W,HU,HD,n)]; T=nrm(np.gradient(C,axis=0)); up=A_(up,float); up=np.broadcast_to(up,(k,3))
    X=nrm(np.cross(T,up)); U=np.cross(X,T); th=(np.arange(seg)+phase)/seg*2*pi; sn,cs=np.sin(th),-np.cos(th); e=(2/n)[:,None]
    a=np.sign(sn)*abs(sn)**e*W[:,None]; b=np.sign(cs)*abs(cs)**e*np.where(cs>0,HU[:,None],HD[:,None])
    P=C[:,None]+X[:,None]*a[...,None]+U[:,None]*b[...,None]; t=1-abs(1-(th/pi)%2)
    s_=arc(C); s_=s_/s_[-1] if s is None else A_(s,float); s2=mix(sr[0],sr[1],s_)
    if mod is not None: P=mod(P,s_,th)
    Q=uv(rect,np.repeat(s2[:,None],seg,1),mix(tr[0],tr[1],np.repeat(t[None],k,0))); D=np.repeat(T[:,None],seg,1)
    P,Q,D=P.reshape(-1,3),Q.reshape(-1,2),D.reshape(-1,3); F=[]
    for i in range(k-1):
        for j in range(seg): j2=(j+1)%seg; a0,b0,c0,d0=i*seg+j,i*seg+j2,(i+1)*seg+j2,(i+1)*seg+j; F+=[(a0,b0,c0),(a0,c0,d0)]
    w=np.broadcast_to(w,(k,)) ; wv=np.repeat(w[:,None],seg,1).ravel()
    for e_,on in((0,cap[0]),(k-1,cap[1])):
        if on:
            c=len(P); P=np.vstack([P,P[e_*seg:(e_+1)*seg].mean(0)]); Q=np.vstack([Q,uv(rect,s2[e_],mix(tr[0],tr[1],.5))]); D=np.vstack([D,T[e_]]); wv=np.r_[wv,w[e_]]
            F+=[(e_*seg+(j+1)%seg,e_*seg+j,c) if e_==0 else (e_*seg+j,e_*seg+(j+1)%seg,c) for j in range(seg)]
    F=flip_out(P,A_(F)); p=Pc(P,F,Q,None,part,wv,ph); p.dir=D; return p
def tube(C,r,seg,rect,**k): return loft(C,r,r,r,seg,rect,**k)
def sheet(P,UV,part=0,w=0.,ph=0.,face=None):      # grid of points (a,b,3), one layer; face: the direction its front looks
    P=A_(P,float); a,b=P.shape[:2]; F=[]
    for i in range(a-1):
        for j in range(b-1):
            q=(i*b+j,i*b+j+1,(i+1)*b+j+1,(i+1)*b+j)
            for t in((q[0],q[1],q[2]),(q[0],q[2],q[3])):
                x=P.reshape(-1,3)[list(t)]
                if np.linalg.norm(np.cross(x[1]-x[0],x[2]-x[0]))>1e-7: F.append(t)
    P=P.reshape(-1,3); F=A_(F)
    if face is not None:
        n=np.cross(P[F[:,1]]-P[F[:,0]],P[F[:,2]]-P[F[:,0]]).sum(0)
        if n@A_(face)<0: F=F[:,::-1]
    return Pc(P,F,A_(UV).reshape(-1,2),None,part,(A_(w).ravel() if np.size(w)==a*b else np.broadcast_to(w,(a,b)).ravel()) if np.ndim(w) else w,ph)
def dome(c,ax,r,rect,seg=8,rings=3,bulge=1.,cover=.5,up=(0,0,1),**k):      # an eye: part of an ellipsoid looking along ax; r radius (across, across-up, out)
    ax=nrm(A_(ax,float)); x=nrm(np.cross(A_(up,float),ax)); u=np.cross(ax,x); r=np.broadcast_to(A_(r,float),(3,)); P=[c+ax*r[2]]; Q=[(.5,.5)]
    for i in range(1,rings+1):
        f=i/rings*pi*cover
        for j in range(seg): th=(j+.5*(i%2))/seg*2*pi; P.append(c+ax*r[2]*math.cos(f)+(x*math.cos(th)*r[0]+u*math.sin(th)*r[1])*math.sin(f)); q=.49*i/rings; Q.append((.5+q*math.cos(th),.5+q*math.sin(th)))
    F=[(0,1+j,1+(j+1)%seg) for j in range(seg)]
    for i in range(rings-1):
        for j in range(seg): a,b=1+i*seg+j,1+i*seg+(j+1)%seg; F+=[(a,a+seg,b+seg),(a,b+seg,b)]
    P=A_(P); Q=A_(Q); return Pc(P,flip_out(P,A_(F)),uv(rect,Q[:,0],Q[:,1]),None,**k)
def spikes(pts,dirs,L,wid,rect,st,part,w,ph,curl=0.,seg=1,rs=R):      # bristles, whiskers: slivers
    P=[];F=[];Q=[];N=[];pa=[];ww=[];pp=[]; n=len(pts); L=np.broadcast_to(L,(n,)); part=np.broadcast_to(part,(n,)); w=np.broadcast_to(w,(n,)); ph=np.broadcast_to(ph,(n,))
    for i,(p,d) in enumerate(zip(pts,dirs)):
        d=nrm(A_(d,float)); sd=nrm(np.cross(d,rs.normal(size=3))); b=len(P); g=A_([0,0,-1.])
        for j in range(seg): f=j/seg; c=p+d*L[i]*f+g*curl*L[i]*f*f; P+=[c-sd*wid*(1-f)/2,c+sd*wid*(1-f)/2]; Q+=[(st[0],st[1])]*2
        P.append(p+d*L[i]+g*curl*L[i]); Q.append((st[0],st[1])); m=len(P)-b
        for j in range(seg-1): a=b+2*j; F+=[(a,a+1,a+3),(a,a+3,a+2)]
        F.append((b+2*seg-2,b+2*seg-1,b+2*seg)); nn=np.cross(d,sd); N+=[nn if nn[2]>0 else -nn]*m; pa+=[part[i]]*m; ww+=[w[i]]*m; pp+=[ph[i]]*m
    Q=A_(Q); o=Pc(P,F,uv(rect,Q[:,0],Q[:,1]),N); o.part=A_(pa); o.w=A_(ww,float); o.ph=A_(pp,float); return o
def scatter(pcs,n,keep,rs=R):      # n points on the pieces, evenly by area; keep(P,N)->probability
    P=[];N=[];D=[];I=[]
    T=[(k,f) for k,p in enumerate(pcs) for f in p.F]; a=A_([np.linalg.norm(np.cross(pcs[k].P[f[1]]-pcs[k].P[f[0]],pcs[k].P[f[2]]-pcs[k].P[f[0]])) for k,f in T]); cen=A_([pcs[k].P[f].mean(0) for k,f in T]); nn=nrm(A_([pcs[k].N[f].mean(0) for k,f in T])); a=a*keep(cen,nn); cs=np.cumsum(a)/a.sum()
    for q in (np.arange(n)+rs.rand(n))/n:
        k,f=T[int(np.searchsorted(cs,q))]; p=pcs[k]; b=rs.dirichlet((1,1,1)); m=f[int(b.argmax())]; P.append(b@p.P[f]); N.append(nrm(b@p.N[f])); D.append(nrm(b@p.dir[f])); I.append((p.part[m],b@p.w[f] if (p.part[f]==p.part[m]).all() else p.w[m],p.ph[m]))
    return A_(P),A_(N),A_(D),A_(I)
class An:
    def __init__(s,name): s.name=name; s.p=[]; s.j={}; s.ph={}; s.note=""
    def add(s,*p): s.p+=p; return p[0]
    def joint(s,k,c,ph=None): s.j[k]=A_(c,float); s.ph[k]=ph
    def cards(s,pcs,n,L,W,rect,keep,tone,lift=.3,cols=4,rows=2,droop=.35,sink=.12,rs=R):      # tufts of fur: laid along the coat, lit with the skin's own normal
        P,N,D,I=scatter(pcs,n,keep,rs); ls=1.; V_=[];F=[];Q=[];Nn=[];M=[]
        for i in range(n):
            nn=N[i]; d=D[i]+A_([0,0,-droop])+rs.normal(size=3)*.16; d=nrm(d-nn*(d@nn)); x=nrm(np.cross(d,nn)); l=L(P[i]) if callable(L) else L; l*=rs.uniform(.75,1.2); lf=lift*rs.uniform(.55,1.4); dd=nrm(d+nn*lf); w=W/ (L if not callable(L) else L(P[i]))*l if 1 else W
            b=P[i]-nn*l*sink; k=len(V_); V_+=[b-x*w/2,b+x*w/2,b+dd*l+x*w*.5,b+dd*l-x*w*.5]; c=rs.randint(cols); r=tone(P[i],nn,rs); fl=rs.rand()<.5; y0,y1=(1-(r+.98)/rows,1-(r+.02)/rows); 
            if fl: y0,y1=y1,y0
            Q+=[((c+.0)/cols,y0),((c+.0)/cols,y1),((c+.98)/cols,y1),((c+.98)/cols,y0)]
            f=A_([(k,k+1,k+2),(k,k+2,k+3)]); X=A_(V_[k:]); g=np.cross(X[1]-X[0],X[2]-X[0]); F+=(f if g@nn>0 else f[:,::-1]).tolist(); Nn+=[nrm(nn+d*.12)]*4; M+=[I[i]]*4
        Q=A_(Q); o=Pc(V_,F,uv(rect,Q[:,0],Q[:,1]),Nn); M=A_(M); o.part=M[:,0].astype(int); o.w=M[:,1]; o.ph=M[:,2]; s.add(o); return o
    def soften(s,limb,body,d):      # the limb takes the body's normal where they meet, so no crease shows
        t=BVHTree.FromPolygons([V(x) for x in body.P],body.F.tolist()); 
        for i,p in enumerate(limb.P):
            c,n,ix,_=t.find_nearest(V(p)); f=body.F[ix]; bn=nrm(body.N[f].mean(0)); sd=(A_(p)-A_(c))@bn; k=1-float(sst(0,d,sd)); limb.N[i]=nrm(limb.N[i]*(1-k)+bn*k)
        return limb
    def tris(s): return sum(len(p.F) for p in s.p)
    def merged(s):
        o=0; F=[]
        for p in s.p: F.append(p.F+o); o+=len(p.P)
        c=lambda k:np.concatenate([getattr(p,k) for p in s.p]); return c("P"),c("N"),c("UV"),c("part"),c("w"),c("ph"),np.concatenate(F)
def write(ans,glb,js,mat):
    B=bytearray(); bv=[];ac=[];me=[];no=[]; J={}
    def buf(a,ct,ty,tgt,norm=False,mm=False):
        while len(B)%4: B.append(0)
        d=a.tobytes(); bv.append({"buffer":0,"byteOffset":len(B),"byteLength":len(d),"target":tgt}); B.extend(d); q={"bufferView":len(bv)-1,"componentType":ct,"count":len(a),"type":ty}
        if norm: q["normalized"]=True
        if mm: q["min"]=a.min(0).tolist(); q["max"]=a.max(0).tolist()
        ac.append(q); return len(ac)-1
    gl=lambda p:np.stack([p[...,0],p[...,2],-p[...,1]],-1)
    for i,a in enumerate(ans):
        P,N,Q,pa,w,ph,F=a.merged(); P=(gl(P)*.001).astype('<f4'); N=nrm(gl(N)).astype('<f4'); C=np.stack([pa*16,np.round(np.clip(w,0,1)*255),np.round((.5+.5*ph)*255),np.full(len(pa),255)],1).astype('u1')
        at={"POSITION":buf(P,5126,"VEC3",34962,mm=True),"NORMAL":buf(N,5126,"VEC3",34962),"TEXCOORD_0":buf(Q.astype('<f4'),5126,"VEC2",34962),"COLOR_0":buf(C,5121,"VEC4",34962,norm=True)}
        me.append({"name":a.name,"primitives":[{"attributes":at,"indices":buf(F.astype('<u2').ravel(),5123,"SCALAR",34963),"material":0}]}); no.append({"name":a.name,"mesh":i})
        J[a.name]={"note":a.note,"triangles":len(F),"vertices":len(P),"aabb_min":np.round(P.min(0),6).tolist(),"aabb_max":np.round(P.max(0),6).tolist(),"parts":{str(k):{"joint":np.round(gl(c)*.001,6).tolist(),**({"phase":a.ph[k]} if a.ph[k] is not None else {})} for k,c in sorted(a.j.items())}}
    d={"asset":{"version":"2.0","generator":"build_vermin.py"},"scene":0,"scenes":[{"nodes":list(range(len(no)))}],"nodes":no,"meshes":me,"accessors":ac,"bufferViews":bv,"buffers":[{"byteLength":len(B)}],**mat}
    t=json.dumps(d,separators=(",",":")).encode(); t+=b" "*(-len(t)%4); b=bytes(B)+b"\0"*(-len(B)%4); open(glb,"wb").write(struct.pack("<III",0x46546C67,2,28+len(t)+len(b))+struct.pack("<II",len(t),0x4E4F534A)+t+struct.pack("<II",len(b),0x004E4942)+b); json.dump(J,open(js,"w"),indent=1)
# ---- painter ---------------------------------------------------------------------------------------------------------------------
def png(fn,a):      # 8 bit RGB or RGBA
    h,w,c=a.shape; raw=b"".join(b"\0"+a[y].tobytes() for y in range(h)); ck=lambda t,d:struct.pack(">I",len(d))+t+d+struct.pack(">I",zlib.crc32(t+d)); open(fn,"wb").write(b"\x89PNG\r\n\x1a\n"+ck(b"IHDR",struct.pack(">IIBBBBB",w,h,8,{3:2,4:6}[c],0,0,0))+ck(b"IDAT",zlib.compress(raw,9))+ck(b"IEND",b""))
TAB=np.random.RandomState(3).rand(256,256)
def vn(x,y,s=0):
    x=x+s*17.3; y=y+s*9.7; i=np.floor(x).astype(int); j=np.floor(y).astype(int); u=x-i; v=y-j; u=u*u*(3-2*u); v=v*v*(3-2*v); g=lambda a,b:TAB[a%256,b%256]; return mix(mix(g(i,j),g(i+1,j),u),mix(g(i,j+1),g(i+1,j+1),u),v)
def fb(x,y,o=4,s=0): return sum(vn(x*2**k,y*2**k,s+k*3)*.5**k for k in range(o))/sum(.5**k for k in range(o))
class Pt:      # one rectangle, at twice the size
    def __init__(s,name):
        s.x,s.y,s.w,s.h=RECT[name]; s.H,s.W=s.h*SS,s.w*SS; s.S,s.T=np.meshgrid((np.arange(s.W)+.5)/s.W,1-(np.arange(s.H)+.5)/s.H); z=np.zeros((s.H,s.W)); s.c=np.zeros((s.H,s.W,3))+.5; s.hgt=z.copy(); s.a=z+1; s.r=z+.8; s.th=z.copy()
    def col(s,c,k=1.): c=A_(c,float); k=np.asarray(k); k=k[...,None] if k.ndim==2 else k; s.c=s.c*(1-k)+c*k; return s
    def line(s,pts,wd,wd1=None,smooth=True):      # distance mask of a polyline in s,t, width in final pixels
        P=A_(pts,float); P=path(P,24) if smooth and len(P)>2 else P; X=s.S*s.w; Y=s.T*s.h; P=P*A_([s.w,s.h]); D=np.full(X.shape,1e9); wd1=wd if wd1 is None else wd1; n=len(P)-1
        for i in range(n):
            a,b=P[i],P[i+1]; d=b-a; t=np.clip(((X-a[0])*d[0]+(Y-a[1])*d[1])/max(d@d,1e-9),0,1); D=np.minimum(D,np.hypot(X-a[0]-t*d[0],Y-a[1]-t*d[1])-mix(wd,wd1,(i+t)/n)/2)
        return np.clip(.5-D,0,1)
    def fur(s,n,x,y,ang,L,wid,col,dep=None,bend=0.,root=.4,tip=1.05,alpha=False,relief=1.,rs=None):      # overlapping hairs: x,y,ang(s,t space pixels),L in final pixels; col (n,3)
        rs=rs or R; m=int(max(8,np.max(L)*SS*1.3)); t=np.linspace(0,1,m); x=x[:,None]*SS; y=y[:,None]*SS; L=np.broadcast_to(L,(n,))[:,None]*SS; an=np.broadcast_to(ang,(n,))[:,None]+np.broadcast_to(bend,(n,))[:,None]*t[None]; st=L/m
        px=x+np.cumsum(np.cos(an)*st,1); py=y+np.cumsum(np.sin(an)*st,1); dep=rs.rand(n) if dep is None else dep; o=np.arange(-(wid//2),wid-wid//2)
        X=[];Y=[];K=[];C=[];Hh=[]; sh=(mix(root,tip,sst(0,.55,t)))
        for q in o:
            on=np.broadcast_to((abs(q+(.5 if wid%2==0 else 0))/max(wid/2,.5))<=(1.02-t**2*.75),(n,m)); xx=np.floor(px-np.sin(an)*q).astype(int); yy=np.floor(s.H-(py+np.cos(an)*q)).astype(int); ok=on&(xx>=0)&(xx<s.W)&(yy>=0)&(yy<s.H); i,j=np.nonzero(ok); X.append(xx[ok]); Y.append(yy[ok]); K.append(dep[i]+t[j]*.12); C.append(col[i]*sh[j][:,None]*(1-.18*abs(q)/max(1,wid/2))); Hh.append(dep[i]*.6+t[j]*.5-.3*abs(q)/max(1,wid/2))
        X,Y,K,C,Hh=[np.concatenate(q) for q in(X,Y,K,C,Hh)]; od=np.argsort(K,kind='stable'); X,Y=X[od],Y[od]; s.c[Y,X]=C[od]; s.hgt[Y,X]=Hh[od]*relief*2.4
        if alpha: s.a[Y,X]=1.
        return s
def bake(paints,fc,fn,fr,strength=1.):
    c=np.zeros((SZ,SZ,3),np.float32)+.2; a=np.ones((SZ,SZ),np.float32); n=np.zeros((SZ,SZ,3),np.float32)+A_([0,0,1.]); r=np.full((SZ,SZ),.8,np.float32); th=np.zeros((SZ,SZ),np.float32); own=np.zeros((SZ,SZ),bool); av=lambda z:z.reshape(z.shape[0]//SS,SS,z.shape[1]//SS,SS,*z.shape[2:]).mean((1,3))
    for p in paints:
        q=(slice(p.y,p.y+p.h),slice(p.x,p.x+p.w)); al=p.a[...,None]; w=av(al); lin=np.clip(p.c,0,1)**2.2; mean=(lin*al).sum((0,1))/max(al.sum(),1); cc=np.where(w>.02,av(lin*al)/np.maximum(w,.02),mean); c[q]=np.clip(cc,0,1)**(1/2.2); a[q]=av(p.a); r[q]=av(p.r); th[q]=av(p.th)
        h=np.pad(p.hgt,1,mode='edge'); gx=(h[1:-1,2:]-h[1:-1,:-2])/2; gy=(h[2:,1:-1]-h[:-2,1:-1])/2; nn=nrm(np.stack([-gx*strength,gy*strength,np.ones_like(gx)],-1)); n[q]=nrm(av(nn)); own[q]=True
    for _ in range(4):      # bleed the borders outward
        for ax,sh in((0,1),(0,-1),(1,1),(1,-1)):
            o2=np.roll(own,sh,ax); f=o2&~own
            for z in(c,n,a,r,th): z[f]=np.roll(z,sh,ax)[f]
            own|=f
    u8=lambda z:np.round(np.clip(z,0,1)*255).astype('u1'); png(fc,u8(np.dstack([c,a]))); png(fn,u8(n*.5+.5)); png(fr,u8(np.dstack([th,r,np.zeros_like(r)])))
