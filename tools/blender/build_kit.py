"""Procedural prop/gear kit -> game/assets/kit/kit.glb. Material slot names are resolved by game/toolkit/mats.gd.
blender -b --factory-startup --python tools/blender/build_kit.py -- <out.glb>"""
import bpy,bmesh,sys,math,random
from mathutils import Vector,Matrix,noise
OUT=sys.argv[-1]; bpy.ops.wm.read_factory_settings(use_empty=True); random.seed(7)
pi=math.pi
def mat(n):
    m=bpy.data.materials.get(n) or bpy.data.materials.new(n); return m
class P:
    """accumulates parts (Z up, metres) into one object"""
    def __init__(s,name): s.name=name; s.objs=[]
    def _add(s,bm,m,bevel=0,smooth=False,seg=2):
        me=bpy.data.meshes.new(s.name); bm.to_mesh(me); bm.free(); o=bpy.data.objects.new(s.name,me); bpy.context.collection.objects.link(o); me.materials.append(mat(m))
        for p in me.polygons: p.use_smooth=True
        if bevel:
            b=o.modifiers.new("b","BEVEL"); b.width=bevel; b.segments=seg; b.limit_method='ANGLE'; b.angle_limit=math.radians(40); b.harden_normals=not smooth
        elif not smooth:
            for p in me.polygons: p.use_smooth=False
        s.objs.append(o); return o
    def box(s,c,d,m,bevel=.004,rot=None,taper=None):
        bm=bmesh.new(); bmesh.ops.create_cube(bm,size=1)
        for v in bm.verts:
            if taper and v.co.z>0: v.co.x*=taper[0]; v.co.y*=taper[1]
            v.co=Vector((v.co.x*d[0],v.co.y*d[1],v.co.z*d[2]))
            if rot: v.co=rot@v.co
            v.co+=Vector(c)
        return s._add(bm,m,min(bevel,min(d)*.45) if bevel else 0)
    def lathe(s,prof,m,c=(0,0,0),n=24,axis='Z',scale=(1,1),ang=2*pi):
        bm=bmesh.new(); full=abs(ang-2*pi)<1e-4; rings=[]
        for i in range(n if full else n+1):
            a=ang*i/n; r_=[]
            for r,z in prof:
                v=Vector((r*math.cos(a)*scale[0],r*math.sin(a)*scale[1],z))
                if axis=='X': v=Vector((v.z,v.x,v.y))
                if axis=='Y': v=Vector((v.x,v.z,v.y))
                r_.append(bm.verts.new(v+Vector(c)))
            rings.append(r_)
        for i in range(len(rings) if full else len(rings)-1):
            A,B=rings[i],rings[(i+1)%len(rings)]
            for j in range(len(prof)-1): bm.faces.new((A[j],B[j],B[j+1],A[j+1]))
        bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=1e-5); bmesh.ops.recalc_face_normals(bm,faces=bm.faces)
        o=s._add(bm,m,0,True); s._sharp(o); return o
    def _sharp(s,o,a=42):
        bm=bmesh.new(); bm.from_mesh(o.data)
        for e in bm.edges:
            if len(e.link_faces)==2 and e.calc_face_angle(0)>math.radians(a): e.smooth=False
        bm.to_mesh(o.data); bm.free()
    def tube(s,pts,r,m,n=10,closed=False,rfn=None):
        bm=bmesh.new(); pts=[Vector(p) for p in pts]; R=[]; up=Vector((0,0,1)); N=len(pts)
        for i,p in enumerate(pts):
            a=pts[(i-1)%N] if closed or i>0 else p; b=pts[(i+1)%N] if closed or i<N-1 else p; t=(b-a).normalized()
            u=t.cross(up); u=u.normalized() if u.length>1e-3 else Vector((1,0,0)); v=t.cross(u).normalized(); rr=rfn(i/(N-1)) if rfn else r
            R.append([bm.verts.new(p+(u*math.cos(2*pi*k/n)+v*math.sin(2*pi*k/n))*rr) for k in range(n)])
        for i in range(N if closed else N-1):
            A,B=R[i],R[(i+1)%N]
            for k in range(n): bm.faces.new((A[k],A[(k+1)%n],B[(k+1)%n],B[k]))
        if not closed: bm.faces.new(R[0]); bm.faces.new(R[-1])
        bmesh.ops.recalc_face_normals(bm,faces=bm.faces); return s._add(bm,m,0,True)
    def cyl(s,a,b,r,m,n=16,bevel=.0): 
        o=s.tube([a,b],r,m,n); s._sharp(o); return o
    def sheet(s,w,h,nx,ny,fn,m,thick=0):
        """grid; fn(u,v)->Vector"""
        bm=bmesh.new(); G=[[bm.verts.new(fn(i/nx,j/ny)) for i in range(nx+1)] for j in range(ny+1)]; uvl=bm.loops.layers.uv.new("UVMap")
        for j in range(ny):
            for i in range(nx):
                f=bm.faces.new((G[j][i],G[j][i+1],G[j+1][i+1],G[j+1][i]))
                for l,(a,b) in zip(f.loops,((i,j),(i+1,j),(i+1,j+1),(i,j+1))): l[uvl].uv=(a/nx*w,b/ny*h)
        o=s._add(bm,m,0,True); o["uv"]=1
        if thick: q=o.modifiers.new("s","SOLIDIFY"); q.thickness=thick
        return o
    def done(s,uvscale=1.0):
        for o in s.objs:
            bpy.context.view_layer.objects.active=o; bpy.ops.object.select_all(action='DESELECT'); o.select_set(True)
            for md in list(o.modifiers): bpy.ops.object.modifier_apply(modifier=md.name)
            if not o.get("uv"): boxuv(o.data,uvscale)
        bpy.ops.object.select_all(action='DESELECT')
        for o in s.objs: o.select_set(True)
        bpy.context.view_layer.objects.active=s.objs[0]
        if len(s.objs)>1: bpy.ops.object.join()
        o=bpy.context.view_layer.objects.active; o.name=s.name; o.data.name=s.name
        for u in list(o.data.uv_layers)[1:]: o.data.uv_layers.remove(u)
        return o
def boxuv(me,sc=1.0):
    u=me.uv_layers.new(name="UVMap") if not me.uv_layers else me.uv_layers[0]
    off=random.random()*3
    for p in me.polygons:
        n=p.normal; a=max(range(3),key=lambda i:abs(n[i]))
        for li in p.loop_indices:
            c=me.vertices[me.loops[li].vertex_index].co
            uv=(c.y,c.z) if a==0 else ((c.x,c.z) if a==1 else (c.x,c.y)); u.data[li].uv=(uv[0]*sc+off,uv[1]*sc+off*.37)
rz=lambda a:Matrix.Rotation(a,3,'Z'); rx=lambda a:Matrix.Rotation(a,3,'X'); ry=lambda a:Matrix.Rotation(a,3,'Y')
def nz(x,y,z=0,s=1): return noise.noise(Vector((x*s,y*s,z)))
# --- architecture -------------------------------------------------------
def door(name,m,glass=False):
    p=P(name); W,H,T=.9,2.2,.042  # hinge at x=0
    st=.115; rails=[(0,.22),(.86,1.02),(1.62,1.72),(H-.13,H)]
    for x in(0,W-st): p.box((x+st/2,0,H/2),(st,T,H),m,.003)
    p.box((W/2,0,H*.5),(st*.9,T,H-.2),m,.003)
    for a,b in rails: p.box((W/2,0,(a+b)/2),(W-2*st+.004,T,b-a),m,.003)
    for (a,b),(c,d) in zip(rails,rails[1:]):
        for x0,x1 in((st,W/2-st*.45),(W/2+st*.45,W-st)):
            g=glass and c>1.0
            p.box(((x0+x1)/2,0,(b+c)/2),(x1-x0,.012,c-b),"glass_dirty" if g else m,.002)
            if not g:
                for s in(-1,1): p.box(((x0+x1)/2,s*.008,(b+c)/2),(x1-x0-.07,.016,c-b-.07),m,.007)
    for s in(-1,1):
        p.box((W-.062,s*.023,.98),(.05,.006,.2),"brass",.003)
        p.lathe([(0,.062),(.017,.06),(.027,.047),(.027,.036),(.014,.026),(.01,0),(.02,-.002)],"brass",(W-.062,s*.026,1.02),16,'Y') if s>0 else p.lathe([(0,-.062),(.017,-.06),(.027,-.047),(.027,-.036),(.014,-.026),(.01,0),(.02,.002)],"brass",(W-.062,s*.026,1.02),16,'Y')
    for z in(.25,1.1,1.95): p.cyl((0,-.024,z-.045),(0,-.024,z+.045),.008,"iron")
    return p.done()
door("door_dark","wood_dark"); door("door_white","wood_white"); door("door_glass","wood_dark",True)
p=P("door_plank")
for i in range(6): p.box((.075+i*.15,random.uniform(-.002,.002),1.0),(.146,.03,2.0+random.uniform(-.015,.015)),"wood_old",.003)
for z in(.3,1.0,1.7): p.box((.45,.027,z),(.84,.024,.13),"wood_old",.003); p.box((.17,.044,z),(.36,.006,.05),"iron",.001)
p.box((.8,-.03,1.0),(.03,.03,.14),"iron",.004); p.done()
p=P("newel"); prof=[(.0,1.32),(.03,1.31),(.052,1.275),(.055,1.25),(.04,1.215),(.03,1.2),(.055,1.19),(.06,1.17)]
p.lathe(prof,"wood_dark",n=20); p.box((0,0,1.02),(.13,.13,.3),"wood_dark",.006); p.lathe([(.055,.87),(.062,.85),(.045,.82),(.05,.7),(.058,.55),(.045,.47),(.062,.44),(.055,.42)],"wood_dark",n=20); p.box((0,0,.21),(.15,.15,.42),"wood_dark",.006); p.done()
p=P("baluster"); p.box((0,0,.06),(.036,.036,.12),"wood_white",.003); p.lathe([(.014,.12),(.02,.14),(.013,.165),(.018,.22),(.021,.3),(.016,.42),(.011,.6),(.017,.63),(.012,.65),(.015,.72)],"wood_white",n=10); p.box((0,0,.8),(.034,.034,.17),"wood_white",.003); p.done()
p=P("fireplace") # front faces -Y, back at y=0
for s in(-1,1):
    p.box((s*.72,-.1,.58),(.2,.2,1.16),"stone_marble",.006); p.box((s*.72,-.21,.62),(.12,.03,.8),"stone_marble",.012); p.box((s*.72,-.11,.07),(.24,.25,.14),"stone_marble",.008); p.box((s*.72,-.12,1.1),(.23,.26,.07),"stone_marble",.012)
p.box((0,-.1,1.04),(1.25,.19,.24),"stone_marble",.006); p.box((0,-.2,1.04),(.5,.04,.13),"stone_marble",.02); p.lathe([(0,.05),(.05,.04),(.07,.01),(.08,0)],"stone_marble",(0,-.21,1.04),18,'Y',(1,1))
p.box((0,-.14,1.2),(1.78,.34,.05),"stone_marble",.014); p.box((0,-.12,1.165),(1.68,.28,.035),"stone_marble",.01)
p.box((0,.12,.46),(1.24,.02,.92),"brick_soot",0)
for s in(-1,1): p.box((s*.52,.0,.46),(.22,.24,.92),"brick_soot",.004)
p.box((0,-.02,.86),(1.24,.22,.14),"brick_soot",.004); p.box((0,-.02,.015),(1.24,.3,.03),"brick_soot",0); p.box((0,-.42,.012),(1.7,.5,.03),"tile_hearth",.004)
for i in range(7): p.box((-.24+i*.08,-.08,.16),(.014,.2,.014),"iron",.002)
for z in(.14,.24): p.box((0,-.18,z),(.56,.014,.014),"iron",.002)
for s in(-1,1): p.box((s*.27,-.17,.15),(.02,.02,.3),"iron",.003)
p.done()
# --- fixtures -----------------------------------------------------------
p=P("clawfoot_tub"); n=40; prof=[(0,.16),(.3,.165),(.5,.2),(.62,.32),(.68,.48),(.7,.575),(.735,.6),(.745,.585),(.735,.565),(.705,.545),(.66,.3),(.53,.165),(.3,.13),(0,.125)]
p.lathe(prof,"enamel",n=n,scale=(1.08,.52))
for sx in(-1,1):
    for sy in(-1,1): p.tube([(sx*.5,sy*.2,.2),(sx*.58,sy*.27,.13),(sx*.6,sy*.29,.05),(sx*.63,sy*.32,.02)],.03,"iron",8,rfn=lambda t:.036-.016*t)
for s in(-1,1): p.tube([(.86,s*.07,0),(.86,s*.07,.68),(.84,s*.07,.72),(.74,s*.07,.72)],.012,"brass",8); p.lathe([(0,.02),(.03,.015),(.03,0),(0,-.005)],"brass",(.86,s*.07,.75),10)
p.tube([(.84,0,.72),(.76,0,.73),(.7,0,.71),(.69,0,.67)],.014,"brass",8); p.done()
p=P("pedestal_sink"); p.lathe([(0,0),(.15,0),(.15,.04),(.11,.08),(.075,.3),(.07,.5),(.1,.66),(.0,.68)],"enamel",n=20)
p.lathe([(0,.72),(.13,.73),(.2,.78),(.235,.86),(.28,.865),(.29,.85),(.27,.81),(.2,.7),(.1,.65),(0,.65)],"enamel",(0,-.03,0),28,scale=(1.08,.86)); p.box((0,.22,.93),(.58,.04,.2),"enamel",.012)
for s in(-1,1): p.lathe([(.02,0),(.015,.04),(.03,.05),(.03,.062),(0,.066)],"brass",(s*.13,.17,.865),10)
p.tube([(0,.17,.86),(0,.17,.93),(0,.13,.96),(0,.07,.94)],.011,"brass",8); p.done()
p=P("toilet"); p.lathe([(0,.0),(.13,0),(.13,.03),(.095,.1),(.1,.2),(.17,.34),(.195,.39),(.2,.4),(.17,.405),(.14,.34),(.05,.22),(0,.2)],"enamel",(0,-.12,0),24,scale=(1,1.3)); p.lathe([(.15,.41),(.205,.41),(.21,.42),(.205,.435),(.15,.435),(.15,.41)],"wood_dark",(0,-.12,0),28,scale=(1,1.28))
p.box((0,.12,2.0),(.46,.2,.3),"wood_dark",.012); p.tube([(0,.14,1.85),(0,.14,.5),(0,.1,.38),(0,.06,.34)],.022,"brass",10); p.cyl((.19,.1,1.3),(.19,.1,1.86),.003,"brass",6); p.lathe([(0,-.05),(.012,-.04),(.016,0),(0,.05)],"enamel",(.19,.1,1.27),8); p.done()
p=P("radiator")
for i in range(9):
    x=-.36+i*.09
    for y in(-.06,.06): p.tube([(x,y,.1),(x,y,.75)],.027,"iron_paint",10,rfn=lambda t:.03+.004*math.cos(t*pi*2))
    for z in(.1,.78): p.tube([(x,-.08,z),(x,0,z+(.03 if z>.5 else -.01)),(x,.08,z)],.034,"iron_paint",10)
for i in(0,8):
    for y in(-.06,.06): p.cyl((-.36+i*.09,y,0),(-.36+i*.09,y,.1),.02,"iron_paint",8)
p.cyl((-.36,0,.14),(.36,0,.14),.018,"iron_paint",8); p.cyl((.36,0,.14),(.5,0,.14),.014,"brass",8); p.cyl((.48,0,0),(.48,0,.2),.012,"brass",8); p.lathe([(0,.03),(.03,.025),(.034,.01),(0,0)],"wood_dark",(.48,0,.2),10); p.done()
p=P("upright_piano"); p.box((0,.15,.62),(1.46,.3,1.24),"wood_dark",.008); p.box((0,.14,1.27),(1.52,.36,.035),"wood_dark",.01); p.box((0,-.1,.63),(1.46,.36,.07),"wood_dark",.01); p.box((0,-.12,.56),(1.42,.34,.08),"wood_dark",.006)
for s in(-1,1): p.box((s*.715,-.1,.69),(.05,.36,.12),"wood_dark",.014); p.lathe([(.05,0),(.05,.05),(.03,.08),(.045,.25),(.055,.4),(.04,.5),(.055,.52)],"wood_dark",(s*.68,-.23,.0),14); p.box((s*.4,-.012,.95),(.48,.02,.4),"wood_dark",.012)
wk=52; kw=1.34/wk
for i in range(wk):
    if i in(11,30,41): continue
    d=-.012 if i in(7,23,24,38) else 0
    p.box((-.67+kw*(i+.5),-.17,.688+d),(kw-.0016,.15,.02),"ivory",.0015)
    if i%7 not in(2,6): p.box((-.67+kw*(i+1),-.135,.703+d),(kw*.55,.095,.02),"ebony",.002)
p.box((0,-.045,.98),(.02,.02,.4),"wood_dark",.003); p.box((0,-.06,.84),(.7,.06,.012),"wood_dark",.003)
for s in(-1,1): p.box((s*.07,-.06,.08),(.05,.12,.012),"brass",.005)
p.done()
p=P("cookstove"); p.box((0,0,.52),(1.1,.62,.56),"iron",.012); p.box((0,-.02,.82),(1.2,.7,.035),"iron",.01)
for x,y in((-.3,-.14),(.05,-.14),(-.3,.15),(.05,.15)): p.lathe([(.0,.012),(.1,.012),(.105,.006),(.11,.0)],"iron",(x,y,.84),22)
p.box((.4,0,.86),(.28,.5,.05),"iron",.01)
for x,w,z,h in((-.18,.56,.5,.38),(.36,.26,.6,.2),(.36,.26,.38,.18)): p.box((x,-.32,z),(w,.03,h),"iron",.012); p.box((x,-.337,z),(w-.1,.02,h-.1),"iron",.01); p.tube([(x-w*.3,-.34,z+h*.36),(x-w*.3,-.38,z+h*.36),(x+w*.3,-.38,z+h*.36),(x+w*.3,-.34,z+h*.36)],.007,"brass",8)
for sx in(-1,1):
    for sy in(-1,1): p.tube([(sx*.48,sy*.25,.26),(sx*.52,sy*.28,.14),(sx*.54,sy*.29,0)],.03,"iron",8,rfn=lambda t:.04-.02*t)
p.box((0,.3,1.35),(1.16,.03,1.05),"iron",.008); p.box((0,.16,1.6),(1.16,.3,.36),"iron",.02); p.box((0,.0,1.6),(1.06,.03,.28),"iron",.015); p.cyl((0,.18,1.78),(0,.18,2.6),.08,"iron",18); p.done()
p=P("kitchen_sink"); p.box((0,0,.84),(1.3,.58,.05),"enamel",.014); p.box((0,.27,1.02),(1.3,.04,.36),"enamel",.012); p.box((-.25,0,.72),(.66,.46,.2),"enamel",.03); p.box((-.25,-.02,.872),(.56,.38,.006),"dark",.0)
for x in(-.55,.55): p.lathe([(.045,0),(.03,.1),(.035,.5),(.045,.7),(.05,.8)],"enamel",(x,-.18,0),12)
for s in(-1,1): p.tube([(-.25+s*.1,.25,1.05),(-.25+s*.1,.2,1.05)],.014,"brass",8); p.lathe([(0,.0),(.03,.004),(.03,.012),(0,.016)],"brass",(-.25+s*.1,.19,1.06),10)
p.tube([(-.25,.25,1.05),(-.25,.14,1.07),(-.25,.05,1.05),(-.25,.04,1.0)],.012,"brass",8); p.tube([(-.25,0,.62),(-.25,0,.45),(-.25,.08,.38),(-.25,.16,.45),(-.25,.3,.45)],.024,"iron",10); p.done()
p=P("icebox"); p.box((0,0,.62),(.72,.5,1.16),"wood_worn",.01); p.box((0,0,1.22),(.78,.55,.04),"wood_worn",.01)
for z,h in((.88,.5),(.32,.44)): p.box((0,-.262,z),(.6,.03,h),"wood_worn",.01); p.box((0,-.28,z),(.42,.014,h-.16),"wood_worn",.01); p.box((.25,-.285,z),(.07,.02,.05),"brass",.004)
p.done()
p=P("counter"); p.box((0,.02,.45),(1.6,.56,.82),"wood_white",.004); p.box((0,0,.885),(1.66,.64,.04),"wood_worn",.006); p.box((0,.04,.05),(1.56,.5,.1),"dark",0)
for i in range(4): x=-.6+i*.4; p.box((x,-.268,.4),(.37,.02,.56),"wood_white",.004); p.box((x,-.278,.4),(.25,.012,.42),"wood_white",.006); p.box((x,-.268,.765),(.37,.02,.13),"wood_white",.004); p.lathe([(0,.024),(.014,.02),(.014,.012),(.006,0)],"brass",(x,-.302,.765),8,'Y')
p.done()
p=P("wall_cupboard"); p.box((0,.15,.45),(1.6,.3,.9),"wood_white",.004)
for i in range(4): x=-.6+i*.4; p.box((x,-.01,.45),(.38,.02,.84),"wood_white",.004); p.box((x,-.024,.45),(.25,.014,.68),"wood_white",.006); p.lathe([(0,-.03),(.012,-.024),(.012,-.016),(.005,0)],"brass",(x+(.15 if i%2==0 else -.15),-.03,.12),8,'Y')
p.done()
# --- soft goods -----------------------------------------------------------
def drape(name,m,torn,gather):
    p=P(name)
    def f(u,v): # hangs from z=0 to -1, x -.5..+.5
        z=-v; pinch=1-gather*math.exp(-((v-.55)/.22)**2); a=u*pi*15; fold=.028*math.sin(a+2*nz(u,v,1,2))*(1+.4*nz(u,v,5,3)); hem=torn*max(0,nz(u,0,3,9)+.2)*(1 if v>.75 else 0)*(v-.75)*4*.3
        return Vector(((u-.5)*pinch*(.96+.04*v)+.012*nz(u,v,8,3)-gather*.32*math.exp(-((v-.55)/.22)**2),fold+.02*nz(u,v,2,2)*v,z+hem+.004*math.sin(u*30)))
    p.sheet(1,2,72,28,f,m); return p.done()
drape("curtain_heavy","cloth_drape",.7,.55); drape("curtain_sheer","cloth_sheer",1.3,0.0)
def bedding(name,m):
    p=P(name)
    def f(u,v):
        x=(u-.5)*1.62; y=(v-.5)*2.0; ex=max(0,abs(x)-.62); ey=max(0,abs(y)-.93); dz=-(ex+ey)*1.5; w=.02*nz(x,y,0,3)+.016*nz(x,y,4,8)+.03*max(0,nz(x,y,9,1.7))
        return Vector((x-math.copysign(ex*.75,x) if ex else x,y-math.copysign(ey*.75,y) if ey else y,.0+dz+w+.012*math.sin(y*18+3*nz(x,y))*(1 if ex else .0)))
    p.sheet(1.6,2,64,72,f,m,.012); return p.done()
bedding("quilt","cloth_quilt"); bedding("sheet_drop","cloth_sheet")
p=P("dust_sheet") # draped over a chair-sized volume
def f(u,v):
    x=(u-.5)*2.6;y=(v-.5)*2.6;r=max(abs(x)/.45,abs(y)/.45); top=.95-.35*max(0,min(1,(-y+.1)/.3)) if abs(x)<.45 and abs(y)<.45 else 0
    a=math.atan2(y,x); t=max(0,r-1); h=.6 if y<-.1 else .95; z=h-t*.75 if t>0 else top; z=max(z,.012+.01*nz(x,y,0,6)); cl=1/(1+max(0,(t*.75-h+.0))*0); k=.45+min(t*.45,.18+.05*math.sin(a*9+nz(x,y)*3)) if t>0 else 1
    if t>0: m=max(abs(x),abs(y)); x*=k/m; y*=k/m
    return Vector((x+.02*nz(x,y,z,5),y+.02*nz(y,x,z,5),z+.02*nz(x,y,2,4)))
p.sheet(2.6,2.6,70,70,f,"cloth_sheet"); p.done()
p=P("mattress"); 
def f(u,v):
    x=(u-.5)*1.3;y=(v-.5)*1.95; e=min(.65-abs(x),.975-abs(y)); return Vector((x,y,.16*(1-math.exp(-max(e,0)*22))+.012*math.sin(x*24)*math.sin(y*24)-.045*math.exp(-(x*x*6+(y-.1)**2*2))))
p.sheet(1.3,1.95,52,70,f,"cloth_ticking"); p.done()
p=P("rug"); p.sheet(2,3,40,60,lambda u,v:Vector(((u-.5)*2,(v-.5)*3,.008+.014*max(0,nz(u,v,0,5))+.05*max(0,u-.9)*max(0,v-.85)*60)),"rug"); p.done()
# --- machinery ---------------------------------------------------------------
p=P("furnace"); p.lathe([(0,0),(.62,0),(.64,.05),(.6,.1),(.6,1.2),(.63,1.25),(.5,1.5),(.3,1.62),(0,1.64)],"iron_rust",n=28)
for z in(.5,.9): p.lathe([(.6,z-.02),(.625,z),(.6,z+.02)],"iron_rust",n=28)
p.box((0,-.6,.75),(.36,.08,.3),"iron",.015); p.box((0,-.6,.3),(.4,.08,.2),"iron",.012); p.cyl((.13,-.66,.68),(.13,-.66,.82),.01,"iron",8)
for a in(.5,1.4,2.4,3.6,5.6): 
    d=Vector((math.cos(a),math.sin(a),0)); p.tube([d*.3+Vector((0,0,1.4)),d*.62+Vector((0,0,1.75)),d*1.0+Vector((0,0,2.0)),d*1.7+Vector((0,0,2.12))],.13,"iron_rust",16)
p.done()
p=P("valve_wheel"); p.tube([(.16*math.cos(a*pi/12),0,.16*math.sin(a*pi/12)) for a in range(24)],.014,"iron_red",8,closed=True); p.lathe([(0,-.03),(.03,-.03),(.03,.03),(0,.03)],"iron_red",n=14,axis='Y')
for i in range(5): a=i*2*pi/5; p.tube([(.02*math.cos(a),0,.02*math.sin(a)),(.16*math.cos(a),0,.16*math.sin(a))],.01,"iron_red",8)
p.done()
p=P("valve_body"); p.cyl((-.6,0,.0),(.6,0,.0),.07,"iron_rust",18)
for x in(-.16,.16): p.cyl((x-.02,0,0),(x+.02,0,0),.12,"iron_rust",18)
p.lathe([(.1,-.1),(.11,0),(.1,.1),(.06,.16),(.05,.26),(.07,.27),(.07,.3),(.02,.31),(.015,.44),(0,.44)],"iron_rust",n=18,axis='Y',c=(0,0,0)); p.done()
p=P("crank_box"); p.box((0,0,0),(.34,.16,.44),"iron_rust",.01); p.cyl((0,-.08,0),(0,-.13,0),.05,"iron",16); 
for z in(-.18,.18):
    for x in(-.13,.13): p.lathe([(0,-.012),(.01,-.01),(.012,0)],"iron",(x,-.08,z),8,'Y')
p.done()
p=P("crank_handle"); p.lathe([(0,-.05),(.03,-.05),(.03,0),(0,0)],"iron",n=12,axis='Y'); p.box((0,-.035,.13),(.035,.016,.28),"iron",.005); p.cyl((0,-.04,.25),(0,-.17,.25),.016,"wood_worn",12); p.done()
p=P("dumbwaiter_car"); 
for z in(.01,.84): p.box((0,0,z),(.86,.8,.03),"wood_old",.003)
for s in(-1,1): p.box((s*.42,0,.42),(.025,.8,.82),"wood_old",.003)
p.box((0,.39,.42),(.84,.02,.82),"wood_old",.003); p.box((0,0,.88),(.9,.06,.06),"iron",.004); p.cyl((0,0,.9),(0,0,1.0),.012,"iron",8); p.done()
p=P("register_grate"); p.box((0,.29,0),(.62,.04,.02),"iron",.003); p.box((0,-.29,0),(.62,.04,.02),"iron",.003); p.box((.29,0,0),(.04,.62,.02),"iron",.003); p.box((-.29,0,0),(.04,.62,.02),"iron",.003)
for i in range(-3,4):
    p.box((i*.08,0,0),(.012,.56,.014),"iron",.002); p.box((0,i*.08,0),(.56,.012,.014),"iron",.002)
for i in range(-1,2):
    for j in range(-1,2): p.tube([(i*.16+.05*math.cos(a*pi/6),j*.16+.05*math.sin(a*pi/6),.0) for a in range(12)],.006,"iron",6,closed=True)
p.done()
p=P("strongbox"); p.box((0,0,.42),(.6,.55,.84),"iron_green",.018); 
for s in(-1,1): p.lathe([(.05,0),(.05,.05),(0,.05)],"iron",(s*.22,-.18,0),12)
p.done()
p=P("strongbox_door"); p.box((.26,0,.36),(.52,.05,.72),"iron_green",.012); p.box((.26,-.03,.36),(.4,.012,.6),"iron_green",.006); p.lathe([(0,-.05),(.045,-.045),(.05,-.02),(.06,-.015),(.06,0)],"brass",(.3,-.03,.44),24,'Y'); p.tube([(.38,-.03,.3),(.38,-.075,.3),(.38,-.075,.2)],.011,"brass",8); p.done()
p=P("padlock"); p.box((0,0,0),(.06,.026,.055),"brass",.007); p.tube([(-.02,0,.025)]+[(-.02*math.cos(a*pi/8),0,.05+.02*math.sin(a*pi/8)) for a in range(9)]+[(.02,0,.025)],.0045,"steel",8); 
for i in range(4): p.lathe([(.011,-.0045),(.0125,-.003),(.0125,.003),(.011,.0045)],"steel",(-.0165+i*.011,-.012,-.004),14,'X')
p.done()
p=P("ladder_wood")
for s in(-1,1): p.box((s*.2,0,1.6),(.045,.075,3.2),"wood_old",.006)
for i in range(10): p.cyl((-.21,0,.25+i*.3),(.21,0,.25+i*.3),.016,"wood_worn",10)
p.done()
# --- paper & small finds -------------------------------------------------------
p=P("paper"); p.sheet(1,1,10,12,lambda u,v:Vector(((u-.5)*.15,(v-.5)*.21,.004*nz(u,v,0,3)+.006*(u-.5)**2*4+(.012*max(0,v-.8)*max(0,u-.7)*16))),"paper"); p.done()
p=P("envelope"); p.box((0,0,.0015),(.165,.09,.003),"paper",.0008); p.box((0,0,.0033),(.0,.0,.0),"paper",0); p.done()
p=P("journal"); p.box((0,0,.016),(.13,.19,.028),"paper_edge",.002)
for z in(.001,.031): p.box((-.002,0,z),(.138,.198,.003),"leather",.0012)
p.lathe([(.016,-.099),(.016,.099)],"leather",(-.066,0,.016),12,'Y'); p.done()
p=P("photo"); p.box((0,0,.001),(.09,.13,.0018),"paper",.0003); p.done()
p=P("newspaper"); p.sheet(1,1,14,14,lambda u,v:Vector(((u-.5)*.3,(v-.5)*.4,.012+.008*nz(u,v,0,3)-.01*abs(u-.5)*2)),"newsprint",.006); p.done()
def key(name,L,m):
    p=P(name); p.tube([(0,.5*L,0),(0,-.5*L,0)],.0032,m,10); p.tube([(.013*math.cos(a*pi/8),.5*L+.013+.013*math.sin(a*pi/8),0) for a in range(16)],.0028,m,8,closed=True); p.box((.007,-.42*L,0),(.013,.012,.0025),m,.0006); p.box((.006,-.33*L,0),(.009,.006,.0025),m,.0005); p.lathe([(.0045,.38*L),(.006,.4*L),(.0045,.42*L)],m,n=10,axis='Y'); return p.done()
key("key_iron",.085,"iron"); key("key_brass",.065,"brass")
p=P("key_tag"); p.box((0,0,0),(.03,.05,.0015),"paper",.0005); p.done()
p=P("enamel_basin"); p.lathe([(0,.012),(.13,.014),(.19,.1),(.215,.12),(.222,.118),(.196,.092),(.14,.0),(0,0)],"enamel",n=30); p.done()
p=P("basin_water"); p.lathe([(0,.075),(.172,.075)],"water",n=30); p.done()
p=P("teacup"); p.lathe([(0,.004),(.018,.004),(.032,.03),(.038,.058),(.04,.058),(.034,.028),(.02,0),(0,0)],"enamel",n=20); p.tube([(.036,0,.048),(.056,0,.046),(.058,0,.028),(.032,0,.018)],.003,"enamel",8); p.lathe([(0,.0),(.05,.004),(.068,.012),(.068,.009),(.05,-.002),(0,-.003)],"enamel",n=24); p.done()
p=P("plate"); p.lathe([(0,.004),(.07,.004),(.085,.012),(.12,.02),(.12,.017),(.085,.006),(.07,-.002),(0,-.002)],"enamel",n=30); p.done()
p=P("bottle"); p.lathe([(0,.004),(.032,.0),(.036,.006),(.036,.12),(.03,.145),(.013,.165),(.012,.2),(.016,.203),(.016,.215),(.009,.215),(.009,.17),(0,.16)],"glass_bottle",n=18); p.done()
p=P("toy_block"); p.box((0,0,.02),(.04,.04,.04),"wood_white",.003); p.done()
p=P("toy_train"); p.cyl((-.06,0,.045),(.05,0,.045),.022,"tin_red",14); p.box((-.06,0,.06),(.05,.05,.06),"tin_red",.004); p.box((-.06,0,.094),(.06,.06,.008),"iron",.002); p.cyl((.035,0,.06),(.035,0,.095),.008,"iron",10); p.box((0,0,.022),(.15,.036,.012),"iron",.002)
for x in(-.055,0,.05):
    for y in(-.024,.024): p.cyl((x,y-.004,.016),(x,y+.004,.016),.016,"iron",14)
p.done()
p=P("gravestone"); p.box((0,0,.42),(.5,.09,.84),"stone_grave",.012); p.lathe([(.25,-.045),(.25,.045)],"stone_grave",(0,0,.84),28,'Y'); p.lathe([(0,-.045),(.25,-.045)],"stone_grave",(0,0,.84),28,'Y'); p.lathe([(0,.045),(.25,.045)],"stone_grave",(0,0,.84),28,'Y'); p.box((0,0,.04),(.66,.22,.12),"stone_grave",.015); p.done()
# --- debris (small sets for multimesh) --------------------------------------------
for i in range(4):
    p=P(f"chip_{i}"); bm=bmesh.new(); k=random.randint(5,7); ring=[]
    for j in range(k): a=2*pi*(j+random.uniform(-.3,.3))/k; r=random.uniform(.025,.055); ring.append((r*math.cos(a),r*math.sin(a)*random.uniform(.6,1)))
    th=.007; T=[bm.verts.new((x,y,th+random.uniform(-.002,.003))) for x,y in ring]; B=[bm.verts.new((x*1.04,y*1.04,0)) for x,y in ring]; bm.faces.new(T); bm.faces.new(B[::-1])
    for j in range(k): bm.faces.new((B[j],B[(j+1)%k],T[(j+1)%k],T[j]))
    p._add(bm,"plaster_chip"); p.done()
for i in range(2):
    p=P(f"flake_{i}"); w=.05+.03*i; p.sheet(.1,.1,3,3,lambda u,v:Vector(((u-.5)*w*(1+.3*nz(u,v,i,9)),(v-.5)*w*1.3*(1+.3*nz(v,u,i,7)),.002+.014*(abs(u-.5)*2)**2)),"paint_flake"); p.done()
p=P("lath_stick"); p.box((0,0,.005),(.6,.034,.008),"wood_lath",.001); p.done()
def plank(name,L):
    p=P(name); bm=bmesh.new(); w=.13; n=7; A=[];B=[]
    for i in range(n): y=-w/2+w*i/(n-1); e=L/2+random.uniform(-.13,.04); s=-L/2+(random.uniform(-.04,.12) if name.endswith("1") else 0); A.append((s,y));B.append((e,y))
    vt=[[bm.verts.new((x,y,z)) for x,y in R] for R in(A,B) for z in(0,.024)]
    a0,a1,b0,b1=vt
    for i in range(n-1): bm.faces.new((a1[i],b1[i],b1[i+1],a1[i+1])); bm.faces.new((a0[i],a0[i+1],b0[i+1],b0[i])); bm.faces.new((a0[i],a1[i],a1[i+1],a0[i+1])); bm.faces.new((b0[i],b0[i+1],b1[i+1],b1[i]))
    bm.faces.new((a0[0],b0[0],b1[0],a1[0])); bm.faces.new((a0[-1],a1[-1],b1[-1],b0[-1])); p._add(bm,"wood_old"); return p.done()
plank("plank_broken_0",1.0); plank("plank_broken_1",.55); plank("plank_broken_2",1.6)
p=P("leaf"); p.sheet(.08,.08,4,4,lambda u,v:Vector(((u-.5)*.075*math.sin(pi*max(.08,v))**.6,(v-.5)*.09,.004+.016*(abs(u-.5)*2)**2+.008*math.sin(v*4))),"leaf"); p.done()
p=P("coal"); bm=bmesh.new(); bmesh.ops.create_icosphere(bm,subdivisions=1,radius=.045)
for v in bm.verts: v.co*=random.uniform(.7,1.15); v.co.z*=.8
p._add(bm,"coal"); p.done()
# --- explorer gear ------------------------------------------------------------------
p=P("backpack") # origin at upper back contact, +Y away from the back
def f(u,v):
    a=u*2*pi; ca,sa=math.cos(a),math.sin(a); sq=lambda c:math.copysign(abs(c)**.55,c); t=math.sin(pi*min(1,max(.0,v)))**.35 if 0<v<1 else 0; bul=1+.05*nz(ca*2,sa*2,v*4,1.5)+.02*nz(ca*7,sa*7,v*9)
    return Vector((.155*sq(ca)*t*bul,.095+.095*sq(sa)*t*bul*(1.1-.35*v),-.40+.5*v))
p.sheet(1,.6,44,26,f,"cordura"); p.box((0,.2,-.24),(.24,.07,.2),"cordura",.03); p.box((0,.238,-.15),(.2,.004,.008),"steel",.001); p.box((0,.13,.085),(.26,.17,.045),"cordura",.022)
for s in(-1,1):
    p.box((s*.165,.1,-.28),(.045,.1,.17),"cordura",.02)
    p.tube([(s*.07,.0,.07),(s*.085,-.07,.09),(s*.1,-.15,.055),(s*.115,-.205,-.03),(s*.13,-.2,-.14),(s*.15,-.12,-.26),(s*.14,.0,-.33)],.017,"cordura",8)
p.tube([(-.03,.02,.1),(-.02,.03,.135),(.02,.03,.135),(.03,.02,.1)],.007,"cordura",8); p.done()
p=P("headlamp"); p.tube([(.098*math.cos(a*pi/12),.116*math.sin(a*pi/12)+.0,.0+.01*math.sin(a*pi/12)) for a in range(24)],.011,"cordura",8,closed=True); p.box((0,-.13,.0),(.062,.034,.04),"plastic_black",.009); p.lathe([(0,-.018),(.014,-.018),(.016,-.02),(.016,0)],"lens",(0,-.148,0),16,'Y'); p.done()
p=P("flashlight"); p.lathe([(0,-.075),(.013,-.075),(.0135,.02),(.0145,.022),(.0145,.03),(.013,.032),(.018,.05),(.02,.055),(.02,.08),(.017,.08)],"plastic_black",n=20,axis='Y'); p.lathe([(0,.076),(.017,.076)],"lens",n=20,axis='Y'); p.box((0,.0,.0145),(.008,.014,.004),"steel",.001); p.done() # beam +Y(blender) = -Z godot
p=P("panel_light"); p.box((0,0,1.35),(.24,.045,.16),"plastic_black",.01); p.box((0,-.024,1.35),(.21,.004,.13),"lens",.001); p.cyl((0,0,.45),(0,0,1.27),.012,"steel",10)
for i in range(3): a=i*2*pi/3; p.cyl((0,0,.62),(.36*math.cos(a),.36*math.sin(a),.0),.011,"plastic_black",8)
p.box((0,.05,1.3),(.09,.05,.07),"plastic_black",.006); p.done()
p=P("mirrorless"); p.box((0,0,0),(.128,.052,.08),"plastic_black",.009); p.box((0,0,.047),(.05,.05,.03),"plastic_black",.008); p.box((.052,.02,-.002),(.03,.045,.078),"rubber",.012); p.lathe([(.034,.02),(.034,.045),(.031,.05),(.034,.055),(.034,.09),(.028,.092)],"plastic_black",n=28,axis='Y'); p.lathe([(0,.082),(.028,.084)],"lens_glass",n=24,axis='Y'); p.box((0,-.027,-.004),(.078,.003,.054),"screen",.001); p.lathe([(0,.012),(.011,.012),(.011,0)],"steel",(.046,.0,.04),14); p.done()
p=P("respirator"); p.lathe([(.05,0),(.052,.02),(.036,.055),(.02,.07),(0,.072)],"rubber",n=22,axis='Y',scale=(.95,1.15))
for s in(-1,1): 
    o=p.lathe([(0,.03),(.036,.03),(.038,.02),(.038,-.006),(0,-.006)],"filter_pink",(s*.062,.04,-.022),20,'Y'); 
p.lathe([(.016,.06),(.016,.082),(0,.084)],"plastic_black",n=14,axis='Y'); p.done()
p=P("rope_coil")
pts=[]
for i in range(220): a=i*.36; pts.append((.13*math.cos(a)*(1+.09*nz(i*.3,0)),.05*nz(i*.17,3)+.012*math.sin(i*.9),.19*math.sin(a)*(1+.09*nz(i*.3,9))))
p.tube(pts,.0052,"rope",6); p.tube([(-.045+.0*i,-.0+.05*math.cos(i*.9),.0+.05*math.sin(i*.9)) for i in range(2)],.004,"rope",6); p.lathe([(.052,-.03),(.058,-.02),(.058,.02),(.052,.03)],"rope",(0,0,.17),14,'X',(1,.6)); p.done()
p=P("wedge"); bm=bmesh.new(); vs=[bm.verts.new(v) for v in((-.02,-.06,0),(.02,-.06,0),(.02,.06,0),(-.02,.06,0),(-.02,.06,.032),(.02,.06,.032),(-.02,-.06,.003),(.02,-.06,.003))]
for q in((0,3,2,1),(6,7,5,4),(3,4,5,2),(0,1,7,6),(0,6,4,3),(1,2,5,7)): bm.faces.new([vs[i] for i in q])
p._add(bm,"rubber",.002); p.done()
p=P("scope_ladder")
for s in(-1,1):
    for i in range(6): p.box((s*.2,0,.05+i*.07),(.05-.003*i,.03,.066),"steel",.005)
for i in range(6): p.box((0,0,.05+i*.07),(.36,.03,.022),"steel",.005)
p.done()
p=P("scope_ladder_open")
for s in(-1,1): p.box((s*.2,0,1.6),(.05,.032,3.2),"steel",.006)
for i in range(10): p.box((0,0,.25+i*.3),(.38,.034,.028),"steel",.005)
p.done()
p=P("water_bottle"); p.lathe([(0,0),(.034,.0),(.036,.006),(.036,.17),(.028,.19),(.024,.195),(.026,.2),(.026,.23),(0,.232)],"tin_blue",n=22); p.done()
p=P("first_aid"); p.box((0,0,.04),(.17,.12,.08),"cloth_red",.016); p.box((0,-.061,.04),(.034,.002,.01),"enamel",0); p.box((0,-.061,.04),(.01,.002,.034),"enamel",0); p.done()
p=P("map_board"); p.box((0,0,-.004),(.26,.36,.006),"wood_worn",.002); p.box((0,.165,.004),(.09,.03,.012),"steel",.004); p.done()
p=P("map_paper"); p.sheet(1,1,12,16,lambda u,v:Vector(((u-.5)*.235,(v-.5)*.32-.005,.002+.0016*nz(u,v,0,4))),"map_paper"); p.done()
p=P("pencil"); p.cyl((0,0,0),(0,.13,0),.0036,"pencil_yellow",6); p.lathe([(0,-.018),(.0008,-.014),(.0036,0)],"wood_lath",n=6,axis='Y'); p.done()
p=P("hard_hat"); p.lathe([(0,.115),(.05,.108),(.09,.08),(.112,.04),(.118,.0),(.128,-.006),(.128,-.01),(.114,-.006),(.105,.03),(0,.1)],"plastic_white",n=30,scale=(.93,1.14)); p.box((0,-.145,-.004),(.17,.05,.006),"plastic_white",.003); p.box((0,0,.112),(.03,.2,.012),"plastic_white",.005); p.done()
p=P("beanie")
def f(u,v):
    a=u*2*pi; r=[.1,.108,.11,.106,.095,.07,.03,0]; t=v*7; i=min(6,int(t)); rr=r[i]+(r[i+1]-r[i])*(t-i); z=[-.0,.03,.055,.08,.105,.128,.142,.145]; zz=z[i]+(z[i+1]-z[i])*(t-i); k=.0022*math.sin(a*34)+.004*nz(math.cos(a),math.sin(a),v*3,2); return Vector(((rr+k)*math.cos(a)*.9,(rr+k)*math.sin(a)*1.1,zz))
p.sheet(1,.3,110,20,f,"knit"); p.lathe([(.103,-.012),(.113,-.006),(.115,.018),(.111,.032),(.105,.034)],"knit",n=40,scale=(.9,1.1)); p.done()
p=P("batteries"); 
for i in range(4): p.cyl((-.024+i*.016,0,0),(-.024+i*.016,0,.05),.0072,"tin_red",12)
p.done()
p=P("snack"); p.box((0,0,.008),(.13,.04,.016),"tin_blue",.005); p.done()
for m in bpy.data.materials: m.use_backface_culling=True
bpy.ops.object.select_all(action='SELECT')
bpy.ops.export_scene.gltf(filepath=OUT,export_format='GLB',export_apply=True,export_yup=True,export_animations=False)
print("KIT",len([o for o in bpy.data.objects]),"objects",sum(len(o.data.polygons) for o in bpy.data.objects),"faces",sorted(m.name for m in bpy.data.materials))
