"""the show's soundtrack: a composed take put on the show's own clock (100 beats a minute, drop at beat 48, midnight at beat 144), with the sounds of the story"""
import os,subprocess,numpy as np
from scipy import signal as S
FF=os.environ.get('FFMPEG','ffmpeg'); SR=44100; B=0.6; TOT=135.8; rng=np.random.default_rng(7)
def load(p):
    return np.frombuffer(subprocess.run([FF,'-v','error','-i',p,'-f','f32le','-ac','2','-ar',str(SR),'-'],capture_output=True).stdout,np.float32).reshape(-1,2).astype(np.float64)
def onset(x,lo=0,hi=None):
    m=x.mean(1); f,t,Z=S.stft(m,SR,nperseg=2048,noverlap=2048-441); A=np.log1p(40*np.abs(Z)); k=(f>=lo)&(f<=(hi or SR)); return np.maximum(np.diff(A[k],axis=1),0).sum(0)       # 100 frames a second
def tempo(o,lowo):
    """the tempo from every onset; where the beat is, from the kick (below 150 Hz): the high notes also fall between beats"""
    f=lambda o:np.maximum(o-S.medfilt(o,51),0); o,l=f(o),f(lowo); w=np.arange(len(o)); best=(0,)
    for bpm in np.arange(96,104.01,0.02):
        p=6000/bpm; s=sum(abs((o*np.exp(-2j*np.pi*h*w/p)).sum())*g for h,g in ((1,1),(2,1),(4,.6)))/o.sum()
        if s>best[0]: best=(s,bpm)
    s,bpm=best; p=6000/bpm; ph=np.arange(0,p,.25); g=lambda v:np.array([np.interp(np.arange(q,len(v)-1,p),w,np.convolve(v,[.25,.5,1,.5,.25],'same')).mean() for q in ph]); L=g(l)/l.mean()+.35*g(o)/o.mean(); return s,bpm,ph[L.argmax()],L.max()/np.interp((ph[L.argmax()]+p/2)%p,ph,L)
def analyse(p):
    x=load(p); s,bpm,ph,sure=tempo(onset(x),onset(x,30,150)); sos=S.butter(4,120,'low',fs=SR,output='sos'); low=S.sosfilt(sos,x.mean(1)); b=60/bpm; t0=ph/100; n=int((len(x)/SR-t0)/b); r=lambda v,k:np.sqrt((v[int((t0+k*b)*SR):int((t0+(k+1)*b)*SR)]**2).mean()); E=np.array([[r(x,k),r(low,k)] for k in range(n)])
    lo=onset(x,30,150); hit=np.array([lo[max(0,int((t0+k*b)*100)-3):int((t0+k*b)*100)+4].max() for k in range(n)]); nov=np.array([np.mean([abs(E[i:i+8].mean(0)-E[max(0,i-8):i].mean(0)).sum() for i in range(8+k,n-8,4)]) for k in range(4)]); kick=np.array([hit[k::4].mean() for k in range(4)]); sc=nov/nov.mean()+.7*kick/kick.mean()
    return dict(x=x,bpm=bpm,t0=t0,E=E,bar=int(sc.argmax()),nov=sc,sharp=s,sure=sure)
def show(p):
    a=analyse(p); E=a['E'];k=a['bar'];print(p,'bpm %.2f first beat %.3f bar +%d'%(a['bpm'],a['t0'],k),'clear %.2f sure %.2f'%(a['sharp'],a['sure']),np.round(a['nov'],3)); 
    for i in range(k,len(E)-3,4): print('%3d %5.1fs'%((i-k)//4,a['t0']+i*60/a['bpm']),'#'*int(60*E[i:i+4,0].mean()/E[:,0].max()),'|','='*int(30*E[i:i+4,1].mean()/E[:,1].max()))
    return a
def grid(a,out='g.wav'):
    """the take stretched to exactly 100 and cut so that a bar starts at 0 -> bars of 2.4 s"""
    from scipy.io import wavfile
    if abs(a['bpm']-100)<.05: return a['x'][int((a['t0']+a['bar']*60/a['bpm'])*SR):]
    x=a['x'][int((a['t0']+a['bar']*60/a['bpm'])*SR):]; wavfile.write('t.wav',SR,x.astype(np.float32)); subprocess.run([FF,'-v','error','-y','-i','t.wav','-af','rubberband=tempo=%.6f:transients=crisp'%(100/a['bpm']),'-ar',str(SR),'-c:a','pcm_f32le',out]); return load(out)
# ── sounds ──
def env(n,a,d): t=np.arange(n)/SR; return np.minimum(1,t/a)*np.exp(-np.maximum(0,t-a)/d)
def st(m,w=0.0): return np.stack([m,np.roll(m,int(w*SR))],1)
def noise(n): return rng.standard_normal(n)
def lp(x,f,o=4): return S.sosfilt(S.butter(o,f,'low',fs=SR,output='sos'),x,axis=0)
def hp(x,f,o=4): return S.sosfilt(S.butter(o,f,'high',fs=SR,output='sos'),x,axis=0)
def sweep(x,f):
    """a low-pass filter whose edge follows f (Hz, one per sample), in short blocks"""
    y=np.zeros_like(x); H=2048; w=np.hanning(2*H)[:,None]; X=np.concatenate([np.zeros((H,2)),x,np.zeros((2*H,2))]); Y=np.zeros_like(X); fr=np.fft.rfftfreq(2*H,1/SR)
    for i in range(0,len(X)-2*H,H):
        c=f[min(len(f)-1,max(0,i))]; g=1/np.sqrt(1+(fr/c)**8); Y[i:i+2*H]+=np.fft.irfft(np.fft.rfft(X[i:i+2*H]*w,axis=0)*g[:,None],axis=0)
    return Y[H:H+len(x)]
def boom(s=2.2,f0=95,f1=32): n=int(s*SR);t=np.arange(n)/SR; f=f1+(f0-f1)*np.exp(-t*9); k=np.sin(2*np.pi*np.cumsum(f)/SR)*env(n,.002,s/4.5); return np.tanh(1.8*st(k))+.5*lp(st(noise(n),.011),1400)*env(n,.001,.28)[:,None]
def riser(s): n=int(s*SR);t=np.arange(n)/n; a=hp(st(noise(n),.007),500)*(t**2.6)[:,None]*.35; f=110*2**(t*2.5); saw=S.sawtooth(2*np.pi*np.cumsum(f)/SR)+S.sawtooth(2*np.pi*np.cumsum(f*1.007)/SR); return sweep(a+st(saw*.12*t**1.5),400+9000*t**2)
def crash(): 
    n=int(3.4*SR); o=np.zeros((n,2))
    for _ in range(70):
        i=int(rng.random()**1.7*2.4*SR);m=int((.05+.25*rng.random())*SR);f=180+2600*rng.random()**2; g=np.sin(2*np.pi*f*np.arange(m)/SR*(1+.2*rng.random()))*np.exp(-np.arange(m)/SR/.05)+.8*lp(noise(m),f*2)*np.exp(-np.arange(m)/SR/.04); p=rng.random(); e=min(m,n-i); o[i:i+e]+=np.stack([g*p,g*(1-p)],1)[:e]*.22*np.exp(-i/SR)
    w=hp(st(noise(n),.013),120)*env(n,.05,.9)[:,None]*.35; return o+lp(w,2600)
def tick(f): n=int(.35*SR);t=np.arange(n)/SR; return st((np.sin(2*np.pi*f*t)+.4*np.sin(4*np.pi*f*t))*np.exp(-t/.07)*.5)
def firework(size):
    n=int(1.9*SR); b=lp(st(noise(n),.017),900*size+260)*env(n,.002,.22*size+.1)[:,None]*1.1; c=np.zeros((n,2))
    for _ in range(int(26*size)): i=int((.25+.9*rng.random())*SR); m=int(.012*SR); c[i:i+m]+=hp(st(noise(m)),1800 if m>40 else 100)*np.hanning(m)[:,None]*.25
    return b+c
def whirr(t0,s,v): n=int(s*SR);t=np.arange(n)/SR; vv=np.interp(t0+t,*v); ph=2*np.pi*np.cumsum(60+150*vv)/SR; return st((np.sin(ph)+.5*np.sin(2*ph+.4)+.25*np.sin(5.03*ph))*np.minimum(1,vv)*.03)+lp(st(noise(n),.01),700)*(np.minimum(1,vv/2)*.03)[:,None]
class Mix:
    def __init__(s): s.y=np.zeros((int(TOT*SR)+SR*4,2))
    def add(s,x,t,g=1.0): i=int(round(t*SR)); x=x[:len(s.y)-i]; s.y[i:i+len(x)]+=g*x
