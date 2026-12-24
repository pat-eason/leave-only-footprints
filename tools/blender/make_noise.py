"""Tileable masks. RGBA: R=large fbm, G=medium fbm, B=fine grain, A=cracks/cells"""
import bpy,sys,numpy as np
out=sys.argv[-1]; N=1024; rng=np.random.default_rng(11)
fy=np.fft.fftfreq(N)[:,None]*N; fx=np.fft.fftfreq(N)[None,:]*N; f=np.hypot(fx,fy); f[0,0]=1
def fbm(beta,lo,hi):
    s=np.fft.ifft2(np.exp(2j*np.pi*rng.random((N,N)))*f**(-beta)*((f>=lo)&(f<=hi))).real
    r=s.argsort(axis=None).argsort().reshape(N,N)/(N*N-1); return .5*r+.5*np.clip((s-s.mean())/(s.std()*5)+.5,0,1)
def cells(n):
    p=rng.random((n,2))*N; y,x=np.mgrid[0:N,0:N].astype(np.float32); a=np.full((N,N),1e9,np.float32); b=a.copy()
    wx=(fbm(2.2,2,60)-.5)*70; wy=(fbm(2.2,2,60)-.5)*70
    for q in p:
        dx=np.abs((x+wx)%N-q[0]);dx=np.minimum(dx,N-dx);dy=np.abs((y+wy)%N-q[1]);dy=np.minimum(dy,N-dy);d=np.hypot(dx,dy); m=d<a; b=np.where(m,a,np.minimum(b,d)); a=np.where(m,d,a)
    return np.clip((b-a)/26,0,1)
def save(name,ch):
    im=bpy.data.images.new(name,N,N,alpha=True,float_buffer=False,is_data=True); im.pixels.foreach_set(np.dstack(ch).astype(np.float32).ravel()); im.filepath_raw=f"{out}/{name}.png"; im.file_format='PNG'; im.save()
save("masks",[fbm(1.9,1,120),fbm(1.5,6,300),fbm(.7,40,512),cells(70)])
