"""The garage: van, big door, bench, boards, lockers, shelf, shop light and what lies about -> game/assets/kit/garage2.glb
blender -b --factory-startup --python tools/blender/build_garage2.py -- <out.glb> [set,set]
A set not named is taken from the cache ($GAR_CACHE), so one piece can be reworked in a minute. Modelling, bake and paint tools are those of build_furn.py."""
import os,sys,pathlib
os.environ["FURN_CACHE"]=os.environ.get("GAR_CACHE","/tmp/garage_cache"); LIB=(pathlib.Path(__file__).parent/"build_furn.py").read_text(); exec(LIB.split("# ==== doors:")[0].replace("f=float(w[isl[0]]);","f=float(w[isl[0]])*even(me,uv,isl);")); exec("# ---- put together"+LIB.split("# ---- put together")[1].split("for n in SETS:")[0])
from mathutils.geometry import delaunay_2d_cdt
_ev={}
def even(me,uv,isl):      # an island that folded over in the unwrap is blown up out of all scale: bring it back to that of the rest
    if _ev.get("me")!=me.name_full or _ev.get("n")!=len(me.polygons):
        ls=np.array([p.loop_start for p in me.polygons]); lt=np.array([p.loop_total for p in me.polygons]); A=np.array([p.area for p in me.polygons]); x,y=uv.T; nx=np.arange(len(x))+1; nx[ls+lt-1]=ls; c=np.concatenate([[0],np.cumsum(x*y[nx]-x[nx]*y)]); U=abs(c[ls+lt]-c[ls])/2; o=np.argsort(U/np.maximum(A,1e-12)); k=np.cumsum(A[o]); _ev.update(me=me.name_full,n=len(A),A=A,U=U,med=(U/np.maximum(A,1e-12))[o][np.searchsorted(k,k[-1]/2)])
    r=_ev["U"][isl].sum()/max(_ev["A"][isl].sum(),1e-12)/max(_ev["med"],1e-20); return 1. if .3<r<3. else min(max(r,1e-8)**-.5,30.)
FINAL={}     # name of the finished piece: the parts, from any set, that make it up
def raw(p,v,f,n,pid,w=1.):      # a surface that brings its own normals: smooth whatever its triangles
    me=bpy.data.meshes.new(p.name); me.from_pydata([tuple(map(float,q)) for q in v],[],[tuple(map(int,q)) for q in f]); me.shade_smooth(); a=me.attributes.new("cn",'FLOAT_VECTOR','POINT'); a.data.foreach_set("vector",np.asarray(n,F32).ravel())
    for k,x in(("pid",pid),("grp",p.g),("uvw",w*p.k)): a=me.attributes.new(k,'FLOAT','FACE'); a.data.foreach_set("value",[float(x)]*len(me.polygons))
    o=bpy.data.objects.new(p.name,me); bpy.context.collection.objects.link(o); p.obs.append(o); return o
_add=Mesh.add
def _add2(s,o,M=None,groups=None,mat=None):      # as in build_furn, then the normals a surface brought with it
    k0=len(s.n); _add(s,o,M,groups,mat); me=o.data; cn=me.attributes.get("cn")
    if cn is None: return
    a=np.empty(len(me.vertices)*3,F32); cn.data.foreach_get("vector",a); a=a.reshape(-1,3); ok=np.linalg.norm(a,axis=1)>.5; R=np.array((M or Matrix()).to_3x3().inverted_safe()); a=a@R; a/=np.maximum(np.linalg.norm(a,axis=1,keepdims=True),1e-9); g=me.attributes.get("grp"); flip=M is not None and M.determinant()<0; k=k0
    for q in me.polygons:
        if groups is not None and g and round(g.data[q.index].value) not in groups: continue
        l=list(q.loop_indices); l=l[::-1] if flip else l
        for i in l:
            vi=me.loops[i].vertex_index
            if ok[vi]: s.n[k]=a[vi]
            k+=1
Mesh.add=_add2
_sv=save
def save(name,a,*r,**k):      # relief of cloth and flaked paint: every third step is enough, and the file is a third smaller
    if name.endswith("_normal") and name[:-7] in("rugs","soft","shelf","boards","lockers","vantrim","white","bigdoor","jars","cans","bench"): st=36 if name[:4]=="rugs" else 56 if name[:4] in("boar","soft","shel","lock") else 85; a=np.round(a*st)/st
    return _sv(name,a,*r,**k)
_xi=X.__init__
def _xi2(s,b,px,parts):      # thin sheet counts as edge all over: wear starts from what is usual for each part
    _xi(s,b,px,parts); o=np.lexsort((s.edge,s.pid)); c=np.bincount(s.pid,minlength=len(s.kind)); st=np.concatenate([[0],np.cumsum(c)[:-1]]); m=np.zeros(len(c),F32); k=c>0; m[k]=s.edge[o][st[k]+c[k]//2]; s.edge=np.clip((s.edge-m[s.pid])/np.maximum(1-m[s.pid],.2),0,1)
X.__init__=_xi2
def smax(a,b,k): h=np.clip(.5+.5*(a-b)/k,0,1); return b*(1-h)+a*h+k*h*(1-h)
def smin(a,b,k): return -smax(-a,-b,k)
def tab(xs,ys,lo,hi,sm):      # a curve through points, with its corners rounded off
    x=np.arange(lo,hi,.002); y=np.interp(x,xs,ys); r=int(sm*3/.002); g=np.exp(-.5*(np.arange(-r,r+1)*.002/sm)**2); g/=g.sum(); y=np.convolve(np.pad(y,r,mode='edge'),g,'valid'); return lambda q:np.interp(q,x,y)
def rrd(x,y,x0,x1,y0,y1,r): qx=abs(x-(x0+x1)/2)-(x1-x0)/2+r; qy=abs(y-(y0+y1)/2)-(y1-y0)/2+r; return np.hypot(np.maximum(qx,0),np.maximum(qy,0))+np.minimum(np.maximum(qx,qy),0)-r      # rounded rectangle, signed distance
def inpoly(P_,L):
    x,y=P_[:,0],P_[:,1]; o=np.zeros(len(P_),bool); A_=np.asarray(L); B=np.roll(A_,-1,0)
    for (x0,y0),(x1,y1) in zip(A_,B):
        if y0==y1: continue
        o^=((y0>y)!=(y1>y))&(x<(x1-x0)*(y-y0)/(y1-y0)+x0)
    return o
def dense(L,step,closed=True):      # no edge longer than step
    L=[np.array(p,float) for p in L]; o=[]
    for a,b in zip(L,L[1:]+(L[:1] if closed else [])): n=max(1,int(math.ceil(np.linalg.norm(b-a)/step-1e-6))); o+=[a+(b-a)*i/n for i in range(n)]
    return np.array(o+([] if closed else [L[-1]]))
def ccw(L): L=np.asarray(L); a=np.roll(L,-1,0); return L if (L[:,0]*a[:,1]-a[:,0]*L[:,1]).sum()>0 else L[::-1]
def off(L,d,closed=True):      # push a counter-clockwise outline outwards by d
    a=np.roll(L,1,0); b=np.roll(L,-1,0)
    if not closed: a[0]=L[0]*2-L[1]; b[-1]=L[-1]*2-L[-2]
    u=L-a; w=b-L; u/=np.maximum(np.linalg.norm(u,axis=1,keepdims=True),1e-9); w/=np.maximum(np.linalg.norm(w,axis=1,keepdims=True),1e-9); n1=np.stack([u[:,1],-u[:,0]],1); n2=np.stack([w[:,1],-w[:,0]],1); m=n1+n2; m/=np.maximum((m*m).sum(1,keepdims=True)/2,.5); return L+m*d
def rnd2(L,r,n=5): return np.array([(q.x,q.y) for q in rnd([(a,b,0) for a,b in L],r,n,True)])
# ==== the van: an old American full-size panel van of no particular make. Nose to -Y, wheels on z=0, its right side is -x ============
# The body is one implicit solid (side, roof, tail, nose, bonnet, windscreen, blended); every panel is an outline drawn on it, cut out with a real gap.
YA=(-1.655,1.655); ZA=(.352,.330); RA=.425; HX,HY=.75,2.16; S1=HX; S2=S1+.3927; S3=S2+2*HY; S4=S3+.3927; S5=S4+HX; ZD=1.880; ZS=.405      # axles, arches (the tail has sunk on its springs); the path round the body; drip rail; sill
sy=lambda y:y+HY+S2
_W=tab([.30,.40,.55,.85,1.10,1.20,1.88,2.05],[.945,.962,.985,.992,.984,.968,.878,.850],.2,2.2,.035); _T=tab([-2.6,-2.42,-2.0,-1.5,1.6,2.45,2.6],[.075,.062,.022,0,0,.030,.036],-2.7,2.7,.10); _ZR=tab([-2.6,-1.0,-.6,1.8,2.4],[1.955,1.975,2.012,2.012,1.985],-2.7,2.7,.12); _YR=tab([.3,.5,1.12,1.18,1.9,2.1],[2.425,2.435,2.435,2.425,2.285,2.25],.2,2.3,.03); _YF=tab([.3,.50,.72,1.02,1.2],[2.385,2.405,2.418,2.400,2.38],.2,2.3,.03); _ZH=tab([-2.6,-2.42,-2.1,-1.5,-1.2],[1.005,1.035,1.100,1.200,1.245],-2.7,2.7,.05)
SC0=np.array((0,-1.500,1.205)); SCT=np.array((0,.655,.7556)); SCT/=np.linalg.norm(SCT); SCN=np.array((0,-SCT[2],SCT[1])); SCL=.985      # windscreen: foot, up the slope, outward
DENT=[(-1,.62,.70,.16,.10,.0085),(-1,-1.02,.62,.13,.09,.0055),(-1,2.05,.86,.10,.13,.0060),(-1,1.05,1.05,.22,.06,.0035),(1,.35,.66,.24,.09,.0075),(1,1.28,1.02,.09,.07,.0060),(1,-.95,.98,.10,.07,.0035),(1,-2.05,.80,.10,.09,.0070),(1,.75,1.50,.30,.16,.0030),(-1,1.50,1.52,.26,.18,.0030),(1,2.08,.62,.08,.07,.0080)]
PRESS={1:[(-.36,.80,1.215,1.800),(.90,2.02,1.215,1.800)],-1:[(-.335,.235,1.215,1.790),(.345,.915,1.215,1.790),(1.06,2.02,1.215,1.800)]}      # blank window pressings, left and right
HAND=[(1,-.56,1.055),(-1,-.56,1.055),(-1,.205,1.055)]      # handle scoops
def dside(y,z,sg):      # the big shape of the flanks: only the swollen arches
    d=np.zeros_like(y)
    for ya,za in zip(YA,ZA): r=np.hypot(y-ya,z-za); d+=.017*ss(.565,.455,r)-.004*ss(.445,.425,r)
    return d
def relief(P_):      # what is too fine for the mesh goes into the paint's relief: belt step, two grooves, blind windows, handle scoops, and what has hit them since
    x,y,z=P_.T; s_=unpath(P_)[:,0]; sg=np.where(x>=0,1,-1); nr=np.ones_like(y); tail=s_>S4-.05; side=(s_>S2-.05)&(s_<S3+.05); d=-.0075*ss(1.126,1.150,z)*ss(.45,.62,s_)
    for ya,za in zip(YA,ZA): nr*=ss(.485,.60,np.hypot(y-ya,z-za))
    g=lambda z0,w:np.exp(-((z-z0)/w)**4); d-=(.0055*g(.815,.0095)+.0050*g(.565,.0095))*nr*ss(.86,.93,s_)*np.where(tail,ss(.70,.67,abs(x)),1); d-=np.where(tail,.0085*ss(.004,-.012,rrd(x,z,-.27,.27,.655,.80,.02)),0)
    for k in(1,-1):
        m=(sg==k)&side
        for q in PRESS[k]: r=rrd(y,z,*q,.058); d-=np.where(m,.0060*ss(.005,-.012,r)-.0012*np.exp(-((r+.030)/.012)**2),0)
        for q in HAND:
            if q[0]==k: d-=np.where(m,.0110*ss(.005,-.016,rrd(y,z,q[1]-.082,q[1]+.082,q[2]-.034,q[2]+.034,.030)),0)
        for a in DENT:
            if a[0]==k: d-=np.where(m,a[5]*np.exp(-((y-a[1])/a[3])**2-((z-a[2])/a[4])**2),0)
    return d.astype(F32)
def body(p):
    X_,y,z=p.T; x=abs(X_); sg=np.where(X_>=0,1,-1); u=x/.9
    side=(x-(_W(z)-_T(y)-.010*(y/2.3)**2+dside(y,z,sg)))*.985; roof=z-(_ZR(y)-.066*u*u); rear=y-(_YR(z)-.024*u*u); nose=-y-(_YF(z)-.050*u*u); q=p-SC0; hood=z-(_ZH(y)-.028*u*u+.011*ss(.60,.52,x)*ss(-2.36,-2.26,y)); scr=q@SCN+.072*u*u
    a=smax(smax(side,roof,.085),rear,.105); return smax(a,smax(smin(hood,scr,.03),nose,.085),.105)
def grad(p,e=.0012): g=np.stack([body(p+d)-body(p-d) for d in np.eye(3)*e],1); return g/np.linalg.norm(g,axis=1,keepdims=True)
def shoot(b,d,lo=0.,hi=.62):      # from inside the body along d to its skin
    d=d/np.linalg.norm(d,axis=1,keepdims=True); lo=np.full(len(b),lo); hi=np.full(len(b),hi)
    for _ in range(22): m=(lo+hi)/2; i=body(b+d*m[:,None])<0; lo=np.where(i,m,lo); hi=np.where(i,hi,m)
    return b+d*((lo+hi)/2)[:,None]
def path(s):      # round the body from the middle of the nose to the middle of the tail (left side): a point inside and the way out
    s=np.asarray(s,float); a=np.clip((s-S1)/.3927,0,1)*pi/2; c=np.clip((s-S3)/.3927,0,1)*pi/2; b=np.zeros((len(s),3)); d=np.zeros((len(s),3)); b[:,0]=np.where(s<S1,s,np.where(s>S4,HX-(s-S4),HX)); b[:,1]=np.clip(s-S2-HY,-HY,HY); f=s<(S2+S3)/2; d[:,0]=np.where(f,np.sin(a),np.cos(c)); d[:,1]=np.where(f,-np.cos(a),np.sin(c)); return b,d
def unpath(p):      # and back: (s,z) of any point
    x,y,z=abs(p[:,0]),p[:,1],p[:,2]; k=.3927/(pi/2); a=np.arctan2(np.maximum(x-HX,1e-6),np.maximum(-y-HY,1e-6)); c=np.arctan2(np.maximum(y-HY,1e-6),np.maximum(x-HX,1e-6)); s=np.where(y<-HY,np.where(x<HX,x,S1+a*k),np.where(y>HY,np.where(x<HX,S4+HX-x,S3+c*k),y+HY+S2)); return np.stack([s,z],1)
def dwall(sg):
    def f(q): b,d=path(q[:,0]); b[:,2]=q[:,1]; b[:,0]*=sg; d[:,0]*=sg; return shoot(b,d)
    return f
def dtop(q): b=np.stack([q[:,0],q[:,1],np.full(len(q),.80)],1); return shoot(b,np.tile((0,0,1.),(len(q),1)),0,1.4)
def dscr(q): b=SC0+q[:,1:2]*SCT-SCN*.42; b=b+np.array((1.,0,0))*q[:,:1]; return shoot(b,np.tile(SCN,(len(q),1)))
def crest(s,sg):      # the line round nose and wings where flank turns into bonnet
    b,d=path(s); b=b.copy(); b[:,0]=np.clip(b[:,0],0,HX); b[:,2]=_ZH(b[:,1]-.10)-.24; d=(d+np.array((0,0,1.)))/math.sqrt(2); b[:,0]*=sg; d[:,0]*=sg; return shoot(b,d)
def pillar(u,sg): b=SC0+np.asarray(u)[:,None]*SCT-SCN*.20; b[:,0]=HX-.02; d=np.tile((SCN+np.array((1.,0,0)))/math.sqrt(2),(len(b),1)); b[:,0]*=sg; d[:,0]*=sg; return shoot(b,d)
def panel(p,dom,outer,pid,sv,zv,holes=(),gaps=(),lines=(),out=True,depth=0.,inward=False,rim=None,deep=.017,w=1.,rw=.55,dark=None,keep=None,xtra=None):
    """outer: outline; holes: outlines left out; gaps: which outlines get a rolled edge ('o' or a hole's number); lines: outlines the mesh must follow; sv, zv: the mesh lines"""
    L=[ccw(outer)]+[ccw(h) for h in holes]; loops=[]; todo=[]
    for i,l in enumerate(L):
        g=('o' if i==0 else i-1) in gaps; e=off(l,-.0022 if i==0 else .0022) if g else l; loops.append(e)
        if g: todo.append((e,l,i))
    G=np.array([(a,b) for a in sv for b in zv],float).reshape(-1,2); G=G[inpoly(G,loops[0])]
    if xtra is not None: G=np.concatenate([xtra[inpoly(xtra,loops[0])],G])
    for h in loops[1:]: G=G[~inpoly(G,h)]
    ln=[np.asarray(l) for l in lines]; near=np.concatenate(loops+ln); keep_=np.ones(len(G),bool)
    for i in range(0,len(G),400): keep_[i:i+400]=np.sqrt(((G[i:i+400,None]-near[None])**2).sum(-1)).min(1)>.0125
    G=G[keep_]; pts=[]; ed=[]
    for l,cl in[(e,True) for e in loops]+[(l,False) for l in ln]:
        k=len(pts); n=len(l); pts+=[tuple(q) for q in l]; ed+=[(k+i,k+(i+1)%n) for i in range(n if cl else n-1)]
    pts+=[tuple(q) for q in G]; vo,_,fo,*_r=delaunay_2d_cdt([Vector2(q) for q in pts],ed,[],0,1e-6); v=np.array([q[:] for q in vo]); f=np.array([t for t in fo if len(t)==3]); c=v[f].mean(1); ok=inpoly(c,loops[0])
    for h in loops[1:]: ok&=~inpoly(c,h)
    f=f[ok]; a=v[f]; ar=(a[:,1,0]-a[:,0,0])*(a[:,2,1]-a[:,0,1])-(a[:,1,1]-a[:,0,1])*(a[:,2,0]-a[:,0,0]); f=f[abs(ar)>1e-9]; ok=np.unique(f); re=np.full(len(v),-1); re[ok]=np.arange(len(ok)); f=re[f]; q=dom(v[ok]); n=grad(q); q=q-n*depth
    t=q[f]; fn=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]); fl=(fn*n[f].mean(1)).sum(1)<0; f[fl]=f[fl][:,::-1]
    if inward: f=f[:,::-1]; n=-n
    p.last=(raw(p,q,f,n,pid,w),v[ok])
    for e,l,i in todo: edge(p,dom,e,l,rim or pid,deep,depth,rw,dark,keep)
Vector2=lambda q:__import__("mathutils").Vector((float(q[0]),float(q[1])))
def edge(p,dom,e,l,pid,deep,depth=0.,w=.55,dark=None,keep=None):      # the panel's edge: rolled over 2 mm, then in; and the dark at the bottom of the gap
    A0=dom(e); n=grad(A0); A0=A0-n*depth; B0=dom(l); nb=grad(B0); B0=B0-nb*depth; o=B0-A0; o-=n*(o*n).sum(1,keepdims=True); o/=np.maximum(np.linalg.norm(o,axis=1,keepdims=True),1e-9); m=(n+o)/math.sqrt(2)
    R_=[A0,B0-nb*.0018,B0-nb*deep]; N_=[n,m,o]
    if dark: R_+=[B0-nb*deep+o*.0095]; N_+=[n]
    strip(p,R_,N_,[pid]*2+([dark] if dark else []),w,True,keep)
def strip(p,R_,N_,pids,w=1.,closed=True,keep=None,cut=1.1):      # rows of points along a line, joined, in lengths short enough to pack
    n=len(R_[0]); a=R_[0]; d=np.linalg.norm(np.roll(a,-1,0)-a,axis=1); m=n if closed else n-1; s=0; run=[]; al=[]
    for i in range(m):
        if keep is not None and not keep((a[i]+a[(i+1)%n])/2):
            if run: al.append(run); run=[]; s=0
            continue
        run.append(i); s+=d[i]
        if s>cut: al.append(run); run=[]; s=0
    if run: al.append(run)
    for r in al:
        ix=r+[(r[-1]+1)%n]; k=len(ix)
        for j in range(len(R_)-1):
            if j and pids[j]==pids[j-1]: continue
            e=j+1
            while e<len(pids) and pids[e]==pids[j]: e+=1
            v=np.concatenate([R_[q][ix] for q in range(j,e+1)]); nn=np.concatenate([N_[q][ix] for q in range(j,e+1)]); f=[]
            for q in range(e-j):
                for i in range(k-1): f.append((q*k+i,q*k+i+1,(q+1)*k+i+1,(q+1)*k+i))
            f=np.array(f); t=v[f]; fn=np.cross(t[:,1]-t[:,0],t[:,3]-t[:,0]); fl=(fn*nn[f].mean(1)).sum(1)<0; f[fl]=f[fl][:,::-1]; raw(p,v,f,nn,pids[j],w)
def bead(p,dom,l,prof,pid,closed=True,w=.8,keep=None,cut=1.1):      # rubber, trim, gutter: a section (across, proud) carried along a line on the skin
    l=ccw(l) if closed else np.asarray(l); C0=dom(l); n=grad(C0); t=np.roll(C0,-1,0)-np.roll(C0,1,0)
    if not closed: t[0]=C0[1]-C0[0]; t[-1]=C0[-1]-C0[-2]
    t/=np.linalg.norm(t,axis=1,keepdims=True); o=np.cross(t,n); R_=[C0+o*a+n*b for a,b in prof]; pf=np.array(prof); N_=[]
    for i in range(len(pf)): d=pf[min(i+1,len(pf)-1)]-pf[max(i-1,0)]; d=d/np.linalg.norm(d); N_.append(o*-d[1]+n*d[0])
    if (np.array([b for a,b in prof]).max()>0) and sum((N_[len(pf)//2]*n).sum(1))<0: N_=[-q for q in N_]
    strip(p,R_,N_,[pid]*(len(prof)-1),w,closed,keep,cut)
SEAL=[(-.013,0),(-.011,.0055),(-.003,.0075),(.007,.0055),(.011,-.004)]
def cr(L,r,st=.16,n=4): return dense(rnd2(L,r,n),st)
def arch(i,g=0.,n=26):      # wheel opening down to below the sill
    a=np.linspace(-.02,pi+.02,n); r=RA+g; ya,za=YA[i],ZA[i]; L=[(sy(ya)+r*math.cos(t),za+r*math.sin(t)*(1.)) for t in a]; return np.array(L+[(L[-1][0],.30),(L[0][0],.30)])
yv=lambda *a:np.array(sorted(set(np.round(np.concatenate(a),4))))
SV=yv(np.linspace(0,S1,6),np.linspace(S1,S2,8),np.linspace(S2,S3,28),np.linspace(S3,S4,9),np.linspace(S4,S5,6)); ZV=yv(np.linspace(.42,1.88,13))
fdoor=lambda:(lambda P0:np.array(P0))([])
def layout(sg):      # outlines on one flank, in (s,z)
    o={}; u=np.linspace(0,1.35,60); pl=unpath(pillar(u,sg)); i=int(np.argmax(pl[:,1]>=ZD)); a=pl[:i+1].copy(); t=(ZD-pl[i-1,1])/(pl[i,1]-pl[i-1,1]); a[-1]=pl[i-1]+(pl[i]-pl[i-1])*t; o["pillar"]=a; o["ztop"]=u[i-1]+(u[i]-u[i-1])*t
    yf=lambda z,g:np.interp(z,a[:,1],a[:,0])+g      # so far behind the pillar's edge
    zc=1.215; o["door"]=cr([(sy(-1.205),.452),(sy(-.265),.452),(sy(-.265),1.812),(yf(1.812,.085),1.812),(yf(1.30,.082),1.30),(yf(1.215,.10),1.215),(sy(-1.225),1.12),(sy(-1.225),.80)],[.05,.045,.05,.10,.3,.05,.10,.3],.13); o["win"]=cr([(yf(1.232,.175),1.232),(sy(-.345),1.232),(sy(-.345),1.748),(yf(1.748,.150),1.748)],[.045,.05,.055,.06],.14,6)
    if sg<0: o["cargo1"]=cr([(sy(-.395+.012),.452),(sy(.282),.452),(sy(.282),1.812),(sy(-.383),1.812)],.045,.13); o["cargo2"]=cr([(sy(.292),.452),(sy(.960),.452),(sy(.960),1.812),(sy(.292),1.812)],.045,.13)
    else: o["fuel"]=cr([(sy(.98),.895),(sy(1.13),.895),(sy(1.13),1.045),(sy(.98),1.045)],.030,.03)
    o["rdoor"]=cr([(S5-.775,.560),(S5-.003,.560),(S5-.003,1.800),(S5-.750,1.800)],[.05,.012,.012,.06],.13); o["rwin"]=cr([(S5-.655,1.250),(S5-.090,1.250),(S5-.090,1.715),(S5-.635,1.715)],.055,.14,6); o["grille"]=np.array([(-.1,.722),(.792,.722),(.792,.980),(-.1,.980)]); o["grille"]=np.concatenate([[(-.1,.722)],cr([(-.1,.722),(.800,.722),(.800,.985),(-.1,.985)],[0,.03,.03,0],.05)[1:]])
    return o
@S("van",2048,compose={"van_body":[("vbody",None,[Matrix()])]})
def build():
    p=P("vbody",[(1,-.80),(1,.45),(1,1.35),(0,0.)],lg=1.0); bd=K('body'); rb=K('rub',one=True); dk=K('dark',one=True); rm=K('rim',one=True); Lay={}
    for sg in(1,-1):
        o=Lay[sg]=layout(sg); dom=dwall(sg); sc=np.linspace(0,sy(SC0[1]+.012),46); cw=crest(sc,sg); cs=unpath(cw); foot=o["pillar"][0]; cs=cs[cs[:,0]<foot[0]-.008]; o["cs"]=cs
        top=np.concatenate([dense([(0,cs[0,1])]+list(map(tuple,cs[1:])),.06,False),o["pillar"],dense([(o["pillar"][-1][0]+.04,ZD),(S5,ZD)],.055,False)]); bot=dense([(S5,.462),(sy(2.16),.440),(sy(2.02),ZS),(sy(-2.0),ZS),(sy(-2.16),.45),(S1*.9,.485),(0,.490)],.055,False)
        out=np.concatenate([bot[::1],top[1:] if False else top])[::-1]; inside=lambda q,sg=sg:abs(q[0])>.0045
        keep=lambda q,sg=sg:q[0]*sg>.004 and q[2]>ZS+.002
        holes=[arch(0),arch(1),o["door"],o["rdoor"],o["grille"]]+([o["cargo1"],o["cargo2"]] if sg<0 else [o["fuel"]])
        panel(p,dom,out,bd,SV,ZV,holes,range(2,len(holes)),rim=rm,dark=dk,keep=keep,xtra=np.array([(sy(YA[i])+r*math.cos(t),ZA[i]+r*math.sin(t)) for i in(0,1) for r in(.462,.505,.56) for t in np.linspace(.12,pi-.12,17)]))
        for i in(0,1): l=ccw(arch(i)); edge(p,dom,off(l,.0022),l,rm,.030,0,.8,None,lambda q:q[2]>ZS+.004)
        panel(p,dom,o["door"],bd,SV,ZV,[o["win"]],('o',0),rim=rm)
        for k in("cargo1","cargo2","fuel"):
            if k in o: panel(p,dom,o[k],bd,SV,ZV,(),('o',),rim=rm,depth=.0008 if k!="fuel" else -.0004)
        panel(p,dom,o["rdoor"],bd,SV,ZV,[o["rwin"]],('o',0),rim=rm)
        for k in("win","rwin"): bead(p,dom,o[k],SEAL,rb)
        # the gutter: up the pillar and along the roof
        g=np.concatenate([o["pillar"][6:],dense([(o["pillar"][-1][0]+.12,ZD),(S3+.06,ZD)],.13,False)]); bead(p,dom,off(g,.011,False),[(-.012,0),(-.0115,.010),(-.008,.0130),(-.0045,.007),(.002,.0065),(.006,.0130),(.011,.0095),(.012,0)][::1],K('gut',one=True),False,.9)
    a,b=Lay[1]["cs"],Lay[-1]["cs"]; ca=dwall(1)(a); cb=dwall(-1)(b); ch=np.concatenate([cb[::-1],ca[1:]]); yh=-1.605      # bonnet: from wing to wing, back to the cowl
    i=ch[:,1]<yh; H=np.concatenate([ch[i][:,:2],dense([(ch[i][-1,0],yh),(0,yh+.012),(ch[i][0,0],yh)],.07,False)[1:-1]]); XV=yv(np.linspace(-.8,.8,13),[-.88,-.85,-.82,.82,.85,.88],[-.60,-.56,-.52,.52,.56,.60]); panel(p,dtop,H,K('hood'),XV,yv(np.linspace(-2.2,-1.6,6),[-2.42,-2.40,-2.375,-2.35,-2.31,-2.26]),(),('o',),rim=rm,dark=dk)
    pa,pb=pillar(np.linspace(0,Lay[1]["ztop"],24),1),pillar(np.linspace(0,Lay[-1]["ztop"],24),-1); un=lambda q:np.stack([q[:,0],(q-SC0)@SCT],1); sa,sb=un(dwall(1)(Lay[1]["pillar"])),un(dwall(-1)(Lay[-1]["pillar"]))
    hd=np.linspace(sa[-1,0],sb[-1,0],30); b_=SC0+SCT*(SCL-.13)-SCN*.16; bb=np.stack([np.clip(hd,-.72,.72),np.full(30,b_[1]),np.full(30,b_[2])],1); hp=shoot(bb,np.stack([(hd-bb[:,0])*2.2,np.full(30,-.62),np.full(30,.785)],1)); hp[0]=dwall(1)(Lay[1]["pillar"][-1:])[0]; hp[-1]=dwall(-1)(Lay[-1]["pillar"][-1:])[0]; hs=un(hp)
    fr=np.concatenate([sa,hs[1:-1],sb[::-1],dense([sb[0],sa[0]],.07,False)[1:-1]]); u1=hs[15,1]; ws=cr([(-.835,.045),(.835,.045),(.735,u1-.075),(-.735,u1-.075)],[.07,.07,.075,.075],.05); Lay["ws"]=ws; panel(p,dscr,fr,K('body'),np.linspace(-.95,.95,28),np.linspace(0,1.1,18),[ws],(0,),rim=rm); bead(p,dscr,ws,[(-.021,0),(-.020,.0055),(-.013,.0085),(-.002,.0088),(.008,.006),(.012,.001),(.013,-.004)],rb)
    ft=dscr(dense([sa[0],sb[0]],.07,False))[:,:2]; L=np.concatenate([dense([(ch[i][0,0],yh+.004),(0,yh+.016),(ch[i][-1,0],yh+.004)],.07,False),ca[ca[:,1]>yh+.006][:,:2],ft,cb[cb[:,1]>yh+.006][::-1][:,:2]]); panel(p,dtop,L,K('cowl'),np.linspace(-.9,.9,20),[-1.57,-1.54],(),(),depth=.0015)
    tl=lambda sg:dwall(sg)(dense([(Lay[sg]["pillar"][-1][0]+.04,ZD),(S5,ZD)],.055,False)); ra,rb_=tl(1),tl(-1); rf=np.concatenate([hp[1:-1][::-1][:,:2],hp[:1,:2],ra[:,:2],rb_[::-1][1:,:2],hp[-1:,:2]]); XR=yv(np.linspace(-.8,.8,11),[-.895,-.88,-.865,-.85,-.83,.83,.85,.865,.88,.895])
    panel(p,dtop,rf,K('roof'),XR,yv(np.linspace(-.9,2.2,18),[2.23,2.255,2.275,2.29]),lines=())
    for k in range(6): x0=-.55+.22*k; bead(p,dtop,np.array([(x0,y) for y in np.linspace(-.45,2.10,12)]),[(-.030,0),(-.016,.0070),(.016,.0070),(.030,0)],K('rib',one=True),False,.8)      # ribs that stiffen the roof
    # inside: the same skins again, 30 mm in and facing the seats, coarse
    ii=K('ins'); cz=[.6,.9,1.2,1.5]
    for sg in(1,-1):
        o=Lay[sg]; k=o["cs"]; t=np.concatenate([[k[-1]],o["pillar"][::3],o["pillar"][-1:],dense([(o["pillar"][-1][0]+.2,ZD),(S5,ZD)],.25,False)]); b=dense([(S5,.50),(k[-1][0],.50)],.3,False); panel(p,dwall(sg),np.concatenate([t,b]),ii,yv(np.linspace(1.8,S5,16),[S3+.1,S3+.2,S3+.3]),cz,[o["win"][::2],o["rwin"][::2],arch(0,.045,12),arch(1,.045,12)],(),(),depth=.030,inward=True,w=.45)
    panel(p,dscr,np.concatenate([sa[::3],sa[-1:],hs[3:-1:3],sb[::-3],sb[:1]]),ii,[],[],[ws[::2]],(),(),depth=.030,inward=True,w=.4); panel(p,dtop,np.concatenate([hp[1:-1:3][::-1][:,:2],hp[:1,:2],ra[::4,:2],rb_[::-4][:,:2],hp[-1:,:2]]),ii,np.linspace(-.7,.7,6),np.linspace(-.6,2.1,8),(),(),(),depth=.030,inward=True,w=.35)
    globals()["LAY"]=Lay; return [p.done()]
# ---- what is bolted to it: wheels, bumpers, grille, lamps, mirrors, rack, underside, seats
RT,ZX=.358,.345; TX=.846      # tyre radius, height of the hub, middle of the tread from the centre line
WH=[T3((sx*TX,YA[i],ZX))@(RZ(pi) if sx<0 else Matrix())@RX(a) for sx,i,a in((1,0,0),(-1,0,0),(1,1,0),(-1,1,0))]
def yn(x,z=.85): return float(dwall(1)(np.array([[abs(x),z]]))[0,1])
def at(sg,s,z,h=0.):      # a workplace on the skin: x along the body, y up, z out
    q=np.array([[s-.004,z],[s+.004,z],[s,z]]); c=dwall(sg)(q); n=V(grad(c[2:])[0]); t=V(c[1]-c[0]).normalized(); t=(t-n*t.dot(n)).normalized(); b=n.cross(t); 
    if b.z<0: t=-t; b=-b
    m=Matrix((t,b,n)).transposed().to_4x4(); m.translation=V(c[2])+n*h; return m
def bumper(p,s0,s1,sec,pid,cap,n=30):
    R_=[]
    for sg,ss_ in((-1,np.linspace(s1,s0,n//2)),(1,np.linspace(s0,s1,n//2)[1:])):
        for s_ in ss_: c=dwall(sg)(np.array([[s_,.50]]))[0]; g=grad(c[None])[0]*(1,1,0); g/=np.linalg.norm(g); e=1-.75*ss(.10,.0,abs(s_-s1)); R_.append([V((c[0]+g[0]*o*e,c[1]+g[1]*o*e,z)) for o,z in sec])
    p.skin(R_,pid,cap,True,50)
def ringx(p,prof,pid,n,w,sharp): o=p.skin([[V((x,r*math.cos(2*pi*i/n),r*math.sin(2*pi*i/n))) for i in range(n)] for r,x in prof],pid,(False,False),True,sharp,w); return o      # open lathe about the axle
def wheel():
    p=P("vwheel",lg=2.); rb=K('tyre',one=True); c=[(-.080,.196),(-.098,.215),(-.113,.262),(-.112,.300),(-.100,.336),(-.088,.351),(-.082,.3545)]; gr=[]
    for x in(-.044,0.,.044): gr+=[(x-.0058,.3575),(x,.3490),(x+.0058,.3575)]
    pr=c+gr+[(-a,b) for a,b in c[::-1]]; ringx(p,[(b,a) for a,b in pr],rb,40,1.,38); o=p.obs[-1]
    for v in o.data.vertices:      # it carries weight: flat where it stands, walls bulging above
        z,y=v.co.z,v.co.y; a=math.atan2(abs(y),-z); r=math.hypot(y,z); k=math.exp(-(a/.36)**2)*math.sin(pi*min(max((r-.196)/.155,0),1)); v.co.x+=math.copysign(.0125*k,v.co.x) if abs(v.co.x)>.075 else 0
        if v.co.z<-ZX: v.co.z=-ZX+.0004*0
    w=K('rim_'); bm=bmesh.new(); n=40; pf=[(.199,.094),(.2035,.099),(.200,.1035),(.193,.100),(.187,.075),(.176,.052),(.160,.046),(.151,.050),(.121,.066),(.108,.071),(.098,.070),(.090,.060),(.052,.058),(.050,.060)]; R_=[[bm.verts.new((x,r*math.cos(2*pi*i/n),r*math.sin(2*pi*i/n))) for i in range(n)] for r,x in pf]; hole=lambda i:i%5 in(1,2,3)
    for j in range(len(pf)-1):
        for i in range(n):
            if j==7 and hole(i): continue
            bm.faces.new((R_[j][i],R_[j][(i+1)%n],R_[j+1][(i+1)%n],R_[j+1][i]))
    for i in range(0,n,5):      # turned-in edges of the eight slots
        lp=[R_[7][i+1],R_[7][i+2],R_[7][i+3],R_[7][(i+4)%n],R_[8][(i+4)%n],R_[8][i+3],R_[8][i+2],R_[8][i+1]]; q=[bm.verts.new((v.co.x-.010,v.co.y,v.co.z)) for v in lp]
        for k in range(8): bm.faces.new((lp[k],lp[(k+1)%8],q[(k+1)%8],q[k]))
    bmesh.ops.recalc_face_normals(bm,faces=bm.faces)
    if sum(f.normal.x*f.calc_area() for f in bm.faces)<0: bmesh.ops.reverse_faces(bm,faces=bm.faces)
    p.add(bm,w,0,2,40,w=1.2); p.lathe([(.0,.094),(.020,.094),(.034,.088),(.042,.074),(.046,.058)][::-1],K('cap'),(0,0,0),24,(1,0,0),w=1.2)
    for i in range(5): a=2*pi*(i+.5)/5; p.lathe([(.0125,.058),(.0125,.076),(.010,.080),(0,.081)],K('nut'),(0,.071*math.cos(a),.071*math.sin(a)),6,(1,0,0),sharp=30,w=1.2)
    p.lathe([(.185,.020),(0,.034)],K('drum'),(0,0,0),20,(1,0,0),w=.5); ringx(p,[(.185,.074),(.196,-.085)],K('drum'),20,.3,60); return p.done()
def seat(p,x):
    k=K('seat'); y=-.78
    def pad(z0,z1,y0,y1,w,tilt,pid,r=.05): M=T3((x,(y0+y1)/2,(z0+z1)/2))@RX(tilt); h=((y1-y0)/2,(z1-z0)/2); bm=bmesh.new(); bmesh.ops.create_cube(bm,size=1); [setattr(v,"co",V((v.co.x*w*2,v.co.y*h[0]*2,v.co.z*h[1]*2))) for v in bm.verts]; p.add(bm,pid,r,2,60,M,w=.45)
    pad(.80,.95,y-.24,y+.26,.25,.10,k); pad(.92,1.42,y+.20,y+.34,.24,.22,k,.06); pad(1.44,1.62,y+.33,y+.43,.12,.20,k,.04); p.bar((x-.20,y-.20,.50),(x+.20,y+.24,.80),K('under'),.01,1,w=.3)
@S("vantrim",2048,compose={"van_trim":[("vtrim",None,[Matrix()]),("vwheel",None,WH),("vwheel",(1,),[])]})
def build():
    p=P("vtrim",lg=1.3); al=K('argent'); bk=K('black'); ch=K('chrome',one=True); rb=K('rubber'); un=K('under')
    # nose: frame, dividers, egg-crate, lamp pans
    def hb(x0,x1,z0,z1,d0,d1,pid,n=9,w=1.,r=.0015): R_=[[V((x,yn(x)+a,b)) for a,b in((d0,z0+r),(d0,z1-r),(d0+r,z1),(d1,z1),(d1,z0),(d0+r,z0))] for x in np.linspace(x0,x1,n)]; p.skin(R_,pid,(True,True),True,30,w)
    vb=lambda x,z0,z1,d0,d1,t,pid,w=1.:p.bar((x-t/2,yn(x)+d0,z0),(x+t/2,yn(x)+d1,z1),pid,.0015,1,w=w,skip='y+')
    hb(-.796,.796,.7245,.7425,-.006,.05,al,17); hb(-.796,.796,.9645,.9825,-.006,.05,al,17)
    for sx in(-1,1): vb(sx*.787,.735,.972,-.006,.05,.022,al); vb(sx*.517,.735,.972,-.006,.05,.022,al)
    for i in range(1,5): hb(-.506,.506,.7425+.0444*i-.0045,.7425+.0444*i+.0045,.002,.034,K('grille'),9)
    for i in range(1,14): x=-.506+1.012*i/14; vb(x,.742,.965,.010,.036,.0055,K('grille'))
    hb(-.80,.80,.715,.99,.075,.080,K('core'),5,.6)
    for sx in(-1,1):
        xs=sorted((sx*.528,sx*.776)); hb(xs[0],xs[1],.788,.800,.000,.05,al,3)
        def bowl(z0,z1,deep,kn,rr_=.018):
            y=yn(sx*.652); r=[]
            for t,sh in((0,0),(.35,.012),(.7,.030),(1,.055)): q=rr(xs[0]+.004+sh,xs[1]-.004-sh,z0+min(sh,(z1-z0)*.30),z1-min(sh,(z1-z0)*.30),rr_,3); r.append([(a,yn(a)+.014+deep*t if t<.1 else y+.020+deep*t,b) for a,b in q])
            p.skin(r,K(kn),(False,True),True,60,1.2,out=(0,-1,0))
        bowl(.802,.962,.062,'bowl'); bowl(.744,.787,.030,'bowl',.010); p.lathe([(.017,0),(.017,.018),(.013,.026),(0,.028)],K('bulb'),(sx*.652,yn(.652)+.082,.882),12,(0,-1,0)); p.lathe([(.009,0),(.009,.012),(0,.018)],K('bulb'),(sx*.652,yn(.652)+.050,.765),8,(0,-1,0),w=.6)
    # bumpers, plates
    SF=[(.012,.440),(.060,.436),(.086,.452),(.094,.480),(.090,.510),(.0885,.518),(.090,.526),(.094,.556),(.086,.588),(.060,.604),(.012,.600)][::-1]; bumper(p,0,sy(-2.03),SF,K('chrome',one=True),(True,True)); bumper(p,S5,S3-.10,[(a,b-.030) for a,b in SF],K('chrome',one=True),(True,True))
    for sx in(-1,1):
        for y0,z in((yn(.45,.5)-.094,.52),(2.4345+.0855,.49)): p.lathe([(.013,0),(.012,.004),(.007,.006),(0,.0065)],K('nut'),(sx*.47,y0+(.004 if y0<0 else -.004),z),12,(0,-1 if y0<0 else 1,0),w=.8)
    pl=[(q.x,q.y) for q in rnd([(-.1525,-.0765,0),(.1525,-.0765,0),(.1525,.0765,0),(-.1525,.0765,0)],.012,4,True)]
    p.plate([pl],(0,.0014),K('plate'),.0005,T3((0,yn(0,.5)-.0965,.530))@FRONT@Matrix(),1,w=1.6); MR=T3((0,2.4255,.728))@RZ(pi)@FRONT@RX(.02); p.plate([pl],(0,.0014),K('plate'),.0005,MR,1,w=1.6)
    for sx in(-1,1): p.nails([(sx*.09,yn(0,.5)-.0979,.593)],.005,K('nut'),n=8,h=.002); p.nails([(sx*.09,2.4275,.792)],.005,K('nut'),(0,1,0),n=8,h=.002)
    # handles, mirrors, tail lamp trays, hinges
    def handle(M,L=.118): p.tube([M@V(q) for q in((-L/2,0,-.004),(-L/2,0,.014),(-L/2+.012,0,.023),(L/2-.012,0,.023),(L/2,0,.014),(L/2,0,-.004))],.0085,ch,8,None,False,True,1.,None,50,.006); p.lathe([(.0085,0),(.0085,.016),(0,.018)],ch,M@V((L/2-.018,0,.010)),12,M.to_3x3()@V((0,0,1)))
    for sg,y,z in HAND: handle(at(sg,sy(y),z,-.001))
    handle(at(-1,S5-.085,1.00,.001),.10); p.lathe([(.011,0),(.011,.002),(.004,.0025),(0,.001)],ch,at(-1,S5-.085,.945).translation,14,(0,1,0))
    for sg in(1,-1):
        for y in(-.56,)+((.205,) if sg<0 else ()): M=at(sg,sy(y),.965); p.lathe([(.0115,-.001),(.0110,.0022),(.004,.0026),(0,.0012)],ch,M.translation,14,M.to_3x3()@V((0,0,1)))
        for z in(.70,1.05,1.66):
            M=at(sg,S5-.772,z,.004); p.lathe([(0,-.034),(.0075,-.033),(.0075,.033),(0,.034)],K('hinge'),M.translation+V((0,.006,0)),8,(0,0,1),w=.8); p.bar((-.030,-.022,-.004),(.030,.022,.003),K('hinge'),.0015,1,M=M,w=.8,skip='z-')
        x,y,z=sg*1.070,-1.185,1.385; a=sg*.12      # mirror head: a rubbed black shell, the glass looking aft
        M=T3((x,y,z))@RZ(a); sh=lambda k,yy,r:[tuple(M@V((u,yy,v))) for u,v in rr(-.083*k,.083*k,-.118*k,.118*k,r,4)]; p.skin([sh(.55,-.052,.03),sh(.86,-.040,.03),sh(.98,-.018,.026),sh(1.,.012,.024),sh(.97,.018,.022),sh(.93,.017,.020)],bk,(True,False),True,45,1.1); p.skin([sh(.94,.0135,.02),sh(.93,.0135,.02)],K('mirror'),(False,True),True,30,1.1)
        c=V(dwall(sg)(np.array([[sy(-1.135),1.165]]))[0]); d=V(dwall(sg)(np.array([[sy(-1.05),1.09]]))[0]); p.tube([c,c+V((sg*.045,-.01,.02)),(x,y-.02,z-.16),(x,y-.02,z-.06)],.0085,bk,8); p.tube([d,d+V((sg*.05,-.02,.0)),(x+sg*.02,y-.018,z-.17),(x+sg*.02,y-.018,z-.06)],.0070,bk,8)
        for q in(c,d): M=at(sg,*unpath(np.array([q]))[0]); p.lathe([(.024,0),(.023,.005),(.010,.009),(0,.010)],bk,M.translation,14,M.to_3x3()@V((0,0,1)))
        lp=cr([(S4-.150,.800),(S4-.042,.800),(S4-.042,1.100),(S4-.150,1.100)],.016,.06); panel(p,dwall(sg),lp,K('bowl'),[S4-.12,S4-.09,S4-.07],[.85,.9,.95,1.0,1.05],(),('o',),depth=-.004,deep=.006,w=1.,rw=.6)
    # wipers on the glass
    for x0,x1 in((-.14,-.74),(.50,-.10)):
        q=[dscr(np.array([[x0,.012]]))[0]+SCN*.012,dscr(np.array([[x0-.10,.045]]))[0]+SCN*.030,dscr(np.array([[(x0+x1)/2-.02,.082]]))[0]+SCN*.022]; p.tube([V(i) for i in q],.0045,bk,6); b=[V(dscr(np.array([[x0-.04+(x1-x0)*t,.068+.030*t]]))[0]+SCN*.011) for t in np.linspace(0,1,7)]; p.tube(b,.0030,K('rubber'),4,r2=.007,up=tuple(SCN),sharp=30); p.tube([v+V(SCN)*.009 for v in b],.0035,bk,4); p.lathe([(.013,-.012),(.012,.012),(0,.016)],bk,tuple(q[0]),10,tuple(SCN))
    # rack on the gutters, a ladder and the spare on it
    Z=2.100; ir=K('rackp',one=True); p.tube(rnd([(-.68,-.55,Z),(.68,-.55,Z),(.68,2.18,Z),(-.68,2.18,Z)],.09,4,True),.0125,ir,8,closed=True)
    for y in(-.33,.42,1.17,1.95):
        p.tube([(-.68,y,Z),(.68,y,Z)],.011,ir,8)
        for sx in(-1,1): g=dwall(sx)(np.array([[sy(y),ZD-.004]]))[0]; p.tube(rnd([(sx*.68,y,Z),(sx*.80,y,Z-.030),(g[0]+sx*.012,y,g[2]+.030),(g[0]+sx*.012,y,g[2]-.004)],.03,3),.0095,ir,8); p.bar((g[0]+sx*.012-.012,y-.024,g[2]-.012),(g[0]+sx*.012+.012,y+.024,g[2]+.026),K('rackp'),.003,1,w=.7)
    a_=K('alu'); lz=Z+.0125
    for x in(-.47,-.11): p.bar((x-.0125,-.50,lz),(x+.0125,2.30,lz+.066),K('alu',ax='y'),.003,1,w=.8)
    for k in range(10): p.tube([(-.462,-.33+k*.28,lz+.034),(-.118,-.33+k*.28,lz+.034)],.0135,a_,8,cap=False)
    for y in(-.345,1.155): p.tube(rnd([(-.50,y,lz+.02),(-.50,y+.004,lz+.075),(-.08,y-.004,lz+.075),(-.08,y,lz+.02),(-.10,y,Z-.018),(-.48,y,Z-.018)],.02,2,True),.0045,K('ropy',one=True),6,closed=True)
    # underneath: pan, rails, axles, tired springs, pipe and silencer, wheel wells
    for y0,y1 in((-2.28,-2.12),(-1.19,1.19),(2.12,2.36)): p.bar((-.90,y0,.41),(.90,y1,.47),un,.004,1,w=.25)
    for sx in(-1,1): p.bar((sx*.42-.035,-2.36,.29),(sx*.42+.035,2.38,.41),un,.006,1,w=.25)
    p.tube([(-.76,1.655,ZX),(.76,1.655,ZX)],.038,un,10,w=.4); p.lathe([(0,-.12),(.09,-.09),(.125,0),(.09,.09),(0,.11)],un,(.05,1.655,ZX),16,(0,1,0),w=.4); p.bar((-.72,-1.71,.24),(.72,-1.60,.32),un,.01,1,w=.3)
    for sx in(-1,1):
        for k,(l,t) in enumerate(((.62,0),(.46,.010),(.30,.020))): p.tube([(sx*.60,1.655+l*u,.285-t+.075*(l*u/.62)**2) for u in np.linspace(-1,1,7)],.030,K('leafs'),4,r2=.006,up=(0,0,1),sharp=30,w=.5)
        p.bar((sx*.965-.13,2.105,.075),(sx*.965-.13+.24 if sx<0 else sx*.965+.012,2.114,.40),K('rubber'),.002,1,w=.7) if sx>0 else p.bar((-.977,2.105,.085),(-.735,2.114,.40),K('rubber'),.002,1,w=.7)
        for i in(0,1):
            R_=[[V((sx*x,YA[i]+(RA+.018)*math.cos(t),ZA[i]+(RA+.018)*math.sin(t))) for t in np.linspace(-.12,pi+.12,15)] for x in(.985 if False else .955,.60)]; p.skin(R_,un,(False,False),False,60,.35,out=(0,0,-1)); c=[V((sx*.60,YA[i]+(RA+.018)*math.cos(t),ZA[i]+(RA+.018)*math.sin(t))) for t in np.linspace(-.12,pi+.12,15)]; bm=bmesh.new(); f=bm.faces.new([bm.verts.new(q) for q in c]); f.normal_update(); (f.normal_flip() if f.normal.x*sx<0 else 0); p.add(bm,un,w=.35)
    p.tube(rnd([(-.25,-1.1,.30),(-.25,.30,.27),(-.30,1.15,.27),(-.52,1.28,.45),(-.52,2.02,.45),(-.70,2.16,.30),(-.90,2.20,.262)],.10,3),.027,K('pipe',one=True),10,w=.6,cap=False); p.lathe([(0,-.29),(.06,-.285),(.082,-.265),(.082,.265),(.06,.285),(0,.29)],K('pipe'),(-.27,.62,.275),16,(0,1,0),scale=(1.35,.85),w=.6); p.bar((.20,.25,.24),(.78,1.05,.40),un,.03,2,w=.4)
    # cab: seats, dash, wheel, floor
    p.bar((-.92,-1.17,.49),(.92,1.19,.505),K('floor'),.001,1,w=.45,skip='z-'); p.bar((-.60,-1.46,.49),(.60,-1.17,.505),K('floor'),.001,1,w=.45,skip='z-'); p.bar((-.60,1.19,.49),(.60,2.38,.505),K('floor'),.001,1,w=.45,skip='z-'); p.bar((-.86,-1.49,.50),(.86,-1.45,1.10),K('dash'),.004,1,w=.35)
    p.skin([[V((x,y,z)) for y,z in((-1.50,.84),(-1.24,.86),(-1.17,.93),(-1.165,1.08),(-1.20,1.145),(-1.30,1.17),(-1.50,1.19))] for x in np.linspace(-.90,.90,7)],K('dash'),(True,True),True,40,.7); p.skin([[V((.44+a*.19,y,z)) for y,z in((-1.30,1.16),(-1.17,1.14),(-1.155,1.20),(-1.19,1.235),(-1.30,1.225))] for a in(-1,-.9,.9,1)],K('dash'),(True,True),True,40,.7)
    seat(p,.44); seat(p,-.44); c=V((.44,-1.02,1.10)); ax=V((0,.80,.60)).normalized(); u=V((1,0,0)); v=ax.cross(u); p.tube([c+u*.195*math.cos(t)+v*.195*math.sin(t) for t in np.linspace(0,2*pi,28,endpoint=False)],.0125,bk,8,closed=True); p.tube([c-u*.19,c-ax*.03,c+u*.19],.011,bk,6); p.tube([c-ax*.02,c-ax*.32],.022,bk,8); p.lathe([(.05,-.03),(.048,.0),(0,.008)],bk,tuple(c-ax*.02),14,tuple(ax))
    w=wheel(); return [p.done(),w]
# ---- its paint: one drawing per flank, unrolled round the body at 4 mm, tells where the seams are and what has run down from them
def n2(ny,nx,beta,seed,ay=1.,ax=1.):      # flat cloud, 0..1
    r=np.random.default_rng(seed); f=np.fft.rfft2(r.standard_normal((ny,nx))); ky=np.fft.fftfreq(ny)*ny*ay; kx=np.fft.rfftfreq(nx)*nx*ax*ny/nx; Q=np.hypot(ky[:,None],kx[None]); Q[0,0]=1; f*=Q**-beta; f[Q<1.5]=0; v=np.fft.irfft2(f,s=(ny,nx)); return np.clip(.5+(v-v.mean())/v.std()*.19,0,1).astype(F32)
def segd(X_,Y,L,closed=True):      # distance to an outline
    d=np.full(X_.shape,9.,F32); L=np.asarray(L); B=np.roll(L,-1,0)
    for (x0,y0),(x1,y1) in list(zip(L,B))[:len(L) if closed else -1]: dx,dy=x1-x0,y1-y0; t=np.clip(((X_-x0)*dx+(Y-y0)*dy)/(dx*dx+dy*dy+1e-12),0,1); d=np.minimum(d,np.hypot(X_-x0-t*dx,Y-y0-t*dy))
    return d
def runs(src,keep_):      # let it run: each row takes what is left of the row above
    o=src.copy()
    for i in range(len(o)-2,-1,-1): o[i]=np.maximum(o[i],o[i+1]*keep_[i])
    return o
class Flank:
    E=.004
    def __init__(f,sg,o,seed):
        E=f.E; f.nx,f.ny=int(S5/E)+2,int(2.0/E); s_,z=np.meshgrid(np.arange(f.nx)*E,np.arange(f.ny)*E+.10); s_=s_.astype(F32); z=z.astype(F32); r=np.random.default_rng(seed); A=n2(f.ny,f.nx,1.5,seed); B=n2(f.ny,f.nx,1.1,seed+1); Cn=n2(f.ny,f.nx,.7,seed+2); W=n2(f.ny,f.nx,1.0,seed+3,14.,1.)      # W: tall thin streaks
        f.gap=np.full(s_.shape,9.,F32); lo=np.zeros_like(s_)
        for k in("door","cargo1","cargo2","rdoor","fuel"):
            if k in o: d=segd(s_,z,o[k]); f.gap=np.minimum(f.gap,d); lo=np.maximum(lo,(d<.022)*(ss(.62,.47,z) if k!="fuel" else .6))
        ar=np.minimum(*[np.hypot(s_-sy(YA[i]),z-ZA[i])-RA for i in(0,1)]); ar=np.where(z<ZA[0]-.02,9.,ar); w0=segd(s_,z,o["win"]); w1=segd(s_,z,o["rwin"]); f.glass=np.minimum(w0,w1); rail=abs(z-ZD+.004)
        T=A*.62+B*.38; k=np.maximum.reduce([ss(.095,.0,ar)*.40,ss(.60,.40,z)*.30,lo*.26,ss(.045,.0,rail)*.16*(s_>S2+.7),ss(.03,.004,f.gap)*.10,ss(.035,.008,f.glass)*.13,ss(.03,.0,abs(z-1.138))*.07]); f.rust=ss(.845,.870,T+k); f.blis=ss(.785,.845,T+k)
        st=np.zeros_like(s_)      # stone chips and rust pips, thick on the nose and behind the wheels
        for _ in range(300):
            a=r.random(); x=r.random()**1.6*S2*1.1 if a<.55 else(sy(-1.2)+r.random()**2*.8 if a<.75 else(sy(2.1)+r.random()*.3 if a<.85 else r.random()*S5)); y=.42+r.random()**1.4*(.75 if a<.85 else 1.4); q=.0018+.0045*r.random()**3; i,j=int(x/E),int((y-.10)/E); m=slice(max(j-4,0),j+5),slice(max(i-4,0),i+5); st[m]=np.maximum(st[m],ss(q+.003,q,np.hypot(s_[m]-x,z[m]-y)*(1+.6*(Cn[m]-.5))))
        f.chip=st; sc=np.zeros_like(s_)
        for a in DENT:      # where something hit hard the paint cracked off
            if a[0]==sg and a[5]>.0055: d=np.hypot((s_-sy(a[1]))/a[3],(z-a[2])/a[4]); sc=np.maximum(sc,ss(.74,.77,B*.6+Cn*.25+.36*ss(.6,.0,d)))
        f.sc=sc; src=np.clip(f.rust*ss(.25,.75,Cn*.5+B*.5)+st*.8+sc*.5,0,1); f.run=runs(src*ss(.30,.62,W),.984+.0145*W)*ss(.36,.60,W)
        dirt=np.maximum.reduce([(rail<.012)*.9,(f.glass<.020)*.8,(abs(z-1.128)<.006)*.5,(f.gap<.006)*.55]+[(rrd(s_,z,sy(q[1])-.07,sy(q[1])+.07,q[2]-.03,q[2]+.03,.02)<.004)*.8 for q in HAND if q[0]==sg]).astype(F32); f.dirt=runs(dirt*ss(.30,.70,W),.988+.010*W)
        for k in("gap","rust","blis","chip","sc","run","dirt","glass"): setattr(f,k,f.soft(getattr(f,k)) if k in("run","dirt") else getattr(f,k))
    def soft(f,a): return (a*2+np.roll(a,1,1)+np.roll(a,-1,1))/4
    def at(f,k,s_,z): a=getattr(f,k); u=np.clip(s_/f.E,0,f.nx-1.01); v=np.clip((z-.10)/f.E,0,f.ny-1.01); i,j=u.astype(int),v.astype(int); u=u-i; v=v-j; return ((a[j,i]*(1-u)+a[j,i+1]*u)*(1-v)+(a[j+1,i]*(1-u)+a[j+1,i+1]*u)*v).astype(F32)
TEAL=C(.215,.285,.292); CHALK=C(.415,.452,.442); PRIM=C(.40,.33,.29); FILM=C(.385,.345,.285)
def film(x,q,k=1.):      # what the road throws up: thick below the doors, thickest behind the wheels, wiped thin by rain
    z=x.z[q]; y=x.y[q]; b=sum(ss(.55,.0,y-ya-RA*.8)*(y>ya+.2)*.22 for ya in YA); a=x.n(.30,91,1.6,q)-.5; c=x.n(.020,92,1.1,q)-.5; w=np.clip(ss(.98,.40,z-b-a*.42)*.88+c*.55*ss(1.2,.5,z)+(x.n(.05,93,1.2,q,(1,1,.12))-.5)*.35*ss(1.1,.5,z),0,.93)*k; x.mix(q,w*.86,FILM*(.88+.24*x.n(.08,94,q=q))[:,None],.88,0.,.00012); return w
@S("van",2048)
def paint(x):
    q=x.on('body','rim','gut','hood','cowl','roof','rib'); P_=x.P[q]; n=len(q); up=ss(.35,.92,x.nz[q]); a=x.n(.9,1,1.9,q); b=x.n(.10,2,1.5,q); c=x.n(.009,3,.9,q); sq=unpath(P_); s_,z=sq.T; L=P_[:,0]>=0
    x.c[q]=TEAL*(1+(a-.5)*.14+(b-.5)*.07)[:,None]; x.r[q]=.27+(b-.5)*.14; x.m[q]=0
    fade=np.clip(up*1.05+ss(1.0,1.9,z)*.20+(a-.5)*.5*up+(b-.5)*.35+.08,0,1); x.mix(q,fade*.92,CHALK*(.94+.12*c)[:,None],.70); x.r[q]+=(c-.5)*.10*up
    F_={1:Flank(1,LAY[1],11),-1:Flank(-1,LAY[-1],12)}; g=lambda k:np.where(L,F_[1].at(k,s_,z),F_[-1].at(k,s_,z)); fl=np.isin(x.kind[x.pid[q]],('body','rim'))&(x.nz[q]<.72)
    # sign writing taken off with a heat gun: the paint beneath never faded
    for sg,ax in((1,(0,1,0)),(-1,(0,-1,0))):
        cv=Cv(1.9,.42,.002); im=np.maximum.reduce([cv.text("MARSH & DAUGHTER",.128,(0,.075),"Copperplate.ttc"),cv.text("PIANO TUNING  \u2022  REPAIRS",.066,(0,-.040),"Copperplate.ttc"),cv.text("555-0142",.066,(0,-.130),"Copperplate.ttc")]); w=x.decal(im,cv,(sg*.98,.86 if sg>0 else .78,1.005 if sg>0 else 1.005),ax,(0,0,1),q,.20)*(P_[:,0]*sg>0)*(.45+.75*ss(.30,.62,b)); x.mul(q,w,(.70,.73,.74)); x.r[q]-=w*.06; x.h[q]-=w*.00008
    # roof and bonnet: clear coat gone in maps, primer grinning through, rust pips, black tree dirt
    top=up*(z>.98); d,i=x.cells(.05,4,q,wob=1.2); m=a*.40+x.n(.22,5,1.7,q)*.45+c*.15; w=ss(.635,.655,m)*top; x.mix(q,w*.85,PRIM*(.95+.2*c)[:,None],.78,None,-.00012); x.mix(q,ss(.555,.635,m)*(1-w)*top*.7,CHALK*1.10,.80); w2=ss(.715,.735,m+x.n(.012,6,1.,q)*.10-.05)*top; x.rust(q,w2,7,1.05)
    d,i=x.cells(.030,8,q); pip=ss(.955,.975,i)*ss(.42,.62,d)*top; x.rust(q,pip,9); x.mul(q,top*ss(.50,.75,x.n(.035,10,1.2,q))*.42,(.52,.52,.46)); e=ss(.02,.0,abs(P_[:,1]+1.605))*top; x.mul(q,e*.7,(.35,.33,.29))
    # flanks
    R_,B_,Ch,Sc=[g(k)*fl for k in("rust","blis","chip","sc")]; x.h[q]+=np.where(fl,relief(P_),0)+(x.n(.42,12,1.9,q)-.5)*.0022*(x.kind[x.pid[q]]!='rim'); x.h[q]+=(c-.5)*.00004      # sheet metal is never flat: slow waves in it
    x.h[q]+=B_*(1-R_)*(x.n(.012,13,1.,q))*.0006; x.mix(q,B_*(1-R_)*.35,(.33,.30,.25),.55); Rn=g("run")*fl; x.mix(q,Rn*.62,C(.36,.205,.115)*(.85+.3*c)[:,None],.62); x.mul(q,g("dirt")*fl*(1-R_)*.45,(.42,.40,.36))
    w=np.clip(np.maximum(R_,Ch),0,1); x.rust(q,w,14,1.0); x.h[q]-=w*.00016; ha=np.clip(B_-R_,0,1)*ss(.45,.65,c*.5+b*.5); x.mix(q,ha*.35,PRIM); x.mix(q,Sc*(1-R_)*.9,PRIM*1.05,.7); x.rust(q,ss(.50,.60,Sc*b*1.2),15)
    d=segd  # scrapes along the flank, bright where they are new
    r=random.Random(5); sg_=[]
    for _ in range(46): y=r.uniform(-1.9,2.1); zz=r.uniform(.5,1.75); l=r.uniform(.03,.32); sg_.append((y,zz,y+l*r.choice((-1,1)),zz+l*r.uniform(-.12,.12),r.uniform(.0004,.0014)))
    for sd in(1,-1): t=q[(P_[:,0]*sd>0)&fl]; w=strokes(x,t,sg_[::2] if sd>0 else sg_[1::2],(1,2)); x.mix(t,w*.55,CHALK*1.12,.6,None,-.0001)
    gp=g("gap")*1.; w=ss(.010,.001,gp)*fl; x.mul(q,w*.55,(.42,.40,.36)); film(x,q,1.); x.hollow(q,.7); k=x.on('rim'); x.mul(k,np.full(len(k),.45),(.55,.53,.50)); k=x.on('gut'); x.rust(k,ss(.58,.66,x.n(.06,16,1.3,k)+x.crev[k]*.18)*(x.z[k]>1.2),17); x.mul(k,x.crev[k],(.35,.33,.30))
    q=x.on('dark'); x.c[q]=(.055,.052,.050); x.r[q]=.95; q=x.on('rub'); b=x.n(.03,20,1.3,q); x.c[q]=C(.085,.084,.082)*(.8+.5*b)[:,None]; x.r[q]=.62+.2*b; x.mix(q,ss(.35,.75,b+x.up[q]*.25)*.45,(.27,.26,.235),.9); d,i=x.cells(.006,21,q); x.h[q]-=(1-ss(.02,.1,d))*.00016
    q=x.on('ins'); b=x.n(.2,22,1.6,q); x.c[q]=C(.40,.385,.35)*(.75+.5*b)[:,None]; x.r[q]=.8; x.mul(q,ss(.62,.68,x.n(.4,23,1.8,q)),(.62,.52,.40)); x.h[q]+=.004*ss(.30,.36,abs(((x.y[q]/.42)%1)-.5))
@S("vantrim",2048)
def paint(x):
    def base(k,c,r,m=0.,v=.25,sz=.05,sd=0): q=x.on(*k); b=x.n(sz,sd+40,1.5,q); f=x.n(.006,sd+41,.9,q); x.c[q]=C(*c)*(1+(b-.5)*v*2+(f-.5)*v*.5)[:,None]; x.r[q]=r+(b-.5)*.2+(f-.5)*.1; x.m[q]=m; x.h[q]+=(f-.5)*.00006; return q,b,f
    q,b,f=base(('argent',),(.47,.475,.47),.50,.25); x.mix(q,ss(.55,.63,b*.6+f*.2+x.edge[q]*.25)*.85,(.12,.12,.12),.6,0.); x.hollow(q,1.)
    q,b,f=base(('grille',),(.115,.115,.113),.62); x.mix(q,x.edge[q]*.5+.18*b,(.33,.33,.32),.8); q,b,f=base(('core',),(.062,.060,.058),.85); x.h[q]+=.0009*ss(.2,.5,abs((x.z[q]/.009)%1-.5)); x.mul(q,ss(.48,.5,abs((x.x[q]/.0022)%1-.5)),(.5,.5,.5))
    q,b,f=base(('bowl',),(.66,.65,.62),.24,.90,.12); x.mix(q,ss(.5,.72,b*.7+f*.3)*.6,(.35,.31,.25),.6,.35); x.mix(q,ss(.52,.58,b+(.90-x.z[q])*1.2-.02)*.5,(.28,.20,.13),.8,.1); q,b,f=base(('bulb',),(.72,.70,.64),.12,.1)
    # chrome: bright, hazed with pin-rust that joins up into maps along the lower lip
    q,b,f=base(('chrome','nut'),(.60,.605,.60),.13,1.,.05); g_=x.n(.25,42,1.7,q); x.r[q]+=ss(.35,.7,b)*.12; d,i=x.cells(.006,43,q); lo=ss(.50,.44,x.z[q]); pi_=ss(.74,.88,i+(g_-.5)*.9+lo*.25-.1)*ss(.12,.5,d); x.mix(q,pi_*.8,(.27,.15,.085),.8,.05,.00006); m=ss(.655,.69,g_*.6+f*.25+lo*.13+x.crev[q]*.2); x.rust(q,m,44); x.mix(q,ss(.45,.8,b)*.30,(.40,.37,.32),.6,.4)
    r=random.Random(9); w=strokes(x,q,[(a,z,a+r.uniform(-.09,.09),z+r.uniform(-.015,.015),r.uniform(.0003,.001)) for a,z in[(r.uniform(-.9,.9),r.uniform(.42,.62)) for _ in range(60)]],(0,2)); x.mix(q,w*.5,(.30,.25,.20),.5,.6,-.0001)
    # number plates: embossed, one missing a corner of its paint
    q=x.on('plate'); x.c[q]=(.70,.70,.665); x.r[q]=.38; x.m[q]=0
    for o,ax in(((0,yn(0,.5)-.0965,.530),(1,0,0)),((0,2.4255,.728),(-1,0,0))):
        cv=Cv(.305,.153,.0006); num=cv.text("KD\u2022417",.098,(0,-.010),"DIN Condensed Bold.ttf",sx=1.15); s1=cv.text("NEW ENGLAND",.024,(0,.0555),"Copperplate.ttc"); s2=cv.text("COMMERCIAL   APR 91",.013,(0,-.0635),"DIN Condensed Bold.ttf"); bd=np.clip(1-abs(rrd(cv.x,cv.y,-.146,.146,-.070,.070,.010))/.0015,0,1).astype(F32); w=x.decal(np.maximum(num,np.maximum(s1,s2)),cv,o,ax,(0,0,1),q,.02); e=x.decal(np.maximum(num,bd),cv,o,ax,(0,0,1),q,.02); x.mix(q,w*(1-.25*ss(.5,.7,x.n(.01,45,1.,q))),(.10,.20,.155),.4); x.h[q]+=e*.0011
    b=x.n(.03,46,1.4,q); x.mix(q,ss(.55,.85,b+x.crev[q]*.2)*.4,(.40,.36,.29),.8); x.rust(q,ss(.80,.85,b+x.edge[q]*.1),47)
    q,b,f=base(('hinge',),(.27,.36,.375),.45); x.rust(q,ss(.50,.60,b*.7+f*.2+x.edge[q]*.15+x.crev[q]*.15),48); q,b,f=base(('black',),(.10,.10,.10),.5); x.mix(q,(x.up[q]*.5+x.edge[q]*.4)*b*1.1,(.30,.30,.29),.8); x.rust(q,ss(.68,.74,b+f*.12-.05),49); q=x.on('mirror'); b=x.n(.02,50,1.3,q); x.c[q]=(.72,.74,.74); x.r[q]=.05+.25*ss(.5,.75,b); x.m[q]=1.; e=ss(.62,.72,b+x.edge[q]*.5); x.mix(q,e*.8,(.10,.09,.08),.6,.2)
    q,b,f=base(('rubber',),(.10,.099,.096),.8); x.mix(q,b*.4,(.30,.27,.23),.9)
    # rack: white paint over steel, going at every joint; ladder: dull aluminium; rope
    q=x.on('rackp'); b=x.n(.06,51,1.5,q); f=x.n(.008,52,1.,q); T=b*.6+f*.3+x.crev[q]*.18+x.edge[q]*.10; x.c[q]=C(.62,.62,.58)*(.88+.24*b)[:,None]; x.r[q]=.55; x.mix(q,ss(.46,.55,T)*.5,(.45,.35,.25),.7); x.rust(q,ss(.585,.615,T),53); x.h[q]+=ss(.605,.585,T)*.0002
    q,b,f=base(('alu',),(.52,.52,.51),.46,.75,.12); g_=x.n(.05,54,.8,q,(1,.03,1)); x.r[q]+=(g_-.5)*.2; x.mix(q,ss(.5,.75,b)*.5,(.42,.41,.39),.75,.2); x.mix(q,ss(.62,.68,x.n(.02,55,1.,q))*.7,(.60,.30,.16),.7,0.); x.mix(q,x.edge[q]*.5,(.72,.72,.71),.3,.95); q,b,f=base(('ropy',),(.40,.35,.25),.95); x.h[q]+=.0012*abs(np.sin((x.x[q]+x.y[q]+x.z[q])*420.)); x.hollow(q,1.)
    q,b,f=base(('under','drum','leafs'),(.105,.098,.090),.85); x.rust(q,ss(.52,.68,b*.7+f*.25+x.edge[q]*.1),56,.75); w=ss(.35,.75,x.n(.12,57,1.4,q)); x.mix(q,w*.55,FILM*.42,.95); q,b,f=base(('pipe',),(.28,.20,.15),.85); x.rust(q,ss(.3,.6,b),58)
    q,b,f=base(('floor',),(.20,.19,.175),.8); x.mix(q,ss(.45,.7,b)*.6,(.33,.29,.23),.95); q,b,f=base(('dash',),(.125,.130,.135),.55); x.mix(q,x.up[q]*(.3+.5*b),(.36,.345,.31),.92); d,i=x.cells(.0022,59,q); x.h[q]+=ss(0,.4,d)*.00008; pl=ss(.0,.001,-rrd(x.x[q],x.z[q],.28,.60,1.145,1.222,.01))*(x.ny[q]>.7); x.mul(q,pl*.8,(.3,.3,.3))
    q,b,f=base(('seat',),(.235,.215,.185),.82); w_=abs(((x.x[q])/.048)%1-.5); x.h[q]-=ss(.42,.5,w_)*.0025*(x.z[q]<1.42); x.mul(q,ss(.42,.5,w_)*.6*(x.z[q]<1.42),(.5,.48,.45)); x.mix(q,ss(.40,.44,w_)*(1-ss(.44,.47,w_))*0+ss(.18,.2,w_)*(1-ss(.24,.26,w_))*.35,(.36,.33,.28)); x.mix(q,ss(.6,.65,x.n(.08,60,1.6,q))*(x.nz[q]>.2),(.52,.46,.32),.95,None,-.002); x.hollow(q,1.)
    # wheels: tread blocks and sipes, moulded rings, letters worn flat; slotted steel painted white once
    q=x.on('tyre'); X_,Y,Z=x.P[q].T; R_=np.hypot(Y,Z); a=np.arctan2(Y,Z); b=x.n(.04,61,1.4,q); f=x.n(.004,62,.9,q); tr=ss(.345,.350,R_)*(abs(X_)<.088); x.c[q]=C(.098,.096,.093)*(.85+.3*b)[:,None]; x.r[q]=.80+(f-.5)*.12
    t=(a*RT/.0285+np.where(X_>0,.5,0)+X_*14)%1; gr=ss(.10,.05,abs(t-.5))*tr; t2=(a*RT/.0095+X_*30)%1; gr2=ss(.12,.05,abs(t2-.5))*tr*ss(.030,.034,abs(X_))*.5; x.h[q]-=gr*.0045+gr2*.0015; x.mul(q,np.maximum(gr,gr2),(.45,.43,.40)); side=(R_<.347)&(abs(X_)>.07)
    x.h[q]+=side*(.0011*(ss(.0015,.0006,abs(R_-.231))+ss(.0015,.0006,abs(R_-.246))+ss(.0015,.0006,abs(R_-.326)))+.0008*ss(.62,.66,abs(((a*190/2/pi)%1)-.5)*2)*ss(.330,.332,R_)*ss(.344,.342,R_))
    cv=Cv(2*pi*.286,.05,.0009); im=np.zeros_like(cv.x)
    for t_,k in(("ROAD MASTER",0),("P 235/75 R15  XL",.5)): im=np.maximum(im,cv.text(t_,.030,((k-.25)*2*pi*.286,0),"DIN Condensed Bold.ttf",sx=1.3,space=1.2))
    u=((a/(2*pi)+.5)%1)*cv.nx; v=(R_-.286+.025)/.0009; g_=side&(v>1)&(v<cv.ny-2); k=np.zeros(len(q),F32); k[g_]=im[v[g_].astype(int),np.minimum(u[g_].astype(int),cv.nx-1)]; x.h[q]+=k*.0010; x.mix(q,k*.25,(.24,.23,.22)); d,i=x.cells(.010,63,q,(1,1,1),wob=.6); x.h[q]-=side*(1-ss(.01,.07,d))*ss(.45,.65,b)*.0003; x.mix(q,(.20+.42*np.clip(b*1.3-.2+(f-.5)*.5,0,1))*(1-gr*.3)*(.55+.45*ss(.24,.33,R_)),FILM*.80,.93)
    q=x.on('rim_','cap'); b=x.n(.05,64,1.5,q); f=x.n(.007,65,1.,q); T=b*.55+f*.3+x.crev[q]*.20+x.edge[q]*.12; x.c[q]=C(.60,.595,.555)*(.88+.24*b)[:,None]; x.r[q]=.50; x.mix(q,ss(.44,.56,T)*.55,(.42,.29,.19),.75); x.rust(q,ss(.62,.65,T),66); x.h[q]+=ss(.585,.565,T)*.0002; R_=np.hypot(x.y[q],x.z[q]); x.mix(q,ss(.35,.7,b)*.5*ss(.05,.19,R_),FILM*.8,.92); x.hollow(q,1.)
    q=np.concatenate([x.on('argent','grille','bowl','hinge'),x.on('chrome','rubber','plate')]); film(x,q[x.z[q]<1.1],.55)
def alpha_set(name,objs,px,paint,comp):      # as make(), for glass: the paint also says how much stops the light
    unwrap(objs,px); b=bake(objs,px,None); x=X(b,px,list(PARTS)); x.a=np.ones(len(x.i),F32); paint(x); t=x.out(name); full=np.zeros((px*px,4),F32); full[x.i,:3]=unlift(np.clip(x.c,.012,.95),x.m+1); full[x.i,3]=np.clip(x.a,0,1); t["albedo"]=save(f"{name}_albedo",full.reshape(px,px,4),x.ok,(.2,.2,.2,.5),True,False,alpha=True); m=material("own_"+name,t,True); res=[]; by={o.name:o for o in objs}
    for n,ps in comp.items():
        M=Mesh(); [M.add(by[on],q,None,m) for on,Ms in ps for q in Ms]; res.append(M.build(n+"__"))
    for o in objs: bpy.data.objects.remove(o)
    return res
@S("van_glass",1024)
def custom():
    if "LAY" not in globals(): PARTS.clear(); [bpy.data.objects.remove(o) for o in SETS["van"]["build"]()]; PARTS.clear()
    p=P("vglass",lg=2.); W=K('wind'); Dg=K('side'); Rg=K('tail_'); H=K('head'); am=K('amber'); rd=K('red'); cl=K('clear'); no=np.zeros((0,))
    panel(p,dscr,off(ccw(LAY["ws"]),.006),W,np.linspace(-.8,.8,13),np.linspace(.1,.9,7),depth=.001,w=.9)
    for sg in(1,-1):
        o=LAY[sg]; panel(p,dwall(sg),off(ccw(o["win"]),.005),Dg,np.linspace(sy(-1.2),sy(-.35),7),[1.35,1.5,1.62],depth=.002,w=.8); panel(p,dwall(sg),off(ccw(o["rwin"]),.005),Rg,[],[1.4,1.55],depth=.002,w=.8)
        panel(p,dwall(sg),cr([(.534,.806),(.771,.806),(.771,.958),(.534,.958)],.016,.06),H,[.58,.62,.66,.70,.74],[.85,.90],(),('o',),depth=-.006,deep=.016,w=1.3); panel(p,dwall(sg),cr([(.534,.748),(.771,.748),(.771,.784),(.534,.784)],.008,.06),am,[],[],(),('o',),depth=-.004,deep=.012,w=1.3)
        for z0,z1,k in((.806,.900,cl),(.904,.972,am),(.976,1.094,rd)): panel(p,dwall(sg),cr([(S4-.144,z0),(S4-.048,z0),(S4-.048,z1),(S4-.144,z1)],.009,.04),k,[],[],(),('o',),depth=-.013,deep=.014,w=1.4)
    def paint(x):
        for k,c,a_ in(('wind',(.055,.065,.065),.30),('side',(.05,.058,.058),.38),('tail_',(.045,.05,.05),.50)):
            q=x.on(k); P_=x.P[q]; b=x.n(.20,1,1.6,q); f=x.n(.012,2,1.1,q); v=x.n(.10,3,1.2,q,(1,1,.10)); D=np.clip(.34+(b-.5)*.55+(f-.5)*.16+(v-.5)*.35+x.crev[q]*.4,0,1)
            if k=='wind':      # two arcs the wipers kept cleaner
                u=(P_-SC0)@SCT; X_=P_[:,0]; e=np.full(len(q),9.)
                for cx in(-.14,.50): r=np.hypot(X_-cx,u-.012); t=np.arctan2(u-.012,X_-cx); e=np.minimum(e,np.maximum(np.maximum(r-.60,.16-r),np.maximum(1.05-t,t-2.98)*.4))
                w=ss(.008,-.004,e); rg=ss(.010,.0,abs(e)); D=D*(1-.72*w)+rg*.28+.14*(1-w)
            else: e=segd(np.where(P_[:,1]>2.1,S5-abs(P_[:,0]),sy(P_[:,1])),P_[:,2],LAY[1]["rwin" if k=='tail_' else "win"]) if k!='tail_' else segd(unpath(P_)[:,0],P_[:,2],LAY[1]["rwin"]); D=np.clip(D+ss(.07,.0,e)*.30*b*1.4,0,1)
            x.c[q]=c; x.a[q]=a_; x.r[q]=.04; x.mix(q,np.clip(D*.95-.05,0,1),(.36,.345,.305),.62); x.a[q]=np.clip(a_+D*.42,0,.92); x.m[q]=0
        X_,Y,Z=x.P.T
        q=x.on('head'); b=x.n(.03,5,1.3,q); fl=abs(((X_[q])/.0135)%1-.5)*2; x.c[q]=(.62,.64,.63); x.r[q]=.10; x.a[q]=.20+.14*fl; x.h[q]+=.0016*(1-(2*fl-1)**2)+.0012*ss(.4,.5,abs((Z[q]/.047)%1-.5)); x.mix(q,ss(.5,.8,b)*.5,(.50,.44,.33),.5); x.a[q]+=ss(.45,.8,b)*.35+ss(.03,.0,Z[q]-.806)*.3
        for k,c in(('amber',(.62,.25,.035)),('red',(.46,.035,.030)),('clear',(.62,.62,.59))):
            q=x.on(k); b=x.n(.03,6,1.3,q); g=np.maximum(ss(.36,.48,abs((Z[q]/.0085)%1-.5)),ss(.36,.48,abs(((np.where(Y[q]>0,X_[q]+Y[q],X_[q]))/.0085)%1-.5))); x.c[q]=C(*c)*(.72+.5*(1-g))[:,None]; x.r[q]=.16; x.a[q]=.90; x.h[q]-=g*.0007; x.mix(q,ss(.45,.85,b+x.crev[q]*.4)*.45,(.42,.38,.31),.6)
    return alpha_set("van_glass",[p.done()],1024,paint,{"van_glass":[("vglass",[Matrix()])]})
FINAL["van"]=["van_body","van_trim","van_glass"]
# ==== timber and steel along the back wall: bench, tool board, pin board, shelf ======================================================
def spots(x,q,pts,ij=(0,1),rag=.35,sd=0):      # stains, moons, drips: (a,b,radius[,stretch]) -> 0..1, ragged
    A_,B=x.P[q,ij[0]],x.P[q,ij[1]]; f=x.n(.012,sd+301,1.1,q)-.5; o=np.zeros(len(q),F32)
    for t in pts:
        a,b,r=t[:3]; e=t[3] if len(t)>3 else 1.; k=np.nonzero((abs(A_-a)<r*1.6*max(e,1))&(abs(B-b)<r*1.6))[0]; d=np.hypot((A_[k]-a)/e,B[k]-b)/r+f[k]*rag*2; o[k]=np.maximum(o[k],ss(1.06,.94,d))
    return o
def carriage(p,pts,d,r=.008,k='bolt'): [p.lathe([(r,0),(r*.95,r*.25),(r*.6,r*.48),(0,r*.55)],K(k),c,14,d) for c in pts]
def screws(p,pts,d,r=.004,k='scr'): p.nails(pts,r,K(k),d,.0008,8,.8)
@S("bench",2048,floor=0.)
def build():
    p=P("workbench",[(0,-.36),(0,.40)],lg=1.0); R_=random.Random(3); y=-.34
    for i,w in enumerate((.166,.170,.168,.170)): p.bar((-1.1+R_.uniform(0,.003),y,.877+R_.uniform(-.0004,.0008)),(1.1-R_.uniform(0,.003),y+w,.915+R_.uniform(-.0006,.0006)),K('top','x','z'),.0022,2,w=1.25); y+=w+.0020
    for sx in(-1,1):
        for sy_ in(-1,1): x0=sx*.985; y0=sy_*.232; p.bar((x0-.0445,y0-.0445,.004),(x0+.0445,y0+.0445,.876),K('leg'),.0025,2,w=.8); p.bar((x0-.05,y0-.03,0),(x0+.03,y0+.034,.0045),K('shim','x','z'),.0005,1,w=.6)
        p.bar((sx*.985-.019,-.187,.742),(sx*.985+.019,.187,.876),K('rail','y','x'),.002,1,w=.7); p.bar((sx*.985-.019,-.187,.130),(sx*.985+.019,.187,.219),K('rail','y','x'),.002,1,w=.7)
    p.bar((-1.085,-.3150,.737),(1.085,-.2770,.876),K('rail','x','y'),.0025,2,w=1.1); p.bar((-1.05,.277,.737),(1.05,.315,.876),K('rail','x','y'),.002,1,w=.4); p.bar((-1.05,-.3150,.130),(1.05,-.2770,.219),K('rail','x','y'),.0025,2,w=.9); p.bar((-1.05,.277,.130),(1.05,.315,.219),K('rail','x','y'),.002,1,w=.4)
    for i in range(4): p.bar((-1.078,-.300+.152*i,.220),(1.078,-.300+.152*i+.146,.2395),K('shelf','x','z'),.0015,1,w=.7)
    p.bar((-1.1,.318,.900),(1.1,.340,1.125),K('back','x','y'),.0022,2,w=.9); p.bar((-1.1,.302,1.1105),(1.1,.345,1.130),K('back','x','z'),.0025,2,w=.7)
    carriage(p,[(sx*.985+a,-.315,z) for sx in(-1,1) for a,z in((-.018,.84),(.018,.772))],(0,-1,0)); carriage(p,[(sx*.985,-.315,.175) for sx in(-1,1)],(0,-1,0)); [p.lathe([(.0155,0),(.0155,.0014),(.0145,.0020),(.008,.002)],K('bolt'),(sx*.985+a,-.3151,z),16,(0,-1,0),w=.8) for sx in(-1,1) for a,z in((-.018,.84),(.018,.772),(0,.175))]
    y=-.34
    for i,w in enumerate((.166,.170,.168,.170)): screws(p,[(sx*.985,y+w*f,.9156) for sx in(-1,1) for f in(.25,.75)]+[(0,y+w/2,.9156)],(0,0,1)); y+=w+.002
    screws(p,[(-1.04+.52*i,.3179,z) for i in range(5) for z in(.935,1.08)],(0,-1,0))
    # power strip on the back board, its lead going down the leg
    m=K('strip'); p.bar((-.60,.279,1.003),(-.20,.318,1.047),m,.004,2,w=1.3)
    for i in range(6): p.bar((-.555+.058*i-.017,.2776,1.012),(-.555+.058*i+.017,.2795,1.038),K('sock'),.002,2,w=1.3)
    p.bar((-.222,.274,1.014),(-.207,.280,1.036),K('red'),.0015,1,w=1.3); p.tube(rnd([(-.60,.298,1.025),(-.66,.296,1.022),(-.80,.292,.985),(-1.02,.296,.932),(-1.085,.300,.922),(-1.113,.300,.90),(-1.112,.30,.45),(-1.10,.31,.06),(-1.06,.345,.02)],.05,4),.0042,K('lead',one=True),7,w=.7)
    p.bar((-.545,.235,1.010),(-.507,.279,1.040),K('sock'),.004,2,w=1.); p.tube(rnd([(-.526,.236,1.02),(-.526,.215,1.00),(-.50,.20,.93),(-.40,.21,.9195),(-.18,.26,.9195),(-.10,.285,.9195)],.03,4),.0038,K('lead',one=True),7,w=.7)
    # nailed under the top at the left end: a coffee tin of pencils? no: a steel ruler and a pencil left on the boards, offcut, wedge
    p.bar((-.62,-.20,.9150),(-.31,-.175,.9160),K('ruler','x','z'),.0003,1,w=1.5,M=RZ(.02)); M=T3((.18,-.13,.9187))@RZ(.5)@RY(pi/2); p.lathe([(0,-.09),(.0036,-.0895),(.0036,.072),(.0012,.084),(0,.086)],K('pencil'),M.translation,6,M.to_3x3()@V((0,0,1)),w=1.5,sharp=20)
    p.bar((.42,-.09,.9155),(.60,-.03,.934),K('offc','x','z'),.001,1,M=RZ(.12),w=1.2); return [p.done(None,0.)]
PINE=((.62,.475,.315),(.47,.315,.18))
def timber(x,q,e,l,sd,ring=.0075,grey=0.,soil=.35):      # bought pine gone brown in a shed
    la,fib,po=x.wood(q,e,l,ring,sd,1.,.14,.0,.55,1.3); a=x.n(.22,sd+9,1.7,q); x.r[q]=.74+(a-.5)*.14; x.mix(q,grey*(.6+.8*(a-.3)),(.36,.33,.29)); x.mul(q,ss(.35,.75,a)*soil,(.60,.54,.46)); x.mix(q,x.edge[q]*.20,C(*e)*1.08); d,i=x.cells(.24,sd+4,q,(.55,1,1),True,.35); kd=x_knot(x,q,sd)+(x.n(.02,sd+8,1.4,q)-.5)*.02; kn=ss(.050,.022,kd)
    x.mul(q,ss(.11,.04,kd)*.45,(.72,.56,.42)); x.mix(q,kn*.62,(.27,.155,.085),.55); x.mul(q,ss(.004,.0,abs(kd-.040))*.5,(.4,.32,.26)); return la,fib,po
def x_knot(x,q,sd):      # distance to the nearest knot, a few per board
    G=x.G[q]+x.off[x.pid[q]]; u=G[:,0]/.42; k=np.floor(u); h=np.sin(k*91.7+x.pid[q]*17.3+sd)*4375.85; h-=np.floor(h); h2=h*7.13%1; hw=(x.G[q]-x.mid[x.pid[q]])[:,1]; h3=h*31.7%1; return np.where(h2>.74,np.hypot(((u-k)-.2-.6*h)*.42*(.45+.4*h3),hw-(h2-.87)*.45)*(2.4+3.2*h3),9.)
@S("bench",2048,floor=0.)
def paint(x):
    R_=random.Random(8); q=x.on('leg','rail','back','shelf','shim','offc'); timber(x,q,*PINE,1,soil=.55,grey=.18); k=x.on('leg'); x.mix(k,ss(.20,.0,x.z[k])*.45,(.27,.24,.20),.9); x.hollow(q,.9)
    k=x.on('rail'); f=(x.y[k]<-.31); o=x.n(.10,41,1.6,k); x.soil(k,f*ss(.80,.876,x.z[k])*ss(.35,.6,o)*.5)
    # the top: thirty years of work
    q=x.on('top'); la,fib,po=timber(x,q,(.505,.375,.245),(.375,.245,.140),2,soil=.35); X_,Y=x.x[q],x.y[q]; up=x.nz[q]>.7; a=x.n(.35,42,1.7,q); b=x.n(.06,43,1.4,q); c=x.n(.007,44,.9,q); wk=ss(1.0,.25,np.hypot((X_-.25)/.95,(Y+.12)/.42)+(a-.5)*.9); x.mul(q,wk*.60,(.66,.58,.50)); x.r[q]-=wk*.12
    oil=ss(.625,.66,a*.55+b*.35+c*.12+.10*wk)*up; x.mix(q,oil*.62,(.125,.095,.070),.36); st=[(R_.uniform(-.2,1.0),R_.uniform(-.3,.2),R_.uniform(.012,.05)) for _ in range(16)]; w=spots(x,q,st,sd=1); x.mix(q,w*.5*up,(.14,.10,.075),.42)
    rg=np.zeros(len(q),F32)
    for cx,cy,r in((-.72,-.10,.042),(-.70,-.055,.042),(.12,.10,.040),(-.28,.05,.083),(.70,.08,.083)): rg=np.maximum(rg,ss(.004,.001,abs(np.hypot(X_-cx,Y-cy)-r+(b-.5)*.004))*ss(.35,.55,x.n(.05,45,1.4,q)))
    x.mix(q,rg*up*.6,(.115,.08,.055),.5)
    s1=[(u,-.345,u+R_.uniform(-.02,.02),-.345+R_.uniform(.015,.12),R_.uniform(.0006,.0013)) for u in[R_.gauss(.35,.38) for _ in range(46)]]; s2=[(u,v,u+l*math.cos(t),v+l*math.sin(t),R_.uniform(.0003,.0007)) for u,v,l,t in[(R_.uniform(-1.05,1.05),R_.uniform(-.32,.3),R_.uniform(.03,.34),R_.gauss(.1,.5)) for _ in range(170)]]
    w=strokes(x,q,s1)*up; x.h[q]-=w*.0019; x.mul(q,w*.75,(.36,.30,.24)); w=strokes(x,q,s2)*up; x.h[q]-=w*.00045; x.mix(q,w*.5,(.60,.46,.31)); x.mul(q,w*wk*.6,(.55,.48,.42))
    ho=spots(x,q,[(R_.gauss(.3,.42),R_.uniform(-.30,.22),R_.choice((.0022,.003,.0045))) for _ in range(70)],rag=.1,sd=2)*up; x.h[q]-=ho*.003; x.mix(q,ho*.9,(.075,.05,.035),.9)
    mo=np.zeros(len(q),F32)
    for _ in range(80): cx,cy,r,t=R_.gauss(.45,.3),R_.uniform(-.3,.18),R_.uniform(.009,.014),R_.uniform(0,6.28); d=np.hypot(X_-cx,Y-cy); mo=np.maximum(mo,ss(.0016,.0002,abs(d-r))*ss(.1,.8,((X_-cx)*math.cos(t)+(Y-cy)*math.sin(t))/r))
    x.h[q]-=mo*up*.0009; x.mul(q,mo*up*.5,(.5,.44,.38))
    for cc,n_,sd in(((.62,.61,.57),16,3),((.215,.30,.31),12,4),((.42,.085,.055),7,5),((.66,.50,.13),5,6)):
        cx,cy=R_.uniform(-.8,.8),R_.uniform(-.25,.15); w=spots(x,q,[(cx+R_.gauss(0,.10),cy+R_.gauss(0,.06),abs(R_.gauss(0,.0075))+.0015) for _ in range(n_)],rag=.25,sd=sd)*up; x.mix(q,w*(1-.4*b),cc,.42,None,.0004)
    x.mix(q,ss(.50,.64,x.n(.16,47,1.7,q)+.13*ss(.1,.33,Y))*ss(.35,.6,c)*up*.34,(.62,.50,.35),.95); x.mix(q,x.edge[q]*ss(.4,.6,b)*.55,(.60,.46,.30)); x.hollow(q,1.)
    q=x.on('shelf'); a=x.n(.2,48,1.7,q); x.mix(q,(x.nz[q]>.7)*(.25+.45*a),(.36,.33,.285),.95); q=x.on('back'); f=x.ny[q]<-.7; w=spots(x,q,[(R_.uniform(-1,1),R_.uniform(.94,1.08),R_.uniform(.004,.02)) for _ in range(18)],(0,2),sd=7)*f; x.mix(q,w*.45,(.16,.12,.09),.5)
    cv=Cv(.5,.10,.0009); im=np.maximum(cv.text("tap 5/16  -  drill F",.017,(-.05,.018),"Bradley Hand Bold.ttf"),cv.text("van  oil 6 qt",.017,(-.08,-.014),"Bradley Hand Bold.ttf")); x.mix(q,x.decal(im,cv,(.42,.318,1.03),(1,0,0),(0,0,1),q,.01)*.75,(.17,.165,.16),.5)
    q=x.on('bolt','scr'); b=x.n(.01,49,1.3,q); x.c[q]=(.46,.455,.44); x.r[q]=.45; x.m[q]=.85; x.mix(q,ss(.35,.7,b)*.6,(.27,.24,.21),.7,.3); x.rust(q,ss(.60,.68,b+x.crev[q]*.15),50); k=x.on('scr'); X_,Y=x.P[k,0],x.P[k,1]
    q=x.on('strip'); b=x.n(.03,51,1.4,q); x.c[q]=C(.60,.585,.535)*(.9+.2*b)[:,None]; x.r[q]=.45; x.mix(q,x.edge[q]*.5,(.40,.38,.34)); x.hollow(q,1.); q=x.on('sock'); x.c[q]=(.13,.125,.12); x.r[q]=.45; u=((x.x[q]+.555+.029)/.058)%1-.5; v=x.z[q]-1.025; sl=np.maximum(ss(.0012,.0006,abs(abs(u*.058)-.0062))*ss(.0042,.0036,abs(v-.003)),ss(.0026,.002,np.hypot(u*.058,v+.0075)))*(x.ny[q]<-.7); x.mul(q,sl,(.2,.2,.2)); x.h[q]-=sl*.0008; q=x.on('red'); x.c[q]=(.52,.07,.04); x.r[q]=.35; q=x.on('lead'); b=x.n(.03,52,1.4,q); x.c[q]=C(.115,.112,.108)*(.8+.4*b)[:,None]; x.r[q]=.6; x.mix(q,x.up[q]*b*.6,(.33,.31,.27),.9)
    q=x.on('ruler'); b=x.n(.02,53,1.3,q); x.c[q]=(.52,.52,.51); x.r[q]=.34+.2*b; x.m[q]=.9; u=x.x[q]*math.cos(.02)+x.y[q]*math.sin(.02); v=-x.x[q]*math.sin(.02)+x.y[q]*math.cos(.02); t=((u+.62)/.00254)%1; L_=.0035+.003*(((u+.62)/.0127)%1<.2)+.004*(((u+.62)/.0254)%1<.1); tk=ss(.30,.18,abs(t-.5))*(v>-.175-L_); x.mix(q,tk*.8,(.07,.07,.07),.6,0.); x.mix(q,ss(.6,.75,b)*.6,(.30,.19,.12),.8,.1)
    q=x.on('pencil'); x.c[q]=(.70,.47,.10); x.r[q]=.4; t=(x.P[q]-np.array((.18,-.13,.9187)))@np.array((math.cos(.5),math.sin(.5),0)); x.mix(q,(t>.073)*1.,(.66,.50,.33),.8); x.mix(q,(t>.082)*1.,(.10,.10,.10),.4); x.mix(q,(t<-.078)*1.,(.62,.30,.26),.8); x.mix(q,((t<-.068)&(t>-.079))*1.,(.55,.50,.38),.35,.9)
# ---- tool board and pin board: x is the wall, z up from the middle of the board
TOOLS=[("crowbar_01",3.45,1.72,1),("pipe_wrench",3.72,1.80,1),("hatchet",4.0,1.76,1),("cross_pein_hammer",4.22,1.78,1),("bolt_cutters_01",4.5,1.72,1),("adjustable_wrench",4.76,1.95,1),("screwdriver",4.9,1.95,1),("screwdriver",4.98,1.95,.85),("rusted_hacksaw",3.62,2.12,1)]
PX=.0015
def shadows():      # the shape each real tool throws on the board, from its own model -> list of (grid, x0, z0)
    o=[]; keep_=set(bpy.data.objects); A_=pathlib.Path(__file__).parents[2]/"game/assets/models"
    for n,gx,gy,sc in TOOLS:
        pts=[]; bpy.ops.import_scene.gltf(filepath=str(A_/n/f"{n}.gltf")); new=[q for q in bpy.data.objects if q not in keep_]; r=np.random.default_rng(1)
        for q in new:
            if q.type!='MESH': continue
            q.data.calc_loop_triangles(); M=q.matrix_world; v=np.array([(M@w.co)[:] for w in q.data.vertices]); t=np.array([f.vertices[:] for f in q.data.loop_triangles]); T_=v[t]; ar=np.linalg.norm(np.cross(T_[:,1]-T_[:,0],T_[:,2]-T_[:,0]),axis=1); i=r.choice(len(t),260000,p=ar/ar.sum()); a,b=r.random((2,260000)); f=a+b>1; a[f]=1-a[f]; b[f]=1-b[f]; pts.append(T_[i,0]+(T_[i,1]-T_[i,0])*a[:,None]+(T_[i,2]-T_[i,0])*b[:,None])
        [bpy.data.objects.remove(q) for q in new]; q=np.concatenate(pts)*sc+(gx-4.35,0,gy-1.75); x0,z0=q[:,0].min()-.03,q[:,2].min()-.03; g=np.zeros((int((q[:,2].max()+.03-z0)/PX)+1,int((q[:,0].max()+.03-x0)/PX)+1),bool); g[((q[:,2]-z0)/PX).astype(int),((q[:,0]-x0)/PX).astype(int)]=True; o.append((g,x0,z0))
    return o
def grow(g,n):
    g=g.copy()
    for i in range(n): h=g.copy(); h[1:]|=g[:-1]; h[:-1]|=g[1:]; h[:,1:]|=g[:,:-1]; h[:,:-1]|=g[:,1:]; (h.__setitem__((slice(1,None),slice(1,None)),h[1:,1:]|g[:-1,:-1]),h.__setitem__((slice(None,-1),slice(None,-1)),h[:-1,:-1]|g[1:,1:])) if i%2 else 0; g=h
    return g
PINS=[(6.62,1.84,.203,3),(6.94,1.9,.158,-4),(6.52,1.5,.15,-5),(6.8,1.46,.15,4),(7.52,1.92,.15,5),(7.24,1.76,.30,0),(7.52,1.52,.18,0),(7.14,1.36,.17,0),(6.62,1.24,.12,0)]      # what the stage pins up (x, height, its own height, turn)
NOTES=[(6.375,2.035,.105,.074,6,'bus'),(7.19,2.025,.125,.085,-3,'map'),(6.93,1.205,.074,.105,5,'rcpt'),(7.37,1.245,.090,.090,-6,'yel'),(7.655,1.235,.074,.125,3,'tick'),(7.655,1.705,.060,.088,-4,'yel2'),(6.345,1.735,.062,.095,4,'rcpt2'),(6.33,1.255,.085,.055,-8,'card')]
def hook(p,x,z,L=.042,up=.016,r=.0021): p.tube(rnd([(x,.004,z+.0254),(x,-.0085,z+.0254),(x,-.0088,z),(x,-L,z-.002),(x,-L-.012,z+up)],.006,3),r,K('hook',one=True),7,w=1.1); p.tube([(x,-.0085,z+.018),(x,-.0085,z+.004)],r*1.5,K('hook',one=True),7,w=.8)
@S("boards",2048)
def build():
    p=P("pegboard",[(0,0.)],lg=1.2); q=1; S_=globals()["SHAD"]=shadows(); G_=.0254
    p.bar((-1.1,-.0085,-.525),(1.1,-.0025,.525),K('peg','z','y'),.0008,1,w=1.); [p.bar(a,b,K('batt','x','y'),.001,1,w=.3) for a,b in(((-1.09,-.0025,.47),(1.09,.0095,.515)),((-1.09,-.0025,-.515),(1.09,.0095,-.47)),((-1.09,-.0025,-.02),(1.09,.0095,.02)))]
    screws(p,[(a,-.0085,b) for a in(-1.0635,-.53,0.,.53,1.0635) for b in(-.4955,.4955)]+[(-1.0635,-.0085,0),(1.0635,-.0085,0)],(0,-1,0),.0045); done_=set()
    for (g,x0,z0),(n,gx,gy,sc) in zip(S_,TOOLS):      # two prongs under each head
        rows=np.nonzero(g.any(1))[0]; h=len(rows); wide=[(np.nonzero(g[i])[0][[0,-1]]) for i in rows]; wd=np.array([b-a for a,b in wide])*PX
        if n=="rusted_hacksaw": at_=[(x0+.10,z0+.030+h*PX-.012),(x0+.36,z0+.030+h*PX-.012)]
        else:
            top=int(h*.80); lo=int(h*.45); j=lo+int(np.argmin(wd[lo:top])) if top>lo else h//2; k=j
            while k<h-1 and wd[k]<wd[j]*1.35+.004: k+=1
            zz=z0+(rows[0]+max(j,k-6))*PX; a,b=wide[max(j,k-6)]; at_=[(x0+a*PX-.005,zz),(x0+b*PX+.005,zz)]
        for a,b in at_:
            c=(round(a/G_)*G_,round(b/G_)*G_)
            if c not in done_: done_.add(c); hook(p,*c,.052)
    for a,b in((-1.0,.15),(-.9,.15),(-1.0,-.25),(-.75,-.35),(.85,.30),(.95,.30),(.85,.27),(1.0,-.30),(.70,-.35),(.2,-.40),(.48,-.10)): c=(round(a/G_)*G_,round(b/G_)*G_); (done_.add(c),hook(p,*c,.036)) if c not in done_ else 0
    c=P("corkboard",[(0,0.)],lg=1.2); k=K('cork','x','y'); c.bar((-.752,-.012,-.502),(.752,.012,.502),k,0,1,w=1.); f=K
    for a,b,ax in(((-.785,-.0185,-.535),(-.748,.018,.535),'z'),((.748,-.0185,-.535),(.785,.018,.535),'z')): c.bar(a,b,K('fram',ax,'y'),.0025,2,w=1.)
    for z in(-.535,.498): c.bar((-.748,-.0180,z),(.748,.018,z+.037),K('fram','x','y'),.0025,2,w=1.)
    def pin(x,z,col): M=(0,-1,.25); c.lathe([(.0008,-.008),(.0008,.0015),(.0052,.0022),(.0052,.0034),(.0030,.0046),(.0027,.0098),(.0046,.0118),(.0042,.0132),(0,.0136)],K('pin',col=col),(x,-.0172,z),10,M,w=1.6,sharp=50)
    for i,(a,b,h,t) in enumerate(PINS): u=h/2-.011; pin(a-7.0-u*math.sin(math.radians(t))*1.,b-1.62+u*math.cos(math.radians(t)),i%4)
    for i,(a,b,w,h,t,n) in enumerate(NOTES):      # slips of paper: held at the top, lifting below, one corner curled
        M=T3((a-7.0,-.0128,b-1.62))@RY(math.radians(-t)); rg=[]; r=random.Random(i); cu=r.uniform(.4,1.)*r.choice((-1,1))
        for j in range(6): v=1-j/5; rg.append([M@V((w*(u-.5),-(.0008+.011*(1-v)**2*(.5+.5*u*cu+.25)+.010*max(0,(u if cu>0 else 1-u)-.5)**2*4*(1-v)),h*(v-.5))) for u in np.linspace(0,1,6)])
        c.skin(rg,K('note',n=n,i=i),(False,False),False,60,2.4,out=(0,-1,0)); pin(a-7.0,b-1.62+h/2-.010,(i+1)%4)
    th=[(7.24,1.76+.139),(7.52,1.52+.079),(7.14,1.36+.074),(6.8,1.46+.064)]      # red wool from pin to pin
    for (a,b),(d,e) in zip(th,th[1:]): c.tube([V((a+(d-a)*t-7.0,-.0225,b+(e-b)*t-1.62-.012*4*t*(1-t))) for t in np.linspace(0,1,9)],.0011,K('wool',one=True),5,w=1.5)
    return [p.done(.010),c.done(.018)]
@S("boards",2048)
def paint(x):
    R_=random.Random(4); q=x.on('peg'); X_,Z=x.x[q],x.z[q]; f=x.ny[q]<-.7; a=x.n(.5,1,1.9,q); b=x.n(.04,2,1.4,q); c=x.n(.006,3,.8,q); fb=x.n(.02,4,.7,q,(.35,1,1)); x.c[q]=C(.445,.325,.225)*(.86+.18*a+.10*b)[:,None]; x.c[q]*=(1+(c-.5)*.22+(fb-.5)*.16)[:,None]; x.r[q]=.66+(b-.5)*.2; x.h[q]=(c-.5)*.00008
    G_=.0254; u=((X_/G_+.5)%1-.5)*G_; v=((Z/G_+.5)%1-.5)*G_; d=np.hypot(u,v)+(c-.5)*.0006; ho=ss(.0039,.0031,d)*f; rim=ss(.0056,.0036,d)*f*(1-ho)
    # felt pen round every tool, twice where the hand slipped, and paler board where the tool has hung
    ln=np.zeros(len(q),F32); pale=np.zeros(len(q),F32)
    for i,(g,x0,z0) in enumerate(SHAD):
        g1=grow(g,3); g2=grow(g1,3); g3=grow(g2,3); ed=(g3&~g2).astype(F32); fl=g1.astype(F32)
        for _ in range(2): ed=(ed*2+np.roll(ed,1,0)+np.roll(ed,-1,0)+np.roll(ed,1,1)+np.roll(ed,-1,1))/6; fl=(fl+np.roll(fl,1,0)+np.roll(fl,-1,0)+np.roll(fl,1,1)+np.roll(fl,-1,1))/5
        s_=(X_-x0)/PX+(x.n(.07,20+i,1.7,q)-.5)*5; t=(Z-z0)/PX+(x.n(.07,40+i,1.7,q)-.5)*5; k=(s_>0)&(s_<g.shape[1]-1)&(t>0)&(t<g.shape[0]-1); ii,jj=s_[k].astype(int),t[k].astype(int); ln[k]=np.maximum(ln[k],ed[jj,ii]); pale[k]=np.maximum(pale[k],fl[jj,ii])
    x.mul(q,(1-pale)*f*.22,(.72,.68,.62)); x.mix(q,np.clip(ln*1.7,0,1)*f*(.62+.6*(b-.3)),(.085,.080,.085),.5)
    cv=Cv(.5,.05,.0009); im=cv.text("PUT IT BACK",.030,(0,0),"Marker Felt.ttc" if os.path.exists("/System/Library/Fonts/MarkerFelt.ttc") else "Bradley Hand Bold.ttf"); x.mix(q,x.decal(im,cv,(-.42,-.0085,-.437),(1,0,0),(0,0,1),q,.01)*.8,(.085,.08,.085),.5)
    w=spots(x,q,[(R_.uniform(-1,1),R_.uniform(-.5,.4),abs(R_.gauss(0,.02))+.004) for _ in range(26)],(0,2),sd=2)*f; x.mix(q,w*.35,(.20,.14,.10),.5); w=strokes(x,q,[(u_,v_,u_+l*math.cos(t),v_+l*math.sin(t),R_.uniform(.0003,.0007)) for u_,v_,l,t in[(R_.uniform(-1,1),R_.uniform(-.5,.5),R_.uniform(.02,.12),R_.gauss(1.5,.6)) for _ in range(90)]],(0,2))*f; x.mix(q,w*.5,(.58,.45,.32)); x.h[q]-=w*.0001
    x.mix(q,rim*.35,(.56,.44,.32)); x.c[q]=x.c[q]*(1-ho[:,None])+C(.028,.022,.018)*ho[:,None]; x.r[q]+=ho*.2; x.h[q]-=ho*.0022; x.mix(q,x.edge[q]*(1-ho)*.5,(.55,.43,.31)); x.mul(q,ss(.05,.0,Z+.525)*f*.35,(.6,.55,.5))
    q=x.on('batt','fram'); timber(x,q,(.60,.455,.30),(.45,.30,.175),6,soil=.3); k=x.on('fram'); x.r[k]=.45; x.hollow(k,1.); x.mix(k,x.edge[k]*.5,(.67,.53,.37)); q=x.on('scr','hook'); b=x.n(.02,7,1.3,q); x.c[q]=(.56,.555,.53); x.r[q]=.36+.2*b; x.m[q]=.9; x.mix(q,ss(.5,.75,b)*.6,(.34,.29,.23),.7,.4)
    # cork: ground bark, no two crumbs alike
    q=x.on('cork'); X_,Z=x.x[q],x.z[q]; a=x.n(.4,8,1.9,q); d,i=x.cells(.0046,9,q,wob=1.1); d2,i2=x.cells(.0021,10,q,wob=.8); f=x.n(.004,11,.9,q); x.c[q]=C(.655,.480,.310)*(.80+.30*i+.12*i2+.14*(a-.5))[:,None]; x.mix(q,ss(.86,.90,i)*.75,(.33,.205,.12)); x.mix(q,ss(.93,.95,i2)*.6,(.24,.145,.085)); x.mul(q,(1-ss(.02,.16,d))*.45,(.58,.46,.36)); x.r[q]=.92; x.h[q]=ss(.02,.3,d)*.00022+(f-.5)*.0002-ss(.93,.95,i2)*.0003
    for cx,cz,w_,h_,t in[(-.05,.16,.21,.28,.02),(.36,-.32,.28,.20,-.03),(-.58,.30,.22,.16,.04),(-.13,-.20,.15,.20,.05),(.52,.10,.20,.27,0)]: r=rrd((X_-cx)*math.cos(t)+(Z-cz)*math.sin(t),-(X_-cx)*math.sin(t)+(Z-cz)*math.cos(t),-w_/2,w_/2,-h_/2,h_/2,.002); x.mul(q,ss(.002,-.002,r)*.55,(.72,.66,.60)); x.sat(q,1+.0)
    ho=spots(x,q,[(R_.uniform(-.7,.7),R_.uniform(-.46,.46),.0009) for _ in range(150)],(0,2),rag=.05); x.mix(q,ho,(.10,.06,.04),1.); x.h[q]-=ho*.001; x.mul(q,ss(.05,.0,.502-abs(Z))*.3+ss(.05,.0,.752-abs(X_))*.2,(.66,.60,.54))
    q=x.on('wool'); x.c[q]=(.50,.055,.045); x.r[q]=.95; COL=((.55,.05,.04),(.10,.22,.48),(.66,.52,.10),(.62,.62,.58))
    for k,pt in enumerate(x.parts):
        if pt.get("kind") not in("pin","note"): continue
        q=np.nonzero(x.pid==k)[0]
        if not len(q): continue
        if pt["kind"]=="pin": x.c[q]=COL[pt["col"]]; x.r[q]=.25; u=x.y[q]>-.0165; x.mix(q,u*1.,(.55,.55,.54),.3,1.); continue
        a_,b_,w,h,t,n=NOTES[pt["i"]]; T_=math.radians(t); dx,dz=x.x[q]-(a_-7.0),x.z[q]-(b_-1.62); u=dx*math.cos(T_)+dz*math.sin(T_); v=-dx*math.sin(T_)+dz*math.cos(T_); cv=Cv(w,h,.0004); T=cv.text; b=x.n(.03,12,1.5,q); pc=dict(bus=(.70,.74,.72),map=(.78,.76,.64),yel=(.80,.72,.30),yel2=(.80,.72,.30),tick=(.76,.60,.47),card=(.80,.79,.74)).get(n,(.80,.79,.76)); ink=(.13,.13,.17); m=np.zeros_like(cv.x)
        L_=dict(bus=[("MORNING BUS",.010,.027,1),("Harrow's End  -  Mill Rd",.0062,.014,0),("6:40    9:15    1:05",.0072,.000,0),("4:30    7:50  (not Sun)",.0072,-.012,0),("Exact fare, please",.0055,-.026,0)],yel=[("batteries!",.016,.022,2),("AA x 8",.016,.002,2),("rope 30 m",.016,-.019,2)],yel2=[("call",.015,.022,2),("Wren",.015,.004,2),("re: keys",.013,-.016,2)],card=[("J. OKORO",.0085,.010,1),("ROOFING & GUTTERS",.0052,.000,1),("555-0117",.0062,-.013,0)],tick=[("PARKING",.0125,.047,1),("NOTICE",.0125,.033,1),("Van, blue. Mill gate.",.0058,.016,0),("After sunset",.0058,.007,0),("$ 15.00",.013,-.018,1),("Town clerk, Harrow's End",.0048,-.048,0)]).get(n)
        if n.startswith("rcpt"): r=random.Random(n); L_=[("DELL'S HARDWARE",.0068,h/2-.014,1)]+[("%-9s %5.2f"%(r.choice(("lamp oil","tape","film 400","gloves","wedges","rope","bulbs","thermos")),r.uniform(1,19)),.0056,h/2-.026-i*.0078,0) for i in range(int((h-.040)/.0078))]
        for t_,sz,yy,st in L_ or []: m=np.maximum(m,T(t_,sz,(0,yy),("Courier New.ttf","Copperplate.ttc","Bradley Hand Bold.ttf")[st]))
        if n=="map":      # a torn piece of survey map
            X2,Y2=cv.x*38,cv.y*38; g=np.sin(X2*.9+1)+np.cos(Y2*1.3)+.6*np.sin(X2*1.7+Y2*1.1)+.3*np.cos(X2*3.1-Y2*2.); m=np.clip(1-abs(((g*3.2)%1)-.5)*9,0,1)*.55; ink=(.45,.30,.17)
        if n=="tick": m=np.maximum(m,np.clip(1-abs(rrd(cv.x,cv.y,-w/2+.004,w/2-.004,-h/2+.004,h/2-.004,.002))/.0006,0,1))
        i=np.clip((u+w/2)/cv.px,0,cv.nx-1).astype(int); j=np.clip((v+h/2)/cv.px,0,cv.ny-1).astype(int); x.c[q]=C(*pc)*(.93+.12*b)[:,None]; x.r[q]=.85; x.mix(q,m[j,i]*.85,ink); x.mul(q,ss(.003,.0,np.minimum(w/2-abs(u),h/2-abs(v)))*.3,(.75,.68,.55))
# ---- shelf: slotted angle posts, hooked beams, chipboard that sags; deck tops at .135, .635, 1.135, 1.635
DECK=(.135,.635,1.135,1.635)
@S("shelf",2048,floor=0.)
def build():
    p=P("steel_shelf",[(0,-.30),(0,.30),(2,.62),(2,1.25)],lg=.95); po=K; t=.0022
    for sx in(-1,1):
        for sy_ in(-1,1):      # angle section with keyhole slots cut through its front leg
            X0=sx*.898; Y0=sy_*.2275; k=K('post'); lo,hi=sorted((X0,X0-sx*.055)); sl=[]
            for i in range(48): z=.045+.0381*i; xc=X0-sx*.028; sl.append([(xc+a,z+b) for a,b in((-.0055,.012),(.0055,.012),(.0050,.003),(.0026,-.012),(-.0026,-.012),(-.0050,.003))])
            sl=sl if sy_<0 else []
            M=T3((0,Y0,0))@FRONT if sy_<0 else T3((0,Y0-t,0))@FRONT; p.plate([rr(lo,hi,.012,1.90,.002,1)]+sl,(-t,0),k,0,M,1,w=1.); a,b=sorted((Y0,Y0-sy_*.040)); p.bar((X0-t if sx>0 else X0,a,.012),(X0 if sx>0 else X0+t,b,1.90),K('post'),.0006,1,w=.8); a2,b2=sorted((X0+sx*.002,X0-sx*.058)); c,d=sorted((Y0+sy_*.002,Y0-sy_*.043)); p.bar((a2,c,0),(b2,d,.013),K('foot'),.003,1,w=.5)
    for zt in DECK:
        for sy_ in(-1,1):      # beam 60 high, lip under the board; the paper labels lie on the front ones
            y0=sy_*.2270; z1=zt+.004; pr=[(0,z1-.0),(0,z1-.060),(-sy_*.010,z1-.0625),(-sy_*.0105,z1-.060),(-sy_*.0022,z1-.058),(-sy_*.0022,z1-.0165),(-sy_*.018,z1-.0165),(-sy_*.018,z1-.0145),(-sy_*.0022,z1-.0145),(-sy_*.0022,z1)]; rg=[[V((x_,y0+a,b)) for a,b in pr] for x_ in np.linspace(-.842,.842,3)]; p.skin(rg,K('beam','x'),(True,True),True,30,1.)
            for sx in(-1,1): p.bar((min(sx*.840,sx*.886),min(y0-sy_*.0002,y0+sy_*.0026),z1-.078),(max(sx*.840,sx*.886),max(y0-sy_*.0002,y0+sy_*.0026),z1+.018),K('clip'),0,1,w=1.); [p.lathe([(.0048,0),(.0048,.0012),(.0030,.0028),(0,.003)],K('clip'),(sx*.870,y0+sy_*.0026,z1+b),8,(0,sy_,0),w=.8) for b in(-.060,-.022)]
        for sx in(-1,1): p.bar((min(sx*.8955,sx*.8935),-.188,zt-.045),(max(sx*.8955,sx*.8935),.188,zt+.002),K('beam','y'),.0005,1,w=.6)
        n=9; rg=[]
        for x_ in np.linspace(-.840,.840,n): s_=-.004*(1-(x_/.84)**2); rg.append([V((x_,a,b+s_)) for a,b in((-.2235,zt-.0145),(-.2235,zt-.001),(-.2225,zt),(.2225,zt),(.2235,zt-.001),(.2235,zt-.0145))])
        p.skin(rg,K('chip','x','z'),(True,True),True,40,1.)
    return [p.done(None,0.)]
@S("shelf",2048,floor=0.)
def paint(x):
    R_=random.Random(6); q=x.on('post','beam','clip'); a=x.n(.3,1,1.8,q); b=x.n(.03,2,1.4,q); c=x.n(.006,3,1.,q); x.c[q]=C(.285,.320,.335)*(.92+.16*a)[:,None]; x.r[q]=.48+(b-.5)*.2; x.h[q]+=(x.n(.0025,4,.8,q)-.5)*.00005
    X_=abs(x.x[q]); u=((x.z[q]-.045+.019)/.0381)%1*.0381-.019; sl=(x.kind[x.pid[q]]=='post')*(x.ny[q]>.7)*(x.y[q]>.2)*ss(.0060,.0045,abs(X_-.870)+np.clip(-u,0,1)*.2)*ss(.0135,.012,abs(u)); x.mul(q,sl,(.08,.08,.08)); x.h[q]-=sl*.002
    ends=(x.kind[x.pid[q]]=='beam')*ss(.80,.842,abs(x.x[q]))+(x.kind[x.pid[q]]=='clip')*.7; T=b*.6+c*.25+x.edge[q]*.30+ends*.13+ss(.30,.0,x.z[q])*.05; w=ss(.725,.745,T); x.mix(q,w,(.47,.465,.45),.42,.85,-.00006); x.rust(q,ss(.80,.835,T+(a-.5)*.2),5); x.mix(q,ss(.5,.8,a+b*.3-.1)*.22+x.up[q]*.35,(.38,.355,.31),.85); x.hollow(q,1.)
    w=strokes(x,q,[(u,v,u+l,v+R_.gauss(0,.01),R_.uniform(.0003,.0009)) for u,v,l in[(R_.uniform(-.85,.8),z-R_.uniform(.0,.05),R_.uniform(.01,.12)) for z in DECK for _ in range(26)]],(0,2))*(abs(x.ny[q])>.7); x.mix(q,w*.8,(.50,.50,.48),.4,.8,-.0001); q=x.on('foot'); x.c[q]=(.10,.098,.094); x.r[q]=.8
    q=x.on('chip'); X_,Y,Z=x.P[q].T; a=x.n(.35,6,1.8,q); d,i=x.cells(.0075,7,q,(.45,1,1),wob=1.); d2,i2=x.cells(.0030,8,q,(.6,1,1),wob=.8); x.c[q]=C(.560,.440,.300)*(.74+.34*i+.16*i2)[:,None]; x.mix(q,ss(.88,.92,i)*.6,(.30,.205,.125)); x.mul(q,(1-ss(.02,.13,d))*.35,(.62,.52,.42)); x.r[q]=.78; x.h[q]+=ss(.02,.3,d)*.00010; up=x.nz[q]>.7; ed=abs(x.ny[q])>.7; x.mul(q,ed*.5,(.62,.54,.45)); x.h[q]+=ed*(i2-.5)*.0009
    x.mul(q,ss(.4,.8,a)*.55*up,(.60,.52,.43)); rg=np.zeros(len(q),F32); f=x.n(.05,9,1.4,q)
    for z in DECK:
        for _ in range(7): cx,cy,r=R_.uniform(-.75,.75),R_.uniform(-.16,.16),R_.choice((.038,.055,.083,.083)); rg=np.maximum(rg,ss(.005,.0012,abs(np.hypot(X_-cx,Y-cy)-r+(f-.5)*.004))*(abs(Z-z)<.02)*ss(.30,.60,f))
    x.mix(q,rg*up*.7,(.22,.13,.08),.6); w=spots(x,q,[(R_.uniform(-.8,.8),R_.uniform(-.2,.2),abs(R_.gauss(0,.03))+.006) for _ in range(24)],sd=9)*up; x.mix(q,w*.30,(.20,.15,.11),.5); x.mix(q,(.18+.35*ss(.02,.2,Y)*a)*up,(.40,.375,.33),.95); x.mix(q,x.edge[q]*.4,(.66,.54,.38))
# ==== the big door: four wooden sections on rollers, shut; the room is on -y, tracks run back over the van; x=0 the middle, floor z=0 ====
def sweep(p,path_,sec,pid,side=(1,0,0),sharp=40,w=1.,cap=(False,False),closed=False):      # a rolled section (across, up) carried along a path in a plane square to `side`
    P_=[V(a) for a in path_]; S_=V(side); rg=[]
    for i,a in enumerate(P_): t=(P_[min(i+1,len(P_)-1)]-P_[max(i-1,0)]).normalized(); n=S_.cross(t); rg.append([a+S_*u+n*v for u,v in sec])
    return p.skin(rg,pid,cap,closed,sharp,w)
def two(sec,t=.0016): return sec+[(a+t*k,b+t*j) for (a,b),(k,j) in zip(sec[::-1],inward(sec)[::-1])]      # an open strip given thickness
def inward(sec):
    o=[]
    for i in range(len(sec)):
        a=V((*sec[max(i-1,0)],0)); b=V((*sec[min(i+1,len(sec)-1)],0)); d=(b-a).normalized(); o.append((-d.y,d.x))
    return o
WX=[-1.55,-.775,0.,.775,1.55]; SZ=[.030+.6175*i for i in range(5)]
@S("bigdoor",2048,floor=0.)
def build():
    p=P("door_big",[(0,-.8),(0,0.),(0,.8),(1,-1.2)],lg=.95); F,B=-.022,.023; dw='dwood'
    for i in range(4):
        z0,z1=SZ[i]+.0015,SZ[i+1]-.0015; a,b=z0+.098,z1-.098
        for zz0,zz1 in((z0,a),(b,z1)): p.bar((-1.55,F,zz0),(1.55,B,zz1),K(dw,'x','y'),.0022,2,skip='y+')
        for j,x in enumerate(WX): x0=-1.55 if j==0 else(1.45 if j==4 else x-.05); p.bar((x0,F+.0004,a),(x0+.10,B,b),K(dw,'z','y'),.0016,1,skip='y+ z- z+')
        for j in range(4):
            x0=WX[j]+(.10 if j==0 else .05); x1=WX[j+1]-(.10 if j==3 else .05)
            if i==2:
                p.bar((x0,-.004,a),(x1,.0,b),K('pane','x','y'),0,1,skip='y+ z- z+ x- x+',w=1.1)
                for q in(((x0,F+.004,a),(x1,-.004,a+.018)),((x0,F+.004,b-.018),(x1,-.004,b))): p.bar(*q,K(dw,'x','y'),.0045,2,skip='y+')
                for q in(((x0,F+.004,a+.018),(x0+.018,-.004,b-.018)),((x1-.018,F+.004,a+.018),(x1,-.004,b-.018))): p.bar(*q,K(dw,'z','y'),.0045,2,skip='y+ z- z+')
            else: p.bar((x0,-.007,a),(x1,.004,b),K(dw,'x' if (i+j)%7 else 'x','y',flat=1),0,1,skip='y+ z- z+ x- x+'); p.mould(x0,x1,a,b,[(0,0),(.0015,.0),(.010,-.0025),(.013,-.007),(.016,-.0145)][::-1],dw,F+.0005) if False else None
    p.bar((-1.55,.0235,.03),(1.55,.0265,2.50),K('hole'),0,1,skip='y- x- x+ z- z+',w=.1); p.bar((-1.55,.0,.03),(1.55,.002,2.50),K('hole'),0,1,skip='y+ x- x+ z- z+',w=.1)      # dark behind every joint
    p.skin([[V((x_,y,z)) for y,z in((-.018,.031),(-.024,.026),(-.030,.012),(-.027,.002),(-.014,.0),(.012,.0),(.024,.003),(.027,.013),(.021,.026),(.016,.031))] for x_ in np.linspace(-1.545,1.545,4)],K('seal','x'),(True,True),False,60,.8); p.bar((-1.55,F-.0014,.031),(1.55,F,.052),K('galv','x','y'),0,1,skip='y+',w=.8)
    g=K('galv','z','y')
    for zz in SZ[1:4]:
        for j,x in enumerate(WX):
            x=x+(.05 if j==0 else -.05 if j==4 else 0); w=.0325
            for s_ in(-1,1): z_=sorted((zz+s_*.010,zz+s_*.088)); p.bar((x-w,F-.0022,z_[0]),(x+w,F,z_[1]),K('galv','z','y'),.0006,1,skip='y+',w=1.2); [p.lathe([(.0075,0),(.0068,.0042),(0,.005)],K('bolt'),(x+a*.019,F-.0022,zz+s_*b),6,(0,-1,0),w=1.1,sharp=30) for a,b in((-1,.066),(1,.036))]
            for k in range(3): p.lathe([(0,0),(.0068,.0004),(.0068,.0205),(0,.021)],K('galv','x','y'),(x-w+.0015+.0215*k,F-.0068,zz),10,(1,0,0),w=1.1); 
    for sx in(-1,1):      # roller brackets, wheels on their stems, bottom corners, cables, tracks
        for k,zz in enumerate([.115]+SZ[1:4]+[2.43]):
            x=sx*1.50
            if k in(0,4): p.bar((x-.045,F-.0022,zz-.05),(x+.045,F,zz+.05),K('galv','z','y'),.0006,1,skip='y+',w=1.1); p.bar((x-.045,F-.030,zz-.017),(x+.045,F-.002,zz-.015),K('galv','x','z'),.0004,1,w=1.); [p.lathe([(.0075,0),(.0072,.003),(.0035,.0048),(0,.005)],K('bolt'),(x+a,F-.0022,zz+b),6,(0,-1,0),w=1.) for a,b in((-.028,.03),(.028,.03),(0,-.034))]
            p.lathe([(0,0),(.0055,.001),(.0055,.118),(0,.119)],K('galv','x','y'),(sx*1.478,F-.0175,zz),10,(sx,0,0),w=.9); p.lathe([(0,.094),(.011,.0945),(.012,.097),(.020,.0975),(.0225,.103),(.020,.1085),(.012,.109),(0,.1115)],K('nylon'),(sx*1.478,F-.0175,zz),14,(sx,0,0),w=1.1)
        yt=F-.0175; R_=.305; zb=2.420; path_=[(sx*1.592,yt,.02),(sx*1.592,yt,.8),(sx*1.592,yt,1.6),(sx*1.592,yt,zb-.12)]+[(sx*1.592,yt-R_*(1-math.cos(t)),zb-.12+R_*math.sin(t)) for t in np.linspace(0,pi/2,17)[1:]]+[(sx*1.592,y,zb-.12+R_) for y in(-1.0,-1.65,-2.30)]
        sec=[(-sx*.022,.0245),(sx*.004,.0255),(sx*.009,.022),(sx*.0095,-.022),(sx*.004,-.0255),(-sx*.014,-.0255),(-sx*.020,-.020)]; sweep(p,path_,two(sec,.0016*sx),K('galv','z','x',one=True),(1,0,0),40,1.,(True,True),True)
        zt=zb-.12+R_
        for z in(.35,1.15,1.95): p.bar((min(sx*1.603,sx*1.606),yt-.03,z-.035),(max(sx*1.603,sx*1.606),.055,z+.035),K('galv','y','x'),.0005,1,w=.9); p.lathe([(.008,0),(.0078,.004),(0,.006)],K('bolt'),(sx*1.606,yt+.0,z),6,(sx,0,0),w=.8)
        for y in(-1.25,-2.22):      # punched angle up to the joists
            x0=sx*1.606; p.bar((min(x0,x0+sx*.0022),y-.017,zt-.03),(max(x0,x0+sx*.0022),y+.017,2.780),K('perf','z','x'),.0004,1,w=1.); p.bar((min(x0,x0+sx*.017),y+.0148,zt-.03),(max(x0,x0+sx*.017),y+.017,2.780),K('perf','z','y'),.0004,1,w=.8); p.lathe([(.008,0),(.0078,.004),(0,.006)],K('bolt'),(x0,y-.004,zt),6,(-sx,0,0),w=.8)
        # drum and cable
        p.lathe([(.012,-.030),(.034,-.028),(.050,-.026),(.050,-.022),(.046,-.020),(.046,.018),(.050,.021),(.050,.026),(.030,.028),(.012,.030)],K('galv','x','y'),(sx*1.505,-.095,2.715),28,(1,0,0),w=1.); p.tube([(sx*1.500,-.0475,2.712),(sx*1.503,-.0405,1.4),(sx*1.505,-.036,.105)],.0016,K('cable',one=True),5,w=.8); p.bar((sx*1.565-.002,-.135,2.655),(sx*1.565+.002,.03,2.765),K('galv','z','x'),.0005,1,w=.9)
        # spring: every coil is in its paint
        p.lathe([(.013,0),(.0255,.002),(.0255,.86),(.013,.862)],K('coil','x','y'),(sx*.085 if sx>0 else -.947,-.095,2.715),20,(1,0,0),w=1.3); p.lathe([(.0127,0),(.029,.0),(.031,.006),(.031,.030),(.024,.034),(.024,.055),(.0127,.056)],K('galv','x','y'),(sx*.945,-.095,2.715),20,(sx,0,0),w=1.)
    p.tube([(-1.57,-.095,2.715),(1.57,-.095,2.715)],.0127,K('galv','x','y',one=True),12,w=.8); p.bar((-.035,-.122,2.60),(.035,-.024,2.604),K('galv'),0,1,w=.1); p.bar((-.045,-.028,2.62),(.045,.05,2.78),K(dw,'z','y'),.002,1,w=.7); p.bar((-.030,-.125,2.665),(.030,-.028,2.669),K('galv','y','z'),.0004,1,w=.9); p.bar((-.030,-.1245,2.669),(-.026,-.028,2.755),K('galv','y','x'),.0004,1,w=.9)
    p.bar((-1.62,-.006,2.515),(1.62,.055,2.62),K(dw,'x','y'),.002,1,w=.8)      # the lintel board
    # latch in the middle, a cord to pull it down by
    z=1.02; p.bar((-.075,F-.0024,z-.05),(.075,F,z+.05),K('galv','x','y'),.0008,1,skip='y+',w=1.3); p.lathe([(.016,0),(.016,.010),(.010,.014),(0,.015)],K('galv'),(0,F-.0024,z),18,(0,-1,0),w=1.3); p.bar((-.012,F-.026,z-.062),(.012,F-.014,z+.062),K('galv','z','y'),.004,2,w=1.3)
    for sx in(-1,1): p.tube([(sx*.004,F-.012,z+sx*.030),(sx*.40,F-.0105,z+sx*.028),(sx*1.44,F-.0095,z+sx*.012)],.0048,K('galv','x','y',one=True),8,w=.8); p.bar((sx*1.44-.03,F-.018,z+sx*.012-.012),(sx*1.44+.03,F,z+sx*.012+.012),K('galv','x','y'),.001,1,skip='y+',w=1.)
    c=[(-.62,F-.004,.12),(-.62,F-.011,.10),(-.626,F-.013,.02+.05),(-.60,F-.05,.012),(-.52,F-.085,.0065),(-.42,F-.07,.0060),(-.38,F-.11,.0060),(-.45,F-.14,.0060)]; p.tube(rnd(c,.04,4),.0055,K('ropy',one=True),7,w=1.); [p.lathe([(.0095,0),(.009,.004),(0,.006)],K('bolt'),(-.62,F,.128),10,(0,-1,0))]
    return [p.done(.055,0.)]
@S("bigdoor",2048,floor=0.)
def paint(x):
    R_=random.Random(2); q=x.on('dwood'); x.wood(q,(.60,.45,.295),(.43,.28,.155),.008,3,1.,.12,.0,.5,1.); X_,Y,Z=x.P[q].T; a=x.n(.5,1,1.9,q); wet=ss(.42,.0,Z)*.10+ss(.10,.0,Z)*.09; x.coat(q,[((.585,.565,.500),.52,.18),((.37,.43,.42),.55,.42)],5,wet-.115,.014,.75,1.1,1.)
    x.mix(q,ss(.35,.75,a)*.20,(.50,.46,.37)); sc=ss(.25,.40,Z)*ss(1.0,.75,Z); w=strokes(x,q,[(u,v,u+l,v+l*R_.gauss(0,.10),R_.uniform(.0004,.0018)) for u,v,l in[(R_.uniform(-1.5,1.3),abs(R_.gauss(.55,.16)),R_.uniform(.03,.5)) for _ in range(70)]],(0,2)); x.mix(q,w*.75,(.36,.30,.24),.7,None,-.0001); w=spots(x,q,[(R_.uniform(-1.4,1.4),R_.gauss(.55,.1),R_.uniform(.01,.035),R_.uniform(1,3.5)) for _ in range(6)],(0,2),rag=.6,sd=3); x.mix(q,w*.28,(.10,.10,.10),.55)
    x.mul(q,ss(.34,.0,Z+.12*(a-.5))*.55,(.66,.59,.49)); x.soil(q,ss(.30,.05,np.hypot(X_/1.6,Z-1.02))*.65); x.hollow(q,1.1); st=x.n(.09,7,1.3,q,(1,1,.07)); x.mul(q,ss(.58,.72,st)*.4,(.60,.50,.38)); x.mix(q,x.up[q]*.55,(.42,.395,.345),.95)
    for zz in SZ[1:4]:      # rust weeps from the hinge bolts
        for wx in WX: k=np.nonzero((abs(X_-wx)<.09)&(Z<zz-.03)&(Z>zz-.45))[0]; x.mul(k*0+q[k],ss(.42,.05,zz-Z[k])*ss(.45,.68,st[k]+.06)*ss(.075,.02,abs(X_[k]-(wx-np.sign(wx)*.05*(abs(wx)>1.5))))*.55,(.62,.42,.27))
    cv=Cv(1.3,.16,.001); im=np.maximum(cv.text("LIFT  -  THEN KICK",.05,(0,.03),"Bradley Hand Bold.ttf"),cv.text("(left side sticks)",.038,(0,-.032),"Bradley Hand Bold.ttf")); x.mix(q,x.decal(im,cv,(-.39,-.022,1.20),(1,0,0),(0,0,1),q,.03)*.55,(.20,.19,.19),.8)
    q=x.on('pane'); X_,Y,Z=x.P[q].T; b=x.n(.10,8,1.5,q); f=x.n(.010,9,1.,q); v=x.n(.05,10,1.2,q,(1,1,.10)); g=((Z-(SZ[2]+.0995))/(.6145-.196)); x.c[q]=C(.060,.066,.078)*(.7+.5*g)[:,None]; x.r[q]=.07; D=np.clip(.10+(b-.45)*.7+(f-.5)*.2+(v-.5)*.5+ss(.25,.0,g)*.4+x.crev[q]*.8,0,1); x.mix(q,D*.42,(.33,.315,.28),.7); x.h[q]+=(x.n(.12,11,1.8,q)-.5)*.0011      # old drawn glass ripples
    q=x.on('galv','perf','bolt'); a=x.n(.10,12,1.6,q); d,i=x.cells(.011,13,q,wob=.8); f=x.n(.005,14,1.,q); x.c[q]=C(.525,.535,.545)*(.82+.30*i+(a-.5)*.2)[:,None]; x.r[q]=.40+.14*i+(f-.5)*.12; x.m[q]=.82; x.mix(q,ss(.45,.75,a)*.45,(.46,.455,.44),.75,.3); x.rust(q,ss(.66,.72,a*.6+f*.25+x.crev[q]*.22+x.edge[q]*.08+(x.kind[x.pid[q]]=='bolt')*.12),15); x.mix(q,x.up[q]*.4,(.40,.38,.33),.95,0.); x.hollow(q,.8)
    q=x.on('perf'); y0=np.where(x.y[q]>-1.8,-1.25,-2.22); s_=((x.z[q])/.026)%1*.026-.013; ho=ss(.0052,.0044,np.hypot(s_*.75,x.y[q]-y0))*(abs(x.nx[q])>.7); x.c[q]*=(1-.94*ho)[:,None]; x.m[q]*=1-ho; x.h[q]-=ho*.002
    q=x.on('coil'); X_=x.x[q]; an=np.arctan2(x.y[q]+.095,x.z[q]-2.715); t=(X_/.0068+an/(2*pi))%1; x.c[q]=C(.20,.195,.19)*(.8+.4*x.n(.04,16,1.4,q))[:,None]; x.r[q]=.42; x.m[q]=.7; x.h[q]+=.0024*np.sqrt(np.clip(1-(2*t-1)**2,0,1)); x.mul(q,ss(.32,.5,abs(t-.5)),(.18,.17,.16)); x.mix(q,ss(.55,.7,x.n(.05,17,1.4,q))*.6,(.30,.19,.12),.8,.1); x.mix(q,x.up[q]*.35*(abs(t-.5)<.3),(.38,.355,.31),.9,0.); k=(abs(an-1.2)<.10); x.mix(q,k*.8,(.72,.70,.62),.6,0.)      # the fitter's chalk line
    q=x.on('nylon'); x.c[q]=(.60,.585,.53); x.r[q]=.5; x.hollow(q,1.); x.mul(q,x.n(.01,18,1.3,q)*.6,(.5,.46,.42)); q=x.on('cable'); x.c[q]=(.33,.33,.325); x.r[q]=.45; x.m[q]=.8; x.h[q]+=.0005*np.sin(x.z[q]*1800); q=x.on('seal'); b=x.n(.06,19,1.4,q); x.c[q]=C(.095,.093,.09)*(.8+.5*b)[:,None]; x.r[q]=.78; x.mix(q,ss(.4,.7,b)*.6,(.34,.31,.26),.95)
    q=x.on('ropy'); x.c[q]=C(.52,.46,.34)*(.7+.6*x.n(.02,20,1.3,q))[:,None]; x.r[q]=.95; x.h[q]+=.0009*np.sin(x.x[q]*900+x.z[q]*900+x.y[q]*500); x.hollow(q,1.); q=x.on('hole'); x.c[q]=.012; x.r[q]=1.
# ==== three steel lockers side by side; and the light over the bench ==================================================================
def plain(name,ob,mat):      # a part whose material the game makes itself (glow, screen): it only needs the name
    me=ob.data; (me.uv_layers.new(name="UVMap") if not me.uv_layers else 0); me.materials.clear(); me.materials.append(bpy.data.materials.get(mat) or bpy.data.materials.new(mat)); return ob
FY=-.2432; LW=.378
LOCK_DENT=[(-.36,.62,.10,.13,.0050),(.02,.55,.08,.07,.0042),(.34,.75,.13,.10,.0050),(.42,.38,.07,.09,.0035),(-.42,1.35,.06,.09,.0025),(.05,1.30,.09,.16,.0022)]
@S("lockers",2048,floor=0.)
def build():
    p=P("locker",[(2,.62),(2,1.25)],lg=.95); kb=K('steelg','z','y'); T=.0016
    for sx in(-1,1): p.bar((sx*.566-(T if sx>0 else 0),FY+.001,.10),(sx*.566+(0 if sx>0 else T),.229,1.90),K('steelg','z','x'),.0008,1,w=.9)
    p.bar((-.566,FY+.001,1.897),(.566,.229,1.90),K('steelg','x','z'),.001,1,w=.8); p.bar((-.566,.2275,.10),(.566,.229,1.90),K('inn','z','y'),0,1,w=.2); p.bar((-.566,FY+.02,.100),(.566,.229,.104),K('inn','x','z'),0,1,w=.4); p.bar((-.566,FY+.02,1.55),(.566,.226,1.553),K('inn','x','z'),0,1,w=.4)
    for x in(-LW/2,LW/2): p.bar((x-.001,FY+.02,.10),(x+.001,.228,1.90),K('inn','z','x'),0,1,w=.4)
    p.bar((-.566,FY,1.800),(.566,FY+.022,1.898),K('steelg','x','y'),.0016,2,skip='y+'); p.bar((-.566,FY,.100),(.566,FY+.022,.128),K('steelg','x','y'),.0016,2,skip='y+')
    for x,w in((-.566+.0125,.0125),(-LW/2,.0135),(LW/2,.0135),(.566-.0125,.0125)): p.bar((x-w,FY,.128),(x+w,FY+.022,1.800),K('steelg','z','y'),.0016,2,skip='y+ z- z+')
    for x in(-.535,-.19,.19,.535):      # legs
        for y in(FY+.03,.195): p.bar((x-.016,y-.016,.004),(x+.016,y+.016,.101),K('steelg','z','y'),.002,1,w=.6); p.bar((x-.021,y-.021,0),(x+.021,y+.021,.004),K('ft'),.001,1,w=.4)
    for i,xc in enumerate((-.3775,0.,.3775)):
        ang=(0,0,math.radians(-13))[i]; w=.1605 if i==1 else .1610; x0,x1=xc-w,xc+w; H=T3((x0 if i<2 else x1,FY,0))@RZ(ang if i<2 else -ang)@T3((-(x0 if i<2 else x1),-FY,0)); k0=len(p.obs); hx=x0 if i<2 else x1; ox=x1 if i<2 else x0; s_=1 if i<2 else -1; Y=FY-.0004
        lx=ox-s_*.058; lz=1.02; hole=[(lx+a,b) for a,b in rr(-.0275,.0275,lz-.070,lz+.070,.012,4)]
        out=[(a,b) for a,b in rr(x0,x1,.1305,1.7975,.0025,2)]; p.plate([out,hole],(0,.0012),K('steelg','z','y',door=i),0,T3((0,Y+.0012,0))@FRONT,1); p.skin([[V((a,Y,b)) for a,b in out],[V((xc+(a-xc)*.9995,Y+.018,b)) for a,b in out]],K('steelg','z','y'),(False,False),True,40,.6)
        p.bar((x0+.004,Y+.012,.135),(x1-.004,Y+.0165,1.793),K('inn','z','y'),0,1,w=.4,skip='y-')
        cup=[[V((lx+(a-lx)*f,Y+y,lz+(b-lz)*f2)) for a,b in hole] for f,f2,y in((1.10,1.04,-.0002),(1.08,1.035,-.0022),(1.0,1.,-.0022),(.95,.98,.0135))]; p.skin(cup,K('pock','z','y'),(False,True),True,45,1.4,out=(0,-1,0)); p.bar((lx-.013,Y-.0045,lz-.028),(lx+.013,Y+.0125,lz+.030),K('latch','z','y'),.0035,2,w=1.5); p.bar((lx-.0015,Y-.013,lz-.060),(lx+.0015,Y+.012,lz-.036),K('latch','z','x'),.001,1,w=1.4)
        if i!=2:      # padlock through the tab
            zc=lz-.052; p.tube(rnd([(lx-.0095,Y-.0085,zc-.018),(lx-.0095,Y-.0085,zc+.012),(lx+.0095,Y-.0085,zc+.012),(lx+.0095,Y-.0085,zc-.018)],.009,5),.0028,K('latch',one=True),8,w=1.4); p.lathe([(.0,-.0085),(.0195,-.0082),(.0210,-.006),(.0210,.006),(.0195,.0082),(0,.0085)],K('plk'),(lx,Y-.0085,zc-.034),28,(0,-1,0),w=1.6); p.lathe([(.0165,.0),(.0160,.0014),(0,.0014)],K('plk'),(lx,Y-.0168,zc-.034),24,(0,-1,0),w=1.6)
        for z0 in(1.55,.235):      # six pressed slots
            for j in range(6): z=z0+.027*j; hw=.055; rg=[]; [rg.append([V((xc+u*hw,Y-d*e,z+b)) for d,b in((0,.0105),(.0030,.0075),(.0056,.0005),(.0056,-.0008),(.0044,-.0010),(.0010,-.0002))]) for u,e in((-1.08,.0),(-.97,.75),(-.88,1.),(.88,1.),(.97,.75),(1.08,.0))]; p.skin(rg,K('louv','x','y'),(False,False),False,40,1.2,out=(0,-1,.5)); p.bar((xc-hw,Y-.0002,z-.0035),(xc+hw,Y+.0002,z+.0008),K('hole'),0,1,skip='y+ x- x+ z- z+',w=.6)
        p.bar((xc-.030,Y-.0010,1.722),(xc+.030,Y,1.744),K('numb','x','y',n=i),.0004,1,w=1.8,skip='y+'); p.nails([(xc-.026,Y-.0010,1.733),(xc+.026,Y-.0010,1.733)],.0022,K('latch'),h=.0007)
        for o in p.obs[k0:]: o.data.transform(H)
        for z in(.33,.97,1.61):
            for j in range(3): p.lathe([(0,0),(.0043,.0003),(.0043,.0161),(0,.0164)],K('steelg'),(hx-s_*.0012,FY-.0030,z-.025+.0168*j),8,(0,0,1),w=1.)
    p.bar((.24,-.05,1.27),(.50,.12,1.52),K('cloth','z','y'),.05,3,w=.5); p.bar((.27,-.20,.105),(.49,.12,.20),K('cloth','x','z'),.03,3,w=.5)      # something hanging and something thrown in, seen through the crack
    return [p.done(.229,0.)]
@S("lockers",2048,floor=0.)
def paint(x):
    R_=random.Random(12); q=x.on('steelg','louv','pock','inn'); X_,Y,Z=x.P[q].T; a=x.n(.4,1,1.9,q); b=x.n(.04,2,1.4,q); c=x.n(.006,3,1.,q); kn=x.kind[x.pid[q]]; x.c[q]=C(.315,.375,.335)*(.93+.14*a)[:,None]; x.r[q]=.40+(b-.5)*.18; x.h[q]+=(x.n(.0028,4,.8,q)-.5)*.00007; fr=(x.ny[q]<-.7)*(Y<FY+.01)
    x.h[q]+=(x.n(.30,5,1.9,q)-.5)*.0016*(kn=='steelg')
    for u,v,sx,sz,d in LOCK_DENT: x.h[q]-=fr*d*np.exp(-((X_-u)/sx)**2-((Z-v)/sz)**2)
    lx=np.min([abs(X_-(xc+s_*.1025)) for xc,s_ in((-.3775,1),(0,1),(.3775,-1))],0); hand=ss(.13,.03,np.hypot(lx,(Z-1.02)*.75))*fr; x.soil(q,hand*.55*ss(.3,.6,b+.15))
    T=b*.55+c*.28+x.edge[q]*.30+ss(.30,.10,Z)*.10+hand*.05; w=ss(.625,.645,T); x.mix(q,w,(.36,.345,.32),.5,.6,-.00007); x.rust(q,ss(.665,.70,T+(a-.5)*.15),6); x.mul(q,ss(.35,.10,Z)*.4,(.68,.60,.50)); st=x.n(.05,7,1.3,q,(1,1,.07)); x.mul(q,ss(.62,.75,st)*fr*.35,(.66,.54,.42))
    sg=[(u,v,u+l*math.cos(t),v+l*math.sin(t),R_.uniform(.0003,.0010)) for u,v,l,t in[(R_.uniform(-.54,.54),R_.uniform(.14,1.78),R_.uniform(.02,.22),R_.gauss(.2,.9)) for _ in range(80)]]+[(xc+R_.gauss(0,.03),1.02+R_.gauss(0,.06),xc+R_.gauss(0,.03),1.02+R_.gauss(0,.06),R_.uniform(.0003,.0008)) for xc in(-.275,.1025,.275) for _ in range(26)]; w=strokes(x,q,sg,(0,2))*fr; x.mix(q,w*.7,(.50,.52,.48),.45,.2,-.00008); x.hollow(q,1.05); x.mix(q,x.up[q]*.5,(.40,.38,.33),.95)
    k=np.nonzero(kn=='inn')[0]; x.mul(q[k],np.full(len(k),.6),(.55,.55,.52))
    # what has been stuck on and torn off
    cv=Cv(.12,.12,.0005); ring=np.clip(.5-(np.hypot(cv.x,cv.y)-.052)/cv.px,0,1).astype(F32); sk=[(-.40,1.36,ring,(.70,.66,.52),"ROPE CLUB",.013,(.15,.30,.18)),(.055,.80,np.clip(.5-rrd(cv.x,cv.y,-.05,.05,-.024,.024,.004)/cv.px,0,1).astype(F32),(.50,.17,.10),"FRAGILE",.020,(.82,.80,.72)),(.40,1.30,np.clip(.5-rrd(cv.x,cv.y,-.036,.036,-.050,.050,.004)/cv.px,0,1).astype(F32),(.62,.60,.54),"78.5 FM",.015,(.12,.16,.36))]
    for u,v,sh,col,t,sz,ink in sk:
        t_=.06*(u*7%1-.5)*4; ax=(math.cos(t_),0,math.sin(t_)); up_=(-math.sin(t_),0,math.cos(t_)); w=x.decal(sh,cv,(u,FY,v),ax,up_,q,.02)*fr; g=ss(.30,.36,x.n(.03,8,1.6,q)*.6+x.n(.008,9,1.,q)*.3); x.mix(q,w*g,col,.5,0.,.0001); x.mix(q,w*g*x.decal(cv.text(t,sz,(0,0),"DIN Condensed Bold.ttf",sx=1.2),cv,(u,FY,v),ax,up_,q,.02),ink); x.mix(q,w*(1-g)*.5,(.55,.52,.43),.8)
    for u,v,wd in((-.33,1.47,.09),(-.02,1.44,.05)): r=rrd(X_,Z,u-wd,u+wd,v-.009,v+.009,.001); x.mix(q,ss(.001,-.001,r)*fr*.65,(.62,.55,.36),.6,None,.00008)
    q=x.on('latch'); b=x.n(.015,10,1.3,q); x.c[q]=(.52,.515,.50); x.r[q]=.32+.25*b; x.m[q]=.92; x.mix(q,ss(.55,.75,b+x.crev[q]*.2)*.6,(.27,.22,.17),.75,.2); q=x.on('plk'); x.brass(q,11,.55); x.h[q]+=.0002*ss(.45,.5,abs((x.z[q]/.002)%1-.5)); q=x.on('ft'); x.c[q]=.07; q=x.on('hole'); x.c[q]=.02; x.r[q]=1.
    q=x.on('cloth'); x.c[q]=C(.21,.225,.185)*(.6+.8*x.n(.06,12,1.6,q))[:,None]; x.r[q]=.95; x.h[q]+=(x.n(.05,13,1.7,q)-.5)*.02; x.hollow(q,1.)
    for i,xc in enumerate((-.3775,0.,.3775)):
        q=np.nonzero(np.isin(x.pid,[j+1 for j,pt in enumerate(PARTS) if pt["kind"]=="numb" and pt["n"]==i]))[0]; x.c[q]=(.56,.555,.53); x.r[q]=.35; x.m[q]=.8; cv=Cv(.06,.022,.0003); 
        if i<2: w=x.decal(cv.text(str(117+i),.0165,(0,0),"DIN Condensed Bold.ttf",sx=1.2),cv,(xc,FY-.0014,1.733),(1,0,0),(0,0,1),q,.02)
        else: H=math.radians(13); u=(x.x[q]-(xc+.161))*math.cos(H)+(x.y[q]-FY)*math.sin(H)*1+.161; im=cv.text("119",.0165,(0,0),"DIN Condensed Bold.ttf",sx=1.2); ii=np.clip((u+.03)/cv.px,0,cv.nx-1).astype(int); jj=np.clip((x.z[q]-1.733+.011)/cv.px,0,cv.ny-1).astype(int); w=im[jj,ii]
        x.mix(q,w,(.05,.05,.05),.5,0.,-.0002)
# ---- the light over the bench: folded steel, two tubes, two chains; hangs from +.62
def chain(p,a,b,pid,L=.034,r=.0017,w=.0085):
    a,b=V(a),V(b); n=max(1,int((b-a).length/(L-2*r-.001))); d=(b-a).normalized(); s_=(b-a).length/n; 
    for i in range(n):
        c=a+d*s_*(i+.5); u=V((1,0,0)) if i%2 else V((0,1,0)); h=s_/2+r; p.tube([c+d*(h-.0055)+u*w*.5*k if False else c+d*z_+u*x_ for z_,x_,k in((h-.004,-w*.45,0),(h,0,0),(h-.004,w*.45,0),(-h+.004,w*.45,0),(-h,0,0),(-h+.004,-w*.45,0))],r,pid,3,closed=True,w=1.,sharp=80)
@S("shoplight",1024)
def build():
    p=P("work_lamp",[(0,0.)],lg=1.3); e=K('enam','x','y'); sec=[(-.066,-.040),(-.0655,-.043),(-.063,-.041),(-.052,-.012),(-.026,.004),(.026,.004),(.052,-.012),(.063,-.041),(.0655,-.043),(.066,-.040),(.0545,-.0095),(.028,.0056),(-.028,.0056),(-.0545,-.0095)][::-1]
    p.skin([[V((x,y,z)) for y,z in sec] for x in np.linspace(-.622,.622,5)],K('enam','x','y',one=True),(False,False),True,30,1.); p.skin([[V((x,y,z)) for y,z in((-.024,.0055),(-.024,.034),(-.021,.037),(.021,.037),(.024,.034),(.024,.0055))] for x in(-.60,-.2,.2,.60)],K('enam','x','y'),(True,True),False,30,1.); p.skin([[V((x,y,z)) for y,z in((-.019,.0042),(-.012,-.010),(.012,-.010),(.019,.0042))] for x in(-.60,0,.60)],K('enam','x','y'),(True,True),False,30,1.)
    for sx in(-1,1):
        p.bar((sx*.6215-.0006,-.052,-.040),(sx*.6215+.0006,.052,.006),K('enam','y','x'),.0003,1)
        for y in(-.033,.033): p.bar((sx*.608-.008,y-.012,-.038),(sx*.608+.008,y+.012,-.004),K('sockt'),.003,2,w=1.3); p.lathe([(.0131,0),(.0131,.012),(.0122,.0135),(.012,.0135)],K('cap_'),(sx*.600,y,-.026),16,(-sx,0,0),w=1.2)
        x=sx*.44; h=K('zinc',one=True); p.tube(rnd([(x-.016,0,.036),(x-.010,0,.052),(x,0,.060),(x+.010,0,.052),(x+.016,0,.036)],.006,3),.0014,h,5); chain(p,(x,0,.060),(x,0,.590),K('zinc')); p.tube(rnd([(x,0,.622),(x,0,.606),(x+.007,0,.597),(x,0,.587),(x-.006,0,.592)],.004,3),.0019,h,6)
    p.tube(rnd([(.30,.010,.036),(.30,.012,.060),(.33,.012,.12),(.425,.008,.20),(.448,.008,.35),(.452,.008,.50),(.47,.010,.60),(.52,.02,.620)],.05,4),.0036,K('cord',one=True),6); [p.tube([(.44+.006*math.cos(t),.004+.008*math.sin(t),z) for t in np.linspace(0,6.3,8)][:-1],.0012,K('tie'),4,closed=True) for z in(.24,.42)]
    p.tube([(-.18,0,-.010),(-.18,0,-.075),(-.181,.001,-.16)],.0009,K('zinc'),4); p.lathe([(0,-.007),(.0045,-.004),(.0045,.003),(0,.006)],K('sockt'),(-.181,.001,-.163),8) if False else None
    return [p.done()]
def extra():      # the tubes themselves are light: the game's own glow
    q=P("tubes"); w=K('tube'); [q.lathe([(.0125,-.590),(.0128,-.588),(.0128,.588),(.0125,.590)],w,(0,y,-.026),14,(1,0,0)) for y in(-.033,.033)]; o=q.done(); return {"work_lamp":[plain("tubes",o,"tube_glow")]}
@S("shoplight",1024)
def paint(x):
    q=x.on('enam'); a=x.n(.25,1,1.8,q); b=x.n(.03,2,1.4,q); c=x.n(.005,3,1.,q); x.c[q]=C(.74,.725,.665)*(.93+.12*a)[:,None]; x.r[q]=.40+(b-.5)*.15; x.h[q]+=(x.n(.003,4,.8,q)-.5)*.00005; T=b*.55+c*.25+x.edge[q]*.25+x.crev[q]*.10+ss(.50,.62,abs(x.x[q]))*.10; x.mix(q,ss(.56,.64,T)*.5,(.56,.44,.29),.6); x.rust(q,ss(.645,.68,T),5); x.mix(q,x.up[q]*(.55+.4*a),(.36,.335,.29),.97); x.mul(q,ss(.0,-.9,x.nz[q])*ss(.35,.6,abs(x.x[q]))*.35,(.55,.48,.40)); x.hollow(q,.8)
    q=x.on('sockt'); x.c[q]=(.72,.70,.64); x.r[q]=.4; x.hollow(q,1.); q=x.on('cap_','zinc'); x.c[q]=(.56,.555,.54); x.r[q]=.38; x.m[q]=.9; x.mix(q,x.n(.02,6,1.3,q)*.6,(.36,.33,.29),.7,.4); q=x.on('cord'); x.c[q]=(.42,.41,.385); x.r[q]=.6; x.mix(q,x.up[q]*.5,(.34,.32,.28),.9); q=x.on('tie'); x.c[q]=(.10,.10,.10)
# ==== fridge, cooler, milk crate, bathroom scale =====================================================================================
def shell(p,x0,x1,y0,y1,zs,r,pid,cap=(False,False),n=5,w=1.,sharp=40):      # box with rounded upright edges; zs = (height, grown by)
    return p.skin([[V((a,b,z)) for a,b in rr(x0-g,x1+g,y0-g,y1+g,max(r+g,.0005),n)] for z,g in zs],pid,cap,True,sharp,w)
STK=[(-.12,.66,.075,.050,.10,'rad'),(.05,.70,.060,.060,-.12,'sun'),(-.055,.57,.085,.040,-.05,'tape'),(.135,.615,.050,.070,.08,'band'),(-.155,.50,.055,.055,.2,'dot'),(.10,.52,.072,.046,-.18,'pine'),(.02,.445,.060,.042,.06,'moth'),(-.09,.405,.080,.030,.12,'dont'),(.155,.42,.045,.045,-.1,'eight')]
@S("white",2048,floor=0.)
def build():
    p=P("fridge",[(2,.45)],lg=.9); e=K('enamel','z','y'); y0,y1=-.205,.225
    shell(p,-.246,.246,y0,y1,[(.045,0),(.790,0)],.012,e,(True,True),4); shell(p,-.250,.250,-.252,.228,[(.7895,-.004),(.7905,0),(.812,0),(.8175,-.002),(.8200,-.0075)],.016,e,(True,True),5,1.1)
    D=-.262; rg=[]      # the door: pillowed, its edges rolled
    for y,g in((D+.047,-.003),(D+.045,0),(D+.012,0),(D+.0045,-.0028),(D+.001,-.0075),(D,-.016)): rg.append([V((a,y,b)) for a,b in rr(-.248-g,.248+g,.052-g,.784+g,max(.016+g*.8,.004),5)])
    p.skin(rg,e,(True,False),True,50,1.15); bm=[[V((a*k,D-.0022*(1-k**4),.418+(b-.418)*k)) for a,b in rr(-.232,.232,.068,.768,.004,5)] for k in(1.,.9,.6,.25)]; p.skin(bm,e,(False,True),True,60,1.15)
    p.skin([[V((a,y,b)) for a,b in rr(-.236,.236,.064,.772,.012,4)] for y in(D+.047,y0+.0002)],K('gask','x','y'),(False,False),True,60,.8)
    p.bar((.175,-.258,.7845),(.243,-.205,.7892),K('steel_'),.001,1,w=1.); p.lathe([(.006,0),(.006,.004),(0,.005)],K('steel_'),(.222,-.236,.785),10,(0,0,-1)); 
    for z in(.545,.705): p.bar((-.226,D-.020,z-.013),(-.206,D+.001,z+.013),K('chro','z','y'),.004,2,w=1.3)
    p.tube(rnd([(-.216,D-.020,.530),(-.216,D-.034,.548),(-.216,D-.037,.625),(-.216,D-.034,.702),(-.216,D-.020,.720)],.02,4),.0085,K('chro',one=True),10,w=1.4,r2=.0062,up=(1,0,0))
    p.bar((.095,D-.0042,.728),(.170,D,.748),K('badge','x','y'),.0015,2,w=1.8,skip='y+')
    p.bar((-.236,-.235,.013),(.236,-.200,.047),K('grl','x','y'),.002,1,w=1.); [p.bar((-.21,-.2362,.0185+.0068*i),(.21,-.2345,.0215+.0068*i),K('gap_'),0,1,skip='y+',w=.6) for i in range(4)]
    for sx in(-1,1):
        for y in(-.18,.19): p.lathe([(.016,0),(.018,.003),(.018,.010),(.008,.012),(.008,.046)],K('ft_'),(sx*.215,y,0),14,w=.7)
    for i in range(7): z=.12+.085*i; p.tube(rnd([(-.20,.243,z),(.20,.243,z),(.20,.243,z+.0425),(-.20,.243,z+.0425)],.015,2),.003,K('coil_',one=True),5,w=.5)
    p.tube(rnd([(.16,.232,.07),(.16,.245,.05),(.19,.245,.012),(.235,.23,.006),(.245,.10,.006),(.262,.02,.006)],.03,3),.0036,K('ft_',one=True),6,w=.6)
    for i,(a,b,w_,h,t,n) in enumerate(STK):      # stickers and magnets; two have started to come away
        M=T3((a,D-.0030,b))@RY(-t); l=i in(2,5); rg=[[M@V((w_*(u-.5),-(.0004+(.010*max(0,u-.68)**2/.1*max(0,v-.45)/.55 if l else 0)),h*(v-.5))) for u in np.linspace(0,1,5 if l else 2)] for v in np.linspace(0,1,5 if l else 2)]; p.skin(rg,K('stk',n=n,i=i),(False,False),False,60,1.7,out=(0,-1,0))
    # cooler: steel sides between plastic, lid with a latch
    c=P("cooler",lg=.9); wh=K('cwhite','x','y'); rd=K('cred','x','y'); W,Dp=.268,.158
    shell(c,-W,W,-Dp,Dp,[(.004,-.010),(.0,-.016),(.004,-.004),(.010,0),(.036,0),(.040,-.002)][1:],.045,wh,(True,False),7); shell(c,-W+.0025,W-.0025,-Dp+.0025,Dp-.0025,[(.038,0),(.308,0)],.043,rd,(False,False),7); shell(c,-W,W,-Dp,Dp,[(.305,-.003),(.307,0),(.326,0),(.329,-.002),(.330,-.012)],.045,wh,(False,True),7)
    shell(c,-W-.008,W+.008,-Dp-.008,Dp+.008,[(.334,-.014),(.3335,-.003),(.336,0),(.376,0),(.386,-.003),(.391,-.010),(.392,-.020),(.392,-.034),(.3885,-.038),(.3870,-.044),(.3870,-.12)],.050,wh,(True,True),7,1.1); shell(c,-W+.004,W-.004,-Dp+.004,Dp-.004,[(.329,0),(.3345,0)],.04,K('gap_'),(False,False),7,.4)
    c.bar((-.020,-Dp-.0135,.292),(.020,-Dp-.0005,.316),K('steel_'),.0015,1,w=1.3); c.skin([[V((x_,-Dp-y,z)) for y,z in((.0085,.372),(.0125,.362),(.0165,.335),(.0165,.306),(.022,.292),(.0205,.291),(.0148,.305),(.0148,.335),(.0110,.361),(.0083,.366))] for x_ in(-.017,.017)],K('steel_','z','y'),(True,True),True,40,1.4); c.lathe([(0,-.0215),(.0035,-.021),(.0035,.021),(0,.0215)],K('steel_'),(0,-Dp-.0105,.369),10,(1,0,0))
    for sx in(-1,1):
        c.bar((min(sx*W,sx*(W+.004)),-.052,.246),(max(sx*W,sx*(W+.004)),.052,.286),K('cwhite','y','x'),.002,2,w=1.); X_=sx*(W+.010); c.tube(rnd([(X_-sx*.008,-.044,.270),(X_,-.044,.268),(X_+sx*.007,-.046,.215),(X_+sx*.007,.046,.215),(X_,.044,.268),(X_-sx*.008,.044,.270)],.012,4),.004,K('steel_',one=True),8,w=1.2); c.tube([(X_+sx*.007,-.030,.215),(X_+sx*.007,.030,.215)],.0088,K('cwhite','y','x',one=True),10,w=1.1)
        c.bar((sx*.17-.022,Dp+.001,.300),(sx*.17+.022,Dp+.0095,.350),K('steel_','z','y'),.001,1,w=.8)
    c.lathe([(.013,0),(.013,.006),(.0105,.008),(.0105,.014),(0,.015)],K('cwhite'),(W-.001,-.09,.062),16,(1,0,0),w=1.2); c.bar((-.062,-Dp-.0008,.150),(.062,-Dp+.0022,.196),K('cbadge','x','y'),.0008,1,w=1.6,skip='y+')
    # crate: one moulding, lattice cut right through
    m=P("milk_crate",[(2,.12)],lg=.7); b=K('crate','x','z'); T=.0045; H=.279
    def lat(M,L,z0,z1,n,k,off_=0):      # wall lattice: square openings in rows
        fr_=[(-L,z0),(L,z0),(L,z1),(-L,z1)]; ho=[]; dx=2*L/n; dz=(z1-z0)/k; e=.0028
        for i in range(n):
            for j in range(k): cx=-L+dx*(i+.5); cz=z0+dz*(j+.5); ho.append([(cx-dx/2+e,cz-dz/2+e),(cx+dx/2-e,cz-dz/2+e),(cx+dx/2-e,cz+dz/2-e),(cx-dx/2+e,cz+dz/2-e)])
        m.plate([fr_]+ho,(-T,0),b,0,M,1)
    X0,Y0=.165,.155; shell(m,-X0,X0,-Y0,Y0,[(.236,-.0005),(.2365,.0015),(.2445,.0015),(.2450,-.0005),(.2745,-.0005),(.2765,.0018),(.279,.0012),(.2795,-.0015),(.279,-.0045),(.236,-.0050)],.024,b,(False,False),4,1.2,30)
    for sx in(-1,1):
        lat(T3((sx*(X0-.0005),0,0))@RZ(sx*pi/2)@FRONT,Y0-.022,.052,.172,6,2); lat(T3((0,sx*(Y0-.0005),0))@RZ(pi if sx>0 else 0)@FRONT,X0-.022,.052,.172,6,2)
        for M,L,h in((T3((sx*(X0-.0005),0,0))@RZ(sx*pi/2)@FRONT,Y0-.022,.052),(T3((0,sx*(Y0-.0005),0))@RZ(pi if sx>0 else 0)@FRONT,X0-.022,None)): m.plate([[(-L,.172),(L,.172),(L,.237),(-L,.237)]]+([rr(-.050,.050,.186,.220,.014,3)] if h else []),(-T,0),b,0,M,1); m.plate([[(-L,.012),(L,.012),(L,.052),(-L,.052)]],(-T,0),b,0,M,1)
    for sx in(-1,1):
        for sy_ in(-1,1):      # corner posts
            a=[(sx*(X0-.0245+.024*math.cos(t)),sy_*(Y0-.0245+.024*math.sin(t))) for t in np.linspace(0,pi/2,5)]; i_=[(sx*(X0-.0245+.0195*math.cos(t)),sy_*(Y0-.0245+.0195*math.sin(t))) for t in np.linspace(pi/2,0,5)]; m.skin([[V((*q,z)) for q in a+i_] for z in(.012,.237)],b,(True,True),True,40)
    shell(m,-X0+.007,X0-.007,-Y0+.007,Y0-.007,[(.014,.0065),(.012,.0060),(.010,0),(.0055,0),(.005,-.002),(.005,-.005),(.013,-.005)],.018,b,(False,False),4,.8,30)
    fl=[]; n=5
    for i in range(n):
        for j in range(n): dx,dy=2*(X0-.010)/n,2*(Y0-.010)/n; cx=-X0+.010+dx*(i+.5); cy=-Y0+.010+dy*(j+.5); fl.append([(cx-dx/2+.0028,cy-dy/2+.0028),(cx+dx/2-.0028,cy-dy/2+.0028),(cx+dx/2-.0028,cy+dy/2-.0028),(cx-dx/2+.0028,cy+dy/2-.0028)])
    m.plate([[(-X0+.0055,-Y0+.0055),(X0-.0055,-Y0+.0055),(X0-.0055,Y0-.0055),(-X0+.0055,Y0-.0055)]]+fl,(.010,.0145),b,0,None,1,w=.7)
    # scale: pressed steel, ribbed mat, a window for the figures the game writes
    s=P("scale",lg=.7); sh=K('scw','x','z'); sec=[(.012,-.006),(.010,-.001),(.013,0),(.036,0),(.0435,-.0035),(.0475,-.011),(.0485,-.020)]; shell(s,-.160,.160,-.150,.150,sec,.030,sh,(True,False),7,1.2,60); shell(s,-.160,.160,-.150,.150,[(.0485,-.020),(.0490,-.0201)],.030,sh,(False,True),7,1.2,30)
    s.skin([[V((a,b,z)) for a,b in rr(-.135,.135,-.128,.078,.014,5)] for z in(.0488,.0505)],K('mat_','x','z'),(False,True),True,30,1.2); s.skin([[V((a*k-(0),b_,z)) for a,b_ in rr(-.072,.072,.090-g,.140+g,.008,4)] for k,g,z in((1.04,.002,.0489),(1.03,.0015,.0522),(1.,0,.0525),(.96,-.003,.0518))],K('bez','x','z'),(False,False),True,40,1.4); s.skin([[V((a,b_,.0519)) for a,b_ in rr(-.070,.070,.092,.138,.006,4)],[V((a*.99,.115+(b_-.115)*.99,.0519)) for a,b_ in rr(-.070,.070,.092,.138,.006,4)]],K('lcd','x','z'),(False,True),True,30,1.6,out=(0,0,1))
    for sx in(-1,1):
        for y in(-.115,.115): s.lathe([(.013,0),(.014,.002),(.012,.013)],K('ft_'),(sx*.125,y,0),12,w=.6)
    return [p.done(.25,0.),c.done(None,0.),m.done(None,0.),s.done(None,0.)]
def chips(x,q,sd,amt,base,under=(.30,.29,.28)):      # knocks at the corners: primer ring, bare metal, a rusty heart
    e=np.clip(x.edge[q]*1.2,0,1); f=x.n(.018,sd,1.2,q); g=x.n(.006,sd+1,1.,q); T=f*.6+g*.3+e*.34+amt; w=ss(.80,.815,T); x.mix(q,w,under,.55,.3,-.00018); x.rust(q,ss(.84,.87,T),sd+2); return w
@S("white",2048,floor=0.)
def paint(x):
    R_=random.Random(21); D=-.262; q=x.on('enamel'); X_,Y,Z=x.P[q].T; a=x.n(.4,1,1.9,q); b=x.n(.05,2,1.5,q); hd=ss(.16,.02,np.hypot((X_+.216)*1.2,np.maximum(abs(Z-.625)-.08,0)))*(Y<-.2); x.c[q]=C(.755,.735,.665)*(.97+.06*a)[:,None]; x.c[q]*=1-(hd*.35+ss(.5,.8,a)*.10)[:,None]*(1-C(.92,.84,.66)); x.r[q]=.24+(b-.5)*.10; x.h[q]=(x.n(.0042,3,1.4,q)-.5)*.00010+(x.n(.25,4,1.9,q)-.5)*.0009
    chips(x,q,5,ss(.30,.05,Z)*.08,None); x.soil(q,hd*.55*ss(.3,.7,b)); x.mul(q,ss(.18,.04,Z)*.30,(.72,.64,.53)); w=strokes(x,q,[(u,v,u+l*math.cos(t),v+l*math.sin(t),R_.uniform(.0002,.0006)) for u,v,l,t in[(R_.uniform(-.23,.23),R_.uniform(.06,.76),R_.uniform(.01,.12),R_.gauss(0,1)) for _ in range(50)]],(0,2)); x.mix(q,w*.45,(.42,.40,.36),.5); x.hollow(q,1.1); x.mix(q,(x.nz[q]>.7)*(.15+.5*a)*.6,(.50,.47,.40),.75); st=x.n(.03,6,1.3,q,(1,1,.06)); x.mul(q,ss(.62,.75,st)*(Y<-.2)*.22,(.75,.62,.45))
    q=x.on('gask','ft_','gap_','grl','coil_'); b=x.n(.03,7,1.4,q); x.c[q]=C(.105,.103,.10)*(.8+.4*b)[:,None]; x.r[q]=.7; k=x.on('gask'); x.c[k]=C(.44,.43,.40)*(.7+.5*x.n(.03,8,1.4,k))[:,None]; x.hollow(k,1.3); k=x.on('gap_'); x.c[k]=.02; k=x.on('grl'); x.mix(k,x.n(.05,9,1.5,k)*.5,(.40,.37,.32),.9)
    q=x.on('chro','steel_'); b=x.n(.02,10,1.3,q); f=x.n(.006,11,1.,q); x.c[q]=(.62,.62,.61); x.r[q]=.16+.18*b; x.m[q]=.95; x.mix(q,ss(.62,.72,b*.6+f*.25+x.crev[q]*.3)*.7,(.30,.21,.14),.75,.15); x.hollow(q,.8)
    q=x.on('badge','cbadge'); x.c[q]=(.10,.10,.11); x.r[q]=.3
    for kn,o,w_,h_,t,f_,sz,ink,bg in(('badge',(.1325,D-.0042,.738),.076,.022,"Northwind","Copperplate.ttc",.0125,(.80,.79,.75),(.13,.15,.18)),('cbadge',(0,-.1588,.173),.126,.048,"TAMARACK","DIN Condensed Bold.ttf",.032,(.80,.78,.72),(.40,.055,.045))):
        q=x.on(kn); cv=Cv(w_,h_,.0004); x.c[q]=bg; im=cv.text(t,sz,(0,0),f_,sx=1.15); w=x.decal(im,cv,o,(1,0,0),(0,0,1),q,.02); x.mix(q,w,ink,.25,.6 if kn=='badge' else 0.); x.h[q]+=w*.0005; x.mix(q,x.edge[q]*.6,(.62,.61,.58),.3,.6)
    for k,pt in enumerate(x.parts):
        if pt.get("kind")!="stk": continue
        q=np.nonzero(x.pid==k)[0]; a_,b_,w_,h_,t,n=STK[pt["i"]]; cv=Cv(w_,h_,.0004); T=lambda s_,z,p_=(0,0),f="DIN Condensed Bold.ttf",sx=1.15:cv.text(s_,z,p_,f,sx=sx); one=np.ones_like(cv.x); A_=lambda d:np.clip(.5-d/cv.px,0,1)
        lay={'rad':[((.12,.16,.36),one),((.80,.62,.12),A_(abs(np.hypot(cv.x,cv.y+.03)-.045)-.003)),((.82,.80,.74),T("WHRO 91.3",.018,(0,.008))),((.82,.80,.74),T("night signals",.010,(0,-.012)))],'sun':[((.80,.56,.10),one),((.62,.16,.06),A_(np.hypot(cv.x,cv.y)-.014)),((.62,.16,.06),A_(abs(((np.arctan2(cv.y,cv.x)/pi*6)%1)-.5)*.02-.0045)*(np.hypot(cv.x,cv.y)>.018)*(np.hypot(cv.x,cv.y)<.026))],'tape':[((.72,.69,.60),one),((.12,.12,.14),T("NOT FOOD!!",.020,(0,0),"Bradley Hand Bold.ttf"))],'band':[((.07,.07,.075),one),((.76,.74,.70),T("DUST",.024,(0,.014))),((.76,.74,.70),T("CHOIR",.021,(0,-.010))),((.55,.08,.06),A_(abs(cv.y+.027)-.002))],'dot':[((.10,.34,.22),one),((.80,.78,.70),A_(abs(np.hypot(cv.x,cv.y)-.020)-.0015)),((.80,.78,.70),T("7",.030))],'pine':[((.74,.72,.64),one),((.09,.24,.16),A_(np.maximum(abs(cv.x)-.012*(1-((cv.y+.018)/.036))*(1.3+.5*np.sin(cv.y*500)),abs(cv.y)-.018))),((.45,.12,.08),T("KEEP IT WILD",.008,(0,-.0195)))],'moth':[((.17,.14,.20),one),((.70,.64,.52),A_(np.hypot(abs(cv.x)-.012,(cv.y-.003)*1.2)-.0105)),((.17,.14,.20),A_(np.hypot(abs(cv.x)-.013,(cv.y-.004))-.0035)),((.70,.64,.52),A_(np.maximum(abs(cv.x)-.0018,abs(cv.y)-.012)))],'dont':[((.78,.68,.12),one),((.08,.08,.08),T("NO TRESPASSING",.0145))],'eight':[((.09,.09,.095),one),((.78,.76,.70),A_(np.hypot(cv.x,cv.y)-.012)),((.09,.09,.095),T("8",.018))]}[n]
        dx,dz=x.x[q]-a_,x.z[q]-b_; u=dx*math.cos(t)+dz*math.sin(t); v=-dx*math.sin(t)+dz*math.cos(t); i=np.clip((u+w_/2)/cv.px,0,cv.nx-1).astype(int); j=np.clip((v+h_/2)/cv.px,0,cv.ny-1).astype(int); x.r[q]=.42
        for col,m in lay: x.mix(q,np.asarray(m,F32)[j,i],col)
        f=x.n(.012,30+k,1.3,q); ed=np.minimum(w_/2-abs(u),h_/2-abs(v)); x.mix(q,ss(.0035,.0005,ed+(f-.5)*.005)*.7,(.62,.60,.54),.8); x.mix(q,ss(.62,.7,f)*.35,(.66,.64,.58),.8); x.mix(q,np.full(len(q),.12),(.55,.50,.40))
    # cooler
    q=x.on('cred'); a=x.n(.2,41,1.8,q); b=x.n(.03,42,1.4,q); x.c[q]=C(.455,.075,.058)*(.90+.2*a)[:,None]; x.r[q]=.30+(b-.5)*.12; x.h[q]=(x.n(.12,43,1.8,q)-.5)*.0012-.0035*np.exp(-((x.x[q]-.14)/.035)**2-((x.z[q]-.13)/.03)**2); T=x.n(.02,44,1.6,q)*.6+x.n(.006,45,1.5,q)*.3-.075+ss(.215,.262,np.hypot(np.maximum(abs(x.x[q])-.20,0)+.20,0))*.14*ss(.38,.05,x.z[q]); x.mix(q,ss(.66,.675,T),(.50,.49,.47),.45,.7,-.0001); x.rust(q,ss(.71,.74,T),46)
    r=random.Random(3); w=strokes(x,q,[(u,v,u+l,v+r.gauss(0,.02),r.uniform(.0002,.0007)) for u,v,l in[(r.uniform(-.26,.2),r.uniform(.05,.3),r.uniform(.01,.1)) for _ in range(60)]],(0,2)); x.mix(q,w*.55,(.60,.36,.32),.5); x.mul(q,ss(.10,.04,x.z[q])*.4,(.66,.58,.48))
    q=x.on('cwhite'); a=x.n(.2,47,1.8,q); b=x.n(.02,48,1.3,q); x.c[q]=C(.715,.690,.605)*(.95+.1*a)[:,None]; x.r[q]=.45+(b-.5)*.2; x.h[q]+=(x.n(.0018,49,.8,q)-.5)*.00006; x.mix(q,x.edge[q]*ss(.4,.6,b)*.7,(.42,.38,.32),.7); x.soil(q,ss(.55,.75,a)*.4); w=strokes(x,q,[(u,v,u+l*math.cos(t),v+l*math.sin(t),r.uniform(.0002,.0006)) for u,v,l,t in[(r.uniform(-.27,.27),r.uniform(-.16,.16),r.uniform(.01,.10),r.gauss(0,1)) for _ in range(90)]],(0,1))*(x.nz[q]>.5); x.mix(q,w*.6,(.38,.35,.30),.7,None,-.0001); x.hollow(q,1.1); x.mul(q,ss(.05,.0,x.z[q])*.4,(.62,.55,.46))
    # crate
    q=x.on('crate'); b=x.n(.03,50,1.4,q); a=x.n(.2,51,1.8,q); x.c[q]=C(.115,.215,.405)*(.88+.2*a)[:,None]; x.r[q]=.46+(b-.5)*.16; x.h[q]+=(x.n(.0025,52,.8,q)-.5)*.00005; co=ss(.012,.0,np.maximum(.165-abs(x.x[q]),0)+np.maximum(.155-abs(x.y[q]),0)); x.mix(q,np.clip(x.edge[q]*1.1+co*.5,0,1)*ss(.42,.60,b)*.65,(.50,.55,.62),.7); x.mix(q,ss(.62,.72,a*.5+b*.4)*.3,(.17,.16,.14),.8); cv=Cv(.27,.04,.0006); t1=cv.text("HOLLIS DAIRY",.026,(0,.004),"DIN Condensed Bold.ttf",sx=1.25); t2=cv.text("UNAUTHORIZED USE IS THEFT",.0075,(0,-.0135),"DIN Condensed Bold.ttf")
    for sg in(-1,1): w=x.decal(np.maximum(t1,t2),cv,(0,sg*.1545,.204),(-sg,0,0),(0,0,1),q,.006)*(x.ny[q]*sg>.5); x.h[q]+=w*.0010; x.mix(q,w*.55,(.42,.48,.56),.65)
    x.hollow(q,1.); x.mix(q,(x.nz[q]>.6)*(.15+.4*a)*.5,(.36,.34,.30),.9)
    # scale
    q=x.on('scw'); b=x.n(.03,53,1.4,q); x.c[q]=C(.71,.695,.645)*(.95+.1*b)[:,None]; x.r[q]=.32; x.hollow(q,1.); chips(x,q,54,-.02,None); x.soil(q,ss(.6,.85,x.n(.1,57,2.2,q))*.22); q=x.on('mat_'); b=x.n(.05,55,1.6,q); x.c[q]=C(.115,.113,.11)*(.8+.4*b)[:,None]; x.r[q]=.72; t=abs((x.y[q]/.0045)%1-.5); x.h[q]+=ss(.10,.30,t)*.0009*(x.nz[q]>.5); x.mul(q,ss(.30,.10,t)*.5,(.45,.45,.45))
    for sx in(-1,1): w=ss(1.1,.75,np.hypot((x.x[q]-sx*.065)/.042,(x.y[q]+.025)/.098))*(.4+.6*b); x.mix(q,w*.5,(.33,.30,.255),.9)
    q=x.on('bez'); x.c[q]=(.13,.13,.135); x.r[q]=.35; q=x.on('lcd'); b=x.n(.02,56,1.4,q); x.c[q]=C(.365,.405,.330)*(.93+.12*b)[:,None]; x.r[q]=.12; x.mul(q,ss(.006,.0,np.minimum(.070-abs(x.x[q]),.023-abs(x.y[q]-.115)))*.5,(.45,.47,.42)); x.mix(q,ss(.6,.8,b)*.15,(.6,.6,.55),.5)
# ==== tripod, laptop, cord reel, cable =================================================================================================
def near(L,d,cut=.02): return rnd(L,cut,3)
@S("gear",1024,floor=0.)
def build():
    p=P("tripod",[(2,.45)],lg=.8); al=K('talu',one=True); bk=K('tblk'); rb=K('trub'); z1=.945
    p.lathe([(.013,-.30),(.013,.06),(.0118,.062)],K('talu',one=True),(0,0,z1+.10),16); p.lathe([(0,-.004),(.010,-.004),(.0145,0),(.0145,.018),(.0125,.022)][::1],bk,(0,0,z1-.200),10)
    p.lathe([(.016,-.040),(.034,-.036),(.036,-.030),(.036,.016),(.030,.022),(.020,.026),(.0185,.050),(.0165,.052)],bk,(0,0,z1),18); p.lathe([(.0165,.050),(.0215,.052),(.0215,.070),(.0165,.072)],K('knurl'),(0,0,z1),18)
    p.lathe([(.006,.030),(.006,.050),(.0125,.052),(.0135,.066),(.010,.070),(0,.071)],K('knurl'),(0,0,z1-.004),14,(math.cos(1.),math.sin(1.),0)); 
    for i in range(3):
        a=-pi/2+2*pi*i/3+(0,.06,-.05)[i]; d=V((math.cos(a),math.sin(a),0)); s_=V((-d.y,d.x,0)); A_=V((0,0,z1-.012))+d*.040; B=V((0,0,.0))+d*.392; u=(B-A_).normalized(); L=(B-A_).length; n=u.cross(s_); M=Matrix((s_,n,u)).transposed().to_4x4(); M.translation=A_
        for sg in(-1,1): p.bar((sg*.0165-.004,-.013,-.010),(sg*.0165+.004,.013,.026),bk,.003,1,M=M,w=1.)
        p.tube([A_-s_*.024,A_+s_*.024],.004,K('tsteel'),8); p.bar((-.0125,-.012,-.012),(.0125,.012,.040),bk,.004,1,M=M,w=1.)
        p.tube([A_+u*.030,A_+u*.360],.0130,K('talu',one=True),10); p.tube([A_+u*.340,A_+u*.660],.0110,K('talu',one=True),12); p.tube([A_+u*.640,A_+u*(L-.012)],.0090,K('talu',one=True),12)
        for t,r in((.345,.0130),(.645,.0110)): p.lathe([(r+.0005,-.018),(r+.0045,-.016),(r+.0045,.016),(r+.0005,.018)],bk,A_+u*t,10,u); p.bar((-.007,-(r+.0125),-.015),(.007,-(r+.0035),.022),K('tlev','z','x'),.0025,1,M=M@T3((0,0,t)),w=1.2)
        if i==0: p.lathe([(.0132,.0),(.0165,.002),(.0165,.150),(.0132,.153)],K('foam',one=True),A_+u*.10,12,u)
        p.lathe([(0,-.034),(.0092,-.032),(.0125,-.022),(.0118,.002),(.0092,.006)][::-1],rb,B-u*.0+V((0,0,.030)),14,u) if False else p.lathe([(0,0),(.011,.0015),(.0128,.010),(.0112,.030),(.0092,.032)],rb,B,10,-u)
        C_=A_+u*.50; H=V((0,0,C_.z+.035)); H=V((0,0,.560)); p.bar((-.0035,-.0015,0),(.0035,.0015,(C_-H).length),K('tsteel','z','y'),.0005,1,M=(lambda z:(z.__setattr__('translation',H),z)[1])(along(C_-H)),w=.8)
    p.lathe([(.0145,-.012),(.020,-.010),(.020,.010),(.0145,.012)],bk,(0,0,.560),16); p.tube([(0,0,.55),(0,0,.80)],.0105,al,12)
    # pan head, plate, long handle
    zt=z1+.160; p.lathe([(.017,0),(.0215,.002),(.0215,.016),(.0235,.018),(.0235,.030),(.019,.034),(.016,.036)],bk,(0,0,zt),18); p.bar((-.017,-.015,zt+.030),(.017,.015,zt+.080),bk,.005,1); p.lathe([(0,-.029),(.0145,-.028),(.0155,-.025),(.0155,.025),(.0145,.028),(0,.029)],bk,(0,0,zt+.066),16,(1,0,0)); p.bar((-.021,-.027,zt+.079),(.021,.027,zt+.089),bk,.003,1); p.bar((-.020,-.025,zt+.0895),(.020,.025,zt+.0935),K('cork_'),.001,1); p.lathe([(.0032,0),(.0032,.007),(0,.0075)],K('tsteel'),(0,0,zt+.0930),10); p.lathe([(.005,.0),(.005,.012),(.011,.014),(.012,.026),(0,.028)],K('knurl'),(.027,0,zt+.066),14,(1,0,0))
    h0=V((-.012,-.022,zt+.058)); hd=V((-.30,-.86,-.42)).normalized(); p.tube([h0,h0+hd*.115],.0042,K('tsteel'),8); p.lathe([(.006,0),(.0115,.004),(.0125,.020),(.0112,.060),(.0125,.098),(.0100,.108),(0,.110)],K('foam',one=True),h0+hd*.085,12,hd)
    # laptop, ten years old: keys, hinge, sockets; the picture is a sheet of its own
    l=P("laptop",lg=.6); bl=K('lbody','x','z'); W,D=.1645,.1145; rg=[[V((a,b,z)) for a,b in rr(-W+g,W-g,-D+g,D-g,.011,4)] for z,g in((.0025,.004),(.0035,.0005),(.006,0),(.0205,0),(.0225,.0008),(.0232,.003))]; l.skin(rg,bl,(True,False),True,40); hole=[(a,b) for a,b in rr(-.143,.143,-.012,.092,.003,2)]
    l.plate([rr(-W+.003,W-.003,-D+.003,D-.003,.009,4),hole,rr(-.052,.052,-.096,-.028,.003,2)],(.0225,.0232),bl,0,None,1); l.bar((-.143,-.012,.0205),(.143,.092,.0212),K('well'),0,1,skip='z-'); l.bar((-.0515,-.0955,.0205),(.0515,-.0285,.0226),K('pad_'),.0004,1,skip='z-')
    rows=[(.0825,.011,[1]*15,"esc F1 F2 F3 F4 F5 F6 F7 F8 F9 F10 F11 F12 ins del".split()),(.0675,.0155,[1]*13+[2],list("`1234567890-=")+["back"]),(.0485,.0155,[1.5]+[1]*12+[1.5],["tab"]+list("QWERTYUIOP[]\\")),(.0295,.0155,[1.8]+[1]*11+[2.2],["caps"]+list("ASDFGHJKL;'")+["enter"]),(.0105,.0155,[2.3]+[1]*10+[2.7],["shift"]+list("ZXCVBNM,./")+["shift"]),(-.0065,.0125,[1.2,1,1,1.2,5.6,1.2,1,1,1,.8],["ctrl","fn","alt","","","alt","ctrl","<","v",">"])]; KEYS.clear()
    for y,h,ws,ls_ in rows:
        k=.2835/sum(ws); x_=-.14175
        for w,t in zip(ws,ls_): KEYS.append((x_+w*k/2,y,t)); l.skin([[V((a,b,z)) for a,b in rr(x_+.0013+g,x_+w*k-.0013-g,y-h/2+g*.6,y+h/2-g*1.4,.0016,1)] for z,g in((.0206,0),(.0231,.0012))],K('key','x','z'),(False,True),True,30,1.35); x_+=w*k
    for sx in(-1,1): l.lathe([(0,-.022),(.0058,-.0218),(.0058,.0218),(0,.022)],bl,(sx*.105,D+.0025,.0205),12,(1,0,0)); [l.lathe([(.0065,0),(.007,.0008),(.006,.0028)],K('trub'),(sx*.145,y,.0),12) for y in(-.095,.095)]
    for y,w,z in((-.02,.007,.012),(.012,.007,.012),(.05,.006,.0125)): l.bar((-W-.0002,y-w,z-.0032),(-W+.0004,y+w,z+.0032),K('port'),0,1,skip='x+')
    M=T3((0,D+.0025,.0205))@RX(-math.radians(20.5)); Hh=.212; ld=K('lbody','x','y'); l.skin([[M@V((a,y,b)) for a,b in rr(-W+g,W-g,.004+g,Hh-g,.010,4)] for y,g in((-.0040,.0010),(-.0030,0),(.0030,0),(.0045,.0025))],ld,(False,True),True,40); l.plate([rr(-W+.001,W-.001,.005,Hh-.001,.009,4),[(-.152,.020),(.152,.020),(.152,.200),(-.152,.200)]],(0,.0006),K('bezl','x','y'),0,M@T3((0,-.0035,0))@FRONT,1); l.bar((-.152,-.0032,.020),(.152,-.0030,.200),K('scrb'),0,1,skip='y+',M=M,w=.2)
    # cord reel: pressed discs, one bent tube for a stand, plug on the floor
    r=P("cord_reel",lg=.8); yl=K('ryel','x','y'); cz=.163; hs=[[(.080*math.cos(a+t),.080*math.sin(a+t)) for t in(-.26,0,.26)] for a in np.arange(6)*pi/3]; hs=[[(q[0]*.72/.8,q[1]*.72/.8) for q in h]+[(q[0]*1.27,q[1]*1.27) for q in h[::-1]] for h in hs]
    for sg in(-1,1):
        MF=T3((0,sg*.058,cz))@(FRONT if sg<0 else RZ(pi)@FRONT); r.plate([[(.1215*math.cos(t),.1215*math.sin(t)) for t in np.linspace(0,2*pi,40,endpoint=False)]]+hs,(0,.0025),yl,0,MF,1); r.skin([[V((a_*math.cos(t),sg*(.058+h_),cz+a_*math.sin(t))) for t in np.linspace(0,2*pi,40,endpoint=False)] for a_,h_ in((.1205,-.0010),(.1258,.0005),(.1262,.0035),(.1240,.0052),(.1205,.0030))],K('ryel','x','y',one=True),(False,False),True,60); r.lathe([(.054,.0025),(.054,.013),(.050,.016),(0,.017)],K('hubk'),(0,sg*.058,cz),20,(0,sg,0))
    for a,b in((-.022,.018),(.022,.018),(-.022,-.020),(.022,-.020)): r.bar((a-.0145,-.0765,cz+b-.0155),(a+.0145,-.0745,cz+b+.0155),K('rsock','x','y',at=(a,b)),.002,1,skip='y+')
    r.lathe([(.005,0),(.005,.004),(0,.0045)],K('rred'),(0,-.075,cz+.041),10,(0,-1,0)); r.lathe([(.103,-.0555),(.1088,-.050),(.1100,-.03),(.1088,-.012),(.1105,.012),(.1090,.034),(.1092,.050),(.103,.0555)],K('rcord','y','x',one=True),(0,0,cz),40,(0,1,0)); st=K('rtub',one=True)
    for sg in(-1,1): r.tube(rnd([(-.115,sg*.100,.0105),(-.085,sg*.100,.012),(-.028,sg*.0935,.292),(-.022,sg*.0935,.309)][:3]+[(0,sg*.0935,.306),(.028,sg*.0935,.292),(.085,sg*.100,.012),(.115,sg*.100,.0105)],.030,3),.0092,st,8,sharp=70); r.tube([(sg*.115,-.110,.0095),(sg*.115,.110,.0095)],.0092,st,8,sharp=70); r.lathe([(.010,0),(.010,.022)],K('rtub'),(0,sg*.0755,cz),12,(0,sg,0)); r.tube([(0,sg*.0935,cz),(0,sg*.0935,.30)],.0065,st,7)
    r.tube([(0,-.0935,.306),(0,.0935,.306)],.0115,K('foam',one=True),12); r.tube(rnd([(.070,.075,cz+.045),(.070,.094,cz+.045)],.004,2),.0075,K('hubk',one=True),10)
    r.tube(rnd([(.107,.010,cz-.02),(.128,.004,.10),(.133,-.015,.03),(.128,-.050,.0052),(.06,-.095,.0050),(-.02,-.088,.0050),(-.06,-.060,.0050)],.03,3),.0044,K('rcord','x','y',one=True),5); r.lathe([(.0045,0),(.008,.004),(.013,.014),(.0145,.030),(.0145,.040),(0,.041)],K('hubk'),(-.058,-.061,.0145),14,(-.86,.48,0)); [r.bar((.041,k-.003,-.0008),(.058,k+.003,.0008),K('tsteel'),0,1,M=T3((-.058,-.061,.0145))@RZ(math.atan2(.48,-.86))) for k in(-.0062,.0062)]
    # the orange lead on the board: over and under, never twice the same
    c=P("cable_coil",lg=1.4); R_=random.Random(4); pt=[]; N=8
    for i in range(N*21): t=i/21; a=2*pi*t; k=math.floor(t); ro=.128+.011*math.sin(t*2.3)+.006*math.sin(t*5.1+a*.3); pt.append(V((ro*math.cos(a)*.93+.004*math.sin(k*7.),-.030+.017*math.sin(t*3.7)+.004*math.cos(a*2+k),ro*1.12*math.sin(a)-.012*(math.sin(a)<0)+.006*math.sin(k*3.1))))
    pt+=[V((.118,-.046,-.05)),V((.108,-.050,-.12)),V((.098,-.048,-.150))]; c.tube(pt,.0045,K('ocord','x','y',one=True),5,sharp=90); e=K('hubk'); c.lathe([(.0045,0),(.008,.004),(.0125,.012),(.0135,.030),(.0135,.040),(0,.041)],e,(.098,-.048,-.148),12,(-.12,.02,-1)); [c.bar((k-.003,-.0008,-.057),(k+.003,.0008,-.040),K('tsteel'),0,1,M=T3((.098,-.048,-.148))@RY(.12)) for k in(-.006,.006)]
    for a_ in(1.75,):      # hook-and-loop strap round the bundle
        ce=V((.128*math.cos(a_)*.93,-.030,.128*1.12*math.sin(a_))); u=V((math.cos(a_)*.93,0,1.12*math.sin(a_))).normalized(); t_=V((0,1,0)).cross(u).normalized(); c.tube([ce+u*.024*math.cos(t)+V((0,1,0))*.026*math.sin(t) for t in np.linspace(0,2*pi,12,endpoint=False)],.0012,K('foam'),4,closed=True,up=tuple(t_),r2=.009,sharp=50)
    c.tube(rnd([(-.004,.062,.150),(-.004,-.050,.150),(-.004,-.058,.168)],.006,3),.0024,K('tsteel',one=True),7)
    return [p.done(None,0.),l.done(None,0.),r.done(None,0.),c.done()]
KEYS=[]
@S("gear",1024,floor=0.)
def paint(x):
    R_=random.Random(5)
    def base(k,c,r,m=0.,v=.2,sz=.03,sd=0): q=x.on(*k); b=x.n(sz,sd+10,1.4,q); f=x.n(.004,sd+11,.9,q); x.c[q]=C(*c)*(1+(b-.5)*v*2+(f-.5)*.12)[:,None]; x.r[q]=r+(b-.5)*.18+(f-.5)*.08; x.m[q]=m; x.h[q]+=(f-.5)*.00005; return q,b,f
    q,b,f=base(('talu',),(.150,.150,.155),.36,.35); g=x.n(.03,1,.7,q,(1,1,.05)); x.mix(q,ss(.76,.80,b*.5+g*.4+f*.2)*.7,(.48,.48,.475),.34,.9); x.mix(q,x.up[q]*.3,(.36,.34,.30),.85,0.); q,b,f=base(('tblk','tlev'),(.098,.097,.098),.52); x.mix(q,x.edge[q]*ss(.4,.6,b)*.7,(.33,.33,.32),.5); x.hollow(q,.9); x.mix(q,x.up[q]*b*.6,(.36,.34,.30),.9); k=x.on('tlev'); x.c[k]*=C(1.7,1.7,1.75)
    q,b,f=base(('trub','foam','hubk'),(.095,.093,.091),.82); k=x.on('foam'); d,i=x.cells(.0024,2,k); x.h[k]+=ss(0,.3,d)*.0003; x.mix(k,ss(.4,.7,x.n(.03,3,1.4,k))*.35,(.26,.25,.23)); x.mix(q,ss(.5,.8,b)*.35,(.32,.30,.26),.92); q,b,f=base(('tsteel',),(.56,.555,.54),.30,.95); x.mix(q,ss(.5,.75,b)*.55,(.32,.26,.20),.7,.3); q,b,f=base(('knurl',),(.13,.13,.13),.42,.6); an=np.arctan2(x.y[q]-(x.kind[x.pid[q]]=='zz'),x.x[q]); s1=np.sin((x.x[q]+x.y[q])*2600+x.z[q]*2600)*np.sin((x.x[q]+x.y[q])*2600-x.z[q]*2600); x.h[q]+=s1*.0003; x.mix(q,ss(.2,.7,s1)*.5,(.42,.42,.41),.35,.9); q,b,f=base(('cork_',),(.50,.36,.23),.9); d,i=x.cells(.0025,4,q); x.c[q]*=(.75+.45*i)[:,None]
    # laptop
    q,b,f=base(('lbody',),(.235,.238,.245),.42,.25,.1,.06); w=ss(1.,.5,np.hypot((abs(x.x[q])-.085)/.055,(x.y[q]+.062)/.045))*(x.nz[q]>.7); x.mix(q,w*(.35+.5*b),(.36,.36,.355),.26); x.mix(q,x.edge[q]*ss(.4,.6,b)*.6,(.52,.52,.51),.4,.5); x.soil(q,ss(.6,.8,b)*.3); q,b,f=base(('well','bezl','port','scrb'),(.060,.060,.062),.5); x.mix(q,b*.25,(.30,.29,.27),.8); k=x.on('port'); x.c[k]=.02
    q,b,f=base(('key',),(.082,.082,.085),.48); x.r[q]-=.16*ss(.5,.7,x.n(.05,5,1.6,q)); im=Cv(.30,.12,.00022); s_=np.zeros_like(im.x)
    for kx,ky,t in KEYS:
        if t: s_=np.maximum(s_,im.text(t,.0062 if len(t)==1 else .0036,(kx-(.003 if len(t)==1 else 0),ky-.04+(.0018 if len(t)==1 else 0)),"DIN Alternate Bold.ttf"))
    w=x.decal(s_,im,(0,.04,.0231),(1,0,0),(0,1,0),q,.004)*(x.nz[q]>.8); x.mix(q,w*.9,(.70,.70,.68)); x.mix(q,x.crev[q]*.5,(.24,.22,.19),.9); q,b,f=base(('pad_',),(.20,.203,.21),.40); x.r[q]-=.14*ss(.04,.01,np.hypot(x.x[q],x.y[q]+.06))
    q=x.on('lbody')      # two stickers by the pad
    for cx,cy,col,t,ink,r_ in((.108,-.074,(.60,.56,.44),"LEAVE",(.14,.24,.18),.019),(-.112,-.080,(.50,.14,.09),"35mm",(.78,.76,.70),.016)): cv=Cv(.05,.05,.0003); a=x.decal(np.clip(.5-(np.hypot(cv.x,cv.y)-r_)/cv.px,0,1).astype(F32),cv,(cx,cy,.0232),(1,0,0),(0,1,0),q,.002)*(x.nz[q]>.8); x.mix(q,a,col,.5,0.); x.mix(q,a*x.decal(cv.text(t,.0105,(0,0),"DIN Condensed Bold.ttf",sx=1.2),cv,(cx,cy,.0232),(1,0,0),(0,1,0),q,.002),ink)
    # reel and leads
    q,b,f=base(('ryel',),(.68,.50,.085),.40); T=b*.5+f*.3+x.edge[q]*.35; x.mix(q,ss(.62,.65,T),(.42,.40,.36),.45,.7,-.0001); x.rust(q,ss(.72,.75,T),6); w=strokes(x,q,[(u,v,u+l*math.cos(t),v+l*math.sin(t),R_.uniform(.0002,.0006)) for u,v,l,t in[(R_.uniform(-.12,.12),R_.uniform(.05,.28),R_.uniform(.01,.07),R_.uniform(0,3)) for _ in range(70)]],(0,2)); x.mix(q,w*.6,(.42,.36,.22),.5); x.mul(q,ss(.5,.7,x.n(.05,7,1.5,q))*.3,(.55,.48,.38)); x.hollow(q,1.)
    q,b,f=base(('rtub',),(.115,.115,.118),.45); x.mix(q,ss(.66,.70,b*.7+f*.3+x.edge[q]*.2),(.40,.38,.35),.45,.7); x.rust(q,ss(.72,.76,b*.7+f*.3),8); q,b,f=base(('rred',),(.52,.05,.04),.35)
    q=x.on('rcord','ocord'); b=x.n(.03,9,1.4,q); f=x.n(.004,12,.9,q); x.c[q]=C(.66,.255,.075)*(.88+.24*b)[:,None]; x.r[q]=.50+(f-.5)*.1; x.mix(q,ss(.60,.78,b*.7+f*.3)*.35,(.20,.15,.11),.6); x.mix(q,x.up[q]*.25,(.45,.40,.33),.85); x.hollow(q,1.1)
    k=x.on('rcord'); ra=np.hypot(x.x[k],x.z[k]-.163); on=(ra>.100)&(ra<.1125)&(abs(x.y[k])<.056); t=(x.y[k]/.0088+np.arctan2(x.x[k],x.z[k]-.163)/(2*pi)+.25*np.sin(np.arctan2(x.x[k],x.z[k]-.163)*2+x.y[k]*60))%1; x.h[k]+=on*.0034*np.sqrt(np.clip(1-(2*t-1)**2,0,1)); x.mul(k,on*ss(.30,.5,abs(t-.5))*.9,(.22,.17,.14))
    q=x.on('rsock'); x.c[q]=(.13,.127,.122); x.r[q]=.45
    for a,b_ in((-.022,.018),(.022,.018),(-.022,-.020),(.022,-.020)): u,v=x.x[q]-a,x.z[q]-.163-b_; sl=np.maximum(ss(.0014,.0008,abs(abs(u)-.0062))*ss(.0044,.0038,abs(v-.003)),ss(.0027,.0021,np.hypot(u,v+.008))); x.mul(q,sl,(.15,.15,.15)); x.h[q]-=sl*.0006
def lapscreen():      # a route planned over a survey sheet; it gives its own light
    W,H=1024,606; y,x=np.mgrid[0:H,0:W].astype(F32); u,v=x/W*3.04,y/H*1.8; r=np.random.default_rng(3); n=lambda b,s:n2(H,W,b,s); h=n(2.1,5)*1.1+n(1.7,6)*.25; con=np.clip(1-abs(((h*34)%1)-.5)*2*3.2+0,0,1)**.7; con=1-np.clip(abs(((h*34)%1)-.5)*2*1.0,0,1); con=ss(.86,.97,con); big=1-abs(((h*6.8)%1)-.5)*2; big=ss(.95,.985,big)
    c=np.zeros((H,W,3),F32)+C(.80,.79,.70); wood=ss(.50,.53,n(1.8,7)); c+=(C(.62,.71,.52)-c)*wood[...,None]*.8; lake=ss(.335,.325,h); c+=(C(.42,.60,.72)-c)*lake[...,None]; c+=(C(.58,.42,.27)-c)*(np.maximum(con*.45,big*.8)*(1-lake))[...,None]
    cv=Cv(3.04,1.8,3.04/W); X_,Y=cv.x[:H,:W],cv.y[:H,:W]; 
    def way(P_,w): return np.clip(.5-(segd(X_,Y,rrs(P_),False)-w)/.004,0,1)[...,None]
    rrs=lambda P_:[(q.x,q.y) for q in rnd([(a,b,0) for a,b in P_],.16,5)]; road=[(-1.6,-.42),(-.8,-.30),(-.35,-.52),(.3,-.2),(.62,.12),(1.6,.25)]; c+=(C(.25,.24,.23)-c)*way(road,.017); c+=(C(.93,.84,.55)-c)*way(road,.010); rt=[(-1.25,-.37),(-.8,-.30),(-.35,-.52),(.3,-.2),(.36,.12),(.20,.36),(.42,.52)]; c+=(C(.80,.12,.10)-c)*way(rt,.012)
    T=lambda t,s,p,col,f="DIN Alternate Bold.ttf":c.__iadd__((C(*col)-c)*cv.text(t,s,p,f)[:H,:W,None]); T("Harrow's End",.085,(-1.02,-.18),(.12,.12,.12)); T("Ashby (abandoned)",.062,(.82,.55),(.50,.06,.05)); T("Mill Pond",.055,(-.2,.42),(.10,.25,.42)); T("4.1 mi   42 min walk",.055,(1.08,-.62),(.12,.12,.12)); c+=(C(.80,.12,.10)-c)*np.clip(.5-(np.hypot(X_-.42,Y-.52)-.028)/.004,0,1)[...,None]
    bar=(Y>.80)[...,None]; c=np.where(bar,C(.20,.22,.25),c); T("trip planner  -  House on Ashby Road",.050,(-.85,.848),(.85,.86,.86)); c=np.where((Y<-.835)[...,None],C(.14,.15,.17),c); return np.clip(c,0,1)
def _extra():
    a=lapscreen(); d=n2(a.shape[0],a.shape[1],1.3,9); sm=n2(a.shape[0],a.shape[1],1.8,10); a=np.concatenate([a,np.ones_like(a[...,:1])],2); fa=save("lapscreen_emit",a[...,:3],None,(0,0,0),False,False); b=np.zeros_like(a); b[...,:3]=.035+.10*ss(.45,.8,d)[...,None]; b[...,3]=1.; fb=save("lapscreen_albedo",b,None,(0,0,0),True,False,alpha=True)
    o3=np.zeros_like(a[...,:3]); o3[...,0]=1; o3[...,1]=.18+.35*ss(.4,.75,sm); fo=save("lapscreen_orm",o3,None,(0,0,0),False,True); nr=np.zeros_like(a[...,:3])+C(.5,.5,1); fn=save("lapscreen_normal",nr[:32,:32],None,(0,0,0),True,True); m=material("own_lapscreen",dict(albedo=fb,orm=fo,normal=fn),True); nt=m.node_tree; t=nt.nodes.new("ShaderNodeTexImage"); t.image=bpy.data.images.load(fa); t.image.name="lapscreen_emit"; bs=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED'); nt.links.new(t.outputs[0],bs.inputs["Emission Color"]); bs.inputs["Emission Strength"].default_value=1.0
    M=T3((0,.117,.0205))@RX(-math.radians(20.5)); co=[M@V((a_,-.0036,b_)) for a_,b_ in((-.1505,.0215),(.1505,.0215),(.1505,.1985),(-.1505,.1985))]; me=bpy.data.meshes.new("scr"); me.from_pydata(co,[],[(0,1,2,3)]); me.uv_layers.new(name="UVMap").data.foreach_set("uv",[0,0,1,0,1,1,0,1]); me.materials.append(m); o=bpy.data.objects.new("scr",me); bpy.context.collection.objects.link(o); return {"laptop":[o]}
SETS["gear"]["extra"]=_extra
# ==== road signs and number plates on the wall =========================================================================================
SG=[("plate_a",.1525,.0765,.012),("plate_b",.1525,.0765,.012),("sign_yellow",.300,.300,.040),("sign_green",.525,.160,.020)]
@S("signs",1024)
def build():
    o=[]
    for n,w,h,r in SG:
        p=P(n,lg=1.2); f=K(n,'x','y'); b=K('back','x','y'); pl=n[0]=='p'; R_=random.Random(n); nx,ny=(9,5) if pl else (9,7); bx,by=R_.uniform(-1,1),R_.uniform(-1,1)
        dip=lambda a,c:-(.0022 if pl else .0045)*(1+math.sin(a/w*2.2+bx)*math.cos(c/h*1.7+by))-(0 if pl else .010)*max(0,(a/w+c/h)*.5*(1 if n!='sign_yellow' else -1)-.62)**1.5*2
        ol=dense(rr(-w,w,-h,h,r,4),w/4); G=np.array([(a,c) for a in np.linspace(-w,w,nx)[1:-1] for c in np.linspace(-h,h,ny)[1:-1]]); pts=[tuple(q) for q in ol]+[tuple(q) for q in G]; m=len(ol); vo,_,fo,*_r=delaunay_2d_cdt([Vector2(q) for q in pts],[(i,(i+1)%m) for i in range(m)],[],1,1e-6); v2=np.array([q[:] for q in vo]); fc=np.array([t for t in fo if len(t)==3])
        for y_,k,fl in((0,f,False),(.0016,b,True)):
            co=np.array([(a,dip(a,c)+y_,c) for a,c in v2]); e=1e-3; nn=np.array([(-(dip(a+e,c)-dip(a-e,c))/2/e*-1,-1,(dip(a,c+e)-dip(a,c-e))/2/e) for a,c in v2]); nn/=np.linalg.norm(nn,axis=1,keepdims=True); t=co[fc]; cr_=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])[:,1]; F_=fc.copy(); s_=(cr_>0)!=fl; F_[s_]=F_[s_][:,::-1]; raw(p,co,F_,-nn if fl else nn,k,1.2 if pl else 1. if not fl else .3)
        p.skin([[V((a*k,dip(a,c)+y,c*k)) for a,c in ol] for k,y in((1.,0),(1.0008,.0008),(1.,.0016))],f,(False,False),True,60,.8)
        for a,c in(((-.089,.0635),(.089,.0635)) if pl else (((0,.262),(0,-.262)) if False else ((-.19,.19),(.19,-.19))) if n=='sign_yellow' else ((0,.118),(0,-.118))): d=dip(a,c); p.lathe([(.0085 if pl else .013,0),(.0083 if pl else .0125,.0008),(.0052 if pl else .008,.001),(.0050 if pl else .008,.0030 if pl else .0055),(0,.0036 if pl else .006)],K('sbolt'),(a,d-.0002,c),12 if pl else 6,(0,-1,0),w=1.4)
        o.append(p.done(.004 if pl else .012))
    return o
@S("signs",1024)
def paint(x):
    q=x.on('back'); x.c[q]=(.50,.50,.49); x.r[q]=.5; x.m[q]=.8
    def weather(q,sd,bare=.0): b=x.n(.03,sd,1.4,q); f=x.n(.005,sd+1,1.,q); T=b*.5+f*.25+x.edge[q]*.10+bare; w=ss(.70,.72,T); x.mix(q,w,(.50,.50,.49),.42,.8,-.00012); x.mix(q,x.n(.12,sd+2,1.6,q)*.22,(.52,.48,.40),.7); st=x.n(.02,sd+3,1.3,q,(1,1,.06)); x.mul(q,ss(.6,.75,st)*.25,(.62,.52,.40)); return b,f
    for n,bg,ink,num,top,bot in(("plate_a",(.70,.69,.645),(.07,.19,.13),"HE\u2022208","NEW ENGLAND","FARM  83"),("plate_b",(.075,.215,.150),(.74,.73,.68),"417\u2022KD","NEW ENGLAND","GREEN HILLS  77")):
        q=x.on(n); x.c[q]=bg; x.r[q]=.40; fr=x.ny[q]<-.6; cv=Cv(.305,.153,.0004); a=cv.text(num,.094,(0,-.008),"DIN Condensed Bold.ttf",sx=1.22); b=np.maximum(cv.text(top,.021,(0,.0575),"Copperplate.ttc",sx=1.1),cv.text(bot,.0165,(0,-.0632),"DIN Condensed Bold.ttf",sx=1.2)); bd=np.clip(1-abs(rrd(cv.x,cv.y,-.1465,.1465,-.0705,.0705,.009))/.0022,0,1).astype(F32); soft=(a*2+np.roll(a,3,0)+np.roll(a,-3,0)+np.roll(a,3,1)+np.roll(a,-3,1))/6; o=(0,-.003,0); g=lambda im:x.decal(im.astype(F32),cv,o,(1,0,0),(0,0,1),q,.02)*fr; wA=g(a); wB=g(b); f=x.n(.006,31,1.,q); x.mix(q,np.maximum(wA,wB)*(1-.8*ss(.60,.68,f*.6+x.n(.03,32,1.4,q)*.5)),ink,.42); x.h[q]+=g(soft)*.0013+g(bd)*.0012; weather(q,33,.0)
        for u,col,t in((-.128,(.62,.15,.08),"JUN"),(.128,(.72,.60,.12),"83" if n[-1]=="a" else "77")): s_=Cv(.024,.018,.0004); e=x.decal(np.ones_like(s_.x),s_,(u,-.003,-.0615),(1,0,0),(0,0,1),q,.02)*fr; x.mix(q,e*.9,col,.4); x.mix(q,e*x.decal(s_.text(t,.012,(0,0),"DIN Condensed Bold.ttf",sx=1.2),s_,(u,-.003,-.0615),(1,0,0),(0,0,1),q,.02),(.08,.08,.08))
        x.rust(q,ss(.74,.78,x.n(.02,34,1.3,q)*.5+ss(.030,.006,np.hypot(abs(x.x[q])-.089,np.maximum(.0635-x.z[q],-.01)*.5))*.5),35)
    def sheet(q):      # reflective sheeting: a honeycomb of little cells
        X_,Z=x.x[q]/.0036,x.z[q]/.0036; a=X_; b=(X_+Z*1.7320508)/2; c=(-X_+Z*1.7320508)/2; d=np.maximum.reduce([abs((t%1)-.5) for t in(a,b,c)]); x.h[q]+=ss(.5,.42,d)*.00009; x.r[q]=.34
    q=x.on('sign_yellow'); fr=x.ny[q]<-.6; x.c[q]=(.735,.545,.085); sheet(q); r=rrd(x.x[q],x.z[q],-.289,.289,-.289,.289,.032); bl=ss(.0012,.0,abs(r+.0075)-.0075); cv=Cv(.6,.36,.0006); s2=math.sqrt(.5); w=x.decal(np.maximum(cv.text("SEASONAL",.120,(0,.062),"DIN Condensed Bold.ttf",sx=1.12),cv.text("ROAD",.120,(0,-.066),"DIN Condensed Bold.ttf",sx=1.12)),cv,(0,-.008,0),(s2,0,-s2),(s2,0,s2),q,.03); x.mix(q,np.maximum(bl,w)*fr*(1-.35*ss(.62,.7,x.n(.02,36,1.3,q))),(.065,.062,.058),.5); weather(q,37)
    for cx,cz,rr_ in((.07,.11,.0062),(-.16,-.05,.0058),(.02,-.17,.006)): d=np.hypot(x.x[q]-cx,x.z[q]-cz); x.h[q]-=fr*ss(.020,.004,d)*.0035; x.mix(q,fr*ss(rr_*1.9,rr_*1.7,d+(x.n(.006,38,1.,q)-.5)*.005),(.42,.40,.37),.5,.7); x.rust(q,fr*ss(rr_*2.6,rr_*1.2,d+(x.n(.006,39,1.,q)-.5)*.006)*.8,40); x.mul(q,fr*ss(rr_,rr_*.8,d),(.06,.06,.06))      # somebody's target practice
    q=x.on('sign_green'); fr=x.ny[q]<-.6; x.c[q]=(.055,.245,.165); sheet(q); r=rrd(x.x[q],x.z[q],-.525,.525,-.160,.160,.02); cv=Cv(1.05,.32,.0008); w=x.decal(np.maximum(cv.text("Harrow's End",.128,(-.085,-.005),"DIN Alternate Bold.ttf"),cv.text("4",.150,(.425,-.005),"DIN Alternate Bold.ttf")),cv,(0,-.008,0),(1,0,0),(0,0,1),q,.03); x.mix(q,np.maximum(ss(.0012,.0,abs(r+.013)-.005),w)*fr*(1-.3*ss(.62,.7,x.n(.02,41,1.3,q))),(.74,.75,.70),.36); weather(q,42,.0); x.mix(q,ss(.66,.8,x.n(.05,43,1.5,q)+ss(.02,.16,x.z[q])*.05)*.5,(.18,.21,.13),.9)
    q=x.on('sbolt'); b=x.n(.006,44,1.2,q); x.c[q]=(.42,.40,.37); x.r[q]=.55; x.m[q]=.7; x.rust(q,ss(.35,.6,b),45)
# ==== cans, mugs, jars, pizza ===========================================================================================================
def turned(p,prof,kind,M,N_=28,w=1.,sharp=40,crush=0.,**kw):      # a turned thing that remembers its own axis, so a label can be wrapped round it
    k=K(kind,'z','y',M=M,one=True,**kw); rg=[]
    for r,z in prof:
        ring=[]
        for i in range(N_):
            a=2*pi*i/N_; q=V((r*math.cos(a),r*math.sin(a),z))
            if crush: s_=math.exp(-((z-.055)/.030)**2); q.x*=1-crush*s_*(.5+.5*math.cos(2*a)); q.y*=1-crush*.35*s_*(.5+.5*math.sin(3*a)); q.z-=crush*.030*ss(.03,.09,z)*(1+.35*math.cos(a)); q.x+=crush*.010*ss(.04,.12,z)
            ring.append(M@q)
        rg.append(ring)
    p.skin(rg,k,(prof[0][0]>1e-6 and prof[0][0]<.0 ,False),True,sharp,w); return k
def up(x,y,z=0.,a=0.): return T3((x,y,z))@RZ(a)
CANB=[(0,.012),(.018,.0085),(.0235,.0018),(.0255,.0),(.0278,.002),(.0325,.011),(.03305,.014),(.03305,.104),(.0318,.1095),(.0282,.1175),(.0272,.1195),(.0280,.1212),(.0272,.1222),(.0262,.1208),(.0252,.1155),(.0235,.1150),(0,.1158)]
@S("cans",2048,floor=0.)
def build():
    b=P("beer_cans",lg=.6)
    for i,(x_,y_,a,cr_) in enumerate(((.068,.030,.4,0),(-.010,-.066,2.6,0),(-.062,.040,4.4,.42))):
        M=up(x_,y_,0,a); turned(b,CANB,'can',M,24,2.4,40,cr_,n=i); top=.1158-(cr_*.030 if cr_ else 0); dx=cr_*.010; T_=M@T3((dx,0,0)); ov=[(.0085*math.cos(t)+.0125,.0065*math.sin(t)) for t in np.linspace(0,2*pi,12,endpoint=False)]
        b.plate([ov],(0,.0003),K('hole'),0,T_@T3((0,0,top)),1,w=.8); tb=[(-.0145+a_,b_) for a_,b_ in rr(-.0015,.0185,-.0075,.0075,.006,3)]; b.plate([tb,[(-.0145+a_,b_) for a_,b_ in rr(.0010,.0085,-.0042,.0042,.003,2)]],(.0012,.0022),K('tab'),0,T_@T3((0,0,top))@RY(-.05),1,w=1.3)
    m=P("mugs",lg=.6)
    for i,(x_,y_,a) in enumerate(((0,0,.0),(.158,.046,2.2))):
        r,h=(.041,.094) if i==0 else (.0395,.088); M=up(x_,y_,0,a); pr=[(.0,.0035),(r*.70,.0032),(r*.72,.0005),(r*.80,.0),(r*.84,.0018),(r*.97,.006),(r,.012),(r,h-.004),(r-.0006,h-.0012),(r-.0022,h),(r-.0038,h-.0014),(r-.0042,h-.006),(r-.0042,.014),(r*.8,.0075),(0,.0065)]; turned(m,pr,'mug',M,28,1.6,60,n=i)
        c=[M@V(q) for q in((r-.002,0,h*.80),(r+.012,0,h*.845),(r+.0265,0,h*.76),(r+.0300,0,h*.54),(r+.0225,0,h*.33),(r+.010,0,h*.225),(r-.002,0,h*.20))]; m.tube(rnd(c,.012,4),.0062,K('mugh',M=M,n=i,one=True),10,None,False,False,1.2,tuple(M.to_3x3()@V((0,1,0))),60,.0042)
        z_=.040 if i==0 else .012; m.skin([[M@V(((r-.0043)*k*math.cos(t),(r-.0043)*k*math.sin(t),z_+(.0006 if k>.98 else 0))) for t in np.linspace(0,2*pi,28,endpoint=False)] for k in(1.,.96)],K('coff',n=i),(False,True),True,60,.8,out=(0,0,1))
    g=P("paint_cans",lg=.7); tin=[(.0,.0065),(.076,.006),(.079,.0),(.0838,.0),(.0845,.0022),(.0838,.0045),(.0826,.006),(.0826,.182),(.0838,.1838),(.0845,.1865),(.0838,.189),(.0795,.189),(.0785,.184),(.0745,.184),(.0735,.1895),(.0705,.1895),(.0690,.186),(0,.1865)]
    for i,(x_,y_,a) in enumerate(((-.186,.024,.3),(.004,.030,-.5),(.176,.020,.9))):
        M=up(x_,y_,0,a); turned(g,tin,'pcan',M,24,1.05,34,n=i)
        for s_ in(-1,1): g.lathe([(.0105,-.0005),(.0098,.0035),(.0055,.0050),(.0050,.0075),(0,.008)],K('tinp'),M@V((0,s_*.0826,.150)),8,M.to_3x3()@V((0,s_,0)))
        th=(1.18,-1.05,1.30)[i]; hd=[M@V((.0885*math.sin(th)*math.sin(t) if False else .0915*math.sin(t)*math.sin(th),-.0885*math.cos(t),.150+.0915*math.sin(t)*math.cos(th))) for t in np.linspace(0,pi,11)]; g.tube(hd,.0017,K('tinp',one=True),5)
    M=up(-.075,-.118,0,.2); turned(g,[(0,.004),(.046,.004),(.049,0),(.0520,.0002),(.0525,.003),(.0510,.005),(.0510,.112),(.0525,.114),(.0520,.117),(.0480,.117),(.0472,.113),(.0440,.113),(.0432,.117),(0,.1155)],'pcan',M,18,1.1,34,n=3)
    g.bar((-.155,-.0135,0),(.155,.0135,.0048),K('stir','x','z'),.0008,1,M=T3((-.070,.030,.1905))@RZ(.16),w=1.2)      # stirring stick across two lids
    M=T3((.072,-.118,.010))@RZ(-.5); g.bar((-.030,-.022,-.0065),(.030,.022,.0065),K('ferr'),.002,1,M=M@T3((.025,0,0)),w=1.2); g.skin([[M@V((x_,y_*k,z_*k2)) for y_,z_ in rr(-.021,.021,-.006,.006,.005,2)] for x_,k,k2 in((-.005,1.,1.),(-.035,1.05,.9),(-.056,1.0,.35))],K('brist','x','z'),(False,True),True,50,1.3); g.skin([[M@V((x_,y_*k,z_*k)) for y_,z_ in rr(-.010,.010,-.0060,.0060,.0055,2)] for x_,k in((.054,1.35),(.070,.95),(.100,.80),(.150,1.05),(.175,.95),(.181,.6))],K('brh','x','z'),(True,True),True,50,1.2)
    s=P("spray_cans",lg=.6); sb=[(0,.004),(.025,.004),(.0300,.0),(.0330,.0008),(.0338,.003),(.0326,.0055),(.0326,.150),(.0338,.1525),(.0330,.1550),(.0300,.156),(.024,.165),(.0165,.1705),(.0150,.1745),(.0130,.1750),(.0115,.1725),(.0045,.1725),(.0042,.177)]; R_=random.Random(5)
    for i in range(5):
        M=up(-.150+.0745*i+R_.uniform(-.003,.003),R_.uniform(-.014,.014),0,R_.uniform(-.7,.7)); turned(s,sb[:11] if i!=3 else sb,'scan',M,17,1.35,40,n=i)
        if i==3: s.lathe([(.0062,0),(.0065,.010),(.0060,.013),(0,.0135)],K('nozz',M=M,n=i),M@V((0,0,.1745)),12)
        else: turned(s,[(.0302,.1560),(.0327,.1565),(.0327,.168),(.0318,.169),(.0312,.1935),(.0290,.1965),(.006,.1968),(.005,.1958),(0,.1958)],'scap',M,17,1.05,40,n=i)
    z=P("pizza_box",lg=.9); H=.203; kr=K
    for j,(zb,a,opn) in enumerate(((.001,.0,.0),(.0385,.055,.20))):
        M=RZ(a)@T3((.004*j,0,zb)); t=.0022; z.bar((-H,-H,0),(H,H,t),K('box_','x','z',j=j,f='b'),0,1,M=M)
        for p0,p1 in(((-H,-H,t),(H,-H+t,.0345)),((-H,H-t,t),(H,H,.0345)),((-H,-H+t,t),(-H+t,H-t,.0345)),((H-t,-H+t,t),(H,H-t,.0345))): z.bar(p0,p1,K('box_','x' if p1[0]-p0[0]>.1 else 'y','y' if p1[0]-p0[0]>.1 else 'x',j=j,f='s'),.0004,1,M=M,w=1.1)
        L_=M@T3((0,H,.0350))@RX(-opn); g_=7; rg=[[L_@V((x_,-2*H*v-.0015,.0014+.004*(1-(x_/H)**2)*math.sin(pi*v)+(0 if opn else .0)+(.012*max(0,v-.8)*5*max(0,x_/H-.2) if opn else 0))) for x_ in np.linspace(-H-.0015,H+.0015,g_)] for v in np.linspace(0,1,7)]; z.skin(rg,K('box_','x','z',j=j,f='l',L=L_),(False,False),False,60,1.25,out=(0,0,1)); rg2=[[q+(L_.to_3x3()@V((0,0,-.0022))) for q in r_] for r_ in rg]; z.skin(rg2,K('box_','x','z',j=j,f='u',L=L_),(False,False),False,60,1.,out=(0,0,-1)); ed=[rg[-1],rg2[-1]]; z.skin(ed,K('box_','x','y',j=j,f='e'),(False,False),False,60,1.,out=(0,-1,0)); 
        for sg in(0,-1): z.skin([[r_[sg] for r_ in rg],[r_[sg] for r_ in rg2]],K('box_','y','x',j=j,f='e'),(False,False),False,60,1.,out=((-1,0,0) if sg==0 else (1,0,0)))
        z.bar((-H,-H-.0025,.002),(H,-H-.0002,.0335),K('box_','x','y',j=j,f='s'),.0004,1,M=M@T3((0,-.0,0)),w=1.1)
        if opn:
            for (cx,cy,b_) in((-.10,-.12,.4),(-.02,-.155,2.0),(.10,-.10,4.)): c=[M@V((cx+.052*math.cos(b_+u),cy+.052*math.sin(b_+u),.0125+.003*math.sin(u*3))) for u in np.linspace(0,1.7,7)]; z.tube(c,.0125,K('crust',one=True),8,lambda t:.62+.38*math.sin(pi*min(max(t,.06),.94))**.5,w=1.3,r2=.0095)
    return [q.done(None,0.) for q in(b,m,g,s,z)]
def wrap(x,q,M,cv,imgs,z0,a0=0.,r=None):      # look drawings up round the axis: cv.w is once round
    L=(x.P[q]-np.array(M.translation,F32))@np.array(M.to_3x3(),F32); a=np.arctan2(L[:,1],L[:,0])+a0; u=((a/(2*pi)+.5)%1)*cv.nx; v=(L[:,2]-z0)/cv.h*cv.ny+0.; ok=(v>0)&(v<cv.ny-1); u-=.5; v-=.5; i=np.floor(u).astype(int); j=np.clip(np.floor(v).astype(int),0,cv.ny-2); fu,fv=u-i,np.clip(v-j,0,1); i0,i1=i%cv.nx,(i+1)%cv.nx; return [np.where(ok,(im[j,i0]*(1-fu)+im[j,i1]*fu)*(1-fv)+(im[j+1,i0]*(1-fu)+im[j+1,i1]*fu)*fv,0).astype(F32) for im in imgs],L,ok
@S("cans",2048,floor=0.)
def paint(x):
    R_=random.Random(7); T_=lambda cv,t,s,p,f="DIN Condensed Bold.ttf",sx=1.1:cv.text(t,s,p,f,sx=sx)
    for k,pt in enumerate(x.parts):
        kd=pt.get("kind"); 
        if kd not in("can","mug","mugh","pcan","scan","scap","nozz","box_","coff"): continue
        q=np.nonzero(x.pid==k)[0]
        if not len(q): continue
        n=pt.get("n",0); b=x.n(.03,1,1.4,q); f=x.n(.005,2,1.,q)
        if kd=="can":
            W=2*pi*.033; cv=Cv(W,.093,.0002); bg,ink,ac,nm,sb=(((.62,.60,.52),(.36,.06,.05),(.70,.56,.22),"PINE TAR","DARK LAGER"),((.075,.17,.30),(.76,.75,.71),(.62,.12,.08),"HIGH RIDGE","PALE ALE"),((.60,.145,.07),(.78,.76,.68),(.10,.09,.08),"OLD CROWBAR","AMBER"))[n]; X_,Y=cv.x,cv.y; im=np.zeros_like(X_)
            for o in(-W/4,W/4): im=np.maximum(im,np.maximum(T_(cv,nm,.0195 if len(nm)<9 else .0165,(o,.008),sx=1.),T_(cv,sb,.0070,(o,-.010),"Copperplate.ttc")))
            im=np.maximum(im,T_(cv,"12 FL OZ   brewed & canned in Harrow's End",.0032,(0,-.040))); acc=np.maximum(ss(.0006,.0,abs(abs(Y)-.0385)-.0010),np.maximum.reduce([ss(.0006,.0,abs(np.hypot((X_-o)*.62,Y-.0)-.0235)-.0007) for o in(-W/4,W/4)])); (iw,ac_),L,ok=wrap(x,q,pt["M"],cv,[im,acc],.0130 if n<2 else .008); r=np.hypot(L[:,0],L[:,1]); x.c[q]=(.72,.72,.73); x.r[q]=.26+.1*b; x.m[q]=1.; sd=ok&(r>.026 if n<2 else r>.0); x.mix(q,sd*1.,bg,.27,.35); x.mix(q,sd*ac_,ac,.27,.45); x.mix(q,sd*iw,ink,.27,.2); x.mix(q,x.edge[q]*ss(.45,.6,b)*.5,(.72,.72,.73),.3,.9); x.r[q]+=sd*ss(.5,.7,x.n(.02,3,1.5,q))*.14; x.h[q]+=(b-.5)*.0002; x.mix(q,x.crev[q]*.5,(.30,.25,.20),.6)
        if kd in("mug","mugh"):
            M=pt["M"]; bg=((.74,.72,.66),(.115,.19,.215))[n]; x.c[q]=C(*bg)*(.95+.1*b)[:,None]; x.r[q]=.14+.08*b; x.h[q]+=(x.n(.02,4,1.6,q)-.5)*.0002
            cv=Cv(2*pi*.041,.07,.0003); 
            if n==0: im=np.maximum(T_(cv,"WORLD'S OKAYEST",.0098,(0,.012)),T_(cv,"NIGHT WATCHMAN",.0098,(0,-.002))); im=np.maximum(im,np.clip(1-abs(abs(cv.y-.005)-.0165)/.0005,0,1)*(abs(cv.x)<.026))
            else: im=np.clip(.5-(abs(np.hypot(cv.x,cv.y)-.014)-.0016)/cv.px,0,1); im=np.maximum(im,T_(cv,"78.5",.013,(0,0)))
            (iw,),L,ok=wrap(x,q,M,cv,[im],.012,(pi*.5,pi*.5+2.2)[n]); r=np.hypot(L[:,0],L[:,1]); out_=(r>.0385 if n==0 else r>.037)&(x.nz[q]<.5) if kd=="mug" else np.zeros(len(q),bool); x.mix(q,iw*out_*(1-.4*ss(.6,.7,b)),((.12,.13,.16),(.70,.68,.60))[n],.2)
            if kd=="mug":
                ft=(L[:,2]<.0016)&(r<.036); x.mix(q,ft*1.,(.62,.55,.45),.85); ins=(~out_)&(r<.0375)&(L[:,2]>.006); lv=.040 if n==0 else .012; x.mix(q,ins*ss(.0,.05,L[:,2]-lv+.03)*ss(.35,.65,x.n(.02,5,1.4,q))*.35,(.42,.29,.17),.3); x.mix(q,ins*ss(.0022,.0004,abs(L[:,2]-lv-.0025-(b-.5)*.003))*.85,(.20,.11,.055),.4); x.mix(q,ins*ss(.0016,.0003,abs(L[:,2]-lv-.012-(b-.5)*.004))*.45,(.28,.17,.09),.4); a=np.arctan2(L[:,1],L[:,0]); dr=ss(.055,.030,abs(a-1.9+.05*np.sin(L[:,2]*90)))*out_*(L[:,2]>.030); x.mix(q,dr*.6,(.30,.18,.10),.35); ch=ss(.0050,.0036,np.hypot(np.hypot(L[:,0]-.040*math.cos(-1.1),L[:,1]-.040*math.sin(-1.1)),L[:,2]-(.094 if n==0 else .088))+(f-.5)*.003); x.mix(q,ch,(.70,.66,.58),.85,None,-.0004)
            x.hollow(q,.6)
        if kd=="coff": x.c[q]=(.055,.032,.020); x.r[q]=.06
        if kd=="pcan":
            sm=n==3; W=2*pi*(.051 if sm else .0826); hh=.095 if sm else .160; cv=Cv(W,hh,.0005); X_,Y=cv.x,cv.y; pc=((.62,.61,.57),(.215,.30,.31),(.42,.085,.055),(.09,.09,.10))[n]; pap=((.70,.68,.60),(.60,.64,.62),(.70,.60,.36),(.52,.10,.07))[n]; ink=((.16,.24,.34),(.10,.17,.24),(.34,.07,.05),(.76,.72,.62))[n]; nm=("HEARTHSIDE","BLUE HERON","BARN & GATE","IRONHIDE")[n]; s2=("INTERIOR FLAT  -  Chalk","PORCH ENAMEL  -  Slate","EXTERIOR OIL  -  Red","STOVE BLACK")[n]; im=np.zeros_like(X_); sw=np.zeros_like(X_); k_=.62 if sm else 1.
            for o in(-W/4,W/4): im=np.maximum.reduce([im,T_(cv,nm,.034*k_,(o,.034*k_),"Copperplate.ttc",.9),T_(cv,s2,.0125*k_,(o,.008*k_)),T_(cv,"ONE GALLON (3.78 L)" if not sm else "ONE QUART",.0085*k_,(o,-.060*k_)),T_(cv,"stir well  -  keep from frost",.0065*k_,(o,-.047*k_))]); sw=np.maximum(sw,np.clip(.5-rrd(X_-o,Y,-.045*k_,.045*k_,-.036*k_,-.006*k_,.002)/cv.px,0,1))
            (iw,sw_),L,ok=wrap(x,q,pt["M"],cv,[im,sw],.012); r=np.hypot(L[:,0],L[:,1]); R0=.051 if sm else .0826; H=.117 if sm else .189; x.c[q]=C(.60,.60,.59)*(.85+.3*b)[:,None]; x.r[q]=.34+.15*b; x.m[q]=.9; lb=ok&(r>R0-.0015)&(r<R0+.0009); x.mix(q,lb*1.,pap,.62,0.); x.mix(q,lb*sw_,pc,.5,0.); x.mix(q,lb*iw*(1-.5*ss(.6,.72,b)),ink,.6,0.); x.rust(q,(1-lb)*ss(.66,.73,b*.6+f*.2+x.crev[q]*.25),6); x.mul(q,lb*ss(.55,.8,x.n(.05,7,1.6,q))*.4,(.62,.50,.36))
            a=np.arctan2(L[:,1],L[:,0]); dr=np.zeros(len(q),F32); ri=random.Random(n+3)
            for _ in range(7 if n!=2 else 11): c_=ri.uniform(-3.1,3.1); w=ri.uniform(.05,.16)*(1.6 if sm else 1); le=ri.uniform(.02,.13)*(H/.189); da=abs((a-c_+pi)%(2*pi)-pi); zz=H-L[:,2]; e=np.where(zz<le,da/w,np.hypot(da/w,(zz-le)/(w*R0)))+(f-.5)*.25; dr=np.maximum(dr,ss(1.05,.92,e))
            dr=np.maximum(dr*(r>R0-.006),(r>(.0425 if sm else .0700))*(L[:,2]>H-.007)*ss(.40,.50,x.n(.03,8+n,1.5,q)+.06)); x.mix(q,dr,pc,.36,0.,.0007); lid=(r<(.0432 if sm else .0735))&(L[:,2]>H-.006); x.mix(q,lid*ss(.62,.66,x.n(.025,20+n,1.4,q)+.10*ss(.02,.06,r)),pc,.4,0.,.0004); x.h[q]+=lid*ss(.0,.001,abs(r-.052*k_)-.001)*.0
            x.hollow(q,.9); x.mix(q,(x.nz[q]>.7)*(.25+.4*b)*.6,(.42,.40,.35),.9)
        if kd in("scan","scap","nozz"):
            col=((.40,.06,.045),(.62,.61,.57),(.09,.09,.095),(.60,.44,.08),(.10,.24,.36))[n]; cv=Cv(2*pi*.0326,.140,.0004); X_,Y=cv.x,cv.y; nm=("BRICK RED","PRIMER","FLAT BLACK","LIME DUST","BAY BLUE")[n]; im=np.zeros_like(X_); W=cv.w
            for o in(-W/4,W/4): im=np.maximum.reduce([im,T_(cv,"KWIK-COTE",.0205,(o,.030),sx=.95),T_(cv,nm,.0120,(o,.004)),T_(cv,"enamel  /  dries in 20 min",.0062,(o,-.012)),T_(cv,"CAUTION: FLAMMABLE",.0062,(o,-.052))])
            bd=ss(.0006,.0,abs(Y+.034)-.010); (iw,bn),L,ok=wrap(x,q,pt["M"],cv,[im,bd],.008); r=np.hypot(L[:,0],L[:,1])
            if kd=="scan": x.c[q]=(.60,.60,.60); x.r[q]=.35; x.m[q]=.9; lb=ok&(r>.0315)&(r<.0331); x.mix(q,lb*1.,(.135,.14,.15) if n in(1,3) else (.70,.69,.64),.32,0.); x.mix(q,lb*bn,col,.32); x.mix(q,lb*iw,(.74,.72,.66) if n in(1,3) else (.09,.09,.10),.35); x.rust(q,ss(.70,.76,b*.5+f*.2+x.crev[q]*.3+(1-lb)*.1),9)
            else: x.c[q]=C(*col)*(.95+.1*b)[:,None]; x.r[q]=.38
            x.mix(q,ss(.35,.9,f*.7+x.n(.03,40+n,1.4,q)*.5)*ss(.150,.20,L[:,2])*.5,col if n!=1 else (.45,.45,.44),.7); x.mix(q,x.edge[q]*.4,(.50,.49,.47)); x.hollow(q,.8); x.mix(q,(x.nz[q]>.7)*(.2+.3*b),(.40,.38,.33),.9)
        if kd=="box_":
            fc=pt["f"]; x.c[q]=C(*((.60,.455,.30) if fc in"bue" else (.70,.68,.61)))*(.92+.16*b)[:,None]; x.r[q]=.86; fib=x.n(.004,10,.8,q,(1,.4,1)); x.c[q]*=(1+(fib-.5)*.12)[:,None]; x.h[q]+=(fib-.5)*.00004
            if fc=="e": g_=x.G[q][:,0]; w=abs((g_/.0042)%1-.5)*2; x.mul(q,ss(.35,.6,abs(np.sin(g_*1500)))*.0+ss(.4,.8,w)*.45,(.45,.40,.36))
            if fc=="l": L=(x.P[q]-np.array(pt["L"].translation,F32))@np.array(pt["L"].to_3x3(),F32); cv=Cv(.40,.40,.0008); X_,Y=cv.x,cv.y; im=np.maximum.reduce([T_(cv,"SAL'S",.105,(0,.055),"Copperplate.ttc",.95),T_(cv,"PIZZA  &  GRINDERS",.030,(0,-.022)),T_(cv,"Mill St, Harrow's End     555-0163",.0165,(0,-.150)),ss(.001,.0,abs(rrd(X_,Y,-.18,.18,-.18,.18,.02))-.0018)]); im2=np.clip(.5-(np.maximum(np.hypot(X_,Y+.085)-.042,0))/cv.px,0,1)*(((np.arctan2(Y+.085,X_)/pi*4)%1)>.07); i=np.clip((L[:,0]+.2)/cv.px,0,cv.nx-1).astype(int); j=np.clip((L[:,1]+.203+.2)/cv.px,0,cv.ny-1).astype(int); w=np.maximum(im,im2)[j,i]*(1-.3*ss(.5,.7,f)); x.mix(q,w,(.47,.085,.05),.7)
            gr=ss(.60,.70,x.n(.06,11+pt["j"],1.6,q)*.8+b*.2+(.10 if fc in"b" else .03 if fc=="u" else -.13)); x.mix(q,gr*.55,(.36,.225,.12),.38); x.mix(q,x.edge[q]*.4,(.56,.44,.31)); x.hollow(q,.8)
    q=x.on('hole'); x.c[q]=.02; x.r[q]=.9; q=x.on('tab','tinp','ferr'); b=x.n(.01,12,1.3,q); x.c[q]=(.66,.66,.66); x.r[q]=.28+.2*b; x.m[q]=.95; k=x.on('tinp','ferr'); x.mix(k,ss(.4,.7,x.n(.02,13,1.3,k))*.6,(.36,.32,.28),.7,.3)
    q=x.on('stir','brh'); x.wood(q,(.62,.49,.33),(.50,.36,.21),.003,14); u=(x.x[q]+.070)*math.cos(.16)+(x.y[q]-.030)*math.sin(.16); s_=x.kind[x.pid[q]]=='stir'; b=x.n(.012,15,1.3,q); x.mix(q,s_*ss(.070,.078,u+(b-.5)*.03),(.215,.30,.31),.42,None,.0005); k=x.on('brh'); x.mix(k,np.full(len(k),.9),(.34,.10,.07),.4); x.mix(k,ss(.55,.65,x.n(.02,16,1.3,k)),(.60,.47,.32),.7)
    q=x.on('brist'); f=x.n(.01,17,.7,q,(.1,1,1)); x.c[q]=C(.22,.17,.12)*(.6+.8*f)[:,None]; x.r[q]=.85; x.h[q]+=(f-.5)*.0012; x.mix(q,ss(.35,.65,x.n(.02,18,1.4,q)),(.215,.30,.31),.5)
    q=x.on('crust'); b=x.n(.015,19,1.4,q); f=x.n(.004,21,1.,q); x.c[q]=C(.62,.42,.21)*(.75+.5*b)[:,None]; x.r[q]=.8; x.mix(q,ss(.55,.75,b*.6+f*.4+x.up[q]*.08),(.26,.13,.06),.85); x.h[q]+=(b-.5)*.002+(f-.5)*.0006
# ---- jars of screws for the bench: the glass is the game's own, what is in them is painted
JR=[(-.355,.0,.034,.118),(-.232,.012,.040,.142),(-.108,-.008,.036,.122),(.022,.010,.041,.146),(.150,-.004,.034,.118)]
@S("jars",1024,floor=0.)
def build():
    p=P("garage_jars",lg=.7)
    for i,(x_,y_,r,h) in enumerate(JR):
        M=up(x_,y_,0,i*1.7); lv=(.55,.72,.40,.62,.30)[i]*(h-.03); turned(p,[(0,.0052),(r-.0052,.0052),(r-.0036,.009),(r-.0036,lv),(r*.55,lv+.006),(0,lv+.009-.004*(i%2))],'fill',M,18,1.2,50,n=i)
        turned(p,[(r*.80,h-.014),(r*.86,h-.013),(r*.86,h-.001),(r*.83,h+.0012),(r*.80,h+.0004),(0,h+.0010)],'jlid',M,22,1.3,40,n=i)
        lw=(.030,.036,.032,.036,.030)[i]; lz=h*.44; rg=[[M@V(((r+.0007)*math.cos(t),(r+.0007)*math.sin(t),lz+z_)) for t in np.linspace(-lw/r,lw/r,7)] for z_ in(-.0095,.0095)]; M2=T3((x_,y_,0))@RZ(-pi/2+(-.25,.15,.0,.3,-.1)[i])@RZ(-i*1.7)@RZ(i*1.7); rg=[[M2@(M.inverted()@v) for v in g] for g in rg]; p.skin(rg,K('jlab',M=M2,n=i),(False,False),False,70,1.5,out=(0,-1,0))
    return [p.done(None,0.)]
@S("jars",1024)
def extra():      # the game's own glass
    q=P("glass")
    for i,(x_,y_,r,h) in enumerate(JR): turned(q,[(0,.0004),(r-.006,.0),(r-.001,.003),(r,.007),(r,h-.036),(r*.955,h-.027),(r*.83,h-.019),(r*.815,h-.014)],'g',up(x_,y_),16)
    return {"garage_jars":[plain("glass",q.done(),"glass_clear")]}
@S("jars",1024,floor=0.)
def paint(x):
    for k,pt in enumerate(x.parts):
        q=np.nonzero(x.pid==k)[0]; kd=pt.get("kind"); 
        if not kd or not len(q): continue
        n=pt["n"]; b=x.n(.02,1,1.4,q)
        if kd=="fill":      # washers, wood screws, nails, plugs, fuses
            col=((.50,.49,.46),(.52,.40,.17),(.36,.33,.30),(.44,.10,.07),(.55,.53,.47))[n]; st=((1,1,1),(1,1,.35),(.5,1,.3),(1,1,.6),(1,1,.5))[n]; d,i=x.cells(.0088,30+n,q,st,wob=.7); d2,i2=x.cells(.0052,50+n,q,st,wob=.6); x.c[q]=C(*col)*(.40+.75*i+.25*i2)[:,None]; x.m[q]=0. if n==3 else .8; x.r[q]=.35+.2*i2; x.mul(q,1-ss(.03,.22,d),(.16,.14,.12)); x.h[q]+=ss(.0,.45,d)*.0016+ss(0,.4,d2)*.0004; x.mix(q,ss(.7,.85,i2)*.5,(.28,.16,.09),.8,.1)
        if kd=="jlid": L=(x.P[q]-np.array(pt["M"].translation,F32)); r=JR[n][2]; a=np.arctan2(L[:,1],L[:,0]); ro=np.hypot(L[:,0],L[:,1]); x.c[q]=C(*((.60,.58,.53),(.44,.40,.30),(.56,.55,.52),(.50,.10,.07),(.60,.58,.53))[n])*(.9+.2*b)[:,None]; x.r[q]=.36; x.m[q]=.0 if n==3 else .75; sd=ro>r*.845; x.h[q]+=sd*.0007*np.cos(a*46); x.mul(q,sd*ss(.2,-.6,np.cos(a*46))*.5,(.55,.52,.48)); x.h[q]+=ss(.001,.0,abs(ro-r*.66)-.0006)*.0006; x.rust(q,ss(.63,.70,b*.7+x.n(.005,3,1.,q)*.3+x.edge[q]*.1),4); x.mix(q,(x.nz[q]>.7)*.4,(.42,.40,.35),.9,.1)
        if kd=="jlab": r=JR[n][2]; L=(x.P[q]-np.array(pt["M"].translation,F32))@np.array(pt["M"].to_3x3(),F32); u=np.arctan2(L[:,1],L[:,0])*r; v=L[:,2]-JR[n][3]*.44; cv=Cv(.09,.024,.0003); im=cv.text(("washers","No.8 brass","4d nails","plugs","fuses ?")[n],.0125,(0,0),"Bradley Hand Bold.ttf"); i=np.clip((u+.045)/cv.px,0,cv.nx-1).astype(int); j=np.clip((v+.012)/cv.px,0,cv.ny-1).astype(int); x.c[q]=C(.68,.62,.45)*(.9+.2*b)[:,None]; x.r[q]=.75; x.mix(q,im[j,i],(.10,.10,.14)); x.h[q]+=(x.n(.003,5,.7,q,(1,1,.2))-.5)*.0001; x.mix(q,ss(.6,.8,b)*.4,(.45,.36,.23))
# ==== canvas, nylon, paper and wool ====================================================================================================
def strap(p,pts,w,kind,up_,r=.03,n=4,closed=False,t=.0011,**kw): p.tube(rnd([V(a) for a in pts],r,n,closed),t,K(kind,one=True,**kw),4,closed=closed,cap=not closed,up=up_,r2=w/2,sharp=60,w=1.1)      # webbing: flat, `up_` is the way its width runs
def zip_(p,pts,up_,kind='zipp'): strap(p,pts,.030,kind,up_,.03,3,t=.0008)
@S("soft",2048,floor=0.)
def build():
    # duffel, half full: it stands on its load and hangs in between; its length runs along y
    d=P("duffel",[(1,0.)],lg=1.0); L=.322; ny,na=19,24
    def duf(y,a,g=0.):
        t=y/L; e=1-.20*max(0,abs(t)-.86)/.14; sag=(.070*math.exp(-(t/.45)**2)-.020*math.exp(-((t-.55)/.22)**2)+.012*math.sin(t*7+1)); w=(.158+.010*math.sin(t*5+.6))*(1-.05*max(0,abs(t)-.86)/.14); h=(.292-sag)*e; c,s=math.cos(a),math.sin(a); n=2.5; k=(abs(c)**n+abs(s)**n)**(-1/n); x=w*k*c; z=h*.5+h*.5*k*s; z=max(z,0.); f=.0052*math.sin(y*61+3.*math.cos(a*2)+c*3)*(.35+.65*max(0,s+.4))+.004*math.sin(y*23+a*3); r=1+(f+g)/.15; return V((x*r+.010*max(0,s)*math.sin(y*9),y,max(.0012,z*(1+(f+g)/.2) if z>.02 else z)))
    ys=np.linspace(-L,L,ny); th=np.linspace(-pi/2,1.5*pi,na,endpoint=False); cv_=K('canv','y','z',one=True); d.skin([[duf(y,a) for a in th] for y in ys],cv_,(False,False),True,80)
    for sg in(-1,1): d.skin([[V((q.x*k,sg*(L+b),q.z*k+(1-k)*.125)) for q in[duf(sg*L,a) for a in th]] for k,b in((1.,0),(.93,.009),(.6,.012+.003),(.25,.012))],K('canv','z','y'),(False,True),True,80,1.,out=(0,sg,0)); d.tube([duf(sg*(L-.001),a,.002) for a in th],.0036,K('pipi',one=True),5,closed=True)
    topz=[duf(y,pi/2,.0012) for y in np.linspace(-L+.004,L-.004,15)]; zip_(d,topz,(1,0,0)); q=duf(.205,pi/2,.004); d.bar((-.004,-.007,-.002),(.004,.007,.005),K('brss'),.001,1,M=T3(q)); d.bar((-.0035,.004,.000),(.0035,.036,.0015),K('brss'),.0006,1,M=T3(q+V((0,.0,.003)))@RZ(.5)@RX(-.10))
    for sg in(-1,1):      # each handle runs right round under the bag and up again
        for y0 in(-.105,.105): strap(d,[duf(y0,a,.0022) for a in np.linspace(-pi/2+(.02),pi/2-.62 if sg>0 else -pi/2-(pi-.62),7)] if sg>0 else [duf(y0,a,.0022) for a in np.linspace(-pi/2-.02,-1.5*pi+.62,7)],.036,'webb',(0,1,0),.012,1)
        a_=(pi/2-.62) if sg>0 else (pi/2+.62); A_,B=duf(-.105,a_,.002),duf(.105,a_,.002); m=V((sg*.035,.0,.318 if sg>0 else .300)); strap(d,[A_,A_+V((-sg*.012,.010,.030)),m+V((0,-.055,-.006)),m+V((0,-.02,.002)),m+V((0,.02,.002)),m+V((0,.055,-.008)),B+V((-sg*.012,-.010,.030)),B],.034,'webb',(1,0,.25*sg),.03,2)
    m=V((.0,.0,.309)); d.tube([m+V((a,-.052,b)) for a,b in((0,0),)]+[m+V((0,.052,-.002))],.0105,K('grip',one=True),10,r2=.040,up=(1,0,0),sharp=70)
    # camera bag
    c=P("camera_bag",lg=.8); W,D,H=.150,.090,.205; ny_=K('nylo','x','z')
    def box(x0,x1,y0,y1,zs,r,k,cap,bul=.006): rg=[]; [rg.append([V((a+bul*math.sin(pi*(z-zs[0][0])/(zs[-1][0]-zs[0][0]+1e-9))*(a/max(abs(x0),x1)),b+bul*math.sin(pi*(z-zs[0][0])/(zs[-1][0]-zs[0][0]+1e-9))*(1 if b>(y0+y1)/2 else -1)*(1-(a/x1)**4*.8),z)) for a,b in rr(x0-g,x1+g,y0-g,y1+g,r,5)]) for z,g in zs]; c.skin(rg,k,cap,True,60)
    box(-W,W,-D,D,[(.0,-.010),(.002,-.003),(.008,0),(.06,.0),(.12,.0),(.17,0),(H-.006,-.001),(H,-.008)],.028,ny_,(True,True)); lid=[[V((x_*(1+.02*(1 if i<5 else 0)),y,z+.004*math.cos(x_*14))) for x_ in np.linspace(-W-.004,W+.004,9)] for i,(y,z) in enumerate(((D+.004,.165),(D+.006,H-.004),(D-.012,H+.012),(0,H+.018),(-D+.014,H+.012),(-D-.007,H-.006),(-D-.011,H-.045),(-D-.010,.132)))]; c.skin(lid,K('nylo','x','z'),(False,False),False,70,1.); lid2=[[q+V((0,(.003 if j>4 else -.003 if j<2 else 0),-.004 if 1<j<5 else 0)) for q in r_] for j,r_ in enumerate(lid)]; c.skin(lid2,K('nylo','x','z'),(False,False),False,70,.6,out=(0,0,-1))
    c.tube([lid[-1][i] for i in range(9)],.0030,K('pipk',one=True),6); [c.tube([r_[i]+V((0,0,-.001)) for r_ in lid],.0030,K('pipk',one=True),6) for i in(0,8)]
    box(-.118,.118,-D-.030,-D+.004,[(.012,-.006),(.018,0),(.06,.002),(.105,0),(.112,-.006)],.014,K('nylo','x','z'),(True,True),.004); zip_(c,[(x_,-D-.034,.098) for x_ in np.linspace(-.10,.10,5)],(0,0,1)); c.bar((-.004,-D-.0385,.076),(.003,-D-.0365,.099),K('blkp'),.0008,1)
    for sx in(-1,1):
        strap(c,[(sx*.085,-D-.0125,.175),(sx*.085,-D-.0135,.140),(sx*.085,-D-.0155,.128)],.024,'webk',(1,0,0),.01,2); strap(c,[(sx*.085,-D-.0355,.092),(sx*.085,-D-.036,.110),(sx*.085,-D-.021,.122)],.024,'webk',(1,0,0),.01,2); c.bar((sx*.085-.0155,-D-.030,.104),(sx*.085+.0155,-D-.0175,.142),K('blkp'),.0035,2); c.bar((sx*.085-.009,-D-.0312,.116),(sx*.085+.009,-D-.0295,.130),K('blkp'),.002,1)
        c.bar((sx*(W+.004)-.004,-.017,.150),(sx*(W+.004)+.004,.017,.176),K('webk'),.0015,1); c.tube([V((sx*(W+.010),a,b)) for a,b in((-.021,.170),(.021,.170),(.017,.186),(-.017,.186))],.0019,K('stel',one=True),6,closed=True)
    strap(c,[(W+.010,0,.184),(W+.016,-.010,.225),(.115,-.030,.300),(.035,-.020,.345),(-.05,.010,.330),(-.115,.030,.270),(-W-.012,.010,.225),(-W-.010,0,.184)],.036,'webk',(0,1,.15),.05,5); c.tube(rnd([(.075,-.026,.334),(.02,-.016,.3515),(-.045,.008,.3385)],.03,4),.0052,K('padd',one=True),8,r2=.030,up=(0,1,.15),sharp=70); c.bar((-.013,-.024,-.003),(.013,.024,.003),K('blkp'),.001,1,M=T3((.128,-.026,.283))@RY(.75)); c.bar((-.032,-D-.0128,.150),(.032,-D-.0112,.166),K('tagg','x','y'),.0005,1,w=1.4)
    # map bin: a dented steel basket, rolls leaning in it
    b=P("map_tubes",[(2,.45)],lg=1.); bi=K('bin_','z','y',one=True); H=.335; f_=lambda z:.098+.024*z/H
    b.skin([[V((r_*math.cos(a)*(1-.05*math.exp(-((a-4.4)/.4)**2-((z-.19)/.07)**2)),r_*math.sin(a)*(1-.07*math.exp(-((a-4.4)/.4)**2-((z-.19)/.07)**2)),z)) for a in np.linspace(0,2*pi,32,endpoint=False)] for r_,z in[(f_(0)-.003,.0),(f_(.004),.004)]+[(f_(z),z) for z in(.10,.15,.19,.23,.28)]+[(f_(H),H-.006),(f_(H)+.0035,H-.003),(f_(H)+.0025,H+.001),(f_(H)-.002,H)]+[(f_(z)-.002,z) for z in(.23,.15,.012)]+[(.0,.0121)]],bi,(True,False),True,50)
    R_=random.Random(8); RL=[(-.052,.030,.60,.021,.10,.03),(.030,.055,.78,.026,-.03,.07),(.060,-.020,.66,.018,.13,-.05),(.0,-.045,.925,.024,.02,-.075),(-.055,-.030,.72,.0225,-.12,-.06),(.004,.006,.55,.019,.03,.02)]
    for i,(x0,y0,ln,r0,tx,ty) in enumerate(RL):
        ax=V((tx,ty,1)).normalized(); M=T3((x0,y0,.0135))@along(ax); n=46; tw=3.1; prof=[]; pi_=[]
        for k in range(n+1): a=k/n*tw*2*pi+i; r=r0-.0032*(tw-k/n*tw)-(.0015 if k<3 else 0); prof.append((r*math.cos(a),r*math.sin(a)))
        rg=[[M@V((a*(1+.05*(j>1)),b_*(1+.05*(j>1)),z)) for a,b_ in prof] for j,z in enumerate((0,ln*.55,ln-.0,))]; o=n-15; b.skin([r_[o:] for r_ in rg],K('mapp','z','y',M=M,i=i,r=r0,ln=ln),(False,False),False,80,1.,out=None); 
        pt=M.to_3x3()@V((prof[-8][0],prof[-8][1],0)); ob=b.obs[-1]; bm=bmesh.new(); bm.from_mesh(ob.data); s_=sum((f.normal.dot(((f.calc_center_median()-M.translation)-ax*(f.calc_center_median()-M.translation).dot(ax)))*f.calc_area() for f in bm.faces)); (bmesh.ops.reverse_faces(bm,faces=bm.faces) if s_<0 else None); bm.to_mesh(ob.data); bm.free()
        b.skin([[M@V((a*k,b_*k,ln+.0+dz)) for a,b_ in[(q[0]*1.05,q[1]*1.05) for q in prof[-15:]]] for k,dz in((1.,0),(.30,-.012))],K('mape','z','y',M=M,i=i,r=r0,ln=ln),(False,False),True,80,1.4,out=ax); [b.tube([M@V((r0*1.045*math.cos(a),r0*1.045*math.sin(a),ln*z_)) for a in np.linspace(0,2*pi,12,endpoint=False)],.0011,K('band',one=True),4,closed=True) for z_ in((.86,) if i%2 else (.62,.93))]
    # coats: they hang from the loop in the collar, the cloth falls in flutes from the shoulders; the wall is at +y
    for nm,kd,LN,hw,sd,hood in(("garage_coat_a",'work',.80,.215,1,False),("garage_coat_b",'shel',.76,.205,2,True)):
        t=P(nm,[(2,-.55)],lg=1.0); R_=random.Random(sd); ph=[R_.uniform(0,6.28) for _ in range(6)]; na=29; zz=[-.022,-.042,-.075,-.120,-.180,-.27,-.38,-.50,-.62,-LN]
        def body_(a,z,g=0.):
            v=(-z-.022)/(LN-.022); w=.040+(hw*.80-.040)*ss(.0,.16,v)+.030*v; dp=.030+.034*ss(.0,.22,v)+.020*v; c_,s_=math.cos(a),math.sin(a); fl=ss(.12,.75,v)*(.0135*math.sin(5*a+ph[0]+1.2*v)+.0095*math.sin(8*a+ph[1]-.8*v))+.004*math.sin(3*a+ph[2]+v*9)*ss(.05,.3,v); e=2.3; k=(abs(c_)**e+abs(s_)**e)**(-1/e); y=k*s_*(dp+fl*.9+g); return V((k*c_*(w+fl*.8+g)+.012*math.sin(v*4+ph[3])*v,min(y-dp-.012,-.004),z+.010*math.cos(a*2)*v))
        A_=np.linspace(-pi/2+.10,1.5*pi-.10,na); rows=[[body_(a,z) for a in A_] for z in zz]
        for j,r_ in enumerate(rows):      # the front hangs open and one edge folds back
            v=j/(len(rows)-1); r_[0]=r_[0]+V((.030*v,-.020*v,0)); r_[1]=r_[1]+V((.014*v,-.012*v,0)); r_[-1]=r_[-1]+V((-.022*v,-.006*v,0))
        t.skin(rows,K(kd,'z','y'),(False,False),False,80,1.,out=(0,0,.01)); ob=t.obs[-1]; bm=bmesh.new(); bm.from_mesh(ob.data); s_=sum(((f.calc_center_median()-V((0,-.06,f.calc_center_median().z))).dot(f.normal))*f.calc_area() for f in bm.faces); (bmesh.ops.reverse_faces(bm,faces=bm.faces) if s_<0 else None); bm.to_mesh(ob.data); bm.free()
        inn=[[q+(V((0,-.055,q.z))-q)*.045 for q in r_] for r_ in rows]; t.skin(inn,K('lini','z','y',c=sd),(False,False),False,80,.55); ob=t.obs[-1]; bm=bmesh.new(); bm.from_mesh(ob.data); s_=sum(((f.calc_center_median()-V((0,-.06,f.calc_center_median().z))).dot(f.normal))*f.calc_area() for f in bm.faces); (bmesh.ops.reverse_faces(bm,faces=bm.faces) if s_>0 else None); bm.to_mesh(ob.data); bm.free()
        t.skin([rows[-1],inn[-1]],K(kd,'x','z',hem=1),(False,False),False,80,.8,out=(0,0,-1)); [t.skin([[r_[e] for r_ in rows],[r_[e] for r_ in inn]],K(kd,'z','y',hem=1),(False,False),False,80,.8,out=(sx,-1,0)) for e,sx in((0,-1),(-1,1))]
        for sx in(-1,1):      # sleeves: straight down, creased at the elbow
            cp=[V((sx*(hw*.30),-.042,-.062)),V((sx*(hw*.80),-.044,-.092)),V((sx*(hw*.985),-.048,-.20)),V((sx*(hw*1.0),-.055,-.32)),V((sx*(hw*.97),-.066,-.43)),V((sx*(hw*.93),-.080,-.54)),V((sx*(hw*.90),-.086,-.62-.02*sx))]; pt=rnd(cp,.05,3); nn=len(pt); rg=[]
            cl=np.concatenate([[0],np.cumsum([(b_-a_).length for a_,b_ in zip(pt,pt[1:])])]); pa=np.array([q[:] for q in pt]); nn=13; pt=[V([float(np.interp(u,cl,pa[:,c])) for c in range(3)]) for u in np.linspace(0,cl[-1],nn)]
            for i,q in enumerate(pt):
                u=i/(nn-1); T_=(pt[min(i+1,nn-1)]-pt[max(i-1,0)]).normalized(); X_=V((0,1,0)).cross(T_).normalized(); Y=T_.cross(X_); r=(.056-.012*u)*(.45+.55*ss(.0,.16,u)); row=[]
                for a in np.linspace(0,2*pi,11,endpoint=False): f=.0050*math.sin(u*21+1.6*math.cos(a)+ph[4])*math.exp(-((u-.55)/.22)**2)*(1+math.cos(a+1.))+.004*math.sin(3*a+ph[5]+u*5); row.append(q+X_*math.cos(a)*(r+f)+Y*math.sin(a)*(r*.62+f))
                rg.append(row)
            rg.append([q+(pt[-1]-q)*.16+V((0,0,.004)) for q in rg[-1]]); rg.append([q+(pt[-1]-q)*.10+V((0,0,.05)) for q in rg[-1]]); t.skin([[V((q.x,min(q.y,-.004),q.z)) for q in r_] for r_ in rg],K(kd,'z','y',slv=1),(True,False),True,80,1.)
        if hood: rg=[[V((k*math.cos(a)*(1+.10*math.sin(3*a+1)),-.052-.040*k/.10*max(-.9,math.sin(a))-.012*j,z+.010*math.sin(2*a+j))) for a in np.linspace(0,2*pi,18,endpoint=False)] for j,(k,z) in enumerate(((.060,-.030),(.098,-.045),(.112,-.085),(.108,-.135),(.080,-.180),(.040,-.200)))]; t.skin([[V((q.x,min(q.y,-.004),q.z)) for q in r_] for r_ in rg],K(kd,'x','z'),(False,True),True,80,1.)
        else: rg=[[V(((.062+g)*math.cos(a)*(1+.12*max(0,-math.sin(a))),-.040+(.040+g*.9)*math.sin(a)-.010*max(0,-math.sin(a)),z-.028*max(0,-math.sin(a)))) for a in np.linspace(-pi/2+.22,1.5*pi-.22,17)] for g,z in((-.004,-.050),(-.001,-.012),(.006,-.006),(.017,-.020),(.028,-.062),(.0255,-.064),(.010,-.028))]; t.skin([[V((q.x,min(q.y,-.003),q.z)) for q in r_] for r_ in rg],K('cord_c','x','z'),(False,False),False,70,1.1)
        t.tube(rnd([(-.018,-.020,-.022),(-.012,-.014,.001),(.012,-.014,.001),(.018,-.020,-.022)],.008,3),.0018,K('webk',one=True),5); t.lathe([(.016,0),(.016,.004),(.010,.008),(.0065,.012),(.0060,.030),(.0085,.036),(.0085,.040),(0,.043)],K('stel'),(0,.0035,-.004),12,(0,-1,.18))
        for j in range(5):
            q=body_(-pi/2-.16 if False else -pi/2+.16,-.16-.115*j,.0025); v=(.138+.115*j)/(LN-.022); q=q+V((.024*v,-.016*v,0))
            if not hood: t.lathe([(.0075,-.001),(.0072,.0014),(.0055,.0022),(0,.0018)],K('brss'),q,10,(0,-1,0),w=1.5)
        pk=[[body_(a,z,.0045) for a in np.linspace(-pi/2+.42,-pi/2+1.02,5)] for z in(-.47,-.55,-.645)]; t.skin(pk,K(kd,'z','y',pk=1),(False,False),False,80,1.1,out=(.3,-1,0)); fl=[[body_(a,z,g) for a in np.linspace(-pi/2+.40,-pi/2+1.04,5)] for z,g in((-.452,.006),(-.468,.0085),(-.505,.0095))]; t.skin(fl,K(kd,'z','y',pk=1),(False,False),False,80,1.1,out=(.3,-1,0))
        globals().setdefault("CT",{})[nm]=1; COATS.append(t.done(-.0005))
    u_=globals()['unseen']; globals()['unseen']=lambda *a,**k:None; dd=d.done(None,0.); globals()['unseen']=u_; o=[dd,c.done(None,0.),b.done(None,0.)]+COATS[-2:]; return o
COATS=[]
def weave(x,q,s,amp,tw=0.):      # over and under, in the cloth's own frame
    G=x.G[q]; u,v=G[:,0]/s,G[:,1]/s; x.h[q]+=amp*np.sin(2*pi*u+tw*2*pi*v)*np.sin(2*pi*v)
def stitch(x,q,d,run,c,off_=.0,p=.0038):      # a line of stitches where d is 0; run counts along it
    w=ss(.0009,.0004,abs(d-off_)); t=(run/p)%1; k=w*ss(.42,.34,abs(t-.5)); x.mix(q,k*.8,c,.8,None,.00035); x.h[q]-=ss(.0022,.0,abs(d-off_))*.0004
@S("soft",2048,floor=0.)
def paint(x):
    R_=random.Random(9)
    q=x.on('canv'); a=x.n(.12,1,1.7,q); b=x.n(.02,2,1.3,q); f=x.n(.003,3,.8,q); x.c[q]=C(.262,.272,.205)*(.80+.30*a+.16*b)[:,None]; x.r[q]=.93; weave(x,q,.0022,.00012); x.h[q]+=(x.n(.09,4,2.7,q,(1.5,.6,1))-.5)*.0060+(b-.5)*.00025; x.mix(q,x.edge[q]*.5+ss(.0,.06,x.up[q]-.93)*ss(.4,.6,b)*.25,(.40,.40,.33)); x.hollow(q,1.3); x.mul(q,ss(.06,.0,x.z[q])*.5,(.62,.55,.45)); x.mix(q,ss(.62,.72,a*.6+b*.4)*.3,(.16,.15,.11),.8)
    cv=Cv(.22,.10,.0006); im=np.maximum(cv.text("FIELD GEAR",.030,(0,.014),"DIN Condensed Bold.ttf",sx=1.2),cv.text("OKORO",.024,(0,-.022),"Bradley Hand Bold.ttf")); w=x.decal(im,cv,(.17,.0,.135),(0,1,0),(0,0,1),q,.06)*(x.nx[q]>.4); x.mix(q,w*(.55+.4*(f-.3)),(.62,.60,.50),.8)
    q=x.on('webb','webk'); b=x.n(.03,5,1.4,q); k=x.kind[x.pid[q]]=='webk'; x.c[q]=np.where(k[:,None],C(.105,.104,.108),C(.345,.330,.245))*(.85+.3*b)[:,None]; x.r[q]=.85; s_=np.sin(x.x[q]*2400+x.y[q]*2400+x.z[q]*2400); x.h[q]+=s_*.00010; x.c[q]*=(1+.10*s_)[:,None]; x.mix(q,x.edge[q]*.45,(.44,.42,.35)); x.hollow(q,1.)
    k=x.on('webb'); 
    for y0 in(-.105,.105): d=abs(x.y[k]-y0); g=(x.z[k]<.215); stitch(x,k,d*np.where(g,1,9),x.z[k]+x.x[k],(.52,.49,.38),.0145)
    q=x.on('zipp'); u=x.y[q]+np.where(abs(x.y[q])<1e-9,0,0); L_=np.where(x.z[q]>.115,x.y[q],x.x[q]); dd=np.where(x.z[q]>.115,x.x[q]-0*x.x[q],x.z[q]-.098); x.c[q]=(.11,.11,.105); x.r[q]=.8; te=ss(.0034,.0028,abs(dd)); t=(L_/.0024+(dd>0)*.5)%1; x.mix(q,te*ss(.15,.25,abs(t-.5)),(.52,.47,.34),.35,.85); x.h[q]+=te*.0007*ss(.1,.3,abs(t-.5))
    q=x.on('brss'); x.brass(q,6,.5); q=x.on('pipi','grip'); b=x.n(.03,7,1.4,q); x.c[q]=C(.25,.155,.085)*(.75+.5*b)[:,None]; x.r[q]=.55; x.mix(q,x.edge[q]*.5,(.42,.29,.18)); d,i=x.cells(.004,8,q); x.h[q]-=(1-ss(.0,.1,d))*.00012; k=x.on('pipi'); x.c[k]=C(.18,.185,.14)
    q=x.on('nylo','padd'); a=x.n(.10,9,1.7,q); b=x.n(.02,10,1.3,q); x.c[q]=C(.108,.108,.116)*(.85+.3*a)[:,None]; x.r[q]=.74; weave(x,q,.0014,.00008); x.h[q]+=(x.n(.10,29,2.7,q)-.5)*.0040+(b-.5)*.0002; x.mix(q,ss(.55,.95,x.edge[q])*ss(.4,.65,b)*.40,(.33,.325,.32),.85); x.hollow(q,1.); x.mix(q,x.up[q]*(.15+.5*a)*.6,(.36,.34,.30),.95); x.mul(q,ss(.03,.0,x.z[q])*(x.z[q]>-.01)*.4,(.8,.75,.65)); k=x.on('padd'); w=abs((x.x[k]/.012)%1-.5); x.h[k]-=ss(.42,.5,w)*.0016
    for yy in(.150,): 0
    q=x.on('pipk','blkp'); b=x.n(.02,11,1.3,q); x.c[q]=(.092,.092,.095); x.r[q]=.45+.15*b; x.mix(q,x.edge[q]*.5,(.30,.30,.30)); x.hollow(q,.8); q=x.on('stel'); b=x.n(.01,12,1.3,q); x.c[q]=(.55,.54,.52); x.r[q]=.35; x.m[q]=.92; x.mix(q,ss(.5,.7,b)*.6,(.28,.22,.17),.7,.3); q=x.on('tagg'); x.c[q]=(.58,.56,.50); x.r[q]=.5; cv=Cv(.064,.016,.0003); x.mix(q,x.decal(cv.text("OBSCURA",.0105,(0,0),"Copperplate.ttc",sx=1.1),cv,(0,-.1028,.158),(1,0,0),(0,0,1),q,.02),(.10,.10,.10))
    # basket and maps
    q=x.on('bin_'); b=x.n(.04,13,1.4,q); f=x.n(.006,14,1.,q); x.c[q]=C(.215,.255,.235)*(.88+.24*b)[:,None]; x.r[q]=.42+.15*b; T=b*.55+f*.28+x.edge[q]*.25+ss(.03,.0,x.z[q])*.10; x.mix(q,ss(.66,.68,T),(.45,.44,.42),.45,.8,-.00008); x.rust(q,ss(.72,.76,T),15); an=np.arctan2(x.y[q],x.x[q]); x.h[q]+=.0016*ss(.004,.001,abs(abs(x.z[q]-.17)-.115)); x.hollow(q,1.)
    for k,pt in enumerate(x.parts):
        if pt.get("kind") not in("mapp","mape"): continue
        q=np.nonzero(x.pid==k)[0]
        if not len(q): continue
        M=pt["M"]; L=(x.P[q]-np.array(M.translation,F32))@np.array(M.to_3x3(),F32); i=pt["i"]; b=x.n(.05,16+i,1.6,q); x.c[q]=C(*((.72,.68,.56),(.70,.69,.62),(.62,.66,.68),(.72,.66,.52),(.70,.68,.60),(.66,.60,.47))[i])*(.92+.14*b)[:,None]; x.r[q]=.88; u=np.arctan2(L[:,1],L[:,0])*pt["r"]; v=L[:,2]; x.h[q]+=(b-.5)*.0012
        if pt["kind"]=="mapp":
            g=x.n(.20,17+i,2.8,q)*2.2+x.n(.05,18+i,2.5,q)*.10; ln=ss(.30,.42,abs(((g*9)%1)-.5)); hv=ss(.42,.47,abs(((g*1.8)%1)-.5)); m=(v<pt["ln"]-.022)&(v>.02); ink=((.45,.28,.15),(.30,.34,.40),(.80,.82,.82),(.42,.27,.15),(.45,.28,.15),(.33,.30,.27))[i]; x.mix(q,ln*m*.55+hv*m*.3,ink); wd=ss(.50,.53,x.n(.12,19+i,1.8,q))*m*(i in(0,3,4)); x.mix(q,wd*.40,(.48,.58,.36)); 
            if i==2: x.c[q]=C(.20,.30,.42)*(.85+.3*b)[:,None]; x.mix(q,(ln*.0+ss(.47,.49,abs(((v/.035)%1)-.5))+ss(.46,.48,abs(((u/.028)%1)-.5)))*m*.6,(.68,.74,.78))
            nl=ss(.0008,.0003,abs(v-(pt["ln"]-.022))); x.mix(q,nl*.7,(.2,.2,.2)); x.mix(q,ss(.012,.0,pt["ln"]-v)*ss(.4,.6,x.n(.01,20,1.2,q))*.6,(.50,.42,.30))
        else: r=np.hypot(L[:,0],L[:,1]); t=(r/.0011+np.arctan2(L[:,1],L[:,0])/(2*pi))%1; x.mul(q,ss(.25,.45,abs(t-.5))*.75,(.36,.31,.25)); x.mul(q,ss(pt["r"]*.55,pt["r"]*.3,r)*.8,(.12,.10,.08)); x.h[q]+=ss(.5,.3,abs(t-.5))*.0005
        x.hollow(q,.8)
    q=x.on('band'); x.c[q]=(.46,.28,.15); x.r[q]=.6
    # coats
    for kd,col,hi,s_,am in(('work',(.300,.222,.140),(.45,.365,.26),.0021,.00016),('shel',(.095,.135,.215),(.24,.28,.35),.0016,.00006)):
        q=x.on(kd); a=x.n(.14,21,1.7,q); b=x.n(.025,22,1.4,q); x.c[q]=C(*col)*(.82+.28*a+.14*b)[:,None]; x.r[q]=.92 if kd=='work' else .46+.2*b; weave(x,q,s_,am,1. if kd=='work' else 0.); wr=x.n(.11,23,2.6,q,(1.5,1.5,.5)); x.h[q]+=(wr-.5)*(.0070 if kd=='work' else .0060)+(x.n(.03,24,2.4,q,(1.,1.,1.6))-.5)*(.0008 if kd=='work' else .0020)+(b-.5)*.00015; x.mix(q,ss(.15,.6,x.edge[q])*.55+ss(.60,.75,wr)*.18,hi); x.hollow(q,1.2); x.mix(q,ss(.8,1.,x.nz[q])*.4,(.42,.39,.33),.95)
        if kd=='work': w=spots(x,q,[(R_.uniform(-.2,.2),R_.uniform(-.78,-.25),abs(R_.gauss(0,.008))+.002) for _ in range(22)],(0,2),rag=.6,sd=25); x.mix(q,w*.45,(.13,.10,.075),.6); x.soil(q,ss(.05,.0,abs(x.z[q]+.62))*ss(.17,.2,abs(x.x[q]))*.7)
        fr=x.ny[q]<.2; stitch(x,q,np.where(fr,np.minimum(abs(x.z[q]+(.785 if kd=='work' else .745)),9),9.),x.x[q]+x.y[q],hi,.0); stitch(x,q,np.where(fr&(abs(x.x[q])<.19),abs(x.z[q]+.185-.02*np.cos(x.x[q]*8)),9.),x.x[q],hi,.0)
    q=x.on('cord_c'); b=x.n(.03,26,1.4,q); an=np.arctan2(x.y[q]+.04,x.x[q]); w=np.cos(an*62); x.c[q]=C(.245,.160,.095)*(.78+.3*b+.12*w)[:,None]; x.r[q]=.95; x.h[q]+=w*.0006; x.mix(q,x.edge[q]*.4,(.42,.31,.20)); x.hollow(q,1.)
    for k,pt in enumerate(x.parts):
        if pt.get("kind")!="lini": continue
        q=np.nonzero(x.pid==k)[0]; 
        if not len(q): continue
        if pt["c"]==1: x.c[q]=(.36,.075,.06); u,v=x.x[q]/.055,x.z[q]/.055; g=ss(.20,.24,abs((u%1)-.5)); h=ss(.20,.24,abs((v%1)-.5)); x.mix(q,g*.5,(.10,.11,.13)); x.mix(q,h*.5,(.10,.11,.13)); x.mix(q,ss(.47,.49,abs((u%1)-.5))*.6,(.62,.58,.45)); x.r[q]=.93
        else: x.c[q]=(.30,.30,.31); x.r[q]=.55
        x.h[q]+=(x.n(.11,27,2.6,q,(1.4,1.4,.5))-.5)*.006; x.hollow(q,1.3)
# ---- the rug under the coffee table: hand knotted once, sold twice; 2 by 3 metres, 9 mm thick, fringe at both ends
@S("rugs",2048,floor=0.)
def build():
    p=P("garage_rug",[(1,-.5),(1,.5)],lg=1.2); W,L=1.,1.44; nx,ny=19,27
    def hh(x,y):
        z=.0085+.011*math.exp(-((y-.62-.10*x)/.055)**2)*ss(1.05,.2,abs(x-.35))+.008*math.exp(-((y+.95+.2*x)/.06)**2)*ss(.9,.1,abs(x+.4)); r=math.hypot(max(0,x-.78),max(0,-y-1.20)); return z+.9*max(0,r-.05)**2*1.6+.0015*math.sin(x*7+y*3)*math.sin(y*5)
    g=[[V((W*u+.006*math.sin(L*v*3.),L*v+.006*math.sin(u*4),hh(W*u,L*v))) for u in np.linspace(-1,1,nx)] for v in np.linspace(-1,1,ny)]; p.skin(g,K('pile','x','z'),(False,False),False,80,1.,out=(0,0,1)); D_=V((0,0,-1))
    for r_,o in((g[0],(0,-1,0)),(g[-1],(0,1,0)),([r[0] for r in g],(-1,0,0)),([r[-1] for r in g],(1,0,0))): p.skin([r_,[V((q.x+o[0]*.0022,q.y+o[1]*.0022,q.z-.0045)) for q in r_],[V((q.x,q.y,max(q.z-.0088,0.))) for q in r_]],K('bind','x','z'),(False,False),False,80,.8,out=o)
    R_=random.Random(3); k=K('frin','y','z')      # knotted tassels
    for e,sg in((g[0],-1),(g[-1],1)):
        bm=bmesh.new(); n=108
        for i in range(n):
            u=(i+.5)/n*(nx-1); j=min(int(u),nx-2); a=e[j].lerp(e[j+1],u-j)-V((0,0,.004)); l=R_.uniform(.038,.066)*(0 if R_.random()<.09 else 1); dx=R_.gauss(0,.009)
            if l==0: continue
            z0=max(a.z,.003); vs=[]
            for t,w in((0,.0028),(.35,.0024),(1.,.0042)): c=a+V((dx*t*t,sg*l*t,0)); c.z=max(z0*(1-t)**2+.0022,.002) if a.z<.02 else a.z-.010*t; vs.append((bm.verts.new(c-V((w,0,0))),bm.verts.new(c+V((0,0,.0022))),bm.verts.new(c+V((w,0,0)))))
            for A_,B in zip(vs,vs[1:]):
                for m in(0,1): f=bm.faces.new((A_[m],A_[m+1],B[m+1],B[m])); f.normal_update(); (f.normal_flip() if f.normal.z<0 else 0)
        p.add(bm,k,w=.7)
    return [p.done(None,0.)]
@S("rugs",2048,floor=0.)
def paint(x):
    q=x.on('pile'); X_,Y=x.x[q],x.y[q]; g=.0052; wob=(x.n(.25,1,1.8,q)-.5)*.022; xs,ys=X_+wob,Y+(x.n(.25,2,1.8,q)-.5)*.022; u=(np.floor(xs/g)+.5)*g; v=(np.floor(ys/g)+.5)*g; au,av=abs(u),abs(v)      # drawn knot by knot
    red,navy,crm,och,grn,blk=C(.300,.070,.055),C(.075,.095,.155),C(.545,.475,.345),C(.455,.300,.120),C(.145,.200,.150),C(.075,.060,.055); c=np.zeros((len(q),3),F32)+red; P_=lambda m,col:c.__setitem__(m,col); ed=np.minimum(1.-au,(1.44-av)); lat=np.where(1.-au<1.44-av,v,u)
    star=lambda a,b,r:abs(a)+abs(b)+.45*np.maximum(abs(a),abs(b))-r      # stepped diamonds are all the loom can do
    fu,fv=((u/.20)%1-.5)*.20,((v/.24+.5*(np.floor(u/.20)%2))%1-.5)*.24; P_(star(fu,fv,.055)<0,navy); P_(star(fu,fv,.036)<0,och); P_(star(fu,fv,.018)<0,crm); P_((abs(star(fu,fv,.085))<.006),grn)
    md=au*1.0+av*.62; P_(md<.60,navy); P_(abs(md-.60)<.018,crm); P_(abs(md-.545)<.010,och); fu,fv=((u/.13)%1-.5)*.13,((v/.17)%1-.5)*.17; m=md<.51; P_(m&(star(fu,fv,.040)<0),red); P_(m&(star(fu,fv,.020)<0),crm); P_(md<.30,red); P_(abs(md-.30)<.014,crm); P_(md<.19,och); P_(md<.15,navy); P_(star(u,v,.10)<0,crm); P_(star(u,v,.055)<0,red)
    for sx in(-1,1):
        for sy_ in(-1,1): d=(.74-au)+(1.18-av)*.8; P_((au<.74)&(av<1.18)&(d<.26),grn); P_((au<.74)&(av<1.18)&(abs(d-.26)<.016),crm)
    b0=ed<.26; P_(b0,blk); P_((ed<.245)&(ed>.225),crm); P_((ed<.225)&(ed>.065),navy); t=((lat/.16)%1-.5)*.16; dd=ed-.145; P_((ed<.225)&(ed>.065)&(star(t,dd,.082)<0),red); P_((ed<.225)&(ed>.065)&(star(t,dd,.056)<0),och); P_((ed<.225)&(ed>.065)&(star(t,dd,.030)<0),navy); P_((ed<.065)&(ed>.045),crm); P_((ed<.045)&(ed>.022),red); P_((ed<.045)&(ed>.022)&(((lat/.045)%1)<.45),och); P_(ed<.022,blk)
    h=np.sin(u*9173.1+v*3571.7)*4371.3; h-=np.floor(h); a=x.n(.5,3,1.8,q); b=x.n(.05,4,1.5,q); f=x.n(.005,5,.7,q); ab=np.sin(np.floor(v/.09)*37.7+3)*.5+.5; x.c[q]=c*(.74+.20*h+.22*ab*.6+.28*(f-.5))[:,None]; x.r[q]=.97; kx=((xs/g)%1-.5); ky=((ys/g)%1-.5); x.h[q]=(1-ss(.25,.5,np.maximum(abs(kx),abs(ky))))*.0010+(f-.5)*.0014+(h-.5)*.0006
    wear=ss(.46,.74,x.n(.45,6,1.8,q)*.62+b*.25+.16*ss(.75,.0,np.hypot(X_/.75,(Y-.2)/1.1))); x.mix(q,wear*.48,(.40,.345,.265)); x.h[q]*=1-.65*wear; x.mix(q,ss(.72,.80,wear*.6+b*.4+(h-.5)*.2)*.5,(.46,.41,.33)); x.sat(q,.86); x.mix(q,(.10+.22*a),(.36,.32,.26)); st=spots(x,q,[(.32,-.55,.11),(-.55,.75,.07),(.10,.35,.05),(-.2,-1.1,.09)],rag=.5,sd=7); x.mul(q,st*.45,(.52,.44,.36)); x.mix(q,ss(.80,.83,x.n(.012,8,1.,q))*.35,(.50,.46,.38)); x.hollow(q,.6)
    q=x.on('bind'); x.c[q]=C(.215,.080,.060)*(.7+.5*x.n(.02,9,1.3,q))[:,None]; x.r[q]=.95; x.h[q]+=np.sin((x.x[q]+x.y[q])*1600)*.0005; q=x.on('frin'); b=x.n(.04,10,1.4,q); x.c[q]=C(.50,.445,.335)*(.62+.6*b)[:,None]; x.r[q]=.97; x.h[q]+=np.sin(x.x[q]*4200+x.y[q]*900)*.0003
# ---- put together ----------------------------------------------------------------------------------------------------------------
if ONLY and ONLY[0]=="none": ONLY=["-"]
for n in SETS:
    if not ONLY or n in ONLY or not os.path.exists(f"{CACHE}/{n}.blend"): make(n)
for c in(bpy.data.objects,bpy.data.meshes,bpy.data.materials,bpy.data.images): [c.remove(o) for o in list(c)]
got={}
for n in SETS:
    with bpy.data.libraries.load(f"{CACHE}/{n}.blend") as (a,b): b.objects=a.objects
    for o in b.objects: bpy.context.collection.objects.link(o); o.location=(0,0,0); got[o.name]=o
for n,parts in FINAL.items():      # pieces that take paint from more than one set
    M=Mesh(); [M.add(got[k],None,None,got[k].data.materials[0]) for k in parts if k in got]; [bpy.data.objects.remove(got[k]) for k in parts if k in got]
    if M.v: o=M.build(n+"__"); o.name=n; o.data.name=n
bpy.ops.export_scene.gltf(filepath=OUT,export_format='GLB',export_yup=True,export_apply=False,export_tangents=False,export_image_format='AUTO',export_attributes=False,export_vertex_color='NONE',export_extras=False)
d=open(OUT,"rb").read(); n=struct.unpack("<I",d[12:16])[0]; j=json.loads(d[20:20+n])      # the red channel of ORM is occlusion: the exporter has no slot for it
for m in j["materials"]:
    r=m.get("pbrMetallicRoughness",{}).get("metallicRoughnessTexture")
    if r and m.get("alphaMode")!="BLEND": m["occlusionTexture"]={"index":r["index"]}
    m["doubleSided"]=m["name"].endswith("_cloth")
t=json.dumps(j,separators=(",",":")).encode(); t+=b" "*(-len(t)%4); b=d[20+n:]; open(OUT,"wb").write(struct.pack("<III",0x46546C67,2,20+len(t)+len(b))+struct.pack("<II",len(t),0x4E4F534A)+t+b)
