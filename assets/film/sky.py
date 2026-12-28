"""the night over the city: stars, the Milky Way, thin clouds lit by the streets, and an aurora, as one picture all around (x forward at the middle)"""
import numpy as np, cv2, os
os.chdir(os.path.dirname(os.path.abspath(__file__)))
from scipy.ndimage import map_coordinates
R=np.random.default_rng(2027); W,H=6144,3072; f=np.float32
lon=((np.arange(W)+.5)/W*2-1)*np.pi; lat=(.5-(np.arange(H//2+60)+.5)/H)*np.pi; h2=len(lat)
cl,sl=np.cos(lat).astype(f)[:,None],np.sin(lat).astype(f)[:,None]; X=cl*np.cos(lon).astype(f); Y=cl*np.sin(lon).astype(f); Z=np.repeat(sl,W,1)
vol=R.random((48,48,48)).astype(f)
def fbm(x,y,z,o=6,g=.52):
    s,a,q=0,1.0,0.0
    for i in range(o):
        k=2.0**i; s=s+a*map_coordinates(vol,[(x*k+7.3*i)%48,(y*k+3.1*i)%48,(z*k+5.7*i)%48],order=1,mode='grid-wrap'); q+=a; a*=g
    return s/q
st=lambda x,a,b:(lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1))
C=np.zeros((h2,W,3),f)
# air: deep blue above, the city's glow at the horizon
el=np.maximum(Z,0); C+=np.array([.0030,.0058,.0165],f)*(1-.55*st(el,0,.7))[...,None]; C+=np.array([.026,.016,.011],f)*np.exp(-el*9)[...,None]+np.array([.006,.012,.021],f)*np.exp(-el*4)[...,None]
# the Milky Way, rising behind the stage (-x)
n=np.array([-.12,.72,-.68]);n/=np.linalg.norm(n); core=np.array([-.93,-.05,.10]); core-=n*(core@n); core/=np.linalg.norm(core)
wob=fbm(X*3,Y*3,Z*3,4)-.5; b=X*n[0]+Y*n[1]+Z*n[2]+.10*wob; c=X*core[0]+Y*core[1]+Z*core[2]; band=np.exp(-(b/.17)**2)*(.35+.65*st(c,-.3,1)); bulge=np.exp(-(b/.13)**2)*np.exp(-((1-c)/.10)**2)
d1=fbm(X*9+2,Y*9,Z*9,7,.58); d2=fbm(X*5,Y*5+4,Z*5,6); lane=st(d1,.47,.62)*np.exp(-((b+.012)/.055)**2)*1.0
g=(band*(.45+1.3*(d2-.35).clip(0))+1.1*bulge)*(1-.86*lane); C+=g[...,None]*np.array([.019,.022,.034],f)+(bulge*(1-.8*lane))[...,None]*np.array([.030,.019,.012],f)
neb=st(fbm(X*14,Y*14+9,Z*14,5),.66,.78)*band; C+=neb[...,None]*np.array([.030,.006,.014],f)
# stars: many faint ones, few bright; more of them inside the band
S=np.zeros((h2,W,3),f); N=46000; z=R.random(N)*1.0; a=R.random(N)*2*np.pi-np.pi; keep=np.ones(N,bool); ex=np.sqrt(1-z*z)*np.cos(a),np.sqrt(1-z*z)*np.sin(a),z; bb=ex[0]*n[0]+ex[1]*n[1]+ex[2]*n[2]; keep=R.random(N)<.35+.65*np.exp(-(bb/.2)**2)
m=.030*(R.random(N)+1e-5)**(-.62); m=np.minimum(m,4.0); T=R.random(N); col=np.stack([.75+.45*T,.85+.08*np.sin(T*3.1),1.25-.55*T],1)
for i in np.nonzero(keep)[0]:
    v=(.5-np.arcsin(z[i])/np.pi)*H; u=(a[i]/np.pi+1)/2*W; iu,iv=int(u),int(v)
    if iv<2 or iv>h2-4: continue
    ext=np.exp(-.10/max(z[i],.02)); sg=.50+.13*min(m[i],2.2); r=2 if m[i]<.5 else 4; sx=sg/max(.25,np.sqrt(1-z[i]**2)); rx=min(24,int(r/max(.25,np.sqrt(1-z[i]**2))))
    yy=np.arange(iv-r,iv+r+1); xx=np.arange(iu-rx,iu+rx+1); yy=yy[(yy>=0)&(yy<h2)]; k=np.exp(-((yy+.5-v)/sg)**2/2)[:,None]*np.exp(-((xx+.5-u)/sx)**2/2)[None]; S[yy[:,None],xx[None]%W]+=(k*m[i]*ext)[...,None]*col[i]
# aurora: curtains with rays, green below and violet above
az=np.arctan2(Y,-X); aur=np.zeros((h2,W),f); top=np.zeros((h2,W),f)
for j,(o,hh,p,wd) in enumerate(((0.0,.10,1.0,1.0),(2.3,.19,.75,1.3),(4.1,.31,.45,1.7))):
    u=az*2.2+o; base=hh+.055*np.sin(u*1.7+j)+.045*np.sin(u*3.9+2*j)+.020*np.sin(u*9.1+j); ray=.35+.65*fbm(np.repeat((u*7)[None][0],1,0),np.zeros_like(X)+j*3,Z*.6,5,.6)**1.6*1.9; gate=st(fbm(u*.8,np.zeros_like(X)+9+j,Z*0,3),.36,.62); e=(Z-base)/wd
    prof=st(e,-.012,.022)*np.exp(-np.maximum(e,0)*9.5); aur+=p*prof*ray*gate; top+=p*st(e,.03,.13)*np.exp(-np.maximum(e,0)*6.0)*ray*gate
C+=aur[...,None]*np.array([.006,.082,.040],f)+top[...,None]*np.array([.024,.012,.052],f)
# thin clouds near the horizon, grey against the sky, warm underneath
q=1/np.maximum(Z,.05); cx,cy=X*q*1.3,Y*q*1.3; cd=st(fbm(cx+3,cy,cx*0+2,7,.55),.52,.80)*st(Z,.015,.07)*np.exp(-Z*4.2)*.85
C=C*(1-.78*cd[...,None])+cd[...,None]*(np.array([.026,.019,.018],f)*np.exp(-Z*7)[...,None]+np.array([.004,.005,.009],f)); S*=(1-.9*cd)[...,None]*(1-.55*np.clip(aur,0,1))[...,None]
C+=S*.55; full=np.zeros((H,W,3),f); full[:h2]=np.maximum(C,0); full[h2:]=np.array([.012,.010,.012],f)
cv2.imwrite('tex/sky.hdr',full[...,::-1]); p=np.clip(full*3.2,0,1)**(1/2.2); p=np.roll(p,W//2,1)
