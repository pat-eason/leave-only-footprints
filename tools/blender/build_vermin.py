"""Vermin of the house -> vermin.glb, vermin_c.png (alpha: fur tufts, wing edges), vermin_n.png, vermin_orm.png (R thinness, G roughness), joints.json
blender -b --factory-startup -P build_vermin.py -- <outdir>
Measured in millimetres on the real animals (Mus musculus, Rattus norvegicus, Eptesicus fuscus, Pollenia, Tegenaria, Pholcus, Lepisma, Porcellio, Pterostichus).
COLOR_0 "anim": R part*16/255 (0 body, 1..8 legs, 9/10 wings, 11 tail, 12 head), G weight joint->tip, B 0.5+0.5*gait phase."""
import sys,os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from vlib import *
OUT=sys.argv[sys.argv.index("--")+1] if "--" in sys.argv else "."
cs,sn=lambda d:math.cos(math.radians(d)),lambda d:math.sin(math.radians(d))
pack([("m_body",440,200),("r_body",540,246),("b_body",300,170),("b_head",200,150),("b_wing",400,224),("b_fold",240,104),("b_uro",96,88),("m_card",304,132),("r_card",304,132),("b_card",304,132),
 ("m_limb",176,72),("r_limb",224,92),("b_limb",128,40),("m_tail",192,24),("r_tail",288,40),("m_ear",88,88),("r_ear",88,88),("b_ear",88,104),("eye",40,40),("blk",16,16),("whk",16,16),
 ("f_thx",128,88),("f_abd",120,88),("f_head",80,64),("f_eye",72,72),("f_wing",248,92),("f_leg",96,16),("mo_fw",216,88),("mo_hw",176,112),("mo_body",120,56),("mo_card",96,48),("mo_leg",64,12),
 ("s_car",136,104),("s_abd",196,140),("s_leg",256,36),("s_mis",48,40),("p_car",64,56),("p_abd",120,56),("p_leg",288,14),("sf",304,88),("sf_ap",96,12),("w_body",240,144),("w_leg",64,12),
 ("bt_ely",208,112),("bt_pro",128,88),("bt_head",96,72),("bt_leg",112,20)])
MARK={}      # where eyes, ears sit on a painted body: name -> [(s,t,radius mm,kind)]
def near(p,pc,rect,kind,r): i=int(((pc.P-A_(p))**2).sum(1).argmin()); x,y,w,h=RECT[rect]; MARK.setdefault(rect,[]).append(((pc.UV[i,0]*SZ-x)/w,1-(pc.UV[i,1]*SZ-y)/h,r,kind))
TROT={1:0,2:.5,3:.5,4:0}; TRI={1:0,2:.5,3:.5,4:0,5:0,6:.5}; TET={1:0,2:.5,3:.5,4:0,5:0,6:.5,7:.5,8:0}
# ==== mammals ====================================================================================================================
def ear(c,up,opn,W,H,cup,rect,part,w,na=9,nb=7,shape=((0,.46),(.15,.72),(.4,.96),(.6,1.),(.8,.84),(.93,.52),(1,.14)),lean=0.):      # one curved leaf: funnel at the base, open bowl above, rolled rim
    up=nrm(A_(up,float)); opn=A_(opn,float); opn=nrm(opn-up*(opn@up)); a=np.cross(up,opn); k=A_(shape); P=[];Q=[]
    for j in range(nb):
        b=1-(1-j/(nb-1))**1.35; hw=sp(k[:,0],k[:,1],[b])[0]*W/2
        for i in range(na): x=-1+2*i/(na-1); d=cup*(abs(x)**1.7*(1.15-.6*b)-.35*math.sin(pi*b))+(.0 if abs(x)<1 else -cup*.12); P.append(A_(c)+up*(b*H*(1-.05*x*x))+a*(math.sin(x*1.35)/math.sin(1.35)*hw)+opn*(d-lean*b*b*H)); Q.append((.5+.48*x,.02+.96*b))
    Q=A_(Q); return sheet(A_(P).reshape(nb,na,3),uv(rect,Q[:,0],Q[:,1]),part,w,face=opn)
def foot(an,ank,yaw,L,W,H,toes,rect,part,w0,sk,claw):      # low sole, then every toe on its own: (side, root back, length)
    f=A_([math.sin(yaw),math.cos(yaw),0]); x=A_([math.cos(yaw),-math.sin(yaw),0]); a=A_(ank,float); base=A_([a[0],a[1],0])-f*L*.08; k=[0,.12,.4,.75,1.]
    C=A_([base+f*L*q+A_([0,0,z]) for q,z in zip(k,(H*.75,H*.5,H*.38,H*.34,H*.26))]); hh=A_([.55,.55,.36,.32,.2])*H; hd=A_([.5,.5,.38,.34,.26])*H
    p=an.add(loft(C,A_([.26,.34,.36,.47,.42])*W,hh,hd,6,rect,part=part,w=w0+(1-w0)*A_(k)*.6,sr=(sk,sk+.2),ph=an.ph.get(part) or 0)); p.dir=np.repeat(f[None],len(p.P),0)
    for sd,bk,l in toes:
        d=nrm(f+x*sd*.62); r=base+f*(L*(1-bk)-l*.12)+x*sd*W*.42+A_([0,0,H*.24]); t=H*.15; q=A_([r,r+d*l*.45+A_([0,0,H*.1]),r+d*l*.8-A_([0,0,H*.06]),r+d*(l+claw)-A_([0,0,H*.2])])
        an.add(tube(q,[t*1.2,t*1.05,t*1.15,t*.12],3,rect,cap=(0,0),part=part,w=w0+(1-w0)*A_([.6,.8,.9,1]),sr=(sk+.2,1),ph=an.ph.get(part) or 0))
def rodent(name,q):
    an=An(name); sc=q["sc"]; rb,rl,rt,rc,re=[q["k"]+x for x in("_body","_limb","_tail","_card","_ear")]
    S=A_(q["body"],float); n=q["rings"]; y=S[:,0]; L=np.r_[0,np.cumsum(-np.diff(y))]; g=np.linspace(0,1,n); g=mix(g,g**1.6,.55)*L[-1]; yy=sp(L,y,g); top,bot,w=[sp(L,S[:,i],g) for i in(1,2,3)]; c=bot+.46*(top-bot)
    ny,hy=q["neck"],y[0]; hw=lambda Y:np.clip((np.asarray(Y)-ny)/(hy-ny),0,1); E=A_(q["eye"],float); er=q["er"]
    def mod(P,s,th):      # sockets, cheeks, spine
        for sg in(-1,1):
            e=E*A_([sg,1,1]); d=np.linalg.norm((P-e)*A_([.55,1,1]),axis=-1); P=P-(nrm(A_([sg*.93,.2,.3]))*er*.42)*np.exp(-(d/(er*1.25))**2)[...,None]
            m=A_(q["cheek"])*A_([sg,1,1]); d=np.linalg.norm(P-m,axis=-1); P=P+A_([sg*.9,.1,-.1])*(er*.45*np.exp(-(d/(er*2.0))**2))[...,None]
            for c,am,sg_ in q["bulge"]: c=A_(c)*m0(sg); d=np.linalg.norm((P-c),axis=-1); P=P+A_([sg*.96,0,.12])*(am*np.exp(-(d/sg_)**2))[...,None]
        return P
    m0=lambda sg:A_([sg,1,1]); seg=q["seg"]; b=loft(np.stack([0*yy,yy,c],1),w,top-c,c-bot,seg,rb,n=mix(2.,2.25,sst(0,.3,g/L[-1])),mod=mod); an.add(b); hd=b.P[:,1]>ny; b.part[hd]=12; b.w[hd]=hw(b.P[hd,1])
    an.joint(0,(0,0,c[n//2])); an.joint(12,(0,ny,float(sp(-y,(S[:,1]+S[:,2])/2,[-ny])[0])))
    HW=float(hw(E[1]))
    for sg in(-1,1):
        m=A_([sg,1,1]); e=E*m; ax=nrm(A_([sg*.9,.22,.38])); an.add(dome(e-ax*er*.35,ax,(er,er*.94,er*.95),"eye",9,3,cover=.56,part=12,w=HW)); near(e,b,rb,"eye",er)
        x=q["earat"]*m; near(x,b,rb,"ear",q["ear"][0]*.45); an.add(ear(x-A_([sg,0,0])*q["ear"][0]*.12,A_(q["earup"])*m,A_(q["earop"])*m,*q["ear"],re,12,float(hw(x[1]))))
        ws=[];wd=[]
        for i in range(q["wn"]): u,v=R.rand(2); o=q["wpad"]*m+A_([0,(u-.5),(v-.5)*.8])*er*1.3; ws.append(o); wd.append(A_([sg*(.95-.2*u),.05-.55*u+R.normal()*.08,.38*(v-.35)+R.normal()*.05]))
        an.add(spikes(ws,wd,q["wl"]*R.uniform(.55,1.,q["wn"]),q["ww"],"whk",(.5,.5),12,float(hw(q["wpad"][1])),0,.12,2))
    pcs=[b]
    for part,sg,fr in((1,-1,1),(2,1,1),(3,-1,0),(4,1,0)):
        m=A_([sg,1,1]); P=A_(q["fore" if fr else "hind"][0],float)*m; dy=q["step"][part-1]; P=P+np.outer(sst(0,1,np.linspace(0,1,len(P))),[0,dy,0]); rr=A_(q["fore" if fr else "hind"][1]); nr=q["lr"][0 if fr else 1]
        an.joint(part,P[0]+A_([0,0,0]),TROT[part]); C,r=path(P,nr,rr); L_=arc(P)[-1]; fl,fw,fh,toes=q["ff" if fr else "hf"]; w0=L_/(L_+fl*1.2)
        lat=nrm(A_([sg,0,.02])); p=loft(C,r*(1.08 if fr else 1.15),r*.74,r*.74,8,rl,up=lat,cap=(0,1),part=part,w=np.linspace(0,1,nr)*w0,sr=(0,.5),ph=TROT[part]); an.soften(p,b,q["soft"]*(1. if fr else 1.6)); an.add(p); pcs.append(p)
        foot(an,C[-1],sg*(.08 if fr else .2),fl,fw,fh,toes,rl,part,w0,.5,q["claw"])
    T,r=path(q["tail"][0],q["tn"],q["tail"][1]); an.add(tube(T,r,q["ts"],rt,part=11,w=np.linspace(0,1,q["tn"]),cap=(0,1))); an.joint(11,T[0])
    s0=q["cl"]; clen=lambda p:s0*(.42 if p[1]>E[1] else .62 if p[1]>ny else 1.); ne=lambda p,a,r:np.linalg.norm((p-A_(a))*A_([1,1,1]),axis=-1)
    def keep(P,N):
        k=np.ones(len(P)); a=abs(P[:,0]); Q=np.stack([a,P[:,1],P[:,2]],1); dy=P[:,1]-E[1]; QE=np.stack([a,E[1]+np.where(dy>0,np.maximum(0,dy-s0*.5),dy),P[:,2]],1); k*=sst(er*1.2,er*1.7,ne(QE,E,0)); k*=np.where(P[:,1]>q["bare"],0,1); k*=np.where((P[:,1]>ny),1.5,1); k*=mix(.55,1.,sst(-.9,-.1,N[:,2])); k*=np.where(P[:,2]<q["lowfur"],0,1); k*=sst(er*.5,er*.9,ne(Q,A_(q["earat"]),0)); return k
    an.cards(pcs,q["cn"],clen,q["cw"],rc,keep,lambda p,n,rs:int(np.digitize(n[2]+rs.normal()*.16,[-.45,.0])),lift=q["lift"],rows=3); return an
T5=((-1,.24,.62),(-.5,.05,1.),(0,0,1.08),(.5,.05,1.),(1,.24,.62)); tl=lambda t,l:[(a,b,c*l) for a,b,c in t]; T4=((-.95,.14,.8),(-.33,0,1.),(.33,0,1.),(.95,.14,.8))
MOUSE=dict(k="m",sc=1,rings=24,seg=16,ts=5,neck=14.,body=[(45.2,14.4,12.6,.5),(44.5,16.0,10.9,1.9),(42.6,17.6,9.4,3.5),(39,19.8,8.4,4.7),(35,22.1,7.9,6.0),(30.5,24.7,7.5,7.7),(26,26.2,7.3,8.8),(20,26.9,6.8,9.6),(13,27.3,6.3,10.),(4,30,5.6,11.3),(-8,34,5.,13.3),(-19,35.2,4.8,14.2),(-29,31.6,5.6,12.9),(-36.5,24.6,7.4,9.6),(-41,17.8,9.8,5.4),(-43.6,14.6,11.4,2.2)],
 eye=(6.75,32.0,18.8),er=1.95,cheek=(7.,24,13.),earat=(6.8,20.4,23.6),earup=(.62,-.28,.78),earop=(.62,.72,-.05),ear=(12.5,13.2,3.4),wn=11,wl=24.,ww=.17,wpad=A_([3.3,40.2,13.4]),
 fore=([(5.2,12,14),(9.2,5.5,9),(8.,11,4.6),(7.6,13.6,2.2)],[4.3,3.3,1.5,1.1]),hind=([(8.2,-19,15.5),(11.4,-11,10),(11.6,-19,5.4),(10.6,-25.5,3.)],[6.6,5.2,2.5,1.4]),bulge=[((3.6,39.6,12.2),.75,2.4),((13,-20,15),2.3,8.5),((8.6,9,12.5),1.1,5.5)],lr=(8,10),soft=3.4,step=(2.5,-2.5,-2.,3.5),
 ff=(5.2,3.4,2.2,tl(T4,2.6)),hf=(11.5,4.0,2.6,tl(T5,4.2)),claw=.7,tail=([(0,-41.5,13.2),(1.2,-51,8.2),(4.,-66,3.4),(5.,-84,1.6),(0,-102,1.3),(-8,-117,1.),(-13,-126,.8)],[2.5,1.75,1.5,1.25,1.,.7,.35]),tn=20,cl=6.4,cw=4.8,cn=535,lift=.24,bare=42.3,lowfur=4.6)
RAT=dict(k="r",sc=2.6,rings=28,seg=18,ts=6,neck=52.,body=[(118.6,30.5,25.5,2.),(117.2,35.,20.2,6.2),(113,39.6,16.8,10.6),(104,44.8,14.8,13.2),(94,51.,13.4,15.4),(82,57.8,12.4,18.6),(70,62.6,11.8,21.),(56,66.,10.8,23.6),(40,69.5,9.8,26.),(18,77.5,8.8,30.),(-15,88.5,7.6,35.5),(-46,91.,7.8,37.6),(-74,81.,10.,34.),(-95,62.,15.,25.),(-107,46.5,20.5,15.),(-114,38.,25.5,7.)],
 eye=(15.6,91.,42.5),er=3.35,cheek=(17.5,72,28.),earat=(15.5,66.,55.),earup=(.6,-.42,.72),earop=(.7,.66,0.),ear=(18.,18.5,5.),wn=13,wl=46.,ww=.3,wpad=A_([9.4,107.,27.]),
 fore=([(13,34,37),(24.5,15,24),(22.5,31,11.5),(21,38.5,5.4)],[10.5,8.8,4.2,2.9]),hind=([(20.,-52,40.),(29.5,-29,26.),(31.,-50,14.),(28.,-67,6.8)],[17.,13.5,6.3,3.6]),bulge=[((10.5,107,24.),2.0,6.5),((35,-53,38),5.5,22.),((23,24,32),2.6,15.)],lr=(8,11),soft=8.5,step=(6,-6,-5,8),
 ff=(13.,9.,5.2,tl(T4,7.4)),hf=(26.,10.5,6.4,tl(T5,11.)),claw=2.2,tail=([(0,-109,31.),(2,-126,20.),(8,-156,9.),(14,-195,5.4),(10,-236,4.2),(-8,-270,3.2),(-24,-289,2.4)],[8.,5.6,4.9,4.1,3.2,2.3,1.1]),tn=22,cl=16.,cw=12.,cn=860,lift=.24,bare=110.,lowfur=10.)
# ---- big brown bat ----
def bat_head(an,M,o,part=12,cards=1):      # nose to +y, crown +z, neck at 0
    pcs=[]; S=A_([(20.4,-.6,-1.6,1.3),(20.,.7,-2.9,3.2),(18.4,2.1,-4.2,4.8),(15.4,3.9,-5.1,5.7),(12,6.,-5.7,6.3),(8,8.6,-6.6,8.2),(3,10.,-7.9,9.8),(-3,10.6,-9.,10.8),(-7,8.4,-7.4,9.4),(-11,5.,-4.6,6.)]); L=20.4-S[:,0]; g=np.linspace(0,1,12)**1.3*L[-1]; y=20.4-g; t,bt,w=[sp(L,S[:,i],g) for i in(1,2,3)]; c=(t+bt)/2; E=A_([5.7,13.2,1.9])
    def mod(P,s,th):
        for sg in(-1,1):
            e=E*A_([sg,1,1]); d=np.linalg.norm(P-e,axis=-1); P=P-A_([sg*.8,.3,.3])*(.75*np.exp(-(d/1.9)**2))[...,None]; e=A_([sg*4.6,17.,0]); d=np.linalg.norm(P-e,axis=-1); P=P+A_([sg*.7,.1,.45])*(1.0*np.exp(-(d/2.1)**2))[...,None]      # swollen muzzle glands
            e=A_([sg*1.9,20.4,.1]); d=np.linalg.norm(P-e,axis=-1); P=P+A_([sg*.35,.75,.1])*(.8*np.exp(-(d/1.1)**2))[...,None]
        P=P-A_([0,.7,0])*(np.exp(-((P[...,0]/.8)**2+((P[...,1]-20.4)/1.6)**2+((P[...,2]-.4)/1.4)**2)))[...,None]; return P
    w01=lambda y:np.clip((y+4)/24.4,0,1); b=loft(np.stack([0*y,y,c],1),w,t-c,c-bt,14,"b_head",mod=mod,part=part); b.w=w01(b.P[:,1]); pcs.append(b)
    for sg in(-1,1):
        m=A_([sg,1,1]); ax=nrm(A_([sg*.85,.42,.35])); pcs.append(dome(E*m-ax*.35,ax,(1.05,1.,1.),"eye",7,2,cover=.55,part=part,w=.7))
        x=A_([6.7,4.6,4.2])*m; pcs.append(ear(x,A_([.52,.1,.86])*m,A_([.66,.75,-.1])*m,11.8,15.2,4.2,"b_ear",part,.4,7,6,((0,.62),(.2,.95),(.42,1.),(.66,.84),(.86,.56),(.96,.32),(1,.14)))); pcs.append(ear(x+A_([.3*sg,1.8,.6]),A_([.42,.22,.88])*m,A_([.66,.75,-.1])*m,3.4,6.8,.7,"b_ear",part,.4,3,4,((0,.8),(.5,1.),(.85,.7),(1,.25))))
    for p in pcs: p.xf(A_(M).T,o); an.add(p)      # M rows: the head's x, y, z axes
    return pcs[0]
DG={"S":(10,13),"E":(33,-6),"W":(74,17),"3":[(74,17),(119,9.5),(137,2),(150,-9)],"4":[(74,17),(108,-13),(114.5,-26),(117,-38)],"5":[(74,17),(80,-25),(80.5,-35),(79,-43)],"2":[(74,17),(108,14),(120,10)],"A":(17,-50),"T":(0,-76)}
def zb(x): return np.interp(x,[0,11,33,74,110,150],[3,4.5,7,13,11,4.5])
def bat_wing(an,sg,part):
    pl=lambda p,dz=0:np.stack([A_(p)[:,0]*sg,A_(p)[:,1],zb(A_(p)[:,0])+dz],1); wx=lambda P:np.clip((abs(P[...,0])-11)/139,0,1); UVW=lambda P:uv("b_wing",(abs(P[...,0])-6)/148,(P[...,1]+58)/82)
    cv=lambda p,n:path(A_(p,float),n); nn=6
    def coons(c0,c1,d0,d1,bil,nb):
        na=len(c0); a=np.linspace(0,1,na)[:,None,None]; b=np.linspace(0,1,nb)[None,:,None]; d0,d1=[path(d,nb) if len(d)>2 else mix(A_(d[0],float),A_(d[1],float),np.linspace(0,1,nb)[:,None]) for d in(d0,d1)]
        P=(1-b)*c0[:,None]+b*c1[:,None]+(1-a)*d0[None]+a*d1[None]-((1-a)*(1-b)*c0[0]+a*(1-b)*c0[-1]+(1-a)*b*c1[0]+a*b*c1[-1]); aa,bb=a[...,0],b[...,0]
        z=zb(P[...,0])+bil*np.sin(pi*aa)*np.sin(pi*np.clip(bb,0,1)**.75)-2.2*bb**3*np.sin(pi*aa)-1.5*bb*bb; Q=UVW(P); P3=np.stack([P[...,0]*sg,P[...,1],z],-1); p=sheet(P3,Q,part,wx(P3),face=(0,0,1)); an.add(p)
    def edge(p,q,n,dep): p,q=A_(p,float),A_(q,float); t=np.linspace(0,1,n); m=q-p; o=nrm(A_([-m[1],m[0]])); o=o*np.sign(o@(A_([70,17.])-(p+q)/2)); return p+m*t[:,None]+o*(dep*np.sin(pi*t)**.8)[:,None]
    D3,D4,D5=[A_(DG[k],float) for k in "345"]; W=A_(DG["W"],float)
    coons(np.repeat(W[None],nn,0),edge(D5[-1],D4[-1],nn,4.5),D5,D4,2.6,7); coons(np.repeat(W[None],nn,0),edge(D4[-1],D3[-1],nn,6.5),D4,D3,2.,7)
    arm=np.vstack([mix(A_(DG["S"],float),A_(DG["E"],float),np.linspace(0,1,4)[:,None]),mix(A_(DG["E"],float),A_(DG["W"],float),np.linspace(0,1,5)[1:,None])]); coons(arm,edge(DG["A"],D5[-1],8,5.),[(10,13),(10.5,-8),(7.5,-26),(17,-50)],D5,5.5,6)
    lead=path([(7,23),(30,14),(55,14.5),(74,17)],8); coons(lead,arm,[(7,23),(10,13)],[W,W],.8,3)
    for pts,rr,n,sd in(([DG["S"],DG["E"]],[2.9,1.7],3,6),([DG["E"],DG["W"]],[1.75,1.3],4,6),(DG["3"],[.95,.7,.45,.2],7,3),(DG["4"],[.9,.6,.4,.18],6,3),(DG["5"],[.9,.6,.4,.18],6,3),(DG["2"],[.6,.35,.15],3,3)):
        P,r=path(A_(pts,float),n,rr); P3=pl(P,.15); p=tube(P3,r,sd,"b_wing",part=part); p.UV=UVW(p.P); p.w=wx(p.P); an.add(p)
    th=pl(A_([W,W+[1.5,5],W+[-.5,8]]))+A_([[0,0,0],[0,0,-1.],[0,0,-3.]]); p=tube(th,[1.1,.7,.12],5,"b_limb",part=part,sr=(.5,1)); p.w=wx(p.P); an.add(p); an.joint(part,(11*sg,13,4.5))
def hindfoot(an,a,d,up,L,part,w,sr=(.5,1)):      # five long, equal, hooked toes
    d=nrm(A_(d,float)); up=nrm(A_(up,float)); x=np.cross(d,up); a=A_(a,float); an.add(tube(A_([a,a+d*L*.45]),[1.15,1.35],5,"b_limb",part=part,w=w,sr=(.4,.5)))
    for i in range(5): f=(i-2)/2; r=a+d*L*.42+x*f*1.1; e=nrm(d+x*f*.28); an.add(tube(A_([r,r+e*L*.32+up*.35,r+e*L*.5+up*.1,r+e*L*.56-up*1.5]),[.42,.38,.32,.05],3,"b_limb",cap=(0,0),part=part,w=w,sr=sr))
def bat_fly():
    an=An("bat_fly"); an.note="origin at the middle of the body (free flight)"; S=A_([(25,8.6,-7.4,9.),(19,10.,-9.6,11.6),(12,10.6,-11.4,13.6),(1,10.2,-11.8,13.4),(-11,8.8,-9.8,11.6),(-21,6.8,-7.,8.8),(-29,4.4,-4.4,6.),(-34,2.4,-2.,3.)]); L=25-S[:,0]; g=np.linspace(0,1,13)*L[-1]; y=25-g; t,bt,w=[sp(L,S[:,i],g) for i in(1,2,3)]; c=(t+bt)/2
    b=an.add(loft(np.stack([0*y,y,c],1),w,t-c,c-bt,16,"b_body")); an.joint(0,(0,0,0)); an.joint(12,(0,21,0)); h=bat_head(an,np.eye(3),(0,25,.8))
    for sg,part in((-1,9),(1,10)): bat_wing(an,sg,part)
    for sg,part in((-1,3),(1,4)):
        P=A_([(6*sg,-27,1.),(13*sg,-36,2.6),(17*sg,-50,1.8)]); C,r=path(P,6,[3.6,1.7,1.]); an.joint(part,P[0]); an.add(an.soften(tube(C,r,6,"b_limb",part=part,w=np.linspace(0,.8,6),sr=(0,.45)),b,2.)); hindfoot(an,P[-1],(.35*sg,-.9,-.25),(0,0,1),10.,part,.95)
        ed=path([(17*sg,-51),(10*sg,-64),(0,-76)],6); mid=A_([(0,-32-44*i/5) for i in range(6)]); leg=C[:,:2]; na=5; G=[]
        lat=path([(5.5*sg,-28),(13*sg,-36.5),(17*sg,-50)],4); out=np.vstack([lat,path([(17*sg,-50),(9.5*sg,-65),(0,-76)],4)[1:]]); cen=A_([(0,-31-45*i/6) for i in range(7)]); a=np.linspace(0,1,4)[None,:,None]; G=cen[:,None]*(1-a)+out[:,None]*a; z=1.2-1.6*((-G[...,1]-31)/45)**2+1.4*np.sin(pi*a[...,0]); G3=np.dstack([G,z]); an.add(sheet(G3,uv("b_uro",abs(G[...,0])/20,(G[...,1]+78)/50),11,np.clip((-G[...,1]-31)/45,0,1),face=(0,0,1)))
    p=tube(path([(0,-32,1.2),(0,-52,1.6),(0,-79,-.6)],6),[1.6,1.1,.9,.7,.5,.2],5,"b_limb",part=11,w=np.linspace(0,1,6),sr=(.3,.5)); an.add(p); an.joint(11,(0,-31,1.))
    batfur(an,[b,h],lambda P:sst(41.,38.,P[:,1]),np.eye(3),A_([0,25,.8])); return an
def batfur(an,pcs,ok,M,o,n=572):
    M=A_(M)
    def keep(P,N):
        Q=(P-o)@M.T; a=abs(Q[:,0]); f=np.where(Q[:,1]>10.8,0,1.)*np.where((Q[:,1]>7.5)&(Q[:,2]<4.),.3,1.); e=np.linalg.norm(np.stack([a-7.,Q[:,1]-5.5,Q[:,2]-5.],1),axis=1); return f*sst(2.,5.,e)
    an.cards(pcs,n,lambda p:6.4,4.6,"b_card",keep,lambda p,nn,rs:int(np.digitize(nn@M[2]+rs.normal()*.16,[-.5,.0])),lift=.32,droop=.1,rows=3)
def bat_hang():
    an=An("bat_hang"); an.note="origin at the feet; hangs down -y; belly faces -z (put the back to the room, or the belly to a wall)"
    S=A_([(-80,7.4,7.2,8.2),(-74,10.4,10.4,11.2),(-69,11.9,11.4,12.6),(-63,13.2,12.,14.4),(-53,14.5,13.5,16.2),(-41,14.,13.,16.),(-30,11.,10.,12.6),(-22,7.,6.6,8.),(-17,3.8,3.6,4.)]); L=S[:,0]+80; g=np.linspace(0,1,12)*L[-1]; z=g-80; hu,hd,w=[sp(L,S[:,i],g) for i in(1,2,3)]; y=np.interp(z,[-80,-50,-17],[2.6,0,-1.5])
    b=an.add(loft(np.stack([0*z,y,z],1),w,hu,hd,16,"b_body",up=(0,-1,0))); an.joint(0,(0,0,-45)); f=nrm(A_([0,.42,-.9])); u=nrm(A_([0,-.9,-.42])); M=A_([np.cross(f,u),f,u]); o=A_([0,1.6,-71.]); an.joint(12,o); h=bat_head(an,M,o)
    for sg,part,lp in((1,9,3),(-1,10,4)):
        S_,E,W_=A_([12.*sg,3,-65]),A_([20.6*sg,-6.2,-36]),A_([17.5*sg,5.5,-81]); an.joint(part,S_); tot=lambda P:np.clip(np.linalg.norm(P-S_,axis=1)/52,0,1)
        # the shut wing: a flat pleated strap from the wrist up past the elbow to the ankle
        k=[0,.12,.3,.5,.7,.86,1.]; C=path([W_+A_([0,0,1]),(18.2*sg,3.5,-68),(18.6*sg,1.,-52),(17.2*sg,0,-37),(12.5*sg,-.6,-24),(8*sg,-.8,-13)],11); wd=sp(k,[2.6,5.4,9.,11.5,9.8,6.,1.6],np.linspace(0,1,11)); tk=sp(k,[1.5,1.9,2.2,2.4,2.2,1.6,.6],np.linspace(0,1,11))
        def pleat(P,s,th,C=C): d=P-C[:,None]; r=1+.05*np.cos(th*6)*np.sin(pi*np.clip(s*1.05,0,1))[:,None]; return C[:,None]+d*r[...,None]
        p=an.add(loft(C,tk,wd,wd*.95,12,"b_fold",up=(0,-1,0),part=part,mod=pleat)); p.w=tot(p.P)
        for pts,rr,n,sd in(([S_,E+A_([-1.2*sg,0,-3]),E,mix(E,W_,.06)+A_([sg*.6,.6,0]),mix(E,W_,.5)+A_([sg*1.4,-.3,0]),W_],[2.6,2.1,1.9,1.75,1.5,1.4],10,6),([W_,(20.8*sg,4.6,-62),(20.2*sg,3.0,-42),(12.6*sg,1.2,-22)],[1.,.85,.7,.15],7,3),([W_,(20.4*sg,7.2,-62),(19.4*sg,6.2,-44),(12.8*sg,2.6,-23)],[.95,.8,.6,.15],7,3),([W_,(20.*sg,1.8,-58),(15.*sg,-1.,-27)],[.95,.7,.15],5,3)):
            P,r=path(A_(pts,float),n,rr); p=an.add(tube(P,r,sd,"b_fold",up=(0,-1,.02),part=part,tr=(.9,1.),sr=(.1,.9))); p.w=tot(p.P)
        p=an.add(tube(A_([W_,W_+A_([1.5*sg,3.,-4]),W_+A_([.6*sg,5.4,-6.2])]),[1.3,.8,.1],5,"b_limb",part=part,sr=(.5,1))); p.w=tot(p.P)
        K=A_([(5.5*sg,0,-24),(10*sg,3.2,-16.5),(6.2*sg,-.6,-8)]); an.joint(lp,K[0]); C2,r=path(K,6,[3.6,1.7,1.]); an.add(an.soften(tube(C2,r,6,"b_limb",up=(0,-1,.02),part=lp,w=np.linspace(0,.8,6),sr=(0,.45)),b,2.)); hindfoot(an,K[-1],(-.08*sg,.12,1),(0,-1,0),9.,lp,.95)
    G=[]; Q=[]      # tail and its web, curled up over the belly
    for i in range(6):
        t=i/5; yb,zz=sp([0,.4,1],[(2.,-21),(8.,-20.),(13.5,-38.)],[t])[0]; hw_=[6.,8.,8.,6.4,3.8,.8][i]
        for j in range(7): x=-1+j/3; G.append((x*hw_,yb-1.6*x*x-.5*(j%2)*(t>0),zz+1.*x*x)); Q.append((abs(x)*.9,1-t))
    Q=A_(Q); an.add(sheet(A_(G).reshape(6,7,3),uv("b_uro",Q[:,0],Q[:,1]),11,np.repeat(np.linspace(0,1,6),7),face=(0,1,0))); an.joint(11,(0,2,-21))
    batfur(an,[b,h],None,M,o,555); return an
# ==== arthropods =================================================================================================================
def bleg(an,part,sg,cx,az,segs,rect,ph,sides=3,ground=None,solve=(1,2),lite=False):      # segs: length, elevation, r0, r1, turn;  bends so that the tip stands on the ground
    def pts(d):
        p=[A_(cx,float)*A_([sg,1,1])]
        for i,(l,el,r0,r1,tn) in enumerate(segs): e=math.radians(el+(d if i in solve else 0)); a=math.radians(az+tn); p.append(p[-1]+l*A_([sg*math.sin(a)*math.cos(e),math.cos(a)*math.cos(e),math.sin(e)]))
        return p
    d=0
    if ground is not None:
        lo,hi=-75,75
        for _ in range(40): d=(lo+hi)/2; lo,hi=(lo,d) if pts(d)[-1][2]>ground else (d,hi)
    p=pts(d); C=[p[0]]; r=[segs[0][2]*.8]
    for i,(l,el,r0,r1,tn) in enumerate(segs):
        if lite: C.append(p[i+1]); r.append((r1+(segs[i+1][2] if i+1<len(segs) else r1))/2); continue
        a,b=p[i],p[i+1]; q=min(.3,1.1*r0/l); C+=[a+(b-a)*q,b-(b-a)*min(.2,1.1*r1/l)]; r+=[r0,r1]
    if not lite: C.append(p[-1]); r.append(segs[-1][3]*.35)
    else: r[-1]=segs[-1][3]*.4
    C=A_(C); L=arc(C); az_=math.radians(az); up=A_([math.cos(az_)*sg,-math.sin(az_),0.]); k=tube(C,A_(r),sides,rect,up=up,cap=(0,0),part=part,w=L/L[-1],ph=ph); an.add(k); an.joint(part,p[0],ph); return k,p
def hairs(an,pcs,n,L,wid,rect,st,lean=.7,keep=lambda P,N:np.ones(len(P)),rs=R): P,N,D,I=scatter(pcs,n,keep,rs); d=nrm(N+D*lean+rs.normal(size=N.shape)*.15); o=spikes(P,d,L*rs.uniform(.6,1.2,n),wid,rect,st,I[:,0].astype(int),I[:,1],I[:,2],.15); an.add(o)
def body(an,S,n,seg,rect,part=0,ex=2.,w=0.,mod=None,sr=(0,1),cap=(1,1)):      # stations: y, top, bottom, half width
    S=A_(S,float); L=S[0,0]-S[:,0]; g=(1-np.cos(np.linspace(0,1,n)*pi))/2*.55+np.linspace(0,1,n)*.45; g*=L[-1]; t,b,wd=[sp(L,S[:,i],g) for i in(1,2,3)]; c=b+.45*(t-b); return an.add(loft(np.stack([0*g,S[0,0]-g,c],1),wd,t-c,c-b,seg,rect,n=ex,part=part,w=w,mod=mod,sr=sr,cap=cap))
def wing(base,dl,dc,L,lead,trail,rect,rng,part,nl=6,nc=3,camber=.0,rock=0.):      # dl root to tip, dc towards the leading edge; lead/trail: outline keys (l, mm)
    dl=nrm(A_(dl,float)); dc=A_(dc,float); dc=nrm(dc-dl*(dc@dl)); nn=np.cross(dl,dc); nn*=np.sign(nn[2]) if nn[2] else 1; P=[];Q=[];w=[]; lead,trail=A_(lead),A_(trail)
    for l in 1-(1-np.linspace(0,1,nl))**1.35:
        a,b=sp(lead[:,0],lead[:,1],[l])[0],sp(trail[:,0],trail[:,1],[l])[0]
        for j in range(nc): c=mix(a,b,j/(nc-1)); P.append(A_(base)+dl*l*L+dc*c+nn*(camber*math.sin(pi*j/(nc-1))*math.sin(pi*min(1,l+.1))+rock*l*l)); Q.append((l,(c-rng[0])/(rng[1]-rng[0]))); w.append(l)
    Q=A_(Q); return sheet(A_(P).reshape(nl,nc,3),uv(rect,Q[:,0],Q[:,1]),part,A_(w),face=(0,0,1))
FW=dict(L=7.0,lead=[(0,.16),(.1,.36),(.3,.55),(.6,.68),(.85,.52),(1,-.12)],trail=[(0,-.25),(.1,-.85),(.3,-1.5),(.6,-1.8),(.85,-1.35),(1,-.3)],rng=(-1.95,.8))
def fly(name,dead=False):
    an=An(name); an.joint(0,(0,0,2.)); an.joint(12,(0,2.95,2.35)); z0=.15
    th=body(an,[(3.05,2.65,2.,.45),(2.8,3.15,1.5,1.1),(2.,3.45,.95,1.5),(1.,3.52,.78,1.58),(0,3.45,.85,1.48),(-.7,3.36,1.15,1.05),(-1.25,3.2,1.6,.62),(-1.45,3.02,2.3,.3)],9,10,"f_thx",ex=2.2)
    ab=body(an,[(-.1,2.5,1.2,.9),(-.6,2.85,.9,1.4),(-1.6,3.08,.6,1.68),(-2.6,2.88,.5,1.62),(-3.5,2.3,.6,1.15),(-4.1,1.6,.9,.45)],7,10,"f_abd",ex=2.1)
    hd=body(an,[(4.4,2.75,1.75,.3),(4.24,3.05,1.35,.62),(3.85,3.32,1.1,.98),(3.35,3.36,1.2,1.12),(3.02,2.95,1.6,.75)],6,10,"f_head",part=12,w=.6)
    for sg in(-1,1):
        an.add(dome((.60*sg,3.62,2.42),(.84*sg,.46,.12),(.70,.98,.86),"f_eye",9,3,cover=.54,part=12,w=.6)); an.add(spikes([(.12*sg,4.32,2.45)],[(.12*sg,.35,-.9)],.55,.2,"f_leg",(.1,.5),12,.9,0)); an.add(spikes([(.16*sg,4.45,2.3)],[(.5*sg,.8,.25)],.6,.05,"f_leg",(.1,.5),12,1.,0))
    an.add(tube(A_([(0,4.1,1.6),(0,4.05,1.05),(0,3.95,.85)]),[.3,.22,.2],4,"f_leg",part=12,w=.8,sr=(0,.2)))      # proboscis
    legs=[]
    for i,(y,az,s) in enumerate(((2.05,32,.95),(.95,88,1.05),(.1,140,1.2))):
        for sg in(-1,1):
            part=1+2*i+(sg>0); j=R.uniform(-6,6)
            if dead: sgm=[(1.9*s,-28+j,.27,.2,0),(1.75*s,-62+j,.13,.11,165+j*2),(1.25*s,24+j*2,.08,.05,205)]; k,_=bleg(an,part,sg,(.75,y,1.15),az+(12 if i==0 else -8),sgm,"f_leg",TRI[part])
            else: sgm=[(1.9*s,30+j,.27,.2,0),(1.8*s,-55,.13,.11,-6 if i else 14),(1.7*s,-13,.08,.055,7)]; k,_=bleg(an,part,sg,(.8,y,1.25),az+j,sgm,"f_leg",TRI[part],ground=.05,solve=(1,))
            legs.append(k)
    for sg,part,az in((-1,9,(24 if dead else 1)),(1,10,(52 if dead else 5))):
        zz=3.42+(.09 if sg>0 else 0); dl=(sg*sn(az),-cs(az),-.05 if not dead else .0); an.add(wing((1.02*sg,1.45,zz),dl,(sg,0,.05),FW["L"],FW["lead"],FW["trail"],"f_wing",FW["rng"],part,7,3,camber=.16)); an.joint(part,(1.02*sg,1.45,zz))
    hairs(an,[th],22,.75,.055,"f_thx",(.5,.95),.9,lambda P,N:sst(-.2,.4,N[:,2])); hairs(an,[ab],8,.6,.05,"blk",(.5,.5),1.1,lambda P,N:sst(-2.,-3.4,P[:,1])+.15); hairs(an,legs,11,.42,.04,"blk",(.5,.5),.8,lambda P,N:np.ones(len(P)))
    if dead:
        a=math.radians(9); Rm=A_([[-1,0,0],[0,1,0],[0,0,-1.]]); T=A_([[math.cos(a),0,math.sin(a)],[0,1,0],[-math.sin(a),0,math.cos(a)]])@A_([[1,0,0],[0,cs(5),-sn(5)],[0,sn(5),cs(5)]]); M=T@Rm
        for p in an.p: p.xf(M)
        z=min(p.P[:,2].min() for p in an.p); 
        for p in an.p: p.P[:,2]-=z
        for k in an.j: an.j[k]=an.j[k]@M.T-A_([0,0,z])
        an.note="on its back; joints moved with it"
    return an
MF=dict(L=9.6,lead=[(0,.3),(.15,.62),(.5,.8),(.8,.66),(1,-.35)],trail=[(0,-.45),(.2,-1.2),(.6,-2.05),(.85,-2.35),(1,-1.5)],rng=(-2.6,1.))
MH=dict(L=7.6,lead=[(0,.35),(.2,.75),(.6,.75),(.88,.35),(1,-.5)],trail=[(0,-.9),(.2,-2.9),(.55,-3.5),(.85,-2.9),(1,-1.6)],rng=(-3.7,.95))
def moth():
    an=An("moth"); an.joint(0,(0,0,1.7)); an.joint(12,(0,2.5,1.9))
    th=body(an,[(2.6,2.1,1.5,.5),(2.3,2.6,1.1,.95),(1.2,2.95,.8,1.2),(.1,2.8,.8,1.15),(-.6,2.4,1.,.95)],6,8,"mo_body",sr=(.2,.5)); ab=body(an,[(-.3,2.4,1.,.9),(-1.2,2.4,.85,1.05),(-3,2.2,.75,.95),(-4.6,1.85,.8,.68),(-5.4,1.6,.95,.35)],6,8,"mo_body",sr=(.5,1)); hd=body(an,[(3.55,2.,1.5,.3),(3.4,2.3,1.2,.65),(2.95,2.55,1.1,.8),(2.4,2.35,1.3,.6)],4,8,"mo_body",part=12,w=.5,sr=(0,.2))
    for sg,pt in((-1,9),(1,10)):
        an.add(dome((.6*sg,3.15,1.85),(.95*sg,.3,.05),(.34,.36,.3),"eye",6,2,cover=.5,part=12,w=.6))
        an.add(wing((.75*sg,1.3,2.62),(sg*cs(6),sn(-6)-.02,.06),(0,1,-.12),MF["L"],MF["lead"],MF["trail"],"mo_fw",MF["rng"],pt,6,4,camber=.22,rock=-.35)); an.add(wing((.8*sg,.35,2.42),(sg*cs(24),-sn(24),.02),(sg*.3,1,-.1),MH["L"],MH["lead"],MH["trail"],"mo_hw",MH["rng"],pt,6,4,camber=.3,rock=-.5)); an.joint(pt,(.75*sg,1.1,2.55))
        P,r=path([(.3*sg,3.35,2.35),(1.6*sg,5.1,2.75),(4.4*sg,6.6,2.6),(7.2*sg,6.7,2.1)],7,[.065,.055,.045,.02]); an.add(tube(P,r,3,"mo_leg",cap=(0,0),part=12,w=np.linspace(.4,1,7)))
        P,r=path([(.2*sg,3.4,1.5),(.35*sg,4.1,1.55),(.4*sg,4.45,2.25),(.38*sg,4.4,2.75)],5,[.16,.17,.13,.03]); an.add(tube(P,r,3,"mo_body",cap=(0,0),part=12,w=.9,sr=(0,.15)))      # upturned palps
    for i,(y,az,s) in enumerate(((1.8,38,.8),(1.,82,1.),(.2,138,1.35))):
        for sg in(-1,1): part=1+2*i+(sg>0); bleg(an,part,sg,(.5,y,1.05),az+R.uniform(-5,5),[(1.5*s,18,.19,.15,0),(1.6*s,-50,.12,.1,0),(1.5*s,-8,.07,.05,6)],"mo_leg",TRI[part],ground=.05,solve=(1,),lite=i==1)
    an.cards([th,hd],62,lambda p:1.15,.8,"mo_card",lambda P,N:sst(-.5,.2,N[:,2])*np.where(P[:,1]>3.1,.2,1),lambda p,n,rs:0,lift=.35,rows=1,droop=0.); an.cards([ab],18,lambda p:1.1,.75,"mo_card",lambda P,N:np.ones(len(P))+3*(P[:,1]<-4.4),lambda p,n,rs:0,lift=.25,rows=1,droop=0.); return an
def spider_house():
    an=An("spider_house"); H=3.1; an.joint(0,(0,0,H)); an.joint(12,(0,4.6,H))
    ca=body(an,[(6.05,H+.55,H-.55,.9),(5.6,H+1.15,H-.8,1.3),(4.6,H+1.3,H-.95,1.42),(3.6,H+1.25,H-1.,1.95),(2.1,H+1.35,H-1.05,2.3),(.9,H+.9,H-.95,1.75),(.25,H+.2,H-.45,.55)],10,12,"s_car",ex=2.15)
    ab=body(an,[(.35,H+.35,H-.3,.35),(-.2,H+1.4,H-.7,1.25),(-1.8,H+2.2,H-1.5,2.25),(-4.,H+2.35,H-1.75,2.65),(-6.2,H+1.7,H-1.45,2.2),(-7.7,H+.7,H-1.,1.2),(-8.4,H+.05,H-.75,.55)],11,12,"s_abd")
    for sg in(-1,1):
        P,r=path([(.62*sg,5.7,H-.1),(.68*sg,6.35,H-.75),(.6*sg,6.15,H-1.75)],5,[.5,.62,.3]); an.add(tube(P,r,6,"s_mis",part=12,w=.5,sr=(0,.5)))      # chelicerae
        P,r=path([(1.05*sg,5.2,H-.5),(1.75*sg,6.9,H+.55),(1.7*sg,8.1,H+.1),(1.45*sg,9.1,H-1.3)],6,[.36,.33,.31,.1]); an.add(tube(P,r,5,"s_leg",part=12,w=np.linspace(0,1,6),sr=(0,.8)))      # palps
        an.add(tube(A_([(.38*sg,-8.1,H-.45),(.55*sg,-9.,H-.35),(.62*sg,-9.75,H-.25)]),[.26,.22,.05],5,"s_mis",cap=(0,0),sr=(.5,1)))      # long hind spinnerets, plain from above
        for x,y,z,r_ in((.17,6.02,.95,.12),(.55,5.92,.92,.13),(.2,6.1,.62,.13),(.55,6.04,.6,.13)): an.add(dome((x*sg,y-.05,H+z*.93),(x*sg*.8,1,.45),r_*1.15,"eye",5,1,cover=.5,part=12,w=.5))
    legs=[]
    for i,(y,az,s,tn) in enumerate(((4.4,24,1.08,-5),(3.5,60,.97,-8),(2.5,104,.87,8),(1.5,150,1.12,6))):
        for sg in(-1,1):
            part=1+2*i+(sg>0); j=R.uniform(-7,7); e=R.uniform(-4,4); k,_=bleg(an,part,sg,(1.5 if i in(0,3) else 1.95,y,H-.35),az+j,[(1.2,-4,.52,.5,0),(5.5*s,43+e,.6,.46,0),(1.9*s,16,.47,.42,tn*.3),(4.9*s,-24,.4,.3,tn*.6),(5.4*s,-44,.27,.2,tn),(2.9*s,-34,.18,.13,tn*1.2)],"s_leg",TET[part],5,ground=.08,solve=(3,4,5)); legs.append(k)
    hairs(an,legs,220,1.05,.055,"s_mis",(.1,.9),.75,lambda P,N:np.ones(len(P))*1.); hairs(an,[ab],90,1.,.055,"s_mis",(.1,.9),1.1,lambda P,N:sst(-.9,0,N[:,2])); hairs(an,[ca],24,.7,.05,"s_mis",(.1,.9),1.); return an
def spider_cellar():
    an=An("spider_cellar"); an.note="hangs belly up from the web: origin in the web plane where the feet hold, body about 27 mm below"; D=27.; an.joint(0,(0,0,0)); an.joint(12,(0,1.6,0))
    ca=body(an,[(2.3,.35,-.35,.4),(2.05,.7,-.5,.75),(1.2,.75,-.6,1.12),(.35,.6,-.5,1.0),(-.15,.15,-.2,.3)],7,10,"p_car"); ab=body(an,[(0.,.15,-.15,.18),(-.35,.85,-.5,.7),(-1.4,1.25,-.8,.98),(-3.4,1.3,-.75,1.0),(-5.,1.15,-.55,.82),(-5.8,.6,-.2,.42),(-6.1,.2,0,.12)],10,10,"p_abd")
    for sg in(-1,1):
        P,r=path([(.3*sg,2.1,-.2),(.3*sg,2.35,-.7),(.22*sg,2.2,-1.15)],4,[.24,.22,.1]); an.add(tube(P,r,4,"p_car",part=12,w=.6,sr=(.0,.2))); P,r=path([(.55*sg,1.9,-.35),(.75*sg,2.6,-.1),(.6*sg,3.1,-.6)],5,[.12,.14,.07]); an.add(tube(P,r,4,"p_leg",part=12,w=.8,sr=(0,.1))); an.add(dome((.36*sg,1.95,.62),(.5*sg,.7,.6),.17,"eye",6,2,cover=.5,part=12,w=.5))
    for i,(y,az,s) in enumerate(((1.6,20,1.12),(1.25,58,1.),(.85,112,.9),(.45,158,.98))):
        for sg in(-1,1):
            part=1+2*i+(sg>0); j=R.uniform(-9,9); e=R.uniform(-6,6); bleg(an,part,sg,(.75,y,-.3),az+j,[(.5,-6,.17,.17,0),(12.*s,-13+e,.15,.12,0),(.9,-26,.17,.17,2),(12.*s,-36+e,.12,.1,4),(15.5*s,-54,.09,.06,7),(2.6*s,-60,.055,.03,9)],"p_leg",TET[part],3,ground=-D+R.uniform(-1.5,1.5),solve=(3,4,5))
    M=A_([[-1,0,0],[0,1,0],[0,0,-1.]]); T=A_([[1,0,0],[0,cs(6),-sn(6)],[0,sn(6),cs(6)]])
    for p in an.p: p.xf(T@M,(0,0,-D))
    for k in an.j: an.j[k]=an.j[k]@(T@M).T+A_([0,0,-D])
    return an
def plates(P,s,th,cut,amp):      # every segment flares backwards over the next
    f=np.zeros(len(s)); return P
def silverfish():
    an=An("silverfish"); an.joint(0,(0,0,.9)); an.joint(12,(0,4.6,.8)); an.joint(11,(0,-5.6,.6))
    e=[5.55,5.0,3.75,2.7,1.75,1.0,.3,-.4,-1.1,-1.8,-2.5,-3.15,-3.8,-4.45,-5.1,-5.7]; prof=lambda y:sp([-6,-5.6,-4,-1.5,1,3,4.4,5.1,5.7],[.32,.5,.86,1.32,1.62,1.75,1.55,1.15,.4],[y])[0]; C=[];W=[];U=[];D=[]
    for i in range(len(e)-1):
        for y,k in((e[i],.95),(e[i+1]+.05,1.05)): w=prof(y)*(k if i else (.35 if y==e[0] else 1.)); C.append((0,y-(.0 if k<1 else 0),.62)); W.append(w); U.append((.38+.42*w)*(k if i else (.5 if y==e[0] else 1))); D.append(.22+.14*w)
    b=an.add(loft(A_(C),W,U,D,8,"sf",n=2.3)); m=b.P[:,1]>4.8; b.part[m]=12; b.w[m]=.3
    for sg in(-1,1):
        P,r=path([(.45*sg,5.4,.75),(1.7*sg,7.6,1.25),(3.9*sg,10.6,.9),(6.6*sg,12.6,.35)],8,[.10,.08,.06,.025]); an.add(tube(P,r,3,"sf_ap",cap=(0,0),part=12,w=np.linspace(.3,1,8))); P,r=path([(.35*sg,-5.5,.6),(1.6*sg,-7.4,.75),(3.4*sg,-9.6,.35)],5,[.12,.08,.025]); an.add(tube(P,r,3,"sf_ap",cap=(0,0),part=11,w=np.linspace(0,1,5))); an.add(dome((.85*sg,5.02,.95),(sg,.2,.5),.16,"blk",5,1,cover=.5,part=12,w=.3))
    P,r=path([(0,-5.6,.6),(.1,-7.8,.7),(.3,-10.8,.3)],5,[.13,.09,.025]); an.add(tube(P,r,3,"sf_ap",cap=(0,0),part=11,w=np.linspace(0,1,5)))
    for i,(y,az) in enumerate(((3.9,48),(2.9,92),(1.9,138))):
        for sg in(-1,1): part=1+2*i+(sg>0); bleg(an,part,sg,(.85,y,.42),az+R.uniform(-6,6),[(1.0,2,.24,.2,0),(.95,-20,.13,.1,0),(.8,-10,.07,.04,8)],"sf_ap",TRI[part],ground=.03,solve=(1,2))
    return an
def woodlouse():
    an=An("woodlouse"); an.joint(0,(0,0,1.6)); an.joint(12,(0,4.9,1.3)); Lb=11.4; Y=lambda s:5.6-s*Lb; prof=lambda s:sp([0,.05,.12,.25,.45,.62,.72,.8,.9,1],[1.2,1.75,2.25,2.75,2.95,2.8,2.45,1.95,1.35,.3],[s])[0]; hgt=lambda s:sp([0,.08,.25,.5,.72,.9,1],[1.35,1.85,2.45,2.65,2.2,1.45,.85],[s])[0]
    ed=[.075,.175,.28,.385,.49,.59,.68,.76]; pe=[.76,.805,.845,.885,.92,.955]
    def plate(s0,s1,na,sweep,inset=1.,part=0,wt=0.):
        G=[];Q=[]
        for s,k,dz in((s0-.012,.98,-.07),(s1-.008,1.03,.07),(s1+.008,1.015,-.05)):
            w,h=prof(min(s,1))*inset*k,hgt(min(s,1))+dz
            for j in range(na+1): a=-1+2*j/na; x=math.sin(a*pi*.5*.97); z=.42+(h-.42)*max(0,math.cos(a*pi*.5))**.72-(.12*abs(a)**6); G.append((x*w,Y(s)-sweep*abs(a)**3,z+0)); Q.append((s,1-abs(a)))
        Q=A_(Q); an.add(sheet(A_(G).reshape(3,na+1,3),uv("w_body",Q[:,0],Q[:,1]),part,wt,face=(0,0,1)))
    for i in range(7): plate(ed[i],ed[i+1],10,.15+.09*i)
    for i in range(5): plate(pe[i],pe[i+1],6,.55 if i>1 else .2,1. if i>1 else .8)
    G=[(x*.62,Y(.95),.42+(.95)*(1-x*x)) for x in(-1,-.5,0,.5,1)]+[(x*.25,Y(.99),.5+.35*(1-x*x)) for x in(-1,-.5,0,.5,1)]+[(x*.03,Y(1.03),.55) for x in(-1,-.5,0,.5,1)]; Q=[(.96+.018*i,1-.4*abs(x)) for i in range(3) for x in(-1,-.5,0,.5,1)]; Q=A_(Q); an.add(sheet(A_(G).reshape(3,5,3),uv("w_body",Q[:,0],Q[:,1]),face=(0,-.3,1)))
    hd=body(an,[(5.85,1.45,.8,.7),(5.6,1.75,.6,1.25),(5.1,1.95,.55,1.5),(4.6,1.9,.6,1.4)],4,10,"w_body",part=12,w=.5,sr=(.0,.08)); B=[(sg*prof(s)*.72,Y(s),.62) for s in(.12,.28,.45,.65,.85) for sg in(-1,0,1)]; an.add(sheet(A_(B).reshape(5,3,3),uv("w_leg",np.full(15,.3),np.full(15,.5)),face=(0,0,-1)))
    for sg in(-1,1):
        an.add(dome((1.28*sg,5.2,1.45),(sg,.3,.4),.12,"blk",5,1,cover=.5,part=12,w=.5)); C=[]; P,r=path([(.75*sg,5.7,1.1),(1.35*sg,6.3,1.25),(2.1*sg,6.6,1.7),(3.1*sg,7.3,.9),(3.9*sg,8.4,.2)],q=[0,.2,.4,.45,.7,.74,1.],rs=[.13,.13,.12,.085,.03]); an.add(tube(P,r,3,"w_leg",cap=(0,0),part=12,w=np.linspace(.4,1,7)))
        an.add(tube(A_([(.55*sg,Y(.95),.6),(.75*sg,Y(1.02),.55),(.85*sg,Y(1.085),.45)]),[.16,.15,.03],3,"w_leg",cap=(0,0)))
    mid={}
    for i in range(7):      # seven pairs share parts 1..8 two by two; the phase stays right for each leg
        s=.13+i*.092; g=min(i//2,3); 
        for sg in(-1,1): part=1+2*g+(sg>0); ph=(i*.22+(0 if sg<0 else .5))%1; k,p=bleg(an,part,sg,(prof(s)*.52,Y(s),.75),62+i*12,[(1.0,-4,.15,.12,0),(1.1,-30,.11,.04,0)],"w_leg",ph,3,ground=.03,solve=(1,),lite=True); mid.setdefault(part,[]).append(p[0])
    for k,v in mid.items(): an.j[k]=np.mean(v,0); an.ph[k]=None
    an.note="14 legs: pairs 1+2, 3+4, 5+6, 7 share parts 1/2, 3/4, 5/6, 7/8; read the phase from COLOR.b, not from here"; return an
def beetle():
    an=An("beetle"); an.joint(0,(0,0,2.4)); an.joint(12,(0,5.6,2.4))
    el=body(an,[(2.15,3.5,1.5,1.7),(1.8,4.0,1.25,2.75),(.6,4.5,1.0,3.2),(-2,4.75,.9,3.42),(-5,4.3,1.,3.12),(-7.2,3.2,1.2,2.1),(-8.4,2.2,1.4,.8)],9,12,"bt_ely",ex=2.3,cap=(0,1)); pr=body(an,[(5.95,3.3,1.7,1.5),(5.7,3.65,1.45,2.1),(4.6,4.0,1.15,2.68),(3.4,4.0,1.1,2.6),(2.4,3.75,1.2,2.2),(2.1,3.4,1.5,1.9)],6,12,"bt_pro",ex=2.4,cap=(0,0))
    hd=body(an,[(8.6,2.6,2.0,.75),(8.2,2.9,1.75,1.15),(7.3,3.25,1.5,1.35),(6.7,3.35,1.5,1.4),(5.7,3.2,1.6,1.3)],6,8,"bt_head",part=12,w=.5,cap=(1,0))
    for sg in(-1,1):
        an.add(dome((1.22*sg,7.15,2.75),(.95*sg,.25,.3),(.42,.42,.36),"eye",7,2,cover=.5,part=12,w=.5)); P,r=path([(.62*sg,8.3,2.25),(.85*sg,9.2,2.2),(.55*sg,9.95,2.15),(.05*sg,10.2,2.1)],4,[.36,.32,.2,.04]); an.add(tube(P,r,3,"bt_head",cap=(0,0),part=12,w=.9,sr=(0,.15))); P,r=path([(1.05*sg,7.9,2.55),(2.6*sg,9.5,3.1),(5.2*sg,10.7,2.6),(8.0*sg,11.0,1.7)],7,[.2,.19,.16,.1]); r=r*np.where(np.arange(7)%2,1.08,.9); an.add(tube(P,r,3,"bt_leg",cap=(0,0),part=12,w=np.linspace(.4,1,7)))
    legs=[]
    for i,(y,az,s) in enumerate(((4.3,44,.9),(.9,98,1.05),(-1.2,146,1.4))):
        for sg in(-1,1): part=1+2*i+(sg>0); j=R.uniform(-7,7); k,_=bleg(an,part,sg,(1.3,y,1.35),az+j,[(.9,4,.5,.5,0),(3.2*s,25,.55,.36,0),(3.2*s,-42,.26,.27,-4 if i else 16),(2.9*s,-11,.16,.1,5)],"bt_leg",TRI[part],3,ground=.1,solve=(2,)); legs.append(k)
    hairs(an,legs,14,.6,.07,"blk",(.5,.5),.9); return an
# ==== paint ======================================================================================================================
def coat(name,back,belly,n,L,wid,px,ang=-.12,guard=.12,rs=None,redge=None):      # px: final pixels per millimetre
    p=Pt(name); rs=rs or np.random.RandomState(5); x,y=rs.rand(n)*p.w*1.04-p.w*.04,rs.rand(n)*p.h; s,t=x/p.w,y/p.h; k=sst(.10,.55,t+(fb(s*9,t*5,3,1)-.5)*.3)[:,None]; bk,bl=A_(back),A_(belly); c=mix(bl,bk,k); c=c*(.74+.42*rs.rand(n)[:,None])*(.92+.16*fb(s*14,t*8,3,4))[:,None]; g=rs.rand(n)<guard*k[:,0]; c[g]*=.5; g=rs.rand(n)<.2*k[:,0]; c[g]=c[g]*A_([1.22,1.12,.92])
    p.c[:]=mix(bl,bk,sst(.10,.55,p.T)[...,None])*.42; p.fur(n,x,y,ang+(fb(s*7,t*4,3,9)-.5)*1.1+rs.normal(size=n)*.1,L*px*rs.uniform(.7,1.2,n)*mix(.42,1.,sst(.04,.32,s)),wid,c,bend=rs.normal(size=n)*.25,rs=rs); p.r[:]=.74; return p
def marks(p,name,px,skin,dark):
    for s,t,r,k in MARK.get(name,[]):
        d=np.hypot((p.S-s)*p.w,(p.T-t)*p.h)/px
        if k=="eye": m=sst(r*1.75,r*1.05,d); p.col(A_(dark),m*.85); p.hgt*=1-m; p.col(A_(skin)*.55,sst(r*1.3,r*1.12,d)*.7)
        else: m=sst(r*1.25,r*.5,d); p.col(A_(skin)*.55,m*.3)
def paint_all():
    out=[]; ad=out.append; rs=np.random.RandomState(21)
    sk_m,sk_r=(.66,.47,.42),(.60,.46,.41); MB,ML=(.40,.33,.255),(.53,.46,.38); RB,RL=(.36,.295,.225),(.49,.445,.385); BB,BL=(.365,.24,.155),(.50,.385,.28); BS=(.135,.105,.095)
    for nm,b,l,n,L,w,px,sk,nose in(("m_body",MB,ML,26000,4.6,2,4.1,sk_m,.010),("r_body",RB,RL,34000,11.5,2,1.95,sk_r,.0095)):
        p=coat(nm,b,l,n,L,w,px); marks(p,nm,px,sk,(.07,.05,.045)); k=sst(nose*1.25,nose*.8,p.S+.003*(fb(p.S*60,p.T*20,2)-.5)+.016*sst(.42,.2,p.T)); p.col(A_(l)*.9,sst(.055,.02,p.S)*sst(.6,.4,p.T)*.6); p.col(A_(sk)*(.85+.3*fb(p.S*90,p.T*40,2))[...,None],k*.92); p.hgt*=1-k; p.r=mix(p.r,.45,k)      # bare nose
        m=p.line([(.012,.24),(.035,.19),(.085,.22)],1.6,.6); p.col((.12,.07,.06),m*.8); p.hgt-=m*2; m=p.line([(nose*.35,.50),(nose*.95,.40)],3.0,1.2); p.col((.08,.04,.04),m*.9); p.hgt-=m*2; ad(p)
    def cards(nm,cols,n=46,cc=4,L=(.5,1.),wid=2,rr=.76):
        p=Pt(nm); p.a[:]=0; p.r[:]=rr; rows=len(cols); cw,ch=p.w/cc,p.h/rows; X=[];Y=[];AN=[];LL=[];C=[]
        for r,c in enumerate(cols):
            for i in range(cc):
                u=rs.rand(n); x0=i*cw+rs.rand(n)*cw*.10; y0=p.h-(r+1)*ch+ch*(.14+.72*u); l=cw*.84*rs.uniform(*L,n)*(1-.5*abs(u-.5)**1.5); q=A_(c)*(.78+.40*rs.rand(n)[:,None]); g=rs.rand(n)<.12; q[g]*=.5; X.append(x0);Y.append(y0);AN.append((u-.5)*.22+rs.normal(size=n)*.07);LL.append(l);C.append(q)
        p.fur(n*rows*cc,*[np.concatenate(q) for q in(X,Y,AN,LL)],wid,np.concatenate(C),bend=rs.normal(size=n*rows*cc)*.22,root=.5,alpha=True,rs=rs); ad(p)
    c3=lambda l,b:(A_(l),mix(A_(l),A_(b),.55),A_(b)); cards("m_card",c3(ML,MB)); cards("r_card",c3(RL,RB)); cards("b_card",c3(BL,A_(BB)*1.05)); cards("mo_card",((.50,.42,.32),),24,4)
    for nm,b,sk in(("m_limb",MB,sk_m),("r_limb",RB,sk_r),("b_limb",BB,BS)):      # fur running out into bare foot, pale claw at the end
        p=Pt(nm); n=5200; x,y=rs.rand(n)**1.25*p.w*.6,rs.rand(n)*p.h; bt=nm=="b_limb"; f=fb(p.S*40,p.T*14,4,2); p.col(A_(sk)*(.72+.5*f)[...,None]); rg=.5+.5*np.sin(p.S*p.w*1.5+3*fb(p.S*20,p.T*6,2)); p.c*=(1-.16*rg*(p.S>.5))[...,None]; p.hgt=f*2.5+rg*.5; p.r[:]=.55
        if not bt:
            p.col(A_(b)*.55,sst(.52,.40,p.S))
            k=(x/p.w)[:,None]; c=mix(A_(b),A_(b)*1.15,k)*(.74+.42*rs.rand(n)[:,None]); p.fur(n,x,y,rs.normal(size=n)*.22,p.w*.075*(1.15-x/p.w),2,c,root=.55,relief=.6,rs=rs)
        else: k=sst(.35,.05,p.S); p.col(A_(b)*.55,k*.8)
        k=sst(.93,.965,p.S); p.col((.55,.47,.38) if not bt else (.09,.07,.06),k); p.r=mix(p.r,.35,k); ad(p)
    for nm,c1,c2,rg in(("m_tail",(.36,.29,.25),(.55,.44,.38),70),("r_tail",(.34,.285,.255),(.55,.46,.41),92)):
        p=Pt(nm); w=p.S*rg+.25*fb(p.S*30,p.T*5,2); rr=(w%1); br=(np.floor(w)*.5+p.T*9)%1; e=np.minimum(sst(0,.3,rr),sst(1,.8,rr)); p.col(mix(A_(c2),A_(c1),sst(.2,.62,p.T)[...,None])*(.72+.36*e*(.75+.25*sst(0,.25,br))+.25*(fb(p.S*50,p.T*7,3)-.5))[...,None]); p.hgt=e*1.5; n=900; p.fur(n,rs.rand(n)*p.w,rs.rand(n)*p.h,rs.normal(size=n)*.25,4.,1,A_(c1)*(.35+.5*rs.rand(n)[:,None]),relief=.4,rs=rs); p.r[:]=.62; ad(p)
    for nm,c,dk,hr in(("m_ear",(.60,.45,.39),.62,MB),("r_ear",(.63,.47,.42),.7,RB),("b_ear",(.17,.125,.11),.65,BB)):
        p=Pt(nm); f=fb(p.S*9,p.T*9,4); r=np.hypot((p.S-.5)*2,(p.T-.42)*1.75); p.col(A_(c)*(.8+.4*f)[...,None]); p.c*=(1-(1-dk)*sst(.62,1.,r))[...,None]; p.c*=(1-.4*sst(.3,0,p.T))[...,None]; p.th[:]=.75*sst(.1,.5,p.T); v=0*p.S
        for i in range(9):
            a=(i-4)*.26; q=[(.5,.0)]; 
            for k in range(1,6): q.append((.5+math.sin(a*(.6+.12*k))*.19*k*(1+.0*k),.17*k*math.cos(a*.8)+rs.normal()*.012))
            v=np.maximum(v,p.line(q,1.5,.4)*.8)
        if nm!="b_ear": p.col(A_(c)*A_([.72,.42,.4]),v*.5)
        else:
            for k in range(5): m=p.line([(.12,.3+.12*k),(.5,.34+.12*k),(.86,.3+.12*k)],1.2); p.hgt+=m*1.5; p.c*=(1+.15*m)[...,None]
        p.th*=1-.5*v; p.hgt+=f*1.6+v*1.; n=700 if nm!="b_ear" else 160; x=rs.rand(n)*p.w; y=rs.rand(n)*p.h; e=np.hypot((x/p.w-.5)*2,(y/p.h-.42)*1.75); ok=(e>.72)|(rs.rand(n)<.3); m=int(ok.sum()); p.fur(m,x[ok],y[ok],pi/2+(x[ok]/p.w-.5)*-1.4+rs.normal(size=m)*.2,5.,1,A_(hr)*(.6+.6*rs.rand(m)[:,None]),relief=.4,rs=rs); p.r[:]=.62; ad(p)
    p=Pt("eye"); r=np.hypot(p.S-.5,p.T-.5)*2; p.col((.012,.009,.008)); p.col((.05,.028,.02),sst(.75,1.,r)); p.r[:]=.05; ad(p)
    p=Pt("blk"); p.col((.03,.026,.024)); p.r[:]=.55; ad(p); p=Pt("whk"); p.col((.50,.46,.41)); p.r[:]=.4; p.th[:]=.5; ad(p)
    # bat: body, bare face, wing
    p=coat("b_body",BB,BL,17000,5.6,2,3.9,ang=-.05,guard=.05); p.r[:]=.62; ad(p)
    p=coat("b_head",BB,BL,9000,4.2,2,4.6,ang=-.05,guard=.05); f=fb(p.S*30,p.T*16,4); k=sst(.40,.27,p.S+.10*(fb(p.S*14,p.T*9,3)-.5)-.07*sst(.8,1.,p.T)+.0*p.T); p.col(A_((.20,.145,.125))*(.62+.7*f)[...,None],k*.95); p.hgt=mix(p.hgt,f*3,k); p.r=mix(p.r,.5,k); p.col((.10,.07,.062),sst(.05,.02,p.S)*.6)
    m=p.line([(.035,.28),(.12,.24),(.24,.27),(.31,.33)],1.7,.8); p.col((.035,.02,.02),m); p.hgt-=m*3; m=p.line([(.022,.60),(.05,.52)],3.4,1.4); p.col((.02,.014,.013),m); p.hgt-=m*3; n=500; x=rs.rand(n)*p.w*.32+2; p.fur(n,x,rs.rand(n)*p.h,rs.normal(size=n)*.5,5.,1,A_(BB)*(.4+.6*rs.rand(n)[:,None]),relief=.5,rs=rs); ad(p)
    p=Pt("b_wing"); X,Y=6+p.S*148,-58+p.T*82; ST=lambda q:[((a-6)/148,(b+58)/82) for a,b in q]; f=fb(p.S*8,p.T*5,5); g=fb(p.S*60,p.T*34,3,5); p.col(A_((.150,.112,.098))*(.62+.62*f+.25*(g-.5))[...,None]); p.th[:]=.7; p.hgt=g*.7+f*2
    fib=np.zeros_like(X)      # elastic fibres: fine nets that cross the panels, and creases running with the fingers
    for dr,fq,s_ in(((.55,.84),1.05,0),((.9,-.43),.75,3)): w_=X*dr[0]+Y*dr[1]+2.6*fb(p.S*9,p.T*6,3,7+s_); fib=np.maximum(fib,sst(.80,1.,np.cos(w_*fq*2*pi/2.6))*(.35+.65*fb(p.S*14,p.T*9,2,s_)))
    th_=np.arctan2(Y-17,X-74); rad=np.hypot(X-74,Y-17); cr=sst(.55,1.,np.cos(th_*46+4*fb(p.S*6,p.T*5,3)))*sst(4,26,rad); p.hgt+=fib*.9+cr*1.; p.c*=(1+.20*fib-.0*cr+.16*cr)[...,None]
    for q in([(14,8),(24,-14),(30,-34),(40,-46)],[(40,2),(46,-16),(58,-36)],[(24,-14),(44,-20),(56,-14)],[(76,-8),(92,-22),(100,-34)],[(90,2),(112,-14),(128,-16)],[(60,10),(64,-10),(70,-30)],[(92,-22),(88,-34)],[(30,-34),(22,-44)]): m=p.line(ST(q),1.5,.5); p.col((.17,.065,.055),m*.55); p.hgt+=m*1.
    bn=0*X
    for q,w0,w1 in((["S","E"],7.,5.),(["E","W"],5.5,4.2),("3",3.6,1.4),("4",3.4,1.3),("5",3.4,1.3),("2",2.4,1.)):
        P=[DG[k] for k in q] if isinstance(q,list) else DG[q]; bn=np.maximum(bn,p.line(ST(P),w0,w1,smooth=len(P)>2))
    p.col(A_((.215,.155,.13))*(.75+.5*g)[...,None],bn*.9); p.hgt+=bn*2; p.th*=1-bn*.9; p.r[:]=.62; p.r+=.12*(f-.5)
    n=1500; x=rs.rand(n)**3.*26; y=(rs.rand(n)+rs.rand(n))*28-34; p.fur(n,x/148*p.w,(y+58)/82*p.h,rs.normal(size=n)*.35,7.,1,A_(BB)*(.5+.35*rs.rand(n)[:,None]),root=.7,relief=.5,rs=rs); ad(p)      # fur spills onto the wing root
    p=Pt("b_fold"); f=fb(p.S*10,p.T*8,5); w_=np.sin(p.T*46+3*fb(p.S*5,p.T*4,3)+p.S*2.); p.col(A_((.16,.118,.102))*(.6+.55*f+.22*w_)[...,None]); p.hgt=w_*1.3+f*3+fb(p.S*70,p.T*20,2)*.9; k=sst(.88,.92,p.T); p.col(A_((.215,.155,.13))*(.75+.5*f)[...,None],k); p.hgt=mix(p.hgt,f*3,k); p.r[:]=.6; ad(p)
    p=Pt("b_uro"); f=fb(p.S*6,p.T*6,5); w_=sst(.6,1.,np.cos((p.S*22+p.T*9)+3*fb(p.S*5,p.T*5,3)))+sst(.7,1.,np.cos(p.S*26-p.T*14)); p.col(A_((.150,.112,.098))*(.65+.6*f+.15*w_)[...,None]); p.hgt=w_*1.8+f*2; p.th[:]=.6; p.r[:]=.52; n=420; p.fur(n,rs.rand(n)*p.w*.6,p.h-rs.rand(n)**3.2*p.h*.7,-pi/2+rs.normal(size=n)*.4,7.,1,A_(BB)*(.5+.35*rs.rand(n)[:,None]),root=.7,relief=.5,rs=rs); ad(p)
    # fly
    p=Pt("f_thx"); f=fb(p.S*14,p.T*9,4); p.col(A_((.135,.13,.12))*(.65+.8*f)[...,None]); 
    for t in(.72,.9): p.col((.055,.053,.05),sst(.035,.015,abs(p.T-t))*.75*sst(.0,.2,p.S)*sst(1,.7,p.S))
    p.hgt=f*2; n=620; x,y=rs.rand(n)*p.w,rs.rand(n)**.7*p.h; p.fur(n,x,y,rs.normal(size=n)*.35,13.,1,mix(A_((.30,.275,.20)),A_((.47,.43,.32)),rs.rand(n)[:,None])*(.7+.5*rs.rand(n)[:,None]),root=.5,relief=.6,rs=rs); p.r[:]=.5; ad(p)
    p=Pt("f_abd"); f=fb(p.S*8,p.T*7,4); sg_=(p.S*4.1)%1; ck=((np.floor(p.S*4.1)+np.floor(p.T*3.2+.3))%2); ck=sst(.3,.75,mix(ck,f,.62)); p.col(mix(A_((.07,.068,.066)),A_((.27,.262,.24)),(ck*(.35+.8*f))[...,None])); e=sst(.86,.97,sg_); p.c*=(1-.6*e)[...,None]; p.hgt=-e*3+f*1.5; n=420; p.fur(n,rs.rand(n)*p.w,rs.rand(n)*p.h,rs.normal(size=n)*.25,7.,1,np.full((n,3),.03),relief=.4,rs=rs); p.r[:]=.48; ad(p)
    p=Pt("f_head"); f=fb(p.S*10,p.T*9,4); p.col(A_((.30,.285,.26))*(.6+.7*f)[...,None]); p.col((.05,.045,.045),sst(.12,.04,1-p.T)*.9); n=160; p.fur(n,rs.rand(n)*p.w,rs.rand(n)*p.h,rs.normal(size=n)*.8,6.,1,np.full((n,3),.04),rs=rs); p.hgt+=f; p.r[:]=.5; ad(p)
    p=Pt("f_eye"); U,V_=(p.S-.5)*40,(p.T-.5)*40*2/3**.5; ro=np.floor(V_); u=U+.5*(ro%2); hx=np.hypot(u-np.floor(u)-.5,V_-ro-.5); r=np.hypot(p.S-.5,p.T-.5)*2; p.col(A_((.185,.085,.066))*(1.12-.55*sst(.18,.52,hx))[...,None]*(.8+.4*fb(p.S*3,p.T*3,2))[...,None]); p.col((.36,.33,.29),sst(.9,.97,r)); p.hgt=sst(.55,.1,hx)*1.3; p.r[:]=.2; ad(p)
    p=Pt("f_wing"); l=p.S; c=FW["rng"][0]+p.T*(FW["rng"][1]-FW["rng"][0]); TT=lambda q:[(a,(b-FW["rng"][0])/(FW["rng"][1]-FW["rng"][0])) for a,b in q]; f=fb(l*6,p.T*4,4); p.col(mix(A_((.30,.27,.225)),A_((.40,.37,.325)),f[...,None])); p.col((.33,.23,.10),sst(.22,.0,l)*.7); p.a[:]=.55; v=0*l
    a=A_(FW["lead"]); lead=[(x,y-.03) for x,y in a]
    for q,w0,w1 in((lead,3.4,1.2),([(.03,.12),(.2,.33),(.45,.55)],2.,1.4),([(.05,.05),(.3,.24),(.6,.38),(.88,.40)],2.,1.1),([(.12,.0),(.35,.02),(.65,.06),(.97,-.13)],1.9,1.1),([(.05,-.1),(.3,-.42),(.55,-.62),(.74,-.68),(.80,-.55),(.86,-.22),(.95,-.06)],1.9,1.1),([(.05,-.18),(.25,-.75),(.45,-1.2),(.58,-1.6)],1.7,.8),([(.42,.02),(.43,-.52)],1.4,1.4),([(.66,-.68),(.55,-1.42)],1.3,1.2),([(.04,-.22),(.16,-.8),(.24,-1.25)],1.4,.6)): v=np.maximum(v,p.line(TT(q),w0,w1))
    p.col((.085,.055,.035),v*.95); p.a=np.maximum(p.a,v); p.hgt=v*2.5+fb(l*40,p.T*14,2)*.8; p.th[:]=1-.8*v; p.r[:]=.22; ad(p)
    p=Pt("f_leg"); f=fb(p.S*20,p.T*4,3); p.col(A_((.075,.066,.06))*(.7+.6*f)[...,None]); p.hgt=f; p.r[:]=.5; ad(p)
    # moth
    for nm,d,c1 in(("mo_fw",MF,(.40,.325,.235)),("mo_hw",MH,(.47,.43,.37))):
        p=Pt(nm); l=p.S; mm=d["rng"][0]+p.T*(d["rng"][1]-d["rng"][0]); f=fb(l*9,p.T*4,4); n=9000; x,y=rs.rand(n)*p.w,rs.rand(n)*p.h; q=A_(c1)*(.66+.62*rs.rand(n)[:,None])*(.78+.44*fb(x/p.w*7,y/p.h*4,3))[:,None]; X,Y_=x/p.w,d["rng"][0]+y/p.h*(d["rng"][1]-d["rng"][0]); p.col(A_(c1)*.6)
        if nm=="mo_fw":
            k=0
            for a,b,r in((.34,-.25,.42),(.42,-.95,.34),(.63,-.45,.46),(.10,.2,.5)): k=np.maximum(k,sst(1.25,.5,np.hypot((X-a)*d["L"],Y_-b)/r))
            k=np.maximum(k,.65*sst(.62,.75,fb(X*26,Y_*2.6,3,6))); k=np.maximum(k,.6*sst(.88,.97,X)); q=q*(1-.66*k[:,None]); g=rs.rand(n)<.10; q[g]=A_((.62,.54,.42))*(.8+.3*rs.rand(g.sum())[:,None])
        p.fur(n,x,y,rs.normal(size=n)*.12-.12*(Y_<-1),4.2,3,q,root=.85,tip=1.1,relief=.8,rs=rs); p.r[:]=.6; p.th[:]=.35
        a,b=sp(A_(d["trail"])[:,0],A_(d["trail"])[:,1],l),sp(A_(d["lead"])[:,0],A_(d["lead"])[:,1],l); fr=.9 if nm=="mo_hw" else .42; di=np.minimum((mm-a),(1-l)*d["L"]*1.15); fg=sst(fr,fr*.8,di); hair=vn(l*d["L"]*17,di*1.2,3) if 0 else vn(l*150+mm*3*(l>.9),mm*28*(l>.86)+di*.4,3); p.a=np.where(fg>.5,np.where(hair>mix(.62,.12,np.clip(di/fr,0,1)),1.,0.),1.); p.col(A_(c1)*1.12*(.7+.5*hair)[...,None],fg*.85)
        for qv in([(.05,.55),(.5,.62),(.97,.55)],[(.05,.5),(.5,.42),(.94,.34)],[(.05,.45),(.4,.24),(.75,.16)],[(.05,.6),(.5,.78),(.9,.72)]): m=p.line(qv,1.3,.6); p.hgt+=m*1.2
        ad(p)
    p=Pt("mo_body"); n=4200; x,y=rs.rand(n)*p.w,rs.rand(n)*p.h; q=mix(A_((.50,.42,.32)),A_((.36,.29,.21)),rs.rand(n)[:,None])*(.7+.55*rs.rand(n)[:,None]); p.col((.2,.16,.12)); p.fur(n,x,y,rs.normal(size=n)*.25,7.,2,q,rs=rs); sg_=(p.S-.5)*2*6; p.c*=(1-.35*sst(.8,1,sg_%1)*(p.S>.52))[...,None]; ad(p)
    p=Pt("mo_leg"); p.col(A_((.40,.33,.24))*(.75+.5*fb(p.S*20,p.T*3,3))[...,None]); p.c*=(1-.45*(((p.S*9)%1)>.55))[...,None]; ad(p)
    # house spider
    p=Pt("s_car"); f=fb(p.S*8,p.T*7,4); p.col(mix(A_((.34,.25,.165)),A_((.44,.34,.23)),f[...,None])); de=p.T+.05*np.sin(p.S*34)+.06*(f-.5); k=sst(.52,.60,de)*sst(.92,.83,de); p.col((.135,.085,.055),k*.82); p.col((.17,.11,.07),sst(.32,.22,p.T)*.7); 
    for i in range(6): m=p.line([(.62,.99),(.45+.09*i,.75),(.30+.13*i,.45)],1.5,.8); p.c*=(1-.35*m)[...,None]; p.hgt-=m*1.5
    m=p.line([(.55,1.),(.72,1.)],3.); p.col((.06,.035,.025),m*.8); p.hgt+=f*1.5; n=600; p.fur(n,rs.rand(n)*p.w,rs.rand(n)*p.h,rs.normal(size=n)*.6,6.,1,mix(A_((.20,.14,.09)),A_((.58,.47,.33)),rs.rand(n)[:,None]),relief=.35,rs=rs); p.r[:]=.5; ad(p)
    p=Pt("s_abd"); f=fb(p.S*9,p.T*8,4); p.col(A_((.175,.135,.10))*(.65+.75*f)[...,None]); d=1-p.T; ch=((p.S*7.2-d*7.5+.25*(f-.5))%1); k=sst(.10,.3,ch)*sst(.72,.5,ch)*sst(.30,.20,d)*sst(.02,.05,d)*sst(.16,.3,p.S)*sst(.98,.85,p.S); p.col(A_((.47,.38,.265)),k*(.35+.75*f)); p.col((.42,.30,.19),sst(.065,.03,d)*sst(.45,.3,p.S)*.8); sp_=sst(.60,.72,fb(p.S*26,p.T*20,3,8)); p.col((.50,.39,.26),sp_*.42*sst(.2,.4,d)); p.hgt=f*2; n=2600; x,y=rs.rand(n)*p.w,rs.rand(n)*p.h; ix=(np.clip((p.H-y*SS).astype(int),0,p.H-1),np.clip((x*SS).astype(int),0,p.W-1)); p.fur(n,x,y,rs.normal(size=n)*.3,7.,1,p.c[ix]*(.55+.9*rs.rand(n)[:,None]),relief=.6,root=.8,rs=rs); p.r[:]=.62; ad(p)
    p=Pt("s_leg"); f=fb(p.S*30,p.T*4,4); p.col(A_((.275,.205,.14))*(.62+.75*f)[...,None]); an_=0
    for a in(.10,.19,.29,.43,.53,.68,.80): an_=np.maximum(an_,sst(.034,.012,abs(p.S-a)))
    p.c*=(1-.34*an_)[...,None]; p.c*=(1-.25*sst(.72,1.,p.S))[...,None]; p.hgt=f*1.5; n=1500; p.fur(n,rs.rand(n)*p.w,rs.rand(n)*p.h,rs.normal(size=n)*.25,7.,1,mix(A_((.12,.08,.05)),A_((.50,.37,.24)),rs.rand(n)[:,None]),relief=.5,rs=rs); p.r[:]=.5; ad(p)
    p=Pt("s_mis"); f=fb(p.S*8,p.T*8,3); p.col(A_((.20,.10,.06))*(.7+.6*f)[...,None]); p.col(A_((.42,.31,.2))*(.7+.6*f)[...,None],sst(.5,.55,p.S)); p.r[:]=.32; p.hgt=f*2; ad(p)
    # cellar spider
    p=Pt("p_car"); f=fb(p.S*7,p.T*6,4); p.col(A_((.60,.52,.41))*(.75+.45*f)[...,None]); p.col((.27,.21,.16),sst(.25,.10,1-p.T)*sst(.12,.3,p.S)*(.5+.5*f)); p.th[:]=.4; p.r[:]=.4; p.hgt=f; ad(p)
    p=Pt("p_abd"); f=fb(p.S*10,p.T*7,4); p.col(A_((.52,.46,.38))*(.7+.5*f)[...,None]); p.col((.27,.23,.19),sst(.30,.12,1-p.T)*(.4+.7*fb(p.S*14,p.T*5,3,3))); p.col((.70,.65,.56),sst(.62,.72,fb(p.S*18,p.T*12,3,5))*.5); p.col((.24,.19,.155),sst(.14,.05,p.T)*.7); p.th[:]=.3; p.r[:]=.4; p.hgt=f*1.5; ad(p)
    p=Pt("p_leg"); p.col(A_((.50,.42,.32))*(.8+.35*fb(p.S*40,p.T*2,3))[...,None])
    for a in(.295,.61): p.col((.82,.78,.68),sst(.02,.012,abs(p.S-a-.0))); p.col((.10,.075,.06),sst(.010,.006,abs(p.S-a-.024*(1 if a<.5 else -1))))
    p.th[:]=.35; p.r[:]=.4; ad(p)
    # silverfish, woodlouse, beetle
    p=Pt("sf"); f=fb(p.S*12,p.T*5,4); n=9000; x,y=rs.rand(n)*p.w,rs.rand(n)*p.h; g=.27+.17*rs.rand(n)**1.4; q=np.stack([g*1.02,g*1.0,g*.97],1)*(.7+.6*fb(x/p.w*10,y/p.h*4,3))[:,None]; g=rs.rand(n)<.04; q[g]=.58; p.col((.2,.195,.19)); p.fur(n,x,y,rs.normal(size=n)*.1,3.4,3,q,root=.8,relief=.5,rs=rs); y_=5.55-p.S*11.25
    for e in(5.0,3.75,2.7,1.75,1.0,.3,-.4,-1.1,-1.8,-2.5,-3.15,-3.8,-4.45,-5.1): m=sst(.07,.02,abs(y_-e)); p.c*=(1-.55*m)[...,None]; p.hgt-=m*4; p.c*=(1+.22*sst(.32,.1,abs(y_-e-.2)))[...,None]
    p.col((.36,.29,.21),sst(.35,.15,p.T)*.6); p.r[:]=.28; ad(p)
    p=Pt("sf_ap"); p.col(A_((.58,.46,.32))*(.85+.3*fb(p.S*20,p.T,2))[...,None]); p.c*=(1-.2*(((p.S*28)%1)>.7))[...,None]; p.th[:]=.5; p.r[:]=.45; ad(p)
    p=Pt("w_body"); f=fb(p.S*14,p.T*8,5); g=fb(p.S*44,p.T*26,3,6); p.col(A_((.235,.23,.235))*(.62+.75*f)[...,None]); p.col((.47,.43,.38),sst(.58,.72,f*.6+g*.4)*.6*sst(1.,.8,p.T)); p.col((.44,.40,.36),sst(.13,.02,p.T)*.7)
    ed=[.075,.175,.28,.385,.49,.59,.68,.76,.805,.845,.885,.92,.955]
    for i,e in enumerate(ed): m=sst(.0045,.0015,abs(p.S-e)); p.c*=(1-.6*m)[...,None]; p.hgt-=m*4; m=sst(.02,.004,e-p.S)*(p.S<e); p.col((.40,.37,.34),m*.42)
    for i in range(7):      # rows of warts
        for r in(.35,.65):
            s0=mix(ed[i],ed[i+1],r)
            for j in range(17): d=np.hypot((p.S-s0-.011*math.sin(j*2.4+i*3))*p.w,(p.T-(j+.5+.34*math.sin(j*5.3+i*2+r*9))/17)*p.h); m=sst(1.8,.4,d)*(.55+.45*math.sin(j*3.1+i*1.7)); p.hgt+=m*1.8; p.c*=(1+.22*m)[...,None]
    p.hgt+=g*1.6; p.r[:]=.55; ad(p)
    p=Pt("w_leg"); p.col(A_((.31,.285,.26))*(.7+.5*fb(p.S*14,p.T*2,3))[...,None]); p.r[:]=.5; ad(p)
    p=Pt("bt_ely"); f=fb(p.S*10,p.T*6,4); u=1-p.T; st=np.zeros_like(u); k=u*16.; k_=k*sst(1.04,.5,abs(p.S-.45)*1.35+.3) if 0 else k; q=abs((k_%1)-.5)*2; st=sst(.72,1.,1-q if 0 else q)*(k_<8.6)*sst(.03,.14,p.S)*sst(1.,.9,p.S); p.col(A_((.028,.025,.024))*(.8+.5*f)[...,None]); p.hgt=-st*4.2+f*.6+(1-q)*0; pt_=(k_<8.6)*sst(.7,1.,np.cos(p.S*p.w*1.5))*st; p.hgt-=pt_*1.5; p.c*=(1-.4*st)[...,None]; m=p.line([(0,1),(1,1)],2.,smooth=False); p.hgt-=m*4; p.r[:]=.24; p.r+=.12*f+.15*st; p.col((.012,.011,.011),sst(.30,.22,p.T)); ad(p)
    p=Pt("bt_pro"); f=fb(p.S*8,p.T*6,4); p.col(A_((.028,.025,.024))*(.8+.5*f)[...,None]); m=p.line([(.12,.995),(.88,.995)],2.2,smooth=False); p.hgt=f*.6-m*4; 
    for t in(.80,.66): m=p.line([(.98,t),(.76,t+.015)],4.,1.5,False); p.hgt-=m*4
    m=p.line([(.02,.47),(.98,.47)],3.,smooth=False); p.hgt+=m*3; p.r[:]=.2; p.r+=.12*f; ad(p)
    p=Pt("bt_head"); f=fb(p.S*8,p.T*7,4); p.col(A_((.028,.024,.023))*(.8+.5*f)[...,None]); m=p.line([(.15,.86),(.5,.80)],3.5,1.5,False); p.hgt=f*1.2-m*4; p.r[:]=.26; ad(p)
    p=Pt("bt_leg"); f=fb(p.S*16,p.T*4,4); p.col(A_((.040,.030,.026))*(.8+.5*f)[...,None]); p.col((.11,.055,.035),sst(.62,.9,p.S)*.7); p.hgt=f*1.4; p.r[:]=.3; ad(p); return out
def main():
    import time; t=time.time(); ans=[rodent("mouse",MOUSE),rodent("rat",RAT),fly("fly"),fly("fly_dead",True),moth(),spider_house(),spider_cellar(),silverfish(),woodlouse(),beetle(),bat_hang(),bat_fly()]
    for a in ans: P=a.merged()[0]; print("%-14s tris %5d  verts %5d  size mm x %6.1f y(up) %6.1f z %6.1f  low %5.2f"%(a.name,a.tris(),len(P),*np.ptp(P,axis=0)[[0,2,1]],P[:,2].min()))
    tx=lambda i:{"index":i}; mat={"materials":[{"name":"vermin","pbrMetallicRoughness":{"baseColorTexture":tx(0),"metallicRoughnessTexture":tx(2),"metallicFactor":0,"roughnessFactor":1},"normalTexture":tx(1),"alphaMode":"MASK","alphaCutoff":.5,"doubleSided":True}],"textures":[{"source":i,"sampler":0} for i in range(3)],"samplers":[{"magFilter":9729,"minFilter":9987,"wrapS":33071,"wrapT":33071}],"images":[{"uri":u} for u in("vermin_c.png","vermin_n.png","vermin_orm.png")]}
    write(ans,OUT+"/vermin.glb",OUT+"/joints.json",mat); print("models %.1fs"%(time.time()-t))
    if "nopaint" not in sys.argv: bake(paint_all(),*[OUT+"/vermin_%s.png"%k for k in("c","n","orm")]); print("paint %.1fs"%(time.time()-t))
main()
